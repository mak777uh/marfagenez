#!/usr/bin/env python3
"""Pinned, one-shot mathematical graph scout for the first Q-189 slice.

The scout only proposes crosswalks. It never writes KG, changes scientific
statuses, publishes tasks, runs Lean, or retrieves papers from the network.
A candidate is not a theorem: semantic compatibility remains review-gated.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    from .cf_common import (
        CFError, assert_full_git_sha, canonical_json, pinned_blob,
        sha256_bytes, write_immutable,
    )
except ImportError:  # direct script invocation
    from cf_common import (
        CFError, assert_full_git_sha, canonical_json, pinned_blob,
        sha256_bytes, write_immutable,
    )

ROOT = Path(__file__).resolve().parents[1]
KG_PATH = "kg/nodes.jsonl"
PILOT_PATH = "docs/MATH-PILOT-02-CLOSURE-SEPARATION.md"
PAPER_READING_PATH = "docs/FINDING-2030.md"
PAPER_CHECKER_PATH = "checks/closed_raf_organization.py"
THEOREM_FINDING_PATHS = (
    "docs/FINDING-2032.md",
    "docs/FINDING-2033.md",
    "docs/FINDING-2034.md",
    "docs/FINDING-2035.md",
)
EXTERNAL_NODE_ID = "L-113"
EXPECTED_DOI = "10.1088/1367-2630/aa9fcd"
EXPECTED_TITLE = "Autocatalytic sets and chemical organizations: modeling self-sustaining reaction networks at the origin of life"
EXPECTED_QUOTE = (
    "closed RAFs are chemical organizations, but that the converse is not necessarily true"
)
ALLOWED_FORMULA_EDGES = {"derived_from", "depends_on", "composes_with"}


def parse_jsonl(raw: bytes, source: str) -> list[dict[str, Any]]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CFError(f"{source}: source is not UTF-8") from exc
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise CFError(f"{source}:{line_no}: invalid JSON: {exc}") from exc
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise CFError(f"{source}:{line_no}: expected object with string id")
        if row["id"] in seen:
            raise CFError(f"{source}:{line_no}: duplicate id {row['id']}")
        seen.add(row["id"])
        rows.append(row)
    return rows


def _typed_symbol(symbol: str, definition: Any) -> bool:
    return (
        isinstance(symbol, str)
        and bool(symbol.strip())
        and isinstance(definition, dict)
        and isinstance(definition.get("definition"), str)
        and bool(definition["definition"].strip())
        and isinstance(definition.get("unit"), str)
        and bool(definition["unit"].strip())
    )


def formula_readiness(node: dict[str, Any]) -> dict[str, Any]:
    """Require exact, typed formula objects; LaTeX and symbol-name overlap are insufficient."""
    math = node.get("math")
    math = math if isinstance(math, dict) else {}
    missing: list[str] = []

    statement = math.get("statement")
    if not isinstance(statement, str) or not statement.strip():
        missing.append("math.statement")

    structure = math.get("structure")
    if not isinstance(structure, dict) or not structure:
        missing.append("typed math.structure AST")

    symbols = math.get("symbols")
    if not isinstance(symbols, dict) or not symbols:
        missing.append("typed math.symbols")
    else:
        invalid = sorted(
            str(name) for name, definition in symbols.items()
            if not _typed_symbol(name, definition)
        )
        if invalid:
            missing.append("symbol definitions/units: " + ", ".join(invalid[:8]))

    units = math.get("units")
    if not isinstance(units, dict) or not units:
        missing.append("math.units")
    elif isinstance(symbols, dict):
        absent_units = sorted(str(name) for name in symbols if name not in units)
        if absent_units:
            missing.append("units for symbols: " + ", ".join(absent_units[:8]))

    assumptions = math.get("assumptions")
    if not isinstance(assumptions, list):
        missing.append("explicit math.assumptions (empty list is allowed)")

    return {
        "formula_id": node["id"],
        "ready_for_semantic_composition": not missing,
        "missing": missing,
        "source_latex_present": bool(
            isinstance(math.get("latex"), str) and math["latex"].strip()
        ),
        "checked_kind": (math.get("checked") or {}).get("kind")
        if isinstance(math.get("checked"), dict) else None,
    }


def discover_formula_pairs(formulas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Suggest only explicit, machine-ready dependency edges with dimension-matched symbols."""
    by_id = {node["id"]: node for node in formulas}
    readiness = {node["id"]: formula_readiness(node) for node in formulas}
    found: dict[tuple[str, str, str], dict[str, Any]] = {}
    for source in formulas:
        if not readiness[source["id"]]["ready_for_semantic_composition"]:
            continue
        for edge in source.get("relations", []) or []:
            if not isinstance(edge, dict):
                continue
            relation = edge.get("type")
            target_id = edge.get("target")
            if relation not in ALLOWED_FORMULA_EDGES or target_id not in by_id:
                continue
            target = by_id[target_id]
            if not readiness[target_id]["ready_for_semantic_composition"]:
                continue
            left = source["math"]["symbols"]
            right = target["math"]["symbols"]
            shared = sorted(set(left) & set(right))
            compatible = [
                name for name in shared
                if left[name]["unit"] == right[name]["unit"]
            ]
            if not compatible:
                continue
            key = (source["id"], target_id, str(relation))
            found[key] = {
                "candidate_id": "MC-" + sha256_bytes(
                    "\0".join(key).encode("utf-8")
                )[:16],
                "source_formula": source["id"],
                "target_formula": target_id,
                "declared_relation": relation,
                "shared_symbols_with_exact_unit_match": compatible,
                "status": "candidate_requires_semantic_review",
                "not_a_derived_theorem": True,
                "blockers": [
                    "Shared identifiers and units do not prove semantic identity.",
                    "Assumption compatibility and the composition rule require independent review.",
                ],
            }
    return [found[key] for key in sorted(found)]


