from __future__ import annotations

import json
import sqlite3
import unittest

from lab.research_cycle import (
    AUDIT_INTERVAL_SECONDS,
    build_research_cycle,
    deliver_messages_at_boundary,
    get_agent_message,
    load_agent_inbox,
    load_role_audit_status,
    simulate_mesh_scenarios,
)


def make_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE messages (
            id TEXT PRIMARY KEY, sender TEXT NOT NULL, recipient TEXT NOT NULL,
            kind TEXT NOT NULL, severity TEXT NOT NULL, scope TEXT NOT NULL,
            thread_id TEXT, requires_read INTEGER NOT NULL, requires_ack INTEGER NOT NULL,
            blocks_claim INTEGER NOT NULL, blocks_submit INTEGER NOT NULL, halt INTEGER NOT NULL,
            body TEXT NOT NULL, ref TEXT, expires_at_mono REAL, superseded_by TEXT,
            created_at REAL NOT NULL, created_at_iso TEXT NOT NULL
        );
        CREATE TABLE message_receipts (
            message_id TEXT NOT NULL, agent_id TEXT NOT NULL,
            read_at TEXT, ack_at TEXT, PRIMARY KEY(message_id,agent_id)
        );
    """)
    return conn


def insert_message(
    conn: sqlite3.Connection, *, mid: str, sender: str, recipient: str,
    body: str = "payload", severity: str = "normal", created_at: float = 1,
    thread_id: str | None = None, requires_read: int = 1, requires_ack: int = 0,
    expires_at_mono: float | None = None,
) -> None:
    conn.execute(
        """INSERT INTO messages
        (id,sender,recipient,kind,severity,scope,thread_id,requires_read,requires_ack,
         blocks_claim,blocks_submit,halt,body,ref,expires_at_mono,superseded_by,
         created_at,created_at_iso)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (mid,sender,recipient,"info",severity,"agent",thread_id,requires_read,
         requires_ack,0,0,0,body,None,expires_at_mono,None,created_at,
         "2026-12-22T00:00:00Z"),
    )
    conn.commit()


