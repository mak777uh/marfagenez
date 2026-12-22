"""D-Q9: MDE и требуемое N для confirmatory-фазы (§13.7 п.4).

Парная дисперсия берётся из стохастического пилота (8 seed, тот же
модельный код, что в checks/dq9_stochastic_pilot.py). MDE — минимальный
эффект, обнаруживаемый при N с мощностью 0.9; N — размер выборки для
обнаружения зарегистрированной высоты ступени.
"""
from __future__ import annotations
import random, math

M, K = 3, 2
R0, DT, T = 0.75, 0.1, 100
D, Q0 = 0.3, 0.4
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

diffs = []
for seed in SEEDS:
    rng = random.Random(seed)
    sched = fail_schedule(rng)
    b1 = run_arm([True]*3, sched)
    b2 = run_arm([False, True, True], sched)
    diffs.append(b2 - b1)

n_pilot = len(diffs)
d_bar = sum(diffs) / n_pilot
var_d = sum((x - d_bar) ** 2 for x in diffs) / (n_pilot - 1)
sd = math.sqrt(var_d)
dz = d_bar / sd

# z-квантили: z_.975 = 1.959964, z_.90 = 1.281552
z_a, z_b = 1.959964, 1.281552
n_needed = ((z_a + z_b) / dz) ** 2
mde_at_8 = (z_a + z_b) * sd / math.sqrt(n_pilot)
mde_at_n = (z_a + z_b) * sd / math.sqrt(math.ceil(n_needed))

print(f"парные разности AURD(B-2) - AURD(B-1): {["%.4f" % x for x in diffs]}")
print(f"d_bar = {d_bar:.4f}, sigma_d = {sd:.4f}, Cohen dz = {dz:.3f}")
print(f"пилот N=8: MDE = {mde_at_8:.4f}")
print(f"confirmatory: N = {math.ceil(n_needed)} (мощность 0.9, альфа 0.05), MDE там = {mde_at_n:.4f}")

if not (n_needed <= 8):
    print("FAIL: confirmatory N exceeds 8 seeds budget")
    raise SystemExit(1)
print("PASS: mde — 8 seeds enough for confirmatory")
