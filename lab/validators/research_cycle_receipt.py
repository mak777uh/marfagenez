"""Opt-in, fail-closed validation of research-cycle receipt/v1.

The receipt is process evidence only. This module has no network access and
never writes to the Control Plane, source graph, scientific status, or bundle.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sqlite3
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

from lab.service.control import BadRequest

RECEIPT_PATH = "research-cycle/receipt.json"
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
    if not isinstance(value, str) or not value or "\\" in value or chr(0) in value:
        raise ValueError(f"{field}: timestamp is missing")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field}: invalid RFC3339 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field}: timestamp must include a timezone")
    return parsed


def _safe_relative_path(value: Any) -> str:
    if not isinstance(value, str) or not value or "\\" in value or chr(0) in value:
        raise ValueError("artifact path must be a non-empty POSIX relative path without NUL/backslash")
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
        from jsonschema.exceptions import SchemaError
    except ImportError:
        return ["jsonschema is unavailable; receipt validation fails closed"]

    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        schema_errors = sorted(
            validator.iter_errors(receipt),
            key=lambda item: (list(map(str, item.absolute_path)), item.message),
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError, SchemaError) as exc:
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
            if item.get("kind") == "query" and (
                item.get("artifact_path") == item.get("snapshot_artifact_path")
            ):
                problems.append(
                    f"{surface_name}.evidence[{index}]: query log and source snapshot "
                    "must be separate artifacts"
                )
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


def _read_verified_blob(
    store: Any,
    digest: str,
    expected_bytes: int,
    *,
    max_bytes: int | None = None,
    collect: bool = False,
) -> tuple[str, int, bytes | None]:
    """Read/verify the exact content-addressed upload, never a checkout path."""
    if not isinstance(expected_bytes, int) or isinstance(expected_bytes, bool) or expected_bytes < 0:
        raise ValueError("uploaded artifact byte count is missing or malformed")
    if max_bytes is not None and expected_bytes > max_bytes:
        raise ValueError(f"uploaded artifact exceeds the {max_bytes}-byte limit")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("uploaded artifact SHA-256 is missing or malformed")
    try:
        # Inspect the existing store without creating or repairing directories.
        store._require_directory(store.root)
        store._require_directory(store.tmp)
        store._require_directory(store.blobs)
        store._require_directory(store.blobs / digest[:2])
        path = store.path(digest)
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode) or not stat.S_ISREG(mode):
            raise ValueError("uploaded artifact blob is a symlink or is not a regular file")
        fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except BadRequest as exc:
        raise ValueError(f"artifact store rejected blob: {exc}") from exc
    except OSError as exc:
        raise ValueError(f"artifact blob cannot be opened safely: {type(exc).__name__}") from exc

    parts: list[bytes] = []
    hasher = hashlib.sha256()
    byte_count = 0
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
            raise ValueError("uploaded artifact blob must be a regular file without hard links")
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                byte_count += len(chunk)
                if max_bytes is not None and byte_count > max_bytes:
                    raise ValueError(f"uploaded artifact exceeds the {max_bytes}-byte limit")
                hasher.update(chunk)
                if collect:
                    parts.append(chunk)
    finally:
        if fd >= 0:
            os.close(fd)

    actual = hasher.hexdigest()
    if actual != digest:
        raise ValueError("uploaded artifact bytes do not match their content-addressed SHA-256")
    if byte_count != expected_bytes:
        raise ValueError("uploaded artifact byte count does not match the submission manifest")
    return actual, byte_count, b"".join(parts) if collect else None


def _check_uploaded_artifact_metadata(
    conn: Any,
    submission: Any,
    descriptor: dict[str, Any],
) -> str | None:
    digest = descriptor.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        return "submission artifact SHA-256 is missing or malformed"
    if not isinstance(descriptor.get("bytes"), int) or isinstance(descriptor.get("bytes"), bool):
        return "submission artifact byte count is missing or malformed"
    if not isinstance(descriptor.get("media_type"), str):
        return "submission artifact media_type is missing"
    stored = conn.execute(
        "SELECT bytes,media_type,blob_id FROM artifacts WHERE sha256=?",
        (digest,),
    ).fetchone()
    if stored is None:
        return "artifact metadata is missing from the trusted Control Plane"
    if (
        int(stored["bytes"]) != descriptor["bytes"]
        or stored["media_type"] != descriptor["media_type"]
        or stored["blob_id"] != digest
    ):
        return "submission artifact metadata disagrees with the trusted Control Plane"
    owned = conn.execute(
        "SELECT 1 FROM upload_artifacts ua "
        "JOIN uploads u ON u.upload_id=ua.upload_id "
        "WHERE ua.sha256=? AND ua.media_type=? AND u.agent_id=? LIMIT 1",
        (digest, descriptor["media_type"], submission["agent_id"]),
    ).fetchone()
    if owned is None:
        return "artifact was not uploaded by the submitting agent with the declared media_type"
    return None


def check_submission_receipt(
    repo_root: Path,
    conn: Any,
    submission: Any,
    validator: tuple[str, str] | None,
    *,
    artifact_store: Any | None = None,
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

    if artifact_store is None:
        return {
            "name": "research_cycle_receipt",
            "rc": 1,
            "evidence": "trusted content-addressed artifact store is unavailable; receipt validation fails closed",
        }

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
        if RECEIPT_PATH not in (task_payload.get("write_scope") or []):
            return failed(
                f"opt-in TaskVersion must reserve exact write_scope entry {RECEIPT_PATH!r}"
            )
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

        receipt_paths = [path for path in artifact_map if path == RECEIPT_PATH]
        if len(receipt_paths) != 1:
            return failed(
                f"expected exactly one {RECEIPT_PATH} artifact; found {len(receipt_paths)}"
            )
        receipt_path = receipt_paths[0]
        artifact_meta = artifact_map[receipt_path]
        metadata_error = _check_uploaded_artifact_metadata(conn, submission, artifact_meta)
        if metadata_error:
            return failed(f"receipt: {metadata_error}")
        digest, byte_count, raw = _read_verified_blob(
            artifact_store, artifact_meta["sha256"], artifact_meta["bytes"],
            max_bytes=MAX_RECEIPT_BYTES, collect=True,
        )
        if raw is None or byte_count > MAX_RECEIPT_BYTES:
            return failed(f"receipt exceeds the {MAX_RECEIPT_BYTES}-byte limit")
        receipt = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        if not isinstance(receipt, dict):
            return failed("receipt root must be a JSON object")

        # Verify actual uploaded evidence blobs, not checkout files or only
        # hashes supplied by the receipt. The outer bundle gate is independent.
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
                    metadata_error = _check_uploaded_artifact_metadata(conn, submission, declared)
                    if metadata_error:
                        return failed(
                            f"{surface_name}.evidence[{evidence_index}]: {metadata_error}"
                        )
                    actual_sha, _actual_bytes, _ = _read_verified_blob(
                        artifact_store, declared["sha256"], declared["bytes"],
                        collect=False,
                    )
                    if actual_sha != item.get(hash_field):
                        return failed(
                            f"{surface_name}.evidence[{evidence_index}] uploaded bytes "
                            f"do not match {hash_field}"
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
    except (OSError, UnicodeError, json.JSONDecodeError, sqlite3.Error,
            KeyError, TypeError, ValueError, BadRequest) as exc:
        return failed(f"receipt validation failed closed: {type(exc).__name__}: {exc}")
