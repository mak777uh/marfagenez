"""Incremental verification planner for the scientific and agent environment.

The planner is deliberately conservative:
* it plans from Git paths and a versioned artifact dependency graph;
* unknown executable/scientific paths block a selective verdict;
* gate/toolchain changes require the canonical full gate;
* commands are argv arrays (never shell strings);
* no result cache is enabled until exact input/output fingerprints are declared.
"""
from __future__ import annotations

import concurrent.futures
import fnmatch
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath
from typing import Any

REGISTRY_REL = "lab/verification/registry.json"
REGISTRY_SCHEMA = "marfagenez.verification-registry/v1"
PLAN_SCHEMA = "marfagenez.verification-plan/v1"
RECEIPT_SCHEMA = "marfagenez.verification-receipt/v1"
TIERS = ("smoke", "targeted", "integration")
TIER_RANK = {name: index for index, name in enumerate(TIERS)}
ALLOWED_EXECUTABLES = {"{python}", "python3", "cargo", "lake"}
CODE_SUFFIXES = {
    ".py", ".rs", ".lean", ".sh", ".js", ".ts", ".tsx", ".go",
    ".c", ".cc", ".cpp", ".h", ".hpp", ".toml",
}
SCIENTIFIC_PREFIXES = (
    "kg/", "literature/", "papers/", "results/", "docs/",
    "lab/workcells/experiments/results/", "lab/state/experiment-passports/",
)


class VerificationError(ValueError):
    """Invalid registry, source tree, or verification plan."""


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _git(root: Path, *args: str, timeout: int = 20) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        check=True, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout,
    )
    return result.stdout


def _git_optional(root: Path, *args: str, timeout: int = 20) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        check=False, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout,
    )
    if result.returncode != 0:
        raise VerificationError(
            f"git {' '.join(args)} failed (rc={result.returncode}): "
            f"{result.stderr.strip()[-1000:]}"
        )
    return result.stdout


def _safe_relative(value: str) -> bool:
    path = PurePosixPath(value)
    return bool(value) and not path.is_absolute() and ".." not in path.parts and "\\" not in value


def _validate_acyclic(nodes: dict[str, dict[str, Any]], field: str, kind: str) -> None:
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node_id: str) -> None:
        if node_id in visiting:
            raise VerificationError(f"{kind} dependency cycle includes {node_id}")
        if node_id in visited:
            return
        visiting.add(node_id)
        for dependency in nodes[node_id].get(field, []):
            visit(dependency)
        visiting.remove(node_id)
        visited.add(node_id)

    for node_id in nodes:
        visit(node_id)


