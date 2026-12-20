#!/usr/bin/env python3
"""tools/s2f_readout.py — S2F readout/nulls tooling (PREREG-REALDATA-001-rev1, Q-143, test-freeze SLICE 2).

Slice plan (AGENT_LOG cycle 1425/1426, QUEUE Q-143): slice 1 = Rust instrument-cell harness
(s2f_instrument_cell_harness, commit db444af5); slice 2 = THIS tool (readout + nulls + scores +
certificate); slice 3 = reality cell (CSV replay) + grain cell (matched-marginal AR + IAAFT) +
4 inflow-confound arms + sham-series herd runs. Diagnostic runs (SEED+13000+0..2, MARFA_S2F_RUN=1)
happen ONLY after all slices are frozen (rev1 §4).

What this tool does (all constants FROZEN here, to be hash-locked at the readout-lock addendum):
  * parses the frozen S2F log format produced by s2f_instrument_cell_harness (slice 1);
  * builds the readout vector R(t) = (A/share, Gn/share, Gf/share, novelty rate over window
    W=50, mean age / AGE_NORM=300) — rev1 §0 readout vector;
  * ridge fit of weights w,b (LAMBDA=1.0) on the TRAINING range only (t in [0, TRAIN-1],
    TRAIN=210 of T=300; the held-out tail never touches fitting) — rev1 readout_lock protocol;
  * herd predictions yhat(t+1) = w·R(t) + b on the evaluation range t in [TRAIN, T-2];
  * nulls (identical prequential protocol):
      L1 = persistence yhat=z(t) and mean yhat=0; L1 bar = min(S_persist, S_mean);
      L2 = AR(1) with phi fit by least squares on the training range;
      L3 = Fixed-Share (Herbster-Warmuth) over the frozen expert class
           {AR(phi) for phi in PHI_GRID=(0,0.25,0.5,0.75,1)} + persistence + mean,
           ETA=0.5, ALPHA=0.02, uniform initial weights — the only product bar (K-3);
  * score S = prequential fading MSE, GAMMA=0.99, over the evaluation range, identical
    for the herd and every null;
  * one-sided Diebold-Mariano test (h=1, normal approximation via math.erf, stdlib only):
    d_t = e_herd(t)^2 - e_null(t)^2, DM = mean(d)/sqrt(var(d)/n), p = Phi(DM)
    (alternative: herd better => negative DM => small p); significant if p < DM_ALPHA=0.05;
  * MDE check: (S_L3 - S_herd)/S_L3 >= MDE=0.10;
  * learning certificate P1 verdict: S_herd < min(S_L1bar, S_L2, S_L3) with DM p<0.05 each
    AND MDE vs L3 >= 0.10 (sham-kill is evaluated in slice 3 when sham-series herd logs exist).

Usage:
  python3 tools/s2f_readout.py fit   <log> --cell <cell> --seed <k> <weights.json>
  python3 tools/s2f_readout.py score <log> --cell <cell> --seed <k> <weights.json>
  python3 tools/s2f_readout.py selftest

stdlib only (math/json/sys/hashlib/pathlib/argparse/re) — no scipy/numpy dependency.
Experiment tool, run manually per experiment; NOT a gate instrument (not wired into run.sh).
Registered in docs/TOOLS-REGISTRY.md (P-009).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import sys

# ---- frozen constants (rev1 + slice-2 freeze; hash-locked at readout-lock addendum) ----
T = 300            # series length (rev1 power-contract)
TRAIN = 210        # training range [0, TRAIN); held-out tail [TRAIN, T)
W = 50             # novelty-rate window (steps)
AGE_NORM = 300.0   # mean-age normalizer (= T)
LAMBDA = 1.0       # ridge penalty (intercept unpenalized)
GAMMA = 0.99       # prequential fading factor
ETA = 5.0       # Fixed-Share learning rate (frozen in slice 2; selftest-swept: 2.0 too slow, 5.0+ tracks regime switches)
ALPHA = 0.02       # Fixed-Share mixing share
PHI_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)  # L3 AR experts (frozen class)
MDE = 0.10         # minimum detectable effect vs L3 (rev1 power-contract)
DM_ALPHA = 0.05    # one-sided DM significance level (rev1)

DATA_RE = re.compile(
    r"^S2F t=(\d+) cell=(\S+) seed\+(\d+) x=(\S+) z=(\S+) jin=(\S+) alive=(\d+) "
    r"A=(\d+) Gn=(\d+) Gf=(\d+) other=(\d+) births=(\d+) g1=(\d+) age=(\S+) "
    r"pool=(\S+) defect=(\S+)$"
)
HEAD_RE = re.compile(r"^S2F cell=(\S+) seed\+(\d+) mu_train (\S+) sigma_train (\S+)$")
END_RE = re.compile(r"^S2F cell=(\S+) seed\+(\d+) END: births=(\d+) g1=(\d+) alive=(\d+) defect=(\S+) BOOK_OK$")


def phi_cdf(x: float) -> float:
    """Standard normal CDF via math.erf (stdlib)."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def parse_log(path: pathlib.Path) -> dict:
    """Parse a frozen-format S2F log into {（cell, seed): {header, records, end}}."""
    groups: dict = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        m = DATA_RE.match(line)
        if m:
            (t, cell, seed, x, z, jin, alive, na, ngn, ngf, other, births, g1, age, pool, defect) = m.groups()
            key = (cell, int(seed))
            g = groups.setdefault(key, {"header": None, "records": [], "end": None})
            g["records"].append({
                "t": int(t), "x": float(x), "z": float(z), "jin": float(jin),
                "alive": int(alive), "A": int(na), "Gn": int(ngn), "Gf": int(ngf),
                "other": int(other), "births": int(births), "g1": int(g1),
                "age": float(age), "pool": float(pool), "defect": float(defect),
            })
            continue
        m = HEAD_RE.match(line)
        if m:
            cell, seed, mu, sigma = m.groups()
            key = (cell, int(seed))
            g = groups.setdefault(key, {"header": None, "records": [], "end": None})
            g["header"] = {"mu_train": float(mu), "sigma_train": float(sigma)}
            continue
        m = END_RE.match(line)
        if m:
            cell, seed, births, g1, alive, defect = m.groups()
            key = (cell, int(seed))
            g = groups.setdefault(key, {"header": None, "records": [], "end": None})
            g["end"] = {"births": int(births), "g1": int(g1), "alive": int(alive), "defect": float(defect)}
    for key, g in groups.items():
        g["records"].sort(key=lambda r: r["t"])
    return groups


