#!/usr/bin/env python3
# Verification for docs/FORMULA-REDUNDANCY-HAZARD.md (Q-021).
# m modules, k_eff required; each working module fails at rate lam/step;
# death = (m-k_eff+1)-th failure; pure-death chain (hypoexponential).
import numpy as np

def S_32(t, lam):
    a, b = 3*lam, 2*lam
    return (a*np.exp(-b*t) - b*np.exp(-a*t))/(a-b)

def mu_32(t, lam):
    a, b = 3*lam, 2*lam
    s = S_32(t, lam)
    return a*b*(np.exp(-b*t) - np.exp(-a*t))/(a-b)/s

def S_ctmc(t, m, k, lam):
    r = m - k
    from scipy.linalg import expm
    Q = np.zeros((r+1, r+1))
    for j in range(r+1):
        rate = (m-j)*lam
        Q[j, j] = -rate
        if j+1 <= r:
            Q[j, j+1] = rate
    return float(expm(Q.T*t)[:, 0].sum())

def mc_death_times(m, k, lam, n=200000, seed=7):
    rng = np.random.default_rng(seed)
    r = m - k + 1
    t = np.zeros(n)
    for j in range(r):
        t = t + rng.exponential(1.0/((m-j)*lam), n)
    return t

def mc_timevarying(m, k, lam0, gamma, n=80000, seed=11):
    rng = np.random.default_rng(seed)
    r = m - k + 1
    t = np.zeros(n)
    for j in range(r):
        nw = m - j
        E = rng.exponential(1.0, n)
        if abs(gamma) < 1e-12:
            t = t + E/(nw*lam0)
        else:
            val = np.exp(gamma*t) + gamma*E/(nw*lam0)
            t = t + (np.log(val) - gamma*t)/gamma
    return t

def gompertz_slope(T):
    T = T[np.isfinite(T)]
    grid = np.linspace(np.percentile(T, 2), np.percentile(T, 98), 80)
    S = np.array([(T > t).mean() for t in grid])
    mu = -np.gradient(np.log(np.maximum(S, 1e-12)), grid)
    ok = (S > 2e-3) & (mu > 0) & np.isfinite(mu)
    tt, lmu = grid[ok], np.log(mu[ok])
    mid = (tt > np.percentile(tt, 25)) & (tt < np.percentile(tt, 75))
    b, a = np.polyfit(tt[mid], lmu[mid], 1)
    return b

lam = 0.02
for t in [10.0, 100.0, 400.0]:
    d = abs(S_32(t, lam) - S_ctmc(t, 3, 2, lam))
    assert d < 1e-12, d
print("closed form == CTMC: OK")

T = mc_death_times(3, 2, lam)
grid = np.linspace(1, 600, 60)
S_emp = np.array([(T > t).mean() for t in grid])
S_th = np.array([S_32(t, lam) for t in grid])
err = np.abs(S_emp - S_th).max()
print(f"MC max|S_emp - S_th| = {err:.2e}")
assert err < 2e-3
print(f"mean life emp={T.mean():.2f} theory={1/(3*lam)+1/(2*lam):.2f}")

s0 = gompertz_slope(mc_timevarying(3, 2, lam, 0.0))
s1 = gompertz_slope(mc_timevarying(3, 2, lam, 0.002))
s2 = gompertz_slope(mc_timevarying(3, 2, lam, 0.005))
print(f"ln mu slope: gamma=0 -> {s0:.5f}; 0.002 -> {s1:.5f}; 0.005 -> {s2:.5f}")
assert s2 > 2*s0
print("ALL CHECKS PASS")
