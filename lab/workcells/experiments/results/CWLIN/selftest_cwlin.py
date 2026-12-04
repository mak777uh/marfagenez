"""Self-test of the CWLIN engine on networks that are NOT the governed ones.

Purpose: make the instrument's correctness a measured object before the run
touches the three governed networks.  Nothing here is a governed network and no
governed verdict is computed, so the pre-registration stays honest.

Checks
  1. textbook networks with a hand-known verdict (autocatalytic, decay, the
     lossy pair of P-108, and the same pair fed from outside);
  2. on a batch of pseudo-random integer networks (fixed seed, no floats):
     the two independent methods agree on P3 (strict flux) for every support
     (disagreements counted, must be 0);
  3. the Farkas/Stiemke alternative holds on every support of every random
     network: P2 and a strictly negative certificate never coexist and never
     both fail (violations counted, must be 0);
  4. the four control shapes on toy networks: fires changes the verdict, sham
     does not, silent is identical, scaling a certificate does not change it.

Run:  python3 selftest_cwlin.py [n_random]   (default 120)
Exit code 0 only when every check passes.
"""

import json
import os
import random
import sys
import time
from fractions import Fraction

from cwlin import (Network, analyse, death_certificate, nonzero_flux,
                   strict_flux_feasible, verify_certificate, witness_flux,
                   frac_str, ONE)


HERE = os.path.dirname(os.path.abspath(__file__))


def net(net_id, comps, rxns):
    return Network(net_id, comps, rxns)


def check_textbook():
    autocatalytic = net("toy_autocatalytic", ["A"], [("grow", {"A": 1})])
    decay = net("toy_decay", ["A"], [("decay", {"A": -1})])
    lossy = net("toy_lossy_pair", ["W1", "W2"],
                [("l1", {"W1": -1, "W2": Fraction(1, 2)}),
                 ("l2", {"W2": -1, "W1": Fraction(1, 2)})])
    fed = net("toy_fed_pair", ["X", "W1", "W2"],
              [("feed1", {"W1": 1}), ("feed2", {"W2": 1}),
               ("l1", {"W1": -1, "W2": Fraction(1, 2)}),
               ("l2", {"W2": -1, "W1": Fraction(1, 2)})])
    expected = {
        "toy_autocatalytic": "self_sustaining",
        "toy_decay": "dead",
        "toy_lossy_pair": "dead",
        "toy_fed_pair": "self_sustaining",
    }
    out = {}
    failures = 0
    for network in (autocatalytic, decay, lossy, fed):
        report = analyse(network)
        ok = report["verdict"] == expected[network.id]
        failures += 0 if ok else 1
        out[network.id] = {
            "verdict": report["verdict"],
            "expected": expected[network.id],
            "ok": ok,
            "fixed_point": report["fixed_point"],
            "certificate_t": (None if report["certificate"] is None
                              else report["certificate"]["t"]),
            "certificate_checks": (None if report["certificate_checks"] is None
                                   else {k: v for k, v in
                                         report["certificate_checks"].items()
                                         if k != "margins"}),
        }
    return out, failures


def random_networks(count, seed=20261204):
    rng = random.Random(seed)
    made = []
    for k in range(count):
        ncomp = rng.randint(2, 3)
        nrxn = rng.randint(2, 4)
        comps = ["c%d" % i for i in range(ncomp)]
        rxns = []
        for j in range(nrxn):
            terms = {}
            for comp in comps:
                value = rng.choice([0, 0, 0, 1, -1, 2, -2])
                if value:
                    terms[comp] = Fraction(value)
            if not terms:
                terms[comps[0]] = Fraction(1)
            rxns.append(("q%d" % j, terms))
        made.append(Network("rand_%03d" % k, comps, rxns))
    return made


def check_cross_methods(networks):
    disagreements = []
    alternative_violations = []
    bad_margins = []
    supports_checked = 0
    for network in networks:
        for mask in range(1, 1 << len(network.reactions)):
            support = [j for j in range(len(network.reactions)) if mask >> j & 1]
            supports_checked += 1
            fm_p3 = strict_flux_feasible(network, support)
            witness = witness_flux(network, support)
            if fm_p3 != (witness is not None):
                disagreements.append({
                    "network": network.id,
                    "support": [network.reaction_ids[j] for j in support],
                    "fm_p3": fm_p3,
                    "vertex_witness": witness is not None,
                })
            p2 = nonzero_flux(network, support)
            cert = death_certificate(network, support)
            has_cert = cert is not None and cert["t"] > 0
            if has_cert:
                checks = verify_certificate(network, cert)
                if not (checks["margins_strictly_positive"]
                        and checks["p_nonnegative"] and checks["p_sums_to_one"]):
                    bad_margins.append({
                        "network": network.id,
                        "support": [network.reaction_ids[j] for j in support],
                        "checks": {k: v for k, v in checks.items() if k != "margins"},
                    })
            if p2 and has_cert:
                alternative_violations.append({
                    "network": network.id,
                    "support": [network.reaction_ids[j] for j in support],
                    "kind": "flux and certificate together",
                })
            if (not p2) and (not has_cert):
                alternative_violations.append({
                    "network": network.id,
                    "support": [network.reaction_ids[j] for j in support],
                    "kind": "neither flux nor certificate",
                })
    report = {
        "supports_checked": supports_checked,
        "method_disagreements": disagreements[:5],
        "method_disagreement_count": len(disagreements),
        "alternative_violations": alternative_violations[:5],
        "alternative_violation_count": len(alternative_violations),
        "bad_certificates": bad_margins[:5],
        "bad_certificate_count": len(bad_margins),
    }
    return report, len(disagreements) + len(alternative_violations) + len(bad_margins)


