#!/usr/bin/env python3
"""Build dq7_synthesis.json for EXP-2026-4111 from immutable source snapshots.

Reads only files under results/experiments/EXP-2026-4111/sources/ and writes
dq7_synthesis.json next to this script. No network, no wall-clock dependence
except generated_at.
"""
import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "sources"
OUT = HERE / "dq7_synthesis.json"

H = {"c1": 6.25e-05, "c2": 3.125e-05, "c3": 1.5625e-05}
GBS = [0.2, 0.4, 0.8]


def load_json(name):
    return json.loads((SRC / name).read_text(encoding="utf-8"))


def load_jsonl(name):
    rows = []
    for line in (SRC / name).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def gbkey(gb):
    return "%g" % gb


def find_point(rows, gb, h):
    hits = [r for r in rows
            if abs(float(r["gb"]) - gb) < 1e-12 and abs(float(r["h"]) - h) < 1e-14]
    if len(hits) != 1:
        raise SystemExit(f"expected exactly one point gb={gb} h={h}, got {len(hits)}")
    return hits[0]


def aitken(c1, c2, c3):
    den = (c3 - c2) - (c2 - c1)
    if den == 0:
        return c3, den, True
    return c3 - (c3 - c2) ** 2 / den, den, False


def close(a, b, rel=0.0, abs_tol=0.0):
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_tol)


def main():
    atlas = load_json("dq7o_atlas_summary.json")
    h03125 = load_json("dq7o_h03125_result.json")
    recon = load_json("dq7p_recon_2166.json")
    dq7q = load_jsonl("dq7q_points.jsonl")
    dq7r_pred = load_json("dq7r_predictions.json")
    dq7r_verdicts = load_json("dq7r_verdicts.json")
    dq7r_points = load_jsonl("dq7r_points.jsonl")
    dq7s_pred = load_json("dq7s_predictions.json")
    dq7s_verdicts = load_json("dq7s_verdicts.json")
    dq7s_points = load_jsonl("dq7s_points.jsonl")

    rows = []
    checks = {"anchors_match_predictions": True, "verdicts_recomputed_match": True,
              "points_unique": True}
    verdict_by_gb = {}
    for gb in (0.4, 0.8):
        verdict_by_gb[gb] = next(r for r in dq7r_verdicts["gb_results"]
                                 if abs(r["gb"] - gb) < 1e-12)
    verdict_by_gb[0.2] = next(r for r in dq7s_verdicts["gb_results"]
                              if abs(r["gb"] - 0.2) < 1e-12)

    for gb in GBS:
        k = gbkey(gb)
        c1 = float(atlas["per_gb"][k]["c"]["6.25e-05"])
        c_eig = float(recon[k]["c_eig"])
        if gb == 0.2:
            c2 = float(h03125["c"])
            c3 = float(find_point(dq7s_points, gb, H["c3"])["c"])
            pred = dq7s_pred["frozen_anchors"][k]
            points_file = "sources/dq7s_points.jsonl"
            verdict_file = "sources/dq7s_verdicts.json"
            pred_file = "sources/dq7s_predictions.json"
            c2_source = {"file": "sources/dq7o_h03125_result.json",
                         "jsonpath": "c",
                         "note": "post-hoc D-Q7o O1 border refinement, gb=0.2"}
        else:
            c2 = float(find_point(dq7q, gb, H["c2"])["c"])
            c3 = float(find_point(dq7r_points, gb, H["c3"])["c"])
            pred = dq7r_pred["frozen_anchors"][k]
            points_file = "sources/dq7r_points.jsonl"
            verdict_file = "sources/dq7r_verdicts.json"
            pred_file = "sources/dq7r_predictions.json"
            c2_source = {"file": "sources/dq7q_points.jsonl",
                         "selector": {"gb": gb, "h": H["c2"]},
                         "note": "D-Q7q h=3.125e-5 point"}

        for name, got, want in (("c1_h625", c1, pred["c1_h625"]),
                                ("c2_h3125", c2, pred["c2_h3125"]),
                                ("c_eig", c_eig, pred["c_eig"])):
            if not close(got, want, rel=0.0, abs_tol=0.0):
                checks["anchors_match_predictions"] = False
                raise SystemExit(f"anchor mismatch gb={gb} {name}: {got!r} != {want!r}")

        c_R, den, degenerate = aitken(c1, c2, c3)
        o1 = abs(c3 - c2) / abs(c2)
        o2 = abs(c_R - c_eig) / abs(c_eig)
        v = verdict_by_gb[gb]
        for key, got, want in (("c3_measured", c3, v["c3_measured"]),
                               ("O2_c_R", c_R, v["O2_c_R"]),
                               ("O1_rel_dev", o1, v["O1_rel_dev"]),
                               ("O2_rel_dev", o2, v["O2_rel_dev"])):
            if not close(got, want, rel=1e-12, abs_tol=1e-30):
                checks["verdicts_recomputed_match"] = False
                raise SystemExit(f"verdict mismatch gb={gb} {key}: {got!r} != {want!r}")

        eps = {name: val / c_eig - 1.0
               for name, val in (("c1", c1), ("c2", c2), ("c3", c3), ("c_R", c_R))}
        rows.append({
            "gb": gb,
            "h_grid": [H["c1"], H["c2"], H["c3"]],
            "c1": c1, "c2": c2, "c3": c3, "c_eig": c_eig, "c_R": c_R,
            "O1_rel_dev": o1, "O1_pct": o1 * 100.0,
            "O1_threshold": 0.015, "O1_pass": o1 <= 0.015,
            "O2_rel_dev": o2, "O2_pct": o2 * 100.0,
            "O2_threshold": 0.010, "O2_pass": o2 <= 0.010,
            "aitken_denominator": den, "aitken_degenerate": degenerate,
            "eps_res": eps,
            "sources": {
                "c1": {"file": "sources/dq7o_atlas_summary.json",
                       "jsonpath": f"per_gb.{k}.c.6.25e-05"},
                "c2": c2_source,
                "c3": {"file": points_file,
                       "selector": {"gb": gb, "h": H["c3"]},
                       "field": "c"},
                "c_eig": {"file": "sources/dq7p_recon_2166.json",
                          "jsonpath": f"{k}.c_eig"},
                "c_R_O1_O2": {"file": verdict_file,
                              "jsonpath": "gb_results[gb=%.1f]" % gb},
                "frozen_anchors": {"file": pred_file,
                                   "jsonpath": f"frozen_anchors.{k}"},
                "drivers": ["sources/dq7r_run_dq7r_ck.py" if gb != 0.2 else "sources/dq7s_run_dq7s.py"],
            },
        })

    summary = {
        "all_O1_pass": all(r["O1_pass"] for r in rows),
        "all_O2_pass": all(r["O2_pass"] for r in rows),
        "max_abs_O1_pct": max(r["O1_pct"] for r in rows),
        "max_abs_O2_pct": max(r["O2_pct"] for r in rows),
        "eps_res_cR_pct": {gbkey(r["gb"]): r["eps_res"]["c_R"] * 100.0 for r in rows},
        "closure_supported": all(r["O2_pass"] for r in rows),
    }
    doc = {
        "schema": "dq7-synthesis/v1",
        "task_id": "EXP-2026-4111",
        "generated_by": "results/experiments/EXP-2026-4111/build_synthesis.py",
        "inputs": sorted(p.name for p in SRC.iterdir() if p.is_file()),
        "checks": checks,
        "summary": summary,
        "rows": rows,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(OUT), "checks": checks, "summary": summary},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.exit(main())
