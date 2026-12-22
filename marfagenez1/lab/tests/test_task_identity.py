"""lab/tests/test_task_identity.py — ID задачи и департамент (X-05, D-06).

Департамент `code` был влит (`68116ef4`), но канонический `CODE-YYYY-NNNN`
не публиковался: `TASK_ID_RE` и `new_task_id` не содержали `CODE`.
Здесь зафиксировано: `CODE` публикуется, legacy `P*`/`S*` по-прежнему
принимается, а канонический префикс обязан совпадать с департаментом.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.v2_ops import BadRequest, ControlPlane2  # noqa: E402

LEASE_SPEC = {"ttl_seconds": 120, "heartbeat_seconds": 30,
              "max_attempts": 3, "max_lease_seconds": 200}


def make_task(tid: str, dept: str = "knowledge", **kw):
    return {
        "id": tid, "department": dept, "title": f"задача {tid}",
        "write_scope": ["results/"],
        "spec": {"mode": "verify_value", "required_evidence": ["quote"]},
        "validators": [{"profile": "knowledge-map-v1", "version": "1.0.0"}],
        "dependencies": [], "lease": dict(LEASE_SPEC), "priority": 5,
        "base_commit": "6a9fa461", "network_profile": "none",
        "budget": {"cpu_seconds": 600, "ram_bytes": 1, "disk_bytes": 1_048_576,
                   "network_allowlist": []},
        "tags": [], **kw,
    }


class TestTaskIdentity(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="task-id-"))
        self.cp = ControlPlane2(self.dir / "control.sqlite3",
                               artifacts=self.dir / "artifacts",
                               wall=lambda: 1_000_000.0, mono=lambda: 1_000_000.0)
        self.cp.init()

    def test_code_task_publishes(self):
        out = self.cp.publish_task(make_task("CODE-2026-0011", "code"))
        self.assertEqual(out["task_id"], "CODE-2026-0011")

    def test_legacy_identifier_still_publishes(self):
        out = self.cp.publish_task(make_task("S1-20261126T012345-main", "knowledge"))
        self.assertEqual(out["task_id"], "S1-20261126T012345-main")

    def test_canonical_prefix_must_match_department(self):
        cases = (
            ("KG-2026-0101", "code"),
            ("EXP-2026-0901", "knowledge"),
            ("CODE-2026-0012", "knowledge"),
            ("MATH-2026-0001", "experiments"),
        )
        for tid, dept in cases:
            with self.subTest(tid=tid, dept=dept):
                with self.assertRaisesRegex(BadRequest, "не совпадает с департаментом"):
                    self.cp.publish_task(make_task(tid, dept))
