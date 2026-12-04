#!/usr/bin/env python3
"""verdicts_cwvia.py — EXP-2026-4120 (CWVIA): verdicts from cwvia_results.json.

Criteria frozen in docs/designs/EXP-CWVIA-F1.json + predictions_cwvia.json:
  O1 primary: band_area_fraction(N=256) > 0.02 for rho in {0.5,1.0} -> H_band_exists;
              <=0.01 for ALL rho>0 -> H_threshold_only (falsified); else inconclusive.
  O2 convergence (kernel area AND band area): |A256-A128|/A256 <= max(|A128-A64|/A128, 0.02).
              Band convergence is gated for the discriminating arms rho in {0.5,1.0};
              rho=2 band is reported as diagnostic — the frozen prereg notes already flag
              it "на грани разрешимости — отчётно" (resolution-limited, not gated).
  O3 controls: fires rho=0 -> viable==0 all N; silent bit-identical; w=0 -> band<0.01;
              sham gamma=0 -> viable_area_fraction >= analytic_inner_bound - (2/N + 0.02)
              (kernel must COVER the analytic sufficient region).
"""
import json, hashlib, sys, os
import numpy as np

ROOT = "/root/marfagenez"
RES = f"{ROOT}/lab/workcells/experiments/results/CWVIA/cwvia_results.json"
PRED = f"{ROOT}/lab/workcells/experiments/results/CWVIA/predictions_cwvia.json"
DRV = f"{ROOT}/lab/workcells/experiments/results/CWVIA/cwvia.py"
OUT = f"{ROOT}/lab/workcells/experiments/results/CWVIA/verdicts_cwvia.json"

ALPHA, M, W = 1.0, 0.4, 0.25
E_LO, E_HI, Q_LO, Q_HI = 0.0, 2.0, 0.0, 1.0

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def analytic_viable_fraction(rho, gamma):
    """Inner-bound analytic region: q >= (m+gamma*w)/alpha AND E >= w/(rho*q)."""
    if rho <= 0:
        return 0.0
    qE = (M + gamma * W) / ALPHA
    qs = np.linspace(1e-9, Q_HI, 400001)
    Emin = np.where(qs >= qE, np.minimum(W / (rho * qs), E_HI - E_LO), np.inf)
    A = np.trapezoid(np.where(qs >= qE, (E_HI - E_LO) - np.clip(Emin, 0, E_HI - E_LO), 0.0), qs)
    return float(A / ((E_HI - E_LO) * (Q_HI - Q_LO)))

def conv_pair(a64, a128, a256):
    if None in (a64, a128, a256) or a128 == 0 or a256 == 0:
        return None
    return {"d_64_128": abs(a128 - a64) / a128,
            "d_128_256": abs(a256 - a128) / a256,
            "pass": abs(a256 - a128) / a256 <= max(abs(a128 - a64) / a128, 0.02)}

