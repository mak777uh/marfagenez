"""T-P1-4: метрика M-03 «строгая опора на активном фронте».

ПОЧЕМУ тесты на этой метрике обязательны. Число M-03 — целевое (§6.2), и первый
же соблазн — «дожать» его правкой определения. Тесты фиксируют определение
(какие узлы фронт, какой вердикт считается строгим) на синтетическом графе,
поэтому искажение видно сразу, а не через месяц в отчёте main.

Запуск: python3 -m unittest lab.tests.test_strict_front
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


# strict_front и front_quota импортируют друг друга по простому имени (`import strict_front`),
# потому что lab_metrics.py добавляет tools/ в sys.path. Тест обязан воспроизвести это окружение,
# иначе он проверяет не тот способ загрузки, каким пользуется генератор.
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


def _load(name: str):
    """Импорт модуля из tools/ по пути: tools/ — не пакет, `import strict_front` из теста не сработает."""
    spec = importlib.util.spec_from_file_location(f"t_{name}", TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"t_{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


strict_front = _load("strict_front")
front_quota = _load("front_quota")


def _write(root: pathlib.Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _fixture(root: pathlib.Path, nodes: list[dict], edges: list[dict], verdicts: dict,
             overrides: dict | None = None, designs: str = "") -> dict:
    """Собрать минимальный репозиторий: только те файлы, которые читает метрика."""
    graph = {"nodes": nodes, "edges": edges}
    _write(root, "kg/graph.json", json.dumps(graph, ensure_ascii=False))
    _write(root, "kg/nodes.jsonl", "\n".join(json.dumps({"id": n["id"]}, ensure_ascii=False) for n in nodes))
    _write(root, "docs/REDTEAM-STITCH-VERDICTS.json", json.dumps(verdicts))
    _write(root, "docs/STITCH-OVERRIDES.json", json.dumps(overrides or {}))
    _write(root, "docs/DESIGN-QUEUE.md", designs)
    return graph


class StrictFrontTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_front_is_line_intersection_minus_refuted_and_orphans(self):
        """Фронт = утверждение с линией фронта, минус refuted, минус узел без рёбер."""
        nodes = [
            {"id": "C-100", "kind": "claim", "lines": ["porog"]},                      # фронт
            {"id": "C-101", "kind": "claim", "lines": ["porog"], "epistemic": "refuted"},  # вычтется: опровергнут
            {"id": "C-102", "kind": "claim", "lines": ["porog"]},                       # вычтется: нет рёбер
            {"id": "C-103", "kind": "claim", "lines": ["organizaciya"]},                # вне фронта: другая линия
            {"id": "F-100", "kind": "formula", "lines": ["agentnost"]},                 # вне фронта: агентность не измерена
            {"id": "X-1", "kind": "experiment", "lines": ["porog"]},                    # вне фронта: не утверждение
            {"id": "L-900", "kind": "claim"},                                           # вне фронта: линии нет
        ]
        edges = [{"from": "C-100", "to": "C-103", "type": "qualifies"},
                 {"from": "C-101", "to": "C-103", "type": "supports"},
                 {"from": "C-103", "to": "F-100", "type": "extends"},
                 {"from": "F-100", "to": "X-1", "type": "tested_in"},
                 {"from": "L-900", "to": "X-1", "type": "stated_in"}]
        graph = _fixture(self.root, nodes, edges, {})
        front, diag = strict_front.active_front(self.root, graph)
        self.assertEqual(front, {"C-100"})
        # вычитания видны в диагностике: иначе «пропавший» узел неотличим от забытого
        self.assertIn("C-101", diag["refuted_dropped"])
        self.assertIn("C-102", diag["orphan_dropped"])

    def test_live_design_activates_node_and_closed_design_does_not(self):
        """D-Q-привязка добавляет узлы; закрытый D-Q1 узлов не активирует."""
        nodes = [{"id": "F-200", "kind": "formula"}, {"id": "F-201", "kind": "formula"}]
        # Границы слова: F-20 не должен матчиться внутри F-200
        edges = [{"from": "F-200", "to": "F-201", "type": "extends"}]
        designs = "## D-Q7: новый дизайн\nПривязка: F-200 (и не F-2000).\n## D-Q1 (закрыт)\nПривязка: F-201.\n"
        graph = _fixture(self.root, nodes, edges, {}, designs=designs)
        front, diag = strict_front.active_front(self.root, graph)
        self.assertIn("F-200", front)        # живой дизайн — фронт
        self.assertNotIn("F-201", front)     # закрытый D-Q1 — не фронт
        self.assertNotIn("D-Q1", diag["live_designs"])
        self.assertIn("D-Q7", diag["live_designs"])

    def test_overrides_count_and_best_verdict_wins(self):
        """Арбитраж-оверрайд учитывается; S перекрывает Ch — как в tools/stitch_audit.py."""
        nodes = [{"id": "C-300", "kind": "claim", "lines": ["vybor"], "data": {"lit_ref": ["A-1", "A-2"]}}]
        edges = [{"from": "C-300", "to": "C-300", "type": "supports"}]
        verdicts = {"A-1|C-300": "Ch"}
        overrides = {"A-2|C-300": {"verdict": "S", "reason": "тест: величина общая"}}
        graph = _fixture(self.root, nodes, edges, verdicts, overrides)
        m = strict_front.strict_front(self.root, graph)
        self.assertEqual(m["ids_strict"], ["C-300"])
        self.assertEqual(m["front_total"], 1)
        self.assertEqual(m["pct"], 100.0)
        self.assertEqual(m["status"], "цель")

    def test_node_without_lit_ref_stays_out_of_denominator(self):
        """Узел без `data.lit_ref` вне знаменателя, но виден отдельным списком — не спрятан."""
        nodes = [{"id": "C-400", "kind": "claim", "lines": ["granica"], "data": {"lit_ref": ["A-9"]}},
                 {"id": "C-401", "kind": "claim", "lines": ["granica"]}]
        edges = [{"from": "C-400", "to": "C-401", "type": "qualifies"}]
        graph = _fixture(self.root, nodes, edges, {"A-9|C-400": "S"})
        m = strict_front.strict_front(self.root, graph)
        self.assertEqual(m["front_total"], 1)              # только C-400
        self.assertEqual(m["front_all"], 2)
        self.assertEqual(m["front_without_lit"], ["C-401"])
        self.assertEqual(m["strict"], 1)

    def test_need_counts_nodes_to_reach_target(self):
        """Need — сколько узлов не хватает до 30% (число, которое steward обязан уменьшать)."""
        nodes, edges, verdicts = [], [], {}
        # 10 узлов фронта, у одного S => 10%, нужно ещё 2 узла (3/10 = 30%)
        for i in range(10):
            nid = f"C-50{i}"
            nodes.append({"id": nid, "kind": "claim", "lines": ["smert"], "data": {"lit_ref": ["A-x"]}})
            edges.append({"from": nid, "to": "C-500", "type": "qualifies"})
            verdicts[f"A-{i}|{nid}"] = "S" if i == 0 else "Ch"
        graph = _fixture(self.root, nodes, edges, verdicts)
        m = strict_front.strict_front(self.root, graph)
        self.assertEqual((m["strict"], m["front_total"]), (1, 10))
        self.assertEqual(m["need"], 2)
        self.assertEqual(m["status"], "отставание")

    def test_quota_puts_verify_value_first_and_blocks_expand_outside_front(self):
        """Квота: verify_value на частичных узлах — первый приоритет; expand вне фронта запрещён."""
        nodes = [{"id": "C-600", "kind": "claim", "lines": ["porog"], "data": {"lit_ref": ["A-1"]}}]
        edges = [{"from": "C-600", "to": "C-600", "type": "supports"}]
        graph = _fixture(self.root, nodes, edges, {"A-1|C-600": "Ch"})
        m = strict_front.strict_front(self.root, graph)
        q = front_quota.ready_quota(self.root, limit=3)
        # ready_quota читает реальный REPO внутри strict_front? Нет: вызывается с root версии модуля.
        self.assertEqual(m["ids_partial"], ["C-600"])
        self.assertIn("verify_value", front_quota.QUOTA_ORDER)
        self.assertLess(front_quota.QUOTA_ORDER.index("verify_value"),
                        front_quota.QUOTA_ORDER.index("expand_source"))
        self.assertEqual(q["order"], list(front_quota.QUOTA_ORDER))
        self.assertTrue(q["rule"].startswith("verify_value / resolve_gap"))

    def test_metrics_render_never_hides_error(self):
        """Сбой расчёта в METRICS печатается строкой «НЕ ПОСЧИТАНО», а не пустой секцией."""
        # Проверяем настоящий render(): подменяем модуль strict_front на None — ровно то
        # состояние, в котором lab_metrics оказывается, если tools/strict_front.py пропал.
        lm = _load("lab_metrics")
        saved = lm.strict_front
        try:
            lm.strict_front = None
            m = lm.collect()
            self.assertIn("error", m["strict_front"])
            # main() собирает полный словарь метрик: научный слой добавляется отдельно (T-P2-5),
            # без него render упадёт по другой причине и тест проверит не то.
            m["science"] = lm.science()
            text = lm.render(m)
        finally:
            lm.strict_front = saved
        self.assertIn("НЕ ПОСЧИТАНО", text)
        self.assertIn("## Строгая опора на активном фронте", text)


if __name__ == "__main__":
    unittest.main()