def validate_registry(document: Any) -> dict[str, Any]:
    if not isinstance(document, dict) or document.get("schema") != REGISTRY_SCHEMA:
        raise VerificationError(f"registry schema must be {REGISTRY_SCHEMA}")
    if document.get("version") != 1:
        raise VerificationError("unsupported verification registry version")
    raw_artifacts = document.get("artifacts")
    raw_checks = document.get("checks")
    if not isinstance(raw_artifacts, list) or not raw_artifacts:
        raise VerificationError("registry.artifacts must be a non-empty array")
    if not isinstance(raw_checks, list) or not raw_checks:
        raise VerificationError("registry.checks must be a non-empty array")

    artifacts: dict[str, dict[str, Any]] = {}
    for index, raw in enumerate(raw_artifacts):
        if not isinstance(raw, dict):
            raise VerificationError(f"artifacts[{index}] must be an object")
        item = dict(raw)
        item_id = item.get("id")
        patterns = item.get("paths")
        dependencies = item.get("depends_on", [])
        if not isinstance(item_id, str) or not item_id.strip() or item_id in artifacts:
            raise VerificationError(f"artifacts[{index}] has an empty or duplicate id")
        if not isinstance(patterns, list) or not patterns or any(
            not isinstance(pattern, str) or not _safe_relative(pattern)
            for pattern in patterns
        ):
            raise VerificationError(f"{item_id}: paths must be safe relative glob patterns")
        if not isinstance(dependencies, list) or any(not isinstance(x, str) for x in dependencies):
            raise VerificationError(f"{item_id}: depends_on must be an array of artifact IDs")
        item["depends_on"] = dependencies
        artifacts[item_id] = item

    for item_id, item in artifacts.items():
        missing = sorted(set(item["depends_on"]) - set(artifacts))
        if missing:
            raise VerificationError(f"{item_id}: unknown artifact dependencies: {missing}")
    _validate_acyclic(artifacts, "depends_on", "artifact")

    checks: dict[str, dict[str, Any]] = {}
    for index, raw in enumerate(raw_checks):
        if not isinstance(raw, dict):
            raise VerificationError(f"checks[{index}] must be an object")
        item = dict(raw)
        check_id = item.get("id")
        tier = item.get("tier")
        command = item.get("command")
        watches = item.get("watches", [])
        requires = item.get("requires", [])
        if not isinstance(check_id, str) or not check_id.strip() or check_id in checks:
            raise VerificationError(f"checks[{index}] has an empty or duplicate id")
        if tier not in TIER_RANK:
            raise VerificationError(f"{check_id}: tier must be one of {TIERS}")
        if not isinstance(command, list) or not command or any(
            not isinstance(part, str) or not part for part in command
        ):
            raise VerificationError(f"{check_id}: command must be a non-empty argv array")
        if command[0] not in ALLOWED_EXECUTABLES:
            raise VerificationError(
                f"{check_id}: executable {command[0]!r} is not in the trusted adapter allowlist"
            )
        if not isinstance(watches, list) or any(x not in artifacts for x in watches):
            raise VerificationError(f"{check_id}: watches contains an unknown artifact")
        if not isinstance(requires, list) or any(not isinstance(x, str) for x in requires):
            raise VerificationError(f"{check_id}: requires must be an array of check IDs")
        timeout = item.get("timeout_seconds")
        if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 3600:
            raise VerificationError(f"{check_id}: timeout_seconds must be 1..3600")
        cwd = item.get("cwd", ".")
        if not isinstance(cwd, str) or not _safe_relative(cwd):
            raise VerificationError(f"{check_id}: cwd must stay inside the repository")
        if not isinstance(item.get("parallel_safe", False), bool):
            raise VerificationError(f"{check_id}: parallel_safe must be boolean")
        if not isinstance(item.get("always", False), bool):
            raise VerificationError(f"{check_id}: always must be boolean")
        item["watches"] = watches
        item["requires"] = requires
        item["cwd"] = cwd
        checks[check_id] = item

    for check_id, item in checks.items():
        missing = sorted(set(item["requires"]) - set(checks))
        if missing:
            raise VerificationError(f"{check_id}: unknown check dependencies: {missing}")
        for dependency in item["requires"]:
            if TIER_RANK[checks[dependency]["tier"]] > TIER_RANK[item["tier"]]:
                raise VerificationError(
                    f"{check_id}: dependency {dependency} is assigned to a slower tier"
                )
    _validate_acyclic(checks, "requires", "check")

    always_ids = document.get("always_checks", [])
    if not isinstance(always_ids, list) or any(x not in checks for x in always_ids):
        raise VerificationError("always_checks contains an unknown check ID")
    for check_id in always_ids:
        checks[check_id]["always"] = True
    return {
        "schema": REGISTRY_SCHEMA,
        "version": 1,
        "artifacts": artifacts,
        "checks": checks,
        "always_checks": always_ids,
    }


def load_registry(root: Path) -> tuple[dict[str, Any], str]:
    path = root / REGISTRY_REL
    try:
        raw = path.read_bytes()
        doc = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise VerificationError(f"cannot read verification registry: {exc}") from exc
    return validate_registry(doc), sha256(raw)


def _matches(path: str, pattern: str) -> bool:
    return fnmatch.fnmatchcase(path, pattern)


