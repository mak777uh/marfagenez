#!/usr/bin/env python3
"""tools/executor_idle.py — механическая проверка простоя исполнителей (правило §18).

Владелец 01.12: «раздача задач и валидация других ролей у главного агента это приоритет».
Правило должно проверяться автоматом, а не памятью main.

Активность исполнителя определяется ТРЕМЯ источниками (первый сработавший):
  1. живой процесс этого исполнителя (launch-*.sh, runner, его work-dir);
  2. свежий attempt/lease в control.db;
  3. свежие файлы, которые он пишет.

Урок 01.12: первая версия смотрела только на attempts и объявила «exper молчит 208 мин»,
хотя был живой launch-a11-gate.sh, ждавший стабильности WSL 600 с. процессы — первичны.

Выход: rc=0 всё в порядке, rc=1 есть простой.
"""
from __future__ import annotations

import pathlib
import re
import sqlite3
import subprocess
import sys
import time

ROOT = pathlib.Path("/root/marfagenez")
DB = ROOT / "lab/state/control.db"
CODER_COPY = pathlib.Path("/home/mak777uh/marfagenez")
IDLE_THRESHOLD_S = 1800

# чем ищем живой процесс исполнителя (regex по cmdline)
PROC_PATTERNS = {
    "coder": r"(bridge_put|coder/)",
    "exper": r"(launch-a\d+|exp_.*\.sh|lean_elaborate|materialize|run_leased)",
    "lit": r"(lit_ingest|map_ingest|glyph|kg\.py build)",
}


def live_process(executor: str) -> str | None:
    pat = PROC_PATTERNS.get(executor)
    if not pat:
        return None
    try:
        out = subprocess.run(["ps", "-eo", "pid=,etime=,cmd="],
                             capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    rx = re.compile(pat)
    for line in out.stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        pid, etime, cmd = parts
        if rx.search(cmd) and "executor_idle" not in cmd and "grep" not in cmd:
            return f"pid {pid} ({etime}) {cmd[:60]}"
    return None


def db_activity(conn: sqlite3.Connection, executor: str) -> tuple[float, str]:
    if executor == "exper":
        live = conn.execute(
            "select count(*) from leases where state not in ('released','expired')"
        ).fetchone()[0]
        if live:
            return time.time(), f"{live} активный lease"
        row = conn.execute("select max(started_at) from attempts").fetchone()
        if row and row[0]:
            try:
                return time.mktime(time.strptime(row[0][:19], "%Y-%m-%dT%H:%M:%S")), f"attempt {row[0]}"
            except ValueError:
                pass
    return 0.0, ""


def files_activity(executor: str) -> tuple[float, str]:
    if executor == "lit":
        p = ROOT / "literature/map/atoms.jsonl"
        try:
            return p.stat().st_mtime, "atoms.jsonl"
        except OSError:
            return 0.0, ""
    if executor == "coder":
        if not CODER_COPY.is_dir():
            return 0.0, ""
        try:
            out = subprocess.run(["git", "-c", f"safe.directory={CODER_COPY}", "-C", str(CODER_COPY), "status", "--short"],
                                 capture_output=True, text=True, timeout=20)
            if out.stdout.strip():
                return time.time(), "есть незакоммиченные изменения"
            out = subprocess.run(["git", "-c", f"safe.directory={CODER_COPY}", "-C", str(CODER_COPY), "log", "-1", "--format=%ct"],
                                 capture_output=True, text=True, timeout=20)
            if out.stdout.strip().isdigit():
                return float(out.stdout.strip()), "последний коммит"
        except (OSError, subprocess.SubprocessError):
            pass
    return 0.0, ""


def main() -> int:
    now = time.time()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    ready = conn.execute(
        "select id, department, priority from tasks where status='ready' "
        "order by priority, created_at").fetchall()
    claimed = conn.execute("select id, claimed_by from tasks where status='claimed'").fetchall()

    print("=== исполнители ===")
    state: dict[str, tuple[float, str, bool]] = {}
    for name in ("coder", "exper", "lit"):
        proc = live_process(name)
        if proc:
            state[name] = (now, f"ЖИВОЙ ПРОЦЕСС: {proc}", True)
        else:
            ts, what = db_activity(conn, name)
            if not ts:
                ts, what = files_activity(name)
            state[name] = (ts, what or "нет данных", False)
        ts, what, alive = state[name]
        age = f"{int((now-ts)//60)} мин" if ts else "нет данных"
        flag = "ACTIVE" if alive else "idle"
        print(f"  {name:6s} [{flag:6s}] активность {age:>8s} назад  ({what})")

    print(f"\n=== ready={len(ready)}, claimed={len(claimed)} ===")
    for tid, dept, prio in ready:
        print(f"  {tid:52s} {dept:11s} prio={prio}")
    for tid, who in claimed:
        print(f"  {tid:52s} claimed_by={who}")

    problems: list[str] = []
    if ready and not claimed:
        if not any(alive for _, _, alive in state.values()):
            stale = [n for n, (ts, _, a) in state.items() if not a and (now - ts) > IDLE_THRESHOLD_S]
            if stale:
                problems.append(
                    f"ПРОСТОЙ: {len(ready)} ready, нет активных исполнителей; молчат: {', '.join(stale)}")

    print()
    if problems:
        for p in problems:
            print(f"ВНИМАНИЕ: {p}")
        print("\n§18: раздача задач и валидация — приоритет главного.")
        return 1
    print("OK: простой не обнаружен")
    return 0


if __name__ == "__main__":
    sys.exit(main())
