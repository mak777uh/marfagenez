"""lab/tests/test_lease_wall_clock.py — стенное поле `expires_at` lease не врёт.

Повод (P-081, 03.12.2026): в `INSERT` таблицы `leases` на месте `expires_at`
подставлялось `issued_at`, то есть стенная колонка утверждала «срок истёк в момент
выдачи», тогда как монотонная (`expires_at_mono`) считалась правильно. Замер на
`lab/state/control.db`: 60 из 100 lease имели `expires_at == issued_at`; у аренды
`LEASE-565794e9fed4` (задача `EXP-2026-4110`, `exper-2`) обе колонки равны
`2026-12-03T14:07:20Z`, хотя монотонный срок — ещё два часа.

Почему это дефект, а не косметика: по стенным часам судит `reap` для lease без
`boot_id` (правило P-076), а ещё их читают люди и отчёты. Две колонки об одном
сроке говорили разное, и «аренда мертва» зависело от того, какую читают.

Обратная сторона проверяется тут же: срок в ответе `claim` и срок в БД — одно и
то же число, и оба равны `issued_at + ttl_seconds`.

Запуск: python3 -m unittest lab.tests.test_lease_wall_clock -v
"""
from __future__ import annotations

import datetime
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.v2_ops import ControlPlane2  # noqa: E402
from lab.tests.test_control import LEASE_SPEC, make_task  # noqa: E402


def parse_utc(value: str) -> datetime.datetime:
    return datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=datetime.timezone.utc)


class LeaseWallClock(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="lab-lease-wall-"))
        self.t = 1_000_000.0
        self.cp = ControlPlane2(self.dir / "control.sqlite3",
                                artifacts=self.dir / "artifacts",
                                wall=lambda: self.t, mono=lambda: 5_000.0)
        self.cp.init()

    def tearDown(self):
        self.cp.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_expires_at_equals_issued_plus_ttl(self):
        """Стенной срок в БД и в ответе claim — issued_at + ttl, а не issued_at."""
        published = self.cp.publish_task(make_task("KG-2026-9001"))
        self.assertEqual(published["version"], 1)
        claimed = self.cp.claim("probe", "instance-probe", "knowledge", idem_key="wall-1")
        lease_id = claimed["claimed"]["lease_id"]

        row = self.cp.connect().execute(
            "SELECT issued_at, expires_at, issued_at_mono, expires_at_mono "
            "FROM leases WHERE lease_id=?", (lease_id,)).fetchone()
        ttl = LEASE_SPEC["ttl_seconds"]

        self.assertNotEqual(row["expires_at"], row["issued_at"],
                            "expires_at не может совпадать с issued_at: срок обнулён")
        wall_delta = (parse_utc(row["expires_at"]) - parse_utc(row["issued_at"])).total_seconds()
        self.assertEqual(wall_delta, ttl, "стенный срок обязан быть issued_at + ttl")
        self.assertEqual(row["expires_at_mono"] - row["issued_at_mono"], ttl,
                         "монотонный срок — тот же ttl, иначе две колонки расходятся")
        self.assertEqual(claimed["claimed"]["expires_at"], row["expires_at"],
                         "ответ claim обязан называть тот же срок, что лежит в БД")

    def test_heartbeat_keeps_wall_and_mono_in_step(self):
        """После heartbeat обе колонки по-прежнему про один и тот же срок."""
        self.cp.publish_task(make_task("KG-2026-9002"))
        claimed = self.cp.claim("probe", "instance-probe", "knowledge", idem_key="wall-2")
        lease_id = claimed["claimed"]["lease_id"]
        self.cp.heartbeat(lease_id, claimed["claimed"]["lease_epoch"], "probe")

        row = self.cp.connect().execute(
            "SELECT issued_at, expires_at, issued_at_mono, expires_at_mono "
            "FROM leases WHERE lease_id=?", (lease_id,)).fetchone()
        self.assertNotEqual(row["expires_at"], row["issued_at"])
        self.assertEqual(row["expires_at_mono"] - row["issued_at_mono"],
                         LEASE_SPEC["ttl_seconds"])


if __name__ == "__main__":
    unittest.main()
