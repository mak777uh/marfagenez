"""Сверка H движка с точным -ln λ1(T) на крупном h (M=1000, N=8192).

Точное значение получено отдельно (exact_eig.py): λ1=9.973826978962357e-01,
H_точн=2.620733227080630e-03 при h=2.70805020110221/1000, gb=0.6, lscale=1.0.
Здесь гоняется настоящий движок (run_dq7Y_diag_pad2.rate_H_ck) на том же h.
Если расхождение ~1e-9 — движок считает ровно то, что должен, и разброс по h
на мелких сетках есть свойство дискретизации, а не дефект прибора.
"""
import math
import sys
import time

sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7Y')
from run_dq7Y_diag_pad2 import rate_H_ck  # noqa: E402

H_EXACT = 2.620733227080630e-03
h = 2.70805020110221 / 1000.0
print(f"движок на h={h:.15e}, ожидание H_точн={H_EXACT:.15e}", flush=True)

for tol in (1e-8, 1e-9):
    t0 = time.perf_counter()
    r = rate_H_ck(0.01, 0.6, 0.001, h, lscale=1.0, tol=tol, maxiter=2000000,
                  ckpath=None)
    H = r.get('H')
    rel = abs(H - H_EXACT) / H_EXACT if H else float('nan')
    print(f"tol={tol}: H={H!r} iters={r.get('iters')} за {time.perf_counter()-t0:.0f} с "
          f"| rel к точному = {rel:.3e}", flush=True)
    if rel < 1e-7:
        break