def _parse_name_status(raw: str) -> list[tuple[str, str]]:
    fields = raw.split("\0")
    if fields and fields[-1] == "":
        fields.pop()
    rows: list[tuple[str, str]] = []
    index = 0
    while index < len(fields):
        status = fields[index]
        index += 1
        if index >= len(fields):
            raise VerificationError("truncated git diff --name-status -z output")
        path = fields[index].replace("\\", "/")
        index += 1
        if status.startswith(("R", "C")):
            if index >= len(fields):
                raise VerificationError("truncated rename/copy record in git diff")
            new_path = fields[index].replace("\\", "/")
            index += 1
            rows.extend([("D", path), ("A", new_path)])
        else:
            rows.append((status[:1], path))
    return rows


def collect_changes(root: Path, base_ref: str | None = "origin/master") -> dict[str, Any]:
    head = _git(root, "rev-parse", "HEAD").strip()
    base_commit = None
    changes: dict[str, str] = {}

    if base_ref:
        try:
            base_commit = _git(root, "rev-parse", "--verify", f"{base_ref}^{{commit}}").strip()
        except (subprocess.SubprocessError, VerificationError) as exc:
            raise VerificationError(f"base ref {base_ref!r} is unavailable: {exc}") from exc
        merge_base = _git(root, "merge-base", base_commit, head).strip()
        committed = _git(root, "diff", "--name-status", "-z", "--no-renames", merge_base, head)
        for status, path in _parse_name_status(committed):
            changes[path] = status

    working = _git(root, "diff", "--name-status", "-z", "--no-renames", "HEAD")
    for status, path in _parse_name_status(working):
        changes[path] = status

    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    for path in untracked.split("\0"):
        if path:
            changes[path.replace("\\", "/")] = "A"

    return {
        "head_commit": head,
        "base_ref": base_ref,
        "base_commit": base_commit,
        "changed_paths": [
            {"path": path, "status": changes[path]}
            for path in sorted(changes)
        ],
    }


def _artifact_descendants(artifacts: dict[str, dict[str, Any]], initial: set[str]) -> set[str]:
    impacted = set(initial)
    changed = True
    while changed:
        changed = False
        for artifact_id, artifact in artifacts.items():
            if artifact_id not in impacted and set(artifact["depends_on"]) & impacted:
                impacted.add(artifact_id)
                changed = True
    return impacted


def _check_selection(
    registry: dict[str, Any], impacted: set[str], tier: str
) -> tuple[list[str], list[str]]:
    checks = registry["checks"]
    selected = {
        check_id for check_id, item in checks.items()
        if item.get("always") or set(item["watches"]) & impacted
    }
    pending = list(selected)
    while pending:
        check_id = pending.pop()
        for dependency in checks[check_id]["requires"]:
            if dependency not in selected:
                selected.add(dependency)
                pending.append(dependency)
    # Preserve registry order for stable, human-readable receipts; dependencies
    # are still enforced by the scheduler rather than incidental list ordering.
    run = [
        check_id for check_id, item in checks.items()
        if check_id in selected and TIER_RANK[item["tier"]] <= TIER_RANK[tier]
    ]
    deferred = [
        check_id for check_id in checks
        if check_id in selected and check_id not in set(run)
    ]
    return run, deferred


def _selection_reasons(
    registry: dict[str, Any], impacted: set[str],
    selected: list[str], deferred: list[str],
) -> dict[str, dict[str, Any]]:
    """Explain direct artifact triggers, always obligations and DAG prerequisites."""
    checks = registry["checks"]
    all_ids = set(selected) | set(deferred)
    result: dict[str, dict[str, Any]] = {}
    for check_id in selected + deferred:
        item = checks[check_id]
        direct = sorted(set(item["watches"]) & impacted)
        required_by = sorted(
            consumer_id for consumer_id in all_ids
            if check_id in checks[consumer_id]["requires"]
        )
        reasons = []
        if direct:
            reasons.append({"kind": "impacted_artifact", "artifact_ids": direct})
        if item.get("always"):
            reasons.append({"kind": "always_check"})
        if required_by:
            reasons.append({"kind": "check_dependency", "required_by_checks": required_by})
        result[check_id] = {
            "selected": check_id in selected,
            "deferred": check_id in deferred,
            "direct_artifacts": direct,
            "required_by_checks": required_by,
            "reasons": reasons,
        }
    return result


