#!/usr/bin/env python3
"""Q-002 (решено владельцем 07.12: «Запускать»): outside_window — сетка income × dr
со сверкой границы выживания против min(income, S) > maint (проверка FINDING-143).

Модель — точный порт core/src/organism.rs::step (сверен с .dsh-switchman/death_scan3.py):
  1. energy += min(resource, income)
  2. energy -= maint
  3. damage = min(damage + dr, 1)
  4. ремонт всё-или-ничего по цене damage*repair_cost, если damage>0 и price<energy
  5. energy = clamp(energy, 0, capacity)
  6. смерть: energy<=0 (голод) или damage>=1 (урон)

Решения по Q-003/Q-007 (делегированы main владельцем 07.12):
  - горизонт T: по формуле 1/dr + capacity/(maint - taken + dr*rc) с запасом ×2
    (вариант «а»: наблюдает медленные смерти от урона, не теряя мелкий dr);
    при taken >= maint смерть от урона невозможна — T = базовый 5000;
  - старт energy0 = capacity (вариант «а»; запас маскирует порог — записано в limitations).

Запуск: python3 probes/outside-window/outside_window.py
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


def horizon(steps_hint, taken, dr):
    """Q-003: формула горизонта с запасом x2 при taken < maint, иначе базовый."""
    if taken >= MAINT:
        return max(BASE_STEPS, steps_hint)
    denom = MAINT - taken + dr * REPAIR
    if denom <= 0:
        return max(BASE_STEPS, steps_hint)
    return max(steps_hint, int(2 * (1.0 / dr + CAP / denom)))


def run_cell(income, dr):
    energy, damage = CAP, 0.0  # Q-007: старт из полного запаса
    t = horizon(BASE_STEPS, income, dr)
    for i in range(t):
        energy, damage = step(energy, damage, income, dr, income)
        if energy <= 0:
            return "hunger", i + 1
        if damage >= 1.0:
            return "damage", i + 1
    return "alive", t


def main():
    print("Q-002 outside_window: сетка income × dr, сверка min(income,S) > maint")
    print("старт energy0=capacity (Q-007а), горизонт по формуле x2 при taken<maint (Q-003а)")
    print()
    incomes = [0.30, 0.45, 0.58, 0.60, 0.62, 0.75, 1.00]
    drs = [0.001, 0.005, 0.01, 0.05, 0.20]
    mismatches = []
    print(f"{'income':>7} {'dr':>7} {'исход':>8} {'шаг':>10} {'формула':>8}")
    for income in incomes:
        for dr in drs:
            cause, when = run_cell(income, dr)
            predicted_alive = min(income, CAP) > MAINT
            observed_alive = cause == "alive"
            mark = "" if predicted_alive == observed_alive else "  <-- MISMATCH"
            if mark:
                mismatches.append((income, dr, cause, predicted_alive))
            print(f"{income:>7.2f} {dr:>7.3f} {cause:>8} {when:>10} {str(predicted_alive):>8}{mark}")
    print()
    if mismatches:
        print(f"ИТОГ: расхождений {len(mismatches)} — формула min(income,S)>maint НЕ подтверждена на этих ячейках")
        return 1
    print("ИТОГ: формула min(income,S) > maint подтверждена на всех ячейках сетки")
    return 0


if __name__ == "__main__":
    sys.exit(main())
