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


def parse_lean_declarations(path: str, source: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    try:
        text = source.decode("utf-8", "strict")
    except UnicodeDecodeError as exc:
        raise CFError(f"Lean source is not UTF-8: {path}") from exc
    masked = mask_lean_comments_and_strings(text)
    imports = sorted({m.group(1).strip().split()[0] for m in IMPORT_RE.finditer(masked)})
    matches = list(DECL_RE.finditer(masked))
    declarations: list[dict[str, Any]] = []
    for idx, match in enumerate(matches):
        start = match.start()
        stop = matches[idx + 1].start() if idx + 1 < len(matches) else len(masked)
        header_end, has_body = _header_end(masked, start, stop)
        raw_header = text[start:header_end].strip()
        if not raw_header:
            continue
        namespace = _namespace_for_offset(masked, start)
        raw_name = match.group("name")
        public_name = raw_name if raw_name.startswith("_root_.") else f"{namespace}.{raw_name}" if namespace else raw_name
        start_line = text.count("\n", 0, start) + 1
        private = bool(re.search(r"\bprivate\b", match.group("prefix")))
        # Lean mangles private declarations into implementation-scoped names.
        # Do not pretend the source spelling is the real exported declaration name.
        full_name = (
            f"_private_source.{sha256_bytes((path + ':' + str(start_line) + ':' + raw_name).encode('utf-8'))[:16]}.{raw_name}"
            if private else public_name
        )
        end_line = text.count("\n", 0, header_end) + 1
        declarations.append({
            "full_name": full_name,
            "kind": match.group("kind"),
            "module": path.removesuffix(".lean").replace("/", ".").removeprefix("laws."),
            "file": path,
            "line_start": start_line,
            "line_end": end_line,
            "private_source_declaration": private,
            "has_body": has_body,
            "statement_source": raw_header,
            "statement_source_sha256": sha256_bytes(" ".join(raw_header.split()).encode("utf-8")),
            # These fields intentionally remain unavailable until Lean itself exports them.
            "lean_statement_sha256": None,
            "axioms": None,
            "declaration_dependencies": None,
            "build_verdict": "not_run",
            "semantic_status": "static_source_only",
        })
    return declarations, imports


def parse_kg_nodes(raw: bytes) -> tuple[list[dict[str, Any]], str, list[dict[str, Any]]]:
    digest = sha256_bytes(raw)
    try:
        text = raw.decode("utf-8", "strict")
    except UnicodeDecodeError as exc:
        raise CFError("kg/nodes.jsonl is not UTF-8") from exc
    nodes: list[dict[str, Any]] = []
    graph_nodes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise CFError(f"kg/nodes.jsonl:{line_no}: invalid JSON: {exc}") from exc
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not isinstance(item.get("kind"), str):
            raise CFError(f"kg/nodes.jsonl:{line_no}: expected object with string id and kind")
        if item["id"] in seen:
            raise CFError(f"kg/nodes.jsonl:{line_no}: duplicate node id {item['id']}")
        seen.add(item["id"])
        data = item.get("data") if isinstance(item.get("data"), dict) else {}
        relations = item.get("relations") if isinstance(item.get("relations"), list) else []
        label = item.get("text") or item.get("label") or item.get("title") or item["id"]
        epistemic = item.get("epistemic")
        knowledge_status = item.get("knowledge_status") or data.get("knowledge_status")
        # Preserve the source epistemic label verbatim. Do not silently map
        # project-specific labels such as "established" into schema enums.
        if item["kind"] != "formula":
            graph_node = {
                "id": item["id"],
                "kind": item["kind"],
                "label": label,
                "text": item.get("text"),
                "status": item.get("status") or data.get("status"),
                "epistemic": epistemic if isinstance(epistemic, str) else None,
                "context": item.get("context") if isinstance(item.get("context"), dict) else {},
                "formal_statement": data.get("formal_statement"),
                "relations": relations,
                "evidence": item.get("evidence") if isinstance(item.get("evidence"), list) else [],
                "provenance": item.get("provenance") if isinstance(item.get("provenance"), str) else None,
                "references": data.get("references") if isinstance(data.get("references"), list) else [],
                "dependencies": data.get("dependencies") if isinstance(data.get("dependencies"), list) else [],
  