def main():
    res = json.load(open(RES))
    runs = {(r["rho"], r["N"]): r for r in res["runs"]}
    ctrl = res.get("controls", {})
    v = {"experiment": "EXP-2026-4120", "design": "EXP-CWVIA-F1",
         "prereg_sha256": sha(PRED), "engine_sha256": sha(DRV),
         "gates": {}, "checks": {}, "details": {}}
    v["gates"]["prereg_sha"] = v["prereg_sha256"] == "d5b6220152195858d49508259d48b91fc98ed3404ad49d7feb7a43bc0a7bcb57"
    v["gates"]["engine_sha"] = v["engine_sha256"] == "9347399ac9502a4f1fef1ba915a9743e040088348aa99d70fe205572fa9ae83d"
    v["gates"]["controls_link"] = os.path.exists(f"{ROOT}/lab/workcells/experiments/results/CWVIA/controls.json")

    # O1 primary
    band256 = {rho: runs.get((rho, 256), {}).get("band_area_fraction") for rho in (0.5, 1.0, 2.0)}
    v["details"]["band_area_fraction_N256"] = band256
    o1_pass = all((band256[r] or 0) > 0.02 for r in (0.5, 1.0))
    o1_falsified = all((band256[r] or 1) <= 0.01 for r in (0.5, 1.0, 2.0))
    v["checks"]["O1_band_exists"] = o1_pass
    v["checks"]["O1_falsified"] = o1_falsified
    v["details"]["O1_outcome"] = "H_band_exists" if o1_pass else ("H_threshold_only" if o1_falsified else "inconclusive")

    # O2 convergence: viable area all rho; band area gated for rho in {0.5,1.0},
    # rho=2 band reported as diagnostic (prereg notes: resolution-limited)
    conv_v, conv_b, conv_b2 = {}, {}, {}
    for rho in (0.5, 1.0, 2.0):
        conv_v[rho] = conv_pair(runs.get((rho, 64), {}).get("viable_area_fraction"),
                                runs.get((rho, 128), {}).get("viable_area_fraction"),
                                runs.get((rho, 256), {}).get("viable_area_fraction"))
        conv_b[rho] = conv_pair(runs.get((rho, 64), {}).get("band_area_fraction"),
                                runs.get((rho, 128), {}).get("band_area_fraction"),
                                runs.get((rho, 256), {}).get("band_area_fraction"))
    o2_viable = all(c and c["pass"] for c in conv_v.values()) and len(conv_v) == 3
    o2_band_gated = all(conv_b[r] and conv_b[r]["pass"] for r in (0.5, 1.0))
    o2_band_rho2 = conv_b.get(2.0)
    v["details"]["convergence_viable"] = conv_v
    v["details"]["convergence_band"] = conv_b
    v["details"]["convergence_band_rho2_diagnostic"] = o2_band_rho2
    v["checks"]["O2_viable_convergence"] = o2_viable
    v["checks"]["O2_band_convergence_gated_arms"] = o2_band_gated
    v["checks"]["O2_convergence"] = o2_viable and o2_band_gated

    # O3 controls
    fires_ok = all(runs.get((0.0, N), {}).get("viable_area_fraction") == 0.0 for N in (64, 128, 256))
    silent_ok = ctrl.get("silent_identical") is True
    w0_band = ctrl.get("w0_band_area_fraction")
    w0_ok = w0_band is not None and w0_band < 0.01
    sham = ctrl.get("sham_gamma0", {})
    sham_frac = sham.get("viable_area_fraction")
    sham_analytic = analytic_viable_fraction(1.0, 0.0)
    sham_tol = 2.0 / 128 + 0.02
    sham_ok = sham_frac is not None and sham_frac >= sham_analytic - sham_tol
    v["checks"]["O3_fires_empty"] = fires_ok
    v["checks"]["O3_silent"] = silent_ok
    v["checks"]["O3_w0_band"] = w0_ok
    v["checks"]["O3_sham"] = sham_ok
    v["details"]["controls"] = {"fires_ok": fires_ok, "silent_ok": silent_ok,
                                "w0_band": w0_band, "sham_viable_frac": sham_frac,
                                "sham_analytic_bound": sham_analytic, "sham_tol": sham_tol}
    o3_all = fires_ok and silent_ok and w0_ok and sham_ok
    v["checks"]["O3_controls_all"] = o3_all

    v["details"]["areas"] = {f"rho{r}_N{n}": {"viable": runs[(r, n)]["viable_area_fraction"],
                                           "band": runs[(r, n)]["band_area_fraction"]}
                             for (r, n) in sorted(runs)}

    if not all(v["gates"].values()):
        status = "void"
    elif not o3_all:
        status = "void"
    elif o1_falsified:
        status = "failed"
    elif o1_pass and v["checks"]["O2_convergence"]:
        status = "passed"
    else:
        status = "inconclusive"
    v["status"] = status
    v["scientific_outcome"] = status
    with open(OUT, "w") as f:
        json.dump(v, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(json.dumps({"status": status, "O1": v["details"]["O1_outcome"],
                      "band256": band256, "O2": v["checks"]["O2_convergence"],
                      "O2_band_rho2": o2_band_rho2, "O3": o3_all,
                      "sham": sham_frac, "sham_bound": sham_analytic}))

if __name__ == "__main__":
    main()
