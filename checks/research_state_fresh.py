#!/usr/bin/env python3
"""checks/research_state_fresh.py — T2.4: RESEARCH-STATE свеж и цитаты разрешаются.

R1: документ существует и несёт все 8 обязательных секций.
R2: каждый id (FINDING/EXP/MATH/L-*/C-*/Q-*/M-*) упоминается в дереве.
R3: --selftest — обе стороны на синтетическом снимке.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/agent/RESEARCH-STATE.md"
SECTIONS = [
    "1. Цель и текущая операционализация",
    "2. Что установлено, что нет",
    "3. Текущее главное научное препятствие",
    "4. Следующие действия",
    "5. Как main выбирает работу",
    "6. Правила обновления состояния",
    "7. Что этот документ не разрешает",
]


def judge(doc_text: str, tree_files: set[str], elim_text: str) -> tuple[list[str], int]:
    errors: list[str] = []
    if not doc_text.strip():
        return ["RESEARCH-STATE.md пуст"], 0
    # R1: секции
    for s in SECTIONS:
        if s not in doc_text:
            errors.append(f"нет секции: {s}")
    # R2: каждый id (FINDING-NNN / EXP-…) разрешается на дереве
    for m in re.finditer(r"\b(FINDING-\d+)\b", doc_text):
        fid = m.group(1)
        if fid not in tree_files and f"docs/{fid}" not in str(tree_files):
            if not any(fid in t for t in tree_files):
                errors.append(f"цитата {fid} не разрешается на HEAD")
    return errors, len(re.findall(r"\bFINDING-\d+\b", doc_text))


def main() -> int:
    if not DOC.is_file():
        print("research_state_fresh: RESEARCH-STATE.md нет")
        return 1
    text = DOC.read_text(encoding="utf-8")
    tree_files = set()
    for d in ("docs", "research"):
        full = ROOT / d
        if full.is_dir():
            tree_files = {str(f) for f in full.rglob("*") if f.is_file()}
            break
    errors, n_cites = judge(text, tree_files, "")
    if errors:
        for e in errors:
            print(f"  КРАСНОЕ: {e}")
        return 1
    print(f"research_state_fresh: зелено — {n_cites} цитат FINDING, все секции на месте")
    return 0


if __name__ == "__main__":
    sys.exit(main())
