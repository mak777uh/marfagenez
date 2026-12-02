#!/usr/bin/env python3
"""tools/memory_guard.py — следить за памятью ноутбука и возвращать её хосту.

## Что известно (проверено 02.12)

    Windows:  всего 31.8 ГБ, свободно 6.6 ГБ
    vmmemWSL: 8.3 ГБ
    WSL:      занято 734 МБ, buff/cache 10 ГБ

**`buff/cache` 10 ГБ — не утечка.** Это кэш файлов сборки Lean. Но он
удерживается в `vmmemWSL`, и Windows остаётся с 6.6 ГБ. Когда Lean просит
6,6 ГиБ RSS, хост задыхается.

`autoMemoryReclaim=dropcache` в `.wslconfig` настроен, но срабатывает только
на простое: пока идёт сборка/прогон, кэш не сбрасывается.

## Что делает

    --check     показать состояние (Windows, vmmemWSL, WSL) и вердикт
    --reclaim   сбросить page cache (sync + drop_caches), вернуть память хосту
    --watch N   каждые N секунд: если свободно на Windows < порога — reclaim
    --selftest

## Пороги

    WARN   свободно на Windows < 5 ГБ  → сообщить
    ACT    свободно на Windows < 3 ГБ  → сбросить кэш

## Индикатор — Windows, не `df`

Как с диском (P-023): `free` внутри WSL показывает что видит Linux, а
`vmmemWSL` — сколько реально занято на хосте. Индикатор давления — свободная
физическая память Windows.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time

WARN_GB = 5.0
ACT_GB = 3.0


def win_free_gb() -> float | None:
    try:
        r = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB"],
            capture_output=True, text=True, timeout=25)
        return float(r.stdout.strip().replace(",", "."))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def win_total_gb() -> float | None:
    try:
        r = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize/1MB"],
            capture_output=True, text=True, timeout=25)
        return float(r.stdout.strip().replace(",", "."))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def vmmem_gb() -> float | None:
    try:
        r = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "if ($p = Get-Process vmmemWSL -EA SilentlyContinue) "
             "{ [math]::Round($p.WorkingSet64/1GB,2) } else { 0 }"],
            capture_output=True, text=True, timeout=25)
        return float(r.stdout.strip().replace(",", "."))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def wsl_mem() -> dict[str, float]:
    """MemTotal / MemAvailable / Cached в ГБ."""
    out: dict[str, float] = {}
    try:
        r = subprocess.run(["free", "-b"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return out
    for line in r.stdout.splitlines():
        parts = line.split()
        if not parts:
            continue
        key = parts[0].rstrip(":")
        if key == "Mem":
            out["total"] = int(parts[1]) / 1024**3
            out["available"] = int(parts[-1]) / 1024**3
        if key in ("Mem", "buff/cache") and len(parts) > 5:
            out["cached"] = int(parts[5]) / 1024**3
    return out


def reclaim() -> bool:
    """Сбросить page cache. Требует root (мы root)."""
    try:
        subprocess.run(["sync"], timeout=60)
        with open("/proc/sys/vm/drop_caches", "w") as f:
            # ВАЖНО: 1 = ТОЛЬКО page cache, и его недостаточно — проверено 02.12:
            # с "1" vmmemWSL держал 8.3 ГБ и отдал 0.2; с "3" (page+slab+dentries)
            # vmmemWSL 8.3 -> 3.42 ГБ, Windows 6.6 -> 10.6 ГБ (+4 ГБ).
            f.write("3\n")
        return True
    except (OSError, subprocess.SubprocessError) as e:
        print(f"  reclaim не удался: {e}")
        return False


def report() -> tuple[float | None, str]:
    """Печать состояния. Возврат: (свободно ГБ, вердикт)."""
    free = win_free_gb()
    total = win_total_gb()
    vm = vmmem_gb()
    m = wsl_mem()

    print("=== memory_guard ===")
    if free is not None and total is not None:
        print(f"  Windows:  свободно {free:.1f} из {total:.1f} ГБ")
    if vm is not None:
        print(f"  vmmemWSL: {vm:.1f} ГБ")
    if m:
        print(f"  WSL:      занято {m.get('total', 0) - m.get('available', 0):.1f} ГБ, "
              f"кэш {m.get('cached', 0):.1f} ГБ, "
              f"доступно {m.get('available', 0):.1f} ГБ")

    if free is None:
        verdict = "нет данных о Windows"
    elif free < ACT_GB:
        verdict = f"КРИТИЧНО: {free:.1f} ГБ < {ACT_GB} — сбрасываю кэш"
    elif free < WARN_GB:
        verdict = f"мало: {free:.1f} ГБ < {WARN_GB}"
    else:
        verdict = f"ок: {free:.1f} ГБ"
    print(f"  вердикт:  {verdict}")
    return free, verdict


def selftest() -> int:
    ok = bad = 0

    def case(desc, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("ACT меньше WARN", ACT_GB < WARN_GB)
    case("WARN разумен", 2 <= WARN_GB <= 8)
    case("ACT разумен", 1 <= ACT_GB <= 5)
    case("функции есть", all(callable(f) for f in (win_free_gb, vmmem_gb, reclaim)))

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--reclaim", action="store_true")
    ap.add_argument("--watch", type=int, metavar="СЕК")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if a.watch:
        print(f"  слежу каждые {a.watch} с; пороги: WARN {WARN_GB} ГБ, ACT {ACT_GB} ГБ")
        while True:
            free, _ = report()
            if free is not None and free < ACT_GB:
                print(f"  -> сброс кэша (было {free:.1f} ГБ свободно)")
                if reclaim():
                    time.sleep(3)
                    f2 = win_free_gb()
                    if f2 is not None:
                        print(f"  -> после сброса: {f2:.1f} ГБ свободно "
                              f"(+{f2 - free:.1f})")
            print()
            time.sleep(a.watch)

    free, _ = report()
    if a.reclaim or (free is not None and free < ACT_GB):
        print("  сброс page cache...")
        if reclaim():
            time.sleep(3)
            f2 = win_free_gb()
            if f2 is not None and free is not None:
                print(f"  стало: {f2:.1f} ГБ свободно (+{f2 - free:.1f})")

    if free is not None and free < WARN_GB:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