def external_evidence_card(nodes: list[dict[str, Any]], paper_reading_text: str) -> dict[str, Any]:
    node = next((row for row in nodes if row.get("id") == EXTERNAL_NODE_ID), None)
    if node is None or node.get("kind") != "claim":
        raise CFError(f"required literature node {EXTERNAL_NODE_ID} is absent or not a claim")
    data = node.get("data") if isinstance(node.get("data"), dict) else {}
    locator = data.get("locator") if isinstance(data.get("locator"), dict) else {}
    doi = locator.get("doi")
    if doi != EXPECTED_DOI:
        raise CFError(f"{EXTERNAL_NODE_ID}: DOI mismatch: {doi!r}")
    registry_level = data.get("level_kind") or "unknown"
    if not isinstance(registry_level, str):
        raise CFError(f"{EXTERNAL_NODE_ID}: invalid registry level")
    if not isinstance(node.get("text"), str) or "Hordijk" not in node["text"]:
        raise CFError(f"{EXTERNAL_NODE_ID}: unexpected literature claim text")
    if EXPECTED_DOI not in paper_reading_text or "Theorem 2" not in paper_reading_text:
        raise CFError("FINDING-2030 does not bind the primary DOI and Theorem 2 reading")
    for marker in ("papers/hordijk18-raf-cot.pdf", "fragment_read", "§2.2", "§3"):
        if marker not in paper_reading_text:
            raise CFError(f"FINDING-2030 is missing source-reading marker: {marker}")

    return {
        "schema": "external-evidence-card/v1",
        "evidence_id": "EXT-" + EXPECTED_DOI.replace("/", "-"),
        "claim_id": EXTERNAL_NODE_ID,
        "source": {
            "authors": ["Wim Hordijk", "Mike Steel", "Peter Dittrich"],
            "title": EXPECTED_TITLE,
            "journal": "New Journal of Physics",
            "volume": 20,
            "article_number": "015011",
            "published": "2018-01-29",
            "doi": EXPECTED_DOI,
            "url": "https://doi.org/" + EXPECTED_DOI,
            "exact_locator": "Section 3.1, Theoretical results, Theorem 2(ii)-(iii); Discussion §4",
            "quoted_fragment": EXPECTED_QUOTE,
            "quote_word_count": len(EXPECTED_QUOTE.split()),
            "licence": "CC BY 3.0 (publisher record)",
            "project_registry_access_status": registry_level,
            "project_registry_epistemic": node.get("epistemic"),
            "project_registry_provenance": node.get("provenance"),
            "project_registry_artifact_sha256": (
                data.get("artifact_sha256")
                if isinstance(data.get("artifact_sha256"), str) else None
            ),
            "prior_project_reading_record": {
                "finding": "FINDING-2030",
                "path": PAPER_READING_PATH,
                "read_scope": "§2.2 closure property (CP) and §3 Theorem 2 plus opening of proof",
                "pdf_path": "papers/hordijk18-raf-cot.pdf",
                "pdf_sha256": "4003cb107da8b334bee638a028843b88e906c53fb24b9373e34ccd0a0e33ad42",
                "pdf_bytes": 1159597,
                "pdf_pages": 14,
                "full_article_reviewed": False,
                "scope_note": "The project record documents a partial/fragment read; this card does not upgrade it to full-text examined.",
            },
        },
        "result": {
            "type": "formal_qualitative_relation",
            "value": {
                "sufficient_direction": "ClosedRAF(R') => Organization(O(R'))",
                "converse": "Organization(O) does not generally imply a corresponding closed RAF",
            },
            "units": "not_applicable: logical/theoretical result",
            "conditions": [
                "The paper's catalytic reaction system (CRS) and corresponding reaction network (RN).",
                "RAF and closed-RAF definitions as stated by the authors.",
                "O(R') is the food set plus molecules produced by reactions in R'.",
            ],
            "controls": "not_applicable: theoretical result; Theorem 2(iii) supplies a mathematical non-converse construction",
            "uncertainty": "No statistical uncertainty; transfer to a different RAF implementation is unverified.",
            "raw_data": "not_applicable to the theorem; the paper separately illustrates its procedure on binary-polymer reaction networks.",
            "method": "Mathematical proof in Theorem 2; accompanying computational illustration is not treated as empirical validation here.",
            "access_level": "publisher record is open access; repository's prior examination level remains explicitly recorded above.",
        },
        "limitations": [
            "This is not evidence that the project's raf_source predicate is formally equivalent to the paper's RAF definition.",
            "The paper's Organization is not the project's DynamicOrg reachability proxy.",
            "The result does not imply persistence, perturbation robustness, organismal viability, or open-ended evolution.",
            "A qualitative theorem is not a numerical biological measurement.",
        ],
        "epistemic_status": "primary_source_theoretical_comparator",
        "not_a_claim_update": True,
    }


