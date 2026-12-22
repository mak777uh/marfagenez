from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from lab.research_cycle import (
    AUDIT_INTERVAL_SECONDS,
    build_research_cycle,
    deliver_messages_at_boundary,
    departments_for_agent,
    departments_for_principal,
    get_agent_message,
    load_agent_inbox,
    load_literature_context,
    resolve_research_references,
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
    blocks_claim: int = 0, blocks_submit: int = 0, halt: int = 0,
    expires_at_mono: float | None = None,
) -> None:
    conn.execute(
        """INSERT INTO messages
        (id,sender,recipient,kind,severity,scope,thread_id,requires_read,requires_ack,
         blocks_claim,blocks_submit,halt,body,ref,expires_at_mono,superseded_by,
         created_at,created_at_iso)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (mid,sender,recipient,"info",severity,"agent",thread_id,requires_read,
         requires_ack,blocks_claim,blocks_submit,halt,body,None,expires_at_mono,None,created_at,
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
                       "dataset_ids": ["DATA-1"], "run_ids": ["RUN-1"],
                       "kg_refs": ["C-REF-1"], "source_refs": ["doi:10.0000/x"],
                       "sources": [{"doi": "10.0000/y", "locator": "Table 3"}]},
        )
        self.assertEqual(
            cycle["task_references"], ["C-REF-1", "DATA-1", "EXP-1", "F-1", "RUN-1", "doi:10.0000/x", "doi:10.0000/y", "locator:Table 3"]
        )
        self.assertIn("after", cycle["stages"])

    def test_department_scope_is_derived_from_rights_and_can_only_be_narrowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = root / "lab" / "policy"
            policy.mkdir(parents=True)
            (policy / "rights.json").write_text(json.dumps({
                "roles": {
                    "lit": {"agent_id": "lit", "department": "research"},
                    "exper": {"agent_id": "exper", "department": "research"},
                    "coder": {"agent_id": "coder", "department": "code"},
                    "main": {"agent_id": "main", "department": "main"},
                }
            }), encoding="utf-8")
            self.assertEqual(
                departments_for_agent(root, "lit"),
                ["research", "experiments", "formulas", "knowledge"],
            )
            self.assertEqual(
                departments_for_agent(root, "lit", ["knowledge"]),
                ["knowledge"],
            )
            self.assertEqual(
                departments_for_agent(root, "main"),
                ["research", "experiments", "formulas", "knowledge", "code"],
            )
            with self.assertRaisesRegex(ValueError, "outside this agent"):
                departments_for_agent(root, "lit", ["code"])
            with self.assertRaisesRegex(ValueError, "not registered"):
                departments_for_agent(root, "ghost")

    def test_department_aliases_follow_registered_principal_scope(self):
        self.assertEqual(
            departments_for_principal("research"),
            ["research", "experiments", "formulas", "knowledge"],
        )
        self.assertEqual(
            departments_for_principal("main"),
            ["research", "experiments", "formulas", "knowledge", "code"],
        )
        self.assertEqual(departments_for_principal("code"), ["code"])
        self.assertEqual(departments_for_principal("unknown"), [])

    def test_inbox_uses_all_research_audiences_and_paginates_without_losing_counts(self):
        conn = make_db()
        recipients = [
            "department:research",
            "department:experiments",
            "department:formulas",
            "department:knowledge",
            "department:code",
        ]
        for i, recipient in enumerate(recipients, 1):
            insert_message(
                conn, mid=f"m-{i}", sender="main", recipient=recipient, created_at=i
            )
        research_departments = departments_for_principal("research")
        page_one = load_agent_inbox(
            conn, "lit", research_departments, limit=2, offset=0, now_mono=10
        )
        page_two = load_agent_inbox(
            conn, "lit", research_departments, limit=2, offset=2, now_mono=10
        )
        self.assertEqual(page_one["pending_count"], 4)
        self.assertEqual(page_one["unread_count"], 4)
        self.assertEqual(page_one["message_count"], 2)
        self.assertEqual(page_one["next_offset"], 2)
        self.assertEqual(page_two["next_offset"], None)
        self.assertEqual(
            [m["id"] for m in page_one["messages"] + page_two["messages"]],
            ["m-1", "m-2", "m-3", "m-4"],
        )
        main_inbox = load_agent_inbox(
            conn, "main", departments_for_principal("main"), limit=10, now_mono=10
        )
        self.assertEqual(main_inbox["pending_count"], 5)
        conn.close()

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
            conn, mid="m-long", sender="main", recipient="department:research",
            body=long_body, created_at=1,
        )
        inbox = load_agent_inbox(
            conn, "lit", departments_for_principal("research"), now_mono=10
        )
        self.assertTrue(inbox["messages"][0]["body_truncated"])
        message = get_agent_message(
            conn, "lit", "m-long", departments_for_principal("research"), now_mono=10
        )
        self.assertEqual(message["status"], "FOUND")
        self.assertEqual(message["message"]["body"], long_body)
        self.assertFalse(message["message"]["body_truncated"])
        self.assertIsNone(conn.execute(
            "SELECT read_at FROM message_receipts WHERE message_id='m-long'"
        ).fetchone())
        denied = get_agent_message(conn, "other-worker", "m-long", ["code"], now_mono=10)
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

    def test_acknowledged_blockers_and_flag_only_rows_are_not_pending(self):
        conn = make_db()
        insert_message(
            conn, mid="m-acked-blocker", sender="main", recipient="worker",
            requires_read=1, requires_ack=1,
            blocks_claim=1, blocks_submit=1, halt=1,
        )
        # ControlPlane2.ack() fills read_at through COALESCE as well as ack_at.
        conn.execute(
            "INSERT INTO message_receipts(message_id,agent_id,read_at,ack_at) "
            "VALUES(?,?,?,?)",
            ("m-acked-blocker", "worker", "2026-12-22T00:01:00Z", "2026-12-22T00:02:00Z"),
        )
        insert_message(
            conn, mid="m-flag-only", sender="main", recipient="worker",
            requires_read=0, requires_ack=0,
            blocks_claim=1, blocks_submit=1, halt=1,
        )
        inbox = load_agent_inbox(conn, "worker", "experiments", now_mono=10)
        self.assertEqual(inbox["messages"], [])
        self.assertEqual(inbox["pending_count"], 0)
        self.assertEqual(inbox["unread_count"], 0)
        self.assertEqual(inbox["awaiting_ack_count"], 0)
        conn.close()

    def test_unacked_blockers_stay_pending_after_read_and_keep_pagination_counts(self):
        conn = make_db()
        for mid, created_at in (("m-blocker-1", 1), ("m-blocker-2", 2)):
            insert_message(
                conn, mid=mid, sender="main", recipient="worker", created_at=created_at,
                requires_read=1, requires_ack=1, blocks_claim=1,
            )
            conn.execute(
                "INSERT INTO message_receipts(message_id,agent_id,read_at) VALUES(?,?,?)",
                (mid, "worker", "2026-12-22T00:01:00Z"),
            )
        page_one = load_agent_inbox(
            conn, "worker", "experiments", limit=1, offset=0, now_mono=10
        )
        page_two = load_agent_inbox(
            conn, "worker", "experiments", limit=1, offset=1, now_mono=10
        )
        self.assertEqual(page_one["pending_count"], 2)
        self.assertEqual(page_one["awaiting_ack_count"], 2)
        self.assertEqual(page_one["unread_count"], 0)
        self.assertEqual(page_one["next_offset"], 1)
        self.assertIsNone(page_two["next_offset"])
        self.assertEqual(
            [m["id"] for m in page_one["messages"] + page_two["messages"]],
            ["m-blocker-1", "m-blocker-2"],
        )
        self.assertTrue(all(m["awaiting_ack"] == 1 for m in page_one["messages"] + page_two["messages"]))

        conn.execute(
            "UPDATE message_receipts SET ack_at=? WHERE message_id=? AND agent_id=?",
            ("2026-12-22T00:02:00Z", "m-blocker-1", "worker"),
        )
        remaining = load_agent_inbox(conn, "worker", "experiments", now_mono=10)
        self.assertEqual(remaining["pending_count"], 1)
        self.assertEqual([m["id"] for m in remaining["messages"]], ["m-blocker-2"])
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

    def test_literature_crosswalk_resolves_formula_refs_and_one_hop_atoms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "kg").mkdir()
            (root / "literature" / "map").mkdir(parents=True)
            (root / "kg" / "lit-refs.json").write_text(json.dumps({
                "version": 1,
                "map": {"F-1": ["ATOM-1"]},
            }), encoding="utf-8")
            atoms = [
                {
                    "atom": "ATOM-1", "statement": "Measured relation between damage and repair.",
                    "kind": "measurement", "confidence": "medium",
                    "conditions": ["in vitro", "fixed nutrient supply"],
                    "works": [{"doi": "10.0000/example", "locator": "Table 2", "quote": "observed response"}],
                    "kg_ref": ["L-1"],
                },
                {
                    "atom": "ATOM-2", "statement": "Independent neighbour atom.",
                    "kind": "condition", "confidence": "low",
                    "conditions": ["same organism"],
                    "works": [{"doi": "10.0000/other", "locator": "Fig. 1"}],
                    "kg_ref": ["L-2"],
                },
                {
                    "atom": "ATOM-3", "statement": "Unrelated atom.",
                    "kind": "gap", "confidence": "low",
                    "conditions": [], "works": [], "kg_ref": [],
                },
            ]
            edges = [
                {"from": "ATOM-1", "to": "ATOM-2", "type": "refines", "note": "same condition"},
                {"from": "ATOM-2", "to": "ATOM-3", "type": "analogous", "note": "not one hop from seed"},
            ]
            (root / "literature" / "map" / "atoms.jsonl").write_text(
                "\n".join(json.dumps(x) for x in atoms) + "\n", encoding="utf-8"
            )
            (root / "literature" / "map" / "edges.jsonl").write_text(
                "\n".join(json.dumps(x) for x in edges) + "\n", encoding="utf-8"
            )
            result = load_literature_context(
                root, ["F-1"], known_kg_ids={"F-1"}
            )
            self.assertEqual(result["status"], "LOADED")
            self.assertEqual(result["resolved_references"], ["F-1"])
            self.assertEqual(result["resolved_reference_map"]["F-1"], ["ATOM-1"])
            self.assertEqual(result["resolved_atoms"], ["ATOM-1"])
            self.assertEqual(
                result["context_atom_ids"], ["ATOM-1", "ATOM-2"]
            )
            self.assertEqual(len(result["edges"]), 1)
            atom = result["atoms"][0]
            self.assertEqual(atom["confidence"], "medium")
            self.assertEqual(atom["works"][0]["doi"], "10.0000/example")
            self.assertIn("statement", atom)
            doi_result = load_literature_context(root, ["doi:10.0000/example"])
            self.assertEqual(doi_result["resolved_atoms"], ["ATOM-1"])
            locator_result = load_literature_context(root, ["locator:L-1"])
            self.assertEqual(locator_result["resolved_atoms"], ["ATOM-1"])
            self.assertIn("does not promote a KG claim, formula or experiment", result["epistemic_note"])

    def test_literature_context_distinguishes_unmapped_kg_from_unknown_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "kg").mkdir()
            (root / "literature" / "map").mkdir(parents=True)
            (root / "kg" / "lit-refs.json").write_text(
                json.dumps({"version": 1, "map": {}}), encoding="utf-8"
            )
            (root / "literature" / "map" / "atoms.jsonl").write_text("", encoding="utf-8")
            (root / "literature" / "map" / "edges.jsonl").write_text("", encoding="utf-8")
            result = load_literature_context(
                root, ["F-999", "doi:10.0000/missing"], known_kg_ids={"F-999"}
            )
            self.assertEqual(result["status"], "PARTIAL")
            self.assertEqual(result["unmapped_kg_refs"], ["F-999"])
            self.assertEqual(result["unresolved_refs"], ["doi:10.0000/missing"])

    def test_literature_duplicate_atom_id_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "kg").mkdir()
            (root / "literature" / "map").mkdir(parents=True)
            (root / "kg" / "lit-refs.json").write_text(
                json.dumps({"version": 1, "map": {}}), encoding="utf-8"
            )
            duplicate = {"atom": "ATOM-X", "statement": "duplicate"}
            (root / "literature" / "map" / "atoms.jsonl").write_text(
                json.dumps(duplicate) + "\n" + json.dumps(duplicate) + "\n",
                encoding="utf-8",
            )
            (root / "literature" / "map" / "edges.jsonl").write_text("", encoding="utf-8")
            result = load_literature_context(root, ["ATOM-X"])
            self.assertEqual(result["status"], "INVALID_INDEX")
            self.assertEqual(result["atoms"], [])

    def test_literature_map_unavailable_is_not_reported_as_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = load_literature_context(Path(tmp), ["F-1"])
            self.assertEqual(result["status"], "UNAVAILABLE")
            self.assertTrue(result["missing_paths"])

    def test_live_formula_resolves_to_literature_and_keeps_math(self):
        repo_root = Path(__file__).resolve().parents[2]
        result = resolve_research_references(repo_root, ["F-003"])
        self.assertEqual(result["status"], "fresh_index")
        formula = next(node for node in result["nodes"] if node["id"] == "F-003")
        self.assertTrue(formula["math"]["latex"])
        self.assertTrue(formula["literature_refs"])
        literature = result["literature"]
        self.assertEqual(literature["status"], "LOADED")
        self.assertIn("B22-01-0001", literature["resolved_atoms"])
        atom = next(a for a in literature["atoms"] if a["atom"] == "B22-01-0001")
        self.assertTrue(atom["works"][0].get("doi"))
        self.assertTrue(atom["conditions"])
        self.assertIn("confidence", atom)

    def test_cli_limit_and_role_validation(self):
        with self.assertRaises(ValueError):
            load_agent_inbox(make_db(), "worker", "experiments", limit=101)
        with self.assertRaises(ValueError):
            load_agent_inbox(make_db(), "worker", ["unknown"])
        with self.assertRaises(ValueError):
            build_research_cycle("not-a-role")


if __name__ == "__main__":
    unittest.main()

