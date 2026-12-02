#!/usr/bin/env python3
"""tools/prereg_new.py — предрегистрация по методу (docs/PREREG-METHOD.md).

## Метод

Предсказание должно расти из ДОКАЗАННОГО, а не из воображения. Пакет T-P2-3
(6 ступеней D-Q4…D-Q9) дал точные числовые пороги именно потому, что каждая
ступень сначала разделяла:
  * что Lean УЖЕ доказал (с полными именами теорем);
  * что автор ДОБАВЛЯЕТ и не доказывает (с источником).

Предсказание — следствие разницы. Пример D-Q6: `capacity_step_error` доказывает
геометрическое убывание ошибки C'−C*; из этого ВЫВОДИТСЯ, что C* конечен всегда,
а время t_cross расходится при a→0. Прогон проверяет не «есть ли расхождение»
(произвольный вопрос), а «расходится ли ВРЕМЯ при КОНЕЧНОМ грузе».

## Что проверяет

Формат предрегистрации — `spec` в терминах `lab/schemas/v1/task.schema.json`
`$defs/spec_experiments` (обязательны mode, hypothesis, controls, falsification)
плюс блок `prereg` с доказанной опорой.

    python3 tools/prereg_new.py --check docs/prereg/D-Q4.json
    python3 tools/prereg_new.py --selftest
    python3 tools/prereg_new.py --id D-Q15 --question Q-021 \\
        --theorem Medium.RepairCapacity.stationary_pos

Теоремы проверяются текстом по laws/**/*.lean — БЕЗ lake build (6,6 ГБ на модуль).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

REPO = pathlib.Path("/root/marfagenez")
LAWS = REPO / "laws"
PREREG = REPO / "docs/prereg"

# Обязательные поля $defs.spec_experiments (T-P1-3 добавил falsification).
SPEC_REQUIRED = ("mode", "hypothesis", "controls", "falsification")
# Контроли по аудиту: fires / silent / specific.
CONTROLS_REQUIRED = ("fires", "silent", "specific")


def proven_declarations() -> set[str]:
    """full_name доказанных деклараций: namespace.name (модуль НЕ входит)."""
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
                ns.append(m.group(1))
                continue
            if re.match(r"^end\b", st):
                if ns:
                    ns.pop()
                continue
            d = re.match(r"^(?:theorem|lemma)\s+([\w'.]+)", st)
            if d:
                names.add(f"{ns[-1]}.{d.group(1)}" if ns else d.group(1))
    return names


def validate(doc: dict, known: set[str]) -> list[str]:
    """Проверить предрегистрацию. Пустой список = валидна."""
    errs: list[str] = []
    spec = doc.get("spec", doc)

    for k in SPEC_REQUIRED:
        if k not in spec:
            errs.append(f"spec: нет обязательного поля {k}")

    ctl = spec.get("controls")
    if isinstance(ctl, dict):
        for c in CONTROLS_REQUIRED:
            if c not in ctl:
                errs.append(f"spec.controls: нет контроля {c}")
    elif "controls" in spec:
        errs.append("spec.controls должен быть объектом fires/silent/specific")

    fals = spec.get("falsification") or ""
    if not isinstance(fals, str) or len(fals.strip()) < 30:
        errs.append("spec.falsification слишком короткий")
    elif not re.search(r"[<>≤≥]|\d", fals):
        errs.append("spec.falsification без числа/порога — не опровержим формально")

    hyps = spec.get("hypothesis") or ""
    if not isinstance(hyps, str) or len(hyps.strip()) < 20:
        errs.append("spec.hypothesis слишком короткий")

    # Блок метода: доказанная опора.
    pr = spec.get("prereg") or {}
    proved = pr.get("proved") or []
    if not isinstance(proved, list) or not proved:
        errs.append("spec.prereg.proved пусто: не опирается на доказанное")
    else:
        for item in proved:
            name = item.get("declaration") if isinstance(item, dict) else str(item)
            if name not in known:
                errs.append(f"теорема не найдена в laws/: {name}")

    assumed = pr.get("assumed_not_proved")
    if not isinstance(assumed, list) or not assumed:
        errs.append("spec.prereg.assumed_not_proved пусто: "
                    "граница применимости не объявлена")

    return errs


def selftest() -> int:
    known = {"Medium.RepairCapacity.stationary_pos"}
    ok = bad = 0

    def case(name: str, doc: dict, want_valid: bool) -> None:
        nonlocal ok, bad
        errs = validate(doc, known)
        if (not errs) == want_valid:
            ok += 1
        else:
            bad += 1
            print(f"  SELFTEST FAIL: {name} -> {errs[:2]}")

    def good() -> dict:
        return {"spec": {
            "mode": "model",
            "hypothesis": "R несёт память: при равных (q,D) пути A и B различаются",
            "controls": {"fires": "калибровка", "silent": "нет эффекта",
                         "specific": "только R"},
            "falsification": "если |Δmedian| < 1 и |Δq10| < 2 и p > 0.05 — опровергнуто",
            "prereg": {
                "proved": [{"declaration": "Medium.RepairCapacity.stationary_pos"}],
                "assumed_not_proved": ["R в Lean нет — вводим параметр"],
            }}}

    case("полная -> валидна", good(), True)

    d = good(); d["spec"].pop("falsification")
    case("без falsification", d, False)

    d = good(); d["spec"]["falsification"] = "если не сойдётся — отвергнута"
    case("falsification без чисел", d, False)

    d = good(); d["spec"]["controls"].pop("silent")
    case("не хватает контроля silent", d, False)

    d = good(); d["spec"]["prereg"]["proved"] = [{"declaration": "Medium.выдуманная"}]
    case("выдуманная теорема", d, False)

    d = good(); d["spec"]["prereg"].pop("assumed_not_proved")
    case("не объявлена граница применимости", d, False)

    d = good(); d["spec"]["prereg"]["proved"] = []
    case("пустой proved", d, False)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def print_lean_context() -> None:
    """Правило владельца: перед дизайном прочитать ВСЕ теоремы.

    Печатает полный контекст доказанного, чтобы автор предрегистрации не
    проектировал эксперимент, который уже решён в Lean.
    """
    import subprocess
    try:
        r = subprocess.run(
            ["python3", "tools/lean_context.py", "--ready"],
            cwd=str(pathlib.Path(__file__).resolve().parent.parent),
            capture_output=True, text=True, timeout=120)
        print("=== КОНТЕКСТ ДОКАЗАННОГО (правило владельца: читать перед дизайном) ===")
        print(r.stdout.strip() or r.stderr.strip())
        print()
        print("Полный список с сигнатурами: python3 tools/lean_context.py --context <ID>")
        print("Проверить, не дублирует ли дизайн теорему: "
              "python3 tools/lean_context.py --check-design <файл>")
        print()
    except (OSError, subprocess.SubprocessError) as e:
        print(f"контекст не прочитан: {e}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id")
    ap.add_argument("--title")
    ap.add_argument("--question")
    ap.add_argument("--theorem", action="append", default=[])
    ap.add_argument("--check")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    print_lean_context()

    if a.selftest is not None:
        return selftest()

    known = proven_declarations()
    print(f"деклараций в laws/: {len(known)}")

    if a.check:
        p = pathlib.Path(a.check)
        doc = json.loads(p.read_text(encoding="utf-8"))
        errs = validate(doc, known)
        if errs:
            print(f"НЕВАЛИДНА: {a.check}")
            for e in errs:
                print(f"  - {e}")
            return 1
        print(f"ОК: {a.check}")
        return 0

    if not a.id:
        ap.print_help()
        return 2

    for t in a.theorem:
        if t not in known:
            print(f"ОШИБКА: теоремы нет в laws/: {t}")
            return 1
        print(f"  опора найдена: {t}")

    skel = {
        "stage": a.id,
        "title": a.title or "",
        "generated_by": "tools/prereg_new.py",
        "spec": {
            "mode": "model",
            "hypothesis": "ЧТО предсказываем — следует из разницы доказанного и добавленного",
            "controls": {"fires": "контроль, где эффект ОБЯЗАН быть",
                         "silent": "контроль, где эффекта быть НЕ должно",
                         "specific": "контроль, что эффект от нужной переменной"},
            "falsification": "если <число> > <порог> ИЛИ <число> < <порог> — опровергнуто",
            "prereg": {
                "question_ref": a.question or "",
                "proved": [{"declaration": t, "claim": "ЧТО доказывает"} for t in a.theorem],
                "assumed_not_proved": ["ЧТО добавляем и не доказываем + откуда"],
                "competing": ["что ещё могло бы дать тот же результат"],
            },
        },
    }
    skel["prereg_sha"] = hashlib.sha256(
        json.dumps(skel, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

    PREREG.mkdir(parents=True, exist_ok=True)
    out = PREREG / f"{a.id}.json"
    out.write_text(json.dumps(skel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"создан скелет: {out.relative_to(REPO)}")
    print(f"  заполни и проверь: python3 tools/prereg_new.py --check {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
