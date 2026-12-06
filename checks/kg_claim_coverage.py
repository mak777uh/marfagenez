#!/usr/bin/env python3
"""Опора утверждений: у какого клейма есть эксперимент, а у какого нет.

Зачем прибор. Мост «сдача → утверждение» (`docs/agent/KG-BRIDGE-CANDIDATES.jsonl`)
даёт число со стороны сдач: 39 сдач, у одной есть ребро к клейму. Со стороны
утверждений вопрос звучит иначе и злее: **сколько наших утверждений вообще
опирается на прогон?** Замер 05.12.2026: клеймов 9, с экспериментальной опорой —
один (`C-009`), без опоры — восемь. Механическая сверка показала, что пересказов
клеймов в свидетельствах ноль: связь нельзя извлечь, её можно только написать с
обоснованием. Пока такой записи нет, утверждение держится на тексте, а не на
измерении, и это нужно видеть числом, а не помнить.

Правила:

  K1  клейм, у которого есть эксперимент с ребром `supports|refutes|contradicts|uses`,
      считается опёртым; ребро должно идти в существующий узел-эксперимент
  K2  число неопёртых сверяется с объявленным потолком `CLAIM_DEBT_LIMIT`:
      больше — КРАСНО (стало хуже), меньше — КРАСНО (потолок обязан опуститься)
  K3  ребро, ведущее в несуществующий узел, называется отдельно и опорой не считается
  K4  `established`-клейм без опоры печатается отдельным списком: у «установленного»
      знания нет прогона, и это самый дорогой вид долга

    python3 checks/kg_claim_coverage.py
    python3 checks/kg_claim_coverage.py --json
    python3 checks/kg_claim_coverage.py --selftest

Коды возврата: 0 — потолок соблюдён, 1 — КРАСНО (стало хуже или пора опускать потолок).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODES = pathlib.Path("kg/nodes.jsonl")
GRAPHS = (pathlib.Path("kg/graph.json"),)
CLAIM_ID = re.compile(r"^C-\d{3}$")
# `evidenced_by` — объявленное клеймом свидетельство (P-182): оно и есть опора,
# если ведёт в узел-прогон. Без него счётчик видел ноль там, где работа сделана.
CLAIM_KINDS = ("supports", "refutes", "contradicts", "qualifies", "predicted_by",
               "uses", "evidenced_by")
# Потолок долга. 05.12.2026: 8 из 9, затем 7 (C-003 получил прогон).
# 05.12.2026, цикл 582 (P-182): учтено объявленное свидетельство в поле evidence —
# опора у C-001, C-002, C-003, C-009; долг 5, потолок опущен.
CLAIM_DEBT_LIMIT = 5


def load_nodes(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def edges(nodes: list[dict], graph_path: pathlib.Path | None) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Рёбра — из `kg/nodes.jsonl`, а не из витрины `kg/graph.json`.

    Урок замера 05.12: витрина отстаёт. Связь снимается из файла моста, узлы
    пересобираются, а `graph.json` остаётся со старым ребром — и судящий прибор
    зеленеет на устаревшей картинке. Источник истины здесь узлы; витрина
    сверяется с ними, и расхождение называется, а не глотается.
    """
    out: list[tuple[str, str, str]] = []
    for n in nodes:
        for rel in n.get("relations") or []:
            out.append((n["id"], str(rel.get("target")), str(rel.get("type") or "")))
    stale: list[str] = []
    if graph_path and graph_path.is_file():
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
        known = {(a, b, c) for a, b, c in out}
        for e in graph.get("edges", []):
            kind = str(e.get("kind") or e.get("type") or "")
            triple = (str(e.get("from")), str(e.get("to")), kind)
            # Витрина законно добавляет СКОМПИЛИРОВАННЫЕ типы (stated_in, tested_in),
            # их в узлах и не должно быть. Сверяем только типы, которые считаются опорой:
            # именно их устаревание делает вердикт ложным.
            if kind in CLAIM_KINDS and triple not in known:
                stale.append(" -> ".join(triple))
    return out, sorted(set(stale))


def measure(root: pathlib.Path) -> dict:
    nodes_path = root / NODES
    if not nodes_path.is_file():
        return {"available": False, "reason": "нет " + str(NODES)}
    nodes = load_nodes(nodes_path)
    by_id = {n["id"]: n for n in nodes}
    experiment_ids = {n["id"] for n in nodes if n.get("kind") == "experiment"}
    claims = [n for n in nodes if n.get("kind") == "claim" and CLAIM_ID.match(n["id"])]

    graph_path = None
    for rel in GRAPHS:
        if (root / rel).is_file():
            graph_path = root / rel
            break
    all_edges, stale_edges = edges(nodes, graph_path)

    supported: dict[str, list[str]] = {c["id"]: [] for c in claims}
    dangling: list[str] = []
    for src, dst, kind in all_edges:
        if kind not in CLAIM_KINDS:
            continue
        for claim_id, other in ((dst, src), (src, dst)):
            if claim_id not in supported:
                continue
            if other not in by_id:
                if (claim_id, other) not in dangling:
                    dangling.append((claim_id + " ← " + other))
                continue
            if other in experiment_ids and other not in supported[claim_id]:
                supported[claim_id].append(other)

    without = sorted(c for c, exp in supported.items() if not exp)
    established_without = sorted(c for c in without if by_id[c].get("epistemic") == "established")
    return {
        "available": True,
        "claims": len(claims),
        "supported": sorted(c for c, exp in supported.items() if exp),
        "without_support": without,
        "established_without_support": established_without,
        "dangling": sorted(set(dangling)),
        "stale_showcase": stale_edges,
        "limit": CLAIM_DEBT_LIMIT,
        "debt": len(without),
        "detail": {c: supported[c] for c in sorted(supported)},
    }


