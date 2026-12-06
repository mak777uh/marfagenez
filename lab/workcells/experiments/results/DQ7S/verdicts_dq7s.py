#!/usr/bin/env python3
# verdicts_dq7s.py — вердикты O1/O2 D-Q7s против ЗАМОРОЖЕННЫХ порогов.
# sha256-гейт predictions ДО расчётов; Айтен по замороженному определению
# (den=0 -> c_R:=c3); NOT-MEASURED не выносит вердикт. Одна точка gb=0.2.
import hashlib
import json
import os
import sys

FROZEN_PRED_SHA = "964910c9ccd26caf12b57c8007d8ef4bdcb049674efa54b8ebc1046fc9a3918b"
ANCHORS = {"c1": 2.534922940311424e-07, "c2": 2.591377070170662e-07,
           "c_eig": 2.596499299515834e-07}
GB = 0.2
H3 = 1.5625e-05
THRESH_O1 = 0.015
THRESH_O2 = 0.010

def aitken(c1, c2, c3):
    den = (c3 - c2) - (c2 - c1)
    if den == 0:
        return c3
    return c3 - (c3 - c2) ** 2 / den

def selftest():
    c1, c2, c3 = ANCHORS["c1"], ANCHORS["c2"], 2.57e-07
    den = (c3 - c2) - (c2 - c1)
    expect = c3 - (c3 - c2) ** 2 / den
    assert abs(aitken(c1, c2, c3) - expect) < 1e-22
    assert aitken(1.0, 2.0, 3.0) == 3.0
    print("SELFTEST OK")
    return 0

def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--selftest":
        return selftest()
    dq7s_dir = sys.argv[1] if len(sys.argv) > 1 else "/root/exper-work/dq7s"
    with open(os.path.join(dq7s_dir, "predictions_dq7s.json"), "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    if sha != FROZEN_PRED_SHA:
        sys.exit(f"FREEZE VIOLATION: sha {sha} != {FROZEN_PRED_SHA}")
    print(f"freeze OK: {sha[:16]}...")
    points_path = os.path.join(dq7s_dir, "dq7s_points.jsonl")
    if not os.path.exists(points_path):
        sys.exit("dq7s_points.jsonl не существует: точка ещё не завершена")
    cands = []
    with open(points_path, encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if abs(float(rec.get("gb", -1)) - GB) < 1e-12 and abs(float(rec.get("h", -1)) - H3) < 1e-14:
                cands.append(rec)
    if not cands:
        sys.exit("точка gb=0.2 h=1.5625e-5 не найдена в points")
    if len(cands) > 1:
        sys.exit(f"ДУБЛЬ точки: {cands!r}")
    p = cands[-1]
    if p.get("converged") is False or "H" not in p:
        print("NOT-MEASURED: converged=false (контингенция (а) prereg)")
        out = {"experiment": "D-Q7s", "status": {"complete": False, "not_measured": True}}
        with open(os.path.join(dq7s_dir, "verdicts_dq7s.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
        return 0
    c3 = float(p["c"])
    c1, c2, c_eig = ANCHORS["c1"], ANCHORS["c2"], ANCHORS["c_eig"]
    o1_rel = abs(c3 - c2) / abs(c2)
    c_R = aitken(c1, c2, c3)
    o2_rel = abs(c_R - c_eig) / abs(c_eig)
    res = {"gb": GB, "c1_frozen": c1, "c2_frozen": c2, "c3_measured": c3,
           "c_eig_frozen": c_eig,
           "O1_rel_dev": o1_rel, "O1_threshold": THRESH_O1, "O1_pass": o1_rel <= THRESH_O1,
           "O2_c_R": c_R, "O2_rel_dev": o2_rel, "O2_threshold": THRESH_O2,
           "O2_pass": o2_rel <= THRESH_O2,
           "aitken_denominator": (c3 - c2) - (c2 - c1),
           "aitken_degenerate": ((c3 - c2) - (c2 - c1)) == 0}
    print(f"gb={GB}: O1={o1_rel*100:.4f}% ({'PASS' if res['O1_pass'] else 'FAIL'} <= {THRESH_O1*100:.1f}%) | "
          f"O2 c_R={c_R:.6e} dev={o2_rel*100:.4f}% ({'PASS' if res['O2_pass'] else 'FAIL'} <= {THRESH_O2*100:.1f}%)")
    eps = {"c1": c1/c_eig - 1, "c2": c2/c_eig - 1, "c3": c3/c_eig - 1, "c_R": c_R/c_eig - 1}
    out = {"experiment": "D-Q7s", "frozen_predictions_sha256": FROZEN_PRED_SHA,
           "thresholds": {"O1": THRESH_O1, "O2": THRESH_O2},
           "gb_results": [res], "eps_res_exploratory": eps,
           "status": {"complete": True,
                      "O1_all_pass": res["O1_pass"], "O2_all_pass": res["O2_pass"]}}
    with open(os.path.join(dq7s_dir, "verdicts_dq7s.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"complete=True O1={res['O1_pass']} O2={res['O2_pass']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
