#!/usr/bin/env python3
"""CWCUT verdicts — EXP-2026-4119 / EXP-CWCUT-F1.

Reads cwcut_results.json (produced by `python3 cwcut.py run <out>` AFTER the
prereg freeze) and the frozen predictions_cwcut.json, evaluates endpoints
O1..O4 and emits verdicts_cwcut.json.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRED = HERE / "predictions_cwcut.json"
RESULTS = HERE / "cwcut_results.json"
ENGINE = HERE / "cwcut.py"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    pred = json.loads(PRED.read_text())
    out = {"experiment": "EXP-2026-4119", "design": "EXP-CWCUT-F1",
           "prereg_sha256": sha(PRED), "engine_sha256": sha(ENGINE)}
    if not RESULTS.exists():
        out.update(verdict="void", reason="O4: governed results artifact missing")
        (HERE / "verdicts_cwcut.json").write_text(json.dumps(out, indent=1))
        print(json.dumps(out, indent=1))
        return
    res = json.loads(RESULTS.read_text())
    out["results_sha256"] = sha(RESULTS)

    checks = {"O1_discrimination": True, "O2_kernel_exactness": True,
              "O3_controls": True}
    details = {}
    for net_name, spec in pred["networks"].items():
        got = res.get(net_name)
        if got is None:
            checks["O1_discrimination"] = False
            details[net_name] = "missing"
            continue
        a = got["analysis"]
        p = spec["predicted"]
        d = {}
        d["verdict_ok"] = a["verdict"] == p["verdict"]
        d["kernel_dim_ok"] = a["kernel_dim"] == p["kernel_dim"]
        d["kernel_basis_ok"] = a["kernel_basis_exact"] == p["kernel_basis_exact"]
        d["P_counts_ok"] = a["process_cutsets"]["counts"] == {str(k): v for k, v in p["process_cutset_counts"].items()}
        d["C_counts_ok"] = a["component_cutsets"]["counts"] == {str(k): v for k, v in p["component_cutset_counts"].items()}
        if "process_cutsets_size1" in p:
            d["P_size1_sets_ok"] = sorted(a["process_cutsets"]["sets"]["1"]) == sorted(p["process_cutsets_size1"])
        if "component_cutsets_size1" in p:
            d["C_size1_sets_ok"] = sorted(a["component_cutsets"]["sets"]["1"]) == sorted(p["component_cutsets_size1"])
        if "component_cutsets_size2" in p:
            d["C_size2_sets_ok"] = sorted(a["component_cutsets"]["sets"]["2"]) == sorted(p["component_cutsets_size2"])
        if "shared_dependency_component" in p:
            d["shared_named"] = p["shared_dependency_component"] in a["component_cutsets"]["sets"]["1"][0]
        d["residual_zero"] = a["kernel_max_abs_residual"] == "0"
        d["controls_ok"] = all(v.get("pass") for v in got["controls"].values())
        details[net_name] = d
        for key in ("verdict_ok", "kernel_dim_ok", "kernel_basis_ok",
                    "P_counts_ok", "C_counts_ok", "P_size1_sets_ok",
                    "C_size1_sets_ok", "C_size2_sets_ok", "shared_named"):
            if key in d and not d[key]:
                checks["O1_discrimination"] = False
        if not d["residual_zero"]:
            checks["O2_kernel_exactness"] = False
        if not d["controls_ok"]:
            checks["O3_controls"] = False
    out["checks"] = checks
    out["details"] = details
    out["verdict"] = "passed" if all(checks.values()) else "failed"
    out["verdict"] = verdict
    (HERE / "verdicts_cwcut.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
