#!/usr/bin/env python3
"""checks/kg_contradictions_fresh.py — витрина противоречий не имеет права врать пустотой.

## Зачем (P-167)

`kg/graph.json` держит 927 рёбер, и среди них живое противоречие
`C-005 -refutes-> C-007`. Производный файл `kg/contradictions.graph.json`
содержит `edges: 0`, то есть витрина противоречий пуста при живом противоречии.
Любой, кто читает производный файл — человек или агент — получает «противоречий
нет». Это ложный зелёный на уровне данных: файл выглядит как ответ, а ответа не
содержит.

## Правило

Источник истины — `kg/graph.json`; витрина обязана быть его пересчётом.

  1. собрать из графа все рёбра типа `refutes` или `contradicts` (пары);
  2. каждая такая пара обязана быть в витрине — числом и парой;
  3. у каждой пары обе стороны обязаны нести текст из `kg/nodes.jsonl` —
     без текста пара не читается, значит не объявлена;
  4. обратное направление тоже проверяется: пара, которой нет в графе, —
     красная. Витрина не может быть больше источника;
  5. нет в графе ни одного противоречия, а витрина непуста — красное.

`kg/claims.jsonl` читается, чтобы назвать число утверждений и проверить, что
сторона пары вида `C-NNN` действительно утверждение, а не опечатка.

Прибор только читает `kg/`: данные графа чинит тот, кто владеет kg, — прибор
обязан назвать дрейф, а не замазать его.

## Использование

    python3 checks/kg_contradictions_fresh.py            # --check, гейт
    python3 checks/kg_contradictions_fresh.py --root DIR  # другое дерево (проба)
    python3 checks/kg_contradictions_fresh.py --selftest  # фикстуры в /tmp

Коды возврата: 0 — витрина совпадает с графом; 1 — расхождение; 3 — нет файлов
графа.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
GRAPH = "kg/graph.json"
CLAIMS = "kg/claims.jsonl"
NODES = "kg/nodes.jsonl"
SHOWCASE = "kg/contradictions.graph.json"
KINDS = ("refutes", "contradicts")


def load_jsonl(path: pathlib.Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def edge_kind(edge: dict) -> str:
    return str(edge.get("type") or edge.get("kind") or "")


def edge_pair(edge: dict) -> tuple[str, str]:
    return str(edge.get("from") or ""), str(edge.get("to") or "")


def contradiction_edges(root: pathlib.Path) -> list[dict]:
    """Рёбра-противоречия источника, с видом и парой."""
    graph = json.loads((root / GRAPH).read_text(encoding="utf-8"))
    return [edge for edge in graph.get("edges") or []
            if edge_kind(edge) in KINDS]


def showcase_edges(root: pathlib.Path) -> list[dict]:
    data = json.loads((root / SHOWCASE).read_text(encoding="utf-8"))
    edges = data.get("edges") if isinstance(data, dict) else None
    return list(edges or [])


def check_tree(root: pathlib.Path) -> dict:
    """Сверить витрину с графом. Ничего не печатает."""
    stats = {"root": str(root), "graph_edges": 0, "source": 0, "showcase": 0,
             "with_texts": 0, "claims": 0, "nodes": 0,
             "problems": [], "pairs": [],
             "missing_files": [name for name in (GRAPH, SHOWCASE)
                               if not (root / name).is_file()]}
    if stats["missing_files"]:
        return stats

    if (root / CLAIMS).is_file():
        claims = {row.get("id") for row in load_jsonl(root / CLAIMS)}
    else:
        claims = set()
    stats["claims"] = len(claims)
    texts = {}
    if (root / NODES).is_file():
        for row in load_jsonl(root / NODES):
            texts[row.get("id")] = str(row.get("text") or "")
    stats["nodes"] = len(texts)

    graph = json.loads((root / GRAPH).read_text(encoding="utf-8"))
    stats["graph_edges"] = len(graph.get("edges") or [])
    source = contradiction_edges(root)
    shown = showcase_edges(root)
    stats["source"] = len(source)
    stats["showcase"] = len(shown)

    shown_pairs = {edge_pair(edge): edge_kind(edge) for edge in shown}
    source_pairs = {edge_pair(edge): edge_kind(edge) for edge in source}

    if not source and shown:
        stats["problems"].append(
            f"в {GRAPH} нет ни одного ребра {'|'.join(KINDS)}, а витрина держит "
            f"{len(shown)} — витрина не может быть больше источника")
    for pair, kind in sorted(source_pairs.items()):
        if pair not in shown_pairs:
            stats["problems"].append(
                f"пара {pair[0]} -{kind}-> {pair[1]} не доехала в {SHOWCASE}: "
                f"рёбер в графе {len(source)}, в витрине {len(shown)}")
    for pair, kind in sorted(shown_pairs.items()):
        if pair not in source_pairs:
            shown_kind = kind or "без типа"
            stats["problems"].append(
                f"витрины больше источника: пара {pair[0]} -{shown_kind}-> "
                f"{pair[1]} есть в витрине, а в {GRAPH} такой пары нет")

    for pair, kind in sorted(source_pairs.items()):
        has = True
        for side in pair:
            if not texts.get(side):
                has = False
                stats["problems"].append(
                    f"у пары {pair[0]} -{kind}-> {pair[1]} нет текста стороны "
                    f"{side} в {NODES}")
            elif side.startswith("C-") and claims and side not in claims:
                has = False
                stats["problems"].append(
                    f"у пары {pair[0]} -{kind}-> {pair[1]} сторона {side} не "
                    f"утверждение в {CLAIMS}")
        if has:
            stats["with_texts"] += 1
            stats["pairs"].append(f"{pair[0]} -{kind}-> {pair[1]}")
    return stats


def report(stats: dict) -> int:
    if stats["missing_files"]:
        print(f"kg_contradictions_fresh: нет файлов {', '.join(stats['missing_files'])} "
              f"в {stats['root']}")
        return 3
    print(f"kg_contradictions_fresh: рёбер в графе {stats['graph_edges']}, из них "
          f"{'|'.join(KINDS)} {stats['source']}; claims {stats['claims']}, "
          f"узлов {stats['nodes']}")
    print(f"  пар: в витрине {stats['showcase']}, в источнике {stats['source']}; "
          f"с текстами обеих сторон {stats['with_texts']} из {stats['source']}")
    for line in stats["pairs"]:
        print(f"  ok   {line}")
    for line in stats["problems"]:
        print(f"  RED  {line}")
    if stats["problems"]:
        print(f"kg_contradictions_fresh: КРАСНОЕ — витрина разошлась с графом: "
              f"проблем {len(stats['problems'])}")
        return 1
    print("kg_contradictions_fresh: зелено — витрина совпадает с графом")
    return 0


def selftest() -> int:
    """Пробы на /tmp-фикстурах: витрина против графа, в обе стороны."""
    failures: list[str] = []
    probes: list[str] = []
    NODES_JSONL = (
        '{"id": "C-005", "text": "корневая расходимость"}\n'
        '{"id": "C-007", "text": "показатель 1/(m+1)"}\n'
    )
    CLAIMS_JSONL = '{"id": "C-005"}\n{"id": "C-007"}\n'
    EDGE = {"from": "C-005", "to": "C-007", "type": "refutes"}

    def fixture(tmp: pathlib.Path, edges, showcase, nodes=NODES_JSONL) -> dict:
        (tmp / "kg").mkdir(parents=True)
        (tmp / GRAPH).write_text(json.dumps({"nodes": [], "edges": edges}))
        (tmp / SHOWCASE).write_text(json.dumps({"nodes": 2, "edges": showcase}))
        (tmp / NODES).write_text(nodes)
        (tmp / CLAIMS).write_text(CLAIMS_JSONL)
        return check_tree(tmp)

    def want(label: str, stats: dict, expect: int, must: str = "") -> None:
        rc = report_rc(stats)
        text = " | ".join(stats["problems"])
        if rc != expect:
            failures.append(f"{label}: rc={rc}, ждали {expect}; {text}")
        if must and not any(must in line for line in stats["problems"]):
            failures.append(f"{label}: в отказе нет «{must}»: {text}")

    def case_match(tmp: pathlib.Path) -> None:
        stats = fixture(tmp, [EDGE], [EDGE])
        want("витрина совпадает с графом -> rc=0", stats, 0)
        if stats["with_texts"] != 1:
            failures.append("витрина совпадает: с текстами " + str(stats["with_texts"]))

    def case_lost(tmp: pathlib.Path) -> None:
        want("ребро потеряно -> RED по паре",
             fixture(tmp, [EDGE], []), 1, "C-005 -refutes-> C-007")

    def case_extra(tmp: pathlib.Path) -> None:
        want("граф без рёбер, а витрина непустая -> RED",
             fixture(tmp, [], [EDGE]), 1, "витрина не может быть больше источника")

    def case_extra_beside_source(tmp: pathlib.Path) -> None:
        # источник непуст: лишняя пара ловится отдельным правилом, не пустотой графа
        reversed_edge = {"from": "C-007", "to": "C-005", "type": "refutes"}
        want("лишняя пара рядом с настоящей -> RED",
             fixture(tmp, [EDGE], [EDGE, reversed_edge]), 1,
             "витрины больше источника")

    def case_no_texts(tmp: pathlib.Path) -> None:
        want("пара без текстов сторон -> RED",
             fixture(tmp, [EDGE], [EDGE], nodes='{"id": "C-005", "text": ""}\n'), 1,
             "нет текста стороны")

    def case_other_kind(tmp: pathlib.Path) -> None:
        # ребро того же класса (contradicts) тоже обязано доехать
        edge = {"from": "C-005", "to": "C-007", "type": "contradicts"}
        want("ребро contradicts потеряно -> RED",
             fixture(tmp, [edge], []), 1, "-contradicts->")

    def case_not_claim(tmp: pathlib.Path) -> None:
        edge = {"from": "C-999", "to": "C-007", "type": "refutes"}
        nodes = NODES_JSONL + '{"id": "C-999", "text": "нет в claims"}\n'
        want("сторона не утверждение -> RED",
             fixture(tmp, [edge], [edge], nodes=nodes), 1, "не утверждение")

    def probe(label: str, fn) -> None:
        before = len(failures)
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="kg_contradictions_"))
        try:
            fn(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        probes.append(label)
        print(f"  {'ok  ' if len(failures) == before else 'FAIL'} {label}")

    probe("витрина совпадает с графом -> rc=0", case_match)
    probe("ребро потеряно -> RED по паре", case_lost)
    probe("граф без рёбер, а витрина непустая -> RED", case_extra)
    probe("лишняя пара рядом с настоящей -> RED", case_extra_beside_source)
    probe("пара без текстов сторон -> RED", case_no_texts)
    probe("ребро contradicts потеряно -> RED", case_other_kind)
    probe("сторона пары не утверждение -> RED", case_not_claim)

    if failures:
        for line in failures:
            print(f"  SELFTEST FAIL {line}")
        print(f"kg_contradictions_fresh --selftest: провалов {len(failures)} "
              f"из {len(probes)} проб")
        return 1
    print(f"kg_contradictions_fresh --selftest: {len(probes)} проб, обе стороны на месте")
    return 0


def report_rc(stats: dict) -> int:
    """Тот же вердикт, что `report`, без печати — для проб."""
    if stats["missing_files"]:
        return 3
    return 1 if stats["problems"] else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="проверить дерево")
    parser.add_argument("--root", default=str(ROOT), help="другое дерево")
    parser.add_argument("--selftest", action="store_true", help="фикстуры в /tmp")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    return report(check_tree(pathlib.Path(args.root).resolve()))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
