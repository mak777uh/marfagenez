"""T-P2-4: майнинг накопленного KG — пять направлений, каждый выход с предсказанием.

ПОЧЕМУ тесты обязательны. Приёмка аудита одна: «каждый выход майнинга — кандидат
задачи с `discriminating_prediction`, иначе это инвентарь». Без теста первое же
упрощение («пусть кандидат будет, даже если предсказание не построилось») пройдёт
молча, и число кандидатов вырастет без работы. Тест держит главное правило на
синтетике: у каждого направления есть управляемый случай «должно найти» и
«должно отбросить».

Запуск: python3 -m unittest lab.tests.test_kg_mining
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
TOOLS = REPO / "tools"

# kg_mining импортирует strict_front по простому имени (tools/ — не пакет), как это
# делает lab_metrics.py. Тест воспроизводит то же окружение, иначе проверяет не тот путь.
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"t_{name}", TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"t_{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


kg_mining = _load("kg_mining")


class MiningSelftest(unittest.TestCase):
    """Синтетика самого инструмента: каждое правило на управляемом случае."""

    def test_selftest_passes(self):
        """--selftest обязан проходить: это вход в инструмент без дерева."""
        self.assertEqual(kg_mining.selftest(), 0)


class PredictionRule(unittest.TestCase):
    """Главное правило приёмки: нет предсказания — нет кандидата."""

    def test_empty_prediction_is_none(self):
        self.assertIsNone(kg_mining.discriminating_prediction("", source_kind="atom"))
        self.assertIsNone(kg_mining.discriminating_prediction("   ", source_kind="atom"))

    def test_short_prediction_is_none(self):
        # Короче 15 — зеркало task.schema.json falsification minLength; не наблюдение.
        self.assertIsNone(kg_mining.discriminating_prediction("мало данных", source_kind="atom"))

    def test_empty_promise_is_none(self):
        """Пустое обещание — не предсказание: оно не говорит, что и где смотреть."""
        self.assertIsNone(kg_mining.discriminating_prediction("нужно больше данных о роли L-001", source_kind="atom"))

    def test_real_prediction_passes(self):
        p = "величина 0.5 в узле C-002 не воспроизводится при грузе 30%"
        self.assertEqual(kg_mining.discriminating_prediction(p, source_kind="atom"), p)

    def test_make_candidate_returns_none_without_prediction(self):
        """Кандидат без предсказания не должен существовать — иначе его опубликуют."""
        c = kg_mining.make_candidate("M-X-000", "A", title="t",
                                     spec={"mode": "experiment"}, prediction="",
                                     refs={}, why="", source_kind="atom")
        self.assertIsNone(c)

    def test_make_candidate_copies_prediction_into_falsification(self):
        """В схеме поле называется falsification; копия обязана совпадать, а не жить отдельно."""
        pred = "Км=6 мкМ не воспроизводится в области bio.membrane"
        c = kg_mining.make_candidate("M-X-001", "A", title="t",
                                     spec={"mode": "experiment"}, prediction=pred,
                                     refs={}, why="w", source_kind="atom")
        self.assertIsNotNone(c)
        self.assertEqual(c["discriminating_prediction"], pred)
        self.assertEqual(c["spec"]["falsification"], pred)


class Directions(unittest.TestCase):
    """Пять направлений: у каждого есть случай «найти» и случай «отбросить»."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        kg_mining._synth(self.repo)             # та же синтетика, что в --selftest
        self.doc = kg_mining.mine(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def _cands(self, direction):
        return [c for c in self.doc["candidates"] if c["direction"] == direction]

    def _drops(self, direction):
        return [d for d in self.doc["dropped"] if d["direction"] == direction]

    def test_all_five_directions_produce_candidates(self):
        self.assertEqual({c["direction"] for c in self.doc["candidates"]}, set("ABCDE"))

    def test_every_candidate_has_prediction(self):
        """Приёмка целиком: ни одного кандидата без предсказания."""
        for c in self.doc["candidates"]:
            self.assertTrue(c["discriminating_prediction"], c["id"])
            self.assertEqual(c["spec"]["falsification"], c["discriminating_prediction"])

    def test_a_finds_shared_quantities_across_domains(self):
        pairs = [c["refs"]["atoms"] for c in self._cands("A")]
        self.assertIn(["A-5", "A-6"], pairs)

    def test_a_rejects_same_domain(self):
        """Одна область — одна линия, не скрытая связь: иначе направление = инвентарь."""
        pairs = [c["refs"]["atoms"] for c in self._cands("A")]
        self.assertNotIn(["A-5", "A-7"], pairs)
        self.assertTrue(any("одна область" in d["reason"] for d in self._drops("A")))

    def test_a_rejects_tag_without_shared_quantity(self):
        """Общий тег без общих величин — ровно та ошибка, что давала 1196 ложных пар."""
        self.assertTrue(any("общий тег без общих величин" in d["reason"] for d in self._drops("A")))

    def test_b_keeps_pair_with_reconstructible_regime(self):
        found = [c["refs"]["atoms"] for c in self._cands("B")]
        self.assertIn(["B-1", "B-2"], found)

    def test_b_drops_pair_without_regime(self):
        self.assertTrue(any("режима" in d["reason"] for d in self._drops("B")))

    def test_c_finds_strong_support_of_orphan_node(self):
        nodes = [c["refs"]["node"] for c in self._cands("C")]
        self.assertIn("N-orphan", nodes)

    def test_c_requires_locator_and_confidence(self):
        """Опора без локатора — не опора; иначе направление переписывает весь корпус."""
        self.assertTrue(any("нет сильной опоры" in d["reason"] for d in self._drops("C")))

    def test_d_finds_open_question_embedded_in_node(self):
        qs = [c["refs"]["question"] for c in self._cands("D")]
        self.assertEqual(qs, ["Q-021"])

    def test_d_drops_closed_question(self):
        """Отвеченный вопрос не разрыв: иначе число кандидатов росло бы от истории."""
        self.assertTrue(any(d["refs"].get("question") == "Q-001" for d in self._drops("D")))

    def test_e_finds_gap_node_without_output(self):
        nodes = [c["refs"]["node"] for c in self._cands("E")]
        self.assertEqual(nodes, ["C-5"])

    def test_e_does_not_touch_complete_nodes(self):
        """Полный узел — не разрыв: иначе направление перечисляет весь фронт."""
        nodes = [c["refs"]["node"] for c in self._cands("E")]
        for nid in ("C-1", "C-2", "C-3", "C-4"):
            self.assertNotIn(nid, nodes)


class SchemaConformance(unittest.TestCase):
    """Выход обязан ложиться в `task.schema.json`, а не быть похожим на него."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.tmp.name)
        kg_mining._synth(self.repo)
        self.doc = kg_mining.mine(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def test_validation_is_clean(self):
        self.assertEqual(kg_mining.validate_candidates(self.doc, self.repo), [])

    def test_detects_missing_controls(self):
        ok = kg_mining.make_candidate("M-X-9", "A", title="t", spec={"mode": "experiment"},
                                      prediction="величина 0.5 не воспроизводится", refs={},
                                      why="", source_kind="atom")
        broken = {"candidates": [dict(ok, spec={"mode": "experiment", "hypothesis": "h",
                                                "falsification": ok["discriminating_prediction"]})],
                  "totals": {"candidates": 1}, "dropped": []}
        errs = kg_mining.validate_candidates(broken)
        self.assertTrue(any("controls" in e for e in errs), errs)

    def test_detects_candidate_without_prediction(self):
        bad = {"id": "M-X-8", "direction": "A", "spec": {"mode": "experiment"},
               "discriminating_prediction": ""}
        doc = {"candidates": [bad], "totals": {"candidates": 1}, "dropped": []}
        errs = kg_mining.validate_candidates(doc)
        self.assertTrue(any("нет discriminating_prediction" in e for e in errs), errs)

    def test_schema_target_matches_mode(self):
        for c in self.doc["candidates"]:
            want = ("$defs/spec_experiments" if c["spec"]["mode"] == "experiment"
                    else "$defs/spec_knowledge")
            self.assertEqual(c["schema_target"], want, c["id"])


class Determinism(unittest.TestCase):
    """Два прогона на одном входе — одно число: отчёт без этого нельзя цитировать."""

    def test_rerun_gives_same_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            kg_mining._synth(repo)
            a = kg_mining.fingerprint(kg_mining.mine(repo))
            b = kg_mining.fingerprint(kg_mining.mine(repo))
        self.assertEqual(a, b)

    def test_outputs_are_written_atomically(self):
        """write_outputs пишет через tmp+replace: половины отчёта не существует."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            kg_mining._synth(repo)
            doc = kg_mining.mine(repo)
            jp, mp = repo / "docs/A.json", repo / "docs/A.md"
            kg_mining.write_outputs(doc, jp, mp)
            self.assertTrue(jp.exists() and mp.exists())
            self.assertFalse((repo / "docs/A.json.tmp").exists())
            self.assertEqual(json.loads(jp.read_text(encoding="utf-8"))["totals"]["candidates"],
                             len(doc["candidates"]))


if __name__ == "__main__":
    unittest.main()