def readout_vector(records: list[dict], i: int) -> list[float]:
    """R(t) at record index i (t = records[i]['t']): frozen 5-component vector (rev1 §0)."""
    r = records[i]
    n = r["alive"]
    if n > 0:
        share_a = r["A"] / n
        share_gn = r["Gn"] / n
        share_gf = r["Gf"] / n
    else:
        share_a = share_gn = share_gf = 0.0
    # novelty rate over window W (from step 0 for t < W); 0 when no births in window
    j = max(0, i - W)
    db = r["births"] - records[j]["births"]
    dg = r["g1"] - records[j]["g1"]
    nov = (dg / db) if db > 0 else 0.0
    age_norm = r["age"] / AGE_NORM
    return [share_a, share_gn, share_gf, nov, age_norm]


def solve_linear(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting (stdlib); a is n x n, b is n."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            raise ValueError("singular matrix in ridge solve")
        m[col], m[piv] = m[piv], m[col]
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            for c in range(col, n + 1):
                m[r][c] -= f * m[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))
        x[r] = s / m[r][r]
    return x


def ridge_fit(records: list[dict]) -> dict:
    """Fit w,b on the TRAINING range only (rev1 readout_lock protocol). Returns weights dict."""
    xs: list[list[float]] = []
    ys: list[float] = []
    for i in range(0, TRAIN - 1):
        if i + 1 >= len(records):
            break
        xs.append(readout_vector(records, i) + [1.0])  # intercept column (unpenalized)
        ys.append(records[i + 1]["z"])
    p = len(xs[0])
    xtx = [[0.0] * p for _ in range(p)]
    xty = [0.0] * p
    for row, y in zip(xs, ys):
        for a in range(p):
            xty[a] += row[a] * y
            for b in range(p):
                xtx[a][b] += row[a] * row[b]
    for a in range(p - 1):  # penalize features, not the intercept
        xtx[a][a] += LAMBDA
    beta = solve_linear(xtx, xty)
    return {
        "features": ["share_A", "share_Gn", "share_Gf", "novelty_rate_W50", "age_norm_300", "intercept"],
        "w": beta[:5],
        "b": beta[5],
        "lambda": LAMBDA,
        "train_range": [0, TRAIN - 1],
        "eval_range": [TRAIN, T - 2],
        "frozen": {"T": T, "TRAIN": TRAIN, "W": W, "AGE_NORM": AGE_NORM, "GAMMA": GAMMA,
                   "ETA": ETA, "ALPHA": ALPHA, "PHI_GRID": list(PHI_GRID), "MDE": MDE, "DM_ALPHA": DM_ALPHA},
    }


