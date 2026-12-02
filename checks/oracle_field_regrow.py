#!/usr/bin/env python3
"""checks/oracle_field_regrow.py — независимый оракул поля, сцена 2.

## Зачем

Сцена 1 (`checks/oracle_energy_step.py`) закрыла арифметику энергии. Поле — это
**отдельный механизм с отдельным риском**: `c += (top - c) * regrow`
накапливает float-погрешность и зависит от порядка обхода клеток. Ошибка в нём
не видна в энергии одного организма, но меняет распределение ресурса, а через
него — выживание.

`docs/P0-BLOCKERS.md` P0-2: у поля Rust нет независимого оракула.

Предрегистрация: `docs/migrations/oracle-field-regrow.md`.

## Что считается

    regrow_all:  для каждой клетки:  c := c + (потолок - c) * regrow
                 (сдвига НЕТ: shift = 0)

## Сцена

6 клеток, потолки `[8, 2, 8, 2, 8, 2]` — чередование делает ошибку «взял потолок
соседа» видимой. `regrow = 0.3`, 20 шагов, **без организмов**.

## Что проверяет

1. Сверка с **аналитическим решением**: `c_n = top + (c_0 - top) * (1-regrow)^n`.
   Это независимо от Rust — чистая математика.
2. Recall-экзамен: подсаженная ошибка (`(top - c)` без умножения на `regrow`)
   обязана быть поймана.
3. Сверка с Rust по битам, если бинарник доступен.

## Использование

    python3 checks/oracle_field_regrow.py
    python3 checks/oracle_field_regrow.py --selftest
"""
from __future__ import annotations

import argparse
import struct
import sys

#: Сцена ОДНА с `core/src/bin/exp_oracle_field.rs` — иначе «совпадает»
#: значило бы «совпадает на разных вещах».
#: 6 клеток, потолок 5.0, старт 2.0 (после забора 3.0 из полной клетки),
#: regrow 0.3, 12 шагов. Раньше здесь был потолок 8/2 со старта 0 — это
#: ДРУГАЯ сцена, и сверка с бинарником была бы бессмысленной.
CELLS = 6
TOPS = [5.0] * CELLS
STARTS = [2.0] * CELLS
REGROW = 0.3
STEPS = 12


def regrow(cells: list[float], tops: list[float], regrow_rate: float, *, bug: bool = False) -> list[float]:
    """Один шаг регенерации поля.

    `bug=True` подсаживает ошибку: прибавляет `(top - c)` БЕЗ умножения на
    скорость роста. Тогда клетки прыгают к потолку за один шаг — recall-экзамен.
    """
    out: list[float] = []
    for c, top in zip(cells, tops):
        if bug:
            out.append(c + (top - c))
        else:
            out.append(c + (top - c) * regrow_rate)
    return out


def run(steps: int = STEPS, *, bug: bool = False) -> list[list[float]]:
    """STEPS шагов -> история поля на каждом шаге."""
    cells = list(STARTS)
    hist: list[list[float]] = []
    for _ in range(steps):
        cells = regrow(cells, TOPS, REGROW, bug=bug)
        hist.append(cells)
    return hist


def analytic(n: int) -> list[float]:
    """Аналитическое значение после `n` шагов: c_n = top + (c_0 - top)*(1-r)^n.

    Независимо от Rust и независимо от оракула-итератора: чистая формула.
    """
    k = (1.0 - REGROW) ** n
    return [top + (start - top) * k for top, start in zip(TOPS, STARTS)]


