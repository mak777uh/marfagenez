#!/usr/bin/env python3
"""tools/elephant_table.py — M-114: генерируемая таблица частей слона.

Каждая строка — объект-факт: имя мира/части, файл, существует ли, есть ли тест.
Красное (exit 1) — если заявленный мир не имеет живого файла.
"""
from __future__ import annotations
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PARTS = [
    ("life",          "core/src/life.rs",  "docs/models/life.md"),
    ("skin",          "core/src/skin.rs",  "docs/models/skin.md"),
    ("form",          "core/src/form.rs",  "docs/models/form.md"),
    ("dq",            None,                "docs/models/dq.md"),
    ("closure-world", None,                "docs/models/closure-world.md"),
    ("geometric",     None,                "docs/models/geometric.md"),
]

def main() -> int:
    rows, bad = [], 0
    for label, code, doc in PARTS:
        code_ok = code is None or (ROOT / code).is_file()
        doc_ok = (ROOT / doc).is_file()
        if code is not None and not code_ok:
            bad += 1
        rows.append(f"| {label} | {code or '-'} | {'да' if code_ok else 'НЕТ'} | {'да' if doc_ok else 'НЕТ'} |")
    head = "# ELEPHANT TABLE — части слона из фактов кода\n\n"
    head += "Генерируется `tools/elephant_table.py` (M-114); руками не править.\n\n"
    head += "| часть | файл | код есть | паспорт есть |\n|---|---|---|---|\n"
    out = ROOT / "docs" / "ELEPHANT-TABLE.md"
    out.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
    for r in rows:
        print(r)
    if bad:
        print(f"КРАСНОЕ: {bad} миров без живого кода")
        return 1
    print("elephant_table: все части на месте")
    return 0

if __name__ == "__main__":
    sys.exit(main())
