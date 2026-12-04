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
import subprocess
import sys
import time

from cwlin import (Network, analyse, death_certificate, deletion_fixed_point,
                   nonzero_flux, null_reactions, strict_flux_feasible,
                   verify_certificate, frac_str, ONE)
from fractions import Fraction
import networks_cwlin
import organ_extract

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
RESULTS = os.path.join(REPO, "results", "experiments", "EXP-2026-4121")
DESIGN = os.path.join(REPO, "docs", "designs", "EXP-CWLIN-F1.json")
PREREG = os.path.join(HERE, "predictions_cwlin.json")
CONTROLS = os.path.join(HERE, "controls.json")
ORGAN_SOURCE = os.path.join(REPO, "core", "src", "organ.rs")


FAMILY_FILES = ("cwlin.py", "networks_cwlin.py", "organ_extract.py",
                "verdicts_cwlin.py", "selftest_cwlin.py")
REVIEW_PATH = os.path.join(HERE, "review.json")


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


def verify_manifests(design, prereg):
    """The engine manifest must match the tree in every place that names it.

    Review 7950db22 (CWLIN-M1) found the driver sha living in four places with
    three values: prereg.engine, design.reproducibility.driver_sha256,
    design.design.variables.fixed and controls.engine_sha256.  A frozen manifest
    that disagrees with the tree cannot be checked by a reader, so a mismatch
    stops the run here instead of surfacing at review time.
    """
    disk = {name: sha256_file(os.path.join(HERE, name)) for name in FAMILY_FILES}
    with open(CONTROLS, "r", encoding="utf-8") as handle:
        controls = json.load(handle)
    problems = []
    if prereg.get("engine") != disk:
        problems.append("prereg.engine %r" % (prereg.get("engine"),))
    if controls.get("engine_sha256") != disk:
        problems.append("controls.engine_sha256 %r" % (controls.get("engine_sha256"),))
    if design["reproducibility"].get("driver_sha256") != disk["verdicts_cwlin.py"]:
        problems.append("design.reproducibility.driver_sha256 %r"
                        % (design["reproducibility"].get("driver_sha256"),))
    fixed = " | ".join(design["design"]["variables"].get("fixed", []))
    if disk["verdicts_cwlin.py"][:8] not in fixed:
        problems.append("design.design.variables.fixed does not name the driver %s"
                        % disk["verdicts_cwlin.py"][:8])
    if problems:
        raise SystemExit("engine manifest does not match the tree:\n  "
                         + "\n  ".join(problems))
    return disk


def review_link(design_sha):
    """Machine link to the review artifact instead of a paraphrase of it."""
    if not os.path.exists(REVIEW_PATH):
        return {"provisional": True, "review_verdict": "no_artifact",
                "review_sha256": None, "review_design_sha256": None,
                "review_matches_current_design": False}
    with open(REVIEW_PATH, "rb") as handle:
        raw = handle.read()
    doc = json.loads(raw.decode("utf-8"))
    matches = doc.get("design_sha256") == design_sha
    approved = doc.get("verdict") == "approved"
    findings = doc.get("findings", [])
    severities = {str(item.get("id")): str(item.get("severity", "")).strip().upper()
                  for item in findings}
    # H4 (checks/artifact_honesty.py): provisional=false рядом с непустым
    # open_findings обязан сказать, блокируют ли находки, иначе читатель не
    # отличает "принято с оговоркой" от "принято, а оговорки забыли".  Значение
    # выводится из severity в review.json, а не вписывается руками; правило
    # fail-closed — неблокирующей считается только явная MINOR, отсутствующая
    # или неизвестная severity считается блокирующей.
    open_findings_blocking = any(sev != "MINOR" for sev in severities.values())
    # Reviews 4e3b74bf / 2dc52ff5 (P-141): "approved" alone is not approval.
    # An approved review of OTHER bytes used to come out as provisional: false
    # right next to review_matches_current_design: false -- the very state G003
    # guards against, reproduced inside the artifact.  Stale approval is not
    # approval, so the two facts are conjoined here.
    return {
        "provisional": not (approved and matches),
        "review_verdict": doc.get("verdict"),
        "provisional_rule": "provisional = not (review_verdict == approved and "
                            "review_matches_current_design)",
        "review_sha256": hashlib.sha256(raw).hexdigest(),
        "reviewer_id": doc.get("reviewer_id"),
        "review_design_sha256": doc.get("design_sha256"),
        "design_sha256_at_run": design_sha,
        "review_matches_current_design": matches,
        "open_findings": [item.get("id") for item in findings],
        "open_findings_severity": severities,
        "open_findings_blocking": open_findings_blocking,
        "note": "ревью проверяет байты дизайна; правки, закрывающие его находки, "
                "меняют эти байты, поэтому здесь записано, какой именно снимок "
                "дизайна видело ревью и совпадает ли он с текущим; approved по "
                "чужим байтам provisional не снимает",
    }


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


