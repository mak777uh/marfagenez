"""lab/tests/test_reap_clock.py — срок lease не зависит от того, что часы сбросились.

Повод (P-076, 03.12): lease `LEASE-44d8bce0e4e4` был просрочен на 43 минуты по стенным
часам, а `reap` вернул `{"expired": 0}` — потому что сравнивал `expires_at_mono` с
монотонными часами НОВОГО процесса. После перезапуска WSL монотонное число меньше
записанного, условие `expires_at_mono < now_mono` ложно, и мёртвый lease живёт вечно,
держа задачу в `claimed`. Колонка `boot_id` в схеме была заведена ровно для этого и
не заполнялась ни разу (99 lease, все NULL).

Правило теперь: lease истекает, если (а) прошёл монотонный срок в ТОЙ ЖЕ загрузке,
(б) он выдан в другой загрузке (`boot_id` не совпадает), либо (в) `boot_id` пуст, а
стенные часы говорят «просрочен». Обратное тоже верно: живой lease в тех же условиях
не истекает.

Запуск: python3 -m unittest lab.tests.test_reap_clock -v
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.v2_ops import ControlPlane2  # noqa: E402

SQL = ("INSERT OR REPLACE INTO leases (lease_id,task_id,task_version,attempt_id,"
       "lease_epoch,agent_id,instance_id,boot_id,issued_at,issued_at_mono,"
       "expires_at,expires_at_mono,max_expires_at,max_expires_at_mono,state) "
       "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")


class ReapAcrossReboot(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="lab-reap-"))
        self.mono = time.monotonic()
        self.cp = ControlPlane2(self.dir / "control.sqlite3",
                                artifacts=self.dir / "artifacts",
                                wall=time.time, mono=lambda: self.mono)
        self.cp.init()
        self.now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.future = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600))
        self.past = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 3600))

    def tearDown(self):
        self.cp.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def _lease(self, lid: str, boot: str | None, expires_at: str, n: int) -> None:
        c = self.cp.connect()
        # задача — до lease: leases.task_id ссылается на tasks.id (FOREIGN KEY),
        c.execute("INSERT OR REPLACE INTO tasks (id,department,status,priority,"
                  "current_version,lease_epoch,created_at) VALUES (?,?,?,?,?,?,?)",
                  (f"TASK-{n}", "experiments", "claimed", 1, 1, n, self.now))
        # leases.task_version ссылается на task_versions(task_id,version) — версия тоже нужна
        c.execute("INSERT OR REPLACE INTO task_versions (task_id,version,task_version_sha256,"
                  "payload_json,published_by,published_at,lease_json) VALUES (?,?,?,?,?,?,?)",
                  (f"TASK-{n}", 1, "sha", "{}", "probe", self.now,
                   '{"ttl_seconds": 600, "max_attempts": 1}'))
        c.execute(SQL, (lid, f"TASK-{n}", 1, f"{lid}-a1", n, "probe", "probe", boot,
                        self.now, self.mono, expires_at, self.mono + 3600,
                        expires_at, self.mono + 7200, "active"))
        c.commit()

    def _state(self, lid: str) -> str:
        c = self.cp.connect()
        row = c.execute("SELECT state FROM leases WHERE lease_id=?", (lid,)).fetchone()
        return row["state"] if row else "missing"

    def test_same_boot_future_survives_and_others_expire(self):
        """Четыре случая одной таблицей: что должно истечь и что обязано остаться."""
        with mock.patch("lab.service.control.current_boot_id", return_value="BOOT-NOW"):
            self._lease("LEASE-A-SAME", "BOOT-NOW", self.future, 1)   # живой
            self._lease("LEASE-B-OLD", "BOOT-OLD", self.future, 2)    # из прошлой загрузки
            self._lease("LEASE-C-NULL-PAST", None, self.past, 3)      # старая запись, просрочена
            self._lease("LEASE-D-NULL-FUT", None, self.future, 4)     # старая запись, живая
            out = self.cp.reap()

        self.assertEqual(out["expired"], 2, "истечь должны ровно два lease")
        self.assertEqual(self._state("LEASE-A-SAME"), "active")
        self.assertEqual(self._state("LEASE-B-OLD"), "expired")
        self.assertEqual(self._state("LEASE-C-NULL-PAST"), "expired")
        self.assertEqual(self._state("LEASE-D-NULL-FUT"), "active")

    def test_task_returns_to_ready_with_attempt_expired(self):
        """Задача с истёкшим lease возвращается в очередь, а попытка помечается reaper."""
        with mock.patch("lab.service.control.current_boot_id", return_value="BOOT-NOW"):
            self._lease("LEASE-E", "BOOT-OLD", self.future, 5)
            c = self.cp.connect()
            c.execute("INSERT OR REPLACE INTO attempts (attempt_id,task_id,task_version,"
                      "attempt_no,lease_id,lease_epoch,agent_id,started_at,status) "
                      "VALUES (?,?,?,?,?,?,?,?,?)",
                      ("LEASE-E-a1", "TASK-5", 1, 1, "LEASE-E", 5, "probe", self.now, "claimed"))
            c.commit()
            self.cp.reap()
            row = c.execute("SELECT status, claimed_by FROM tasks WHERE id=?", ("TASK-5",)).fetchone()
            att = c.execute("SELECT status, failure_reason FROM attempts WHERE attempt_id=?",
                            ("LEASE-E-a1",)).fetchone()

        self.assertEqual(row["status"], "ready")
        self.assertIsNone(row["claimed_by"])
        self.assertEqual(att["status"], "expired")
        self.assertEqual(att["failure_reason"], "reaper")

    def test_same_boot_expiry_still_works(self):
        """Монотонный путь не сломан: в ТОЙ ЖЕ загрузке просроченный lease истекает."""
        with mock.patch("lab.service.control.current_boot_id", return_value="BOOT-NOW"):
            self._lease("LEASE-F", "BOOT-NOW", self.future, 6)
            # сдвигаем «текущее» монотонное время за пределы срока
            self.mono += 7200
            out = self.cp.reap()
        self.assertEqual(out["expired"], 1)
        self.assertEqual(self._state("LEASE-F"), "expired")

    def test_reap_is_idempotent(self):
        with mock.patch("lab.service.control.current_boot_id", return_value="BOOT-NOW"):
            self._lease("LEASE-G", "BOOT-OLD", self.future, 7)
            first = self.cp.reap()
            second = self.cp.reap()
        self.assertEqual(first["expired"], 1)
        self.assertEqual(second["expired"], 0)

    def test_claim_records_boot_id(self):
        """Новый lease обязан нести boot_id: без него следующая перезагрузка снова всё сломает."""
        with mock.patch("lab.service.control.current_boot_id", return_value="BOOT-NOW"):
            c = self.cp.connect()
            c.execute("INSERT OR REPLACE INTO tasks (id,department,status,priority,"
                      "current_version,lease_epoch,created_at) VALUES (?,?,?,?,?,?,?)",
                      ("EXP-2026-9999", "experiments", "ready", 1, 1, 0, self.now))
            c.commit()
        c = self.cp.connect()
        lease_json = {"ttl_seconds": 600, "max_attempts": 1}
        c.execute("INSERT OR REPLACE INTO task_versions (task_id,version,task_version_sha256,"
                  "payload_json,published_by,published_at,lease_json) VALUES (?,?,?,?,?,?,?)",
                  ("EXP-2026-9999", 1, "sha", "{}", "probe", self.now,
                   __import__("json").dumps(lease_json)))
        c.commit()
        out = self.cp.claim("probe", "probe-0", "experiments", "idem-boot-id")
        lease_id = out["claimed"]["lease_id"]
        c = self.cp.connect()
        row = c.execute("SELECT boot_id FROM leases WHERE lease_id=?", (lease_id,)).fetchone()
        self.assertTrue(row["boot_id"], "lease без boot_id снова сделает reap слепым")


if __name__ == "__main__":
    unittest.main()
