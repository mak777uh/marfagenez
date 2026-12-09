#!/usr/bin/env python3
"""checks/crash_dumps.py — падение, оставившее дамп, не должно остаться незамеченным.

## Зачем

`/var/crash` в WSL уже содержит два дампа: `_usr_bin_python3.14.0.crash` (08.12) и дамп гейта
`_var_tmp_marfagenez-gatepin-…_checks_exp_division_threshold.py.0.crash` (05.12). Ни один не был
прочитан: падение процесса видно только тому, кто случайно заглянул в каталог. Ядро пишет дампы по
`core_pattern = |/bin/false`, то есть core-файлов в дереве не будет — единственный след остаётся здесь.

## Что проверяется

* **новый дамп** (не из `lab/crash-dumps-known.json`) — красное с именем файла и временем: это след
  падения, о котором никто не отчитался;
* **известный дамп пропал** — предупреждение: либо его разобрали и забыли убрать из списка, либо
  каталог чистили. Вердикта о падении это не меняет.
* каталога нет (чистый клон, CI) — **SKIP**, а не «всё хорошо»: на CI падений и не должно быть видно.

Разбирать или нет — решает человек; чек требует только, чтобы новый дамп был **назван**.

## Использование

    python3 checks/crash_dumps.py
    python3 checks/crash_dumps.py --selftest
    python3 checks/crash_dumps.py --write     # принять текущие дампы как известные
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
KNOWN = ROOT / "lab/crash-dumps-known.json"
DEFAULT_DIR = pathlib.Path("/var/crash")


def scan(directory: pathlib.Path) -> list[str]:
    if not directory.is_dir():
        return []
    return sorted(p.name for p in directory.iterdir() if p.is_file() and p.suffix == ".crash")


def verdict(found: list[str], known: list[str]) -> tuple[list[str], list[str]]:
    red = [f"новый дамп падения: {name} — никто не отчитался" for name in found if name not in known]
    warn = [f"известный дамп пропал: {name} — разобрали? убери из {KNOWN.name}" for name in known
            if name not in found]
    return red, warn


def selftest() -> list[str]:
    problems: list[str] = []
    # S1: новый дамп — красное по имени файла.
    red, warn = verdict(["a.crash"], [])
    if not any("a.crash" in m for m in red):
        problems.append("S1: новый дамп не назван в красном")
    # S2: известный дамп — тишина.
    red, warn = verdict(["a.crash"], ["a.crash"])
    if red or warn:
        problems.append(f"S2: известный дамп не должен краснить, получено red={red} warn={warn}")
    # S3: пропавший известный — предупреждение, не красное.
    red, warn = verdict([], ["a.crash"])
    if red:
        problems.append(f"S3: пропажа дампа не должна краснить, получено {red}")
    if not any("a.crash" in w for w in warn):
        problems.append("S3 NEGATIVE: пропажа дампа не названа предупреждением")
    # S4: пусто и ничего не известно — тишина.
    red, warn = verdict([], [])
    if red or warn:
        problems.append("S4: пустой каталог с пустым списком не должен ничего сообщать")
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Дампы падений: новый дамп обязан быть назван")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--write", action="store_true", help="принять текущие дампы как известные")
    ap.add_argument("--dir", default=str(DEFAULT_DIR))
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("crash_dumps selftest %s" % ("passed" if not problems else "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    directory = pathlib.Path(args.dir)
    if not directory.is_dir():
        print(f"CRASH_DUMPS_SKIP: каталога нет ({directory}) — на CI падений и не видно")
        return 3
    found = scan(directory)
    try:
        known = list(json.loads(KNOWN.read_text(encoding="utf-8")).get("known") or [])
    except (OSError, json.JSONDecodeError):
        known = []
    if args.write:
        KNOWN.write_text(json.dumps({"known": found,
                                     "note": "дампы, о которых известно; новый дамп обязан быть назван"},
                                    ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"CRASH_DUMPS_WRITTEN: {len(found)} известных")
        return 0
    red, warn = verdict(found, known)
    for w in warn:
        print(f"  предупреждение: {w}")
    if red:
        print(f"CRASH_DUMPS_RED: {len(red)}")
        for m in red:
            print(f"  {m}")
        return 1
    print(f"CRASH_DUMPS: дампов {len(found)}, все известны")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
