#!/usr/bin/env python3
"""D-Q5 analysis: binomial cloglog GLM, AICc and leave-one-seed-out validation.

Использует только стандартную библиотеку. Confirmatory seeds читаются целиком;
никакого подбора сетки/link/horizon по confirmatory данным нет.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

L_VALUES = (0.1, 0.2, 0.3, 0.4, 0.5)
V_VALUES = (0.001, 0.002, 0.004, 0.008, 0.016)
FULL_MODELS = ("m1", "m2", "m3")
ALL_MODELS = (*FULL_MODELS, "dose")
SEEDS = tuple(range(4209, 4221))
N = 200
H = 1000


@dataclass(frozen=True)
class Row:
    l: float
    v: float
    seed: int
    n: int
    successes: int
    dose: float
    mode: str = "ramp"


def dose(l: float, v: float) -> float:
    if l <= v * H:
        return l * H - l * l / (2.0 * v)
    return v * H * H / 2.0


def design(row: Row, model: str) -> list[float]:
    if model in FULL_MODELS:
        m = int(model[1])
        return [1.0, -row.l / 0.3, -(row.v / 0.008) ** m]
    if model == "dose":
        return [1.0, -row.dose / 100.0]
    if model == "dose_mode":
        return [1.0, -row.dose / 100.0, 1.0 if row.mode == "constant" else 0.0]
    raise ValueError(f"unknown model: {model}")


def linear_predictor(row: Row, beta: list[float], model: str) -> float:
    return sum(a * b for a, b in zip(design(row, model), beta)) + math.log(row.n)


def eta_terms(eta: float) -> tuple[float, float, float, float]:
    """loglik contribution, score, curvature, death probability."""
    eta = min(40.0, max(-40.0, eta))
    r = math.exp(eta)
    q = math.exp(-r)
    if r < 1e-5:
        a = 1.0 - r / 2.0 + r * r / 12.0 - r**4 / 720.0
        b = -r / 2.0 + r * r / 6.0 - r**4 / 180.0
    elif r > 50.0:
        a = r * math.exp(-r)
        b = -r
    else:
        em1 = math.expm1(r)
        a = r / em1
        b = r * (em1 - r * (em1 + 1.0)) / (em1 * em1)
    return q, a, b, 1.0 - q


def likelihood(rows: list[Row], beta: list[float], model: str, derivatives: bool = False):
    # fsum avoids losing the tiny final Newton likelihood gain to accumulation
    # roundoff when several hundred binomial contributions are added.
    ll_terms: list[float] = []
    grad_terms: list[list[float]] = [[] for _ in beta]
    hess_terms: list[list[list[float]]] = [[[] for _ in beta] for _ in beta]
    for row in rows:
        x = design(row, model)
        eta = linear_predictor(row, beta, model)
        q, a, b, p = eta_terms(eta)
        s, n = row.successes, row.n
        logq = -math.exp(min(40.0, max(-40.0, eta)))
        logp = math.log(-math.expm1(-math.exp(min(40.0, max(-40.0, eta)))))
        ll_terms.append(s * logq + (n - s) * logp)
        if derivatives:
            score = (n - s) * a - s * math.exp(min(40.0, max(-40.0, eta)))
            second = (n - s) * b - s * math.exp(min(40.0, max(-40.0, eta)))
            for j in range(len(beta)):
                grad_terms[j].append(score * x[j])
                for k in range(len(beta)):
                    hess_terms[j][k].append(second * x[j] * x[k])
    ll = math.fsum(ll_terms)
    grad = [math.fsum(terms) for terms in grad_terms]
    hess = [[math.fsum(terms) for terms in row] for row in hess_terms]
    return ll, grad, hess


def solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    n = len(vector)
    a = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            raise ArithmeticError("singular GLM information matrix")
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        a[col] = [x / scale for x in a[col]]
        for r in range(n):
            if r == col:
                continue
            factor = a[r][col]
            if factor:
                a[r] = [x - factor * y for x, y in zip(a[r], a[col])]
    return [a[i][-1] for i in range(n)]


def fit(rows: list[Row], model: str) -> dict:
    k = len(design(rows[0], model))
    if len(rows) <= k + 1:
        raise ValueError("not enough observations for AICc")
    pooled = sum(r.successes for r in rows) / sum(r.n for r in rows)
    pooled = min(1.0 - 1e-9, max(1e-9, pooled))
    beta = [math.log(-math.log(pooled)) - math.log(rows[0].n)] + [0.0] * (k - 1)
    converged = False
    for _ in range(100):
        ll, grad, hess = likelihood(rows, beta, model, True)
        delta = solve(hess, [-g for g in grad])
        directional = sum(g * d for g, d in zip(grad, delta))
        if directional <= 0:
            raise ArithmeticError(f"non-ascent Newton step for {model}")
        step = 1.0
        accepted = False
        for _ in range(40):
            candidate = [b + step * d for b, d in zip(beta, delta)]
            new_ll, _, _ = likelihood(rows, candidate, model)
            # Near the optimum the true likelihood gain can be smaller than one
            # floating-point ulp of the accumulated log-likelihood. Allow only
            # that representation roundoff; the final gradient gate is unchanged.
            if new_ll >= ll + 1e-4 * step * directional - 8.0 * math.ulp(ll):
                beta = candidate
                accepted = True
                break
            step *= 0.5
        if not accepted:
            raise ArithmeticError(f"line search failed for {model}")
        if max(abs(step * d) for d in delta) < 1e-9:
            converged = True
            break
    ll, grad, _ = likelihood(rows, beta, model, True)
    # Для v^3 масштабированный предиктор слабо кривизнен. Допуск и фактические
    # градиенты сохраняются в fits.csv; шаги Ньютона при этом ниже 1e-9.
    if max(abs(g) for g in grad) > 1e-4:
        raise ArithmeticError(f"GLM did not converge for {model}: gradient={grad}")
    aicc = -2.0 * ll + 2.0 * k + 2.0 * k * (k + 1) / (len(rows) - k - 1)
    return {
        "model": model,
        "n_observations": len(rows),
        "k": k,
        "loglik": ll,
        "aicc": aicc,
        "beta": beta,
        "converged": converged,
        "max_abs_gradient": max(abs(g) for g in grad),
    }


def predicted_survival(row: Row, fit_result: dict) -> float:
    eta = linear_predictor(row, fit_result["beta"], fit_result["model"])
    q, _, _, _ = eta_terms(eta)
    return q


def row_log_loss(row: Row, fit_result: dict) -> float:
    q = predicted_survival(row, fit_result)
    return -(row.successes * math.log(q) + (row.n - row.successes) * math.log1p(-q))


def evaluate(rows: list[Row], models: tuple[str, ...] = ALL_MODELS) -> dict:
    fits = {model: fit(rows, model) for model in models}
    best_full = min(FULL_MODELS, key=lambda m: fits[m]["aicc"])
    best = min(models, key=lambda m: fits[m]["aicc"])
    fold_rows = []
    predictions = []
    wins = Counter()
    weighted = {model: 0.0 for model in models}
    total_n = 0
    for heldout in sorted({r.seed for r in rows}):
        train = [r for r in rows if r.seed != heldout]
        test = [r for r in rows if r.seed == heldout]
        fold_fits = {model: fit(train, model) for model in models}
        winner = min(models, key=lambda m: fold_fits[m]["aicc"])
        wins[winner] += 1
        record = {"heldout_seed": heldout, "winner": winner}
        for model in models:
            loss_numerator = sum(row_log_loss(r, fold_fits[model]) * r.n for r in test)
            denominator = sum(r.n for r in test)
            loss = loss_numerator / denominator
            weighted[model] += loss_numerator
            record[f"{model}_logloss"] = loss
            for r in test:
                predictions.append({
                    "heldout_seed": heldout,
                    "model": model,
                    "L": r.l,
                    "v": r.v,
                    "mode": r.mode,
                    "n": r.n,
                    "successes": r.successes,
                    "predicted_survival": predicted_survival(r, fold_fits[model]),
                    "weighted_log_loss_contribution": row_log_loss(r, fold_fits[model]) * r.n,
                })
        # Each held-out cell contributes its n once to the common denominator,
        # not once per candidate model.
        total_n += denominator
        fold_rows.append(record)
    heldout_loss = {model: value / total_n for model, value in weighted.items()}
    delta_dose = fits["dose"]["aicc"] - min(fits[m]["aicc"] for m in FULL_MODELS)
    folds = len(fold_rows)
    stable_threshold = math.ceil(0.75 * folds)
    full_stable_threshold = max(3, math.ceil(0.25 * folds))
    best_full_stable = wins[best_full] >= full_stable_threshold
    stable_winner = max(wins.values(), default=0) >= stable_threshold
    if delta_dose <= -4.0 or not best_full_stable:
        outcome = "insensitive_by_construction"
    else:
        m2_margin = min(fits[m]["aicc"] for m in (*FULL_MODELS, "dose") if m != "m2") - fits["m2"]["aicc"]
        if m2_margin >= 4.0 and wins["m2"] >= stable_threshold:
            outcome = "passed"
        else:
            refuted = []
            for model in ("m1", "m3"):
                margin = min(fits[m]["aicc"] for m in (*FULL_MODELS, "dose") if m != model) - fits[model]["aicc"]
                if margin >= 4.0 and wins[model] >= stable_threshold:
                    refuted.append(model)
            outcome = "refuted_quadratic" if refuted else "inconclusive"
    return {
        "fits": fits,
        "folds": fold_rows,
        "predictions": predictions,
        "fold_wins": dict(wins),
        "heldout_weighted_logloss": heldout_loss,
        "best_full": best_full,
        "best_overall": best,
        "DeltaAICc_dose": delta_dose,
        "stable_threshold": stable_threshold,
        "full_stable_threshold": full_stable_threshold,
        "best_full_stable": best_full_stable,
        "stable_winner": stable_winner,
        "scientific_outcome": outcome,
    }


def read_summary(path: Path, expected_mode: str, expected_sham: bool) -> list[Row]:
    rows = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"L", "v", "seed", "mode", "sham", "n", "survivors", "dose"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(f"{path}: required columns {sorted(required)}")
        for line, raw in enumerate(reader, 2):
            try:
                row = Row(
                    l=float(raw["L"]), v=float(raw["v"]), seed=int(raw["seed"]),
                    n=int(raw["n"]), successes=int(raw["survivors"]),
                    dose=float(raw["dose"]), mode=raw["mode"],
                )
            except (TypeError, ValueError) as error:
                raise ValueError(f"{path}:{line}: {error}") from error
            if row.mode != expected_mode:
                raise ValueError(f"{path}:{line}: expected mode {expected_mode}, got {row.mode}")
            allowed_sham = {"1", "true"} if expected_sham else {"0", "false"}
            if raw["sham"].strip().lower() not in allowed_sham:
                raise ValueError(f"{path}:{line}: sham flag does not match expected {expected_sham}")
            if row.n != N or not 0 <= row.successes <= row.n:
                raise ValueError(f"{path}:{line}: invalid binomial count")
            if not any(math.isclose(row.l, x, rel_tol=0, abs_tol=1e-12) for x in L_VALUES):
                raise ValueError(f"{path}:{line}: L outside preregistered grid")
            if not any(math.isclose(row.v, x, rel_tol=0, abs_tol=1e-12) for x in V_VALUES):
                raise ValueError(f"{path}:{line}: v outside preregistered grid")
            if not math.isclose(row.dose, dose(row.l, row.v), rel_tol=1e-10, abs_tol=1e-10):
                raise ValueError(f"{path}:{line}: dose does not match analytic integral")
            rows.append(row)
    expected = {(l, v, seed) for l in L_VALUES for v in V_VALUES for seed in SEEDS}
    actual = {(r.l, r.v, r.seed) for r in rows}
    if len(rows) != len(expected) or actual != expected:
        missing = sorted(expected - actual)[:5]
        extra = sorted(actual - expected)[:5]
        raise ValueError(f"{path}: grid/seeds mismatch; missing={missing}, extra={extra}, rows={len(rows)}")
    return rows


def synthetic_calibration() -> list[Row]:
    """Fires-инструмент: заранее заданная cloglog m=2 и seeded binomial counts."""
    rows = []
    for li, l in enumerate(L_VALUES):
        for vi, v in enumerate(V_VALUES):
            for seed in SEEDS:
                eta = -1.35 - 0.85 * (l / 0.3) - 0.70 * (v / 0.008) ** 2
                p_survival = math.exp(-math.exp(eta))
                rng = random.Random(20261127 + seed * 1009 + li * 101 + vi)
                successes = sum(rng.random() < p_survival for _ in range(N))
                rows.append(Row(l, v, seed, N, successes, dose(l, v), "ramp"))
    return rows


def silent_shuffle(rows: list[Row]) -> list[Row]:
    """Циклические перестановки v внутри каждого L×seed.

    Сдвиги (seed-4209)%5 гарантируют, что исходный ответ каждой v-позиции
    равномерно распределён по всем новым меткам, а не оставляет случайный
    остаточный тренд, который сам может стать ложным устойчивым winner.
    """
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row.l, row.seed)].append(row)
    out = []
    for (l, seed), block in sorted(grouped.items()):
        block = sorted(block, key=lambda r: V_VALUES.index(r.v))
        shift = (seed - SEEDS[0]) % len(V_VALUES)
        values = [V_VALUES[(i + shift) % len(V_VALUES)] for i in range(len(V_VALUES))]
        for row, v in zip(block, values):
            out.append(Row(l, v, seed, row.n, row.successes, dose(l, v), "ramp"))
    return out


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    if fieldnames is None:
        fieldnames = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def flatten_fits(dataset: str, result: dict) -> list[dict]:
    rows = []
    for model, fitted in result["fits"].items():
        rows.append({
            "dataset": dataset,
            **{k: v for k, v in fitted.items() if k != "beta"},
            **{f"beta_{i}": value for i, value in enumerate(fitted["beta"])},
        })
    return rows


def self_test() -> None:
    calibration = synthetic_calibration()
    result = evaluate(calibration)
    assert result["best_full"] == "m2", result["fits"]
    assert result["fold_wins"].get("m2", 0) >= 9, result["fold_wins"]
    for model in ALL_MODELS:
        model_predictions = [p for p in result["predictions"] if p["model"] == model]
        denominator = sum(p["n"] for p in model_predictions)
        numerator = math.fsum(p["weighted_log_loss_contribution"] for p in model_predictions)
        assert denominator == sum(r.n for r in calibration)
        assert math.isclose(result["heldout_weighted_logloss"][model], numerator / denominator,
                            rel_tol=0.0, abs_tol=1e-12)
    silent = evaluate(silent_shuffle(calibration))
    assert not silent["stable_winner"], silent["fold_wins"]
    assert math.isclose(dose(0.3, 0.001), 255.0, abs_tol=1e-12)
    print(json.dumps({"self_test": "ok", "calibration_best": result["best_full"], "fold_wins": result["fold_wins"]}))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ramp", type=Path)
    parser.add_argument("--constant", type=Path)
    parser.add_argument("--sham", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not all((args.ramp, args.constant, args.sham, args.out)):
        parser.error("--ramp, --constant, --sham and --out are required")
    ramp = read_summary(args.ramp, "ramp", False)
    constant = read_summary(args.constant, "constant", False)
    sham = read_summary(args.sham, "ramp", True)
    ramp_by_key = {(r.l, r.v, r.seed): r for r in ramp}
    for row in constant:
        match = ramp_by_key[(row.l, row.v, row.seed)]
        if not math.isclose(row.dose, match.dose, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("constant/ramp dose mismatch")
    datasets = {
        "ramp": ramp,
        "constant": constant,
        "sham": sham,
        "combined": ramp + constant,
        "fires_calibration": synthetic_calibration(),
        "silent_shuffle": silent_shuffle(ramp),
    }
    results = {}
    for name, rows in datasets.items():
        models = ALL_MODELS + (("dose_mode",) if name == "combined" else ())
        results[name] = evaluate(rows, models)
    primary = results["ramp"]
    calibration = results["fires_calibration"]
    silent = results["silent_shuffle"]
    specific = results["constant"]
    combined = results["combined"]
    mode_margin = combined["fits"]["dose"]["aicc"] - combined["fits"]["dose_mode"]["aicc"]
    controls = {
        "fires": calibration["best_full"] == "m2" and calibration["fold_wins"].get("m2", 0) >= calibration["stable_threshold"],
        "silent": not silent["stable_winner"],
        "specific": primary["DeltaAICc_dose"] <= -4.0 and specific["DeltaAICc_dose"] <= -4.0 and mode_margin >= -4.0,
        "sham": results["sham"]["scientific_outcome"] == primary["scientific_outcome"],
    }
    outcome = primary["scientific_outcome"]
    # fires/silent проверяют прибор. specific/sham — научные контроли:
    # их отрицательный результат не превращает корректный прогон в void.
    if not controls["fires"] or not controls["silent"]:
        outcome = "void"
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "fits.csv", [row for name, result in results.items() for row in flatten_fits(name, result)])
    fold_fields = ["heldout_seed", "winner"] + [f"{m}_logloss" for m in (*ALL_MODELS, "dose_mode")]
    write_csv(args.out / "folds.csv", [
        {"dataset": name, **row}
        for name, result in results.items() for row in result["folds"]
    ], ["dataset", *fold_fields])
    write_csv(args.out / "heldout_predictions.csv", [
        {"dataset": name, **row}
        for name, result in results.items() for row in result["predictions"]
    ])
    summary = {
        "analysis_version": "dq5-analysis-1.0.3",
        "task": "EXP-2026-4102",
        "primary_endpoint": "DeltaAICc_dose",
        "primary_value": primary["DeltaAICc_dose"],
        "best_full": primary["best_full"],
        "best_overall": primary["best_overall"],
        "fold_wins": primary["fold_wins"],
        "heldout_weighted_logloss": primary["heldout_weighted_logloss"],
        "scientific_outcome": outcome,
        "reported_scientific_classification": primary["scientific_outcome"],
        "validity": "valid" if controls["fires"] and controls["silent"] else "void",
        "instrument_controls": {"fires": controls["fires"], "silent": controls["silent"]},
        "controls": controls,
        "control_details": {
            "fires_best_full": calibration["best_full"],
            "fires_fold_wins": calibration["fold_wins"],
            "silent_fold_wins": silent["fold_wins"],
            "silent_stable_winner": silent["stable_winner"],
            "specific_constant_DeltaAICc_dose": specific["DeltaAICc_dose"],
            "specific_mode_AICc_margin_dose_minus_dose_mode": mode_margin,
            "sham_outcome": results["sham"]["scientific_outcome"],
            "sham_DeltaAICc_dose": results["sham"]["DeltaAICc_dose"],
        },
        "decision_rule": {
            "insensitive": "DeltaAICc_dose<=-4 OR best full model wins fewer than 3/12 folds",
            "passed_m2": "m2 beats every full alternative and dose-only by >=4 AICc and wins >=9/12 folds",
            "refuted_quadratic": "m1 or m3 meets the same stable-win rule",
            "other": "inconclusive",
        },
        "inputs": {
            "ramp": {"path": str(args.ramp), "sha256": sha256(args.ramp), "rows": len(ramp)},
            "constant": {"path": str(args.constant), "sha256": sha256(args.constant), "rows": len(constant)},
            "sham": {"path": str(args.sham), "sha256": sha256(args.sham), "rows": len(sham)},
        },
        "configuration": {
            "L": L_VALUES, "v": V_VALUES, "seeds": SEEDS, "n": N, "H": H,
            "link": "cloglog", "likelihood": "binomial", "offset": "log(n)",
            "models": ALL_MODELS, "combined_control_model": "dose_mode",
            "train_test_unit": "seed", "folds": len(primary["folds"]),
            "no_unseeded_random": True,
            "optimizer": "Newton-Raphson with Armijo line search",
            "max_iterations": 100, "step_tolerance": 1e-9, "gradient_tolerance": 1e-4,
            "line_search_roundoff_ulps": 8,
            "heldout_weighted_logloss_denominator": "sum n once per held-out cell across folds, independent of model count",
            "silent_shuffle_rule": "cyclic shift (seed-4209)%5 within each L block",
            "fires_calibration": {
                "eta": "-1.35-0.85*(L/0.3)-0.70*(v/0.008)^2",
                "seed_rule": "20261127+seed*1009+L_index*101+v_index",
                "distribution": "Binomial(n=200,p_survival=exp(-exp(eta)))",
            },
        },
        "limitations": [
            "Скорость задаёт время набора той же конечной нагрузки; перенос на другие определения темпа не проверяется.",
            "q0 варьируется для градуированного исхода и не является независимой биологической осью.",
            "Synthetic fires calibration проверяет анализатор, но не является научным доказательством.",
            "Cloglog GLM fitted без внешних библиотек; сходимость и градиенты сохраняются в fits.csv.",
        ],
    }
    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(args.out), "scientific_outcome": outcome, "DeltaAICc_dose": primary["DeltaAICc_dose"], "controls": controls}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
