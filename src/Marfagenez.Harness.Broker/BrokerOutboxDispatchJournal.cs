using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

internal sealed record BrokerOutboxDispatchPermit(
    string EffectId,
    string DispatchToken,
    string RunId,
    Guid OperationId,
    string EffectType,
    string PayloadJson,
    string PayloadDigest,
    int Attempt,
    DateTimeOffset StartedAtUtc);

internal sealed record BrokerOutboxDispatchEvent(
    long Sequence,
    string EffectId,
    string DispatchToken,
    string EventType,
    string State,
    DateTimeOffset OccurredAtUtc,
    string? ResolutionReference,
    string PreviousHash,
    string EventHash);

public sealed partial class BrokerIdempotencyLedger
{
    private static async Task InitializeOutboxDispatchSchemaAsync(
        SqliteConnection connection,
        CancellationToken cancellationToken)
    {
        await using var transaction = connection.BeginTransaction(deferred: false);
        await using var schema = connection.CreateCommand();
        schema.Transaction = transaction;
        schema.CommandText = """
            CREATE TABLE IF NOT EXISTS broker_outbox_dispatch_attempts (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                effect_id TEXT NOT NULL,
                dispatch_token TEXT NOT NULL UNIQUE,
                lease_token TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN
                    ('Started', 'OutcomeUnknown', 'ResolvedDelivered', 'ResolvedNotApplied')),
                started_at_utc TEXT NOT NULL,
                updated_at_utc TEXT NOT NULL,
                resolution_reference TEXT NULL,
                FOREIGN KEY (effect_id) REFERENCES broker_outbox(effect_id)
            );
            CREATE INDEX IF NOT EXISTS broker_outbox_dispatch_attempt_effect
                ON broker_outbox_dispatch_attempts(effect_id, sequence);

            CREATE TABLE IF NOT EXISTS broker_outbox_dispatch_events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                effect_id TEXT NOT NULL,
                dispatch_token TEXT NOT NULL,
                event_type TEXT NOT NULL CHECK(event_type IN
                    ('DISPATCH_STARTED', 'OUTCOME_UNKNOWN', 'RESOLVED_DELIVERED', 'RESOLVED_NOT_APPLIED')),
                state TEXT NOT NULL,
                occurred_at_utc TEXT NOT NULL,
                resolution_reference TEXT NULL,
                previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                event_hash TEXT NOT NULL CHECK(length(event_hash) = 64)
            );
            CREATE INDEX IF NOT EXISTS broker_outbox_dispatch_event_effect
                ON broker_outbox_dispatch_events(effect_id, sequence);
            PRAGMA user_version = 5;
            """;
        await schema.ExecuteNonQueryAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
    }