class ResearchCycleTests(unittest.TestCase):
    def test_every_role_checks_all_three_scientific_surfaces(self):
        for role in ("main", "experiments", "formulas", "knowledge", "code"):
            cycle = build_research_cycle(role, task_id="T-1")
            self.assertEqual(
                {item["id"] for item in cycle["surfaces"]},
                {"literature", "formal", "empirical"},
            )
            self.assertFalse(cycle["cycle_complete"])
            self.assertTrue(cycle["role_is_not_a_graph_boundary"])

    def test_task_references_are_collected_without_inventing_links(self):
        cycle = build_research_cycle(
            "experiments",
            task_spec={"formula_ids": ["F-1"], "prior_results": ["EXP-1"],
                       "dataset_ids": ["DATA-1"], "run_ids": ["RUN-1"]},
        )
        self.assertEqual(
            cycle["task_references"], ["DATA-1", "EXP-1", "F-1", "RUN-1"]
        )
        self.assertIn("after", cycle["stages"])

    def test_inbox_is_read_only_and_sorts_urgent_first_fifo(self):
        conn = make_db()
        insert_message(conn, mid="m-normal", sender="main", recipient="worker", created_at=1)
        insert_message(conn, mid="m-urgent-2", sender="main", recipient="worker",
                       severity="urgent", created_at=3, requires_ack=1)
        insert_message(conn, mid="m-urgent-1", sender="main", recipient="worker",
                       severity="urgent", created_at=2)
        inbox = load_agent_inbox(conn, "worker", "experiments", now_mono=10)
        self.assertEqual(
            [item["id"] for item in inbox["messages"]],
            ["m-urgent-1", "m-urgent-2", "m-normal"],
        )
        self.assertEqual(inbox["awaiting_ack_count"], 1)
        self.assertIsNone(conn.execute(
            "SELECT read_at FROM message_receipts WHERE message_id='m-normal'"
        ).fetchone())
        conn.close()

    def test_get_message_returns_full_body_without_marking_read(self):
        conn = make_db()
        long_body = "x" * 5000
        insert_message(
            conn, mid="m-long", sender="main", recipient="worker",
            body=long_body, created_at=1,
        )
        inbox = load_agent_inbox(conn, "worker", "experiments", now_mono=10)
        self.assertTrue(inbox["messages"][0]["body_truncated"])
        message = get_agent_message(conn, "worker", "m-long", "experiments", now_mono=10)
        self.assertEqual(message["status"], "FOUND")
        self.assertEqual(message["message"]["body"], long_body)
        self.assertFalse(message["message"]["body_truncated"])
        self.assertIsNone(conn.execute(
            "SELECT read_at FROM message_receipts WHERE message_id='m-long'"
        ).fetchone())
        denied = get_agent_message(conn, "other-worker", "m-long", "code", now_mono=10)
        self.assertEqual(denied["status"], "NOT_FOUND")
        conn.close()

    def test_department_broadcast_and_all_recipients_are_visible(self):
        conn = make_db()
        insert_message(conn, mid="m-dept", sender="main",
                       recipient="department:knowledge", created_at=1)
        insert_message(conn, mid="m-all", sender="formulas",
                       recipient="all", created_at=2)
        inbox = load_agent_inbox(conn, "kg-1", "knowledge", now_mono=10)
        self.assertEqual({x["id"] for x in inbox["messages"]}, {"m-dept", "m-all"})
        conn.close()

    def test_expired_and_superseded_messages_are_not_delivered(self):
        conn = make_db()
        insert_message(conn, mid="m-expired", sender="main", recipient="worker",
                       expires_at_mono=5)
        insert_message(conn, mid="m-old", sender="main", recipient="worker")
        conn.execute("UPDATE messages SET superseded_by='m-new' WHERE id='m-old'")
        inbox = load_agent_inbox(conn, "worker", "code", now_mono=10)
        self.assertEqual(inbox["messages"], [])
        conn.close()

    def test_read_and_ack_remain_separate_states(self):
        conn = make_db()
        insert_message(conn, mid="m-ack", sender="main", recipient="worker",
                       requires_read=1, requires_ack=1)
        conn.execute(
            "INSERT INTO message_receipts(message_id,agent_id,read_at) VALUES(?,?,?)",
            ("m-ack", "worker", "2026-12-22T00:01:00Z"),
        )
        inbox = load_agent_inbox(conn, "worker", "experiments", now_mono=10)
        self.assertEqual(len(inbox["messages"]), 1)
        self.assertEqual(inbox["messages"][0]["unread"], 0)
        self.assertEqual(inbox["messages"][0]["awaiting_ack"], 1)
        conn.close()

    def test_role_audit_is_due_without_a_valid_report(self):
        conn = make_db()
        status = load_role_audit_status(conn, "experiments-1", now_epoch=1000)
        self.assertEqual(status["status"], "DUE")
        self.assertTrue(status["due"])
        conn.close()

    def test_role_audit_report_is_self_reported_and_expires_after_24h(self):
        conn = make_db()
        report = {
            "schema": "role-audit-report/v1",
            "completed": True,
            "reviewed": ["lab/workcells/experiments", "results/experiments"],
            "metrics": {"files_reviewed": 12, "runs_reviewed": 5},
            "findings": [],
            "summary": "No critical defect; one measured optimisation candidate.",
            "scope_sha256": "a" * 64,
        }
        insert_message(
            conn, mid="audit-1", sender="experiments-1", recipient="main",
            body=json.dumps(report), thread_id="role-audit/experiments-1",
            created_at=1000,
        )
        current = load_role_audit_status(conn, "experiments-1", now_epoch=1060)
        due = load_role_audit_status(
            conn, "experiments-1", now_epoch=1000 + AUDIT_INTERVAL_SECONDS + 1
        )
        self.assertEqual(current["status"], "CURRENT")
        self.assertEqual(current["evidence_level"], "self_reported_not_independently_validated")
        self.assertEqual(due["status"], "DUE")
        conn.close()

    def test_invalid_audit_cannot_refresh_the_daily_timer(self):
        conn = make_db()
        insert_message(
            conn, mid="audit-invalid", sender="worker", recipient="main",
            body="ok", thread_id="role-audit/worker", created_at=1000,
        )
        status = load_role_audit_status(conn, "worker", now_epoch=1010)
        self.assertEqual(status["status"], "INVALID_REPORT")
        self.assertTrue(status["due"])
        conn.close()

    def test_message_priority_is_critical_then_urgent_then_normal_fifo(self):
        pending = [
            {"id": "normal-1", "severity": "normal", "created_at": 1},
            {"id": "urgent-2", "severity": "urgent", "created_at": 2},
            {"id": "critical", "severity": "critical", "created_at": 3},
            {"id": "urgent-1", "severity": "urgent", "created_at": 1},
        ]
        ordered = deliver_messages_at_boundary(pending, safe_boundary=True)
        self.assertEqual(
            [item["id"] for item in ordered],
            ["critical", "urgent-1", "urgent-2", "normal-1"],
        )

    def test_messages_wait_until_safe_boundary(self):
        pending = [{"id": "m1", "severity": "critical", "created_at": 1}]
        self.assertEqual(deliver_messages_at_boundary(pending, safe_boundary=False), [])
        self.assertEqual(
            [x["id"] for x in deliver_messages_at_boundary(pending, safe_boundary=True)],
            ["m1"],
        )

    def test_mesh_scenarios_cover_one_two_three_and_five_agents(self):
        result = simulate_mesh_scenarios()
        self.assertTrue(result["passed"])
        self.assertEqual(
            [item["agent_count"] for item in result["scenarios"]],
            [1, 2, 3, 5],
        )
        self.assertTrue(all(item["passed"] for item in result["scenarios"]))

    def test_cli_limit_and_role_validation(self):
        with self.assertRaises(ValueError):
            load_agent_inbox(make_db(), "worker", "experiments", limit=101)
        with self.assertRaises(ValueError):
            build_research_cycle("not-a-role")


if __name__ == "__main__":
    unittest.main()