def _is_code_path(path: str) -> bool:
    # Treat lab/control/tooling trees as executable/configuration surface,
    # including JSON schemas and registries, not only conventional source files.
    return (
        Path(path).suffix.lower() in CODE_SUFFIXES
        or path.startswith((
            "lab/", "tools/", "checks/", "core/", "laws/",
            ".github/", ".githooks/",
        ))
        or path in {"run.sh", "pyproject.toml", "Cargo.toml", "core/Cargo.toml"}
    )


def _is_scientific_path(path: str) -> bool:
    return path.startswith(SCIENTIFIC_PREFIXES) or path in {
        "kg/nodes.jsonl", "kg/claims.jsonl", "literature/map/atoms.jsonl",
        "literature/map/edges.jsonl",
    }


def _requires_full_gate(path: str) -> bool:
    return (
        path == "run.sh"
        or path.startswith((
            "checks/", ".github/workflows/", "lab/verification/",
            "lab/service/", "lab/validators/", "lab/schemas/",
        ))
        or path in {
            "pyproject.toml", "core/Cargo.toml",
            "laws/lakefile.toml", "laws/lean-toolchain", "laws/lake-manifest.json",
            "lab/cli/main.py", "lab/agent_environment.py",
            "lab/tests/test_verification_plane.py",
            "tools/lean_impact.py",
        }
    )


def _git_common_dir(root: Path) -> Path:
    raw = _git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    path = Path(raw)
    return (root / path).resolve() if not path.is_absolute() else path.resolve()


def _has_symlink_component(root: Path, relative_path: str) -> tuple[bool, str | None]:
    current = root
    for part in PurePosixPath(relative_path).parts:
        current = current / part
        try:
            if current.is_symlink():
                target = os.readlink(current) if current.is_symlink() else None
                return True, target
        except OSError:
            return True, None
    return False, None


def _working_tree_fingerprint(root: Path) -> str:
    """Pin staged, unstaged and untracked files between plan and execution."""
    rows = collect_changes(root, None)["changed_paths"]
    material = []
    for row in rows:
        path = root / row["path"]
        has_link, link_target = _has_symlink_component(root, row["path"])
        if has_link:
            detail = {"kind": "symlink_component", "target": link_target}
        elif path.is_file():
            detail = {"kind": "file", "sha256": sha256(path.read_bytes())}
        elif path.exists():
            detail = {"kind": "other"}
        else:
            detail = {"kind": "deleted"}
        material.append({"path": row["path"], "status": row["status"], **detail})
    return sha256(canonical_json(material))


