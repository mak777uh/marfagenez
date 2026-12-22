#!/usr/bin/env python3
"""Следующий свободный номер цикла в журнале — выводом, а не памятью.

Зачем прибор. Номер цикла в `docs/agent/AGENT_LOG.md` обязан быть непрерывным:
`checks/log_check.py` краснеет, если между записями есть дыра. Три раза за смену
08.12 номер занимали «на глаз» (две записи пришлось переименовывать), потому что
агенты и координатор пишут в журнал параллельно. Номер — это не решение, это
факт дерева, и его надо спрашивать у дерева.

    python3 tools/journal_next.py            # печатает следующий номер
    python3 tools/journal_next.py --check 42 # rc=1, если 42 — не следующий

Коды возврата: 0 — номер следующий (или напечатан), 1 — номер не тот.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOG = ROOT / "docs/agent/AGENT_LOG.md"
HEAD = re.compile(r"^### Цикл (\d+)\b", re.M)


def cycles(text: str) -> list[int]:
    return [int(m.group(1)) for m in HEAD.finditer(text)]


def next_cycle(text: str) -> int:
    found = cycles(text)
    return (max(found) if found else 0) + 1


def gaps(text: str) -> list[int]:
    found = sorted(set(cycles(text)))
    if not found:
        return []
    return [n for n in range(1, max(found) + 1) if n not in found]


def main() -> int:
    text = LOG.read_text(encoding="utf-8", errors="replace")
    nxt = next_cycle(text)
    miss = gaps(text)
    if "--check" in sys.argv:
        want = int(sys.argv[sys.argv.index("--check") + 1])
        if want != nxt:
            print(f"JOURNAL_NEXT_RED: {want} — не следующий; следующий {nxt}"
                  + (f"; дыры: {miss}" if miss else ""))
            return 1
        print(f"JOURNAL_NEXT: {want} — следующий, дыр нет" if not miss
              else f"JOURNAL_NEXT: {want} — следующий, но в журнале дыры: {miss}")
        return 1 if miss else 0
    print(nxt)
    if miss:
        print(f"  (в журнале дыры: {miss} — сначала закрой их)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
