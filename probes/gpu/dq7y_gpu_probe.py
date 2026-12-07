#!/usr/bin/env python3
"""FP64-микробенчмарк ядра DQ7Y: numpy CPU против cupy GPU (cupy.random.normal API)."""
import time
import numpy as np


def reflect_cpu(x, b):
    period = 4.0 * b
    u = np.mod(x, period)
    return b - np.abs(u - 2.0 * b)


N = 2_097_152
STEPS = 30
B, MU, SIGMA = 1.58, 0.05, 0.4

rng = np.random.default_rng(42)
pop = rng.normal(0.0, 0.5, N)
t0 = time.time()
for _ in range(STEPS):
    pop = reflect_cpu(pop + MU + SIGMA * rng.normal(0.0, 1.0, N), B)
cpu = time.time() - t0
print(f"CPU numpy FP64: {cpu:.2f}s за {STEPS} шагов -> {STEPS / cpu:.1f} шаг/с")

try:
    import cupy as cp
    cp.random.seed(42)
    p = cp.asarray(pop)
    noise = cp.random.normal(0.0, 1.0, (STEPS, N), dtype=cp.float64)  # предгенерация шума
    cp.cuda.Stream.null.synchronize()
    t0 = time.time()
    for i in range(STEPS):
        p = B - cp.abs(cp.mod(p + MU + SIGMA * noise[i], 4.0 * B) - 2.0 * B)
    cp.cuda.Stream.null.synchronize()
    gpu = time.time() - t0
    print(f"GPU cupy FP64: {gpu:.2f}s за {STEPS} шагов -> {STEPS / gpu:.1f} шаг/с")
    print(f"ускорение: {cpu / gpu:.1f}x")
except Exception as e:  # noqa: BLE001
    print("GPU недоступен:", type(e).__name__, str(e)[:160])
