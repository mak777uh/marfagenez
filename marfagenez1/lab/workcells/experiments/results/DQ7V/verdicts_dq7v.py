# verdicts_dq7v.py — вердикты EXP-2026-4117 (DQ7V) v3 по dq7v_points.jsonl.
# v3 (review round1): governance-manifest проверки (cardinality/engine/sha),
# NM-aware endpoints (complex principal -> NOT-MEASURED, не floor),
# prereg-consistency только на measured-ячейках, bootstrap CI для alpha,
# interpretation генерируется из вычисленных полей.
import json, math, os, hashlib
import numpy as np

PIPE = os.path.dirname(os.path.abspath(__file__))
PTS = os.path.join(PIPE, "dq7v_points.jsonl")
DRV = os.path.join(PIPE, "dq7v.py")
PRED = os.path.join(PIPE, "predictions_dq7v.json")
CTRL = os.path.join(PIPE, "controls.json")
OUT = os.path.join(PIPE, "verdicts_dq7v.json")
ENGINE = "dq7v3"
PES = (10.0, 25.0, 50.0, 75.0, 100.0)
NS = (32, 64, 128)
NM_IM_RE = 1e-8

def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()

def load():
    rows = [json.loads(l) for l in open(PTS)]
    pred = json.load(open(PRED))
    ctrl = json.load(open(CTRL))
    return rows, pred, ctrl

def governance(rows, pred, ctrl):
    """Frozen exclusion_rules: дубли/пропуски строк, чужой engine, sha-несовпадение -> inconclusive."""
    problems = []
    for r in rows:
        if r.get("engine") != ENGINE:
            problems.append({"issue": "engine", "got": r.get("engine"), "row": r.get("kind")})
    def uniq(keyfn, want, label):
        keys = [keyfn(r) for r in rows if r.get("kind") == label]
        if len(keys) != len(set(keys)):
            problems.append({"issue": "duplicate_rows", "kind": label})
        if len(set(keys)) != want:
            problems.append({"issue": "cardinality", "kind": label, "got": len(set(keys)), "want": want})
    uniq(lambda r: (r.get("Pe"), r.get("N")), 15, "floor")
    uniq(lambda r: (r.get("Pe"), r.get("N")), 15, "manuf")
    uniq(lambda r: r.get("Pe"), 5, "sham")
    uniq(lambda r: r.get("Pe"), 1, "specific")
    n_sil = sum(1 for r in rows if r.get("kind") == "silent")
    if n_sil < 1:
        problems.append({"issue": "cardinality", "kind": "silent", "got": n_sil, "want": ">=1"})
    kinds = {r.get("kind") for r in rows}
    if kinds != {"floor", "manuf", "sham", "specific", "silent"}:
        problems.append({"issue": "unexpected_kinds", "got": sorted(kinds)})
    if sha256(DRV) != pred.get("engine_sha256"):
        problems.append({"issue": "driver_sha", "want": pred.get("engine_sha256"), "got": sha256(DRV)})
    if sha256(PRED) != ctrl.get("frozen_predictions_sha256"):
        problems.append({"issue": "predictions_sha",
                         "want": ctrl.get("frozen_predictions_sha256"), "got": sha256(PRED)})
    return problems

def is_measured(r):
    return bool(r.get("measured")) and (r.get("im_over_re") or 0.0) <= NM_IM_RE \
        and r.get("floor_rel") is not None

