#!/usr/bin/env python3
"""checks/finding_lint.py — формулировки FINDING, которые однажды сказали больше, чем измерено.

## Зачем (T-P1-1, слепой класс «подмена контраста» A6)

GATE-RECALL.md фиксирует: конкретный контраст заменён расплывчатым
(«продлевает жизнь; позднее — нет»), и ни один чекер этого не видит —
checks/paper_claims.py читает только docs/PAPER-draft.md.

## Метод — тот же, что в paper_claims.py, и это важно

Первая версия этого файла пыталась судить язык: искать оценочные глаголы
(«лучше», «влияет») без числа рядом. На 371 FINDING она дала 52 находки, потом
20, и большинство были ложными — обычное повествование, а не слабое утверждение.
Определять «расплывчатость» по словам невозможно: «ровное поле лучше» — часть
описания механизма, а не вывод.

Принцип paper_claims, который работает: НЕ оценивать язык, а хранить список
КОНКРЕТНЫХ фраз, которые однажды были слишком сильны, с указанием, что именно
каждая потеряла. Это единственное, что проект может знать о себе достоверно.

Поэтому здесь BANNED — словарь «фраза -> что она прячет -> чем заменить
(какой конкретный контраст она подменила)».

## Использование
    python3 checks/finding_lint.py            # только совпадения
    python3 checks/finding_lint.py --all      # с контекстом
rc=0 чисто, rc=1 найдено.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

# фраза (lowercase) -> (что она прячет, чем заменить)
# Каждая запись — либо реальная подмена из аудита 01.12, либо класс, уже
# поймавший нас один раз. Добавлять ТОЛЬКО с указанием конкретного случая.
BANNED: dict[str, tuple[str, str]] = {
    "продлевает жизнь; позднее — нет": (
        "расплывчатый контраст вместо чисел прогона (класс A6, аудит 01.12)",
        "привести конкретные значения: сколько организмов при каком параметре",
    ),
    "продлевает жизнь; позднее - нет": (
        "то же, с дефисом",
        "привести конкретные значения прогона",
    ),
    "в целом поддержка гипотезы есть": (
        "«в целом» скрывает, где поддержка есть, а где нет (S7Y, Hilde et al.)",
        "указать долю популяций/исследований с поддержкой и с опровержением",
    ),
    "имеет overall support": (
        "англицизм поверх неизмеренного «в целом»",
        "назвать измеренную долю и источник",
    ),
}


def check_file(p: pathlib.Path) -> list[tuple[int, str, str, str]]:
    out = []
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for i, line in enumerate(lines):
        low = line.lower()
        for phrase, (hides, fix) in BANNED.items():
            if phrase in low:
                out.append((i + 1, phrase, hides, fix))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    files = sorted(DOCS.glob("FINDING-*.md"))
    hits = []
    for f in files:
        for ln, phrase, hides, fix in check_file(f):
            hits.append((f, ln, phrase, hides, fix))

    print(f"=== finding_lint: {len(files)} FINDING, {len(BANNED)} запрещённых фраз ===")
    if not hits:
        print("OK: ни одна из известных подмен не вернулась")
        return 0

    for f, ln, phrase, hides, fix in hits:
        print(f"  {f.name}:{ln}")
        print(f"    фраза:  {phrase}")
        print(f"    прячет: {hides}")
        print(f"    замена: {fix}")
    print()
    print(f"ВСЕГО: {len(hits)} совпадений")
    return 1


if __name__ == "__main__":
    sys.exit(main())
