#!/usr/bin/env python3
"""tools/lab_metrics.py — метрики лабы из control.db -> docs/agent/METRICS.md.

T-P0-6 / CODE-2026-0009. Проблема: живые числа (доска, простой, возраст ready)
считаются руками и расходятся с базой уже через час; AGENT_STATE.md разросся до
1093 строк ручного текста при правиле ≤250.

Решение: один генератор. Все числа берутся из control.db и повторяются при
повторном запуске в ту же минуту. Файл пиннится к HEAD.

Использование:
  python3 tools/lab_metrics.py            # печатает в stdout
  python3 tools/lab_metrics.py --write    # пишет docs/agent/METRICS.md
  python3 tools/lab_metrics.py --check    # rc=1, если файл устарел
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import sqlite3
import subprocess
import sys

REPO = pathlib.Path("/root/marfagenez")
DB = REPO / "lab/state/control.db"
OUT = REPO / "docs/agent/METRICS.md"


def _head() -> str:
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=15).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def collect() -> dict:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    q = lambda sql, *a: c.execute(sql, a).fetchall()
    one = lambda sql, *a: c.execute(sql, a).fetchone()[0]

    board = dict(q("select status, count(*) from tasks group by status"))
    by_dept = q("""select department, status, count(*) from tasks
                    where status in ('ready','claimed') group by department, status
                    order by department""")
    oldest_ready = one("""select coalesce(min(created_at),'') from tasks where status='ready'""")
    integrated_24h = one("""select count(*) from tasks
                             where status='integrated' and created_at >= ?""",
                         (datetime.datetime.now(datetime.timezone.utc)
                          - datetime.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'))
    trust = dict(q("select coalesce(trust_level,'?'), count(*) from validations group by 1"))
    agents = q("select agent_id, status from agents order by agent_id")
    active_leases = one("""select count(*) from leases where state not in ('released','expired')""")
    unacked = one("""select count(*) from messages m
                      where m.requires_ack=1 and not exists (
                        select 1 from message_receipts r
                         where r.message_id=m.id and r.ack_at is not null)""")
    user_version = one("pragma user_version")
    n_tasks = one("select count(*) from tasks")
    n_validations = one("select count(*) from validations")
    c.close()

    # audit chain: считаем как в ControlPlane2 (последний event_hash сходится)
    try:
        sys.path.insert(0, str(REPO))
        from lab.service.v2_ops import ControlPlane2
        chain_ok = ControlPlane2(str(DB)).verify_audit_chain()
    except Exception:
        chain_ok = None

    age_min = None
    if oldest_ready:
        try:
            t = datetime.datetime.strptime(oldest_ready[:19], "%Y-%m-%dT%H:%M:%S")
            age_min = int((datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - t).total_seconds() // 60)
        except ValueError:
            pass

    # связь формула <-> доказательство: сколько формул имеют Lean-декларацию
    fl_total = fl_linked = 0
    try:
        import re as _re
        lfl = json.loads((REPO / "lab/lean-formula-links.json").read_text(encoding="utf-8"))
        fl_linked = len({l["formula_id"] for l in lfl.get("links", [])})
        docs = list((REPO / "docs").glob("FORMULA-*.md"))
        ids = set()
        for d in docs:
            for m in _re.finditer(r"F-[0-9]{3}", d.read_text(encoding="utf-8", errors="replace")):
                ids.add(m.group(0))
        fl_total = len(ids)
    except Exception:
        pass

    agent_state_lines = 0
    ags = REPO / "docs/agent/AGENT_STATE.md"
    if ags.exists():
        agent_state_lines = len(ags.read_text(encoding="utf-8", errors="replace").splitlines())

    return {
        "head": _head(),
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "user_version": user_version,
        "board": board,
        "by_dept": by_dept,
        "oldest_ready_age_min": age_min,
        "integrated_24h": integrated_24h,
        "trust_level": trust,
        "agents": agents,
        "active_leases": active_leases,
        "unacked_required": unacked,
        "audit_chain_ok": chain_ok,
        "n_tasks": n_tasks,
        "n_validations": n_validations,
        "agent_state_lines": agent_state_lines,
        "formula_links": {"linked": fl_linked, "total": fl_total},
    }


def render(m: dict) -> str:
    L = []
    L.append("# МЕТРИКИ ЛАБЫ — сгенерировано, не редактировать руками")
    L.append("")
    L.append(f"`HEAD`: `{m['head']}` · сгенерировано: `{m['generated']}` · схема: `v{m['user_version']}`")
    L.append("")
    L.append("> Генерируется `python3 tools/lab_metrics.py --write` из `lab/state/control.db`.")
    L.append("> Проверка свежести: `python3 tools/lab_metrics.py --check` (rc=1 если устарело).")
    L.append("> Т-П0-6: числа считаются из базы, а не руками.")
    L.append("")
    L.append("## Доска")
    L.append("")
    L.append("| статус | задач |")
    L.append("|---|---|")
    for k in sorted(m["board"], key=lambda x: -m["board"][x]):
        L.append(f"| `{k}` | {m['board'][k]} |")
    L.append(f"| **всего** | **{m['n_tasks']}** |")
    L.append("")
    L.append("## Ready / claimed по департаментам")
    L.append("")
    L.append("| департамент | статус | задач |")
    L.append("|---|---|---|")
    if m["by_dept"]:
        for d, s, n in m["by_dept"]:
            L.append(f"| `{d}` | `{s}` | {n} |")
    else:
        L.append("| — | — | 0 |")
    L.append("")
    L.append("## Простой и занятость")
    L.append("")
    age = m["oldest_ready_age_min"]
    L.append(f"- возраст старейшей задачи `ready`: **{age if age is not None else '—'} мин**")
    L.append(f"- активных lease: **{m['active_leases']}**")
    L.append(f"- обязательных сообщений без ack: **{m['unacked_required']}**")
    L.append("")
    L.append("## Валидации по уровню доверия (T-P0-4)")
    L.append("")
    L.append("| trust_level | записей |")
    L.append("|---|---|")
    if m["trust_level"]:
        for k in sorted(m["trust_level"]):
            L.append(f"| `{k}` | {m['trust_level'][k]} |")
    else:
        L.append("| — | 0 |")
    L.append(f"| **всего** | **{m['n_validations']}** |")
    L.append("")
    L.append("## Агенты")
    L.append("")
    L.append("| agent_id | статус |")
    L.append("|---|---|")
    for a, s in m["agents"]:
        L.append(f"| `{a}` | {s} |")
    L.append("")
    L.append("## Здоровье")
    L.append("")
    L.append(f"- `audit_chain_ok`: **{m['audit_chain_ok']}**")
    L.append(f"- `integrated` за 24 ч: **{m['integrated_24h']}**")
    fl = m.get("formula_links", {})
    if fl.get("total"):
        L.append(f"- формулы с Lean-декларацией: **{fl['linked']} из {fl['total']}** "
                 f"(`lab/lean-formula-links.json`)")
    L.append(f"- `AGENT_STATE.md`: **{m['agent_state_lines']} строк** "
             f"(правило ≤250 — {'НАРУШЕНО' if m['agent_state_lines'] > 250 else 'ok'})")
    L.append("")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    m = collect()
    text = render(m)

    if a.check:
        if not OUT.exists():
            print("METRICS: файла нет — запусти --write")
            return 1
        cur = OUT.read_text(encoding="utf-8")
        # устарело, если различается набор чисел (время генерации не считаем)
        strip = lambda s: "\n".join(l for l in s.splitlines() if "сгенерировано" not in l)
        if strip(cur) != strip(text):
            print("METRICS: файл устарел — запусти --write")
            return 1
        print("METRICS: свежий")
        return 0

    if a.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        print(f"записано: {OUT.relative_to(REPO)} ({len(text.splitlines())} строк)")
        return 0

    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
