#!/usr/bin/env python3
"""Сверка прогона с замороженным предсказанием: числа обязаны совпасть до допуска.

Зачем отдельный файл. Свидетельство `FINDING-EXP-2026-4201.md` говорит «все три доли
совпали с замороженными до прогона». Это утверждение проверяемо, и проверять его должен
не глаз читателя: здесь сравниваются `prereg.json: frozen_predictions` и
`summary.json: graphs.*.closure_measure`. Расхождение — красное, с обоими числами.

    python3 verify.py                 # сверка
    python3 verify.py --selftest      # подложить расхождение на копии и требовать красного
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
        cell = (summary.get("graphs") or {}).get(key) or {}
        got = cell.get("closure_measure")
        if got is None:
            lines.append("нет числа для " + key + " в summary.json")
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
        summary = json.loads((copy / "summary.json").read_text(encoding="utf-8"))
        summary["graphs"]["chain"]["closure_measure"] = 0.2500001 + 0.1
        (copy / "summary.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
        ok, lines = compare(copy)
        if ok:
            failures.append("подложенное расхождение обязано краснеть: " + str(lines))
    if failures:
        print("verify --selftest: КРАСНОЕ")
        for f in failures:
            print("  -", f)
        return 1
    print("verify --selftest: зелено (чистая копия сходится, подложенное расхождение краснеет)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    ok, lines = compare(HERE)
    for line in lines:
        print("  " + line)
    if not ok:
        print("EXP-2026-4201: КРАСНОЕ — прогон разошёлся с замороженным предсказанием")
        return 1
    print("EXP-2026-4201: зелено — прогон совпал с замороженным предсказанием в пределах допуска")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
