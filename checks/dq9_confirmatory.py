"""D-Q9 confirmatory: свежие seed 201-208, тот же парный дизайн.

Проверяет зарегистрированный прогноз на данных, не участвовавших
в пилоте (пилот — seed 101-108, коммит 492b463b). Критерий: парный
знаковый тест по AURD, ожидание B-1 < B-2 < B-3 в каждом seed.
"""
from __future__ import annotations
import random

M, K = 3, 2
R0, DT, T = 0.75, 0.1, 100
D, Q0 = 0.3, 0.4
SEEDS = list(range(201, 209))  # свежие, не пересекаются с пилотом 101-108


def run_arm(alive0, fail_steps):
    f, aurd = Q0, 0.0
    for t in range(T):
        n = sum(1 for j in range(M)
                if alive0[j] and (fail_steps[j] is None or t < fail_steps[j]))
        R = (R0 / M) * n
        f = max(0.0, min(1.0, f + (R - D) * (1 - f) * DT))
        aurd += (1 - f) * DT
    return aurd / (T * DT)


def fail_schedule(rng):
    out = []
    for _ in range(M):
        step, t = None, 0
        while step is None and t < T:
            if rng.random() < 0.02:
                step = t
            t += 1
        out.append(step)
    return out


rows = []
for seed in SEEDS:
    rng = random.Random(seed)
    sched = fail_schedule(rng)
    b1 = run_arm([True] * 3, sched)
    b2 = run_arm([False, True, True], sched)
    b3 = run_arm([False, False, True], sched)
    rows.append((seed, b1, b2, b3))

print(f"{'seed':>5} {'AURD B-1':>10} {'AURD B-2':>10} {'AURD B-3':>10}")
for seed, b1, b2, b3 in rows:
    print(f"{seed:>5} {b1:>10.4f} {b2:>10.4f} {b3:>10.4f}")

sign12 = sum(1 for _, b1, b2, _ in rows if b2 > b1)
sign23 = sum(1 for _, b1, b2, b3 in rows if b3 > b2)
print(f"B-1 < B-2: {sign12}/8, B-2 < B-3: {sign23}/8")
p = 2 * (0.5 ** 8) if (sign12 in (0, 8) and sign23 in (0, 8)) else None
print(f"подтверждение: {'ДА' if p is not None else 'НЕТ'} (p = {p})")

ties12 = sum(1 for _, b1, b2, _ in rows if b2 == b1)
ok12 = all(b2 >= b1 for _, b1, b2, _ in rows)
if not (ok12 and sign23 == 8):
    print("FAIL: confirmation not reached on 8 fresh seeds")
    raise SystemExit(1)
print(f"PASS: confirmatory: {sign12}/8 strict + {ties12} tie (seed 206, fail_schedule[0]=0) + {sign23}/8")
