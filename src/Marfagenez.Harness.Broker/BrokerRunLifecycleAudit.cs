using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

public sealed record BrokerRunLifecycleEvent(
    long Sequence,
    string RunId,
    string EventType,
    string? PriorStatus,
    string? NextStatus,
    bool Revoked,
    string BindingDigest,
    DateTimeOffset OccurredAtUtc,
    string PreviousHash,
    string EventHash);

public sealed partial class BrokerIdempotencyLedger
{
    /// <summary>
    /// Reads kernel-owned lifecycle events. This is metadata only; it never exposes
    /// request payloads, source contents, credentials or harness output.
    /// </summary>
    public async Task<IReadOnlyList<BrokerRunLifecycleEvent>> ReadRunLifecycleAuditAsync(
        string runId,
        long afterSequence = 0,
        int maximumItems = 256,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || afterSequence < 0 || maximumItems is < 1 or > 4096)
            throw new ArgumentException("Lifecycle audit query bounds are invalid.");

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT sequence, run_id, event_type, prior_status, next_status, revoked,
                   binding_digest, occurred_at_utc, previous_hash, event_hash
            FROM broker_run_lifecycle_audit
            WHERE run_id = $run AND sequence > $after
            ORDER BY sequence
            LIMIT $limit;
            """;
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$after", afterSequence);
        command.Parameters.AddWithValue("$limit", maximumItems);
        var events = new List<BrokerRunLifecycleEvent>();
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
        {
            events.Add(new BrokerRunLifecycleEvent(
                reader.GetInt64(0), reader.GetString(1), reader.GetString(2),
                reader.IsDBNull(3) ? null : reader.GetString(3),
                reader.IsDBNull(4) ? null : reader.GetString(4),
                reader.GetInt32(5) != 0, reader.GetString(6),
                DateTimeOffset.Parse(reader.GetString(7), CultureInfo.InvariantCulture, DateTimeStyles.None),
                reader.GetString(8), reader.GetString(9)));
        }
        return events;
    }

    /// <summary>
    /// Verifies the complete per-run lifecycle chain. As with the operation audit,
    /// this detects interior edits/deletions/reordering but cannot detect tail
    /// truncation without an externally retained checkpoint.
    /// </summary>
    public async Task<bool> VerifyRunLifecycleAuditAsync(
        string runId,
        CancellationToken cancellationToken = default)
    {
        var events = await ReadRunLifecycleAuditAsync(runId, maximumItems: 4096,
            cancellationToken: cancellationToken);
        if (events.Count == 4096)
            return false;

        var previousHash = new string('0', 64);
        foreach (var item in events)
        {
            if (!string.Equals(item.PreviousHash, previousHash, StringComparison.Ordinal))
                return false;
            var expected = ComputeRunLifecycleHash(item.RunId, item.EventType,
                item.PriorStatus, item.NextStatus, item.Revoked, item.BindingDigest,
                item.OccurredAtUtc.ToString("O", CultureInfo.InvariantCulture),
                item.PreviousHash);
            if (!string.Equals(expected, item.EventHash, StringComparison.Ordinal))
                return false;
            previousHash = item.EventHash;
        }
        return true;
    }

    private static async Task AppendRunLifecycleAuditAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string runId,
        string eventType,
        string? priorStatus,
        string? nextStatus,
        bool revoked,
        string bindingDigest,
        CancellationToken cancellationToken)
    {
        var previousHash = new string('0', 64);
        await using (var previous = connection.CreateCommand())
        {
            previous.Transaction = transaction;
            previous.CommandText = """
                SELECT event_hash FROM broker_run_lifecycle_audit
                WHERE run_id = $run ORDER BY sequence DESC LIMIT 1;
                """;
            previous.Parameters.AddWithValue("$run", runId);
            if (await previous.ExecuteScalarAsync(cancellationToken) is string hash)
                previousHash = hash;
        }

        var occurredAt = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        var eventHash = ComputeRunLifecycleHash(runId, eventType, priorStatus,
            nextStatus, revoked, bindingDigest, occurredAt, previousHash);
        await using var insert = connection.CreateCommand();
        insert.Transaction = transaction;
        insert.CommandText = """
            INSERT INTO broker_run_lifecycle_audit
                (run_id, event_type, prior_status, next_status, revoked,
                 binding_digest, occurred_at_utc, previous_hash, event_hash)
            VALUES ($run, $event_type, $prior, $next, $revoked,
                    $digest, $occurred, $previous, $event);
            """;
        insert.Parameters.AddWithValue("$run", runId);
        insert.Parameters.AddWithValue("$event_type", eventType);
        insert.Parameters.AddWithValue("$prior", (object?)priorStatus ?? DBNull.Value);
        insert.Parameters.AddWithValue("$next", (object?)nextStatus ?? DBNull.Value);
        insert.Parameters.AddWithValue("$revoked", revoked ? 1 : 0);
        insert.Parameters.AddWithValue("$digest", bindingDigest);
        insert.Parameters.AddWithValue("$occurred", occurredAt);
        insert.Parameters.AddWithValue("$previous", previousHash);
        insert.Parameters.AddWithValue("$event", eventHash);
        await insert.ExecuteNonQueryAsync(cancellationToken);
    }

    private static string ComputeRunLifecycleHash(
        string runId, string eventType, string? priorStatus, string? nextStatus,
        bool revoked, string bindingDigest, string occurredAt, string previousHash)
    {
        var canonical = JsonSerializer.SerializeToUtf8Bytes(new[]
        {
            runId, eventType, priorStatus ?? string.Empty, nextStatus ?? string.Empty,
            revoked ? "1" : "0", bindingDigest, occurredAt, previousHash
        });
        return Convert.ToHexStringLower(SHA256.HashData(canonical));
    }
}
