#!/usr/bin/env python3
"""tools/trust_check.py - CODE-2026-0008 (T-P0-4, trust_level). read-only claim-lint.

Fails (rc=1) if an output/claim references trusted reproduction
('trusted_reproduced' / 'two_independent_builds' / 'две сборки' / 'two independent builds')
while the record's trust_level is below 'two_independent_builds'.

trust_level in {manual, local_build, two_independent_builds, unknown}; historical -> manual/unknown.
Only rc=1 on inflation; rc=0 otherwise. read-only.

Inputs (any):
  python3 tools/trust_check.py RECORD.json ...        # validation/submission JSON records
  python3 tools/trust_check.py --text FILE ...        # lint output text for a trusted claim
  python3 tools/trust_check.py --db control.db        # read-only scan of sqlite 'validations'
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

LEVELS = {"manual", "local_build", "two_independent_builds", "unknown"}
TOP = "two_independent_builds"
CLAIM_RE = re.compile(
    r"trusted_reproduced|two_independent_builds|two independent builds|две сборки|два независимых|"
    r"двумя сборками|побайтово.*две|byte.?identical.*two builds",
    re.IGNORECASE,
)


def _claims_top(text: str) -> bool:
    return bool(CLAIM_RE.search(text or ""))


def _record_text(rec: dict) -> str:
    parts = [rec.get("text", ""), rec.get("output", ""), rec.get("claim", ""), rec.get("reason", ""), rec.get("summary", "")]
    # also any nested strings
    def walk(o):
        if isinstance(o, str):
            parts.append(o)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(rec)
    return "\n".join(str(p) for p in parts)


def check_record(rec: dict, where: str) -> list[tuple[str, str, str]]:
    issues = []
    level = rec.get("trust_level", "unknown")
    if level not in LEVELS:
        issues.append((where, f"trust_level={level!r}", f"must be one of {sorted(LEVELS)}"))
        level = "unknown"
    text = _record_text(rec)
    if _claims_top(text) and level != TOP:
        issues.append((where, f"references trusted reproduction but trust_level={level}", f"requires trust_level={TOP}"))
    return issues


def main(argv: list[str]) -> int:
    issues: list[tuple[str, str, str]] = []
    args = argv[1:]
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--db":
            i += 1
            db = args[i] if i < len(args) else ""
            try:
                con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
                con.row_factory = sqlite3.Row
                tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "validations" in tables:
                    cols = {r[1] for r in con.execute("PRAGMA table_info(validations)")}
                    for n, row in enumerate(con.execute("SELECT * FROM validations")):
                        rec = {k: row[k] for k in row.keys()}
                        issues += check_record(rec, f"validations[{n}]")
                con.close()
            except Exception as exc:
                issues.append((db, f"cannot read db read-only: {exc}", "provide readable sqlite db"))
        elif a == "--text":
            i += 1
            p = Path(args[i]) if i < len(args) else Path("")
            text = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
            if _claims_top(text):
                issues.append((str(p), "text references trusted reproduction", f"ensure matching trust_level={TOP} record"))
        else:
            p = Path(a)
            if p.is_file() and p.suffix == ".json":
                try:
                    rec = json.loads(p.read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    issues.append((a, f"not JSON: {exc}", "valid JSON")); rec = None
                if isinstance(rec, dict):
                    issues += check_record(rec, a)
                elif isinstance(rec, list):
                    for n, r in enumerate(rec):
                        if isinstance(r, dict):
                            issues += check_record(r, f"{a}[{n}]")
            elif p.is_file():
                text = p.read_text(encoding="utf-8", errors="replace")
                if _claims_top(text):
                    issues.append((a, "text references trusted reproduction", f"ensure matching trust_level={TOP} record"))
        i += 1

    if issues:
        print("TRUST_INFLATION")
        for where, said, want in issues:
            print(f"  {where} | {said} | {want}")
        return 1
    print("trust ok: no reference to trusted reproduction above recorded trust_level")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
