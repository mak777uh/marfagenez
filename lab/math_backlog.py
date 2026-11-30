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
            has_latex = isinstance(latex, str) 