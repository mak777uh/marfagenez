#!/usr/bin/env python3
"""checks/finding_features.py — структурное прилагательное в заголовке FINDING обязано
отображаться в ВЫЧИСЛЕННЫЙ предикат, иначе находка помечается `void`.

Задача `CODE-2026-0016`, часть 3; запись — `P-116`; разбор —
`docs/audit/2026-12-04-PAYMENT-ORDER-REVIEW.md` §7.

## Зачем

Линия называлась «замкнутый круговорот», а в `Flow` предиката замкнутости нет:
заголовок обещает свойство, которого никто не считал. Это тот же класс, что
`P-064` (приёмка опиралась на `git status --porcelain`) и `P-114` (сетка в
одной ветви): слово в документе выглядит как свидетельство, хотя за ним нет
прибора.

## Правило

Заголовок (`# FINDING-NNN …`) несёт структурное прилагательное из словаря
`ADJECTIVES` — `замкнут*`, `устойчив*`, `самоподдержива*`, `возникающ*`,
`emerging`, `self-sustaining`, `stable`, `closed` — тогда в теле файла обязана
быть строка-носитель предиката:

    **Предикат:** python3 checks/<что-то>.py      (команда, которая считает)
    **Предикат:** results/<id>/<файл>.json        (машинная запись прогона)
    **Предикат:** <формула с числами и знаком>    (например `Π a ≥ Π d`)

Носителя нет — находка помечается **void**: это НЕ подтверждение и НЕ
опровержение, а «свойство не вычислено». Заголовок без прилагательного прибор
не трогает: он не судья прозы.

## Долг и его границы (образец `checks/finding_artifacts.py`)

Исторические записи (дата `**Дата:**` раньше `CUTOFF`) печатаются ЧИСЛОМ и гейт
не красят: это долг, а не регресс. Красит только рост:

  * ровно `DEBT_LIMIT` → зелёное, число напечатано;
  * больше `DEBT_LIMIT` → красное: это НОВЫЙ заголовок без предиката;
  * меньше `DEBT_LIMIT` → зелёное с напоминанием опустить границу, иначе
    граница узаконит будущий долг.

`--strict` красит и долг (для разовой уборки).

## Использование

    python3 checks/finding_features.py
    python3 checks/finding_features.py --selftest
    python3 checks/finding_features.py --strict
    python3 checks/finding_features.py --json

Код возврата: 0 — новых void нет и долг не вырос; 1 — есть.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

#: С какого числа заголовок считается НОВЫМ. Дата публикации задачи
#: `CODE-2026-0016`; всё, что написано раньше, — исторический долг.
CUTOFF = "2026-12-04"

#: Измеренный долг. Ровно столько исторических заголовков несут структурное
#: прилагательное без вычисленного предиката. Число держится в обе стороны:
#: вырос — красное, упал без понижения границы — напоминание.
DEBT_LIMIT = 6

#: Структурные прилагательные: слово обещает свойство, значит нужен предикат.
ADJECTIVES = (
    "замкнут",
    "устойчив",
    "самоподдержива",
    "возникающ",
    "emerging",
    "self-sustaining",
    "self sustaining",
    "stable",
    "closed",
)

#: Строка-носитель предиката.
PREDICATE_RE = re.compile(r"^\s*(?:\*\*)?\s*Предикат\s*:\s*(?:\*\*)?\s*(.+)$",
                          re.IGNORECASE | re.MULTILINE)
TITLE_RE = re.compile(r"^#\s+(FINDING-\d+[^\n]*)", re.MULTILINE)
DATE_RE = re.compile(r"\*\*Дата:\*\*\s*(\d{4}-\d{2}-\d{2})")

#: Что считается вычисленным предикатом: команда, машинная запись или формула.
COMPUTED = (
    re.compile(r"(python3|cargo\s+test|bash|\bchecks/|tools/|\.sh\b)"),
    re.compile(r"results/[\w./-]+"),
    re.compile(r"[≥≤<>]=?|="),
)


def has_predicate(body: str) -> tuple[bool, str]:
    """Есть ли в теле строка-носитель и считает ли она что-нибудь."""
    match = PREDICATE_RE.search(body)
    if not match:
        return False, "строки `**Предикат:**` нет"
    carrier = match.group(1).strip()
    for pattern in COMPUTED:
        if pattern.search(carrier):
            return True, carrier
    return False, f"носитель не вычисляет: {carrier[:60]}"


def finding_date(body: str) -> str | None:
    match = DATE_RE.search(body)
    return match.group(1) if match else None


def scan_file(path: pathlib.Path) -> dict | None:
    text = path.read_text(encoding="utf-8", errors="replace")
    title = TITLE_RE.search(text)
    if not title:
        return None
    line = title.group(1)
    lowered = line.lower()
    hits = [a for a in ADJECTIVES if a in lowered]
    if not hits:
        return None
    ok, detail = has_predicate(text)
    date = finding_date(text)
    historical = (date is not None and date < CUTOFF)
    return {
        "file": str(path.relative_to(DOCS)) if str(path).startswith(str(DOCS)) else path.name,
        "id": line.split()[0],
        "title": line,
        "adjectives": hits,
        "date": date,
        "predicate": ok,
        "detail": detail,
        "historical": historical and not ok,
        "void": (not ok) and not historical,
    }


def scan(root: pathlib.Path | None = None) -> list[dict]:
    docs = root or DOCS
    rows = []
    for path in sorted(docs.glob("FINDING-*.md")):
        row = scan_file(path)
        if row is not None:
            rows.append(row)
    return rows


def report(rows: list[dict], total_findings: int, strict: bool) -> int:
    ok = [r for r in rows if r["predicate"]]
    debt = [r for r in rows if r["historical"]]
    voids = [r for r in rows if r["void"]]
    print()
    print("=== finding_features: прилагательное в заголовке обязано иметь предикат "
          "(CODE-2026-0016, часть 3) ===")
    print(f"  FINDING просмотрено: {total_findings}")
    print(f"  заголовков со структурным прилагательным: {len(rows)}")
    print(f"  с вычисленным предикатом: {len(ok)}")
    print(f"  исторический долг (дата < {CUTOFF}): {len(debt)}  [граница {DEBT_LIMIT}]")
    print(f"  void (новый заголовок без предиката): {len(voids)}")
    for row in sorted(voids, key=lambda r: r["file"]):
        print(f"    VOID {row['file']} — {', '.join(row['adjectives'])}; {row['detail']}")
    for row in sorted(debt, key=lambda r: r["file"])[:5]:
        print(f"    долг {row['file']} ({row['date']}) — {', '.join(row['adjectives'])}")
    if len(debt) > 5:
        print(f"    … и ещё {len(debt) - 5} исторических")

    red = 0
    if voids:
        red += len(voids)
        print(f"\n  RED: {len(voids)} новых заголовков обещают свойство без предиката")
    if len(debt) > DEBT_LIMIT:
        red += 1
        print(f"\n  RED: долг вырос {len(debt)} > {DEBT_LIMIT} — новый заголовок без предиката")
    if len(debt) < DEBT_LIMIT:
        print(f"\n  напоминание: долг упал {len(debt)} < {DEBT_LIMIT} — опусти DEBT_LIMIT")
    if strict and debt:
        red += 1
        print(f"  RED (--strict): долг {len(debt)} красится по требованию")
    if red:
        print(f"\nFINDING_FEATURES_RED: причин {red}")
        return 1
    print("\nFINDING_FEATURES_OK: прилагательное отображается в предикат, "
          "исторический долг напечатан числом и гейт не красит")
    return 0


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------

def _finding(date: str, title: str, body: str = "") -> str:
    return f"# {title}\n\n**Дата:** {date}. **Статус:** `passed`.\n\n{body}\n"


def selftest() -> int:
    import tempfile

    ok = bad = 0

    def check(name, condition, detail=""):
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  проба ok — {name}" + (f"\n         {detail}" if detail else ""))
        else:
            bad += 1
            print(f"  ПРОВАЛ — {name}" + (f"\n         {detail}" if detail else ""))

    with tempfile.TemporaryDirectory() as td:
        docs = pathlib.Path(td)
        (docs / "FINDING-900.md").write_text(
            _finding("2026-12-05", "FINDING-900. Петля **замкнута**, и это конец"),
            encoding="utf-8")
        (docs / "FINDING-901.md").write_text(
            _finding("2026-12-05", "FINDING-901. Замкнутый круговорот",
                     "**Предикат:** python3 checks/closure_algebra.py --closure"),
            encoding="utf-8")
        (docs / "FINDING-902.md").write_text(
            _finding("2026-11-01", "FINDING-902. Устойчивый режим был найден раньше"),
            encoding="utf-8")
        (docs / "FINDING-903.md").write_text(
            _finding("2026-12-05", "FINDING-903. Память окупается в 13 % сред",
                     "Устойчивость тут обсуждается в тексте, но не в заголовке."),
            encoding="utf-8")
        (docs / "FINDING-904.md").write_text(
            _finding("2026-12-05", "FINDING-904. Возникающий порядок",
                     "**Предикат:** порядок"), encoding="utf-8")

        rows = scan(docs)
        by_id = {r["id"]: r for r in rows}
        check("заголовок без предиката -> void",
              "FINDING-900." in by_id and by_id["FINDING-900."]["void"],
              by_id.get("FINDING-900.", {}).get("detail", "не найден"))
        check("заголовок с командой -> не void",
              by_id["FINDING-901."]["predicate"] and not by_id["FINDING-901."]["void"],
              by_id["FINDING-901."]["detail"])
        check("прилагательное только в тексте -> не трогаем",
              "FINDING-903." not in by_id,
              f"заголовков в отчёте {sorted(by_id)}")
        check("носитель без вычисления -> void",
              by_id["FINDING-904."]["void"],
              by_id["FINDING-904."]["detail"])
        check("историческая запись -> долг, не void",
              by_id["FINDING-902."]["historical"] and not by_id["FINDING-902."]["void"],
              f"дата {by_id['FINDING-902.']['date']}")

        # гейт: исторический долг печатается числом и НЕ красит
        verdict = report(rows, total_findings=5, strict=False)
        check("исторический долг не красит, новый void красит", verdict == 1,
              "rc=1 ожидался из-за FINDING-900/904")

        only_debt = [r for r in rows if r["historical"]]
        saved = globals()["DEBT_LIMIT"]
        globals()["DEBT_LIMIT"] = len(only_debt)
        verdict = report(only_debt, total_findings=5, strict=False)
        globals()["DEBT_LIMIT"] = saved
        check("только долг на своей границе -> зелёное", verdict == 0,
              f"долг {len(only_debt)}")

    print(f"\n  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--strict", action="store_true", help="красить и исторический долг")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    rows = scan()
    total = len(list(DOCS.glob("FINDING-*.md")))
    if args.json:
        print(json.dumps({"limit": DEBT_LIMIT, "cutoff": CUTOFF, "rows": rows},
                         ensure_ascii=False, indent=2))
        return 0 if not any(r["void"] for r in rows) and \
            sum(1 for r in rows if r["historical"]) <= DEBT_LIMIT else 1
    return report(rows, total, args.strict)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
