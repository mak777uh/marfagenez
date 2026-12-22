"""Read-only inventory of all legacy run.sh verification invocations.

No command is executed. The inventory preserves exact argv where it can be
parsed, marks shell continuations/redirections as opaque, and records the
legacy gate as the authoritative owner until input/output contracts are reviewed.
"""
from __future__ import annotations

import hashlib
import json
import re
import shlex
from pathlib import Path
from typing import Any

PREFLIGHT_RE = re.compile(r"^\s*preflight_check\s+([A-Za-z0-9_.-]+)\s+(.+?)\s*$")
RUN_TIMED_RE = re.compile(r'^\s*run_timed\s+"([^"]+)"\s+(.+?)\s*$')
DIRECT_RE = re.compile(r"^\s*(python3|python|bash|sh|cargo|lake)\s+(.+?)\s*$")
SECTION_RE = re.compile(r"^do_([a-z0-9_]+)\(\)\s*\{", re.M)
SHELL_BREAKS = {"||", "&&", "|", ">", ">>", "<", "<<", "<<-", "<<<", "2>&1", ";"}


def _argv(command_text: str) -> tuple[list[str], str | None]:
    """Parse one argv prefix; shell control/redirection is never executed."""
    try:
        parts = shlex.split(command_text, comments=True, posix=True)
    except ValueError as exc:
        return [], str(exc)
    for index, part in enumerate(parts):
        if part in {"<<", "<<-", "<<<"}:
            return parts[:index], "stdin_heredoc_content_not_captured"
        if part in SHELL_BREAKS:
            parts = parts[:index]
            break
    if not parts:
        return [], "empty command after shell operator"
    if command_text.rstrip().endswith("\\"):
        return parts, "shell_continuation_not_expanded"
    return parts, None


def _target(argv: list[str]) -> str | None:
    for part in argv[1:3]:
        if part.startswith(("checks/", "tools/", "core/", "laws/")):
            return part
    return None


def _record(
    *, kind: str, label: str, line: int, command_text: str,
) -> dict[str, Any]:
    argv, parse_error = _argv(command_text)
    return {
        "id": f"{kind}:{line}:{label}",
        "kind": kind,
        "label": label,
        "line": line,
        "argv": argv,
        "parse_error": parse_error,
        "direct_target": _target(argv),
        "selftest_flag": "--selftest" in argv,
        "execution_owner": "run.sh",
        "routing_status": "legacy_opaque",
        "input_contract": "not_declared",
        "output_contract": "not_declared",
        "determinism": "not_assessed",
        "negative_control": "not_assessed",
        "cacheable": False,
    }


def inventory_text(run_text: str) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    preflight_labels: list[str] = []
    timed_labels: list[str] = []
    direct_count = 0

    for line_number, line in enumerate(run_text.splitlines(), 1):
        code = line.split("#", 1)[0]
        match = PREFLIGHT_RE.match(code)
        if match:
            label, command_text = match.groups()
            preflight_labels.append(label)
            checks.append(_record(
                kind="preflight", label=label, line=line_number,
                command_text=command_text,
            ))
            continue

        match = RUN_TIMED_RE.match(code)
        if match:
            label, command_text = match.groups()
            timed_labels.append(label)
            checks.append(_record(
                kind="run_timed", label=label, line=line_number,
                command_text=command_text,
            ))
            continue

        match = DIRECT_RE.match(code)
        if match:
            executable, command_text = match.groups()
            direct_count += 1
            checks.append(_record(
                kind="direct", label=f"{executable}:{line_number}",
                line=line_number, command_text=executable + " " + command_text,
            ))

    sections = sorted(set(SECTION_RE.findall(run_text)))
    duplicate_preflight = sorted({
        label for label in preflight_labels if preflight_labels.count(label) > 1
    })
    duplicate_timed = sorted({
        label for label in timed_labels if timed_labels.count(label) > 1
    })
    counts = {
        "preflight": len(preflight_labels),
        "run_timed": len(timed_labels),
        "direct": direct_count,
    }
    return {
        "schema": "marfagenez.legacy-gate-inventory/v2",
        "source": "run.sh",
        "source_sha256": hashlib.sha256(run_text.encode("utf-8")).hexdigest(),
        "preflight_count": counts["preflight"],
        "run_timed_count": counts["run_timed"],
        "direct_count": counts["direct"],
        "invocation_count": len(checks),
        "unique_labels": len(set(preflight_labels)),
        "unique_preflight_labels": len(set(preflight_labels)),
        "duplicate_labels": duplicate_preflight,
        "duplicate_labels_by_kind": {
            "preflight": duplicate_preflight,
            "run_timed": duplicate_timed,
        },
        "section_count": len(sections),
        "sections": sections,
        "checks": checks,
        "limitations": [
            "This is an invocation inventory, not a semantic map of checker inputs or outputs.",
            "Commands are recorded but never executed by the inventory operation.",
            "Shell continuations, redirections and pipeline suffixes are not reconstructed.",
            "Legacy checks remain under run.sh/full-gate ownership until explicit contracts and routes are reviewed.",
        ],
    }


def build_inventory(root: Path) -> dict[str, Any]:
    path = root / "run.sh"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return {
            "schema": "marfagenez.legacy-gate-inventory/v2",
            "available": False,
            "error": str(exc),
            "preflight_count": 0,
            "run_timed_count": 0,
            "direct_count": 0,
            "invocation_count": 0,
            "unique_labels": 0,
            "unique_preflight_labels": 0,
            "duplicate_labels": [],
            "duplicate_labels_by_kind": {"preflight": [], "run_timed": []},
            "section_count": 0,
            "sections": [],
            "checks": [],
        }
    result = inventory_text(text)
    result["available"] = True
    return result


def inventory_summary(root: Path) -> dict[str, Any]:
    full = build_inventory(root)
    return {
        "available": full["available"],
        "preflight_count": full["preflight_count"],
        "run_timed_count": full["run_timed_count"],
        "direct_count": full["direct_count"],
        "invocation_count": full["invocation_count"],
        "unique_preflight_labels": full["unique_preflight_labels"],
        "duplicate_labels": full.get("duplicate_labels", []),
        "duplicate_labels_by_kind": full.get("duplicate_labels_by_kind", {}),
        "section_count": full["section_count"],
        "sections": full["sections"],
        "source_sha256": full.get("source_sha256"),
        "routing_status": "legacy_opaque_full_gate_owned",
    }


def render_inventory(root: Path, *, include_all: bool = False, limit: int = 25) -> dict[str, Any]:
    if not 1 <= limit <= 1000:
        raise ValueError("inventory limit must be 1..1000")
    full = build_inventory(root)
    if not include_all:
        full["checks"] = full["checks"][:limit]
        full["checks_truncated"] = full["invocation_count"] > len(full["checks"])
    return full