def build_plan(
    root: Path, *, base_ref: str | None = "origin/master", tier: str = "targeted",
    registry_root: Path | None = None,
) -> dict[str, Any]:
    if tier not in TIER_RANK:
        raise VerificationError(f"unknown tier {tier!r}; allowed: {TIERS}")
    root = root.resolve()
    trusted_root = (registry_root or root).resolve()
    try:
        workspace_git_common = _git_common_dir(root)
        trusted_git_common = _git_common_dir(trusted_root)
    except (subprocess.SubprocessError, OSError) as exc:
        raise VerificationError(f"cannot resolve workspace/trusted repository roots: {exc}") from exc
    if workspace_git_common != trusted_git_common:
        raise VerificationError("workspace and trusted registry must belong to the same Git repository")
    registry, registry_sha = load_registry(trusted_root)
    from lab.verification.legacy_inventory import inventory_summary
    legacy_gate_inventory = inventory_summary(trusted_root)
    changes = collect_changes(root, base_ref)
    artifacts = registry["artifacts"]
    changed_paths = [row["path"] for row in changes["changed_paths"]]

    path_artifacts: dict[str, list[str]] = {}
    unmatched: list[str] = []
    informational: list[str] = []
    full_gate_paths: list[str] = []
    for path in changed_paths:
        matched = sorted(
            artifact_id for artifact_id, artifact in artifacts.items()
            if any(_matches(path, pattern) for pattern in artifact["paths"])
        )
        if matched:
            path_artifacts[path] = matched
        elif _is_code_path(path) or _is_scientific_path(path):
            unmatched.append(path)
        else:
            informational.append(path)
        if _requires_full_gate(path):
            full_gate_paths.append(path)

    initial = {artifact_id for ids in path_artifacts.values() for artifact_id in ids}
    impacted = _artifact_descendants(artifacts, initial)
    selected, deferred = _check_selection(registry, impacted, tier)
    selection_reasons = _selection_reasons(registry, impacted, selected, deferred)

    checks = registry["checks"]
    manual_review = sorted({
        artifact_id for artifact_id in impacted
        if artifacts[artifact_id].get("manual_review", False)
    })
    artifacts_without_checks = sorted({
        artifact_id for artifact_id in impacted
        if not any(set(item["watches"]) & {artifact_id} for item in checks.values())
        and not artifacts[artifact_id].get("manual_review", False)
    })
    blockers = []
    if unmatched:
        blockers.append({
            "code": "unmapped_change",
            "paths": unmatched,
            "reason": "Executable or scientific data changed without a registered artifact route.",
        })
    if artifacts_without_checks:
        blockers.append({
            "code": "artifact_without_check",
            "artifacts": artifacts_without_checks,
            "reason": "Impacted artifact has no direct verification check or declared human review.",
        })
    if full_gate_paths:
        # This is an escalation, not a blocker: the canonical full gate still owns
        # changes to its own wiring, check definitions and build/toolchain contract.
        pass

    code_or_science = [path for path in changed_paths if _is_code_path(path) or _is_scientific_path(path)]
    mapped = [path for path in code_or_science if path in path_artifacts]
    route_coverage = 100.0 if not code_or_science else round(100.0 * len(mapped) / len(code_or_science), 1)

    if not changed_paths:
        status = "NO_CHANGES"
    elif blockers:
        status = "BLOCKED"
    elif full_gate_paths or manual_review:
        status = "ESCALATE"
    else:
        status = "READY"

    working_tree_fingerprint = _working_tree_fingerprint(root)
    symlink_changes = [
        row["path"] for row in changes["changed_paths"]
        if _has_symlink_component(root, row["path"])[0]
    ]
    if symlink_changes:
        blockers.append({
            "code": "changed_symlink",
            "paths": symlink_changes,
            "reason": "Changed symlink paths are not accepted by selective verification.",
        })
        status = "BLOCKED"

    payload = {
        "schema": PLAN_SCHEMA,
        "status": status,
        "tier": tier,
        "repository": str(root),
        "trusted_registry_root": str(trusted_root),
        "trusted_environment_head": _git(trusted_root, "rev-parse", "HEAD").strip(),
        "head_commit": changes["head_commit"],
        "base_ref": changes["base_ref"],
        "base_commit": changes["base_commit"],
        "registry_sha256": registry_sha,
        "legacy_gate_inventory": legacy_gate_inventory,
        "changed_paths": changes["changed_paths"],
        "working_tree_fingerprint": working_tree_fingerprint,
        "path_artifacts": path_artifacts,
        "impacted_artifacts": sorted(impacted),
        "selected_checks": selected,
        "check_selection_reasons": selection_reasons,
        "deferred_checks": deferred,
        "manual_review_required": manual_review,
        "unmatched_paths": unmatched,
        "informational_paths": informational,
        "full_gate_required_paths": full_gate_paths,
        "blockers": blockers,
        "routing_coverage_pct": route_coverage,
        "cache_policy": "disabled_until_exact_inputs_and_outputs_are_declared",
        "interpretation": (
            "A READY plan selects scoped checks only. It does not replace run.sh all, "
            "scientific review, or trusted candidate validation."
        ),
    }
    payload["plan_sha256"] = sha256(canonical_json(payload))
    return payload


