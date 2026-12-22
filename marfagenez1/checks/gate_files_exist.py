#!/usr/bin/env python3
"""checks/gate_files_exist.py — каждый файл, на который ссылается run.sh, существует.

## Зачем

02.12, инцидент: `checks/policy_check.py` был перенесён из `tools/` и НЕ попал
в коммит (остался `??` untracked). А `run.sh` уже ссылался на него в
`preflight_check`. Итог: у ВСЕХ агентов preflight стал красным, пока `coder`
не заметил (proposal 98).

Причина: перенос файла и обновление ссылки — две операции, и между ними
рабочее дерево выглядит полным (файл есть на диске), а коммит — нет.

## Что проверяет

Для каждого `python3 checks/X.py` или `bash tools/Y.sh` в `run.sh`:
  1. файл существует на диске?
  2. файл в индексе/HEAD (а не untracked)?

Второе — главное: файл на диске есть, но в коммите нет, и после `git checkout`
у другого агента он исчезнет.

## Использование

    python3 checks/gate_files_exist.py
    python3 checks/gate_files_exist.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
RUN = REPO / "run.sh"

#: `python3 checks/foo.py` / `bash tools/bar.sh` в коде (не в комментарии).
CALL_RE = re.compile(r"(?:python3|bash|sh)\s+((?:checks|tools)/[A-Za-z0-9_.-]+\.(?:py|sh))")


def calls(run_text: str) -> set[str]:
    out: set[str] = set()
    for line in run_text.splitlines():
        code = line.split("#", 1)[0]
        out |= set(CALL_RE.findall(code))
    return out


def tracked() -> set[str]:
    try:
        r = subprocess.run(["git", "ls-files"], cwd=str(REPO),
                           capture_output=True, text=True, timeout=60)
        return set(r.stdout.split())
    except (OSError, subprocess.SubprocessError):
        return set()


def check(run_text: str, repo: pathlib.Path, tracked_set: set[str]) -> list[str]:
    bad: list[str] = []
    for rel in sorted(calls(run_text)):
        p = repo / rel
        if not p.exists():
            bad.append(f"на диске нет: {rel} (run.sh на него ссылается)")
        elif rel not in tracked_set:
            bad.append(f"untracked: {rel} есть на диске, но НЕ в git — "
                       f"после checkout его не будет, гейт упадёт")
    return bad


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    t = "python3 checks/a.py\nbash tools/b.sh\n"
    case("вызовы найдены", calls(t) == {"checks/a.py", "tools/b.sh"})
    case("комментарий не считается",
         calls("# python3 checks/c.py\n") == set())
    case("untracked ловится",
         check("python3 checks/a.py", REPO, set()) != [])
    tracked_ok = {"checks/gate_wiring.py"}
    case("отслеживаемый не ловится по untracked",
         all("untracked" not in m for m in check("python3 checks/gate_wiring.py", REPO, tracked_ok)))
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if not RUN.exists():
        print("run.sh нет")
        return 2

    bad = check(RUN.read_text(encoding="utf-8"), REPO, tracked())
    if not bad:
        print("все файлы гейта на месте и в git")
        return 0
    print(f"ФАЙЛЫ ГЕЙТА: {len(bad)} проблем")
    for b in bad[:15]:
        print(f"  {b}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
