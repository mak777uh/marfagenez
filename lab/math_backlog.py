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
    reviewed_link_statuses = {"steward_reviewed", "main_accepted"}
    links_by_formula: dict[str, list[dict[str, Any]]] = {}
    for link in links:
        if not isinstance(link, dict):
            continue
        formula_id = link.get("formula_id")
        if not isinstance(formula_id, str) or not formula_id:
            continue
        links_by_formula.setdefault(formula_id, []).append(link)
    linked_gap_ids = {node.get("id") for node in graph_nodes if node.get("kind") == "gap"}
    allowed_opportunity_statuses = {
        "hypothesis", "data_pending", "ready_for_formalization", "formalized", "closed"
    }
    for opportunity in opportunities:
        if not isinstance(opportunity, dict) or opportunity.get("schema") != "formula-opportunity/v1":
            continue
        candidate_id = opportunity.get("id") or "unknown-opportunity"
        readiness = opportunity.get("opportunity_status")
        if readiness not in allowed_opportunity_statuses:
            raise CFError(f"opportunity {candidate_id}: invalid opportunity_status {readiness!r}")
        # Terminal records must not re-enter the active research backlog.
        if readiness in {"formalized", "closed"}:
            continue
        links_payload = opportunity.get("links") if isinstance(opportunity.get("links"), dict) else {}
        source_ids: list[str] = []
        for field in ("kg_node_ids", "formula_ids", "claim_ids"):
            refs = links_payload.get(field, [])
            if isinstance(refs, list):
                source_ids.extend(x for x in refs if isinstance(x, str))
        is_gap_opportunity = bool(linked_gap_ids.intersection(source_ids))
        if readiness == "ready_for_formalization":
            score = 98 if is_gap_opportunity else 92
            candidates.append(_candidate("integrated_formula_opportunity", [str(candidate_id), *map(str, source_ids)], score,
                "P1 detector marked this pinned integration opportunity ready; main must recheck statement, units, assumptions and provenance."))
        else:
            candidates.append(_candidate("data_completion_for_formula_opportunity", [str(candidate_id), *map(str, source_ids)], 35,
                f"Opportunity status is {readiness}; complete only the specific missing statement/definition/unit/assumption fields.",
                blockers=list(opportunity.get("missing_items", [])) if isinstance(opportunity.get("missing_items"), list) else ["readiness fields not supplied"]))

    for formula_id, formula in formulas.items():
        statement = formula.get("statement")
        formula_links = links_by_formula.get(formula_id, [])
        pending_links = [
            link for link in formula_links
            if link.get("review_status") not in reviewed_link_statuses
        ]
        for link in pending_links:
            declaration = link.get("declaration")
            if isinstance(declaration, str) and declaration.strip():
                candidates.append(_candidate("pending_lean_link_review", [formula_id, declaration], 72,
                    "An explicit KG-to-Lean relation exists but is not steward-reviewed or main-accepted. Review its exact statement, assumptions and relation type before P4 may consume it."))
        if isinstance(statement, str) and statement.strip() and not formula_links:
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

on."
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
    for formula_id, formula in formulas.items():
        for relation in formula.get("relations", []):
            if isinstance(relation, dict) and relation.get("type") in {"contradicts", "refutes", "refuted_by"}:
                target = relation.get("target")
                if isinstance(target, str) and target:
                    candidates.append(_candidate("contradiction_or_counterexample_review", [formula_id, target], 96,
                        "The pinned KG contains an explicit contradiction/refutation relation; resolve scope, units and conditions before changing any status."))

    # A possible bridge is merely a review suggestion, based on explicit shared symbol IDs.
    symbol_users: dict[str, set[str]] = {}
    for formula_id, formula in formulas.items():
        symbols = formula.get("math_symbols", {})
        if isinstance(symbols, dict):
            for symbol in symbols:
                if isinstance(symbol, str):
                    symbol_users.setdefault(symbol, set()).add(formula_id)
    pair_counts: dict[tuple[str, str], set[str]] = {}
    for symbol, users in symbol_users.items():
        ordered = sorted(users)
        for i, left in enumerate(ordered):
            for right in ordered[i + 1:]:
                pair_counts.setdefault((left, right), set()).add(symbol)
    for (left, right), shared in pair_counts.items():
        if len(shared) >= 2 and formulas[left].get("statement") and formulas[right].get("statement"):
            candidates.append(_candidate("candidate_bridge_review", [left, right], 66 + min(8, len(shared)),
                "Two exact formula nodes share at least two explicitly declared symbol IDs. This is only a prompt for a human bridge-theorem design, not evidence of a valid implication."))

    # Static-only P3 index intentionally has no axiom/build verdict, so no Lean audit PASS/FAIL is inferred.
    for declaration in declarations.values():
        if declaration.get("axioms") is not None or declaration.get("build_verdict") not in {None, "not_run"}:
            candidates.append(_candidate("lean_axiom_and_build_audit", [str(declaration.get("full_name"))], 72,
                "Lean semantic metadata exists; independent steward should review the axiom closure and pinned build result."))

    dedup: dict[str, dict[str, Any]] = {}
    for candidate in candidates:
        existing = dedup.get(candidate["candidate_id"])
        if existing is None or candidate["priority_score"] > existing["priority_score"]:
            dedup[candidate["candidate_id"]] = candidate
    ranked = sorted(dedup.values(), key=lambda x: (-x["priority_score"], x["kind"], x["candidate_id"]))
    return {
        "schema": "math-refinement-backlog/v1",
        "base_commit": index.get("base_commit"),
        "lean_index_sha256": index.get("artifact_sha256"),
        "ranked_candidates": ranked,
        "queue_effects": "none",
        "task_publication": "main_only_after_review",
        "limitations": [
            "This ranking is a deterministic triage heuristic, not scientific truth or an autonomous scheduler.",
            "No task is created, claimed, published, assigned or integrated.",
            "P3 static-only Lean index cannot support axiom closure or build verdict conclusions.",
            "Bridge suggestions are not mathematical implications; a human must formulate and prove the exact statement.",
            "The CLI asks the existing Control Plane for a read-only idle snapshot; the ranking function itself does not inspect queue state.",
        ],
    }



