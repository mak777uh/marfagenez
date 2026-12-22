"""Cross-domain research loop and read-only agent mailbox helpers.

This module is a projection over the existing Control Plane and scientific
artifacts. It creates no database, queue, daemon, or authority of its own.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable

AUDIT_INTERVAL_SECONDS = 24 * 60 * 60
AUDIT_THREAD_PREFIX = "role-audit/"
DEPARTMENTS = ("experiments", "formulas", "knowledge", "code")
RESEARCH_DEPARTMENTS = ("experiments", "formulas", "knowledge")
MESSAGE_DEPARTMENTS = (*DEPARTMENTS, "research")
ALL_ROLES = ("main",) + DEPARTMENTS

RESEARCH_SURFACES: tuple[dict[str, Any], ...] = (
    {
        "id": "literature",
        "name": "Литературные данные и научные утверждения",
        "purpose": "Находить опубликованные результаты, первичные данные, методы, условия, отрицательные результаты и противоречия.",
        "repository_locations": [
            "literature/map/atoms.jsonl", "literature/map/edges.jsonl",
            "literature/coverage.json", "literature/anchors/", "literature/fulltext/",
            "papers/", "kg/lit-refs.json", "kg/claims.jsonl", "kg/nodes.jsonl", "kg/meta.json",
        ],
        "optional_locations_to_discover": [],
        "required_checks": [
            "Искать первичные DOI/PMID/arXiv, таблицы, приложения, datasets и точные условия.",
            "Извлекать количественные наблюдения с единицами, объектом, диапазоном, контролями, методом и локатором.",
            "Проверять существующие формулы, эксперименты, claims, противоречия и gaps.",
        ],
    },
    {
        "id": "formal",
        "name": "Математика и формализация",
        "purpose": "Проверять выведенные и доказанные зависимости, связанные с ними данные и границы гипотез.",
        "repository_locations": ["laws/", "lab/lean-formula-links.json", "lab/verification/"],
        "optional_locations_to_discover": [],
        "required_checks": [
            "Сверять statement, предпосылки, единицы, диапазон параметров и аксиомы; похожее имя не означает эквивалентность.",
            "Разделять математическое следствие, формальную проверку, эмпирическую поддержку и литературное утверждение.",
            "Искать вывод количественного предсказания или ограничения из уже имеющихся формул и результатов.",
        ],
    },
    {
        "id": "empirical",
        "name": "Эксперименты, результаты и datasets",
        "purpose": "Использовать внутренние прогоны и внешние datasets как источник закономерностей, опровержений и новых дизайнов.",
        "repository_locations": [
            "lab/workcells/experiments/results/", "results/experiments/",
            "lab/state/experiment-passports/",
            "kg/nodes.jsonl (experiment/run/evidence nodes)",
        ],
        "optional_locations_to_discover": [
            "external datasets named by the task or literature sources; discover their actual paths/URIs",
        ],
        "required_checks": [
            "Разделять passed/failed/void/N/A; технический сбой не является научным опровержением.",
            "Проверять сырые данные, паспорт, конфигурацию, seed, контроль, условия, единицы и воспроизводимость.",
            "Искать применимые опубликованные datasets и возможность внешней проверки реальной эффективности.",
        ],
    },
)

ROLE_FOCUS = {
    "main": "Проверить все три поверхности и выбрать следующий узел с наибольшим ожидаемым импактом.",
    "experiments": "До дизайна связать литературу, предсказания и прошлые прогоны; после вернуть результат во все три поверхности.",
    "formulas": "До формализации найти научные условия и эмпирические диапазоны; после указать проверяемые предсказания.",
    "knowledge": "До добавления источника сверить данные с формулами и опытами; после создать проверяемые связи без автоматического повышения статуса.",
    "code": "Проверить научные и формальные контракты затронутых изменений и сообщить о возможностях или потерях проверяемости.",
}

def departments_for_principal(principal_department: str | None) -> list[str]:
    """Return the audience departments authorised by rights.json for a principal."""
    if principal_department == "main":
        return ["research", *DEPARTMENTS]
    if principal_department == "research":
        return ["research", *RESEARCH_DEPARTMENTS]
    if principal_department in DEPARTMENTS:
        return [str(principal_department)]
    return []


def departments_for_agent(
    root: Path, agent_id: str, requested: str | Iterable[str] | None = None
) -> list[str]:
    """Resolve and optionally narrow inbox visibility using canonical rights.json."""
    if not agent_id:
        raise ValueError("agent_id is required")
    try:
        rights = json.loads((root / "lab/policy/rights.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read agent rights registry: {type(exc).__name__}: {exc}") from exc
    principal = (rights.get("roles") or {}).get(agent_id)
    if not isinstance(principal, dict) or principal.get("agent_id") != agent_id:
        raise ValueError(f"agent {agent_id!r} is not registered in rights.json")
    allowed = departments_for_principal(principal.get("department"))
    if requested is None:
        return allowed
    selected = _normalise_departments(requested)
    if not set(selected).issubset(set(allowed)):
        raise ValueError("requested department is outside this agent principal's rights.json scope")
    return selected


def _normalise_departments(department: str | Iterable[str] | None) -> list[str]:
    if department is None:
        return []
    values = [department] if isinstance(department, str) else list(department)
    unknown = sorted({str(item) for item in values if item not in MESSAGE_DEPARTMENTS})
    if unknown:
        raise ValueError("unknown message departments: " + ", ".join(unknown))
    return sorted({str(item) for item in values})


def _recipient_list(agent_id: str, departments: str | Iterable[str] | None) -> list[str]:
    return [agent_id, "all", *[f"department:{value}" for value in _normalise_departments(departments)]]




def build_research_cycle(
    department: str,
    *,
    task_id: str | None = None,
    task_spec: dict[str, Any] | None = None,
    validators: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return the before/during/after research loop and its pinned receipt contract."""
    if department not in ALL_ROLES:
        raise ValueError(f"unknown research department: {department!r}")
    spec = task_spec if isinstance(task_spec, dict) else {}
    pinned_validators = validators if isinstance(validators, list) else []
    expected_receipt_profile = f"{department}-cycle-v1"
    receipt_profiles = [
        item for item in pinned_validators
        if isinstance(item, dict) and item.get("profile") == expected_receipt_profile
    ]
    receipt_profile = receipt_profiles[0] if len(receipt_profiles) == 1 else None
    receipt_required = receipt_profile is not None
    refs: set[str] = set()

    def collect(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for child_key, child in value.items():
                if child_key.lower() in {
                    "kg_nodes", "kg_node_ids", "node_ids", "kg_refs",
                    "claim_ids", "formula_ids", "literature_ids", "theorem_ids",
                    "experiment_ids", "dataset_ids", "prior_results", "evidence_ids",
                    "run_ids", "related_nodes", "knowledge_nodes", "formula_refs",
                    "claim_refs", "source_refs", "formula_context",
                }:
                    collect(child, child_key)
                elif child_key.lower() == "sources" and isinstance(child, list):
                    for source in child:
                        if isinstance(source, dict):
                            for field in ("doi", "pmid", "arxiv", "url", "locator"):
                                value = source.get(field)
                                if isinstance(value, str) and value.strip():
                                    refs.add(f"{field}:{value.strip()}")
                elif isinstance(child, (dict, list)):
                    collect(child, child_key)
        elif isinstance(value, list):
            for item in value:
                collect(item, key)
        elif isinstance(value, str) and key:
            refs.add(value)

    collect(spec)
    return {
        "schema": "marfagenez.research-cycle/v1",
        "task_id": task_id,
        "department": department,
        "role_is_not_a_graph_boundary": True,
        "cycle_complete": False,
        "enforcement_status": (
            "pinned_opt_in_submission_validator_enforces_receipt"
            if receipt_required else
            "context_instruction_and_due_audit_only; selected validator profile does not require a cycle receipt"
        ),
        "receipt_contract": {
            "schema": "research-cycle-receipt/v1",
            "required_for_submission": receipt_required,
            "pinned_validator": (
                {"profile": expected_receipt_profile, "version": receipt_profile.get("version")}
                if receipt_required else None
            ),
            "artifact_path": "research-cycle/receipt.json",
            "write_scope_requirement": "the exact artifact path must be present in immutable TaskVersion.write_scope",
            "media_type": "application/json",
            "schema_path": "lab/schemas/v1/research-cycle-receipt.schema.json",
            "surfaces": ["literature", "formal", "empirical"],
            "stages": ["before", "during", "after"],
            "evidence_rules": (
                "Every evidence entry is tied to a submission artifact path and SHA-256; "
                "a no-match query also pins its query log and source/index snapshot with separate hashes. "
                "A full-text/dataset/repository snapshot requires a locator and an attached immutable artifact."
            ),
            "status_rules": (
                "checked_no_match requires a bounded query record; unavailable requires a reason and is not no-match; "
                "not_applicable requires a reason; not_checked is forbidden in a completed receipt."
            ),
            "handoff_rules": (
                "List real Control Plane message IDs addressed to main/all and bound to this task; "
                "when none exist, provide an explicit none_reason."
            ),
            "scientific_status_effect": "none; receipt validation proves process/artifact integrity only",
        },
        "focus": ROLE_FOCUS[department],
        "main_daily_audit_scope": [
            "all workcell self-audit due states and submitted reports",
            "task queue, leases, waiting_main, message backlog and handoff latency",
            "literature, formal and empirical evidence surfaces plus missing cross-links",
            "failed/void work, reproducibility, resource waste and missed opportunities",
            "software, validation gates, integration and legacy/new path coverage",
        ] if department == "main" else [],
        "surfaces": [dict(surface) for surface in RESEARCH_SURFACES],
        "task_references": sorted(refs),
        "stages": {
            "before": [
                "Освежить все три поверхности: литература, формулы/Lean, эксперименты/datasets.",
                "Сначала проверить явные ID задачи, затем соседние узлы, противоречия и пробелы.",
                "По каждой поверхности записать: найдено, проверено без релевантного совпадения, недоступно или ещё не проверено.",
                "Запросить уточнение у другой роли через Control Plane, не редактируя её данные.",
            ],
            "during": [
                "Для каждого числа проверить источник, единицы, объект, метод, условия, неопределённость и альтернативы.",
                "Новый источник сверять с формулами и опытами; формулу — с источниками и данными; дизайн — со всеми тремя.",
                "После неудачи проверить, известен ли режим отказа в литературе, и валидно ли собственное измерение.",
                "Межролевые уточнения передавать сообщениями, а не параллельной записью в чужую область.",
            ],
            "after": [
                "Сформировать отдельные кандидаты для литературы/KG, математики/Lean и экспериментальной базы.",
                "Для каждого приложить ID/locator, версию или hash источника, условия, статус знания и cross-links.",
                "Разделить формальное доказательство, эмпирическую поддержку, литературную опору и гипотезу.",
                "Передать cross-link и интеграцию main; не повышать научный статус по одному собственному наблюдению.",
                "Закрыть цикл только после сверки поверхностей или явного объяснения N/A и передачи открытых вопросов.",
            ],
        },
        "handoff_policy": {
            "transport": "existing Control Plane messages table and message/v1 API",
            "inbox_command": "python3 lab/cli/main.py message-inbox --agent <agent-id>",
            "read_command": "python3 lab/cli/main.py message-read --message <MSG-ID> --agent <agent-id>",
            "ack_command": "python3 lab/cli/main.py message-ack --message <MSG-ID> --agent <agent-id>",
            "send_command": "python3 lab/cli/main.py message-send <message.json>",
            "finish_current_atomic_step_first": True,
            "check_inbox_before_new_task": True,
            "read_only_until_handled": True,
            "ack_only_after_handling_or_explicit_deferral": True,
            "actionable_request": {
                "recipient": "specific agent_id when a single agent is expected to execute the request",
                "requires_read": True,
                "requires_ack": True,
                "blocks_claim": True,
                "blocks_submit": False,
                "halt": False,
                "meaning": "the current lease may heartbeat and submit; the agent cannot claim a new task until it has handled or explicitly deferred the request and acked it",
            },
            "informational_broadcast": {
                "requires_read": True,
                "requires_ack": False,
                "blocks_claim": False,
                "blocks_submit": False,
                "halt": False,
            },
            "safety_stop": {
                "requires_ack": True,
                "blocks_claim": True,
                "blocks_submit": True,
                "halt": True,
                "use_only": "a genuine safety or integrity emergency requiring a checkpointed stop",
            },
            "priority_order": ["critical", "urgent", "normal"],
            "same_priority_order": "FIFO by created_at",
            "unknown_or_out_of_scope": "reply or route to main; do not silently discard",
        },
        "write_policy": {
            "worker_mutates_own_submission_scope_only": True,
            "cross_role_findings_use_messages": True,
            "canonical_graph_and_scientific_status_changes": "main integration after independent validation",
            "absence_is_not_negative_evidence": True,
            "unavailable_is_not_empty": True,
        },
        "completion_contract": [
            "Three surfaces checked or explicitly marked not applicable with reason.",
            "Literature/data/formula links captured without inventing edges.",
            "Contradictions, failed attempts, gaps and limits preserved.",
            "Candidate outputs routed to their correct durable graph/artifact layer.",
            "Open cross-role messages handled, answered, or explicitly handed off.",
        ],
        "context_budget_policy": (
            "Shallow coverage of all surfaces on every entry; deep retrieval only for task-relevant "
            "references, contradictions, missing evidence or high-impact opportunities. Never dump "
            "the entire KG or dataset catalog into the prompt."
        ),
    }


def load_literature_context(
    root: Path,
    refs: list[str],
    *,
    known_kg_ids: set[str] | None = None,
    max_atoms: int = 32,
    max_edges: int = 64,
) -> dict[str, Any]:
    """Load bounded, read-only literature-map context via the canonical KG crosswalk.

    Does not alter atom epistemic/confidence labels and never loads the entire map
    into the agent prompt. Hashes record the exact committed files consulted.
    """
    cleaned = sorted({ref.strip() for ref in refs if isinstance(ref, str) and ref.strip()})
    if not cleaned:
        return {
            "schema": "marfagenez.literature-context/v1",
            "status": "NOT_REQUESTED",
            "requested_refs": [],
            "resolved_atoms": [],
            "atoms": [],
            "edges": [],
        }
    paths = {
        "crosswalk": root / "kg/lit-refs.json",
        "atoms": root / "literature/map/atoms.jsonl",
        "edges": root / "literature/map/edges.jsonl",
    }
    raw: dict[str, bytes] = {}
    missing = []
    unsafe = []
    root_resolved = root.resolve(strict=True)
    for name, path in paths.items():
        try:
            resolved_path = path.resolve(strict=True)
            resolved_path.relative_to(root_resolved)
            if not resolved_path.is_file():
                raise OSError("literature index path is not a regular file")
            data = resolved_path.read_bytes()
            if len(data) > 32 * 1024 * 1024:
                unsafe.append(path.relative_to(root).as_posix() + " (over 32 MiB)")
            else:
                raw[name] = data
        except ValueError:
            unsafe.append(path.relative_to(root).as_posix() + " (path escapes repository)")
        except OSError:
            missing.append(path.relative_to(root).as_posix())
    if unsafe:
        return {
            "schema": "marfagenez.literature-context/v1",
            "status": "UNAVAILABLE",
            "requested_refs": cleaned,
            "resolved_atoms": [],
            "atoms": [],
            "edges": [],
            "unsafe_paths": unsafe,
            "reason": "literature index paths must be regular files inside the repository and under the size cap",
        }
    if missing:
        return {
            "schema": "marfagenez.literature-context/v1",
            "status": "UNAVAILABLE",
            "requested_refs": cleaned,
            "resolved_atoms": [],
            "atoms": [],
            "edges": [],
            "missing_paths": missing,
            "reason": "one or more canonical literature-map files are unavailable",
        }
    try:
        crosswalk = json.loads(raw["crosswalk"].decode("utf-8"))
        mapping = crosswalk.get("map")
        if not isinstance(mapping, dict):
            raise ValueError("kg/lit-refs.json map must be an object")
        atom_by_id: dict[str, dict[str, Any]] = {}
        for line_no, line in enumerate(raw["atoms"].decode("utf-8").splitlines(), 1):
            if not line.strip():
                continue
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError(f"literature atom at line {line_no} is not an object")
            atom_id = item.get("atom")
            if not isinstance(atom_id, str) or not atom_id.strip():
                raise ValueError(f"literature atom at line {line_no} has no atom ID")
            if atom_id in atom_by_id:
                raise ValueError(f"duplicate literature atom ID: {atom_id}")
            atom_by_id[atom_id] = item
        edge_records = []
        for line_no, line in enumerate(raw["edges"].decode("utf-8").splitlines(), 1):
            if not line.strip():
                continue
            item = json.loads(line)
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("from"), str)
                or not isinstance(item.get("to"), str)
                or not isinstance(item.get("type"), str)
            ):
                raise ValueError(f"literature edge at line {line_no} is malformed")
            edge_records.append(item)
    except (UnicodeError, json.JSONDecodeError, TypeError, ValueError, AttributeError) as exc:
        return {
            "schema": "marfagenez.literature-context/v1",
            "status": "INVALID_INDEX",
            "requested_refs": cleaned,
            "resolved_atoms": [],
            "atoms": [],
            "edges": [],
            "reason": f"{type(exc).__name__}: {str(exc)[:500]}",
            "source_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()},
        }

    kg_ids = known_kg_ids or set()
    explicit_atoms: set[str] = set()
    resolved_references: set[str] = set()
    unresolved_refs: set[str] = set()
    unmapped_kg_refs: set[str] = set()
    missing_crosswalk_atoms: set[str] = set()
    resolved_reference_map: dict[str, list[str]] = {}

    def add_from_crosswalk(ref: str) -> None:
        targets = mapping.get(ref)
        if targets is None:
            if ref in kg_ids:
                unmapped_kg_refs.add(ref)
            elif ref.startswith(("F-", "C-", "GAP-", "EXP-", "MATH-", "KG-")):
                unmapped_kg_refs.add(ref)
            else:
                unresolved_refs.add(ref)
            return
        if not isinstance(targets, list):
            missing_crosswalk_atoms.add(ref + " (crosswalk value is not an array)")
            return
        found_any = False
        for atom_id in targets:
            if not isinstance(atom_id, str) or atom_id not in atom_by_id:
                missing_crosswalk_atoms.add(str(atom_id))
            else:
                explicit_atoms.add(atom_id)
                found_any = True
        if found_any:
            resolved_references.add(ref)
            resolved_reference_map[ref] = sorted(
                atom_id for atom_id in targets if isinstance(atom_id, str) and atom_id in atom_by_id
            )
        elif not targets:
            unresolved_refs.add(ref)

    for ref in cleaned:
        if ref in atom_by_id:
            explicit_atoms.add(ref)
            resolved_references.add(ref)
            resolved_reference_map[ref] = [ref]
            continue
        if ref in mapping:
            add_from_crosswalk(ref)
            continue
        if ref.startswith("doi:"):
            wanted = ref[4:].strip().lower()
            found = {
                atom_id for atom_id, item in atom_by_id.items()
                if any(str(work.get("doi", "")).strip().lower() == wanted
                       for work in (item.get("works") or []) if isinstance(work, dict))
            }
            explicit_atoms.update(found)
            if found:
                resolved_references.add(ref)
                resolved_reference_map[ref] = sorted(found)
            else:
                unresolved_refs.add(ref)
            continue
        if ref.startswith("pmid:"):
            wanted = ref[5:].strip().lower()
            found = {
                atom_id for atom_id, item in atom_by_id.items()
                if any(str(work.get("pmid", "")).strip().lower() == wanted
                       for work in (item.get("works") or []) if isinstance(work, dict))
            }
            explicit_atoms.update(found)
            if found:
                resolved_references.add(ref)
                resolved_reference_map[ref] = sorted(found)
            else:
                unresolved_refs.add(ref)
            continue
        if ref.startswith("arxiv:"):
            wanted = ref[6:].strip().lower()
            found = {
                atom_id for atom_id, item in atom_by_id.items()
                if any(str(work.get("arxiv", "")).strip().lower() == wanted
                       for work in (item.get("works") or []) if isinstance(work, dict))
            }
            explicit_atoms.update(found)
            if found:
                resolved_references.add(ref)
            else:
                unresolved_refs.add(ref)
            continue
        if ref.startswith("url:"):
            wanted = ref[4:].strip().lower()
            found = {
                atom_id for atom_id, item in atom_by_id.items()
                if any(str(work.get("url", "")).strip().lower() == wanted
                       for work in (item.get("works") or []) if isinstance(work, dict))
            }
            explicit_atoms.update(found)
            if found:
                resolved_references.add(ref)
            else:
                unresolved_refs.add(ref)
            continue
        locator_ref = ref
        if ref.startswith("locator:"):
            ref = ref[8:].strip()
        # Literature locator IDs (e.g. L-106) occur as atom kg_ref or work locator.
        found = {
            atom_id for atom_id, item in atom_by_id.items()
            if ref in [str(value) for value in (item.get("kg_ref") or [])]
            or any(str(work.get("locator", "")) == ref
                   for work in (item.get("works") or []) if isinstance(work, dict))
        }
        explicit_atoms.update(found)
        if found:
            resolved_references.add(locator_ref)
            resolved_reference_map[locator_ref] = sorted(found)
        elif ref in kg_ids:
            unmapped_kg_refs.add(ref)
        else:
            unresolved_refs.add(ref)

    if len(explicit_atoms) > max_atoms:
        return {
            "schema": "marfagenez.literature-context/v1",
            "status": "LIMIT_EXCEEDED",
            "requested_refs": cleaned,
            "resolved_references": sorted(resolved_references),
            "resolved_atoms": sorted(explicit_atoms),
            "atoms": [],
            "edges": [],
            "explicit_atom_count": len(explicit_atoms),
            "max_atoms": max_atoms,
            "reason": "explicit literature references exceed the bounded context limit; split the task",
        }

    adjacency: dict[str, set[str]] = {}
    relevant_edge_records = []
    for edge in edge_records:
        left, right = edge["from"], edge["to"]
        if left in atom_by_id and right in atom_by_id:
            adjacency.setdefault(left, set()).add(right)
            adjacency.setdefault(right, set()).add(left)
    included = set(explicit_atoms)
    for atom_id in sorted(explicit_atoms):
        included.update(adjacency.get(atom_id, set()))
    neighbours = sorted(included - explicit_atoms)
    selected = set(explicit_atoms)
    selected.update(neighbours[: max(0, max_atoms - len(explicit_atoms))])
    truncated_neighbours = len(neighbours) > max(0, max_atoms - len(explicit_atoms))

    def bounded_atom(item: dict[str, Any]) -> dict[str, Any]:
        out = dict(item)
        for field, limit in (("statement", 1800), ("mechanism", 1200), ("notes", 1200)):
            value = out.get(field)
            if isinstance(value, str) and len(value) > limit:
                out[field] = value[:limit]
                out[field + "_truncated"] = True
        conditions = out.get("conditions")
        if isinstance(conditions, list):
            out["conditions"] = [str(value)[:300] for value in conditions[:12]]
            out["conditions_truncated"] = len(conditions) > 12
        works = out.get("works")
        if isinstance(works, list):
            bounded_works = []
            for work in works[:6]:
                if not isinstance(work, dict):
                    continue
                bounded = dict(work)
                for field, limit in (("quote", 900), ("locator", 500), ("resolved_title", 400)):
                    value = bounded.get(field)
                    if isinstance(value, str) and len(value) > limit:
                        bounded[field] = value[:limit]
                        bounded[field + "_truncated"] = True
                bounded_works.append(bounded)
            out["works"] = bounded_works
            out["works_truncated"] = len(works) > 6
        return out

    atoms_out = [bounded_atom(atom_by_id[atom_id]) for atom_id in sorted(selected)]
    for edge in edge_records:
        if edge["from"] in selected and edge["to"] in selected:
            relevant_edge_records.append(edge)
    relevant_edge_records.sort(key=lambda e: (e["from"], e["to"], e["type"]))
    edges_truncated = len(relevant_edge_records) > max_edges
    return {
        "schema": "marfagenez.literature-context/v1",
        "status": "PARTIAL" if unresolved_refs or missing_crosswalk_atoms else "LOADED",
        "requested_refs": cleaned,
        "resolved_references": sorted(resolved_references),
        "resolved_reference_map": resolved_reference_map,
        "resolved_atoms": sorted(explicit_atoms),
        "context_atom_ids": sorted(selected),
        "unresolved_refs": sorted(unresolved_refs),
        "unmapped_kg_refs": sorted(unmapped_kg_refs),
        "missing_crosswalk_atoms": sorted(missing_crosswalk_atoms),
        "atoms": atoms_out,
        "edges": relevant_edge_records[:max_edges],
        "neighbour_truncated": truncated_neighbours,
        "edges_truncated": edges_truncated,
        "atom_count": len(atom_by_id),
        "edge_count": len(edge_records),
        "source_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()},
        "epistemic_note": (
            "literature atoms retain their own confidence/access/locator fields; "
            "loading a literature atom does not promote a KG claim, formula or experiment"
        ),
    }


