#!/usr/bin/env python3
"""tools/prereg_check_method.py — проверка предрегистрации по МЕТОДУ.

## Метод (docs/PREREG-METHOD.md)

Предсказание растёт из ДОКАЗАННОГО, а не из воображения. Пакет T-P2-3
(6 ступеней D-Q4…D-Q9, формат `prereg/v1`) дал точные числовые пороги
именно потому, что каждая ступень содержит:

  * `lean_basis_discharged` — что Lean УЖЕ доказал (полные имена теорем);
  * `assumptions_not_proved` — что автор добавляет и НЕ доказывает;
  * `discriminating_prediction` — что именно опровергнет, с числами;
  * `competing_explanations` — что ещё могло бы дать тот же результат;
  * `threshold_log_bf` — формальный порог различимости;
  * `held_out` — данные вне подгонки;
  * `decision_delta` — что изменится в решениях при любом исходе.

Этот чекер следит, чтобы новая предрегистрация не оказалась беднее.

## Использование

    python3 tools/prereg_check_method.py docs/prereg/D-Q4.json ...
    python3 tools/prereg_check_method.py --all
    python3 tools/prereg_check_method.py --selftest

Теоремы проверяются текстом по laws/**/*.lean — БЕЗ lake build (6,6 ГБ на модуль).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

# Путь от расположения скрипта, а НЕ жёсткий /root/marfagenez:
# агенты работают в своих worktree (/root/wt/...), и жёсткий путь ломался.
REPO = pathlib.Path(__file__).resolve().parent.parent
LAWS = REPO / "laws"
PREREG_DIR = REPO / "docs/prereg"

# Обязательные поля блока spec.prereg (формат prereg/v1, T-P2-3).
REQUIRED = (
    "schema", "stage", "date_preregistered", "question_ref",
    "competing_explanations", "discriminating_prediction", "decision_delta",
    "threshold_log_bf", "held_out", "lean_basis_discharged",
    "assumptions_not_proved",
)
# Обязательные поля spec ($defs.spec_experiments, T-P1-3).
SPEC_REQUIRED = ("mode", "hypothesis", "controls", "falsification")
CONTROLS = ("fires", "silent", "specific")


def proven_declarations() -> set[str]:
    """full_name: namespace.name (модуль в имя НЕ входит)."""
    names: set[str] = set()
    if not LAWS.exists():
        return names
    for f in LAWS.rglob("*.lean"):
        if ".lake" in f.parts or ".cache" in f.parts:
            continue
        ns: list[str] = []
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            st = line.strip()
            m = re.match(r"^namespace\s+([\w.]+)", st)
            if m:
                ns.append(m.group(1)); continue
            if re.match(r"^end\b", st):
                if ns:
                    ns.pop()
                continue
            d = re.match(r"^(?:theorem|lemma)\s+([\w'.]+)", st)
            if d:
                short = d.group(1)
                if ns:
                    names.add(f"{ns[-1]}.{short}")
                    mod = ".".join(f.relative_to(LAWS).with_suffix("").parts)
                    names.add(f"{mod}.{short}")
                    names.add(f"{mod}.{ns[-1]}.{short}")
                else:
                    names.add(short)
    return names


def validate(doc: dict, known: set[str]) -> list[str]:
    errs: list[str] = []
    spec = doc.get("spec", doc)

    for k in SPEC_REQUIRED:
        if k not in spec:
            errs.append(f"spec: нет поля {k}")
    ctl = spec.get("controls")
    if isinstance(ctl, dict):
        for c in CONTROLS:
            if c not in ctl:
                errs.append(f"spec.controls: нет {c}")

    fals = (spec.get("falsification") or "")
    if len(fals.strip()) < 30:
        errs.append("spec.falsification слишком короткий")
    elif not re.search(r"[<>≤≥]|\d", fals):
        errs.append("spec.falsification без числа/порога")

    pr = spec.get("prereg")
    if not isinstance(pr, dict):
        errs.append("нет блока spec.prereg — это не предрегистрация по методу")
        return errs

    for k in REQUIRED:
        if k not in pr:
            errs.append(f"spec.prereg: нет поля {k}")

    if pr.get("schema") != "prereg/v1":
        errs.append("spec.prereg.schema должен быть prereg/v1")

    # Доказанная опора: каждая теорема обязана существовать.
    basis = pr.get("lean_basis_discharged") or []
    if not isinstance(basis, list) or not basis:
        errs.append("lean_basis_discharged пусто: не опирается на доказанное")
    else:
        for name in basis:
            if name not in known:
                errs.append(f"теорема не найдена в laws/: {name}")

    # Граница применимости объявлена.
    if not pr.get("assumptions_not_proved"):
        errs.append("assumptions_not_proved пусто: граница применимости не объявлена")

    # Порог различимости — число.
    thr = pr.get("threshold_log_bf")
    if not isinstance(thr, (int, float)):
        errs.append("threshold_log_bf должен быть числом (порог log-BF)")

    # Альтернативы.
    if not pr.get("competing_explanations"):
        errs.append("competing_explanations пусто: предсказание не различает гипотез")

    # Данные вне подгонки.
    if not pr.get("held_out"):
        errs.append("held_out пусто: нет данных вне подгонки")

    # Что изменится.
    dd = pr.get("decision_delta")
    if not isinstance(dd, dict) or not dd:
        errs.append("decision_delta пусто: исход ничего не меняет")

    return errs


def selftest() -> int:
    known = {"Medium.CompartmentDiscrete.capacity_step_error"}
    ok = bad = 0

    def base() -> dict:
        return {"spec": {
            "mode": "model",
            "hypothesis": "R несёт память: при равных (q,D) пути A и B различаются",
            "controls": {"fires": "a", "silent": "b", "specific": "c"},
            "falsification": "если |Δmedian| < 1 и p > 0.05 — опровергнуто",
            "prereg": {
                "schema": "prereg/v1", "stage": "D-Q15",
                "date_preregistered": "2026-12-01", "question_ref": "Q-021",
                "competing_explanations": ["E1", "E2"],
                "discriminating_prediction": "|Δmedian| < 1",
                "decision_delta": {"if_positive": "R входит в состояние"},
                "threshold_log_bf": 3.0,
                "held_out": "seeds 7325-7328",
                "lean_basis_discharged": ["Medium.CompartmentDiscrete.capacity_step_error"],
                "assumptions_not_proved": ["R в Lean нет"],
            }}}

    def case(name: str, mutate, want: bool) -> None:
        nonlocal ok, bad
        d = base()
        mutate(d)
        errs = validate(d, known)
        if (not errs) == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL: {name} -> {errs[:2]}")

    case("полная -> валидна", lambda d: None, True)
    case("нет lean_basis", lambda d: d["spec"]["prereg"].pop("lean_basis_discharged"), False)
    case("выдуманная теорема", lambda d: d["spec"]["prereg"].__setitem__(
        "lean_basis_discharged", ["Medium.выдуманная"]), False)
    case("нет assumptions", lambda d: d["spec"]["prereg"].pop("assumptions_not_proved"), False)
    case("threshold не число", lambda d: d["spec"]["prereg"].__setitem__(
        "threshold_log_bf", "высокий"), False)
    case("нет held_out", lambda d: d["spec"]["prereg"].pop("held_out"), False)
    case("нет decision_delta", lambda d: d["spec"]["prereg"].pop("decision_delta"), False)
    case("falsification без чисел", lambda d: d["spec"].__setitem__(
        "falsification", "если не сойдётся — отвергнута"), False)
    case("нет блока prereg", lambda d: d["spec"].pop("prereg"), False)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    known = proven_declarations()
    print(f"деклараций в laws/: {len(known)}")

    files = sorted(PREREG_DIR.glob("*.json")) if a.all else [pathlib.Path(p) for p in a.files]
    if not files:
        ap.print_help()
        return 2

    total = 0
    for p in files:
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"  {p.name}: НЕ ЧИТАЕТСЯ: {e}")
            total += 1
            continue
        errs = validate(doc, known)
        if errs:
            print(f"  {p.name}: НЕВАЛИДНА")
            for e in errs:
                print(f"    - {e}")
            total += 1
        else:
            print(f"  {p.name}: ОК")

    print(f"\nвсего файлов: {len(files)}, невалидных: {total}")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
