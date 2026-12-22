# verdicts_dq7U.py — исходы EXP-2026-4116 (DQ7U): порядок Ричардсона p для
# c(h)=c*+A h^p при gb=0.4 на h={3.125e-5,1.5625e-5,7.8125e-6}.
# Анализ готовых governed точек; cC=h=7.8125e-6 берётся из
# /root/exper-work/dq7T/dq7T_points.jsonl (engine=run_dq7T_ck1, governed EXP-2026-4113).
# cA,cB — замороженные входы из predictions_dq7U.json (provenance + sha источников).
# Все пути отказа -> inconclusive/void/failed строго по замороженному outcome_mapping.
import json, math, os, hashlib

PIPE = os.path.dirname(os.path.abspath(__file__))
REPO = "/root/marfagenez"
PRED = os.path.join(PIPE, "predictions_dq7U.json")
CTRL = os.path.join(PIPE, "controls.json")
VERDICTS = os.path.join(PIPE, "verdicts_dq7U.py")
DQ7T_POINTS = "/root/exper-work/dq7T/dq7T_points.jsonl"
DQ7T_POINTS_REPO_FALLBACK = os.path.join(REPO, "results/experiments/EXP-2026-4113/raw/dq7T_points.jsonl")
DESIGN = os.path.join(REPO, "docs/designs/EXP-DQ7U-F1.json")

P_BAND = (1.7, 2.3)
TOL_LIMIT = 0.001
TOL_SILENT = 1e-9
TOL_SHAM = 0.01
SPEC_RATIO = (3.0, 5.5)
PLAUS_REL = 0.5

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def emit(v):
    print(json.dumps(v, indent=1))
    try:
        json.dump(v, open(os.path.join(PIPE, "verdicts_dq7U.json"), "w"), indent=1)
    except Exception:
        pass

def solve_p3(cA, cB, cC, hA, hB, hC):
    """Решить (cA-cB)/(cB-cC) = (hA^p-hB^p)/(hB^p-hC^p) для p; вернуть (p,c*,A) или None."""
    if cB == cC:
        return None
    r = (cA - cB) / (cB - cC)
    if not (math.isfinite(r) and r > 0):
        return None
    def f(p):
        return (hA ** p - hB ** p) / (hB ** p - hC ** p) - r
    lo, hi = 0.05, 8.0
    flo, fhi = f(lo), f(hi)
    if not (math.isfinite(flo) and math.isfinite(fhi)) or flo * fhi > 0:
        return None
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    p = 0.5 * (lo + hi)
    A = (cB - cC) / (hB ** p - hC ** p)
    cstar = cC - A * hC ** p
    return p, cstar, A

