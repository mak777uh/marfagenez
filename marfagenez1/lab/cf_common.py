"""Shared deterministic helpers for Continuous Formalization P3-P6."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import stat
from pathlib import Path
from typing import Any, Iterable


class CFError(RuntimeError):
    """A pinned input or immutable artifact could not be trusted."""


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run_git(repo: Path, *args: str, raw: bool = False) -> bytes | str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode:
        message = proc.stderr.decode("utf-8", "replace").strip()
        raise CFError(f"git {' '.join(args)} failed ({proc.returncode}): {message}")
    return proc.stdout if raw else proc.stdout.decode("utf-8", "strict").strip()


def pinned_blob(repo: Path, commit: str, relpath: str) -> bytes:
    if not relpath or relpath.startswith("/") or ".." in Path(relpath).parts:
        raise CFError(f"unsafe repository path: {relpath!r}")
    return run_git(repo, "show", f"{commit}:{relpath}", raw=True)  # type: ignore[return-value]


def assert_full_git_sha(value: str, field: str = "commit") -> None:
    if not isinstance(value, str) or len(value) != 40 or any(c not in "0123456789abcdef" for c in value):
        raise CFError(f"{field} must be a full lowercase 40-character Git SHA")


def safe_mkdirs(root: Path, directory: Path) -> None:
    # abspath collapses lexical `..` without following symlinks; each existing
    # component is then checked before it is traversed.
    root = Path(os.path.abspath(root))
    directory = Path(os.path.abspath(directory))
    current = root
    try:
        relative = directory.relative_to(root)
    except ValueError as exc:
        raise CFError(f"artifact directory escapes repository root: {directory}") from exc
    for part in relative.parts:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            current.mkdir()
            continue
        if stat.S_ISLNK(info.st_mode):
            raise CFError(f"symlink in artifact directory path: {current}")
        if not stat.S_ISDIR(info.st_mode):
            raise CFError(f"artifact path component is not a directory: {current}")


def _read_regular_nofollow(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise CFError(f"refusing unsafe artifact target {path}: {exc}") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise CFError(f"artifact target is not a regular file: {path}")
        chunks = []
        while True:
            block = os.read(fd, 1024 * 1024)
            if not block:
                break
            chunks.append(block)
        return b"".join(chunks)
    finally:
        os.close(fd)


def write_immutable(path: Path, payload: bytes, repo_root: Path) -> str:
    """Create immutable bytes; an identical replay is idempotent, any drift fails."""
    repo_root = Path(os.path.abspath(repo_root))
    path = Path(os.path.abspath(path))
    parent = path.parent
    safe_mkdirs(repo_root, parent)
    try:
        info = path.lstat()
    except FileNotFoundError:
        info = None
    if info is not None:
        if not stat.S_ISREG(info.st_mode):
            raise CFError(f"refusing non-regular or symlink artifact target: {path}")
        existing = _read_regular_nofollow(path)
        if existing != payload:
            raise CFError(f"immutable artifact conflict: {path}")
        return sha256_bytes(existing)

    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(parent))
    tmp = Path(temporary)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        # Exclusive same-filesystem hard link makes a complete artifact visible
        # atomically. An attacker-created symlink at the destination is never read.
        try:
            os.link(tmp, path, follow_symlinks=False)
        except FileExistsError:
            existing = _read_regular_nofollow(path)
            if existing != payload:
                raise CFError(f"immutable artifact conflict after concurrent write: {path}")
        linked = os.stat(path, follow_symlinks=False)
        if not stat.S_ISREG(linked.st_mode):
            raise CFError(f"artifact target changed to a non-regular file: {path}")
        dir_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
        return sha256_bytes(payload)
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CFError(f"cannot read JSON {path}: {exc}") from exc


def require_keys(value: dict[str, Any], keys: Iterable[str], source: str) -> None:
    missing = [key for key in keys if key not in value]
    if missing:
        raise CFError(f"{source}: missing required fields: {', '.join(missing)}")


def clean_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CFError(f"{field} must be a non-empty string")
    return value.strip()
