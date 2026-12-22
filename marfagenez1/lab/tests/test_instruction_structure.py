"""lab/tests/test_instruction_structure.py — T2: структура карточки lab/MAIN.md.

Запуск: python3 -m unittest lab.tests.test_instruction_structure -v
(в гейте: python3 -m unittest discover -s lab/tests -t .)

Те же сценарии, что в --selftest прибора, через unittest на tmp-фикстурах:
S1 дубликат номера, S2 висячая §K, S3 выброшенный шаг §1, specific (внешние
«§5 аудита», «§2 Целей устава», диапазоны §10–§12), S4 WARN без красного.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from checks.instruction_structure import (  # noqa: E402
    CEILING, internal_refs, problems_for, section_numbers, warn_lines)

REAL = (Path(__file__).resolve().parents[2] / "lab/MAIN.md").read_text(encoding="utf-8")


class TestInternalRefs(unittest.TestCase):
    def test_internal_refs_found(self):
        self.assertIn(20, internal_refs("(§20, §25)"))
        self.assertIn(13, internal_refs("ДОКЛАД ВЛАДЕЛЬЦУ (§13):"))
        self.assertIn(26, internal_refs("по контракту §26.4:"))
        self.assertIn(19, internal_refs("см. §19."))

    def test_named_external_refs_excluded(self):
        # «§5 аудита», «§2 Целей устава» — после номера идёт текст-имя внешнего дока
        self.assertNotIn(5, internal_refs("уходят к main (§5 аудита, INV-15)"))
        self.assertNotIn(2, internal_refs("инварианты §2 Целей устава"))

    def test_range_neighbors_excluded(self):
        # §10–§12 и §14–§18 — вынесены в lab/MAIN-REFERENCE.md, не краснеют
        refs = internal_refs("Полные тексты §10–§12, §14–§18, §21–§24, §27–§28 вынесены")
        self.assertEqual(refs, set())


class TestSectionNumbers(unittest.TestCase):
    def test_numbers_in_order(self):
        nums = section_numbers(REAL)
        self.assertIn(1, nums)
        self.assertIn(26, nums)
        self.assertEqual(len(nums), len(set(nums)), "живая карточка не содержит дубликатов")


class TestProblemsFor(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="t2-")
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def copy(self, text: str) -> Path:
        p = self.tmp / f"MAIN-{abs(hash(text)) % 10**8}.md"
        p.write_text(text, encoding="utf-8")
        return p

    def test_silent_real_card(self):
        self.assertEqual(problems_for(self.copy(REAL)), [])

    def test_fires_s1_duplicate_number(self):
        problems = problems_for(self.copy(REAL + "\n## 13. дубль\n\nтекст\n"))
        self.assertTrue(any(p.startswith("S1:") for p in problems))

    def test_fires_s2_dangling_ref(self):
        problems = problems_for(self.copy(REAL + "\nПодробнее: см. §17.\n"))
        self.assertTrue(any(p.startswith("S2:") and "§17" in p for p in problems))

    def test_fires_s3_missing_step(self):
        import re as _re
        no_digest = _re.sub(r"дайджест", "итоговый доклад", REAL, flags=_re.IGNORECASE)
        problems = problems_for(self.copy(no_digest))
        self.assertTrue(any(p.startswith("S3:") and "дайджест" in p for p in problems))

    def test_specific_external_refs_not_red(self):
        self.assertEqual(problems_for(self.copy(REAL)), [])


class TestWarnRatchet(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="t2-warn-")
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_warn_printed_not_red(self):
        p = self.tmp / "MAIN.md"
        p.write_text(REAL, encoding="utf-8")
        warns = warn_lines(p)
        # живая карточка 234 строк выше потолка — WARN с числом, не красный
        if len(REAL.splitlines()) > CEILING:
            self.assertTrue(warns and warns[0].startswith("WARN:"))
            self.assertIn(str(CEILING), warns[0])
        else:
            self.assertEqual(warns, [])
        # S4 не входит в problems — гейт не роняется
        self.assertNotIn("WARN", " ".join(problems_for(p)))

    def test_below_ceiling_no_warn(self):
        small = self.tmp / "SMALL.md"
        small.write_text("## 1. a\n\nбрифинг\n\n## 2. b\n", encoding="utf-8")
        self.assertEqual(warn_lines(small), [])


if __name__ == "__main__":
    unittest.main()
