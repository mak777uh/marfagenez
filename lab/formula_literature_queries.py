#!/usr/bin/env python3
"""P5: turn a pinned formula-context into a primary-literature search plan.

This creates queries and an evidence-capture checklist only. It does not claim
to have found papers, execute searches, ingest citations, or modify the literature
map. Results must pass the repository's normal source-verification/map-ingest path.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from .cf_common import CFError, canonical_json, clean_text, load_json, sha256_bytes, write_immutable
except ImportError:  # direct script invocation
    from cf_common import CFError, canonical_json, clean_text, load_json, sha256_bytes, write_immutable


def _quoted(value: str) -> str:
    # Quote exact authored terminology; do not expand it with inferred synonyms.
    return '"' + re.sub(r'\s+', ' ', value.strip()).replace('"', '') + '"'


def _query_id(context_sha: str, purpose: str, text: str) -> str:
    return "LQ-" + sha256_bytes(f"{context_sha}\0{purpose}\0{text}".encode("utf-8"))[:20]


def build_plan(context: dict[str, Any], context_sha: str) -> dict[str, Any]:
    if context.get("schema") != "formula-context/v1":
        raise CFError("input must be formula-context/v1")
    if not re.fullmatch(r"[0-9a-f]{64}", context_sha):
        raise CFError("context SHA-256 is malformed")
    question = clean_text(context.get("question"), "question")
    target_system = clean_text(context.get("target_system"), "target_system")
    formulas = context.get("formulas")
    if not isinstance(formulas, list):
        raise CFError("context.formulas must be an array")
    for field in ("contradictions", "gaps"):
        values = context.get(field, [])
        if not isinstance(values, list) or any(not isinstance(x, str) for x in values):
            raise CFError(f"context.{field} must be an array of strings")
    if any(not isinstance(item, dict) for item in formulas):
        raise CFError("context.formulas items must be objects")
    queries: list[dict[str, Any]] = []

    def add(purpose: str, formula_ids: list[str], terms: list[str], rationale: str) -> None:
        compact_terms = [re.sub(r"\s+", " ", t.strip()) for t in terms if isinstance(t, str) and t.strip()]
        # Preserve source language and exact terminology; do not add model-generated terms.
        unique_terms = list(dict.fromkeys(compact_terms))
        if not unique_terms:
            return
        text = " AND ".join(_quoted(t) for t in unique_terms)
        queries.append({
            "query_id": _query_id(context_sha, purpose, text),
            "purpose": purpose,
            "query": text,
            "formula_ids": sorted(set(formula_ids)),
            "rationale": rationale,
            "primary_study_only_for_support": True,
            "capture_requirements": [
                "exact DOI/PMID/arXiv or stable publisher identifier",
                "publication title, authors, year and study type",
                "10–30 word verbatim quotation with exact page/section/table/figure locator",
                "measured object/system and experimental conditions",
                "numerical value with unit, denominator and operational definition where reported",
                "sample size, method and uncertainty where reported",
                "access_level: full_text / abstract_only / metadata_only",
                "classification: supports / refutes / qualifies / bounds / inconclusive",
            ],
        })

    used = [x for x in formulas if x.get("disposition") == "used"]
    excluded = [x for x in formulas if x.get("disposition") == "considered_but_excluded"]
    if used:
        for formula in used:
            fid = clean_text(formula.get("formula_id"), "formula_id")
            statement = clean_text(formula.get("statement"), f"{fid}.statement")
            mechanism = formula.get("mechanism", "")
            base = [target_system, statement]
            if isinstance(mechanism, str) and mechanism.strip():
                base.append(mechanism.strip())
            add("primary-mechanism-study", [fid], base,
                "Find primary studies measuring the mechanism stated in the pinned formula context.")
            variables = formula.get("variables", [])
            for variable in variables:
                if not isinstance(variable, dict):
                    continue
                terms = [target_system]
                for key in ("symbol", "definition", "unit"):
                    if isinstance(variable.get(key), str) and variable[key].strip():
                        terms.append(variable[key].strip())
                if isinstance(variable.get("range"), str) and variable["range"].strip():
                    terms.append(variable["range"].strip())
                add("parameter-range-and-operational-definition", [fid], terms,
                    "Establish measured ranges, operational definitions and units for a variable used by the formula.")
            for prediction in formula.get("predictions", []):
                if not isinstance(prediction, dict):
                    continue
                add("predicted-thres