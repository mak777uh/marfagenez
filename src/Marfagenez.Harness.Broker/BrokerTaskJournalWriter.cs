using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

/// <summary>
/// Trusted host-supplied identity for an ACP agent session. This type is internal:
/// harness JSON cannot choose its agent id or session-binding digest.
/// </summary>
internal sealed record BrokerTaskActorSession(
    string AgentId,
    string SessionBindingDigest,
    long LeaseEpoch = 0,
    string Role = "");

public sealed partial class BrokerIdempotencyLedger
{
    private sealed record TaskActorSnapshot(
        string TaskRunId,
        string AgentId,
        string Role,
        long LeaseEpoch,
        long CheckpointSequence,
        long JournalSequence,
        string PreviousHash);

    internal Task<BrokerLedgerResult> AppendTaskCheckpointAsync(
        BrokerWireRequest wireRequest,
        BrokerTaskActorSession actorSession,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(wireRequest);
        ArgumentNullException.ThrowIfNull(actorSession);
        if (!string.Equals(wireRequest.Operation, BrokerOperations.TaskCheckpointAppend, StringComparison.Ordinal))
            throw new ArgumentException("Request operation is not task.checkpoint.append.", nameof(wireRequest));
        if (string.IsNullOrWhiteSpace(actorSession.AgentId) ||
            actorSession.SessionBindingDigest.Length != 64 ||
            !actorSession.SessionBindingDigest.All(Uri.IsHexDigit))
            throw new ArgumentException("Trusted task actor session context is invalid.", nameof(actorSession));

        var checkpointElement = wireRequest.Arguments.GetProperty("checkpoint");
        var checkpointJson = Encoding.UTF8.GetBytes(checkpointElement.GetRawText());
        var validation = BrokerTaskJournalRules.ValidateCheckpoint(checkpointJson);
        if (!validation.IsValid || validation.Checkpoint is null || validation.CanonicalSha256 is null)
            throw new InvalidDataException($"Task checkpoint is invalid: {validation.ErrorCode ?? "UNKNOWN"}.");

        var checkpoint = validation.Checkpoint;
        var canonicalPayload = BrokerTaskJournalRules.SerializeCanonicalCheckpoint(checkpoint);
        var payloadDigest = validation.CanonicalSha256;
        TaskActorSnapshot? actorSnapshot = null;

        return ExecuteAuthorizedAsync(
            wireRequest,
            async (connection, transaction, token) =>
            {
                var snapshot = actorSnapshot ??
                    throw new InvalidOperationException("Task actor context was not authorized in this transaction.");
                var occurredAtUtc = checkpoint.CreatedAtUtc.ToUniversalTime()
                    .ToString("O", CultureInfo.InvariantCulture);
                var eventHash = ComputeTaskJournalEntryHash(
                    snapshot.TaskRunId,
                    snapshot.JournalSequence,
                    "CHECKPOINT",
                    snapshot.AgentId,
                    snapshot.LeaseEpoch,
                    snapshot.CheckpointSequence,
                    payloadDigest,
                    snapshot.PreviousHash,
                    occurredAtUtc);

                await using (var insert = connection.CreateCommand())
                {
                    insert.Transaction = transaction;
                    insert.CommandText = """
                        INSERT INTO broker_task_journal_entries
                            (task_run_id, sequence, record_type, actor_agent_id, lease_epoch,
                             checkpoint_sequence, canonical_payload, payload_digest,
                             previous_hash, event_hash, occurred_at_utc)
                        VALUES
                            ($task_run_id, $sequence, 'CHECKPOINT', $agent_id, $lease_epoch,
                             $checkpoint_sequence, $payload, $payload_digest,
                             $previous_hash, $event_hash, $occurred_at_utc);
                        """;
                    insert.Parameters.AddWithValue("$task_run_id", snapshot.TaskRunId);
                    insert.Parameters.AddWithValue("$sequence", snapshot.JournalSequence);
                    insert.Parameters.AddWithValue("$agent_id", snapshot.AgentId);
                    insert.Parameters.AddWithValue("$lease_epoch", snapshot.LeaseEpoch);
                    insert.Parameters.AddWithValue("$checkpoint_sequence", snapshot.CheckpointSequence);
                    insert.Parameters.AddWithValue("$payload", canonicalPayload);
                    insert.Parameters.AddWithValue("$payload_digest", payloadDigest);
                    insert.Parameters.AddWithValue("$previous_hash", snapshot.PreviousHash);
                    insert.Parameters.AddWithValue("$event_hash", eventHash);
                    insert.Parameters.AddWithValue("$occurred_at_utc", occurredAtUtc);
                    await insert.ExecuteNonQueryAsync(token);
                }

                await using (var advance = connection.CreateCommand())
                {
                    advance.Transaction = transaction;
                    advance.CommandText = """
                        UPDATE broker_task_journal_heads
                        SET next_sequence = $next_sequence, head_hash = $event_hash
                        WHERE task_run_id = $task_run_id
                          AND next_sequence = $current_sequence
                          AND head_hash = $previous_hash;
                        """;
                    advance.Parameters.AddWithValue("$next_sequence", checked(snapshot.JournalSequence + 1));
                    advance.Parameters.AddWithValue("$event_hash", eventHash);
                    advance.Parameters.AddWithValue("$task_run_id", snapshot.TaskRunId);
                    advance.Parameters.AddWithValue("$current_sequence", snapshot.JournalSequence);
                    advance.Parameters.AddWithValue("$previous_hash", snapshot.PreviousHash);
                    if (await advance.ExecuteNonQueryAsync(token) != 1)
                        throw new InvalidOperationException("Task journal head changed during checkpoint append.");
                }

                var quota = await ReadTaskCheckpointQuotaAsync(
                    connection, transaction, wireRequest, token);
                return JsonSerializer.Serialize(new
                {
                    schemaVersion = 1,
                    operationId = wireRequest.OperationId.ToString("D"),
                    bindingDigest = wireRequest.BindingDigest,
                    decision = "allowed",
                    operation = wireRequest.Operation,
                    reasonCode = "NONE",
                    result = new
                    {
                        accepted = true,
                        journalSequence = snapshot.JournalSequence,
                        checkpointSequence = snapshot.CheckpointSequence,
                        eventHash
                    },
                    quota = new
                    {
                        requestsRemaining = quota.RequestsRemaining,
                        bytesReadRemaining = quota.BytesReadRemaining,
                        artifactBytesRemaining = quota.ArtifactBytesRemaining,
                        artifactsRemaining = quota.ArtifactsRemaining
                    }
                });
            },
            cancellationToken,
            async (connection, transaction, isReplay, token) =>
            {
                actorSnapshot = await TryLoadTaskActorSnapshotAsync(
                    connection, transaction, wireRequest, actorSession, checkpoint, isReplay, token);
                return actorSnapshot is not null;
            });
    }

