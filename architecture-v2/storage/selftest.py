#!/usr/bin/env python3
"""Focused smoke test for the v2 SQLite schema; stdlib only."""
from pathlib import Path
import sqlite3

SCHEMA = Path(__file__).with_name("schema-v1.sql")


def must_reject(db: sqlite3.Connection, sql: str, label: str) -> None:
    try:
        db.execute(sql)
    except sqlite3.IntegrityError:
        return
    raise AssertionError(f"{label}: invalid mutation was accepted")


def main() -> int:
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
    must_reject(
        db, "UPDATE artifacts SET media_type='text/plain' WHERE sha256='"
        + "a" * 64 + "'",
        "artifact immutability (no row)",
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
    db.execute("PRAGMA foreign_key_check").fetchall()
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    print("v2 SQLite schema selftest: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
