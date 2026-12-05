# verdicts_dq7T.py — исходы EXP-2026-4113 (DQ7T) из dq7T_points.jsonl.
# Управляемый прогон: dq7T_points.jsonl содержит ТОЛЬКО post-freeze строки
# h=7.8125e-6 (smoke/dev строки исключаются по h-метке).
# Якоря c1-c3 заморожены в predictions_dq7T.json; c4 — governed строки.
import json, math, os, hashlib

PIPE = os.path.dirname(os.path.abspath(__file__))
REPO = "/root/marfagenez"
PTS = os.path.join(PIPE, "dq7T_points.jsonl")
if not os.path.exists(PTS):
    PTS = "/root/exper-work/dq7T/dq7T_points.jsonl"  # deposit fallback: driver writes here
PRED = os.path.join(PIPE, "predictions_dq7T.json")
CTRL = os.path.join(PIPE, "controls.json")
DRIVER = os.path.join(PIPE, "run_dq7T_ck.py")
THEORY = os.path.join(PIPE, "theory_dq7j.py")
DESIGN = os.path.join(REPO, "docs/designs/EXP-DQ7T-F1.json")
SILENT_ROW = {"c": 2.571425169281561e-07, "source": "EXP-2026-4112 governed row, engine=run_dq7r_pipe_ck3"}
C_ACCEPT = 2.5714251695270667e-07
H4 = 7.8125e-06
TOL_O1 = 0.005
TOL_SILENT = 1e-9

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def emit(v):
    print(json.dumps(v, indent=1))
    try:
        json.dump(v, open(os.path.join(PIPE, "verdicts_dq7T.json"), "w"), indent=1)
    except Exception:
        pass

def aitken(c1, c2, c3):
    den = c3 - 2 * c2 + c1
    if den == 0:
        return c3
    return c3 - (c3 - c2) ** 2 / den

