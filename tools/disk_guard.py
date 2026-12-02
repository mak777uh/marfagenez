#!/usr/bin/env python3
"""tools/disk_guard.py — не давать диску кончиться.

## Проблема (01.12)

`C:` свободно упало с ~30 ГБ до 7.6 ГБ. Причина: 

  1. `/var/tmp/marfagenez-gatepin-*` — 8.2 ГБ. Копия дерева от `run.sh all`,
     который прервали по таймауту. Копия осталась.
  2. `/root/wt/*/laws/.lake` — каждая копия Mathlib по 200 МБ…6.4 ГБ.
     `git worktree add` НЕ переносит `.lake`, и каждый агент копировал
     Mathlib в свой worktree, чтобы скомпилировать один файл.
  3. `/tmp/wt*`, `/tmp/hooktest*` — тестовые worktree по 220 МБ, десятки.
  4. `/root/lean/medium` — 13 ГБ отдельная сборка Mathlib.

**Главное:** `df` внутри WSL показывает размер VHD (898 «свободно»), а не место
на хосте. Индикатор — `Get-PSDrive C` на Windows (P-023).

## Что делает

    --check      показать, сколько занято и сколько освободится (rc=1 если <5 ГБ)
    --clean      удалить безопасное: gate-pin, тестовые worktree, брошенные .lake
    --selftest

## Что считается безопасным к удалению

| путь | почему безопасно |
|---|---|
| `/var/tmp/marfagenez-gatepin-*` | копия дерева для гейта; восстанавливается прогоном |
| `/tmp/wt*`, `/tmp/hooktest*`, `/tmp/audit-wt` | тестовые worktree гейта |
| `/root/wt/*/laws/.lake` где worktree неактивен | копия Mathlib; нужен `.lake` только активной сборке |
| `/tmp/*.orig.lean`, `/tmp/*.bak` | резервные копии правок |

**НЕ трогает:** `/root/wt/lit260/laws/.lake` (рабочая сборка), `lab/state/`, `kg/`, `laws/`.
"""
from __future__ import annotations

import argparse
import pathlib
import shutil
import time
import subprocess
import sys

MIN_FREE_GB = 5.0

#: Безопасные к удалению шаблоны (glob от корня).
SAFE_PATTERNS = (
    "/var/tmp/marfagenez-gatepin-*",
    "/tmp/wt*",
    "/tmp/hooktest*",
    "/tmp/audit-wt",
    "/tmp/cleantest",
    "/tmp/ds-probe",
    "/tmp/prop3",
    "/tmp/shallow",
)

#: Worktree, у которого `.lake` НЕ удаляем: там идёт работа.
KEEP_LAKE_IN = ("lit260", "marfagenez")


def host_free_gb() -> float | None:
    """Свободно на C: (Windows). Именно это правда, не `df`."""
    try:
        r = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "(Get-PSDrive C).Free/1GB"],
            capture_output=True, text=True, timeout=20)
        return float(r.stdout.strip().replace(",", "."))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def du_gb(p: pathlib.Path) -> float:
    try:
        r = subprocess.run(["du", "-sm", str(p)], capture_output=True, text=True, timeout=120)
        return float(r.stdout.split()[0]) / 1024.0
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return 0.0


def candidates() -> list[tuple[pathlib.Path, float]]:
    out = []
    for pat in SAFE_PATTERNS:
        for p in pathlib.Path("/").glob(pat.lstrip("/")):
            if p.is_dir():
                out.append((p, du_gb(p)))
    # брошенные .lake в неактивных worktree
    wt = pathlib.Path("/root/wt")
    if wt.exists():
        for d in wt.iterdir():
            if not d.is_dir() or d.name in KEEP_LAKE_IN:
                continue
            lake = d / "laws/.lake"
            if lake.exists():
                out.append((lake, du_gb(lake)))
    return sorted(out, key=lambda x: -x[1])


#: Метка живости, которую ставит `run.sh` при создании пина.
PIN_LIVE_MARKER = pathlib.Path("/var/tmp/marfagenez-gatepin-LIVE")

