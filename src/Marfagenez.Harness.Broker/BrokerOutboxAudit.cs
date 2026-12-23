using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

internal sealed record BrokerOutboxAuditEvent(
    long Sequence,
    string EffectId,
    string RunId,
    string EventType,
    string? PriorState,
    string NextState,
    int Attempt,
    string? LeaseExpiresAtUtc,
    DateTimeOffset OccurredAtUtc,
    string PreviousHash,
    string EventHash);

public sealed partial class BrokerIdempotencyLedger
{
    private static async Task InitializeOutboxAuditSchemaAsync(
        SqliteConnection connection,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.CommandText = """
            CREATE TABLE IF NOT EXISTS broker_outbox_audit (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                effect_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                event_type TEXT NOT NULL CHECK(event_type IN
                    ('ENQUEUED', 'LEASE_ACQUIRED', 'DELIVERED', 'RETRY_SCHEDULED', 'DEAD_LETTERED', 'CANCELLED')),
                prior_state TEXT NULL,
                next_state TEXT NOT NULL,
                attempt INTEGER NOT NULL CHECK(attempt >= 0),
                lease_expires_at_utc TEXT NULL,
                occurred_at_utc TEXT NOT NULL,
                previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
            );
            CREATE INDEX IF NOT EXISTS broker_outbox_audit_effect_sequence
                ON broker_outbox_audit(effect_id, sequence);
            """;
        await command.ExecuteNonQueryAsync(cancellationToken);
    }

    private static async Task AppendCurrentOutboxAuditAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string effectId,
        string? eventType,
        string? priorState,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT run_id, state, attempt, lease_expires_at_utc
            FROM broker_outbox WHERE effect_id = $effect;
            """;
        command.Parameters.AddWithValue("$effect", effectId);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
            throw new InvalidDataException("Outbox item disappeared before its audit event was appended.");
        var runId = reader.GetString(0);
        var nextState = reader.GetString(1);
        var attempt = reader.GetInt32(2);
        var leaseExpiry = reader.IsDBNull(3) ? null : reader.GetString(3);
        await reader.DisposeAsync();
        var resolvedType = eventType ?? nextState switch
        {
            "Pending" => "RETRY_SCHEDULED",
            "DeadLetter" => "DEAD_LETTERED",
            "Cancelled" => "CANCELLED",
            "Delivered" => "DELIVERED",
            _ => throw new InvalidDataException("Unsupported outbox audit transition.")
        };
        await AppendOutboxAuditAsync(connection, transaction, effectId, runId,
            resolvedType, priorState, nextState, attempt, leaseExpiry, cancellationToken);
    }

    private static async Task AppendOutboxAuditAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string effectId,
        string runId,
        string eventType,
        string? priorState,
        string nextState,
        int attempt,
        string? leaseExpiresAtUtc,
        CancellationToken cancellationToken)
    {
        var previousHash = new string('0', 64);
        await using (var previous = connection.CreateCommand())
        {
            previous.Transaction = transaction;
            previous.CommandText = """
                SELECT event_hash FROM broker_outbox_audit
                WHERE effect_id = $effect ORDER BY sequence DESC LIMIT 1;
                """;
            previous.Parameters.AddWithValue("$effect", effectId);
            previousHash = (string?)await previous.ExecuteScalarAsync(cancellationToken) ?? previousHash;
        }

        var occurredAt = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        var attemptText = attempt.ToString(CultureInfo.InvariantCulture);
        var canonical = string.Join("\n", effectId, runId, eventType, priorState ?? "",
            nextState, attemptText, leaseExpiresAtUtc ?? "", occurredAt, previousHash);
        var eventHash = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(canonical)));
        await using var insert = connection.CreateCommand();
        insert.Transaction = transaction;
        insert.CommandText = """
            INSERT INTO broker_outbox_audit
                (effect_id, run_id, event_type, prior_state, next_state, attempt,
                 lease_expires_at_utc, occurred_at_utc, previous_hash, event_hash)
            VALUES ($effect, $run, $type, $prior, $next, $attempt,
                    $expires, $occurred, $previous, $hash);
            """;
        insert.Parameters.AddWithValue("$effect", effectId);
        insert.Parameters.AddWithValue("$run", runId);
        insert.Parameters.AddWithValue("$type", eventType);
        insert.Parameters.AddWithValue("$prior", (object?)priorState ?? DBNull.Value);
        insert.Parameters.AddWithValue("$next", nextState);
        insert.Parameters.AddWithValue("$attempt", attempt);
        insert.Parameters.AddWithValue("$expires", (object?)leaseExpiresAtUtc ?? DBNull.Value);
        insert.Parameters.AddWithValue("$occurred", occurredAt);
        insert.Parameters.AddWithValue("$previous", previousHash);
        insert.Parameters.AddWithValue("$hash", eventHash);
        await insert.ExecuteNonQueryAsync(cancellationToken);
    }

    internal async Task<IReadOnlyList<BrokerOutboxAuditEvent>> ReadOutboxAuditAsync(
        string effectId,
        CancellationToken cancellationToken = default)
    {
        if (!Guid.TryParseExact(effectId, "N", out _))
            throw new ArgumentException("Outbox effect ID is invalid.", nameof(effectId));
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT sequence, effect_id, run_id, event_type, prior_state, next_state,
                   attempt, lease_expires_at_utc, occurred_at_utc, previous_hash, event_hash
            FROM broker_outbox_audit WHERE effect_id = $effect ORDER BY sequence;
            """;
        command.Parameters.AddWithValue("$effect", effectId);
        var events = new List<BrokerOutboxAuditEvent>();
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
        {
            events.Add(new BrokerOutboxAuditEvent(
                reader.GetInt64(0), reader.GetString(1), reader.GetString(2),
                reader.GetString(3), reader.IsDBNull(4) ? null : reader.GetString(4),
                reader.GetString(5), reader.GetInt32(6),
                reader.IsDBNull(7) ? null : reader.GetString(7),
                DateTimeOffset.Parse(reader.GetString(8), CultureInfo.InvariantCulture),
                reader.GetString(9), reader.GetString(10)));
        }
        return events;
    }

    internal async Task<bool> VerifyOutboxAuditChainAsync(
        string effectId,
        CancellationToken cancellationToken = default)
    {
        var events = await ReadOutboxAuditAsync(effectId, cancellationToken);
        var previousHash = new string('0', 64);
        foreach (var item in events)
        {
            if (!string.Equals(item.PreviousHash, previousHash, StringComparison.Ordinal))
                return false;
            var canonical = string.Join("\n", item.EffectId, item.RunId, item.EventType,
                item.PriorState ?? "", item.NextState,
                item.Attempt.ToString(CultureInfo.InvariantCulture),
                item.LeaseExpiresAtUtc ?? "",
                item.OccurredAtUtc.ToString("O", CultureInfo.InvariantCulture), previousHash);
            var expected = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(canonical)));
            if (!string.Equals(item.EventHash, expected, StringComparison.Ordinal))
                return false;
            previousHash = item.EventHash;
        }
        return events.Count > 0;
    }
}