def default_backlog_path(repo: Path, base_commit: Any, backlog_sha256: str) -> Path:
    """Name an immutable backlog by both its graph base and exact snapshot hash.

    The same input snapshot replays to the same path; a later idle snapshot or
    changed ranking produces a different path rather than an immutable-write
    conflict at a commit-only filename.
    """
    if (
        not isinstance(backlog_sha256, str)
        or len(backlog_sha256) != 64
        or any(char not in "0123456789abcdef" for char in backlog_sha256)
    ):
        raise CFError("backlog_sha256 must be a lowercase SHA-256 digest")
    base = base_commit[:12] if isinstance(base_commit, str) and base_commit else "unknown"
    return repo / "lab/state/math-backlog" / f"backlog-{base}-{backlog_sha256[:12]}.json"


def _read_idle_snapshot(db_path: Path) -> dict[str, Any]:
    # Direct-script invocation sets sys.path[0] to lab/, not the repository root.
    # Add the existing project root so we can import the one authoritative service.
    repo_root = Path(__file__).resolve().parents[1]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    # Read-only Control Plane query. No alternate queue or scheduler is created.
    try:
        from lab.service.v2_ops import ControlPlane2
    except ImportError as exc:
        raise CFError("ControlPlane2 is unavailable; cannot prove main idleness") from exc
    cp = ControlPlane2(db_path)
    try:
        return cp.refinement_idle_snapshot()
    finally:
        cp.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--opportunities", type=Path, default=Path("lab/state/formula-opportunities/candidates"))
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--db", type=Path, default=Path(os.environ.get("LAB_DB", "lab/state/control.db")))
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--require-idle", action="store_true", help="query the existing Control Plane and require zero main blockers before persistence")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        repo = args.repo.resolve()
        raw_index = args.index.read_bytes()
        index = json.loads(raw_index)
        candidates: list[dict[str, Any]] = []
        op_dir = args.opportunities if args.opportunities.is_absolute() else repo / args.opportunities
        if op_dir.exists():
            if op_dir.is_symlink() or not op_dir.is_dir():
                raise CFError("opportunities path must be a real directory")
            for path in sorted(op_dir.glob("*.json")):
                if path.is_symlink() or not path.is_file():
                    raise CFError(f"unsafe opportunity artifact: {path}")
                candidates.append(load_json(path))
        backlog = build_backlog(index, candidates)
        backlog["lean_index_sha256"] = sha256_bytes(raw_index)
        idle_snapshot = None
        if args.require_idle:
            idle_snapshot = _read_idle_snapshot(args.db if args.db.is_absolute() else repo / args.db)
            backlog["idle_snapshot"] = idle_snapshot
        elif not args.dry_run:
            raise CFError("refusing to persist backlog without --require-idle; a manual boolean is not an idle check")
        payload_without_hash = dict(backlog)
        backlog["backlog_sha256"] = sha256_bytes(canonical_json(payload_without_hash))
        payload = canonical_json(backlog) + b"\n"
        out = args.output or default_backlog_path(repo, index.get("base_commit"), backlog["backlog_sha256"])
        if not out.is_absolute():
            out = repo / out
        print(json.dumps({"schema": backlog["schema"], "candidate_count": len(backlog["ranked_candidates"]), "top": backlog["ranked_candidates"][:5], "idle_snapshot": idle_snapshot, "output": str(out)}, ensure_ascii=False, indent=2))
        if not args.dry_run:
            if not args.require_idle:
                raise CFError("refusing to persist backlog without a live Control Plane idle snapshot")
            if not idle_snapshot or idle_snapshot.get("idle") is not True:
                raise CFError("main is not idle according to Control Plane; no backlog artifact written")
            write_immutable(out, payload, repo)
        return 0
    except (CFError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"math_backlog: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
