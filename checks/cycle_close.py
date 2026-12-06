#!/usr/bin/env python3
"""checks/cycle_close.py — цикл main не закрыт без доклада и резолюций брифинга (T1.4 PLAN-MAIN-LOOP).

## Зачем

Журнал `docs/agent/AGENT_LOG.md` допускал запись цикла без доклада владельцу
и без разбора доски брифинга: цикл выглядит закрытым, а владелец не узнал
ничего, и его ACTION REQUIRED остались висеть (класс P-091: «забытое» не
существует). T1.1 (main_briefing) и T1.3 (owner_digest) дают приборы, но
никто не проверял, что они ВЫЗВАНЫ на цикл.

## Что проверяется — ТОЛЬКО последняя запись `### Цикл N`

Парсер журнала — импорт из checks/log_check.py (strip_fences + CYCLE_RE),
не дубль. Запись обязана содержать:
- строку `брифинг:`/`briefing: docs/agent/briefings/B-*.json` — снапшот доски;
- строку `digest: docs/agent/OWNER-DIGEST.md#цикл-N`, где N — номер этой записи.

Проверяется:
  (а) якорь дайджеста существует (заголовок `… цикл N` в файле дайджеста) и
      извлечённая запись дайджеста проходит линтер `tools/owner_digest.py --check`
      (шесть частей, вердикт, все агенты, свидетели чисел — fail-closed);
  (б) снапшот брифинга существует и `tools/main_briefing.py --check` зелёный
      (все ACTION REQUIRED закрыты резолюциями).

**Ответ на P-091:** проверяется ТОЛЬКО последняя запись — исторические циклы не
переписываются (ретроактивного красного нет), чужой claim/submit вердикт не
двигает. Подключение в run.sh — зона main (§12 no_gate_weakening, класс P-051):
подключать после первого цикла, закрытого по протоколу, иначе preflight
покраснеет на переходном состоянии.

## Использование

    python3 checks/cycle_close.py                    # последняя запись реального журнала
    python3 checks/cycle_close.py --selftest         # tmp-фикстуры fires/silent/specific
    python3 checks/cycle_close.py --journal КОПИЯ    # проверка копии журнала
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "checks"))

from log_check import CYCLE_RE, strip_fences  # noqa: E402

BRIEF_RE = re.compile(r"^[-*]?\s*(?:брифинг|briefing):\s*(\S+)", re.MULTILINE)
DIGEST_RE = re.compile(r"^[-*]?\s*digest:\s*(\S+)", re.MULTILINE)
DIGEST_ENTRY_RE = re.compile(r"^#\s+Дайджест владельцу.*$", re.MULTILINE)


def run_tool(script: str, *args: str) -> tuple[int, str]:
    """Запуск прибора-линтера из tools/; stdout и stderr объединены."""
    out = subprocess.run(
        [sys.executable, str(REPO / "tools" / script), *args],
        cwd=str(REPO), capture_output=True, text=True, timeout=120)
    return out.returncode, (out.stdout + out.stderr).strip()


def journal_entries(text: str) -> list[tuple[int, str]]:
    """Записи журнала: (N, текст), в порядке файла.

    Запись — от заголовка `### Цикл N` до следующего заголовка любого уровня
    или до конца файла. Fenced-блоки вырезаны: шаблон в ограде — не запись.
    Парсер один, из checks/log_check.py — не второй расходящийся.
    """
    clean = strip_fences(text)
    matches = list(CYCLE_RE.finditer(clean))
    entries = []
    for m in matches:
        start = m.start()
        line_end = clean.find("\n", start) + 1 or len(clean)
        nxt = re.search(r"^#{1,6}\s", clean[line_end:], re.MULTILINE)
        end = line_end + nxt.start() if nxt else len(clean)
        entries.append((int(m.group(1)), clean[start:end]))
    return entries


def digest_entry(digest_text: str, n: int) -> str | None:
    """Запись цикла N из дайджеста: от `# Дайджест владельцу — цикл N`
    до следующего `# Дайджест владельцу` или до конца файла. Часть 6 внутри
    записи открывает свой H1 («Про всех агентов за окно …») — границей он
    не является."""
    matches = list(DIGEST_ENTRY_RE.finditer(digest_text))
    starts: dict[int, int] = {}
    for m in matches:
        num = re.search(r"цикл\s+(\d+)", m.group(0))
        if num and int(num.group(1)) not in starts:
            starts[int(num.group(1))] = m.start()
    start = starts.get(n)
    if start is None:
        return None
    nxt = [m.start() for m in matches if m.start() > start]
    end = nxt[0] if nxt else len(digest_text)
    return digest_text[start:end].strip()


def check_entry(entry: str, n: int, tmp: pathlib.Path,
                repo: pathlib.Path) -> list[str]:
    """Проблемы одной записи; repo — база относительных путей (у фикскур — tmp)."""
    problems: list[str] = []

    brief = BRIEF_RE.search(entry)
    digest = DIGEST_RE.search(entry)
    if not brief:
        problems.append(f"цикл {n}: нет строки 'брифинг: docs/agent/briefings/B-*.json'")
    if not digest:
        problems.append(f"цикл {n}: нет строки 'digest: docs/agent/OWNER-DIGEST.md#цикл-{n}'")
    if problems:
        return problems

    if "#" not in digest.group(1):
        return problems + [f"цикл {n}: digest без якоря '#цикл-N': {digest.group(1)}"]
    digest_rel, anchor = digest.group(1).rsplit("#", 1)
    num = re.search(r"(\d+)$", anchor)
    if not num:
        return problems + [f"цикл {n}: якорь дайджеста без номера цикла: #{anchor}"]
    if int(num.group(1)) != n:
        problems.append(f"цикл {n}: якорь дайджеста указывает на другой цикл: #{anchor}")

    digest_path = repo / digest_rel
    if not digest_path.exists():
        return problems + [f"цикл {n}: файл дайджеста не существует: {digest_rel}"]

    digest_text = digest_path.read_text(encoding="utf-8")
    anchor_heading = re.compile(
        rf"^#{{1,6}}\s.*цикл\s+{num.group(1)}\b", re.IGNORECASE | re.MULTILINE)
    if not anchor_heading.search(digest_text):
        return problems + [f"цикл {n}: якорь дайджеста не существует: #{anchor}"]

    entry_d = digest_entry(digest_text, int(num.group(1)))
    if entry_d is None:
        return problems + [f"цикл {n}: запись дайджеста не найдена в {digest_rel}"]
    lint_file = tmp / "digest-entry.md"
    lint_file.write_text(entry_d, encoding="utf-8")
    rc, out = run_tool("owner_digest.py", "--check", str(lint_file))
    if rc != 0:
        last = out.splitlines()[-1] if out else f"rc={rc}"
        problems.append(f"цикл {n}: дайджест не прошёл линтер owner_digest --check: {last}")

    brief_path = repo / brief.group(1)
    if not brief_path.exists():
        return problems + [f"цикл {n}: снапшот брифинга не существует: {brief.group(1)}"]
    rc, out = run_tool("main_briefing.py", "--check", brief.group(1))
    if rc != 0:
        first = out.splitlines()[0] if out else f"rc={rc}"
        problems.append(f"цикл {n}: брифинг не закрыт (main_briefing --check rc={rc}): {first}")
    return problems


def problems_for(journal: pathlib.Path) -> list[str]:
    """Проблемы последней ЗАКРЫВАЕМОЙ (main'овской) записи; пустой список = цикл закрыт.

    Гейт валидирует только собственные циклы main (P-091): запись main несёт
    строку `брифинг:` (протокол §1); агентские записи (самопостановки, сдачи)
    брифинга не имеют и вердикт не двигают. Поэтому от конца журнала идём
    назад до последней записи с `брифинг:`; агентские записи после неё — шум.
    """
    text = journal.read_text(encoding="utf-8")
    entries = journal_entries(text)
    if not entries:
        return [f"журнал {journal.name} не содержит ни одной записи '### Цикл N'"]
    for n, entry in reversed(entries):
        if BRIEF_RE.search(entry):
            with tempfile.TemporaryDirectory(prefix="cycle-close-") as td:
                return check_entry(entry, n, pathlib.Path(td), REPO)
    return ["журнал не содержит ни одной записи main (с 'брифинг:') — цикл не закрыт"]


# --------------------------------------------------------------- selftest
SNAPSHOT = "docs/agent/briefings/B-20261206T132457Z.json"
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


def fixture_journal(digest_path: pathlib.Path, snapshot: str, n: int = 900) -> str:
    """Журнал-фикстура: старый цикл без доклада (не краснеет) + последний закрыт."""
    old = ("### Цикл 899 — 2026-12-06 — исторический цикл без дайджеста\n\n"
           "историческая запись: тогда протокола закрытия ещё не было,\n"
           "ретроактивного красного нет.\n\n")
    last = (f"### Цикл {n} — 2026-12-06 — закрыт по протоколу\n\n"
            f"- брифинг: {snapshot} (ACTION REQUIRED: нет)\n"
            f"- digest: {digest_path}#цикл-{n}\n"
            "- тело записи: прибор смотрит на строки-ссылки брифинга и дайджеста\n\n")
    return "## Журнал агента\n\n" + old + last


def _run_case(tmp: pathlib.Path, name: str, journal_text: str) -> list[str]:
    journal = tmp / f"journal-{name}.md"
    journal.write_text(journal_text, encoding="utf-8")
    return problems_for(journal)


def selftest() -> int:
    """fires/silent/specific на tmp-фикстурах; обе стороны каждого контроля."""
    ok = bad = 0

    def chk(name: str, cond: bool) -> None:
        nonlocal ok, bad
        ok += bool(cond)
        bad += not cond
        print(f"  {'ok ' if cond else 'BAD'}  {name}")

    with tempfile.TemporaryDirectory(prefix="cycle-close-") as td:
        tmp = pathlib.Path(td)
        digest = tmp / "FIX-DIGEST.md"
        digest.write_text(FIX_DIGEST.format(snapshot=SNAPSHOT), encoding="utf-8")
        clean = fixture_journal(digest, SNAPSHOT)

        # silent: полный цикл — зелёный
        chk("silent: полный цикл зелёный",
            _run_case(tmp, "clean", clean) == [])

        # fires: последняя запись без строки digest — красный
        no_digest = clean.replace(f"- digest: {digest}#цикл-900\n", "")
        found = _run_case(tmp, "no-digest", no_digest)
        chk("fires: нет строки digest — красный",
            any("нет строки 'digest:" in x for x in found))

        # fires: ACTION без резолюции — красный
        snap_open = tmp / "B-open.json"
        snap_open.write_text(json.dumps(
            {"ts": "2026-12-06T00:00:00Z", "head": "fixture",
             "agents": ["main"],
             "items": [{"id": "R1-code", "rule": "R1", "facts": "ready=1",
                        "action": "выдать исполнителю"}],
             "resolutions": []}, ensure_ascii=False), encoding="utf-8")
        found = _run_case(tmp, "open-action",
                          fixture_journal(digest, str(snap_open)))
        chk("fires: ACTION без резолюции — красный",
            any("брифинг не закрыт" in x for x in found))

        # fires: якорь дайджеста на другой цикл — красный
        wrong_anchor = clean.replace(f"#цикл-900", "#цикл-899")
        found = _run_case(tmp, "wrong-anchor", wrong_anchor)
        chk("fires: якорь на другой цикл — красный",
            any("другой цикл" in x for x in found))

        # specific: старый цикл без дайджеста не краснеет (в фикстуре цикл 899
        # без строк протокола присутствует во ВСЕХ случаях выше; зелёные из них —
        # доказательство отсутствия ретроактивного красного)
        chk("specific: старый цикл без дайджеста не краснеет",
            _run_case(tmp, "specific", clean) == [])

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        description="T1.4: цикл не закрыт без дайджеста и резолюций брифинга")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--journal", default="docs/agent/AGENT_LOG.md",
                    help="журнал (путь от корня репо); по умолчанию — живой")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    problems = problems_for((REPO / args.journal).resolve())
    if problems:
        for p in problems:
            print(f"  РАСХОЖДЕНИЕ: {p}")
        print("CYCLE_CLOSE_RED: последний цикл не закрыт по протоколу")
        return 1
    print("CYCLE_CLOSE_GREEN: последний цикл закрыт — дайджест и брифинг на месте")
    return 0


if __name__ == "__main__":
    sys.exit(main())
