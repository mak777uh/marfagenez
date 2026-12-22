#!/usr/bin/env python3
# verdicts_dq7L_pipe.py v3 — verdicts for EXP-2026-4114 / DQ7L-PIPE.
# Reads dq7L_pipe_points.jsonl (engine run_dq7L_pipe_ck1) + frozen
# predictions_dq7L_pipe.json; writes verdicts_dq7L_pipe.json.
# v3 fixes per independent review rounds 1-3:
#  - O5 sham applies ONLY to L/2 (design scope); at 2L wall term <1% of c_eig
#  - validity gate: reject rows with error / nonconvergence / dup / wrong engine
#  - O2 uses exact h key match, no nearest-float
#  - O6 silent checks engine tag and uniqueness
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
POINTS = sys.argv[1] if len(sys.argv) > 1 else "/root/exper-work/dq7L-pipe"
PRED_PATH = os.path.join(HERE, "predictions_dq7L_pipe.json")
SILENT_POINTS = "/root/exper-work/dq7L-pipe/dq7L_pipe_points.jsonl"
SILENT_ENGINE = "run_dq7L_pipe_ck1"
SILENT_LSCALE = 1.0
FALLBACK_SILENT = "/root/exper-work/dq7r-pipe/dq7r_pipe_points.jsonl"
FALLBACK_ENGINE = "run_dq7r_pipe_ck3"

FROZEN_PRED_SHA = "b73386905226aa8819a7d6220190135b39ea67b33480c336179a597e9187cd92"
ANCHOR_C3 = 2.5714251695270667e-07  # accepted c3(L, gb=0.4, h=1.5625e-05)
H3 = 1.5625e-05
MAXITER = 1200000

def sha256_file(p):
    import hashlib
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def aitken(a, b, c):
    d1, d2 = b - a, c - b
    den = d2 - d1
    return c - d2 * d2 / den if den != 0 else float("nan")

def load_points(path):
    rows = []
    if not os.path.exists(path):
        return rows
    for line in open(path):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows

def row_valid(r):
    """A measured point is valid iff it converged under the engine criterion."""
    if "error" in r:
        return False, "error:" + str(r["error"])[:80]
    if r.get("iters", MAXITER) >= MAXITER:
        return False, "maxiter reached"
    H, H2 = r.get("H"), r.get("H_check")
    c = r.get("c")
    if H is None or H2 is None or c is None:
        return False, "missing H/H_check/c"
    if not (H > 0 and H2 > 0 and math.isfinite(H) and math.isfinite(H2)
            and math.isfinite(c) and c > 0):
        return False, "non-finite/nonpositive"
    if abs(H - H2) / H >= 1e-6:
        return False, "H/H_check diverge: |%.3e-%.3e|/%.3e=%.2e" % (H, H2, H, abs(H - H2) / H)
    return True, "ok"

