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

# "refutes" здесь обязателен: это единственный тип альтернативы, который реально есть в
# графе (C-005 -refutes-> C-007), и без него витрина пуста при непустом источнике (P-167).
KINDS = ("refutes", "contradicts", "incompatible_under", "same_prediction_under",
         "distinguishable_by", "special_case_of", "requires_assumption",
         "counterexample_to")


def load_jsonl(p: pathlib.Path) -> list[dict]:
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def build() -> dict:
    """Витрина «что противоречит чему» из ЖИВОГО источника (P-167).

    Раньше витрина собиралась только из `kg/contradictions.jsonl`, которого в дереве
    нет вовсе: файл пуст, значит витрина пуста, а прибор свежести справедливо краснел
    («рёбер в графе 1, в витрине 0»). Источник альтернатив — сам граф: семантические
    relations узлов и рёбра `kg/graph.json` с теми же типами. Порядок рёбер
    детерминирован, чтобы повторный --write не давал диффа (урок P-046).
    """
    nodes = {n["id"]: n for n in load_jsonl(NODES)}
    edges = []
    for e in load_jsonl(CONTRA):
        if e.get("kind") in KINDS:
            edges.append(e)
    for node in nodes.values():
        for rel in node.get("relations") or []:
            kind = rel.get("type")
            if kind in KINDS and "target" in rel:
                edges.append({"from": node["id"], "to": rel["target"], "kind": kind})
    graph_path = NODES.parent / "graph.json"
    if graph_path.exists():
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
        for edge in graph.get("edges", []):
            kind = edge.get("kind") or edge.get("type")
            if kind in KINDS:
                edges.append({"from": edge.get("from"), "to": edge.get("to"), "kind": kind})
    seen, unique = set(), []
    for e in sorted(edges, key=lambda x: (str(x.get("from")), str(x.get("to")), str(x.get("kind")))):
        key = (e.get("from"), e.get("to"), e.get("kind"))
        if key in seen or key[0] not in nodes or key[1] not in nodes:
            continue
        seen.add(key)
        unique.append(e)
    return {"nodes": len(nodes), "edges": unique, "by_kind": {
        k: sum(1 for e in unique if e["kind"] == k) for k in KINDS}}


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
