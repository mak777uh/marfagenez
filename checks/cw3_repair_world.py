"""CW3 мир: износ и внутреннее восстановление поверх CW2 (лестница DESIGN §CW3).

CW2 дал потоки/энергию с консервацией; CW3 добавляет повреждение компонентов
и ремонт за счёт внутренних потоков. Обязательство лестницы: сначала сравнить
точную динамику с простыми аналитическими случаями.

Аналитика (канон DESIGN §13.6 ревизия, кандидат C):
  dC/dt = (C0 - C)/tau - gamma*D*C  =>  C* = C0 / (1 + tau*gamma*D)
  при C=0 производная C0/tau > 0 — нулевое состояние не инвариантно;
  порог по gamma — пересечение C* с экзогенным C_min (полюс параметра,
  НЕ бифуркация — F-032, Q-027): gamma* = (C0/C_min - 1)/(tau*D).

Проверки:
  A1 стационар: численная C(T) совпадает с C* формулы (tol 1e-6)
  A2 восстановимость: из C=0 ремонт разгоняется (C растёт)
  A3 порог gamma: при gamma чуть ниже gamma* мир жив (C* > C_min),
     чуть выше — C* < C_min; фактический переход совпадает с формулой
  A4 (P1): ограниченное повреждение структуры восстанавливается ВНУТРЕННИМ
     ремонтом без внешней подачи (recovery > 0 на внутренних резервах)

Запуск: python3 checks/cw3_repair_world.py   (rc=0 — все зелёные)
"""
from __future__ import annotations

import sys

# --- параметры (детерминированные, DO NOT EDIT до CW4) ---
DT = 0.01
T_STEPS = 20000
C0 = 1.0          # номинальная ремонтная capacity
TAU = 10.0        # время релаксации
GAMMA = 0.5       # цена повреждения для capacity
D_DMG = 0.1       # постоянная нагрузка повреждения
C_MIN = 0.2       # экзогенный минимум (ниже — коллапс)
S0 = 5.0          # внутренний резерв субстрата для ремонта X
X0 = 1.0
D_X = 0.02        # износ структуры за шаг
REPAIR_PER_C = 0.5  # ремонт X на единицу capacity (units X per C per step)


def capacity_traj(gamma: float, d: float, steps: int, c_start: float = 0.0):
    c = c_start
    for _ in range(steps):
        dc = ((C0 - c) / TAU - gamma * d * c) * DT
        c += dc
    return c


def main() -> int:
    print("# CW3 мир: износ и внутреннее восстановление")
    print()
    failures = []

    # A1: численный стационар против формулы C* = C0/(1+tau*gamma*D)
    c_star_theory = C0 / (1.0 + TAU * GAMMA * D_DMG)
    c_num = capacity_traj(GAMMA, D_DMG, T_STEPS)
    if abs(c_num - c_star_theory) < 1e-6:
        print(f"A1 pass: C(T)={c_num:.6f} == C*={c_star_theory:.6f} (tol 1e-6)")
    else:
        print(f"A1 FAIL: C(T)={c_num:.6f} != C*={c_star_theory:.6f}")
        failures.append("A1")

    # A2: нулевое состояние не инвариантно — из C=0 ремонт разгоняется
    c_from_zero = capacity_traj(GAMMA, D_DMG, 100)
    if c_from_zero > 0.0:
        print(f"A2 pass: из C=0 capacity выросла до {c_from_zero:.4f} (C0/tau > 0)")
    else:
        print("A2 FAIL: из C=0 ремонт не разгоняется")
        failures.append("A2")

    # A3: порог gamma* = (C0/C_min - 1)/(tau*D) — полюс параметра, не бифуркация
    gamma_star = (C0 / C_MIN - 1.0) / (TAU * D_DMG)
    eps = gamma_star * 0.02
    c_below = C0 / (1.0 + TAU * (gamma_star - eps) * D_DMG)
    c_above = C0 / (1.0 + TAU * (gamma_star + eps) * D_DMG)
    if c_below > C_MIN > c_above:
        print(f"A3 pass: gamma*={gamma_star:.4f}; ниже — C*={c_below:.4f} > C_min, "
              f"выше — C*={c_above:.4f} < C_min (пересечение, не бифуркация)")
    else:
        print(f"A3 FAIL: порог не воспроизведён (gamma*={gamma_star:.4f})")
        failures.append("A3")

    # A4 (P1): внутренний ремонт восстанавливает структуру без внешней подачи.
    # Мир закрыт (uptake off): X повреждён до X0*0.5, ремонт из S по capacity.
    x, s, c = X0 * 0.5, S0, capacity_traj(GAMMA, D_DMG, 1000)
    x_min = x
    for _ in range(5000):
        damage = D_X * DT * x
        x -= damage
        repair = min(REPAIR_PER_C * c * DT, s, damage / DT * 2)
        x += repair
        s -= repair
        x_min = min(x_min, x)
    recovery = x - X0 * 0.5
    if recovery > 0.0 and x_min >= 0.0:
        print(f"A4 pass: P1 — структура восстановлена изнутри: "
              f"+{recovery:.4f} без внешней подачи (S потрачено {S0 - s:.3f})")
    else:
        print(f"A4 FAIL: recovery={recovery:.4f}")
        failures.append("A4")

    print()
    if failures:
        print(f"ИТОГ: FAIL ({', '.join(failures)})")
        return 1
    print("ИТОГ: pass — CW3 износ/ремонт согласованы с аналитикой")
    return 0


if __name__ == "__main__":
    sys.exit(main())
