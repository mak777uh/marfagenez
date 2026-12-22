# dq7v.py — пол решателя floor(Pe,N) для чебышёвской коллокации DQ7.
# Задача на собственные значения: D*phi'' + mu*phi' + lam*phi = 0,
# phi(A)=phi(B)=0 на [ln0.4, ln6]. Точная lambda_1 известна аналитически:
#   lambda_1 = D/L^2 * (pi^2 + Pe^2),  Pe = mu*L/(2D).
# Пол = |lambda_num - lambda_exact|/lambda_exact (относительная ошибка).
# Параметры: D = var_eff(0.4)/2 (recon_2166, GH-320), L = ln(15).
# Ось Pe задаётся му = 2*D*Pe/L (градиент поля/дрейф).
import json, math, os, sys, time
import numpy as np
from scipy.linalg import eig, solve, lstsq

PIPE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(PIPE, "dq7v_points.jsonl")
RECON = "/root/marfagenez/lab/workcells/experiments/results/DQ7P/recon_2166.json"
P = 0.01
A_W = math.log(0.4); B_W = math.log(6.0)
L0 = B_W - A_W
GB = 0.4
PES = [10.0, 25.0, 50.0, 75.0, 100.0]
NS = [32, 64, 128]
NS_SHAM = 256          # для specific-контроля (усечение при Pe=10)

def cheb(N, a, b):
    j = np.arange(N + 1)
    x = np.cos(np.pi * j / N)
    c = np.concatenate(([2.0], np.ones(N - 1), [2.0])) * (-1.0) ** j
    X = np.tile(x, (N + 1, 1))
    dX = X.T - X
    Dm = np.outer(c, 1.0 / c) / (dX + np.eye(N + 1))
    Dm = Dm - np.diag(Dm.sum(axis=1))
    xm, xr = 0.5 * (a + b), 0.5 * (b - a)
    xg = xm + xr * x
    D1 = Dm / xr
    return xg, D1, D1 @ D1

def lam_exact(Dif, Pe, L):
    return Dif / L**2 * (math.pi**2 + Pe**2)

def mu_of_pe(Dif, Pe, L):
    return 2.0 * Dif * Pe / L

def lambda1_cheb(Dif, mu, a, b, N):
    _, D1, D2 = cheb(N, a, b)
    ii = np.arange(1, N)
    M = Dif * D2[np.ix_(ii, ii)] + mu * D1[np.ix_(ii, ii)]
    w = eig(M, right=False, check_finite=False)
    lam_all = -w
    # principal candidate = smallest Re(lam)>0 among ALL eigenvalues.
    # Complex pairs are NOT discarded: a complex principal eigenvalue means the
    # collocation does not resolve lambda_1 -> cell is NOT-MEASURED (design
    # exclusion_rules). floor is computed only when |Im/Re| <= 1e-8.
    cand = lam_all[np.isfinite(lam_all.real) & (lam_all.real > 0)]
    if cand.size == 0:
        return None, None, None, False, float(np.linalg.cond(M))
    k = int(np.argmin(cand.real))
    wstar = cand[k]
    imr = float(abs(wstar.imag) / max(abs(wstar.real), 1e-300))
    measured = bool(imr <= 1e-8)
    return float(wstar.real), float(wstar.imag), imr, measured, float(np.linalg.cond(M))

def manufactured_err(Dif, mu, a, b, N, bc="dirichlet"):
    """BVP: D*phi'' + mu*phi' = g manufactured solution.
    dirichlet: phi* = sin(pi*(x-a)/L), phi*(a)=phi*(b)=0.
    neumann:   phi* = cos(pi*(x-a)/L), phi*'(a)=phi*'(b)=0 (совместимо с Neumann).
    g = D*phi*'' + mu*phi*' аналитически. Относительная ошибка в max-норме
    (для neumann — с вычитанием произвольной константы)."""
    L = b - a
    xg, D1, D2 = cheb(N, a, b)
    k = math.pi / L
    if bc == "dirichlet":
        phi_star = np.sin(k * (xg - a))
        phi_p = k * np.cos(k * (xg - a))
        phi_pp = -k * k * np.sin(k * (xg - a))
    else:
        phi_star = np.cos(k * (xg - a))
        phi_p = -k * np.sin(k * (xg - a))
        phi_pp = -k * k * np.cos(k * (xg - a))
    g = Dif * phi_pp + mu * phi_p
    ii = np.arange(1, N)
    M = Dif * D2[np.ix_(ii, ii)] + mu * D1[np.ix_(ii, ii)]
    if bc == "dirichlet":
        phi = np.zeros(N + 1)
        phi[ii] = solve(M, g[ii].copy(), check_finite=False)
        diff = phi - phi_star
    else:
        M2 = (Dif * D2 + mu * D1).copy()
        M2[0, :] = D1[0, :]; M2[-1, :] = D1[-1, :]
        rhs2 = g.copy(); rhs2[0] = 0.0; rhs2[-1] = 0.0
        # совместная, но вырожденная система (нулевое собственное значение = const):
        # lstsq даёт решение минимальной нормы, константа вычитается ниже
        phi = lstsq(M2, rhs2, cond=None)[0]
        diff = phi - phi_star
        diff = diff - np.mean(diff)   # Neumann: решение определено с точностью до константы
    return float(np.max(np.abs(diff)) / np.max(np.abs(phi_star)))

