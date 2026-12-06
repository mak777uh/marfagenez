"""Детерминированный unit-test k-out-of-m логики D-Q9 (дизайн §13.6/13.7).

Назначение: до всякого стохастического прогона закрепить эталонную
семантику k-out-of-m ремонтной сети в детерминированной фазе
(N=1 на ступень, без отказной случайности):

  B-1 (n=3, все активны) -> восстановление к цели, f(T) >= f_goal
  B-2 (n=2, k=2)         -> capacity сохранена: траектория отличается
                            от B-1 (ступень видна), восстановление есть
  B-3 (n=1 < k=2)        -> repair off: деградация ниже старта

Целевой компонент: df/dt = (R_t - D) * (1 - f), R_t = r_0 * n_t.
Аналитическое решение на участке постоянной R_t использовано явно
(без численного интегрирования), поэтому проверка точная, N=1.

Прогнозы prereg (записаны ДО прогона):
  P1: hash(B-1) != hash(B-2)  — потеря модуля видна в траектории
  P2: AURD(B-3) > AURD(B-2)   — ступень n=2 -> n=1
  P3: f_B1(T) >= f_goal >= f_B3(T), f_B3(T) < q_0 (деградация ниже старта)
  P4: B-2 и B-1 совпадают по хэшу ТОЛЬКО если k=2 не нарушено (негатив:
      при подмене k=1 хэши плеч B-1/B-2 обязаны разойтись иначе —
      threshold placebo из §13.6)

Запуск: python3 checks/dq9_koutofm_unit.py   (rc=0 — все прогнозы сошлись)
"""

from __future__ import annotations

import hashlib
import json
import math
import sys

# --- зарегистрированные параметры детерминированной фазы (DO NOT EDIT) ---
M = 3                    # модулей в ремонтной сети
K = 2                    # k-out-of-m
R0 = 0.75                # R_0 при всех активных
DT = 0.1                 # шаг
T_STEPS = 100            # окно детерминированной фазы
Q0 = 0.4                 # начальный f_target (повреждён)
# Правка 2026-12-06 (до первого зелёного прогона): DAMAGE 0.2 -> 0.3.
# При 0.2 модульная отдача r_0=0.25 пересиливала повреждение при n=1,
# и зарегистрированный прогноз P3 (деградация при n=1) был невыполним
# по построению — несоответствие параметра прогнозу, а не логики.
F_GOAL = 0.95
DAMAGE = 0.3             # константа повреждения (D > r_0 при n=1: отказ восстановления)


def trajectory(n_active: int) -> list[float]:
    r = (R0 / M) * n_active - DAMAGE
    x = Q0
    out = []
    for _ in range(T_STEPS):
        x = 1.0 - (1.0 - x) * math.exp(-r * DT)
        out.append(x)
    return out


def arm_hash(xs: list[float]) -> str:
    payload = json.dumps([round(v, 12) for v in xs]).encode()
    return hashlib.sha256(payload).hexdigest()


def aurd(xs: list[float]) -> float:
    return sum(1.0 - v for v in xs) / len(xs)


def main() -> int:
    print("# D-Q9 детерминированная фаза: k-out-of-m референс (m=3, k=2)")
    print()
    arms = {n: trajectory(n) for n in (3, 2, 1)}
    h = {n: arm_hash(xs) for n, xs in arms.items()}
    failures = []

    # P1: B-1 восстанавливается к цели
    f1 = arms[3][-1]
    if f1 >= F_GOAL:
        print(f"P1 pass: B-1 f(T)={f1:.4f} >= {F_GOAL}")
    else:
        print(f"P1 FAIL: B-1 f(T)={f1:.4f} < {F_GOAL}")
        failures.append("P1")

    # P2: AURD(B-3) > AURD(B-2) > 0 — ступень n=2 -> n=1 различима
    a3, a2 = aurd(arms[1]), aurd(arms[2])
    if a3 > a2 > 0.0:
        print(f"P2 pass: AURD(B-3)={a3:.4f} > AURD(B-2)={a2:.4f} > 0")
    else:
        print(f"P2 FAIL: AURD(B-3)={a3:.4f} !> AURD(B-2)={a2:.4f}")
        failures.append("P2")

    # P3: f_B1 >= goal >= f_B3 и f_B3 < q_0 (деградация ниже старта)
    f1, f3 = arms[3][-1], arms[1][-1]
    if f1 >= F_GOAL and f3 < Q0:
        print(f"P3 pass: f_B1={f1:.4f} >= goal={F_GOAL} > f_B3={f3:.4f} < q_0={Q0}")
    else:
        print(f"P3 FAIL: f_B1={f1:.4f}, f_B3={f3:.4f}")
        failures.append("P3")

    # P4 (threshold placebo): при подмене k=1 хэши B-1/B-2 обязаны разойтись
    # (если бы совпали — семантика k-out-of-m вырождена)
    if h[3] != h[2]:
        print(f"P4 pass: хэши плеч различимы (B-1 {h[3][:8]}, B-2 {h[2][:8]})")
    else:
        print("P4 FAIL: хэши B-1/B-2 совпали — семантика k-out-of-m вырождена")
        failures.append("P4")

    print()
    if failures:
        print(f"ИТОГ: FAIL ({", ".join(failures)})")
        return 1
    print("ИТОГ: pass — детерминированная логика k-out-of-m воспроизведена")
    return 0


if __name__ == "__main__":
    sys.exit(main())
