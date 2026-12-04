#!/usr/bin/env python3
"""CWCUT — conservation laws (left kernel) and minimal failure cut sets.

EXP-2026-4119 / design EXP-CWCUT-F1. Static analysis over typed graphs in the
format of research/closure-world (components {id, critical}; processes
{id, consumes, produces, external_input}). No dynamics: a structural cut set
is NOT a dynamic death (see FINDING limitations).

Semantics (frozen in prereg):
- Stoichiometric matrix S: rows = components, cols = processes;
  S[i,j] = (#times process j produces component i) - (#times it consumes i).
- Left kernel: exact rational basis of {w : w^T S = 0} (sympy, QQ).
- Self-sustaining set / verdict: port of core/src/closure.rs — decreasing
  fixed point; a process sustains only if external_input is empty, every
  consumed component is still kept, and (for cut-set evaluation) every
  consumed/produced index refers to a surviving component.
- Cut sets: subsets of PROCESSES, or of NON-CRITICAL COMPONENTS, of size
  1..max_cut whose removal flips verdict ClosedCandidate -> NotClosed,
  minimal by inclusion. Removal of a component also disables every process
  that consumes or produces it (dangling reference => unrunnable, per CW1).
  Critical components are excluded from the component cut-set search space:
  deleting a critical component removes the requirement itself, not the
  support — reported separately as trivial_self_cutsets.
"""
import itertools
import json
import sys

import sympy as sp

MAX_PROC = 15

NETWORKS = {
    "N1_single": {
        "components": [
            {"id": "A", "critical": True},
            {"id": "B", "critical": False},
        ],
        "processes": [
            {"id": "p1", "consumes": [1], "produces": [0], "external_input": []},
            {"id": "p2", "consumes": [0], "produces": [1], "external_input": []},
        ],
    },
    "N2_shared_dependency": {
        "components": [
            {"id": "A", "critical": True},
            {"id": "B", "critical": True},
            {"id": "D", "critical": False},
        ],
        "processes": [
            {"id": "pA", "consumes": [2], "produces": [0], "external_input": []},
            {"id": "pB", "consumes": [2], "produces": [1], "external_input": []},
            {"id": "pD", "consumes": [0], "produces": [2], "external_input": []},
        ],
    },
    "N3_independent": {
        "components": [
            {"id": "A", "critical": True},
            {"id": "B", "critical": True},
            {"id": "B1", "critical": False},
            {"id": "B2", "critical": False},
            {"id": "C1", "critical": False},
            {"id": "C2", "critical": False},
        ],
        "processes": [
            {"id": "pA1", "consumes": [2], "produces": [0], "external_input": []},
            {"id": "pA1r", "consumes": [0], "produces": [2], "external_input": []},
            {"id": "pA2", "consumes": [3], "produces": [0], "external_input": []},
            {"id": "pA2r", "consumes": [0], "produces": [3], "external_input": []},
            {"id": "pB1", "consumes": [4], "produces": [1], "external_input": []},
            {"id": "pB1r", "consumes": [1], "produces": [4], "external_input": []},
            {"id": "pB2", "consumes": [5], "produces": [1], "external_input": []},
            {"id": "pB2r", "consumes": [1], "produces": [5], "external_input": []},
        ],
    },
}


def build_S(net):
    nc = len(net["components"])
    S = [[0] * len(net["processes"]) for _ in range(nc)]
    for j, p in enumerate(net["processes"]):
        for i in p["consumes"]:
            S[i][j] -= 1
        for i in p["produces"]:
            S[i][j] += 1
    return S


def left_kernel(net):
    S = sp.Matrix(build_S(net))
    ns = S.T.nullspace()  # basis of {w : S^T w = 0} == {w : w^T S = 0}
    basis = []
    for v in ns:
        basis.append([sp.Rational(x) for x in v])
    return basis


def self_sustaining(net):
    """Port of closure.rs self_sustaining(): decreasing fixed point."""
    n = len(net["components"])
    keep = [True] * n
    while True:
        nxt = keep[:]
        for i in range(n):
            if not keep[i]:
                continue
            ok = False
            for p in net["processes"]:
                if p["external_input"]:
                    continue
                if i not in p["produces"]:
                    continue
                if all(keep[c] for c in p["consumes"] if c < n):
                    ok = True
                    break
            if not ok:
                nxt[i] = False
        if nxt == keep:
            return keep
        keep = nxt


def verdict(net):
    keep = self_sustaining(net)
    for i, c in enumerate(net["components"]):
        if c["critical"] and not keep[i]:
            return "NotClosed"
    return "ClosedCandidate"


def remove_elems(net, comp_ids, proc_ids):
    """Remove components (by id) and processes (by id); processes touching a
    removed component become unrunnable (dangling ref => dropped)."""
    comps = [c for c in net["components"] if c["id"] not in comp_ids]
    remap = {old: new for new, old in enumerate(
        i for i, c in enumerate(net["components"]) if c["id"] not in comp_ids)}
    procs = []
    for p in net["processes"]:
        if p["id"] in proc_ids:
            continue
        if any(c not in remap for c in p["consumes"] + p["produces"]):
            continue
        procs.append({
            "id": p["id"],
            "consumes": [remap[c] for c in p["consumes"]],
            "produces": [remap[c] for c in p["produces"]],
            "external_input": list(p["external_input"]),
        })
    return {"components": comps, "processes": procs}