def explain_path(root: Path, path: str) -> dict[str, Any]:
    registry, registry_sha = load_registry(root.resolve())
    normalized = path.replace("\\", "/").lstrip("./")
    matched = sorted(
        artifact_id for artifact_id, artifact in registry["artifacts"].items()
        if any(_matches(normalized, pattern) for pattern in artifact["paths"])
    )
    impacted = _artifact_descendants(registry["artifacts"], set(matched))
    run, deferred = _check_selection(registry, impacted, "integration")
    reasons = _selection_reasons(registry, impacted, run, deferred)
    return {
        "path": normalized,
        "artifacts": matched,
        "downstream_artifacts": sorted(impacted - set(matched)),
        "checks": run,
        "check_selection_reasons": reasons,
        "deferred_checks": deferred,
        "requires_full_gate": _requires_full_gate(normalized),
        "unmapped": not matched and (_is_code_path(normalized) or _is_scientific_path(normalized)),
        "registry_sha256": registry_sha,
    }


def _resolve_command(
    check: dict[str, Any], root: Path, base_commit: str | None,
    changed_paths: list[dict[str, str]] | None = None,
) -> list[str]:
    replacements = {
        "{python}": sys.executable,
        "{root}": str(root),
        "{base}": base_commit or "",
    }
    command: list[str] = []
    for part in check["command"]:
        if part == "{changed:lean}":
            command.extend(
                row["path"] for row in (changed_paths or [])
                if row["path"].startswith("laws/") and row["path"].endswith(".lean")
            )
        else:
            command.append(replacements.get(part, part))
    if any(not part for part in command):
        raise VerificationError(f"{check['id']}: command has an unresolved placeholder")
    return command


def _captured_bytes(value: Any) -> bytes:
    if value is None:
        return b""
    if isinstance(value, bytes):
        return value
    return str(value).encode("utf-8", errors="replace")


def _captured_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _run_one(
    root: Path, check: dict[str, Any], base_commit: str | None,
    changed_paths: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    command = _resolve_command(check, root, base_commit, changed_paths)
    cwd = (root / check.get("cwd", ".")).resolve()
    try:
        cwd.relative_to(root.resolve())
    except ValueError:
        return {"id": check["id"], "result": "ERROR", "duration_ms": 0,
                "detail": "working directory escapes repository root"}
    started = time.monotonic()
    env = dict(os.environ)
    env.update({"PYTHONUNBUFFERED": "1", "GIT_TERMINAL_PROMPT": "0"})
    try:
        proc = subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            timeout=check["timeout_seconds"], check=False,
        )
        result = "PASS" if proc.returncode == 0 else (
            "INCONCLUSIVE" if proc.returncode == 2 and check.get("rc2_is_inconclusive", False)
            else "FAIL"
        )
        return {
            "id": check["id"], "result": result, "returncode": proc.returncode,
            "duration_ms": round((time.monotonic() - started) * 1000),
            "command": command,
            "working_directory": str(cwd.relative_to(root.resolve())),
            "stdout_sha256": sha256(_captured_bytes(proc.stdout)),
            "stderr_sha256": sha256(_captured_bytes(proc.stderr)),
            "stdout_tail": _captured_text(proc.stdout)[-8000:],
            "stderr_tail": _captured_text(proc.stderr)[-8000:],
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "id": check["id"], "result": "TIMEOUT",
            "duration_ms": round((time.monotonic() - started) * 1000),
            "timeout_seconds": check["timeout_seconds"],
            "command": command,
            "working_directory": str(cwd.relative_to(root.resolve())),
            "stdout_sha256": sha256(_captured_bytes(exc.stdout)),
            "stderr_sha256": sha256(_captured_bytes(exc.stderr)),
            "stdout_tail": _captured_text(exc.stdout)[-8000:],
            "stderr_tail": _captured_text(exc.stderr)[-8000:],
        }
    except OSError as exc:
        return {
            "id": check["id"], "result": "ERROR",
            "duration_ms": round((time.monotonic() - started) * 1000),
            "detail": str(exc),
        }


