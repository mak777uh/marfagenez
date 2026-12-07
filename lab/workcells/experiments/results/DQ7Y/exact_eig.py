"""Проверка движка против ТОЧНОЙ линейной алгебры на крупном h.

Идея: итерация движка — это T = P·C, где C — циклическая свёртка с ядром kernel,
P — усечение к окну и обнуление вне его. Хур = -ln(λ1(T)) — то, что движок ищет
степенной итерацией. При крупном h матрица T маленькая (M ~ 1000), и λ1 берётся
точным решателем. Сравнение H_точн с H_движка отделяет «движок считает не то»
от «дискретизация сама по себе даёт такой разброс».

Шаг 1 — проверить, что собранная T действительно повторяет один шаг движка.
Шаг 2 — сравнить -ln λ1 с H движка на том же h.
"""
import math
import sys
import time

import numpy as np

sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7L/pipe')
sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7Y')
from theory_dq7j import law_moments, pmf_on_grid  # noqa: E402

L0 = math.log(6.0) - math.log(0.4)
CEN = 0.5 * (math.log(0.4) + math.log(6.0))


def build(h, gb=0.6, p=0.01, delta=0.001, umax=1.5, lscale=1.0):
    A_W, B_W = (math.log(0.4), math.log(6.0)) if abs(lscale - 1.0) < 1e-15 else \
               (CEN - 0.5 * L0 * lscale, CEN + 0.5 * L0 * lscale)
    B = 0.98 + gb
    kmax = int(round(umax / h))
    y2, w2, _, _ = law_moments(B, delta, p)
    y1, w1, _, _ = law_moments(B, 0.0, p)
    pmf2, _ = pmf_on_grid(y2, w2, h, kmax)
    pmf1, _ = pmf_on_grid(y1, w1, h, kmax)
    kernel = np.convolve(pmf2, pmf1[::-1])
    klen = len(kernel)
    X0 = 0.0
    j0 = int(math.floor((X0 - A_W) / h)); c0 = (X0 - A_W) - j0 * h
    M = int(math.floor((B_W - A_W - c0) / h)) + 1
    centers = A_W + c0 + np.arange(M) * h
    mask = (centers > A_W) & (centers < B_W)
    N = 1
    while N < M + klen + 4:
        N *= 2
    N *= 2  # DOUBLE-PAD — как в движке
    kpad = 2 * kmax
    kernN = np.zeros(N)
    kernN[(np.arange(klen) - 2 * kmax) % N] = kernel
    msk = np.zeros(M); msk[mask] = 1.0
    return dict(kernel=kernel, kernN=kernN, N=N, M=M, kpad=kpad, msk=msk, kmax=kmax, klen=klen)


def engine_step(x_full, KF, N, kpad, M, msk):
    s = np.fft.irfft(np.fft.rfft(x_full) * KF, N)
    out = np.zeros(N)
    out[kpad:kpad + M] = s[kpad:kpad + M] * msk
    return out


def build_T(d, gb=0.6):
    """T[i,j] = kernel[kpad + i - j + 2*kmax], проверяется численно ниже."""
    kernel, kpad, M, msk = d["kernel"], d["kpad"], d["M"], d["msk"]
    kmax = d["kmax"]
    T = np.zeros((M, M))
    for i in range(M):
        if msk[i] == 0.0:
            continue
        idx = 2 * kmax + i - np.arange(M)
        ok = (idx >= 0) & (idx < len(kernel))
        T[i, ok] = kernel[idx[ok]]
    return T


def main():
    h = 2.70805020110221 / 1000.0  # M ~ 1000, грубая сетка: матрица мелкая
    d = build(h)
    N, M, kpad, msk = d["N"], d["M"], d["kpad"], d["msk"]
    KF = np.fft.rfft(d["kernN"])
    print(f"h={h:.6e} M={M} klen={d['klen']} N={N} kmax={d['kmax']}", flush=True)

    T = build_T(d)
    # шаг 1: T против одного шага движка на случайном векторе
    rng = np.random.default_rng(0)
    x = np.zeros(N); x[kpad:kpad + M] = rng.normal(size=M)
    y_engine = engine_step(x, KF, N, kpad, M, msk)[kpad:kpad + M]
    y_T = T @ x[kpad:kpad + M]
    diff = float(np.max(np.abs(y_engine - y_T)))
    print(f"шаг 1: max|T@x - шаг движка| = {diff:.3e}  (масштаб |y| ~ {np.max(np.abs(y_T)):.3e})",
          flush=True)
    ok_step = diff <= 1e-10 * max(1.0, float(np.max(np.abs(y_T))))

    # шаг 2: точное λ1 против степенной итерации движка
    t0 = time.perf_counter()
    ev = np.linalg.eigvals(T)
    lam = float(np.max(np.abs(ev)))
    H_exact = -math.log(lam)
    print(f"шаг 2: λ1={lam:.15e}  H_точн=-ln λ1={H_exact:.15e}  (eig за {time.perf_counter()-t0:.1f} с)",
          flush=True)

    # степенная итерация той же T (как делает движок), 400k итераций
    v = rng.normal(size=M)
    t0 = time.perf_counter()
    prev = None
    for it in range(1, 400001):
        v2 = T @ v
        s = v2.sum()
        if s <= 0:
            print(f"степенная: mass vanished на it={it}", flush=True)
            break
        v = v2 / s
        if it % 1000 == 0:
            g = v2.sum() / 1.0
            if prev is not None:
                slope = -math.log(g / prev) / 1000.0
                if it % 100000 == 0:
                    print(f"   it={it}: H={slope:.15e}  rel к точному="
                          f"{abs(slope-H_exact)/H_exact:.2e}", flush=True)
            prev = g
    H_pi = slope
    print(f"степенная: H={H_pi:.15e}  rel к точному = {abs(H_pi-H_exact)/H_exact:.2e}"
          f"  ({time.perf_counter()-t0:.0f} с)", flush=True)

    print("\nИТОГ:", "ДВИЖОК СОГЛАСОВАН С ТОЧНОЙ АЛГЕБРОЙ"
          if ok_step and abs(H_pi - H_exact) / H_exact < 1e-6
          else "РАСХОЖДЕНИЕ — разбирать", flush=True)
    return 0 if (ok_step and abs(H_pi - H_exact) / H_exact < 1e-6) else 1


if __name__ == '__main__':
    sys.exit(main())
