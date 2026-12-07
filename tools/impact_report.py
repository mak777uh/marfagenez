#!/usr/bin/env python3
"""Импакт против затраченного времени (новый прибор, ответ на вопрос владельца 07.12).

Что уже есть в лаборатории по отдельности:
  - MAIN-BOARD: у каждого пункта рейтинг «Импакт N, вред M»;
  - lab/perf-ledger.jsonl: секунды по проверкам (section/label);
  - AGENT_LOG.md: циклы (единица работы агентов).

Общего «импакт на час» не было. Прибор сводит закрытые пункты доски с числом
циклов журнала между датами и печатает оценку: импакт/цикл. Время в часах не
выводится: журнал не пишет длительность циклов — это ограничение названо, а не
замазано (правило лаборатории: честный исход, не подгонка).

Usage:
    python3 tools/impact_report.py
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOARD = ROOT / "docs/agent/MAIN-BOARD.md"
LOG = ROOT / "docs/agent/AGENT_LOG.md"

ROW = re.compile(r"^\|\s*(M-\d+|A-\d+|Q-\d+)\s*\|(.+?)\|(.+?)\|", re.S)
IMPACT = re.compile(r"Импакт\s*(\d)")


def board_items():
    items = []
    for line in BOARD.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        m = re.match(r"^(M-\d+|A-\d+|Q-\d+)$", cells[0])
        if not m:
            continue
        text = " ".join(cells[1:])
        im = IMPACT.search(text)
        status = cells[2] if len(cells) > 2 else "?"
        items.append(
            {
                "id": cells[0],
                "impact": int(im.group(1)) if im else None,
                "status": status,
            }
        )
    return items


def cycles():
    return [int(x) for x in re.findall(r"^### Цикл (\d+)", LOG.read_text(encoding="utf-8"), re.M)]


def main() -> int:
    items = board_items()
    cyc = cycles()
    total = len(cyc)
    closed = [i for i in items if "закрыт" in i["status"] or "закрыто" in i["status"]]
    rated = [i for i in items if i["impact"] is not None]
    closed_rated = [i for i in closed if i["impact"] is not None]
    print(f"пунктов на доске: {len(items)}; с рейтингом импакта: {len(rated)}; закрытых: {len(closed)}; закрытых с импактом: {len(closed_rated)}")
    print(f"циклов журнала: {total} (длительность циклов не пишется — импакт/цикл, не импакт/час)")
    if closed_rated:
        mean_impact = sum(i["impact"] for i in closed_rated) / len(closed_rated)
        print(f"средний импакт закрытого пункта: {mean_impact:.2f}")
        print(f"импакт/цикл (средний импакт / циклы): {mean_impact / total:.4f}")
    top = sorted([i for i in rated if i["impact"] >= 4], key=lambda x: -x["impact"])
    print("пункты с импактом >= 4:")
    for i in top[:12]:
        print(f"  {i['id']}: импакт {i['impact']}, статус {i['status'][:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