#: Минимальный возраст изменения пина (с). Даже без метки: пин, который
#: менялся только что, почти наверняка ЖИВОЙ. Метка может остаться от упавшего
#: прогона, mtime не врёт.
PIN_MIN_AGE_S = 600

#: Префикс пина: только эти каталоги защищены, остальное чистится как раньше.
PIN_PREFIX = "marfagenez-gatepin-"


def pin_is_live(path: str) -> tuple[bool, str]:
    """Живой ли пин. -> (жив, причина).

    ПРИЧИНА (P0-3): `watcher.sh` каждые 5 минут запускает `--clean`, если мало
    места на C:. Он сносил `/var/tmp/marfagenez-gatepin-*` через rmtree, и если
    прогон `run.sh all` шёл в этот момент, пин исчезал посреди работы —
    `test`/`build`/`reach` падали на отсутствующих файлах и это выглядело как
    провал КОДА (инцидент gate-prof).
    """
    name = pathlib.Path(path).name
    if not name.startswith(PIN_PREFIX):
        return False, ""
    # 1. Явная метка живости
    try:
        if PIN_LIVE_MARKER.exists():
            content = PIN_LIVE_MARKER.read_text(encoding="utf-8").strip()
            if path in content:
                return True, f"метка живости {PIN_LIVE_MARKER} указывает на этот пин"
    except OSError:
        pass
    # 2. Возраст изменения
    try:
        age = time.time() - pathlib.Path(path).stat().st_mtime
        if age < PIN_MIN_AGE_S:
            return True, f"пин менялся {int(age)} с назад (< {PIN_MIN_AGE_S} с)"
    except OSError:
        pass
    return False, ""


def selftest() -> int:
    ok = bad = 0

    def case(desc, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("lit260 в KEEP", "lit260" in KEEP_LAKE_IN)
    case("marfagenez в KEEP", "marfagenez" in KEEP_LAKE_IN)
    case("gatepin в шаблонах", any("gatepin" in p for p in SAFE_PATTERNS))
    # P0-3: живой пин не трогаем
    case("чужой каталог не пин", pin_is_live("/var/tmp/other-123") == (False, ""))
    case("старый пин без метки не защищён",
         pin_is_live("/var/tmp/marfagenez-gatepin-OLD999")[0] is False)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--clean", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--force-pins", action="store_true",
                    help="сносить даже ЖИВОЙ пин (осознанно; по умолчанию защищён)")
    a = ap.parse_args()

    force_pins = a.force_pins

    if a.selftest:
        return selftest()

    free = host_free_gb()
    cands = candidates()
    total = sum(sz for _, sz in cands)

    if not cands:
        print("  нечего чистить")
        if free is not None:
            print(f"  C: свободно {free:.1f} ГБ")
        return 0

    print("=== disk_guard ===")
    if free is not None:
        print(f"  C: свободно {free:.1f} ГБ (реальный индикатор; df в WSL врёт — P-023)")
    print(f"  безопасно удалить: {len(cands)} объектов, {total:.1f} ГБ")
    for p, sz in cands[:12]:
        print(f"    {sz:6.2f} ГБ  {p}")
    if len(cands) > 12:
        print(f"    … и ещё {len(cands) - 12}")

    if a.clean:
        removed = 0.0
        for p, sz in cands:
            live, why = pin_is_live(p)
            if live and not force_pins:
                print(f"    ПРОПУЩЕН {p}: {why} — идёт прогон; --force-pins чтобы снести")
                continue
            try:
                shutil.rmtree(p)
                removed += sz
            except OSError as e:
                print(f"    НЕ УДАЛЕНО {p}: {e}")
        print(f"\n  удалено: {removed:.1f} ГБ")
        f2 = host_free_gb()
        if f2 is not None:
            print(f"  C: свободно {f2:.1f} ГБ")
        return 0

    if free is not None and free < MIN_FREE_GB:
        print(f"\n  МАЛО МЕСТА: {free:.1f} ГБ < {MIN_FREE_GB} ГБ — запусти --clean")
        return 1
    print("\n  ок; запусти --clean если нужно освободить")
    return 0


if __name__ == "__main__":
    sys.exit(main())
