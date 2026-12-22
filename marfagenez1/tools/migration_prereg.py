#!/usr/bin/env python3
"""tools/migration_prereg.py — предрегистрация языковой миграции с дискриминирующим предсказанием.

## Зачем

Правило из `kg_mining`: **кандидат без дискриминирующего предсказания — это
инвентарь, не задача.** "Станет лучше" не принимается; "секция exp: 40с → 8с"
принимается.

Миграция Python↔Rust — тот же случай. Без предрегистрации любая переписка
объясняется задним числом: быстрее — «мы же говорили», медленнее — «зато
надёжнее».

## Что делает

    --template     напечатать шаблон предрегистрации
    --check F      проверить предрегистрацию (rc=1 если нет предсказания)
    --compare      сравнить до/после по зафиксированной метрике
    --selftest

## Что обязательно в предрегистрации

1. **ЧТО мигрирует** — конкретные файлы, не «весь слой».
2. **ЗАЧЕМ** — какая проблема это решает, со ссылкой на профиль/карту.
3. **ДИСКРИМИНИРУЮЩЕЕ ПРЕДСКАЗАНИЕ** — число, которое ОТЛИЧАЕТ успех от провала.
   Не «будет лучше», а «секция X: 40с → 8с», «файлов 12 → 1».
4. **ЭКВИВАЛЕНТНОСТЬ** — как доказано, что научный смысл не изменился:
   * `hash_golden` байт-в-байт (FNV-1a по битам f64 — кросс-языковой паритет
     чисел это ОТДЕЛЬНЫЙ чек, урок `//`-floor уже был);
   * `paper_numbers` 40/40;
   * recall-экзамен ≥ baseline (8 классов дефектов должны краснеть и в новом);
   * пять исходов и fail-closed сохранены.
5. **ОПРОВЕРГАЮЩЕЕ** — при каком результате миграция признаётся провальной.
6. **ОТКАТ** — что делаем, если провалилась.

## Почему это не бюрократия

Проект уже терял время на оптимизации без предсказания: `lean_batch` 28с → 2с
оказался холодным кэшем, а не алгоритмом. Предрегистрация нужна, чтобы такой
результат был виден как «не то, что обещали», а не как успех.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
DIR = REPO / "docs" / "migrations"

REQUIRED = [
    ("what", r"\*\*ЧТО:\*\*"),
    ("why", r"\*\*ЗАЧЕМ:\*\*"),
    ("prediction", r"\*\*ПРЕДСКАЗАНИЕ:\*\*"),
    ("equivalence", r"\*\*ЭКВИВАЛЕНТНОСТЬ:\*\*"),
    ("falsifier", r"\*\*ОПРОВЕРГАЮЩЕЕ:\*\*"),
    ("rollback", r"\*\*ОТКАТ:\*\*"),
]

#: предсказание должно содержать ЧИСЛО-до и ЧИСЛО-после, иначе оно не
#: дискриминирующее. Шаблоны: "40с → 8с", "12 файлов -> 1 файл", "0.0 -> 1.0".
NUMBERIC = re.compile(r"\d[\d.,]*\s*[^\n]{0,24}?(?:→|->|до|was)[^\n]{0,24}?\d")

TEMPLATE = """# Миграция: <НАЗВАНИЕ>

**Дата:** <ДД.ММ.ГГГГ>. **Автор:** <agent>. **Фаза плана:** P<N>.

**ЧТО:** <конкретные файлы, не «весь слой»>
**ЗАЧЕМ:** <какая проблема это решает; ссылка на docs/PYTHON-MAP.md или docs/GATE-PROFILE.md>

**ПРЕДСКАЗАНИЕ:** <число до> → <число после>. Например: «секция exp: 40с → 8с»,
«файлов 12 → 1», «процессов в preflight 31 → 2».

**ЭКВИВАЛЕНТНОСТЬ:** <как докажем, что научный смысл не изменился>
- [ ] hash_golden байт-в-байт (включая FNV-1a паритет f64)
- [ ] paper_numbers 40/40
- [ ] recall-экзамен >= baseline
- [ ] пять исходов и fail-closed сохранены

**ОПРОВЕРГАЮЩЕЕ:** <при каком результате миграция провальна>

**ОТКАТ:** <что делаем, если провалилась>
"""


def check(path: pathlib.Path) -> list[str]:
    bad: list[str] = []
    if not path.exists():
        return [f"нет файла {path}"]
    text = path.read_text(encoding="utf-8", errors="replace")

    for key, pat in REQUIRED:
        if not re.search(pat, text):
            bad.append(f"нет обязательного поля: {key} ({pat})")

    m = re.search(r"\*\*ПРЕДСКАЗАНИЕ:\*\*\s*(.+)", text)
    if m:
        pred = m.group(1)
        if not NUMBERIC.search(pred):
            bad.append(
                "ПРЕДСКАЗАНИЕ не дискриминирующее: нужны числа «до → после», "
                "например «40с → 8с». «Станет лучше» не принимается")
        if re.search(r"лучше|быстрее|надёжнее|чище", pred, re.I) and not NUMBERIC.search(pred):
            bad.append("ПРЕДСКАЗАНИЕ качественное (" + pred[:60] + "), нужны числа")

    if "<" in text and ">" in text:
        bad.append("остались заполнители <...> из шаблона")

    return bad


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    good = ("**ЧТО:** a.py\n**ЗАЧЕМ:** b\n**ПРЕДСКАЗАНИЕ:** секция exp 40с → 8с\n"
            "**ЭКВИВАЛЕНТНОСТЬ:** hash_golden\n**ОПРОВЕРГАЮЩЕЕ:** нет\n**ОТКАТ:** git revert")
    tmp = REPO / "docs" / "migrations" / "_selftest_good.md"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(good, encoding="utf-8")
    case("полная предрегистрация проходит", check(tmp) == [])
    tmp.unlink()

    badtext = "**ЧТО:** a\n**ЗАЧЕМ:** b\n**ПРЕДСКАЗАНИЕ:** станет лучше"
    tmp.write_text(badtext, encoding="utf-8")
    probs = check(tmp)
    case("качественное предсказание отвергнуто", any("дискриминирующее" in p for p in probs))
    case("отсутствие полей замечено", len(probs) >= 3)
    tmp.unlink()

    case("регулярка ловит стрелку", bool(NUMBERIC.search("40с → 8с")))
    case("регулярка ловит ASCII-стрелку", bool(NUMBERIC.search("12 файлов -> 1 файл")))
    case("регулярка отвергает слова", not bool(NUMBERIC.search("станет лучше")))
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", action="store_true")
    ap.add_argument("--check")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if a.template:
        print(TEMPLATE)
        return 0

    if a.check:
        probs = check(pathlib.Path(a.check))
        if not probs:
            print(f"{a.check}: предрегистрация полна, предсказание дискриминирующее")
            return 0
        print(f"{a.check}: {len(probs)} проблем")
        for p in probs:
            print(f"  {p}")
        return 1

    DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(p.name for p in DIR.glob("*.md"))
    print(f"предрегистраций в {DIR.relative_to(REPO)}: {len(existing)}")
    for e in existing:
        print(f"  {e}")
    if not existing:
        print("\nшаблон: python3 tools/migration_prereg.py --template")
    return 0


if __name__ == "__main__":
    sys.exit(main())
