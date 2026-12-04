"""Driver for EXP-2026-4122: the k-out-of-m repair chain against the review polynomial.

Order enforced by code: the design and the pre-registration are read first and
their sha256 checked against the frozen value; a mismatch stops the run.

Run:
  python3 verdicts_cwrep.py            # governed run, writes artifacts
  python3 verdicts_cwrep.py --dry-run  # computation only, writes nothing
"""

import hashlib
import json
import os
import sys
import time
from fractions import Fraction

import cwrep

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
RESULTS = os.path.join(REPO, "results", "experiments", "EXP-2026-4122")
DESIGN = os.path.join(REPO, "docs", "designs", "EXP-CWREP-F1.json")
PREREG = os.path.join(HERE, "predictions_cwrep.json")
CONTROLS = os.path.join(HERE, "controls.json")

K_GRID = [2, 3]
M_GRID = [3, 4, 5]
R_GRID = [Fraction(0), Fraction(1, 2), Fraction(1), Fraction(2), Fraction(5)]

FAMILY_FILES = ("cwrep.py", "verdicts_cwrep.py")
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
    if actual != design["prereg"]["sha256"]:
        raise SystemExit("prereg sha256 %s != frozen %s: refusing to run"
                         % (actual, design["prereg"]["sha256"]))
    return design, json.loads(raw.decode("utf-8")), actual


def verify_manifests(design, prereg):
    """Same preflight as the CWLIN driver: one manifest, four places, no drift.

    Review 04b1754b (CWLIN-CWREP-M1) found prereg.engine.verdicts_cwrep.py
    stuck at an older sha while the tree had moved; design.design.variables.fixed
    held a third value.  A mismatch now stops the run.
    """
    disk = {name: sha256_file(os.path.join(HERE, name)) for name in FAMILY_FILES}
    with open(CONTROLS, "r", encoding="utf-8") as handle:
        controls = json.load(handle)
    problems = []
    if prereg.get("engine") != disk:
        problems.append("prereg.engine %r" % (prereg.get("engine"),))
    if controls.get("engine_sha256") != disk:
        problems.append("controls.engine_sha256 %r" % (controls.get("engine_sha256"),))
    if design["reproducibility"].get("driver_sha256") != disk["verdicts_cwrep.py"]:
        problems.append("design.reproducibility.driver_sha256 %r"
                        % (design["reproducibility"].get("driver_sha256"),))
    fixed = " | ".join(design["design"]["variables"].get("fixed", []))
    if disk["verdicts_cwrep.py"][:8] not in fixed:
        problems.append("design.design.variables.fixed does not name the driver %s"
                        % disk["verdicts_cwrep.py"][:8])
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


def rel_deviation(measured, predicted):
    return (measured - predicted) / predicted


def arm_table():
    rows = []
    for k in K_GRID:
        for m in M_GRID:
            if m < k:
                continue
            for r in R_GRID:
                exact = cwrep.expected_time(k, m, r, "independent")
                formula = cwrep.repair_polynomial(k, m, r)
                competing = cwrep.expected_time(k, m, r, "competing")
                rows.append({
                    "k": k,
                    "m": m,
                    "r": cwrep.frac_str(r),
                    "exact_independent": cwrep.frac_str(exact),
                    "formula": cwrep.frac_str(formula),
                    "residual": cwrep.frac_str(exact - formula),
                    "exact_competing": cwrep.frac_str(competing),
                    "competing_deviation": cwrep.frac_str(
                        rel_deviation(competing, formula)),
                    "competing_deviation_float": round(
                        float(rel_deviation(competing, formula)), 6),
                })
    return rows


def two_threshold_table():
    rows = []
    for k_self in (2, 3):
        for k_func in (k_self + 1, k_self + 2):
            for m in (4, 5):
                if k_func > m:
                    continue
                for r in (Fraction(0), Fraction(1), Fraction(2)):
                    rows.append(cwrep.two_thresholds(k_self, k_func, m, r))
    return rows



