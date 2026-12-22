#!/usr/bin/env python3
"""Compatibility wrapper for the canonical lab/cli/main.py enter command.

New agent instructions should use the existing lab CLI. This small alias
keeps already-issued handoffs working without creating a second entry system.
"""
from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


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
        description="Compatibility alias for python3 lab/cli/main.py enter."
    )
    parser.add_argument("--task")
    parser.add_argument("--agent")
    parser.add_argument("--db", type=Path)
    parser.add_argument("--workspace-root", type=Path)
    parser.add_argument("--format", choices=("json", "text"), default="json")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not args.agent:
        parser.error("--agent is required unless --selftest is used")
    if not args.task and args.agent != "main":
        parser.error("--task is required for every non-main worker")

    from lab.cli.main import main as lab_cli_main

    cli_args: list[str] = []
    if args.db is not None:
        cli_args.extend(["--db", str(args.db)])
    cli_args.extend(["enter", "--agent", args.agent])
    if args.task:
        cli_args.extend(["--task", args.task])
    if args.workspace_root is not None:
        cli_args.extend(["--workspace-root", str(args.workspace_root)])
    cli_args.extend(["--format", args.format])
    return lab_cli_main(cli_args)


if __name__ == "__main__":
    raise SystemExit(main())
