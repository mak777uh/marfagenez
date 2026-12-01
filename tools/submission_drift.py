#!/usr/bin/env python3
"""tools/submission_drift.py — сдача в БД vs результат в дереве.

Проблема 01.12: 34 записи `submissions.status='received'` висели с 26.11, и я решил,
что это очередь работы. На деле артефакты **уже влиты** в literature/map/:
сдача SUB-DEVIN-S7Y-001 -> атомы FAST-S7Y-01/02/03 в atoms.jsonl.

То есть состояние в control.db расходится с состоянием дерева: работа сделана и
принята де-факто, но учёт этого не знает. Ровно тот же класс, что coverage.json,
отстававший от atoms.jsonl (его ловит mapdrift).

Эта проверка не «принимает» сдачи сама — она показывает, какие `received`
похожи на уже влитые, чтобы main решал пачкой, а не 34 раза по часу.

Использование:
  python3 tools/submission_drift.py           # отчёт
  python3 tools/submission_drift.py --json    # машиночитаемо
Выход: rc=0 всегда (отчёт, не гейт). Решение — за main.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import sys

REPO = pathlib.Path("/root/marfagenez")
DB = REPO / "lab/state/control.db"
MAP = REPO / "literature/map"


def _map_tokens() -> set[str]:
    """Токены всех атомов/рёбер карты — ищем, что из сдачи уже влито."""
    toks: set[str] = set()
    for f in ("atoms.jsonl", "edges.jsonl"):
        p = MAP / f
        if not p.exists():
            continue
        for line in p.open(encoding="utf-8", errors="replace"):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            for k in ("atom", "id", "edge", "source", "target"):
                v = d.get(k)
                if isinstance(v, str):
                    toks.add(v)
    return toks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    toks = _map_tokens()
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = c.execute(
        """select id, task_id, agent_id, submitted_at, artifacts_json, scientific_outcome
             from submissions where status='received' order by submitted_at"""
    ).fetchall()
    c.close()

    out = []
    for sid, tid, agent, at, arts_json, outcome in rows:
        arts = []
        try:
            arts = [x.get("path", "") for x in json.loads(arts_json or "[]")]
        except Exception:
            pass
        # эвристика «влито»: в имени артефакта есть токен карты, либо исходник
        # содержит идентификатор атома, который уже в карте
        hit = None
        for ap_ in arts:
            stem = pathlib.Path(ap_).stem
            # FAST-S7Y-atoms-20261126 -> ищем FAST-S7Y
            upper = stem.upper()
            for t in toks:
                if not t or len(t) < 5:
                    continue
                if t.upper() in upper:
                    hit = t
                    break
            if hit:
                break
        out.append({
            "submission": sid, "task": tid, "agent": agent,
            "submitted_at": at, "artifacts": arts,
            "map_hit": hit,
            "verdict": "likely_integrated" if hit else "needs_review",
        })

    integrated = [x for x in out if x["verdict"] == "likely_integrated"]
    review = [x for x in out if x["verdict"] == "needs_review"]

    if a.json:
        print(json.dumps({"total": len(out), "likely_integrated": len(integrated),
                          "needs_review": len(review), "items": out},
                         ensure_ascii=False, indent=2))
        return 0

    print("=== сдачи received vs карта ===")
    print(f"  всего received: {len(out)}")
    print(f"  похожи на уже влитые: {len(integrated)}")
    print(f"  требуют разбора:      {len(review)}")
    print()
    if integrated:
        print("  --- похожи на влитые (можно закрыть пачкой после выборки) ---")
        for x in integrated[:15]:
            print(f"    {x['submission'][:34]:36s} -> карта: {x['map_hit']}")
        if len(integrated) > 15:
            print(f"    ... и ещё {len(integrated)-15}")
    if review:
        print()
        print("  --- требуют ручного разбора ---")
        for x in review[:10]:
            print(f"    {x['submission'][:34]:36s} {x['task'][:38]}")
    print()
    print("  Эта проверка НЕ принимает сдачи — она показывает, где учёт отстал от дерева.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
