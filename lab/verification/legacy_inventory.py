"""Read-only inventory of the legacy run.sh preflight and gate sections.

Commands are recorded verbatim as argv, never executed here. Their input/output
contracts remain unknown until explicitly mapped into the Verification Plane.
"""
from __future__ import annotations

import hashlib
import json
import re
import shlex
from pathlib import Path
from typing import Any

PREFLIGHT_RE = re.compile(r"^\s*preflight_check\s+([A-Za-z0-9_.-]+)\s+(.+?)\s*$")
SECTION_RE = re.compile(r"^do_([a-z0-9_]+)\(\)\s*\{", re.M)


def inventory_text(run_text: str) -> dict[str, Any]:
    checks = []
    duplicate_labels = []
    seen: set[str] = set()
    for line_number, line in enumerate(run_text.splitlines(), 1):
        match = PREFLIGHT_RE.match(line)
        if not match:
            continue
        label, command_text = match.groups()
        try:
            argv = shlex.split(command_text, comments=True, posix=True)
            parse_error = None
        except ValueError as exc:
            argv = []
            parse_error = str(exc)
        if label in seen:
            duplicate_labels.append(label)
        seen.add(label)
        target = None
        if len(argv) >= 2 and argv[0] in {"python", "python3", "bash", "sh"}:
            if argv[1].startswith(("checks/", "tools/")):
                target = argv[1]
        checks.append({
            "label": label,
            "line": line_number,
            "argv": argv,
            "parse_error": parse_error,
            "direct_target": target,
            "selftest_flag": "--selftest" in argv,
            "execution_owner": "run.sh",
            "routing_status": "legacy_opaque",
            "input_contract": "not_declared",
            "output_contract": "not_declared",
            "determinism": "not_assessed",
            "negative_control": "not_assessed",
            "cacheable": False,
        })

    sections = sorted(set(SECTION_RE.findall(run_text)))
    return {
        "schema": "marfagenez.legacy-gate-inventory/v1",
        "source": "run.sh",
        "source_sha256": hashlib.sha256(run_text.encode("utf-8")).hexdigest(),
        "preflight_count": len(checks),
        "unique_labels": len(seen),
        "duplicate_labels": sorted(set(duplicate_labels)),
        "section_count": len(sections),
        "sections": sections,
        "checks": checks,
        "limitations": [
            "This is an invocation inventory, not a semantic map of checker inputs or outputs.",
            "Commands are recorded but never executed by the inventory operation.",
            "Legacy checks remain under run.sh/full-gate ownership until explicit contracts and routes are reviewed.",
        ],
    }


def build_inventory(root: Path) -> dict[str, Any]:
    path = root / "run.sh"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return {
            "schema": "marfagenez.legacy-gate-inventory/v1",
            "available": False,
            "error": str(exc),
            "preflight_count": 0,
            "unique_labels": 0,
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
        "unique_labels": full["unique_labels"],
        "duplicate_labels": full.get("duplicate_labels", []),
        "section_count": full["section_count"],
        "sections": full["sections"],
        "source_sha256": full.get("source_sha256"),
        "routing_status": "legacy_opaque_full_gate_owned",
    }


def render_inventory(root: Path, *, include_all: bool = False, limit: int = 25) -> dict[str, Any]:
    if not 1 <= limit <= 500:
        raise ValueError("inventory limit must be 1..500")
    full = build_inventory(root)
    if not include_all:
        full["checks"] = full["checks"][:limit]
        full["checks_truncated"] = full["preflight_count"] > len(full["checks"])
    return full