    /// <summary>
    /// Atomically records that the worker is crossing the external-effect boundary.
    /// Once this succeeds, an expired lease must never be blindly reclaimed.
    /// </summary>
    internal async Task<BrokerOutboxDispatchPermit> BeginOutboxDispatchAsync(
        string effectId,
        string leaseToken,
        CancellationToken cancellationToken = default)
    {
        ValidateLeaseIdentity(effectId, leaseToken);
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        var now = DateTimeOffset.UtcNow;
        var nowText = now.ToString("O", CultureInfo.InvariantCulture);
        string runId;
        Guid operationId;
        string effectType;
        string payload;
        string digest;
        int attempt;
        await using (var read = connection.CreateCommand())
        {
            read.Transaction = transaction;
            read.CommandText = """
                SELECT o.run_id, o.operation_id, o.effect_type, o.payload_json,
                       o.payload_digest, o.attempt
                FROM broker_outbox o
                JOIN broker_runs r ON r.run_id = o.run_id
                WHERE o.effect_id = $effect AND o.state = 'Leased'
                  AND o.lease_token = $lease AND o.lease_expires_at_utc > $now
                  AND r.status = 'Active' AND r.revoked = 0 AND r.expires_at_utc > $now;
                """;
            read.Parameters.AddWithValue("$effect", effectId);
            read.Parameters.AddWithValue("$lease", leaseToken);
            read.Parameters.AddWithValue("$now", nowText);
            await using var reader = await read.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                throw new UnauthorizedAccessException("The outbox lease or run authority is no longer valid.");
            runId = reader.GetString(0);
            if (!Guid.TryParseExact(reader.GetString(1), "D", out operationId))
                throw new InvalidDataException("Stored outbox operation ID is invalid.");
            effectType = reader.GetString(2);
            payload = reader.GetString(3);
            digest = reader.GetString(4);
            attempt = reader.GetInt32(5);
        }

        var actualDigest = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(payload)));
        if (!string.Equals(actualDigest, digest, StringComparison.Ordinal))
            throw new InvalidDataException("Outbox payload digest does not match stored bytes.");

        await using (var unresolved = connection.CreateCommand())
        {
            unresolved.Transaction = transaction;
            unresolved.CommandText = """
                SELECT 1 FROM broker_outbox_dispatch_attempts
                WHERE effect_id = $effect AND state IN ('Started', 'OutcomeUnknown')
                LIMIT 1;
                """;
            unresolved.Parameters.AddWithValue("$effect", effectId);
            if (await unresolved.ExecuteScalarAsync(cancellationToken) is not null)
                throw new InvalidOperationException("An earlier dispatch attempt has an unresolved external outcome.");
        }

        var dispatchToken = Guid.NewGuid().ToString("N");
        await using (var insert = connection.CreateCommand())
        {
            insert.Transaction = transaction;
            insert.CommandText = """
                INSERT INTO broker_outbox_dispatch_attempts
                    (effect_id, dispatch_token, lease_token, state, started_at_utc, updated_at_utc)
                VALUES ($effect, $dispatch, $lease, 'Started', $now, $now);
                """;
            insert.Parameters.AddWithValue("$effect", effectId);
            insert.Parameters.AddWithValue("$dispatch", dispatchToken);
            insert.Parameters.AddWithValue("$lease", leaseToken);
            insert.Parameters.AddWithValue("$now", nowText);
            await insert.ExecuteNonQueryAsync(cancellationToken);
        }
        await AppendOutboxDispatchEventAsync(connection, transaction, effectId, dispatchToken,
            "DISPATCH_STARTED", "Started", null, nowText, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return new BrokerOutboxDispatchPermit(effectId, dispatchToken, runId, operationId,
            effectType, payload, digest, attempt, now);
    }

    /// <summary>
    /// Marks a started dispatch as ambiguous. This is deliberately not retryable:
    /// the external system may already have applied the effect.
    /// </summary>
    internal async Task<bool> MarkOutboxOutcomeUnknownAsync(
        string effectId,
        string dispatchToken,
        CancellationToken cancellationToken = default)
    {
        ValidateDispatchIdentity(effectId, dispatchToken);
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        var now = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        await using var update = connection.CreateCommand();
        update.Transaction = transaction;
        update.CommandText = """
            UPDATE broker_outbox_dispatch_attempts
            SET state = 'OutcomeUnknown', updated_at_utc = $now
            WHERE effect_id = $effect AND dispatch_token = $dispatch AND state = 'Started';
            """;
        update.Parameters.AddWithValue("$now", now);
        update.Parameters.AddWithValue("$effect", effectId);
        update.Parameters.AddWithValue("$dispatch", dispatchToken);
        var changed = await update.ExecuteNonQueryAsync(cancellationToken);
        if (changed == 1)
            await AppendOutboxDispatchEventAsync(connection, transaction, effectId, dispatchToken,
                "OUTCOME_UNKNOWN", "OutcomeUnknown", null, now, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return changed == 1;
    }

    /// <summary>
    /// Applies a trusted reconciliation result. "NotApplied" is accepted only from
    /// the kernel-side reconciler after authoritative evidence; it safely requeues
    /// only when the run is still active. Unknown outcomes remain blocked.
    /// </summary>
    internal async Task<bool> ResolveOutboxDispatchAsync(
        string effectId,
        string dispatchToken,
        string outcome,
        string resolutionReference,
        CancellationToken cancellationToken = default)
    {
        ValidateDispatchIdentity(effectId, dispatchToken);
        if (outcome is not ("Delivered" or "NotApplied"))
            throw new ArgumentException("Reconciliation outcome must be Delivered or NotApplied.", nameof(outcome));
        ArgumentException.ThrowIfNullOrWhiteSpace(resolutionReference);
        if (resolutionReference.Length > 256 || resolutionReference.Any(char.IsControl))
            throw new ArgumentException("Resolution reference is invalid.", nameof(resolutionReference));

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        string leaseToken;
        string state;
        await using (var read = connection.CreateCommand())
        {
            read.Transaction = transaction;
            read.CommandText = """
                SELECT lease_token, state FROM broker_outbox_dispatch_attempts
                WHERE effect_id = $effect AND dispatch_token = $dispatch;
                """;
            read.Parameters.AddWithValue("$effect", effectId);
            read.Parameters.AddWithValue("$dispatch", dispatchToken);
            await using var reader = await read.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                return false;
            leaseToken = reader.GetString(0);
            state = reader.GetString(1);
        }
        if (state is not ("Started" or "OutcomeUnknown"))
        {
            await transaction.CommitAsync(cancellationToken);
            return false;
        }

        var now = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        var resolvedState = outcome == "Delivered" ? "ResolvedDelivered" : "ResolvedNotApplied";
        await using (var updateAttempt = connection.CreateCommand())
        {
            updateAttempt.Transaction = transaction;
            updateAttempt.CommandText = """
                UPDATE broker_outbox_dispatch_attempts
                SET state = $state, updated_at_utc = $now, resolution_reference = $reference
                WHERE effect_id = $effect AND dispatch_token = $dispatch
                  AND state IN ('Started', 'OutcomeUnknown');
                """;
            updateAttempt.Parameters.AddWithValue("$state", resolvedState);
            updateAttempt.Parameters.AddWithValue("$now", now);
            updateAttempt.Parameters.AddWithValue("$reference", resolutionReference);
            updateAttempt.Parameters.AddWithValue("$effect", effectId);
            updateAttempt.Parameters.AddWithValue("$dispatch", dispatchToken);
            if (await updateAttempt.ExecuteNonQueryAsync(cancellationToken) != 1)
            {
                await transaction.CommitAsync(cancellationToken);
                return false;
            }
        }

        string nextOutboxState;
        if (outcome == "Delivered")
        {
            await using var updateOutbox = connection.CreateCommand();
            updateOutbox.Transaction = transaction;
            updateOutbox.CommandText = """
                UPDATE broker_outbox
                SET state = 'Delivered', adapter_receipt = $receipt,
                    lease_token = NULL, lease_expires_at_utc = NULL, updated_at_utc = $now
                WHERE effect_id = $effect AND state = 'Leased' AND lease_token = $lease;
                """;
            updateOutbox.Parameters.AddWithValue("$receipt", resolutionReference);
            updateOutbox.Parameters.AddWithValue("$now", now);
            updateOutbox.Parameters.AddWithValue("$effect", effectId);
            updateOutbox.Parameters.AddWithValue("$lease", leaseToken);
            if (await updateOutbox.ExecuteNonQueryAsync(cancellationToken) != 1)
                throw new InvalidOperationException("The outbox row no longer matches the dispatch attempt.");
            nextOutboxState = "Delivered";
            await AppendCurrentOutboxAuditAsync(connection, transaction, effectId,
                "DELIVERED", "Leased", cancellationToken);
        }
        else
        {
            await using var updateOutbox = connection.CreateCommand();
            updateOutbox.Transaction = transaction;
            updateOutbox.CommandText = """
                UPDATE broker_outbox
                SET state = CASE
                    WHEN NOT EXISTS (
                        SELECT 1 FROM broker_runs r
                        WHERE r.run_id = broker_outbox.run_id
                          AND r.status = 'Active' AND r.revoked = 0 AND r.expires_at_utc > $now
                    ) THEN 'Cancelled'
                    WHEN attempt < $maximum THEN 'Pending'
                    ELSE 'DeadLetter' END,
                    lease_token = NULL, lease_expires_at_utc = NULL, updated_at_utc = $now
                WHERE effect_id = $effect AND state = 'Leased' AND lease_token = $lease;
                """;
            updateOutbox.Parameters.AddWithValue("$now", now);
            updateOutbox.Parameters.AddWithValue("$maximum", MaximumOutboxAttempts);
            updateOutbox.Parameters.AddWithValue("$effect", effectId);
            updateOutbox.Parameters.AddWithValue("$lease", leaseToken);
            if (await updateOutbox.ExecuteNonQueryAsync(cancellationToken) != 1)
                throw new InvalidOperationException("The outbox row no longer matches the dispatch attempt.");
            await using var stateQuery = connection.CreateCommand();
            stateQuery.Transaction = transaction;
            stateQuery.CommandText = "SELECT state FROM broker_outbox WHERE effect_id = $effect;";
            stateQuery.Parameters.AddWithValue("$effect", effectId);
            nextOutboxState = (string)(await stateQuery.ExecuteScalarAsync(cancellationToken)
                ?? throw new InvalidDataException("Outbox row disappeared after reconciliation."));
            var outboxEventType = nextOutboxState switch
            {
                "Pending" => "RETRY_SCHEDULED",
                "DeadLetter" => "DEAD_LETTERED",
                "Cancelled" => "CANCELLED",
                _ => throw new InvalidDataException("Reconciliation produced an unsupported outbox state.")
            };
            await AppendCurrentOutboxAuditAsync(connection, transaction, effectId,
                outboxEventType, "Leased", cancellationToken);
        }

        await AppendOutboxDispatchEventAsync(connection, transaction, effectId, dispatchToken,
            outcome == "Delivered" ? "RESOLVED_DELIVERED" : "RESOLVED_NOT_APPLIED",
            resolvedState, resolutionReference, now, cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return true;
    }

    /// <summary>
    /// Startup recovery: every dispatch left at Started is ambiguous after a crash.
    /// It becomes OutcomeUnknown and is excluded from automatic lease reclamation.
    /// </summary>
    internal async Task<int> RecoverOutboxDispatchesAsync(
        CancellationToken cancellationToken = default)
    {
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        var pending = new List<(string EffectId, string DispatchToken)>();
        await using (var read = connection.CreateCommand())
        {
            read.Transaction = transaction;
            read.CommandText = """
                SELECT effect_id, dispatch_token FROM broker_outbox_dispatch_attempts
                WHERE state = 'Started' ORDER BY sequence;
                """;
            await using var reader = await read.ExecuteReaderAsync(cancellationToken);
            while (await reader.ReadAsync(cancellationToken))
                pending.Add((reader.GetString(0), reader.GetString(1)));
        }
        var now = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        foreach (var item in pending)
        {
            await using var update = connection.CreateCommand();
            update.Transaction = transaction;
            update.CommandText = """
                UPDATE broker_outbox_dispatch_attempts
                SET state = 'OutcomeUnknown', updated_at_utc = $now
                WHERE effect_id = $effect AND dispatch_token = $dispatch AND state = 'Started';
                """;
            update.Parameters.AddWithValue("$now", now);
            update.Parameters.AddWithValue("$effect", item.EffectId);
            update.Parameters.AddWithValue("$dispatch", item.DispatchToken);
            if (await update.ExecuteNonQueryAsync(cancellationToken) == 1)
                await AppendOutboxDispatchEventAsync(connection, transaction, item.EffectId,
                    item.DispatchToken, "OUTCOME_UNKNOWN", "OutcomeUnknown", null, now, cancellationToken);
        }
        await transaction.CommitAsync(cancellationToken);
        return pending.Count;
    }

    internal async Task<IReadOnlyList<BrokerOutboxDispatchEvent>> ReadOutboxDispatchEventsAsync(
        string effectId,
        CancellationToken cancellationToken = default)
    {
        if (!Guid.TryParseExact(effectId, "N", out _))
            throw new ArgumentException("Outbox effect ID is invalid.", nameof(effectId));
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT sequence, effect_id, dispatch_token, event_type, state,
                   occurred_at_utc, resolution_reference, previous_hash, event_hash
            FROM broker_outbox_dispatch_events WHERE effect_id = $effect ORDER BY sequence;
            """;
        command.Parameters.AddWithValue("$effect", effectId);
        var events = new List<BrokerOutboxDispatchEvent>();
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
            events.Add(new BrokerOutboxDispatchEvent(reader.GetInt64(0), reader.GetString(1),
                reader.GetString(2), reader.GetString(3), reader.GetString(4),
                DateTimeOffset.Parse(reader.GetString(5), CultureInfo.InvariantCulture),
                reader.IsDBNull(6) ? null : reader.GetString(6), reader.GetString(7), reader.GetString(8)));
        return events;
    }

    internal async Task<bool> VerifyOutboxDispatchJournalAsync(
        string effectId,
        CancellationToken cancellationToken = default)
    {
        var events = await ReadOutboxDispatchEventsAsync(effectId, cancellationToken);
        var previousHash = new string('0', 64);
        foreach (var item in events)
        {
            if (!string.Equals(item.PreviousHash, previousHash, StringComparison.Ordinal))
                return false;
            var canonical = string.Join("\n", item.EffectId, item.DispatchToken, item.EventType,
                item.State, item.OccurredAtUtc.ToString("O", CultureInfo.InvariantCulture),
                item.ResolutionReference ?? "", previousHash);
            var expected = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(canonical)));
            if (!string.Equals(item.EventHash, expected, StringComparison.Ordinal))
                return false;
            previousHash = item.EventHash;
        }
        return events.Count > 0;
    }

    private static async Task AppendOutboxDispatchEventAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string effectId,
        string dispatchToken,
        string eventType,
        string state,
        string? resolutionReference,
        string occurredAt,
        CancellationToken cancellationToken)
    {
        var previousHash = new string('0', 64);
        await using (var previous = connection.CreateCommand())
        {
            previous.Transaction = transaction;
            previous.CommandText = """
                SELECT event_hash FROM broker_outbox_dispatch_events
                WHERE effect_id = $effect ORDER BY sequence DESC LIMIT 1;
                """;
            previous.Parameters.AddWithValue("$effect", effectId);
            previousHash = (string?)await previous.ExecuteScalarAsync(cancellationToken) ?? previousHash;
        }
        var canonical = string.Join("\n", effectId, dispatchToken, eventType, state,
            DateTimeOffset.Parse(occurredAt, CultureInfo.InvariantCulture).ToString("O", CultureInfo.InvariantCulture),
            resolutionReference ?? "", previousHash);
        var eventHash = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(canonical)));
        await using var insert = connection.CreateCommand();
        insert.Transaction = transaction;
        insert.CommandText = """
            INSERT INTO broker_outbox_dispatch_events
                (effect_id, dispatch_token, event_type, state, occurred_at_utc,
                 resolution_reference, previous_hash, event_hash)
            VALUES ($effect, $dispatch, $type, $state, $occurred, $reference, $previous, $hash);
            """;
        insert.Parameters.AddWithValue("$effect", effectId);
        insert.Parameters.AddWithValue("$dispatch", dispatchToken);
        insert.Parameters.AddWithValue("$type", eventType);
        insert.Parameters.AddWithValue("$state", state);
        insert.Parameters.AddWithValue("$occurred", occurredAt);
        insert.Parameters.AddWithValue("$reference", (object?)resolutionReference ?? DBNull.Value);
        insert.Parameters.AddWithValue("$previous", previousHash);
        insert.Parameters.AddWithValue("$hash", eventHash);
        await insert.ExecuteNonQueryAsync(cancellationToken);
    }

    private static void ValidateDispatchIdentity(string effectId, string dispatchToken)
    {
        if (!Guid.TryParseExact(effectId, "N", out _) ||
            !Guid.TryParseExact(dispatchToken, "N", out _))
            throw new ArgumentException("Outbox dispatch identity is invalid.");
    }
}
