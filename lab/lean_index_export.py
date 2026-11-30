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
            reports.append({"declaration": name, "export_status": "marker_missing", "lean_type_report": None, "lean_type_report_sha256": None, "axioms": None, "axiom_report": None})
            continue
        type_report = output_text[start:mid].strip()
        axiom_report = output_text[mid + len(axioms_marker):end].strip()
        match = AXIOMS_RE.search(axiom_report)
        axioms = None
        if match:
            raw_items = match.group(1).strip()
            axioms = sorted({x.strip().strip("'") for x in raw_items.split(",") if x.strip()})
        reports.append({
            "declaration": name,
            "export_status": "exported" if type_report else "type_report_empty",
            "lean_type_report": type_report or None,
            "lean_type_report_sha256": sha256_bytes(" ".join(type_report.split()).encode("utf-8")) if type_report else None,
            "axioms": axioms,
            "axiom_report": axiom_report or None,
        })
    return {
        "schema": "lean-index-export/v1",
        "base_commit": commit,
        "index_sha256": sha256_bytes(canonical_json(index)),
        "toolchain": (laws / "lean-toolchain").read_text(encoding="utf-8").strip(),
        "lake_manifest_sha256": sha256_bytes((laws / "lake-manifest.json").read_bytes()),
        "build_verdict": build_verdict,
        "build_output_sha256": build_output_sha,
        "execution_status": "local_untrusted_not_validator",
        "reports": reports,
        "limitations": [
            "This was an ordinary local Lake/Lean invocation, not the P2 trusted sandbox or an independent verifier.",
            "A type report hash is a hash of Lean's pretty-printed #check output, not a canonical kernel expression hash.",
            "Axiom output is retained verbatim; parse failures remain null and must not be interpreted as an empty axiom set.",
            "The export does not establish semantic equivalence between the KG formula and the theorem; that link remains a steward-reviewed relation.",
            "No validation/v1 or Control Plane state is created.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--build", action="store_true", help="run local lake build Medium Legacy first; not a trusted gate")
    parser.add_argument("--run", action="store_true", help="explicitly authorize ordinary local Lake/Lean execution")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        if not args.run:
            raise CFError("refusing to execute Lean: pass --run after reviewing the untrusted local execution warning")
        repo = args.repo.resolve()
        index = load_json(args.index)
        report = export_index(repo, index, args.timeout, args.build)
        payload = canonical_json(report) + b"\n"
        out = args.output or repo / "lab/state/lean-index" / f"export-{report['base_commit'][:12]}.json"
        if not out.is_absolute():
            out = repo / out
        print(json.dumps({"schema": report["schema"], "declarations": len(report["reports"]), "axiom_reports_parsed": sum(x["axioms"] is not None for x in report["reports"]), "build_verdict": report["build_verdict"], "output": str(out)}, ensure_ascii=False, indent=2))
        if not args.dry_run:
            write_immutable(out, payload, repo)
        return 0
    except (CFError, OSError, ValueError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        print(f"lean_index_export: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
