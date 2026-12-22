#!/usr/bin/env python3
"""tools/lean_kg_bridge.py - build a KG-ready proposal from the pinned Lean index.

This is the missing adapter between lab/lean_formula_index.py (inventory) and a
future native KG type 'lean_declaration'. It writes a proposal artifact only:
it does NOT edit kg/nodes.jsonl, does NOT add the kind to kg/kg.py, and does NOT
promote any review status.

Inputs:
  --index   lean-formula-index/v1 (default: newest lab/state/lean-index/index-*.json)
  --links   lab/lean-formula-links.json (lean-formula-links/v1)

Output (default lab/state/lean-kg/lean-kg-<commit12>.json):
  schema lean-kg-proposal/v1
  nodes  one lean:<full_name> per declaration
  edges  one per registry record, typed by section
  problems / stats / integration_notes

Usage:
    python3 tools/lean_kg_bridge.py
    python3 tools/lean_kg_bridge.py --index lab/state/lean-index/index-<sha>.json --strict
    python3 tools/lean_kg_bridge.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INDEX_DIR = ROOT / "lab" / "state" / "lean-index"
LINKS = ROOT / "lab" / "lean-formula-links.json"
NODES = ROOT / "kg" / "nodes.jsonl"

SECTION_RELATIONS = {
    "links": {"formalizes", "proves_under_assumptions", "implements"},
    "adjacent": {"adjacent_model"},
    "weaker": {"weaker_case"},
}
# Review labels are preserved as provenance; a broken/weaker link is not promoted by this allowlist.
REVIEW_STATUSES = {"unreviewed", "main_accepted", "steward_reviewed", "accepted", "rejected", "broken", "weaker"}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def latest_index() -> Path:
    """Newest artifact, preferring one pinned to HEAD (a stale index gives false E003)."""
    candidates = sorted(INDEX_DIR.glob("index-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        raise SystemExit("no lab/state/lean-index/index-*.json; run lab/lean_formula_index.py first")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                          encoding="utf-8", stdout=subprocess.PIPE,
                          check=False).stdout.strip() or None
    if head:
        for path in candidates:
            try:
                if json.loads(path.read_text(encoding="utf-8")).get("base_commit") == head:
                    return path
            except (OSError, ValueError):
                continue
    return candidates[0]


def node_id(declaration: str) -> str:
    return "lean:" + declaration


def edge_id(section: str, formula: str, declaration: str) -> str:
    digest = hashlib.sha256(f"{section}\0{formula}\0{declaration}".encode("utf-8")).hexdigest()
    return "leanlink:" + digest[:16]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def declaration_node(decl: dict[str, Any], index: dict[str, Any]) -> dict[str, Any]:
    statement = decl.get("statement_source") or ""
    source_hash = decl.get("statement_source_sha256") or hashlib.sha256(statement.encode("utf-8")).hexdigest()
    return {
        "id": node_id(decl["full_name"]),
        "kind": "lean_declaration",
        "full_name": decl["full_name"],
        "module": decl.get("module"),
        "source_file": decl.get("file"),
        "source_location": {"line": decl.get("line_start"), "column": 0},
        "signature": statement,
        "normalized_signature": normalize(statement),
        "signature_hash": source_hash,
        "kernel_statement_hash": decl.get("lean_statement_sha256"),
        "lean_version": (index.get("toolchain") or {}).get("lean"),
        "mathlib_version": (index.get("toolchain") or {}).get("mathlib_revision"),
        "git_commit": index.get("base_commit"),
        "dependencies": decl.get("declaration_dependencies"),
        "axioms": decl.get("axioms"),
        "build_status": decl.get("build_verdict"),
        "semantic_status": decl.get("semantic_status"),
        "private_source_declaration": bool(decl.get("private_source_declaration")),
        "review_status": "unreviewed",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provenance": {
            "source": "laws/ source inventory",
            "index_schema": index.get("schema"),
            "base_commit": index.get("base_commit"),
            "trust_status": index.get("trust_status"),
            "note": "signature_hash is a source-text hash, not a kernel expression hash",
        },
    }


def validate_link(entry: dict[str, Any], section: str, declarations: dict[str, Any],
                  formulas: dict[str, Any]) -> list[dict[str, str]]:
    problems: list[dict[str, str]] = []
    formula = str(entry.get("formula_id") or "")
    declaration = str(entry.get("declaration") or "")
    relation = str(entry.get("relation") or "")
    if not formula:
        problems.append({"severity": "error", "code": "link_missing_formula", "detail": declaration})
    elif formulas and formula not in formulas:
        problems.append({"severity": "error", "code": "link_unknown_formula", "detail": f"{formula} ({declaration})"})
    if declaration not in declarations:
        problems.append({"severity": "error", "code": "link_unknown_declaration", "detail": f"{declaration} -> {formula}"})
    allowed = SECTION_RELATIONS.get(section, set())
    if relation not in allowed:
        problems.append({
            "severity": "error", "code": "link_relation_mismatch",
            "detail": f"{section}: relation={relation!r}, expected one of {sorted(allowed)} ({declaration} -> {formula})",
        })
    status = str(entry.get("review_status") or "")
    if status not in REVIEW_STATUSES:
        problems.append({"severity": "error", "code": "link_bad_review_status", "detail": f"{status!r} ({declaration})"})
    if not entry.get("review_note"):
        problems.append({"severity": "warning", "code": "link_missing_review_note", "detail": f"{declaration} -> {formula}"})
    if not isinstance(entry.get("assumptions"), list):
        problems.append({"severity": "error", "code": "link_assumptions_not_list", "detail": f"{declaration} -> {formula}"})
    origin = str(entry.get("origin") or entry.get("source") or "").lower()
    if origin in {"auto", "automatic", "generated"} and status in {"accepted", "main_accepted", "steward_reviewed"}:
        problems.append({"severity": "error", "code": "auto_link_promoted", "detail": f"{declaration} -> {formula}"})
    return problems


def build_proposal(index: dict[str, Any], registry: dict[str, Any], known_formulas: set[str]) -> dict[str, Any]:
    decl_list = index.get("declarations") or []
    declarations: dict[str, Any] = {}
    problems: list[dict[str, str]] = []
    for decl in decl_list:
        name = decl.get("full_name")
        if not name:
            problems.append({"severity": "error", "code": "declaration_without_name", "detail": str(decl)[:120]})
            continue
        if name in declarations:
            problems.append({"severity": "error", "code": "duplicate_declaration", "detail": name})
            continue
        declarations[name] = decl

    nodes = [declaration_node(decl, index) for decl in declarations.values()]
    edges: list[dict[str, Any]] = []
    seen: dict[tuple[str, str], list[str]] = {}
    for section in ("links", "adjacent", "weaker"):
        for entry in registry.get(section, []) or []:
            formula = str(entry.get("formula_id") or "")
            declaration = str(entry.get("declaration") or "")
            relation = str(entry.get("relation") or "")
            problems.extend(validate_link(entry, section, declarations, known_formulas))
            seen.setdefault((formula, declaration), []).append(section)
            edges.append({
                "id": edge_id(section, formula, declaration),
                "source": node_id(declaration),
                "target": formula,
                "type": relation,
                "section": section,
                "provenance": {
                    "manifest": "lab/lean-formula-links.json",
                    "section": section,
                    "review_status": entry.get("review_status"),
                    "review_note": entry.get("review_note"),
                    "assumptions": entry.get("assumptions") or [],
                    "origin": entry.get("origin") or entry.get("source"),
                },
            })
    for key, sections in seen.items():
        if len(sections) > 1:
            problems.append({"severity": "error", "code": "duplicate_link_across_sections",
                             "detail": f"{key} in {sections}"})

    by_type: dict[str, int] = {}
    for edge in edges:
        by_type[edge["type"]] = by_type.get(edge["type"], 0) + 1
    severity = {"error": 0, "warning": 0}
    for problem in problems:
        severity[problem["severity"]] = severity.get(problem["severity"], 0) + 1
    return {
        "schema": "lean-kg-proposal/v1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base_commit": index.get("base_commit"),
        "source_index": {
            "schema": index.get("schema"),
            "trust_status": index.get("trust_status"),
            "toolchain": index.get("toolchain"),
        },
        "kg_kind_extension": {
            "kind": "lean_declaration",
            "status": "proposed_not_registered",
            "required_change": "add 'lean_declaration' to KINDS in kg/kg.py and a migration in kg/migrate.py",
            "relations": sorted({r for s in SECTION_RELATIONS.values() for r in s} | {"stronger_than", "refutes", "depends_on", "derived_from", "used_by_experiment"}),
        },
        "not_written_to_canonical_kg": True,
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "declarations": len(nodes),
            "links": len(edges),
            "edges_by_type": dict(sorted(by_type.items())),
            "problems": severity,
        },
        "problems": problems,
    }


def selftest() -> int:
    index = {
        "schema": "lean-formula-index/v1", "base_commit": "a" * 40, "trust_status": "static_inventory_unverified",
        "toolchain": {"lean": "Lean 4", "mathlib_revision": "b" * 40},
        "declarations": [{
            "full_name": "Medium.demo", "kind": "theorem", "module": "Medium.Demo",
            "file": "laws/Medium/Demo.lean", "line_start": 1, "line_end": 2,
            "statement_source": "theorem demo : True", "statement_source_sha256": "c" * 64,
            "lean_statement_sha256": None, "declaration_dependencies": None, "axioms": None,
            "build_verdict": "not_run", "semantic_status": "static_source_only",
            "private_source_declaration": False,
        }],
    }
    registry = {"schema": "lean-formula-links/v1", "links": [{
        "formula_id": "F-1", "declaration": "Medium.demo", "relation": "formalizes",
        "assumptions": [], "review_status": "unreviewed", "review_note": "demo",
    }]}
    good = build_proposal(index, registry, {"F-1"})
    ok = good["stats"]["declarations"] == 1 and good["stats"]["links"] == 1 and good["stats"]["problems"]["error"] == 0
    bad_registry = {"links": [{"formula_id": "F-404", "declaration": "Medium.missing",
                               "relation": "adjacent_model", "assumptions": [],
                               "review_status": "unreviewed", "review_note": "x"}]}
    bad = build_proposal(index, bad_registry, {"F-1"})
    codes = {p["code"] for p in bad["problems"]}
    ok = ok and {"link_unknown_declaration", "link_unknown_formula", "link_relation_mismatch"} <= codes

    # These are valid review states in the canonical registry. They must be
    # preserved as provenance, not rejected as malformed and never promoted.
    status_registry = {"links": [
        {"formula_id": "F-1", "declaration": "Medium.demo", "relation": "formalizes",
         "assumptions": [], "review_status": "broken",
         "review_note": "Broken on purpose: retained for audit provenance."},
        {"formula_id": "F-2", "declaration": "Medium.demo", "relation": "formalizes",
         "assumptions": [], "review_status": "weaker",
         "review_note": "Weaker case: not the complete formula statement."},
    ]}
    statuses = build_proposal(index, status_registry, {"F-1", "F-2"})
    status_errors = [p for p in statuses["problems"] if p["code"] == "link_bad_review_status"]
    preserved = [e["provenance"]["review_status"] for e in statuses["edges"]]
    ok = ok and not status_errors and preserved == ["broken", "weaker"]
    print(f"selftest: {'OK' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=None)
    parser.add_argument("--links", type=Path, default=LINKS)
    parser.add_argument("--nodes", type=Path, default=NODES)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()

    index_path = args.index or latest_index()
    index = load_json(index_path)
    registry = load_json(args.links)
    known: set[str] = set()
    if args.nodes.exists():
        for line in args.nodes.read_text(encoding="utf-8").splitlines():
            if line.strip():
                node = json.loads(line)
                if node.get("kind") == "formula":
                    known.add(str(node.get("id")))
    proposal = build_proposal(index, registry, known)
    proposal["source_index"]["path"] = str(index_path.relative_to(ROOT) if index_path.is_relative_to(ROOT) else index_path)

    commit = str(index.get("base_commit") or "nocommit")
    out = args.output or (ROOT / "lab" / "state" / "lean-kg" / f"lean-kg-{commit[:12]}.json")
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proposal, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8")

    stats = proposal["stats"]
    print("=== lean_kg_bridge ===")
    print(f"  index:       {index_path}")
    print(f"  declarations:{stats['declarations']}")
    print(f"  edges:       {stats['links']} {stats['edges_by_type']}")
    print(f"  problems:    {stats['problems']}")
    for problem in proposal["problems"][:20]:
        print(f"    {problem['severity'].upper()} {problem['code']}: {problem['detail']}")
    print(f"  canonical KG written: {not proposal['not_written_to_canonical_kg']} (must be False)")
    print(f"  output:      {out}")
    errors = stats["problems"].get("error", 0)
    return 1 if args.strict and errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
