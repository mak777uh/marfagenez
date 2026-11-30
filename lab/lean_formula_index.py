#!/usr/bin/env python3
"""P3: deterministic, explicitly non-trusted index of Lean declarations and KG formulas.

This indexer reads only blobs from a pinned Git commit. It does not run Lean or
claim theorem/type/axiom verification. A later trusted Lean exporter may fill
semantic fields; static source hashes are not normalized Lean statement hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    from .cf_common import (
        CFError, assert_full_git_sha, canonical_json, clean_text, load_json,
        pinned_blob, run_git, sha256_bytes, write_immutable,
    )
except ImportError:  # direct `python lab/lean_formula_index.py` invocation
    from cf_common import (
        CFError, assert_full_git_sha, canonical_json, clean_text, load_json,
        pinned_blob, run_git, sha256_bytes, write_immutable,
    )

DECL_RE = re.compile(
    r"(?m)^[ \t]*(?P<prefix>(?:(?:@[A-Za-z0-9_'.()\[\] ,]+)[ \t]*\n[ \t]*)*"
    r"(?:(?:private|protected|noncomputable|unsafe|partial|noncomputable|mutual)[ \t]+)*)"
    r"(?P<kind>theorem|lemma|def|abbrev|opaque|structure|inductive|class)[ \t]+"
    r"(?P<name>[A-Za-z_][A-Za-z0-9_'.]*)"
)
NAMESPACE_RE = re.compile(r"^[ \t]*namespace[ \t]+([A-Za-z_][A-Za-z0-9_'.]*)[ \t]*$", re.M)
END_RE = re.compile(r"^[ \t]*end(?:[ \t]+([A-Za-z_][A-Za-z0-9_'.]*))?[ \t]*(?:--.*)?$", re.M)
IMPORT_RE = re.compile(r"^[ \t]*import[ \t]+([^\n]+)", re.M)
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def mask_lean_comments_and_strings(source: str) -> str:
    """Replace nested comments and strings with spaces, preserving offsets/newlines."""
    out = list(source)
    i = 0
    n = len(source)
    comment_depth = 0
    in_string = False
    while i < n:
        if comment_depth:
            if source.startswith("/-", i):
                out[i] = out[i + 1] = " "
                comment_depth += 1
                i += 2
            elif source.startswith("-/", i):
                out[i] = out[i + 1] = " "
                comment_depth -= 1
                i += 2
            else:
                if source[i] != "\n":
                    out[i] = " "
                i += 1
            continue
        if in_string:
            if source[i] == "\\":
                if source[i] != "\n":
                    out[i] = " "
                if i + 1 < n:
                    if source[i + 1] != "\n":
                        out[i + 1] = " "
                    i += 2
                else:
                    i += 1
            elif source[i] == '"':
                out[i] = " "
                in_string = False
                i += 1
            else:
                if source[i] != "\n":
                    out[i] = " "
                i += 1
            continue
        if source.startswith("/-", i):
            out[i] = out[i + 1] = " "
            comment_depth = 1
            i += 2
        elif source.startswith("--", i):
            while i < n and source[i] != "\n":
                out[i] = " "
                i += 1
        elif source[i] == '"':
            out[i] = " "
            in_string = True
            i += 1
        else:
            i += 1
    if comment_depth:
        raise CFError("unterminated Lean block comment")
    if in_string:
        raise CFError("unterminated Lean string literal")
    return "".join(out)


def _namespace_for_offset(masked: str, offset: int) -> str:
    stack: list[str] = []
    for match in re.finditer(r"(?m)^[ \t]*(namespace[ \t]+([A-Za-z_][A-Za-z0-9_'.]*)|end(?:[ \t]+([A-Za-z_][A-Za-z0-9_'.]*))?)[ \t]*(?:--.*)?$", masked[:offset]):
        if match.group(2):
            item = match.group(2)
            current = ".".join(stack)
            if current and item.startswith(current + "."):
                stack.append(item[len(current) + 1:])
            else:
                stack.append(item)
        else:
            closing = match.group(3)
            if not stack:
                continue
            if not closing:
                stack.pop()
            else:
                names = [".".join(stack[:i + 1]) for i in range(len(stack))]
                if closing in names:
                    idx = names.index(closing)
                    stack = stack[:idx]
                elif closing == stack[-1]:
                    stack.pop()
    return ".".join(stack)


def _header_end(masked: str, start: int, next_start: int) -> tuple[int, bool]:
    """Return declaration header end at the first top-level ':=', if present."""
    segment = masked[start:next_start]
    depths = {"(": 0, "[": 0, "{": 0}
    for i, char in enumerate(segment):
        if char in depths:
            depths[char] += 1
        elif char == ")":
            depths["("] = max(0, depths["("] - 1)
        elif char == "]":
            depths["["] = max(0, depths["["] - 1)
        elif char == "}":
            depths["{"] = max(0, depths["{"] - 1)
        elif char == ":" and i + 1 < len(segment) and segment[i + 1] == "=" and not any(depths.values()):
            return start + i, True
    return next_start, False

