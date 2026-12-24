using System.Globalization;
using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

internal sealed record BrokerTaskAgentSummary(
    string AgentId,
    string Role,
    string State,
    long LeaseEpoch,
    long CheckpointSequence);

internal sealed record BrokerTaskDescription(
    string TaskRunId,
    string RunId,
    string TaskId,
    int Attempt,
    string State,
    long Revision,
    DateTimeOffset CreatedAtUtc,
    DateTimeOffset UpdatedAtUtc,
    long NextJournalSequence,
    string JournalHeadHash,
    IReadOnlyList<BrokerTaskAgentSummary> Agents);

public sealed partial class BrokerIdempotencyLedger
{
    /// <summary>
    /// Read-only task description authorized by the current trusted actor lease.
    /// The actor identity and session digest are supplied only by the Host boundary.
    /// </summary>
    internal async Task<BrokerTaskDescription> DescribeTaskForActorAsync(
        string taskRunId,
        BrokerTaskActorSession actorSession,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(actorSession);
        if (!IsOpaqueId(taskRunId) || !IsOpaqueId(actorSession.AgentId) ||
            actorSession.LeaseEpoch < 1 || actorSession.SessionBindingDigest.Length != 64 ||
            !actorSession.SessionBindingDigest.All(Uri.IsHexDigit) ||
            actorSession.Role is not ("Main" or "Planner" or "Implementer" or "Reviewer" or "Researcher"))
            throw new ArgumentException("Trusted task actor context is invalid.");

        await using var connection = await OpenConnectionAsync(cancellationToken).ConfigureAwait(false);
        await using var transaction = connection.BeginTransaction(deferred: true);
        var nowText = DateTimeOffset.UtcNow.ToString("O", CultureInfo.InvariantCulture);

        string runId;
        string taskId;
        int attempt;
        string state;
        long revision;
        DateTimeOffset createdAt;
        DateTimeOffset updatedAt;
        await using (var task = connection.CreateCommand())
        {
            task.Transaction = transaction;
            task.CommandText = """
                SELECT task.run_id, task.task_id, task.attempt, task.state, task.revision,
                       task.created_at_utc, task.updated_at_utc
                FROM broker_task_runs AS task
                JOIN broker_task_agents AS agent ON agent.task_run_id = task.task_run_id
                JOIN broker_task_agent_leases AS lease
                  ON lease.agent_id = agent.agent_id AND lease.lease_epoch = agent.lease_epoch
                JOIN broker_runs AS run ON run.run_id = task.run_id
                WHERE task.task_run_id = $task_run
                  AND agent.agent_id = $agent AND agent.role = $role
                  AND agent.lease_epoch = $epoch AND agent.state IN ('Active','Waiting')
                  AND lease.state = 'Active' AND lease.session_binding_digest = $digest
                  AND lease.expires_at_utc > $now
                  AND run.status = 'Active' AND run.revoked = 0 AND run.expires_at_utc > $now;
                """;
            task.Parameters.AddWithValue("$task_run", taskRunId);
            task.Parameters.AddWithValue("$agent", actorSession.AgentId);
            task.Parameters.AddWithValue("$role", actorSession.Role);
            task.Parameters.AddWithValue("$epoch", actorSession.LeaseEpoch);
            task.Parameters.AddWithValue("$digest", actorSession.SessionBindingDigest);
            task.Parameters.AddWithValue("$now", nowText);
            await using var reader = await task.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            if (!await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                throw new UnauthorizedAccessException("Task description requires a current active broker actor lease.");
            runId = reader.GetString(0);
            taskId = reader.GetString(1);
            attempt = reader.GetInt32(2);
            state = reader.GetString(3);
            revision = reader.GetInt64(4);
            createdAt = DateTimeOffset.Parse(reader.GetString(5), CultureInfo.InvariantCulture);
            updatedAt = DateTimeOffset.Parse(reader.GetString(6), CultureInfo.InvariantCulture);
        }

        long nextSequence;
        string headHash;
        await using (var head = connection.CreateCommand())
        {
            head.Transaction = transaction;
            head.CommandText = "SELECT next_sequence, head_hash FROM broker_task_journal_heads WHERE task_run_id = $task_run;";
            head.Parameters.AddWithValue("$task_run", taskRunId);
            await using var reader = await head.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            if (!await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                throw new InvalidDataException("Task journal head is missing.");
            nextSequence = reader.GetInt64(0);
            headHash = reader.GetString(1);
        }

        var agents = new List<BrokerTaskAgentSummary>();
        await using (var list = connection.CreateCommand())
        {
            list.Transaction = transaction;
            list.CommandText = """
                SELECT agent.agent_id, agent.role, agent.state, agent.lease_epoch,
                       COALESCE(MAX(checkpoint.checkpoint_sequence), 0)
                FROM broker_task_agents AS agent
                LEFT JOIN broker_task_checkpoints AS checkpoint
                  ON checkpoint.task_run_id = agent.task_run_id
                 AND checkpoint.agent_id = agent.agent_id
                WHERE agent.task_run_id = $task_run
                GROUP BY agent.agent_id, agent.role, agent.state, agent.lease_epoch
                ORDER BY CASE agent.role
                    WHEN 'Main' THEN 0 WHEN 'Planner' THEN 1 WHEN 'Implementer' THEN 2
                    WHEN 'Reviewer' THEN 3 ELSE 4 END, agent.agent_id;
                """;
            list.Parameters.AddWithValue("$task_run", taskRunId);
            await using var reader = await list.ExecuteReaderAsync(cancellationToken).ConfigureAwait(false);
            while (await reader.ReadAsync(cancellationToken).ConfigureAwait(false))
                agents.Add(new BrokerTaskAgentSummary(
                    reader.GetString(0), reader.GetString(1), reader.GetString(2),
                    reader.GetInt64(3), reader.GetInt64(4)));
        }

        await transaction.CommitAsync(cancellationToken).ConfigureAwait(false);
        return new BrokerTaskDescription(taskRunId, runId, taskId, attempt, state, revision,
            createdAt, updatedAt, nextSequence, headHash, agents);
    }
}
