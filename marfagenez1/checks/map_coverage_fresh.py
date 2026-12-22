#!/usr/bin/env python3
"""checks/map_coverage_fresh.py - CODE-2026-0006. literature/map/coverage.json fresh?

Recompute the coverage summary from literature/map/atoms.jsonl and compare with the
committed literature/map/coverage.json. rc=0 if identical; rc=1 if drift (+ numbers).

Report which keys differ (committed vs recomputed). READ-ONLY: never writes literature/map/.
Mirrors tools/map.py coverage --check logic, self-contained.
usage: python3 checks/map_coverage_fresh.py [ROOT]   (reproduce). ROOT default: repo root.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

KEYS = ("atoms", "domains", "works", "high_without_formula_or_quote")


def load_jsonl(path: Path) -> list[dict]:
    items: list[dict] = []
    if not path.is_file():
        return items
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return items


def recompute(mapdir: Path) -> dict:
    atoms = load_jsonl(mapdir / "atoms.jsonl")
    works: Counter = Counter()
    for atom in atoms:
        for work in atom.get("works") or []:
            key = work.get("doi") or work.get("arxiv") or work.get("pmid") or work.get("url") or "?"
            works[key] += 1
    return {
        "atoms": len(atoms),
        "domains": len({a.get("domain") for a in atoms}),
        "works": len(works),
        "high_without_formula_or_quote": sum(
            1 for a in atoms
            if a.get("confidence") == "high"
            and not a.get("formula")
            and not any(w.get("quote") for w in a.get("works") or [])
        ),
    }


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    mapdir = root / "literature" / "map"
    coverage_path = mapdir / "coverage.json"

    report = recompute(mapdir)

    if not coverage_path.is_file():
        print("MAP_COVERAGE_DRIFT: нет literature/map/coverage.json")
        print("recomputed:", json.dumps(report, ensure_ascii=False))
        return 1
    try:
        committed = json.loads(coverage_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"MAP_COVERAGE_DRIFT: coverage.json не разбирается как JSON: {exc}")
        return 1

    keys = sorted(set(report) | set(committed) | set(KEYS))
    diffs = [(k, committed.get(k), report.get(k)) for k in keys if committed.get(k) != report.get(k)]

    if not diffs and committed == report:
        print(f"map coverage.json свежий: atoms {report['atoms']}, works {report['works']}, "
              f"domains {report['domains']}, high_without_formula_or_quote {report['high_without_formula_or_quote']}")
        return 0

    print("MAP_COVERAGE_DRIFT: coverage.json отстал от пересчёта atoms.jsonl")
    print(f"coverage.json: {coverage_path}")
    for k, committed_v, recomputed_v in diffs:
        print(f"  {k}: в файле {committed_v!r}, по свежему пересчёту {recomputed_v!r}")
    print("recomputed:", json.dumps(report, ensure_ascii=False))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
