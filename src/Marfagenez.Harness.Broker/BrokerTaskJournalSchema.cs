using Microsoft.Data.Sqlite;

namespace Marfagenez.Harness.Broker;

public sealed partial class BrokerIdempotencyLedger
{
    private const int TaskJournalSchemaVersion = 3;

    private async Task InitializeTaskJournalSchemaAsync(
        SqliteConnection connection,
        CancellationToken cancellationToken)
    {
        await using var transaction = connection.BeginTransaction(deferred: false);
        await using (var meta = connection.CreateCommand())
        {
            meta.Transaction = transaction;
            meta.CommandText = """
                CREATE TABLE IF NOT EXISTS broker_task_journal_meta (
                    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
                    schema_version INTEGER NOT NULL CHECK(schema_version >= 1),
                    created_at_utc TEXT NOT NULL
                );
                """;
            await meta.ExecuteNonQueryAsync(cancellationToken);
        }

        var version = 0L;
        await using (var readVersion = connection.CreateCommand())
        {
            readVersion.Transaction = transaction;
            readVersion.CommandText = """
                SELECT schema_version FROM broker_task_journal_meta
                WHERE singleton = 1;
                """;
            var value = await readVersion.ExecuteScalarAsync(cancellationToken);
            if (value is not null && value is not DBNull)
                version = Convert.ToInt64(value, System.Globalization.CultureInfo.InvariantCulture);
        }

        if (version > TaskJournalSchemaVersion)
            throw new InvalidOperationException(
                $"Task journal schema {version} is newer than supported schema {TaskJournalSchemaVersion}.");

        if (version == 0)
        {
            await using var schema = connection.CreateCommand();
            schema.Transaction = transaction;
            schema.CommandText = """
                CREATE TABLE broker_task_runs (
                    task_run_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL UNIQUE,
                    task_id TEXT NOT NULL,
                    attempt INTEGER NOT NULL CHECK(attempt >= 1),
                    state TEXT NOT NULL CHECK(state IN
                        ('Created', 'Planned', 'Active', 'Paused', 'Verifying',
                         'Completed', 'Failed', 'Cancelled', 'RecoveryRequired')),
                    revision INTEGER NOT NULL DEFAULT 0 CHECK(revision >= 0),
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES broker_runs(run_id) ON DELETE RESTRICT
                ) WITHOUT ROWID;

                CREATE TRIGGER broker_task_run_identity_immutable
                BEFORE UPDATE OF task_run_id, run_id, task_id, attempt, created_at_utc
                ON broker_task_runs
                BEGIN
                    SELECT RAISE(ABORT, 'Task run identity is immutable.');
                END;

                CREATE TRIGGER broker_task_run_revision_guard
                BEFORE UPDATE ON broker_task_runs
                WHEN NEW.revision <> OLD.revision + 1 OR NOT (
                    NEW.state = OLD.state OR
                    (OLD.state = 'Created' AND NEW.state IN ('Planned', 'Cancelled', 'Failed')) OR
                    (OLD.state = 'Planned' AND NEW.state IN ('Active', 'Cancelled', 'Failed')) OR
                    (OLD.state = 'Active' AND NEW.state IN ('Paused', 'Verifying', 'Failed', 'Cancelled', 'RecoveryRequired')) OR
                    (OLD.state = 'Paused' AND NEW.state IN ('Active', 'Cancelled', 'Failed', 'RecoveryRequired')) OR
                    (OLD.state = 'Verifying' AND NEW.state IN ('Active', 'Completed', 'Failed', 'Cancelled', 'RecoveryRequired')) OR
                    (OLD.state = 'RecoveryRequired' AND NEW.state IN ('Paused', 'Failed', 'Cancelled'))
                )
                BEGIN
                    SELECT RAISE(ABORT, 'Invalid task state transition or revision.');
                END;

                CREATE TABLE broker_task_agents (
                    agent_id TEXT PRIMARY KEY,
                    task_run_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN
                        ('Main', 'Planner', 'Implementer', 'Reviewer', 'Researcher')),
                    parent_agent_id TEXT NULL,
                    state TEXT NOT NULL CHECK(state IN
                        ('Registered', 'Ready', 'Active', 'Waiting',
                         'Completed', 'Failed', 'Cancelled', 'LeaseExpired')),
                    lease_epoch INTEGER NOT NULL DEFAULT 1 CHECK(lease_epoch >= 1),
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    UNIQUE(task_run_id, agent_id),
                    FOREIGN KEY (task_run_id) REFERENCES broker_task_runs(task_run_id) ON DELETE RESTRICT,
                    FOREIGN KEY (parent_agent_id) REFERENCES broker_task_agents(agent_id) ON DELETE RESTRICT,
                    CHECK((role = 'Main' AND parent_agent_id IS NULL) OR
                          (role <> 'Main' AND parent_agent_id IS NOT NULL))
                ) WITHOUT ROWID;

                CREATE UNIQUE INDEX broker_task_one_main_agent
                    ON broker_task_agents(task_run_id) WHERE role = 'Main';
                CREATE INDEX broker_task_agents_by_run
                    ON broker_task_agents(task_run_id, created_at_utc, agent_id);

                CREATE TRIGGER broker_task_agent_identity_immutable
                BEFORE UPDATE OF agent_id, task_run_id, role, parent_agent_id, created_at_utc
                ON broker_task_agents
                BEGIN
                    SELECT RAISE(ABORT, 'Task agent identity is immutable.');
                END;

                CREATE TRIGGER broker_task_agent_epoch_guard
                BEFORE UPDATE OF lease_epoch ON broker_task_agents
                WHEN NEW.lease_epoch <> OLD.lease_epoch + 1
                BEGIN
                    SELECT RAISE(ABORT, 'Task agent lease epochs must advance exactly once.');
                END;

                CREATE TRIGGER broker_task_agent_state_guard
                BEFORE UPDATE OF state ON broker_task_agents
                WHEN NEW.state <> OLD.state AND NOT (
                    (OLD.state = 'Registered' AND NEW.state IN ('Ready', 'Cancelled')) OR
                    (OLD.state = 'Ready' AND NEW.state IN ('Active', 'Cancelled')) OR
                    (OLD.state = 'Active' AND NEW.state IN ('Waiting', 'Completed', 'Failed', 'Cancelled', 'LeaseExpired')) OR
                    (OLD.state = 'Waiting' AND NEW.state IN ('Active', 'Completed', 'Failed', 'Cancelled', 'LeaseExpired')) OR
                    (OLD.state = 'LeaseExpired' AND NEW.state = 'Ready' AND NEW.lease_epoch = OLD.lease_epoch + 1)
                )
                BEGIN
                    SELECT RAISE(ABORT, 'Invalid task agent state transition.');
                END;

                CREATE TRIGGER broker_task_agent_parent_guard
                BEFORE INSERT ON broker_task_agents
                WHEN NEW.role <> 'Main' AND NOT EXISTS (
                    SELECT 1 FROM broker_task_agents AS parent
                    WHERE parent.agent_id = NEW.parent_agent_id
                      AND parent.task_run_id = NEW.task_run_id
                      AND parent.role = 'Main'
                )
                BEGIN
                    SELECT RAISE(ABORT, 'Subagents must be direct children of the task main agent.');
                END;

                CREATE TRIGGER broker_task_agent_limit_guard
                BEFORE INSERT ON broker_task_agents
                WHEN (SELECT COUNT(*) FROM broker_task_agents
                      WHERE task_run_id = NEW.task_run_id) >= 5
                BEGIN
                    SELECT RAISE(ABORT, 'A task run may contain at most five agents.');
                END;

                CREATE TABLE broker_task_agent_leases (
                    agent_id TEXT NOT NULL,
                    lease_epoch INTEGER NOT NULL CHECK(lease_epoch >= 1),
                    session_binding_digest TEXT NOT NULL CHECK(length(session_binding_digest) = 64),
                    issued_at_utc TEXT NOT NULL,
                    expires_at_utc TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(state IN ('Active', 'Revoked', 'Expired', 'Replaced')),
                    PRIMARY KEY(agent_id, lease_epoch),
                    FOREIGN KEY (agent_id) REFERENCES broker_task_agents(agent_id) ON DELETE RESTRICT
                ) WITHOUT ROWID;
                CREATE INDEX broker_task_leases_active
                    ON broker_task_agent_leases(agent_id, state, expires_at_utc);
                CREATE UNIQUE INDEX broker_task_one_active_lease
                    ON broker_task_agent_leases(agent_id) WHERE state = 'Active';
                CREATE TRIGGER broker_task_lease_identity_immutable
                BEFORE UPDATE OF agent_id, lease_epoch, session_binding_digest, issued_at_utc, expires_at_utc
                ON broker_task_agent_leases
                BEGIN
                    SELECT RAISE(ABORT, 'Task agent lease identity is immutable.');
                END;
                CREATE TRIGGER broker_task_lease_state_guard
                BEFORE UPDATE OF state ON broker_task_agent_leases
                WHEN NEW.state <> OLD.state AND NOT
                    (OLD.state = 'Active' AND NEW.state IN ('Revoked', 'Expired', 'Replaced'))
                BEGIN
                    SELECT RAISE(ABORT, 'Invalid task agent lease state transition.');
                END;
                CREATE TRIGGER broker_task_leases_no_delete
                BEFORE DELETE ON broker_task_agent_leases
                BEGIN
                    SELECT RAISE(ABORT, 'Task agent leases are retained for audit.');
                END;

                CREATE TABLE broker_task_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_run_id TEXT NOT NULL,
                    revision INTEGER NOT NULL CHECK(revision >= 1),
                    event_type TEXT NOT NULL CHECK(event_type IN
                        ('TASK_CREATED', 'TASK_STATE_CHANGED', 'AGENT_REGISTERED',
                         'AGENT_STATE_CHANGED', 'LEASE_ISSUED', 'LEASE_REVOKED',
                         'CHECKPOINT_APPENDED', 'FILE_CLAIMED', 'FILE_RELEASED',
                         'RECOVERY_REQUIRED', 'COMPACTION_CHECKPOINTED')),
                    actor_agent_id TEXT NULL,
                    prior_state TEXT NULL,
                    next_state TEXT NULL,
                    payload_digest TEXT NOT NULL CHECK(length(payload_digest) = 64),
                    occurred_at_utc TEXT NOT NULL,
                    previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                    event_hash TEXT NOT NULL CHECK(length(event_hash) = 64),
                    UNIQUE(task_run_id, revision),
                    FOREIGN KEY (task_run_id) REFERENCES broker_task_runs(task_run_id) ON DELETE RESTRICT,
                    FOREIGN KEY (actor_agent_id) REFERENCES broker_task_agents(agent_id) ON DELETE RESTRICT
                );
                CREATE INDEX broker_task_events_by_run
                    ON broker_task_events(task_run_id, sequence);
                CREATE TRIGGER broker_task_event_actor_guard
                BEFORE INSERT ON broker_task_events
                WHEN NEW.actor_agent_id IS NOT NULL AND NOT EXISTS (
                    SELECT 1 FROM broker_task_agents AS actor
                    WHERE actor.agent_id = NEW.actor_agent_id
                      AND actor.task_run_id = NEW.task_run_id
                )
                BEGIN
                    SELECT RAISE(ABORT, 'Task journal actor does not belong to this task run.');
                END;

                CREATE TRIGGER broker_task_events_no_update
                BEFORE UPDATE ON broker_task_events
                BEGIN
                    SELECT RAISE(ABORT, 'Task journal events are append-only.');
                END;
                CREATE TRIGGER broker_task_events_no_delete
                BEFORE DELETE ON broker_task_events
                BEGIN
                    SELECT RAISE(ABORT, 'Task journal events are append-only.');
                END;

                CREATE TABLE broker_task_checkpoints (
                    task_run_id TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    checkpoint_sequence INTEGER NOT NULL CHECK(checkpoint_sequence >= 1),
                    lease_epoch INTEGER NOT NULL CHECK(lease_epoch >= 1),
                    phase TEXT NOT NULL,
                    payload_json TEXT NOT NULL CHECK(length(CAST(payload_json AS BLOB)) <= 65536),
                    payload_digest TEXT NOT NULL CHECK(length(payload_digest) = 64),
                    canonical_sha256 TEXT NOT NULL CHECK(length(canonical_sha256) = 64),
                    created_at_utc TEXT NOT NULL,
                    previous_hash TEXT NOT NULL CHECK(length(previous_hash) = 64),
                    event_hash TEXT NOT NULL CHECK(length(event_hash) = 64),
                    PRIMARY KEY(task_run_id, agent_id, checkpoint_sequence),
                    FOREIGN KEY (task_run_id) REFERENCES broker_task_runs(task_run_id) ON DELETE RESTRICT,
                    FOREIGN KEY (agent_id) REFERENCES broker_task_agents(agent_id) ON DELETE RESTRICT
                ) WITHOUT ROWID;
                CREATE INDEX broker_task_checkpoints_latest
                    ON broker_task_checkpoints(task_run_id, agent_id, checkpoint_sequence DESC);

                CREATE TRIGGER broker_task_checkpoint_agent_guard
                BEFORE INSERT ON broker_task_checkpoints
                WHEN NOT EXISTS (
                    SELECT 1 FROM broker_task_agents AS agent
                    JOIN broker_task_runs AS task ON task.task_run_id = agent.task_run_id
                    JOIN broker_task_agent_leases AS lease
                      ON lease.agent_id = agent.agent_id
                     AND lease.lease_epoch = agent.lease_epoch
                     AND lease.state = 'Active'
                    WHERE agent.agent_id = NEW.agent_id
                      AND agent.task_run_id = NEW.task_run_id
                      AND agent.lease_epoch = NEW.lease_epoch
                      AND agent.state IN ('Active', 'Waiting')
                      AND task.state IN ('Active', 'Paused', 'Verifying', 'RecoveryRequired')
                )
                BEGIN
                    SELECT RAISE(ABORT, 'Checkpoint agent, task or lease epoch is not current.');
                END;

                CREATE TRIGGER broker_task_checkpoints_no_update
                BEFORE UPDATE ON broker_task_checkpoints
                BEGIN
                    SELECT RAISE(ABORT, 'Task checkpoints are immutable.');
                END;
                CREATE TRIGGER broker_task_checkpoints_no_delete
                BEFORE DELETE ON broker_task_checkpoints
                BEGIN
                    SELECT RAISE(ABORT, 'Task checkpoints are immutable.');
                END;

                CREATE TABLE broker_task_file_claims (
                    task_run_id TEXT NOT NULL,
                    path_key TEXT NOT NULL CHECK(length(path_key) BETWEEN 1 AND 512 AND path_key = upper(path_key)),
                    display_path TEXT NOT NULL CHECK(length(display_path) BETWEEN 1 AND 512),
                    agent_id TEXT NOT NULL,
                    claim_mode TEXT NOT NULL CHECK(claim_mode IN ('Exclusive', 'SharedReadOnly')),
                    created_at_utc TEXT NOT NULL,
                    PRIMARY KEY(task_run_id, path_key, agent_id),
                    FOREIGN KEY (task_run_id) REFERENCES broker_task_runs(task_run_id) ON DELETE RESTRICT,
                    FOREIGN KEY (agent_id) REFERENCES broker_task_agents(agent_id) ON DELETE RESTRICT
                ) WITHOUT ROWID;
                CREATE INDEX broker_task_file_claims_by_agent
                    ON broker_task_file_claims(task_run_id, agent_id);

                CREATE TRIGGER broker_task_file_claim_agent_guard
                BEFORE INSERT ON broker_task_file_claims
                WHEN NOT EXISTS (
                    SELECT 1 FROM broker_task_agents AS agent
                    JOIN broker_task_runs AS task ON task.task_run_id = agent.task_run_id
                    WHERE agent.agent_id = NEW.agent_id
                      AND agent.task_run_id = NEW.task_run_id
                      AND agent.state IN ('Ready', 'Active', 'Waiting')
                      AND task.state IN ('Active', 'Paused')
                )
                BEGIN
                    SELECT RAISE(ABORT, 'File claim agent does not belong to an active task run.');
                END;

                CREATE TRIGGER broker_task_file_claim_identity_immutable
                BEFORE UPDATE ON broker_task_file_claims
                BEGIN
                    SELECT RAISE(ABORT, 'Task file claims must be released and reacquired, not rewritten.');
                END;

                CREATE TRIGGER broker_task_file_claim_conflict
                BEFORE INSERT ON broker_task_file_claims
                WHEN EXISTS (
                    SELECT 1 FROM broker_task_file_claims AS existing
                    WHERE existing.task_run_id = NEW.task_run_id
                      AND existing.path_key = NEW.path_key
                      AND existing.agent_id <> NEW.agent_id
                      AND (existing.claim_mode = 'Exclusive' OR NEW.claim_mode = 'Exclusive')
                )
                BEGIN
                    SELECT RAISE(ABORT, 'Conflicting task file claim.');
                END;

                CREATE TABLE broker_task_journal_operations (
                    task_run_id TEXT NOT NULL,
                    operation_id TEXT NOT NULL,
                    operation_type TEXT NOT NULL,
                    request_digest TEXT NOT NULL CHECK(length(request_digest) = 64),
                    response_json TEXT NOT NULL,
                    response_digest TEXT NOT NULL CHECK(length(response_digest) = 64),
                    completed_at_utc TEXT NOT NULL,
                    PRIMARY KEY(task_run_id, operation_id),
                    FOREIGN KEY (task_run_id) REFERENCES broker_task_runs(task_run_id) ON DELETE RESTRICT
                ) WITHOUT ROWID;

                CREATE TRIGGER broker_task_journal_operations_no_update
                BEFORE UPDATE ON broker_task_journal_operations
                BEGIN
                    SELECT RAISE(ABORT, 'Task journal idempotency records are immutable.');
                END;
                CREATE TRIGGER broker_task_journal_operations_no_delete
                BEFORE DELETE ON broker_task_journal_operations
                BEGIN
                    SELECT RAISE(ABORT, 'Task journal idempotency records are immutable.');
                END;

                INSERT INTO broker_task_journal_meta(singleton, schema_version, created_at_utc)
                VALUES (1, 1, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'));
                """;
            await schema.ExecuteNonQueryAsync(cancellationToken);
        }

        // A fresh database is first materialized using the exact v1 schema, then
        // migrated in this same BEGIN IMMEDIATE transaction. Existing v1 databases
        // take the identical migration path; no legacy interleaving is inferred.
        if (version == 0)
            version = 1;
        if (version == 1)
        {
            await MigrateTaskJournalV1ToV2Async(connection, transaction, cancellationToken);
            version = 2;
        }
        if (version == 2)
        {
            await MigrateTaskJournalV2ToV3Async(connection, transaction, cancellationToken);
            version = 3;
        }

        await transaction.CommitAsync(cancellationToken);
    }
}
