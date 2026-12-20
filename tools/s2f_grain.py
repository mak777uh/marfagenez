#!/usr/bin/env python3
"""tools/s2f_grain.py — S2F test-freeze SLICE 3b tooling (Q-143, PREREG-REALDATA-001-rev1).

Companion to tools/s2f_readout.py (slice 2, commit 3583b6fb), which it imports. Covers the
evaluation-layer needs of slice 3 (Rust cells: reality / sham / 4 confound arms / grain family /
raw-vs-smoothed, commit pending):
  * prove   — fail-closed provenance: sha256 of the reality CSV vs the rev1 §6-pinned value;
  * S2F_META parsing — driver moments + content fingerprints printed by the slice-3 Rust cells;
  * grain   — diversification metric D (Simpson diversity of tag-class composition over the last
              DIV_W=50 steps) per grain-family cell + the K-5 crossover check phi*=exp(-1/g)
              (argmax_phi D(phi) must equal argmin_phi |phi - phi*|);
  * g       — fail-closed operational generation-time proxy, frozen before diagnostic runs:
              pooled sum(alive over all 300 post-step records) / sum(final post-founding births)
              over reality seeds 0,1,2, with per-seed values and explicit censoring caveat;
  * shamkill— rev1 certificate sham-kill: on the sham-series herd log the herd advantage over
              the L1 bar must disappear (S_herd_sham - S_L1bar_sham >= -EPS_SHAM * S_L1bar_sham,
              EPS_SHAM=0.02 frozen);
  * arms    — the 4 inflow-confound arms comparison table (rev1 §0): each arm cell is fit and
              scored with its own target series (fit per (cell,seed) group, slice-2 machinery).

Frozen constants (slice 3): EPS_SHAM=0.02, DIV_W=50, PINNED_REALITY_SHA256 (rev1 §6).
stdlib only. Experiment tool, run manually; NOT a gate instrument (not wired into run.sh).
Registered in docs/TOOLS-REGISTRY.md (P-009). Reuses slice-2 machinery via `import s2f_readout`.

Usage:
  python3 tools/s2f_grain.py prove <csv> [--sha <pinned>]
  python3 tools/s2f_grain.py shamkill <real_log> <sham_log> --cell-real C1 --cell-sham C2 --seed K <w_real.json> <w_sham.json>
  python3 tools/s2f_grain.py g <log> --cell reality --seeds 0,1,2
  python3 tools/s2f_grain.py grain <log> --seed K --cells phi0,phi08,phi095,grain_phi05,grain_phi099 --g <generation_time>
  python3 tools/s2f_grain.py arms <log> --seed K
  python3 tools/s2f_grain.py selftest
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import s2f_readout as sr  # slice-2 machinery (parse_log, ridge_fit, evaluate, fading_mse, dm_one_sided)

PINNED_REALITY_SHA256 = "1643088022f1e6a8a53dae02fc8edacdd13cb5fff9e35f0bad53f048fe3d3d3e"  # rev1 §6
EPS_SHAM = 0.02   # rev1 certificate sham-kill tolerance (frozen)
DIV_W = 50        # diversification metric window (frozen)

META_RE = re.compile(
    r"^S2F_META cell=(\S+) seed\+(\d+) target_n=(\d+) target_sum=(\S+) target_first=(\S+) "
    r"target_last=(\S+) drive_n=(\d+) drive_sum=(\S+) driver_mu=(\S+) driver_sigma=(\S+)$"
)

CONF_ARMS = ("reality", "reality_shamdrive", "sham_realdrive", "sham_sham")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def prove(csv_path: str, pinned: str = PINNED_REALITY_SHA256) -> int:
    """Fail-closed provenance check (rev1 §6 / audit C7): refuse if the CSV hash differs."""
    p = pathlib.Path(csv_path)
    if not p.is_file():
        print("S2F_PROVENANCE_REFUSE: file missing: %s" % p)
        return 1
    got = sha256_file(p)
    if got != pinned:
        print("S2F_PROVENANCE_REFUSE: sha256 mismatch\n  pinned: %s\n  got:    %s" % (pinned, got))
        return 1
    print("S2F_PROVENANCE_OK: %s sha256=%s" % (p.name, got))
    return 0


def parse_meta(path: pathlib.Path) -> dict:
    """Parse S2F_META lines (slice-3 Rust cells) into {(cell, seed): meta}."""
    out: dict = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = META_RE.match(raw.strip())
        if m:
            (cell, seed, tn, tsum, tfirst, tlast, dn, dsum, dmu, dsigma) = m.groups()
            out[(cell, int(seed))] = {
                "target_n": int(tn), "target_sum": float(tsum), "target_first": float(tfirst),
                "target_last": float(tlast), "drive_n": int(dn), "drive_sum": float(dsum),
                "driver_mu": float(dmu), "driver_sigma": float(dsigma),
            }
    return out


def simpson_diversity(records: list, last_w: int = DIV_W) -> float:
    """D = mean over the last `last_w` steps of (1 - sum_k share_k^2) over A/Gn/Gf/other.

    Frozen grain diversification metric (rev1 skel P3 / audit K-5 bet-hedging geometry):
    higher D = more diversified herd composition.
    """
    if not records:
        return 0.0
    tail = records[-last_w:]
    total = 0.0
    for r in tail:
        n = r["alive"]
        if n <= 0:
            continue
        shares = [r["A"] / n, r["Gn"] / n, r["Gf"] / n, r["other"] / n]
        total += 1.0 - sum(s * s for s in shares)
    return total / len(tail)


def generation_time(groups: dict, cell: str = "reality", seeds=(0, 1, 2)) -> dict:
    """Return the pre-diagnostic operational g proxy, or refuse with named errors.

    Frozen in cycle 1428 BEFORE any MARFA_S2F_RUN=1 herd run. For each requested seed:
    O_k = sum(alive_t) over exactly 300 post-step records t=0..299 and B_k = final
    cumulative Herd.births. Herd.births starts at zero and counts post-founding births
    only; the six founders are not included in B_k. The pooled estimate is the ratio of
    sums sum(O_k)/sum(B_k), not the mean of per-seed ratios. It is an operational proxy
    for mean population / mean birth rate, not a cohort-exact generation time: aggregate
    logs do not resolve individual lifetimes, founder exposure and right censoring.

    Fail closed on missing groups/END, wrong record count or t order, nonmonotone births,
    END/record mismatch, any alive<=0, or zero pooled births. No numeric g is returned on
    any error, so a broken diagnostic log cannot silently unlock confirmatory runs.
    """
    errors: list[str] = []
    per_seed: list[dict] = []
    total_organism_steps = 0
    total_births = 0
    expected_t = list(range(sr.T))
    for seed in seeds:
        key = (cell, seed)
        if key not in groups:
            errors.append("missing cell/seed %s+%s" % (cell, seed))
            continue
        group = groups[key]
        records = group.get("records") or []
        if len(records) != sr.T:
            errors.append("%s+%s: need %d records, have %d" % (cell, seed, sr.T, len(records)))
            continue
        if [r.get("t") for r in records] != expected_t:
            errors.append("%s+%s: record t values are not exactly 0..%d" % (cell, seed, sr.T - 1))
            continue
        end = group.get("end")
        if not isinstance(end, dict):
            errors.append("%s+%s: missing END record" % (cell, seed))
            continue
        births_seq = [r.get("births") for r in records]
        if any(not isinstance(b, int) or isinstance(b, bool) or b < 0 for b in births_seq):
            errors.append("%s+%s: invalid births counter" % (cell, seed))
            continue
        if any(b2 < b1 for b1, b2 in zip(births_seq, births_seq[1:])):
            errors.append("%s+%s: nonmonotonic cumulative births" % (cell, seed))
            continue
        if any(not isinstance(r.get("alive"), int) or r.get("alive") <= 0 for r in records):
            errors.append("%s+%s: alive<=0 or invalid; operational g is undefined" % (cell, seed))
            continue
        last = records[-1]
        if end.get("births") != last.get("births") or end.get("alive") != last.get("alive"):
            errors.append("%s+%s: END births/alive do not match final DATA record" % (cell, seed))
            continue
        organism_steps = sum(r["alive"] for r in records)
        final_births = last["births"]
        per_seed.append({
            "seed": seed,
            "organism_steps": organism_steps,
            "final_post_founding_births": final_births,
            "g": (organism_steps / final_births) if final_births > 0 else None,
        })
        total_organism_steps += organism_steps
        total_births += final_births
    if total_births <= 0:
        errors.append("zero pooled post-founding births; operational g is undefined")
    result = {
        "ok": not errors,
        "cell": cell,
        "seeds": list(seeds),
        "records_per_seed": sr.T,
        "definition": "pooled sum(alive_t over t=0..299) / sum(final cumulative post-founding births)",
        "aggregation": "ratio of sums across seeds, not mean of per-seed ratios",
        "caveat": ("operational proxy for mean population / mean post-founding birth rate; "
                   "not cohort-exact because aggregate logs do not resolve individual lifetimes, "
                   "founder exposure, or right censoring"),
        "per_seed": per_seed,
        "organism_steps_total": total_organism_steps,
        "post_founding_births_total": total_births,
        "errors": errors,
    }
    if errors:
        # Fail closed everywhere, not only at top level: partial per-seed ratios must not
        # be reusable as a numeric g after any requested group failed validation.
        for row in per_seed:
            row["g"] = None
    else:
        result["g"] = total_organism_steps / total_births
        result["phi_star"] = math.exp(-1.0 / result["g"])
    return result


def grain_table(groups: dict, cells: list, seed: int, g: float) -> dict:
    """D(phi) per grain-family cell + the K-5 crossover check phi*=exp(-1/g).

    The grain family is the matched-unit-variance AR set: slice-1 cells phi0/phi08/phi095 plus
    slice-3 grain_phi05/grain_phi099 (sigma_eps=sqrt(1-phi^2)); phi=1 (random walk) is excluded
    (no stationary variance). Returns the table and whether argmax D matches argmin |phi-phi*|.
    """
    phi_of = {"phi0": 0.0, "phi08": 0.8, "phi095": 0.95, "grain_phi05": 0.5, "grain_phi099": 0.99}
    phi_star = math.exp(-1.0 / g) if g > 0 else float("nan")
    rows = []
    for cell in cells:
        key = (cell, seed)
        if key not in groups:
            continue
        recs = groups[key]["records"]
        rows.append({"cell": cell, "phi": phi_of.get(cell), "D": simpson_diversity(recs)})
    rows = [r for r in rows if r["phi"] is not None]
    if not rows:
        return {"rows": [], "phi_star": phi_star, "crossover_ok": False, "reason": "no family cells found"}
    best_d = max(rows, key=lambda r: r["D"])
    best_star = min(rows, key=lambda r: abs(r["phi"] - phi_star))
    ok = best_d["cell"] == best_star["cell"]
    return {
        "rows": rows,
        "phi_star": phi_star,
        "g": g,
        "argmax_D": best_d["cell"],
        "argmin_|phi-phi*|": best_star["cell"],
        "crossover_ok": ok,
        "prediction": "K-5: argmax_phi D(phi) == argmin_phi |phi - phi*| with phi*=exp(-1/g)",
    }


def shamkill(real_groups: dict, sham_groups: dict, cell_real: str, cell_sham: str, seed: int,
             w_real_path: str, w_sham_path: str) -> dict:
    """Rev1 certificate sham-kill: on the sham-series herd log the advantage over the L1 bar
    must disappear: S_herd_sham - S_L1bar_sham >= -EPS_SHAM * S_L1bar_sham.

    Both groups are scored with their own fitted weights (each target series has its own
    mu/sigma and its own R->z mapping; fit per (cell,seed) group, slice-2 machinery).
    """
    key_r = (cell_real, seed)
    key_s = (cell_sham, seed)
    if key_r not in real_groups or key_s not in sham_groups:
        return {"shamkill_ok": False, "reason": "missing group(s)", "have_real": sorted(real_groups), "have_sham": sorted(sham_groups)}
    w_r = json.loads(pathlib.Path(w_real_path).read_text(encoding="utf-8"))
    w_s = json.loads(pathlib.Path(w_sham_path).read_text(encoding="utf-8"))
    ev_r = sr.evaluate(real_groups[key_r]["records"], w_r)
    ev_s = sr.evaluate(sham_groups[key_s]["records"], w_s)
    diff = ev_s["S_herd"] - ev_s["L1"]["S_L1bar"]
    bound = -EPS_SHAM * ev_s["L1"]["S_L1bar"]
    ok = diff >= bound
    return {
        "shamkill_ok": ok,
        "real": {"cell": cell_real, "S_herd": ev_r["S_herd"], "S_L1bar": ev_r["L1"]["S_L1bar"],
                 "advantage": ev_r["L1"]["S_L1bar"] - ev_r["S_herd"], "certificate_P1": ev_r["certificate_P1"]},
        "sham": {"cell": cell_sham, "S_herd": ev_s["S_herd"], "S_L1bar": ev_s["L1"]["S_L1bar"],
                 "advantage": ev_s["L1"]["S_L1bar"] - ev_s["S_herd"]},
        "sham_diff": diff,
        "sham_bound": bound,
        "EPS_SHAM": EPS_SHAM,
        "interpretation": "advantage gone on sham => channel is in the series structure (rev1 F2)"
                          if ok else "advantage survives sham => channel NOT in series structure (rev1 F2 fires)",
    }


def arms_table(groups: dict, seed: int) -> dict:
    """The 4 inflow-confound arms (rev1 §0): fit + score each arm cell with its own target.

    Arm cells (slice-3 Rust): reality (structural driver x real target), reality_shamdrive
    (surrogate driver x real target), sham_realdrive (structural driver x sham target),
    sham_sham (surrogate driver x sham target). Interpretation: if the herd advantage appears
    only in arms with the REAL target, the channel is the series structure; if it appears in
    all four, it is an inflow-statistics artifact (rev1 §0).
    """
    rows = []
    for cell in CONF_ARMS:
        key = (cell, seed)
        if key not in groups:
            rows.append({"cell": cell, "error": "missing group"})
            continue
        recs = groups[key]["records"]
        if len(recs) < sr.T:
            rows.append({"cell": cell, "error": "need %d records, have %d" % (sr.T, len(recs))})
            continue
        w = sr.ridge_fit(recs)
        ev = sr.evaluate(recs, w)
        rows.append({
            "cell": cell, "S_herd": ev["S_herd"], "S_L1bar": ev["L1"]["S_L1bar"],
            "S_L3": ev["L3"]["S_L3"], "MDE_vs_L3": ev["MDE_vs_L3"],
            "certificate_P1": ev["certificate_P1"],
            "advantage_vs_L1": ev["L1"]["S_L1bar"] - ev["S_herd"],
        })
    real_target_arms = [r for r in rows if r.get("cell") in ("reality", "reality_shamdrive") and "S_herd" in r]
    sham_target_arms = [r for r in rows if r.get("cell") in ("sham_realdrive", "sham_sham") and "S_herd" in r]
    mean_real = sum(r["advantage_vs_L1"] for r in real_target_arms) / len(real_target_arms) if real_target_arms else float("nan")
    mean_sham = sum(r["advantage_vs_L1"] for r in sham_target_arms) / len(sham_target_arms) if sham_target_arms else float("nan")
    return {
        "rows": rows,
        "mean_advantage_real_target": mean_real,
        "mean_advantage_sham_target": mean_sham,
        "interpretation": ("advantage only with real target => channel is series structure"
                           if mean_real > 0 and mean_sham <= 0 else
                           "advantage in all arms => inflow-statistics artifact (rev1 §0)"
                           if mean_sham > 0 else "no advantage anywhere"),
    }


# ---------------------------------------------------------------- selftest ----
def selftest() -> int:
    fails = []
    import tempfile

    rng_state = [777]

    def rnd() -> float:
        rng_state[0] = (1103515245 * rng_state[0] + 12345) % (2 ** 31)
        return rng_state[0] / (2 ** 31) - 0.5

    with tempfile.TemporaryDirectory(prefix="s2f-grain-") as tmp:
        tmp = pathlib.Path(tmp)

        # case 1: prove — correct sha passes, wrong sha refuses (fail-closed both sides)
        f = tmp / "series.csv"
        f.write_text("t,cpu_util_pct\n0,1.0\n1,2.0\n", encoding="utf-8")
        good_sha = sha256_file(f)
        if prove(str(f), good_sha) != 0:
            fails.append("prove_good_refused")
        if prove(str(f), "0" * 64) != 1:
            fails.append("prove_bad_accepted")
        if prove(str(tmp / "missing.csv"), good_sha) != 1:
            fails.append("prove_missing_accepted")

        # case 2: simpson diversity — known composition
        # 12 alive, A=6 Gn=3 Gf=3 other=0 -> shares .5/.25/.25/0 -> 1-(.25+.0625+.0625)=0.625
        recs = [{"alive": 12, "A": 6, "Gn": 3, "Gf": 3, "other": 0} for _ in range(60)]
        d = simpson_diversity(recs, last_w=50)
        if abs(d - 0.625) > 1e-9:
            fails.append("simpson_value(%.4f)" % d)
        # fully monomorphic -> D=0
        recs_mono = [{"alive": 12, "A": 12, "Gn": 0, "Gf": 0, "other": 0} for _ in range(60)]
        if abs(simpson_diversity(recs_mono, last_w=50)) > 1e-9:
            fails.append("simpson_mono_not_zero")

        # case 3: grain crossover — planted D ordering with the peak at phi=0.8, g chosen so
        # phi*=0.8: phi*=exp(-1/g)=0.8 => g = -1/ln(0.8) ~= 4.481.
        # Fixed compositions (12 alive), Simpson D of this family: na=12 -> 0; na=11 -> ~0.153;
        # na=9 -> ~0.403; na=6 -> 0.625; na=4 -> 2/3 (family max). Only the ordering matters.
        g_planted = -1.0 / math.log(0.8)
        groups = {}
        for cell, na in (("phi0", 12), ("grain_phi099", 11), ("grain_phi05", 9),
                         ("phi095", 6), ("phi08", 4)):
            recs = [{"t": t, "x": 0.0, "z": 0.0, "jin": 8.0, "alive": 12, "A": na,
                     "Gn": (12 - na) // 2, "Gf": 12 - na - (12 - na) // 2, "other": 0,
                     "births": t, "g1": t // 3, "age": 5.0, "pool": 20.0, "defect": 0.0}
                    for t in range(sr.T)]
            groups[(cell, 0)] = {"header": None, "records": recs, "end": None}
        cells = ["phi0", "phi08", "phi095", "grain_phi05", "grain_phi099"]
        gt = grain_table(groups, cells, 0, g_planted)
        if not gt["crossover_ok"]:
            fails.append("grain_crossover_ok_case(argmax=%s star=%s)" % (gt.get("argmax_D"), gt.get("argmin_|phi-phi*|")))
        gt_bad = grain_table(groups, cells, 0, 100.0)  # phi*=exp(-0.01)~0.99 -> argmin is grain_phi099, argmax still phi08
        if gt_bad["crossover_ok"]:
            fails.append("grain_crossover_bad_gAccepted")

        # case 4: shamkill both sides — build synthetic groups with planted scores
        # real group: herd beats L1 strongly (advantage); sham group: herd ~ L1 (advantage gone)
        def make_group(advantage: float) -> dict:
            # z random walk-ish; herd errors planted via weights is complex — instead plant via
            # records where z(t+1) is predictable from R only in the real group.
            z = [0.0] * sr.T
            u = [math.sin(2.0 * math.pi * t / 40.0) for t in range(sr.T)]
            for t in range(sr.T - 1):
                coef = 0.7 if advantage > 0 else 0.0
                z[t + 1] = 0.3 * z[t] + coef * u[t] + 0.05 * rnd()
            recs = []
            for t in range(sr.T):
                share = min(1.0, max(0.0, 0.5 + 0.5 * u[t])) if advantage > 0 else 0.5
                na = int(round(12 * share))
                recs.append({"t": t, "x": z[t], "z": z[t], "jin": 8.0, "alive": 12, "A": na,
                             "Gn": (12 - na) // 2, "Gf": 12 - na - (12 - na) // 2, "other": 0,
                             "births": t, "g1": t // 3, "age": 5.0, "pool": 20.0, "defect": 0.0})
            return {"header": None, "records": recs, "end": None}

        real_groups = {("reality", 0): make_group(1.0)}
        sham_groups = {("sham_sham", 0): make_group(0.0)}
        wreal = tmp / "w_real.json"
        wsham = tmp / "w_sham.json"
        wreal.write_text(json.dumps(sr.ridge_fit(real_groups[("reality", 0)]["records"])), encoding="utf-8")
        wsham.write_text(json.dumps(sr.ridge_fit(sham_groups[("sham_sham", 0)]["records"])), encoding="utf-8")
        sk = shamkill(real_groups, sham_groups, "reality", "sham_sham", 0, str(wreal), str(wsham))
        if not sk.get("shamkill_ok"):
            fails.append("shamkill_planted_gone_not_ok(%s)" % json.dumps(sk.get("sham", {})))
        if not sk["real"]["advantage"] > 0:
            fails.append("shamkill_real_no_advantage")
        # negative side: sham group WITH planted advantage -> shamkill must REFUSE
        sham_groups_bad = {("sham_sham", 0): make_group(1.0)}
        wsham_bad = tmp / "w_sham_bad.json"
        wsham_bad.write_text(json.dumps(sr.ridge_fit(sham_groups_bad[("sham_sham", 0)]["records"])), encoding="utf-8")
        sk_bad = shamkill(real_groups, sham_groups_bad, "reality", "sham_sham", 0, str(wreal), str(wsham_bad))
        if sk_bad.get("shamkill_ok"):
            fails.append("shamkill_bad_accepted")

        # case 5: arms table — 4 confound cells, planted advantage only on real-target arms
        groups_arms = {}
        for cell, adv in (("reality", 1.0), ("reality_shamdrive", 1.0), ("sham_realdrive", 0.0), ("sham_sham", 0.0)):
            groups_arms[(cell, 0)] = make_group(adv)
        at = arms_table(groups_arms, 0)
        if len(at["rows"]) != 4 or any("error" in r for r in at["rows"]):
            fails.append("arms_table_rows")
        if not (at["mean_advantage_real_target"] > 0 and at["mean_advantage_sham_target"] <= 0):
            fails.append("arms_interpretation(%s)" % at.get("interpretation"))


        # case 6: operational g — exact pooled ratio plus fail-closed negative cases
        def make_g_group(alive: int, birth_fn) -> dict:
            recs = []
            for t in range(sr.T):
                recs.append({"t": t, "x": 0.0, "z": 0.0, "jin": 8.0, "alive": alive,
                             "A": alive // 3, "Gn": alive // 3, "Gf": alive - 2 * (alive // 3),
                             "other": 0, "births": birth_fn(t), "g1": 0, "age": 5.0,
                             "pool": 20.0, "defect": 0.0})
            return {"header": None, "records": recs,
                    "end": {"births": recs[-1]["births"], "g1": 0, "alive": alive, "defect": 0.0}}

        g_groups = {
            ("reality", 0): make_g_group(12, lambda t: t),
            ("reality", 1): make_g_group(6, lambda t: 2 * t),
            ("reality", 2): make_g_group(3, lambda t: t // 2),
        }
        gr = generation_time(g_groups, "reality", (0, 1, 2))
        expected_g = 6300.0 / 1046.0
        if not gr.get("ok") or not math.isclose(gr.get("g", -1.0), expected_g, rel_tol=1e-12):
            fails.append("generation_time_pooled_ratio(%s)" % gr.get("errors"))
        if not math.isclose(gr.get("phi_star", -1.0), math.exp(-1.0 / expected_g), rel_tol=1e-12):
            fails.append("generation_time_phi_star")
        gr_missing = generation_time(g_groups, "reality", (0, 1, 3))
        if (gr_missing.get("ok") or "g" in gr_missing
                or any(row.get("g") is not None for row in gr_missing.get("per_seed", []))):
            fails.append("generation_time_missing_seed_accepted_or_partial_g_leaked")
        short_groups = dict(g_groups)
        short_groups[("reality", 0)] = {"records": g_groups[("reality", 0)]["records"][:-1],
                                        "end": g_groups[("reality", 0)]["end"]}
        if generation_time(short_groups, "reality", (0, 1, 2)).get("ok"):
            fails.append("generation_time_short_log_accepted")
        nonmono_groups = dict(g_groups)
        nonmono_records = [dict(r) for r in g_groups[("reality", 0)]["records"]]
        nonmono_records[10]["births"] = nonmono_records[9]["births"] - 1
        nonmono_groups[("reality", 0)] = {"records": nonmono_records,
                                          "end": g_groups[("reality", 0)]["end"]}
        if generation_time(nonmono_groups, "reality", (0, 1, 2)).get("ok"):
            fails.append("generation_time_nonmonotonic_accepted")
        zero_groups = {("reality", k): make_g_group(6, lambda t: 0) for k in (0, 1, 2)}
        if generation_time(zero_groups, "reality", (0, 1, 2)).get("ok"):
            fails.append("generation_time_zero_births_accepted")
        extinct_groups = dict(g_groups)
        extinct_records = [dict(r) for r in g_groups[("reality", 0)]["records"]]
        extinct_records[20]["alive"] = 0
        extinct_groups[("reality", 0)] = {"records": extinct_records,
                                          "end": g_groups[("reality", 0)]["end"]}
        if generation_time(extinct_groups, "reality", (0, 1, 2)).get("ok"):
            fails.append("generation_time_extinction_accepted")
        mismatch_groups = dict(g_groups)
        mismatch_groups[("reality", 0)] = {"records": g_groups[("reality", 0)]["records"],
                                           "end": {"births": 1, "alive": 12, "g1": 0, "defect": 0.0}}
        if generation_time(mismatch_groups, "reality", (0, 1, 2)).get("ok"):
            fails.append("generation_time_end_mismatch_accepted")

    if fails:
        for f in fails:
            print("FAIL", f)
        print("S2F_GRAIN_SELFTEST: %d failures" % len(fails))
        return 1
    print("S2F_GRAIN_SELFTEST: all 6 planted cases pass (prove, simpson, grain crossover, shamkill, arms, operational-g both sides)")
    return 0


def main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=["prove", "g", "shamkill", "grain", "arms", "selftest"])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--sha", default=PINNED_REALITY_SHA256)
    ap.add_argument("--cell", default="reality")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--cell-real", default="reality")
    ap.add_argument("--cell-sham", default="sham_sham")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cells", default="phi0,phi08,phi095,grain_phi05,grain_phi099")
    ap.add_argument("--g", type=float, default=None)
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "prove":
        if not args.paths:
            ap.error("prove needs <csv>")
        return prove(args.paths[0], args.sha)
    if args.cmd == "shamkill":
        if len(args.paths) < 4:
            ap.error("shamkill needs <real_log> <sham_log> <w_real.json> <w_sham.json>")
        real_groups = sr.parse_log(pathlib.Path(args.paths[0]))
        sham_groups = sr.parse_log(pathlib.Path(args.paths[1]))
        res = shamkill(real_groups, sham_groups, args.cell_real, args.cell_sham, args.seed, args.paths[2], args.paths[3])
        print(json.dumps(res, indent=1, sort_keys=True))
        print("S2F_SHAMKILL %s" % ("OK (advantage gone on sham)" if res.get("shamkill_ok") else "REFUSED (advantage survives sham)"))
        return 0 if res.get("shamkill_ok") else 1
    if args.cmd == "g":
        if not args.paths:
            ap.error("g needs <log>")
        try:
            seeds = tuple(int(x) for x in args.seeds.split(",") if x.strip())
        except ValueError:
            ap.error("--seeds must be a comma-separated integer list")
        if not seeds:
            ap.error("--seeds must not be empty")
        groups = sr.parse_log(pathlib.Path(args.paths[0]))
        res = generation_time(groups, args.cell, seeds)
        print(json.dumps(res, indent=1, sort_keys=True))
        if res.get("ok"):
            print("S2F_G_OK g=%.12g phi_star=%.12g organism_steps=%d births=%d"
                  % (res["g"], res["phi_star"], res["organism_steps_total"],
                     res["post_founding_births_total"]))
            return 0
        print("S2F_G_REFUSE: " + "; ".join(res.get("errors") or ["unknown validation error"]))
        return 1
    if args.cmd == "grain":
        if not args.paths or args.g is None:
            ap.error("grain needs <log> --seed K --cells ... --g <generation_time>")
        groups = sr.parse_log(pathlib.Path(args.paths[0]))
        cells = [c for c in args.cells.split(",") if c]
        res = grain_table(groups, cells, args.seed, args.g)
        print(json.dumps(res, indent=1, sort_keys=True))
        print("S2F_GRAIN_CROSSOVER %s (phi*=%.4f, argmax D=%s, argmin|phi-phi*|=%s)"
              % ("OK" if res.get("crossover_ok") else "MISMATCH", res.get("phi_star", float("nan")),
                 res.get("argmax_D"), res.get("argmin_|phi-phi*|")))
        return 0 if res.get("crossover_ok") else 1
    if args.cmd == "arms":
        if not args.paths:
            ap.error("arms needs <log>")
        groups = sr.parse_log(pathlib.Path(args.paths[0]))
        res = arms_table(groups, args.seed)
        print(json.dumps(res, indent=1, sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
