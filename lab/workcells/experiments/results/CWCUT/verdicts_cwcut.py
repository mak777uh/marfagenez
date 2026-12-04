#!/usr/bin/env python3
"""CWCUT verdicts — EXP-2026-4119 / EXP-CWCUT-F1 (round-2 hardened).

 Gates before any endpoint evaluation (any mismatch -> void, never passed):
  G-a sha256(predictions_cwcut.json) == design.prereg.sha256
  G-b sha256(cwcut.py)            == predictions.engine_sha256
  G-c sha256(controls.json)       == controls.frozen_predictions_sha256 is
      checked as linkage (controls embeds the predictions sha)
  G-d sha256(this file)           == design.reproducibility.driver_sha256

 Then:
  S1 silent (real): re-run `cwcut.py run` into a temp file and require
     byte-identical cwcut_results.json.
  S2 sham/specific deep check via cwcut module functions (full-analysis
     compare for sham; size-1 set identity + minimality assertion).
  O1..O3 endpoint checks incl. trivial_self_cutsets inventory.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]  # lab/workcells/experiments/results/CWCUT -> repo root
PRED = HERE / "predictions_cwcut.json"
CONTROLS = HERE / "controls.json"
RESULTS = HERE / "cwcut_results.json"
ENGINE = HERE / "cwcut.py"
DESIGN = REPO / "docs/designs/EXP-CWCUT-F1.json"
VERDICTS_JSON = HERE / "verdicts_cwcut.json"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def emit(**kw):
    base = {"experiment": "EXP-2026-4119", "design": "EXP-CWCUT-F1"}
    base.update(kw)
    VERDICTS_JSON.write_text(json.dumps(base, ensure_ascii=False, indent=1))
    print(json.dumps(base, ensure_ascii=False, indent=1))


def main():
    gates = {}
    try:
        design = json.loads(DESIGN.read_text())
        pred = json.loads(PRED.read_text())
        controls = json.loads(CONTROLS.read_text())
    except Exception as e:
        emit(verdict="void", reason=f"inputs unreadable: {e}")
        return

    gates["prereg_sha"] = sha(PRED) == design.get("prereg", {}).get("sha256")
    gates["engine_sha"] = sha(ENGINE) == pred.get("engine_sha256")
    gates["controls_link"] = controls.get("frozen_predictions_sha256") == sha(PRED)
    gates["driver_sha"] = sha(Path(__file__).resolve()) == design.get(
        "reproducibility", {}).get("driver_sha256")
    out = {"gates": gates,
           "prereg_sha256": sha(PRED), "engine_sha256": sha(ENGINE),
           "driver_sha256": sha(Path(__file__).resolve())}
    if not all(gates.values()):
        emit(**out, verdict="void", reason="hash gate failed")
        return
    if not RESULTS.exists():
        emit(**out, verdict="void", reason="O4: governed results artifact missing")
        return

    # S1: real silent — second governed run must be byte-identical.
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        tmp = tf.name
    r = subprocess.run([sys.executable, str(ENGINE), "run", tmp],
                       capture_output=True, text=True, cwd=str(HERE))
    silent_ok = (r.returncode == 0
                 and Path(tmp).read_bytes() == RESULTS.read_bytes())
    Path(tmp).unlink(missing_ok=True)
    out["silent_rerun_identical"] = silent_ok

    res = json.loads(RESULTS.read_text())
    out["results_sha256"] = sha(RESULTS)

    # S2: deep sham/specific via engine internals.
    sys.path.insert(0, str(HERE))
    import cwcut  # noqa: E402
    deep = {}
    for name, net in cwcut.NETWORKS.items():
        sham = json.loads(json.dumps(net))
        sham["processes"].append(
            {"id": "ps_sham", "consumes": [], "produces": [], "external_input": []})
        a_full = cwcut.analyze(net, 3)
        b_full = cwcut.analyze(sham, 3)
        # sham must not change anything except the process inventory itself
        keys = ("verdict", "kernel_dim", "kernel_basis_exact",
                "kernel_max_abs_residual", "trivial_self_cutsets")
        sham_ok = all(a_full[k] == b_full[k] for k in keys)
        for fam in ("process_cutsets", "component_cutsets"):
            sham_ok = sham_ok and a_full[fam]["counts"] == b_full[fam]["counts"] \
                and a_full[fam]["sets"] == b_full[fam]["sets"]
        # specific: size-1 counts AND set identities equal for max_cut 1 vs 3
        spec_ok = True
        for fam in ("process", "component"):
            c1 = cwcut.find_cutsets(net, fam, 1)
            c3 = cwcut.find_cutsets(net, fam, 3)
            spec_ok = spec_ok and c1["counts"][1] == c3["counts"][1] \
                and c1["sets"][1] == c3["sets"][1]
        # minimality: no reported set has a proper subset also reported
        min_ok = True
        for fam_key, fam in (("process_cutsets", "process"),
                             ("component_cutsets", "component")):
            rep = res[name]["analysis"][fam_key]["sets"]
            allsets = {frozenset(s) for k in rep for s in rep[k]}
            for s in allsets:
                for sub in __import__("itertools").chain.from_iterable(
                        __import__("itertools").combinations(s, r)
                        for r in range(1, len(s))):
                    if frozenset(sub) in allsets:
                        min_ok = False
        deep[name] = {"sham_deep": sham_ok, "specific_deep": spec_ok,
                      "minimality": min_ok}
    out["deep_controls"] = deep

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
        d["P_counts_ok"] = a["process_cutsets"]["counts"] == {
            str(k): v for k, v in p["process_cutset_counts"].items()}
        d["C_counts_ok"] = a["component_cutsets"]["counts"] == {
            str(k): v for k, v in p["component_cutset_counts"].items()}
        if "process_cutsets_size1" in p:
            d["P_size1_sets_ok"] = sorted(a["process_cutsets"]["sets"]["1"]) == \
                sorted(p["process_cutsets_size1"])
        if "component_cutsets_size1" in p:
            got1 = a["component_cutsets"]["sets"]["1"]
            d["C_size1_sets_ok"] = sorted(got1) == sorted(p["component_cutsets_size1"])
            if "shared_dependency_component" in p:
                d["shared_named"] = bool(got1) and \
                    p["shared_dependency_component"] in got1[0]
        if "component_cutsets_size2" in p:
            d["C_size2_sets_ok"] = sorted(a["component_cutsets"]["sets"]["2"]) == \
                sorted(p["component_cutsets_size2"])
        if "trivial_self_cutsets" in p:
            d["trivial_ok"] = a["trivial_self_cutsets"] == p["trivial_self_cutsets"]
        d["residual_zero"] = a["kernel_max_abs_residual"] == "0"
        ctrl = got.get("controls", {})
        need = {"fires", "sham", "silent", "specific"}
        d["controls_keys_ok"] = set(ctrl.keys()) == need
        d["controls_ok"] = d["controls_keys_ok"] and all(
            ctrl[k].get("pass") for k in need if k in ctrl)
        d["deep_ok"] = all(v for v in deep.get(net_name, {}).values())
        details[net_name] = d
        for key in ("verdict_ok", "kernel_dim_ok", "kernel_basis_ok",
                    "P_counts_ok", "C_counts_ok", "P_size1_sets_ok",
                    "C_size1_sets_ok", "C_size2_sets_ok", "shared_named",
                    "trivial_ok"):
            if key in d and not d[key]:
                checks["O1_discrimination"] = False
        if not d["residual_zero"]:
            checks["O2_kernel_exactness"] = False
        if not (d["controls_ok"] and d["deep_ok"]):
            checks["O3_controls"] = False
    out["checks"] = checks
    out["details"] = details
    if not silent_ok:
        checks["O3_controls"] = False
        out["silent_rerun_identical"] = False
    out["checks"] = checks
    out["verdict"] = "passed" if all(checks.values()) else "failed"
    emit(**out)


if __name__ == "__main__":
    main()
