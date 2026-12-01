#!/usr/bin/env python3
"""tools/contour_time.py — доля времени main по трём контурам (T-P1-7).

## Зачем

Аудит `T-P1-7`: развести main на три контура и логировать время. Приёмка —
«METRICS показывает долю времени по контурам; ≥1 ревизия картины с
перераспределением ресурсов».

Наблюдение 01.12: main весь день смешивал три разные работы и не мог ответить,
куда ушло время. Метрика «сколько задач» этого не показывает.

## Три контура

| контур | что входит |
|---|---|
| **quality** | приёмка сдач, валидации, решения, ревью, гейт |
| **processing** | раздача задач, публикация, реализация, кодинг |
| **coordination** | картина, приоритеты, ресурсы, среда, почта |

## Как считается

Из `audit_events` (hash chain) по `action` и `actor='main'`:

    quality:      *.review, *.decision, validation.*, gate.*, *.accept
    processing:   task.publish, proposal.*, integration.*, *.claim
    coordination: message.*, lease.*, *.reap, *.migrate

События без маппинга попадают в `other` — это сигнал, что контур не описан.

## Использование

    python3 tools/contour_time.py            # отчёт
    python3 tools/contour_time.py --hours 24 # за окно
    python3 tools/contour_time.py --write    # дописать секцию в METRICS.md
"""
from __future__ import annotations

import argparse
import collections
import datetime
import pathlib
import sqlite3
import sys

REPO = pathlib.Path("/root/marfagenez")
DB = REPO / "lab/state/control.db"

QUALITY = ("review", "decision", "validation", "gate", "accept", "validate",
           "integrated", "alias")
PROCESSING = ("publish", "proposal", "integration", "claim", "submit", "release")
COORD = ("message", "lease", "reap", "migrate", "heartbeat", "cancel")


def contour_of(action: str) -> str:
    a = (action or "").lower()
    for k in QUALITY:
        if k in a:
            return "quality"
    for k in PROCESSING:
        if k in a:
            return "processing"
    for k in COORD:
        if k in a:
            return "coordination"
    return "other"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DB))
    ap.add_argument("--hours", type=float, default=0, help="окно в часах (0 = всё)")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    c = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    where, params = "actor='main'", []
    if a.hours > 0:
        since = (datetime.datetime.now(datetime.timezone.utc)
                 - datetime.timedelta(hours=a.hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        where += " AND created_at >= ?"
        params.append(since)

    rows = c.execute(
        f"select action, created_at from audit_events where {where}", params).fetchall()
    c.close()

    by_contour = collections.Counter()
    by_action = collections.Counter()
    for action, _ in rows:
        by_contour[contour_of(action)] += 1
        by_action[action] += 1

    total = sum(by_contour.values())
    order = ["quality", "processing", "coordination", "other"]
    label = {"quality": "качество", "processing": "обработка",
             "coordination": "координация", "other": "не описано"}

    lines = [f"=== время main по контурам{' за ' + str(a.hours) + 'ч' if a.hours else ''} ===",
             f"  событий: {total}"]
    if total:
        for k in order:
            n = by_contour.get(k, 0)
            if not n:
                continue
            pct = 100.0 * n / total
            bar = "#" * int(pct / 4)
            lines.append(f"  {label[k]:12s} {n:5d}  {pct:5.1f}%  {bar}")

    if by_contour.get("other"):
        lines.append("")
        lines.append("  НЕ ОПИСАННЫЕ действия (добавь в маппинг):")
        for action, n in by_action.most_common():
            if contour_of(action) == "other":
                lines.append(f"    {n:4d}  {action}")

    text = "\n".join(lines)
    print(text)

    if a.write:
        out = REPO / "docs/agent/CONTOURS.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            "# КОНТУРЫ MAIN — доля времени (T-P1-7)\n\n"
            f"Обновлено `{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}` "
            f"(`python3 tools/contour_time.py --write`)\n\n```\n{text}\n```\n\n"
            "> Контуры по `lab/MAIN.md` §22. «Не описано» — сигнал, что действие\n"
            "> аудита не отнесено ни к одному контуру.\n",
            encoding="utf-8")
        print(f"\nзаписано: {out.relative_to(REPO)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
