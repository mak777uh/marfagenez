"""Driver for EXP-2026-4121: run the governed networks, the controls, the artifacts.

Order of work, enforced by code:
  1. the design and the pre-registration are read from disk and their sha256 is
     checked against the frozen value; a mismatch stops the run (a pre-register
     that can be edited after the fact is not a pre-register);
  2. the four controls are applied to the governed networks;
  3. only then are the governed verdicts computed and compared with the frozen
     predictions;
  4. artifacts are written under results/experiments/EXP-2026-4121/.

Run:
  python3 verdicts_cwlin.py            # governed run, writes artifacts
  python3 verdicts_cwlin.py --dry-run  # same computation, writes nothing
"""

import hashlib
import json
import os
import sys
import time

from cwlin import (Network, analyse, death_certificate, verify_certificate,
                   frac_str, ONE)
from fractions import Fraction
import networks_cwlin
import organ_extract

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
RESULTS = os.path.join(REPO, "results", "experiments", "EXP-2026-4121")
DESIGN = os.path.join(REPO, "docs", "designs", "EXP-CWLIN-F1.json")
PREREG = os.path.join(HERE, "predictions_cwlin.json")
CONTROLS = os.path.join(HERE, "controls.json")
ORGAN_SOURCE = os.path.join(REPO, "core", "src", "organ.rs")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_prereg():
    with open(DESIGN, "r", encoding="utf-8") as handle:
        design = json.load(handle)
    with open(PREREG, "rb") as handle:
        raw = handle.read()
    actual = hashlib.sha256(raw).hexdigest()
    frozen = design["prereg"]["sha256"]
    if actual != frozen:
        raise SystemExit("prereg sha256 %s != frozen %s: refusing to run"
                         % (actual, frozen))
    return design, json.loads(raw.decode("utf-8")), actual


def governed_networks():
    with open(ORGAN_SOURCE, "r", encoding="utf-8") as handle:
        text = handle.read()
    extraction_a = organ_extract.read_a(text)
    extraction_b = organ_extract.read_b(text)
    same, digest = organ_extract.compare(extraction_a, extraction_b)
    organ = organ_extract.network_from(extraction_a)
    organ_comparison = {
        "path": "core/src/organ.rs",
        "readers_agree": same,
        "sha256": digest,
        "sha256_reader_a": hashlib.sha256(
            organ_extract.canonical(extraction_a).encode("utf-8")).hexdigest(),
        "sha256_reader_b": hashlib.sha256(
            organ_extract.canonical(extraction_b).encode("utf-8")).hexdigest(),
        "components": len(extraction_a["components"]),
        "reactions": len(extraction_a["reactions"]),
        "gating": extraction_a["gating"],
    }
    primary = [networks_cwlin.network_scc_counterexample(),
               networks_cwlin.network_bow_tie(),
               organ]
    supplementary = [networks_cwlin.network_bow_tie_unfed()]
    return primary, supplementary, organ_comparison


def plant_from_nothing(net, component):
    """Copy of the network plus a reaction that produces `component` from nothing."""
    rxns = [(rid, dict(terms)) for rid, terms in net.reactions]
    rxns.append(("planted_from_nothing", {component: Fraction(1)}))
    return Network(net.id + "_fires", net.components, rxns,
                   source="fires control: planted production from nothing")


def add_null_reaction(net):
    rxns = [(rid, dict(terms)) for rid, terms in net.reactions]
    rxns.append(("sham_null", {}))
    return Network(net.id + "_sham", net.components, rxns,
                   source="sham control: reaction that produces and consumes nothing")


