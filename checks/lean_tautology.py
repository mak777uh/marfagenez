#!/usr/bin/env python3
"""Reject narrow, syntactic Lean identity proofs; not a general theorem prover."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAWS = ROOT / "laws"
DECL_RE = re.compile(r"(?m)^\s*(?:(?:private|protected|noncomputable)\s+)*(?:theorem|lemma)\s+([A-Za-z_][A-Za-z0-9_']*)\b")
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_'.]*")

# Current master has removed the historical identity placeholders.
ALLOWLIST: set[tuple[str, str]] = set()


def strip_comments(source: str) -> str:
    """Remove Lean line and nested block comments, preserving line breaks."""
    out: list[str] = []
    i = 0
    depth = 0
    while i < len(source):
        if depth:
            if source.startswith("/-", i):
                depth += 1
                out.extend("  ")
                i += 2
            elif source.startswith("-/", i):
                depth -= 1
                out.extend("  ")
                i += 2
            else:
                out.append("\n" if source[i] == "\n" else " ")
                i += 1
            continue
        if source.startswith("/-", i):
            depth = 1
            out.extend("  ")
            i += 2
        elif source.startswith("--", i):
            while i < len(source) and source[i] != "\n":
                out.append(" ")
                i += 1
        else:
            out.append(source[i])
            i += 1
    return "".join(out)


def top_level_token(text: str, token: str) -> int | None:
    """Find token outside parentheses, braces and brackets."""
    paren = brace = bracket = 0
    i = 0
    while i < len(text):
        if paren == brace == bracket == 0 and text.startswith(token, i):
            return i
        ch = text[i]
        if ch == "(":
            paren += 1
        elif ch == ")":
            paren = max(0, paren - 1)
        elif ch == "{":
            brace += 1
        elif ch == "}":
            brace = max(0, brace - 1)
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket = max(0, bracket - 1)
        i += 1
    return None


def binder_hypotheses(parameters: str) -> dict[str, str]:
    """Read named hypotheses from ordinary explicit/implicit binder groups."""
    found: dict[str, str] = {}
    i = 0
    while i < len(parameters):
        opener = parameters[i]
        if opener not in "({":
            i += 1
            continue
        closer = ")" if opener == "(" else "}"
        depth = 1
        j = i + 1
        while j < len(parameters) and depth:
            if parameters[j] == opener:
                depth += 1
            elif parameters[j] == closer:
                depth -= 1
            j += 1
        if depth:
            break
        body = parameters[i + 1:j - 1].strip()
        if ":" in body:
            names, proposition = body.split(":", 1)
            proposition = re.sub(r"\s+", "", proposition)
            for name in names.split():
                if IDENT_RE.fullmatch(name):
                    found[name] = proposition
        i = j
    return found


def identity_aliases(source: str, path: str) -> list[tuple[str, str]]:
    source = strip_comments(source)
    matches = list(DECL_RE.finditer(source))
    findings: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        name = match.group(1)
        end = matches[index + 1].start() if index + 1 < len(matches) else len(source)
        tail = source[match.end():end]
        assign = top_level_token(tail, ":=")
        if assign is None:
            continue
        header = tail[:assign]
        colon = top_level_token(header, ":")
        if colon is None:
            continue
        result_type = re.sub(r"\s+", "", header[colon + 1:])
        body = tail[assign + 2:].strip()
        body_match = re.match(r"([A-Za-z_][A-Za-z0-9_']*)\b", body)
        if not body_match:
            continue
        # A bare identifier is the whole proof. Permit only the namespace end
        # after it, so a term that merely starts with the hypothesis is not flagged.
        remainder = body[body_match.end():].strip()
        if remainder and not re.fullmatch(r"end(?:\s+[A-Za-z_][A-Za-z0-9_.]*)?", remainder):
            continue
        hypothesis = body_match.group(1)
        if binder_hypotheses(header[:colon]).get(hypothesis) == result_type:
            findings.append((name, hypothesis))
    return findings


def scan(root: Path = LAWS) -> tuple[list[tuple[str, str, str]], set[tuple[str, str]]]:
    unexpected: list[tuple[str, str, str]] = []
    allowed_seen: set[tuple[str, str]] = set()
    for path in sorted(root.rglob("*.lean")):
        rel = path.relative_to(root).as_posix()
        # The audit covers the repository's own laws only. laws/.lake contains
        # the lake-linked Mathlib sources, whose own tests intentionally use
        # alias lemmas (e.g. MathlibTest/TacticCheckInstancesReassoc).
        if rel.startswith(".lake/"):
            continue
        for name, hypothesis in identity_aliases(path.read_text(encoding="utf-8"), rel):
            key = (rel, name)
            if key in ALLOWLIST:
                allowed_seen.add(key)
                print(f"ALLOW historical placeholder: {rel}:{name} := {hypothesis}")
            else:
                unexpected.append((rel, name, hypothesis))
    return unexpected, allowed_seen


def selftest() -> int:
    good = "theorem derived (h : P) : Q := h"
    bad = "theorem identity (h : P) : P := h"
    bad_multi = "theorem identity2 (x : Nat) (h : x = x) : x = x := h\nend Test"
    bad_private = "private theorem identity3 (h : R) : R := h\nend Test"
    with_comment = "/- theorem fake (h : P) : P := h -/\ntheorem real (h : P) : Q := h"
    detected = identity_aliases(good, "Good.lean") == []
    detected = detected and identity_aliases(bad, "Bad.lean") == [("identity", "h")]
    detected = detected and identity_aliases(bad_multi, "Bad.lean") == [("identity2", "h")]
    detected = detected and identity_aliases(bad_private, "Bad.lean") == [("identity3", "h")]
    detected = detected and identity_aliases(with_comment, "Good.lean") == []
    print(f"  {'ok' if detected else 'FAIL'} detects exact hypothesis-return aliases, including private declarations")
    return 0 if detected else 1


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        rc = selftest()
        print(f"selftest: {'ok' if rc == 0 else 'FAIL'}")
        return rc
    selftest_rc = selftest()
    if selftest_rc != 0:
        print("Lean identity-alias detector self-test failed")
        return selftest_rc
    unexpected, allowed_seen = scan()
    stale = sorted(ALLOWLIST - allowed_seen)
    for path, name, hypothesis in unexpected:
        print(f"FAIL identity theorem: {path}:{name} returns hypothesis {hypothesis}")
    for path, name in stale:
        print(f"FAIL stale tautology allowlist entry: {path}:{name}")
    if unexpected or stale:
        return 1
    print("Lean identity-alias audit: no unreviewed theorem restatements")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