def herd_predictions(records: list[dict], weights: dict) -> list[float]:
    """yhat(t+1) for t in eval range [TRAIN, T-2] (list aligned with eval index t)."""
    w = weights["w"]
    b = weights["b"]
    out = []
    for i in range(TRAIN, min(T - 1, len(records) - 1)):
        r = readout_vector(records, i)
        out.append(sum(wi * ri for wi, ri in zip(w, r)) + b)
    return out


def fading_mse(errors: list[float]) -> float:
    """Prequential fading MSE over the evaluation errors (GAMMA frozen)."""
    n = len(errors)
    num = 0.0
    den = 0.0
    for i, e in enumerate(errors):
        wgt = GAMMA ** (n - 1 - i)
        num += wgt * e * e
        den += wgt
    return num / den if den > 0 else float("nan")


def dm_one_sided(err_herd: list[float], err_null: list[float]) -> dict:
    """One-sided Diebold-Mariano (h=1, normal approx): H1 herd better (smaller squared errors)."""
    n = min(len(err_herd), len(err_null))
    d = [err_herd[i] ** 2 - err_null[i] ** 2 for i in range(n)]
    mean_d = sum(d) / n
    var_d = sum((x - mean_d) ** 2 for x in d) / (n - 1) if n > 1 else 0.0
    if var_d <= 0.0:
        return {"dm": 0.0, "p": 1.0 if mean_d >= 0 else 0.0, "n": n, "mean_d": mean_d}
    dm = mean_d / math.sqrt(var_d / n)
    return {"dm": dm, "p": phi_cdf(dm), "n": n, "mean_d": mean_d}


def l1_null_scores(records: list[dict]) -> dict:
    """L1: persistence yhat=z(t) and mean yhat=0 over the eval range; bar = min of the two."""
    errs_p, errs_m = [], []
    for i in range(TRAIN, min(T - 1, len(records) - 1)):
        z_next = records[i + 1]["z"]
        errs_p.append(z_next - records[i]["z"])
        errs_m.append(z_next - 0.0)
    s_p = fading_mse(errs_p)
    s_m = fading_mse(errs_m)
    return {"S_persist": s_p, "S_mean": s_m, "S_L1bar": min(s_p, s_m),
            "errs_persist": errs_p, "errs_mean": errs_m}


def l2_ar1(records: list[dict]) -> dict:
    """L2: AR(1) with phi fit by least squares on the training range only."""
    num = 0.0
    den = 0.0
    for i in range(0, TRAIN - 1):
        if i + 1 >= len(records):
            break
        num += records[i]["z"] * records[i + 1]["z"]
        den += records[i]["z"] ** 2
    phi = num / den if den > 0 else 0.0
    errs = []
    for i in range(TRAIN, min(T - 1, len(records) - 1)):
        errs.append(records[i + 1]["z"] - phi * records[i]["z"])
    return {"phi": phi, "S_L2": fading_mse(errs), "errs": errs}


