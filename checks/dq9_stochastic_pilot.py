"""D-Q9 стохастический пилот (exploratory, §13.7 п.3): 8 парных seed.

Модель: m=3 модуля, k=2; r_0=R0/M на модуль; повреждение D=0.3/шаг;
отказ модуля — поглощающий (p_fail=0.02/шаг). Пары по seed: одинаковый
график отказов в плечах B-1/B-2/B-3. Исход — AURD на окне T=100.
Парный знаковый тест: B-1 < B-2 < B-3 по AURD.
"""
from __future__ import annotations
import random

M, K = 3, 2
R0, DT, T = 0.75, 0.1, 100
D = 0.3
Q0 = 0.4
P_FAIL = 0.02
SEEDS = list(range(101, 109))


def run_arm(alive0, fail_steps):
    f, aurd = Q0, 0.0
    for t in range(T):
        n = sum(1 for j in range(M)
                if alive0[j] and (fail_steps[j] is None or t < fail_steps[j]))
        R = (R0 / M) * n
        f = max(0.0, min(1.0, f + (R - D) * (1 - f) * DT))
        aurd += (1 - f) * DT
    return aurd / (T * DT)


rows = []
for seed in SEEDS:
    rng = random.Random(seed)
    sched = fail_schedule(rng) if False else None
    # генерируем ОДИН график отказов на seed: слоты 1..3
    sched = []
    for _ in range(M):
        step = None
        t = 0
        while step is None and t < T:
            if rng.random() < P_FAIL:
                step = t
            t += 1
        sched.append(step)
    b1 = run_arm([True, True, True], sched)
    b2 = run_arm([False, True, True], sched)   # B-2: 1 KO интервенцией
    b3 = run_arm([False, False, True], sched)  # B-3: 2 KO
    rows.append((seed, b1, b2, b3))

print(f"{'seed':>5} {'AURD B-1':>10} {'AURD B-2':>10} {'AURD B-3':>10}")
for seed, b1, b2, b3 in rows:
    print(f"{seed:>5} {b1:>10.4f} {b2:>10.4f} {b3:>10.4f}")

sign12 = sum(1 for _, b1, b2, _ in rows if b2 > b1)
sign23 = sum(1 for _, b1, b2, b3 in rows if b3 > b2)
p12 = 2 * (0.5 ** 8) if sign12 in (0, 8) else None
p23 = 2 * (0.5 ** 8) if sign23 in (0, 8) else None
print(f"\nB-1 < B-2 в {sign12}/8 seed (парный знак, p={p12})")
print(f"B-2 < B-3 в {sign23}/8 seed (парный знак, p={p23})")

if p12 is None or p23 is None:
    print("FAIL: sign test not unanimous on 8 seeds")
    raise SystemExit(1)
print("PASS: pilot sign test unanimous 8/8 + 8/8")
