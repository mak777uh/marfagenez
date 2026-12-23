using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

internal sealed record BrokerOutboxItem(
    string EffectId,
    string RunId,
    Guid OperationId,
    string EffectType,
    string PayloadJson,
    string PayloadDigest,
    string State,
    int Attempt,
    string LeaseToken,
    DateTimeOffset LeaseExpiresAtUtc,
    DateTimeOffset CreatedAtUtc);

/// <summary>
/// Durable outbox primitives. Enqueue must run inside the parent broker operation
/// transaction; claiming and acknowledgement are kernel-dispatcher operations.
/// No external adapter is implemented or enabled by this type.
/// </summary>
public sealed partial class BrokerIdempotencyLedger
{
    private const int MaximumOutboxPayloadBytes = 65_536;
    private const int MaximumOutboxAttempts = 8;
    private const int MaximumOutboxItemsPerOperation = 8;
    private const int MaximumActiveOutboxItemsPerRun = 64;
    private const int MaximumOutboxRecordsPerRun = 4096;
    private const long MaximumActiveOutboxBytesPerRun = 4 * 1024 * 1024;
    private const string ArtifactPublishEffect = "artifact.publish";

    internal static async Task<string> EnqueueOutboxAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string runId,
        Guid operationId,
        string effectType,
        string payloadJson,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(connection);
        ArgumentNullException.ThrowIfNull(transaction);
        if (!IsOpaqueId(runId) || operationId == Guid.Empty ||
            !string.Equals(effectType, ArtifactPublishEffect, StringComparison.Ordinal))
            throw new ArgumentException("Outbox identity or effect type is not permitted.");
        ArgumentException.ThrowIfNullOrWhiteSpace(payloadJson);
        var payloadBytes = Encoding.UTF8.GetBytes(payloadJson);
        if (payloadBytes.Length > MaximumOutboxPayloadBytes)
            throw new InvalidOperationException("Outbox payload exceeds the 64 KiB limit.");
        using (var document = JsonDocument.Parse(payloadBytes, new JsonDocumentOptions { MaxDepth = 24 }))
        {
            if (document.RootElement.ValueKind != JsonValueKind.Object)
                throw new InvalidDataException("Outbox payload must be a JSON object.");
        }

