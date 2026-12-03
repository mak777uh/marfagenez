# verdicts_dq7x.py — исходы EXP-2026-4115 (DQ7X) из dq7x_points.jsonl.
# Управляемый прогон: dq7x_points.jsonl содержит ТОЛЬКО post-freeze строки
# (smoke-файл архивирован в dq7x_points_smoke.jsonl до governed run).
# Проверки: sha артефактов, engine/N метки строк, реальность собственных
# значений, сравнение с ЗАМОРОЖЕННЫМИ c_eig_analytic из prereg.
import json, math, os, sys, hashlib

PIPE = os.path.dirname(os.path.abspath(__file__))
REPO = "/root/marfagenez"
PTS = os.path.join(PIPE, "dq7x_points.jsonl")
PRED = os.path.join(PIPE, "predictions_dq7x.json")
CTRL = os.path.join(PIPE, "controls.json")
DRIVER = os.path.join(PIPE, "cheb_dq7x.py")
RECON = os.path.join(REPO, "lab/workcells/experiments/results/DQ7P/recon_2166.json")
DESIGN = os.path.join(REPO, "docs/designs/EXP-DQ7X-F1.json")

TOL_O1 = 0.005
TOL_SHAM = 1e-9
TOL_FIRES = 1e-9
TOL_SPEC = 1e-6
TOL_SILENT = 1e-6
TOL_IMRE = 1e-8

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def emit(v):
    print(json.dumps(v, indent=1))
    try:
        json.dump(v, open(os.path.join(PIPE, "verdicts_dq7x.json"), "w"), indent=1)
    except Exception:
        pass

