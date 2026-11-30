#!/usr/bin/env python3
"""Optional local Lean enrichment for the P3 index (UNTRUSTED, manual invocation).

The exporter first checks out no code and never accepts candidate sources: it
requires the exact clean pinned commit, then asks the existing laws project to
build and emits `#check` / `#print axioms` reports for indexed declarations.
It is not a validator, sandbox or trusted proof service. Running Lake may execute
project build tooling; use an environment with no secrets and review first.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

try:
    from .cf_common import CFError, canonical_json, load_json, run_git, sha256_bytes, write_immutable
except ImportError:  # direct script invocation
    from cf_common import CFError, canonical_json, load_json, run_git, sha256_bytes, write_immutable

MAX_OUTPUT = 64 * 1024 * 1024
AXIOMS_RE = re.compile(r"\[([^\]]*)\]")


def _run(argv: list[str], cwd: Path, timeout: int, env: dict[str, str]) -> tuple[int, bytes]:
    proc = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, check=False)
    output = proc.stdout[:MAX_OUTPUT]
    if len(proc.stdout) > MAX_OUTPUT:
        raise CFError("Lean export output exceeded 64 MiB cap")
    return proc.returncode, output


def _safe_declaration(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*", name))


def export_index(repo: Path, index: dict[str, Any], timeout: int, do_build: bool) -> dict[str, Any]:
    if index.get("schema") != "lean-formula-index/v1":
        raise CFError("index must be lean-formula-index/v1")
    commit = index.get("base_commit")
    head = str(run_git(repo, "rev-parse", "HEAD"))
    if head != commit:
        raise CFError(f"working HEAD {head} does not match index base_commit {commit}")
    dirty = str(run_git(repo, "status", "--porcelain=v1", "--untracked-files=all"))
    if dirty:
        raise CFError("working tree must be clean before local Lean index export")
    laws = repo / "laws"
    if not (laws / "lakefile.toml").is_file() or not (laws / "lean-toolchain").is_file():
        raise CFError("pinned laws Lake project not found")

    env = {
        "HOME": os.environ.get("HOME", ""),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
        "NO_COLOR": "1",
        "LEAN_COLOR": "0",
    }
    env = {k: v for k, v in env.items() if v}
    build_verdict = "not_run"
    build_output_sha = None
    if do_build:
        code, output = _run(["lake", "build", "Medium", "Legacy"], laws, timeout, env)
        build_verdict = "local_untrusted_build_passed" if code == 0 else "local_untrusted_build_failed"
        build_output_sha = sha256_bytes(output)
        if code != 0:
            raise CFError(f"local Lean build failed (not scientific refutation); output_sha256={build_output_sha}")

    declarations = [x for x in index.get("declarations", []) if isinstance(x, dict) and x.get("kind") in {"theorem", "lemma"} and not x.get("private_source_declaration")]
    declarations.sort(key=lambda x: x["full_name"])
    if not declarations:
        raise CFError("index contains no public theorem/lemma declarations")
    commands = ["import Medium", "import Legacy", "set_option pp.universes true"]
    emitted: list[str] = []
    for item in declarations:
        name = item.get("full_name")
        if not isinstance(name, str) or not _safe_declaration(name):
            raise CFError(f"unsafe/invalid declaration name in index: {name!r}")
        emitted.append(name)
        commands.extend([
            f'#eval IO.println "MARFA_DECL_START|{name}"',
            f"#check @{name}",
            f'#eval IO.println "MARFA_AXIOMS_START|{name}"',
            f"#print axioms {name}",
            f'#eval IO.println "MARFA_DECL_END|{name}"',
        ])
    script = "\n".join(commands) + "\n"
    with tempfile.TemporaryDirectory(prefix="marfa-lean-index-") as td:
        helper = Path(td) / "IndexExport.lean"
        helper.write_text(script, encoding="utf-8")
        code, output = _run(["lake", "env", "lean", str(helper)], laws, timeout, env)
    output_text = output.decode("utf-8", "replace")
    if code != 0:
        raise CFError(f"Lean metadata export command failed (not scientific refutation); output_sha256={sha256_bytes(output)}")

    reports = []
    for name in emitted:
        start_marker = f"MARFA_DECL_START|{name}"
        axioms_marker = f"MARFA_AXIOMS_START|{name}"
        end_marker = f"MARFA_DECL_END|{name}"
        try:
            start = output_text.index(start_marker) + len(start_marker)
            mid = output_text.index(axioms_marker, start)
            end = output_text.index(end_marker, mid)
        except ValueError:
            reports.append({"declaration": name, "export_