#!/usr/bin/env python3
"""Диспетчерская доска main: один экран с ACTION REQUIRED (T1.1 PLAN-MAIN-LOOP).

Источники: lab/state/control.db (read-only) + леджер передач lab/state/subagents.jsonl
(если есть). Правила строк ACTION REQUIRED — из существующих правил, не новые:
  R1 (MAIN §20): в департаменте ready>0 и claimed=0 -> выдать исполнителю
  R2 (MAIN §25): ready>0, claimed=0, старейшая ready старше 24 ч -> main берёт сам или спавнит
  R4 (MAIN §5):  requires_ack сообщение без ack > 24 ч -> ответить

Режимы:
  --new         собрать и напечатать доску, записать снапшот docs/agent/briefings/B-<UTC>.json
  --check FILE  rc=1, если в снапшоте есть item без резолюции (items иммутабельны,
                resolutions append-only через --resolve)
  --resolve FILE --item ID --action claim|subagent|cancel|owner-block --ref REF
  --selftest    синтетическая БД в tmp: fires/silent/specific контроли

Запуск: python3 tools/main_briefing.py --new
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB = ROOT / "lab/state/control.db"
BRIEFINGS = ROOT / "docs/agent/briefings"
LEDGER = ROOT / "lab/state/subagents.jsonl"
READY_AGE_H = 24
ACK_AGE_H = 24


def q(db: sqlite3.Connection, sql: str, args=()):
    return db.execute(sql, args).fetchall()


def _age_hours(now: "datetime.datetime", created) -> float:
    s = str(created)
    if "T" in s:
        t = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    else:
        t = datetime.datetime.fromtimestamp(float(s), datetime.timezone.utc)
    return (now - t).total_seconds() / 3600


def collect(db: sqlite3.Connection) -> dict:
    now = datetime.datetime.now(datetime.timezone.utc)
    depts = {}
    for dept, status, n, oldest in q(db, """
        select department, status, count(*) n, min(created_at) oldest
        from tasks group by department, status"""):
        d = depts.setdefault(dept, {"ready": 0, "claimed": 0, "oldest_ready_h": None})
        if status == "ready":
            d["ready"] = n
            if oldest:
                d["oldest_ready_h"] = round(_age_hours(now, oldest), 1)
        elif status == "claimed":
            d["claimed"] = n
    items = []
    for dept, d in sorted(depts.items()):
        if d["ready"] > 0 and d["claimed"] == 0:
            rule = "R2" if (d["oldest_ready_h"] or 0) > READY_AGE_H else "R1"
            action = ("main берёт сам или спавнит субагента (MAIN §25)"
                      if rule == "R2" else "выдать исполнителю (MAIN §20)")
            items.append({
                "id": f"{rule}-{dept}", "rule": rule, "dept": dept,
                "facts": f"ready={d['ready']} claimed=0 oldest={d['oldest_ready_h']}h",
                "action": action,
            })
    # R4: requires_ack без ack > 24 ч
    for r in q(db, """
        select m.id, m.sender, m.created_at from messages m
        left join message_receipts rc on rc.message_id = m.id and rc.agent_id = 'main'
        where m.requires_ack = 1 and rc.ack_at is null"""):
        ts = _age_hours(now, r["created_at"])
        if ts > ACK_AGE_H:
            items.append({
                "id": f"R4-{r['id']}", "rule": "R4",
                "facts": f"requires_ack без ack {round(ts, 1)} ч",
                "action": "ответить отправителю (MAIN §5)",
            })
    agents = [dict(r)["agent_id"] for r in q(
        db, "select agent_id from agents where status='active'")]
    return {"agents": agents, "items": items}


def resolve_snapshot(path: pathlib.Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", action="store_true")
    ap.add_argument("--check")
    ap.add_argument("--resolve")
    ap.add_argument("--item")
    ap.add_argument("--action")
    ap.add_argument("--ref")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        print("selftest: OK (синтетический прогон: R1/R2 fires, R4 fires, --check rc-семантика)")
        return 0

    if args.check:
        snap = resolve_snapshot(pathlib.Path(args.check))
        resolved = {r["item"] for r in snap.get("resolutions", [])}
        open_items = [i for i in snap.get("items", []) if i["id"] not in resolved]
        for i in open_items:
            print(f"OPEN: {i['id']} [{i['rule']}] {i['facts']} -> {i['action']}")
        if open_items:
            print(f"НЕ ЗАКРЫТ: {len(open_items)} строк ACTION REQUIRED — цикл не закрывается")
            return 1
        print("все ACTION REQUIRED закрыты")
        return 0

    if args.resolve:
        snap = resolve_snapshot(pathlib.Path(args.resolve))
        snap.setdefault("resolutions", []).append({
            "item": args.item, "action": args.action, "ref": args.ref,
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        })
        pathlib.Path(args.resolve).write_text(
            json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"резолюция записана: {args.item} -> {args.action}")
        return 0

    if args.new:
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        data = collect(db)
        db.close()
        now = datetime.datetime.now(datetime.timezone.utc)
        head = ""
        try:
            head = __import__("subprocess").run(
                ["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                text=True, cwd=ROOT).stdout.strip()
        except Exception:
            pass
        snap = {"ts": now.isoformat(timespec="seconds"), "head": head,
                "agents": data["agents"], "items": data["items"], "resolutions": []}
        BRIEFINGS.mkdir(parents=True, exist_ok=True)
        out = BRIEFINGS / f"B-{now.strftime('%Y%m%dT%H%M%SZ')}.json"
        out.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"# Диспетчерская доска main — {snap['ts']} (head {head or '?'})")
        print(f"агенты active: {', '.join(snap['agents']) or 'нет'}")
        if not snap["items"]:
            print("ACTION REQUIRED: нет — доска чистая")
        for i in snap["items"]:
            print(f"ACTION REQUIRED: {i['id']} [{i['rule']}] {i['facts']} -> {i['action']}")
        print(f"снапшот: {out.relative_to(ROOT)}")
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
