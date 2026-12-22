"""Opt-in, fail-closed validation of research-cycle receipt/v1.

The receipt is process evidence only. This module has no network access and
never writes to the Control Plane, source graph, scientific status, or bundle.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

RECEIPT_SUFFIX = "research-cycle/receipt.json"
MAX_RECEIPT_BYTES = 64 * 1024
CYCLE_PROFILE_SUFFIX = "-cycle-v1"


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _parse_time(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field}: timestamp is missing")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field}: invalid RFC3339 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field}: timestamp must include a timezone")
    return parsed


def _safe_relative_path(value: Any) -> str:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("artifact path must be a non-empty POSIX relative path")
    raw_parts = value.split("/")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in ("", ".", "..") for part in raw_parts):
        raise ValueError(f"unsafe artifact path: {value!r}")
    return path.as_posix()


def validate_receipt_payload(
    receipt: dict[str, Any],
    *,
    expected: dict[str, Any],
    artifacts: dict[str, dict[str, Any]],
    messages: dict[str, dict[str, Any]],
    schema_path: Path,
) -> list[str]:
    """Return deterministic validation errors for an already parsed receipt."""
    problems: list[str] = []
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError:
        return ["jsonschema is unavailable; receipt validation fails closed"]

    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        schema_errors = sorted(
            validator.iter_errors(receipt),
            key=lambda item: (list(map(str, item.absolute_path)), item.message),
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        return [f"receipt schema unavailable or invalid: {type(exc).__name__}: {exc}"]

    for error in schema_errors:
        location = ".".join(str(item) for item in error.absolute_path) or "$"
        problems.append(f"schema {location}: {error.message}")
    if problems:
        return problems

    for field in (
        "task_id", "task_version", "task_version_sha256",
        "agent_id", "department", "base_commit",
    ):
        if receipt.get(field) != expected.get(field):
            problems.append(f"{field} does not match the trusted submission/TaskVersion")

    started = None
    completed = None
    try:
        started = _parse_time(receipt["cycle_started_at"], "cycle_started_at")
        completed = _parse_time(receipt["cycle_completed_at"], "cycle_completed_at")
        stage_times = [
            _parse_time(receipt["stages"][name]["recorded_at"], f"stages.{name}.recorded_at")
            for name in ("before", "during", "after")
        ]
        if not (started <= stage_times[0] <= stage_times[1] <= stage_times[2] <= completed):
            problems.append("cycle timestamps must be ordered start <= before <= during <= after <= completion")
        submitted_at = expected.get("submitted_at")
        if submitted_at:
            submitted = _parse_time(submitted_at, "submission.submitted_at")
            if completed > submitted:
                problems.append("cycle_completed_at is later than the trusted submission timestamp")
    except (KeyError, TypeError, ValueError) as exc:
        problems.append(str(exc))

    surfaces = receipt["surfaces"]
    for surface_name in ("literature", "formal", "empirical"):
        surface = surfaces[surface_name]
        status = surface["status"]
        evidence = surface["evidence"]
        if status == "not_checked":
            problems.append(f"{surface_name}: not_checked is forbidden in a completed receipt")
        if status == "checked_relevant" and not any(
            item["kind"] in ("source", "dataset", "artifact") for item in evidence
        ):
            problems.append(f"{surface_name}: checked_relevant requires a concrete source, dataset, or artifact")
        if status == "checked_no_match" and not any(
            item["kind"] == "query" for item in evidence
        ):
            problems.append(f"{surface_name}: checked_no_match requires a bounded query record")

        for index, item in enumerate(evidence):
            if item.get("kind") == "query":
                try:
                    query_path = _safe_relative_path(item.get("artifact_path"))
                    snapshot_path = _safe_relative_path(item.get("snapshot_artifact_path"))
                    if query_path == snapshot_path:
                        problems.append(
                            f"{surface_name}.evidence[{index}]: query log and source snapshot "
                            "must be separate artifacts"
                        )
                except ValueError:
                    # The normal path checks below produce the detailed error.
                    pass
            for path_field, hash_field, label in (
                ("artifact_path", "sha256", "evidence"),
                ("snapshot_artifact_path", "snapshot_sha256", "source snapshot"),
            ):
                artifact_path = item.get(path_field)
                if artifact_path is None:
                    if path_field == "snapshot_artifact_path" and item["kind"] != "query":
                        continue
                    problems.append(
                        f"{surface_name}.evidence[{index}]: {label} path is missing"
                    )
                    continue
                try:
                    normalised = _safe_relative_path(artifact_path)
                except ValueError as exc:
                    problems.append(f"{surface_name}.evidence[{index}]: {exc}")
                    continue
                declared = artifacts.get(normalised)
                if declared is None:
                    problems.append(
                        f"{surface_name}.evidence[{index}]: {label} is absent from the submission manifest"
                    )
                    continue
                expected_sha = item.get(hash_field)
                if not expected_sha or declared.get("sha256") != expected_sha:
                    problems.append(
                        f"{surface_name}.evidence[{index}]: {label} SHA-256 disagrees with the submission manifest"
                    )

    handoffs = receipt["handoffs"]["items"]
    seen_ids: set[str] = set()
    for handoff in handoffs:
        message_id = handoff["message_id"]
        if message_id in seen_ids:
            problems.append(f"duplicate handoff message ID: {message_id}")
            continue
        seen_ids.add(message_id)
        message = messages.get(message_id)
        if message is None:
            problems.append(f"handoff message not found in the Control Plane: {message_id}")
            continue
        if message.get("recipient") not in ("main", "all"):
            problems.append(f"handoff {message_id} is not addressed to main or all")
        if message.get("sender") != receipt["agent_id"]:
            problems.append(f"handoff {message_id} sender does not match the submitting agent")
        if message.get("ref") != receipt["task_id"]:
            problems.append(f"handoff {message_id} is not bound to this task")
        if message.get("thread_id") != handoff["thread_id"]:
            problems.append(f"handoff {message_id} thread ID does not match the Control Plane")
        try:
            if started is None or completed is None:
                raise ValueError("cycle timestamps could not be parsed")
            created = _parse_time(message.get("created_at_iso"), f"handoff {message_id}.created_at")
            if not (started <= created <= completed):
                problems.append(f"handoff {message_id} was created outside the recorded cycle")
        except (TypeError, ValueError) as exc:
            problems.append(str(exc))

    return problems


def _read_git_or_worktree(repo_root: Path, relative_path: str) -> bytes:
    safe = _safe_relative_path(relative_path)
    tree_entry = subprocess.run(
        ["git", "-C", str(repo_root), "ls-tree", "-z", "HEAD", "--", safe],
        capture_output=True,
        timeout=10,
        check=False,
    )
    if tree_entry.returncode == 0 and tree_entry.stdout:
        metadata = tree_entry.stdout.split(b"\t", 1)[0].split()
        if len(metadata) != 3 or metadata[0] == b"120000" or metadata[1] != b"blob":
            raise ValueError("receipt/evidence artifact must be a regular committed file, not a symlink or tree")
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "show", f"HEAD:{safe}"],
        capture_output=True,
        timeout=10,
        check=False,
    )
    if proc.returncode == 0:
        return proc.stdout
    candidate = repo_root / safe
    root = repo_root.resolve(strict=True)
    cursor = candidate
    while cursor != root:
        if cursor.is_symlink():
            raise ValueError("receipt/evidence artifact paths must not traverse symlinks")
        if cursor.parent == cursor:
            raise ValueError("artifact path escapes repository root")
        cursor = cursor.parent
    resolved = candidate.resolve(strict=True)
    resolved.relative_to(root)
    if not resolved.is_file():
        raise ValueError("receipt artifact is not a regular file")
    return resolved.read_bytes()


def check_submission_receipt(
    repo_root: Path,
    conn: Any,
    submission: Any,
    validator: tuple[str, str] | None,
) -> dict[str, Any] | None:
    """Check receipt only when the exact pinned validator profile opts in.

    Legacy task profiles return None and remain fully compatible. A malformed
    or incomplete opt-in profile fails closed rather than silently skipping.
    """
    if validator is None:
        return None
    profile_name, profile_version = validator
    if not isinstance(profile_name, str):
        return {"name": "research_cycle_receipt", "rc": 1,
                "evidence": "unknown or malformed opt-in cycle profile identity"}
    if not profile_name.endswith(CYCLE_PROFILE_SUFFIX):
        return None

    def failed(message: str) -> dict[str, Any]:
        return {"name": "research_cycle_receipt", "rc": 1, "evidence": message[:4000]}

    allowed_profiles = {
        "experiments-cycle-v1", "formulas-cycle-v1",
        "knowledge-cycle-v1", "code-cycle-v1",
    }
    if (
        profile_name not in allowed_profiles
        or not isinstance(profile_version, str)
        or not re.fullmatch(r"\d+\.\d+\.\d+", profile_version)
    ):
        return failed("unknown or malformed opt-in cycle profile identity")
    profile_path = repo_root / "lab" / "validators" / "profiles" / f"{profile_name}-{profile_version}.json"
    try:
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return failed(f"pinned opt-in cycle profile is missing or invalid: {type(exc).__name__}: {exc}")
    if not isinstance(profile, dict):
        return failed("pinned opt-in cycle profile must be a JSON object")
    if profile.get("profile") != profile_name or profile.get("version") != profile_version:
        return failed("pinned opt-in cycle profile identity does not match its filename")
    registered_checks = profile.get("checks")
    if not isinstance(registered_checks, list) or not any(
        isinstance(item, dict) and item.get("name") == "research_cycle_receipt"
        for item in registered_checks
    ):
        return failed("pinned opt-in cycle profile does not register research_cycle_receipt")

    try:
        task_version = conn.execute(
            "SELECT task_version_sha256,payload_json FROM task_versions WHERE task_id=? AND version=?",
            (submission["task_id"], submission["task_version"]),
        ).fetchone()
        task = conn.execute(
            "SELECT department FROM tasks WHERE id=?",
            (submission["task_id"],),
        ).fetchone()
        if task_version is None or task is None:
            return failed("trusted TaskVersion or task record is missing")
        task_payload = json.loads(task_version["payload_json"])
        if not isinstance(task_payload, dict):
            return failed("trusted TaskVersion payload must be a JSON object")
        unsigned_task = dict(task_payload)
        declared_task_sha = unsigned_task.pop("task_version_sha256", None)
        calculated_task_sha = hashlib.sha256(
            json.dumps(
                unsigned_task, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
        ).hexdigest()
        if (
            declared_task_sha != task_version["task_version_sha256"]
            or calculated_task_sha != task_version["task_version_sha256"]
        ):
            return failed("trusted TaskVersion payload does not match its content hash")
        if profile_name != f"{task['department']}-cycle-v1":
            return failed("opt-in cycle profile does not match the task department")
        if (
            submission["task_version_sha256"] != task_version["task_version_sha256"]
            or task_payload.get("task_version_sha256") != task_version["task_version_sha256"]
            or task_payload.get("id") != submission["task_id"]
            or task_payload.get("version") != int(submission["task_version"])
        ):
            return failed("submission identity does not match the immutable TaskVersion")
        artifact_items = json.loads(submission["artifacts_json"] or "[]")
        if not isinstance(artifact_items, list):
            return failed("submission artifact manifest is not an array")
        artifact_map: dict[str, dict[str, Any]] = {}
        for item in artifact_items:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                return failed("submission artifact manifest contains an invalid entry")
            path = _safe_relative_path(item["path"])
            if path in artifact_map:
                return failed(f"duplicate artifact path in submission manifest: {path}")
            artifact_map[path] = item

        receipt_paths = [
            path for path in artifact_map
            if path == RECEIPT_SUFFIX or path.endswith("/" + RECEIPT_SUFFIX)
        ]
        if len(receipt_paths) != 1:
            return failed(f"expected exactly one {RECEIPT_SUFFIX} artifact; found {len(receipt_paths)}")
        receipt_path = receipt_paths[0]
        artifact_meta = artifact_map[receipt_path]
        if artifact_meta.get("media_type") != "application/json":
            return failed("research-cycle receipt artifact must use application/json")
        raw = _read_git_or_worktree(repo_root, receipt_path)
        if len(raw) > MAX_RECEIPT_BYTES:
            return failed(f"receipt exceeds the {MAX_RECEIPT_BYTES}-byte limit")
        digest = hashlib.sha256(raw).hexdigest()
        if digest != artifact_meta.get("sha256"):
            return failed("receipt bytes do not match the SHA-256 in the submission manifest")
        if artifact_meta.get("bytes") is not None and len(raw) != artifact_meta["bytes"]:
            return failed("receipt byte count does not match the submission manifest")
        receipt = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        if not isinstance(receipt, dict):
            return failed("receipt root must be a JSON object")

        # Verify the actual committed evidence bytes, not only the caller's
        # artifact manifest. check_blobs remains an independent outer gate.
        receipt_surfaces = receipt.get("surfaces")
        if not isinstance(receipt_surfaces, dict):
            return failed("receipt surfaces must be an object")
        for surface_name in ("literature", "formal", "empirical"):
            surface = receipt_surfaces.get(surface_name)
            if not isinstance(surface, dict) or not isinstance(surface.get("evidence"), list):
                return failed(f"{surface_name} surface evidence must be an array")
            for evidence_index, item in enumerate(surface["evidence"]):
                if not isinstance(item, dict):
                    return failed(f"{surface_name}.evidence[{evidence_index}] must be an object")
                for path_field, hash_field in (
                    ("artifact_path", "sha256"),
                    ("snapshot_artifact_path", "snapshot_sha256"),
                ):
                    evidence_path = item.get(path_field)
                    if evidence_path is None:
                        if path_field == "snapshot_artifact_path" and item.get("kind") != "query":
                            continue
                        return failed(
                            f"{surface_name}.evidence[{evidence_index}] missing {path_field}"
                        )
                    normalised = _safe_relative_path(evidence_path)
                    declared = artifact_map.get(normalised)
                    if declared is None:
                        return failed(
                            f"{surface_name}.evidence[{evidence_index}] {path_field} "
                            "is not included in the submission manifest"
                        )
                    evidence_bytes = _read_git_or_worktree(repo_root, normalised)
                    actual_sha = hashlib.sha256(evidence_bytes).hexdigest()
                    if actual_sha != item.get(hash_field) or actual_sha != declared.get("sha256"):
                        return failed(
                            f"{surface_name}.evidence[{evidence_index}] committed bytes "
                            f"do not match {hash_field}"
                        )
                    if declared.get("bytes") is not None and len(evidence_bytes) != declared["bytes"]:
                        return failed(
                            f"{surface_name}.evidence[{evidence_index}] committed byte count "
                            "does not match the submission manifest"
                        )

        handoff_block = receipt.get("handoffs")
        if not isinstance(handoff_block, dict) or not isinstance(handoff_block.get("items"), list):
            return failed("receipt handoffs.items must be an array")
        if any(not isinstance(item, dict) for item in handoff_block["items"]):
            return failed("receipt handoff entries must be objects")
        handoff_ids = [
            item.get("message_id")
            for item in handoff_block["items"]
            if isinstance(item.get("message_id"), str)
        ]
        message_map: dict[str, dict[str, Any]] = {}
        for message_id in handoff_ids:
            message = conn.execute(
                "SELECT id,sender,recipient,thread_id,ref,created_at_iso FROM messages WHERE id=?",
                (message_id,),
            ).fetchone()
            if message is not None:
                message_map[message_id] = dict(message)

        expected = {
            "task_id": submission["task_id"],
            "task_version": int(submission["task_version"]),
            "task_version_sha256": task_version["task_version_sha256"],
            "agent_id": submission["agent_id"],
            "department": task["department"],
            "base_commit": submission["base_commit"],
            "submitted_at": submission["submitted_at"],
        }
        if task_payload.get("department") != task["department"]:
            return failed("trusted task department disagrees with immutable TaskVersion payload")
        if task_payload.get("base_commit") != submission["base_commit"]:
            return failed("submission base_commit disagrees with immutable TaskVersion")
        errors = validate_receipt_payload(
            receipt,
            expected=expected,
            artifacts=artifact_map,
            messages=message_map,
            schema_path=repo_root / "lab" / "schemas" / "v1" / "research-cycle-receipt.schema.json",
        )
        if errors:
            return failed("; ".join(errors[:12]))
        return {
            "name": "research_cycle_receipt",
            "rc": 0,
            "evidence": (
                f"one receipt verified against TaskVersion {submission['task_id']} v"
                f"{submission['task_version']}; three surfaces, staged timestamps and "
                f"{len(handoff_ids)} Control Plane handoffs checked"
            ),
        }
    except (OSError, UnicodeError, json.JSONDecodeError, subprocess.SubprocessError,
            KeyError, TypeError, ValueError) as exc:
        return failed(f"receipt validation failed closed: {type(exc).__name__}: {exc}")
