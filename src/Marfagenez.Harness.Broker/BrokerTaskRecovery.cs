using System.Globalization;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

public sealed partial class BrokerIdempotencyLedger
{
    private sealed record ActiveTaskLease(
        string AgentId,
        string AgentState,
        long LeaseEpoch,
        string SessionBindingDigest);

    /// <summary>
    /// Public host-startup entry point for conservative recovery. It never resumes
    /// an existing process or reissues an actor lease: every non-terminal task is
    /// quarantined until a separately designed, evidence-backed recovery protocol exists.
    /// </summary>
    public async Task QuarantineTaskRunAfterHostRestartAsync(
        string taskRunId,
        CancellationToken cancellationToken = default)
    {
        var state = await QuarantineTaskRunForRecoveryAsync(
            taskRunId, "HOST_RESTART", cancellationToken).ConfigureAwait(false);
        if (state == BrokerTaskJournalRecoveryState.Corrupt)
            throw new InvalidDataException("Task journal is corrupt; host restart recovery remains fail-closed.");
        if (state == BrokerTaskJournalRecoveryState.NotFound)
            throw new KeyNotFoundException("Task run does not exist in the broker journal.");
        if (state is not (BrokerTaskJournalRecoveryState.RecoveryRequired or BrokerTaskJournalRecoveryState.VerifiedTerminal))
            throw new InvalidOperationException("Host restart did not reach a safe recovery disposition.");
    }

