#!/usr/bin/env python3
"""Леджер передач сабагентам и таблица «про всех агентов» (T1.2 PLAN-MAIN-LOOP).

Леджер: lab/state/subagents.jsonl — append-only; передача без записи в леджере
не существует (MAIN §18.5 становится прибором).

Режимы:
  --handoff-add  --agent A --task T --branch B --worktree W --deadline ISO
  --handoff-return --id H-... --status returned|partial|lost --ref REF
  --overdue                   просроченные передачи без возврата
  --roundup --from ISO --to ISO   markdown-таблица ВСЕХ агентов за окно:
      агенты реестра (agents) + субагенты леджера; кто что делал (задачи из
      control.db), что вернул, ошибки/ждёт, молчал (нет событий в окне).
      Пропущенный агент = красное при генерации: модель не может «забыть»
      того, кого перечислил скрипт.

Выход --roundup вставляется в часть 6 дайджеста владельцу (T1.3).
Запуск: python3 tools/agent_roundup.py --roundup --from 2026-12-05T00:00:00Z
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
LEDGER = ROOT / "lab/state/subagents.jsonl"


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def read_ledger() -> list:
    if not LEDGER.is_file():
        return []
    out = []
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def append_ledger(rec: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def parse_ts(s: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))


def roundup(frm: str, to: str) -> str:
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    agents = {}
    for r in db.execute("SELECT agent_id, status FROM agents"):
        agents[r["agent_id"]] = {"role": "реестр", "did": [], "returned": [],
                                 "silent": True}
    for h in read_ledger():
        a = agents.setdefault(h["agent"], {"role": "субагент", "did": [],
                                           "returned": [], "silent": True})
        a["role"] = "субагент"
        a["did"].append("передача " + h["handoff_id"] + ": " + str(h.get("task_id", "?")))
        if h.get("return_status"):
            a["returned"].append(h["handoff_id"] + ": " + h["return_status"])
            a["silent"] = False
    # события в окне; поле времени и agent_id — свои у каждой таблицы
    for tbl, ts_col, label, has_agent in (
            ("submissions", "submitted_at", "submission", True),
            ("decisions", "created_at", "decision", False),
            ("integrations", "finished_at", "integration", False)):
        sel = ("SELECT id, " + ts_col + " AS ts"
               + (", agent_id" if has_agent else "") + " FROM " + tbl)
        for r in db.execute(sel):
            ts = str(r["ts"])
            try:
                ts_dt = (parse_ts(ts) if "T" in ts
                         else datetime.datetime.fromtimestamp(float(ts), datetime.timezone.utc))
            except Exception:
                continue
            if not (parse_ts(frm) <= ts_dt <= parse_ts(to)):
                continue
            aid = (r["agent_id"] if has_agent else None) or "main"
            a = agents.setdefault(aid, {"role": "реестр", "did": [],
                                        "returned": [], "silent": True})
            a["did"].append(label + " " + r["id"])
            a["silent"] = False
    for r in db.execute("SELECT claimed_by, id FROM tasks WHERE claimed_by IS NOT NULL"):
        aid = r["claimed_by"]
        if aid in agents:
            agents[aid]["did"].append("claim " + r["id"])
            agents[aid]["silent"] = False
    db.close()

    lines = ["| агент | роль | что делал | вернул | статус |",
             "|---|---|---|---|---|"]
    for aid, a in sorted(agents.items()):
        did = "; ".join(a["did"][-3:]) or "—"
        ret = "; ".join(a["returned"][-2:]) or "—"
        status = ("молчал (нет событий в окне)" if a["silent"] else "активен")
        lines.append("| " + aid + " | " + a["role"] + " | " + did + " | " + ret + " | " + status + " |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--handoff-add", action="store_true")
    ap.add_argument("--agent")
    ap.add_argument("--task")
    ap.add_argument("--branch")
    ap.add_argument("--worktree")
    ap.add_argument("--deadline")
    ap.add_argument("--handoff-return", action="store_true")
    ap.add_argument("--id")
    ap.add_argument("--status", choices=["returned", "partial", "lost"])
    ap.add_argument("--ref")
    ap.add_argument("--overdue", action="store_true")
    ap.add_argument("--roundup", action="store_true")
    ap.add_argument("--from")
    ap.add_argument("--to")
    args = ap.parse_args()

    if args.handoff_add:
        if not (args.agent and args.task):
            ap.error("--handoff-add требует --agent и --task")
        n = len(read_ledger()) + 1
        rec = {"handoff_id": "H-" + now_iso().replace(":", "") + "-" + str(n),
               "agent": args.agent, "task_id": args.task,
               "branch": args.branch or "", "worktree": args.worktree or "",
               "deadline_ts": args.deadline or "",
               "created_at": now_iso(), "return_status": None, "return_ref": None}
        append_ledger(rec)
        print("передача записана: " + rec["handoff_id"] + " -> " + args.agent)
        return 0

    if args.handoff_return:
        if not (args.id and args.status):
            ap.error("--handoff-return требует --id и --status")
        ledger = read_ledger()
        found = False
        for h in ledger:
            if h["handoff_id"] == args.id:
                h["return_status"] = args.status
                h["return_ref"] = args.ref or ""
                h["returned_at"] = now_iso()
                found = True
        if not found:
            print("нет передачи " + args.id)
            return 1
        LEDGER.write_text(
            "\n".join(json.dumps(h, ensure_ascii=False) for h in ledger) + "\n",
            encoding="utf-8")
        print("возврат записан: " + args.id + " -> " + args.status)
        return 0

    if args.overdue:
        now = datetime.datetime.now(datetime.timezone.utc)
        overdue = 0
        for h in read_ledger():
            if h.get("return_status"):
                continue
            if h.get("deadline_ts"):
                if parse_ts(h["deadline_ts"]) < now:
                    print("OVERDUE: " + h["handoff_id"] + " -> " + h["agent"])
                    overdue += 1
        print("просрочено: " + str(overdue))
        return 0 if overdue == 0 else 1

    if args.roundup:
        frm = getattr(args, "from") or (now_iso()[:10] + "T00:00:00Z")
        to = getattr(args, "to") or now_iso()
        print("# Про всех агентов за окно " + frm + " .. " + to)
        print()
        print(roundup(frm, to))
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
