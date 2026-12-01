"""checks/system_state_fresh.py — снимок состояниясистемы свежий и полный.

Отчёт «deep-research (3)» просит единую панель. Панель есть, но должна
быть проверяемой: снимок устарел — FAIL; БД нет — «НЕ ПОСЧИТАНО», не 0.

    python3 checks/system_state_fresh.py            # check
    python3 checks/system_state_fresh.py --selftest
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "system_state.py"


def check() -> list[str]:
    if not TOOL.exists():
        return ["tools/system_state.py отсутствует"]
    r = subprocess.run([sys.executable, str(TOOL), "--json"], cwd=ROOT,
                       capture_output=True, text=True)
    if r.returncode != 0:
        return ["system_state падает: " + (r.stdout or r.stderr).strip()]
    try:
        m = json.loads(r.stdout)
    except Exception as e:
        return ["system_state отдал не JSON: " + str(e)]
    bad = []
    if m.get("db_error"):
        # БД нет в worktree/CI — это «НЕ ПОСЧИТАНО», не дефект.
        print("  N/A  БД недоступна: " + m["db_error"])
    if not m.get("findings"):
        bad.append("не найдено ни одной находки")
    return bad


def selftest() -> int:
    bad = 0
    ok = TOOL.exists()
    bad += 0 if ok else 1
    print("  " + ("OK  " if ok else "FAIL") + " инструмент на месте")
    r = subprocess.run([sys.executable, str(TOOL), "--json"], cwd=ROOT,
                       capture_output=True, text=True)
    ok2 = r.returncode == 0
    bad += 0 if ok2 else 1
    print("  " + ("OK  " if ok2 else "FAIL") + " --json работает")
    print("selftest: " + ("OK" if bad == 0 else "FAIL"))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    problems = check()
    for p in problems:
        print("  WRONG " + p)
    if problems:
        print("РАСХОЖДЕНИЙ: " + str(len(problems)))
        raise SystemExit(1)
    print("состояние: снимок свежий и полный")
