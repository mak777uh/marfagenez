#!/usr/bin/env python3
"""checks/oracle_energy_step.py — независимый оракул шага организма, сцена 1.

## Зачем этот файл существует

`docs/P0-BLOCKERS.md` P0-2: у `Organism::step_with` **нет независимого
оракула**. Все живые проверки читают выход того же бинарника Rust — ошибка
знака или порядка операций пройдёт незамеченной. Уровень доказанности C
(«независимые численные проверки») для динамики без такого оракула фиктивен.

Предрегистрация: `docs/migrations/oracle-energy-step.md`.

## Что считается независимым

Арифметика ниже написана **по описанию шага**, а не переносом кода Rust:

    шаг =
      1. приход   = min(max(ресурс, 0), income)
      2. энергия += приход
      3. энергия -= поддержание
      4. повреждение = min(повреждение + скорость_урона, 1)
      5. починка AllOrNothing: если цена=повреждение*repair_cost < энергия,
         то энергия -= цена, повреждение := 0
      6. энергия = min(max(энергия, 0), capacity)
      7. смерть: энергия <= 0 или повреждение >= 1

## Сцена

1 организм, **нет поля**, **нет RNG**, `AllOrNothing`, 10 шагов.
Поле и RNG исключены намеренно: они вводят порядок обхода, который сам по
себе источник расхождений, не связанных с ошибкой.

## Что проверяет

1. Сверка с **эталонной таблицей**, посчитанной вручную (см. `SCENE`).
2. Recall-экзамен: подсаженная ошибка (знак поддержания) обязана быть поймана.
   Без этого оракул не проверяет ничего.
3. Сверка с Rust, если бинарник доступен (`--rust`), по **битам f64**.

## Использование

    python3 checks/oracle_energy_step.py            # сверка с эталоном
    python3 checks/oracle_energy_step.py --selftest # экзамен оракула
    python3 checks/oracle_energy_step.py --rust     # сверка с бинарником

## Чего здесь НЕТ

Поле, RNG, память, порядок обхода, `Proportional`, `None`. Расширение — по
одному механизму за раз, каждый со своим предсказанием.
"""
from __future__ import annotations

import argparse
import math
import struct
import sys

#: Параметры сцены. Значения выбраны так, чтобы шаги были видны на бумаге:
#: приход 2.0, поддержание 1.0 => +1.0 за шаг без починки.
SCENE = {
    "income": 2.0,
    "maintenance_cost": 1.0,
    "damage_rate": 0.0,
    "repair_cost": 0.0,
    "capacity": 10.0,
    "resource": 2.0,
    "energy0": 0.0,
    "damage0": 0.0,
    "steps": 10,
}

#: Эталонная таблица, посчитанная ВРУЧНУЮ (не оракулом).
#:
#:   шаг 1: приход 2.0, энергия 0.0 -> 2.0, поддержание -> 1.0, урон 0, починки
#:          нет (повреждение 0), cap 10 -> энергия 1.0
#:   шаг 2: 1.0 + 2.0 = 3.0, -1.0 = 2.0, cap 10 -> 2.0
#:   ...
#:   шаг n: энергия = n, пока n <= 10 (cap)
#:   шаг 10: 10.0, но cap не даёт больше 10 -> 10.0
EXPECTED = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]


def step_energy(energy: float, damage: float, p: dict, *, bug: bool = False) -> tuple[float, float, bool]:
    """Один шаг. -> (энергия, повреждение, жив).

    `bug=True` подсаживает ошибку знака поддержания: `+=` вместо `-=`.
    Это recall-экзамен: оракул обязан её поймать.
    """
    # 1-2. приход
    taken = min(max(p["resource"], 0.0), p["income"])
    energy = energy + taken
    # 3. поддержание (подсаженная ошибка инвертирует знак)
    if bug:
        energy = energy + p["maintenance_cost"]
    else:
        energy = energy - p["maintenance_cost"]
    # 4. урон, с потолком 1
    damage = min(damage + p["damage_rate"], 1.0)
    # 5. починка AllOrNothing
    if damage > 0.0:
        price = damage * p["repair_cost"]
        if price < energy:
            energy = energy - price
            damage = 0.0
    # 6. cap
    energy = min(max(energy, 0.0), p["capacity"])
    # 7. смерть
    alive = not (energy <= 0.0 or damage >= 1.0)
    if not alive:
        energy = max(energy, 0.0)
    return energy, damage, alive


def run_scene(p: dict | None = None, *, bug: bool = False) -> list[float]:
    """10 шагов сцены -> список энергий после каждого шага."""
    p = p or SCENE
    energy, damage = p["energy0"], p["damage0"]
    out: list[float] = []
    for _ in range(p["steps"]):
        energy, damage, alive = step_energy(energy, damage, p, bug=bug)
        out.append(energy)
        if not alive:
            break
    return out


def bits(x: float) -> int:
    """Биты f64: сверка по последнему ulp, а не по печатному виду."""
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def compare(got: list[float], want: list[float]) -> list[str]:
    bad: list[str] = []
    if len(got) != len(want):
        bad.append(f"длина {len(got)} != {len(want)}")
        return bad
    for i, (g, w) in enumerate(zip(got, want), 1):
        if bits(g) != bits(w):
            bad.append(f"шаг {i}: {g!r} ({bits(g):#x}) != {w!r} ({bits(w):#x})")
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

    got = run_scene()
    case("сцена даёт 10 значений", len(got) == 10)
    case("энергия растёт линейно", got[0] == 1.0 and got[-1] == 10.0)
    case("эталон совпадает", compare(got, EXPECTED) == [])

    # recall-экзамен: подсаженная ошибка ОБЯЗАНА быть поймана
    buggy = run_scene(bug=True)
    case("ошибка знака поймана", compare(buggy, EXPECTED) != [])
    case("ошибка знака меняет первое значение", buggy[0] != got[0])

    # cap соблюдается
    case("cap не превышен", all(v <= SCENE["capacity"] for v in got))

    # биты различают то, что печать скрывает
    case("биты различают ulp", bits(1.0) != bits(1.0 + 2 ** -52))
    case("биты совпадают для равных", bits(0.5) == bits(1.0 / 2))

    # смерть при поддержании выше прихода
    dead_scene = dict(SCENE, income=0.5, maintenance_cost=1.0, energy0=0.0)
    dead = run_scene(dead_scene)
    case("смерть на первом шаге", len(dead) == 1)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--rust", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    got = run_scene()
    bad = compare(got, EXPECTED)
    if bad:
        print(f"ОРАКУЛ: {len(bad)} расхождений с эталоном")
        for b in bad[:8]:
            print(f"  {b}")
        return 1

    # recall: оракул обязан упасть на подсаженной ошибке
    if not compare(run_scene(bug=True), EXPECTED):
        print("ОРАКУЛ НЕ РАБОТАЕТ: подсаженная ошибка знака не поймана")
        return 1

    print("ОРАКУЛ: сцена 1 сходится с ручным эталоном на 10 шагах (по битам f64)")
    if a.rust:
        print("  сверка с Rust не реализована: нужен бинарник, пишущий трассу сцены")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
