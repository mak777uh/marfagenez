#!/usr/bin/env python3
"""Сверка прогона EXP-2026-4204 с замороженным предсказанием.

Зачем отдельный файл. Утверждение C-004 («порог равновесия при симметричном
делении у Chao: Πλ ≤ 1/6») получило числовой прогон: граница персистентности
итерации рекурсии Chao, найденная бисекцией, сверяется с 1/6 из Equation 11,
предел итерации в точке статьи — со значением Equation 10, у порога — двойной
корень 2Π, над порогом — отсутствие вещественных корней и побег δ^(−1/2).
Здесь сравниваются `prereg.json: frozen_predictions` и `summary.json`.
Расхождение — красное, с обоими числами.

    python3 verify.py                 # сверка
    python3 verify.py --selftest      # подложить расхождения на копии и требовать красного
"""
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
INT_FIELDS = ("above_threshold_roots_real", "above_threshold_converges",
              "scan_misclassified", "fold_escape_monotone")
SIXTH = 1.0 / 6.0


def tolerance_for(prereg: dict, key: str) -> float:
    overrides = prereg.get("tolerance_overrides") or {}
    if key in overrides:
        return float(overrides[key])
    return float(prereg.get("tolerance", 0.0))


def compare(directory: pathlib.Path) -> tuple[bool, list[str]]:
    prereg = json.loads((directory / "prereg.json").read_text(encoding="utf-8"))
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    frozen = prereg.get("frozen_predictions") or {}
    lines, ok = [], True
    for key, want in frozen.items():
        got = summary.get(key)
        tol = tolerance_for(prereg, key)
        if got is None:
            lines.append("нет числа " + key + " в summary.json")
            ok = False
            continue
        if key in INT_FIELDS:
            verdict = "ok" if int(got) == int(want) else "РАСХОЖДЕНИЕ"
            if int(got) != int(want):
                ok = False
            lines.append(f"{key}: заморожено {want}, получено {got} — {verdict}")
            continue
        delta = abs(float(got) - float(want))
        verdict = "ok" if delta <= tol else "РАСХОЖДЕНИЕ"
        if delta > tol:
            ok = False
        lines.append(f"{key}: заморожено {want}, получено {got}, |Δ|={delta:g} — {verdict}")
    if not frozen:
        lines.append("в prereg.json нет frozen_predictions — сверять нечего")
        ok = False
        return ok, lines

    # Независимая сверка внутри прогона: предел итерации против замкнутой
    # формы Equation 10 — две разные вычислительные процедуры, как в EXP-2026-4202
    # сверялись проекция ядра и формула границ.
    it_limit = summary.get("paper_point_equilibrium")
    eq10 = summary.get("paper_point_equation10_value")
    if it_limit is None or eq10 is None:
        lines.append("нет пары для сверки итерация-против-Equation10")
        ok = False
    else:
        tol = tolerance_for(prereg, "paper_point_equilibrium")
        delta = abs(float(it_limit) - float(eq10))
        verdict = "ok" if delta <= tol else "РАСХОЖДЕНИЕ"
        if delta > tol:
            ok = False
        lines.append(f"предел итерации против Equation 10: {it_limit} против {eq10}, "
                     f"|Δ|={delta:g} — {verdict}")

    # Интервал бисекции обязан накрывать 1/6: иначе граница найдена мимо порога.
    interval = summary.get("critical_interval")
    if not interval or len(interval) != 2:
        lines.append("нет critical_interval в summary.json")
        ok = False
    else:
        inside = float(interval[0]) <= SIXTH <= float(interval[1])
        verdict = "ok" if inside else "РАСХОЖДЕНИЕ"
        if not inside:
            ok = False
        lines.append(f"интервал бисекции [{interval[0]}, {interval[1]}] накрывает 1/6 — {verdict}")
    return ok, lines


def selftest() -> int:
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / "probe"
        copy.mkdir()
        for name in ("prereg.json", "summary.json"):
            (copy / name).write_text((HERE / name).read_text(encoding="utf-8"),
                                     encoding="utf-8")
        ok, _ = compare(copy)
        if not ok:
            failures.append("чистая копия обязана сходиться")

        def set_float(key: str, value: float):
            def mutate(summary: dict) -> None:
                summary[key] = value
            return mutate

        cases = [
            # граница сдвинута за пределы допуска — «порог не 1/6»
            ("critical_product", set_float("critical_product_bisection", 0.167)),
            # круглое число 24.5 вместо выведенного из Equation 10 (урок P-189)
            ("paper_point_round", set_float("paper_point_equilibrium", 24.5)),
            # сетка промолчала о расхождении с Equation 11
            ("scan_misclassified", set_float("scan_misclassified", 1)),
            # складка исчезла: побег не степенной
            ("escape_exponent", set_float("fold_escape_exponent", -0.45)),
        ]
        for title, mutate in cases:
            probe = pathlib.Path(tmp) / ("probe_" + title)
            probe.mkdir()
            for name in ("prereg.json", "summary.json"):
                (probe / name).write_text((copy / name).read_text(encoding="utf-8"),
                                          encoding="utf-8")
            summary = json.loads((probe / "summary.json").read_text(encoding="utf-8"))
            mutate(summary)
            (probe / "summary.json").write_text(
                json.dumps(summary, ensure_ascii=False), encoding="utf-8")
            ok, lines = compare(probe)
            if ok:
                failures.append("подложенное расхождение " + title
                                + " обязано краснеть: " + str(lines))
    if failures:
        print("verify --selftest: КРАСНОЕ")
        for failure in failures:
            print("  -", failure)
        return 1
    print("verify --selftest: зелено (чистая копия сходится, четыре подложенных "
          "расхождения краснеют)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    ok, lines = compare(HERE)
    for line in lines:
        print("  " + line)
    if not ok:
        print("EXP-2026-4204: КРАСНОЕ — прогон разошёлся с замороженным предсказанием")
        return 1
    print("EXP-2026-4204: зелено — прогон совпал с замороженным предсказанием "
          "в пределах допусков")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