def alpha_fit(xs, ys, boot=1000, seed=7):
    xs = np.asarray(xs); ys = np.asarray(ys)
    A = np.vstack([xs, np.ones_like(xs)]).T
    slope, intercept = np.linalg.lstsq(A, ys, rcond=None)[0]
    resid = ys - (slope * xs + intercept)
    dof = max(len(xs) - 2, 1)
    s2 = float(resid @ resid) / dof
    se = math.sqrt(s2 / float(((xs - xs.mean()) ** 2).sum())) if len(xs) > 2 else float("nan")
    ols_ci = [float(slope - 1.96 * se), float(slope + 1.96 * se)] if len(xs) > 2 else [None, None]
    rng = np.random.default_rng(seed)
    boots = []
    n = len(xs)
    for _ in range(boot):
        idx = rng.integers(0, n, n)
        if len(set(idx.tolist())) < 2:
            continue
        try:
            b = np.linalg.lstsq(A[idx], ys[idx], rcond=None)[0]
            boots.append(float(b[0]))
        except Exception:
            pass
    boot_ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))] if len(boots) >= 20 else [None, None]
    r2 = float(1 - (resid @ resid) / ((ys - ys.mean()) ** 2).sum()) if len(xs) > 1 and float(((ys - ys.mean()) ** 2).sum()) > 0 else None
    return {"alpha": float(slope), "alpha_ci95_ols": ols_ci, "alpha_ci95_boot": boot_ci,
            "n_points": int(n), "r2": r2, "resamples_used": len(boots)}

