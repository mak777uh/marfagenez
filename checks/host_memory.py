#!/usr/bin/env python3
"""checks/host_memory.py — память ноутбука как проверяемое ограничение, а не как напоминание.

## Зачем

08.12 владелец жаловался, что WSL уносит больше 10 ГБ памяти. Ответ был в `.wslconfig`:
`memory=8GB`, `swap=0`, `autoMemoryReclaim=gradual`, `sparseVhd=true`. Через два дня об этом
напоминал человек — то есть ограничение жило в переписке, а не в дереве. Этот чек делает его
машинным: числа памяти видит каждый прогон гейта, и «забыть» их нельзя.

## Что проверяется

* **`MemAvailable` ниже пола** (`AVAILABLE_FLOOR_MIB`) — красное: следующий тяжёлый шаг (`lake build`,
  `cargo test`, прогон мира) уйдёт в OOM. Сначала закончить текущую работу, потом запускать новое.
  Вернуть память хосту может только владелец (`wsl --shutdown`) — это его команда, не агента.
* **`MemTotal` выше потолка** (`TOTAL_CEILING_MIB`) — красное: лимит `.wslconfig` не действует, и
  утечка, на которую владелец жаловался, вернётся. Проверить `C:\\Users\\<user>\\.wslconfig` и
  `wsl --shutdown`.
* **`SwapTotal` не ноль** — предупреждение, не красное: на ноутбуке своп означает трение диска, но
  вердикта о памяти не меняет.

Чего чек НЕ делает: не убивает процессы и не планирует прогоны. Он называет предел числом; решение
«запускать ли этот прогон» остаётся за тем, кто его запускает.

## Пределы

`AVAILABLE_FLOOR_MIB = 1024` — половина от 8 ГБ лимита: `lake build Medium` плюс `cargo test` вместе
берут около 3–4 ГБ, и при меньшем остатке прогон гейта рискован. `TOTAL_CEILING_MIB = 8704` — 8 ГБ
лимита плюс запас 0.5 ГБ на округление `MemTotal`.

## Использование

    python3 checks/host_memory.py
    python3 checks/host_memory.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import sys

MEMINFO = pathlib.Path("/proc/meminfo")
VERSION = pathlib.Path("/proc/version")
AVAILABLE_FLOOR_MIB = 1024
TOTAL_CEILING_MIB = 8704


def is_wsl(version_text: str) -> bool:
    """Предел из `.wslconfig` относится к WSL на ноутбуке, а не к любому Linux.

    На раннере CI памяти больше, и потолок `MemTotal` там срабатывал бы красным всегда (так и вышло
    в цикле 1158). Признак WSL — строка `microsoft` в `/proc/version`.
    """
    return "microsoft" in version_text.lower()


def parse_meminfo(text: str) -> dict[str, int]:
    """`MemTotal`, `MemAvailable`, `SwapTotal` в МиБ. Отсутствующий ключ — 0."""
    out = {"MemTotal": 0, "MemAvailable": 0, "SwapTotal": 0}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        key = parts[0].rstrip(":")
        if key not in out:
            continue
        try:
            out[key] = int(parts[1]) // 1024
        except ValueError:
            out[key] = 0
    return out


def verdict(mem: dict[str, int]) -> tuple[list[str], list[str]]:
    """(красное, предупреждения)."""
    red: list[str] = []
    warn: list[str] = []
    if mem["MemTotal"] <= 0:
        return ["память не читается (`MemTotal` = 0) — проверять нечего"], warn
    if mem["MemAvailable"] < AVAILABLE_FLOOR_MIB:
        red.append(f"свободно {mem['MemAvailable']} МиБ, а пол {AVAILABLE_FLOOR_MIB} МиБ — "
                   f"следующий тяжёлый шаг (lake build, cargo test, прогон) уйдёт в OOM; "
                   f"вернуть память хосту может только владелец (`wsl --shutdown`)")
    if mem["MemTotal"] > TOTAL_CEILING_MIB:
        red.append(f"MemTotal {mem['MemTotal']} МиБ выше потолка {TOTAL_CEILING_MIB} МиБ — "
                   f"лимит `.wslconfig` (memory=8GB) не действует, утечка вернётся")
    if mem["SwapTotal"] > 0:
        warn.append(f"swap {mem['SwapTotal']} МиБ вместо нуля — на ноутбуке это трение диска")
    return red, warn


def selftest() -> list[str]:
    problems: list[str] = []

    def mem(total: int, avail: int, swap: int = 0) -> dict[str, int]:
        text = (f"MemTotal:        {total * 1024} kB\n"
                f"MemFree:         1000 kB\n"
                f"MemAvailable:    {avail * 1024} kB\n"
                f"SwapTotal:       {swap * 1024} kB\n")
        return parse_meminfo(text)

    # S1: здоровая машина — зелено.
    red, warn = verdict(mem(7168, 5120))
    if red or warn:
        problems.append(f"S1: здоровая память обязана быть зелёной, получено red={red} warn={warn}")
    # S2: мало свободного — красное с полом в тексте (негативный контроль по имени).
    red, _ = verdict(mem(7168, 200))
    if not any(str(AVAILABLE_FLOOR_MIB) in m for m in red):
        problems.append("S2 NEGATIVE: мало свободной памяти не названо полом — красное не по делу")
    # S3: необычно много всего — лимит не действует.
    red, _ = verdict(mem(16384, 12000))
    if not any(str(TOTAL_CEILING_MIB) in m for m in red):
        problems.append("S3 NEGATIVE: превышение потолка VM не названо — лимит можно снять молча")
    # S4: своп — предупреждение, а не красное.
    red, warn = verdict(mem(7168, 5120, swap=2048))
    if red:
        problems.append(f"S4: своп не должен краснить, получено red={red}")
    if not any("swap" in w for w in warn):
        problems.append("S4 NEGATIVE: своп не назван предупреждением")
    # S4b: различение WSL — иначе на CI потолок краснел бы всегда.
    if not is_wsl("Linux version 5.15.90.1-microsoft-standard-WSL2 (root@x)"):
        problems.append("S4b: строка WSL не распознана")
    if is_wsl("Linux version 6.8.0-45-generic (buildd@x)"):
        problems.append("S4b NEGATIVE: обычный Linux принят за WSL — потолок сработает на CI")
    # S5: нечитаемая память — красное, а не тихий ноль.
    red, _ = verdict({"MemTotal": 0, "MemAvailable": 0, "SwapTotal": 0})
    if not any("не читается" in m for m in red):
        problems.append("S5: нечитаемый meminfo не краснеет")
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Память ноутбука: предел и свободный запас")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("host_memory selftest %s" % ("passed" if not problems else "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    # /proc/version читается ДО вердикта, поэтому его отсутствие обязано давать тот же SKIP,
    # а не трейсбек: иначе на хосте без /proc (macOS, Windows, песочница) машина разработчика
    # подменяет вердикт падением прибора (нашёл sceptic, цикл 1160).
    try:
        version = VERSION.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"HOST_MEMORY_SKIP: /proc/version не читается ({exc}) — признак WSL не проверить")
        return 3
    if not is_wsl(version):
        print("HOST_MEMORY_SKIP: это не WSL — предел `.wslconfig` к этой машине не относится")
        return 3
    try:
        text = MEMINFO.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"HOST_MEMORY: meminfo не читается: {exc}")
        return 2
    mem = parse_meminfo(text)
    red, warn = verdict(mem)
    if red:
        print(f"HOST_MEMORY_RED: {len(red)}")
        for m in red:
            print(f"  {m}")
        return 1
    for w in warn:
        print(f"  предупреждение: {w}")
    print("HOST_MEMORY: total %d МиБ, available %d МиБ, swap %d МиБ; пол %d МиБ, потолок VM %d МиБ "
          "— соблюдается" % (mem["MemTotal"], mem["MemAvailable"], mem["SwapTotal"],
                            AVAILABLE_FLOOR_MIB, TOTAL_CEILING_MIB))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