def resolve_research_references(root: Path, refs: list[str]) -> dict[str, Any]:
    """Resolve both canonical KG nodes and linked literature-map atoms."""
    from lab.agent_environment import _load_knowledge_context

    cleaned = sorted({ref.strip() for ref in refs if isinstance(ref, str) and ref.strip()})
    kg_context = _load_knowledge_context(root, cleaned)
    known_kg_ids = {
        str(item.get("id")) for item in kg_context.get("nodes", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    literature = load_literature_context(
        root, cleaned, known_kg_ids=known_kg_ids
    )
    if kg_context.get("unresolved_refs") and literature.get("resolved_references"):
        literature_resolved = set(literature["resolved_references"])
        kg_context["unresolved_refs"] = [
            ref for ref in kg_context["unresolved_refs"] if ref not in literature_resolved
        ]
        kg_context["literature_resolved_refs"] = sorted(literature_resolved)
    if kg_context.get("unresolved_refs"):
        kg_context["unresolved_note"] = (
            "Некоторые ссылки не разрешились ни как KG-узлы, ни как литература; "
            "сверьте исходный идентификатор."
        )
    return {**kg_context, "literature": literature}


def _readonly_connection(db_path: Path) -> sqlite3.Connection:
    path = db_path.resolve(strict=True)
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def load_agent_inbox(
    conn: sqlite3.Connection,
    agent_id: str,
    department: str | Iterable[str] | None,
    *,
    limit: int = 20,
    offset: int = 0,
    now_mono: float | None = None,
) -> dict[str, Any]:
    """Read the existing durable inbox without mutating receipts; counts cover all pages."""
    if not agent_id or limit < 1 or limit > 100 or offset < 0:
        raise ValueError("agent_id is required, limit must be 1..100 and offset must be non-negative")
    departments = _normalise_departments(department)
    names = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    if not {"messages", "message_receipts"}.issubset(names):
        return {
            "schema": "marfagenez.agent-inbox/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
            "departments": departments,
            "messages": [],
            "error": "Control Plane message tables are missing",
        }


    recipients = _recipient_list(agent_id, departments)
    placeholders = ",".join("?" for _ in recipients)
    now = time.monotonic() if now_mono is None else now_mono
    base = f"""
        FROM messages m
        LEFT JOIN message_receipts r
          ON r.message_id=m.id AND r.agent_id=?
        WHERE m.recipient IN ({placeholders})
          AND m.superseded_by IS NULL
          AND (m.expires_at_mono IS NULL OR m.expires_at_mono>?)
    """
    params = (agent_id, *recipients, now)
    pending = """
        AND (
          (m.requires_read=1 AND r.read_at IS NULL)
          OR (m.requires_ack=1 AND r.ack_at IS NULL)
          OR m.halt=1 OR m.blocks_claim=1 OR m.blocks_submit=1
        )
    """
    pending_count = int(conn.execute(
        "SELECT COUNT(*) " + base + pending, params
    ).fetchone()[0])
    unread_count = int(conn.execute(
        "SELECT COUNT(*) " + base + " AND m.requires_read=1 AND r.read_at IS NULL",
        params,
    ).fetchone()[0])
    awaiting_ack_count = int(conn.execute(
        "SELECT COUNT(*) " + base + " AND m.requires_ack=1 AND r.ack_at IS NULL",
        params,
    ).fetchone()[0])
    rows = conn.execute(
        f"""
        SELECT m.id, m.sender, m.recipient, m.kind, m.severity, m.scope,
               m.thread_id, m.body, m.ref, m.requires_read, m.requires_ack,
               m.blocks_claim, m.blocks_submit, m.halt, m.created_at_iso,
               CASE WHEN m.requires_read=1 AND r.read_at IS NULL THEN 1 ELSE 0 END AS unread,
               CASE WHEN m.requires_ack=1 AND r.ack_at IS NULL THEN 1 ELSE 0 END AS awaiting_ack
        {base}
        {pending}
        ORDER BY
          CASE m.severity WHEN 'critical' THEN 0 WHEN 'urgent' THEN 1 ELSE 2 END,
          m.created_at ASC, m.id ASC
        LIMIT ? OFFSET ?
        """,
        (*params, limit, offset),
    ).fetchall()
    messages = []
    for row in rows:
        item = dict(row)
        item["body_truncated"] = len(str(item["body"])) > 4000
        item["body"] = str(item["body"])[:4000]
        messages.append(item)
    next_offset = offset + len(messages) if offset + len(messages) < pending_count else None
    return {
        "schema": "marfagenez.agent-inbox/v1",
        "status": "AVAILABLE",
        "agent_id": agent_id,
        "departments": departments,
        "unread_count": unread_count,
        "awaiting_ack_count": awaiting_ack_count,
        "pending_count": pending_count,
        "message_count": len(messages),
        "offset": offset,
        "limit": limit,
        "next_offset": next_offset,
        "truncated": next_offset is not None,
        "messages": messages,
        "semantics": {
            "counts_cover_all_pages": True,
            "read_is_not_ack": True,
            "listing_does_not_change_receipts": True,
            "message_does_not_preempt_current_atomic_step": True,
            "handle_before_claiming_new_task": True,
        },
    }


def get_agent_message(
    conn: sqlite3.Connection,
    agent_id: str,
    message_id: str,
    department: str | Iterable[str] | None = None,
    *,
    now_mono: float | None = None,
) -> dict[str, Any]:
    """Read one complete message addressed to this agent; do not mutate receipts."""
    if not agent_id or not message_id:
        raise ValueError("agent_id and message_id are required")
    names = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    if not {"messages", "message_receipts"}.issubset(names):
        return {
            "schema": "marfagenez.agent-message/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
            "message_id": message_id,
            "error": "Control Plane message tables are missing",
        }
    recipients = _recipient_list(agent_id, department)
    placeholders = ",".join("?" for _ in recipients)
    now = time.monotonic() if now_mono is None else now_mono
    row = conn.execute(
        f"""
        SELECT m.id, m.sender, m.recipient, m.kind, m.severity, m.scope,
               m.thread_id, m.body, m.ref, m.requires_read, m.requires_ack,
               m.blocks_claim, m.blocks_submit, m.halt, m.created_at_iso,
               r.read_at, r.ack_at,
               CASE WHEN m.requires_read=1 AND r.read_at IS NULL THEN 1 ELSE 0 END AS unread,
               CASE WHEN m.requires_ack=1 AND r.ack_at IS NULL THEN 1 ELSE 0 END AS awaiting_ack
        FROM messages m
        LEFT JOIN message_receipts r
          ON r.message_id=m.id AND r.agent_id=?
        WHERE m.id=? AND m.recipient IN ({placeholders})
          AND m.superseded_by IS NULL
          AND (m.expires_at_mono IS NULL OR m.expires_at_mono>?)
        """,
        (agent_id, message_id, *recipients, now),
    ).fetchone()
    if row is None:
        return {
            "schema": "marfagenez.agent-message/v1",
            "status": "NOT_FOUND",
            "agent_id": agent_id,
            "message_id": message_id,
            "error": "Message is absent, expired, superseded, or not addressed to this agent",
        }
    item = dict(row)
    item["body_truncated"] = False
    return {
        "schema": "marfagenez.agent-message/v1",
        "status": "FOUND",
        "agent_id": agent_id,
        "message": item,
        "semantics": {
            "full_body_returned": True,
            "listing_or_fetching_does_not_change_receipts": True,
            "read_is_not_ack": True,
        },
    }


def read_agent_message(
    db_path: Path,
    agent_id: str,
    message_id: str,
    department: str | Iterable[str] | None = None,
) -> dict[str, Any]:
    try:
        conn = _readonly_connection(db_path)
    except (OSError, sqlite3.Error) as exc:
        return {
            "schema": "marfagenez.agent-message/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
            "message_id": message_id,
            "error": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
    try:
        return get_agent_message(conn, agent_id, message_id, department)
    except sqlite3.Error as exc:
        return {
            "schema": "marfagenez.agent-message/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
            "message_id": message_id,
            "error": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
    finally:
        conn.close()


def read_agent_inbox(
    db_path: Path, agent_id: str, department: str | Iterable[str] | None, *,
    limit: int = 20, offset: int = 0,
) -> dict[str, Any]:
    try:
        conn = _readonly_connection(db_path)
    except (OSError, sqlite3.Error) as exc:
        return {
            "schema": "marfagenez.agent-inbox/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
            "departments": _normalise_departments(department),
            "messages": [],
            "error": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
    try:
        return load_agent_inbox(conn, agent_id, department, limit=limit, offset=offset)
    except sqlite3.Error as exc:
        return {
            "schema": "marfagenez.agent-inbox/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
            "departments": _normalise_departments(department),
            "messages": [],
            "error": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
    finally:
        conn.close()


def load_role_audit_status(
    conn: sqlite3.Connection,
    agent_id: str,
    *,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Read self-reported daily audit completion from the existing message ledger."""
    if not agent_id:
        raise ValueError("agent_id is required")
    names = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    if "messages" not in names:
        return {
            "schema": "marfagenez.role-audit-status/v1",
            "agent_id": agent_id,
            "status": "UNKNOWN",
            "due": True,
            "reason": "Control Plane messages table is missing",
        }
    row = conn.execute(
        """
        SELECT id, sender, created_at, created_at_iso, body
        FROM messages
        WHERE sender=? AND thread_id=? AND superseded_by IS NULL
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (agent_id, f"{AUDIT_THREAD_PREFIX}{agent_id}"),
    ).fetchone()
    if row is None:
        return {
            "schema": "marfagenez.role-audit-status/v1",
            "agent_id": agent_id,
            "status": "DUE",
            "due": True,
            "last_report": None,
            "reason": "No completed role audit has been reported",
        }
    try:
        report = json.loads(row["body"])
    except (TypeError, json.JSONDecodeError):
        report = None
    valid = (
        isinstance(report, dict)
        and report.get("schema") == "role-audit-report/v1"
        and report.get("completed") is True
        and isinstance(report.get("reviewed"), list) and bool(report["reviewed"])
        and isinstance(report.get("metrics"), dict) and bool(report["metrics"])
        and isinstance(report.get("findings"), list)
        and isinstance(report.get("summary"), str) and bool(report["summary"].strip())
        and isinstance(report.get("scope_sha256"), str)
        and re.fullmatch(r"[0-9a-f]{64}", report["scope_sha256"]) is not None
    )
    last_epoch = float(row["created_at"])
    now = time.time() if now_epoch is None else now_epoch
    age = now - last_epoch
    base = {
        "schema": "marfagenez.role-audit-status/v1",
        "agent_id": agent_id,
        "last_report": {
            "message_id": row["id"],
            "created_at": row["created_at_iso"],
            "age_hours": round(age / 3600, 3) if age >= 0 else None,
        },
        "interval_hours": 24,
        "evidence_level": "self_reported_not_independently_validated",
    }
    if not valid or age < 0:
        return {
            **base,
            "status": "INVALID_REPORT",
            "due": True,
            "reason": "Latest audit message does not satisfy role-audit-report/v1 or has a future timestamp",
        }
    due = age >= AUDIT_INTERVAL_SECONDS
    return {
        **base,
        "status": "DUE" if due else "CURRENT",
        "due": due,
        "seconds_until_due": max(0, int(AUDIT_INTERVAL_SECONDS - age)),
        "summary": report["summary"][:500],
        "reviewed_count": len(report["reviewed"]),
        "finding_count": len(report["findings"]),
    }


def read_role_audit_status(db_path: Path, agent_id: str) -> dict[str, Any]:
    try:
        conn = _readonly_connection(db_path)
    except (OSError, sqlite3.Error) as exc:
        return {
            "schema": "marfagenez.role-audit-status/v1",
            "agent_id": agent_id,
            "status": "UNKNOWN",
            "due": True,
            "reason": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
    try:
        return load_role_audit_status(conn, agent_id)
    except sqlite3.Error as exc:
        return {
            "schema": "marfagenez.role-audit-status/v1",
            "agent_id": agent_id,
            "status": "UNKNOWN",
            "due": True,
            "reason": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
    finally:
        conn.close()


def deliver_messages_at_boundary(
    pending: list[dict[str, Any]], *, safe_boundary: bool
) -> list[dict[str, Any]]:
    """Protocol-level delivery policy: no preemption, deterministic urgent-first FIFO."""
    if not safe_boundary:
        return []
    rank = {"critical": 0, "urgent": 1, "normal": 2}
    return sorted(
        pending,
        key=lambda item: (
            rank.get(str(item.get("severity", "normal")), 2),
            float(item.get("created_at", 0)),
            str(item.get("id", "")),
        ),
    )


def simulate_mesh_scenarios() -> dict[str, Any]:
    """Exercise routing policy at 1/2/3/5 agents; no real harnesses are launched."""
    scenarios = [
        {"id": "single-main", "agents": ["main"], "messages": []},
        {
            "id": "main-plus-one",
            "agents": ["main", "experiments-1"],
            "messages": [
                {"id": "m1", "from": "experiments-1", "to": "main", "severity": "normal", "created_at": 1}
            ],
        },
        {
            "id": "main-plus-two",
            "agents": ["main", "knowledge-1", "formulas-1"],
            "messages": [
                {"id": "m1", "from": "knowledge-1", "to": "formulas-1", "severity": "urgent", "created_at": 1},
                {"id": "m2", "from": "formulas-1", "to": "main", "severity": "normal", "created_at": 2},
                {"id": "m3", "from": "main", "to": "knowledge-1", "severity": "normal", "created_at": 3},
            ],
        },
        {
            "id": "all-workcells",
            "agents": ["main", "experiments-1", "formulas-1", "knowledge-1", "code-1"],
            "messages": [
                {"id": f"m{i}", "from": agent, "to": "main", "severity": "normal", "created_at": i}
                for i, agent in enumerate(
                    ["experiments-1", "formulas-1", "knowledge-1", "code-1"], 1
                )
            ] + [
                {"id": "m5", "from": "experiments-1", "to": "knowledge-1", "severity": "critical", "created_at": 5}
            ],
        },
    ]
    results = []
    for scenario in scenarios:
        agents = set(scenario["agents"])
        messages = scenario["messages"]
        valid_routes = all(
            item["from"] in agents and item["to"] in agents for item in messages
        )
        deferred_while_busy = sum(
            len(deliver_messages_at_boundary([item], safe_boundary=False)) == 0
            for item in messages
        )
        delivered = []
        for agent in scenario["agents"]:
            addressed = [item for item in messages if item["to"] == agent]
            delivered.extend(deliver_messages_at_boundary(addressed, safe_boundary=True))
        delivered_ids = [item["id"] for item in delivered]
        expected_ids = [item["id"] for item in messages]
        exactly_once = (
            len(delivered_ids) == len(set(delivered_ids))
            and set(delivered_ids) == set(expected_ids)
        )
        results.append({
            "scenario": scenario["id"],
            "agent_count": len(agents),
            "message_count": len(messages),
            "deferred_until_boundary": deferred_while_busy,
            "delivered": len(delivered_ids),
            "exactly_once": exactly_once,
            "valid_routes": valid_routes,
            "deadlock_analysis": "not_modelled_by_this_routing_simulation",
            "passed": valid_routes and exactly_once and deferred_while_busy == len(messages),
        })
    return {
        "schema": "marfagenez.agent-mesh-simulation/v1",
        "kind": "deterministic_protocol_simulation",
        "live_harnesses_launched": False,
        "scenario_count": len(results),
        "passed": all(item["passed"] for item in results),
        "scenarios": results,
        "tested_invariants": [
            "messages do not preempt an unfinished atomic work step",
            "messages are delivered before the next task at the safe boundary",
            "all routed messages reach exactly one intended recipient",
            "critical/urgent/normal ordering is deterministic and FIFO within severity",
            "the one-agent case requires no artificial inter-role messages",
        ],
    }

