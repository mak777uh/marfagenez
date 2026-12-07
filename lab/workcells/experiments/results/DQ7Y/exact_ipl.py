"""exact_ipl.py — сдвиг IPL-размещения ядра в ТОЧНОЙ алгебре, без движка и без итераций.

Вопрос, на который отвечает прибор (цикл 952): IPL-размещение pmf убирает h-разброс
(1.43 % -> 0.0014 %), но систематически уводит c на -0.017 %. Это свойство ЯДРА
(форма/хвосты) или канала движка (как он применяет ядро и считает H)?

Метод: собрать T = P·C ровно так, как это делает exact_eig.py, но с двумя разными
ядрами — квантованным `round(y/h)` (как в официальном движке) и интерполяционным
(масса узла делится между двумя ближайшими узлами решётки). Затем взять -ln λ1(T)
точным решателем. Никакой степенной итерации, никакого GPU, никакого fp-шума:
разница между двумя -ln λ1 — это чистый эффект размещения ядра.

Границы применимости: точный решатель ограничен M ≲ 4000 (h >= ~6.8e-4), то есть
сетки здесь в 10x грубее рабочих. Прибор отвечает на вопрос о ПРИРОДЕ сдвига
(ядро или канал), а не измеряет его на рабочих h — это делает движок.

Usage:
    python3 exact_ipl.py [gb] [M1,M2,...]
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


def pmf_ipl(y, w, h, kmax):
    """Интерполяционное размещение: масса узла делится между k0 и соседом в сторону y.

    Среднее ядра сохраняется точно (round-расщепление симметрично относительно y -> -y).
    Реализация повторяет `pmf_on_grid_ipl` из run_dq7Y_gpu_ipl.py — иначе сравнивались бы
    не те ядра.
    """
    xf = y / h
    k0 = np.floor(xf + 0.5).astype(np.int64)
    fr = xf - k0
    k1 = k0 + np.where(fr >= 0, 1, -1)
    pmf = np.zeros(2 * kmax + 1)
    placed = 0.0
    for kk, ww in ((k0, 1.0 - np.abs(fr)), (k1, np.abs(fr))):
        keep = (np.abs(kk) <= kmax) & (np.abs(k0) <= kmax)
        np.add.at(pmf, kk[keep] + kmax, w[keep] * ww[keep])
        placed += float((w[keep] * ww[keep]).sum())
    return pmf, placed


def kernels(h, gb, p=0.01, delta=0.001, umax=1.5):
    B = 0.98 + gb
    kmax = int(round(umax / h))
    y2, w2, _, _ = law_moments(B, delta, p)
    y1, w1, _, _ = law_moments(B, 0.0, p)
    q2, _ = pmf_on_grid(y2, w2, h, kmax)
    q1, _ = pmf_on_grid(y1, w1, h, kmax)
    i2, _ = pmf_ipl(y2, w2, h, kmax)
    i1, _ = pmf_ipl(y1, w1, h, kmax)
    return np.convolve(q2, q1[::-1]), np.convolve(i2, i1[::-1]), kmax


def h_of(kernelT, d):
    T = build_T(d)
    return -math.log(float(np.max(np.abs(np.linalg.eigvals(T)))))


def main() -> int:
    args = sys.argv[1:]
    gb = float(args[0]) if args else 0.6
    ms = tuple(int(x) for x in args[1].split(',')) if len(args) > 1 else (500, 1000, 2000)
    L = math.log(6.0) - math.log(0.4)
    print(f"gb={gb}: точная -ln λ1(T) с квантованным и с IPL-ядром (низкая цена, M ≲ 4000)")
    print(f"{'M':>6} {'h':>11} {'H_квант':>22} {'H_ipl':>22} {'rel(ipl/квант-1)':>18}")
    for M_target in ms:
        h = L / M_target
        d = build(h, gb=gb)
        kq, ki, _ = kernels(h, gb)
        assert len(kq) == len(d["kernel"]) == len(ki), (len(kq), len(d["kernel"]), len(ki))
        t0 = time.perf_counter()
        dq = dict(d); dq["kernel"] = kq
        di = dict(d); di["kernel"] = ki
        Hq, Hi = h_of(kq, dq), h_of(ki, di)
        print(f"{d['M']:>6} {h:>11.4e} {Hq:>22.15e} {Hi:>22.15e} {(Hi/Hq-1):>+18.3e}"
              f"   ({time.perf_counter()-t0:.0f} с)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