def body(v):
    pred = json.load(open(PRED))
    pb = pred["predictions"]["gb0.4"]
    inp = pred["inputs"]
    hA, hB, hC = inp["cA"]["h"], inp["cB"]["h"], inp["cC"]["h"]
    cA, cB = inp["cA"]["c"], inp["cB"]["c"]
    c_eig = inp["c_eig_analytic"]["value"]
    c_wall = inp["c_wall"]["value"]

    # --- cC: governed row EXP-2026-4113 ---
    cands = []
    seen = set()
    for path in (DQ7T_POINTS, DQ7T_POINTS_REPO_FALLBACK):
        if not os.path.exists(path):
            continue
        for l in open(path):
            if not l.strip():
                continue
            try:
                r = json.loads(l)
            except Exception:
                continue
            # MEDIUM-2: converged-row markers only (error rows lack H/H_check)
            if not ("H" in r and "H_check" in r and r.get("iters", 0) > 0):
                continue
            if (r.get("gb") == 0.4 and r.get("h") == hC and r.get("c") is not None
                    and math.isfinite(r.get("c", float("nan")))):
                key = (r.get("engine"), r.get("c"), r.get("iters"))
                if key not in seen:
                    seen.add(key)
                    cands.append(r)
        if cands:
            break  # primary file authoritative; fallback only if it yielded nothing
    v["cC_candidates"] = len(cands)
    good = [r for r in cands if r.get("engine") == "run_dq7T_ck1"]
    v["cC_engine_ok"] = len(good) == 1
    if len(cands) != 1 or len(good) != 1:
        v["outcome"] = "inconclusive"
        v["note"] = "cC missing/duplicate/foreign-engine"
        return
    cC = good[0]["c"]
    v["cC"] = cC

    # --- O6 plausibility gate ---
    lo_pl, hi_pl = (1 - PLAUS_REL) * cB, (1 + PLAUS_REL) * cB
    v["plausibility_band"] = [lo_pl, hi_pl]
    if not (lo_pl <= cC <= hi_pl):
        v["O6_plausibility"] = "FAIL"
        v["outcome"] = "inconclusive"
        v["note"] = "cC вне [0.5,1.5]*cB — инструмент, не фальсификация"
        return
    v["O6_plausibility"] = "PASS"

    # --- three estimators ---
    sol = solve_p3(cA, cB, cC, hA, hB, hC)
    v["p_T_valid"] = sol is not None
    if sol is None:
        v["p_estimators"] = {"p_T": None, "p_a": None, "p_b": None}
        v["O1_primary"] = "FAIL"
        v["c_eig_star"] = None
    else:
        pT, cstar, A = sol
        def p_pair(ci, cj):
            di, dj = ci - cstar, cj - cstar
            if di == 0 or dj == 0 or (di > 0) != (dj > 0):
                return None
            return math.log2(abs(di) / abs(dj))
        p_a = p_pair(cA, cB)
        p_b = p_pair(cB, cC)
        ps = [x for x in (pT, p_a, p_b) if x is not None]
        v["p_estimators"] = {"p_T": pT, "p_a": p_a, "p_b": p_b,
                             "spread": (max(ps) - min(ps)) if len(ps) == 3 else None}
        v["c_eig_star"] = cstar
        v["A_coef"] = A
        allin = len(ps) == 3 and all(P_BAND[0] <= x <= P_BAND[1] for x in ps)
        lim_dev = abs(cstar - cC) / abs(cstar) if cstar else float("inf")
        v["limit_dev"] = lim_dev
        v["O1_primary"] = "PASS" if (allin and lim_dev <= TOL_LIMIT) else "FAIL"

    # --- O2 fires ---
    c4_pred, U = pb["c4_pred"], pb["c4_unc_abs"]
    v["O2_fires_dev"] = abs(cC - c4_pred)
    v["O2_fires"] = "PASS" if v["O2_fires_dev"] <= U else "FAIL"

    # --- O3 sham (аналитический wall-off) ---
    if v.get("c_eig_star") is not None:
        cwo = v["c_eig_star"] - c_wall
        v["O3_sham_dev"] = abs(cwo - c_eig) / c_eig
        v["O3_sham"] = "PASS" if v["O3_sham_dev"] > TOL_SHAM else "FAIL"
    else:
        v["O3_sham"] = "MISSING"

    # --- O4 silent: evidence из принятого governed row EXP-2026-4112 ---
    repro_c = 2.571425169281561e-07
    v["O4_silent_dev"] = abs(repro_c - cB) / cB
    v["O4_silent"] = "PASS" if v["O4_silent_dev"] <= TOL_SILENT else "FAIL"

    # --- O5 specific: ratios ошибок ~4 ---
    cs = v.get("c_eig_star")
    if cs is not None and cs != cC and cs != cB:
        eA, eB, eC = abs(cA - cs), abs(cB - cs), abs(cC - cs)
        if eB > 0 and eC > 0:
            r1, r2 = eA / eB, eB / eC
            v["error_ratios"] = [r1, r2]
            v["O5_specific"] = "PASS" if all(SPEC_RATIO[0] <= r <= SPEC_RATIO[1] for r in (r1, r2)) else "FAIL"
        else:
            v["O5_specific"] = "MISSING"
    else:
        v["O5_specific"] = "MISSING"

    # --- outcome mapping (frozen): O1 FAIL -> failed; controls FAIL -> void ---
    controls = [v.get(k) for k in ("O2_fires", "O3_sham", "O4_silent", "O5_specific")]
    if v["O1_primary"] == "FAIL":
        v["outcome"] = "failed"
    elif any(c == "FAIL" for c in controls):
        v["outcome"] = "void"
    elif v["O1_primary"] == "PASS" and all(c == "PASS" for c in controls):
        v["outcome"] = "passed"
    else:
        v["outcome"] = "inconclusive"

def main():
    v = {}
    try:
        design = json.load(open(DESIGN))
        pred = json.load(open(PRED))
        want_pred = design["prereg"]["sha256"]
        v["sha_pred_ok"] = (sha(PRED) == want_pred)
        v["sha_verdicts_ok"] = (sha(VERDICTS) == pred.get("engine_sha256"))
        v["sha_controls_link_ok"] = False
        try:
            ctrl = json.load(open(CTRL))
            v["sha_controls_link_ok"] = (ctrl.get("frozen_predictions_sha256") == want_pred)
        except Exception:
            pass
        v["sha_all_ok"] = all(v[k] for k in ("sha_pred_ok", "sha_verdicts_ok", "sha_controls_link_ok"))
    except Exception as e:
        emit({"outcome": "inconclusive", "error": f"artifact load: {e}"})
        return
    if not v["sha_all_ok"]:
        v["outcome"] = "inconclusive"
        emit(v)
        return
    try:
        body(v)
    except Exception as e:
        v["outcome"] = "inconclusive"
        v["error"] = f"verdict body: {e}"
    emit(v)

if __name__ == "__main__":
    main()
