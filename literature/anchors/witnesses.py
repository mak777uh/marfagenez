"""Свидетели чисел для literature/anchors/CW-anchors.md.

Правило проекта: каждое число в документе имеет команду-свидетеля. Здесь все
числа считаются из файлов репозитория, а не пишутся по памяти, поэтому
документ нельзя «поправить» без того, чтобы этот вывод разошёлся с текстом.

Usage:
    python3 literature/anchors/witnesses.py
"""

from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
DESIGNS = ("docs/designs/EXP-CWLIN-F1.json", "docs/designs/EXP-CWREP-F1.json")
ATOMS = ROOT / "literature" / "map" / "atoms.jsonl"
ART = ROOT / "literature" / "anchors" / "CW-anchors.json"


def main() -> int:
    art = json.loads(ART.read_text(encoding="utf-8"))

    print("W1 записей literature_refs по дизайнам:")
    total = 0
    for rel in DESIGNS:
        refs = json.loads((ROOT / rel).read_text(encoding="utf-8"))["context"]["literature_refs"]
        total += len(refs)
        print("   " + rel + ": " + str(len(refs)))
    print("   всего: " + str(total))

    entries = [a for a in art["anchors"] if a.get("design_ref_index") is not None]
    print("W2 записей дизайнов в артефакте: " + str(len(entries)))
    for state in ("verified", "unresolved", "misattributed", "not_a_reference"):
        n = sum(1 for a in entries if a.get("quote_status") == state)
        print("   quote_status=" + state + ": " + str(n))

    lines = [ln for ln in ATOMS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    print("W3 атомов в литературной карте: " + str(len(lines)))
    pat = re.compile(r"rosen|\(m,\s*r\)|mr_systems|MR-system", re.I)
    ros = sum(1 for ln in lines if pat.search(ln))
    print("W4 атомов про Rosen/(M,R): " + str(ros))
    print("W5 работ в списке repair cascades и (M,R): " + str(len(art["repair_cascade_and_MR"])))
    print("W6 кандидатов на замену записи CWREP: " + str(len(art["cwrep_replacement_candidates"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
