"""P-135: main двигает очередь механизмом, а голова очереди не держится зомби-клеймом.

Два урока, оба про одно: до 04.12 «main владеет очередями» (§18 п.8) не имело
механизма для `control.db` — двигать приоритет можно было только прямым sqlite,
то есть мимо единственного писателя. А голова очереди могла стоять на задаче,
которая `ready`, но `claimed_by` чужой: `claim` её отдавал, `release` и `reap`
не чинили, потому что статус уже был `ready`. Агент получал чужую задачу, а
нужная ждала за ней.

Тесты проверяют обе стороны: правка приоритета записывается с причиной и следом
в аудите, а отказ (пустая причина, приоритет вне диапазона, неизвестная задача)
не оставляет частичных следов; зомби-клейм снимается в той же транзакции claim,
в которой задача выдаётся.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.v2_ops import (  # noqa: E402
    BadRequest, ControlPlane2, NotFound)
from lab.tests.test_v2_ops import Clock, make_task  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="lab-rep-"))
        self.clock = Clock()
        self.cp = ControlPlane2(self.dir / "control.sqlite3",
                               artifacts=self.dir / "artifacts",
                               wall=self.clock.wall, mono=self.clock.mono)
        self.cp.init()
        self.cp.register_agent("main")
        self.cp.register_agent("exper")

    def tearDown(self):
        self.cp.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def db(self):
        return self.cp.connect()

    def priority(self, tid: str) -> int:
        return int(self.db().execute(
            "SELECT priority FROM tasks WHERE id=?", (tid,)).fetchone()["priority"])

    def claimed_by(self, tid: str):
        return self.db().execute(
            "SELECT claimed_by FROM tasks WHERE id=?", (tid,)).fetchone()["claimed_by"]


class ReprioritizeTest(Base):
    def setUp(self):
        super().setUp()
        self.cp.publish_task(make_task("EXP-2026-9000", dept="experiments", priority=1))

    def test_priority_changes_and_audit_names_both_values(self):
        res = self.cp.reprioritize("EXP-2026-9000", 7, "D-Q13 один на ногу цели", actor="main")
        self.assertTrue(res["changed"])
        self.assertEqual(res["from"], 1)
        self.assertEqual(self.priority("EXP-2026-9000"), 7)
        row = self.db().execute(
            "SELECT details_json FROM audit_events WHERE action='task.reprioritized' "
            "AND entity_id=?", ("EXP-2026-9000",)).fetchone()
        self.assertIsNotNone(row, "правка приоритета не оставила следа в аудите")
        payload = row["details_json"]
        self.assertIn('"from":1', payload.replace(" ", ""))
        self.assertIn("D-Q13", payload)

    def test_reason_is_mandatory(self):
        with self.assertRaises(BadRequest):
            self.cp.reprioritize("EXP-2026-9000", 7, "   ", actor="main")
        self.assertEqual(self.priority("EXP-2026-9000"), 1, "отказ не должен был менять приоритет")

    def test_priority_outside_range_refused(self):
        for bad in (-1, 101):
            with self.assertRaises(BadRequest):
                self.cp.reprioritize("EXP-2026-9000", bad, "проверка границы", actor="main")
        self.assertEqual(self.priority("EXP-2026-9000"), 1)

    def test_unknown_task_refused(self):
        with self.assertRaises(NotFound):
            self.cp.reprioritize("EXP-2026-9999", 3, "нет такой задачи", actor="main")

    def test_same_priority_is_no_op_without_audit_noise(self):
        res = self.cp.reprioritize("EXP-2026-9000", 1, "уже так", actor="main")
        self.assertFalse(res["changed"])
        n = self.db().execute(
            "SELECT COUNT(*) FROM audit_events WHERE action='task.reprioritized'").fetchone()[0]
        self.assertEqual(n, 0)

    def test_claim_order_follows_priority_not_age(self):
        """Порядок очереди — по приоритету (больше = раньше), и правка его меняет."""
        self.cp.publish_task(make_task("EXP-2026-9001", dept="experiments", priority=1))
        first = self.cp.claim("exper", "i1", "experiments", idem_key="k1")
        self.assertEqual(first["claimed"]["task_id"], "EXP-2026-9000")
        self.cp.reprioritize("EXP-2026-9001", 9, "балл импакта выше", actor="main")
        release = self.db().execute(
            "SELECT lease_id, lease_epoch FROM leases WHERE agent_id='exper' "
            "AND state='active'").fetchone()
        self.cp.release(release["lease_id"], release["lease_epoch"], "exper", "освобождаю")
        second = self.cp.claim("exper", "i1", "experiments", idem_key="k2")
        self.assertEqual(second["claimed"]["task_id"], "EXP-2026-9001",
                         "после правки приоритета очередь обязана отдать 1001")


class ZombieClaimTest(Base):
    def setUp(self):
        super().setUp()
        self.cp.publish_task(make_task("EXP-2026-9002", dept="experiments", priority=5))

    def test_ready_with_foreign_claimed_by_is_reissued_and_reassigned(self):
        """`ready` + чужой `claimed_by` без аренды — не «занято», а мусор метаданных."""
        c = self.db()
        c.execute("UPDATE tasks SET claimed_by='ghost' WHERE id='EXP-2026-9002'")
        c.commit()
        got = self.cp.claim("exper", "i1", "experiments", idem_key="k")
        self.assertEqual(got["claimed"]["task_id"], "EXP-2026-9002")
        self.assertEqual(self.claimed_by("EXP-2026-9002"), "exper",
                         "claim обязан переписать claimed_by на реального держателя")

    def test_expired_lease_clears_stale_owner_even_when_other_task_claimed(self):
        """Задача с истёкшей арендой обязана потерять `claimed_by`, а не притворяться занятой.

        До правки `claim` возвращал её в `ready`, но оставлял `claimed_by` прежнего
        агента: для всех, кто читает очередь, она выглядела чужой и «трогать нельзя»,
        хотя аренды не было. Проверка ловит именно метаданные: claim берёт ДРУГУЮ
        задачу, а брошенная обязана остаться без владельца.
        """
        c = self.db()
        c.execute("UPDATE tasks SET status='claimed', claimed_by='ghost', "
                  "lease_expires_at_mono=? WHERE id='EXP-2026-9002'",
                  (self.clock.mono() - 1,))
        c.commit()
        self.cp.publish_task(make_task("EXP-2026-9003", dept="experiments", priority=9))
        got = self.cp.claim("exper", "i1", "experiments", idem_key="k")
        self.assertEqual(got["claimed"]["task_id"], "EXP-2026-9003")
        self.assertIsNone(self.claimed_by("EXP-2026-9002"),
                          "истёкшая аренда оставила чужой claimed_by: задача выглядит занятой")
        nxt = self.cp.claim("exper", "i1", "experiments", idem_key="k2")
        self.assertEqual(nxt["claimed"]["task_id"], "EXP-2026-9002")


if __name__ == "__main__":
    unittest.main()