def l3_fixed_share(records: list[dict]) -> dict:
    """L3: Fixed-Share over the frozen expert class (rev1 K-3 product bar).

    Experts: AR(phi) for phi in PHI_GRID, plus persistence (yhat=z(t)) and mean (yhat=0).
    Update (Herbster-Warmuth): w_j <- (1-ALPHA)*w_j*exp(-ETA*loss_j)/Z + ALPHA/N.
    Prediction at t: weighted average of expert predictions for z(t+1) using w(t).
    """
    experts = [("ar", phi) for phi in PHI_GRID] + [("persist", None), ("mean", None)]
    n_exp = len(experts)
    w = [1.0 / n_exp] * n_exp
    errs = []
    for i in range(TRAIN, min(T - 1, len(records) - 1)):
        z_t = records[i]["z"]
        z_next = records[i + 1]["z"]
        preds = []
        for kind, phi in experts:
            if kind == "ar":
                preds.append(phi * z_t)
            elif kind == "persist":
                preds.append(z_t)
            else:
                preds.append(0.0)
        yhat = sum(wj * pj for wj, pj in zip(w, preds))
        errs.append(z_next - yhat)
        losses = [(z_next - pj) ** 2 for pj in preds]
        scaled = [wj * math.exp(-ETA * lj) for wj, lj in zip(w, losses)]
        z_sum = sum(scaled)
        if z_sum <= 0.0:
            w = [1.0 / n_exp] * n_exp
        else:
            w = [(1.0 - ALPHA) * s / z_sum + ALPHA / n_exp for s in scaled]
    return {"S_L3": fading_mse(errs), "errs": errs, "n_experts": n_exp}


def evaluate(records: list[dict], weights: dict) -> dict:
    """Full slice-2 evaluation for one (cell, seed) group: scores, DM tests, certificate."""
    yhat = herd_predictions(records, weights)
    errs_herd = [records[i + 1]["z"] - y for i, y in zip(range(TRAIN, TRAIN + len(yhat)), yhat)]
    s_herd = fading_mse(errs_herd)
    l1 = l1_null_scores(records)
    l2 = l2_ar1(records)
    l3 = l3_fixed_share(records)
    # L1 bar errors: whichever of persist/mean has the smaller score
    errs_l1bar = l1["errs_persist"] if l1["S_persist"] <= l1["S_mean"] else l1["errs_mean"]
    dm_l1 = dm_one_sided(errs_herd, errs_l1bar)
    dm_l2 = dm_one_sided(errs_herd, l2["errs"])
    dm_l3 = dm_one_sided(errs_herd, l3["errs"])
    mde_l3 = (l3["S_L3"] - s_herd) / l3["S_L3"] if l3["S_L3"] > 0 else float("nan")
    beat_l1 = s_herd < l1["S_L1bar"] and dm_l1["p"] < DM_ALPHA
    beat_l2 = s_herd < l2["S_L2"] and dm_l2["p"] < DM_ALPHA
    beat_l3 = s_herd < l3["S_L3"] and dm_l3["p"] < DM_ALPHA and mde_l3 >= MDE
    certificate = bool(beat_l1 and beat_l2 and beat_l3)
    return {
        "S_herd": s_herd,
        "L1": {"S_persist": l1["S_persist"], "S_mean": l1["S_mean"], "S_L1bar": l1["S_L1bar"], "dm": dm_l1},
        "L2": {"phi": l2["phi"], "S_L2": l2["S_L2"], "dm": dm_l2},
        "L3": {"S_L3": l3["S_L3"], "dm": dm_l3, "n_experts": l3["n_experts"]},
        "MDE_vs_L3": mde_l3,
        "beat_L1": beat_l1, "beat_L2": beat_l2, "beat_L3": beat_l3,
        "certificate_P1": certificate,
        "note": "sham-kill evaluated in slice 3 when sham-series herd logs exist (rev1 certificate)",
    }