def emit(rec):
    rec["ts"] = time.strftime("%H:%M:%S")
    rec["engine"] = "dq7v3"
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n"); f.flush()
    print(json.dumps(rec), flush=True)

def main():
    recon = json.load(open(RECON))
    var = recon[str(GB)]["var_eff"]
    Dif = var / 2.0
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("grid", "all"):
        for Pe in PES:
            mu = mu_of_pe(Dif, Pe, L0)
            lex = lam_exact(Dif, Pe, L0)
            for N in NS:
                lam_re, lam_im, imr, measured, kap = lambda1_cheb(Dif, mu, A_W, B_W, N)
                if measured and lam_re is not None:
                    fr = abs(lam_re - lex) / lex
                    fa = abs(lam_re - lex)
                    fc = P * P * fa
                else:
                    fr = fa = fc = None
                emit(dict(kind="floor", Pe=Pe, N=N, mu=mu,
                          lambda_re=lam_re, lambda_im=lam_im,
                          lambda_exact=lex, floor_rel=fr,
                          floor_abs=fa, floor_c=fc,
                          im_over_re=imr, measured=measured, cond_M=kap))
    if mode in ("manuf", "all"):
        for Pe in PES:
            mu = mu_of_pe(Dif, Pe, L0)
            for N in NS:
                err = manufactured_err(Dif, mu, A_W, B_W, N, "dirichlet")
                emit(dict(kind="manuf", Pe=Pe, N=N, mu=mu, err_rel=err))
    if mode in ("sham", "all"):
        for Pe in PES:
            mu = mu_of_pe(Dif, Pe, L0)
            e_d = manufactured_err(Dif, mu, A_W, B_W, 64, "dirichlet")
            e_n = manufactured_err(Dif, mu, A_W, B_W, 64, "neumann")
            emit(dict(kind="sham", Pe=Pe, N=64, err_dirichlet=e_d, err_neumann=e_n,
                      ratio=max(e_d, e_n) / max(min(e_d, e_n), 1e-300)))
    if mode in ("specific", "all"):
        # усечение на малом Pe: N=8->16->32->64 (N>=32 уже в rounding-floor)
        Pe = 10.0
        mu = mu_of_pe(Dif, Pe, L0)
        lex = lam_exact(Dif, Pe, L0)
        errs = {}
        for N in (8, 16, 32, 64):
            lam_re, lam_im, imr, measured, kap = lambda1_cheb(Dif, mu, A_W, B_W, N)
            errs[N] = (abs(lam_re - lex) / lex) if (measured and lam_re is not None) else None
        def _ratio(a, b):
            return (a / b) if (a is not None and b is not None and b > 0) else None
        emit(dict(kind="specific", Pe=Pe, errs=errs,
                  ratio_8_16=_ratio(errs[8], errs[16]),
                  ratio_16_32=_ratio(errs[16], errs[32]),
                  ratio_32_64=_ratio(errs[32], errs[64])))
    if mode in ("silent", "all"):
        Pe, N = 50.0, 64
        mu = mu_of_pe(Dif, Pe, L0)
        lam_re, lam_im, imr, measured, kap = lambda1_cheb(Dif, mu, A_W, B_W, N)
        le = lam_exact(Dif, Pe, L0)
        fr = (abs(lam_re - le) / le) if (measured and lam_re is not None) else None
        emit(dict(kind="silent", Pe=Pe, N=N, lambda_re=lam_re, lambda_im=lam_im,
                  floor_rel=fr, measured=measured))
    print("DONE", mode, flush=True)

if __name__ == "__main__":
    main()
