"""P1 Continuous Formalization: deterministic KG -> formula-opportunity detector.

This is a one-shot consumer. It reads only committed Integration.finish events,
compares pinned kg/nodes.jsonl snapshots, writes immutable candidate artifacts,
and acknowledges an event only after all outputs have been durably written.

It never edits kg/, publishes tasks, changes scientific statuses, or executes Lean.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
CONSUMER_DEFAULT = "formula-opportunity-detector"
DETECTOR_VERSION = "1.0.0"
KNOWN_RELATIONS = {"supports", "refutes", "qualifies", "bounds", "motivates", "contradicts"}
EVIDENCE_KINDS = {"literature", "experiment", "simulation", "analytical", "formal", "observation"}


class DetectorError(RuntimeError):
    """A pinned input or durable output could not be trusted."""


def run_pinned_math_scout(repo_root: Path, commit: str, dry_run: bool) -> dict[str, Any]:
    """Build the math crosswalk on one exact commit, or explicitly skip pre-scout snapshots."""
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise DetectorError(f"invalid pinned math scout commit: {commit!r}")

    try:
        commit_check = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--verify", f"{commit}^{{commit}}"],
            check=False, capture_output=True, timeout=30,
        )
        if commit_check.returncode != 0:
            detail = commit_check.stderr.decode("utf-8", errors="replace").strip()
            raise DetectorError(f"pinned integration commit is unavailable: {detail}")

        code_paths = ("lab/math_graph_scout.py", "lab/cf_common.py")
        for code_path in code_paths:
            pinned_source = subprocess.run(
                ["git", "-C", str(repo_root), "show", f"{commit}:{code_path}"],
                check=False, capture_output=True, timeout=30,
            )
            if pinned_source.returncode != 0:
                status = (
                    "skipped_snapshot_predates_math_scout"
                    if code_path == "lab/math_graph_scout.py"
                    else "skipped_snapshot_missing_scout_dependency"
                )
                return {
                    "schema": "math-graph-scout-skip/v1",
                    "status": status,
                    "base_commit": commit,
                    "reason": f"{code_path} is absent from the pinned integration commit",
                }

            try:
                runtime_source = (repo_root / code_path).read_bytes()
            except OSError as exc:
                raise DetectorError(f"cannot read runtime scout source {code_path}: {exc}") from exc
            if runtime_source != pinned_source.stdout:
                return {
                    "schema": "math-graph-scout-skip/v1",
                    "status": "skipped_snapshot_scout_code_mismatch",
                    "base_commit": commit,
                    "reason": f"runtime {code_path} differs from the pinned integration commit",
                }

        sys.path.insert(0, str(repo_root))
        from lab.math_graph_scout import scan_commit

        return scan_commit(repo_root, commit, dry_run=dry_run)
    except DetectorError:
        raise
    except Exception as exc:
        raise DetectorError(f"pinned math graph scout failed for {commit}: {exc}") from exc


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_nodes(raw: bytes, source: str) -> dict[str, dict[str, Any]]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DetectorError(f"{source}: KG snapshot is not UTF-8") from exc

    nodes: dict[str, dict[str, Any]] = {}
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            node = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DetectorError(f"{source}:{line_no}: invalid JSONL: {exc}") from exc
        if not isinstance(node, dict) or not isinstance(node.get("id"), str):
            raise DetectorError(f"{source}:{line_no}: every node must be an object with string id")
        if node["id"] in nodes:
            raise DetectorError(f"{source}:{line_no}: duplicate node id {node['id']}")
        nodes[node["id"]] = node
    return nodes


def changed_node_ids(
    before: dict[str, dict[str, Any]], after: dict[str, dict[str, Any]]
) -> list[str]:
    changed = []
    for node_id, node in after.items():
        old = before.get(node_id)
        if old is None or canonical_json(old) != canonical_json(node):
            changed.append(node_id)
    return sorted(changed)


def read_git_blob(repo_root: Path, commit: str, path: str) -> bytes:
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        raise DetectorError(f"invalid pinned git commit: {commit!r}")
    result = subprocess.run(
        ["git", "-C", str(repo_root), "show", f"{commit}:{path}"],
        check=False,
        capture_output=True,
        timeout=30,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise DetectorError(f"cannot read pinned {commit}:{path}: {detail}")
    return result.stdout


def _node_context(node: dict[str, Any]) -> dict[str, Any]:
    context = node.get("context")
    return context if isinstance(context, dict) else {}


def _unit_variables(formulas: list[dict[str, Any]]) -> list[dict[str, str]]:
    variables: dict[str, dict[str, str]] = {}
    for formula in formulas:
        math = formula.get("math") or {}
        units = math.get("units") or {}
        if not isinstance(units, dict):
            continue
        symbols = math.get("symbols") or {}
        for symbol, unit_value in units.items():
            symbol_text = str(symbol)
            unit_text = str(unit_value).strip() if unit_value is not None else ""
            symbol_meta = symbols.get(symbol) if isinstance(symbols, dict) else None
            meaning = ""
            if isinstance(symbol_meta, dict):
                meaning = str(symbol_meta.get("meaning") or symbol_meta.get("description") or "")
            elif isinstance(symbol_meta, str):
                meaning = symbol_meta
            if not meaning:
                meaning = f"Смысл символа {symbol_text} требует явного определения"
            if not unit_text:
                unit_status = "unknown"
            elif unit_text == "1":
                unit_status = "dimensionless"
            else:
                unit_status = "known"
            variables[symbol_text] = {
                "symbol": symbol_text,
                "meaning": meaning,
                "unit_status": unit_status,
                **({"unit": unit_text} if unit_text else {}),
            }
    return [variables[key] for key in sorted(variables)]


def _formula_refs(node: dict[str, Any], nodes: dict[str, dict[str, Any]]) -> set[str]:
    refs: set[str] = set()
    for evidence in node.get("evidence") or []:
        if isinstance(evidence, dict) and evidence.get("kind") == "formula":
            ref = evidence.get("ref")
            if isinstance(ref, str) and nodes.get(ref, {}).get("kind") == "formula":
                refs.add(ref)
    for relation in node.get("relations") or []:
        if not isinstance(relation, dict):
            continue
        ref = relation.get("target")
        if isinstance(ref, str) and nodes.get(ref, {}).get("kind") == "formula":
            refs.add(ref)
    return refs


def _related_claims(formula_ids: set[str], nodes: dict[str, dict[str, Any]]) -> set[str]:
    out: set[str] = set()
    for node in nodes.values():
        if node.get("kind") == "claim" and _formula_refs(node, nodes) & formula_ids:
            out.add(node["id"])
    return out


def _evidence_kind(raw_kind: Any, target: dict[str, Any] | None = None) -> str:
    if target:
        target_kind = target.get("kind")
        if target_kind == "formula":
            return "formal"
        if target_kind == "experiment":
            return "experiment"
        if target_kind == "claim":
            return "analytical"
        if target_kind in {"definition", "gap", "correspondence", "question"}:
            return "observation"
        if target_kind == "evidence":
            return "observation"
    mapping = {
        "literature": "literature",
        "document": "literature",
        "doc": "analytical",
        "experiment": "experiment",
        "run": "simulation",
        "result": "experiment",
        "simulation": "simulation",
        "analytical": "analytical",
        "formal": "formal",
        "artifact": "observation",
        "observation": "observation",
    }
    return mapping.get(str(raw_kind), "observation")


def _collect_evidence(
    source_nodes: list[dict[str, Any]],
    referenced_ids: set[str],
    nodes: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    collected: dict[tuple[str, str], dict[str, Any]] = {}

    def add(ref: Any, raw_kind: Any, relation: str = "motivates",
            conditions: list[str] | None = None, snapshot: Any = None) -> None:
        if not isinstance(ref, str) or not ref:
            return
        if relation not in KNOWN_RELATIONS:
            relation = "motivates"
        target = nodes.get(ref)
        item: dict[str, Any] = {
            "ref": ref,
            "kind": _evidence_kind(raw_kind, target),
            "relation": relation,
        }
        if conditions:
            item["conditions"] = conditions
        if isinstance(snapshot, str) and re.fullmatch(r"[0-9a-f]{64}", snapshot):
            item["snapshot_sha256"] = snapshot
        collected[(item["ref"], item["kind"])] = item

    for node in source_nodes:
        context = _node_context(node)
        conditions = []
        if isinstance(context.get("conditions"), str) and context["conditions"].strip():
            conditions.append(context["conditions"].strip())
        for ev in node.get("evidence") or []:
            if not isinstance(ev, dict):
                continue
            add(
                ev.get("ref"), ev.get("kind"),
                conditions=conditions,
                snapshot=ev.get("snapshot_sha256"),
            )
        for relation in node.get("relations") or []:
            if not isinstance(relation, dict):
                continue
            relation_type = relation.get("type")
            relation_map = {
                "supports": "supports", "refutes": "refutes",
                "refuted_by": "refutes", "qualifies": "qualifies",
                "extends": "qualifies", "supersedes": "qualifies",
            }
            add(
                relation.get("target"),
                "formal" if nodes.get(relation.get("target"), {}).get("kind") == "formula" else "observation",
                relation_map.get(relation_type, "motivates"),
                conditions,
            )
        data = node.get("data") or {}
        for ref in data.get("lit_ref") or []:
            add(ref, "literature", conditions=conditions)
        for ref in data.get("existing_evidence") or []:
            target = nodes.get(ref)
            raw_kind = target.get("kind") if target else (
                "literature" if str(ref).startswith(("L-", "B", "DIP", "FAST", "MAIN")) else "result"
            )
            add(ref, raw_kind, conditions=conditions)
        if node.get("kind") in {"claim", "formula", "gap"}:
            add(node.get("id"), node.get("kind"), "motivates", conditions)

    for ref in referenced_ids:
        target = nodes.get(ref)
        if target:
            add(ref, target.get("kind"), "motivates")
    return [collected[key] for key in sorted(collected)]


def _formula_evidence_ids(formulas: list[dict[str, Any]]) -> set[str]:
    refs: set[str] = set()
    for formula in formulas:
        for evidence in formula.get("evidence") or []:
            if isinstance(evidence, dict) and isinstance(evidence.get("ref"), str):
                refs.add(evidence["ref"])
        for ref in (formula.get("data") or {}).get("lit_ref") or []:
            if isinstance(ref, str):
                refs.add(ref)
    return refs


def _domain_and_assumptions(source_nodes: list[dict[str, Any]]) -> tuple[str, list[str]]:
    domains: list[str] = []
    assumptions: list[str] = []
    for node in source_nodes:
        context = _node_context(node)
        for field in ("scope", "domain"):
            value = context.get(field)
            if isinstance(value, str) and value.strip() and value.strip() not in domains:
                domains.append(value.strip())
        for field in ("conditions", "assumptions"):
            value = context.get(field)
            if isinstance(value, str) and value.strip() and value.strip() not in assumptions:
                assumptions.append(value.strip())
        data = node.get("data") or {}
        value = data.get("assumptions")
        if isinstance(value, list):
            for item in value:
                if isinstance(item, str) and item.strip() and item not in assumptions:
                    assumptions.append(item)
    domain = " | ".join(domains) if domains else "Область определения не зафиксирована в исходных узлах"
    return domain, assumptions


def _readiness(
    statement_exact: bool, variables: list[dict[str, str]],
    definitions_complete: bool, assumptions: list[str],
) -> dict[str, bool]:
    units_complete = bool(variables) and all(v["unit_status"] != "unknown" for v in variables)
    assumptions_explicit = bool(assumptions)
    ready = statement_exact and definitions_complete and units_complete and assumptions_explicit
    return {
        "exact_statement": statement_exact,
        "definitions_complete": definitions_complete,
        "units_complete": units_complete,
        "assumptions_explicit": assumptions_explicit,
        "ready_for_formalization": ready,
    }


def _make_opportunity(
    event: dict[str, Any],
    graph_sha: str,
    kind: str,
    source_nodes: list[dict[str, Any]],
    formula_nodes: list[dict[str, Any]],
    claim_nodes: list[dict[str, Any]],
    nodes: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    details = event["details"]
    seq = event["seq"]
    source_ids = sorted({n["id"] for n in source_nodes})
    formula_ids = sorted({n["id"] for n in formula_nodes})
    claim_ids = sorted({n["id"] for n in claim_nodes})
    all_nodes = {n["id"]: n for n in [*source_nodes, *formula_nodes, *claim_nodes]}
    context_nodes = list(all_nodes.values())
    variables = _unit_variables(formula_nodes)
    domain, assumptions = _domain_and_assumptions(context_nodes)

    def explicit_statement(node: dict[str, Any]) -> str | None:
        data = node.get("data") or {}
        value = data.get("formal_statement")
        return value.strip() if isinstance(value, str) and value.strip() else None

    exact_statement: str | None = None
    definitions_complete = bool(formula_nodes) and all(
        isinstance((n.get("math") or {}).get("symbols"), dict)
        and bool((n.get("math") or {}).get("symbols"))
        for n in formula_nodes
    )

    if kind == "formula_record":
        formula = formula_nodes[0]
        math = formula.get("math") or {}
        statement_value = math.get("statement")
        structure = math.get("structure")
        typed_structure = (
            isinstance(structure, dict) and bool(structure)
        ) or (isinstance(structure, list) and bool(structure))
        if isinstance(statement_value, str) and statement_value.strip() and typed_structure:
            exact_statement = statement_value.strip()
    elif kind == "open_gap_bridge":
        exact_statement = explicit_statement(source_nodes[0])
    else:  # claim_formula_link
        exact_statement = explicit_statement(claim_nodes[0])

    statement_exact = exact_statement is not None
    readiness = _readiness(statement_exact, variables, definitions_complete, assumptions)

    missing: list[str] = []
    if not readiness["exact_statement"]:
        if kind == "formula_record":
            missing.append("Добавить точный math.statement и типизированный math.structure (AST), а не только LaTeX/описание.")
        else:
            missing.append("Добавить отдельное формальное утверждение в data.formal_statement; естественный язык/описание Gap не считать готовым theorem statement.")
    if not readiness["definitions_complete"]:
        missing.append("Дать определения всем символам и объектам; одной строки LaTeX недостаточно.")
    if not readiness["units_complete"]:
        missing.append("Уточнить единицы или явно объявить безразмерность каждой величины.")
    if not readiness["assumptions_explicit"]:
        missing.append("Явно перечислить предпосылки и условия применимости.")
    if kind == "open_gap_bridge":
        missing.append("Построить или опровергнуть переход между сторонами Gap; не считать саму аналогию доказанной.")

    text_parts: list[str] = []
    alternatives: list[str] = []
    expected_relation = ""
    if exact_statement is not None:
        text_parts.append(exact_statement)

    if kind == "open_gap_bridge":
        gap = source_nodes[0]
        data = gap.get("data") or {}
        left = data.get("left") or "неизвестная левая сторона"
        right = data.get("right") or "неизвестная правая сторона"
        relation = str(data.get("missing_relation") or gap.get("text") or gap["id"])
        required_test = str(data.get("required_test") or "Сначала требуется сформулировать различающий тест.")
        if exact_statement is None:
            text_parts.append(
                f"Исследовательский вопрос (не точный statement): существует ли математический мост между {left} и {right}: {relation}."
            )
        expected_relation = required_test
        alternatives = [
            "Мост существует только при явно заданном отображении переменных и сохранении предпосылок.",
            "Мост не существует в заданной области; Gap остаётся открытым или формулируется уже.",
        ]
        gap_context = _node_context(gap)
        if gap_context.get("scope") and gap_context["scope"] not in domain:
            domain = f"{domain} | {gap_context['scope']}"
    elif kind == "formula_record":
        formula = formula_nodes[0]
        math = formula.get("math") or {}
        if exact_statement is None:
            text_parts.append(
                f"Черновик для нормализации записи {formula['id']}: {formula.get('text', '')}."
            )
        expected_relation = str(math.get("latex") or "Математическое выражение в узле не задано.")
        alternatives = [
            "Формулировка доказуема в явно заданной модели и при перечисленных предпосылках.",
            "Формулировка требует дополнительных условий, уточнения определения или контрпримера.",
        ]
    else:  # claim_formula_link
        claim = claim_nodes[0]
        if exact_statement is None:
            text_parts.append(
                f"Исследовательский вопрос (не точный statement): какое математическое следствие связывает {', '.join(formula_ids)} "
                f"и утверждение {claim['id']}: {claim.get('text', '')}"
            )
        expected_relation = "Вывести точную зависимость из формул при явных предпосылках либо показать контрпример."
        alternatives = [
            "Утверждение следует из формул при указанных условиях.",
            "Следствие не следует без дополнительных предпосылок или неверно в заявленной области.",
        ]

    if formula_nodes:
        rendered = [
            f"{n['id']}: {(n.get('math') or {}).get('latex', '')}"
            for n in formula_nodes
        ]
        text_parts.append("Формульные записи: " + " ; ".join(rendered))
    statement = " ".join(part for part in text_parts if part).strip()

    referenced_ids = set(source_ids) | set(formula_ids) | set(claim_ids)
    for formula in formula_nodes:
        referenced_ids |= _formula_evidence_ids([formula])
    evidence_sources = list(context_nodes)
    evidence = _collect_evidence(evidence_sources, referenced_ids, nodes)

    experiment_ids = sorted({
        item["ref"] for item in evidence
        if item["kind"] == "experiment"
    })
    fingerprint = {
        "event_seq": seq, "event_hash": event["event_hash"],
        "graph_snapshot_sha256": graph_sha, "kind": kind,
        "source_ids": source_ids, "formula_ids": formula_ids, "claim_ids": claim_ids,
    }
    opportunity_id = "FO-" + sha256(canonical_json(fingerprint))[:12]
    candidate = {
        "statement": statement,
        "variables": variables,
        "assumptions": assumptions,
        "domain": domain,
        "expected_relation": expected_relation,
        "alternatives": alternatives,
    }
    if statement_exact and exact_statement is not None:
        candidate["statement_sha256"] = sha256(exact_statement.encode("utf-8"))
    return {
        "schema": "formula-opportunity/v1",
        "id": opportunity_id,
        "created_at": event["created_at"],
        "created_by": f"formula-opportunity-detector/{DETECTOR_VERSION}",
        "trigger": {
            "event_seq": seq,
            "event_hash": event["event_hash"],
            "event_type": "integration.finish",
            "task_id": details["task_id"],
            "task_version": details["task_version"],
            "bundle_sha256": details["bundle_sha256"],
        },
        "graph_snapshot_sha256": graph_sha,
        "base_commit": details["head_after"],
        "opportunity_status": "ready_for_formalization" if readiness["ready_for_formalization"] else "data_pending",
        "knowledge_status": "hypothesis",
        "formal_status": "not_started",
        "empirical_status": "not_evaluated",
        "candidate": candidate,
        "evidence": evidence,
        "readiness": readiness,
        "missing_items": sorted(set(missing)),
        "links": {
            "formula_ids": formula_ids,
            "claim_ids": claim_ids,
            "kg_node_ids": source_ids + [i for i in formula_ids if i not in source_ids] + [
                i for i in claim_ids if i not in source_ids and i not in formula_ids
            ],
            "experiment_ids": experiment_ids,
        },
        "notes": (
            f"detector_kind={kind}; candidate discovery only. This artifact neither "
            "proves nor refutes a claim, changes KG epistemic status, creates a task, "
            "nor authorizes Lean execution."
        ),
    }

def detect_opportunities(
    event: dict[str, Any],
    before: dict[str, dict[str, Any]],
    after: dict[str, dict[str, Any]],
    graph_sha: str,
    max_opportunities: int = 25,
) -> list[dict[str, Any]]:
    changed = changed_node_ids(before, after)
    priority = {"gap": 0, "claim": 1, "formula": 2}
    changed.sort(key=lambda node_id: (priority.get(after[node_id].get("kind"), 9), node_id))
    opportunities: list[dict[str, Any]] = []
    emitted: set[tuple[str, tuple[str, ...]]] = set()

    def emit(kind: str, source: list[dict[str, Any]], formulas: list[dict[str, Any]],
             claims: list[dict[str, Any]]) -> None:
        key = (kind, tuple(sorted(n["id"] for n in source + formulas + claims)))
        if key in emitted or len(opportunities) >= max_opportunities:
            return
        emitted.add(key)
        opportunities.append(_make_opportunity(
            event, graph_sha, kind, source, formulas, claims, after
        ))

    for node_id in changed:
        node = after[node_id]
        node_kind = node.get("kind")
        if node_kind == "gap":
            data = node.get("data") or {}
            if data.get("status", "open") != "open":
                continue
            referenced = set()
            for side in ("left", "right"):
                ref = data.get(side)
                if isinstance(ref, str) and ref in after:
                    referenced.add(ref)
            for ref in data.get("existing_evidence") or []:
                if isinstance(ref, str) and ref in after:
                    referenced.add(ref)
            for ev in node.get("evidence") or []:
                if isinstance(ev, dict) and isinstance(ev.get("ref"), str) and ev["ref"] in after:
                    referenced.add(ev["ref"])
            formula_ids = {
                ref for ref in referenced if after.get(ref, {}).get("kind") == "formula"
            }
            # Resolve direct formula mentions from neighboring claims as well.
            for ref in list(referenced):
                formula_ids |= _formula_refs(after.get(ref, {}), after)
            formulas = [after[i] for i in sorted(formula_ids)]
            claims = [after[i] for i in sorted(referenced) if after[i].get("kind") == "claim"]
            emit("open_gap_bridge", [node], formulas, claims)

        elif node_kind == "formula":
            if not (node.get("math") or {}).get("latex") and not node.get("text"):
                continue
            formula_ids = {node_id}
            claims = [after[i] for i in sorted(_related_claims(formula_ids, after))]
            emit("formula_record", [node], [node], claims)

        elif node_kind == "claim":
            formula_ids = _formula_refs(node, after)
            if not formula_ids:
                continue
            formulas = [after[i] for i in sorted(formula_ids)]
            emit("claim_formula_link", [node], formulas, [node])

    return opportunities


def validate_opportunity_shape(opportunity: dict[str, Any]) -> None:
    """Fail closed on the schema-critical parts before an artifact becomes durable."""
    required = {
        "schema", "id", "created_at", "created_by", "trigger",
        "graph_snapshot_sha256", "base_commit", "opportunity_status",
        "knowledge_status", "formal_status", "empirical_status",
        "candidate", "evidence", "readiness", "missing_items",
    }
    allowed = required | {"links", "lean", "notes"}
    if not isinstance(opportunity, dict) or not required <= set(opportunity) or set(opportunity) - allowed:
        raise DetectorError("formula-opportunity has missing or unknown top-level fields")
    if opportunity["schema"] != "formula-opportunity/v1":
        raise DetectorError("unsupported formula-opportunity schema")
    if not re.fullmatch(r"FO-[A-Za-z0-9._-]+", str(opportunity["id"])):
        raise DetectorError("invalid formula-opportunity id")
    if not re.fullmatch(r"[0-9a-f]{64}", str(opportunity["graph_snapshot_sha256"])):
        raise DetectorError("invalid graph_snapshot_sha256")
    if not re.fullmatch(r"[0-9a-f]{7,40}", str(opportunity["base_commit"])):
        raise DetectorError("invalid base_commit")
    if opportunity["opportunity_status"] not in {
            "hypothesis", "data_pending", "ready_for_formalization", "formalized", "closed"}:
        raise DetectorError("invalid opportunity_status")
    if opportunity["knowledge_status"] not in {
            "hypothesis", "supported", "contested", "refuted", "bounded", "superseded"}:
        raise DetectorError("invalid knowledge_status")
    if opportunity["formal_status"] not in {
            "not_started", "staged", "compiles", "proof_closed", "axioms_reviewed",
            "statement_reviewed", "verified_in_model", "blocked", "technical_failure"}:
        raise DetectorError("invalid formal_status")
    if opportunity["empirical_status"] not in {
            "not_evaluated", "supported", "contested", "refuted", "bounded", "inconclusive"}:
        raise DetectorError("invalid empirical_status")
    trigger = opportunity["trigger"]
    if not isinstance(trigger, dict) or trigger.get("event_type") != "integration.finish":
        raise DetectorError("invalid opportunity trigger")
    if not re.fullmatch(r"[0-9a-f]{64}", str(trigger.get("event_hash", ""))):
        raise DetectorError("invalid trigger event_hash")
    if not re.fullmatch(r"[0-9a-f]{64}", str(trigger.get("bundle_sha256", ""))):
        raise DetectorError("invalid trigger bundle_sha256")
    if not isinstance(trigger.get("task_id"), str) or not trigger["task_id"]:
        raise DetectorError("invalid trigger task_id")
    candidate = opportunity["candidate"]
    if not isinstance(candidate, dict) or not all(
            isinstance(candidate.get(key), str) and candidate[key].strip()
            for key in ("statement", "domain")):
        raise DetectorError("candidate statement/domain must be non-empty strings")
    if not isinstance(candidate.get("variables"), list) or not isinstance(candidate.get("assumptions"), list):
        raise DetectorError("candidate variables/assumptions must be arrays")
    for variable in candidate["variables"]:
        if (not isinstance(variable, dict)
                or not all(isinstance(variable.get(key), str) and variable[key]
                           for key in ("symbol", "meaning", "unit_status"))
                or variable["unit_status"] not in {"known", "dimensionless", "not_applicable", "unknown"}):
            raise DetectorError("invalid candidate variable")
    if not isinstance(opportunity["evidence"], list):
        raise DetectorError("evidence must be an array")
    for item in opportunity["evidence"]:
        if (not isinstance(item, dict)
                or not isinstance(item.get("ref"), str) or not item["ref"]
                or item.get("kind") not in EVIDENCE_KINDS
                or item.get("relation") not in KNOWN_RELATIONS):
            raise DetectorError("invalid opportunity evidence item")
    readiness = opportunity["readiness"]
    readiness_fields = {
        "exact_statement", "definitions_complete", "units_complete",
        "assumptions_explicit", "ready_for_formalization",
    }
    if not isinstance(readiness, dict) or set(readiness) != readiness_fields or any(
            not isinstance(readiness.get(key), bool) for key in readiness_fields):
        raise DetectorError("invalid readiness object")
    if (not isinstance(opportunity["missing_items"], list)
            or any(not isinstance(item, str) or not item for item in opportunity["missing_items"])):
        raise DetectorError("missing_items must be a string array")


def _atomic_write(path: Path, payload: bytes) -> None:
    if path.is_symlink():
        raise DetectorError(f"refusing symlink output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    for parent in (path.parent, *path.parent.parents):
        if parent.is_symlink():
            raise DetectorError(f"refusing symlink output directory: {parent}")
    if path.exists():
        if not path.is_file() or path.read_bytes() != payload:
            raise DetectorError(f"idempotency conflict: existing output differs: {path}")
        return
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
        try:
            dir_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            # молчаливо: fsync каталога не поддержан платформой — это не дефект данных
            # Some platforms/filesystems do not permit fsync on directories.
            pass
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def process_event(
    cp: Any,
    event: dict[str, Any],
    repo_root: Path,
    out_root: Path,
    consumer_id: str,
    max_opportunities: int = 25,
    git_reader: Callable[[Path, str, str], bytes] = read_git_blob,
    dry_run: bool = False,
    math_scout_runner: Callable[[Path, str, bool], dict[str, Any]] = run_pinned_math_scout,
) -> dict[str, Any]:
    details = event.get("details")
    if not isinstance(details, dict):
        raise DetectorError("integration event has no details object")
    required = ("task_id", "task_version", "bundle_sha256", "head_after", "head_before", "changed_files")
    if any(key not in details for key in required):
        raise DetectorError("integration event is missing one or more pinned fields")
    changed_files = details["changed_files"]
    if not isinstance(changed_files, list) or any(not isinstance(p, str) for p in changed_files):
        raise DetectorError("integration event changed_files must be a string list")

    receipt: dict[str, Any] = {
        "schema": "formula-opportunity-event-receipt/v1",
        "consumer": consumer_id,
        "event_seq": event["seq"],
        "event_hash": event["event_hash"],
        "task_id": details["task_id"],
        "task_version": details["task_version"],
        "head_after": details["head_after"],
        "changed_files": changed_files,
        "candidate_ids": [],
        "candidate_artifacts": [],
        "status": "ignored_no_kg_nodes_change",
    }
    if "kg/nodes.jsonl" in changed_files:
        before_bytes = git_reader(repo_root, details["head_before"], "kg/nodes.jsonl")
        after_bytes = git_reader(repo_root, details["head_after"], "kg/nodes.jsonl")
        before = parse_nodes(before_bytes, f"{details['head_before']}:kg/nodes.jsonl")
        after = parse_nodes(after_bytes, f"{details['head_after']}:kg/nodes.jsonl")
        graph_sha = sha256(after_bytes)
        opportunities = detect_opportunities(event, before, after, graph_sha, max_opportunities)
        receipt.update({
            "graph_snapshot_sha256": graph_sha,
            "changed_node_ids": changed_node_ids(before, after),
            "candidate_ids": [op["id"] for op in opportunities],
            "status": "processed" if opportunities else "processed_no_candidate",
        })
        for opportunity in opportunities:
            validate_opportunity_shape(opportunity)
            payload = (json.dumps(
                opportunity, ensure_ascii=False, sort_keys=True, indent=2
            ) + "\n").encode("utf-8")
            target = out_root / "candidates" / f"{opportunity['id']}.json"
            receipt["candidate_artifacts"].append({
                "id": opportunity["id"],
                "path": target.relative_to(out_root).as_posix(),
                "sha256": sha256(payload),
            })
            if not dry_run:
                _atomic_write(target, payload)
        if dry_run:
            receipt["preview"] = opportunities

        # The mathematical scout consumes the same accepted head_after snapshot.
        # It is durable before the event receipt and cursor acknowledgement.
        if receipt["changed_node_ids"]:
            scout = math_scout_runner(repo_root, details["head_after"], dry_run)
            if not isinstance(scout, dict) or scout.get("base_commit") != details["head_after"]:
                raise DetectorError("math graph scout returned an invalid or differently pinned result")
            receipt["math_scout"] = scout
            if (
                isinstance(scout.get("status"), str)
                and scout["status"].startswith("skipped_snapshot_")
            ):
                if scout.get("schema") != "math-graph-scout-skip/v1":
                    raise DetectorError("math graph scout returned an invalid historical-skip record")
                receipt["derived_artifacts"] = []
            else:
                output = scout.get("output")
                digest = scout.get("sha256")
                if (
                    scout.get("schema") != "math-graph-scout-report/v1"
                    or not isinstance(output, str)
                    or not output
                    or not isinstance(digest, str)
                    or not re.fullmatch(r"[0-9a-f]{64}", digest)
                ):
                    raise DetectorError("math graph scout did not return a valid immutable artifact receipt")
                receipt["derived_artifacts"] = [{
                    "kind": "math_graph_scout",
                    "path": output,
                    "sha256": digest,
                }]
        else:
            receipt["math_scout"] = {
                "status": "skipped_no_changed_kg_nodes",
                "base_commit": details["head_after"],
            }
            receipt["derived_artifacts"] = []

    receipt_path = out_root / "events" / f"{event['seq']}-{event['event_hash'][:12]}.json"
    receipt_bytes = (json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if not dry_run:
        _atomic_write(receipt_path, receipt_bytes)
        ack = cp.acknowledge_domain_event(consumer_id, event["seq"], event["event_hash"])
        receipt["ack"] = ack["status"]
    else:
        receipt["ack"] = "not_acknowledged_dry_run"
    return receipt


def run_consumer(args: argparse.Namespace) -> dict[str, Any]:
    sys.path.insert(0, str(ROOT))
    from lab.service.v2_ops import ControlPlane2

    db_path = Path(args.db)
    cp = ControlPlane2(db_path)
    try:
        cp.init()
        if args.dry_run and args.register:
            raise DetectorError("--dry-run cannot register or mutate an event cursor")
        if args.register:
            cp.register_event_consumer(args.consumer, from_seq=args.from_seq)
        elif args.from_seq is not None:
            raise DetectorError("--from-seq requires --register")
        batch = cp.read_domain_events(args.consumer, limit=args.limit)
        outputs = []
        for event in batch["events"]:
            outputs.append(process_event(
                cp, event, Path(args.repo).resolve(), Path(args.out).resolve(),
                args.consumer, args.max_opportunities, dry_run=args.dry_run,
            ))
        return {
            "consumer": args.consumer,
            "cursor_before": batch["last_seq"],
            "events_read": len(batch["events"]),
            "events_processed": sum(1 for row in outputs if row["status"].startswith("processed")),
            "opportunities_written": sum(len(row["candidate_ids"]) for row in outputs),
            "dry_run": args.dry_run,
            "receipts": outputs,
        }
    finally:
        cp.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="One-shot KG integration -> formula-opportunity detector")
    parser.add_argument("--db", default=os.environ.get("LAB_DB", str(ROOT / "lab/state/control.db")))
    parser.add_argument("--repo", default=str(ROOT))
    parser.add_argument("--out", default=str(ROOT / "lab/state/formula-opportunities"))
    parser.add_argument("--consumer", default=CONSUMER_DEFAULT)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--max-opportunities", type=int, default=25)
    parser.add_argument("--register", action="store_true",
                        help="register consumer (default starts at current audit head)")
    parser.add_argument("--from-seq", type=int, default=None,
                        help="explicit replay start; use 0 to inspect the full event history")
    parser.add_argument("--dry-run", action="store_true",
                        help="read and analyze events but do not write artifacts or ack")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not 1 <= args.limit <= 100:
        print("error: --limit must be in 1..100", file=sys.stderr)
        return 2
    if not 1 <= args.max_opportunities <= 100:
        print("error: --max-opportunities must be in 1..100", file=sys.stderr)
        return 2
    try:
        result = run_consumer(args)
    except Exception as exc:
        print(json.dumps({"error": type(exc).__name__, "message": str(exc)},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