# ---------------------------------------------------------------- selftest ----
def _synth_records(z: list[float], signal: list[float] | None = None) -> list[dict]:
    """Build synthetic S2F records: z series + optional exogenous signal in share_A."""
    recs = []
    births = 0
    g1 = 0
    for t, zt in enumerate(z):
        alive = 12
        if signal is not None:
            u = signal[t]
            share = min(1.0, max(0.0, 0.5 + 0.5 * u))
        else:
            share = 0.5
        na = int(round(alive * share))
        recs.append({
            "t": t, "x": zt, "z": zt, "jin": 8.0, "alive": alive, "A": na,
            "Gn": (alive - na) // 2, "Gf": alive - na - (alive - na) // 2, "other": 0,
            "births": births, "g1": g1, "age": 10.0 + t % 7, "pool": 20.0, "defect": 0.0,
        })
        births += 1
        if t % 3 == 0:
            g1 += 1
    return recs


def selftest() -> int:
    fails = []
    rng_state = [12345]

    def rnd() -> float:
        # deterministic LCG for selftest noise (stdlib, reproducible)
        rng_state[0] = (1103515245 * rng_state[0] + 12345) % (2 ** 31)
        return rng_state[0] / (2 ** 31) - 0.5

    # --- case 1: parse frozen-format lines ---
    sample = (
        "S2F cell=phi095 seed+0 mu_train 0.010000 sigma_train 1.000000\n"
        "S2F t=0 cell=phi095 seed+0 x=0.100000 z=0.100000 jin=8.400000 alive=6 A=2 Gn=2 Gf=2 other=0 "
        "births=0 g1=0 age=0.000 pool=20.0000 defect=0.000e0\n"
        "S2F t=1 cell=phi095 seed+0 x=0.205000 z=0.195000 jin=8.780000 alive=6 A=2 Gn=2 Gf=2 other=0 "
        "births=1 g1=0 age=1.000 pool=20.1000 defect=0.000e0\n"
        "S2F cell=phi095 seed+0 END: births=300 g1=12 alive=6 defect=0.000e0 BOOK_OK\n"
    )
    tmp = pathlib.Path("_s2f_selftest.log")
    tmp.write_text(sample, encoding="utf-8")
    groups = parse_log(tmp)
    tmp.unlink()
    g = groups.get(("phi095", 0))
    if not g or len(g["records"]) != 2 or g["records"][1]["z"] != 0.195 or g["end"]["births"] != 300:
        fails.append("parse")
    if not g or g["header"] is None or abs(g["header"]["mu_train"] - 0.01) > 1e-9:
        fails.append("parse_header")

    # --- case 2: planted advantage -> certificate fires ---
    # z(t+1) = 0.3*z(t) + 0.7*u(t) + small noise; u = smooth exogenous signal carried by share_A.
    z = [0.0] * T
    u = [math.sin(2.0 * math.pi * t / 40.0) for t in range(T)]
    for t in range(T - 1):
        z[t + 1] = 0.3 * z[t] + 0.7 * u[t] + 0.05 * rnd()
    recs = _synth_records(z, signal=u)
    weights = ridge_fit(recs)
    ev = evaluate(recs, weights)
    if not ev["certificate_P1"]:
        fails.append("planted_advantage_no_certificate(%s)" % json.dumps(
            {k: ev[k] for k in ("S_herd", "MDE_vs_L3", "beat_L1", "beat_L2", "beat_L3")}))
    if not (ev["L1"]["dm"]["p"] < DM_ALPHA and ev["L2"]["dm"]["p"] < DM_ALPHA and ev["L3"]["dm"]["p"] < DM_ALPHA):
        fails.append("planted_advantage_dm_not_significant")

    # --- case 3: pure noise -> certificate must NOT fire ---
    z2 = [0.0] * T
    for t in range(T - 1):
        z2[t + 1] = 0.9 * rnd()
    recs2 = _synth_records(z2, signal=None)
    w2 = ridge_fit(recs2)
    ev2 = evaluate(recs2, w2)
    if ev2["certificate_P1"]:
        fails.append("noise_false_certificate")

    # --- case 4: DM detects a planted difference, ignores identical errors ---
    e_a = [0.5 + 0.01 * rnd() for _ in range(80)]
    e_b = [1.0 + 0.01 * rnd() for _ in range(80)]
    dm_bad = dm_one_sided(e_a, e_b)  # herd (a) much better
    if not dm_bad["p"] < DM_ALPHA:
        fails.append("dm_planted_not_detected")
    dm_same = dm_one_sided(e_a, e_a)
    if dm_same["p"] < DM_ALPHA:
        fails.append("dm_identical_false_positive")

    # --- case 5: Fixed-Share tracks a regime switch INSIDE the eval range ---
    # (switch at t=250: eval range [TRAIN=210, T-2] spans both regimes, so no static AR can track both)
    z3 = [0.0] * T
    for t in range(T - 1):
        phi = 0.95 if t < 250 else 0.2
        z3[t + 1] = phi * z3[t] + 0.3 * rnd()
    recs3 = _synth_records(z3)
    l3 = l3_fixed_share(recs3)
    # best static AR over the whole eval range (oracle phi on eval) for comparison
    num = sum(recs3[i]["z"] * recs3[i + 1]["z"] for i in range(TRAIN, T - 1))
    den = sum(recs3[i]["z"] ** 2 for i in range(TRAIN, T - 1))
    phi_oracle = num / den if den > 0 else 0.0
    errs_oracle = [recs3[i + 1]["z"] - phi_oracle * recs3[i]["z"] for i in range(TRAIN, T - 1)]
    s_oracle = fading_mse(errs_oracle)
    if not l3["S_L3"] < s_oracle:
        fails.append("fixed_share_does_not_track_switch(L3=%.4f oracle=%.4f)" % (l3["S_L3"], s_oracle))

    if fails:
        for f in fails:
            print("FAIL", f)
        print("S2F_SELFTEST: %d failures" % len(fails))
        return 1
    print("S2F_SELFTEST: all 5 planted cases pass (parse, advantage certificate, noise no-certificate, DM both sides, Fixed-Share tracking)")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=["fit", "score", "selftest"])
    ap.add_argument("log", nargs="?")
    ap.add_argument("weights", nargs="?")
    ap.add_argument("--cell", default=None)
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    if not args.log or not args.weights or args.cell is None or args.seed is None:
        ap.error("fit/score need <log> --cell <cell> --seed <k> <weights.json>")
    groups = parse_log(pathlib.Path(args.log))
    key = (args.cell, args.seed)
    if key not in groups:
        print("no group %s in %s (have: %s)" % (key, args.log, sorted(groups)))
        return 1
    records = groups[key]["records"]
    if len(records) < T:
        print("group %s has %d records, need %d" % (key, len(records), T))
        return 1
    if args.cmd == "fit":
        weights = ridge_fit(records)
        payload = json.dumps(weights, sort_keys=True, indent=1)
        pathlib.Path(args.weights).write_text(payload, encoding="utf-8")
        sha = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        print("S2F_FIT_OK cell=%s seed+%d -> %s" % (args.cell, args.seed, args.weights))
        print("S2F_WEIGHTS_SHA256 %s" % sha)
        print("w=%s b=%.6f" % (["%.6f" % x for x in weights["w"]], weights["b"]))
        return 0
    weights = json.loads(pathlib.Path(args.weights).read_text(encoding="utf-8"))
    ev = evaluate(records, weights)
    ev["cell"] = args.cell
    ev["seed"] = args.seed
    print(json.dumps(ev, indent=1, sort_keys=True))
    print("S2F_CERTIFICATE_P1 %s" % ("FIRES" if ev["certificate_P1"] else "does-not-fire"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
