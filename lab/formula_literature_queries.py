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
            parameter_ranges = formula.get("parameter_ranges", [])
            if (
                not isinstance(parameter_ranges, list)
                or not parameter_ranges
                or any(not isinstance(value, str) or not value.strip() for value in parameter_ranges)
            ):
                raise CFError(f"{fid}.parameter_ranges must contain explicit ranges or an explicit not-applicable note")
            for parameter_range in parameter_ranges:
                add("parameter-range-and-operational-definition", [fid], [target_system, parameter_range],
                    "Check the exact parameter range recorded in the immutable experiment context against primary measurements and operational definitions.")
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
                add("predicted-threshold-or-counterexample", [fid], [
                    target_system,
                    str(prediction.get("condition", "")),
                    str(prediction.get("prediction", "")),
                    str(prediction.get("falsifier", "")),
                ], "Seek primary observations near the predicted boundary and conditions that could falsify it.")
            for precondition in formula.get("preconditions", []):
                add("assumption-boundary", [fid], [target_system, str(precondition)],
                    "Test whether the stated precondition is actually satisfied in the biological/physical system.")

        # Explicit cross-formula contrasts: never invent an alternative functional form.
        if len(used) > 1:
            for i, left in enumerate(used):
                for right in used[i + 1:]:
                    add("competing-formula-discrimination", [clean_text(left.get("formula_id"), "formula_id"), clean_text(right.get("formula_id"), "formula_id")], [
                        target_system, left["statement"], right["statement"],
                        str(context.get("distinguishability", {}).get("metric", "")),
                    ], "Look for a primary study whose conditions separate the two explicitly listed predictions.")
    else:
        # A no-applicable / excluded context still produces a grounded gap-search plan.
        add("research-question-gap", [], [target_system, question],
            "Search primary research for definitions, mechanisms or measurements needed to decide formula applicability.")
    for formula in excluded:
        fid = clean_text(formula.get("formula_id"), "excluded formula_id")
        source_expression = formula.get("statement") or formula.get("source_latex")
        if not isinstance(source_expression, str) or not source_expression.strip():
            raise CFError(f"excluded formula {fid} has neither an exact statement nor preserved source LaTeX")
        add("excluded-formula-boundary", [fid], [target_system, source_expression, str(formula.get("exclusion_reason", ""))],
            "Find primary evidence that tests the recorded reason for excluding this formula and identifies its boundary of applicability.")

    for contradiction in context.get("contradictions", []):
        add("contradiction-check", [], [target_system, str(contradiction)],
            "Locate primary evidence that can resolve or bound the recorded contradiction.")
    for gap in context.get("gaps", []):
        add("gap-resolution", [], [target_system, str(gap)],
            "Find primary observations or derivations addressing the explicitly recorded gap.")

    # Stable de-duplication when the same query emerges from multiple formulas.
    dedup: dict[str, dict[str, Any]] = {}
    for item in queries:
        existing = dedup.get(item["query_id"])
        if existing:
            existing["formula_ids"] = sorted(set(existing["formula_ids"]) | set(item["formula_ids"]))
        else:
            dedup[item["query_id"]] = item
    ordered = sorted(dedup.values(), key=lambda x: (x["purpose"], x["query_id"]))
    return {
        "schema": "formula-literature-query-plan/v1",
        "formula_context_sha256": context_sha,
        "base_commit": context.get("base_commit"),
        "question": question,
        "target_system": target_system,
        "source_policy": {
            "support_requires_primary_study": True,
            "reviews_may_only_be_used_for_reference_discovery": True,
            "abstract_only_must_not_be_reported_as_full_text": True,
            "no_result_is_created_by_query_generation": True,
        },
        "queries": ordered,
        "limitations": [
            "This artifact contains search prompts, not retrieved sources or evidence.",
            "No DOI, PMID, author, publication, quotation, value or locator is inferred or invented.",
            "Reviews may help discover primary sources but do not substitute for primary support.",
            "All evidence must return through the existing literature map intake and validation path.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("context", type=Path)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        repo = args.repo.resolve()
        raw = args.context.read_bytes()
        context = json.loads(raw)
        plan = build_plan(context, sha256_bytes(raw))
        payload = canonical_json(plan) + b"\n"
        output = args.output or repo / "lab/state/literature-query-plans" / f"{plan['formula_context_sha256'][:16]}.json"
        if not output.is_absolute():
            output = repo / output
        print(json.dumps({"schema": plan["schema"], "query_count": len(plan["queries"]), "context_sha256": plan["formula_context_sha256"], "output": str(output)}, ensure_ascii=False, indent=2))
        if not args.dry_run:
            write_immutable(output, payload, repo)
        return 0
    except (CFError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"formula_literature_queries: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