def find_cutsets(net, family, max_cut):
    """Minimal-by-inclusion cut sets over `family` ('process'|'component').
    For components only NON-CRITICAL ids are searched."""
    if family == "process":
        elems = [p["id"] for p in net["processes"]]
    else:
        elems = [c["id"] for c in net["components"] if not c["critical"]]
    base = verdict(net)
    found = []  # list of (frozenset, kind)
    counts = {k: 0 for k in range(1, max_cut + 1)}
    listing = {k: [] for k in range(1, max_cut + 1)}
    for k in range(1, max_cut + 1):
        for combo in itertools.combinations(elems, k):
            s = frozenset(combo)
            if any(f < s for f, _ in found):
                continue
            kw = {"comp_ids": set(), "proc_ids": set()}
            if family == "process":
                kw["proc_ids"] = set(combo)
            else:
                kw["comp_ids"] = set(combo)
            if base != "ClosedCandidate" or verdict(remove_elems(net, **kw)) == "ClosedCandidate":
                continue
            found.append((s, family))
            counts[k] += 1
            listing[k].append(sorted(combo))
    return {"base_verdict": base, "counts": counts, "sets": listing}


def kernel_residual(net, basis):
    """Max |w^T S| over basis vectors — exact via sympy, returned as str."""
    S = sp.Matrix(build_S(net))
    worst = sp.Rational(0)
    for w in basis:
        wv = sp.Matrix(w)
        r = (wv.T * S)
        for x in r:
            worst = max(worst, abs(sp.Rational(x)))
    return str(worst)


def analyze(net, max_cut=3):
    basis = left_kernel(net)
    basis_out = [[str(x) for x in v] for v in basis]
    res = kernel_residual(net, basis)
    out = {
        "n_components": len(net["components"]),
        "n_processes": len(net["processes"]),
        "matrix_S": build_S(net),
        "kernel_dim": len(basis),
        "kernel_basis_exact": basis_out,
        "kernel_max_abs_residual": res,
        "verdict": verdict(net),
        "trivial_self_cutsets": sum(1 for c in net["components"] if c["critical"]),
        "process_cutsets": find_cutsets(net, "process", max_cut),
        "component_cutsets": find_cutsets(net, "component", max_cut),
    }
    return out


def controls(net):
    """fires / sham / silent / specific on this network."""
    out = {}
    basis = left_kernel(net)
    S0 = sp.Matrix(build_S(net))

    # fires: process producing component 0 from nothing (no consumes,
    # no external_input) — must break >=1 old kernel vector.
    fired = json.loads(json.dumps(net))
    fired["processes"].append(
        {"id": "pf_fires", "consumes": [], "produces": [0], "external_input": []})
    S1 = sp.Matrix(build_S(fired))
    violated = []
    for idx, w in enumerate(basis):
        wv = sp.Matrix([sp.Rational(x) for x in w])
        r = wv.T * S1
        if any(sp.Rational(x) != 0 for x in r):
            violated.append(f"w{idx}")
    out["fires"] = {"pass": len(violated) >= 1, "violated_vectors": violated}

    # sham: null process (consumes/produces nothing) must change nothing.
    sham = json.loads(json.dumps(net))
    sham["processes"].append(
        {"id": "ps_sham", "consumes": [], "produces": [], "external_input": []})
    a1 = analyze(net, 3)
    a2 = analyze(sham, 3)
    same = (a1["kernel_dim"] == a2["kernel_dim"]
            and a1["process_cutsets"]["counts"] == a2["process_cutsets"]["counts"]
            and a1["component_cutsets"]["counts"] == a2["component_cutsets"]["counts"])
    out["sham"] = {"pass": same}

    # silent: recount must reproduce exactly.
    a3 = analyze(net, 3)
    out["silent"] = {"pass": json.dumps(a1, sort_keys=True) == json.dumps(a3, sort_keys=True)}

    # specific: size-1 counts identical for max_cut=1 vs 3.
    b1 = find_cutsets(net, "process", 1)["counts"][1]
    b3 = find_cutsets(net, "process", 3)["counts"][1]
    c1 = find_cutsets(net, "component", 1)["counts"][1]
    c3 = find_cutsets(net, "component", 3)["counts"][1]
    out["specific"] = {"pass": b1 == b3 and c1 == c3}
    return out


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    result = {}
    for name, net in NETWORKS.items():
        assert len(net["processes"]) <= MAX_PROC, name
        result[name] = {"analysis": analyze(net, 3), "controls": controls(net)}
    if mode == "run":
        path = sys.argv[2] if len(sys.argv) > 2 else "cwcut_results.json"
        with open(path, "w") as f:
            json.dump(result, f, ensure_ascii=False, indent=1, sort_keys=True)
        print("wrote", path)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