def main():
    pred = json.load(open(PRED_PATH))
    assert sha256_file(PRED_PATH) == FROZEN_PRED_SHA, "predictions file changed after freeze"
    pts = load_points(os.path.join(POINTS, "dq7L_pipe_points.jsonl"))
    out = {"experiment": "EXP-2026-4114 / DQ7L-PIPE", "n_rows": len(pts), "checks": {}}
    ceig = pred["c_eig"]; cbulk = pred["c_bulk_no_wall_term"]
    base_cR = pred["shift_predictions"]["baseline_cR_L"]
    order = [6.25e-05, 3.125e-05, 1.5625e-05]

    # validity gate + duplicate detection per (lscale, h)
    valid = {}
    rejected = []
    for r in pts:
        if abs(r.get("gb", -1) - 0.4) > 1e-12:
            continue
        key = (round(float(r.get("lscale", -9)), 10), float(r["h"]))
        ok, why = row_valid(r)
        if not ok:
            rejected.append({"key": key, "why": why})
            continue
        if key in valid:
            # conflicting duplicates invalidate the point entirely
            valid[key] = "CONFLICT"
            rejected.append({"key": key, "why": "duplicate valid row -> key invalidated"})
            continue
        valid[key] = r
    out["rejected_rows"] = rejected

    per_L = {}
    for lname, lscale in (("L/2", 0.5), ("2L", 2.0)):
        got = {h: valid.get((lscale, h)) for h in order}
        conflicted = [h for h in order if got[h] == "CONFLICT"]
        missing = [h for h in order if got[h] is None or got[h] == "CONFLICT"]
        if missing:
            per_L[lname] = {"status": "INCOMPLETE",
                           "missing_h": ["%.3e" % h for h in missing],
                           "conflicted_h": ["%.3e" % h for h in conflicted]}
            continue
        cs = [got[h]["c"] for h in order]
        cR = aitken(*cs)
        ce = ceig[lname]
        dev = abs(cR - ce) / abs(ce)
        pred_pts = pred["point_predictions"][lname]
        # exact h-key match: prediction keys are decimal strings of the h values
        o2_detail = {}
        allok = True
        for h in order:
            hkey = None
            for k in pred_pts.keys():
                if abs(float(k) - h) < 1e-15:
                    hkey = k
                    break
            if hkey is None:
                allok = False
                o2_detail["%.3e" % h] = {"ok": False, "reason": "no exact prediction key"}
                continue
            cp = pred_pts[hkey]["c_pred"]; unc = pred_pts[hkey]["unc_rel"]
            cm = got[h]["c"]
            ok = abs(cm - cp) <= unc * cp
            allok = ok and allok
            o2_detail["%.3e" % h] = {"c_meas": cm, "c_pred": cp,
                                     "rel_diff": (cm - cp) / cp, "ok": ok}
        frac_meas = (cR - base_cR) / base_cR
        frac_ceig = ce / pred["c_eig"]["L"] - 1
        o3 = {"frac_shift_cR_meas": frac_meas, "frac_shift_ceig": frac_ceig,
              "abs_diff": abs(frac_meas - frac_ceig),
              "ok": abs(frac_meas - frac_ceig) <= 0.01}
        entry = {
            "status": "COMPLETE", "c1": cs[0], "c2": cs[1], "c3": cs[2],
            "cR": cR, "c_eig": ce, "dev_vs_ceig": dev,
            "O1_closure_ok": dev <= 0.010,
            "O2_points_ok": allok, "O2_detail": o2_detail,
            "O3_shift": o3,
            "iters": {"%.3e" % h: got[h].get("iters") for h in order},
        }
        if lname == "L/2":
            sham_dev = abs(cR - cbulk) / abs(cbulk)
            entry["O5_sham_dev_vs_cbulk"] = sham_dev
            entry["O5_sham_ok"] = sham_dev > 0.01
        per_L[lname] = entry
    out["per_L"] = per_L

    # O6 silent: dedicated lscale=1.0 run by THIS driver first; fallback to 4112 point
    def find_silent(path, engine, lscale):
        hits = []
        for r in load_points(path):
            if (abs(r.get("gb", -1) - 0.4) < 1e-12 and abs(float(r.get("h", 0)) - H3) < 1e-14
                    and abs(float(r.get("lscale", -9)) - lscale) < 1e-12
                    and r.get("engine") == engine):
                ok, _ = row_valid(r)
                if ok:
                    hits.append(r)
        return hits
    sil = None; sil_src = None
    hits = find_silent(SILENT_POINTS, SILENT_ENGINE, SILENT_LSCALE)
    if len(hits) == 1:
        sil, sil_src = hits[0], "dq7L lscale=1.0 dedicated"
    elif len(hits) == 0:
        hits = []
        for r in load_points(FALLBACK_SILENT):
            if (abs(r.get("gb", -1) - 0.4) < 1e-12 and abs(float(r.get("h", 0)) - H3) < 1e-14
                    and r.get("engine") == FALLBACK_ENGINE):
                ok, _ = row_valid(r)
                if ok:
                    hits.append(r)
        if len(hits) == 1:
            sil, sil_src = hits[0], "dq7r_pipe fallback (4112)"
    # len(hits)>1 or none -> sil stays None -> O6 fails
    if sil and sil.get("c"):
        rel = abs(sil["c"] - ANCHOR_C3) / ANCHOR_C3
        out["checks"]["O6_silent"] = {"c_repro": sil["c"], "anchor": ANCHOR_C3,
                                     "rel_diff": rel, "ok": rel <= 1e-9,
                                     "engine": sil.get("engine"), "source": sil_src}
    else:
        out["checks"]["O6_silent"] = {"ok": False,
                                      "reason": "silent reproduction point not found or duplicated"}

    complete = all(v.get("status") == "COMPLETE" for v in per_L.values())
    o1ok = complete and all(v["O1_closure_ok"] for v in per_L.values())
    o2ok = complete and all(v["O2_points_ok"] for v in per_L.values())
    o3ok = complete and all(v["O3_shift"]["ok"] for v in per_L.values())
    o5ok = complete and per_L["L/2"].get("O5_sham_ok", False)
    o6ok = out["checks"]["O6_silent"]["ok"]
    o4ok = abs(ceig["L/2"] - ceig["L"]) / ceig["L"] > 0.01
    out["checks"].update({"O1_closure": o1ok, "O2_predictions": o2ok,
                          "O3_shift_consistency": o3ok, "O4_fires_design": o4ok,
                          "O5_sham_wall_specificity": o5ok})
    allpass = all([o1ok, o2ok, o3ok, o4ok, o5ok, o6ok])
    out["verdict"] = "PASS" if allpass else ("INCOMPLETE" if not complete else "FAIL")
    if allpass:
        out["scientific_outcome"] = "passed"
    elif not complete or not o6ok:
        # nonconvergence/NOT-MEASURED or silent-control failure -> void per decision_delta
        out["scientific_outcome"] = "void"
    else:
        out["scientific_outcome"] = "failed"
    dst = os.path.join(HERE, "verdicts_dq7L_pipe.json")
    json.dump(out, open(dst, "w"), indent=1)
    print(json.dumps({"verdict": out["verdict"], "outcome": out["scientific_outcome"]}))
    print(json.dumps(out["checks"], indent=1))

if __name__ == "__main__":
    main()
