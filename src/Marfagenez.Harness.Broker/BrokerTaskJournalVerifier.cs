using System.Globalization;
using System.Security.Cryptography;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

internal enum BrokerTaskJournalRecoveryState
{
    VerifiedTerminal,
    AwaitingHostProcessVerification,
    RecoveryRequired,
    Corrupt,
    NotFound
}

internal sealed record BrokerTaskJournalVerificationResult(
    bool IsValid,
    string? ErrorCode,
    long VerifiedEntries,
    string? VerifiedHeadHash);

public sealed partial class BrokerIdempotencyLedger
{
    internal async Task<BrokerTaskJournalVerificationResult> VerifyTaskJournalChainAsync(
        string taskRunId,
        CancellationToken cancellationToken = default)
    {
        if (!await VerifyTaskJournalLegacyBaselineAsync(taskRunId, cancellationToken))
            return new(false, "LEGACY_BASELINE_MISMATCH", 0, null);

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: true);

        long nextSequence;
        string expectedHead;
        string previousHash;
        await using (var head = connection.CreateCommand())
        {
            head.Transaction = transaction;
            head.CommandText = """
                SELECT next_sequence, head_hash, legacy_baseline_hash
                FROM broker_task_journal_heads WHERE task_run_id = $task_run_id;
                """;
            head.Parameters.AddWithValue("$task_run_id", taskRunId);
            await using var reader = await head.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                return new(false, "JOURNAL_HEAD_NOT_FOUND", 0, null);
            nextSequence = reader.GetInt64(0);
            expectedHead = reader.GetString(1);
            previousHash = reader.GetString(2);
        }

        long expectedSequence = 1;
        long verified = 0;
        await using (var entries = connection.CreateCommand())
        {
            entries.Transaction = transaction;
            entries.CommandText = """
                SELECT sequence, CAST(record_type AS BLOB), CAST(actor_agent_id AS BLOB), lease_epoch,
                       checkpoint_sequence, canonical_payload, CAST(payload_digest AS BLOB),
                       CAST(previous_hash AS BLOB), CAST(event_hash AS BLOB),
                       CAST(occurred_at_utc AS BLOB)
                FROM broker_task_journal_entries
                WHERE task_run_id = $task_run_id
                ORDER BY sequence;
                """;
            entries.Parameters.AddWithValue("$task_run_id", taskRunId);
            await using var reader = await entries.ExecuteReaderAsync(cancellationToken);
            while (await reader.ReadAsync(cancellationToken))
            {
                var sequence = reader.GetInt64(0);
                if (sequence != expectedSequence)
                    return new(false, "JOURNAL_SEQUENCE_GAP", verified, previousHash);

                var recordType = ReadStrictText(reader, 1);
                var actorAgentId = ReadStrictNullableText(reader, 2);
                long? leaseEpoch = reader.IsDBNull(3) ? null : reader.GetInt64(3);
                long? checkpointSequence = reader.IsDBNull(4) ? null : reader.GetInt64(4);
                var payload = (byte[])reader.GetValue(5);
                var payloadDigest = ReadStrictText(reader, 6);
                var previous = ReadStrictText(reader, 7);
                var eventHash = ReadStrictText(reader, 8);
                var occurredAt = ReadStrictText(reader, 9);

                var actualPayloadDigest = Convert.ToHexStringLower(SHA256.HashData(payload));
                if (!string.Equals(actualPayloadDigest, payloadDigest, StringComparison.Ordinal))
                    return new(false, "JOURNAL_PAYLOAD_DIGEST_MISMATCH", verified, previousHash);
                if (!string.Equals(previous, previousHash, StringComparison.Ordinal))
                    return new(false, "JOURNAL_PREVIOUS_HASH_MISMATCH", verified, previousHash);

                var actualEventHash = ComputeTaskJournalEntryHash(
                    taskRunId, sequence, recordType, actorAgentId, leaseEpoch,
                    checkpointSequence, payloadDigest, previous, occurredAt);
                if (!string.Equals(actualEventHash, eventHash, StringComparison.Ordinal))
                    return new(false, "JOURNAL_ENTRY_HASH_MISMATCH", verified, previousHash);

                previousHash = eventHash;
                expectedSequence++;
                verified++;
            }
        }

        if (expectedSequence != nextSequence ||
            !string.Equals(previousHash, expectedHead, StringComparison.Ordinal))
            return new(false, "JOURNAL_HEAD_MISMATCH", verified, previousHash);

        return new(true, null, verified, previousHash);
    }

    internal async Task<BrokerTaskJournalRecoveryState> ClassifyTaskJournalRecoveryAsync(
        string taskRunId,
        CancellationToken cancellationToken = default)
    {
        var verification = await VerifyTaskJournalChainAsync(taskRunId, cancellationToken);
        if (!verification.IsValid)
            return verification.ErrorCode == "JOURNAL_HEAD_NOT_FOUND"
                ? BrokerTaskJournalRecoveryState.NotFound
                : BrokerTaskJournalRecoveryState.Corrupt;

        await using var connection = await OpenConnectionAsync(cancellationToken);
        await using var transaction = connection.BeginTransaction(deferred: true);
        string state;
        await using (var task = connection.CreateCommand())
        {
            task.Transaction = transaction;
            task.CommandText = "SELECT state FROM broker_task_runs WHERE task_run_id = $task_run_id;";
            task.Parameters.AddWithValue("$task_run_id", taskRunId);
            var scalar = await task.ExecuteScalarAsync(cancellationToken);
            if (scalar is not string taskState)
                return BrokerTaskJournalRecoveryState.NotFound;
            state = taskState;
        }

        if (state is "Completed" or "Failed" or "Cancelled")
            return BrokerTaskJournalRecoveryState.VerifiedTerminal;

        var now = DateTimeOffset.UtcNow;
        var activeLeases = 0;
        await using (var lease = connection.CreateCommand())
        {
            lease.Transaction = transaction;
            lease.CommandText = """
                SELECT lease.expires_at_utc
                FROM broker_task_agents AS agent
                JOIN broker_task_agent_leases AS lease
                  ON lease.agent_id = agent.agent_id
                 AND lease.lease_epoch = agent.lease_epoch
                WHERE agent.task_run_id = $task_run_id
                  AND agent.state IN ('Active', 'Waiting')
                  AND lease.state = 'Active';
                """;
            lease.Parameters.AddWithValue("$task_run_id", taskRunId);
            await using var reader = await lease.ExecuteReaderAsync(cancellationToken);
            while (await reader.ReadAsync(cancellationToken))
            {
                try
                {
                    var expiry = DateTimeOffset.Parse(
                        reader.GetString(0), CultureInfo.InvariantCulture,
                        DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal);
                    if (expiry > now)
                        activeLeases++;
                }
                catch (FormatException)
                {
                    return BrokerTaskJournalRecoveryState.RecoveryRequired;
                }
            }
        }

        return activeLeases > 0
            ? BrokerTaskJournalRecoveryState.AwaitingHostProcessVerification
            : BrokerTaskJournalRecoveryState.RecoveryRequired;
    }
}
