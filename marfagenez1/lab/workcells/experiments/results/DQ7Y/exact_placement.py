"""exact_placement.py — эффект размещения ядра: форма или взаимодействие с маской?

Вопрос (цикл 958). IPL-размещение снимает h-осцилляцию, но даёт постоянный сдвиг ядра
−0.011…−0.024 %. Моменты (масса, среднее, дисперсия) его не объясняют: масса сохраняется точно,
дисперсия меняется знакопеременно. Осталось два кандидата:

  (а) ФОРМА ядра — сглаживание ступенек меняет геометрию хвостов при тех же первых моментах;
  (б) ОКНО/МАСКА — локальное изменение формы превращается в сдвиг λ1 через `P` и стенки Дирихле.

Как различаем:

  T1  «моменты достаточны?» — берём квантованное ядро и растягиваем его по индексу так, чтобы
      дисперсия совпала с IPL-ядром (среднее сохраняется по построению). Если λ1 при этом
      сдвигается к IPL-значению, дело в дисперсии; если остаётся на месте — дело в форме.
  T2  «это окно?» — повторяем сравнение квант/ipl при разных `lscale` (окно шире). Если
      относительный сдвиг падает как 1/lscale², он живёт в лапласианной части (маска/стенки);
      если остаётся того же порядка — эффект локальный, ядерный.

Точная алгебра, без итераций и GPU: `−ln λ1(P·C)`. Границы: M ≲ 4000, то есть сетки здесь
на 1–1.5 порядка грубее рабочих; прибор отвечает на вопрос о ПРИРОДЕ сдвига, не о величине на
рабочем h.

Usage:
    python3 exact_placement.py [gb] [M1,M2,...]
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7L/pipe')
from exact_eig import build, build_T  # noqa: E402
from theory_dq7j import law_moments, pmf_on_grid  # noqa: E402

L0 = math.log(6.0) - math.log(0.4)


def pmf_ipl(y, w, h, kmax):
    """Интерполяционное размещение (повторяет pmf_on_grid_ipl из пробы движка)."""
    xf = y / h
    k0 = np.floor(xf + 0.5).astype(np.int64)
    fr = xf - k0
    k1 = k0 + np.where(fr >= 0, 1, -1)
    pmf = np.zeros(2 * kmax + 1)
    for kk, ww in ((k0, 1.0 - np.abs(fr)), (k1, np.abs(fr))):
        keep = (np.abs(kk) <= kmax) & (np.abs(k0) <= kmax)
        np.add.at(pmf, kk[keep] + kmax, w[keep] * ww[keep])
    return pmf


def kernel_moments(kernel, h):
    n = len(kernel)
    k = (np.arange(n) - n // 2) * h
    m0 = kernel.sum()
    m1 = float((k * kernel).sum()) / m0
    m2 = float(((k - m1) ** 2 * kernel).sum()) / m0
    return m0, m1, m2


def rescale_variance(kernel, h, target_var):
    """Линейное растяжение ядра по индексу так, чтобы дисперсия стала target_var."""
    _, _, var = kernel_moments(kernel, h)
    if var <= 0:
        return kernel
    s = math.sqrt(target_var / var)
    n = len(kernel)
    k = np.arange(n) - n // 2
    k_new = k / s
    out = np.interp(np.arange(n) - n // 2, k_new, kernel, left=0.0, right=0.0)
    m0 = out.sum()
    return out / m0 * kernel.sum() if m0 > 0 else kernel


def h_of(kernel, d):
    dd = dict(d)
    dd["kernel"] = kernel
    T = build_T(dd)
    return -math.log(float(np.max(np.abs(np.linalg.eigvals(T)))))


def kernels_for(h, gb, lscale):
    B = 0.98 + gb
    kmax = int(round(1.5 / h))
    y2, w2, _, _ = law_moments(B, 0.001, 0.01)
    y1, w1, _, _ = law_moments(B, 0.0, 0.01)
    q2, _ = pmf_on_grid(y2, w2, h, kmax)
    q1, _ = pmf_on_grid(y1, w1, h, kmax)
    i2 = pmf_ipl(y2, w2, h, kmax)
    i1 = pmf_ipl(y1, w1, h, kmax)
    return np.convolve(q2, q1[::-1]), np.convolve(i2, i1[::-1])


def main() -> int:
    args = sys.argv[1:]
    gb = float(args[0]) if args else 0.6
    ms = tuple(int(x) for x in args[1].split(',')) if len(args) > 1 else (1000, 2000)
    print(f"gb={gb}: T1 — форма против моментов, T2 — форма против окна")
    print(f"{'M':>5} {'h':>11} {'H_квант':>21} {'H_ipl':>21} {'rel(ipl/квант)':>15} "
          f"{'H_квант_подмом':>21} {'rel(подмом/квант)':>18}")
    for M_target in ms:
        h = L0 / M_target
        d = build(h, gb=gb)
        t0 = time.perf_counter()
        kq, ki = kernels_for(h, gb, 1.0)
        assert len(kq) == len(d["kernel"]) == len(ki), (len(kq), len(d["kernel"]), len(ki))
        _, _, var_i = kernel_moments(ki, h)
        kq_match = rescale_variance(kq, h, var_i)
        H_q, H_i, H_m = h_of(kq, d), h_of(ki, d), h_of(kq_match, d)
        print(f"{d['M']:>5} {h:>11.4e} {H_q:>21.15e} {H_i:>21.15e} {H_i/H_q-1:>+15.3e} "
              f"{H_m:>21.15e} {H_m/H_q-1:>+18.3e}   ({time.perf_counter()-t0:.0f} с)", flush=True)

    print()
    print("T2: тот же относительный сдвиг при разных lscale (окно шире -> M больше)")
    print(f"{'lscale':>7} {'M':>6} {'H_квант':>21} {'H_ipl':>21} {'rel(ipl/квант)':>15}")
    # Шаг сетки ДЕРЖИМ постоянным: окно расширяется, значит M растёт (иначе в сравнение
    # подмешивается фазовая осцилляция по h, и вердикт про окно получить нельзя).
    for lscale in (1.0, 1.5, 2.0):
        h = L0 / ms[0]
        d = build(h, gb=gb, lscale=lscale)
        kq, ki = kernels_for(h, gb, lscale)
        if len(kq) != len(d["kernel"]):
            print(f"{lscale:>7} {d['M']:>6}  размеры ядра не совпали "
                  f"({len(kq)} vs {len(d['kernel'])}) — пропущено")
            continue
        H_q, H_i = h_of(kq, d), h_of(ki, d)
        print(f"{lscale:>7} {d['M']:>6} {H_q:>21.15e} {H_i:>21.15e} {H_i/H_q-1:>+15.3e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
