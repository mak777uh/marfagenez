#!/usr/bin/env python3
"""lean_graph — аудит композиции Lean-слоя (M-TOOL-02, периодический отчёт, НЕ гейт).

Что делает: строит граф импортов laws/, находит (1) файлы, которые никто не
импортирует (кандидаты в изоляты), (2) дубли имён теорем между файлами,
(3) связные компоненты графа. Числа печатает, но ничего не требует: это
отчёт для чтения, а не гейт (см. PLAN-MASTER §8).

Usage:
    python3 tools/lean_graph.py            # отчёт в stdout
    python3 tools/lean_graph.py --write    # + docs/LEAN-GRAPH.md
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAWS = ROOT / "laws"

IMPORT_RE = re.compile(r"^import\s+([A-Za-z0-9_.]+)\s*$", re.M)
THEOREM_RE = re.compile(r"^(?:theorem|lemma)\s+([A-Za-z0-9_']+)", re.M)


def module_name(path: pathlib.Path) -> str:
    """laws/Medium/BmEigen.lean -> Medium.BmEigen; laws/Medium.lean -> Medium."""
    rel = path.relative_to(LAWS).with_suffix("")
    parts = rel.parts
    return ".".join(parts)


def build() -> dict:
    files = sorted(p for p in LAWS.rglob("*.lean"))
    names = {module_name(p): p for p in files}
    graph: dict[str, list[str]] = {module_name(p): [] for p in files}
    for p in files:
        mod = module_name(p)
        for m in IMPORT_RE.finditer(p.read_text(encoding="utf-8")):
            imp = m.group(1)
            if imp in names and imp != mod:
                graph[mod].append(imp)
    theorems: dict[str, list[str]] = {}
    for p in files:
        mod = module_name(p)
        for m in THEOREM_RE.finditer(p.read_text(encoding="utf-8")):
            theorems.setdefault(m.group(1), []).append(mod)
    return {"files": files, "graph": graph, "theorems": theorems}


def components(graph: dict[str, list[str]]) -> list[list[str]]:
    seen: set[str] = set()
    out = []
    for start in graph:
        if start in seen:
            continue
        stack, comp = [start], set()
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            comp.add(cur)
            stack.extend(graph[cur])
            for prev, imps in graph.items():
                if cur in imps and prev not in seen:
                    stack.append(prev)
        out.append(sorted(comp))
    return sorted(out, key=len, reverse=True)


def report(data: dict) -> list[str]:
    graph, lines = data["graph"], []
    imported = {imp for imps in graph.values() for imp in imps}
    orphans = sorted(set(graph) - imported)
    comps = components(graph)
    lines.append(f"файлов: {len(graph)}, импортируются: {len(imported)}, "
                 f"никто не импортирует: {len(orphans)}")
    if orphans:
        lines.append("изоляты (никто не импортирует):")
        lines.extend(f"  - {o}" for o in orphans)
    dup = sorted(t for t, mods in data["theorems"].items() if len(mods) > 1)
    lines.append(f"дубли теорем между файлами: {len(dup)}")
    for t in dup[:10]:
        lines.append(f"  - {t}: {', '.join(data['theorems'][t])}")
    lines.append(f"связных компонент: {len(comps)}; размеры: {[len(c) for c in comps]}")
    return lines


def main(argv: list[str]) -> int:
    data = build()
    args = set(argv)
    out = report(data)
    print("\n".join(out))
    if "--write" in args:
        target = ROOT / "docs" / "LEAN-GRAPH.md"
        target.write_text("# Lean-граф: аудит композиции\n\n```text\n"
                          + "\n".join(out) + "\n```\n", encoding="utf-8")
        print(f"written {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