def check_controls_shape():
    """The four control shapes, on toy networks, before they are used for real."""
    base = net("ctl_fires_base", ["W1", "W2"],
               [("l1", {"W1": -1, "W2": Fraction(1, 2)}),
                ("l2", {"W2": -1, "W1": Fraction(1, 2)})])
    base_report = analyse(base)
    silent_report = analyse(base)
    fired = net("ctl_fires", ["W1", "W2"],
                [("l1", {"W1": -1, "W2": Fraction(1, 2)}),
                 ("l2", {"W2": -1, "W1": Fraction(1, 2)}),
                 ("from_nothing", {"W1": 1})])
    fired_report = analyse(fired)
    alive = net("ctl_sham_base", ["A", "B"],
                [("p1", {"B": 1}), ("p2", {"A": 1})])
    alive_report = analyse(alive)
    sham = net("ctl_sham", ["A", "B"],
               [("p1", {"B": 1}), ("p2", {"A": 1}), ("sham_null", {})])
    sham_report = analyse(sham)
    # specific: a certificate multiplied by a positive rational stays a
    # certificate (margins scale, signs do not)
    decay = net("ctl_specific", ["A"], [("decay", {"A": -1})])
    cert = death_certificate(decay, [0])
    scaled = {"p": [value * Fraction(3, 7) for value in cert["p"]],
              "p_dot_N": [value * Fraction(3, 7) for value in cert["p_dot_N"]],
              "margins": [value * Fraction(3, 7) for value in cert["margins"]],
              "t": cert["t"] * Fraction(3, 7), "support": cert["support"]}
    scaled_checks = verify_certificate(decay, scaled)
    checks = {
        "fires_changes_verdict": {
            "base": base_report["verdict"],
            "with_planted_reaction": fired_report["verdict"],
            "ok": base_report["verdict"] != fired_report["verdict"],
        },
        "sham_keeps_verdict": {
            "base": alive_report["verdict"],
            "with_sham": sham_report["verdict"],
            "null_reactions": sham_report["null_reactions"],
            "ok": (alive_report["verdict"] == sham_report["verdict"]
                   and sham_report["null_reactions"] == ["sham_null"]),
        },
        "silent_identical": {
            "ok": json.dumps(base_report, sort_keys=True)
                  == json.dumps(silent_report, sort_keys=True),
        },
        "specific_scale_invariant": {
            "original_t": frac_str(cert["t"]),
            "scaled_t": frac_str(scaled["t"]),
            "margins_positive_after_scaling": scaled_checks["margins_strictly_positive"],
            "ok": scaled_checks["margins_strictly_positive"],
        },
    }
    failures = sum(0 if c["ok"] else 1 for c in checks.values())
    return checks, failures


def main(argv):
    started = time.time()
    count = int(argv[1]) if len(argv) > 1 else 120
    textbook, f1 = check_textbook()
    cross, f2 = check_cross_methods(random_networks(count))
    controls, f3 = check_controls_shape()
    elapsed = time.time() - started
    report = {
        "textbook": textbook,
        "cross_methods": cross,
        "controls_shape": controls,
        "random_networks": count,
        "seed": 20261204,
        "failures": f1 + f2 + f3,
        "rc": 0 if (f1 + f2 + f3) == 0 else 1,
        "command": "python3 lab/workcells/experiments/results/CWLIN/selftest_cwlin.py %d"
                   % count,
        "wall_seconds": round(elapsed, 3),
    }
    text = json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True)
    # The log used to be a hand-written note; review 7950db22, m3.  The
    # instrument now writes both files itself, so the cost note cites a
    # measurement and not a memory.
    with open(os.path.join(HERE, "selftest_cwlin.json"), "w", encoding="utf-8") as handle:
        handle.write(text + "\n")
    with open(os.path.join(HERE, "selftest_cwlin.log"), "w", encoding="utf-8") as handle:
        handle.write("command: %s\n" % report["command"])
        handle.write("wall_seconds %s\n" % report["wall_seconds"])
        handle.write("rc %d\n" % report["rc"])
        handle.write("failures %d\n" % report["failures"])
        handle.write("supports_checked %s\n" % cross["supports_checked"])
        handle.write("report selftest_cwlin.json (порождается этой же командой)\n")
    print(text)
    return report["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv))
