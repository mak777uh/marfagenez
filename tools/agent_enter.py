#!/usr/bin/env python3
"""Enter a task by compiling a pinned, read-only agent context."""
from __future__ import annotations

import argparse
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lab.agent_environment import (
    DEFAULT_DB,
    EnvironmentError,
    compile_context,
    render_text,
)


def _selftest() -> int:
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "lab" / "tests"),
        pattern="test_agent_environment.py",
        top_level_dir=str(ROOT),
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile the current claimed task into a pinned, read-only agent context."
    )
    parser.add_argument("--task", help="immutable task ID from the Control Plane")
    parser.add_argument("--agent", help="agent_id that owns the active lease")
    parser.add_argument("--db", type=Path, help="Control Plane DB (default: lab/state/control.db)")
    parser.add_argument("--format", choices=("json", "text"), default="json")
    parser.add_argument("--selftest", action="store_true", help="run focused offline tests")
    args = parser.parse_args(argv)

    if args.selftest:
        return _selftest()
    if not args.task or not args.agent:
        parser.error("--task and --agent are required unless --selftest is used")

    # The compiler, its Control Plane validator, and the task worktree must
    # come from the same checkout. A separate --root would let code imported
    # from one revision validate a different revision's task contract.
    root = ROOT.resolve()
    if args.db is None:
        db = root / DEFAULT_DB
    elif args.db.is_absolute():
        db = args.db
    else:
        db = root / args.db
    db = db.resolve()
    try:
        context = compile_context(root, db, args.task, args.agent)
    except EnvironmentError as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # defensive boundary: never print a false READY
        print(f"ERROR: context compilation failed: {exc}", file=sys.stderr)
        return 1

    if args.format == "text":
        print(render_text(context))
    else:
        print(json.dumps(context, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