    private static async Task<BrokerQuotaSnapshot> ReadTaskCheckpointQuotaAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        BrokerWireRequest request,
        CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            SELECT maximum_requests - requests_used,
                   maximum_total_bytes - bytes_used
            FROM broker_run_capabilities
            WHERE run_id = $run_id AND operation = $operation;
            """;
        command.Parameters.AddWithValue("$run_id", request.RunId);
        command.Parameters.AddWithValue("$operation", request.Operation);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        if (!await reader.ReadAsync(cancellationToken))
            throw new InvalidOperationException("Task checkpoint capability quota disappeared during the transaction.");
        return new BrokerQuotaSnapshot(
            reader.GetInt64(0),
            reader.GetInt64(1),
            0,
            0);
    }

    private static async Task<TaskActorSnapshot?> TryLoadTaskActorSnapshotAsync(
        SqliteConnection connection,
        SqliteTransaction transaction,
        BrokerWireRequest request,
        BrokerTaskActorSession actorSession,
        BrokerTaskCheckpoint checkpoint,
        bool isReplay,
        CancellationToken cancellationToken)
    {
        string taskRunId;
        string taskState;
        await using (var task = connection.CreateCommand())
        {
            task.Transaction = transaction;
            task.CommandText = """
                SELECT task_run_id, state
                FROM broker_task_runs
                WHERE run_id = $run_id AND task_id = $task_id AND attempt = $attempt;
                """;
            task.Parameters.AddWithValue("$run_id", request.RunId);
            task.Parameters.AddWithValue("$task_id", request.TaskId);
            task.Parameters.AddWithValue("$attempt", request.Attempt);
            await using var reader = await task.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                return null;
            taskRunId = reader.GetString(0);
            taskState = reader.GetString(1);
        }

        if (taskState is not ("Active" or "Paused" or "Verifying" or "RecoveryRequired") ||
            !string.Equals(checkpoint.TaskRunId, taskRunId, StringComparison.Ordinal) ||
            !string.Equals(checkpoint.TaskId, request.TaskId, StringComparison.Ordinal) ||
            !string.Equals(checkpoint.RunId, request.RunId, StringComparison.Ordinal) ||
            checkpoint.Attempt != request.Attempt ||
            !string.Equals(checkpoint.AgentId, actorSession.AgentId, StringComparison.Ordinal))
            return null;

        string role;
        string agentState;
        long leaseEpoch;
        await using (var agent = connection.CreateCommand())
        {
            agent.Transaction = transaction;
            agent.CommandText = """
                SELECT role, state, lease_epoch
                FROM broker_task_agents
                WHERE agent_id = $agent_id AND task_run_id = $task_run_id;
                """;
            agent.Parameters.AddWithValue("$agent_id", actorSession.AgentId);
            agent.Parameters.AddWithValue("$task_run_id", taskRunId);
            await using var reader = await agent.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                return null;
            role = reader.GetString(0);
            agentState = reader.GetString(1);
            leaseEpoch = reader.GetInt64(2);
        }

        if (agentState is not ("Active" or "Waiting") ||
            !string.Equals(checkpoint.Role, role, StringComparison.Ordinal) ||
            checkpoint.AgentLeaseEpoch != leaseEpoch)
            return null;

        string expiresAtUtc;
        await using (var lease = connection.CreateCommand())
        {
            lease.Transaction = transaction;
            lease.CommandText = """
                SELECT expires_at_utc
                FROM broker_task_agent_leases
                WHERE agent_id = $agent_id AND lease_epoch = $lease_epoch
                  AND session_binding_digest = $session_digest AND state = 'Active';
                """;
            lease.Parameters.AddWithValue("$agent_id", actorSession.AgentId);
            lease.Parameters.AddWithValue("$lease_epoch", leaseEpoch);
            lease.Parameters.AddWithValue("$session_digest", actorSession.SessionBindingDigest);
            var scalar = await lease.ExecuteScalarAsync(cancellationToken);
            if (scalar is not string expiry)
                return null;
            expiresAtUtc = expiry;
        }

        var expiryTime = DateTimeOffset.Parse(
            expiresAtUtc, CultureInfo.InvariantCulture,
            DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal);
        if (expiryTime <= DateTimeOffset.UtcNow)
            return null;

        long expectedCheckpointSequence;
        await using (var sequence = connection.CreateCommand())
        {
            sequence.Transaction = transaction;
            sequence.CommandText = """
                SELECT COALESCE(MAX(checkpoint_sequence), 0)
                FROM (
                    SELECT checkpoint_sequence FROM broker_task_checkpoints
                    WHERE task_run_id = $task_run_id AND agent_id = $agent_id
                    UNION ALL
                    SELECT checkpoint_sequence FROM broker_task_journal_entries
                    WHERE task_run_id = $task_run_id AND actor_agent_id = $agent_id
                      AND record_type = 'CHECKPOINT'
                );
                """;
            sequence.Parameters.AddWithValue("$task_run_id", taskRunId);
            sequence.Parameters.AddWithValue("$agent_id", actorSession.AgentId);
            expectedCheckpointSequence = checked(Convert.ToInt64(
                await sequence.ExecuteScalarAsync(cancellationToken), CultureInfo.InvariantCulture) + 1);
        }

        if (!isReplay && checkpoint.CheckpointSequence != expectedCheckpointSequence)
            return null;

        long journalSequence;
        string previousHash;
        await using (var head = connection.CreateCommand())
        {
            head.Transaction = transaction;
            head.CommandText = """
                SELECT next_sequence, head_hash
                FROM broker_task_journal_heads
                WHERE task_run_id = $task_run_id;
                """;
            head.Parameters.AddWithValue("$task_run_id", taskRunId);
            await using var reader = await head.ExecuteReaderAsync(cancellationToken);
            if (!await reader.ReadAsync(cancellationToken))
                return null;
            journalSequence = reader.GetInt64(0);
            previousHash = reader.GetString(1);
        }

        return new TaskActorSnapshot(
            taskRunId, actorSession.AgentId, role, leaseEpoch,
            expectedCheckpointSequence, journalSequence, previousHash);
    }

    internal static string ComputeTaskJournalEntryHash(
        string taskRunId,
        long sequence,
        string recordType,
        string? actorAgentId,
        long? leaseEpoch,
        long? checkpointSequence,
        string payloadDigest,
        string previousHash,
        string occurredAtUtc)
    {
        using var stream = new MemoryStream();
        stream.Write(StrictUtf8.GetBytes("marfagenez.task-journal.entry.v1\0"));
        WriteStringField(stream, 1, taskRunId);
        WriteInt64Field(stream, 2, sequence);
        WriteStringField(stream, 3, recordType);
        WriteNullableStringField(stream, 4, actorAgentId);
        WriteNullableInt64Field(stream, 5, leaseEpoch);
        WriteNullableInt64Field(stream, 6, checkpointSequence);
        WriteStringField(stream, 7, payloadDigest);
        WriteStringField(stream, 8, previousHash);
        WriteStringField(stream, 9, NormalizeLegacyTimestamp(occurredAtUtc));
        return Convert.ToHexStringLower(SHA256.HashData(stream.ToArray()));
    }

    private static void WriteNullableInt64Field(Stream stream, ushort tag, long? value)
    {
        if (value is null)
        {
            WriteField(stream, tag, null);
            return;
        }
        Span<byte> bytes = stackalloc byte[8];
        System.Buffers.Binary.BinaryPrimitives.WriteInt64BigEndian(bytes, value.Value);
        WriteField(stream, tag, bytes.ToArray());
    }
}
