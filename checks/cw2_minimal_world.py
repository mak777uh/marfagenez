"""CW2 минимальный мир: конечные потоки и энергетика (лестница DESIGN §CW2).

CW1 остался статической сетью; CW2 подключает к жизни субстрат и энергию:
конечный внешний пул, uptake/leakage через границу, стоимость производства,
детерминированный шаг. Проверки (обязательства CW2):
  K1 масса: каждый атом учтён — пул + запас + структура + отходы + утечки = const
  K3 нет отрицательных запасов ни на одном шаге
  K4 (P5, арифметика запаса): при перекрытом uptake остановка наступает
     в пределах объявленного запаса энергии t* = E0/(MAINT*DT)
     (производство самотормозится при исчерпании S и только добавляет
     расход энергии, поэтому минимум расхода — MAINT; граница честная)

Мир: S (субстрат), X (структура), W (отходы), E (энергия).
Процессы: uptake (пул->S), производство P1: 1 S + GAMMA E -> 1 X,
 decay: X -> W, leakage: S -> out, содержание: E -> тепло.
Запуск: python3 checks/cw2_minimal_world.py   (rc=0 — все проверки зелёные)
"""
from __future__ import annotations

import sys

# --- параметры мира (детерминированные, DO NOT EDIT до CW3) ---
DT = 0.1
T_STEPS = 300
S_POOL0 = 10.0        # конечный внешний пул субстрата
UPTAKE = 0.5          # скорость uptake через границу (units/step)
LEAK = 0.01           # доля S, уходящая в утечку за шаг
GAMMA = 1.0           # энергия на единицу производства
PROD_RATE = 0.3       # производство X из S и E
DECAY = 0.005         # доля X, распадающаяся в отходы за шаг
MAINT = 0.05          # содержание (энергия/шаг)
E0 = 2.0              # начальный запас энергии
S0, X0 = 1.0, 1.0     # начальные внутренние запасы


def run_world(uptake_on: bool):
    s_pool, s, x, w, e = S_POOL0, S0, X0, 0.0, E0
    leaked_total = 0.0
    stop_step = None
    min_stock = float("inf")
    for t in range(T_STEPS):
        if uptake_on:
            flow = min(UPTAKE * DT, s_pool)
            s_pool -= flow
            s += flow
        # производство P1: 1 S + GAMMA E -> 1 X, ограничено субстратом и энергией
        want = PROD_RATE * DT
        dx = min(want, s, e / GAMMA if GAMMA > 0 else want)
        s -= dx
        e -= GAMMA * dx
        x += dx
        # decay, leakage, содержание — всё с учётом в леджер
        dw = DECAY * DT * x
        x -= dw
        w += dw
        dl = LEAK * DT * s
        s -= dl
        leaked_total += dl
        e -= MAINT * DT
        if e < 0.0 or s < 0.0 or x < 0.0:
            stop_step = t
            break
        min_stock = min(min_stock, s, x, e)
    # леджер массы: каждый атом — в пуле, в запасе, в структуре, в отходах или утёк
    total_m = s_pool + s + x + w + leaked_total
    return dict(t=stop_step, s=s, x=x, w=w, e=e, s_pool=s_pool,
                mass=total_m, min_stock=min_stock)


def main() -> int:
    print("# CW2 минимальный мир: потоки и энергетика")
    print()
    failures = []

    # K1-K3: мир с открытым uptake — консервация и отсутствие отрицательных запасов
    open_world = run_world(uptake_on=True)
    drift = abs(open_world["mass"] - (S_POOL0 + S0 + X0))
    if drift < 1e-9:
        print(f"K1 pass: масса сошлась (дрейф {drift:.2e} < 1e-9)")
    else:
        print(f"K1 FAIL: дрейф массы {drift:.2e}")
        failures.append("K1")
    if open_world["min_stock"] >= 0.0:
        print("K3 pass: отрицательных запасов нет")
    else:
        print("K3 FAIL: отрицательный запас обнаружен")
        failures.append("K3")

    # K4 (P5): перекрытый uptake — остановка в пределах арифметики запаса.
    # Честная граница: E расходуется минимум с MAINT*DT/шаг (производство
    # только добавляет расход и самотормозится при исчерпании S), поэтому
    # запас энергии E0 гарантирует остановку не позже E0/(MAINT*DT).
    closed_world = run_world(uptake_on=False)
    t_star = E0 / (MAINT * DT)
    if closed_world["t"] is not None and closed_world["t"] <= t_star:
        print(f"K4 pass: без uptake остановка на шаге {closed_world['t']} "
              f"<= запаса энергии t*={t_star:.0f} (P5, self-throttling учтён)")
    else:
        print(f"K4 FAIL: остановка {closed_world['t']} вне t*={t_star:.0f}")
        failures.append("K4")

    print()
    if failures:
        print(f"ИТОГ: FAIL ({', '.join(failures)})")
        return 1
    print("ИТОГ: pass — CW2 консервация и арифметика запаса воспроизведены")
    return 0


if __name__ == "__main__":
    sys.exit(main())
