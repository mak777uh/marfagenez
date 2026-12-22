"""lab/tests/test_cycle_close.py — T1.4: механика прибора checks/cycle_close.py.

Запуск: python3 -m unittest lab.tests.test_cycle_close -v
(в гейте: python3 -m unittest discover -s lab/tests -t .)

Фикстуры — tmp, как в --selftest прибора: журнал-копия с закрытым циклом
зелёный; дефекты (нет строки digest, ACTION без резолюции, якорь на другой
цикл, нет строки брифинга) — красные; старый цикл без дайджеста не краснеет.
Линтеры tools/owner_digest.py и tools/main_briefing.py вызываются тем же
путём, что и живой прогон.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from checks.cycle_close import (  # noqa: E402
    SNAPSHOT, check_entry, digest_entry, journal_entries, problems_for)

REPO = Path(__file__).resolve().parents[2]

FIX_DIGEST = """# Дайджест владельцу — цикл 900

брифинг: {snapshot} · head: `fixture` · окно: selftest

## 1. Что нового узнали

selftest: прибор проверяет, что цикл закрыт докладом и разбором брифинга.

## 2. Что починили

selftest: часть шесть называет всех агентов из снапшота брифинга.

## 3. Есть ли толк

Да — фикстура зелёная по построению.

## 4. Что не работает

selftest: ломается только подложенным дефектом, живой код не тронут.

## 5. Что дальше

selftest: следующий цикл следует тому же протоколу закрытия.

## 6. Про всех агентов

| агент | передач | статус |
|---|---|---|
| main | 0 | active |
| worker | 0 | active |
"""


class TestJournalEntries(unittest.TestCase):
    def test_last_entry_is_selected(self):
        text = ("## Журнал\n\n### Цикл 1 — старый без дайджеста\n\nтекст\n\n"
                "### Цикл 2 — новый\n\n- брифинг: x\n- digest: y\n\n")
        entries = journal_entries(text)
        self.assertEqual([n for n, _ in entries], [1, 2])
        self.assertIn("брифинг", entries[-1][1])
        self.assertNotIn("Цикл 1", entries[-1][1])

    def test_fenced_template_is_not_a_record(self):
        text = "```\n### Цикл 5 — шаблон в ограде\n```\n\n### Цикл 6 — живой\n\nтекст\n"
        self.assertEqual([n for n, _ in journal_entries(text)], [6])


class TestDigestEntry(unittest.TestCase):
    TEXT = ("# Дайджест владельцу — цикл 1\n\n## 1. Что нового узнали\n\nа\n\n"
            "# Про всех агентов за окно x\n\n| t |\n\n"
            "# Дайджест владельцу — цикл 2\n\n## 1. Что нового узнали\n\nб\n")

    def test_extracts_requested_cycle(self):
        self.assertIn("цикл 1", digest_entry(self.TEXT, 1))
        self.assertNotIn("цикл 2", digest_entry(self.TEXT, 1))
        self.assertIn("цикл 2", digest_entry(self.TEXT, 2))

    def test_unknown_cycle_is_none(self):
        self.assertIsNone(digest_entry(self.TEXT, 3))


class TestCheckEntry(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="t14-")
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.digest = self.tmp / "FIX-DIGEST.md"
        self.digest.write_text(FIX_DIGEST.format(snapshot=SNAPSHOT), encoding="utf-8")

    def journal(self, *, digest_line: bool = True, snapshot: str = None,
                anchor: int = 900) -> str:
        if snapshot is None:
            # снапшот по абсолютному пути: у tmp-фикстур своя база,
            # а реальный снапшот лежит в репо (обе базы чекаются как есть)
            snapshot = str(REPO / SNAPSHOT)
        digest_line_text = f"- digest: {self.digest}#цикл-{anchor}\n" if digest_line else ""
        return (f"### Цикл 900 — закрыт по протоколу\n\n"
                f"- брифинг: {snapshot} (ACTION REQUIRED: нет)\n"
                f"{digest_line_text}- тело записи\n")

    def test_silent_full_cycle_is_green(self):
        self.assertEqual(check_entry(self.journal(), 900, self.tmp, self.tmp), [])

    def test_fires_missing_digest_line(self):
        text = self.journal().replace("- digest: ", "- xigest: ")
        self.assertTrue(any("нет строки 'digest:" in p
                            for p in check_entry(text, 900, self.tmp, self.tmp)))

    def test_fires_missing_briefing_line(self):
        text = self.journal().replace("- брифинг: ", "- рифинг: ")
        self.assertTrue(any("нет строки 'брифинг:" in p
                            for p in check_entry(text, 900, self.tmp, self.tmp)))

    def test_fires_open_action(self):
        snap = self.tmp / "B-open.json"
        snap.write_text(json.dumps(
            {"ts": "x", "head": "f", "agents": ["main"],
             "items": [{"id": "R1-code", "rule": "R1", "facts": "ready=1",
                        "action": "выдать"}], "resolutions": []},
            ensure_ascii=False), encoding="utf-8")
        problems = check_entry(
            self.journal(snapshot=str(snap)), 900, self.tmp, self.tmp)
        self.assertTrue(any("брифинг не закрыт" in p for p in problems))

    def test_fires_anchor_points_to_other_cycle(self):
        problems = check_entry(
            self.journal(anchor=899), 900, self.tmp, self.tmp)
        self.assertTrue(any("другой цикл" in p for p in problems))

    def test_specific_only_last_entry_is_checked(self):
        # journal_entries смотрит на все записи, но problems_for — на последнюю:
        # старая запись без дайджеста не двигает вердикт
        text = ("## Журнал\n\n### Цикл 899 — старый, без дайджеста\n\nтекст\n\n"
                + self.journal())
        self.assertEqual([n for n, _ in journal_entries(text)], [899, 900])
        n, entry = journal_entries(text)[-1]
        self.assertEqual(check_entry(entry, n, self.tmp, self.tmp), [])


if __name__ == "__main__":
    unittest.main()
