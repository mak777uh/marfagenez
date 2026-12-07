#!/usr/bin/env python3
"""Q-002 → полная граница выживания (три режима) — поправка FINDING-143.

Режимы по чистому приходу g = income - maint:
  1. g < 0            → голод: energy убывает на |g| каждый шаг, смерть за capacity/|g|
  2. g > 0            → живёт, пока цена ремонта за шаг dr*rc < g;
                        при dr*rc >= g ремонт не оплачивается → damage→1 (смерть от урона)
  3. g == 0           → выживание конечно: запас capacity выедается ремонтом
                        (~dr*rc за шаг); время до смерти ≈ capacity/(dr*rc).
                        Наблюдается как «жив, если горизонт T < capacity/(dr*rc)»,
                        иначе смерть (голод→урон: энергия кончилась раньше, чем ремонт).

Проверка: сетка income × dr, наблюдение из точного порта step().

Usage: python3 probes/outside-window/outside_window2.py --refined
"""
import sys

MAINT, REPAIR, CAP = 0.6, 1.5, 10.0
BASE_STEPS = 5000


def step(energy, damage, income, dr, resource):
    energy += max(0.0, min(resource, income))
    energy -= MAINT
    damage = min(damage + dr, 1.0)
    if damage > 0.0:
        price = damage * REPAIR
        if price < energy:
            energy -= price
            damage = 0.0
    energy = max(0.0, min(energy, CAP))
    return energy, damage


def horizon(taken, dr):
    if taken >= MAINT:
        return BASE_STEPS
    denom = MAINT - taken + dr * REPAIR
    if denom <= 0:
        return BASE_STEPS
    return max(BASE_STEPS, int(2 * (1.0 / dr + CAP / denom)))


def run_cell(income, dr):
    energy, damage = CAP, 0.0
    t = horizon(income, dr)
    for i in range(t):
        energy, damage = step(energy, damage, income, dr, income)
        if energy <= 0:
            return "hunger", i + 1
        if damage >= 1.0:
            return "damage", i + 1
    return "alive", t


def predict(income, dr, t_horizon):
    g = income - MAINT
    if g < 0:
        return "hunger"
    if g > 0:
        return "alive" if dr * REPAIR < g else "damage"
    # g == 0: конечно, запас выедается со скоростью dr*rc
    life = CAP / (dr * REPAIR) if dr > 0 else float("inf")
    return "alive" if t_horizon < life else "damage"


def main():
    print("Q-002: граница выживания, три режима (g<0 / g>0 / g==0)")
    incomes = [0.30, 0.45, 0.58, 0.60, 0.62, 0.75, 1.00]
    drs = [0.001, 0.005, 0.01, 0.05, 0.20]
    mism = 0
    print(f"{'income':>7} {'dr':>7} {'наблюдено':>9} {'предсказано':>11}")
    for income in incomes:
        for dr in drs:
            cause, when = run_cell(income, dr)
            pred = predict(income, dr, horizon(income, dr))
            ok = pred == cause
            if not ok:
                mism += 1
            print(f"{income:>7.2f} {dr:>7.3f} {cause:>9} {pred:>11}{'' if ok else '  <-- MISMATCH'}")
    print()
    if mism:
        print(f"ИТОГ: расхождений {mism} — граница не подтверждена полностью")
        return 1
    print("ИТОГ: граница подтверждена на всех ячейках (три режима)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
