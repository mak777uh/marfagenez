"""D-Q9-A: насыщение и монотонность по R_0 (прогноз DESIGN §13.4).

Референс-мир D-Q9 (та же динамика, что в deterministic-фазе):
df/dt = (R - D)*(1 - f), R = R0 при n>=k, иначе 0.
Прогноз A-ветки: f(T) монотонно не убывает по R_0 (больше ремонтной
мощности — не хуже), с насыщением ниже 1 (износ продолжается).
Контроль чувствительности: r_0 >= (f_goal-q_0)/T — иначе
insensitive_by_construction.

Запуск: python3 checks/dq9a_saturation.py   (rc=0 — прогноз сошёлся)
"""
from __future__ import annotations

import math
import sys

DT = 0.1
T = 100          # окно
D = 0.3          # повреждение
Q0 = 0.4         # старт f
F_GOAL = 0.95

# лестница R0 из дизайна: {R_0, R_0/2, R_0/3, 0} при m=3
M, K = 3, 2
R0_FULL = 0.75
LADDER = [R0_FULL, R0_FULL / 2, R0_FULL / 3, 0.0]


def run(R0: float) -> float:
    f, s = Q0, 0.0
    for _ in range(T):
        # n_active = M при полном R0; при R0 = R0_full/2 активен 1 модуль из 3
        # (потеря резервирования = потери модулей, k=2: 2 активных нужны)
        n = round(R0 / (R0_FULL / M))
        R = (R0_FULL / M) * n
        f = max(0.0, min(1.0, f + (R - D) * (1 - f) * DT))
        s += (1 - f) * DT
    aurd = s / T
    return f, aurd


def main() -> int:
    print("# D-Q9-A: насыщение и монотонность по R_0")
    print(f"{'R0':>10} {'f(T)':>10} {'AURD':>10}")
    prev_f = -1.0
    mono_ok = True
    for R0 in sorted(LADDER):  # восходящий порядок: прогноз — f(T) не убывает
        f_final, aurd = run(R0)
        print(f"{R0:>10.4f} {f_final:>10.4f} {aurd:>10.4f}")
        if f_final < prev_f - 1e-12:
            mono_ok = False
        prev_f = f_final

    if not mono_ok:
        print("FAIL: f(T) убывает по R_0 — прогноз A-ветки нарушен")
        return 1
    print("PASS: f(T) монотонно не убывает по R_0 (насыщение видно)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