def report(rep: dict) -> int:
    if not rep.get("available"):
        print("kg_claim_coverage: СУДИТЬ НЕЛЬЗЯ — " + str(rep.get("reason")))
        return 1
    print(f"клеймов: {rep['claims']}, с экспериментальной опорой: {len(rep['supported'])}, "
          f"без опоры: {rep['debt']} (потолок {rep['limit']})")
    for c in rep["supported"]:
        print(f"  ok   {c}: {', '.join(rep['detail'][c])}")
    for c in rep["without_support"]:
        print(f"  нет  {c}" + ("  ← established" if c in rep["established_without_support"] else ""))
    if rep["established_without_support"]:
        print("  установленные без прогона: " + ", ".join(rep["established_without_support"]))
    for d in rep["dangling"]:
        print("  RED  ребро в несуществующий узел, опорой не считается: " + d)
    for s in rep["stale_showcase"]:
        print("  RED  витрина kg/graph.json держит ребро, которого нет в узлах: " + s)
    if rep["stale_showcase"]:
        print("kg_claim_coverage: КРАСНОЕ — витрина отстала от узлов, пересоберите `python3 kg/kg.py build`")
        return 1
    if rep["debt"] > rep["limit"]:
        print(f"kg_claim_coverage: КРАСНОЕ — неопёртых {rep['debt']} > потолка {rep['limit']}: стало хуже")
        return 1
    if rep["debt"] < rep["limit"]:
        print(f"kg_claim_coverage: КРАСНОЕ — неопёртых {rep['debt']} < потолка {rep['limit']}: "
              f"потолок обязан опуститься до {rep['debt']} (только вниз)")
        return 1
    print("kg_claim_coverage: зелено — потолок совпадает с фактом")
    return 0


def selftest() -> int:
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "kg").mkdir()
        base = [
            {"id": "C-001", "kind": "claim", "epistemic": "established", "text": "a"},
            {"id": "C-002", "kind": "claim", "epistemic": "hypothesis", "text": "b"},
            {"id": "X-EXP-1", "kind": "experiment", "epistemic": "hypothesis", "text": "run"},
        ]

        def write(nodes: list[dict]) -> None:
            (root / "kg/nodes.jsonl").write_text(
                "".join(json.dumps(n) + "\n" for n in nodes), encoding="utf-8")

        # обе опоры на месте: долг 0 против потолка 8 — потолок обязан опуститься
        write([
            {**base[0], "relations": [{"type": "supports", "target": "X-EXP-1"}]},
            {**base[1], "relations": [{"type": "refutes", "target": "X-EXP-1"}]},
            base[2],
        ])
        if measure(root)["debt"] != 0:
            failures.append("два ребра должны давать долг 0, получено " + str(measure(root)["debt"]))
        # ни одной опоры: долг 2 больше потолка 8? нет — меньше; проверяем сам счёт
        write([base[0], base[1], base[2]])
        rep = measure(root)
        if rep["debt"] != 2 or rep["established_without_support"] != ["C-001"]:
            failures.append("долг без рёбер должен быть 2 и назвать C-001: " + str(rep))
        # ребро в несуществующий узел опорой не считается
        write([{**base[0], "relations": [{"type": "supports", "target": "X-NO-SUCH"}]}, base[1], base[2]])
        rep = measure(root)
        if rep["debt"] != 2 or not rep["dangling"]:
            failures.append("ребро в несуществующий узел не должно считаться опорой: " + str(rep))
        # ребро к формуле, а не к эксперименту, опорой не считается
        write([{**base[0], "relations": [{"type": "supports", "target": "C-002"}]},
               {**base[1], "relations": []}, base[2]])
        rep = measure(root)
        if rep["debt"] != 2:
            failures.append("ребро к клейму не даёт экспериментальной опоры: " + str(rep))
    if failures:
        print("kg_claim_coverage --selftest: КРАСНОЕ")
        for f in failures:
            print("  -", f)
        return 1
    print("kg_claim_coverage --selftest: зелено (4 случая, обе стороны)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    root = ROOT
    for i, arg in enumerate(argv):
        if arg == "--root" and i + 1 < len(argv):
            root = pathlib.Path(argv[i + 1])
    rep = measure(root)
    if "--json" in argv:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep.get("available") and rep["debt"] == rep["limit"] else 1
    return report(rep)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
