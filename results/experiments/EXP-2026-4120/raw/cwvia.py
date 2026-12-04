#!/usr/bin/env python3
"""cwvia.py — EXP-2026-4120 (CWVIA): viability kernel of reduced (E,q) model.

Model (frozen in EXP-CWVIA-F1 / predictions_cwvia.json):
  dE/dt = alpha*q - m - gamma*rho*E*q
  dq/dt = rho*E*q - w          (clamped <=0 at q>=1)
Viable = trajectory stays in K={(E,q): E>=0, 0<=q<=1} for T=max(2000,10*tau)
time units, explicit Euler dt=0.02.

Implementation: live-cell compaction — dead cells are removed each step, so the
integrated set shrinks to the viable core; first exit from K = non-viable.
"""
import json, math, time, hashlib
import numpy as np

ALPHA, M, W, GAM, DT = 1.0, 0.4, 0.25, 0.6, 0.02
E_LO, E_HI, Q_LO, Q_HI = 0.0, 2.0, 0.0, 1.0
OUT = "/root/marfagenez/lab/workcells/experiments/results/CWVIA/cwvia_results.json"

def tau_rho(rho):
    """Relaxation time at interior fixed point q*=(m+gamma*w)/alpha, E*=w/(rho*q*)."""
    if rho <= 0:
        return None
    q = (M + GAM * W) / ALPHA
    E = W / (rho * q)
    a = -GAM * rho * q
    b = ALPHA - GAM * rho * E
    c = rho * q
    dd = rho * E
    tr = a + dd
    det = a * dd - b * c
    disc = tr * tr - 4 * det
    if disc < 0:
        return None
    l1 = (tr + math.sqrt(disc)) / 2
    l2 = (tr - math.sqrt(disc)) / 2
    lam_min = min(abs(l1), abs(l2))
    return 1.0 / lam_min if lam_min > 0 else None

def viable_map(N, rho, gamma=GAM, w=W):
    """Boolean map (N,N); EE[i,j]=E_i, QQ[i,j]=Q_j (indexing='ij')."""
    E = np.linspace(E_LO, E_HI, N)
    Q = np.linspace(Q_LO, Q_HI, N)
    EE, QQ = np.meshgrid(E, Q, indexing="ij")
    e = EE.ravel().copy()
    q = QQ.ravel().copy()
    alive = np.ones(N * N, dtype=bool)
    idx = np.arange(N * N)
    tau = tau_rho(rho)
    T = 2000.0 if tau is None else max(2000.0, 10.0 * tau)
    steps = int(round(T / DT))
    for _ in range(steps):
        if e.size == 0:
            break
        u = rho * e * q
        de = ALPHA * q - M - gamma * u
        dq = u - w
        e = e + DT * de
        q = q + DT * dq
        q = np.minimum(q, 1.0)  # integrity saturates at 1 (projection, not death)
        bad = (e < 0.0) | (q < 0.0) | ~np.isfinite(e) | ~np.isfinite(q)
        if bad.any():
            keep = ~bad
            alive[idx[~keep]] = False
            e = e[keep]; q = q[keep]; idx = idx[keep]
    return alive.reshape(N, N)

def areas(N, rho, gamma=GAM, w=W):
    alive = viable_map(N, rho, gamma, w)
    cell = (E_HI - E_LO) * (Q_HI - Q_LO) / (N * N)
    E = np.linspace(E_LO, E_HI, N)
    Q = np.linspace(Q_LO, Q_HI, N)
    EE, QQ = np.meshgrid(E, Q, indexing="ij")
    gross = ALPHA * QQ > M
    band = gross & ~alive
    return {
        "N": N, "rho": rho, "gamma": gamma, "w": w,
        "viable_cells": int(alive.sum()),
        "viable_area": float(alive.sum() * cell),
        "viable_area_fraction": float(alive.sum() / (N * N)),
        "band_cells": int(band.sum()),
        "band_area": float(band.sum() * cell),
        "band_area_fraction": float(band.sum() / (N * N)),
        "viable_sha256": hashlib.sha256(alive.tobytes()).hexdigest(),
    }

def analytic_boundary_points(rho, n=400):
    qE = (M + GAM * W) / ALPHA
    pts = []
    if rho <= 0:
        return pts
    for q in np.linspace(qE, Q_HI, n):
        Emin = W / (rho * q)
        pts.append((float(min(max(Emin, E_LO), E_HI)), float(q)))
    for E in np.linspace(max(W / (rho * Q_HI), E_LO), E_HI, n):
        q = W / (rho * E)
        if q >= qE:
            pts.append((float(E), float(min(q, Q_HI))))
    return pts

def main():
    t0 = time.time()
    results = {"experiment": "EXP-2026-4120", "design": "EXP-CWVIA-F1",
               "params": {"alpha": ALPHA, "m": M, "w": W, "gamma": GAM, "dt": DT},
               "runs": [], "controls": {}}
    for rho in [0.0, 0.5, 1.0, 2.0]:
        for N in [64, 128, 256]:
            r = areas(N, rho)
            r["tau"] = tau_rho(rho)
            r["analytic_boundary_points"] = len(analytic_boundary_points(rho))
            results["runs"].append(r)
            print(f"rho={rho} N={N}: viable={r['viable_area_fraction']:.4f} band={r['band_area_fraction']:.4f} ({time.time()-t0:.0f}s)", flush=True)
    sham = areas(128, 1.0, gamma=0.0)
    sham["note"] = "gamma=0 control: kernel should match analytic bound q>=m/alpha=0.4, E>=w/(rho q)"
    results["controls"]["sham_gamma0"] = sham
    s1 = areas(64, 1.0)
    s2 = areas(64, 1.0)
    results["controls"]["silent_identical"] = (s1["viable_sha256"] == s2["viable_sha256"])
    w0 = areas(128, 1.0, w=0.0)
    results["controls"]["w0_band_area_fraction"] = w0["band_area_fraction"]
    results["elapsed_s"] = round(time.time() - t0, 1)
    with open(OUT, "w") as f:
        json.dump(results, f, indent=1)
        f.write("\n")
    print("WROTE", OUT, f"({results['elapsed_s']}s)")

if __name__ == "__main__":
    main()
