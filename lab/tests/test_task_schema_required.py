"""lab/tests/test_task_schema_required.py — P-041: два поля дизайна обязательны при публикации.

Почему тест здесь, а не только в `checks/task_schema_contract.py`: чекер меряет
ОПУБЛИКОВАННОЕ, а корень P-041 был в двери — сервис принимал `mode=experiment` без
`discriminating_prediction` и `decision_delta`, и долг рос на каждой новой версии.
Тест держит дверь: публикация без поля отвергается, публикация с честной короткой
строкой проходит, и отказ НАЗЫВАЕТ поле (иначе автор получает «got 0» и не знает,
что править — ровно то, на что наткнулся автор P-041 дважды).
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.v2_ops import BadRequest, ControlPlane2  # noqa: E402

LEASE_SPEC = {"ttl_seconds": 120, "heartbeat_seconds": 30,
              "max_attempts": 3, "max_lease_seconds": 200}

HONEST = "наша величина 0.91 против 0.22 у ближайшего конкурента"
HONEST_DELTA = "Если separation ниже порога, я не запускаю прогон и переделываю дизайн"


def make_experiment(tid: str, **spec_extra) -> dict:
    spec = {
        "mode": "experiment",
        "hypothesis": "порог срабатывания сдвигается при удвоении нагрузки",
        "controls": {"fires": "положительный контроль",
                     "silent": "отрицательный контроль",
                     "specific": "контроль специфичности"},
        "falsification": "если порог не сдвигается при удвоении нагрузки — гипотеза ложна",
        "analysis_plan": "primary: порог; secondary: разброс по сидам; коррекция Holm",
    }
    spec.update(spec_extra)
    return {
        "id": tid, "department": "experiments", "title": f"задача {tid}",
        "write_scope": ["results/"], "spec": spec,
        "validators": [{"profile": "experiments-v1", "version": "1.0.0"}],
        "dependencies": [], "lease": dict(LEASE_SPEC), "priority": 5,
        "base_commit": "6a9fa461", "network_profile": "none",
        "budget": {"cpu_seconds": 600, "ram_bytes": 1, "disk_bytes": 1_048_576,
                   "network_allowlist": []},
        "tags": [],
    }


class TestExperimentDesignFieldsAreRequired(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="lab-p041-"))
        self.cp = ControlPlane2(self.dir / "control.sqlite3",
                                artifacts=self.dir / "artifacts")
        self.cp.init()

    def tearDown(self):
        self.cp.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def versions(self) -> int:
        return self.cp.connect().execute(
            "SELECT COUNT(*) FROM task_versions").fetchone()[0]

    def test_missing_decision_delta_is_rejected_and_named(self):
        payload = make_experiment("EXP-2026-8001",
                                  discriminating_prediction=HONEST)
        with self.assertRaisesRegex(BadRequest, "missing required field 'decision_delta'"):
            self.cp.publish_task(payload)
        self.assertEqual(self.versions(), 0)

    def test_missing_discriminating_prediction_is_rejected_and_named(self):
        payload = make_experiment("EXP-2026-8002", decision_delta=HONEST_DELTA)
        with self.assertRaisesRegex(BadRequest,
                                    "missing required field 'discriminating_prediction'"):
            self.cp.publish_task(payload)
        self.assertEqual(self.versions(), 0)

    def test_empty_decision_delta_is_rejected_by_length_not_only_by_presence(self):
        """Присутствие поля — не то же, что его содержание: пустая строка короче 30."""
        payload = make_experiment("EXP-2026-8003",
                                  discriminating_prediction=HONEST,
                                  decision_delta="")
        with self.assertRaisesRegex(BadRequest, "decision_delta: string is shorter than 30"):
            self.cp.publish_task(payload)
        self.assertEqual(self.versions(), 0)

    def test_placeholder_is_rejected_by_length(self):
        """«n/a» и «никакое решение не изменится» — то, что документ роли называет инвентарём."""
        for bad in ("n/a", "нет", "никакое решение не изменится"):
            with self.subTest(value=bad):
                payload = make_experiment("EXP-2026-8004",
                                          discriminating_prediction=HONEST,
                                          decision_delta=bad)
                with self.assertRaisesRegex(BadRequest, "shorter than 30"):
                    self.cp.publish_task(payload)
        self.assertEqual(self.versions(), 0)

    def test_honest_short_strings_are_accepted(self):
        result = self.cp.publish_task(make_experiment(
            "EXP-2026-8005", discriminating_prediction=HONEST,
            decision_delta=HONEST_DELTA))
        self.assertEqual(result["version"], 1)
        self.assertRegex(result["task_version_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(self.versions(), 1)

    def test_v2_object_form_is_accepted(self):
        """Объектная форма experiment-spec/v2 остаётся второй допустимой формой."""
        result = self.cp.publish_task(make_experiment(
            "EXP-2026-8006",
            discriminating_prediction={"metric": "detection_rate_at_0.9_precision",
                                       "our_value": 0.91, "competitor_value": 0.22,
                                       "unit": "score", "separation": 0.69,
                                       "threshold": 0.10},
            decision_delta={"passed": "запускаем полный прогон на 12 сидах и пишем FINDING",
                            "failed": "гипотеза опровергнута, дизайн уходит в архив с причиной",
                            "inconclusive": "расширяем сетку по сидам, решение отложено",
                            "void": "прогон не считается, драйвер перезапускается"}))
        self.assertEqual(result["version"], 1)
        self.assertEqual(self.versions(), 1)

    def test_knowledge_task_is_not_touched_by_the_new_requirement(self):
        """Требование относится к mode=experiment: knowledge-задачи не должны покраснеть."""
        payload = {
            "id": "KG-2026-8007", "department": "knowledge", "title": "проверка значения",
            "write_scope": ["results/"],
            "spec": {"mode": "verify_value", "required_evidence": ["quote"]},
            "validators": [{"profile": "knowledge-map-v1", "version": "1.0.0"}],
            "dependencies": [], "lease": dict(LEASE_SPEC), "priority": 5,
            "base_commit": "6a9fa461", "network_profile": "none",
            "budget": {"cpu_seconds": 600, "ram_bytes": 1, "disk_bytes": 1_048_576,
                       "network_allowlist": []},
            "tags": [],
        }
        self.assertEqual(self.cp.publish_task(payload)["version"], 1)


if __name__ == "__main__":
    unittest.main()
