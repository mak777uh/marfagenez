"""Гладкая ли точная H(h)? Точное -ln λ1(T) на нескольких сетках при gb=0.6.

Если точная H(h) гладкая, а движок на мелких h даёт разброс 1.3% — разброс численный
(накопление), и это дефект прибора. Если точная H(h) сама колеблется на ~1% —
колебание есть свойство дискретизации, и серия обязана это учитывать.
"""
import math
import sys
import time

import numpy as np

sys.path.insert(0, '/tmp/b')
from exact_eig import build, build_T  # noqa: E402

L = math.log(6.0) - math.log(0.4)
print(f"{'M':>6} {'h':>12} {'λ1':>22} {'H_точн':>22} {'отн. к предыдущему':>20}")
prev = None
for M_target in (500, 1000, 2000, 4000):
    h = L / M_target
    d = build(h)
    M = d["M"]
    T = build_T(d)
    t0 = time.perf_counter()
    lam = float(np.max(np.abs(np.linalg.eigvals(T))))
    H = -math.log(lam)
    rel = "" if prev is None else f"{(H/prev-1):+.3e}"
    print(f"{M:>6} {h:>12.4e} {lam:>22.16f} {H:>22.15e} {rel:>20}  ({time.perf_counter()-t0:.0f} с)",
          flush=True)
    prev = H
