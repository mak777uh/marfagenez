#!/usr/bin/env python3
"""tools/lean_impact.py - dependency-aware incremental scope for laws/.

Why: tools/lean_changed.sh checks only files changed in git. If module A changes
and B imports A, B keeps its old .olean and a green check on A proves nothing
about B. This tool computes the reverse transitive closure over the *real*
import graph and only then chooses what to rebuild.

Modes:
  --run none     only print the impact set (default; safe)
  --run fast     type-check every affected module with the fixed LEAN_PATH recipe
  --run medium   lake build the affected modules (Lake rebuilds their deps)
  --run full     lake build Medium Legacy

Fail-closed: unresolved imports inside Medium.* / Legacy.* are an error, not a
silent skip. External imports (Mathlib, Std, ...) are recorded but not traversed.

Usage:
    python3 tools/lean_impact.py --changed laws/Medium/Threshold3.lean
    python3 tools/lean_impact.py --base origin/master --run none
    python3 tools/lean_impact.py --changed Medium/Threshold3 --run fast
    python3 tools/lean_impact.py --selftest
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LAWS = ROOT / "laws"
IMPORT_RE = re.compile(r"(?m)^[ \t]*import[ \t]+([^\n]+)")
INTERNAL_ROOTS = {"Medium", "Legacy"}


def module_of(path: Path) -> str:
    rel = path.relative_to(LAWS).with_suffix("")
    return ".".join(rel.parts)


def scan_graph(laws: Path = LAWS) -> tuple[dict[str, dict[str, Any]], list[str]]:
    graph: dict[str, dict[str, Any]] = {}
    files = sorted(p for p in laws.rglob("*.lean") if ".lake" not in p.parts)
    for path in files:
        module = module_of(path)
        text = path.read_text(encoding="utf-8", errors="replace")
        imports: list[str] = []
        for match in IMPORT_RE.finditer(text):
            imports.extend(token for token in match.group(1).split() if token)
        graph[module] = {"path": str(path.relative_to(ROOT)), "imports": imports, "importers": []}
    unresolved: list[str] = []
    for module, info in graph.items():
        for imported in info["imports"]:
            if imported in graph:
                graph[imported]["importers"].append(module)
            elif imported.split(".")[0] in INTERNAL_ROOTS:
                unresolved.append(f"{module}: import {imported} is not a laws/ module")
    for info in graph.values():
        info["importers"] = sorted(set(info["importers"]))
    return graph, sorted(set(unresolved))


def impact_closure(changed: set[str], graph: dict[str, dict[str, Any]]) -> set[str]:
    out = set(changed)
    stack = list(changed)
    while stack:
        module = stack.pop()
        for dependent in graph.get(module, {}).get("importers", []):
            if dependent not in out:
                out.add(dependent)
                stack.append(dependent)
    return out


def normalize_changed(values: list[str]) -> set[str]:
    out: set[str] = set()
    for value in values:
        name = value.replace("\\", "/").strip()
        if name.startswith("laws/"):
            name = name[len("laws/"):]
        if name.endswith(".lean"):
            name = name[:-5]
        out.add(name.replace("/", "."))
    return out


def git_changed(base: str) -> set[str]:
    out: set[str] = set()
    for argv in (["git", "diff", "--name-only", f"{base}...HEAD", "--", "laws"],
                 ["git", "status", "--porcelain", "--", "laws"]):
        proc = subprocess.run(argv, cwd=ROOT, text=True, encoding="utf-8", errors="replace",
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
        for line in proc.stdout.splitlines():
            if not line.strip():
                continue
            if line.startswith("R") or " -> " in line:
                line = line.split(" -> ")[-1]
            else:
                line = line[3:] if len(line) > 3 and line[2] == " " else line
            if line.startswith("laws/") and line.endswith(".lean"):
                out.add(module_of(ROOT / line))
    return out


def lean_path() -> str:
    packages = sorted(str(p) for p in (LAWS / ".lake" / "packages").glob("*/.lake/build/lib/lean"))
    parts = [str(LAWS / ".lake/build/lib/lean")] + packages
    return os.pathsep.join(parts)


def run_fast(modules: list[str], graph: dict[str, dict[str, Any]], timeout: int) -> list[dict[str, Any]]:
    env = dict(os.environ)
    env["LEAN_PATH"] = lean_path()
    results = []
    for module in modules:
        path = ROOT / graph[module]["path"]
        proc = subprocess.run(["/root/.elan/bin/lean", str(path)], cwd=LAWS, env=env, text=True,
                              encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout, check=False)
        results.append({"module": module, "returncode": proc.returncode,
                        "tail": "\n".join(proc.stdout.splitlines()[-5:])})
    return results


def lake_build(targets: list[str], timeout: int) -> dict[str, Any]:
    proc = subprocess.run(["lake", "build", *targets], cwd=LAWS, text=True, encoding="utf-8",
                          errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=timeout, check=False)
    return {"targets": targets, "returncode": proc.returncode,
            "tail": "\n".join(proc.stdout.splitlines()[-20:])}


def selftest() -> int:
    graph = {
        "C": {"imports": [], "importers": ["B"], "path": "laws/C.lean"},
        "B": {"imports": ["C"], "importers": ["A"], "path": "laws/B.lean"},
        "A": {"imports": ["B"], "importers": [], "path": "laws/A.lean"},
        "X": {"imports": ["Mathlib"], "importers": [], "path": "laws/X.lean"},
    }
    ok = impact_closure({"C"}, graph) == {"C", "B", "A"}
    ok = ok and impact_closure({"A"}, graph) == {"A"}
    ok = ok and normalize_changed(["laws/Medium/Threshold3.lean"]) == {"Medium.Threshold3"}
    print(f"selftest: {'OK' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--changed", nargs="*", default=None)
    parser.add_argument("--base", default="origin/master")
    parser.add_argument("--run", choices=["none", "fast", "medium", "full"], default="none")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()

    graph, unresolved = scan_graph()
    changed = normalize_changed(args.changed) if args.changed else git_changed(args.base)
    unknown = sorted(m for m in changed if m not in graph)
    changed = {m for m in changed if m in graph}
    affected = impact_closure(changed, graph)
    ordered = sorted(affected)

    if args.run == "fast":
        execution = run_fast(ordered, graph, args.timeout)
    elif args.run == "medium":
        execution = lake_build(ordered, args.timeout * max(1, len(ordered)))
    elif args.run == "full":
        execution = lake_build(["Medium", "Legacy"], args.timeout * 4)
    else:
        execution = None

    report = {
        "schema": "lean-impact/v1",
        "changed": sorted(changed),
        "unknown_changed": unknown,
        "unresolved_imports": unresolved,
        "affected": ordered,
        "affected_count": len(ordered),
        "run": args.run,
        "execution": execution,
        "ok": not unresolved and not unknown and (execution is None or execution.get("returncode") == 0),
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("=== lean_impact ===")
        print(f"  changed:   {len(changed)} {sorted(changed)}")
        print(f"  affected:  {len(ordered)} (reverse transitive closure)")
        for module in ordered:
            print(f"    - {module}")
        if unknown:
            print(f"  UNKNOWN:   {unknown}")
        if unresolved:
            print(f"  UNRESOLVED: {unresolved}")
        if execution:
            print(f"  run:       {args.run} rc={execution.get('returncode')}")
            print(execution.get("tail", ""))
        print(f"  ok:        {report['ok']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