def main():
    rows, pred, ctrl = load()
    v = {"experiment": "EXP-2026-4117", "engine": ENGINE, "prereg": "predictions_dq7v.json v3"}

    gov_problems = governance(rows, pred, ctrl)
    v["governance"] = {"pass": not gov_problems, "problems": gov_problems}

    floors = {(r["Pe"], r["N"]): r for r in rows if r.get("kind") == "floor"}
    manufs = {(r["Pe"], r["N"]): r.get("err_rel") for r in rows if r.get("kind") == "manuf"}
    shams = [r for r in rows if r.get("kind") == "sham"]
    spec = [r for r in rows if r.get("kind") == "specific"]
    silents = [r for r in rows if r.get("kind") == "silent"]

    def floor_measured(pe, n):
        r = floors.get((pe, n))
        return r is not None and is_measured(r)

    # ---- O7 fires
    fires_bad = []
    for pe in PES:
        for n in NS:
            e = manufs.get((pe, n))
            r = floors.get((pe, n))
            if r is None or e is None:
                fires_bad.append({"Pe": pe, "N": n, "issue": "missing"}); continue
            if is_measured(r):
                bound = max(100.0 * r["floor_rel"], 1e-12)
            else:
                bound = 1e-12
            if not (0.0 < e <= bound):
                fires_bad.append({"Pe": pe, "N": n, "err": e, "bound": bound,
                                  "measured": is_measured(r)})
    v["O7_fires"] = {"pass": not fires_bad, "bad": fires_bad[:8]}

    # ---- O6 silent: все silent-строки vs governed (50,64)
    gov64 = floors.get((50.0, 64))
    sil_bad = []
    for s in silents:
        if not (gov64 and s.get("lambda_re") == gov64.get("lambda_re")
                and s.get("lambda_im") == gov64.get("lambda_im")
                and s.get("floor_rel") == gov64.get("floor_rel")
                and s.get("measured") == gov64.get("measured")):
            sil_bad.append(s)
    v["O6_silent"] = {"pass": bool(silents) and not sil_bad and gov64 is not None,
                      "n_silent": len(silents), "bad": len(sil_bad)}

    # ---- O1: floor(75)/floor(10) >= 100 на каждом evaluable N
    o1 = {}
    for n in NS:
        m75, m10 = floor_measured(75.0, n), floor_measured(10.0, n)
        f10 = floors[(10.0, n)]["floor_rel"] if (10.0, n) in floors else None
        if m75 and m10 and f10 and f10 > 0:
            ratio = floors[(75.0, n)]["floor_rel"] / f10
            o1[n] = {"status": "evaluable", "ratio": ratio, "pass": ratio >= 100.0}
        else:
            o1[n] = {"status": "not_evaluable",
                     "reason": f"Pe75_N{n} measured={m75}, Pe10_N{n} measured={m10}, floor10={f10}"}
    ev = [x for x in o1.values() if x["status"] == "evaluable"]
    v["O1_floor_grows_Pe"] = {"per_N": o1,
        "pass": bool(ev) and all(x["pass"] for x in ev),
        "n_evaluable": len(ev)}

    # ---- O2: floor(128)/floor(32) per Pe vs [0.3,3] на evaluable Pe
    o2 = {}
    for pe in PES:
        m32, m128 = floor_measured(pe, 32), floor_measured(pe, 128)
        if m32 and m128:
            f32 = floors[(pe, 32)]["floor_rel"]; f128 = floors[(pe, 128)]["floor_rel"]
            ratio = f128 / f32 if f32 > 0 else float("inf")
            o2[pe] = {"status": "evaluable", "ratio": ratio,
                      "in_band": 0.3 <= ratio <= 3.0}
        else:
            o2[pe] = {"status": "not_evaluable",
                      "reason": f"Pe{int(pe)}_N32 measured={m32}, Pe{int(pe)}_N128 measured={m128}"}
    ev2 = [x for x in o2.values() if x["status"] == "evaluable"]
    v["O2_floor_N_band"] = {"per_Pe": o2,
        "pass_all_evaluable": bool(ev2) and all(x["in_band"] for x in ev2),
        "n_evaluable": len(ev2)}

    # ---- O3 alpha: log-log fit на measured-ячейках каждого N
    v["O3_alpha"] = {}
    for n in NS:
        xs, ys = [], []
        for pe in PES:
            if floor_measured(pe, n):
                xs.append(math.log(pe)); ys.append(math.log(floors[(pe, n)]["floor_rel"]))
        if len(xs) >= 3:
            v["O3_alpha"][str(n)] = alpha_fit(xs, ys)
        else:
            v["O3_alpha"][str(n)] = {"status": "not_estimable", "n_points": len(xs),
                                     "reason": "n<3 measured cells"}

    # ---- O4 specific: gated legs (8,16) и (16,32) на measured cells
    sp = spec[0] if spec else {}
    errs = {int(k): val for k, val in (sp.get("errs") or {}).items()}
    legs = [(8, 16), (16, 32)]
    leg_res = []
    for a, b in legs:
        ea, eb = errs.get(a), errs.get(b)
        if ea is None or eb is None or eb <= 0:
            leg_res.append({"leg": f"{a}->{b}", "status": "not_evaluable",
                            "err_a": ea, "err_b": eb})
        else:
            ratio = ea / eb
            leg_res.append({"leg": f"{a}->{b}", "status": "evaluable",
                            "ratio": ratio, "pass": ratio >= 4.0})
    measurable = [l for l in leg_res if l["status"] == "evaluable"]
    if not measurable:
        spec_status = "not_evaluable"
    elif all(l["pass"] for l in measurable):
        spec_status = "pass"
    else:
        spec_status = "fail"
    v["O4_specific"] = {"legs": leg_res, "status": spec_status,
                        "pass": spec_status == "pass"}

    # ---- O5 sham
    ratios = [r.get("ratio") for r in shams if r.get("ratio") is not None]
    v["O5_sham"] = {"min_ratio": min(ratios) if ratios else None, "n": len(ratios),
                    "per_Pe": {r["Pe"]: r.get("ratio") for r in shams},
                    "pass": len(ratios) == 5 and min(ratios) > 2.0}

    # ---- NOT-MEASURED cells
    nm = [{"Pe": pe, "N": n, "im_over_re": floors[(pe, n)].get("im_over_re")}
          for pe in PES for n in NS
          if (pe, n) in floors and not is_measured(floors[(pe, n)])]
    v["not_measured_cells"] = nm
    v["not_measured_count"] = len(nm)

    # ---- prereg consistency: measured -> factor 3; NM-expected -> governed NM
    cells = (pred.get("floor_predictions") or {}).get("cells") or {}
    expect_nm = set((pred.get("floor_predictions") or {}).get("expect_not_measured") or [])
    mism = []
    for pe in PES:
        for n in NS:
            key = f"Pe{int(pe)}_N{n}"
            r = floors.get((pe, n))
            if r is None:
                mism.append({"cell": key, "issue": "missing_row"}); continue
            pv = cells.get(key)
            m = is_measured(r)
            if key in expect_nm or pv is None:
                if m:
                    mism.append({"cell": key, "issue": "expected_NM_but_measured",
                                 "floor_rel": r.get("floor_rel")})
            else:
                if not m:
                    mism.append({"cell": key, "issue": "expected_measured_but_NM",
                                 "im_over_re": r.get("im_over_re")}); continue
                got = r["floor_rel"]
                if not (pv / 3.0 <= got <= pv * 3.0):
                    mism.append({"cell": key, "pred": pv, "got": got})
    v["prereg_consistency"] = {"mismatches": mism, "pass": not mism}

    # ---- floor table (primary deliverable)
    v["floor_table"] = {}
    for pe in PES:
        for n in NS:
            r = floors.get((pe, n), {})
            m = is_measured(r)
            v["floor_table"][f"Pe{int(pe)}_N{n}"] = {
                "measured": m,
                "floor_rel": r.get("floor_rel") if m else None,
                "floor_abs": r.get("floor_abs") if m else None,
                "floor_c": r.get("floor_c") if m else None,
                "im_over_re": r.get("im_over_re"),
                "lambda_re": r.get("lambda_re"),
                "lambda_im": r.get("lambda_im"),
                "lambda_exact": r.get("lambda_exact"),
                "cond_M": r.get("cond_M"),
            }

    # ---- interpretation из вычисленных полей (не hardcoded)
    o1p = v["O1_floor_grows_Pe"]
    o2p = v["O2_floor_N_band"]
    o1_ratios = {n: round(x["ratio"], 3) for n, x in o1.items() if x["status"] == "evaluable"}
    o2_info = {str(int(pe)): (round(x["ratio"], 3) if x["status"] == "evaluable" else "NM")
               for pe, x in o2.items()}
    alpha_info = {n: (round(a["alpha"], 2) if "alpha" in a else "n/a")
                  for n, a in v["O3_alpha"].items()}
    v["interpretation"] = (
        f"NOT-MEASURED ячеек: {v['not_measured_count']} (complex principal, im_over_re>1e-8): "
        f"{[f'Pe{c['Pe']:.0f}_N{c['N']}' for c in nm]}. "
        f"O1 floor(75)/floor(10): evaluable N={o1_ratios} -> pass={o1p['pass']}. "
        f"O2 floor(128)/floor(32): {o2_info}. "
        f"alpha по N: {alpha_info}. "
        "Вывод: пол измерим только там, где discrete principal вещественен; "
        "при Pe>=50 и N=32 и при Pe=100 на всех N<=128 коллокация не разрешает lambda_1 "
        "(principal комплексен) — floor как real-величина не существует, ячейки NOT-MEASURED. "
        "Для P-101: допуск k*floor(Pe,N) применим только в measured-области; "
        "в NM-области контролю на c_eig нужен другой решатель или N>>128."
    )

    # ---- verdict
    controls_ok = (v["O7_fires"]["pass"] and v["O6_silent"]["pass"] and v["O5_sham"]["pass"])
    if gov_problems:
        status = "inconclusive"
    elif not controls_ok or v["O4_specific"]["status"] == "fail":
        status = "void"
    elif v["O4_specific"]["status"] == "not_evaluable" \
            or v["not_measured_count"] > 3 or not v["prereg_consistency"]["pass"]:
        status = "inconclusive"
    elif o1p["pass"]:
        status = "passed"
    else:
        status = "failed"
    v["status"] = status
    v["controls_ok"] = controls_ok
    v["O1_supported"] = o1p["pass"]
    with open(OUT, "w") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(json.dumps({k: v[k] for k in ("status", "controls_ok", "O1_supported",
                                        "not_measured_count")}, ensure_ascii=False))
    print("gov:", v["governance"]["pass"], v["governance"]["problems"][:3])
    print("O1:", json.dumps(v["O1_floor_grows_Pe"], ensure_ascii=False)[:500])
    print("O4:", v["O4_specific"]["status"], "O5 pass:", v["O5_sham"]["pass"],
          "O6 pass:", v["O6_silent"]["pass"], "O7 pass:", v["O7_fires"]["pass"])
    print("prereg:", v["prereg_consistency"]["pass"], v["prereg_consistency"]["mismatches"][:3])

if __name__ == "__main__":
    main()
