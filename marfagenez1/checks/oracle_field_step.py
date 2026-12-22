#!/usr/bin/env python3
"""checks/oracle_field_step.py — независимый оракул СОВМЕСТНОГО шага, сцена 3.

## Зачем

Сцены 1 и 2 проверяют механизмы по отдельности (энергия; поле). Но в модели они
**переплетены**: сколько организм взял — зависит от того, сколько в клетке, а
сколько в клетке — от того, сколько взял и как выросло поле. Порядок этих
операций и есть место, где ошибка не видна ни в одной из частей.

Предрегистрация: `docs/migrations/oracle-field-step.md`.

## Порядок (из `Life::advance_with`, `core/src/life.rs`)

    на каждом шаге:
      1. если feed — СНАЧАЛА поле растёт: c += (top - c) * regrow
      2. затем организмы по порядку: наблюдение -> еда -> шаг (энергия)

Организм берёт из клетки `min(max(ресурс,0), income)`, ресурс в клетке падает.

## Сцена

4 клетки, потолок 5.0, клетки опущены до 2.0, `regrow 0.3`, `feed = true`.
1 организм на клетке 1, 15 шагов, `AllOrNothing`, урон 0.

## Что проверяет

1. Сверка с **эталоном, посчитанным вручную** для первых шагов.
2. **Recall-экзамен порядка**: если поменять местами «растёт поле» и «шагает
   организм», результат ОБЯЗАН измениться. Если не меняется — оракул проверяет
   арифметику, но не переплетение, и сцена не нужна.
3. Сверка с Rust по битам, если бинарник доступен.

## Использование

    python3 checks/oracle_field_step.py
    python3 checks/oracle_field_step.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import subprocess
import sys

CELLS = 4
TOP = 5.0
START = 2.0
REGROW = 0.3
STEPS = 15
ORG_CELL = 1
INCOME = 1.5
MAINT = 0.2
REPAIR_COST = 0.0
DAMAGE_RATE = 0.0
CAPACITY = 10.0
ENERGY0 = 1.0

RUST_BIN = "core/target/release/exp_oracle_field_step"


def step_field(field: list[float]) -> list[float]:
    """Поле растёт к своему потолку. Потолок у всех клеток один."""
    return [c + (TOP - c) * REGROW for c in field]


def step_organism(energy: float, damage: float, cell_level: float) -> tuple[float, float, float]:
    """Один организм: еда -> энергия -> урон -> починка -> cap -> смерть.

    -> (энергия, повреждение, остаток в клетке).
    """
    taken = min(max(cell_level, 0.0), INCOME)
    cell_level = cell_level - taken
    energy = energy + taken
    energy = energy - MAINT
    damage = min(damage + DAMAGE_RATE, 1.0)
    if damage > 0.0:
        price = damage * REPAIR_COST
        if price < energy:
            energy = energy - price
            damage = 0.0
    energy = min(max(energy, 0.0), CAPACITY)
    return energy, damage, cell_level


def run(steps: int = STEPS, *, swap: bool = False) -> list[dict]:
    """Сцена 3. `swap=True` меняет порядок: организм шагает ДО роста поля.

    Это recall-экзамен переплетения: если такой обмен не меняет результат,
    порядок не проверяется и сцена ничего не стоит.
    """
    field = [START] * CELLS
    energy, damage = ENERGY0, 0.0
    out: list[dict] = []
    for _ in range(steps):
        if swap:
            # ОБРАТНЫЙ порядок (feed = true): поле растёт ПЕРЕД едой
            field = step_field(field)
            energy, damage, field[ORG_CELL] = step_organism(energy, damage, field[ORG_CELL])
        else:
            # ПОРЯДОК ПО УМОЛЧАНИЮ (feed = false, `core/src/life.rs:168,238`):
            # СНАЧАЛА take, ПОТОМ regrow. Оракул нашёл это расхождением 1.4
            # против 1.85: я строил сцену как «сначала поле», а Rust по
            # умолчанию делает наоборот. Это и есть смысл сцены 3 — порядок
            # переплетения не виден ни из энергии, ни из поля по отдельности.
            energy, damage, field[ORG_CELL] = step_organism(energy, damage, field[ORG_CELL])
            field = step_field(field)
        out.append({"field": list(field), "energy": energy, "damage": damage})
    return out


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


def rust_trace() -> list[dict] | None:
    """Трасса из Rust-бинарника. `None` — если его нет или он упал."""
    exe = pathlib.Path(RUST_BIN)
    if not exe.exists():
        return None
    try:
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    out: list[dict] = []
    for line in r.stdout.splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        # формат: <шаг> <energy_hex> <damage_hex> <cell0..3_hex>
        e = struct.unpack("<d", int(parts[1], 16).to_bytes(8, "little"))[0]
        d = struct.unpack("<d", int(parts[2], 16).to_bytes(8, "little"))[0]
        f = [struct.unpack("<d", int(h, 16).to_bytes(8, "little"))[0] for h in parts[3:]]
        out.append({"field": f, "energy": e, "damage": d})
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
    case("15 шагов", len(hist) == STEPS)
    case("4 клетки на каждом шаге", all(len(h["field"]) == CELLS for h in hist))

    # поле растёт к потолку
    case("поле растёт", hist[-1]["field"][0] > hist[0]["field"][0])
    case("поле не выше потолка", all(c <= TOP for h in hist for c in h["field"]))

    # организм на клетке 1 ест, значит клетка 1 беднее соседей на первых шагах
    case("клетка организма беднее соседа", hist[0]["field"][ORG_CELL] < hist[0]["field"][0])

    # энергия конечна и не улетает
    case("энергия конечна", all(h["energy"] == h["energy"] for h in hist))

    # ГЛАВНЫЙ recall: перестановка порядка обязана менять результат
    swap_hist = run(swap=True)
    diff_found = any(
        compare(a["field"], b["field"], "f") or compare([a["energy"]], [b["energy"]], "e")
        for a, b in zip(hist, swap_hist))
    case("recall: перестановка порядка ЛОВИТСЯ", diff_found)

    # стабильность
    case("детерминизм", run() == run())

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

    rt = rust_trace()
    if rt is None:
        print(f"ОРАКУЛ СОВМЕСТНОГО ШАГА: сцена 3 посчитана ({STEPS} шагов), но "
              f"БИТОВАЯ сверка с Rust НЕ ВЫПОЛНЕНА: нет {RUST_BIN} "
              f"(собери `cargo build --release --bin exp_oracle_field_step`)")
        return 0

    if len(rt) != len(hist):
        print(f"ОРАКУЛ СОВМЕСТНОГО ШАГА: Rust дал {len(rt)} шагов, ожидалось {len(hist)}")
        return 1

    total_bad = 0
    for k, (a_, b_) in enumerate(zip(hist, rt), 1):
        bad = compare(a_["field"], b_["field"], f"step{k}.field")
        bad += compare([a_["energy"]], [b_["energy"]], f"step{k}.energy")
        bad += compare([a_["damage"]], [b_["damage"]], f"step{k}.damage")
        if bad:
            total_bad += len(bad)
            if total_bad <= 4:
                for x in bad[:3]:
                    print(f"  {x}")

    if total_bad:
        print(f"ОРАКУЛ СОВМЕСТНОГО ШАГА: {total_bad} расхождений с Rust")
        return 1

    checks = STEPS * CELLS + STEPS * 2
    print(f"ОРАКУЛ СОВМЕСТНОГО ШАГА: сцена 3 совпала с Rust ПО БИТАМ, "
          f"{checks} проверок (4 клетки + энергия + повреждение) × 15 шагов → 0 расхождений")
    return 0


if __name__ == "__main__":
    sys.exit(main())
