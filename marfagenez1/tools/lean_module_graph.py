#!/usr/bin/env python3
"""tools/lean_module_graph.py — сколько в laws/ рёбер и одиночек (Medium+Legacy).

## Зачем

План 2026-12-02 (T6/T7) меряет успех графом модулей: «внутренние рёбра 56 → ≥57»,
«одиночек 67 → ≤61». Числа такого рода нельзя вписывать руками (правило репозитория:
`tools/live_numbers.py`, `checks/doc_numbers.py`) — их должен считать один прибор.

## Определение (зафиксировано здесь, чтобы число было воспроизводимо)

* **узлы** — каждый `.lean` в `laws/Medium/` и `laws/Legacy/`. Агрегаторы
  `laws/Medium.lean` и `laws/Legacy.lean` НЕ узлы: они существуют только чтобы
  всё компилировалось, и импорт из них ребром не считается (иначе у каждого
  модуля было бы ребро к агрегатору и граф был бы полным по построению);
* **ребро** `A → B` — если в файле `A` есть строка `import Medium.<B>` или
  `import Legacy.<B>` и `B` — узел. Импорты Mathlib и прочих пакетов
  игнорируются: меряется связность СВОИХ законов;
* **одиночка** — узел степени 0 (ни входящих, ни исходящих внутренних рёбер);
* **компонента** — слабая связная компонента по внутренним рёбрам.

## Использование

    python3 tools/lean_module_graph.py            # nodes=… edges=… singletons=…
    python3 tools/lean_module_graph.py --json     # то же с именами одиночек
    python3 tools/lean_module_graph.py --selftest # прибор обязан уметь краснеть
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: `import Medium.Foo` / `import Legacy.Bar` в начале строки, вне комментария.
IMPORT_RE = re.compile(r"(?m)^\s*import\s+(Medium|Legacy)\.([A-Za-z0-9_']+)\s*$")


def strip_comments(source: str) -> str:
    """Вырезать строчные и вложенные блочные комментарии, сохраняя переводы строк."""
    out: list[str] = []
    i = 0
    depth = 0
    while i < len(source):
        if depth:
            if source.startswith("/-", i):
                depth += 1
                out.extend("  ")
                i += 2
            elif source.startswith("-/", i):
                depth -= 1
                out.extend("  ")
                i += 2
            else:
                out.append("\n" if source[i] == "\n" else " ")
                i += 1
            continue
        if source.startswith("/-", i):
            depth = 1
            out.extend("  ")
            i += 2
        elif source.startswith("--", i):
            while i < len(source) and source[i] != "\n":
                out.append(" ")
                i += 1
        else:
            out.append(source[i])
            i += 1
    return "".join(out)


def scan(root: pathlib.Path) -> dict[str, object]:
    nodes: dict[tuple[str, str], pathlib.Path] = {}
    for lib in ("Medium", "Legacy"):
        for path in sorted((root / "laws" / lib).glob("*.lean")):
            nodes[(lib, path.stem)] = path

    edges: set[tuple[tuple[str, str], tuple[str, str]]] = set()
    for node, path in nodes.items():
        text = strip_comments(path.read_text(encoding="utf-8", errors="replace"))
        for lib, name in IMPORT_RE.findall(text):
            target = (lib, name)
            if target in nodes and target != node:
                edges.add((node, target))

    degree = {node: 0 for node in nodes}
    for node, target in edges:
        degree[node] += 1
        degree[target] += 1
    singletons = sorted(f"{lib}.{name}" for (lib, name), d in degree.items() if d == 0)

    parent = {node: node for node in nodes}

    def find(x: tuple[str, str]) -> tuple[str, str]:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for node, target in edges:
        ra, rb = find(node), find(target)
        if ra != rb:
            parent[ra] = rb

    components: dict[tuple[str, str], list[str]] = {}
    for node in nodes:
        components.setdefault(find(node), []).append(f"{node[0]}.{node[1]}")
    sizes = sorted((len(v) for v in components.values()), reverse=True)

    return {
        "root": str(root),
        "nodes": len(nodes),
        "edges": len(edges),
        "singletons": len(singletons),
        "components": len(components),
        "component_sizes": sizes,
        "largest_component": sizes[0] if sizes else 0,
        "singleton_names": singletons,
        "edge_list": sorted(f"{a[0]}.{a[1]} -> {b[0]}.{b[1]}" for a, b in edges),
    }


def selftest() -> int:
    """Прибор обязан краснеть на посаженном дефекте и зеленеть на верном дереве."""
    ok = True

    def tree(base: pathlib.Path, broken: bool) -> pathlib.Path:
        medium = base / "laws" / "Medium"
        medium.mkdir(parents=True)
        (medium / "A.lean").write_text("import Medium.B\nimport Mathlib\n", encoding="utf-8")
        (medium / "B.lean").write_text(
            "import Medium.C\n" if not broken else "-- import Medium.C\n", encoding="utf-8")
        (medium / "C.lean").write_text("import Mathlib\n", encoding="utf-8")
        # aggregator: must NOT count as a node and must NOT add edges
        (base / "laws" / "Medium.lean").write_text(
            "import Medium.A\nimport Medium.B\nimport Medium.C\n", encoding="utf-8")
        (base / "laws" / "Legacy").mkdir()
        return base

    with tempfile.TemporaryDirectory() as tmp:
        good = scan(tree(pathlib.Path(tmp) / "good", broken=False))
        bad = scan(tree(pathlib.Path(tmp) / "bad", broken=True))

        cases = [
            ("nodes: 3 module files, aggregator excluded", good["nodes"] == 3),
            ("edges: A->B, B->C counted, aggregator edges ignored", good["edges"] == 2),
            ("singletons: none when the chain is connected", good["singletons"] == 0),
            ("components: one chain", good["components"] == 1),
            ("planted defect: commented-out import drops an edge (2 -> 1)", bad["edges"] == 1),
            ("planted defect: C becomes a singleton", bad["singleton_names"] == ["Medium.C"]),
            ("planted defect: chain splits in two components", bad["components"] == 2),
            ("planted defect: sizes 2 then 1", bad["component_sizes"] == [2, 1]),
        ]
        for label, passed in cases:
            print(f"  {'ok' if passed else 'FAIL'} {label}")
            ok = ok and passed

    print(f"selftest: {'ok' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=pathlib.Path, default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    root = (args.root or ROOT).resolve()
    report = scan(root)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"nodes={report['nodes']} edges={report['edges']} "
              f"singletons={report['singletons']} components={report['components']} "
              f"largest={report['largest_component']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
