"""Спектр `Division`: когда деление растёт — по матрице, а не по названию эксперимента.

Почему файл существует: артефакт `results/EXP-DIVISION-THRESHOLD/` называется про деление, а в его
блоке `arithmetic` записан вход `yield·q_a·d_a` и `q_a_settled = 0.3 = α·q_min` — то есть он меряет
**цену фонтана**, а не порог деления (`P-112`, `docs/audit/2026-12-04-FLOW-FOUNTAIN-REVIEW.md` §3).
Здесь порог деления считается там, где он живёт: в матрице шага.

`Division::step` (`core/src/organ.rs:349-373`) подаёт в части

    u_a = alpha · d_a · q_min        (запас 1.5, organ.rs:363)
    u_b = beta  · d_b · q_min        (шаг бисекции, organ.rs:480-496: `d.step(b.decay * q_min)`)

и линеаризация шага даёт

    M = [[1 − d_a, u_a], [u_b, 1 − d_b]]

Для `2×2` рост (`λ_max > 1`) — это ровно `det − tr + 1 < 0`:

    det − tr + 1 = d_a·d_b − u_a·u_b        ⇒   λ_max > 1  ⟺  u_a·u_b > d_a·d_b
                                             ⇒  αβ·q_min² > 1

то есть **условие роста не зависит от `d_a`, `d_b`**: распады стоят множителем с обеих сторон
неравенства. Из того же неравенства порог по `u_b`: `u_b_crit = d_b/(α·q_min)`.

Пробы — обе стороны, как требует `AGENTS.md` §2:
  * на чистом дереве (`--selftest`) все проходят;
  * на подложенных дефектах краснеют: `income_in_ub` (бисекция по `income` делает порог
    чувствительным к нему) и `decays_in_growth` (условие роста умножается на `d_a·d_b`).

Usage:
    python3 checks/division_spectrum.py
    python3 checks/division_spectrum.py --selftest
    python3 checks/division_spectrum.py --defect income_in_ub
    python3 checks/division_spectrum.py --defect decays_in_growth
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys
from dataclasses import dataclass, replace
from fractions import Fraction as F

ROOT = pathlib.Path(__file__).resolve().parent.parent
ORGAN = ROOT / "core" / "src" / "organ.rs"
ARTIFACT = ROOT / "results" / "EXP-FLOW-YIELD-THRESHOLD" / "run-2026-11-19T13-52-19.json"

DEFECTS = {
    "income_in_ub": "u_b = income·d_b·q_min: бисекция по income делает порог чувствительным к нему",
    "decays_in_growth": "условие роста умножено на d_a·d_b: оно перестаёт быть независимым от распадов",
}


@dataclass(frozen=True)
class Config:
    """Дроби: «ровно 3/50» и «ровно 1/6» иначе не проверить."""

    alpha: F = F(3, 2)
    beta: F = F(1)
    q_min: F = F(1, 5)
    d_a: F = F(1, 20)
    d_b: F = F(1, 20)


def frac(fr: F) -> str:
    if fr.denominator == 1:
        return str(fr.numerator)
    return f"{fr.numerator}/{fr.denominator}"


def show(fr: F) -> str:
    return f"{frac(fr)} = {float(fr):.6f}"


def sqrt_float(fr: F) -> float:
    if fr < 0:
        raise ValueError(f"корень из отрицательного: {frac(fr)}")
    return math.sqrt(fr.numerator) / math.sqrt(fr.denominator)


def u_a(cfg: Config) -> F:
    return cfg.alpha * cfg.d_a * cfg.q_min


def u_b(cfg: Config) -> F:
    return cfg.beta * cfg.d_b * cfg.q_min


def matrix(cfg: Config) -> tuple[tuple[F, F], tuple[F, F]]:
    return ((1 - cfg.d_a, u_a(cfg)), (u_b(cfg), 1 - cfg.d_b))


def spectrum(cfg: Config) -> dict:
    """`tr`, `det`, `det − tr + 1`, дискриминант и `λ_max` — точными дробями."""
    m = matrix(cfg)
    tr = m[0][0] + m[1][1]
    det = m[0][0] * m[1][1] - m[0][1] * m[1][0]
    p1 = det - tr + 1
    disc = tr * tr - 4 * det
    lam = (float(tr) + sqrt_float(disc)) / 2 if disc >= 0 else float("nan")
    return {"m": m, "tr": tr, "det": det, "p1": p1, "disc": disc, "lam_max": lam}


def growth_product(cfg: Config, defect: str | None = None) -> F:
    """`αβ·q_min²` — то, что решает рост. Дефект делает его зависимым от распадов."""
    base = cfg.alpha * cfg.beta * cfg.q_min * cfg.q_min
    if defect is None:
        return base
    if defect == "decays_in_growth":
        return base * cfg.d_a * cfg.d_b
    if defect == "income_in_ub":
        return base
    raise SystemExit(f"неизвестный дефект: {defect} (есть: {', '.join(DEFECTS)})")


def u_b_crit(cfg: Config) -> F:
    """Порог по `u_b` из `u_a·u_b > d_a·d_b`: `u_b > d_a·d_b/u_a = d_b/(α·q_min)`."""
    return cfg.d_b / (cfg.alpha * cfg.q_min)


# --------------------------------------------------------------------------------------------
# Проба «division_threshold нечувствителен к income»
# --------------------------------------------------------------------------------------------


def threshold_source() -> tuple[str, int]:
    """Тело `pub fn division_threshold` и номер его первой строки в `organ.rs`."""
    text = ORGAN.read_text(encoding="utf-8")
    start = text.index("pub fn division_threshold")
    end = text.index("\n}", start)
    return text[start:end], text[:start].count("\n") + 1


def threshold_step_argument() -> str:
    """Аргумент `d.step(...)` — то, что решает смерть. Его и надо смотреть, а не уговоры."""
    body, _ = threshold_source()
    m = re.search(r"d\.step\(([^)]*)\)", body)
    return m.group(1) if m else ""


def part_step(q: F, decay: F, u: F, gate: F, energy: F, cost: F = F(1)) -> tuple[F, F]:
    """`Part::step` (`organ.rs:64-90`) точно: распад, затем починка по трём потолкам."""
    q = q * (1 - decay)
    if u <= 0 or cost <= 0 or energy <= 0:
        return q, energy
    missing = max(F(0), 1 - q)
    affordable = max(F(0), energy / cost)
    done = max(F(0), min(u * gate, missing, affordable))
    energy = max(F(0), energy - done * cost)
    q = min(F(1), q + done)
    return q, energy


def division_run(cfg: Config, income: F, u_b_value: F, steps: int = 600) -> dict:
    """`Division::step` точно: энергия, затем A (licenses B), затем B, затем смерть по `q ≤ q_min`."""
    q_a = q_b = F(1)
    energy = F(10)
    maintenance = F(1, 2)
    for i in range(1, steps + 1):
        energy += income - maintenance
        # `clearance_for_b = q_a`, `clearance_for_a = q_b` (`organ.rs:355-356`)
        q_a, energy = part_step(q_a, cfg.d_a, cfg.alpha * cfg.d_a * cfg.q_min, min(q_b, F(1)), energy)
        q_b, energy = part_step(q_b, cfg.d_b, u_b_value, min(q_a, F(1)), energy)
        if q_a <= cfg.q_min or q_b <= cfg.q_min:
            return {"alive": False, "steps": i, "q_a": q_a, "q_b": q_b}
    return {"alive": True, "steps": steps, "q_a": q_a, "q_b": q_b}


INCOMES = (F(1, 2), F(1), F(2), F(10), F(1000))


def insensitivity(cfg: Config, defect: str | None = None) -> dict:
    """Две дороги: текст `division_threshold` и прогон по его правилам при разных `income`."""
    body, line = threshold_source()
    arg = threshold_step_argument()
    income_lines = [ln.strip() for ln in body.splitlines() if "income" in ln]
    sensitive_by_text = "income" in arg
    runs = []
    for income in INCOMES:
        u_b_value = u_b(cfg) * income if defect == "income_in_ub" else u_b(cfg)
        r = division_run(cfg, income, u_b_value)
        runs.append({"income": income, **r})
    verdicts = {r["alive"] for r in runs}
    return {
        "line": line,
        "step_arg": arg,
        "income_lines": income_lines,
        "sensitive_by_text": sensitive_by_text,
        "runs": runs,
        "verdicts": verdicts,
        "insensitive": (not sensitive_by_text) and len(verdicts) == 1,
    }


# --------------------------------------------------------------------------------------------
# Отчёт
# --------------------------------------------------------------------------------------------


def report(cfg: Config, defect: str | None = None) -> dict:
    sp = spectrum(cfg)
    (m00, m01), (m10, m11) = sp["m"]
    print("СПЕКТР Division: точные дроби, M = [[1 − d_a, u_a], [u_b, 1 − d_b]]")
    print(
        f"  alpha = {frac(cfg.alpha)}   beta = {frac(cfg.beta)}   q_min = {frac(cfg.q_min)}   "
        f"d_a = {frac(cfg.d_a)}   d_b = {frac(cfg.d_b)}"
    )
    print(f"  u_a = alpha·d_a·q_min = {show(u_a(cfg))}")
    print(f"  u_b = beta·d_b·q_min  = {show(u_b(cfg))}   (столько подаётся: organ.rs:480-496)")
    if defect:
        print(f"  ПОДЛОЖЕННЫЙ ДЕФЕКТ: {defect} — {DEFECTS[defect]}")
    print()
    print("МАТРИЦА")
    print(f"  M = [[{frac(m00)}, {frac(m01)}], [{frac(m10)}, {frac(m11)}]]")
    print(f"  tr  = {show(sp['tr'])}")
    print(f"  det = {show(sp['det'])}")
    print(f"  det − tr + 1 = {show(sp['p1'])}   (= d_a·d_b − u_a·u_b = {show(cfg.d_a * cfg.d_b - u_a(cfg) * u_b(cfg))})")
    print(f"  tr² − 4·det  = {show(sp['disc'])}")
    print(f"  lambda_max   = (tr + sqrt(tr² − 4·det))/2 = {sp['lam_max']:.9f}")
    print()
    print("УСЛОВИЕ РОСТА")
    print("  lambda_max > 1  <=>  det − tr + 1 < 0  <=>  u_a·u_b > d_a·d_b  <=>  alpha·beta·q_min² > 1")
    g = growth_product(cfg, defect)
    print(f"  alpha·beta·q_min² = {frac(cfg.alpha)}·{frac(cfg.beta)}·{frac(cfg.q_min)}² = {show(g)}")
    verdict = "lambda_max > 1: деление растёт" if g > 1 else "lambda_max < 1: деление не растёт ни при каком income"
    print(f"  {frac(g)} {'>' if g > 1 else '<'} 1  =>  {verdict}")
    print()
    print("ПОРОГ ПО u_b")
    crit = u_b_crit(cfg)
    used = u_b(cfg)
    print(f"  u_b_crit = d_b/(alpha·q_min) = {frac(cfg.d_b)}/({frac(cfg.alpha)}·{frac(cfg.q_min)}) = {show(crit)}")
    print(f"  используется u_b = d_b·q_min = {show(used)}")
    print(f"  используется/критический = {float(used / crit):.6f} = {frac(used / crit)}  (= alpha·beta·q_min²)")
    print(f"  критический/используемый = {float(crit / used):.6f}  (во столько раз используется ниже порога)")
    print()

    art = artifact_check(cfg)
    if art is not None:
        print("СВЕРКА С ЗАПИСАННЫМ АРТЕФАКТОМ results/EXP-DIVISION-THRESHOLD")
        print(
            f"  inflow = {art['inflow']}   q_a_settled = {art['q_a_settled']:.6f} (= alpha·q_min = {float(cfg.alpha * cfg.q_min):.6f})"
        )
        print(
            f"  predicted_threshold_yield = {art['predicted']:.16f}   Y_crit = 1 + d_b/(alpha·d_a) = {float(1 + cfg.d_b / (cfg.alpha * cfg.d_a)):.16f}"
        )
        print("  => записанный артефакт меряет цену фонтана (порог по yield), а не порог деления (по u_b)")
        if defect is None:
            print(f"  у него же alpha·beta·q_min² = {frac(growth_product(cfg))} < 1: деление в нём не могло выжить ни при каком yield")
    print()
    return sp


def artifact_check(cfg: Config) -> dict | None:
    if not ARTIFACT.exists():
        return None
    try:
        doc = json.loads(ARTIFACT.read_text(encoding="utf-8"))
        ar = doc["arithmetic"]
        return {
            "inflow": ar.get("inflow"),
            "q_a_settled": float(ar.get("q_a_settled", 0)),
            "predicted": float(ar.get("predicted_threshold_yield", 0)),
        }
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


# --------------------------------------------------------------------------------------------
# Пробы
# --------------------------------------------------------------------------------------------


def probes(cfg: Config, defect: str | None = None) -> list[tuple[str, bool, str]]:
    out: list[tuple[str, bool, str]] = []

    # 1. αβ·q_min² = 3/50 ровно
    g = growth_product(cfg, defect)
    out.append(
        (
            "alpha·beta·q_min² = 3/50 = 0.06 при alpha=1.5, beta=1, q_min=0.2",
            g == F(3, 50),
            f"получено {show(g)}",
        )
    )

    # 2. две дороги сходятся: знак (lambda_max − 1) и знак (αβq_min² − 1) совпадают всегда
    cases = []
    mismatch = []
    for alpha in (F(1), F(3, 2), F(2), F(6)):
        for beta in (F(1), F(2)):
            for q_min in (F(1, 5), F(1, 3), F(1, 2)):
                for d_a, d_b in ((F(1, 100), F(1, 20)), (F(1, 10), F(1, 4)), (F(1, 20), F(1, 50))):
                    c = replace(cfg, alpha=alpha, beta=beta, q_min=q_min, d_a=d_a, d_b=d_b)
                    sp = spectrum(c)
                    gg = growth_product(c, defect)
                    cases.append((sp["lam_max"] > 1, gg > 1))
                    if (sp["lam_max"] > 1) != (gg > 1):
                        mismatch.append((alpha, beta, q_min, d_a, d_b, sp["lam_max"], gg))
    out.append(
        (
            "матрица и условие alpha·beta·q_min² > 1 дают один знак",
            not mismatch,
            f"сошлось {len(cases)}/{len(cases)} сочетаний (alpha, beta, q_min, d_a, d_b); расхождений {len(mismatch)}",
        )
    )

    # 3. условие не зависит от d_a, d_b: 16 пар дают одно значение и один знак
    values = set()
    signs = set()
    for d_a in (F(1, 100), F(1, 20), F(1, 10), F(1, 4)):
        for d_b in (F(1, 100), F(1, 20), F(1, 10), F(1, 4)):
            c = replace(cfg, d_a=d_a, d_b=d_b)
            values.add(growth_product(c, defect))
            signs.add(spectrum(c)["lam_max"] > 1)
    out.append(
        (
            "условие роста НЕ зависит от d_a, d_b",
            len(values) == 1 and len(signs) == 1,
            f"значений {sorted(frac(v) for v in values)}, исходов lambda_max > 1: {sorted(signs)} (16 пар распадов)",
        )
    )

    # 4. u_b_crit = 1/6, используется 1/100, отношение 50/3
    crit = u_b_crit(cfg)
    used = u_b(cfg)
    out.append(
        (
            "u_b_crit = 1/6, используется 1/100, критический/используемый = 50/3 = 16.67",
            crit == F(1, 6) and used == F(1, 100) and crit / used == F(50, 3),
            f"u_b_crit {show(crit)}, используется {show(used)}, критический/используемый {float(crit / used):.4f}",
        )
    )

    # 5. division_threshold нечувствителен к income
    ins = insensitivity(cfg, defect)
    out.append(
        (
            "division_threshold нечувствителен к income",
            ins["insensitive"] and ins["step_arg"].strip() == "b.decay * q_min",
            f"d.step({ins['step_arg']}) строка {ins['line']}; "
            f"исходы при income {[frac(i) for i in INCOMES]}: {[r['alive'] for r in ins['runs']]}; "
            f"шаги смерти {[r['steps'] for r in ins['runs']]}",
        )
    )
    return out


def selftest() -> int:
    cfg = Config()
    bad = 0
    print("ЧИСТОЕ ДЕРЕВО: каждая проба обязана пройти")
    rows = probes(cfg)
    for name, ok, detail in rows:
        print(f"  {'ok    ' if ok else 'ПРОВАЛ'} {name}")
        print(f"         {detail}")
        bad += 0 if ok else 1
    print()

    print("ПОДЛОЖЕННЫЕ ДЕФЕКТЫ: пробы обязаны покраснеть")
    for defect, why in DEFECTS.items():
        planted = probes(cfg, defect=defect)
        failed = [n for n, ok, _ in planted if not ok]
        ok = bool(failed)
        print(f"  {'ok    ' if ok else 'ПРОВАЛ'} --defect {defect} ({why})")
        print(f"         краснеет {len(failed)} из {len(planted)}: {', '.join(failed) if failed else 'ни одной — проба слепа'}")
        bad += 0 if ok else 1
    print()

    print("ПРИБОР ОБЯЗАН ПЕЧАТАТЬ insensitive_by_construction")
    ins = insensitivity(cfg)
    token = "insensitive_by_construction" if ins["insensitive"] else "sensitive"
    ok = token == "insensitive_by_construction"
    print(f"  {'ok    ' if ok else 'ПРОВАЛ'} {token}")
    print(f"         {ins['income_lines']}")
    bad += 0 if ok else 1
    print()

    print(f"selftest: {'OK' if bad == 0 else 'FAIL'}, провалов {bad}")
    return 0 if bad == 0 else 1


def _arg(argv: list[str], name: str) -> str | None:
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return None


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()

    defect = _arg(argv, "--defect")
    if defect is not None and defect not in DEFECTS:
        print(f"неизвестный дефект: {defect} (есть: {', '.join(DEFECTS)})")
        return 2
    cfg = Config()
    alpha, beta, q_min, d = (_arg(argv, "--alpha"), _arg(argv, "--beta"), _arg(argv, "--q-min"), _arg(argv, "--decay"))
    if alpha is not None:
        cfg = replace(cfg, alpha=F(alpha))
    if beta is not None:
        cfg = replace(cfg, beta=F(beta))
    if q_min is not None:
        cfg = replace(cfg, q_min=F(q_min))
    if d is not None:
        cfg = replace(cfg, d_a=F(d), d_b=F(d))

    report(cfg, defect)
    rows = probes(cfg, defect)
    for name, ok, detail in rows:
        print(f"  {'ok    ' if ok else 'ПРОВАЛ'} {name}: {detail}")
    ins = insensitivity(cfg, defect)
    print()
    print("ПРОБА: division_threshold нечувствителен к income")
    print(f"  текст organ.rs:{ins['line']}: {ins['step_arg']} — income в аргументе смерти: {ins['sensitive_by_text']}")
    print(f"  строки с income: {ins['income_lines']}")
    for r in ins["runs"]:
        print(f"    income = {frac(r['income'])}: жив {r['alive']}, шагов {r['steps']}, q_a {float(r['q_a']):.4f}, q_b {float(r['q_b']):.4f}")
    token = "insensitive_by_construction" if ins["insensitive"] else "sensitive_to_income"
    print(f"  {token}")
    print()
    failed = [n for n, ok, _ in rows if not ok]
    if failed or token != "insensitive_by_construction":
        print(f"ПРОВАЛОВ: {len(failed)} из {len(rows)} — {', '.join(failed) if failed else token}")
        return 1
    print(f"пробы: {len(rows)}/{len(rows)}; {token}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