EMIT_SNIPPET = """
import json, sys
sys.path.insert(0, %r)
import networks_cwlin, organ_extract
from cwlin import analyse
text = open(%r, encoding="utf-8").read()
organ = organ_extract.network_from(organ_extract.read_a(text))
nets = [networks_cwlin.network_scc_counterexample(),
        networks_cwlin.network_bow_tie(),
        networks_cwlin.network_bow_tie_unfed(),
        organ]
print(json.dumps({net.id: analyse(net) for net in nets},
                 sort_keys=True, ensure_ascii=False))
"""


def subprocess_report(ids):
    """Recompute the reports in a separate interpreter and return them as JSON."""
    snippet = EMIT_SNIPPET % (HERE, ORGAN_SOURCE)
    out = subprocess.check_output([sys.executable, "-c", snippet])
    return out.decode("utf-8")



def quick_verdict(net):
    """Verdict without the witness vector.

    Controls only need to know whether the verdict moved and whether a
    certificate appeared; the expensive part of `analyse` is the witness search
    on a live network, and the witness is an artifact of a governed arm, not of a
    control variant.  Fourier-Motzkin still decides P3 here, so the verdict is
    the same one `analyse` reports.
    """
    support, trace = deletion_fixed_point(net)
    nulls = set(null_reactions(net))
    dead = [j for j in range(len(net.reactions)) if j not in support and j not in nulls]
    p2 = nonzero_flux(net, support) if support else False
    p3 = strict_flux_feasible(net, support) if support else False
    cert = death_certificate(net, dead) if dead else None
    verdict = ("self_sustaining" if p3
               else ("partially_sustaining" if p2 else "dead"))
    return {
        "verdict": verdict,
        "fixed_point": [net.reaction_ids[j] for j in support],
        "deleted": [net.reaction_ids[j] for j in dead],
        "null_reactions": [net.reaction_ids[j] for j in sorted(nulls)],
        "p2_nonzero_flux": p2,
        "p3_strict_flux": p3,
        "certificate_present": cert is not None and cert["t"] > 0,
        "certificate_t": None if cert is None else frac_str(cert["t"]),
    }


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
        planted_report = quick_verdict(planted)
        out["fires"] = {
            "status": "pass" if (report["verdict"] == "dead"
                                 and planted_report["verdict"] != "dead"
                                 and not planted_report["certificate_present"])
                      else "fail",
            "applicable": True,
            "base_verdict": report["verdict"],
            "planted_verdict": planted_report["verdict"],
            "planted_certificate_t": planted_report["certificate_t"],
            "pass": (report["verdict"] == "dead"
                     and planted_report["verdict"] != "dead"
                     and not planted_report["certificate_present"]),
            "note": "производство из ничего обязано снять сертификат и сменить "
                    "вердикт; если не снимает — прибор не видит баланс",
        }
    else:
        out["fires"] = {
            "status": "not_applicable",
            "applicable": False,
            "base_verdict": report["verdict"],
            "note": "сеть уже самоподдерживающаяся: сертификата нет, ломать "
                    "нечего; контроль fires на ней не определён и не засчитывается "
                    "как пройденный",
        }
    # silent -- same matrix twice, byte-identical report
    fresh = json.loads(subprocess_report([net.id]))[net.id]
    silent_ok = (json.dumps(fresh, sort_keys=True, ensure_ascii=False)
                 == json.dumps(report, sort_keys=True, ensure_ascii=False))
    out["silent"] = {
        "status": "pass" if silent_ok else "fail",
        "cross_process": True,
        "note": "счёт повторяется в ОТДЕЛЬНОМ процессе (другой PYTHONHASHSEED); "
                "отчёт обязан совпасть до байта, включая p и вердикт",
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
            "status": "pass" if checks["margins_strictly_positive"] else "fail",
            "pass": checks["margins_strictly_positive"],
            "t": frac_str(cert["t"]),
            "t_scaled_by_3_over_7": frac_str(scaled["t"]),
            "note": "нормировка p на положительное число не меняет вердикт: "
                    "знаки маржей сохраняются",
        }
    else:
        out["specific"] = {
            "status": "not_applicable",
            "note": "сертификата нет (сеть самоподдерживающаяся): нормировать "
                    "нечего; контроль не засчитывается как пройденный",
        }
    # sham -- a reaction that produces and consumes nothing changes nothing
    sham_net = add_null_reaction(net)
    sham_report = quick_verdict(sham_net)
    out["sham"] = {
        "status": "pass" if (sham_report["verdict"] == report["verdict"]
                             and sham_report["null_reactions"] == ["sham_null"]
                             and sham_report["fixed_point"] == report["fixed_point"])
                  else "fail",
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


def cost_scale_robustness(net, report):
    """Verdict must not depend on the size of the repair costs.

    For a network that carries an `energy` pool no reaction produces, scaling the
    energy coefficient of every reaction by a positive rational cannot create a
    producer of energy; the verdict must stay where it was. This is the check
    that the old limitations claimed without running it.
    """
    if "energy" not in net.components:
        return {"status": "not_applicable",
                "note": "в сети нет общего пула энергии: контроль не определён"}
    outcomes = {}
    for factor in (Fraction(1, 2), Fraction(1), Fraction(3)):
        reactions = []
        for rid, terms in net.reactions:
            scaled = dict(terms)
            if "energy" in scaled:
                scaled["energy"] = scaled["energy"] * factor
            reactions.append((rid, scaled))
        variant = Network(net.id + "_cost" + str(factor).replace("/", "_"),
                          net.components, reactions,
                          source="cost-scale robustness")
        outcomes[str(factor)] = quick_verdict(variant)["verdict"]
    same = len(set(outcomes.values())) == 1
    return {
        "status": "pass" if same else "fail",
        "verdicts": outcomes,
        "base_verdict": report["verdict"],
        "note": "стоимость ремонта в organ.rs — параметр Part::cost; в сети взяты "
                "единичные стоимости. Умножение энергетического коэффициента на "
                "1/2 и 3 не меняет вердикт: энергию не производит ни одна реакция",
    }


ANCHOR_DETAIL = {}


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
    anchor = verify_anchor(report, predicted)
    ANCHOR_DETAIL[report["network"]["id"]] = anchor
    checks["anchor_p_valid"] = (True if anchor is None
                                else bool(anchor["p_sums_to_one"]
                                          and anchor["margins_positive"]))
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
    design_sha = sha256_file(DESIGN)
    verify_manifests(design, prereg)
    review = review_link(design_sha)
    primary, supplementary, organ_comparison = governed_networks()

    controls_all = {}
    reports = {}
    for net in primary + supplementary:
        report = analyse(net)
        reports[net.id] = report
        if net in primary:
            controls_all[net.id] = run_controls(net, report)
            controls_all[net.id]["cost_scale"] = cost_scale_robustness(net, report)

    comparisons = {}
    for net_id, report in reports.items():
        predicted = prereg["networks"].get(net_id)
        if predicted is None:
            raise SystemExit("prediction missing for %s" % net_id)
        comparisons[net_id] = compare_with_prereg(report, predicted)

    # A non-boolean check value used to be taken as "not True" and turned a full
    # match into a false o1/o2 = false (run 05:18Z).  Refuse to aggregate then.
    for net_id, checks in comparisons.items():
        for name, value in checks.items():
            if not isinstance(value, bool):
                raise TypeError("check %s/%s is %r, not a bool: the aggregator "
                                "refuses to interpret it" % (net_id, name, value))
    o1 = all(all(v is True for v in checks.values()) for checks in comparisons.values())
    o2 = all((r["certificate_checks"] is None
              or all(v is True for k, v in r["certificate_checks"].items()
                     if k not in ("margins", "p_dot_N")))
             for r in reports.values())
    o3_detail = {}
    for net_id, controls in controls_all.items():
        statuses = {name: item.get("status") for name, item in controls.items()}
        o3_detail[net_id] = statuses
    o3 = all(all(status in ("pass", "not_applicable")
                 for status in statuses.values())
             and "pass" in statuses.values()
             for statuses in o3_detail.values())
    organ_ok = organ_comparison["readers_agree"]
    elapsed = time.time() - started

    summary = {
        "task": "EXP-2026-4121",
        "design": "docs/designs/EXP-CWLIN-F1.json",
        "design_sha256": design_sha,
        "prereg_sha256": prereg_sha,
        "engine_sha256": sha256_file(os.path.join(HERE, "cwlin.py")),
        "driver_sha256": sha256_file(os.path.join(HERE, "verdicts_cwlin.py")),
        "family_files_sha256": {name: sha256_file(os.path.join(HERE, name))
                                for name in FAMILY_FILES},
        "review": review,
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
            "o3_controls_defined_and_pass": o3,
            "o3_statuses": o3_detail,
            "cost_scale_robustness": {net_id: controls_all[net_id]["cost_scale"]["status"]
                                      for net_id in controls_all},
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
        "controls_status": o3_detail,
        "comparisons": comparisons,
        "anchor_certificates_checked_by_multiplication": ANCHOR_DETAIL,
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