def run_controls(net, report):
    """fires / silent / specific / sham on one governed network."""
    out = {}
    # fires -- only meaningful where there is a certificate to break
    if report["verdict"] == "dead":
        planted = plant_from_nothing(net, net.components[0])
        planted_report = analyse(planted)
        out["fires"] = {
            "applicable": True,
            "base_verdict": report["verdict"],
            "planted_verdict": planted_report["verdict"],
            "planted_certificate_t": (None if planted_report["certificate"] is None
                                      else planted_report["certificate"]["t"]),
            "pass": (report["verdict"] == "dead"
                     and planted_report["verdict"] != "dead"
                     and planted_report["certificate"] is None),
            "note": "производство из ничего обязано снять сертификат и сменить "
                    "вердикт; если не снимает — прибор не видит баланс",
        }
    else:
        out["fires"] = {
            "applicable": False,
            "base_verdict": report["verdict"],
            "pass": True,
            "note": "сеть уже самоподдерживающаяся: сертификата нет, ломать "
                    "нечего; контроль fires на ней не определён",
        }
    # silent -- same matrix twice, byte-identical report
    out["silent"] = {
        "pass": json.dumps(analyse(net), sort_keys=True, ensure_ascii=False)
                == json.dumps(report, sort_keys=True, ensure_ascii=False),
        "note": "повторный счёт на той же матрице обязан дать тот же отчёт "
                "до байта, включая p и вердикт",
    }
    # specific -- a certificate scaled by a positive rational stays a certificate
    if report["certificate"] is not None:
        cert = death_certificate(net, [net.reaction_ids.index(r)
                                       for r in report["certificate"]["support"]])
        scaled = {"p": [value * Fraction(3, 7) for value in cert["p"]],
                  "p_dot_N": [value * Fraction(3, 7) for value in cert["p_dot_N"]],
                  "margins": [value * Fraction(3, 7) for value in cert["margins"]],
                  "t": cert["t"] * Fraction(3, 7),
                  "support": cert["support"]}
        checks = verify_certificate(net, scaled)
        out["specific"] = {
            "pass": checks["margins_strictly_positive"],
            "t": frac_str(cert["t"]),
            "t_scaled_by_3_over_7": frac_str(scaled["t"]),
            "note": "нормировка p на положительное число не меняет вердикт: "
                    "знаки маржей сохраняются",
        }
    else:
        out["specific"] = {
            "pass": True,
            "note": "сертификата нет (сеть самоподдерживающаяся): нормировать "
                    "нечего; на этой сети контроль specific не определён",
        }
    # sham -- a reaction that produces and consumes nothing changes nothing
    sham_net = add_null_reaction(net)
    sham_report = analyse(sham_net)
    out["sham"] = {
        "pass": (sham_report["verdict"] == report["verdict"]
                 and sham_report["null_reactions"] == ["sham_null"]
                 and sham_report["fixed_point"] == report["fixed_point"]),
        "base_verdict": report["verdict"],
        "sham_verdict": sham_report["verdict"],
        "null_reactions": sham_report["null_reactions"],
        "note": "нулевая колонка обязана быть названа и не менять ни вердикт, "
                "ни сертификат; иначе нулевая реакция объявляет жизнь",
    }
    return out


def compare_with_prereg(report, predicted):
    checks = {}
    checks["verdict"] = report["verdict"] == predicted["verdict"]
    checks["fixed_point"] = sorted(report["fixed_point"]) == sorted(predicted["fixed_point"])
    checks["deleted"] = sorted(report["deleted"]) == sorted(predicted["deleted"])
    checks["p2"] = report["predicates"]["p2_nonzero_flux"] == predicted["p2_nonzero_flux"]
    checks["p3"] = report["predicates"]["p3_strict_flux"] == predicted["p3_strict_flux"]
    checks["f022"] = report["f022"]["f022"] == predicted["f022"]
    checks["certificate_present"] = ((report["certificate"] is not None)
                                     == predicted["certificate_present"])
    if predicted["certificate_present"]:
        checks["certificate_t"] = (report["certificate"] is not None
                                   and report["certificate"]["t"] == predicted["certificate_t"])
        checks["certificate_margins"] = (
            report["certificate"] is not None
            and report["certificate"]["margins"] == predicted["certificate_margins"])
    else:
        checks["certificate_t"] = report["certificate"] is None
        checks["certificate_margins"] = report["certificate"] is None
    checks["anchor_p_valid"] = verify_anchor(report, predicted)
    return checks


def verify_anchor(report, predicted):
    """The hand-written anchor certificate must be verifiable by multiplication."""
    anchor = predicted.get("anchor_p")
    if not anchor:
        return None
    net_report = report["network"]
    support = predicted.get("anchor_support", [])
    total = Fraction(0)
    margins = {}
    for comp, value in anchor.items():
        total += Fraction(value)
    for j, rid in enumerate(net_report["reactions"]):
        if rid["id"] not in support:
            continue
        s = Fraction(0)
        for comp, value in anchor.items():
            s += Fraction(value) * Fraction(rid["net"].get(comp, "0"))
        margins[rid["id"]] = frac_str(-s)
    return {"p_sums_to_one": total == 1,
            "margins_positive": all(Fraction(v) > 0 for v in margins.values()),
            "margins": margins}


