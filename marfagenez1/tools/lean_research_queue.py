#!/usr/bin/env python3
"""tools/lean_research_queue.py - derive Lean task candidates from KG gaps.

The queue is a *view* of existing evidence, not a new database. It ranks formulas
that have no formalizing link and formulas whose formalizing links are still
unreviewed. It never invents a target statement: every candidate carries
target_statement = null and status = scouting_required until the Scout writes a
task from a real mathematical question.

Inputs: the pinned lean-formula-index and lab/lean-formula-links.json.
Output: lab/state/lean-queue/queue-<commit12>.json

Usage:
    python3 tools/lean_research_queue.py
    python3 tools/lean_research_queue.py --index <index.json> --json
    python3 tools/lean_research_queue.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INDEX_DIR = ROOT / "lab" / "state" / "lean-index"
LINKS = ROOT / "lab" / "lean-formula-links.json"
DOCS = ROOT / "docs"

FORMAL_RELATIONS = {"formalizes", "proves_under_assumptions", "implements"}
ACCEPTED = {"main_accepted", "steward_reviewed", "accepted"}

# Goal axes from GOAL.md: self-maintenance, boundary/exchange, participation.
AXIS_BY_LINE = {
    "smert": ("self_maintenance", 3),
    "granica": ("boundary_exchange", 2),
    "obmen": ("boundary_exchange", 2),
    "svoi-usloviya": ("participation", 1),
    "organizaciya": ("organization", 2),
    "prochloe": ("inheritance", 1),
    "proshloe": ("inheritance", 1),
    "porog": ("thresholds", 2),
    "vybor": ("allocation", 2),
    "individualnost": ("identity", 1),
    "agentnost": ("agency", 1),
}

# Formulas named in the current Lean frontier (docs + analysis). Kept explicit so
# the queue cannot silently reorder scientific priorities by ease of proof.
PRIORITY_FORMULAS = {
    "F-001": "cumulative hazard: death moment vs mean vs median (no formalization)",
    "F-002": "damage recurrence and stationary load",
    "F-004": "form-of-life income/cost threshold p* (3 links were withdrawn as another model)",
    "F-021": "kappa maintenance priority (document's balance identity is algebraically false)",
    "F-028": "adder/sizer/timer moments and lineage bias",
}

KNOWN_BLOCKERS = {
    "F-011": "R is not operationally defined; formalization would invent the object",
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def latest_index() -> Path:
    candidates = sorted(INDEX_DIR.glob("index-*.json"))
    if not candidates:
        raise SystemExit("no lean index artifact; run lab/lean_formula_index.py first")
    # E1b (цикл 1403): имена файлов — хэши коммитов, сортировка по имени не даёт
    # «самый свежий»; берём по mtime, иначе очередь строится на стале-индексе.
    return max(candidates, key=lambda p: p.stat().st_mtime)


def formula_docs(formula_id: str) -> list[str]:
    if not DOCS.is_dir():
        return []
    hits = []
    for path in DOCS.glob("*.md"):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if formula_id in text:
            hits.append(str(path.relative_to(ROOT)))
    return sorted(hits)


def task_id(formula_id: str) -> str:
    digest = hashlib.sha256(formula_id.encode("utf-8")).hexdigest()[:8]
    return f"LEAN-{formula_id}-{digest}"


def build_queue(index: dict[str, Any], registry: dict[str, Any]) -> dict[str, Any]:
    formulas = {str(item.get("formula_id")): item for item in index.get("formulas") or []}
    formalizing: dict[str, int] = {}
    unreviewed: dict[str, int] = {}
    adjacent: dict[str, int] = {}
    for entry in registry.get("links") or []:
        formula = str(entry.get("formula_id") or "")
        if entry.get("relation") in FORMAL_RELATIONS:
            formalizing[formula] = formalizing.get(formula, 0) + 1
            if entry.get("review_status") not in ACCEPTED:
                unreviewed[formula] = unreviewed.get(formula, 0) + 1
    for entry in registry.get("adjacent") or []:
        formula = str(entry.get("formula_id") or "")
        adjacent[formula] = adjacent.get(formula, 0) + 1

    candidates: list[dict[str, Any]] = []
    for formula_id, item in sorted(formulas.items()):
        if formula_id in formalizing:
            continue
        label = str(item.get("label") or item.get("text") or formula_id)
        lines = item.get("lines") or []
        axis, axis_weight = "unmapped", 0
        for line in lines:
            if line in AXIS_BY_LINE:
                axis, axis_weight = AXIS_BY_LINE[line]
                break
        docs = formula_docs(formula_id)
        score = axis_weight
        if formula_id in PRIORITY_FORMULAS:
            score += 5
        if item.get("epistemic") == "hypothesis":
            score += 2
        if docs:
            score += 1
        if adjacent.get(formula_id):
            score += 1
        blocked = KNOWN_BLOCKERS.get(formula_id)
        units = ((item.get("math") or {}).get("units") or {}) if isinstance(item.get("math"), dict) else {}
        candidates.append({
            "task_id": task_id(formula_id),
            "status": "blocked" if blocked else "scouting_required",
            "priority_score": score,
            "source_formula_ids": [formula_id],
            "source_question_ids": [],
            "research_question": f"Which formal statement about {label} is both implied by the model and not yet proved?",
            "mathematical_object": None,
            "definitions_missing": sorted(units.keys()) if not units else [],
            "target_statement": None,
            "why_it_matters": PRIORITY_FORMULAS.get(formula_id, "formula has no formalizing Lean link"),
            "axis": axis,
            "evidence": {
                "has_formula_doc": bool(docs),
                "docs": docs[:5],
                "adjacent_links": adjacent.get(formula_id, 0),
                "formalizing_links": 0,
            },
            "blockers": [blocked] if blocked else [],
            "possible_counterexamples": [],
            "requires": ["scout_statement", "definitions", "units", "assumptions", "applicability_domain"],
        })

    review_candidates = [
        {
            "formula_id": formula,
            "unreviewed_formalizing_links": count,
            "action": "independent_semantic_audit_before_main_acceptance",
        }
        for formula, count in sorted(unreviewed.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    candidates.sort(key=lambda item: (-item["priority_score"], item["source_formula_ids"][0]))
    return {
        "schema": "lean-research-queue/v1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_commit": index.get("base_commit"),
        "source_index": index.get("schema"),
        "not_published_to_control_plane": True,
        "candidates": candidates,
        "review_backlog": review_candidates,
        "stats": {
            "formulas": len(formulas),
            "formalized": len(formalizing),
            "unlinked": len(candidates),
            "blocked": sum(1 for c in candidates if c["status"] == "blocked"),
            "unreviewed_formalizing_links": sum(unreviewed.values()),
        },
    }


def selftest() -> int:
    index = {"base_commit": "a" * 40, "schema": "lean-formula-index/v1", "formulas": [
        {"formula_id": "F-001", "label": "hazard", "epistemic": "established", "lines": ["smert"], "math": {"units": {"H": "1"}}},
        {"formula_id": "F-011", "label": "niche", "epistemic": "hypothesis", "lines": []},
        {"formula_id": "F-099", "label": "linked", "epistemic": "hypothesis", "lines": []},
    ]}
    registry = {"links": [{"formula_id": "F-099", "declaration": "D", "relation": "formalizes",
                           "review_status": "unreviewed"}], "adjacent": []}
    queue = build_queue(index, registry)
    ids = [c["source_formula_ids"][0] for c in queue["candidates"]]
    ok = "F-001" in ids and "F-011" in ids and "F-099" not in ids
    ok = ok and all(c["target_statement"] is None for c in queue["candidates"])
    blocked = next(c for c in queue["candidates"] if c["source_formula_ids"][0] == "F-011")
    ok = ok and blocked["status"] == "blocked"
    ok = ok and queue["review_backlog"][0]["formula_id"] == "F-099"
    print(f"selftest: {'OK' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=None)
    parser.add_argument("--links", type=Path, default=LINKS)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()

    index_path = args.index or latest_index()
    queue = build_queue(load_json(index_path), load_json(args.links))
    commit = str(queue.get("base_commit") or "nocommit")
    out = args.output or (ROOT / "lab" / "state" / "lean-queue" / f"queue-{commit[:12]}.json")
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(queue, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(queue, ensure_ascii=False, indent=2))
    else:
        print("=== lean_research_queue ===")
        print(f"  stats:      {queue['stats']}")
        for candidate in queue["candidates"]:
            print(f"    [{candidate['priority_score']:>2}] {candidate['source_formula_ids'][0]} "
                  f"{candidate['status']:<18} {candidate['why_it_matters'][:60]}")
        print(f"  review backlog: {len(queue['review_backlog'])} formulas")
        print(f"  output:     {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