        await using (var authority = connection.CreateCommand())
        {
            authority.Transaction = transaction;
            authority.CommandText = """
                SELECT 1 FROM broker_runs
                WHERE run_id = $run AND status = 'Active' AND revoked = 0
                  AND expires_at_utc > $now;
                """;
            authority.Parameters.AddWithValue("$run", runId);
            authority.Parameters.AddWithValue("$now", DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture));
            if (await authority.ExecuteScalarAsync(cancellationToken) is null)
                throw new UnauthorizedAccessException("Only an active, unrevoked, unexpired run can enqueue an effect.");
        }

        await using (var quota = connection.CreateCommand())
        {
            quota.Transaction = transaction;
            quota.CommandText = """
                SELECT COUNT(*),
                       COALESCE(SUM(CASE WHEN state IN ('Pending', 'Leased') THEN 1 ELSE 0 END), 0),
                       COALESCE(SUM(CASE WHEN state IN ('Pending', 'Leased') THEN length(CAST(payload_json AS BLOB)) ELSE 0 END), 0),
                       COALESCE(SUM(CASE WHEN operation_id = $operation THEN 1 ELSE 0 END), 0)
                FROM broker_outbox WHERE run_id = $run;
                """;
            quota.Parameters.AddWithValue("$run", runId);
            quota.Parameters.AddWithValue("$operation", operationId.ToString("D"));
            await using var reader = await quota.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                throw new InvalidDataException("Outbox quota query returned no result.");
            var totalRecords = reader.GetInt64(0);
            var activeItems = reader.GetInt64(1);
            var activeBytes = reader.GetInt64(2);
            var operationItems = reader.GetInt64(3);
            if (totalRecords >= MaximumOutboxRecordsPerRun ||
                activeItems >= MaximumActiveOutboxItemsPerRun ||
                operationItems >= MaximumOutboxItemsPerOperation ||
                activeBytes > MaximumActiveOutboxBytesPerRun - payloadBytes.Length)
                throw new InvalidOperationException("Run outbox quota is exhausted.");
        }

        var effectId = Guid.NewGuid().ToString("N");
        var digest = Convert.ToHexStringLower(SHA256.HashData(payloadBytes));
        var now = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        await using var insert = connection.CreateCommand();
        insert.Transaction = transaction;
        insert.CommandText = """
            INSERT INTO broker_outbox
                (effect_id, run_id, operation_id, effect_type, payload_json, payload_digest,
                 state, attempt, created_at_utc, updated_at_utc)
            VALUES ($effect, $run, $operation, $type, $payload, $digest,
                    'Pending', 0, $now, $now);
            """;
        insert.Parameters.AddWithValue("$effect", effectId);
        insert.Parameters.AddWithValue("$run", runId);
        insert.Parameters.AddWithValue("$operation", operationId.ToString("D"));
        insert.Parameters.AddWithValue("$type", effectType);
        insert.Parameters.AddWithValue("$payload", payloadJson);
        insert.Parameters.AddWithValue("$digest", digest);
        insert.Parameters.AddWithValue("$now", now);
        await insert.ExecuteNonQueryAsync(cancellationToken);
        await AppendOutboxAuditAsync(connection, transaction, effectId, runId,
            "ENQUEUED", null, "Pending", 0, null, cancellationToken);
        return effectId;
    }

    /// <summary>
    /// Claims bounded pending or expired-lease items for active runs. The returned
    /// lease token must be supplied to acknowledgement/failure; stale workers lose.
    /// </summary>
    internal async Task<IReadOnlyList<BrokerOutboxItem>> ClaimOutboxAsync(
        int maximumItems = 8,
        TimeSpan? leaseDuration = null,
        CancellationToken cancellationToken = default)
    {
        if (maximumItems is < 1 or > 64)
            throw new ArgumentOutOfRangeException(nameof(maximumItems));
        var duration = leaseDuration ?? TimeSpan.FromSeconds(30);
        if (duration < TimeSpan.FromSeconds(5) || duration > TimeSpan.FromMinutes(5))
            throw new ArgumentOutOfRangeException(nameof(leaseDuration));

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        var now = DateTimeOffset.UtcNow;
        var nowText = now.ToString("O", CultureInfo.InvariantCulture);
        var unavailableEffects = new List<string>();
        await using (var selectUnavailable = connection.CreateCommand())
        {
            selectUnavailable.Transaction = transaction;
            selectUnavailable.CommandText = """
                SELECT o.effect_id FROM broker_outbox o
                WHERE o.state IN ('Pending', 'Leased')
                  AND (o.state = 'Pending' OR o.lease_expires_at_utc <= $now)
                  AND NOT EXISTS (SELECT 1 FROM broker_outbox_dispatch_attempts d
                                  WHERE d.effect_id = o.effect_id AND d.state IN ('Started', 'OutcomeUnknown'))
                  AND NOT EXISTS (
                      SELECT 1 FROM broker_runs r
                      WHERE r.run_id = o.run_id
                        AND r.status = 'Active' AND r.revoked = 0 AND r.expires_at_utc > $now);
                """;
            selectUnavailable.Parameters.AddWithValue("$now", nowText);
            await using var unavailableReader = await selectUnavailable.ExecuteReaderAsync(cancellationToken);
            while (await unavailableReader.ReadAsync(cancellationToken))
                unavailableEffects.Add(unavailableReader.GetString(0));
        }
        await using (var cancelUnavailable = connection.CreateCommand())
        {
            cancelUnavailable.Transaction = transaction;
            cancelUnavailable.CommandText = """
                UPDATE broker_outbox
                SET state = 'Cancelled', lease_token = NULL, lease_expires_at_utc = NULL,
                    updated_at_utc = $now
                WHERE state IN ('Pending', 'Leased')
                  AND (state = 'Pending' OR lease_expires_at_utc <= $now)
                  AND NOT EXISTS (SELECT 1 FROM broker_outbox_dispatch_attempts d
                                  WHERE d.effect_id = broker_outbox.effect_id AND d.state IN ('Started', 'OutcomeUnknown'))
                  AND NOT EXISTS (
                      SELECT 1 FROM broker_runs r
                      WHERE r.run_id = broker_outbox.run_id
                        AND r.status = 'Active' AND r.revoked = 0 AND r.expires_at_utc > $now);
                """;
            cancelUnavailable.Parameters.AddWithValue("$now", nowText);
            await cancelUnavailable.ExecuteNonQueryAsync(cancellationToken);
        }
        foreach (var unavailableEffect in unavailableEffects)
            await AppendCurrentOutboxAuditAsync(connection, transaction, unavailableEffect,
                "CANCELLED", null, cancellationToken);

        var exhaustedEffects = new List<string>();
        await using (var selectExhausted = connection.CreateCommand())
        {
            selectExhausted.Transaction = transaction;
            selectExhausted.CommandText = """
                SELECT effect_id FROM broker_outbox
                WHERE state = 'Leased' AND lease_expires_at_utc <= $now AND attempt >= $maximum
                  AND NOT EXISTS (SELECT 1 FROM broker_outbox_dispatch_attempts d
                                  WHERE d.effect_id = broker_outbox.effect_id AND d.state IN ('Started', 'OutcomeUnknown'));
                """;
            selectExhausted.Parameters.AddWithValue("$now", nowText);
            selectExhausted.Parameters.AddWithValue("$maximum", MaximumOutboxAttempts);
            await using var exhaustedReader = await selectExhausted.ExecuteReaderAsync(cancellationToken);
            while (await exhaustedReader.ReadAsync(cancellationToken))
                exhaustedEffects.Add(exhaustedReader.GetString(0));
        }
        await using (var exhaust = connection.CreateCommand())
        {
            exhaust.Transaction = transaction;
            exhaust.CommandText = """
                UPDATE broker_outbox
                SET state = 'DeadLetter', lease_token = NULL, lease_expires_at_utc = NULL,
                    updated_at_utc = $now
                WHERE state = 'Leased' AND lease_expires_at_utc <= $now AND attempt >= $maximum;
                """;
            exhaust.Parameters.AddWithValue("$now", nowText);
            exhaust.Parameters.AddWithValue("$maximum", MaximumOutboxAttempts);
            await exhaust.ExecuteNonQueryAsync(cancellationToken);
        }
        foreach (var exhaustedEffect in exhaustedEffects)
            await AppendCurrentOutboxAuditAsync(connection, transaction, exhaustedEffect,
                "DEAD_LETTERED", "Leased", cancellationToken);

        var candidates = new List<(string EffectId, string PriorState)>();
        await using (var select = connection.CreateCommand())
        {
            select.Transaction = transaction;
            select.CommandText = """
                SELECT o.effect_id, o.state
                FROM broker_outbox o
                JOIN broker_runs r ON r.run_id = o.run_id
                WHERE (o.state = 'Pending' OR
                       (o.state = 'Leased' AND o.lease_expires_at_utc <= $now AND o.attempt < $maximum))
                  AND o.attempt < $maximum
                  AND r.status = 'Active' AND r.revoked = 0 AND r.expires_at_utc > $now
                  AND NOT EXISTS (SELECT 1 FROM broker_outbox_dispatch_attempts d
                                  WHERE d.effect_id = o.effect_id AND d.state IN ('Started', 'OutcomeUnknown'))
                ORDER BY o.created_at_utc, o.effect_id
                LIMIT $limit;
                """;
            select.Parameters.AddWithValue("$now", nowText);
            select.Parameters.AddWithValue("$maximum", MaximumOutboxAttempts);
            select.Parameters.AddWithValue("$limit", maximumItems);
            await using var reader = await select.ExecuteReaderAsync(cancellationToken);
            while (await reader.ReadAsync(cancellationToken))
                candidates.Add((reader.GetString(0), reader.GetString(1)));
        }

        var claimed = new List<BrokerOutboxItem>(candidates.Count);
        foreach (var candidate in candidates)
        {
            var effectId = candidate.EffectId;
            var token = Guid.NewGuid().ToString("N");
            var expires = now.Add(duration);
            await using (var update = connection.CreateCommand())
            {
                update.Transaction = transaction;
                update.CommandText = """
                    UPDATE broker_outbox
                    SET state = 'Leased', attempt = attempt + 1, lease_token = $token,
                        lease_expires_at_utc = $expires, updated_at_utc = $now
                    WHERE effect_id = $effect
                      AND (state = 'Pending' OR
                           (state = 'Leased' AND lease_expires_at_utc <= $now));
                    """;
                update.Parameters.AddWithValue("$token", token);
                update.Parameters.AddWithValue("$expires", expires.ToString("O", CultureInfo.InvariantCulture));
                update.Parameters.AddWithValue("$now", nowText);
                update.Parameters.AddWithValue("$effect", effectId);
                if (await update.ExecuteNonQueryAsync(cancellationToken) != 1)
                    continue;
            }

            var item = await ReadOutboxItemAsync(connection, transaction, effectId, cancellationToken);
            if (item is not null)
            {
                await AppendOutboxAuditAsync(connection, transaction, item.EffectId, item.RunId,
                    "LEASE_ACQUIRED", candidate.PriorState, "Leased", item.Attempt,
                    item.LeaseExpiresAtUtc.ToString("O", CultureInfo.InvariantCulture), cancellationToken);
                claimed.Add(item);
            }
        }

        await transaction.CommitAsync(cancellationToken);
        return claimed;
    }

    /// <summary>
    /// Rechecks authority immediately before a dispatcher invokes an adapter. A lease
    /// claim alone is not durable permission to perform an external effect.
    /// </summary>
    internal async Task<bool> IsOutboxLeaseDispatchableAsync(
        string effectId,
        string leaseToken,
        CancellationToken cancellationToken = default)
    {
        ValidateLeaseIdentity(effectId, leaseToken);
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            SELECT o.payload_json, o.payload_digest
            FROM broker_outbox o
            JOIN broker_runs r ON r.run_id = o.run_id
            WHERE o.effect_id = $effect AND o.state = 'Leased'
              AND o.lease_token = $token AND o.lease_expires_at_utc > $now
              AND r.status = 'Active' AND r.revoked = 0 AND r.expires_at_utc > $now;
            """;
        var now = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        command.Parameters.AddWithValue("$effect", effectId);
        command.Parameters.AddWithValue("$token", leaseToken);
        command.Parameters.AddWithValue("$now", now);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
            return false;
        var payload = reader.GetString(0);
        var digest = reader.GetString(1);
        var actual = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(payload)));
        if (!string.Equals(actual, digest, StringComparison.Ordinal))
            throw new InvalidDataException("Outbox payload digest does not match stored bytes.");
        return true;
    }

    internal async Task<bool> AcknowledgeOutboxAsync(
        string effectId,
        string leaseToken,
        string adapterReceipt,
        CancellationToken cancellationToken = default)
    {
        ValidateLeaseIdentity(effectId, leaseToken);
        ArgumentException.ThrowIfNullOrWhiteSpace(adapterReceipt);
        if (adapterReceipt.Length > 256 || adapterReceipt.Any(char.IsControl))
            throw new ArgumentException("Adapter receipt is invalid.", nameof(adapterReceipt));
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        string? dispatchToken;
        await using (var findDispatch = connection.CreateCommand())
        {
            findDispatch.Transaction = transaction;
            findDispatch.CommandText = """
                SELECT dispatch_token FROM broker_outbox_dispatch_attempts
                WHERE effect_id = $effect AND lease_token = $lease
                  AND state IN ('Started', 'OutcomeUnknown')
                ORDER BY sequence DESC LIMIT 1;
                """;
            findDispatch.Parameters.AddWithValue("$effect", effectId);
            findDispatch.Parameters.AddWithValue("$lease", leaseToken);
            dispatchToken = (string?)await findDispatch.ExecuteScalarAsync(cancellationToken);
        }
        if (dispatchToken is null)
        {
            await transaction.CommitAsync(cancellationToken);
            return false;
        }

        var now = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            UPDATE broker_outbox
            SET state = 'Delivered', adapter_receipt = $receipt,
                lease_token = NULL, lease_expires_at_utc = NULL, updated_at_utc = $now
            WHERE effect_id = $effect AND state = 'Leased' AND lease_token = $token;
            """;
        command.Parameters.AddWithValue("$receipt", adapterReceipt);
        command.Parameters.AddWithValue("$effect", effectId);
        command.Parameters.AddWithValue("$token", leaseToken);
        command.Parameters.AddWithValue("$now", now);
        var changed = await command.ExecuteNonQueryAsync(cancellationToken);
        if (changed == 1)
        {
            await using var resolve = connection.CreateCommand();
            resolve.Transaction = transaction;
            resolve.CommandText = """
                UPDATE broker_outbox_dispatch_attempts
                SET state = 'ResolvedDelivered', updated_at_utc = $now,
                    resolution_reference = $receipt
                WHERE effect_id = $effect AND dispatch_token = $dispatch
                  AND state IN ('Started', 'OutcomeUnknown');
                """;
            resolve.Parameters.AddWithValue("$now", now);
            resolve.Parameters.AddWithValue("$receipt", adapterReceipt);
            resolve.Parameters.AddWithValue("$effect", effectId);
            resolve.Parameters.AddWithValue("$dispatch", dispatchToken);
            if (await resolve.ExecuteNonQueryAsync(cancellationToken) != 1)
                throw new InvalidOperationException("Dispatch journal could not be resolved after acknowledgement.");
            await AppendCurrentOutboxAuditAsync(connection, transaction, effectId,
                "DELIVERED", "Leased", cancellationToken);
            await AppendOutboxDispatchEventAsync(connection, transaction, effectId, dispatchToken,
                "RESOLVED_DELIVERED", "ResolvedDelivered", adapterReceipt, now, cancellationToken);
        }
        await transaction.CommitAsync(cancellationToken);
        return changed == 1;
    }

    internal async Task<bool> FailOutboxAsync(
        string effectId,
        string leaseToken,
        bool retryable,
        CancellationToken cancellationToken = default)
    {
        ValidateLeaseIdentity(effectId, leaseToken);
        await using (var dispatchProbe = await OpenConnectionAsync(cancellationToken))
        {
            await using var probe = dispatchProbe.CreateCommand();
            probe.CommandText = """
                SELECT dispatch_token, state FROM broker_outbox_dispatch_attempts
                WHERE effect_id = $effect AND lease_token = $lease
                ORDER BY sequence DESC LIMIT 1;
                """;
            probe.Parameters.AddWithValue("$effect", effectId);
            probe.Parameters.AddWithValue("$lease", leaseToken);
            string? dispatchToken = null;
            string? dispatchState = null;
            await using (var reader = await probe.ExecuteReaderAsync(cancellationToken))
            {
                if (await reader.ReadAsync(cancellationToken))
                {
                    dispatchToken = reader.GetString(0);
                    dispatchState = reader.GetString(1);
                }
            }
            if (dispatchState == "Started" && dispatchToken is not null)
                _ = await MarkOutboxOutcomeUnknownAsync(effectId, dispatchToken, cancellationToken);
            if (dispatchState is "Started" or "OutcomeUnknown")
                return true;
        }
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: false);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            UPDATE broker_outbox
            SET state = CASE
                    WHEN NOT EXISTS (
                        SELECT 1 FROM broker_runs r
                        JOIN broker_outbox o ON o.run_id = r.run_id
                        WHERE o.effect_id = $effect AND r.status = 'Active'
                          AND r.revoked = 0 AND r.expires_at_utc > $now) THEN 'Cancelled'
                    WHEN $retryable = 1 AND attempt < $maximum THEN 'Pending'
                    ELSE 'DeadLetter' END,
                lease_token = NULL, lease_expires_at_utc = NULL, updated_at_utc = $now
            WHERE effect_id = $effect AND state = 'Leased' AND lease_token = $token
              AND lease_expires_at_utc > $now;
            """;
        command.Parameters.AddWithValue("$retryable", retryable ? 1 : 0);
        command.Parameters.AddWithValue("$maximum", MaximumOutboxAttempts);
        command.Parameters.AddWithValue("$now", DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$effect", effectId);
        command.Parameters.AddWithValue("$token", leaseToken);
        var changed = await command.ExecuteNonQueryAsync(cancellationToken);
        if (changed == 1)
            await AppendCurrentOutboxAuditAsync(connection, transaction, effectId,
                null, "Leased", cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return changed == 1;
    }

    internal async Task<string?> GetOutboxStateAsync(
        string effectId,
        CancellationToken cancellationToken = default)
    {
        if (!Guid.TryParseExact(effectId, "N", out _))
            throw new ArgumentException("Outbox effect ID is invalid.", nameof(effectId));
        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = "SELECT state FROM broker_outbox WHERE effect_id = $effect;";
        command.Parameters.AddWithValue("$effect", effectId);
        return await command.ExecuteScalarAsync(cancellationToken) as string;
    }

    private static async Task<BrokerOutboxItem?> ReadOutboxItemAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        string effectId,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT effect_id, run_id, operation_id, effect_type, payload_json, payload_digest,
                   state, attempt, lease_token, lease_expires_at_utc, created_at_utc
            FROM broker_outbox WHERE effect_id = $effect;
            """;
        command.Parameters.AddWithValue("$effect", effectId);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
            return null;
        var payload = reader.GetString(4);
        var digest = reader.GetString(5);
        var actual = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(payload)));
        if (!string.Equals(actual, digest, StringComparison.Ordinal))
            throw new InvalidDataException("Outbox payload digest does not match stored bytes.");
        return new BrokerOutboxItem(
            reader.GetString(0), reader.GetString(1), Guid.ParseExact(reader.GetString(2), "D"),
            reader.GetString(3), payload, digest, reader.GetString(6), reader.GetInt32(7),
            reader.GetString(8),
            DateTimeOffset.Parse(reader.GetString(9), CultureInfo.InvariantCulture),
            DateTimeOffset.Parse(reader.GetString(10), CultureInfo.InvariantCulture));
    }

    private static void ValidateLeaseIdentity(string effectId, string leaseToken)
    {
        if (!Guid.TryParseExact(effectId, "N", out _) ||
            !Guid.TryParseExact(leaseToken, "N", out _))
            throw new ArgumentException("Outbox effect ID or lease token is invalid.");
    }
}
