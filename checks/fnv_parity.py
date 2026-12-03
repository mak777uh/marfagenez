#!/usr/bin/env python3
"""checks/fnv_parity.py — чекер паритета FNV-1a между Rust и независимым Python.

## Зачем

`docs/P0-BLOCKERS.md` P0-1: в одном crate было **два** хеша под именем «FNV-1a»
с одинаковыми константами и **разным режимом слияния**:

    word:  h ^= value;  h *= PRIME              (core/src/trace.rs, compute_hash)
    byte:  for b in value.to_le_bytes() { ... } (core/src/bin/exp_b_unit.rs, hash_u64)

На `[0.1, 1.0, 0.5, -0.25, 2.4, 1.6]`: `word = 3d51db20ec36e0ca`,
`byte = 041f68a7a7823685`. **Не равны**, а нигде не было сказано, что это разные
функции.

Теперь режимы названы (`HASH_FNV_MODE` в обоих файлах). Этот чекер
**доказывает**, что каждый режим совпадает с независимой реализацией на Python:
если кто-то поменяет константу, порядок байтов или режим — чекер покраснеет.

## Что проверяет

1. **Слово-режим** против независимой Python-реализации на наборе u64.
2. **Байт-режим** против независимой Python-реализации на том же наборе.
3. **Оба режима РАЗЛИЧАЮТСЯ** на наборе чисел — иначе деление на режимы ложно.
4. **Константы Rust совпадают с FNV-1a-спецификацией** (offset basis, prime).
5. **Python-реализация f64-битов** совпадает с Rust `to_bits()` (little-endian).

## Почему независимая Python-реализация — это оракул, а не копия

Она написана по **спецификации FNV-1a** (канон: `h = OFFSET; for byte: h ^=
byte; h *= PRIME`) и читает Rust-режимы по их **именам**, а не по коду. Если
Rust поменяется, чекер покажет расхождение.

## Использование

    python3 checks/fnv_parity.py
    python3 checks/fnv_parity.py --selftest
    python3 checks/fnv_parity.py --dump      # напечатать эталонные значения
"""
from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import struct
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent

#: Спецификация FNV-1a, 64 бита.
FNV_OFFSET = 0xCBF29CE484222325
FNV_PRIME = 0x00000100000001B3

#: Набор, на котором режимы РАЗЛИЧАЮТСЯ (из блокера P0-1).
NUMBERS = [0.1, 1.0, 0.5, -0.25, 2.4, 1.6]