def run_selected(
    root: Path, plan: dict[str, Any], *, max_workers: int = 4,
    registry_root: Path | None = None,
) -> dict[str, Any]:
    status = plan.get("status")
    if status == "ESCALATE" and plan.get("full_gate_required_paths"):
        raise VerificationError(
            "full-gate escalation requires the canonical full gate; selective execution is disabled"
        )
    if status not in {"READY", "NO_CHANGES", "ESCALATE"}:
        raise VerificationError(
            f"selective run requires READY, NO_CHANGES or human-review ESCALATE plan; current status is {status}"
        )
    if not 1 <= max_workers <= 16:
        raise VerificationError("max_workers must be between 1 and 16")
    trusted_root = (registry_root or root).resolve()
    if root.resolve() != trusted_root:
        raise VerificationError(
            "registered commands may execute only in the canonical trusted checkout; "
            "candidate worktrees are plan-only and must use trusted validation"
        )
    if Path(plan.get("repository", "")).resolve() != root.resolve():
        raise VerificationError("plan repository does not match the requested execution root")
    registry, registry_sha = load_registry(trusted_root)
    if registry_sha != plan["registry_sha256"]:
        raise VerificationError("verification registry changed after planning")
    current_head = _git(root, "rev-parse", "HEAD").strip()
    if current_head != plan["head_commit"]:
        raise VerificationError("HEAD changed after planning; regenerate the plan")
    if _working_tree_fingerprint(root) != plan.get("working_tree_fingerprint"):
        raise VerificationError("working tree changed after planning; regenerate the plan")

    checks = registry["checks"]
    selected = plan["selected_checks"]
    pending = set(selected)
    results: dict[str, dict[str, Any]] = {}
    ordered_results: list[dict[str, Any]] = []

    while pending:
        ready = [
            check_id for check_id in selected
            if check_id in pending
            and all(dep in results for dep in checks[check_id]["requires"])
        ]
        if not ready:
            raise VerificationError("selected check graph cannot make progress")

        blocked_now = []
        runnable = []
        for check_id in ready:
            failed_deps = [
                dep for dep in checks[check_id]["requires"]
                if results[dep]["result"] != "PASS"
            ]
            if failed_deps:
                blocked_now.append((check_id, failed_deps))
            else:
                runnable.append(check_id)

        for check_id, failed_deps in blocked_now:
            result = {"id": check_id, "result": "BLOCKED", "duration_ms": 0,
                      "detail": f"required checks did not pass: {failed_deps}"}
            results[check_id] = result
            ordered_results.append(result)
            pending.remove(check_id)

        if not runnable:
            continue

        # Only explicitly declared read-only checks may overlap. Checks sharing
        # a resource group are serialized even when individually parallel-safe.
        wave: list[str] = []
        used_groups: set[str] = set()
        serial_selected = next(
            (cid for cid in runnable if not checks[cid].get("parallel_safe", False)),
            None,
        )
        if serial_selected is not None:
            wave = [serial_selected]
        else:
            for check_id in runnable:
                group = checks[check_id].get("resource_group", check_id)
                if group not in used_groups and len(wave) < max_workers:
                    wave.append(check_id)
                    used_groups.add(group)

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(wave)) as pool:
            futures = {
                pool.submit(
                    _run_one, root, checks[check_id], plan.get("base_commit"),
                    plan.get("changed_paths", []),
                ): check_id
                for check_id in wave
            }
            wave_results = {futures[future]: future.result() for future in futures}
        for check_id in wave:
            result = wave_results[check_id]
            results[check_id] = result
            ordered_results.append(result)
            pending.remove(check_id)

    after_head = _git(root, "rev-parse", "HEAD").strip()
    after_fingerprint = _working_tree_fingerprint(root)
    if after_head != plan["head_commit"] or after_fingerprint != plan.get("working_tree_fingerprint"):
        for result in ordered_results:
            if result["result"] == "PASS":
                result["result"] = "STALE"
        overall = "BLOCKED"
    else:
        states = {item["result"] for item in ordered_results}
        if not states <= {"PASS", "INCONCLUSIVE"}:
            overall = "FAIL"
        elif "INCONCLUSIVE" in states:
            overall = "INCONCLUSIVE"
        elif plan.get("manual_review_required"):
            overall = "ESCALATED"
        elif plan.get("deferred_checks"):
            overall = "PARTIAL"
        else:
            overall = "PASS"

    return {
        "schema": RECEIPT_SCHEMA,
        "plan_sha256": plan["plan_sha256"],
        "head_commit": plan["head_commit"],
        "head_after": after_head,
        "registry_sha256": registry_sha,
        "provenance": {
            "changed_paths": plan.get("changed_paths", []),
            "path_artifacts": plan.get("path_artifacts", {}),
            "impacted_artifacts": plan.get("impacted_artifacts", []),
            "check_selection_reasons": plan.get("check_selection_reasons", {}),
            "manual_review_required": plan.get("manual_review_required", []),
            "input_output_contracts": "not_declared_for_legacy_checks",
            "completeness": "partial; command outputs are hashed but file inputs/outputs are not yet declared",
        },
        "execution_environment": {
            "os_name": os.name,
            "platform": sys.platform,
            "python_version": sys.version.split()[0],
            "environment_policy": "ambient_process_environment_inherited_not_fingerprinted",
            "toolchain_policy": "not_fully_fingerprinted_until_ActionSpec_migration",
        },
        "cache_policy": plan.get("cache_policy", "disabled"),
        "deferred_checks": plan.get("deferred_checks", []),
        "result": overall,
        "summary": {
            "selected": len(ordered_results),
            "passed": sum(x["result"] == "PASS" for x in ordered_results),
            "failed": sum(x["result"] in {"FAIL", "ERROR"} for x in ordered_results),
            "inconclusive": sum(x["result"] == "INCONCLUSIVE" for x in ordered_results),
            "timed_out": sum(x["result"] == "TIMEOUT" for x in ordered_results),
            "blocked": sum(x["result"] in {"BLOCKED", "STALE"} for x in ordered_results),
        },
        "checks": ordered_results,
        "limitations": [
            "This runner executes registered commands in the trusted local checkout; it is not an OS sandbox.",
            "No cache is used until every relevant input and output is declared and hashed.",
            "A selective PASS is not the canonical full-gate or scientific acceptance verdict.",
        ],
    }


