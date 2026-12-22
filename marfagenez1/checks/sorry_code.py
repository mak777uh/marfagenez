#!/usr/bin/env python3
"""checks/sorry_code.py - count sorry/admit only in Lean CODE, not comments.

CODE-2026-0002. rc=0 if clean; rc=1 if found, prints file:line.
Ignores:
  * line comments -- ...
  * block comments /- ... -/ (NESTED!);
  * string literals "..." (with escape handling).
Scans laws/**/*.lean. Usage: python3 checks/sorry_code.py [path ...] (default: laws).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# word sorry/admit, not part of a longer identifier and not glued to apostrophe (x', sorry')
TOKEN = re.compile(r"(?<![\w'])(sorry|admit)(?![\w'])", re.UNICODE)

CODE = "code"
BLOCK = "block"      # inside /- ... -/ (nested)
STRING = "string"    # inside "..."


def strip_comments_and_strings(text):
    """Return a copy with comments and string literals replaced by spaces.

    Newlines are preserved so line numbers do not shift. Char-level lexer.
    """
    out = []
    i, n = 0, len(text)
    state = CODE
    depth = 0  # nested block-comment depth
    while i < n:
        c = text[i]
        two = text[i:i + 2]
        if state == CODE:
            if two == "--":                      # line comment to end of line
                j = text.find(chr(10), i + 2)
                end = n if j < 0 else j
                out.append(" " * (end - i))
                i = end
                continue
            if two == "/-":                      # block comment (nestable)
                state = BLOCK
                depth = 1
                out.append("  ")
                i += 2
                continue
            if c == '"':                         # string literal
                state = STRING
                out.append(" ")
                i += 1
                continue
            out.append(c)
            i += 1
            continue
        if state == BLOCK:
            if c == chr(10):
                out.append(chr(10)); i += 1; continue
            if two == "/-":
                depth += 1; out.append("  "); i += 2; continue
            if two == "-/":
                depth -= 1; out.append("  "); i += 2
                if depth == 0:
                    state = CODE
                continue
            out.append(" "); i += 1; continue
        # state == STRING
        if c == chr(10):
            out.append(chr(10)); i += 1; continue
        if c == chr(92):                           # backslash escape: skip next char
            out.append("  "); i += 2; continue
        if c == '"':
            state = CODE; out.append(" "); i += 1; continue
        out.append(" "); i += 1; continue
    return "".join(out)


def find_in_file(path):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    cleaned = strip_comments_and_strings(text)
    hits = []
    for m in TOKEN.finditer(cleaned):
        line = cleaned.count(chr(10), 0, m.start()) + 1
        hits.append((str(path), line, m.group(1)))
    return hits


def collect_lean_files(roots):
    files = []
    for root in roots:
        p = Path(root)
        if p.is_file():
            if p.suffix == ".lean":
                files.append(p)
        elif p.is_dir():
            files.extend(sorted(f for f in p.rglob("*.lean")
                                 # 08.12: vendor-код пакетов (mathlib в laws/.lake/packages)
                                 # — не наши доказательства: его sorry не красит гейт.
                                 if ".lake" not in f.parts and "packages" not in f.parts))
    return files


def main(argv):
    roots = argv[1:] or ["laws"]
    hits = []
    for path in collect_lean_files(roots):
        hits.extend(find_in_file(path))
    for path, line, kw in hits:
        print(path + ":" + str(line))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
