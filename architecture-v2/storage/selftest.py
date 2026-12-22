#!/usr/bin/env python3
"""Focused stdlib smoke tests for the v2 SQLite and run-manifest contracts."""
import json
from pathlib import Path
import sqlite3

SCHEMA = Path(__file__).with_name("schema-v1.sql")
RUN_MANIFEST = Path(__file__).resolve().parents[1] / "schemas" / "run-manifest.schema.json"

SCIENTIFIC_OUTCOMES = {
    "passed", "failed", "void", "insensitive_by_construction",
    "not_applicable", "unknown",
}
EXECUTION_STATES = {"completed", "failed", "cancelled", "timed_out", "crashed"}
CONTROL_STATES = {"pass", "fail", "not_run", "not_applicable", "unknown"}


def must_reject(db: sqlite3.Connection, sql: str, label: str) -> None:
    try:
        db.execute(sql)
    except sqlite3.IntegrityError:
        return
    raise AssertionError(f"{label}: invalid mutation was accepted")


def check_run_manifest_contract() -> None:
    schema = json.loads(RUN_MANIFEST.read_text(encoding="utf-8"))
    properties = schema["properties"]
    required = set(schema["required"])

    assert set(properties["scientific_outcome"]["enum"]) == SCIENTIFIC_OUTCOMES
    assert set(properties["status"]["enum"]) == EXECUTION_STATES
    assert "scientific_outcome" in required and "status" in required
    assert not (set(properties["status"]["enum"]) & SCIENTIFIC_OUTCOMES - {"failed"})
    assert "controls" in required
    controls = properties["controls"]["properties"]
    assert set(controls) == {"fires", "silent", "specific", "sham"}
    control_states = set(
        properties["controls"]["properties"]["fires"]["$ref"].split("/")[-1:]
    )
    definition = schema["$defs"]["control_result"]["properties"]["status"]["enum"]
    assert set(definition) == CONTROL_STATES
    assert control_states == {"control_result"}
    assert schema["properties"]["preregistration"]["properties"]["frozen_before_run"]["type"] == "boolean"


def main() -> int:
    check_run_manifest_contract()

    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA.read_text(encoding="utf-8"))

    tables = {
        row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    expected = {
        "schema_migrations", "actors", "objects", "object_revisions",
        "events", "artifacts", "object_artifacts", "object_edges",
        "tasks", "task_attempts", "runs",
    }
    assert expected <= tables, f"missing tables: {sorted(expected - tables)}"

    db.execute(
        "INSERT INTO actors VALUES (?, ?, ?, ?, ?)",
        ("agent:test", "agent", "test worker", "{}", "2026-12-22T00:00:00Z"),
    )
    db.execute(
        "INSERT INTO objects VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("task:test", "task", 1, "2026-12-22T00:00:00Z",
         "agent:test", 1, "active"),
    )
    db.execute(
        "INSERT INTO object_revisions VALUES (?, ?, ?, ?, ?, ?)",
        ("task:test", 1, '{"objective":"schema smoke test"}',
         "0" * 64, "2026-12-22T00:00:00Z", "agent:test"),
    )
    db.execute(
        """INSERT INTO events
           (event_id,event_type,aggregate_type,aggregate_id,actor_id,
            occurred_at,idempotency_key,payload_json,payload_sha256,event_hash)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        ("event:1", "TaskCreated", "task", "task:test", "agent:test",
         "2026-12-22T00:00:00Z", "idempotency:1", "{}", "0" * 64, "1" * 64),
    )
    db.execute(
        "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("task:test", "queued", "evidence", 0, None, None, None, None, 0, 0,
         "2026-12-22T00:00:00Z"),
    )

    must_reject(
        db, "UPDATE events SET event_type='rewritten' WHERE event_id='event:1'",
        "event immutability",
    )
    must_reject(
        db, "DELETE FROM object_revisions WHERE object_id='task:test'",
        "revision immutability",
    )
    must_reject(
        db, "INSERT INTO tasks VALUES ('missing','queued','evidence',0,NULL,NULL,NULL,NULL,0,0,'now')",
        "task object foreign key",
    )
    db.execute(
        "INSERT INTO artifacts VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("a" * 64, 0, "application/octet-stream", "sha256/aa/" + "a" * 64,
         "2026-12-22T00:00:00Z", "agent:test", "{}"),
    )
    must_reject(
        db, "UPDATE artifacts SET media_type='text/plain' WHERE sha256='"
        + "a" * 64 + "'",
        "artifact immutability",
    )
    must_reject(
        db, "DELETE FROM artifacts WHERE sha256='" + "a" * 64 + "'",
        "artifact retention",
    )
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    print("v2 SQLite and run-manifest contract selftest: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
