#!/usr/bin/env python3
"""Сверка прогона EXP-2026-4202 с замороженным предсказанием.

Зачем отдельный файл. Свидетельство `FINDING-EXP-2026-4202.md` говорит «ширина полосы,
посчитанная как проекция ядра, совпала с расстоянием между границами, посчитанным по
формуле». Это утверждение проверяемо, и проверять его должен не глаз читателя: здесь
сравниваются `prereg.json: frozen_predictions` и `summary.json`. Расхождение — красное,
с обоими числами.

    python3 verify.py                 # сверка
    python3 verify.py --selftest      # подложить расхождение на копии и требовать красного
"""
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
INT_FIELDS = ("band_holes",)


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
        if key in INT_FIELDS:
            verdict = "ok" if int(got) == int(want) else "РАСХОЖДЕНИЕ"
            if int(got) != int(want):
                ok = False
            lines.append(f"{key}: заморожено {want}, получено {got} — {verdict}")
            continue
        delta = abs(float(got) - float(want))
        verdict = "ok" if delta <= tolerance else "РАСХОЖДЕНИЕ"
        if delta > tolerance:
            ok = False
        lines.append(f"{key}: заморожено {want}, получено {got}, |Δ|={delta:g} — {verdict}")
    extra = abs(float(summary.get("band_width", 0.0)) - float(summary.get("boundary_distance", 0.0)))
    verdict = "ok" if extra <= tolerance else "РАСХОЖДЕНИЕ"
    if extra > tolerance:
        ok = False
    lines.append(f"ширина полосы против расстояния между границами: |Δ|={extra:g} — {verdict}")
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
        cases = [("band_lo", lambda s: s.__setitem__("band_lo", 0.38)),
                 ("band_holes", lambda s: s.__setitem__("band_holes", 1)),
                 ("band_width", lambda s: s.__setitem__("band_width", 0.61))]
        for title, mutate in cases:
            probe = pathlib.Path(tmp) / ("probe_" + title)
            probe.mkdir()
            for name in ("prereg.json", "summary.json"):
                (probe / name).write_text((copy / name).read_text(encoding="utf-8"), encoding="utf-8")
            summary = json.loads((probe / "summary.json").read_text(encoding="utf-8"))
            mutate(summary)
            (probe / "summary.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
            ok, lines = compare(probe)
            if ok:
                failures.append("подложенное расхождение " + title + " обязано краснеть: " + str(lines))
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
        print("EXP-2026-4202: КРАСНОЕ — прогон разошёлся с замороженным предсказанием")
        return 1
    print("EXP-2026-4202: зелено — прогон совпал с замороженным предсказанием в пределах допуска")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
