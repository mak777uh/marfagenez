"""Read-only, version-pinned task context compiler for Marfagenez agents.

This is the first vertical slice of the agent-native research environment. It
uses the existing Control Plane, rights registry, role cards, and knowledge
graph. It does not create another queue, graph, policy store, or task state.
It never claims work, grants capabilities, executes tools, or mutates state.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from lab.service.control import _canon, _sha, _validate_task_schema, current_boot_id

SCHEMA = "agent-context/v1"
DEFAULT_DB = Path("lab/state/control.db")
ROLE_BY_DEPARTMENT = {
    "experiments": "lab/workcells/experiments/ROLE.md",
    "formulas": "lab/workcells/formulas/ROLE.md",
    "knowledge": "lab/workcells/knowledge/ROLE.md",
    "code": "lab/workcells/coder/ROLE.md",
}
BASE_CONTEXT_SOURCES = (
    ("GOAL.md", "Научная цель и границы L1–L4"),
    ("NOT-CLAIMED.md", "Запрет на выводы, которые проект не подтверждает"),
    ("PROTOCOL.md", "Обязательные правила научной работы"),
    ("lab/CHARTER.md", "Источник истины о лаборатории и Control Plane"),
    ("lab/MAIN.md", "Порядок координации, принятия и интеграции"),
    ("lab/policy/rights.json", "Машинная запись полномочий"),
    ("lab/schemas/v1/task.schema.json", "Контракт неизменяемой версии задачи"),
    ("lab/schemas/v1/common.schema.json", "Общие типы и допустимые статусы task/v1"),
    ("lab/service/control.py", "Исполняемая реализация Control Plane, используемая при проверке"),
    ("docs/ATLAS.md", "Навигация по состоянию научного знания"),
    ("docs/QUEUE.md", "Каноническая очередь исследовательских ходов"),
    ("kg/claims.jsonl", "Канонические записи клеймов графа знаний"),
    ("kg/nodes.jsonl", "Сгенерированный индекс узлов графа; не источник истины"),
    ("kg/meta.json", "Мета-снимок и контроль свежести индекса KG"),
)
OPERATING_FRAME_SECTIONS = {
    "GOAL.md": (
        "1. Вопрос",
        "2. Что НЕ является критерием успеха",
        "3. Четыре принципа",
        "4. Три уровня, которые нельзя смешивать",
        "7. Чего мы не утверждаем",
        "8. Что значит «получилось»",
    ),
    "NOT-CLAIMED.md": (
        "О среде", "О математике", "О результатах про других",
        "О новизне и эмерджентности", "О коде", "Итог",
    ),
    "PROTOCOL.md": (
        "1. Арифметика до прогона", "2. Контроль проходит три теста",
        "3. Читай числа до вывода", "4. Пять исходов, не два",
        "5. Каждое плечо пишет хэш динамики",
        "6. Каждый отчёт содержит «что это не доказывает»",
        "7. Не заполнять пробел правдоподобным числом",
        "8. Невысказанное условие — неопределённость, а не допущение",
        "9. Readout — камера, не рука", "10. Ничего наружу без явного «да»",
    ),
    "lab/CHARTER.md": (
        "1. Назначение", "2. Роли и права", "3. Контур доверия",
        "4. PROTECTED-зоны", "6. Жизненный цикл задачи",
        "7. Claim, lease и fencing", "9. Валидация и приёмка",
        "10. Интеграция", "11. Аудит",
        "15. Continuous Formalization и событийная маршрутизация",
    ),
    "lab/MAIN.md": (
        "2. Решения", "3. Интеграция", "4. Публикация задач",
        "5. Сообщения", "6. Субагенты", "8. Неприкосновенные правила репозитория",
    ),
}
OPERATING_FRAME_TRUNCATIONS = {
    # The current-state table below this marker is large and changes frequently;
    # the scientific ladder and its evidence threshold are the stable bootstrap.
    ("GOAL.md", "1. Вопрос"): "**Где мы на этой лестнице**",
}
# Existing sections not loaded into the compact bootstrap are explicitly classified.
# Any new/unclassified heading blocks entry instead of silently vanishing from context.
IGNORED_OPERATING_FRAME_SECTIONS = {
    "GOAL.md": {
        "1a. Слон", "5. Правило двух формулировок", "6. Правило честного счёта",
        "9. Откуда это",
    },
    "NOT-CLAIMED.md": {"О пилоте CSLib (`cslib-probe/`)", "О проекте"},
    "PROTOCOL.md": {
        "0. Всё в WSL", "11. Проверь простое прежде сложного",
        "12. Что считается проверкой", "13. Не коммитить артефакты",
        "14. Режимы отказа, против которых построен этот файл",
        "15. Из сессии 2026-11-11",
        "16. Из сессии 2026-11-12: измеренное число, равное входному",
        "17. Ошибки восьмого типа: измерение, которое несёт в себе прибор",
        "18. Ошибки девятого типа: число, прочитанное не у той популяции",
        "19. Ошибки десятого типа: порядок операций как скрытый параметр",
        "20. Вопрос не задаётся в пустоту",
        "12. Инструменты гейта названы здесь",
        "Ловушка среды: упавший тест пишет дамп на 2 ГБ",
    },
    "lab/CHARTER.md": {
        "5. Идентификаторы и время", "8. Сообщения", "12. Канонические схемы",
        "13. Не цели", "14. Открытые параметры",
        "16. P1 detector математических возможностей (пилот)",
    },
    "lab/MAIN.md": {
        "1. Рабочий цикл (порядок обязателен; пропуск шага = цикл не закрыт)",
        "7. Метрики, которые main обязан собирать", "9. Циклы агентов",
        "13. Отчёт владельцу простым языком (правило 2026-11-27)",
        "19. Гигиена машины и WSL (правило владельца 2026-12-01: «не забывай чистить после себя память машины и всл и добавь это в инструкции»)",
        "20. Приоритет: раздача задач и валидация (правило 2026-12-01)",
        "25. Департамент без исполнителя: main берёт сам или спавнит субагента (правило владельца 2026-12-03)",
        "26. Предел аренд и передача ролей сабагентам (решение владельца 04.12.2026; дополнение 06.12)",
        "Справочник — lab/MAIN-REFERENCE.md",
    },
}
PATH_KEYS = {
    "path", "file", "file_path", "source_path", "artifact_path",
    "target_file", "source_file", "target_path",
}
REFERENCE_KEYS = {
    "kg_nodes", "kg_node_ids", "node_ids", "claim_ids", "formula_ids",
    "literature_ids", "prior_results", "related_nodes", "knowledge_nodes",
    "theorem_ids", "formula_refs", "claim_refs",
}
STRICT_REFERENCE_KEYS = {
    "kg_nodes", "kg_node_ids", "node_ids", "claim_ids", "formula_ids",
    "literature_ids", "related_nodes", "knowledge_nodes",
}
ROLE_SECTION_TERMS = (
    "назначение", "вход", "правила работы", "выход", "валидация",
    "автономность", "continuous formalization", "проверка работы",
    "обязанности перед main", "общие обязанности", "субагенты",
)
MAX_KG_NODES = 24
MAX_KG_TEXT = 2400


class EnvironmentError(RuntimeError):
    """The environment cannot safely construct an agent context."""


def _json_bytes(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EnvironmentError(f"cannot read valid JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise EnvironmentError(f"expected JSON object in {path}")
    return value


def _safe_repo_file(root: Path, relpath: str) -> Path:
    candidate = Path(relpath)
    if candidate.is_absolute() or ".." in candidate.parts or not relpath.strip():
        raise EnvironmentError(f"unsafe repository path in task: {relpath!r}")
    lexical = root / candidate
    cursor = root
    for part in candidate.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise EnvironmentError(f"symlink component is not an allowed context source: {relpath}")
    try:
        resolved = lexical.resolve(strict=True)
        resolved.relative_to(root.resolve())
    except (OSError, ValueError) as exc:
        raise EnvironmentError(f"path is missing or escapes repository: {relpath}") from exc
    if lexical.is_symlink() or not resolved.is_file():
        raise EnvironmentError(f"context source must be a regular non-symlink file: {relpath}")
    return resolved


def _source_pin(root: Path, relpath: str, reason: str) -> dict[str, Any]:
    path = _safe_repo_file(root, relpath)
    data = path.read_bytes()
    return {
        "path": relpath,
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data),
        "reason": reason,
    }


def _collect_task_paths(value: Any, found: set[str]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in PATH_KEYS and isinstance(child, str):
                raw = child.strip()
                if raw and "://" not in raw:
                    found.add(raw)
            _collect_task_paths(child, found)
    elif isinstance(value, list):
        for child in value:
            _collect_task_paths(child, found)


def _collect_task_references(value: Any, found: list[tuple[str, bool]], key: str = "") -> None:
    """Collect only references placed in explicit graph/reference fields.

    The boolean marks fields whose contract explicitly promises KG node IDs;
    an unresolved ID in such a field blocks context construction.
    """
    if isinstance(value, dict):
        for child_key, child in value.items():
            _collect_task_references(child, found, child_key)
    elif isinstance(value, list):
        if key in REFERENCE_KEYS:
            strict = key in STRICT_REFERENCE_KEYS
            for child in value:
                if isinstance(child, str) and child.strip():
                    found.append((child.strip(), strict))
                elif isinstance(child, dict):
                    for field in ("id", "node_id", "ref"):
                        item = child.get(field)
                        if isinstance(item, str) and item.strip():
                            found.append((item.strip(), strict))
        else:
            for child in value:
                _collect_task_references(child, found, key)
    elif key in REFERENCE_KEYS and isinstance(value, str) and value.strip():
        found.append((value.strip(), key in STRICT_REFERENCE_KEYS))


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    if not db_path.is_file():
        raise EnvironmentError(
            f"canonical Control Plane database not found: {db_path}; "
            "do not initialize a second database"
        )
    uri = f"file:{quote(str(db_path.resolve()), safe='/')}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=5.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        # A single read transaction prevents a concurrent claim/version update
        # from producing a context assembled from different DB snapshots.
        conn.execute("BEGIN")
        return conn
    except sqlite3.Error as exc:
        raise EnvironmentError(f"cannot open Control Plane read-only: {exc}") from exc


def _load_task_and_lease(
    db_path: Path, task_id: str, agent_id: str
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    conn = _connect_readonly(db_path)
    try:
        table_names = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        required_tables = {"tasks", "task_versions", "leases", "dependencies"}
        missing = sorted(required_tables - table_names)
        if missing:
            raise EnvironmentError(
                "Control Plane schema is incomplete; missing tables: " + ", ".join(missing)
            )

        task_row = conn.execute(
            "SELECT id, department, status, current_version, lease_epoch, claimed_by "
            "FROM tasks WHERE id=?",
            (task_id,),
        ).fetchone()
        if task_row is None:
            raise EnvironmentError(f"task not found in canonical Control Plane: {task_id}")
        if task_row["status"] != "claimed" or task_row["claimed_by"] != agent_id:
            raise EnvironmentError(
                "task is not currently claimed by this agent "
                f"(status={task_row['status']!r}, claimed_by={task_row['claimed_by']!r})"
            )

        version = int(task_row["current_version"])
        version_row = conn.execute(
            "SELECT task_version_sha256, payload_json FROM task_versions "
            "WHERE task_id=? AND version=?",
            (task_id, version),
        ).fetchone()
        if version_row is None:
            raise EnvironmentError("current TaskVersion is missing")
        try:
            payload = json.loads(version_row["payload_json"])
        except (json.JSONDecodeError, TypeError) as exc:
            raise EnvironmentError(f"TaskVersion payload is invalid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise EnvironmentError("TaskVersion payload must be a JSON object")
        if payload.get("id") != task_id or payload.get("version") != version:
            raise EnvironmentError("TaskVersion identity does not match Control Plane row")
        if payload.get("department") != task_row["department"]:
            raise EnvironmentError("TaskVersion department does not match Control Plane row")
        stored_hash = str(version_row["task_version_sha256"])
        if payload.get("task_version_sha256") != stored_hash:
            raise EnvironmentError("TaskVersion hash field does not match database record")
        unhashed = dict(payload)
        unhashed.pop("task_version_sha256", None)
        computed_hash = _sha(_canon(unhashed))
        if computed_hash != stored_hash:
            raise EnvironmentError(
                f"TaskVersion hash mismatch: stored={stored_hash}, computed={computed_hash}"
            )
        try:
            _validate_task_schema(payload)
        except Exception as exc:
            raise EnvironmentError(f"TaskVersion fails task/v1 schema: {exc}") from exc

        leases = conn.execute(
            "SELECT lease_id, task_version, lease_epoch, agent_id, state, expires_at, "
            "expires_at_mono, max_expires_at_mono, boot_id "
            "FROM leases WHERE task_id=? AND state='active' ORDER BY issued_at DESC",
            (task_id,),
        ).fetchall()
        if len(leases) != 1 or leases[0]["agent_id"] != agent_id:
            owners = [row["agent_id"] for row in leases]
            raise EnvironmentError(
                f"expected exactly one active lease owned by {agent_id}; found owners={owners}"
            )
        lease = dict(leases[0])
        if int(lease["task_version"]) != version:
            raise EnvironmentError("active lease is pinned to a different task version")
        if int(lease["lease_epoch"]) != int(task_row["lease_epoch"]):
            raise EnvironmentError("active lease epoch does not match current task epoch")
        if lease["boot_id"] is None:
            raise EnvironmentError(
                "active lease has no boot_id; reclaim it under the current fencing protocol"
            )
        now_boot_id = current_boot_id()
        if lease["boot_id"] == "unknown" or now_boot_id == "unknown":
            raise EnvironmentError(
                "cannot verify active lease boot identity; refuse monotonic expiry check"
            )
        if lease["boot_id"] != now_boot_id:
            raise EnvironmentError("active lease belongs to a different kernel boot")
        if lease["expires_at_mono"] is None or lease["max_expires_at_mono"] is None:
            raise EnvironmentError("active lease lacks monotonic expiry bounds")
        now_mono = time.monotonic()
        if float(lease["expires_at_mono"]) <= now_mono:
            raise EnvironmentError("active lease has expired on the current monotonic clock")
        if float(lease["max_expires_at_mono"]) <= now_mono:
            raise EnvironmentError("active lease has reached max_expires_at_mono")

        db_dependencies = [
            {
                "task_id": row["required_task_id"],
                "required_task_version": int(row["required_task_version"]),
                "required_state": row["required_state"],
                "required_artifact_sha256": row["required_artifact_sha256"],
            }
            for row in conn.execute(
                "SELECT required_task_id, required_task_version, required_state, "
                "required_artifact_sha256 FROM dependencies WHERE task_id=? "
                "ORDER BY required_task_id, required_task_version",
                (task_id,),
            ).fetchall()
        ]
        payload_dependencies = sorted(
            [
                {
                    "task_id": item["task_id"],
                    "required_task_version": int(item["required_task_version"]),
                    "required_state": item["required_state"],
                    "required_artifact_sha256": item["required_artifact_sha256"],
                }
                for item in payload.get("dependencies", [])
            ],
            key=lambda item: (item["task_id"], item["required_task_version"]),
        )
        if db_dependencies != payload_dependencies:
            raise EnvironmentError(
                "task payload dependencies differ from Control Plane dependency rows"
            )

        task = {
            "id": task_id,
            "department": task_row["department"],
            "status": task_row["status"],
            "current_version": version,
            "lease_epoch": int(task_row["lease_epoch"]),
            "claimed_by": task_row["claimed_by"],
            "version_sha256": stored_hash,
            "payload": payload,
        }
        return task, lease, db_dependencies
    except sqlite3.Error as exc:
        raise EnvironmentError(f"Control Plane read failed: {exc}") from exc
    finally:
        conn.close()


def _role_context(role_text: str) -> tuple[list[str], str]:
    """Keep the operative role sections; leave the full source addressable."""
    lines = role_text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    title = lines[0] if lines and lines[0].startswith("# ") else ""
    current_heading: str | None = None
    current_lines: list[str] = []
    for line in lines[1:] if title else lines:
        if line.startswith("## "):
            if current_heading is not None:
                sections.append((current_heading, current_lines))
            current_heading, current_lines = line[3:].strip(), [line]
        elif current_heading is not None:
            current_lines.append(line)
    if current_heading is not None:
        sections.append((current_heading, current_lines))

    selected: list[str] = []
    included: list[str] = []
    for heading, body in sections:
        low = heading.lower()
        if any(term in low for term in ROLE_SECTION_TERMS):
            included.append(heading)
            selected.extend(body)
            selected.append("")
    content = "\n".join(([title] if title else []) + selected).strip()
    if not content:
        raise EnvironmentError(
            "role card has no recognized operational sections; update the context compiler "
            "rather than silently loading an unfiltered document"
        )
    return included, content



def _extract_operating_frame(root: Path) -> dict[str, Any]:
    """Load a compact, version-pinned subset of the existing canonical rules.

    This is a projection, not a second policy store: section bodies are read
    directly from the canonical Markdown at the pinned task commit. Missing
    required headings fail closed so renamed/removed obligations cannot vanish
    silently from new agent contexts.
    """
    documents: list[dict[str, Any]] = []
    total_chars = 0
    for relpath, wanted_headings in OPERATING_FRAME_SECTIONS.items():
        path = _safe_repo_file(root, relpath)
        content = path.read_text(encoding="utf-8")
        sections: list[tuple[str, str]] = []
        heading: str | None = None
        body: list[str] = []
        for line in content.splitlines():
            if line.startswith("## "):
                if heading is not None:
                    sections.append((heading, "\n".join(body).strip()))
                heading = line[3:].strip()
                body = [line]
            elif heading is not None:
                body.append(line)
        if heading is not None:
            sections.append((heading, "\n".join(body).strip()))
        heading_names = [name for name, _body in sections]
        duplicates = sorted({name for name in heading_names if heading_names.count(name) > 1})
        if duplicates:
            raise EnvironmentError(
                f"duplicate section headings in {relpath}: " + ", ".join(duplicates)
            )
        by_heading = {name: text for name, text in sections}
        missing = [name for name in wanted_headings if name not in by_heading]
        if missing:
            raise EnvironmentError(
                f"required operating-frame sections missing in {relpath}: "
                + ", ".join(missing)
            )
        known = set(wanted_headings) | IGNORED_OPERATING_FRAME_SECTIONS.get(relpath, set())
        unknown = sorted(set(by_heading) - known)
        if unknown:
            raise EnvironmentError(
                f"unclassified operating-frame sections in {relpath}: "
                + ", ".join(unknown)
                + "; classify as included or intentionally excluded before agent entry"
            )
        selected = []
        for name in wanted_headings:
            section_text = by_heading[name]
            marker = OPERATING_FRAME_TRUNCATIONS.get((relpath, name))
            if marker and marker in section_text:
                section_text = section_text.split(marker, 1)[0].rstrip()
            selected.append({"heading": name, "content": section_text})
            total_chars += len(section_text)
        documents.append({
            "path": relpath,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "selected_sections": selected,
        })
    return {
        "schema": "agent-operating-frame/v1",
        "source_of_truth": "selected sections are live projections of the pinned canonical Markdown files",
        "documents": documents,
        "characters": total_chars,
        "scope_note": (
            "The frame is deliberately partial. Sources remain pinned in the package; "
            "task-specific KG context and exact referenced artifacts are separate. "
            "Do not infer scientific status from navigation or from this bootstrap alone."
        ),
    }


def _kg_ref_targets(nodes: list[dict[str, Any]], by_id: dict[str, dict[str, Any]], ref: str) -> set[str]:
    """Mirror the exact KG reference rules used by kg/kg.py:ref_targets."""
    if ref in by_id:
        return {ref}
    if ref.startswith("FINDING-") and ("EV-" + ref) in by_id:
        return {"EV-" + ref}
    if ref.startswith("EXP-"):
        out = {
            node["id"] for node in nodes
            if node.get("kind") == "experiment" and ref in (node.get("text") or "")
        }
        if ("EV-" + ref) in by_id:
            out.add("EV-" + ref)
        return out
    if "/" in ref:
        return {
            node["id"] for node in nodes
            if node.get("kind") == "experiment"
            and any(str(ev.get("ref", "")) == ref for ev in (node.get("evidence") or []))
        }
    return set()


def _load_knowledge_context(root: Path, refs: list[str]) -> dict[str, Any]:
    nodes_path = _safe_repo_file(root, "kg/nodes.jsonl")
    meta_path = _safe_repo_file(root, "kg/meta.json")
    nodes_digest = hashlib.sha256(nodes_path.read_bytes()).hexdigest()
    meta = _read_json(meta_path)
    nodes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    try:
        for line_no, line in enumerate(nodes_path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            item = json.loads(line)
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                raise EnvironmentError(f"invalid KG node at line {line_no}")
            if item["id"] in seen_ids:
                raise EnvironmentError(f"duplicate KG node id: {item['id']}")
            seen_ids.add(item["id"])
            nodes.append(item)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EnvironmentError(f"cannot read KG node index: {exc}") from exc

    # Same canonical stamp as checks/kg_graph_fresh.py. This validates the
    # generated node index against its meta stamp; it is not a full KG rebuild.
    current_graph_stamp = hashlib.sha256(
        json.dumps(nodes, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]
    recorded_graph_stamp = str((meta.get("hashes") or {}).get("graph") or "")
    fresh = bool(recorded_graph_stamp) and recorded_graph_stamp == current_graph_stamp
    if not fresh:
        return {
            "status": "stale_or_unstamped",
            "requested_refs": sorted(set(refs)),
            "resolved_refs": [],
            "unresolved_refs": sorted(set(refs)),
            "nodes": [],
            "node_count": len(nodes),
            "node_index_sha256": nodes_digest,
            "meta_graph_stamp": recorded_graph_stamp or None,
            "computed_graph_stamp": current_graph_stamp,
            "freshness_scope": "node-index/meta stamp only; not a full source rebuild",
        }

    by_id = {node["id"]: node for node in nodes}
    resolved: set[str] = set()
    unresolved: set[str] = set()
    for ref in refs:
        targets = _kg_ref_targets(nodes, by_id, ref)
        if targets:
            resolved.update(targets)
        else:
            unresolved.add(ref)

    # One-hop context follows the existing KG's bidirectional relation/evidence
    # neighbourhood. Hidden nodes are excluded unless explicitly requested.
    adjacency: dict[str, set[str]] = {node_id: set() for node_id in by_id}
    for node in nodes:
        source = node["id"]
        for relation in node.get("relations") or []:
            target = relation.get("target")
            if target in by_id:
                adjacency[source].add(target)
                adjacency[target].add(source)
        for evidence in node.get("evidence") or []:
            ref = str(evidence.get("ref", ""))
            for target in _kg_ref_targets(nodes, by_id, ref):
                if target != source:
                    adjacency[source].add(target)
                    adjacency[target].add(source)

    included = set(resolved)
    for node_id in list(resolved):
        for neighbour in adjacency.get(node_id, ()):
            node = by_id.get(neighbour) or {}
            data = node.get("data") or {}
            hidden = data.get("triage_status") == "quarantined" or data.get("lifecycle") == "tombstone"
            if not hidden:
                included.add(neighbour)
    # Explicitly requested nodes are never silently truncated. Only their
    # optional one-hop neighbourhood may be shortened to the token budget.
    explicit_ids = sorted(resolved)
    if len(explicit_ids) > MAX_KG_NODES:
        raise EnvironmentError(
            f"task explicitly references {len(explicit_ids)} KG nodes; "
            f"limit is {MAX_KG_NODES}. Split the task or name a narrower scientific scope."
        )
    neighbours = sorted(included - resolved)
    neighbour_capacity = MAX_KG_NODES - len(explicit_ids)
    truncated = len(neighbours) > neighbour_capacity
    ordered_ids = explicit_ids + neighbours[:neighbour_capacity]
    records = []
    for node_id in ordered_ids:
        node = by_id[node_id]
        records.append({
            "id": node_id,
            "kind": node.get("kind"),
            "text": str(node.get("text") or "")[:MAX_KG_TEXT],
            "epistemic": node.get("epistemic"),
            "provenance": node.get("provenance"),
            "context": node.get("context"),
            "evidence": node.get("evidence") or [],
            "relations": node.get("relations") or [],
            "truncated_text": len(str(node.get("text") or "")) > MAX_KG_TEXT,
        })
    return {
        "status": "fresh_index",
        "requested_refs": sorted(set(refs)),
        "resolved_refs": sorted(resolved),
        "unresolved_refs": sorted(unresolved),
        "nodes": records,
        "node_count": len(nodes),
        "returned_node_count": len(records),
        "truncated": truncated,
        "node_index_sha256": nodes_digest,
        "meta_graph_stamp": recorded_graph_stamp,
        "computed_graph_stamp": current_graph_stamp,
        "freshness_scope": "node-index/meta stamp only; not a full source rebuild",
        "epistemic_note": (
            "epistemic/provenance are preserved as recorded; context assembly does not "
            "promote extracted or hypothesis nodes to established claims"
        ),
    }


def compile_context(
    root: Path, db_path: Path, task_id: str, agent_id: str
) -> dict[str, Any]:
    """Compile an immutable, read-only view of one claimed task for one agent."""
    root = root.resolve(strict=True)
    if not (root / ".git").exists():
        raise EnvironmentError(f"repository root is not a git checkout: {root}")
    if not task_id.strip() or not agent_id.strip():
        raise EnvironmentError("task_id and agent_id must be non-empty")

    task, lease, dependencies = _load_task_and_lease(db_path, task_id, agent_id)
    payload = task["payload"]
    department = str(task["department"])
    role_path = ROLE_BY_DEPARTMENT.get(department)
    if role_path is None:
        raise EnvironmentError(f"no workcell role is registered for department {department!r}")

    rights_path = root / "lab/policy/rights.json"
    rights = _read_json(rights_path)
    roles = rights.get("roles")
    if not isinstance(roles, dict) or agent_id not in roles:
        raise EnvironmentError(f"agent principal {agent_id!r} is not registered in rights.json")
    principal = roles[agent_id]
    if not isinstance(principal, dict) or principal.get("agent_id") != agent_id:
        raise EnvironmentError(f"rights.json principal {agent_id!r} is malformed")

    role_file = _safe_repo_file(root, role_path)
    role_text = role_file.read_text(encoding="utf-8")
    role_sections, role_excerpt = _role_context(role_text)
    operating_frame = _extract_operating_frame(root)

    try:
        head_result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=5,
        )
        status_result = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            check=True, capture_output=True, text=True, timeout=5,
        )
    except Exception as exc:
        raise EnvironmentError(f"cannot determine pinned git state: {exc}") from exc
    git_head = head_result.stdout.strip()
    if status_result.stdout.strip():
        raise EnvironmentError(
            "worktree is dirty; context cannot be pinned to base_commit until "
            "tracked and untracked changes are resolved"
        )
    if git_head != payload["base_commit"]:
        raise EnvironmentError(
            "checkout HEAD differs from task base_commit; build the task worktree at "
            f"{payload['base_commit']} (current HEAD is {git_head})"
        )

    sources: dict[str, str] = {path: reason for path, reason in BASE_CONTEXT_SOURCES}
    sources[role_path] = "Операционные разделы ролевой карты"
    referenced_paths: set[str] = set()
    _collect_task_paths(payload.get("inputs", {}), referenced_paths)
    _collect_task_paths(payload.get("spec", {}), referenced_paths)
    for path in sorted(referenced_paths):
        sources.setdefault(path, "Путь явно указан в immutable TaskVersion")
    source_pins = [
        _source_pin(root, path, reason)
        for path, reason in sorted(sources.items())
    ]

    raw_refs: list[tuple[str, bool]] = []
    _collect_task_references(payload.get("inputs", {}), raw_refs)
    _collect_task_references(payload.get("spec", {}), raw_refs)
    kg_context = _load_knowledge_context(root, [ref for ref, _strict in raw_refs])
    if raw_refs and kg_context["status"] != "fresh_index":
        raise EnvironmentError(
            "task names KG references but the existing node index is stale or unstamped; "
            "refresh the canonical KG through its normal build/gate path before entry"
        )
    strict_refs = {ref for ref, strict in raw_refs if strict}
    unresolved_strict = sorted(strict_refs.intersection(kg_context["unresolved_refs"]))
    if unresolved_strict:
        raise EnvironmentError(
            "explicit KG node IDs do not resolve in the current graph: "
            + ", ".join(unresolved_strict)
        )
    if kg_context["unresolved_refs"]:
        # References can be aliases or external file IDs; unresolved ones must
        # remain visible rather than being silently dropped.
        kg_context["unresolved_note"] = "Некоторые явные ссылки не разрешились в узлы KG; проверьте по указанному источнику."

    principal_digest = hashlib.sha256(_json_bytes(principal)).hexdigest()
    principal_department = principal.get("department")
    if principal_department == department:
        principal_binding = "exact_department_match"
    elif principal_department == "research" and department in {"experiments", "formulas", "knowledge"}:
        principal_binding = "broad_research_principal; per-operation rights remain authoritative"
    elif principal_department == "main":
        principal_binding = "coordinator_principal; this is not an executor grant"
    else:
        raise EnvironmentError(
            f"principal {agent_id!r} is not bound to department {department!r} "
            f"(rights department={principal_department!r})"
        )

    context: dict[str, Any] = {
        "schema": SCHEMA,
        "state": "READY",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "workspace": {
            "repository_root": str(root),
            "git_head": git_head,
            "required_base_commit": payload["base_commit"],
        },
        "agent": {
            "agent_id": agent_id,
            "principal": principal,
            "principal_sha256": principal_digest,
            "principal_binding": principal_binding,
            "workcell": {
                "department": department,
                "role_file": role_path,
                "role_sha256": hashlib.sha256(role_file.read_bytes()).hexdigest(),
                "included_sections": role_sections,
                "operational_context": role_excerpt,
            },
            "identity_note": (
                "agent_id — заявленный идентификатор для сопоставления с Control Plane; "
                "этот пакет не аутентифицирует процесс и не выдаёт полномочий"
            ),
        },
        "task": {
            "id": task_id,
            "version": task["current_version"],
            "version_sha256": task["version_sha256"],
            "title": payload["title"],
            "department": department,
            "spec": payload["spec"],
            "inputs": payload.get("inputs", {}),
            "base_commit": payload["base_commit"],
            "write_scope": payload["write_scope"],
            "validators": payload["validators"],
            "budget": payload["budget"],
            "network_profile": payload["network_profile"],
            "dependencies": dependencies,
        },
        "lease": {
            **lease,
            "state_interpretation": "recorded_active; runtime must recheck expiry and fencing on every operation",
        },
        "authorization": {
            "granted_by_context_compiler": False,
            "operation_authority": "existing Control Plane + trusted runtime + validator profiles",
            "write_scope_is_informational": True,
            "note": (
                "Контекст помогает ориентироваться, но не разрешает запись, сеть, запуск "
                "команд, изменение прав или интеграцию. Каждое действие повторно проверяется "
                "существующим доверенным контуром."
            ),
        },
        "dependency_state": {
            "source": "read-only task payload + Control Plane dependency rows",
            "claim_recorded_for_this_task_version": True,
            "payload_matches_database_rows": True,
            "claim_gate_replayed_by_context_compiler": False,
            "items": dependencies,
            "recheck_required_at_operation_time": True,
        },
        "knowledge_graph": kg_context,
        "operating_frame": operating_frame,
        "sources": source_pins,
        "refresh_conditions": [
            "git HEAD or task base_commit changes",
            "task version or task_version_sha256 changes",
            "lease epoch/state changes or lease expires",
            "rights.json or selected ROLE.md digest changes",
            "any pinned source digest changes",
            "a referenced dependency artifact/version changes",
            "KG node index/meta stamp changes or an explicit KG reference changes",
        ],
    }
    stable = dict(context)
    stable.pop("generated_at", None)
    stable_workspace = dict(stable["workspace"])
    stable_workspace.pop("repository_root", None)
    stable["workspace"] = stable_workspace
    context["context_sha256"] = hashlib.sha256(_json_bytes(stable)).hexdigest()
    return context


def render_text(context: dict[str, Any]) -> str:
    task = context["task"]
    agent = context["agent"]
    lease = context["lease"]
    kg = context["knowledge_graph"]
    lines = [
        f"AGENT CONTEXT {context['schema']} — {context['state']}",
        f"Agent: {agent['agent_id']} / workcell={agent['workcell']['department']}",
        f"Task: {task['id']} v{task['version']} — {task['title']}",
        f"Base: {task['base_commit']} (HEAD {context['workspace']['git_head']})",
        f"Lease: {lease['lease_id']} epoch={lease['lease_epoch']} expires={lease['expires_at']}",
        f"Write scope (informational): {', '.join(task['write_scope'])}",
        f"Validators: {', '.join(x['profile'] + '@' + x['version'] for x in task['validators'])}",
        f"Dependencies: {len(task['dependencies'])}",
        f"KG: {kg['status']} / {kg.get('returned_node_count', 0)} relevant nodes",
        f"Pinned sources: {len(context['sources'])}",
        f"Context SHA-256: {context['context_sha256']}",
        "AUTHORIZATION: none granted by this compiler; all operations remain runtime-gated.",
    ]
    if kg.get("unresolved_refs"):
        lines.append("UNRESOLVED KG REFS: " + ", ".join(kg["unresolved_refs"]))
    return "\n".join(lines)
