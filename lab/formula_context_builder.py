#!/usr/bin/env python3
"""P4: validate and freeze an experiment's formula-aware context.

The tool never invents statements, predictions, ranges, units, controls or
falsifiers. They must be supplied in a design-input file and tied to a pinned
P3 index. The output is immutable formula-context/v1; no task is published.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

try:
    from .cf_common import CFError, assert_full_git_sha, canonical_json, clean_text, load_json, sha256_bytes, write_immutable
except ImportError:  # direct script invocation
    from cf_common import CFError, assert_full_git_sha, canonical_json, clean_text, load_json, sha256_bytes, write_immutable

KNOWLEDGE = {"hypothesis", "supported", "contested", "refuted", "bounded", "superseded"}
FORMAL = {"not_started", "staged", "compiles", "proof_closed", "axioms_reviewed", "statement_reviewed", "verified_in_model", "blocked", "technical_failure"}
EMPIRICAL = {"not_evaluated", "supported", "contested", "refuted", "bounded", "inconclusive"}
SELECTIONS = {"used", "considered_but_excluded", "none_applicable"}


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise CFError(f"{field} must be a finite number")
    return float(value)


def _validate_time(value: str) -> None:
    try:
        dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CFError("created_at must be RFC3339/ISO-8601") from exc
    if not re.search(r"(?:Z|[+-]\d{2}:\d{2})$", value):
        raise CFError("created_at must include an explicit timezone")


def build_context(input_doc: dict[str, Any], index: dict[str, Any], index_sha256: str) -> dict[str, Any]:
    if input_doc.get("schema") != "formula-context-input/v1":
        raise CFError("input schema must be formula-context-input/v1")
    required = ["design_id", "created_at", "base_commit", "question", "selection", "reason", "target_system", "arms", "formulas", "controls", "prior_experiments", "contradictions", "gaps"]
    missing = [k for k in required if k not in input_doc]
    if missing:
        raise CFError(f"input missing fields: {', '.join(missing)}")
    _validate_time(clean_text(input_doc["created_at"], "created_at"))
    base_commit = clean_text(input_doc["base_commit"], "base_commit")
    assert_full_git_sha(base_commit, "base_commit")
    design_id = clean_text(input_doc["design_id"], "design_id")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", design_id):
        raise CFError("design_id must be a bounded path-safe identifier")
    if index.get("base_commit") != base_commit:
        raise CFError("design base_commit differs from pinned Lean/formula index")
    selection = input_doc.get("selection")
    if not isinstance(selection, str) or selection not in SELECTIONS:
        raise CFError("selection must be used, considered_but_excluded or none_applicable")
    if not SHA_RE.fullmatch(index_sha256):
        raise CFError("internal index SHA-256 is malformed")

    arms = input_doc["arms"]
    if not isinstance(arms, list) or not arms:
        raise CFError("arms must be a non-empty list; controls are separate")
    arm_map: dict[str, dict[str, Any]] = {}
    normalized_arms = []
    for i, arm in enumerate(arms):
        if not isinstance(arm, dict):
            raise CFError(f"arms[{i}] must be an object")
        arm_id = clean_text(arm.get("id"), f"arms[{i}].id")
        if arm_id in arm_map:
            raise CFError(f"duplicate arm id {arm_id}")
        role = arm.get("role")
        if not isinstance(role, str) or role not in {"test", "control", "baseline", "held_out"}:
            raise CFError(f"arms[{i}].role is invalid")
        normalized = {"id": arm_id, "condition": clean_text(arm.get("condition"), f"arms[{i}].condition"), "role": role}
        arm_map[arm_id] = normalized
        normalized_arms.append(normalized)

    controls = input_doc["controls"]
    if not isinstance(controls, dict) or any(not isinstance(controls.get(k), str) or not controls[k].strip() for k in ("fires", "silent", "specific")):
        raise CFError("controls must explicitly define non-empty fires, silent and specific controls")
    controls = {k: controls[k].strip() for k in ("fires", "silent", "specific")}

    formula_by_id = {x.get("formula_id"): x for x in index.get("formulas", []) if isinstance(x, dict)}
    links = index.get("links", [])
    linked_declarations: dict[str, set[str]] = {}
    for link in links:
        if isinstance(link, dict) and link.get("review_status") in {"steward_reviewed", "main_accepted"}:
            linked_declarations.setdefault(link.get("formula_id"), set()).add(link.get("declaration"))

    formulas_in = input_doc["formulas"]
    if not isinstance(formulas_in, list):
        raise CFError("formulas 