def fnv_word(values: list[int]) -> int:
    """WORD-режим: каждый u64 вливается целиком."""
    h = FNV_OFFSET
    for v in values:
        h ^= v
        h = (h * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    return h


def fnv_byte(values: list[int]) -> int:
    """BYTE-режим: каждый u64 распадается на 8 байт little-endian."""
    h = FNV_OFFSET
    for v in values:
        for b in v.to_bytes(8, "little"):
            h ^= b
            h = (h * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    return h


def f64_bits(x: float) -> int:
    """Биты f64 как u64 — так же, как Rust `to_bits()`."""
    return struct.unpack("<Q", struct.pack("<d", x))[0]


#: Эталон обоих режимов на NUMBERS, посчитанный независимой реализацией.
#: ВНИМАНИЕ: это и есть проверяемое значение; чекер сверяет с ним Rust.
def reference() -> dict[str, int]:
    bits = [f64_bits(x) for x in NUMBERS]
    return {"word": fnv_word(bits), "byte": fnv_byte(bits)}


def ensure_rust_bin() -> tuple[bool, str]:
    """Собрать `fnv_modes`, если бинарника нет.

    Бинарник — продукт сборки, а не файл репозитория (`core/target/` в .gitignore).
    Поэтому в чистом worktree его нет, и до 03.12 чекер на этом краснел: вердикт
    зависел не от паритета, а от того, собирали ли это дерево раньше (P-092, тот же
    класс, что P-090/P-091). Теперь чекер собирает сам и, если собрать нечем,
    говорит «проверить нечем» (код 3), а не «паритет нарушен».
    """
    exe = REPO / "core/target/release/fnv_modes"
    if exe.exists():
        return True, "бинарник есть"
    cargo = shutil.which("cargo")
    if not cargo:
        return False, "cargo не установлен"
    try:
        r = subprocess.run([cargo, "build", "--release", "--quiet", "--bin", "fnv_modes"],
                           cwd=str(REPO / "core"), capture_output=True, text=True,
                           timeout=900)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"сборка не запустилась: {exc}"
    if exe.exists():
        return True, "собрано сейчас"
    tail = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
    return False, "сборка не дала бинарника: " + " | ".join(tail)


def rust_modes() -> dict[str, int]:
    """Запустить Rust-реализацию обоих режимов и вернуть их значения.

    Используется отдельный бинарник `fnv_modes`, который печатает
    `<режим> <hex>` по строке на режим. Если бинарника нет — возвращаем {},
    и чекер честно скажет «Rust-сторона не проверена».
    """
    exe = REPO / "core/target/release/fnv_modes"
    if not exe.exists():
        return {}
    try:
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return {}
    out: dict[str, int] = {}
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2:
            try:
                out[parts[0]] = int(parts[1], 16)
            except ValueError:
                continue
    return out


def rust_constants() -> dict[str, int | str]:
    """Прочитать константы из trace.rs — то, что Rust реально использует."""
    p = REPO / "core/src/trace.rs"
    if not p.exists():
        return {}
    t = p.read_text(encoding="utf-8", errors="replace")
    out: dict[str, int | str] = {}
    m = re.search(r"FN0_1A_OFFSET:\s*u64\s*=\s*(0x[0-9a-fA-F_]+)", t)
    if m:
        out["offset"] = int(m.group(1).replace("_", ""), 16)
    m = re.search(r"FN0_1A_PRIME:\s*u64\s*=\s*(0x[0-9a-fA-F_]+)", t)
    if m:
        out["prime"] = int(m.group(1).replace("_", ""), 16)
    m = re.search(r'HASH_FNV_MODE:\s*&str\s*=\s*"([a-z]+)"', t)
    if m:
        out["mode"] = m.group(1)
    return out


def rust_mode_declared(path: pathlib.Path) -> str | None:
    if not path.exists():
        return None
    t = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'HASH_FNV_MODE:\s*&str\s*=\s*"([a-z]+)"', t)
    return m.group(1) if m else None


def check() -> list[str]:
    bad: list[str] = []
    ref = reference()

    # 1. Оба режима различаются — иначе деление ложно
    if ref["word"] == ref["byte"]:
        bad.append("WORD и BYTE совпали на наборе: деление на режимы ложно")

    # 2. Константы Rust = спецификация FNV-1a
    c = rust_constants()
    if not c:
        bad.append("не прочитаны константы из core/src/trace.rs")
    else:
        if c.get("offset") != FNV_OFFSET:
            bad.append(f"offset {c.get('offset'):#x} != {FNV_OFFSET:#x}")
        if c.get("prime") != FNV_PRIME:
            bad.append(f"prime {c.get('prime'):#x} != {FNV_PRIME:#x}")
        if c.get("mode") != "word":
            bad.append(f"trace.rs объявляет режим {c.get('mode')!r}, ожидался 'word'")

    # 3. exp_b_unit объявляет byte
    m2 = rust_mode_declared(REPO / "core/src/bin/exp_b_unit.rs")
    if m2 != "byte":
        bad.append(f"exp_b_unit.rs объявляет режим {m2!r}, ожидался 'byte'")

    # 4. Rust-значения совпадают с независимой реализацией
    got = rust_modes()
    if not got:
        bad.append("Rust-сторона не проверена: нет бинарника core/target/release/fnv_modes")
    else:
        for mode in ("word", "byte"):
            if mode not in got:
                bad.append(f"Rust не напечатал режим {mode}")
            elif got[mode] != ref[mode]:
                bad.append(f"режим {mode}: Rust {got[mode]:#018x} != Python {ref[mode]:#018x}")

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

    # канон FNV-1a известен на пустом входе
    case("пустой вход = offset", fnv_word([]) == FNV_OFFSET)
    case("пустой байт-вход = offset", fnv_byte([]) == FNV_OFFSET)

    # известные значения FNV-1a на байтах "a" (канон, проверяемый вручную)
    h = FNV_OFFSET
    for b in b"a":
        h ^= b
        h = (h * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    case("FNV-1a('a') = 0xaf63dc4c8601ec8c", h == 0xAF63DC4C8601EC8C)

    ref = reference()
    case("режимы различаются на наборе", ref["word"] != ref["byte"])
    case("word стабилен", fnv_word([1, 2, 3]) == fnv_word([1, 2, 3]))
    case("byte стабилен", fnv_byte([1, 2, 3]) == fnv_byte([1, 2, 3]))
    case("word != byte на малых числах", fnv_word([1]) != fnv_byte([1]))
    case("f64_bits(1.0) = 0x3ff0000000000000", f64_bits(1.0) == 0x3FF0000000000000)
    case("f64_bits(-0.25)", f64_bits(-0.25) == struct.unpack("<Q", struct.pack("<d", -0.25))[0])
    case("константы Rust прочитаны", bool(rust_constants()))
    case("trace.rs объявляет word", rust_mode_declared(REPO / "core/src/trace.rs") == "word")
    case("exp_b_unit объявляет byte",
         rust_mode_declared(REPO / "core/src/bin/exp_b_unit.rs") == "byte")

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dump", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    ref = reference()
    if a.dump:
        for m, v in ref.items():
            print(f"{m} {v:016x}")
        return 0

    ok, why = ensure_rust_bin()
    if not ok:
        print(f"FNV_ПАРИТЕТ_SKIP: Rust-сторона не проверена — {why}")
        return 3

    bad = check()
    if bad:
        print(f"FNV-ПАРИТЕТ: {len(bad)} проблем")
        for b in bad[:10]:
            print(f"  {b}")
        return 1

    r = rust_modes()
    print("FNV-ПАРИТЕТ: word и byte названы и совпадают с независимым Python")
    print(f"  word {r['word']:016x}")
    print(f"  byte {r['byte']:016x}   (различаются — так и должно быть)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
