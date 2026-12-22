# dmu_coeff.py — наряд DMU-COEFF: один ли коэффициент beta связывает сдвиг c со смещением ядра.
# Конвенция родителя: dmu = mu(размещение) - mu(round); dmu(round)=0, dmu(ipl) убирает квантование.
#   (a) по ядру: dmu_a = mean(ядро размещения) - mean(ядро round), вес = веса атомов
#   (c) юнит-контроль: dmu(round)=0 точно; dmu(ipl) = -(mu_round - mu_exact)
# Профиль: ядро трансляционно-инвариантно (одно на все x), поэтому rho-вес не зависит
# от атома и сокращается — тождество dmu_b = dmu_a проверяем числом на чекпойнтах.
import json, os, sys
import numpy as np
from scipy.signal import fftconvolve

sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7L/pipe')
from theory_dq7j import law_moments, pmf_on_grid

OUT = '/root/exper-work/dq7Y-dmu/dmu_coeff.json'


def build_kernels(gb, h, p=0.01, delta=0.001):
    B = 0.98 + gb
    kmax = int(round(1.5 / h))
    y2, w2, mu2, var2 = law_moments(B, delta, p)
    y1, w1, mu1, var1 = law_moments(B, 0.0, p)
    mu_ex = mu2 - mu1
    pmf2r, _ = pmf_on_grid(y2, w2, h, kmax)
    pmf1r, _ = pmf_on_grid(y1, w1, h, kmax)
    kr = fftconvolve(pmf2r, pmf1r[::-1])

    def ipl(y, w):
        xf = y / h
        k0 = np.floor(xf + 0.5).astype(np.int64)
        fr = xf - k0
        k1 = k0 + np.where(fr >= 0, 1, -1)
        pmf = np.zeros(2 * kmax + 1)
        for kk, ww in ((k0, 1.0 - np.abs(fr)), (k1, np.abs(fr))):
            keep = np.abs(kk) <= kmax
            np.add.at(pmf, kk[keep] + kmax, w[keep] * ww[keep])
        return pmf

    ki = fftconvolve(ipl(y2, w2), ipl(y1, w1)[::-1])
    return dict(kmax=kmax, kr=kr, ki=ki, mu_ex=mu_ex, h=h)


def mean_of(kernel, kmax, h):
    c = np.arange(len(kernel)) - 2 * kmax
    return float((kernel * c).sum()) * h


def main():
    LAM = '/root/exper-work/dq7Y-lam'
    PLA = '/root/exper-work/dq7Y-placement'
    cfgs = [
        (0.6, 3.125e-5, LAM + '/ckgpu_gb060_L1.0_h3.125e-05_lam0.0.npz'),
        (0.4, 3.125e-5, LAM + '/ckgpu_gb040_L1.0_h3.125e-05_lam0.0.npz'),
        (0.8, 3.125e-5, LAM + '/ckgpu_gb080_L1.0_h3.125e-05_lam0.0.npz'),
        (0.6, 6.25e-5, None),
        (0.6, 1.5625e-5, PLA + '/ckgpu_gb060_L1.0_h1.563e-05_mipl.npz'),
        (0.4, 6.25e-5, LAM + '/ckgpu_gb040_L1.0_h6.250e-05_lam0.0.npz'),
        (0.8, 6.25e-5, LAM + '/ckgpu_gb080_L1.0_h6.250e-05_lam0.0.npz'),
    ]
    res = []
    for gb, h, ck in cfgs:
        d = build_kernels(gb, h)
        mu_r = mean_of(d['kr'], d['kmax'], d['h'])
        mu_i = mean_of(d['ki'], d['kmax'], d['h'])
        row = dict(
            gb=gb, h=h,
            mu_ex=d['mu_ex'], mu_round=mu_r, mu_ipl=mu_i,
            dmu_round_vs_exact=mu_r - d['mu_ex'],
            dmu_ipl_vs_exact=mu_i - d['mu_ex'],
            dmu_ipl_minus_round=mu_i - mu_r,
            has_profile=bool(ck and os.path.exists(ck)),
        )
        if ck and os.path.exists(ck):
            z = np.load(ck)
            st = z['state']
            row['profile_mass'] = float(st.sum())
            row['profile_len'] = int(len(st))
        res.append(row)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w') as f:
        json.dump(res, f, indent=1)
    for r in res:
        print('gb=%.1f h=%.4e' % (r['gb'], r['h']))
        print('  mu_ex    = %.12e' % r['mu_ex'])
        print('  mu_round = %.12e  (round-ядро от exact: %+.3e)' % (r['mu_round'], r['dmu_round_vs_exact']))
        print('  mu_ipl   = %.12e  (ipl от exact: %+.3e — юнит: ~0)' % (r['mu_ipl'], r['dmu_ipl_vs_exact']))
        print('  dmu = mu_ipl - mu_round = %+.6e' % r['dmu_ipl_minus_round'])
    print('saved ->', OUT)


main()