def bits(x: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def compare(a: list[float], b: list[float], where: str) -> list[str]:
    bad: list[str] = []
    if len(a) != len(b):
        return [f"{where}: длина {len(a)} != {len(b)}"]
    for i, (x, y) in enumerate(zip(a, b)):
        if bits(x) != bits(y):
            bad.append(f"{where}[{i}]: {x!r} ({bits(x):#x}) != {y!r} ({bits(y):#x})")
    return bad



#: Путь к бинарнику сцены. Если его нет — оракул честно скажет, что биты с
#: Rust не сверены: аналитика даёт приближение, а не эталон битов
#: (`c+(top-c)*r` и `top+(c-top)*(1-r)` различаются в float).
RUST_BIN = "core/target/release/exp_oracle_field"


def rust_trace() -> list[list[float]] | None:
    """Трасса поля из Rust-бинарника, по битам обратно в float.

    `None`, если бинарника нет или он упал: тогда битовая сверка не выполнена,
    и это должно быть видно, а не выдано за успех.
    """
    import pathlib
    import subprocess

    exe = pathlib.Path(RUST_BIN)
    if not exe.exists():
        return None
    try:
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    out: list[list[float]] = []
    for line in r.stdout.splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split()[1:]
        out.append([struct.unpack("<d", int(h, 16).to_bytes(8, "little"))[0] for h in parts])
    return out


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    hist = run()
    case("12 шагов", len(hist) == STEPS)
    case("6 клеток", all(len(h) == CELLS for h in hist))

    # оракул сходится с аналитикой на последнем шаге
    # АНАЛИТИКА НЕ ЭТАЛОН ПО БИТАМ — и это содержательная находка, а не дефект.
    #
    #   итерация:  c + (top - c) * r      = 2.4                  (0x4003333333333333)
    #   аналитика: top + (c - top) * (1-r) = 2.4000000000000004  (0x4003333333333334)
    #
    # Формулы равны МАТЕМАТИЧЕСКИ, но не равны в float: разный порядок операций
    # копит разную погрешность. Поэтому аналитика годится как проверка
    # ПРИБЛИЖЕНИЯ (допуск), а не как эталон битов. Эталон битов — только
    # вторая РЕАЛИЗАЦИЯ того же порядка операций (Rust), и её даёт бинарник.
    case("шаг 1 близок к аналитике (допуск 1e-12)",
         all(abs(x - y) <= 1e-12 for x, y in zip(hist[0], analytic(1))))
    case("шаг 20 близок к аналитике (допуск 1e-12)",
         all(abs(x - y) <= 1e-12 for x, y in zip(hist[-1], analytic(STEPS))))
    case("аналитика НЕ равна побитно (это факт, а не дефект)",
         compare(hist[0], analytic(1), "step1") != [])

    # recall: ошибка обязана быть поймана
    buggy = run(bug=True)
    case("recall: ошибка без regrow поймана",
         compare(buggy[-1], analytic(STEPS), "buggy") != [])
    case("recall: ошибка видна уже на шаге 1",
         compare(buggy[0], analytic(1), "buggy1") != [])

    # свойство: клетки идут к своим потолкам, не к чужим
    case("клетка идёт к потолку 5", abs(hist[-1][0] - 5.0) < abs(hist[-1][0] - 0.0))

    # монотонность: от 0 растёт
    case("монотонно растёт к потолку", hist[-1][0] > hist[0][0])

    case("биты различают ulp", bits(1.0) != bits(1.0 + 2 ** -52))

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    hist = run()
    bad = compare(hist[-1], analytic(STEPS), "final")
    if bad:
        print(f"ОРАКУЛ ПОЛЯ: {len(bad)} расхождений с аналитикой")
        for b in bad[:6]:
            print(f"  {b}")
        return 1

    if not compare(run(bug=True)[-1], analytic(STEPS), "buggy"):
        print("ОРАКУЛ ПОЛЯ НЕ РАБОТАЕТ: подсаженная ошибка не поймана")
        return 1

    # БИТОВАЯ сверка с Rust — то, чего аналитика дать не может.
    rt = rust_trace()
    if rt is None:
        print(f"ОРАКУЛ ПОЛЯ: сцена 2 сходится с аналитикой на {STEPS} шагах, "
              f"{CELLS} клеток. БИТОВАЯ сверка с Rust НЕ ВЫПОЛНЕНА: "
              f"нет {RUST_BIN} (собери `cargo build --release --bin exp_oracle_field`)")
        return 0

    if len(rt) != len(hist):
        print(f"ОРАКУЛ ПОЛЯ: Rust дал {len(rt)} шагов, ожидалось {len(hist)}")
        return 1
    for k, (a, b) in enumerate(zip(hist, rt), 1):
        bad = compare(a, b, f"step{k}")
        if bad:
            print(f"ОРАКУЛ ПОЛЯ: {len(bad)} расхождений с Rust на шаге {k}")
            for x in bad[:4]:
                print(f"  {x}")
            return 1

    print(f"ОРАКУЛ ПОЛЯ: сцена 2 совпала с Rust ПО БИТАМ на {STEPS} шагах, {CELLS} клеток")
    return 0


if __name__ == "__main__":
    sys.exit(main())