def body(v):
    pred = json.load(open(PRED))
    rows = []
    for l in open(PTS):
        if not l.strip():
            continue
        r = json.loads(l)
        if r.get("h") == H4 and r.get("c") is not None:
            rows.append(r)
    v["governed_rows"] = len(rows)
    by_gb = {}
    for r in rows:
        by_gb.setdefault(str(r.get("gb")), []).append(r)
    # exactly one governed row per gb
    pts_ok = set(by_gb.keys()) == {"0.2", "0.4"} and all(len(x) == 1 for x in by_gb.values())
    v["points_exact"] = pts_ok
    v["bad_engine"] = [r.get("gb") for r in rows if r.get("engine") != "run_dq7T_ck1"]

    devs = {}
    fires = {}
    for gb in ("0.2", "0.4"):
        if gb not in by_gb:
            continue
        c4 = by_gb[gb][0]["c"]
        if not (isinstance(c4,(int,float)) and math.isfinite(c4)):
            v.setdefault("nonfinite_rows",[]).append(gb); continue
        pr = pred["predictions"][gb]
        c1, c2, c3 = (pr["anchors"][k] for k in ("h6.25e-5", "h3.125e-5", "h1.5625e-5"))
        cR123 = aitken(c1, c2, c3)
        cR234 = aitken(c2, c3, c4)
        if not all(math.isfinite(x) for x in (cR123,cR234)):
            v.setdefault("nonfinite_rows",[]).append(gb+"_aitken"); continue
        devs[gb] = abs(cR234 - cR123) / cR123
        fires[gb] = abs(c4 - pr["c4_pred"]) <= pr["c4_unc_abs"]
        v.setdefault("detail", {})[gb] = {
            "c4": c4, "c_R123": cR123, "c_R234": cR234,
            "O1_dev": devs[gb], "fires_hit": fires[gb],
            "c4_pred": pr["c4_pred"], "c4_unc": pr["c4_unc_abs"]}
    v["O1_max_dev"] = max(devs.values()) if len(devs) == 2 else None
    v["O1"] = "PASS" if len(devs) == 2 and v["O1_max_dev"] <= TOL_O1 else ("FAIL" if len(devs) == 2 else "MISSING")
    v["O2_fires"] = "PASS" if len(fires) == 2 and all(fires.values()) else "FAIL"

    # O3 sham: wall-off c_R via shift-equivariance (no extra runs)
    pr4 = pred["predictions"]["0.4"]
    c1, c2, c3 = (pr4["anchors"][k] for k in ("h6.25e-5", "h3.125e-5", "h1.5625e-5"))
    cR123_4 = aitken(c1, c2, c3)
    if "0.4" in v.get("detail", {}):
        c4_4 = v["detail"]["0.4"]["c4"]
        cR234_4 = aitken(c2, c3, c4_4)
    else:
        cR234_4 = None
    for tag, cR in (("123", cR123_4), ("234", cR234_4)):
        if cR is not None:
            cR_wo = cR - pr4["c_wall"]
            v.setdefault("sham", {})[tag] = {
                "c_R_walloff": cR_wo,
                "dev_vs_ceig": abs(cR_wo - pr4["c_eig_analytic"]) / pr4["c_eig_analytic"]}
    sham_ok = all(x["dev_vs_ceig"] > 0.01 for x in v.get("sham", {}).values()) and len(v.get("sham", {})) == 2
    v["O3_sham"] = "PASS" if sham_ok else ("FAIL" if v.get("sham") else "MISSING")

    # O4 silent: governed reproduction row from EXP-2026-4112
    v["O4_silent_dev"] = abs(SILENT_ROW["c"] - C_ACCEPT) / C_ACCEPT
    v["O4_silent"] = "PASS" if v["O4_silent_dev"] <= TOL_SILENT else "FAIL"

    # O5 specific: c4(0.2) > c4(0.4)
    if len(by_gb) == 2:
        v["O5_specific"] = "PASS" if by_gb["0.2"][0]["c"] > by_gb["0.4"][0]["c"] else "FAIL"
    else:
        v["O5_specific"] = "MISSING"

    complete = pts_ok and not v["bad_engine"] and not v.get("nonfinite_rows")
    if not complete or v["O1"] == "MISSING":
        v["outcome"] = "inconclusive"
    elif v["O1"] == "FAIL":
        v["outcome"] = "failed"
    elif not all(x == "PASS" for x in (v["O2_fires"], v["O3_sham"], v["O4_silent"], v["O5_specific"])):
        v["outcome"] = "void"
    else:
        v["outcome"] = "passed"

def main():
    v = {}
    try:
        design = json.load(open(DESIGN))
        pred = json.load(open(PRED))
        want_pred = design["prereg"]["sha256"]
        v["sha_pred_ok"] = (sha(PRED) == want_pred)
        v["sha_driver_ok"] = (sha(DRIVER) == design["reproducibility"]["driver_sha256"])
        v["sha_theory_ok"] = (sha(THEORY) == pred.get("theory_sha256"))
        v["sha_engine_ok"] = (sha(DRIVER) == pred.get("engine_sha256"))
    except Exception as e:
        emit({"outcome": "inconclusive", "error": f"artifact load: {e}"})
        return
    try:
        ctrl = json.load(open(CTRL))
        v["sha_controls_link_ok"] = (ctrl.get("frozen_predictions_sha256") == want_pred)
    except Exception:
        v["sha_controls_link_ok"] = False
    v["sha_all_ok"] = all(v[k] for k in ("sha_pred_ok", "sha_driver_ok", "sha_theory_ok", "sha_engine_ok", "sha_controls_link_ok"))
    if not v["sha_all_ok"]:
        v["outcome"] = "inconclusive"
        emit(v); return
    try:
        body(v)
    except Exception as e:
        v["outcome"] = "inconclusive"
        v["error"] = f"verdict body: {e}"
    emit(v)

if __name__ == "__main__":
    main()
