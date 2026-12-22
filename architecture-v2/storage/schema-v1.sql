-- Marfagenez v2 storage foundation — schema draft v1
-- SQLite 3.38+ recommended. Enable foreign_keys and WAL in connection setup.
-- This file is a schema contract, not yet wired into the production runtime.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY CHECK (version > 0),
    name TEXT NOT NULL,
    checksum_sha256 TEXT NOT NULL CHECK (length(checksum_sha256) = 64),
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS actors (
    actor_id TEXT PRIMARY KEY,
    actor_kind TEXT NOT NULL CHECK (actor_kind IN
        ('human', 'agent', 'service', 'external')),
    display_name TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}'
        CHECK (json_valid(metadata_json)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS objects (
    object_id TEXT PRIMARY KEY,
    object_type TEXT NOT NULL CHECK (object_type IN\n        ('source', 'passage', 'observation', 'measurement', 'claim', 'model',\n         'derivation', 'experiment_design', 'run', 'artifact', 'analysis',\n         'review', 'decision', 'task')),
    schema_version INTEGER NOT NULL CHECK (schema_version > 0),
    created_at TEXT NOT NULL,
    created_by TEXT NOT NULL REFERENCES actors(actor_id),
    current_revision INTEGER NOT NULL CHECK (current_revision > 0),
    lifecycle_status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS object_revisions (
    object_id TEXT NOT NULL REFERENCES objects(object_id),
    revision_no INTEGER NOT NULL CHECK (revision_no > 0),
    payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
    payload_sha256 TEXT NOT NULL CHECK (length(payload_sha256) = 64),
    created_at TEXT NOT NULL,
    created_by TEXT NOT NULL REFERENCES actors(actor_id),
    PRIMARY KEY (object_id, revision_no)
);

CREATE TABLE IF NOT EXISTS events (
    sequence_no INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    aggregate_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    actor_id TEXT NOT NULL REFERENCES actors(actor_id),
    occurred_at TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
    payload_sha256 TEXT NOT NULL CHECK (length(payload_sha256) = 64),
    previous_event_hash TEXT,
    event_hash TEXT NOT NULL CHECK (length(event_hash) = 64),
    UNIQUE (actor_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS artifacts (
    sha256 TEXT PRIMARY KEY CHECK (length(sha256) = 64),
    byte_size INTEGER NOT NULL CHECK (byte_size >= 0),
    media_type TEXT NOT NULL,
    storage_key TEXT NOT NULL UNIQUE,
    registered_at TEXT NOT NULL,
    registered_by TEXT NOT NULL REFERENCES actors(actor_id),
    metadata_json TEXT NOT NULL DEFAULT '{}'
        CHECK (json_valid(metadata_json))
);

CREATE TABLE IF NOT EXISTS object_artifacts (
    object_id TEXT NOT NULL,
    revision_no INTEGER NOT NULL,
    artifact_sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    relation TEXT NOT NULL,
    locator_json TEXT NOT NULL DEFAULT '{}'
        CHECK (json_valid(locator_json)),
    PRIMARY KEY (object_id, revision_no, artifact_sha256, relation),
    FOREIGN KEY (object_id, revision_no)
        REFERENCES object_revisions(object_id, revision_no)
);

CREATE TABLE IF NOT EXISTS object_edges (
    edge_id TEXT PRIMARY KEY,
    from_object_id TEXT NOT NULL REFERENCES objects(object_id),
    to_object_id TEXT NOT NULL REFERENCES objects(object_id),
    relation_type TEXT NOT NULL,
    scope_json TEXT NOT NULL DEFAULT '{}'
        CHECK (json_valid(scope_json)),
    created_event_sequence INTEGER NOT NULL REFERENCES events(sequence_no),
    UNIQUE (from_object_id, to_object_id, relation_type, scope_json)
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id TEXT PRIMARY KEY REFERENCES objects(object_id),
    status TEXT NOT NULL CHECK (status IN
        ('queued', 'running', 'blocked', 'succeeded', 'failed', 'cancelled')),
    capability TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 0,
    parent_task_id TEXT REFERENCES tasks(task_id),
    input_snapshot_sha256 TEXT CHECK (input_snapshot_sha256 IS NULL OR length(input_snapshot_sha256) = 64),
    lease_owner TEXT REFERENCES actors(actor_id),
    lease_expires_at TEXT,
    fencing_token INTEGER NOT NULL DEFAULT 0 CHECK (fencing_token >= 0),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    updated_at TEXT NOT NULL,
    CHECK ((lease_owner IS NULL) = (lease_expires_at IS NULL))
);

CREATE TABLE IF NOT EXISTS task_attempts (
    attempt_id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks(task_id),
    attempt_no INTEGER NOT NULL CHECK (attempt_no > 0),
    worker_id TEXT NOT NULL REFERENCES actors(actor_id),
    fencing_token INTEGER NOT NULL CHECK (fencing_token > 0),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL CHECK (status IN
        ('running', 'succeeded', 'failed', 'abandoned')),
    result_json TEXT CHECK (result_json IS NULL OR json_valid(result_json)),
    UNIQUE (task_id, attempt_no)
);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY REFERENCES objects(object_id),
    design_object_id TEXT NOT NULL REFERENCES objects(object_id),
    model_object_id TEXT NOT NULL REFERENCES objects(object_id),
    status TEXT NOT NULL CHECK (status IN
        ('queued', 'running', 'completed', 'failed', 'void', 'cancelled')),
    manifest_sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    random_seed TEXT NOT NULL,
    environment_digest TEXT NOT NULL CHECK (length(environment_digest) = 64),
    started_at TEXT,
    completed_at TEXT,
    executor_version TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_aggregate
    ON events(aggregate_type, aggregate_id, sequence_no);
CREATE INDEX IF NOT EXISTS idx_events_type_time
    ON events(event_type, occurred_at);
CREATE INDEX IF NOT EXISTS idx_edges_from
    ON object_edges(from_object_id, relation_type);
CREATE INDEX IF NOT EXISTS idx_edges_to
    ON object_edges(to_object_id, relation_type);
CREATE INDEX IF NOT EXISTS idx_tasks_dispatch
    ON tasks(status, priority DESC, updated_at);
CREATE INDEX IF NOT EXISTS idx_tasks_lease
    ON tasks(status, lease_expires_at);
CREATE INDEX IF NOT EXISTS idx_runs_status
    ON runs(status, started_at);

-- Immutable source-of-truth rows. Projections (objects/tasks/runs) are mutable
-- only through the writer service and always alongside an appended event.
CREATE TRIGGER IF NOT EXISTS events_no_update
BEFORE UPDATE ON events BEGIN
    SELECT RAISE(ABORT, 'events are append-only');
END;
CREATE TRIGGER IF NOT EXISTS events_no_delete
BEFORE DELETE ON events BEGIN
    SELECT RAISE(ABORT, 'events are append-only');
END;
CREATE TRIGGER IF NOT EXISTS revisions_no_update
BEFORE UPDATE ON object_revisions BEGIN
    SELECT RAISE(ABORT, 'object revisions are immutable');
END;
CREATE TRIGGER IF NOT EXISTS revisions_no_delete
BEFORE DELETE ON object_revisions BEGIN
    SELECT RAISE(ABORT, 'object revisions are immutable');
END;
CREATE TRIGGER IF NOT EXISTS artifacts_no_update
BEFORE UPDATE ON artifacts BEGIN
    SELECT RAISE(ABORT, 'artifact metadata is immutable');
END;
CREATE TRIGGER IF NOT EXISTS artifacts_no_delete
BEFORE DELETE ON artifacts BEGIN
    SELECT RAISE(ABORT, 'artifact metadata is immutable');
END;