    /// <summary>
    /// Quarantines a task after a host restart when the new host cannot prove the
    /// previous process/job/session identity. It preserves checkpoints, revokes
    /// every active lease and atomically moves the task to RecoveryRequired.
    /// This method never resumes or reissues a lease.
    /// </summary>
    internal async Task<BrokerTaskJournalRecoveryState> QuarantineTaskRunForRecoveryAsync(
        string taskRunId,
        string recoveryReason,
        CancellationToken cancellationToken = default)
    {
        if (!IsOpaqueId(taskRunId) ||
            recoveryReason is not ("HOST_RESTART" or "HOST_PROCESS_IDENTITY_UNAVAILABLE" or
                "JOB_OBJECT_IDENTITY_UNAVAILABLE" or "IPC_ENDPOINT_UNAVAILABLE"))
            throw new ArgumentException("Task recovery identity or reason is invalid.");

        var verification = await VerifyTaskJournalChainAsync(taskRunId, cancellationToken)
            .ConfigureAwait(false);
        if (!verification.IsValid)
            return verification.ErrorCode == "JOURNAL_HEAD_NOT_FOUND"
                ? BrokerTaskJournalRecoveryState.NotFound
                : BrokerTaskJournalRecoveryState.Corrupt;
        if (verification.VerifiedHeadHash is null)
            return BrokerTaskJournalRecoveryState.Corrupt;

        await using var connection = await OpenConnectionAsync(cancellationToken).ConfigureAwait(false);
        await using var transaction = connection.BeginTransaction(deferred: false);
        string taskState;
        long revision;
        await using (var task = connection.CreateCommand())
        {
            task.Transaction = transaction;
            task.CommandText = "SELECT state, revision FROM broker_task_runs WHERE task_run_id = $task_run;";
            task.Parameters.AddWithValue("$task_run", taskRunId);
            await using var reader = await task.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            if (!await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                return BrokerTaskJournalRecoveryState.NotFound;
            taskState = reader.GetString(0);
            revision = reader.GetInt64(1);
        }

        if (taskState is "Completed" or "Failed" or "Cancelled")
            return BrokerTaskJournalRecoveryState.VerifiedTerminal;
        if (taskState == "RecoveryRequired")
            return BrokerTaskJournalRecoveryState.RecoveryRequired;
        if (taskState is not ("Active" or "Paused" or "Verifying"))
            throw new InvalidOperationException("Only a non-terminal task can be quarantined for host recovery.");

        await using (var head = connection.CreateCommand())
        {
            head.Transaction = transaction;
            head.CommandText = "SELECT head_hash FROM broker_task_journal_heads WHERE task_run_id = $task_run;";
            head.Parameters.AddWithValue("$task_run", taskRunId);
            var currentHead = (string?)await head.ExecuteScalarAsync(cancellationToken).ConfigureAwait(false);
            if (!string.Equals(currentHead, verification.VerifiedHeadHash, StringComparison.Ordinal))
                throw new InvalidOperationException("Task journal changed during recovery verification; retry classification.");
        }

        var activeLeases = new List<ActiveTaskLease>();
        await using (var leases = connection.CreateCommand())
        {
            leases.Transaction = transaction;
            leases.CommandText = """
                SELECT agent.agent_id, agent.state, agent.lease_epoch, lease.session_binding_digest
                FROM broker_task_agents AS agent
                JOIN broker_task_agent_leases AS lease
                  ON lease.agent_id = agent.agent_id
                 AND lease.lease_epoch = agent.lease_epoch
                WHERE agent.task_run_id = $task_run AND lease.state = 'Active'
                ORDER BY agent.agent_id;
                """;
            leases.Parameters.AddWithValue("$task_run", taskRunId);
            await using var reader = await leases.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            while (await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                activeLeases.Add(new ActiveTaskLease(
                    reader.GetString(0), reader.GetString(1), reader.GetInt64(2), reader.GetString(3)));
        }

        var now = DateTimeOffset.UtcNow;
        var nowText = now.ToString("O", CultureInfo.InvariantCulture);
        foreach (var lease in activeLeases)
        {
            if (lease.AgentState is not ("Active" or "Waiting"))
                throw new InvalidDataException("An active task lease is attached to a non-active agent state.");

            await using (var revoke = connection.CreateCommand())
            {
                revoke.Transaction = transaction;
                revoke.CommandText = """
                    UPDATE broker_task_agent_leases SET state = 'Revoked'
                    WHERE agent_id = $agent AND lease_epoch = $epoch
                      AND session_binding_digest = $digest AND state = 'Active';
                    """;
                revoke.Parameters.AddWithValue("$agent", lease.AgentId);
                revoke.Parameters.AddWithValue("$epoch", lease.LeaseEpoch);
                revoke.Parameters.AddWithValue("$digest", lease.SessionBindingDigest);
                if (await revoke.ExecuteNonQueryAsync(cancellationToken).ConfigureAwait(false) != 1)
                    throw new InvalidOperationException("Task lease changed during recovery quarantine.");
            }

            await TransitionTaskAgentAsync(connection, transaction, taskRunId,
                lease.AgentId, lease.AgentState, "LeaseExpired", now, cancellationToken).ConfigureAwait(false);
            await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "LEASE_REVOKED",
                lease.AgentId, lease.LeaseEpoch,
                new
                {
                    schemaVersion = 1,
                    eventType = "LEASE_REVOKED",
                    agentId = lease.AgentId,
                    leaseEpoch = lease.LeaseEpoch,
                    priorState = lease.AgentState,
                    nextState = "LeaseExpired",
                    reason = recoveryReason,
                    occurredAtUtc = nowText
                }, now, cancellationToken).ConfigureAwait(false);
            await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "AGENT_STATE_CHANGED",
                lease.AgentId, lease.LeaseEpoch,
                new
                {
                    schemaVersion = 1,
                    eventType = "AGENT_STATE_CHANGED",
                    agentId = lease.AgentId,
                    priorState = lease.AgentState,
                    nextState = "LeaseExpired",
                    reason = recoveryReason,
                    occurredAtUtc = nowText
                }, now, cancellationToken).ConfigureAwait(false);
        }

        await TransitionTaskRunAsync(connection, transaction, taskRunId,
            taskState, "RecoveryRequired", revision + 1, now, cancellationToken).ConfigureAwait(false);
        await AppendTaskEventRecordAsync(connection, transaction, taskRunId, "TASK_RECOVERY_REQUIRED",
            null, null,
            new
            {
                schemaVersion = 1,
                eventType = "TASK_RECOVERY_REQUIRED",
                taskRunId,
                reason = recoveryReason,
                revokedLeaseCount = activeLeases.Count,
                checkpointsPreserved = true,
                automaticResume = false,
                occurredAtUtc = nowText
            }, now, cancellationToken).ConfigureAwait(false);

        await transaction.CommitAsync(cancellationToken).ConfigureAwait(false);
        return BrokerTaskJournalRecoveryState.RecoveryRequired;
    }
}
