#!/usr/bin/env python3
"""checks/gate_probes.py — реестр проб гейта: две меры и потолок долга.

Читает run.sh (все preflight_check) и docs/GATE-PROBES.json (реестр проб);
печатает две меры рядом:

  * объявлено N из M   — у скольких подключённых проверок гейта есть
                         запись в реестре проб (дефект + команда
                         воспроизведения);
  * исполнено K из M   — сколько проб РЕАЛЬНО исполнены этим прогоном
                         (clean_command rc=0, defect_command rc!=0 и
                         печатает PROBE_PLANTED).

rc=1 при необъявленных проверках сверх DEBT_LIMIT; потолок долга хранится
в реестре с датой измерения и опускается только вниз (храповик §M-03).
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import pathlib
import re
import sys
import subprocess

REPO = pathlib.Path(__file__).resolve().parents[1]
RUNSH = REPO / "run.sh"
REGISTRY = REPO / "docs" / "GATE-PROBES.json"
DEBT_RATCHET = REPO / "docs" / "GATE-PROBES-DEBT.json"

PF = re.compile(r"^\s*preflight_check\s+(\S+)\s+(.*)$")


def connected_checks() -> dict[str, str]:
    """name -> команда из run.sh."""
    out: dict[str, str] = {}
    for line in RUNSH.read_text(encoding="utf-8").splitlines():
        m = PF.match(line)
        if m:
            out[m.group(1)] = m.group(2).strip()
    return out


def main(argv: list[str] | None = None) -> int:
    checks = connected_checks()
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    probes = {p["check"]: p for p in reg.get("probes", [])}

    total = len(checks)
    # нормализация: registry "check" = путь (checks/foo.py) -> короткое имя
    norm = lambda p: pathlib.Path(str(p)).stem
    probes_n = {norm(k): v for k, v in probes.items()}
    declared = sorted(set(checks) & set(probes_n))
    undeclared = sorted(set(checks) - set(probes_n))
    stale = sorted(set(probes) - set(checks))

    print(f"== реестр проб гейта: объявлено {len(declared)} из {total}, "
          f"не объявлено {len(undeclared)} ==")

    # потолок долга: измерен на дату, только вниз
    debt_now = len(undeclared)
    debt_rec = reg.get("debt_limit")
    debt_rec_date = reg.get("debt_limit_date", "?")
    limit = debt_rec if isinstance(debt_rec, int) else debt_now
    ratchet = ""
    if debt_now < limit:
        # храповик: долг опустился — потолок опускается до факта
        reg["debt_limit"] = debt_now
        reg["debt_limit_date"] = debt_rec_date
        REGISTRY.write_text(json.dumps(reg, ensure_ascii=False, indent=1),
                            encoding="utf-8")
        limit = debt_now
        ratchet = f"; храповик опущен до {debt_now}"
    elif debt_now > limit:
        print(f"  WRONG долг {debt_now} выше потолка {limit} от {debt_rec_date} "
              f"(храповик только вниз)")
        for name in undeclared:
            print(f"    не объявлена: {name}")
        return 1

    for name in undeclared:
        print(f"    не объявлена: {name}")
    if stale:
        print(f"  WRONG записи реестра без проверки в run.sh: {stale[:4]}")
        bad = 1
    else:
        bad = 0

    # исполнение: чистое состояние rc=0; дефект rc!=0 и PROBE_PLANTED
    executed = 0
    for name in declared:
        p = probes[name]
        clean = subprocess.run(p["clean_command"], shell=True, cwd=REPO,
                               capture_output=True, text=True, timeout=120)
        defect = subprocess.run(p["defect_command"], shell=True,
                                cwd=REPO, capture_output=True, text=True)
        planted = "PROBE_PLANTED" in (defect.stdout + defect.stderr)
        if clean.returncode == 0 and defect.returncode != 0 and planted:
            executed += 1
        else:
            print(f"  WRONG проба {name}: clean rc={clean.returncode}, "
                  f"defect rc={defect.returncode}, PROBE_PLANTED={planted}")

    print(f"  объявлено {len(declared)} из {total}; исполнено {executed} из {total}"
          f"{ratchet}")
    return bad


if __name__ == "__main__":
    sys.exit(main())
