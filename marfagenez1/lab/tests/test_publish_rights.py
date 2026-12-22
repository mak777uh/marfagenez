"""lab/tests/test_publish_rights.py — кто имеет право публиковать задачи (P-083).

Повод: до 03.12 `publish_task` не проверял `published_by` вообще — любая роль могла
опубликовать задачу в любой департамент. Конвейер «исполнитель берёт следующую задачу
сам, не дожидаясь приёмки предыдущей» на такой дыре стоит неправильно: он требует,
наоборот, узкого права — своя роль, свой департамент.

Проверяются обе стороны: разрешённое проходит, запрещённое отклоняется.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.control import BadRequest  # noqa: E402
from lab.service.v2_ops import ControlPlane2  # noqa: E402
from lab.tests.test_control import make_task  # noqa: E402


class PublishRights(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="lab-publish-rights-"))
        self.cp = ControlPlane2(self.dir / "control.sqlite3",
                                artifacts=self.dir / "artifacts")
        self.cp.init()

    def tearDown(self):
        self.cp.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_main_publishes_anywhere(self):
        for tid, dept in (("EXP-2026-9201", "experiments"), ("KG-2026-9201", "knowledge")):
            payload = make_task(tid, dept=dept)
            payload["published_by"] = "main"
            self.assertEqual(self.cp.publish_task(payload)["version"], 1)

    def test_exper_publishes_only_experiments(self):
        ok = make_task("EXP-2026-9202", dept="experiments")
        ok["published_by"] = "exper"
        self.assertEqual(self.cp.publish_task(ok)["version"], 1)

        wrong = make_task("KG-2026-9202", dept="knowledge")
        wrong["published_by"] = "exper"
        with self.assertRaises(BadRequest) as ctx:
            self.cp.publish_task(wrong)
        self.assertIn("только в 'experiments'", str(ctx.exception))

    def test_unknown_role_cannot_publish(self):
        payload = make_task("EXP-2026-9203", dept="experiments")
        payload["published_by"] = "anon"
        with self.assertRaises(BadRequest) as ctx:
            self.cp.publish_task(payload)
        self.assertIn("не имеет права", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