def build_report(commit: str, nodes: list[dict[str, Any]], pilot_text: str,
                 kg_raw: bytes, source_raw: dict[str, bytes]) -> dict[str, Any]:
    paper_reading_text = source_raw[PAPER_READING_PATH].decode("utf-8")
    checker_text = source_raw[PAPER_CHECKER_PATH].decode("utf-8")
    history_texts = {path: raw.decode("utf-8") for path, raw in source_raw.items()
                     if path in THEOREM_FINDING_PATHS}
    pilot_raw = source_raw[PILOT_PATH]
    formulas = [row for row in nodes if row.get("kind") == "formula"]
    if not formulas:
        raise CFError("pinned KG contains no formula nodes")
    readiness = [formula_readiness(row) for row in formulas]
    ready = sum(1 for row in readiness if row["ready_for_semantic_composition"])

    # Pin the local witness rather than reconstructing it from a summary.
    required_phrases = [
        "22 002",
        "176 016",
        "DynamicOrg",
        "RAF",
        "14 603",
        "2 357",
        "350",
        "raf_source",
    ]
    absent = [phrase for phrase in required_phrases if phrase not in pilot_text]
    if absent:
        raise CFError("MATH-PILOT-02 no longer contains expected reviewed scope markers: " + ", ".join(absent))

    evidence = external_evidence_card(nodes, paper_reading_text)
    composition = {
        "composition_id": "MATH-CROSSWALK-COT-RAF-DYNAMIC-001",
        "kind": "cross_source_semantic_composition",
        "status": "candidate",
        "internal_source": {
            "path": PILOT_PATH,
            "sha256": sha256_bytes(pilot_raw),
            "scope": "exact finite classes A/B only",
            "reported_scope": {
                "reaction_networks": 22002,
                "carrier_cases": 176016,
                "independent_exact_solver_pairs": 176016,
                "solver_mismatches": 0,
            },
            "local_relation": "DynamicOrg does not imply the project's raf_source predicate in the declared finite classes",
            "reported_nonconverse_cases": 14603,
            "reported_static_org_mass_raf_not_dynamic_fix_cases": 2357,
            "zero_enabled_boundary_cases_reported_separately": 350,
            "positive_control": "The pilot's uncatalyzed ∅→A example is step-reachable as an Organization but is not accepted by raf_source.",
            "nonbootstrap_witness": "The catalyzed ∅→A reaction with catalyst A is statically Organization/MassMaintaining/raf_source on carrier {A}, but the empty food set never enables it under step.",
            "evidence_status": "computationally_verified_within_declared_classes",
        },
        "external_source": {
            "evidence_id": evidence["evidence_id"],
            "theorem_locator": evidence["source"]["exact_locator"],
            "formal_relation": evidence["result"]["value"],
        },
        "synthesis": (
            "The external theorem distinguishes closed RAF from chemical organization; "
            "the project's finite pilot supplies in-project non-converse witnesses for its "
            "own raf_source predicate and DynamicOrg reachability proxy, and separately finds "
            "static Organization/MassMaintaining/raf_source carriers that do not bootstrap "
            "from the empty food set. This is consistent with the paper's distinction but is "
            "not a reproduction of its theorem or a proof that the definitions coincide."
        ),
        "what_is_not_derived": [
            "No implication between the paper's closed RAF and project DynamicOrg is asserted.",
            "No equivalence between the paper's RAF and project raf_source is asserted.",
            "No universal theorem outside the enumerated project classes is asserted.",
        ],
        "next_cheapest_falsifier": (
            "Write an explicit symbol/predicate projection between the paper's CRS/RN definitions "
            "and the project's raf_source, Organization and step operators; then run the exact "
            "finite comparison on a shared reaction-network class with a named counterexample arm."
        ),
        "discovery_validation_split": {
            "discovery": "The internal finite enumeration and external Theorem 2 are joined here as a candidate crosswalk.",
            "validation": "No independent project implementation of the paper's exact definitions has yet been run; this comparison is not cross-domain validation.",
        },
    }

    return {
        "schema": "math-graph-scout-report/v1",
        "base_commit": commit,
        "inputs": {
            KG_PATH: sha256_bytes(kg_raw),
            PILOT_PATH: sha256_bytes(pilot_raw),
        },
        "formula_inventory": {
            "total": len(formulas),
            "exact_machine_ready": ready,
            "data_pending": len(formulas) - ready,
            "readiness": readiness,
            "composition_candidates": discover_formula_pairs(formulas),
            "policy": "No name-only, LaTeX-only or dimensionally ambiguous composition is promoted.",
        },
        "compositions": [composition],
        "external_evidence_cards": [evidence],
        "limitations": [
            "This scout is a deterministic one-shot read-only pass, not a daemon or task publisher.",
            "The external card is a theoretical comparator, not an empirical numerical measurement.",
            "Formula inventory readiness is computed from explicit machine-readable fields only.",
            "No canonical KG nodes, formula records, Lean laws or epistemic statuses are changed.",
        ],
    }


