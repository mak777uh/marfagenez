#!/usr/bin/env python3
"""Compile/list Rust tests in both Lean FFI feature modes.

This is a target-selection contract check, not an execution of the FFI tests.
The Lean-backed tests are executed separately after the Lean toolchain is built.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "core"
FFI_PREFIX = "bridge::tests::"
BUILD_RS = CORE / "build.rs"


def list_tests(features: bool) -> tuple[int, str]:
    # This is a cfg/test-selection probe, not a performance or release-build
    # test. The actual Lean FFI suite runs separately in release mode. Using
    # --release here triggers the crate's LTO profile twice just to list names,
    # adding several minutes to the full gate without improving this check.
    command = [
        "cargo", "test", "--no-default-features", "--lib",
    ]
    if features:
        command += ["--features", "lean-ffi"]
    command += ["--", "--list"]
    env = os.environ.copy()
    if features:
        # The real FFI target is a gate: a stub must not satisfy it.
        env["MARFA_LEAN_STRICT"] = "1"
    result = subprocess.run(
        command, cwd=CORE, env=env, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, check=False,
    )
    return result.returncode, result.stdout


def names(output: str) -> set[str]:
    return {
        match.group(1)
        for line in output.splitlines()
        if (match := re.match(r"^([A-Za-z0-9_:]+): test$", line.strip()))
    }


def main() -> int:
    build_script = BUILD_RS.read_text(encoding="utf-8")
    for watched in ("MARFA_LEAN_STRICT", "PATH", "HOME"):
        marker = f"cargo:rerun-if-env-changed={watched}"
        if marker not in build_script:
            print(f"FAIL: build.rs does not watch {watched}; cached stub selection may survive an environment change")
            return 1

    code, output = list_tests(features=False)
    if code:
        print("FAIL: no-default-features targets did not compile/list")
        print(output[-8000:])
        return 1
    default_names = names(output)
    unexpected = sorted(n for n in default_names if n.startswith(FFI_PREFIX))
    if unexpected:
        print("FAIL: parallel/default mode contains Lean FFI tests:", unexpected)
        return 1
    print("OK: default mode excludes bridge::tests::*")

    code, output = list_tests(features=True)
    if code:
        print("FAIL: lean-ffi targets did not compile/list")
        print(output[-8000:])
        return 1
    ffi_names = sorted(n for n in names(output) if n.startswith(FFI_PREFIX))
    if not ffi_names:
        print("FAIL: lean-ffi mode contains no bridge::tests::* tests")
        return 1
    print(f"OK: lean-ffi mode includes {len(ffi_names)} bridge tests")
    return 0


if __name__ == "__main__":
    sys.exit(main())
