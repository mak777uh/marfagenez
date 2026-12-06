#!/usr/bin/env python3
"""EXP-2026-4204: порог равновесия при симметричном делении у Chao (Pi*lambda <= 1/6).

Модель — Chao 2010 (PLoS Genetics e1001076), симметричное деление a = 1/2,
все уравнения продублированы в prereg.json (блок model). Рекурсия поколения:

    k0 = 1 - (lambda/2)*T0 - Pi/T0          (Equation 6)
    k1 = (k0 + lambda*T0) / 2               (Equation 3a при a = 1/2)
    T1 = [(1-k1) - sqrt((1-k1)^2 - 2*Pi*lambda)] / lambda   (Equation 5, первый корень)

Деление возможно, пока 1-k1 > 0 и дискриминант >= 0; иначе клетка жива, но
делиться не может (T = бесконечность) — это и есть смертность линии.

Равновесие: T̂ удовлетворяет (3*lambda/2)*T^2 - T + Pi = 0 (развернутая Equation 10),
корни вещественны <=> Pi*lambda <= 1/6 (Equation 11). Двойной корень у порога —
складка: побег над порогом идет как delta^(-1/2).

Все предсказания заморожены в prereg.json ДО счёта и выведены аналитически;
driver их не знает и не сверяет — он только считает и пишет summary.json.
Сверка — verify.py.
"""
from __future__ import annotations

import json
import math
import pathlib

HERE = pathlib.Path(__file__).resolve().parent


def iterate(pi: float, lam: float, t0: float, gmax: int, cap: float, tol_rel: float):
    """Один прогон рекурсии статьи. Возвращает (исход, поколение, T)."""
    for gen in range(gmax):
        k0 = 1.0 - (lam / 2.0) * t0 - pi / t0            # Eq 6
        k1 = (k0 + lam * t0) / 2.0                       # Eq 3a, a = 1/2
        u = 1.0 - k1
        disc = u * u - 2.0 * pi * lam
        if u <= 0.0 or disc < 0.0:
            return "no_division", gen, t0
        t1 = (u - math.sqrt(disc)) / lam                 # Eq 5
        if not math.isfinite(t1) or t1 > cap:
            return "diverged", gen, t0
        if abs(t1 - t0) < tol_rel * max(1.0, t0):
            return "converged", gen, t1
        t0 = t1
    return "no_converge", gmax, t0


def persistent(pi: float, lam: float, p: dict) -> bool:
    """Персистентность по правилу классификации из prereg: маргинальная точка
    (не сошлась и не умерла) трактуется как неперсистентная (сторона hi)."""
    outcome, _, _ = iterate(pi, lam, p["start_T0"], p["max_generations"],
                            p["doubling_time_cap"], p["converge_tol_rel"])
    return outcome == "converged"


def real_roots(pi: float, lam: float) -> int:
    """Число вещественных корней квадратики равновесия (3λ/2)T^2 − T + Π = 0."""
    disc = 1.0 - 6.0 * pi * lam
    if disc < 0.0:
        return 0
    return 2 if disc > 0.0 else 1


