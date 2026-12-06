#!/usr/bin/env python3
"""Сверка прогона EXP-2026-4203 с замороженным предсказанием.

Свидетельство `FINDING-EXP-2026-4203.md` говорит « корреляция и наклон совпали с замороженными до
прогона». Проверять это должен не глаз читателя: здесь сравниваются `prereg.json: frozen_predictions`
и `summary.json`. Расхождение — красное, с обоими числами.

    python3 verify.py                 # сверка
    python3 verify.py --selftest      # подложить расхождения на копии и требовать красного
"""
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def compare(directory: pathlib.Path) -> tuple[bool, list[str]]:
    prereg = json.loads((directory / "prereg.json").read_text(encoding="utf-8"))
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    frozen = prereg.get("frozen_predictions") or {}
    tolerance = float(prereg.get("tolerance", 0.0))
    lines, ok = [], True
    for key, want in frozen.items():
        got = summary.get(key)
        if got is None:
            lines.append("нет числа " + key + " в summary.json")
            ok = False
            continue
        delta = abs(float(got) - float(want))
        verdict = "ok" if delta <= tolerance else "РАСХОЖДЕНИЕ"
        if delta > tolerance:
            ok = False
        lines.append(f"{key}: заморожено {want}, получено {got}, |Δ|={delta:g} — {verdict}")
    if not frozen:
        lines.append("в prereg.json нет frozen_predictions — сверять нечего")
        ok = False
    return ok, lines


def selftest() -> int:
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / "probe"
        copy.mkdir()
        for name in ("prereg.json", "summary.json"):
            (copy / name).write_text((HERE / name).read_text(encoding="utf-8"), encoding="utf-8")
        ok, _ = compare(copy)
        if not ok:
            failures.append("чистая копия обязана сходиться")
        cases = [("correlation_with_matrix", 0.60, "наследственность пропала"),
                 ("slope_with_matrix", 0.05, "разброс перестал копиться"),
                 ("slope_without_matrix", 0.45, "разброс копится и без наследственности")]
        for key, value, title in cases:
            probe = pathlib.Path(tmp) / ("probe_" + key)
            probe.mkdir()
            for name in ("prereg.json", "summary.json"):
                (probe / name).write_text((copy / name).read_text(encoding="utf-8"), encoding="utf-8")
            summary = json.loads((probe / "summary.json").read_text(encoding="utf-8"))
            summary[key] = value
            (probe / "summary.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
            ok, lines = compare(probe)
            if ok:
                failures.append("подложенное расхождение (" + title + ") обязано краснеть: " + str(lines))
    if failures:
        print("verify --selftest: КРАСНОЕ")
        for failure in failures:
            print("  -", failure)
        return 1
    print("verify --selftest: зелено (чистая копия сходится, три подложенных расхождения краснеют)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    ok, lines = compare(HERE)
    for line in lines:
        print("  " + line)
    if not ok:
        print("EXP-2026-4203: КРАСНОЕ — прогон разошёлся с замороженным предсказанием")
        return 1
    print("EXP-2026-4203: зелено — прогон совпал с замороженным предсказанием в пределах допуска")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
