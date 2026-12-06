"""Витрина графа обязана совпадать с узлами: kg/graph.json — не второй источник правды.

Зачем прибор. `kg/migrate.py` пишет связи в `kg/nodes.jsonl`, а витрину
`kg/graph.json` собирает `kg/kg.py build`. Пока тип связи `evidenced_by`, который
сам migrate и пишет, не был объявлен в `kg.py`, сборка отказывалась работать — и
витрина молча отстала: 1309 узлов и 966 рёбер против 1312 и 992 в узлах. Гейт
этого не видел, потому что счётчик рёбер читал **ту же витрину**, которую надо
было проверять: проверка мерила себя.

Правила (обе стороны):

  F1  множество id в витрине равно множеству id в узлах; названы и пропавшие
      в витрине, и лишние в ней
  F2  `kg/meta.json: hashes.graph` совпадает с хешем, пересчитанным по узлам:
      мета, отставшая от узлов, — красное
  F3  каждая связь из узлов (from, to, type) присутствует в витрине; пропавшие
      печатаются поимённо. Обратного правила нет намеренно: сборка добавляет
      связи из объявленного свидетельства, и требовать «ровно столько же»
      значило бы требовать знать её внутренний счёт

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего (нет файлов).

Usage:
    python3 checks/kg_graph_fresh.py
    python3 checks/kg_graph_fresh.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODES = ROOT / "kg/nodes.jsonl"
GRAPH = ROOT / "kg/graph.json"
META = ROOT / "kg/meta.json"
MAX_NAMED = 10


def load_nodes(path: pathlib.Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def graph_hash(nodes: list[dict]) -> str:
    return hashlib.sha256(json.dumps(nodes, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def judge(nodes: list[dict], graph: dict, meta: dict) -> tuple[list[str], dict]:
    errors: list[str] = []
    node_ids = {n["id"] for n in nodes}
    shown = graph.get("nodes") or []
    shown_ids = {n["id"] for n in shown}
    missing = sorted(node_ids - shown_ids)
    extra = sorted(shown_ids - node_ids)
    if missing:
        errors.append(f"витрина отстала: в узлах есть, в graph.json нет — {len(missing)}: {missing[:MAX_NAMED]}")
    if extra:
        errors.append(f"витрина помнит лишнее: есть в graph.json, нет в узлах — {len(extra)}: {extra[:MAX_NAMED]}")

    recorded = ((meta.get("hashes") or {}).get("graph") or "").strip()
    actual = graph_hash(nodes)
    if not recorded:
        errors.append("kg/meta.json не записал hashes.graph — сверять нечего")
    elif recorded != actual:
        errors.append(f"мета отстала от узлов: записано {recorded}, пересчитано {actual}")

    edges = {(e.get("from"), e.get("to"), e.get("type")) for e in graph.get("edges") or []}
    absent = []
    for node in nodes:
        for relation in node.get("relations") or []:
            key = (node["id"], relation.get("target"), relation.get("type"))
            if key not in edges:
                absent.append(key)
    if absent:
        errors.append(f"связей узлов нет в витрине: {len(absent)} — "
                      f"{[f'{a} -{b}-> {c}' for a, b, c in absent[:MAX_NAMED]]}")

    stats = {"nodes": len(node_ids), "graph_nodes": len(shown_ids),
             "edges": len(graph.get("edges") or []),
             "relations": sum(len(n.get("relations") or []) for n in nodes),
             "absent_edges": len(absent)}
    return errors, stats


def run() -> tuple[int, str]:
    for required in (NODES, GRAPH, META):
        if not required.is_file():
            return 3, f"kg_graph_fresh: проверять нечего — нет {required.relative_to(ROOT)}"
    nodes = load_nodes(NODES)
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    meta = json.loads(META.read_text(encoding="utf-8"))
    errors, stats = judge(nodes, graph, meta)
    lines = [f"узлов {stats['nodes']} (в витрине {stats['graph_nodes']}), рёбер в витрине "
             f"{stats['edges']}, связей в узлах {stats['relations']}"]
    if errors:
        lines.append(f"КРАСНОЕ: нарушений {len(errors)}")
        lines.extend("  " + message for message in errors)
        return 1, "\n".join(lines)
    lines.append("kg_graph_fresh: зелено — витрина совпадает с узлами и мета не отстала")
    return 0, "\n".join(lines)


def selftest() -> int:
    failures = []
    nodes = [{"id": "C-001", "relations": [{"type": "supports", "target": "L-001"}]},
             {"id": "L-001", "relations": []}]
    good_graph = {"nodes": [{"id": n["id"]} for n in nodes],
                  "edges": [{"from": "C-001", "to": "L-001", "type": "supports"}]}
    good_meta = {"hashes": {"graph": graph_hash(nodes)}}
    cases = [
        ("витрина совпадает с узлами", nodes, good_graph, good_meta, 0),
        ("в витрине пропал узел", nodes,
         {"nodes": [{"id": "L-001"}], "edges": good_graph["edges"]}, good_meta, 1),
        ("в витрине лишний узел", nodes,
         {"nodes": good_graph["nodes"] + [{"id": "C-999"}], "edges": good_graph["edges"]}, good_meta, 1),
        ("в витрине пропала связь", nodes,
         {"nodes": good_graph["nodes"], "edges": []}, good_meta, 1),
        ("мета отстала от узлов", nodes, good_graph, {"hashes": {"graph": "0" * 16}}, 1),
        ("мета не записала хеш", nodes, good_graph, {"hashes": {}}, 1),
    ]
    for title, case_nodes, case_graph, case_meta, expected in cases:
        errors, _ = judge(case_nodes, case_graph, case_meta)
        code = 0 if not errors else 1
        status = "ok" if code == expected else f"ПРОВАЛ (ждали {expected}, получили {code})"
        print(f"  {status:12s} {title}")
        if code != expected:
            failures.append(title)
    if failures:
        print(f"selftest: ПРОВАЛ {len(failures)} из {len(cases)}: {failures}")
        return 1
    print(f"selftest: OK ({len(cases)} случаев)")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    code, report = run()
    print(report)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