def main() -> int:
    prereg = json.loads((HERE / "prereg.json").read_text(encoding="utf-8"))
    p = prereg["parameters"]
    pi = float(p["Pi"])

    # 1. Точка статьи (рисунок 1A): Pi = 20, lambda = 0.005, Pi*lambda = 0.10
    lam = float(p["paper_point_lambda"])
    outcome, gens, t = iterate(pi, lam, p["start_T0"], p["max_generations"],
                               p["doubling_time_cap"], p["converge_tol_rel"])
    paper_point = t if outcome == "converged" else None
    eq10_paper = ((1.0 - math.sqrt(max(0.0, 1.0 - 6.0 * pi * lam))) / (3.0 * lam)
                  if real_roots(pi, lam) else None)

    # 2. Над порогом (рисунок 1B): Pi = 20, lambda = 0.009, Pi*lambda = 0.18
    lam_hi = float(p["above_threshold_lambda"])
    outcome_hi, gens_hi, t_hi = iterate(pi, lam_hi, p["start_T0"], p["max_generations"],
                                        p["doubling_time_cap"], p["converge_tol_rel"])
    above_converges = 1 if outcome_hi == "converged" else 0
    above_roots_real = real_roots(pi, lam_hi)

    # 3. Порог: двойной корень квадратики при Pi*lambda = 1/6
    lam_th = float(p["threshold_lambda"])
    disc_th = 1.0 - 6.0 * pi * lam_th
    double_root = (1.0 / (3.0 * lam_th)) if disc_th >= 0.0 else None
    double_root_over_pi = double_root / pi if double_root is not None else 0.0

    # 4. Сетка Pi*lambda: классификация итерацией против Equation 11
    step = float(p["scan_step"])
    n_pts = int(round((float(p["scan_hi"]) - float(p["scan_lo"])) / step)) + 1
    scan = []
    misclassified = 0
    for i in range(n_pts):
        mu = round(float(p["scan_lo"]) + i * step, 10)
        lam_i = mu / pi
        outcome_i, gens_i, t_i = iterate(pi, lam_i, p["start_T0"], p["max_generations"],
                                         p["doubling_time_cap"], p["converge_tol_rel"])
        predicted_persistent = mu <= 1.0 / 6.0 - 1e-15
        observed_persistent = outcome_i == "converged"
        ok = (predicted_persistent and observed_persistent) or \
             (not predicted_persistent and not observed_persistent)
        if not ok:
            misclassified += 1
        scan.append({"product": mu, "outcome": outcome_i, "generations": gens_i,
                     "predicted_persistent": predicted_persistent})

    # 5. Бисекция границы персистентности по Pi*lambda
    lo_mu, hi_mu = scan[0]["product"], scan[-1]["product"]
    # якоря: последняя персистентная и первая смертная точки сетки
    for s in scan:
        if s["outcome"] == "converged":
            lo_mu = max(lo_mu, s["product"])
        else:
            hi_mu = min(hi_mu, s["product"])
    while hi_mu - lo_mu > float(p["bisection_width"]):
        mid = (lo_mu + hi_mu) / 2.0
        if persistent(pi, mid / pi, p):
            lo_mu = mid
        else:
            hi_mu = mid
    critical = (lo_mu + hi_mu) / 2.0

    # 6. Складка: показатель побега delta^(-1/2) над порогом
    escapes = []
    for delta in p["escape_deltas"]:
        mu = 1.0 / 6.0 + float(delta)
        outcome_i, gens_i, _ = iterate(pi, mu / pi, p["start_T0"], p["max_generations"],
                                       p["doubling_time_cap"], p["converge_tol_rel"])
        escapes.append({"delta": delta, "outcome": outcome_i, "generations": gens_i})
    logs = [math.log(e["generations"]) for e in escapes
            if e["generations"] > 1 and e["outcome"] in ("no_division", "diverged")]
    logd = [math.log(float(e["delta"])) for e in escapes
            if e["generations"] > 1 and e["outcome"] in ("no_division", "diverged")]
    if len(logs) >= 2:
        slope = sum((a - sum(logd) / len(logd)) * (b - sum(logs) / len(logs))
                    for a, b in zip(logd, logs))
        slope /= sum((a - sum(logd) / len(logd)) ** 2 for a in logd)
    else:
        slope = 0.0
    monotone = 1 if all(escapes[i]["generations"] < escapes[i + 1]["generations"]
                        for i in range(len(escapes) - 1)) else 0

    summary = {
        "experiment_id": prereg["experiment_id"],
        "claim": prereg["claim_under_test"],
        "measure": "chao_symmetric_division_equilibrium_threshold",
        "parameters": {"Pi": pi, "asymmetry_a": p["asymmetry_a"],
                       "paper_point_lambda": lam, "above_threshold_lambda": lam_hi,
                       "scan_lo": p["scan_lo"], "scan_hi": p["scan_hi"],
                       "scan_step": step, "max_generations": p["max_generations"]},
        "critical_product_bisection": critical,
        "critical_interval": [lo_mu, hi_mu],
        "paper_point_equilibrium": paper_point,
        "paper_point_outcome": outcome,
        "paper_point_generations": gens,
        "paper_point_equation10_value": eq10_paper,
        "paper_caption_value": 24.5,
        "threshold_double_root_over_pi": double_root_over_pi,
        "threshold_discriminant": disc_th,
        "above_threshold_roots_real": above_roots_real,
        "above_threshold_converges": above_converges,
        "above_threshold_outcome": outcome_hi,
        "above_threshold_generations": gens_hi,
        "scan_points": len(scan),
        "scan_misclassified": misclassified,
        "scan_persistent_below": sum(1 for s in scan if s["outcome"] == "converged"),
        "fold_escape_exponent": slope,
        "fold_escape_monotone": monotone,
        "fold_escape_generations": {str(e["delta"]): e["generations"] for e in escapes},
        "fold_escape_outcomes": {str(e["delta"]): e["outcome"] for e in escapes},
        "scan": scan,
    }
    (HERE / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("точка статьи (Pi*lambda=0.10): исход %s за %d поколений, T = %r; Equation 10: %r"
          % (outcome, gens, paper_point, eq10_paper))
    print("над порогом (Pi*lambda=0.18): корней вещественных %d, исход %s на поколении %d"
          % (above_roots_real, outcome_hi, gens_hi))
    print("порог: дискриминант %g, двойной корень T/Pi = %r" % (disc_th, double_root_over_pi))
    print("бисекция: граница персистентности Pi*lambda = %r (интервал [%r, %r]), 1/6 = %r"
          % (critical, lo_mu, hi_mu, 1.0 / 6.0))
    print("сетка %d точек, шаг %g: расхождений с Equation 11 — %d"
          % (len(scan), step, misclassified))
    print("складка: показатель побега %r (заморожено 0.5), поколения побега %s"
          % (slope, [e["generations"] for e in escapes]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