def write_receipt(root: Path, receipt: dict[str, Any]) -> Path:
    directory = root / "lab" / "state" / "verification"
    for part in (root / "lab", root / "lab" / "state"):
        if part.is_symlink():
            raise VerificationError(f"refusing symlink receipt parent: {part}")
    directory.mkdir(parents=True, exist_ok=True)
    if directory.is_symlink():
        raise VerificationError("refusing symlink verification receipt directory")
    path = directory / f"{receipt['plan_sha256']}.json"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError:
        if path.is_symlink():
            raise VerificationError("refusing symlink at immutable receipt path")
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing.get("plan_sha256") != receipt["plan_sha256"]:
            raise VerificationError("receipt path collision")
        if canonical_json(existing) != canonical_json(receipt):
            raise VerificationError(
                "immutable receipt already exists for this plan with different results"
            )
        return path
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(receipt, stream, ensure_ascii=False, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise
    return path


def list_receipts(root: Path, limit: int = 20) -> list[dict[str, Any]]:
    if not 1 <= limit <= 200:
        raise VerificationError("receipt limit must be 1..200")
    directory = root / "lab" / "state" / "verification"
    if directory.is_symlink() or not directory.is_dir():
        return []
    rows = []
    for path in sorted(directory.glob("*.json"), key=lambda p: p.stat().st_mtime_ns, reverse=True)[:limit]:
        try:
            if path.is_symlink():
                continue
            item = json.loads(path.read_text(encoding="utf-8"))
            if item.get("schema") == RECEIPT_SCHEMA:
                rows.append({
                    "file": str(path.relative_to(root)),
                    "plan_sha256": item.get("plan_sha256"),
                    "head_commit": item.get("head_commit"),
                    "result": item.get("result"),
                    "summary": item.get("summary"),
                })
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
    return rows
