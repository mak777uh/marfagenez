#!/usr/bin/env python3
"""tools/checks_coverage.py - CODE-2026-0005. which checks/*.py are called in run.sh?

Report (always rc=0, NOT a gate):
  * checks/*.py mentioned in run.sh  -> connected
  * checks/*.py NOT mentioned        -> unconnected (+ has 'if __name__ == "__main__"' -> standalone)
  * numbers + table + recommended candidates (unconnected / nothing-gates-it).
usage: python3 tools/checks_coverage.py [REPO_ROOT]   (reproduce). read-only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

CHECK_REF = re.compile(r"checks/([A-Za-z0-9_.\-]+\.py)")
MAIN_RE = re.compile(r"__name__\s*==\s*['\"]__main__['\"]")


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    run_sh = root / "run.sh"
    checks_dir = root / "checks"

    run_text = run_sh.read_text(encoding="utf-8", errors="replace") if run_sh.is_file() else ""
    mentioned = {m.group(1) for m in CHECK_REF.finditer(run_text)}

    files = sorted(checks_dir.glob("*.py")) if checks_dir.is_dir() else []

    connected: list[str] = []
    unconnected: list[str] = []
    standalone_unconnected: list[str] = []
    rows: list[tuple[str, bool, bool]] = []

    for p in files:
        base = p.name
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            src = ""
        has_main = bool(MAIN_RE.search(src)) or "__main__" in src
        in_run = base in mentioned
        rows.append((base, in_run, has_main))
        if in_run:
            connected.append(base)
        else:
            unconnected.append(base)
            if has_main:
                standalone_unconnected.append(base)

    total = len(files)
    n_conn = len(connected)
    n_unconn = len(unconnected)

    # table
    print("== checks/*.py coverage vs run.sh ==")
    print(f"run.sh: {run_sh}")
    print(f"checks dir: {checks_dir}")
    print()
    print(f"{'check':<40} {'in run.sh':<10} {'__main__':<9}")
    print("-" * 62)
    for base, in_run, has_main in rows:
        print(f"{base:<40} {str(in_run):<10} {str(has_main):<9}")
    print("-" * 62)

    print()
    print("== numbers ==")
    print(f"total checks/*.py:      {total}")
    print(f"connected (in run.sh):  {n_conn}")
    print(f"unconnected:            {n_unconn}")
    print(f"unconnected + __main__ (standalone-capable): {len(standalone_unconnected)}")
    print(f"candidates for delete-or-connect:           {len(standalone_unconnected) or n_unconn}")

    print()
    print("== recommended candidates (unconnected, nothing in run.sh gates them) ==")
    rec = standalone_unconnected or unconnected
    if rec:
        for name in rec:
            print(f"  {name}")
    else:
        print("  (none)")

    # rc=0 ALWAYS (report, not a gate)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
