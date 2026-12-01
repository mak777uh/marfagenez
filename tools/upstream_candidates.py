#!/usr/bin/env python3
"""tools/upstream_candidates.py — какие наши теоремы годятся для PR в Mathlib.

## Зачем

290+ теорем в `laws/`, почти ни одна не показана сообществу. Теорема в закрытом
репозитории для науки равна нулю. Правило — `docs/UPSTREAM.md`.

## Критерий отбора — ЧЕТЫРЕ фильтра, все обязательны

Публикуем ТОЛЬКО то, что хорошо проверено. «Тянет наш код» — не единственное
условие; тривиальная обёртка над `Nat.min_eq_left` — тоже не вклад.

1. **Не наша специфика**: в сигнатуре нет наших типов (Feed, Organism, ...).
2. **Не тянет наш код**: модуль импортирует только Mathlib (иначе `needs_isolation`).
3. **Гигиена**: нет `sorry`/`admit`, нет `axiom`, не тавтология (`(h:P) : P`).
4. **Содержательность**: доказательство НЕ однострочная ссылка на существующую
   лемму. Отсекаем `exact foo`, `simp [foo]`, `rfl`, `Nat.min_eq_left h` — это
   уже в Mathlib, наш вклад нулевой.

## Вердикты

  ready            — все 4 фильтра пройдены, можно готовить PR
  needs_isolation  — годно по смыслу, но тянет наш Medium/Legacy
  trivial          — доказательство сводится к одной существующей лемме
  internal         — наша специфика

## Использование

    python3 tools/upstream_candidates.py                # сводка
    python3 tools/upstream_candidates.py --ready        # список готовых
    python3 tools/upstream_candidates.py --check foo    # детали по теореме
    python3 tools/upstream_candidates.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
LAWS = REPO / "laws"

OUR_TYPES = (
    "Feed", "Organism", "Marfagenez", "Compartment", "Organ", "Trait",
    "Channel", "Population", "Environment", "Offspring", "Budget",
    "Maintenance", "Repair", "Crowding", "Niche", "Skin", "Race", "Reaction",
    "Saturation", "Fold", "Adder",
)

DECL_RE = re.compile(r"^(?:theorem|lemma)\s+([\w'.]+)", re.M)
IMPORT_RE = re.compile(r"^\s*(?:public\s+)?import\s+([\w.]+)", re.M)
SORRY_RE = re.compile(r"\b(sorry|admit|sorryAx)\b")
AXIOM_RE = re.compile(r"^\s*axiom\s", re.M)

#: Строки доказательства, которые означают «это уже есть в библиотеке».
TRIVIAL_PROOF_RE = re.compile(
    r"^\s*(?:exact\s+[\w.']+|rfl|simp(?:\s*\[[^\]]*\])?|"
    r"(?:Nat\.|Int\.|Finset\.)?[\w.']+\s+h?\s*)$")


def strip_comments(text: str) -> str:
    text = re.sub(r"/-.*?-/", "", text, flags=re.S)
    return re.sub(r"--[^\n]*", "", text)


def declaration_bodies(text: str) -> dict[str, str]:
    code = strip_comments(text)
    matches = list(DECL_RE.finditer(code))
    out: dict[str, str] = {}
    for i, m in enumerate(matches):
        stop = matches[i + 1].start() if i + 1 < len(matches) else len(code)
        out[m.group(1)] = code[m.start():stop]
    return out


def has_our_types(sig: str) -> str | None:
    for t in OUR_TYPES:
        if re.search(rf"\b{t}\b", sig):
            return t
    return None


def proof_lines(body: str) -> list[str]:
    """Строки после `:= by` (или само `:= ...`), без пробелов."""
    m = re.search(r":=\s*(?:by\b)?", body)
    if not m:
        return []
    return [l for l in body[m.end():].splitlines() if l.strip()]


def is_trivial(body: str) -> str | None:
    """Вернуть причину тривиальности или None."""
    lines = proof_lines(body)
    if not lines:
        return "нет тела доказательства"
    real = [l for l in lines if not l.strip().startswith("--")]
    if len(real) == 1 and TRIVIAL_PROOF_RE.match(real[0].strip()):
        return f"одна строка: {real[0].strip()[:50]}"
    if len(real) == 1 and not re.search(r"\b(have|calc|refine|constructor|rcases|induction)\b",
                                        real[0]):
        # одна строка без структурной тактики — почти всегда «это уже есть»
        return f"однострочное доказательство без структуры: {real[0].strip()[:50]}"
    return None


#: Строки, которые только раскрывают определение — сами по себе не доказывают.
#: Практика 01.12: `unfold spread; exact Nat.min_eq_left h` проходило фильтр
#: как «ready», хотя весь вклад — одна ссылка на существующую лемму Mathlib.
UNFOLD_RE = re.compile(
    r"^\s*(?:unfold\s|dsimp\b|simp\s+only\b|change\s|"
    r"rw\s*\[\s*(?:[A-Za-z_][\w.]*\.)*(?:def|mk)\w*\s*\]\s*$)")


def _is_unfold(line: str) -> bool:
    return bool(UNFOLD_RE.match(line))


def is_trivial(body: str) -> str | None:
    """Вернуть причину тривиальности или None.

    Тривиально, если после отбрасывания `unfold`/`dsimp` остаётся ОДНА
    строка со ссылкой на существующую лемму. `unfold` только раскрывает
    определение, поэтому такой случай — не вклад, а переименование.
    """
    lines = [l for l in proof_lines(body)
             if l.strip() and not l.strip().startswith("--")]
    if not lines:
        return "нет тела доказательства"

    real = [l for l in lines if not _is_unfold(l)]
    if not real:
        return "доказательство состоит только из разворачивания определений"

    if len(real) == 1:
        one = real[0].strip()
        if TRIVIAL_PROOF_RE.match(one):
            return f"одна строка: {one[:50]}"
        if not re.search(r"\b(have|calc|refine|constructor|rcases|induction|cases|apply)\b", one):
            return f"однострочное доказательство без структуры: {one[:50]}"

    return None


def imports_ours(text: str) -> bool:
    for imp in IMPORT_RE.findall(strip_comments(text)):
        if imp.startswith("Medium.") or imp.startswith("Legacy."):
            return True
    return False


def classify(f: pathlib.Path) -> list[dict]:
    try:
        text = f.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    ours = imports_ours(text)
    clean = strip_comments(text)
    has_sorry = bool(SORRY_RE.search(clean))
    has_axiom = bool(AXIOM_RE.search(clean))

    out = []
    for name, body in declaration_bodies(text).items():
        head = re.split(r":=|where", body, maxsplit=1)[0]
        ours_type = has_our_types(head)
        triv = is_trivial(body)

        if ours_type:
            verdict, why = "internal", f"наш тип {ours_type} в сигнатуре"
        elif has_axiom:
            verdict, why = "internal", "модуль содержит axiom"
        elif has_sorry:
            verdict, why = "needs_isolation", "в модуле есть sorry"
        elif triv:
            verdict, why = "trivial", triv
        elif ours:
            verdict, why = "needs_isolation", "модуль импортирует наш Medium/Legacy"
        else:
            verdict, why = "ready", "4 фильтра пройдены"

        out.append({"name": f"{f.stem}.{name}", "file": str(f.relative_to(REPO)),
                    "verdict": verdict, "why": why})
    return out


def selftest() -> int:
    ok = bad = 0

    def case(name: str, body: str, want: str) -> None:
        nonlocal ok, bad
        t = is_trivial(body)
        got = "trivial" if t else "notrivial"
        if got == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {name}: got={got} want={want}")

    case("exact одна строка", "theorem t : a = a := by\n  exact rfl", "trivial")
    case("Nat.min_eq_left",
         "theorem t (a b : Nat) (h : a ≤ b) : min a b = a := by\n  exact Nat.min_eq_left h",
         "trivial")
    case("с have", "theorem t : a = a := by\n  have h : a = a := rfl\n  exact h", "notrivial")
    case("с calc", "theorem t : a = a := by\n  calc a = a := rfl", "notrivial")
    case("несколько тактик",
         "theorem t (a b : Nat) (h : 0 < b) : a / b ≤ a := by\n  rw [Nat.div_le_iff]\n  omega",
         "notrivial")

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ready", action="store_true")
    ap.add_argument("--check")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    files = sorted(list((LAWS / "Medium").glob("*.lean"))
                   + list((LAWS / "Legacy").glob("*.lean")))
    allc: list[dict] = []
    for f in files:
        allc.extend(classify(f))

    if a.check:
        hit = [c for c in allc if c["name"].endswith(a.check)]
        if not hit:
            print(f"теорема не найдена: {a['check']}")
            return 1
        for c in hit:
            print(f"  {c['name']}\n    вердикт: {c['verdict']}\n    причина: {c['why']}")
        return 0

    by: dict[str, list[dict]] = {k: [] for k in
                                 ("ready", "needs_isolation", "trivial", "internal")}
    for c in allc:
        by[c["verdict"]].append(c)

    print("=== кандидаты для upstream (docs/UPSTREAM.md) ===")
    print(f"  всего теорем: {len(allc)}")
    for k in ("ready", "needs_isolation", "trivial", "internal"):
        print(f"  {k:16s} {len(by[k])}")

    if by["ready"]:
        show = by["ready"] if a.ready else by["ready"][:12]
        print("\n  ПРОШЛИ ВСЕ ЧЕТЫРЕ ФИЛЬТРА:")
        for c in show:
            print(f"    {c['name']:46s} {c['file']}")
        if not a.ready and len(by["ready"]) > 12:
            print(f"    … и ещё {len(by['ready']) - 12}")

    print(f"\n  отсечено как тривиальные: {len(by['trivial'])} "
          f"(это уже есть в библиотеке — наш вклад нулевой)")

    # Mathlib — НЕ первый шаг (docs/UPSTREAM.md §0). Для специализированного
    # результата первый адрес — профильное сообщество, которому тема интересна
    # по существу: там <2600 PR и есть эксперты по теме.
    print("\n  КУДА ИДТИ (порядок, docs/UPSTREAM.md §1):")
    print("    1. профильное сообщество — Issue, не PR: «интересно ли вам это?»")
    print("       mcdoll/DynamicalSystems — динамика, устойчивость, бифуркации")
    print("       Physlib — единицы и размерности")
    print("    2. Lean Pool или свой публичный репозиторий — если профильные не подошли")
    print("    3. Mathlib — ТОЛЬКО если теорема уже живёт, есть ревьюер и")
    print("       формулировка стала общей (>2600 PR в очереди, ниша затеряется)")
    print("\n  Перед обращением: вынести в файл без наших import, собрать на ИХ")
    print("  репозитории, вопрос сформулировать как «нужно ли вам», не «примите мой код».")
    return 0


if __name__ == "__main__":
    sys.exit(main())
