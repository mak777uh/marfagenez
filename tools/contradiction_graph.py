"""tools/contradiction_graph.py — граф научных альтернатив (аудит A `3.4).

KG почти двудольный «прогон↔свидетельство»: 12 семантических рёбер на 1212
узлов. Этот инструмент строит отдельный слой «что противоречит чему» из
имеющихся relation-полей и явного файла `kg/contradictions.jsonl`.

    python3 tools/contradiction_graph.py            # отчёт
    python3 tools/contradiction_graph.py --write    # kg/contradictions.graph.json
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NODES = ROOT / "kg" / "nodes.jsonl"
CONTRA = ROOT / "kg" / "contradictions.jsonl"
OUT = ROOT / "kg" / "contradictions.graph.json"

KINDS = ("contradicts", "incompatible_under", "same_prediction_under",
         "distinguishable_by", "special_case_of", "requires_assumption",
         "counterexample_to")


def load_jsonl(p: pathlib.Path) -> list[dict]:
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def build() -> dict:
    nodes = {n["id"]: n for n in load_jsonl(NODES)}
    edges = []
    for e in load_jsonl(CONTRA):
        if e.get("kind") not in KINDS:
            continue
        if e.get("from") not in nodes or e.get("to") not in nodes:
            continue
        edges.append(e)
    return {"nodes": len(nodes), "edges": edges, "by_kind": {
        k: sum(1 for e in edges if e["kind"] == k) for k in KINDS}}


def main(argv: list[str]) -> int:
    g = build()
    if "--write" in argv:
        OUT.write_text(json.dumps(g, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("записано: " + str(OUT))
        return 0
    print("узлов:", g["nodes"], "| рёбер:", len(g["edges"]))
    for k, v in g["by_kind"].items():
        if v:
            print("  ", k, v)
    if not g["edges"]:
        print("граф альтернатив пуст: ни одного contradicts/distinguishable_by")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
