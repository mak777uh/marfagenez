from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from lab.service.v2_ops import ControlPlane2


class MainIdleSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cp = ControlPlane2(Path(self.tmp.name) / "control.db")
        self.cp.init()

    def tearDown(self):
        self.cp.close()
        self.tmp.cleanup()

    def _insert_task(self, task_id: str, status: str, claimed_by: str | None = None):
        c = self.cp.connect()
        c.execute(
            "INSERT INTO tasks (id,department,status,current_version,created_at,claimed_by) VALUES (?,?,?,?,?,?)",
            (task_id, "formulas", status, 1, "2026-11-30T00:00:00Z", claimed_by),
        )

    def test_empty_existing_control_plane_is_idle(self):
        snapshot = self.cp.refinement_idle_snapshot()
        self.assertTrue(snapshot["idle"])
        self.assertEqual(snapshot["blockers"]["schema"], 0)
        self.assertTrue(snapshot["audit_chain_ok"])

    def test_waiting_main_task_blocks_idle(self):
        self._insert_task("MATH-1", "waiting_main")
        snapshot = self.cp.refinement_idle_snapshot()
        self.assertFalse(snapshot["idle"])
        self.assertEqual(snapshot["blockers"]["main_tasks"], 1)

    def test_unread_main_message_blocks_idle(self):
        self.cp.send_message({
            "id": "MSG-1", "sender": "agent-a", "recipient": "main",
            "body": "Review this result", "requires_read": True,
        })
        snapshot = self.cp.refinement_idle_snapshot()
        self.assertFalse(snapshot["idle"])
        self.assertEqual(snapshot["blockers"]["main_messages"], 1)

    def test_unreviewed_proposal_blocks_idle(self):
        raw = json.dumps({"title": "proposal"}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(raw.encode()).hexdigest()
        c = self.cp.connect()
        c.execute(
            "INSERT INTO proposals (id,author,revision,status,payload_json,payload_sha256,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)",
            ("PROP-1", "agent-a", 1, "submitted", raw, digest, "2026-11-30T00:00:00Z", "2026-11-30T00:00:00Z"),
        )
        snapshot = self.cp.refinement_idle_snapshot()
        self.assertFalse(snapshot["idle"])
        self.assertEqual(snapshot["blockers"]["proposals"], 1)

    def test_ready_task_and_worker_claim_do_not_count_as_main_review(self):
        self._insert_task("FORMULA-READY", "ready")
        self._insert_task("FORMULA-CLAIMED", "claimed", "agent-b")
        snapshot = self.cp.refinement_idle_snapshot()
        self.assertTrue(snapshot["idle"])
        self.assertEqual(snapshot["nonblocking"]["ready_tasks"], 1)
        self.assertEqual(snapshot["nonblocking"]["worker_claimed_tasks"], 1)
        self.assertEqual(snapshot["blockers"]["claim_integrity"], 0)
        self.assertEqual(snapshot["blockers"]["main_claims"], 0)

    def test_ownerless_claim_is_a_fail_closed_blocker(self):
        self._insert_task("ORPHAN-CLAIM", "claimed")
        snapshot = self.cp.refinement_idle_snapshot()
        self.assertFalse(snapshot["idle"])
        self.assertEqual(snapshot["blockers"]["claim_integrity"], 1)

    def test_changes_requested_proposal_waits_for_author_not_main(self):
        raw = json.dumps({"title": "proposal"}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(raw.encode()).hexdigest()
        c = self.cp.connect()
        c.execute(
            "INSERT INTO proposals (id,author,revision,status,payload_json,payload_sha256,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)",
            ("PROP-CHANGES", "agent-a", 1, "changes_requested", raw, digest, "2026-11-30T00:00:00Z", "2026-11-30T00:00:00Z"),
        )
        snapshot = self.cp.refinement_idle_snapshot()
        self.assertTrue(snapshot["idle"])
        self.assertEqual(snapshot["blockers"]["proposals"], 0)
