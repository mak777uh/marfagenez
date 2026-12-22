"""checks/bypass_flags.py — обход гейта обязан быть виден (аудит §5.4).

§MARFAGENEZ_SKIP_PREFLIGHT=1§ и §KG_GATE_SELFTEST=1§ — легитимные fixture-режимы,
но следа не оставляют: агент может позеленить гейт переменной окружения.
Правило: обход допустим, но обязан быть записан в §docs/agent/GATE-BYPASS.md§.

    python3 checks/bypass_flags.py            # check
    python3 checks/bypass_flags.py --selftest
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "run.sh"
LOG = ROOT / "docs" / "agent" / "GATE-BYPASS.md"

FLAG = re.compile(r"\$\{([A-Z][A-Z0-9_]*(?:SKIP|SELFTEST|BYPASS)[A-Z0-9_]*)")
ENTRY = re.compile(r"^\|\s*`?([A-Z][A-Z0-9_]*(?:SKIP|SELFTEST|BYPASS)[A-Z0-9_]*)`?\s*\|", re.MULTILINE)


def flags_in_run(text: str) -> set[str]:
    return set(FLAG.findall(text))


def declared(text: str) -> set[str]:
    return set(ENTRY.findall(text))


def check(run: pathlib.Path | None = None, log: pathlib.Path | None = None) -> list[str]:
    rtext = (run or RUN).read_text(encoding="utf-8")
    ltext = ""
    if (log or LOG).exists():
        ltext = (log or LOG).read_text(encoding="utf-8")
    return ["обход не заявлен в GATE-BYPASS.md: " + f
            for f in sorted(flags_in_run(rtext)) if f not in declared(ltext)]


def selftest() -> int:
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        r = pathlib.Path(d) / "run.sh"
        l = pathlib.Path(d) / "GATE-BYPASS.md"
        r.write_text('if [ "${FOO_SKIP:-0}" = 1 ]; then\n  echo skip\nfi\n', encoding="utf-8")
        l.write_text("| FOO_SKIP | 2026-12-01 | fixture | abc1234 |\n", encoding="utf-8")
        got = check(r, l)
        ok = not got
        bad += 0 if ok else 1
        print("  " + ("OK  " if ok else "FAIL") + " declared flag -> silent")
        l.write_text("| BAR_SKIP | 2026-12-01 | fixture | abc1234 |\n", encoding="utf-8")
        got2 = check(r, l)
        ok2 = any("FOO_SKIP" in g for g in got2)
        bad += 0 if ok2 else 1
        print("  " + ("OK  " if ok2 else "FAIL") + " undeclared flag -> flagged")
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
    print("обходы гейта: все заявлены")