def selftest() -> int:
    valid = {
        "id": "F-A", "kind": "formula",
        "math": {
            "statement": "y = a*x",
            "structure": {"op": "mul", "args": [{"symbol": "a"}, {"symbol": "x"}]},
            "symbols": {
                "a": {"definition": "rate coefficient", "unit": "1/s"},
                "x": {"definition": "resource amount", "unit": "g"},
                "y": {"definition": "rate", "unit": "g/s"},
            },
            "units": {"a": "1/s", "x": "g", "y": "g/s"},
            "assumptions": [],
        },
        "relations": [{"type": "derived_from", "target": "F-B"}],
    }
    invalid = {
        "id": "F-B", "kind": "formula",
        "math": {
            "latex": "z = a*x", "structure": "", "units": {"x": "g"},
            "assumptions": [],
        },
        "relations": [],
    }
    if formula_readiness(valid)["ready_for_semantic_composition"]:
        print("  OK  exact typed formula accepted")
    else:
        print("  FAIL exact typed formula rejected")
        return 1
    if not formula_readiness(invalid)["missing"]:
        print("  FAIL incomplete formula incorrectly ready")
        return 1
    if discover_formula_pairs([valid, invalid]):
        print("  FAIL LaTeX-only endpoint promoted into composition")
        return 1
    # A same-name variable with incompatible units must not become a bridge.
    other = json.loads(json.dumps(valid))
    other["id"] = "F-C"
    other["math"]["symbols"]["x"]["unit"] = "s"
    other["math"]["units"]["x"] = "s"
    other["relations"] = []
    valid["relations"] = [{"type": "derived_from", "target": "F-C"}]
    if discover_formula_pairs([valid, other]):
        print("  FAIL dimensionally incompatible edge promoted")
        return 1
    quote_words = len(EXPECTED_QUOTE.split())
    if quote_words > 25 or EXPECTED_DOI not in "https://doi.org/" + EXPECTED_DOI:
        print("  FAIL external citation contract")
        return 1
    print("  OK  incomplete/LaTeX-only formulas remain data_pending")
    print("  OK  unit mismatch blocks semantic composition")
    print("  OK  primary-source quote stays within per-source limit")
    print("selftest: ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--commit", default=None, help="full pinned commit; defaults to current HEAD")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    try:
        repo = args.repo.resolve()
        commit = args.commit or subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
        ).strip()
        assert_full_git_sha(commit)
        kg_raw = pinned_blob(repo, commit, KG_PATH)
        pilot_raw = pinned_blob(repo, commit, PILOT_PATH)
        nodes = parse_jsonl(kg_raw, KG_PATH)
        pilot_text = pilot_raw.decode("utf-8")
        report = build_report(commit, nodes, pilot_text, kg_raw, pilot_raw)
        payload = canonical_json(report) + b"\n"
        digest = sha256_bytes(payload)
        default_name = f"scout-{commit[:12]}-{digest[:12]}.json"
        output = args.output or repo / "lab/state/math-scout" / default_name
        if not output.is_absolute():
            output = repo / output
        print(json.dumps({
            "schema": report["schema"],
            "base_commit": commit,
            "formula_count": report["formula_inventory"]["total"],
            "machine_ready_formulas": report["formula_inventory"]["exact_machine_ready"],
            "formula_composition_candidates": len(report["formula_inventory"]["composition_candidates"]),
            "crosswalk_candidates": len(report["compositions"]),
            "external_evidence_cards": len(report["external_evidence_cards"]),
            "sha256": digest,
            "output": str(output),
            "trust_status": "candidate_only_no_canonical_mutations",
        }, ensure_ascii=False, indent=2))
        if not args.dry_run:
            write_immutable(output, payload, repo)
        return 0
    except (CFError, OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        print(f"math_graph_scout: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
