#!/usr/bin/env python3
"""Теги записей журнала: science|harness|debt (AUD-T6).

Заголовок записи `### Цикл N — дата — заголовок [тег]` обязан нести один из
тегов начиная с BASELINE_CYCLE (храповик: более старые записи не переписываются
задним числом — это была бы правка истории). Доля science печатается для
owner_digest (пол не вводится — Q-044, только измерение).

Usage:
    python3 checks/log_tags.py             # проверка + доля
    python3 checks/log_tags.py --selftest  # подложенные дефекты -> RED по номеру
"""

import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOG = ROOT / "docs/agent/AGENT_LOG.md"

BASELINE_CYCLE = 910
FLOOR_AFTER = 10      # Q-044 (решено 07.12): с 10-го измеренного цикла
FLOOR_SHARE = 0.30    # science-доля не ниже 30%
TAGS = ("science", "harness", "debt")
HEAD = re.compile(r"^### Цикл (\d+) — .+\[([a-z]+)\]\s*$")
HEAD_ANY = re.compile(r"^### Цикл (\d+) — .+$")


def parse(text: str):
    entries = []
    for line in text.splitlines():
        m = HEAD.match(line)
        if m:
            entries.append((int(m.group(1)), m.group(2)))
            continue
        m = HEAD_ANY.match(line)
        if m:
            entries.append((int(m.group(1)), None))
    return entries


def problems(entries):
    out = []
    for n, tag in entries:
        if n < BASELINE_CYCLE:
            continue
        if tag is None:
            out.append(f"LOG_TAGS RED: Цикл {n} без тега [science|harness|debt] (baseline {BASELINE_CYCLE})")
        elif tag not in TAGS:
            out.append(f"LOG_TAGS RED: Цикл {n} — неизвестный тег [{tag}]")
    return out


def share(entries):
    recent = [t for n, t in entries if t and n >= BASELINE_CYCLE]
    c = Counter(recent)
    total = sum(c.values())
    s = c.get("science", 0) / total if total else 0.0
    return total, s


def main() -> int:
    text = LOG.read_text(encoding="utf-8")
    if "--selftest" in sys.argv[1:]:
        planted = text + "\n### Цикл 999999 — 2099-01-01 — planted untagged\n"
        p1 = problems(parse(planted))
        ok1 = any("999999" in x for x in p1)
        planted2 = text + "\n### Цикл 999999 — 2099-01-01 — planted bogus [foo]\n"
        p2 = problems(parse(planted2))
        ok2 = any("неизвестный тег" in x for x in p2)
        print(f"selftest untagged caught: {ok1}; bogus-tag caught: {ok2}")
        return 0 if (ok1 and ok2) else 1
    entries = parse(text)
    p = problems(entries)
    if p:
        for x in p:
            print(x)
        return 1
    total, s = share(entries)
    if total >= FLOOR_AFTER and s < FLOOR_SHARE:
        print(f"LOG_TAGS RED: science-доля {s:.2f} < пола {FLOOR_SHARE:.2f} при {total} измеренных циклах (Q-044)")
        return 1
    print(f"LOG_TAGS GREEN: записей от baseline {BASELINE_CYCLE}: {total}; science-доля окна: {s:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
