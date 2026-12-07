#!/usr/bin/env python3
"""Дрейф секций гейта: do_* функции run.sh против списков all/gate_wait_all (AUD-T5).

Источник истины — определения секций `do_<name>()` в run.sh. Правила:
  A. каждое имя в вызовах gate_start кейса `all)` имеет do_-функцию;
  B. gate_wait_all ждёт каждую запущенную в all секцию;
  C. каждая гейт-секция (do_-функция) либо входит в all, либо названа в
     EXCEPTIONS (осознанное исключение; храповик — новые секции мимо списка
     краснят прибор, а не проходят молча).

Usage:
    python3 tools/gate_sections.py            # проверка по run.sh
    python3 tools/gate_sections.py --selftest # подложенный дефект -> RED по имени
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN_SH = ROOT / "run.sh"

# служебные do_-функции, не являющиеся гейт-секциями (запускаются до/вне gate_start)
INTERNAL = {"pin", "preflight", "recall", "help"}

# точки входа run.sh вне all) — вызываются по требованию отдельными кейсами
EXCEPTIONS = {
    "accepted", "auditappend", "commutator", "designqueue", "disk", "empirical",
    "experiments", "findingartifacts", "findinglint", "fnv", "frontier",
    "gatefault", "gatewiring", "honesty", "instructionlint", "leancontext",
    "leanfull", "leangraph", "litstatus", "mapdrift", "mapedges", "mapevidence",
    "memory", "migrations", "models", "oracles", "policy", "priority",
    "proposals", "readme", "sorrycode", "statementlint", "taskschema", "units",
    "verify",
}


def parse_run_sh(text: str):
    do_fns = set(re.findall(r"^do_([a-z_0-9]+)\(\)", text, re.M))
    m_all = re.search(r"^  all\)\n(.*?)(?=^  [a-z-]+\)|\Z)", text, re.M | re.S)
    all_start = []
    if m_all:
        for m in re.finditer(r"^ {4,}gate_start (.+)$", m_all.group(1), re.M):
            all_start += m.group(1).split()
    wait_list = []
    m_wait = re.search(r"^gate_wait_all\(\) \{\n(.*?)^\}", text, re.M | re.S)
    if m_wait:
        m = re.search(r"for n in (.+?); do", m_wait.group(1))
        if m:
            wait_list = m.group(1).split()
    return do_fns, all_start, wait_list


def check(text: str):
    do_fns, all_start, wait_list = parse_run_sh(text)
    problems = []
    for name in all_start:
        if name not in do_fns:
            problems.append(f"all: gate_start называет '{name}' — do_{name}() в run.sh нет")
    for name in wait_list:
        if name not in do_fns:
            problems.append(f"gate_wait_all: '{name}' — do_{name}() в run.sh нет")
    for name in all_start:
        if name not in wait_list:
            problems.append(f"gate_wait_all не ждёт '{name}' (запущена в all)")
    for fn in sorted(do_fns - INTERNAL):
        if fn not in all_start and fn not in EXCEPTIONS:
            problems.append(f"секция do_{fn}() вне all и вне EXCEPTIONS — добавь в список или исключи осознанно")
    return problems, do_fns, all_start, wait_list


def main() -> int:
    text = RUN_SH.read_text(encoding="utf-8")
    if "--selftest" in sys.argv[1:]:
        planted = text.replace(
            "gate_start test lean dispatcher",
            "gate_start test lean ghost_section dispatcher",
        )
        problems, *_ = check(planted)
        named = any("ghost_section" in p for p in problems)
        print(f"selftest planted-defect RED named: {named}")
        return 0 if named else 1
    problems, do_fns, all_start, wait_list = check(text)
    print(f"do_-функций: {len(do_fns)}; в all: {len(all_start)}; в gate_wait_all: {len(wait_list)}")
    if problems:
        for p in problems:
            print(f"GATE_SECTIONS RED: {p}")
        return 1
    print("GATE_SECTIONS GREEN: списки гейта соответствуют определениям секций")
    return 0


if __name__ == "__main__":
    sys.exit(main())
