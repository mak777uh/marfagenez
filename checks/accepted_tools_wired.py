"""checks/accepted_tools_wired.py — принятый инструмент обязан быть подключён.

Аудит B `5.3 и отчёт «deep-research (3)»: инструмент считается принятым, только
если он вызывается из `TAB```````````````````````````````````````````````````````````````````````````````````.

    python3 checks/accepted_tools_wired.py            # check
    python3 checks/accepted_tools_wired.py --selftest
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "run.sh"
EXEMPT = ROOT / "docs" / "WIRING-EXEMPTIONS.json"

#: Инструменты, принятые в последних коммитах, но не подключённые.
#: Список читается из git, чтобы не устаревать руками.
def recent_tools(n: int = 40) -> list[str]:
    try:
        out = subprocess.run(
            ["git", "log", "--name-only", "--format=", f"-{n}"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        ).stdout
    except Exception:
        return []
    return sorted({
        line for line in out.splitlines()
        if line.startswith("tools/") and line.endswith(".py")
    })


def wired(text: str) -> set[str]:
    return set(re.findall(r"(tools/[A-Za-z0-9_]+\.py)", text))


def check() -> list[str]:
    if not RUN.exists():
        return ["run.sh отсутствует"]
    text = RUN.read_text(encoding="utf-8")
    used = wired(text)
    exempt: set[str] = set()
    if EXEMPT.exists():
        raw = json.loads(EXEMPT.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            exempt = {k for k in raw if not k.startswith("_")}
    bad = []
    for rel in recent_tools():
        if rel in used or rel in exempt:
            continue
        bad.append("принят, но не подключён: " + rel)
    return bad


def selftest() -> int:
    bad = 0
    ok = RUN.exists()
    bad += 0 if ok else 1
    print("  " + ("OK  " if ok else "FAIL") + " run.sh на месте")
    ok2 = bool(recent_tools())
    bad += 0 if ok2 else 1
    print("  " + ("OK  " if ok2 else "FAIL") + " git читается")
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
    print("принятые инструменты подключены")
