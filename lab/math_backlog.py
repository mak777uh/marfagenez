#!/usr/bin/env python3
"""P6: rank a main-owned mathematical refinement backlog without publishing tasks.

This is a one-shot recommendation artifact. Persistence requires a fresh,
read-only idle snapshot from the existing Control Plane. The service fails
closed on missing schema or any outstanding main-owned blocker. No task is
published and no alternate queue or scheduler is created.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

try:
    from .cf_common import CFError, canonical_json, load_json, sha256_bytes, write_immutable
except ImportError:  # direct script invocation
    from cf_common import CFError, canonical_json, load_json, sha256_bytes, write_immutable


def _candidate(kind: str, refs: list[str], score: int, rationale: str, blockers: list[str] | None = None) -> dict[str, Any]:
    refs = sorted(set(x for x in refs if isinstance(x, str) and x))
    cid = "MB-" + sha256_bytes((kind + "\0" + "\0".join(refs)).encode("utf-8"))[:18]
    return {
        "candidate_id": cid,
        "kind": kind,
        "source_refs": refs,
        "priority_score": score,
        "rationale": rationale,
        "blockers": blockers or [],
        "requires_main_scientific_review": True,
        "task_published": False,
    }


def build_backlog(index: dict[str, Any], opportunities: list[dict[str, Any]]) -> dict[str, Any]:
    if index.get("schema") != "lean-formula-index/v1":
        raise CFError("index must be lean-formula-index/v1")
    formula_items = index.get("formulas", [])
    if not isinstance(formula_items, list):
        raise CFError("index.formulas must be an array")
    formulas = {x.get("formula_id"): x for x in formula_items if isinstance(x, dict) and isinstance(x.get("formula_id"), str)}
    graph_nodes_raw = index.get("graph_nodes", [])
    if not isinstance(graph_nodes_raw, list):
        raise CFError("index.graph_nodes must be an array")
    graph_nodes = [x for x in graph_nodes_raw if isinstance(x, dict)]
    links = index.get("links", [])
    if not isinstance(links, list):
        raise CFError("index.links must be an array")
    linked_ids = {x.get("formula_id") for x in links if isinstance(x, dict)}
    declaration_items = index.get("declarations", [])
    if not isinstance(declaration_items, list):
        raise CFError("index.declarations must be an array")
    declarations = {x.get("full_name"): x for x in declaration_items if isinstance(x, dict)}
    candidates: list[dict[str, Any]] = []

    for opportunity in opportunities:
        if not isinstance(opportunity, dict) or opportunity.get("schema") != "formula-opportunity/v1":
            continue
        candidate_id = opportunity.get("id") or "unknown-opportunity"
        readiness = opportunity.get("opportunity_status")
        candidate_payload = opportunity.get("candidate") if isinstance(opportunity.get("candidate"), dict) else {}
        links_payload = opportunity.get("links") if isinstance(opportunity.get("links"), dict) else {}
        kind = "formula_opportunity"
        source_ids: list[str] = []
        for field in ("kg_node_ids", "formula_ids", "claim_ids"):
            refs = links_payload.get(field, [])
            if isinstance(refs, list):
                source_ids.extend(x for x in refs if isinstance(x, str))
        linked_gap_ids = {node.get("id") for node in graph_nodes if node.get("kind") == "gap"}
        is_gap_opportunity = kind == "open_gap_bridge" or bool(linked_gap_ids.intersection(source_ids))
        if readiness == "ready_for_formalization":
            score = 98 if is_gap_opportunity else 92
            candidates.append(_candidate("integrated_formula_opportunity", [str(candidate_id), *map(str, source_ids)], score,
                "P1 detector marked this pinned integration opportunity ready; main must recheck statement, units, assumptions and provenance."))
        else:
            candidates.append(_candidate("data_completion_for_formula_opportunity", [str(candidate_id), *map(str, source_ids)], 35,
                "Opportunity remains data_pending; complete only the specific missing statement/definition/unit/assumption fields.",
                blockers=list(opportunity.get("missing_items", [])) if isinstance(opportunity.get("missing_items"), list) else ["readiness fields not supplied"]))

    for formula_id, formula in formulas.items():
        statement = formula.get("statement")
        if isinstance(statement, str) and statement.strip() and formula_id not in linked_ids:
            candidates.append(_candidate("explicit_lean_link_review", [formula_id], 58,
                "An exact graph statement has no explicit KG-to-Lean link. Check whether an existing declaration formalizes, proves under assumptions, or implements it; do not fuzzy-match names."))
        elif not isinstance(statement, str) or not statement.strip():
            latex = formula.get("latex")
            has_latex = isinstance(latex, str) and bool(latex.strip())
            units = formula.get("math_units") if isinstance(formula.get("math_units"), dict) else {}
            score = 54 if has_latex and units else 48 if has_latex else 42
            rationale = (
                "The KG already contains a source-level math.latex expression and unit annotations, but not an exact machine-readable theorem statement. Preserve the original expression; have a steward define symbols, assumptions, scope and a typed AST before Lean formalization."
                if has_latex and units else
                "The KG contains a source-level formula expression but lacks complete explicit symbol/unit metadata; resolve the original definition before formalization."
                if has_latex else
                "Formula node has no exact machine-readable statement or usable source expression; a human must resolve the source-level definition before formalization."
            )
            blockers = ["exact math.statement or data.formal_statement missing"]
            if has_latex:
                blockers.append("math.latex is descriptive source text, not a parsed AST or Lean statement")
            if not units:
                blockers.append("math.units is absent or empty; variable units require review")
            candidates.append(_candidate("formula_statement_completion", [formula_id], score, rationale, blockers))

    # Count explicit graph references and relation records; no text similarity is used.
    dependents: dict[str, set[str]] = {}
    for source_node in graph_nodes:
        source_id = source_node.get("id")
        if not isinstance(source_id, str):
            continue
        dependencies = source_node.get("dependencies", [])
        references = source_node.get("references", [])
        relations = source_node.get("relations", [])
        targets = (dependencies if isinstance(dependencies, list) else []) + (references if isinstance(references, list) else [])
        targets += [r.get("target") for r in relations if isinstance(r, dict)] if isinstance(relations, list) else []
        for target in targets:
            if isinstance(target, str) and target in formulas and source_id != target:
                dependents.setdefault(target, set()).add(source_id)
    for formula_id, formula in formulas.items():
        for relation in formula.get("relations", []) if isinstance(formula.get("relations", []), list) else []:
            if isinstance(relation, dict) and isinstance(relation.get("target"), str):
                dependents.setdefault(relation["target"], set()).add(formula_id)
    for target, refs in dependents.items():
        if target in formulas and len(refs) >= 2:
            candidates.append(_candidate("high_dependency_formula_review", [target, *refs], min(90, 68 + 4 * len(refs)),
                "Several explicit KG relations converge on this formula; review it as a dependency bottleneck. No theorem is generated automatically."))

    # Open gaps and contradictions are emitted only from explicit graph records.
    for node in graph_nodes:
        node_id = node.get("id")
        if node.get("kind") == "gap":
            status = node.get("status")
            gap_context = node.get("gap_context") if isinstance(node.get("gap_context"), dict) else {}
            if status in {"closed", "resolved", "superseded", "refuted"}:
                continue
            has_statement = isinstance(node.get("formal_statement"), str) and bool(node["formal_statement"].strip())
            if status is None:
                score = 45
                blockers = ["Gap status is absent; do not assume it is open"]
                rationale = "A Gap node has no explicit status; verify whether it remains open before prioritizing resolution."
            else:
                required_test = gap_context.get("required_test")
                missing_relation = gap_context.get("missing_relation")
                score = 88 if has_statement else 70 if isinstance(required_test, str) and required_test.strip() else 62
                blockers = [] if has_statement else ["explicit formal_statement not present"]
                parts = ["An unresolved Gap exists in the pinned KG."]
                if isinstance(missing_relation, str) and missing_relation.strip():
                    parts.append(f"Recorded missing relation: {missing_relation.strip()}.")
                if isinstance(required_test, str) and required_test.strip():
                    parts.append(f"Existing required test: {required_test.strip()}.")
                parts.append("These notes are research context only, not a formal theorem statement; main/steward must review scope, variables and falsifier.")
                rationale = " ".join(parts)
            candidates.append(_candidate("open_gap_bridge_review", [str(node_id)], score, rationale, blockers))
        for relation in node.get("relations", []) if isinstance(node.get("relations", []), list) else []:
            if isinstance(relation, dict) and relation.get("type") in {"contradicts", "refutes", "refuted_by"}:
                target = relation.get("target")
                if isinstance(target, str) and target:
                    candidates.append(_candidate("contradiction_or_counterexample_review", [str(node_id), target], 96,
                        "The pinned KG contains an explicit contradiction/refutation relation; resolve scope, units and conditions before changing any status."))
    