"""lab/tests/test_pipeline_retry.py — конвейер не стоит после исчерпания попыток (P-084).

Два правила проверяются оба:

1. `retried` считает бюджет попыток ПО ТЕКУЩЕЙ ВЕРСИИ задачи, а не по `task_id` через все
   версии. Иначе новая версия с `max_attempts` бесполезна: попытки старых версий исчерпывают
   её бюджет до `claim`, и задача навсегда остаётся в `manual_review`.
2. Публикация новой версии возвращает задачу из `manual_review` в `ready` (новый бюджет —
   новое состояние), с событием `task.reopened_by_version` в аудите.

Обратная сторона тоже проверяется: если у ТЕКУЩЕЙ версии попытки исчерпаны, `retried`
отказывает — правило не превращается в «всегда разрешено».
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.control import BadRequest  # noqa: E402
from lab.service.v2_ops import ControlPlane2  # noqa: E402
from lab.tests.test_control import make_task  # noqa: E402


class PipelineRetry(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="lab-pipeline-"))
        self.cp = ControlPlane2(self.dir / "control.sqlite3",
                                artifacts=self.dir / "artifacts")
        self.cp.init()

    def tearDown(self):
        self.cp.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def _publish(self, tid="EXP-2026-9301", version=1, *, supersedes=None, attempts=1):
        payload = make_task(tid, dept="experiments")
        payload["version"] = version
        payload["lease"] = dict(payload["lease"])
        payload["lease"]["max_attempts"] = attempts
        payload["published_by"] = "main"
        if supersedes is not None:
            payload["supersedes_version"] = supersedes
            payload["change_reason"] = "новая версия: бюджет попыток"
        return self.cp.publish_task(payload)

    def _spend_attempt(self, tid, version, n):
        c = self.cp.connect()
        for i in range(n):
            c.execute(
                "INSERT INTO attempts (attempt_id,task_id,task_version,attempt_no,lease_id,"
                "lease_epoch,agent_id,started_at,status) VALUES (?,?,?,?,?,?,?,?,'expired')",
                (f"{tid}-v{version}-a{n + i}", tid, version, n + i + 1,
                 f"LEASE-{tid}-{version}-{i}", 1, "probe", "2026-12-03T00:00:00Z"))
        c.commit()

    def _status(self, tid):
        return self.cp.connect().execute(
            "SELECT status,current_version FROM tasks WHERE id=?", (tid,)).fetchone()

    def test_publish_new_version_reopens_manual_review(self):
        self._publish(version=1, attempts=1)
        c = self.cp.connect()
        c.execute("UPDATE tasks SET status='manual_review' WHERE id='EXP-2026-9301'")
        c.commit()
        self.assertEqual(self._status("EXP-2026-9301")["status"], "manual_review")

        self._publish(version=2, supersedes=1, attempts=3)
        row = self._status("EXP-2026-9301")
        self.assertEqual(row["status"], "ready")
        self.assertEqual(row["current_version"], 2)
        events = [r["action"] for r in self.cp.connect().execute(
            "SELECT action FROM audit_events WHERE entity_id='EXP-2026-9301'")]
        self.assertIn("task.reopened_by_version", events)

    def test_retried_counts_budget_of_current_version(self):
        self._publish(version=1, attempts=1)
        self._spend_attempt("EXP-2026-9301", 1, 1)          # старые попытки — на v1
        # публикация v2 сама возвращает задачу в ready — это первое правило;
        # здесь проверяется второе: после новой сдачи manual_review снова наступает,
        # но бюджет текущей версии (2) пуст, поэтому retried разрешён.
        self._publish(version=2, supersedes=1, attempts=3)
        c = self.cp.connect()
        c.execute("UPDATE tasks SET status='manual_review' WHERE id='EXP-2026-9301'")
        c.commit()

        res = self.cp.resolve_manual_review(
            "EXP-2026-9301", actor="main", resolution="retried",
            reason="v2 опубликована, у версии 2 бюджет пуст")
        self.assertEqual(res["status"], "ready")

    def test_claim_works_when_old_version_attempts_spent(self):
        """Корень P-084: claim не должен считать попытки СТАРЫХ версий.

        Пока бюджет считался по task_id через все версии, новая версия была
        бесполезна: claim сразу возвращал «исчерпаны max_attempts» и переводил
        задачу обратно в manual_review — конвейер стоял с опубликованным
        исправлением.
        """
        self._publish(version=1, attempts=1)
        self._spend_attempt("EXP-2026-9301", 1, 1)
        self._publish(version=2, supersedes=1, attempts=3)

        res = self.cp.claim("probe", "probe-wsl", "experiments",
                            idem_key="p084-claim")
        self.assertIsNotNone(res.get("claimed"), res)
        self.assertEqual(res["claimed"]["task_id"], "EXP-2026-9301")
        self.assertEqual(self._status("EXP-2026-9301")["status"], "claimed")

    def test_retried_refuses_when_current_version_exhausted(self):
        self._publish(version=1, attempts=2)
        self._spend_attempt("EXP-2026-9301", 1, 2)          # бюджет текущей версии исчерпан
        c = self.cp.connect()
        c.execute("UPDATE tasks SET status='manual_review' WHERE id='EXP-2026-9301'")
        c.commit()

        with self.assertRaises(BadRequest) as ctx:
            self.cp.resolve_manual_review(
                "EXP-2026-9301", actor="main", resolution="retried",
                reason="попыток нет")
        self.assertIn("2 из 2", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
