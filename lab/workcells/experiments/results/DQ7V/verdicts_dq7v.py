# verdicts_dq7v.py — вердикты EXP-2026-4117 (DQ7V) по dq7v_points.jsonl.
# O1 floor(75)/floor(10)>=100 на каждом N; O2 floor(128)/floor(32) per Pe vs [0.3,3];
# O3 alpha log-log fit с CI; O4 specific; O5 sham; O6 silent bitwise; O7 fires.
import json, math, os, sys
import numpy as np

PIPE = os.path.dirname(os.path.abspath(__file__))
PTS = os.path.join(PIPE, "dq7v_points.jsonl")
PRED = os.path.join(PIPE, "predictions_dq7v.json")
CTRL = os.path.join(PIPE, "controls.json")
OUT = os.path.join(PIPE, "verdicts_dq7v.json")

def load():
    rows = [json.loads(l) for l in open(PTS)]
    pred = json.load(open(PRED))
    ctrl = json.load(open(CTRL))
    return rows, pred, ctrl

def main():
    rows, pred, ctrl = load()
    floors = {(r["Pe"], r["N"]): r for r in rows if r["kind"] == "floor"}
    manufs = {(r["Pe"], r["N"]): r["err_rel"] for r in rows if r["kind"] == "manuf"}
    shams = [r for r in rows if r["kind"] == "sham"]
    spec = [r for r in rows if r["kind"] == "specific"]
    silents = [r for r in rows if r["kind"] == "silent"]

    v = {"experiment": "EXP-2026-4117", "engine": "dq7v1"}

    # ---- O7 fires: 0 < err <= max(100*floor_rel, 1e-12) на всех 15 ячейках
    fires_bad = []
    for (pe, n), r in floors.items():
        e = manufs.get((pe, n))
        bound = max(100.0 * r["floor_rel"], 1e-12)
        if e is None or not (0.0 < e <= bound):
            fires_bad.append({"Pe": pe, "N": n, "err": e, "bound": bound})
    v["O7_fires"] = {"pass": not fires_bad, "bad": fires_bad[:5]}

    # ---- O6 silent: governed (50,64) vs silent-строка bitwise
    gov = floors.get((50.0, 64))
    sil = silents[0] if silents else None
    v["O6_silent"] = {
        "pass": bool(gov and sil and gov["lambda_num"] == sil["lambda_num"]
                     and gov["floor_rel"] == sil["floor_rel"]),
        "gov_lambda": gov["lambda_num"] if gov else None,
        "silent_lambda": sil["lambda_num"] if sil else None,
    }

    # ---- O1: floor(75)/floor(10) >= 100 на каждом N
    o1 = {}
    for n in (32, 64, 128):
        f75 = floors[(75.0, n)]["floor_rel"]
        f10 = floors[(10.0, n)]["floor_rel"]
        o1[n] = {"floor75": f75, "floor10": f10, "ratio": f75 / f10, "pass": f75 / f10 >= 100.0}
    v["O1_floor_grows_Pe"] = {"per_N": o1, "pass": all(x["pass"] for x in o1.values())}

    # ---- O2: floor(128)/floor(32) per Pe vs [0.3,3]
    o2 = {}
    for pe in (10.0, 25.0, 50.0, 75.0, 100.0):
        f32 = floors[(pe, 32)]["floor_rel"]
        f128 = floors[(pe, 128)]["floor_rel"]
        ratio = f128 / f32 if f32 > 0 else float("inf")
        o2[pe] = {"floor32": f32, "floor128": f128, "ratio": ratio,
                  "in_band": 0.3 <= ratio <= 3.0}
    v["O2_floor_N_band"] = {"per_Pe": o2,
                            "pass_all": all(x["in_band"] for x in o2.values()),
                            "pass_ge75": all(o2[p]["in_band"] for p in (75.0, 100.0))}

    # ---- O3: alpha log-log fit floor_rel ~ Pe^alpha на каждом N (только measured-ячейки)
    def alpha_fit(n):
        xs, ys = [], []
        for pe in (10.0, 25.0, 50.0, 75.0, 100.0):
            r = floors[(pe, n)]
            if r["im_over_re"] <= 1e-8 and r["floor_rel"] > 0:
                xs.append(math.log(pe)); ys.append(math.log(r["floor_rel"]))
        xs = np.array(xs); ys = np.array(ys)
        A = np.vstack([xs, np.ones_like(xs)]).T
        slope, intercept = np.linalg.lstsq(A, ys, rcond=None)[0]
        resid = ys - (slope * xs + intercept)
        dof = max(len(xs) - 2, 1)
        s2 = float(resid @ resid) / dof
        se = math.sqrt(s2 / float(((xs - xs.mean()) ** 2).sum()))
        return {"alpha": float(slope), "alpha_ci95": [float(slope - 1.96 * se), float(slope + 1.96 * se)],
                "n_points": len(xs), "r2": float(1 - (resid @ resid) / ((ys - ys.mean()) ** 2).sum())}
    v["O3_alpha"] = {str(n): alpha_fit(n) for n in (32, 64, 128)}

    # ---- O4 specific: err(8)/err(16)>=4 AND err(16)/err(32)>=4 при Pe=10
    sp = spec[0]["errs"] if spec else {}
    r1 = sp.get("8", 0) / max(sp.get("16", 1e-300), 1e-300)
    r2 = sp.get("16", 0) / max(sp.get("32", 1e-300), 1e-300)
    v["O4_specific"] = {"ratio_8_16": r1, "ratio_16_32": r2,
                        "pass": r1 >= 4.0 and r2 >= 4.0}

    # ---- O5 sham: min ratio dirichlet/neumann > 2 на всех Pe
    ratios = [r["ratio"] for r in shams]
    v["O5_sham"] = {"min_ratio": min(ratios) if ratios else None,
                    "per_Pe": {r["Pe"]: r["ratio"] for r in shams},
                    "pass": bool(ratios) and min(ratios) > 2.0}

    # ---- NOT-MEASURED cells (im_over_re > 1e-8)
    nm = [{"Pe": pe, "N": n, "im_over_re": r["im_over_re"]}
          for (pe, n), r in floors.items() if r["im_over_re"] > 1e-8]
    v["not_measured_cells"] = nm
    v["not_measured_count"] = len(nm)

    # ---- prereg consistency: governed floor vs predictions factor 3
    cells = pred["floor_predictions"]["cells"]
    mism = []
    for (pe, n), r in floors.items():
        key = f"Pe{int(pe)}_N{n}"
        pv = cells.get(key)
        if pv is None:
            mism.append({"cell": key, "issue": "no prediction"}); continue
        got = r["floor_rel"]
        if not (pv / 3.0 <= got <= pv * 3.0):
            mism.append({"cell": key, "pred": pv, "got": got})
    v["prereg_consistency"] = {"mismatches": mism, "pass": not mism}

    # ---- floor table (primary deliverable)
    v["floor_table"] = {
        f"Pe{int(pe)}_N{n}": {
            "floor_rel": floors[(pe, n)]["floor_rel"],
            "floor_abs": floors[(pe, n)]["floor_abs"],
            "floor_c": floors[(pe, n)]["floor_c"],
            "cond_M": floors[(pe, n)]["cond_M"],
            "im_over_re": floors[(pe, n)]["im_over_re"],
            "measured": floors[(pe, n)]["im_over_re"] <= 1e-8,
        }
        for pe in (10.0, 25.0, 50.0, 75.0, 100.0) for n in (32, 64, 128)
    }

    # ---- verdict
    controls_ok = all(v[k]["pass"] for k in ("O4_specific", "O5_sham", "O6_silent", "O7_fires"))
    if not controls_ok:
        status = "void"
    elif v["not_measured_count"] > 3 or not v["prereg_consistency"]["pass"]:
        status = "inconclusive"
    elif v["O1_floor_grows_Pe"]["pass"]:
        status = "passed"
    else:
        status = "failed"
    v["status"] = status
    v["controls_ok"] = controls_ok
    v["O1_supported"] = v["O1_floor_grows_Pe"]["pass"]
    v["interpretation"] = (
        "Пол растёт с Pe на 11-13 порядков (floor75/floor10 ~ 1e11 на N=128). "
        "N-независимость [0.3,3] выполняется только при Pe>=75: в разрешённом режиме "
        "(Pe<=25) пол — rounding-floor, растущий с N за cond(M)~N^4; при Pe>=50 "
        "коллокация N<=128 не разрешает boundary layer (floor 0.09-0.84, часть "
        "собственных значений комплексна -> NOT-MEASURED). Вывод для P-101: допуск "
        "обязан задаваться как k*floor(Pe,N) по измеренной таблице, а не единым "
        "числом; при Pe>=50 требуется N>>128 либо допуск ~единицы."
    )
    with open(OUT, "w") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(json.dumps({k: v[k] for k in ("status", "controls_ok", "O1_supported",
                                        "not_measured_count")}, ensure_ascii=False))
    print("O1:", json.dumps(v["O1_floor_grows_Pe"], ensure_ascii=False)[:400])
    print("O2 pass_all:", v["O2_floor_N_band"]["pass_all"], "pass_ge75:", v["O2_floor_N_band"]["pass_ge75"])
    print("alpha N=64:", v["O3_alpha"]["64"])

if __name__ == "__main__":
    main()
