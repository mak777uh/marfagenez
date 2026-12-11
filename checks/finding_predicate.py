#!/usr/bin/env python3
"""checks/finding_predicate.py — у находки обязан быть предикат: что именно проверялось.

## Зачем

Аудит по правилам GRACE 7 (цикл 1228) назвал разрыв: 34 находки с предикатом из 440. Предикат —
это «чем измерено», и без него находка через месяц читается как мнение. Правило ввести легко,
а вот покрытие — нет: 406 старых находок задним числом не переписать, не выдумывая.

## Два правила, и оба проверяемы

1. **Свежие находки (номер >= THRESHOLD) обязаны нести `**Предикат:**`**, и текст предиката — не
   короче MIN_TEXT символов. Порог 2040 выбран по факту: там покрытие 100 %, то есть правило
   ничего не «прощает», а фиксирует уже сделанное и запрещает регресс.
2. **Число находок без предиката — потолок `LIMIT`, и он ходит только вниз.** Больше — красное
   «стало хуже». Меньше — красное «потолок обязан опуститься»: бэкфилл обязан оставить след в
   храповике, иначе его не отличить от разговоров.

Так же устроен `checks/patch_receipts.py` (MISSING_LIMIT): механизм знакомый, второго не заводим.

## Использование

    python3 checks/finding_predicate.py
    python3 checks/finding_predicate.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
FINDINGS = REPO / "docs"
THRESHOLD = 2040
LIMIT = 406  # измерено в цикле 1232: 35 находок с маркером из 443, остальные 408 — до правила
MIN_TEXT = 30
MARK = "**Предикат:**"


def number(path: pathlib.Path) -> int:
    hit = re.search(r"FINDING-(\d+)", path.name)
    return int(hit.group(1)) if hit else -1


def predicate_text(text: str) -> str:
    if MARK not in text:
        return ""
    tail = text.split(MARK, 1)[1]
    return tail.split(chr(10) + chr(10), 1)[0].strip()


def scan(folder: pathlib.Path) -> tuple[list[str], int]:
    bad: list[str] = []
    missing = 0
    for path in sorted(folder.glob("FINDING-*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        n = number(path)
        if MARK not in text:
            missing += 1
            if n >= THRESHOLD:
                bad.append(f"{path.name}: находка {n} без предиката (порог {THRESHOLD})")
            continue
        if n >= THRESHOLD and len(predicate_text(text)) < MIN_TEXT:
            bad.append(f"{path.name}: предикат короче {MIN_TEXT} символов — это не «чем измерено»")
    if missing > LIMIT:
        bad.append(f"находок без предиката {missing} > потолка {LIMIT} — стало хуже")
    if missing < LIMIT:
        bad.append(f"находок без предиката {missing} < потолка {LIMIT} — потолок обязан опуститься до {missing}")
    return bad, missing


def selftest() -> int:
    import tempfile
    long_pred = "**Предикат:** " + "проверено перепрогоном прибора на всех точках сетки и сверено с реестром."
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        def write(name: str, body: str) -> None:
            (root / name).write_text(body + chr(10), encoding="utf-8")
        write("FINDING-2041.md", "# свежая без предиката")
        bad, missing = scan(root)
        if not any("без предиката (порог" in line for line in bad) or missing != 1:
            print("SELFTEST FAIL: свежая находка без предиката не покраснела")
            return 1
        write("FINDING-2041.md", "# свежая с коротким" + chr(10) + "**Предикат:** коротко")
        bad, _ = scan(root)
        if not any("короче" in line for line in bad):
            print("SELFTEST FAIL: короткий предикат не покраснел")
            return 1
        write("FINDING-2041.md", "# свежая" + chr(10) + long_pred)
        bad, missing = scan(root)
        if any("без предиката (порог" in line or "короче" in line for line in bad):
            print("SELFTEST FAIL: правильная находка не принята")
            return 1
        if not any("потолок обязан опуститься" in line for line in bad):
            print("SELFTEST FAIL: потолок не покраснел на улучшении")
            return 1
        write("FINDING-2041.md", "# свежая без предиката")
        for i in range(LIMIT):
            write(f"FINDING-{1000 + i}.md", "# старая без предиката")
        bad, missing = scan(root)
        if missing != LIMIT + 1:
            print(f"SELFTEST FAIL: посчитано {missing} вместо {LIMIT + 1}")
            return 1
        if not any("стало хуже" in line for line in bad):
            print("SELFTEST FAIL: превышение потолка не покраснело")
            return 1
        print("SELFTEST: 5 ok, 0 bad")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    bad, missing = scan(FINDINGS)
    if bad:
        print("FINDING_PREDICATE_RED:")
        for line in bad:
            print(f"  {line}")
        return 1
    total = len(list(FINDINGS.glob("FINDING-*.md")))
    print(f"FINDING_PREDICATE_GREEN: находок {total}, без предиката {missing} (потолок {LIMIT}), порог {THRESHOLD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
