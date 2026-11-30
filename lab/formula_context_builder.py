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
        raise CFError("formulas must be a list")
    if selection == "none_applicable" and formulas_in:
        raise CFError("none_applicable requires an empty formulas list")
    if selection == "used" and not formulas_in:
        raise CFError("used requires at least one explicitly selected formula")
    if selection == "considered_but_excluded" and not formulas_in:
        raise CFError("considered_but_excluded requires the excluded formulas to be listed")

    normalized_formulas: list[dict[str, Any]] = []
    formula_ids_seen: set[str] = set()
    predictions_by_formula: dict[str, dict[str, dict[str, Any]]] = {}
    for i, item in enumerate(formulas_in):
        if not isinstance(item, dict):
            raise CFError(f"formulas[{i}] must be an object")
        formula_id = clean_text(item.get("formula_id"), f"formulas[{i}].formula_id")
        if formula_id in formula_ids_seen:
            raise CFError(f"duplicate formula id {formula_id}")
        formula_ids_seen.add(formula_id)
        source_formula = formula_by_id.get(formula_id)
        if source_formula is None:
            raise CFError(f"formula is absent from pinned graph/index: {formula_id}")
        statement = source_formula.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            raise CFError(f"{formula_id} has no exact statement in pinned graph; it cannot enter a used context")
        disposition = item.get("disposition")
        expected_disposition = "used" if selection == "used" else "considered_but_excluded"
        if disposition != expected_disposition:
            raise CFError(f"{formula_id}: disposition must be {expected_disposition}")
        if (not isinstance(item.get("knowledge_status"), str) or item.get("knowledge_status") not in KNOWLEDGE
                or not isinstance(item.get("formal_status"), str) or item.get("formal_status") not in FORMAL
                or not isinstance(item.get("empirical_status"), str) or item.get("empirical_status") not in EMPIRICAL):
            raise CFError(f"{formula_id}: knowledge/formal/empirical statuses must be explicit and from their independent enums")
        declarations = item.get("lean_declarations", [])
        if not isinstance(declarations, list) or any(not isinstance(x, str) or x not in linked_declarations.get(formula_id, set()) for x in declarations):
            raise CFError(f"{formula_id}: lean_declarations must be explicit steward-reviewed links in the pinned P3 manifest")
        units = item.get("units", [])
        ranges = item.get("parameter_ranges", [])
        preconditions = item.get("preconditions", [])
        if not isinstance(units, list) or any(not isinstance(x, str) or not x.strip() for x in units):
            raise CFError(f"{formula_id}.units must be a list of explicit unit strings (use 'dimensionless' where appropriate)")
        if not isinstance(ranges, list) or any(not isinstance(x, str) or not x.strip() for x in ranges):
            raise CFError(f"{formula_id}.parameter_ranges must be a list of explicit ranges")
        if not isinstance(preconditions, list) or any(not isinstance(x, str) or not x.strip() for x in preconditions):
            raise CFError(f"{formula_id}.preconditions must be a list of explicit assumptions")
        variables = item.get("variables", [])
        if disposition == "used":
            if not isinstance(variables, list) or not variables:
                raise CFError(f"{formula_id}: used formula requires typed variable definitions")
            variable_symbols: set[str] = set()
            variable_units: set[str] = set()
            for j, variable in enumerate(variables):
                if not isinstance(variable, dict):
                    raise CFError(f"{formula_id}.variables[{j}] must be an object")
                symbol = clean_text(variable.get("symbol"), f"{formula_id}.variables[{j}].symbol")
                clean_text(variable.get("definition"), f"{formula_id}.variables[{j}].definition")
                unit = clean_text(variable.get("unit"), f"{formula_id}.variables[{j}].unit")
                if symbol in variable_symbols:
                    raise CFError(f"{formula_id}: duplicate variable symbol {symbol}")
                variable_symbols.add(symbol)
                variable_units.add(unit)
            if not variable_units.issubset(set(units)):
                raise CFError(f"{formula_id}: units list must include every variable unit")
            if not preconditions:
                raise CFError(f"{formula_id}: preconditions must state assumptions or explicitly say there are none")
        else:
            clean_text(item.get("exclusion_reason"), f"{formula_id}.exclusion_reason")
        predictions = item.get("predictions", [])
        normalized_predictions = []
        pred_map: dict[str, dict[str, Any]] = {}
        if disposition == "used":
            if not isinstance(predictions, list) or len(predictions) != len(arm_map):
                raise CFError(f"{formula_id}: exactly one prediction is required for every arm")
            for j, prediction in enumerate(predictions):
                if not isinstance(prediction, dict):
                    raise CFError(f"{formula_id}.predictions[{j}] must be an object")
                arm_id = clean_text(prediction.get("arm_id"), f"{formula_id}.predictions[{j}].arm_id")
                if arm_id not in arm_map or arm_id in pred_map:
                    raise CFError(f"{formula_id}: prediction arm id is absent or duplicated: {arm_id}")
                metric = clean_text(prediction.get("metric"), f"{formula_id}.predictions[{j}].metric")
                unit = clean_text(prediction.get("unit"), f"{formula_id}.predictions[{j}].unit")
                value = _finite_number(prediction.get("value"), f"{formula_id}.predictions[{j}].value")
                uncertainty = _finite_number(prediction.get("uncertainty"), f"{formula_id}.predictions[{j}].uncertainty")
                if uncertainty < 0:
                    raise CFError("prediction uncertainty must be non-negative")
                normalized_prediction = {
                    "arm_id": arm_id, "condition": arm_map[arm_id]["condition"],
                    "metric": metric, "value": value, "unit": unit,
                    "uncertainty": uncertainty,
                    "prediction": clean_text(prediction.get("prediction"), f"{formula_id}.predictions[{j}].prediction"),
                    "falsifier": clean_text(prediction.get("falsifier"), f"{formula_id}.predictions[{j}].falsifier"),
                }
                pred_map[arm_id] = normalized_prediction
                normalized_predictions.append(normalized_prediction)
            if set(pred_map) != set(arm_map):
                raise CFError(f"{formula_id}: predictions do not cover all experimental arms")
        normalized_formulas.append({
            "formula_id": formula_id,
            "statement": statement.strip(),
            "statement_sha256": sha256_bytes(" ".join(statement.split()).encode("utf-8")),
            "knowledge_status": item["knowledge_status"],
            "formal_status": item["formal_status"],
            "empirical_status": item["empirical_status"],
            "units": sorted(set(units)),
            "parameter_ranges": ranges,
            "preconditions": preconditions,
            "lean_declarations": declarations,
            "predictions": [
                {"condition": p["condition"], "prediction": p["prediction"], "falsifier": p["falsifier"], "arm_id": p["arm_id"], "metric": p["metric"], "value": p["value"], "unit": p["unit"], "uncertainty": p["uncertainty"]}
                for p in sorted(normalized_predictions, key=lambda x: x["arm_id"])
            ],
            "variables": variables,
            "mechanism": item.get("mechanism", ""),
            "disposition": disposition,
            **({"exclusion_reason": item["exclusion_reason"].strip()} if disposition == "considered_but_excluded" else {}),
        })
        if disposition == "used":
            predictions_by_formula[formula_id] = pred_map

    falsifier = input_doc.get("falsifier")
    if selection == "used":
        if not isinstance(falsifier, dict) or falsifier.get("pre_registered") is not True:
            raise CFError("used context requires a pre_registered falsifier object")
        for field in ("metric", "criterion", "unit", "decision_rule"):
            clean_text(falsifier.get(field), f"falsifier.{field}")
        _finite_number(falsifier.get("threshold"), "falsifier.threshold")
        if len(predictions_by_formula) > 1:
            divergence = input_doc.get("distinguishability")
            if not isinstance(divergence, dict):
                raise CFError("multiple used formulas require an explicit distinguishability rule")
            metric = clean_text(divergence.get("metric"), "distinguishability.metric")
            unit = clean_text(divergence.get("unit"), "distinguishability.unit")
            minimum = _finite_number(divergence.get("minimum_abs_difference"), "distinguishability.minimum_abs_difference")
            if minimum <= 0:
                raise CFError("minimum_abs_difference must be > 0")
            formula_ids = sorted(predictions_by_formula)
            separating_arms: set[str] = set()
            for i, left_id in enumerate(formula_ids):
                for right_id in formula_ids[i + 1:]:
                    left, right = predictions_by_formula[left_id], predictions_by_formula[right_id]
                    if set(left) != set(right):
                        raise CFError("competing formulas have different prediction arms")
                    for arm_id in left:
                        a, b = left[arm_id], right[arm_id]
                        if a["metric"] != metric or b["metric"] != metric or a["unit"] != unit or b["unit"] != unit:
                            raise CFError("competing formula predictions must share the declared metric and unit")
                        if abs(a["value"] - b["value"]