def run_controls(prereg, table):
    """fires / sham / silent / specific, as written in controls.json."""
    limits = prereg["expected_r0_limits"]
    fires_rows = {"k=2,m=3": "5/6", "k=2,m=4": "13/12", "k=2,m=5": "77/60"}
    fires = all(cwrep.frac_str(cwrep.expected_time(int(key.split(",")[0][2:]),
                                                   int(key.split("m=")[1]), 0,
                                                   "independent")) == value
                for key, value in fires_rows.items())
    sham = all(cwrep.expected_time(k, m, 0, "competing")
               == cwrep.expected_time(k, m, 0, "independent")
               for k in K_GRID for m in M_GRID if m >= k)
    silent_exact = (cwrep.expected_time(2, 3, Fraction(1), "independent")
                    == cwrep.expected_time(2, 3, Fraction(1), "independent"))
    first = cwrep.simulate(2, 3, 1, 20261204, 2000, "independent")
    second = cwrep.simulate(2, 3, 1, 20261204, 2000, "independent")
    silent_mc = first == second
    ratios = {}
    for k in K_GRID:
        first = cwrep.expected_time(k, k, 0, "independent")
        target = cwrep.expected_time(k, 6, 0, "independent")
        linear = first * (6 - k + 1)          # линейная экстраполяция первого члена
        ratios["k=%d,m=%d_to_6" % (k, k)] = {
            "exact_at_first": cwrep.frac_str(first),
            "exact_at_6": cwrep.frac_str(target),
            "linear_extrapolation": cwrep.frac_str(linear),
            "ratio_to_linear": round(float(target / linear), 6),
            "sublinear": target < linear,
        }
    monotone_in_m = all(
        cwrep.expected_time(k, m, 0, "independent")
        < cwrep.expected_time(k, m + 1, 0, "independent")
        for k in K_GRID for m in (3, 4))
    return {
        "fires": {
            "pass": fires,
            "expected": fires_rows,
            "note": "rho = 0 обязан воспроизвести 5/6, 13/12, 77/60 — иначе цепь реализована не так, как описана",
        },
        "sham": {
            "pass": sham,
            "note": "при rho = 0 конкурирующий режим обязан совпасть с независимым: иначе в коде есть скрытый ремонт",
        },
        "silent": {
            "pass": bool(silent_exact and silent_mc),
            "exact_repeat_identical": bool(silent_exact),
            "monte_carlo_repeat_identical": bool(silent_mc),
            "note": "тот же расчёт и тот же seed обязаны дать те же числа до последней цифры",
        },
        "specific": {
            "pass": bool(monotone_in_m and all(v["sublinear"] for v in ratios.values())),
            "ratios": ratios,
            "note": "гармоническая сумма растёт как ln(m/k), поэтому E(k,6) обязано быть меньше линейной экстраполяции E(k,k)*(6-k+1); линейный рост означал бы, что меряется не она",
        },
    }


