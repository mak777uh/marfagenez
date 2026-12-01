"""T-P2-3: предрегистрации D-Q4…D-Q9 держат свои обязательства.

ПОЧЕМУ эти тесты обязательны. M-02 (§6.2) — «доля сбывшихся предрегистрационных
предсказаний»; она честна ровно настолько, насколько нельзя поменять предсказание
после результата. Тест фиксирует четыре обязательства, которые легко потерять
при «небольшой правке документа»:

1. у каждой ступени есть falsification — иначе это инвентарь, а не предсказание;
2. `prereg_sha` сходится — иначе предсказание правили после фиксации;
3. scoreboard §6.3 не отстаёт от JSON и не правится руками;
4. Lean-опора каждой ступени ссылается на существующую декларацию — иначе
   «опирается на доказанное» превращается в риторику.

Запуск: python3 -m unittest lab.tests.test_prereg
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

if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


def _load(name: str):
    """Импорт tools/prereg_check.py по пути: tools/ — не пакет."""
    spec = importlib.util.spec_from_file_location(f"t_{name}", TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"t_{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


prereg = _load("prereg_check")


class PreregPackageTest(unittest.TestCase):
    """Пакет предрегистраций в текущем дереве."""

    def test_all_six_stages_present(self) -> None:
        """Шесть ступеней линии D-Q4→D-Q9, каждая с markdown и JSON."""
        for stage in prereg.STAGES:
            with self.subTest(stage=stage):
                md = REPO / prereg.PREREG_DIR / f"{stage}.md"
                js = REPO / prereg.PREREG_DIR / f"{stage}.json"
                self.assertTrue(md.exists(), f"нет {md}")
                self.assertTrue(js.exists(), f"нет {js}")

    def test_no_stage_errors(self) -> None:
        """Ни одной ошибки валидации: falsification, decision_delta, Lean-опора, SHA."""
        docs, errors = prereg.collect(REPO)
        self.assertEqual(errors, [], "предрегистрации с дефектами:\n  " + "\n  ".join(errors))
        self.assertEqual(len(docs), len(prereg.STAGES))

    def test_every_stage_has_falsification(self) -> None:
        """ПОЧЕМУ отдельный тест: falsification — то, что отличает предсказание от
        инвентаря. Пустая строка проходит проверку на `key in dict`."""
        for stage in prereg.STAGES:
            with self.subTest(stage=stage):
                doc = json.loads((REPO / prereg.PREREG_DIR / f"{stage}.json").read_text(encoding="utf-8"))
                fals = doc["spec"]["falsification"]
                self.assertGreaterEqual(len(fals), prereg.FALSIFICATION_MIN)
                # Тождество с discriminating_prediction: одно предсказание не может
                # существовать в двух видах.
                self.assertEqual(fals, doc["spec"]["prereg"]["discriminating_prediction"])

    def test_prereg_sha_matches(self) -> None:
        """Правка любого поля без пересчёта SHA обязана быть видна."""
        for stage in prereg.STAGES:
            with self.subTest(stage=stage):
                doc = json.loads((REPO / prereg.PREREG_DIR / f"{stage}.json").read_text(encoding="utf-8"))
                self.assertEqual(doc["prereg_sha"], prereg.canonical_sha(doc))

    def test_lean_basis_is_real(self) -> None:
        """Каждая ступень опирается на РЕАЛЬНО существующие Lean-декларации."""
        owned = 0
        for stage in prereg.STAGES:
            doc = json.loads((REPO / prereg.PREREG_DIR / f"{stage}.json").read_text(encoding="utf-8"))
            basis = doc["spec"]["prereg"]["lean_basis_discharged"]
            self.assertGreaterEqual(len(basis), 3, f"{stage}: мало Lean-опор")
            for name in basis:
                with self.subTest(stage=stage, decl=name):
                    self.assertTrue(prereg._lean_decl_exists(REPO, name), f"{stage}: {name} не найдена")
            owned += 1
        self.assertEqual(owned, len(prereg.STAGES))

    def test_scoreboard_fresh(self) -> None:
        """Scoreboard §6.3 генерируется и не отстаёт от JSON."""
        self.assertEqual(prereg.check(REPO), [])

    def test_scoreboard_has_required_columns(self) -> None:
        """Колонки — дословно §6.3; `held_out` и `threshold_log_bf` не потеряны."""
        text = (REPO / prereg.SCOREBOARD).read_text(encoding="utf-8")
        header = next(line for line in text.splitlines() if line.startswith("| prereg_sha"))
        for column in prereg.SCOREBOARD_COLUMNS:
            with self.subTest(column=column):
                self.assertIn(column, header)
        # Одна строка данных на ступень. Считаем только до маркера: легенда
        # ниже тоже содержит слово `pending`, и без маркера счёт завышен на 1.
        data = text.split("<!-- scoreboard-data-end -->")[0]
        header_idx = next(i for i, ln in enumerate(data.splitlines()) if ln.startswith("| prereg_sha"))
        rows = [ln for ln in data.splitlines()[header_idx + 2:] if ln.startswith("|")]
        self.assertEqual(len(rows), len(prereg.STAGES))
        self.assertTrue(all("`pending`" in ln for ln in rows))

    def test_all_outcomes_pending_without_run(self) -> None:
        """Прогонов не было: все исходы `pending`, ни одного `fulfilled` авансом.

        ПОЧЕМУ это тест, а не пожелание: соблазн «отметить как сбывшееся, ведь
        формула доказана» — ровно тот дефект, от которого защищает M-02.
        """
        for stage in prereg.STAGES:
            with self.subTest(stage=stage):
                doc = json.loads((REPO / prereg.PREREG_DIR / f"{stage}.json").read_text(encoding="utf-8"))
                self.assertEqual(doc["spec"]["prereg"]["outcome"], "pending")
                self.assertIsNone(doc["spec"]["prereg"]["run_ref"])


class PreregCheckerSelftest(unittest.TestCase):
    """Сам чекер: краснеет ли он, когда обязан."""

    def test_selftest_passes(self) -> None:
        self.assertEqual(prereg.selftest(), 0)

    def test_mutation_is_caught(self) -> None:
        """Подмена hypothesis без пересчёта SHA ловится (сквозная проверка на синтетике)."""
        docs, errors = prereg.collect(REPO)
        self.assertEqual(errors, [])
        doc = json.loads(json.dumps(docs[0]))
        doc["spec"]["hypothesis"] = "подмена после фиксации"
        self.assertNotEqual(doc["prereg_sha"], prereg.canonical_sha(doc))

    def test_render_is_deterministic(self) -> None:
        """Один и тот же вход даёт байт-в-байт тот же scoreboard."""
        docs, _ = prereg.collect(REPO)
        self.assertEqual(prereg.render_scoreboard(docs), prereg.render_scoreboard(docs))


if __name__ == "__main__":
    unittest.main()