def main(argv):
    dry_run = "--dry-run" in argv
    started = time.time()
    design, prereg, prereg_sha = load_prereg()
    primary, supplementary, organ_comparison = governed_networks()

    controls_all = {}
    reports = {}
    for net in primary + supplementary:
        report = analyse(net)
        reports[net.id] = report
        if net in primary:
            controls_all[net.id] = run_controls(net, report)

    comparisons = {}
    for net_id, report in reports.items():
        predicted = prereg["networks"].get(net_id)
        if predicted is None:
            raise SystemExit("prediction missing for %s" % net_id)
        comparisons[net_id] = compare_with_prereg(report, predicted)

    o1 = all(all(v is True for v in checks.values()) for checks in comparisons.values())
    o2 = all((r["certificate_checks"] is None
              or all(v is True for k, v in r["certificate_checks"].items()
                     if k != "margins"))
             for r in reports.values())
    o3 = all(c["pass"] for controls in controls_all.values()
             for c in controls.values())
    organ_ok = organ_comparison["readers_agree"]
    elapsed = time.time() - started

    summary = {
        "task": "EXP-2026-4121",
        "design": "docs/designs/EXP-CWLIN-F1.json",
        "prereg_sha256": prereg_sha,
        "engine_sha256": sha256_file(os.path.join(HERE, "cwlin.py")),
        "parameters": {
            "arithmetic": "exact rational (fractions.Fraction)",
            "feasibility_oracle": "Fourier-Motzkin elimination",
            "optimiser": "exact vertex enumeration",
            "networks": [r["network"]["id"] for r in reports.values()],
            "seed": 0,
            "horizon": "n/a: аналитический расчёт без интегрирования по времени; "
                       "шагов по времени 0, τ не входит (P-102 неприменим)",
            "cost_budget_cpu_seconds": 3600,
        },
        "numbers": {
            "networks": len(reports),
            "o1_predictions_match": o1,
            "o2_certificates_verify": o2,
            "o3_controls_pass": o3,
            "organ_readers_agree": organ_ok,
            "mismatched_checks": [k for k, checks in comparisons.items()
                                  for name, value in checks.items() if value is not True],
            "verdicts": {net_id: {"verdict": r["verdict"],
                                  "fixed_point_size": r["fixed_point_size"],
                                  "certificate_t": (None if r["certificate"] is None
                                                    else r["certificate"]["t"]),
                                  "f022": r["f022"]["f022"]}
                         for net_id, r in reports.items()},
            "wall_seconds": round(elapsed, 3),
        },
        "controls": controls_all,
        "comparisons": comparisons,
        "organ_extraction": organ_comparison,
    }

    if not dry_run:
        os.makedirs(RESULTS, exist_ok=True)
        os.makedirs(os.path.join(RESULTS, "certificates"), exist_ok=True)
        write_json(os.path.join(RESULTS, "summary.json"), summary)
        write_json(os.path.join(RESULTS, "run-cwlin.json"), {
            "summary": summary,
            "reports": reports,
        })
        write_json(os.path.join(RESULTS, "networks.json"), {
            net_id: r["network"] for net_id, r in reports.items()})
        write_json(os.path.join(RESULTS, "organ-extraction.json"), organ_comparison)
        for net_id, report in reports.items():
            if report["certificate"] is not None:
                write_json(os.path.join(RESULTS, "certificates", net_id + ".json"), {
                    "network": net_id,
                    "support": report["certificate"]["support"],
                    "p": report["certificate"]["p"],
                    "margins": report["certificate"]["margins"],
                    "t": report["certificate"]["t"],
                    "checks": report["certificate_checks"],
                    "statement": "p >= 0, p.N_j <= -t < 0 для каждой реакции "
                                 "носителя: положительного самоподдерживающего "
                                 "потока на этом носителе не существует",
                })

    print(json.dumps({
        "o1": o1, "o2": o2, "o3": o3, "organ_readers_agree": organ_ok,
        "mismatches": summary["numbers"]["mismatched_checks"],
        "verdicts": summary["numbers"]["verdicts"],
        "wall_seconds": summary["numbers"]["wall_seconds"],
    }, ensure_ascii=False, indent=1, sort_keys=True))
    return 0 if (o1 and o2 and o3 and organ_ok) else 1


def write_json(path, payload):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1, sort_keys=True)
        handle.write("\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