def main(argv):
    dry_run = "--dry-run" in argv
    started = time.time()
    design, prereg, prereg_sha = load_prereg()
    design_sha = sha256_file(DESIGN)
    verify_manifests(design, prereg)
    review = review_link(design_sha)

    table = arm_table()
    thresholds = two_threshold_table()

    # O1: exact agreement of the independent chain with the polynomial
    residuals = [row["residual"] for row in table]
    o1 = all(value == "0" for value in residuals)

    # O2: r = 0 limits are the harmonic sums, on the nose
    limits = {}
    for k in K_GRID:
        for m in M_GRID:
            if m < k:
                continue
            limits["k=%d,m=%d" % (k, m)] = cwrep.frac_str(
                cwrep.expected_time(k, m, 0, "independent"))
    o2 = limits == prereg["expected_r0_limits"]

    # O3: the slope in r at r = 0
    slopes = {}
    for k in K_GRID:
        for m in M_GRID:
            if m < k:
                continue
            slopes["k=%d,m=%d" % (k, m)] = cwrep.frac_str(cwrep.slope_at_zero(k, m))
    o3 = slopes == prereg["expected_slopes_at_zero"]

    # O4 exactly as frozen in prereg.expected_competing.sign: the deviation is
    # NEGATIVE on every arm with r > 0.  The earlier driver checked <= 0, which
    # turned a refuted criterion into a passed one (review 04b1754b, M2).  On the
    # arms k = m = 3 the deviation is exactly 0 and it cannot be otherwise: with
    # k = m the chain has the single state m, u(m) = 0 in both modes, so
    # E_competing = E_formula identically.  The criterion is NOT weakened here
    # (that would need a new pre-registration); it is evaluated as written and
    # the outcome is recorded as partially refuted.
    competing_negative = all(
        Fraction(row["competing_deviation"]) < 0 for row in table
        if row["r"] != "0")
    competing_non_strict_holds = all(
        Fraction(row["competing_deviation"]) <= 0 for row in table
        if row["r"] != "0")
    zero_deviation_arms = ["%s,%s,%s" % (row["k"], row["m"], row["r"])
                           for row in table
                           if row["r"] != "0"
                           and Fraction(row["competing_deviation"]) == 0]
    by_arm = {}
    for row in table:
        by_arm.setdefault("%s,%s" % (row["k"], row["m"]), []).append(
            (Fraction(row["r"]), Fraction(row["competing_deviation"])))
    competing_monotone = True
    for key, points in by_arm.items():
        points.sort()
        for i in range(1, len(points)):
            if points[i][1] > points[i - 1][1]:
                competing_monotone = False
    # The pre-registered size claim is stated for k=2, m=3 only; every other arm
    # is reported as measured instead of being turned into a pass/fail it never
    # promised (a stricter-than-prereg aggregator is a defect of the driver).
    big_deviation = {}
    for row in table:
        if row["k"] == 2 and row["m"] == 3 and Fraction(row["r"]) >= 2:
            big_deviation["%s,%s,%s" % (row["k"], row["m"], row["r"])] = (
                abs(float(Fraction(row["competing_deviation"]))) >= 0.10)
    measured_deviation_all_arms = {
        "%s,%s,%s" % (row["k"], row["m"], row["r"]): row["competing_deviation_float"]
        for row in table if Fraction(row["r"]) >= 2}
    o4 = competing_negative and competing_monotone and all(big_deviation.values())
    o4_criterion = {
        "statement": prereg["expected_competing"]["sign"],
        "strict_negative_on_every_arm_with_r_positive": competing_negative,
        "non_strict_holds": competing_non_strict_holds,
        "zero_deviation_arms": zero_deviation_arms,
        "identity": "при k = m цепь состоит из одного состояния m, u(m) = 0 в обоих "
                    "режимах, поэтому E_competing = E_формула тождественно и строгая "
                    "отрицательность на таких плечах невозможна",
        "outcome": ("O4 подтверждён полностью" if o4 else
                    "O4 частично опровергнут под замороженной формулировкой: плечи "
                    + ", ".join(zero_deviation_arms) + " дают ровно 0"),
        "criterion_changed_after_count": False,
    }

    # O5: two thresholds -- organismic death absorbing, functional reversible
    o5 = all(row["p_return_after_organismic_failure"] == "0" and
             row["p_reach_functional_failure"] == "1"
             for row in thresholds)

    # O6: the sampler agrees with the exact chain on one arm
    mc_arm = prereg["stochastic_check"]
    sample = cwrep.simulate(mc_arm["k"], mc_arm["m"], Fraction(mc_arm["r"]),
                            mc_arm["seed"], mc_arm["paths"], "independent")
    exact_for_mc = cwrep.expected_time(mc_arm["k"], mc_arm["m"], Fraction(mc_arm["r"]),
                                       "independent")
    o6 = float(sample["ci99_low"]) <= float(exact_for_mc) <= float(sample["ci99_high"])

    controls = run_controls(prereg, table)
    # A non-boolean check value used to be taken as "not True" and turned a full
    # match into a false verdict (the same defect as run 05:18Z in CWLIN).
    # Refuse to aggregate anything that is not a real bool.
    for name, item in controls.items():
        if not isinstance(item["pass"], bool):
            raise TypeError("control %s/pass is %r, not a bool: the aggregator "
                            "refuses to interpret it" % (name, item["pass"]))
    o7 = all(item["pass"] is True for item in controls.values())


    for name, value in (("o1", o1), ("o2", o2), ("o3", o3), ("o4", o4),
                       ("o5", o5), ("o6", o6), ("o7", o7)):
        if not isinstance(value, bool):
            raise TypeError("criterion %s is %r, not a bool" % (name, value))
    elapsed = time.time() - started

    summary = {
        "task": "EXP-2026-4122",
        "design": "docs/designs/EXP-CWREP-F1.json",
        "design_sha256": design_sha,
        "prereg_sha256": prereg_sha,
        "engine_sha256": sha256_file(os.path.join(HERE, "cwrep.py")),
        "driver_sha256": sha256_file(os.path.join(HERE, "verdicts_cwrep.py")),
        "family_files_sha256": {name: sha256_file(os.path.join(HERE, name))
                                for name in FAMILY_FILES},
        "review": review,

        "parameters": {
            "k": K_GRID,
            "m": M_GRID,
            "r": [cwrep.frac_str(r) for r in R_GRID],
            "rho_mode": ["independent", "competing"],
            "arithmetic": "exact rational for the chain and the polynomial; floats only in the Monte-Carlo check",
            "seed": mc_arm["seed"],
            "horizon": "n/a: аналитическое решение цепи и точная формула; шагов по времени 0, τ не входит (P-102 неприменим)",
            "cost_budget_cpu_seconds": 3600,
        },
        "numbers": {
            "arms": len(table),
            "o1_independent_exact_residual_zero": o1,
            "o2_r0_limits": o2,
            "o3_slope_at_zero": o3,
            "o4_competing_direction_and_size": o4,
            "o5_two_thresholds": o5,
            "o6_sampler_matches_exact": o6,
            "o7_controls_pass": o7,
            "residuals_nonzero": [row for row in table if row["residual"] != "0"],
            "r0_limits": limits,
            "slopes_at_zero": slopes,
            "competing_deviation_min": min(row["competing_deviation_float"] for row in table),
            "competing_deviation_max": max(row["competing_deviation_float"] for row in table),
            "competing_negative": competing_negative,
            "competing_non_strict_holds": competing_non_strict_holds,
            "o4_frozen_criterion": o4_criterion,
            "competing_monotone_in_r": competing_monotone,
            "big_deviation_arms": big_deviation,
            "measured_deviation_all_arms_at_r_ge_2": measured_deviation_all_arms,
            "stochastic": {
                "arm": mc_arm,
                "exact": cwrep.frac_str(exact_for_mc),
                "exact_float": float(exact_for_mc),
                "sample": sample,
                "inside_ci": o6,
            },
            "wall_seconds": round(elapsed, 3),
        },
        "two_thresholds": thresholds,
        "controls": controls,
    }

    if not dry_run:
        os.makedirs(RESULTS, exist_ok=True)
        write_json(os.path.join(RESULTS, "summary.json"), summary)
        write_json(os.path.join(RESULTS, "run-cwrep.json"), {
            "summary": summary, "arms": table})
        with open(os.path.join(RESULTS, "table.jsonl"), "w", encoding="utf-8") as handle:
            for row in table:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        write_json(os.path.join(RESULTS, "two-thresholds.json"),
                   {"rows": thresholds})

    print(json.dumps({
        "o1": o1, "o2": o2, "o3": o3, "o4": o4, "o5": o5, "o6": o6, "o7": o7,
        "arms": len(table),
        "residuals_nonzero": len(summary["numbers"]["residuals_nonzero"]),
        "competing_range": [summary["numbers"]["competing_deviation_min"],
                            summary["numbers"]["competing_deviation_max"]],
        "wall_seconds": summary["numbers"]["wall_seconds"],
    }, ensure_ascii=False, indent=1, sort_keys=True))
    # The exit code describes the RUN, not who won the argument:
    #   0 -- every frozen criterion holds;
    #   2 -- the instrument ran cleanly, but a frozen criterion is refuted (here O4,
    #        see numbers.o4_frozen_criterion): the refutation is the result, and it
    #        must not be hidden behind a zero code nor be mistaken for a crash;
    #   1 -- the instrument itself failed (exception path).
    if all([o1, o2, o3, o4, o5, o6, o7]):
        return 0
    return 2


def write_json(path, payload):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1, sort_keys=True)
        handle.write("\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
