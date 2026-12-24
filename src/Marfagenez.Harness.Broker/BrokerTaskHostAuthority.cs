using System.Data;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

internal sealed record BrokerTaskRunDescriptor(
    string TaskRunId, string RunId, string TaskId, int Attempt, string BindingDigest,
    BrokerTaskDescription? Description, string? DescriptionDigest, bool CanDescribe, string MainAgentId);

internal sealed record BrokerTaskAgentDescriptor(
    string TaskRunId, string AgentId, string Role, string? ParentAgentId, long LeaseEpoch);

public sealed partial class BrokerIdempotencyLedger
{
    internal async Task<BrokerTaskRunDescriptor> CreateTaskRunAsync(
        string runId,
        string taskRunId,
        string mainAgentId,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(runId) || !IsOpaqueId(taskRunId) || !IsOpaqueId(mainAgentId))
            throw new ArgumentException("Task run, run and main agent identifiers must be valid opaque IDs.");

        await using var connection = await OpenConnectionAsync(cancellationToken).ConfigureAwait(false);
        await using var transaction = connection.BeginTransaction(deferred: false);
        var now = DateTimeOffset.UtcNow;
        var nowText = now.ToString("O", CultureInfo.InvariantCulture);
        string taskId;
        int attempt;
        DateTimeOffset runExpiry;
        string bindingDigest;
        string? descriptionJson = null;
        string? descriptionDigest = null;
        bool canDescribe;
        await using (var run = connection.CreateCommand())
        {
            run.Transaction = transaction;
            run.CommandText = """
                SELECT run.task_id, run.attempt, run.expires_at_utc, run.binding_digest,
                       description.description_json, description.description_digest,
                       EXISTS (
                           SELECT 1 FROM broker_run_capabilities AS capability
                           WHERE capability.run_id = run.run_id AND capability.capability = $task_describe
                       )
                FROM broker_runs AS run
                LEFT JOIN broker_task_descriptions AS description ON description.run_id = run.run_id
                WHERE run.run_id = $run AND run.status = 'Active' AND run.revoked = 0;
                """;
            run.Parameters.AddWithValue("$run", runId);
            run.Parameters.AddWithValue("$task_describe", BrokerOperations.TaskDescribe);
            await using var reader = await run.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            if (!await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                throw new InvalidOperationException("Task creation requires an active, non-revoked broker run.");
            taskId = reader.GetString(0);
            attempt = reader.GetInt32(1);
            runExpiry = DateTimeOffset.Parse(reader.GetString(2), CultureInfo.InvariantCulture);
            bindingDigest = reader.GetString(3);
            if (!reader.IsDBNull(4))
            {
                descriptionJson = reader.GetString(4);
                descriptionDigest = reader.GetString(5);
            }
            canDescribe = reader.GetInt64(6) != 0;
        }
        if (runExpiry <= now)
            throw new InvalidOperationException("Broker run authority expired before task creation.");
        await EnsureTaskCheckpointCapabilityAsync(connection, transaction, runId, cancellationToken).ConfigureAwait(false);

        await using (var insertTask = connection.CreateCommand())
        {
            insertTask.Transaction = transaction;
            insertTask.CommandText = "INSERT INTO broker_task_runs (task_run_id, run_id, task_id, attempt, state, revision, created_at_utc, updated_at_utc) VALUES ($task_run, $run, $task, $attempt, 'Created', 0, $now, $now);";
            insertTask.Parameters.AddWithValue("$task_run", taskRunId);
            insertTask.Parameters.AddWithValue("$run", runId);
            insertTask.Parameters.AddWithValue("$task", taskId);
            insertTask.Parameters.AddWithValue("$attempt", attempt);
            insertTask.Parameters.AddWithValue("$now", nowText);
            await insertTask.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false);
        }
        await using (var insertMain = connection.CreateCommand())
        {
            insertMain.Transaction = transaction;
            insertMain.CommandText = "INSERT INTO broker_task_agents (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc) VALUES ($agent, $task_run, 'Main', NULL, 'Registered', 1, $now, $now);";
            insertMain.Parameters.AddWithValue("$agent", mainAgentId);
            insertMain.Parameters.AddWithValue("$task_run", taskRunId);
            insertMain.Parameters.AddWithValue("$now", nowText);
            await insertMain.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false);
        }

        var baselineHash = ComputeEmptyLegacyBaselineHash(taskRunId);
        await using (var insertHead = connection.CreateCommand())
        {
            insertHead.Transaction = transaction;
            insertHead.CommandText = "INSERT INTO broker_task_journal_heads (task_run_id, next_sequence, head_hash, legacy_baseline_hash, legacy_event_count, legacy_checkpoint_count, migration_version) VALUES ($task_run, 1, $baseline, $baseline, 0, 0, 2);";
            insertHead.Parameters.AddWithValue("$task_run", taskRunId);
            insertHead.Parameters.AddWithValue("$baseline", baselineHash);
            await insertHead.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false);
        }

        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "TASK_CREATED", null, null,
            new { schemaVersion = 1, eventType = "TASK_CREATED", taskRunId, runId, taskId, attempt, state = "Created", occurredAtUtc = nowText }, now, cancellationToken).ConfigureAwait(false);
        await TransitionTaskRunAsync(connection, transaction, taskRunId, "Created", "Planned", 1, now, cancellationToken).ConfigureAwait(false);
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "AGENT_REGISTERED", null, null,
            new { schemaVersion = 1, eventType = "AGENT_REGISTERED", agentId = mainAgentId, role = "Main", parentAgentId = (string?)null, state = "Registered", occurredAtUtc = nowText }, now, cancellationToken).ConfigureAwait(false);
        await TransitionTaskRunAsync(connection, transaction, taskRunId, "Planned", "Active", 2, now, cancellationToken).ConfigureAwait(false);
        await TransitionTaskAgentAsync(connection, transaction, taskRunId, mainAgentId, "Registered", "Ready", now, cancellationToken).ConfigureAwait(false);
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "AGENT_STATE_CHANGED", null, null,
            new { schemaVersion = 1, eventType = "AGENT_STATE_CHANGED", agentId = mainAgentId, priorState = "Registered", nextState = "Ready", occurredAtUtc = nowText }, now, cancellationToken).ConfigureAwait(false);
        await transaction.CommitAsync(cancellationToken).ConfigureAwait(false);
        var description = descriptionJson is null
            ? null
            : BrokerTaskDescriptionCodec.Deserialize(descriptionJson, descriptionDigest!);
        return new BrokerTaskRunDescriptor(
            taskRunId, runId, taskId, attempt, bindingDigest, description, descriptionDigest, canDescribe, mainAgentId);
    }

    internal async Task<BrokerTaskAgentDescriptor> RegisterTaskAgentAsync(
        string taskRunId, string agentId, string role, string parentAgentId,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(taskRunId) || !IsOpaqueId(agentId) || !IsOpaqueId(parentAgentId) ||
            role is not ("Planner" or "Implementer" or "Reviewer" or "Researcher"))
            throw new ArgumentException("Task worker identity or role is invalid.");

        await using var connection = await OpenConnectionAsync(cancellationToken).ConfigureAwait(false);
        await using var transaction = connection.BeginTransaction(deferred: false);
        var now = DateTimeOffset.UtcNow;
        var nowText = now.ToString("O", CultureInfo.InvariantCulture);
        string runId;
        string runExpiryText;
        await using (var task = connection.CreateCommand())
        {
            task.Transaction = transaction;
            task.CommandText = "SELECT task.run_id, run.expires_at_utc FROM broker_task_runs AS task JOIN broker_runs AS run ON run.run_id = task.run_id WHERE task.task_run_id = $task_run AND task.state = 'Active' AND run.status = 'Active' AND run.revoked = 0;";
            task.Parameters.AddWithValue("$task_run", taskRunId);
            await using var reader = await task.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            if (!await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                throw new InvalidOperationException("Worker registration requires an active task and broker run.");
            runId = reader.GetString(0);
            runExpiryText = reader.GetString(1);
        }
        if (DateTimeOffset.Parse(runExpiryText, CultureInfo.InvariantCulture) <= now)
            throw new InvalidOperationException("Broker run authority expired before worker registration.");
        await EnsureTaskCheckpointCapabilityAsync(connection, transaction, runId, cancellationToken).ConfigureAwait(false);
        await using (var roleCheck = connection.CreateCommand())
        {
            roleCheck.Transaction = transaction;
            roleCheck.CommandText = "SELECT COUNT(*) FROM broker_task_agents WHERE task_run_id = $task_run AND role = $role;";
            roleCheck.Parameters.AddWithValue("$task_run", taskRunId);
            roleCheck.Parameters.AddWithValue("$role", role);
            if (Convert.ToInt32(await roleCheck.ExecuteScalarAsync(cancellationToken).ConfigureAwait(false), CultureInfo.InvariantCulture) != 0)
                throw new InvalidOperationException($"Worker role {role} is already registered for this task run.");
        }
        await using (var insert = connection.CreateCommand())
        {
            insert.Transaction = transaction;
            insert.CommandText = "INSERT INTO broker_task_agents (agent_id, task_run_id, role, parent_agent_id, state, lease_epoch, created_at_utc, updated_at_utc) VALUES ($agent, $task_run, $role, $parent, 'Registered', 1, $now, $now);";
            insert.Parameters.AddWithValue("$agent", agentId);
            insert.Parameters.AddWithValue("$task_run", taskRunId);
            insert.Parameters.AddWithValue("$role", role);
            insert.Parameters.AddWithValue("$parent", parentAgentId);
            insert.Parameters.AddWithValue("$now", nowText);
            await insert.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false);
        }
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "AGENT_REGISTERED", null, null,
            new { schemaVersion = 1, eventType = "AGENT_REGISTERED", agentId, role, parentAgentId, state = "Registered", occurredAtUtc = nowText }, now, cancellationToken).ConfigureAwait(false);
        await TransitionTaskAgentAsync(connection, transaction, taskRunId, agentId, "Registered", "Ready", now, cancellationToken).ConfigureAwait(false);
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "AGENT_STATE_CHANGED", null, null,
            new { schemaVersion = 1, eventType = "AGENT_STATE_CHANGED", agentId, priorState = "Registered", nextState = "Ready", occurredAtUtc = nowText }, now, cancellationToken).ConfigureAwait(false);
        await transaction.CommitAsync(cancellationToken).ConfigureAwait(false);
        return new BrokerTaskAgentDescriptor(taskRunId, agentId, role, parentAgentId, 1);
    }

    internal async Task<BrokerTaskActorSession> IssueTaskAgentSessionAsync(
        string taskRunId, string agentId, int processId, DateTimeOffset processStartedAtUtc,
        string nativeSessionId, string hostInstanceId,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(taskRunId) || !IsOpaqueId(agentId) || processId <= 0 ||
            string.IsNullOrWhiteSpace(nativeSessionId) || nativeSessionId.Length > 1024 ||
            !IsOpaqueId(hostInstanceId))
            throw new ArgumentException("Native process/session binding is invalid.");
        var now = DateTimeOffset.UtcNow;
        processStartedAtUtc = processStartedAtUtc.ToUniversalTime();
        if (processStartedAtUtc < new DateTimeOffset(2000, 1, 1, 0, 0, 0, TimeSpan.Zero) || processStartedAtUtc > now.AddMinutes(1))
            throw new ArgumentException("Process start time cannot be in the future.", nameof(processStartedAtUtc));

        await using var connection = await OpenConnectionAsync(cancellationToken).ConfigureAwait(false);
        await using var transaction = connection.BeginTransaction(deferred: false);
        string runId;
        string runExpiryText;
        long leaseEpoch;
        await using (var command = connection.CreateCommand())
        {
            command.Transaction = transaction;
            command.CommandText = "SELECT task.run_id, task.state, agent.state, agent.lease_epoch, run.expires_at_utc FROM broker_task_runs AS task JOIN broker_task_agents AS agent ON agent.task_run_id = task.task_run_id JOIN broker_runs AS run ON run.run_id = task.run_id WHERE task.task_run_id = $task_run AND agent.agent_id = $agent AND run.status = 'Active' AND run.revoked = 0;";
            command.Parameters.AddWithValue("$task_run", taskRunId);
            command.Parameters.AddWithValue("$agent", agentId);
            await using var reader = await command.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            if (!await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                throw new InvalidOperationException("Agent session issuance requires an active broker run and registered task agent.");
            runId = reader.GetString(0);
            if (!string.Equals(reader.GetString(1), "Active", StringComparison.Ordinal) ||
                !string.Equals(reader.GetString(2), "Ready", StringComparison.Ordinal))
                throw new InvalidOperationException("Task run must be Active and agent must be Ready before lease issuance.");
            leaseEpoch = reader.GetInt64(3);
            runExpiryText = reader.GetString(4);
        }
        var runExpiry = DateTimeOffset.Parse(runExpiryText, CultureInfo.InvariantCulture);
        if (runExpiry <= now)
            throw new InvalidOperationException("Broker run authority expired before agent session issuance.");
        await EnsureTaskCheckpointCapabilityAsync(connection, transaction, runId, cancellationToken).ConfigureAwait(false);

        var nativeSessionDigest = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(nativeSessionId)));
        var nonce = RandomNumberGenerator.GetBytes(32);
        var bindingMaterial = JsonSerializer.SerializeToUtf8Bytes(new
        {
            domain = "marfagenez.task-agent-session.v1",
            taskRunId,
            agentId,
            processId,
            processStartedAtUtc = processStartedAtUtc.ToString("O", CultureInfo.InvariantCulture),
            nativeSessionDigest,
            hostInstanceId,
            nonce = Convert.ToHexStringLower(nonce)
        });
        var sessionBindingDigest = Convert.ToHexStringLower(SHA256.HashData(bindingMaterial));
        var issuedAtText = now.ToString("O", CultureInfo.InvariantCulture);

        await using (var insert = connection.CreateCommand())
        {
            insert.Transaction = transaction;
            insert.CommandText = "INSERT INTO broker_task_agent_leases (agent_id, lease_epoch, session_binding_digest, issued_at_utc, expires_at_utc, state) VALUES ($agent, $epoch, $digest, $issued, $expires, 'Active');";
            insert.Parameters.AddWithValue("$agent", agentId);
            insert.Parameters.AddWithValue("$epoch", leaseEpoch);
            insert.Parameters.AddWithValue("$digest", sessionBindingDigest);
            insert.Parameters.AddWithValue("$issued", issuedAtText);
            insert.Parameters.AddWithValue("$expires", runExpiry.ToString("O", CultureInfo.InvariantCulture));
            await insert.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false);
        }
        await TransitionTaskAgentAsync(connection, transaction, taskRunId, agentId, "Ready", "Active", now, cancellationToken).ConfigureAwait(false);
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "LEASE_ISSUED", agentId, leaseEpoch,
            new { schemaVersion = 1, eventType = "LEASE_ISSUED", agentId, leaseEpoch, processId, processStartedAtUtc = processStartedAtUtc.ToString("O", CultureInfo.InvariantCulture), nativeSessionDigest, hostInstanceId, expiresAtUtc = runExpiry.ToString("O", CultureInfo.InvariantCulture), occurredAtUtc = issuedAtText }, now, cancellationToken).ConfigureAwait(false);
        await transaction.CommitAsync(cancellationToken).ConfigureAwait(false);
        return new BrokerTaskActorSession(agentId, sessionBindingDigest, leaseEpoch);
    }

    internal async Task<bool> RevokeTaskAgentSessionAsync(
        string taskRunId, BrokerTaskActorSession actorSession,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(actorSession);
        if (!IsOpaqueId(taskRunId) || !IsOpaqueId(actorSession.AgentId) || actorSession.LeaseEpoch < 1 ||
            actorSession.SessionBindingDigest.Length != 64 || !actorSession.SessionBindingDigest.All(Uri.IsHexDigit))
            throw new ArgumentException("Trusted task actor session context is invalid.", nameof(actorSession));

        await using var connection = await OpenConnectionAsync(cancellationToken).ConfigureAwait(false);
        await using var transaction = connection.BeginTransaction(deferred: false);
        string priorState;
        await using (var lookup = connection.CreateCommand())
        {
            lookup.Transaction = transaction;
            lookup.CommandText = "SELECT agent.state FROM broker_task_agents AS agent JOIN broker_task_agent_leases AS lease ON lease.agent_id = agent.agent_id AND lease.lease_epoch = agent.lease_epoch WHERE agent.task_run_id = $task_run AND agent.agent_id = $agent AND agent.lease_epoch = $epoch AND lease.lease_epoch = $epoch AND lease.session_binding_digest = $digest AND lease.state = 'Active';";
            lookup.Parameters.AddWithValue("$task_run", taskRunId);
            lookup.Parameters.AddWithValue("$agent", actorSession.AgentId);
            lookup.Parameters.AddWithValue("$epoch", actorSession.LeaseEpoch);
            lookup.Parameters.AddWithValue("$digest", actorSession.SessionBindingDigest);
            priorState = (string?)await lookup.ExecuteScalarAsync(cancellationToken).ConfigureAwait(false) ?? string.Empty;
        }
        if (string.IsNullOrEmpty(priorState))
        {
            await transaction.RollbackAsync(cancellationToken).ConfigureAwait(false);
            return false;
        }
        if (priorState is not ("Active" or "Waiting"))
            throw new InvalidOperationException("Active task lease is attached to an unexpected agent state.");
        var now = DateTimeOffset.UtcNow;
        var nowText = now.ToString("O", CultureInfo.InvariantCulture);
        await using (var revoke = connection.CreateCommand())
        {
            revoke.Transaction = transaction;
            revoke.CommandText = "UPDATE broker_task_agent_leases SET state = 'Revoked' WHERE agent_id = $agent AND lease_epoch = $epoch AND session_binding_digest = $digest AND state = 'Active';";
            revoke.Parameters.AddWithValue("$agent", actorSession.AgentId);
            revoke.Parameters.AddWithValue("$epoch", actorSession.LeaseEpoch);
            revoke.Parameters.AddWithValue("$digest", actorSession.SessionBindingDigest);
            if (await revoke.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false) != 1)
                throw new InvalidOperationException("Task agent lease changed during revocation.");
        }
        await TransitionTaskAgentAsync(connection, transaction, taskRunId, actorSession.AgentId, priorState, "LeaseExpired", now, cancellationToken).ConfigureAwait(false);
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "LEASE_REVOKED", actorSession.AgentId, actorSession.LeaseEpoch,
            new { schemaVersion = 1, eventType = "LEASE_REVOKED", agentId = actorSession.AgentId, leaseEpoch = actorSession.LeaseEpoch, priorState, nextState = "LeaseExpired", occurredAtUtc = nowText }, now, cancellationToken).ConfigureAwait(false);
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "AGENT_STATE_CHANGED", actorSession.AgentId, actorSession.LeaseEpoch,
            new { schemaVersion = 1, eventType = "AGENT_STATE_CHANGED", agentId = actorSession.AgentId, priorState, nextState = "LeaseExpired", occurredAtUtc = nowText }, now, cancellationToken).ConfigureAwait(false);
        await transaction.CommitAsync(cancellationToken).ConfigureAwait(false);
        return true;
    }

    private static async Task EnsureTaskCheckpointCapabilityAsync(
        SqliteConnection connection, SqliteTransaction transaction, string runId, CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = "SELECT 1 FROM broker_run_capabilities WHERE run_id = $run AND operation = $operation;";
        command.Parameters.AddWithValue("$run", runId);
        command.Parameters.AddWithValue("$operation", BrokerOperations.TaskCheckpointAppend);
        if (await command.ExecuteScalarAsync(cancellationToken).ConfigureAwait(false) is null)
            throw new InvalidOperationException("Task run requires the task.checkpoint.append capability.");
    }

    private static async Task TransitionTaskRunAsync(
        SqliteConnection connection, SqliteTransaction transaction, string taskRunId,
        string priorState, string nextState, long revision, DateTimeOffset now, CancellationToken cancellationToken)
    {
        var nowText = now.ToString("O", CultureInfo.InvariantCulture);
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = "UPDATE broker_task_runs SET state = $next, revision = $revision, updated_at_utc = $now WHERE task_run_id = $task_run AND state = $prior AND revision = $prior_revision;";
        command.Parameters.AddWithValue("$next", nextState);
        command.Parameters.AddWithValue("$revision", revision);
        command.Parameters.AddWithValue("$now", nowText);
        command.Parameters.AddWithValue("$task_run", taskRunId);
        command.Parameters.AddWithValue("$prior", priorState);
        command.Parameters.AddWithValue("$prior_revision", revision - 1);
        if (await command.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false) != 1)
            throw new InvalidOperationException("Task run state changed during host operation.");
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "TASK_STATE_CHANGED", null, null,
            new { schemaVersion = 1, eventType = "TASK_STATE_CHANGED", priorState, nextState, revision, occurredAtUtc = nowText }, now, cancellationToken).ConfigureAwait(false);
    }

    private static async Task TransitionTaskAgentAsync(
        SqliteConnection connection, SqliteTransaction transaction, string taskRunId, string agentId,
        string priorState, string nextState, DateTimeOffset now, CancellationToken cancellationToken)
    {
        await using var command = connection.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = "UPDATE broker_task_agents SET state = $next, updated_at_utc = $now WHERE task_run_id = $task_run AND agent_id = $agent AND state = $prior;";
        command.Parameters.AddWithValue("$next", nextState);
        command.Parameters.AddWithValue("$now", now.ToString("O", CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$task_run", taskRunId);
        command.Parameters.AddWithValue("$agent", agentId);
        command.Parameters.AddWithValue("$prior", priorState);
        if (await command.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false) != 1)
            throw new InvalidOperationException("Task agent state changed during host operation.");
    }

    private static async Task AppendTaskEventRecordAsync(
        SqliteConnection connection, SqliteTransaction transaction, string taskRunId,
        string eventType, string? actorAgentId, long? leaseEpoch, object payload,
        DateTimeOffset occurredAtUtc, CancellationToken cancellationToken)
    {
        long sequence;
        string previousHash;
        await using (var head = connection.CreateCommand())
        {
            head.Transaction = transaction;
            head.CommandText = "SELECT next_sequence, head_hash FROM broker_task_journal_heads WHERE task_run_id = $task_run;";
            head.Parameters.AddWithValue("$task_run", taskRunId);
            await using var reader = await head.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            if (!await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                throw new InvalidOperationException("Task journal head is missing for a registered task run.");
            sequence = reader.GetInt64(0);
            previousHash = reader.GetString(1);
        }
        var canonicalPayload = JsonSerializer.SerializeToUtf8Bytes(payload);
        if (canonicalPayload.Length > 65_536)
            throw new InvalidDataException("Task event payload exceeds the 64 KiB journal bound.");
        var payloadDigest = Convert.ToHexStringLower(SHA256.HashData(canonicalPayload));
        var occurredText = occurredAtUtc.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture);
        var eventHash = ComputeTaskJournalEntryHash(
            taskRunId, sequence, "TASK_EVENT", actorAgentId, leaseEpoch, null,
            payloadDigest, previousHash, occurredText);
        await using (var insert = connection.CreateCommand())
        {
            insert.Transaction = transaction;
            insert.CommandText = "INSERT INTO broker_task_journal_entries (task_run_id, sequence, record_type, actor_agent_id, lease_epoch, checkpoint_sequence, canonical_payload, payload_digest, previous_hash, event_hash, occurred_at_utc) VALUES ($task_run, $sequence, 'TASK_EVENT', $actor, $lease_epoch, NULL, $payload, $payload_digest, $previous_hash, $event_hash, $occurred);";
            insert.Parameters.AddWithValue("$task_run", taskRunId);
            insert.Parameters.AddWithValue("$sequence", sequence);
            insert.Parameters.AddWithValue("$actor", actorAgentId is null ? DBNull.Value : actorAgentId);
            insert.Parameters.AddWithValue("$lease_epoch", leaseEpoch is null ? DBNull.Value : leaseEpoch.Value);
            insert.Parameters.AddWithValue("$payload", canonicalPayload);
            insert.Parameters.AddWithValue("$payload_digest", payloadDigest);
            insert.Parameters.AddWithValue("$previous_hash", previousHash);
            insert.Parameters.AddWithValue("$event_hash", eventHash);
            insert.Parameters.AddWithValue("$occurred", occurredText);
            await insert.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false);
        }
        await using (var advance = connection.CreateCommand())
        {
            advance.Transaction = transaction;
            advance.CommandText = "UPDATE broker_task_journal_heads SET next_sequence = $next, head_hash = $event_hash WHERE task_run_id = $task_run AND next_sequence = $current AND head_hash = $previous;";
            advance.Parameters.AddWithValue("$next", checked(sequence + 1));
            advance.Parameters.AddWithValue("$event_hash", eventHash);
            advance.Parameters.AddWithValue("$task_run", taskRunId);
            advance.Parameters.AddWithValue("$current", sequence);
            advance.Parameters.AddWithValue("$previous", previousHash);
            if (await advance.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false) != 1)
                throw new InvalidOperationException("Task journal head changed during lifecycle event append.");
        }
    }
}
