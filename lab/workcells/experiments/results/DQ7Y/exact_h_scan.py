"""Гладкая ли точная H(h)? Точное -ln λ1(T) на нескольких сетках.

Usage: python3 exact_h_scan.py [gb] [M1,M2,...]   (по умолчанию gb=0.6, M=500,1000,2000,4000)

Если точная H(h) гладкая, а движок на мелких h даёт разброс 1.3% — разброс численный
(накопление), и это дефект прибора. Если точная H(h) сама колеблется на ~1% —
колебание есть свойство дискретизации, и серия обязана это учитывать.
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exact_eig import build, build_T  # noqa: E402

L = math.log(6.0) - math.log(0.4)
args = sys.argv[1:]
gb = float(args[0]) if args else 0.6
ms = tuple(int(x) for x in args[1].split(',')) if len(args) > 1 else (500, 1000, 2000, 4000)
print(f"gb={gb} (эталон c_eig берётся из predictions_dq7Y.json отдельно)")
print(f"{'M':>6} {'h':>12} {'λ1':>22} {'H_точн':>22} {'отн. к предыдущему':>20}")
prev = None
for M_target in ms:
    h = L / M_target
    d = build(h, gb=gb)
    M = d["M"]
    T = build_T(d, gb=gb)
    t0 = time.perf_counter()
    lam = float(np.max(np.abs(np.linalg.eigvals(T))))
    H = -math.log(lam)
    rel = "" if prev is None else f"{(H/prev-1):+.3e}"
    print(f"{M:>6} {h:>12.4e} {lam:>22.16f} {H:>22.15e} {rel:>20}  ({time.perf_counter()-t0:.0f} с)",
          flush=True)
    prev = H
