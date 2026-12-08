#!/usr/bin/env python3
"""checks/statement_lint.py - CODE-2026-0010 (T-P1-1). Close 'верное число по неверной причине'.

Compare a Lean theorem's STATEMENT with its intended contract. The existing cheap layer
(lean_refs, doc_numbers) misses compilable mutations that keep numbers + name but weaken
the statement. This lint extracts a canonical signature per theorem and reports it; it can
compare two versions to catch drift:

  * relation operators: <=/>=/</> (and ≤/≥/</>), i.e. <= -> < weakening;
  * number of hypotheses (arguments before ':' / (h : ...) binders);
  * quantifiers: counts of ∀ (forall) / ∃ (exists);
  * numbers appearing in the statement.

usage:
  python3 checks/statement_lint.py [laws-root]            # print signatures
  python3 checks/statement_lint.py --compare A.lean B.lean # rc=1 if signature differs
  python3 checks/statement_lint.py --selftest              # synthetic check, no tree
read-only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

THEOREM_RE = re.compile(
    r"\b(?:theorem|lemma)\s+([A-Za-z0-9_'.]+)([^:]*?):\s*(.*?)(?=\n\s*(?::=|by\b)|\n\n|\Z)",
    re.DOTALL | re.UNICODE,
)
REL_OPS = ["≤", "<=", "≥", ">=", "<", ">", "=", "≠", "!="]
NUM_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?", re.UNICODE)
BINDER_RE = re.compile(r"\(([^()]*:[^()]*)\)")
FORALL_RE = re.compile(r"∀|\bforall\b", re.UNICODE)
EXISTS_RE = re.compile(r"∃|\bexists\b", re.UNICODE)


def _norm_rels(stmt: str) -> list[str]:
    s = stmt.replace("<=", "≤").replace(">=", "≥").replace("!=", "≠").replace("=/=", "≠")
    ops = []
    i = 0
    for ch in s:
        if ch in ("≤", "≥", "<", ">", "=", "≠"):
            ops.append({"≤": "<=", "≥": ">="}.get(ch, ch))
    return sorted(ops)


def hypothesis_count(binder_str: str, stmt: str) -> int:
    # explicit binders like (h : ...) (a b : ...) before ':'
    n = 0
    for grp in BINDER_RE.findall(binder_str):
        if ":" in grp:
            left = grp.split(":", 1)[0].strip()
            n += max(1, len([x for x in re.split(r"\s+", left) if x and not x.startswith("(")]))
    return n


def signature(name: str, binder_str: str, stmt: str) -> dict:
    stmt_clean = stmt.strip()
    return {
        "name": name,
        "relations": _norm_rels(stmt_clean + " " + binder_str),
        "numbers": NUM_RE.findall(stmt_clean + " " + binder_str),
        "forall": len(FORALL_RE.findall(stmt_clean + " " + binder_str)),
        "exists": len(EXISTS_RE.findall(stmt_clean + " " + binder_str)),
        "hypotheses": hypothesis_count(binder_str, stmt_clean),
    }


def extract(lean_text: str) -> list[dict]:
    out = []
    for m in THEOREM_RE.finditer(lean_text):
        out.append(signature(m.group(1), m.group(2) or "", m.group(3) or ""))
    return out


def _key(s: dict) -> str:
    return json.dumps({k: s[k] for k in ("relations", "numbers", "forall", "exists", "hypotheses")}, sort_keys=True)


def selftest() -> int:
    base = "theorem foo (h : a <= b) : a + 1 <= b + 1 := by sorry"
    mut_rel = "theorem foo (h : a <= b) : a + 1 < b + 1 := by sorry"
    mut_hyp = "theorem foo (h : a <= b) (h2 : a >= 0) : a + 1 <= b + 1 := by sorry"
    mut_num = "theorem foo (h : a <= b) : a + 2 <= b + 1 := by sorry"
    ok = extract(base)[0]
    fails = 0
    for label, other in [("<=-><", mut_rel), ("+hypothesis", mut_hyp), ("number", mut_num)]:
        got = extract(other)[0]
        if _key(got) == _key(ok):
            print("SELFTEST FAIL not caught:", label); fails = 1
        else:
            print("SELFTEST OK caught:", label, _key(got))
    print("base sig:", json.dumps(ok, ensure_ascii=False))
    return fails


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--compare" in argv:
        i = argv.index("--compare")
        a = Path(argv[i + 1]).read_text(encoding="utf-8", errors="replace")
        b = Path(argv[i + 2]).read_text(encoding="utf-8", errors="replace")
        sa = {s["name"]: s for s in extract(a)}
        sb = {s["name"]: s for s in extract(b)}
        names = sorted(set(sa) | set(sb))
        drift = []
        for n in names:
            ka = _key(sa[n]) if n in sa else None
            kb = _key(sb[n]) if n in sb else None
            if ka != kb:
                drift.append((n, ka, kb))
        if drift:
            print("STATEMENT_LINT_DRIFT")
            for n, ka, kb in drift:
                print(f"  {n}\n    A: {ka}\n    B: {kb}")
            return 1
        print("statement ok: signatures identical")
        return 0
    roots = [a for a in argv[1:] if not a.startswith("--")] or [str(Path(__file__).resolve().parent.parent / "laws")]
    for r in roots:
        p = Path(r)
        files = (sorted(f for f in p.rglob("*.lean") if ".lake" not in f.parts)
                 if p.is_dir() else [p])
        for f in files:
            for s in extract(f.read_text(encoding="utf-8", errors="replace")):
                print(f"{f}: {json.dumps(s, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
