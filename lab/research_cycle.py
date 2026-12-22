"""Cross-domain research loop and read-only agent mailbox helpers.

This module is a projection over the existing Control Plane and scientific
artifacts. It creates no database, queue, daemon, or authority of its own.
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

AUDIT_INTERVAL_SECONDS = 24 * 60 * 60
AUDIT_THREAD_PREFIX = "role-audit/"
DEPARTMENTS = ("experiments", "formulas", "knowledge", "code")
ALL_ROLES = ("main",) + DEPARTMENTS

RESEARCH_SURFACES: tuple[dict[str, Any], ...] = (
    {
        "id": "literature",
        "name": "Литературные данные и научные утверждения",
        "purpose": "Находить опубликованные результаты, первичные данные, методы, условия, отрицательные результаты и противоречия.",
        "repository_locations": ["papers/", "kg/claims.jsonl", "kg/nodes.jsonl", "kg/meta.json"],
        "optional_locations_to_discover": ["literature/"],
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
            "results/experiments/", "lab/state/experiment-passports/",
            "kg/nodes.jsonl (experiment/run/evidence nodes)",
        ],
        "optional_locations_to_discover": ["datasets/", "data/"],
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


def build_research_cycle(
    department: str,
    *,
    task_id: str | None = None,
    task_spec: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the mandatory but demand-bounded before/during/after research loop."""
    if department not in ALL_ROLES:
        raise ValueError(f"unknown research department: {department!r}")
    spec = task_spec if isinstance(task_spec, dict) else {}
    refs: set[str] = set()

    def collect(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for child_key, child in value.items():
                if child_key.lower() in {
                    "kg_nodes", "claim_ids", "formula_ids", "literature_ids",
                    "theorem_ids", "experiment_ids", "dataset_ids", "prior_results",
                    "evidence_ids", "run_ids", "related_nodes", "source_refs",
                }:
                    collect(child, child_key)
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
        "enforcement_status": "context_instruction_and_due_audit_only; submission validator does not yet enforce cycle completion",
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
            "inbox_command": "python3 lab/cli/main.py message-inbox --agent <agent-id> --department <department>",
            "read_command": "python3 lab/cli/main.py message-read --message <MSG-ID> --agent <agent-id>",
            "ack_command": "python3 lab/cli/main.py message-ack --message <MSG-ID> --agent <agent-id>",
            "send_command": "python3 lab/cli/main.py message-send <message.json>",
            "finish_current_atomic_step_first": True,
            "check_inbox_before_new_task": True,
            "read_only_until_handled": True,
            "ack_only_after_handling_or_explicit_deferral": True,
            "default_blocks_claim": False,
            "default_blocks_submit": False,
            "default_halt": False,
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


def resolve_research_references(root: Path, refs: list[str]) -> dict[str, Any]:
    """Resolve explicit cross-surface IDs using the canonical KG index and one-hop edges."""
    from lab.agent_environment import _load_knowledge_context

    cleaned = sorted({ref.strip() for ref in refs if isinstance(ref, str) and ref.strip()})
    return _load_knowledge_context(root, cleaned)


def _readonly_connection(db_path: Path) -> sqlite3.Connection:
    path = db_path.resolve(strict=True)
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def load_agent_inbox(
    conn: sqlite3.Connection,
    agent_id: str,
    department: str | None,
    *,
    limit: int = 20,
    now_mono: float | None = None,
) -> dict[str, Any]:
    """Read the existing durable inbox; never marks messages read or acknowledged."""
    if not agent_id or limit < 1 or limit > 100:
        raise ValueError("agent_id is required and limit must be between 1 and 100")
    names = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    if not {"messages", "message_receipts"}.issubset(names):
        return {
            "schema": "marfagenez.agent-inbox/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
            "messages": [],
            "error": "Control Plane message tables are missing",
        }
    recipients = [agent_id, "all"]
    if department:
        recipients.insert(1, f"department:{department}")
    placeholders = ",".join("?" for _ in recipients)
    now = time.monotonic() if now_mono is None else now_mono
    rows = conn.execute(
        f"""
        SELECT m.id, m.sender, m.recipient, m.kind, m.severity, m.scope,
               m.thread_id, m.body, m.ref, m.requires_read, m.requires_ack,
               m.blocks_claim, m.blocks_submit, m.halt, m.created_at_iso,
               CASE WHEN m.requires_read=1 AND r.read_at IS NULL THEN 1 ELSE 0 END AS unread,
               CASE WHEN m.requires_ack=1 AND r.ack_at IS NULL THEN 1 ELSE 0 END AS awaiting_ack
        FROM messages m
        LEFT JOIN message_receipts r
          ON r.message_id=m.id AND r.agent_id=?
        WHERE m.recipient IN ({placeholders})
          AND m.superseded_by IS NULL
          AND (m.expires_at_mono IS NULL OR m.expires_at_mono>?)
          AND (
            (m.requires_read=1 AND r.read_at IS NULL)
            OR (m.requires_ack=1 AND r.ack_at IS NULL)
            OR m.halt=1 OR m.blocks_claim=1 OR m.blocks_submit=1
          )
        ORDER BY
          CASE m.severity WHEN 'critical' THEN 0 WHEN 'urgent' THEN 1 ELSE 2 END,
          m.created_at ASC, m.id ASC
        LIMIT ?
        """,
        (agent_id, *recipients, now, limit + 1),
    ).fetchall()
    truncated = len(rows) > limit
    messages = []
    for row in rows[:limit]:
        item = dict(row)
        item["body_truncated"] = len(str(item["body"])) > 4000
        item["body"] = str(item["body"])[:4000]
        messages.append(item)
    return {
        "schema": "marfagenez.agent-inbox/v1",
        "status": "AVAILABLE",
        "agent_id": agent_id,
        "department": department,
        "unread_count": sum(int(bool(item["unread"])) for item in messages),
        "awaiting_ack_count": sum(int(bool(item["awaiting_ack"])) for item in messages),
        "message_count": len(messages),
        "truncated": truncated,
        "messages": messages,
        "semantics": {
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
    department: str | None = None,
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
    recipients = [agent_id, "all"]
    if department:
        recipients.append(f"department:{department}")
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
    department: str | None = None,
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
    db_path: Path, agent_id: str, department: str | None, *, limit: int = 20
) -> dict[str, Any]:
    try:
        conn = _readonly_connection(db_path)
    except (OSError, sqlite3.Error) as exc:
        return {
            "schema": "marfagenez.agent-inbox/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
            "messages": [],
            "error": f"{type(exc).__name__}: {str(exc)[:500]}",
        }
    try:
        return load_agent_inbox(conn, agent_id, department, limit=limit)
    except sqlite3.Error as exc:
        return {
            "schema": "marfagenez.agent-inbox/v1",
            "status": "UNAVAILABLE",
            "agent_id": agent_id,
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

