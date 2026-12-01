#!/usr/bin/env python3
"""Fail-closed Lean candidate runner prototype.

This tool is deliberately NOT a registered validator profile and does not write
validation/v1 or call the Control Plane. It provides a constrained mechanical
check for a candidate commit while P2's independent security review is pending.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

# 01.12: lake НЕ в PATH по умолчанию; runner падал "No such file or directory",
# а прогон выглядел как "упал от неизвестной причины". Находим toolchain сами.
from lab.toolchain import ensure_path as _ensure_lean_path
_ensure_lean_path()

try:
    import resource
except ImportError:  # pragma: no cover - this runner is Linux-only
    resource = None  # type: ignore[assignment]

PROFILE_ID = "formulas-lean-v1-prototype"
PROFILE_VERSION = "0.1.0"
RUNNER_REL = "lab/validators/lean_candidate_runner.py"
ALLOWED_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})
REQUEST_KEYS = {
    "schema", "request_id", "base_commit", "candidate_commit",
    "module", "declaration", "expected_statement",
    "expected_statement_sha256",
}
MAX_REQUEST_BYTES = 128 * 1024
MAX_CHANGED_SOURCE_BYTES = 2 * 1024 * 1024
MAX_ARCHIVE_FILE_BYTES = 32 * 1024 * 1024
MAX_ARCHIVE_TOTAL_BYTES = 1024 * 1024 * 1024
MAX_LOG_CAPTURE_BYTES = 2 * 1024 * 1024
LEAN_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*$")
MODULE_NAME_RE = re.compile(r"^(?:Medium|Legacy)(?:\.[A-Za-z_][A-Za-z0-9_']*)*$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
AXIOM_MARKER_RE = re.compile(r"MARFA_AXIOMS_BEGIN:(.*?):MARFA_AXIOMS_END", re.S)


class RunnerFailure(Exception):
    def __init__(self, verdict: str, phase: str, detail: str):
        super().__init__(detail)
        self.verdict = verdict
        self.phase = phase
        self.detail = detail


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_checked(argv: list[str], *, cwd: Path | None = None,
                input_bytes: bytes | None = None, timeout: int = 60) -> bytes:
    try:
        proc = subprocess.run(
            argv, cwd=str(cwd) if cwd else None, input=input_bytes,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RunnerFailure("environment_failure", "host_preflight",
                            f"cannot run {argv[0]}: {exc}") from exc
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace")[-4000:]
        raise RunnerFailure("environment_failure", "host_preflight",
                            f"{argv[0]} rc={proc.returncode}: {err}")
    return proc.stdout


def git(repo: Path, *args: str, raw: bool = False) -> bytes | str:
    data = run_checked(["git", "-C", str(repo), *args], timeout=120)
    return data if raw else data.decode("utf-8", "strict").strip()


def validate_request(path: Path, expected_file_sha256: str) -> dict[str, Any]:
    if not HEX64_RE.fullmatch(expected_file_sha256):
        raise RunnerFailure("invalid_request", "request", "--request-sha256 must be 64 lowercase hex chars")
    if path.is_symlink() or not path.is_file():
        raise RunnerFailure("invalid_request", "request", "request must be a regular non-symlink file")
    raw = path.read_bytes()
    if len(raw) > MAX_REQUEST_BYTES:
        raise RunnerFailure("invalid_request", "request", "request file exceeds size limit")
    if sha256_bytes(raw) != expected_file_sha256:
        raise RunnerFailure("invalid_request", "request", "request file SHA-256 does not match the external pin")
    try:
        obj = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RunnerFailure("invalid_request", "request", f"invalid request JSON: {exc}") from exc
    if not isinstance(obj, dict) or set(obj) != REQUEST_KEYS:
        raise RunnerFailure("invalid_request", "request",
                            f"request keys must be exactly {sorted(REQUEST_KEYS)}")
    if obj["schema"] != "lean-validation-request/v1":
        raise RunnerFailure("invalid_request", "request", "schema must be lean-validation-request/v1")
    if not isinstance(obj["request_id"], str) or not re.fullmatch(r"LEAN-[A-Za-z0-9._-]{1,80}", obj["request_id"]):
        raise RunnerFailure("invalid_request", "request", "request_id must have form LEAN-*")
    for field in ("base_commit", "candidate_commit"):
        if not isinstance(obj[field], str) or not SHA_RE.fullmatch(obj[field]):
            raise RunnerFailure("invalid_request", "request", f"{field} must be a full lowercase Git SHA")
    if not isinstance(obj["module"], str) or not MODULE_NAME_RE.fullmatch(obj["module"]):
        raise RunnerFailure("invalid_request", "request",
                            "module must be a restricted name in Medium or Legacy")
    if not isinstance(obj["declaration"], str) or not LEAN_NAME_RE.fullmatch(obj["declaration"]):
        raise RunnerFailure("invalid_request", "request",
                            "declaration is not a restricted Lean name")
    statement = obj["expected_statement"]
    if not isinstance(statement, str) or not statement.strip():
        raise RunnerFailure("invalid_request", "request", "expected_statement must be a non-empty string")
    if (len(statement.encode("utf-8")) > 32_768 or
            any(ord(ch) < 32 for ch in statement) or
            "\n" in statement or "\r" in statement or
            ";" in statement or "--" in statement or "/-" in statement or
            "-/" in statement):
        raise RunnerFailure("invalid_request", "request",
                            "expected_statement must be one line without comments, separators or control chars")
    statement_hash = sha256_bytes(statement.encode("utf-8"))
    if obj["expected_statement_sha256"] != statement_hash:
        raise RunnerFailure("invalid_request", "request", "expected_statement_sha256 mismatch")
    return obj


def strip_lean_non_code(source: str) -> str:
    """Blank nested comments and string literals while preserving line breaks."""
    out: list[str] = []
    i = 0
    block_depth = 0
    in_string = False
    escaped = False
    in_line_comment = False
    while i < len(source):
        pair = source[i:i + 2]
        ch = source[i]
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue
        if block_depth:
            if pair == "/-":
                block_depth += 1
                out.extend("  ")
                i += 2
            elif pair == "-/":
                block_depth -= 1
                out.extend("  ")
                i += 2
            else:
                out.append("\n" if ch == "\n" else " ")
                i += 1
            continue
        if in_string:
            if ch == "\n":
                out.append("\n")
            else:
                out.append(" ")
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if pair == "--":
            in_line_comment = True
            out.extend("  ")
            i += 2
        elif pair == "/-":
            block_depth = 1
            out.extend("  ")
            i += 2
        else:
            out.append(ch)
            if ch == '"':
                in_string = True
                out[-1] = " "
            i += 1
    return "".join(out)


def module_source_path(module: str) -> str:
    if module == "Medium":
        return "laws/Medium.lean"
    if module == "Legacy":
        return "laws/Legacy.lean"
    if module.startswith("Medium."):
        suffix = module[len("Medium."):].replace(".", "/")
        return f"laws/Medium/{suffix}.lean"
    if module.startswith("Legacy."):
        suffix = module[len("Legacy."):].replace(".", "/")
        return f"laws/Legacy/{suffix}.lean"
    raise RunnerFailure("invalid_request", "request",
                        "module must be inside the Medium or Legacy library")

def check_source_policy(source: str, path: str) -> None:
    """Reject direct proof holes, user axioms, unsafe declarations and kernel bypasses."""
    cleaned = strip_lean_non_code(source)
    forbidden = {
        "debug.skipKernelTC": r"\bdebug\s*\.\s*skipKernelTC\b",
        "proof hole": r"\b(?:sorry|admit|sorryAx)\b",
        "user axiom": r"\baxiom\b",
        "unsafe declaration or use": r"\bunsafe\b",
    }
    for label, pattern in forbidden.items():
        if re.search(pattern, cleaned):
            raise RunnerFailure("policy_violation", "source_policy",
                                f"candidate contains forbidden {label} in {path}")


def parse_name_status_z(raw: bytes) -> list[tuple[str, str]]:
    parts = raw.split(b"\0")
    if parts and parts[-1] == b"":
        parts.pop()
    result: list[tuple[str, str]] = []
    i = 0
    while i < len(parts):
        status = parts[i].decode("ascii", "strict")
        i += 1
        if i >= len(parts):
            raise RunnerFailure("environment_failure", "candidate_diff", "truncated git diff --name-status output")
        path = parts[i].decode("utf-8", "strict")
        i += 1
        if status not in {"A", "M", "D", "T"}:
            raise RunnerFailure("policy_violation", "candidate_diff", f"unsupported change status {status!r}")
        result.append((status, path))
    return result


def allowed_lean_path(path: str) -> bool:
    p = PurePosixPath(path)
    if (p.is_absolute() or ".." in p.parts or "\\" in path
            or PurePosixPath(path).as_posix() != path
            or any(part.startswith(".") for part in p.parts)):
        return False
    return (
        (path.startswith("laws/Medium/") or path.startswith("laws/Legacy/") or
         path in {"laws/Medium.lean", "laws/Legacy.lean"})
        and path.endswith(".lean")
    )


def ensure_no_symlink_components(path: Path, stop: Path) -> None:
    path_abs = path.absolute()
    stop_abs = stop.absolute()
    try:
        relative = path_abs.relative_to(stop_abs)
    except ValueError as exc:
        raise RunnerFailure("policy_violation", "path_safety", f"path escapes trusted root: {path}") from exc
    current = stop_abs
    if current.is_symlink():
        raise RunnerFailure("policy_violation", "path_safety", f"symlink root: {current}")
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise RunnerFailure("policy_violation", "path_safety", f"symlink path component: {current}")


def inspect_trusted_root(repo: Path, request: dict[str, Any]) -> tuple[str, str]:
    head = str(git(repo, "rev-parse", "HEAD"))
    if head != request["base_commit"]:
        raise RunnerFailure("environment_failure", "trusted_root",
                            "trusted checkout HEAD must equal request.base_commit")
    dirty = str(git(repo, "status", "--porcelain=v1", "--untracked-files=no"))
    if dirty:
        raise RunnerFailure("environment_failure", "trusted_root",
                            "trusted checkout has tracked modifications; use a clean trusted worktree")
    runner_path = Path(__file__).resolve()
    try:
        rel = runner_path.relative_to(repo.resolve()).as_posix()
    except ValueError as exc:
        raise RunnerFailure("environment_failure", "trusted_root",
                            "runner source must live inside the trusted repository") from exc
    if rel != RUNNER_REL:
        raise RunnerFailure("environment_failure", "trusted_root",
                            f"unexpected runner path {rel!r}")
    committed = git(repo, "show", f"{head}:{RUNNER_REL}", raw=True)
    current = runner_path.read_bytes()
    committed_sha = sha256_bytes(committed)  # type: ignore[arg-type]
    if sha256_bytes(current) != committed_sha:
        raise RunnerFailure("environment_failure", "trusted_root",
                            "running script does not byte-match the pinned trusted commit")
    return head, committed_sha


def inspect_candidate(repo: Path, request: dict[str, Any]) -> tuple[str, list[tuple[str, str]], list[tuple[str, str]]]:
    candidate = request["candidate_commit"]
    target_path = module_source_path(request["module"])
    git(repo, "cat-file", "-e", f"{candidate}^{{commit}}")
    ancestry = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor",
         request["base_commit"], candidate],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if ancestry.returncode != 0:
        raise RunnerFailure("policy_violation", "candidate_diff",
                            "candidate commit must descend from the pinned base commit")
    tree_sha = str(git(repo, "rev-parse", f"{candidate}^{{tree}}"))
    raw = git(repo, "diff", "--name-status", "-z", "--no-renames",
              request["base_commit"], candidate, raw=True)
    changes = parse_name_status_z(raw)  # type: ignore[arg-type]
    if not changes:
        raise RunnerFailure("invalid_request", "candidate_diff", "candidate commit has no changes")
    sources: list[tuple[str, str]] = []
    for status, path in changes:
        if not allowed_lean_path(path):
            raise RunnerFailure("policy_violation", "candidate_diff",
                                f"candidate change outside Lean source allowlist: {path}")
        if status == "D":
            continue
        entry = git(repo, "ls-tree", "-z", candidate, "--", path, raw=True)
        entries = [x for x in entry.split(b"\0") if x]  # type: ignore[union-attr]
        if len(entries) != 1:
            raise RunnerFailure("policy_violation", "candidate_diff",
                                f"cannot resolve exactly one Git tree entry for {path}")
        header, tree_path = entries[0].split(b"\t", 1)
        mode, kind, _blob = header.split(b" ", 2)
        if mode != b"100644" or kind != b"blob":
            raise RunnerFailure("policy_violation", "candidate_diff",
                                f"candidate source must be a regular non-executable blob: {path}")
        size = int(git(repo, "cat-file", "-s", f"{candidate}:{path}"))
        if size > MAX_CHANGED_SOURCE_BYTES:
            raise RunnerFailure("policy_violation", "candidate_diff",
                                f"candidate source exceeds size limit: {path}")
        blob = git(repo, "show", f"{candidate}:{path}", raw=True)
        source = blob.decode("utf-8", "strict")  # type: ignore[union-attr]
        check_source_policy(source, path)
        sources.append((path, source))
    changed_sources = {path for status, path in changes if status in {"A", "M"}}
    if target_path not in changed_sources:
        raise RunnerFailure("policy_violation", "candidate_diff",
                            f"target module source must be changed by this candidate: {target_path}")
    return tree_sha, changes, sources


def validate_package_cache(repo: Path, base: str) -> tuple[Path, str, dict[str, str]]:
    manifest_raw = git(repo, "show", f"{base}:laws/lake-manifest.json", raw=True)
    try:
        manifest = json.loads(manifest_raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RunnerFailure("environment_failure", "dependency_cache",
                            f"invalid pinned lake-manifest.json: {exc}") from exc
    package_cache = repo / "laws/.lake/packages"
    if package_cache.is_symlink() or not package_cache.is_dir():
        raise RunnerFailure("environment_failure", "dependency_cache",
                            "laws/.lake/packages cache is missing or is a symlink")
    pins: dict[str, str] = {}
    for item in manifest.get("packages", []):
        name, revision = item.get("name"), item.get("rev")
        if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name)
                or not isinstance(revision, str) or not SHA_RE.fullmatch(revision)):
            raise RunnerFailure("environment_failure", "dependency_cache", "manifest package pin is malformed")
        package = package_cache / name
        if package.is_symlink() or not package.is_dir():
            raise RunnerFailure("environment_failure", "dependency_cache",
                                f"pinned package cache missing: {name}")
        git_dir = package / ".git"
        if git_dir.is_symlink() or not git_dir.is_dir():
            raise RunnerFailure("environment_failure", "dependency_cache",
                                f"package {name} must have a local, non-symlink Git directory")
        actual = str(git(package, "rev-parse", "HEAD"))
        if actual != revision:
            raise RunnerFailure("environment_failure", "dependency_cache",
                                f"package {name} is at {actual}, expected {revision}")
        status_raw = run_checked([
            "git", "-C", str(package), "-c", "core.fsmonitor=false",
            "-c", "core.hooksPath=/dev/null", "status", "--porcelain=v1",
            "--untracked-files=all",
        ])
        if status_raw.strip():
            raise RunnerFailure("environment_failure", "dependency_cache",
                                f"package {name} checkout is dirty")
        pins[name] = revision
    mathlib = package_cache / "mathlib"
    if not (mathlib / ".lake/build/lib/lean/Mathlib.olean").is_file():
        raise RunnerFailure("environment_failure", "dependency_cache",
                            "pinned Mathlib build cache is absent; runner will not fetch or build dependencies on the host")
    # Refuse symlinks anywhere in the dependency cache before exposing it read-only.
    for root, dirs, files in os.walk(package_cache, followlinks=False):
        for name in dirs + files:
            if (Path(root) / name).is_symlink():
                raise RunnerFailure("policy_violation", "dependency_cache",
                                    f"symlink in dependency cache: {Path(root) / name}")
    return package_cache, sha256_bytes(manifest_raw), pins  # type: ignore[arg-type]


def toolchain_home(repo: Path, elan_home_arg: str | None, base: str) -> tuple[Path, str]:
    toolchain = str(git(repo, "show", f"{base}:laws/lean-toolchain"))
    tag = toolchain.strip()
    if not re.fullmatch(r"leanprover/lean4:v[0-9A-Za-z.+-]+", tag):
        raise RunnerFailure("environment_failure", "toolchain", f"unexpected Lean toolchain pin: {tag!r}")
    elan = Path(elan_home_arg or os.environ.get("ELAN_HOME") or (Path.home() / ".elan")).expanduser()
    if elan.is_symlink() or not elan.is_dir():
        raise RunnerFailure("environment_failure", "toolchain", "ELAN_HOME is missing or is a symlink")
    directory_name = tag.replace("/", "--").replace(":", "---")
    toolchain_dir = elan / "toolchains" / directory_name
    if not (toolchain_dir / "bin/lean").is_file() or not (elan / "bin/lake").exists():
        raise RunnerFailure("environment_failure", "toolchain",
                            f"pinned toolchain is not installed: {tag}")
    return elan, tag.split(":", 1)[1]


def extract_base_laws(repo: Path, base: str, destination: Path) -> None:
    archive = git(repo, "archive", "--format=tar", base, "--", "laws", raw=True)
    total = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tf:  # type: ignore[arg-type]
            for member in tf.getmembers():
                p = PurePosixPath(member.name)
                if p.is_absolute() or ".." in p.parts or not p.parts or p.parts[0] != "laws":
                    raise RunnerFailure("policy_violation", "candidate_overlay",
                                        f"unsafe base archive path: {member.name}")
                target = destination.joinpath(*p.parts)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    if member.size > MAX_ARCHIVE_FILE_BYTES:
                        raise RunnerFailure("policy_violation", "candidate_overlay",
                                            f"base archive file too large: {member.name}")
                    total += member.size
                    if total > MAX_ARCHIVE_TOTAL_BYTES:
                        raise RunnerFailure("policy_violation", "candidate_overlay",
                                            "base laws archive exceeds size limit")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source = tf.extractfile(member)
                    if source is None:
                        raise RunnerFailure("environment_failure", "candidate_overlay",
                                            f"cannot read archive member: {member.name}")
                    with target.open("xb") as out:
                        shutil.copyfileobj(source, out)
                else:
                    raise RunnerFailure("policy_violation", "candidate_overlay",
                                        f"non-regular entry in base archive: {member.name}")
    except (tarfile.TarError, OSError) as exc:
        raise RunnerFailure("environment_failure", "candidate_overlay",
                            f"cannot extract pinned base laws tree: {exc}") from exc


def build_candidate_overlay(repo: Path, base: str, candidate: str,
                            changes: list[tuple[str, str]], package_cache: Path) -> Path:
    temp_root = Path(tempfile.mkdtemp(prefix="marfa-lean-candidate-"))
    extract_base_laws(repo, base, temp_root)
    laws = temp_root / "laws"
    for status, relative in changes:
        target = temp_root / relative
        ensure_no_symlink_components(target.parent, temp_root)
        if status == "D":
            if target.exists():
                target.unlink()
            continue
        blob = git(repo, "show", f"{candidate}:{relative}", raw=True)
        if len(blob) > MAX_CHANGED_SOURCE_BYTES:  # type: ignore[arg-type]
            raise RunnerFailure("policy_violation", "candidate_overlay",
                                f"candidate source exceeds size limit: {relative}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb") as out:
            out.write(blob)  # type: ignore[arg-type]
    (laws / ".lake" / "build").mkdir(parents=True, exist_ok=True)
    (laws / ".lake" / "packages").mkdir(parents=True, exist_ok=True)
    return temp_root


def bwrap_command(bwrap: str, elan: Path, laws: Path,
                  package_cache: Path, command: list[str]) -> list[str]:
    args = [
        bwrap, "--unshare-user", "--unshare-ipc", "--unshare-pid",
        "--unshare-net", "--unshare-uts",
        "--die-with-parent", "--new-session", "--clearenv",
        "--cap-drop", "ALL",
    ]
    # Bind only system runtime paths. Never expose /root, /home, /run or the host /tmp.
    for path in ("/usr", "/lib", "/lib64", "/bin", "/sbin"):
        p = Path(path)
        if not p.exists():
            continue
        if p.is_symlink():
            args.extend(["--symlink", os.readlink(p), path])
        else:
            args.extend(["--ro-bind", path, path])
    args.extend(["--dev", "/dev", "--proc", "/proc",
                 "--size", str(1024 * 1024 * 1024), "--tmpfs", "/tmp"])
    args.extend(["--dir", "/tmp/home", "--dir", "/tmp/cache"])
    args.extend(["--dir", "/etc", "--dir", "/etc/ssl"])
    for path in ("/etc/ld.so.cache", "/etc/localtime", "/etc/nsswitch.conf",
                 "/etc/passwd", "/etc/group"):
        if Path(path).is_file():
            args.extend(["--ro-bind", path, path])
    if Path("/etc/ssl/certs").is_dir():
        args.extend(["--ro-bind", "/etc/ssl/certs", "/etc/ssl/certs"])
    args.extend(["--dir", "/opt", "--ro-bind", str(elan), "/opt/elan"])
    args.extend(["--dir", "/workspace", "--ro-bind", str(laws), "/workspace/laws"])
    build_dir = laws / ".lake/build"
    args.extend(["--bind", str(build_dir), "/workspace/laws/.lake/build"])
    args.extend(["--ro-bind", str(package_cache), "/workspace/laws/.lake/packages"])
    args.extend([
        "--setenv", "HOME", "/tmp/home",
        "--setenv", "ELAN_HOME", "/opt/elan",
        "--setenv", "PATH", "/opt/elan/bin:/usr/bin:/bin",
        "--setenv", "XDG_CACHE_HOME", "/tmp/cache",
        "--setenv", "LANG", "C.UTF-8",
        "--setenv", "LC_ALL", "C.UTF-8",
        "--setenv", "TZ", "UTC",
        "--setenv", "TMPDIR", "/tmp",
        "--chdir", "/workspace/laws",
        "--", *command,
    ])
    return args


def _set_limits(memory_mib: int, cpu_seconds: int) -> None:
    if resource is None:
        return
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    if hasattr(resource, "RLIMIT_NPROC"):
        resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
    # RLIMIT_AS НЕЗАВИСИМО от RSS-бюджета (01.12, эксперимент exper -11).
    # Lean на модуле с Mathlib резервирует 19,2 ГиБ ВИРТУАЛЬНОГО
    # пространства при 6,3 ГиБ реальной памяти (VmPeak 20 156 772 КБ).
    # Прежний код ставил RLIMIT_AS = memory_mib -> создание потока
    # падало "failed to create thread: Resource temporarily unavailable"
    # (SIGABRT) ЗАДОЛГО до исчерпания RSS. Так умерли 4 прогона a19.
    # Проверено: тот же модуль с ulimit 64 ГиБ -> rc=0 за 8,75 с.
    # RSS по-прежнему ограничен sampler-ом: RSS=занято, AS=зарезервировано.
    if hasattr(resource, "RLIMIT_AS"):
        address_space = 64 * 1024 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))


def run_in_sandbox(argv: list[str], timeout_seconds: int,
                   memory_mib: int, cpu_seconds: int) -> tuple[int, str]:
    # Capture to a file, not an unbounded PIPE: a hostile candidate must not be
    # able to exhaust the trusted runner's RAM by flooding stdout.
    with tempfile.TemporaryFile(mode="w+b") as output:
        proc = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=output,
            stderr=subprocess.STDOUT, start_new_session=True,
            preexec_fn=lambda: _set_limits(memory_mib, cpu_seconds),
        )
        timed_out = False
        try:
            proc.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        output.seek(0, os.SEEK_END)
        size = output.tell()
        output.seek(max(0, size - MAX_LOG_CAPTURE_BYTES))
        text = output.read(MAX_LOG_CAPTURE_BYTES).decode("utf-8", "replace")
    if timed_out:
        return 124, text + "\n[runner] wall timeout; sandbox process group killed\n"
    return int(proc.returncode or 0), text


def parse_axioms(log: str) -> list[str]:
    matches = AXIOM_MARKER_RE.findall(log)
    if len(matches) != 1:
        raise RunnerFailure("environment_failure", "axiom_scan",
                            "Lean helper did not emit exactly one axiom marker")
    raw = matches[0].strip()
    if not raw:
        return []
    return sorted({item.strip() for item in raw.split(",") if item.strip()})


def safe_write_new(path: Path, content: bytes) -> None:
    if not path.parent.is_dir():
        raise RunnerFailure("environment_failure", "artifact_write",
                            f"output parent directory does not exist: {path.parent}")
    if path.is_symlink() or path.exists():
        raise RunnerFailure("environment_failure", "artifact_write",
                            f"refusing to overwrite output: {path}")
    for parent in [path.parent, *path.parent.parents]:
        if parent.is_symlink():
            raise RunnerFailure("policy_violation", "artifact_write",
                                f"symlink in output path: {parent}")
    tmp = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(tmp, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        dir_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def run_request(args: argparse.Namespace, request: dict[str, Any]) -> dict[str, Any]:
    started = utc_now()
    result: dict[str, Any] = {
        "schema": "lean-runner-result/v1",
        "request_id": request["request_id"],
        "profile_id": PROFILE_ID,
        "profile_version": PROFILE_VERSION,
        "profile_registered": False,
        "verdict": "environment_failure",
        "phase": "preflight",
        "base_commit": request["base_commit"],
        "candidate_commit": request["candidate_commit"],
        "candidate_tree_sha": None,
        "runner_sha256": None,
        "request_sha256": args.request_sha256,
        "expected_statement_sha256": request["expected_statement_sha256"],
        "toolchain": {},
        "sandbox": {},
        "changed_files": [],
        "axioms": [],
        "checks": [],
        "started_at": started,
        "finished_at": None,
        "logs_sha256": None,
        "detail": "not completed",
        "mechanical_only": True,
    }
    logs: list[str] = []
    workspace: Path | None = None
    try:
        if sys.platform != "linux" or resource is None:
            raise RunnerFailure("environment_failure", "host_preflight",
                                "runner supports Linux only; there is no unsandboxed fallback")
        repo = Path(args.repo_root).resolve(strict=True)
        if not repo.is_dir():
            raise RunnerFailure("environment_failure", "trusted_root", "repo-root is not a directory")
        _, runner_sha = inspect_trusted_root(repo, request)
        result["runner_sha256"] = runner_sha
        tree_sha, changes, _sources = inspect_candidate(repo, request)
        result["candidate_tree_sha"] = tree_sha
        result["changed_files"] = [f"{status}:{path}" for status, path in changes]
        bwrap = shutil.which("bwrap")
        if not bwrap:
            raise RunnerFailure("environment_failure", "sandbox",
                                "bubblewrap is required; refusing to run Lean without namespace isolation")
        bwrap_path = str(Path(bwrap).resolve(strict=True))
        bwrap_version = run_checked([bwrap_path, "--version"]).decode("utf-8", "replace").strip()
        bwrap_sha = sha256_bytes(Path(bwrap_path).read_bytes())
        package_cache, manifest_sha, package_pins = validate_package_cache(repo, request["base_commit"])
        elan, lean_version = toolchain_home(repo, args.elan_home, request["base_commit"])
        workspace = build_candidate_overlay(
            repo, request["base_commit"], request["candidate_commit"], changes, package_cache
        )
        laws = workspace / "laws"
        check_file = laws / ".marfagenez_statement_audit.lean"
        helper = (
            "import Lean\n"
            f"import {request['module']}\n"
            "open Lean Elab Command\n"
            "elab \"#marfagenez_audit_axioms \" id:ident : command => do\n"
            "  let targetInfo ← getConstInfo id.getId\n"
            "  match targetInfo with\n"
            "  | .thmInfo _ => pure ()\n"
            "  | _ => throwError \"target declaration must be a theorem\"\n"
            "  if (← getEnv).hasUnsafe (.const id.getId []) then\n"
            "    throwError \"target declaration is unsafe\"\n"
            "  let axioms ← liftCoreM <| Lean.collectAxioms id.getId\n"
            "  let rendered := String.intercalate \",\" ((axioms.map (fun name => name.toString)).toList)\n"
            "  logInfo m!\"MARFA_AXIOMS_BEGIN:{rendered}:MARFA_AXIOMS_END\"\n"
            f"#marfagenez_audit_axioms {request['declaration']}\n"
            f"example : ({request['expected_statement']}) := @{request['declaration']}\n"
        )
        check_file.write_text(helper, encoding="utf-8")
        # Source files and all project configuration are read-only in the sandbox.
        # Only the fresh project build directory and sandbox /tmp are writable.
        result["toolchain"] = {
            "lean": lean_version,
            "lean_toolchain_pin": str(git(repo, "show", f"{request['base_commit']}:laws/lean-toolchain")),
            "lake_manifest_sha256": manifest_sha,
            "mathlib_revision": package_pins.get("mathlib"),
            "package_revisions": package_pins,
        }
        result["sandbox"] = {
            "kind": "bubblewrap-required-user-pid-net-ipc-uts-isolation",
            "network": "unshared; explicit --unshare-net",
            "user_namespace": "required; explicit --unshare-user (no try/fallback)",
            "environment": "cleared; only HOME, ELAN_HOME, PATH, XDG_CACHE_HOME, LANG, LC_ALL, TZ, TMPDIR reintroduced",
            "bwrap_version": bwrap_version,
            "bwrap_binary_sha256": bwrap_sha,
            "root_mounts": "system-runtime + pinned-elan + read-only-laws + read-only-pinned-packages",
            "writable_mounts": "laws/.lake/build and sandbox /tmp only",
            "sandbox_tmpfs_limit_bytes": 1024 * 1024 * 1024,
            "limits": {
                "wall_timeout_seconds": args.timeout_seconds,
                "cpu_seconds": args.cpu_seconds,
                "memory_mib": args.memory_mib,
                "max_processes": 128,
            },
        }

        def run_check(name: str, command: list[str], timeout: int | None = None) -> tuple[int, str]:
            argv = bwrap_command(bwrap_path, elan, laws, package_cache, command)
            rc, output = run_in_sandbox(
                argv, timeout or args.timeout_seconds, args.memory_mib, args.cpu_seconds
            )
            logs.append(f"===== {name} (rc={rc}) =====\n{output}")
            result["checks"].append({"name": name, "rc": rc})
            return rc, output

        result["phase"] = "toolchain"
        rc, version_output = run_check("lean-version", ["lake", "env", "lean", "--version"], timeout=120)
        if rc != 0 or lean_version not in version_output:
            raise RunnerFailure("environment_failure", "toolchain",
                                f"pinned Lean version unavailable in sandbox: {version_output[-2000:]}")

        result["phase"] = "build"
        rc, output = run_check("lake-build-Medium", ["lake", "build"])
        if rc == 124:
            raise RunnerFailure("timeout", "build", "lake build exceeded wall timeout")
        if rc != 0:
            raise RunnerFailure("build_failure", "build", output[-4000:])
        rc, output = run_check("lake-build-Legacy", ["lake", "build", "Legacy"])
        if rc == 124:
            raise RunnerFailure("timeout", "build", "lake build Legacy exceeded wall timeout")
        if rc != 0:
            raise RunnerFailure("build_failure", "build", output[-4000:])

        result["phase"] = "statement_and_axioms"
        rc, output = run_check(
            "statement-identity-and-axioms",
            ["lake", "env", "lean", ".marfagenez_statement_audit.lean"],
            timeout=args.timeout_seconds,
        )
        if rc == 124:
            raise RunnerFailure("timeout", "statement_and_axioms",
                                "statement/axiom check exceeded wall timeout")
        if rc != 0:
            raise RunnerFailure("statement_drift", "statement_and_axioms",
                                "the exact statement check or trusted axiom inspection failed; inspect logs")
        axioms = parse_axioms(output)
        result["axioms"] = axioms
        unexpected = sorted(set(axioms) - ALLOWED_AXIOMS)
        if unexpected:
            raise RunnerFailure("axiom_policy_violation", "axiom_policy",
                                f"unapproved axioms in target dependency closure: {unexpected}")

        result["verdict"] = "mechanical_passed"
        result["phase"] = "complete"
        result["detail"] = (
            "Lean build, exact statement type check and axiom allowlist passed. "
            "This is not a registered validation/v1 and is not scientific or human acceptance."
        )
    except RunnerFailure as exc:
        result["verdict"] = exc.verdict
        result["phase"] = exc.phase
        result["detail"] = exc.detail
    except Exception as exc:  # fail closed; keep diagnostic in the report
        result["verdict"] = "environment_failure"
        result["phase"] = "unexpected_error"
        result["detail"] = f"{type(exc).__name__}: {exc}"
    finally:
        result["finished_at"] = utc_now()
        log_bytes = ("\n".join(logs)).encode("utf-8", "replace")
        result["logs_sha256"] = sha256_bytes(log_bytes)
        log_path = Path(args.out).with_suffix(".log")
        try:
            safe_write_new(log_path, log_bytes)
            result["logs_path"] = str(log_path)
        except RunnerFailure as exc:
            result["verdict"] = "environment_failure"
            result["phase"] = "artifact_write"
            result["detail"] = exc.detail
        if workspace is not None:
            shutil.rmtree(workspace, ignore_errors=True)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, help="trusted lean-validation-request/v1 JSON")
    parser.add_argument("--request-sha256", required=True,
                        help="external pin for the exact request file bytes")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--elan-home", default=None)
    parser.add_argument("--out", required=True, help="new result JSON path; parent directory must exist")
    parser.add_argument("--timeout-seconds", type=int, default=1800)
    parser.add_argument("--cpu-seconds", type=int, default=1200)
    parser.add_argument("--memory-mib", type=int, default=8192)
    args = parser.parse_args(argv)
    if not (60 <= args.timeout_seconds <= 7200 and
            60 <= args.cpu_seconds <= 7200 and
            1024 <= args.memory_mib <= 65536):
        parser.error("resource limits outside supported range")
    out = Path(args.out).absolute()
    if out == out.with_suffix(".log"):
        parser.error("--out must not use the .log suffix")
    try:
        request = validate_request(Path(args.request).absolute(), args.request_sha256)
    except RunnerFailure as exc:
        print(f"{exc.verdict}:{exc.phase}: {exc.detail}", file=sys.stderr)
        return 2
    result = run_request(args, request)
    report_bytes = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    try:
        safe_write_new(out, report_bytes)
    except RunnerFailure as exc:
        print(f"{exc.verdict}:{exc.phase}: {exc.detail}", file=sys.stderr)
        return 2
    print(json.dumps({
        "request_id": result["request_id"],
        "verdict": result["verdict"],
        "phase": result["phase"],
        "result": str(out),
        "logs_sha256": result["logs_sha256"],
        "profile_registered": False,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if result["verdict"] == "mechanical_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
