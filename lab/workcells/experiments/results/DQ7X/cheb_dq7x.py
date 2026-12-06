# cheb_dq7x.py — независимый метод для EXP-2026-4115 (DQ7X).
# Чебышёв-коллокация собственной задачи убитого BM с дрейфом:
#   D*phi'' + mu*phi' + lam*phi = 0,  phi(A)=phi(B)=0
# D = var_eff/2, mu = mu_eff (пошаговые моменты GH-320, D-Q7P recon_2166).
# Спектральный предел c(h) серии D-Q7: c = p^2 * lambda_1, где
# lambda_1 = mu^2/(4D) + D*(pi/L)^2 (Medium.bm_principality).
# Отличие от серии: НЕ временная FFT-итерация и НЕ h->0 экстраполяция,
# а глобальная спектральная дискретизация ОДНОЙ краевой задачи.
import json, math, os, sys, time
import numpy as np
from scipy.linalg import eig

PIPE = os.path.dirname(os.path.abspath(__file__))
RECON = "/root/marfagenez/lab/workcells/experiments/results/DQ7P/recon_2166.json"
OUT = os.path.join(PIPE, "dq7x_points.jsonl")
P = 0.01
A_W = math.log(0.4); B_W = math.log(6.0)
L0 = B_W - A_W

def cheb(N, a, b):
    """Trefethen cheb: узлы Лобатто и матрицы D1,D2 на [a,b]."""
    j = np.arange(N + 1)
    x = np.cos(np.pi * j / N)                    # [1,...,-1]
    c = np.concatenate(([2.0], np.ones(N - 1), [2.0])) * (-1.0) ** j
    X = np.tile(x, (N + 1, 1))
    dX = X - X.T
    D = np.outer(c, 1.0 / c) / (dX + np.eye(N + 1))
    D = D - np.diag(D.sum(axis=1))
    xm, xr = 0.5 * (a + b), 0.5 * (b - a)
    xg = xm + xr * x
    D1 = D / xr
    return xg, D1, D1 @ D1

def lambda1_cheb(Dif, mu, a, b, N):
    """Наименьшее собственное значение lam>0 задачи Dif*phi''+mu*phi'+lam*phi=0.
    Возвращает (lam1, im_over_re) — lam1 и |Im/Re| выбранного собственного значения."""
    _, D1, D2 = cheb(N, a, b)
    ii = np.arange(1, N)                          # внутренние узлы 1..N-1
    M = Dif * D2[np.ix_(ii, ii)] + mu * D1[np.ix_(ii, ii)]
    w = eig(M, right=False, check_finite=False)
    lam_all = -w                                   # lam = -w
    ok = np.isfinite(lam_all.real) & (lam_all.real > 0)
    cand = lam_all[ok]
    # principal = наименьшее lam>0
    k = int(np.argmin(cand.real))
    wstar = cand[k]
    lam1 = float(wstar.real)
    im_over_re = float(abs(wstar.imag) / abs(wstar.real)) if wstar.real != 0 else float("inf")
    return lam1, im_over_re

def c_eig_formula(gb, lscale=1.0, recon=None):
    r = recon[str(gb)]
    mu, var = r["mu_eff"], r["var_eff"]
    D = var / 2.0
    L = L0 * lscale
    lam1 = mu * mu / (4.0 * D) + D * (math.pi / L) ** 2
    return P * P * lam1, mu, var, D, L

def emit(rec):
    rec["ts"] = time.strftime("%H:%M:%S")
    rec["engine"] = "cheb_dq7x1"
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n"); f.flush()
    print(json.dumps(rec), flush=True)

def main():
    recon = json.load(open(RECON))
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    N = int(sys.argv[2]) if len(sys.argv) > 2 else 64
    if mode in ("points", "all"):
        for gb in (0.2, 0.4, 0.8):
            c_an, mu, var, D, L = c_eig_formula(gb, 1.0, recon)
            lam, imr = lambda1_cheb(D, mu, A_W, B_W, N)
            c_in = P * P * lam
            emit(dict(kind="point", gb=gb, N=N, lam1=lam, c_indep=c_in,
                      c_eig=c_an, rel_dev=(c_in - c_an) / c_an, im_over_re=imr,
                      mu=mu, var=var, D=D, L=L))
    if mode in ("sham", "all"):
        for gb in (0.2, 0.4, 0.8):
            _, mu, var, D, L = c_eig_formula(gb, 1.0, recon)
            l1, imr1 = lambda1_cheb(D, mu, A_W, B_W, N)
            l2, imr2 = lambda1_cheb(D, mu, A_W, B_W, 2 * N)
            emit(dict(kind="sham", gb=gb, N=N, N2=2 * N,
                      lam_N=l1, lam_2N=l2, im_over_re=max(imr1, imr2),
                      rel_diff=abs(l2 - l1) / l2))
    if mode in ("fires", "all"):
        for gb in (0.4,):
            _, mu, var, D, L = c_eig_formula(gb, 1.0, recon)
            lam, imr = lambda1_cheb(D, 0.0, A_W, B_W, N)
            lam_an = D * (math.pi / L) ** 2
            emit(dict(kind="fires", gb=gb, N=N, lam1=lam,
                      lam_analytic=lam_an, rel_dev=(lam - lam_an) / lam_an, im_over_re=imr,
                      note="mu=0: обязано D*pi^2/L^2"))
    if mode in ("specific", "all"):
        gb = 0.4
        _, mu, var, D, L = c_eig_formula(gb, 1.0, recon)
        cstar = 0.5 * (A_W + B_W)
        for ls in (0.5, 2.0):
            a2, b2 = cstar - 0.5 * L * ls, cstar + 0.5 * L * ls
            lam, imr = lambda1_cheb(D, mu, a2, b2, N)
            c_in = P * P * lam
            c_an, *_ = c_eig_formula(gb, ls, recon)
            emit(dict(kind="specific", gb=gb, lscale=ls, N=N,
                      c_indep=c_in, c_eig=c_an, rel_dev=(c_in - c_an) / c_an, im_over_re=imr))
    print("DONE", mode, "N=", N, flush=True)

if __name__ == "__main__":
    main()
