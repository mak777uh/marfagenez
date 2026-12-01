#!/usr/bin/env python3
"""tools/stale_leases.py — lease, который держится, но работа не идёт.

Проблема 01.12: S3-formulas-v3-r1 4 часа висела в статусе `claimed` с живым lease,
но процессов не было, а сессия exper была закрыта. Метрика «возраст ready» этого
не видит (задача не в ready), и задача числится занятой при полном простое.

Признак зависания: lease старше --max-hours, И нет процесса исполнителя.
Процесс проверяется по cmdline (launch-*, lean*, gate*).

Использование:
  python3 tools/stale_leases.py                 # отчёт
  python3 tools/stale_leases.py --release --yes # освободить найденные
rc=0 нет зависших, rc=1 есть.
"""
from __future__ import annotations

import argparse
import datetime
import re
import sqlite3
import subprocess
import sys

DB = "/root/marfagenez/lab/state/control.db"
EXEC_PROC = re.compile(r"(launch-a\d+|lean_elaborate|lake build|candidate_sandbox|gate\.sh)")


def has_process() -> bool:
    try:
        out = subprocess.run(["ps", "-eo", "cmd"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return False
    return any(EXEC_PROC.search(l) and "stale_leases" not in l
               for l in out.stdout.splitlines())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-hours", type=float, default=1.0)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--release", action="store_true")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()

    c = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    rows = c.execute("""select lease_id, lease_epoch, agent_id, task_id, issued_at
                          from leases where state not in ('released','expired')""").fetchall()
    c.close()

    if not rows:
        print("stale_leases: активных lease нет")
        return 0

    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    proc = has_process()
    stale = []
    for lid, ep, agent, tid, issued in rows:
        try:
            age = (now - datetime.datetime.strptime(issued[:19], "%Y-%m-%dT%H:%M:%S")).total_seconds() / 3600
        except Exception:
            age = 0.0
        state = "ЗАВИС" if (age > a.max_hours and not proc) else "ок"
        print(f"  [{state:5s}] {tid:40s} {agent:8s} ep={ep} возраст={age:.1f}ч")
        if state == "ЗАВИС":
            stale.append((lid, ep, agent, tid))

    if not stale:
        print("  зависших нет")
        return 0

    print(f"\n  зависших: {len(stale)} (lease > {a.max_hours}ч без процесса исполнителя)")
    if a.release:
        if not a.yes:
            print("  добавь --yes для освобождения")
            return 1
        for lid, ep, agent, tid in stale:
            r = subprocess.run(["python3", "lab/cli/main.py", "--db", a.db, "release",
                                "--lease", lid, "--epoch", str(ep), "--agent", agent,
                                "--reason", "stale_leases: lease без процесса исполнителя"],
                               capture_output=True, text=True, timeout=30,
                               cwd="/root/marfagenez")
            print(f"  released {lid}: {r.stdout.strip()[:60]}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
