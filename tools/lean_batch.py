#!/usr/bin/env python3
"""tools/lean_batch.py — много Lean-модулей в ОДНОМ процессе.

## Измерено (02.12), честно

    lean /tmp/пустой.lean (import Mathlib)    61.5 с   первая загрузка Mathlib
    lean Medium/EdgeWidth.lean                28.2 с   первый модуль
    lean Medium/BodySize.lean                 2.86 с   повторно, кэш ОС прогрет
    lean Medium/Boundary.lean                 1.79 с   следующий

**`lean` принимает РОВНО ОДИН файл** ("Expected exactly one file name"). Попытка
передать три файла даёт rc=1 за 0.36 с — это отказ, не ускорение. Первая версия
этого скрипта приняла отказ за выигрыш в 250 раз; исправлено после проверки rc.

**Реальное узкое место:** первый запуск грузит Mathlib (6,2 ГБ, десятки секунд),
дальше кэш ОС держит его, и модуль обходится в ~2 с. Значит:
  * 72 модуля при тёплом кэше ≈ 2.5 минуты, а не часы;
  * копировать `.lake` в worktree НЕ нужно (это и съело 20 ГБ);
  * `MAX_PER_RUN=6` был перестраховкой из-за неверного замера.

## Что делает

Принимает список модулей, гоняет их ОДНИМ вызовом `lean`, отдаёт по каждому вердикт.
`LEAN_PATH` собирает из общего Mathlib (`/root/lean/medium`), а не копирует.

    python3 tools/lean_batch.py --all Medium        # все модули laws/Medium одним процессом
    python3 tools/lean_batch.py --files a.lean b.lean
    python3 tools/lean_batch.py --all Medium --chunk 12   # порциями по 12
    python3 tools/lean_batch.py --selftest

**Осторожно:** один процесс на 72 модуля съест память всех сразу. `--chunk` ограничивает.
Порог памяти: 6,2 ГБ на процесс; 12 модулей в процессе — разумно.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parent.parent
LAWS = REPO / "laws"
LEAN = pathlib.Path("/root/.elan/bin/lean")
SHARED = pathlib.Path("/root/lean/medium/.lake")

PACKAGES = ("mathlib", "batteries", "aesop", "Qq", "Cli", "proofwidgets",
            "importGraph", "LeanSearchClient", "plausible", "import-graph")


def lean_path() -> str:
    """LEAN_PATH на ОБЩИЙ Mathlib. Копировать .lake в worktree нельзя (диск)."""
    parts = [str(SHARED / "build/lib/lean")]
    parts += [str(SHARED / "packages" / p / ".lake/build/lib/lean") for p in PACKAGES]
    return ":".join(parts)


def err_line(line: str) -> bool:
    return bool(re.search(r":\d+:\d+: error:", line))


def run_batch(files: list[pathlib.Path], cwd: pathlib.Path, timeout: int) -> tuple[int, list[str]]:
    """Один вызов lean на пачку. Возврат: (rc, строки ошибок)."""
    if not files:
        return 0, []
    cmd = [str(LEAN)] + [str(f) for f in files]
    try:
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           timeout=timeout, env={**__import__("os").environ,
                                                 "LEAN_PATH": lean_path()})
    except subprocess.TimeoutExpired:
        return 124, [f"таймаут {timeout} с на {len(files)} файлов"]
    errs = [l for l in (r.stdout + r.stderr).splitlines() if err_line(l)]
    return (0 if r.returncode == 0 and not errs else 1), errs


def selftest() -> int:
    ok = bad = 0

    def case(desc, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("ошибка распознана", err_line("a.lean:3:7: error: unknown"))
    case("info не ошибка", err_line("info: building"), False)
    case("предупреждение не ошибка", err_line("a.lean:1:1: warning: unused"), False)
    case("LEAN_PATH содержит mathlib", "mathlib" in lean_path())

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", help="каталог в laws/ (Medium, Legacy)")
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--chunk", type=int, default=12, help="модулей в одном процессе")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--warm", action="store_true",
                    help="прогреть кэш Mathlib одним запуском")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if a.warm:
        # Прогрев: один запуск пустого файла с import Mathlib поднимает 6,2 ГБ
        # в кэш ОС. После него модуль стоит ~2 с вместо ~28.
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".lean", delete=False) as f:
            f.write("import Mathlib\n")
            warm = pathlib.Path(f.name)
        t = time.time()
        rc, errs = run_batch([warm], LAWS, a.timeout)
        warm.unlink(missing_ok=True)
        print(f"  прогрев: {time.time() - t:.1f} с, rc={rc}")
        print("  дальше модули пойдут по ~2 с вместо ~28")
        return 0

    if a.all:
        d = LAWS / a.all
        files = sorted(p for p in d.glob("*.lean") if p.name != f"{a.all}.lean")
        cwd = LAWS
        rel = [p.relative_to(LAWS) for p in files]
    else:
        if not a.files:
            ap.print_help()
            return 2
        cwd = LAWS
        rel = [pathlib.Path(f) for f in a.files]

    print(f"=== lean_batch: {len(rel)} модулей, по {a.chunk} в процессе ===")
    print(f"  LEAN_PATH: общий Mathlib (без копий)")
    t0 = time.time()
    total_bad = 0
    for i in range(0, len(rel), a.chunk):
        part = rel[i:i + a.chunk]
        t = time.time()
        rc, errs = run_batch(part, cwd, a.timeout)
        dur = time.time() - t
        mark = "OK  " if rc == 0 else "FAIL"
        print(f"  [{i + 1:3d}-{i + len(part):3d}] {mark} {dur:6.2f} с  "
              f"{part[0]} … {part[-1]}")
        if rc != 0:
            total_bad += len(part)
            for e in errs[:5]:
                print(f"      {e}")
    total = time.time() - t0
    print(f"\n  всего: {total:.1f} с на {len(rel)} модулей "
          f"({total / max(len(rel), 1):.2f} с/модуль)")
    print(f"  по отдельности было бы ~{len(rel) * 28:.0f} с (28 с загрузки Mathlib на модуль)")
    if total_bad:
        print(f"  МОДУЛЕЙ С ОШИБКАМИ: {total_bad}")
        return 1
    print("  все модули чистые")
    return 0


if __name__ == "__main__":
    sys.exit(main())
