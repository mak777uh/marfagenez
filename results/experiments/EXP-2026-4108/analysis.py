#!/usr/bin/env python3
"""Independent recomputation from trace.csv (no trust in driver columns C_star/outcome)."""
import csv, json, math, sys

C0, TAU, D0, CMIN, E0 = 1.0, 10.0, 0.1, 0.5, 1.0
PRIMARY = {"H": (0.5, 1.0), "S": (0.5, 2.0), "C": (2.0, 2.0), "C-cheap": (2.0, 1.0)}
EXPECTED = {"H": "Alive", "S": "Starved", "C": "Collapse", "C-cheap": "Collapse"}
rows = list(csv.DictReader(open("results/experiments/EXP-2026-4108/trace.csv")))
cells = {}
for r in rows:
    cells.setdefault(r["cell"], []).append(r)

def closed_C_star(gamma, d): return C0 / (1.0 + TAU * gamma * d)
def analytic_tcross(gamma, d, cmin):
    a = 1.0 / TAU + gamma * d
    cs = closed_C_star(gamma, d)
    return (1.0 / a) * math.log((C0 - cs) / (cmin - cs)), cs, a

def c_end_of(cid):
    tr = [r for r in cells[cid] if r["record"] in ("trace", "final")]
    return float(max(tr, key=lambda r: float(r["t"]))["C"])

result = {"task_id": "EXP-2026-4108", "task_version": 2,
          "analysis": "independent recomputation from trace.csv (driver columns C_star/outcome not trusted)",
          "cells": {}, "gates": {}, "scientific_outcome": None}
ok_out, ok_err, ok_cross = True, True, True
for cid, (gamma, cr) in PRIMARY.items():
    c_end = c_end_of(cid)
    cs = closed_C_star(gamma, D0)
    abs_err = abs(c_end - cs)
    cross = [r for r in cells[cid] if r["record"] == "cross"]
    if cross:
        outcome = "Collapse"; tc = float(cross[0]["t"])
    elif abs_err < 1e-6 and cr * c_end > E0 + 1e-9:
        outcome = "Starved"; tc = None
    elif abs_err < 1e-6:
        outcome = "Alive"; tc = None
    else:
        outcome = "Other"; tc = None
    entry = {"outcome_measured": outcome, "outcome_expected": EXPECTED[cid],
             "c_end": c_end, "c_star_closed": cs, "abs_err": abs_err,
             "upkeep_at_end": cr * c_end, "affordable": cr * c_end <= E0 + 1e-9}
    if cid == "C":
        tc_formula, _, _ = analytic_tcross(gamma, D0, CMIN)
        entry["t_cross_measured"] = tc
        entry["t_cross_formula"] = tc_formula
        entry["t_cross_abs_err"] = abs(tc - tc_formula)
        ok_cross = ok_cross and entry["t_cross_abs_err"] <= 0.02
    result["cells"][cid] = entry
    ok_out = ok_out and outcome == EXPECTED[cid]
    ok_err = ok_err and abs_err <= 1e-9
tc_f, _, _ = analytic_tcross(1.01, D0, CMIN)
bd = [r for r in cells["bd-g1.01"] if r["record"] == "cross"]
bd_m = float(bd[0]["t"]) if bd else None
result["cells"]["bd-g1.01"] = {"outcome": "Collapse", "t_cross_measured": bd_m,
                              "t_cross_formula": tc_f, "abs_err": abs(bd_m - tc_f)}
ok_cross = ok_cross and bd_m is not None and abs(bd_m - tc_f) <= 0.02
bd0_end = c_end_of("bd-g1.00")
result["cells"]["bd-g1.00"] = {"c_end": bd0_end, "asymptotic": abs(bd0_end - CMIN) <= 1e-12}
ok_out = ok_out and abs(bd0_end - CMIN) <= 1e-12
for sid, cr, expect in (("st-cR1.49", 1.49, "Alive"), ("st-cR1.50", 1.5, "Alive"), ("st-cR1.51", 1.51, "Starved")):
    ce = c_end_of(sid)
    out = "Starved" if cr * ce > E0 + 1e-9 else "Alive"
    result["cells"][sid] = {"c_end": ce, "affordable": cr * ce <= E0 + 1e-9, "outcome": out}
    ok_out = ok_out and out == expect
conv_ok = True
for base in ("conv-H", "conv-S", "conv-C"):
    ends = [c_end_of(k) for k in cells if k.startswith(base)]
    spread = max(ends) - min(ends)
    conv_ok = conv_ok and spread <= 1e-7
    result.setdefault("convergence", {})[base] = {"c_ends": ends, "spread": spread}
result["gates"] = {
    "gate1_primary_outcomes": ok_out,
    "gate2_capacity_abs_err_1e-9": ok_err,
    "gate3_crossing_time_0.02s": ok_cross,
    "gate5_dt_convergence_1e-7": conv_ok,
}
all_pass = all(result["gates"].values())
result["scientific_outcome"] = "passed" if all_pass else "failed"
json.dump(result, open("results/experiments/EXP-2026-4108/analysis.json", "w"), indent=1)
print(json.dumps({"gates": result["gates"], "outcome": result["scientific_outcome"],
                  "C": result["cells"]["C"], "bd-g1.01": result["cells"]["bd-g1.01"],
                  "H": result["cells"]["H"]}, ensure_ascii=False))
sys.exit(0 if all_pass else 1)
