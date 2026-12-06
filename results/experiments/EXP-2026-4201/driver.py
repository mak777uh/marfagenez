#!/usr/bin/env python3
"""EXP-2026-4201: мера замыкания на трёх канонических графах (проверка C-003).

Запуск: python3 driver.py > summary.json
Определение меры — из prereg.json: доля вершин в наибольшей сильно связной компоненте.
"""
import json
import pathlib

GRAPHS = {
    "chain": {1: [2], 2: [3], 3: [4], 4: []},
    "partial_cycle": {1: [2], 2: [3], 3: [1], 4: []},
    "closed_cycle": {1: [2], 2: [3], 3: [4], 4: [1]},
}


def scc_sizes(graph):
    """Тарьян, итеративный: размеры всех сильно связных компонент."""
    index, low, on_stack, stack, sizes = {}, {}, set(), [], []
    counter = [0]
    for root_node in graph:
        if root_node in index:
            continue
        work = [(root_node, 0)]
        while work:
            node, pos = work.pop()
            if pos == 0:
                index[node] = low[node] = counter[0]
                counter[0] += 1
                stack.append(node)
                on_stack.add(node)
            recurse = False
            neighbours = graph.get(node, [])
            for i in range(pos, len(neighbours)):
                nxt = neighbours[i]
                if nxt not in index:
                    work.append((node, i + 1))
                    work.append((nxt, 0))
                    recurse = True
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            if recurse:
                continue
            if low[node] == index[node]:
                size = 0
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    size += 1
                    if member == node:
                        break
                sizes.append(size)
            if work:
                parent, _ = work[-1]
                low[parent] = min(low[parent], low[node])
    return sizes


def main():
    out = {"experiment_id": "EXP-2026-4201", "claim": "C-003", "measure": "largest_scc_fraction", "graphs": {}}
    for name, graph in GRAPHS.items():
        sizes = scc_sizes(graph)
        fraction = max(sizes) / len(graph)
        out["graphs"][name] = {"vertices": len(graph), "scc_sizes": sorted(sizes, reverse=True),
                               "closure_measure": fraction}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