def body(v):
    rows = [json.loads(l) for l in open(PTS) if l.strip()]
    # engine tag check
    bad_engine = [r for r in rows if r.get("engine") != "cheb_dq7x1"]
    v["bad_engine_rows"] = len(bad_engine)

    def sel(kind, **kw):
        out = []
        for r in rows:
            if r.get("kind") != kind:
                continue
            if all(r.get(k) == val for k, val in kw.items()):
                out.append(r)
        return out

    pts = {}
    for r in sel("point"):
        if r.get("N") != 64:
            v.setdefault("bad_N_points", []).append(r.get("gb"))
            continue
        pts[str(r["gb"])] = r
    shams_all = sel("sham")
    shams = [r for r in shams_all if r.get("N") == 64 and r.get("N2") == 128]
    v["bad_N_sham"] = [r.get("gb") for r in shams_all if r not in shams]
    fires_all = sel("fires")
    fires = [r for r in fires_all if r.get("N") == 64]
    v["bad_N_fires"] = [r.get("gb") for r in fires_all if r not in fires]
    specs_all = sel("specific")
    specs = [r for r in specs_all if r.get("N") == 64]
    v["bad_N_specific"] = [r.get("lscale") for r in specs_all if r not in specs]

    # duplicates -> inconclusive (ambigous governed rows)
    from collections import Counter
    keys = Counter((r.get("kind"), str(r.get("gb")), str(r.get("lscale"))) for r in rows)
    dups = {str(k): c for k, c in keys.items() if c > 1}
    v["duplicate_rows"] = dups

    # reality check: im_over_re <= 1e-8 on every row used
    used = list(pts.values()) + shams + fires + specs
    im_bad = [r for r in used if r.get("im_over_re", 1.0) > TOL_IMRE]
    v["im_over_re_violations"] = len(im_bad)

    # O1 vs FROZEN analytic values
    pred = json.load(open(PRED))
    devs = {}
    for gb in ("0.2", "0.4", "0.8"):
        if gb in pts:
            c_an = pred["c_eig_analytic"][gb]
            devs[gb] = abs(pts[gb]["c_indep"] - c_an) / c_an
    v["O1_rel_devs"] = devs
    v["O1_max_dev"] = max(devs.values()) if len(devs) == 3 else None
    v["O1"] = "PASS" if len(devs) == 3 and v["O1_max_dev"] <= TOL_O1 else ("FAIL" if len(devs) == 3 else "MISSING")

    sd = [r["rel_diff"] for r in shams]
    v["O2_sham_max"] = max(sd) if sd else None
    v["O2"] = "PASS" if len(sd) == 3 and v["O2_sham_max"] <= TOL_SHAM else "FAIL"

    fd = [abs(r["rel_dev"]) for r in fires]
    v["O3_fires_max"] = max(fd) if fd else None
    v["O3"] = "PASS" if fd and v["O3_fires_max"] <= TOL_FIRES else "FAIL"

    sp = [abs(r["rel_dev"]) for r in specs]
    v["O4_specific_max"] = max(sp) if sp else None
    v["O4"] = "PASS" if len(sp) == 2 and v["O4_specific_max"] <= TOL_SPEC else "FAIL"

    v["O5"] = "PASS" if "0.2" in devs and devs["0.2"] <= TOL_SILENT else "FAIL"

    # completeness gate: exact expected governed row set, else inconclusive
    exp_pts = {"0.2", "0.4", "0.8"}
    exp_sham_gb = {"0.2", "0.4", "0.8"}
    exp_spec_ls = {"0.5", "2.0"}
    completeness = {
        "points_exact": set(pts.keys()) == exp_pts,
        "sham_exact": sorted(str(r.get("gb")) for r in shams) == sorted(exp_sham_gb) and len(shams) == 3,
        "fires_present": len(fires) == 1 and str(fires[0].get("gb")) == "0.4",
        "spec_exact": sorted(str(r.get("lscale")) for r in specs) == sorted(exp_spec_ls) and len(specs) == 2,
        "no_extra_rows": len(rows) == 3 + 3 + 1 + 2,
    }
    v["completeness"] = completeness
    complete = all(completeness.values())

    # outcome mapping per FROZEN design analysis_plan.exclusion_rules +
    # decision_delta (docs/designs/EXP-DQ7X-F1.json) and task falsification:
    #   sham FAIL -> failed (оценка зависит от разрешения -> гипотеза
    #   опровергнута, ослабление D-Q7); fires/silent/specific FAIL -> void;
    #   incomplete/dups/bad-engine/bad-N/im_over_re -> inconclusive.
    if (not complete or v["O1"] == "MISSING" or dups or v["bad_engine_rows"]
            or v.get("bad_N_points") or v.get("bad_N_sham")
            or v.get("bad_N_fires") or v.get("bad_N_specific")):
        v["outcome"] = "inconclusive"
    elif v["im_over_re_violations"]:
        v["outcome"] = "inconclusive"   # NOT-MEASURED rows
    elif v["O2"] == "FAIL":
        v["outcome"] = "failed"         # sham: оценка зависит от разрешения — falsified per spec
    elif not all(x == "PASS" for x in (v["O3"], v["O4"], v["O5"])):
        v["outcome"] = "void"           # инструмент негоден
    elif v["O1"] == "PASS":
        v["outcome"] = "passed"
    else:
        v["outcome"] = "failed"

def main():
    v = {}
    # --- artifact integrity ---
    try:
        design = json.load(open(DESIGN))
        pred = json.load(open(PRED))
        want_pred = design["prereg"]["sha256"]
        v["sha_pred_ok"] = (sha(PRED) == want_pred)
        v["sha_driver_ok"] = (sha(DRIVER) == design["reproducibility"]["driver_sha256"])
        v["sha_recon_ok"] = (sha(RECON) == pred.get("recon_sha256"))
        v["sha_engine_ok"] = (sha(DRIVER) == pred.get("engine_sha256"))
    except Exception as e:
        emit({"outcome": "inconclusive", "error": f"artifact load: {e}"})
        return
    # controls.json must point at the same frozen predictions
    try:
        ctrl = json.load(open(CTRL))
        v["sha_controls_link_ok"] = (ctrl.get("frozen_predictions_sha256") == want_pred)
    except Exception:
        v["sha_controls_link_ok"] = False
    v["sha_all_ok"] = all(v[k] for k in ("sha_pred_ok", "sha_driver_ok", "sha_recon_ok", "sha_engine_ok", "sha_controls_link_ok"))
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
