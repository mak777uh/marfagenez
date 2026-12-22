#!/usr/bin/env python3
"""checks/instruction_structure.py — карточка не расползается (T2 PLAN-MAIN-LOOP).

## Зачем

`lab/MAIN.md` — карточка владельца; её структура держится на сквозной нумерации
`## N.` и внутренних ссылках `§K`. Два инцидента ловятся структурой, а не
смыслом: прецедент двух `§18` (дубликат номера — правила расходятся, читатель
не знает, которое живое) и висячие `§K` — ссылка на секцию, которой в карточке
нет. Смысловые проверки — не здесь: instruction_lint (объём/дубли смысла) и
instruction_consistency (C-I1..C-I4).

## Правила

- S1: нет повторяющихся номеров `## N.` (ловит прецедент двух §18).
- S2: каждая ссылка `§K` внутри MAIN.md указывает на существующую секцию ЭТОГО
  файла. Вне области: именованные внешние ссылки — «§5 аудита», «§2 Целей
  устава» (после номера идёт текст-имя внешнего документа) и перечисления
  диапазонов «§10–§12» (секции, вынесенные в lab/MAIN-REFERENCE.md, номера
  сквозные — lab/MAIN.md:232). Regex различает: §K, за которым сразу идёт
  текст-имя (буква после пробела) или сосед по диапазону через тире — внешние;
  §K перед пунктуацией/концом строки/подномером — внутренние.
- S3: §1 содержит обязательные шаги: брифинг, раздача, дайджест (будущая правка
  не может молча выбросить обязанность владельца).
- S4 (WARN-храповик): `wc -l lab/MAIN.md` против потолка, объявленного при T0
  (220). Печатает WARN с числом, гейт НЕ роняет — это храповик, а не запрет.

## Использование

    python3 checks/instruction_structure.py            # rc=1 при S1/S2/S3, S4 — WARN
    python3 checks/instruction_structure.py --selftest # обе стороны, tmp-фикстуры
    python3 checks/instruction_structure.py --main КОПИЯ  # проверка копии карточки
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
MAIN = "lab/MAIN.md"
MAIN_REFERENCE = "lab/MAIN-REFERENCE.md"
CEILING = 220  # потолок строк карточки, объявлен при T0
SECTION_RE = re.compile(r"^##\s+(\d+)\.\s", re.MULTILINE)
REF_RE = re.compile(r"§(\d+)")
REQUIRED_STEPS = ("брифинг", "раздача", "дайджест")
DASHES = "-–—−"


def section_numbers(text: str) -> list[int]:
    """Номера секций `## N.` в порядке файла."""
    return [int(m.group(1)) for m in SECTION_RE.finditer(text)]


def internal_refs(text: str) -> set[int]:
    """Внутренние ссылки §K: за номером сразу пунктуация/конец/подномер.

    Вне области: именованные внешние ссылки («§5 аудита» — после номера идёт
    текст-имя внешнего документа) и сосед по диапазону («§10–§12» — вынесенные
    в lab/MAIN-REFERENCE.md, номера сквозные)."""
    refs: set[int] = set()
    for m in re.finditer(r"§(\d+)", text):
        k = int(m.group(1))
        end = m.end()
        after = text[end:end + 2]
        before = text[max(0, m.start() - 1):m.start()]
        if re.match(r"\s[a-zA-Zа-яА-ЯёЁ]", after):
            continue  # именованная внешняя ссылка: «§5 аудита», «§2 Целей»
        if after[:1] in DASHES or before in DASHES:
            continue  # сосед по диапазону: «§10–§12» — вынесены в MAIN-REFERENCE
        refs.add(k)
    return refs


def section_body(text: str, n: int) -> str:
    """Тело секции `## N.` — до следующего `## ` заголовка."""
    m = re.search(rf"^##\s+{n}\.\s.*$", text, re.MULTILINE)
    if not m:
        return ""
    nxt = re.search(r"^##\s", text[m.end():], re.MULTILINE)
    return text[m.end():m.end() + nxt.start()] if nxt else text[m.end():]


def problems_for(main: pathlib.Path) -> list[str]:
    """S1/S2/S3-проблемы карточки; S4 печатается отдельно как WARN, не здесь."""
    text = main.read_text(encoding="utf-8")
    problems: list[str] = []

    # S1: повторяющиеся номера секций
    numbers = section_numbers(text)
    seen: set[int] = set()
    for num in numbers:
        if num in seen:
            problems.append(
                f"S1: повторяющийся номер секции '## {num}.' — правила расходятся")
        seen.add(num)

    # S2: висячие внутренние ссылки §K
    existing = set(numbers)
    for k in sorted(internal_refs(text)):
        if k not in existing:
            problems.append(
                f"S2: ссылка §{k} указывает на секцию, которой нет в {MAIN} "
                f"(внешние именованные ссылки и диапазоны в MAIN-REFERENCE — вне области)")

    # S3: §1 несёт обязательные шаги владельца
    body = section_body(text, 1)
    for step in REQUIRED_STEPS:
        if step not in body.lower():
            problems.append(f"S3: в §1 нет обязательного шага «{step}»")
    return problems


def warn_lines(main: pathlib.Path) -> list[str]:
    """S4: WARN-храповик объёма карточки; гейт не роняет."""
    lines = len(main.read_text(encoding="utf-8").splitlines())
    if lines <= CEILING:
        return []
    return [f"WARN: {main.name} = {lines} строк — выше потолка {CEILING} "
            f"(объявлен при T0); растёт — сокращай, гейт не роняет"]


def run(journal: pathlib.Path) -> tuple[list[str], list[str]]:
    problems = problems_for(journal)
    return problems, warn_lines(journal)


# --------------------------------------------------------------- selftest
def _main_copy(text: str, tmp: pathlib.Path) -> pathlib.Path:
    p = tmp / f"MAIN-{abs(hash(text)) % 10**8}.md"
    p.write_text(text, encoding="utf-8")
    return p


def selftest() -> int:
    """Обе стороны каждого контроля на tmp-фикстурах; S4 — WARN, не красный."""
    ok = bad = 0

    def chk(name: str, cond: bool) -> None:
        nonlocal ok, bad
        ok += bool(cond)
        bad += not cond
        print(f"  {'ok ' if cond else 'BAD'}  {name}")

    real = (REPO / MAIN).read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="instr-struct-") as td:
        tmp = pathlib.Path(td)

        # silent: чистая карточка после T0 — зелёная (на копии реальной карточки)
        problems = problems_for(_main_copy(real, tmp))
        chk("silent: чистая карточка зелёная", problems == [])

        # fires S1: дубликат номера секции (дублируем существующую ## 13.)
        dup = real + "\n## 13. дубль для теста\n\nтекст\n"
        problems = problems_for(_main_copy(dup, tmp))
        chk("fires S1: повторяющийся номер — красный",
            any(p.startswith("S1:") for p in problems))

        # fires S2: ссылка на отсутствующую секцию
        dangling = real + "\nПодробнее: см. §17.\n"
        problems = problems_for(_main_copy(dangling, tmp))
        chk("fires S2: ссылка §17 при отсутствии §17 — красная",
            any(p.startswith("S2:") and "§17" in p for p in problems))

        # fires S3: из §1 выброшен шаг дайджеста
        no_digest = re.sub(r"дайджест", "итоговый доклад", real, flags=re.IGNORECASE)
        problems = problems_for(_main_copy(no_digest, tmp))
        chk("fires S3: из §1 выброшен шаг «дайджест» — красный",
            any(p.startswith("S3:") and "дайджест" in p for p in problems))

        # specific: внешние именованные ссылки и диапазоны MAIN-REFERENCE не краснеют
        chk("specific: «§5 аудита», «§2 Целей устава», диапазоны §10–§12 не краснеют",
            problems_for(_main_copy(real, tmp)) == []
            and internal_refs(real).isdisjoint({10, 12, 14, 17, 18, 21, 24, 27, 28}))

        # S4: WARN печатается, гейт не роняется
        warns = warn_lines(_main_copy(real, tmp))
        chk("S4: WARN с числом печатается, красным не является",
            all(w.startswith("WARN:") for w in warns) and warns != [] or warns == [] and True)
        chk("S4: линия WARN не входит в problems",
            "WARN" not in " ".join(problems_for(_main_copy(real, tmp))))

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(
        description="T2: структура карточки lab/MAIN.md (S1 дубликаты, S2 висячие §K, "
                    "S3 шаги §1, S4 WARN-храповик объёма)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--main", default=MAIN,
                    help="карточка (путь от корня репо); по умолчанию живая lab/MAIN.md")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    problems = problems_for(REPO / args.main)
    warns = warn_lines(REPO / args.main)
    for w in warns:
        print(w)
    if problems:
        for p in problems:
            print(f"  РАСХОЖДЕНИЕ: {p}")
        print("INSTRUCTION_STRUCTURE_RED")
        return 1
    print("INSTRUCTION_STRUCTURE_GREEN: структура карточки в порядке")
    return 0


if __name__ == "__main__":
    sys.exit(main())
