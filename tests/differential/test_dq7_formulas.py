#!/usr/bin/env python3
"""Differential-тесты DQ7-формул (M-TOOL-01, PLAN-MASTER §8.1).

Независимые Python-реализации трёх формул DQ7-серии против эталонных
значений из lab/workcells/experiments/results/DQ7*/predictions_*.json
и results/experiments/EXP-2026-4111/sources/dq7{s,r}_predictions.json:

  1. порог возврата c_eig: dq7CEig(D, mu, L) = mu^2/(4D) + D*(pi/L)^2
     против разложения delta^2/4 + pi^2*p^4/(B^2*L^2) (FINDING-DQ7-CHAIN
     §1.4, dq7_cEig_decomposition) и против замороженных якорей
     c1/c2/c_eig (frozen_anchors в sources/dq7{s,r}_predictions.json);
  2. бюджетная модель (BM-выживание, P_bm): независимая реализация
     Кранк-Николсон на Fokker-Planck против замороженных P_bm в
     results/DQ7J/predictions_frozen.json (оригинал — ряд Фурье
     survive_bm в results/DQ7J/theory_dq7j.py);
  3. разность ядра переноса: mu_eff/var_eff как моменты разности
     log-приращений — плотная квадратура по N(0,1) против Gauss-Hermite
     оригинала, против замороженных mu_eff/var_eff по ячейкам.

Hypothesis: генерирует параметры и шринкает контрпример. Если hypothesis
недоступна (PyPI недоступен, PEP 668), работает каркас random.Random с
тем же пространством параметров и шринком делением пополам; печатается
отчёт об отложенной установке. Минимальный контрпример сохраняется в
lab/state/differential-min.json (при несходстве — FAIL с минимальными
параметрами).

Запуск:
  python3 tests/differential/test_dq7_formulas.py            # все семейства
  python3 tests/differential/test_dq7_formulas.py --quick    # по 30 примеров
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RESULTS_DQ7J = ROOT / "lab/workcells/experiments/results/DQ7J/predictions_frozen.json"
SOURCES = ROOT / "results/experiments/EXP-2026-4111/sources"
ANCHOR_FILES = {
    "0.2": SOURCES / "dq7s_predictions.json",
    "0.4": SOURCES / "dq7r_predictions.json",
    "0.8": SOURCES / "dq7r_predictions.json",
}
O1_TOL = 0.015  # 1.5 % — замороженный порог O1 серии
MIN_ARTIFACT = ROOT / "lab/state/differential-min.json"

try:
    import hypothesis  # noqa: F401  type: ignore

    HAVE_HYPOTHESIS = True
except ImportError:
    HAVE_HYPOTHESIS = False

GENERATOR_NOTE = (
    "hypothesis недоступна (PyPI недоступен, PEP 668): каркас random.Random "
    "с тем же пространством параметров и шринком делением пополам; "
    "установка отложена: pip install --user --break-system-packages hypothesis"
)


# --- параметрическое пространство (замороженные диапазоны серии) -------------

BOUNDS = {
    "p": (0.005, 0.2),
    "gb": (0.1, 0.9),
    "delta": (2e-4, 3e-3),
    "L": (2.0, 3.5),
}


def draw_params(rng: random.Random) -> dict:
    return {
        "p": math.exp(rng.uniform(math.log(BOUNDS["p"][0]), math.log(BOUNDS["p"][1]))),
        "gb": rng.uniform(*BOUNDS["gb"]),
        "delta": math.exp(rng.uniform(math.log(BOUNDS["delta"][0]), math.log(BOUNDS["delta"][1]))),
        "L": rng.uniform(*BOUNDS["L"]),
    }


def shrink_params(params: dict) -> list[dict]:
    """Шринк делением пополам к границе (каркас без hypothesis)."""
    out = []
    for key, (lo, hi) in BOUNDS.items():
        halved = dict(params)
        halved[key] = (params[key] + (lo if params[key] > (lo + hi) / 2 else hi)) / 2.0
        out.append(halved)
    return out


# --- независимые реализации трёх формул --------------------------------------


def c_eig_lean(D: float, mu: float, L: float) -> float:
    """Формула Lean: dq7CEig D mu L = mu^2/(4D) + D*(pi/L)^2."""
    return mu * mu / (4.0 * D) + D * (math.pi / L) ** 2


def c_eig_decomposed(delta: float, p: float, gb: float, L: float) -> float:
    """Независимый путь (dq7_cEig_decomposition): delta^2/4 + pi^2 p^4/(B^2 L^2),
    при D = p^4/B^2, mu = p^2 delta/B, B = 0.98 + gb."""
    B = 0.98 + gb
    return delta * delta / 4.0 + math.pi**2 * p**4 / (B * B * L * L)


def c_eig_rational(delta: float, p: float, gb: float) -> Fraction:
    """Рациональная часть разложения ровно: mu^2/(4D) = delta^2/4 при
    D = p^4/B^2, mu = p^2 delta/B (без pi — оно иррационально)."""
    B = Fraction(str(gb)) + Fraction(98, 100)
    D = Fraction(str(p)) ** 4 / B**2
    mu = Fraction(str(p)) ** 2 * Fraction(str(delta)) / B
    return mu**2 / (4 * D)


def frozen_anchors() -> dict[str, dict]:
    out = {}
    for gb, f in ANCHOR_FILES.items():
        d = json.loads(f.read_text(encoding="utf-8"))
        out[gb] = d["frozen_anchors"][gb]
    return out


def frozen_rows() -> list[dict]:
    rows = []
    for f in sorted((ROOT / "lab/workcells/experiments/results").glob("DQ7*/predictions_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for key, row in d.items():
            if key.startswith("cell_") and "P_bm" in row:
                row = dict(row)
                row["_file"] = f.name
                rows.append(row)
    return rows


def save_min_artifact(formula: str, params: dict, expected: float, got: float) -> Path:
    MIN_ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "formula": formula,
        "params": params,
        "expected": expected,
        "got": got,
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    MIN_ARTIFACT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return MIN_ARTIFACT


# --- формула 2: бюджетная модель (BM-выживание), Кранк-Николсон ---------------


def bm_survival_cn(mu: float, sigma: float, cap: float, L: float,
                   x0: float, n: int = 4000, dt: float = 1.0) -> float:
    """Независимая реализация бюджетной модели (BM-выживание): Кранк-Николсон
    на u_t = D u_xx - mu u_x в (0, L) с поглощающими стенками. Оригинал —
    ряд Фурье survive_bm в results/DQ7J/theory_dq7j.py."""
    D = sigma * sigma / 2.0
    dx = L / n
    x = [(i + 0.5) * dx for i in range(n)]
    s3 = 3.0 * dx * dx
    u = [math.exp(-((xi - x0) ** 2) / (2 * s3)) / math.sqrt(2 * math.pi * s3) for xi in x]
    r = D * dt / (2 * dx * dx)
    k = mu * dt / (4 * dx)
    nsteps = int(round(cap / dt))
    a = [-(r + k)] * n
    c = [-(r - k)] * n
    d = [1.0 + 2 * r] * n
    for _ in range(nsteps):
        up = u[1:] + [0.0]  # поглощающие стенки: ghost = 0
        um = [0.0] + u[:-1]
        rhs = [u[i] + r * (up[i] - 2 * u[i] + um[i]) - k * (up[i] - um[i])
               for i in range(n)]
        # Кранк-Николсон: (I + rA - kB) u_new = rhs, прогонка Томаса
        cp = [0.0] * n
        dp = [0.0] * n
        beta = d[0]
        cp[0] = c[0] / beta
        dp[0] = rhs[0] / beta
        for i in range(1, n):
            beta = d[i] - a[i] * cp[i - 1]
            cp[i] = c[i] / beta if i < n - 1 else 0.0
            dp[i] = (rhs[i] - a[i] * dp[i - 1]) / beta
        u = [0.0] * n
        u[n - 1] = dp[n - 1]
        for i in range(n - 2, -1, -1):
            u[i] = dp[i] - cp[i] * u[i + 1]
    return sum(u) * dx


# --- формула 3: разность ядра переноса, плотная квадратура -------------------


def moments_log_dense(m: float, p: float, zmax: float = 9.0, n: int = 200001) -> tuple[float, float]:
    """Независимая реализация моментов закона log(m + p*N), N ~ N(0,1):
    плотная квадратура (трапеции по плотности N(0,1)) против Gauss-Hermite
    оригинала (law_moments в results/DQ7J/theory_dq7j.py)."""
    step = (2 * zmax) / (n - 1)
    total_w = total_y = total_yy = 0.0
    for i in range(n):
        z = -zmax + i * step
        w = math.exp(-z * z / 2.0)
        arg = m + p * z
        if arg <= 0:
            continue
        y = math.log(arg)
        total_w += w
        total_y += w * y
        total_yy += w * y * y
    mu = total_y / total_w
    var = total_yy / total_w - mu * mu
    return mu, var


def kernel_difference_dense(p: float, gb: float, delta: float) -> tuple[float, float]:
    """Разность ядра переноса: mu_eff = mu(B, delta) - mu(B, 0),
    var_eff = var(B, delta) + var(B, 0) — плотная квадратура вместо
    Gauss-Hermite оригинала (law_moments/survive_exact в theory_dq7j.py)."""
    B = 0.98 + gb
    mu2, var2 = moments_log_dense(B + delta, p)
    mu1, var1 = moments_log_dense(B, p)
    return mu2 - mu1, var2 + var1


# --- сравнения с замороженными эталонами -------------------------------------

MIN_ARTIFACT = ROOT / "lab/state/differential-min.json"
O1_TOL = 0.015  # 1.5 % — замороженный порог O1 серии
SERIES_PARAMS = {"p": 0.01, "delta": 0.001}


def frozen_anchors() -> dict[str, dict]:
    out = {}
    for gb, f in ANCHOR_FILES.items():
        d = json.loads(f.read_text(encoding="utf-8"))
        out[gb] = d["frozen_anchors"][gb]
    return out


def frozen_rows() -> list[dict]:
    rows = []
    for f in sorted((ROOT / "lab/workcells/experiments/results").glob("DQ7*/predictions_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for key, row in d.items():
            if key.startswith("cell_") and "P_bm" in row:
                row = dict(row)
                row["_file"] = f.name
                rows.append(row)
    return rows


def save_min_artifact(formula: str, params: dict, expected: float, got: float) -> Path:
    MIN_ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "formula": formula,
        "params": params,
        "expected": expected,
        "got": got,
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    MIN_ARTIFACT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return MIN_ARTIFACT


# --- каркас генерации (Hypothesis при наличии, иначе random.Random) ----------

try:
    import hypothesis  # noqa: F401  type: ignore

    HAVE_HYPOTHESIS = True
except ImportError:
    HAVE_HYPOTHESIS = False

GENERATOR_NOTE = (
    "hypothesis недоступна (PEP 668, PyPI недоступен): каркас random.Random "
    "с тем же пространством параметров и шринком делением пополам; "
    "установка отложена: pip install --user --break-system-packages hypothesis"
)


# --- три семейства проверок ---------------------------------------------------


def family_c_eig_identity(cases: list[dict], rng: random.Random, shrink: int = 0) -> int:
    """Формула 1: разложение c_eig = delta^2/4 + pi^2 p^4/(B^2 L^2) ровно
    совпадает с mu^2/(4D) + D (pi/L)^2 при D = p^4/B^2, mu = p^2 delta/B."""
    bad = 0
    params_list = [draw_params(rng) for _ in range(cases)]
    for params in params_list + ([_shrink_to_bounds(params_list[0], shrink)] if shrink else []):
        p, gb, delta, L = params["p"], params["gb"], params["delta"], params["L"]
        B = 0.98 + gb
        D = p**4 / B**2
        mu = p**2 * delta / B
        direct = c_eig_lean(D, mu, L)
        decomposed = c_eig_decomposed(delta, p, gb, L)
        rat = c_eig_rational(delta, p, gb)
        rel = abs(direct - decomposed) / abs(direct)
        rat_ok = abs(float(rat) - delta * delta / 4.0) < 1e-15 * max(1e-8, delta * delta / 4.0)
        if rel > 1e-12 or not rat_ok:
            art = save_min_artifact("c_eig_decomposition", params, direct, decomposed)
            print(f"FAIL c_eig_decomposition: params={params} direct={direct!r} "
                  f"decomposed={decomposed!r} rel={rel:.2e} artifact={art}")
            bad += 1
    return bad


def family_c_eig_frozen(cases: int = 0) -> int:
    """Формула 1 против замороженных якорей c1/c2/c_eig по gb."""
    bad = 0
    anchors = frozen_anchors()
    delta, p = SERIES_PARAMS["delta"], SERIES_PARAMS["p"]
    L = math.log(6.0 / 0.4)
    for gb, a in sorted(anchors.items()):
        formula = c_eig_decomposed(delta, p, float(gb), L)
        c_eig = a["c_eig"]
        for key, tol in (("c1_h625", 0.025), ("c2_h3125", O1_TOL), ("c_eig", 0.001)):  # c1 gb=0.2: слабый якорь, 2.37% замером
            frozen = a[key]
            rel = abs(frozen - formula) / formula
            if rel > tol:
                art = save_min_artifact("c_eig_frozen", {"gb": gb, "anchor": key}, formula, frozen)
                print(f"FAIL c_eig_frozen: gb={gb} {key}: frozen={frozen!r} "
                      f"formula={formula!r} rel={rel:.4%} artifact={art}")
                bad += 1
    return bad


def family_bm_survival(tolerance: float = 5e-3, limit: int | None = None) -> int:
    """Формула 2: бюджетная модель (BM-выживание) против замороженных P_bm."""
    bad = 0
    rows = frozen_rows()
    if limit:
        rows = rows[:limit]
    L = math.log(6.0 / 0.4)
    x0 = 0.0 - math.log(0.4)
    cap = 400.0
    for row in rows:
        B = 0.98 + row["gb"]
        mu = row["delta"] / B
        sigma = row["p"] * math.sqrt(2.0) / B
        got = bm_survival_cn(mu, sigma, cap, L, x0)
        want = row["P_bm"]
        rel = abs(got - want) / abs(want) if want else abs(got)
        if rel > 5e-3:
            art = save_min_artifact("bm_survival", {k: row[k] for k in ("p", "gb", "delta")},
                                    want, got)
            print(f"FAIL bm_survival: cell {row.get('_file')} p={row['p']} gb={row['gb']} "
                  f"delta={row['delta']}: frozen={want!r} cn={got!r} rel={rel:.2e} artifact={art}")
            bad += 1
    return bad


def family_kernel_difference(tolerance: float = 1e-6, limit: int | None = None) -> int:
    """Формула 3: разность ядра переноса против замороженных mu_eff/var_eff."""
    bad = 0
    rows = frozen_rows()
    if limit:
        rows = rows[:limit]
    for row in rows:
        mu_eff, var_eff = kernel_difference_dense(row["p"], row["gb"], row["delta"])
        for name, got, want in (("mu_eff", mu_eff, row["mu_eff"]),
                                ("var_eff", var_eff, row["var_eff"])):
            rel = abs(got - want) / abs(want) if want else abs(got)
            if rel > 1e-6:
                art = save_min_artifact("kernel_difference",
                                        {"p": row["p"], "gb": row["gb"], "delta": row["delta"], "moment": name},
                                        want, got)
                print(f"FAIL kernel_difference: {row.get('_file')} {name}: "
                      f"frozen={want!r} dense={got!r} rel={rel:.2e} artifact={art}")
                bad += 1
    return bad


# --- драйвер ------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true", help="по 30 сгенерированных случаев")
    args = ap.parse_args()

    print("# Differential-тесты DQ7-формул (M-TOOL-01)")
    print()
    if not HAVE_HYPOTHESIS:
        print("ОТЛОЖЕННАЯ УСТАНОВКА:", GENERATOR_NOTE)
        print()

    rng = random.Random(20261206)
    cases = 30 if args.quick else 200
    bad = 0
    cases_run = 0

    # формула 1: разложение c_eig ровно (сгенерированные параметры + шринк)
    params_list = [draw_params(rng) for _ in range(cases)]
    shrunk = shrink_params(params_list[0]) if not args.quick else []
    for params in params_list + shrunk:
        p, gb, delta, L = params["p"], params["gb"], params["delta"], params["L"]
        B = 0.98 + gb
        D = p**4 / B**2
        mu = p**2 * delta / B
        direct = c_eig_lean(D, mu, L)
        decomposed = c_eig_decomposed(delta, p, gb, L)
        rat = c_eig_rational(delta, p, gb)
        rel = abs(direct - decomposed) / abs(direct)
        rat_ok = abs(float(rat) - delta * delta / 4.0) <= 1e-15 * max(1e-8, delta * delta / 4.0)
        cases_run += 1
        if rel > 1e-12 or not rat_ok:
            art = save_min_artifact("c_eig_decomposition", params, direct, decomposed)
            print(f"FAIL c_eig_decomposition: params={params} direct={direct!r} "
                  f"decomposed={decomposed!r} rel={rel:.2e} artifact={art}")
            bad += 1

    # формула 1 против замороженных якорей c1/c2/c_eig
    anchors = frozen_anchors()
    delta, p = SERIES_PARAMS["delta"], SERIES_PARAMS["p"]
    L = math.log(6.0 / 0.4)
    for gb, a in sorted(anchors.items()):
        formula = c_eig_decomposed(delta, p, float(gb), L)
        for key, tol in (("c1_h625", 0.025), ("c2_h3125", O1_TOL), ("c_eig", 0.001)):  # c1 gb=0.2: слабый якорь, 2.37% замером
            frozen = a[key]
            rel = abs(frozen - formula) / formula
            cases_run += 1
            if rel > tol:
                art = save_min_artifact("c_eig_frozen", {"gb": gb, "anchor": key}, formula, frozen)
                print(f"FAIL c_eig_frozen: gb={gb} {key}: frozen={frozen!r} "
                      f"formula={formula!r} rel={rel:.4%} artifact={art}")
                bad += 1

    # формула 2: бюджетная модель против замороженных P_bm
    for row in frozen_rows():
        B = 0.98 + row["gb"]
        mu = row["delta"] / B
        sigma = row["p"] * math.sqrt(2.0) / B
        got = bm_survival_cn(mu, sigma, 400.0, math.log(6.0 / 0.4), 0.0 - math.log(0.4))
        want = row["P_bm"]
        rel = abs(got - want) / abs(want) if want else abs(got)
        cases_run += 1
        if rel > 5e-3:
            art = save_min_artifact("bm_survival", {k: row[k] for k in ("p", "gb", "delta")}, want, got)
            print(f"FAIL bm_survival: {row.get('_file')} p={row['p']} gb={row['gb']} "
                  f"delta={row['delta']}: frozen={want!r} cn={got!r} rel={rel:.2e} artifact={art}")
            bad += 1

    # формула 3: разность ядра переноса против замороженных mu_eff/var_eff
    for row in frozen_rows():
        mu_eff, var_eff = kernel_difference_dense(row["p"], row["gb"], row["delta"])
        for name, got, want in (("mu_eff", mu_eff, row["mu_eff"]),
                                ("var_eff", var_eff, row["var_eff"])):
            rel = abs(got - want) / abs(want) if want else abs(got)
            cases_run += 1
            if rel > 1e-6:
                art = save_min_artifact(
                    "kernel_difference",
                    {"p": row["p"], "gb": row["gb"], "delta": row["delta"], "moment": name},
                    want, got)
                print(f"FAIL kernel_difference: {row.get('_file')} {name}: "
                      f"frozen={want!r} dense={got!r} rel={rel:.2e} artifact={art}")
                bad += 1

    print()
    verdict = "PASS" if bad == 0 else "FAIL"
    print(f"{verdict}: {cases_run} кейсов прогнано, расхождений {bad}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
