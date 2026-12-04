#!/usr/bin/env python3
# verdicts_dq7r.py — вердикты O1/O2 D-Q7r-PIPE против ЗАМОРОЖЕННЫХ порогов.
# sha256-гейт predictions ДО расчётов; Айткен по замороженному определению
# (den=0 -> c_R:=c3); NOT-MEASURED (контингенция (а)) не выносит вердикт.
import hashlib
import json
import os
import sys

FROZEN_PRED_SHA = "a363f0f8f66c761bfd65e6176b4da8317900f21d7c867ceebdd9d55d07062222"
ANCHORS_CONST = {
    0.4: {"c1": 2.5510310816291653e-07, "c2": 2.550891353418601e-07,
          "c_eig": 2.570560610586918e-07},
    0.8: {"c1": 2.5462593544639414e-07, "c2": 2.553339034043009e-07,
          "c_eig": 2.54241587395713e-07},
}
H3 = 1.5625e-05
THRESH_O1 = 0.015
THRESH_O2 = 0.010
GBS = [0.4, 0.8]
EXPER_C3 = {0.4: 2.5714251695270667e-07, 0.8: 2.540655681020768e-07}
REPRO_TOL = 1e-9

def aitken(c1, c2, c3):
    den = (c3 - c2) - (c2 - c1)
    if den == 0:
        return c3
    return c3 - (c3 - c2) ** 2 / den

def load_points(path):
    points = []
    with open(path, "r", encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            gb = rec.get("gb", rec.get("gamma_b", rec.get("g")))
            h = rec.get("h", rec.get("h_step"))
            c = rec.get("c", rec.get("c_value", rec.get("rate")))
            if gb is None or h is None or c is None:
                sys.exit(f"points line {ln}: нет ключей gb/h/c: {rec!r}")
            conv = rec.get("converged", rec.get("conv", None))
            points.append({"gb": float(gb), "h": float(h), "c": float(c),
                           "converged": conv,
                           "iterations": rec.get("iterations", rec.get("iters", None)),
                           "raw": rec})
    return points

def compute(gb, c3, anchors):
    c1, c2, c_eig = anchors["c1"], anchors["c2"], anchors["c_eig"]
    o1_rel = abs(c3 - c2) / abs(c2)
    c_R = aitken(c1, c2, c3)
    o2_rel = abs(c_R - c_eig) / abs(c_eig)
    return {"gb": gb, "c1_frozen": c1, "c2_frozen": c2, "c3_measured": c3,
            "c_eig_frozen": c_eig,
            "O1_rel_dev": o1_rel, "O1_threshold": THRESH_O1, "O1_pass": o1_rel <= THRESH_O1,
            "O2_c_R": c_R, "O2_rel_dev": o2_rel, "O2_threshold": THRESH_O2,
            "O2_pass": o2_rel <= THRESH_O2,
            "aitken_denominator": (c3 - c2) - (c2 - c1),
            "aitken_degenerate": ((c3 - c2) - (c2 - c1)) == 0}

def selftest():
    c1, c2, c3 = 2.5509e-07, 2.5510e-07, 2.55105e-07
    d1, d2 = c2 - c1, c3 - c2
    den = d2 - d1
    expect = c3 - d2 ** 2 / den
    got = aitken(c1, c2, c3)
    assert abs(got - expect) < 1e-22, (got, expect)
    assert got > c3
    assert aitken(1.0, 2.0, 3.0) == 3.0
    r = compute(0.4, c3, ANCHORS_CONST[0.4])
    assert abs(r["O1_rel_dev"] - abs(c3 - 2.550891353418601e-07) / 2.550891353418601e-07) < 1e-15
    print("SELFTEST OK")
    return 0

def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--selftest":
        return selftest()
    dq7r_dir = sys.argv[1] if len(sys.argv) > 1 else "/root/exper-work/dq7r-pipe"
    with open(os.path.join(dq7r_dir, "predictions_dq7r_pipe.json"), "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    if sha != FROZEN_PRED_SHA:
        sys.exit(f"FREEZE VIOLATION: sha {sha} != {FROZEN_PRED_SHA}")
    print(f"freeze OK: {sha[:16]}...")
    points_path = os.path.join(dq7r_dir, "dq7r_pipe_points.jsonl")
    if not os.path.exists(points_path):
        sys.exit("dq7r_pipe_points.jsonl не существует: точки ещё не завершены")
    points = load_points(points_path)
    print(f"points loaded: {len(points)}")
    results, missing, not_measured = [], [], []
    for gb in GBS:
        cand = [p for p in points if abs(p["gb"] - gb) < 1e-12 and abs(p["h"] - H3) < 1e-14]
        if not cand:
            missing.append(gb)
            continue
        if len(cand) > 1:
            sys.exit(f"ДУБЛЬ точки gb={gb} h={H3}: {cand!r}")
        p = cand[-1]
        if p.get("converged") is False:
            print(f"NOT-MEASURED: gb={gb} converged=false (контингенция (а))")
            not_measured.append(gb)
            continue
        r = compute(gb, p["c"], ANCHORS_CONST[gb])
        c3 = p["c"]
        r["repro_rel_dev"] = abs(c3 - EXPER_C3[gb]) / abs(EXPER_C3[gb])
        r["repro_pass"] = r["repro_rel_dev"] <= REPRO_TOL
        r["O3_overshoot"] = not (min(ANCHORS_CONST[gb]["c1"], ANCHORS_CONST[gb]["c2"], c3) - 0.005 * ANCHORS_CONST[gb]["c_eig"]
                                 <= r["O2_c_R"] <=
                                 max(ANCHORS_CONST[gb]["c1"], ANCHORS_CONST[gb]["c2"], c3) + 0.005 * ANCHORS_CONST[gb]["c_eig"])
        r["direct_dev"] = abs(c3 - ANCHORS_CONST[gb]["c_eig"]) / abs(ANCHORS_CONST[gb]["c_eig"])
        results.append(r)
    for r in results:
        print(f"gb={r['gb']}: O1={r['O1_rel_dev']*100:.4f}% "
              f"({'PASS' if r['O1_pass'] else 'FAIL'} <= {THRESH_O1*100:.1f}%) | "
              f"O2 c_R={r['O2_c_R']:.6e} dev={r['O2_rel_dev']*100:.4f}% "
              f"({'PASS' if r['O2_pass'] else 'FAIL'} <= {THRESH_O2*100:.1f}%)")
    status = {"complete": len(results) == len(GBS) and not missing and not not_measured,
              "missing_gb": missing, "not_measured_gb": not_measured,
              "O1_all_pass": bool(results) and all(r["O1_pass"] for r in results)
                             and not missing and not not_measured,
              "O2_all_pass": bool(results) and all(r["O2_pass"] for r in results)
                             and not missing and not not_measured}
    out = {"experiment": "D-Q7r-PIPE", "frozen_predictions_sha256": FROZEN_PRED_SHA,
           "thresholds": {"O1": THRESH_O1, "O2": THRESH_O2},
           "gb_results": results, "status": status}
    with open(os.path.join(dq7r_dir, "verdicts_dq7r_pipe.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"complete={status['complete']} O1={status['O1_all_pass']} O2={status['O2_all_pass']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
