#!/usr/bin/env python3
"""tools/lean_baseline.py - reproduce the Lean baseline and reconcile the link registry.

Read-only snapshot for the Lean Research Integration plan (Phase 0):
- git commit, dirty files, toolchain, declaration/sorry/axiom counts;
- KG node/edge counts;
- distribution of lab/lean-formula-links.json;
- exact reconciliation of the 308 audit records against the current registry
  (83 links + 188 adjacent + 41 weaker = 312).

Writes one JSON artifact under lab/state/lean-baseline/ and prints a summary.
It never edits laws/, kg/ or the link registry.

Usage:
    python3 tools/lean_baseline.py
    python3 tools/lean_baseline.py --output lab/state/lean-baseline/x.json
    python3 tools/lean_baseline.py --selftest
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LAWS = ROOT / "laws"
LINKS = ROOT / "lab" / "lean-formula-links.json"
AUDIT = ROOT / "lab" / "lean-link-audit.json"
NODES = ROOT / "kg" / "nodes.jsonl"
META = ROOT / "kg" / "meta.json"
MANIFEST = ROOT / "laws" / "lake-manifest.json"

DECL_RE = re.compile(
    r"(?m)^[ \t]*(?:noncomputable[ \t]+)?"
    r"(theorem|lemma|def|abbrev|opaque|structure|inductive|class)[ \t]+"
    r"([A-Za-z_][A-Za-z0-9_'.]*)"
)
AXIOM_RE = re.compile(r"(?m)^[ \t]*axiom[ \t]+([A-Za-z_][A-Za-z0-9_'.]*)")
IMPORT_RE = re.compile(r"(?m)^[ \t]*import[ \t]+([^\n]+)")

# audit verdict -> section that should carry the record in the current registry
VERDICT_SECTION = {
    "СОВПАДАЕТ": "links",
    "ДРУГАЯ_МОДЕЛЬ": "adjacent",
    "СЛАБЕЕ": "weaker",
}


def sh(argv: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            argv, cwd=ROOT, text=True, encoding="utf-8", errors="replace",
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, check=False,
        )
        return proc.returncode, proc.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def mask_lean(text: str) -> str:
    """Blank nested comments and string literals, preserving offsets/newlines."""
    out = list(text)
    i, n, depth, string = 0, len(text), 0, False
    while i < n:
        if depth:
            if text.startswith("/-", i):
                out[i] = out[i + 1] = " "; depth += 1; i += 2
            elif text.startswith("-/", i):
                out[i] = out[i + 1] = " "; depth -= 1; i += 2
            else:
                if text[i] != "\n": out[i] = " "
                i += 1
            continue
        if string:
            if text[i] == "\\":
                if text[i] != "\n": out[i] = " "
                if i + 1 < n and text[i + 1] != "\n": out[i + 1] = " "
                i += 2
            elif text[i] == '"':
                out[i] = " "; string = False; i += 1
            else:
                if text[i] != "\n": out[i] = " "
                i += 1
            continue
        if text.startswith("/-", i):
            out[i] = out[i + 1] = " "; depth = 1; i += 2
        elif text.startswith("--", i):
            while i < n and text[i] != "\n":
                out[i] = " "; i += 1
        elif text[i] == '"':
            out[i] = " "; string = True; i += 1
        else:
            i += 1
    if depth or string:
        raise ValueError("unterminated Lean comment or string literal")
    return "".join(out)


def law_files() -> list[Path]:
    roots = [LAWS / "Medium", LAWS / "Legacy"]
    files = [p for r in roots if r.is_dir() for p in r.rglob("*.lean")]
    files += sorted(LAWS.glob("*.lean"))
    return sorted(p for p in files if ".lake" not in p.parts)


def declaration_stats(files: list[Path]) -> dict[str, Any]:
    kinds: dict[str, int] = {}
    names: list[str] = []
    sorry = admit = 0
    axioms: list[str] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        masked = mask_lean(text)
        for kind, name in DECL_RE.findall(masked):
            kinds[kind] = kinds.get(kind, 0) + 1
            names.append(name)
        sorry += len(re.findall(r"\bsorry\b", masked))
        admit += len(re.findall(r"\badmit\b", masked))
        axioms.extend(AXIOM_RE.findall(masked))
    return {
        "declarations": len(names),
        "by_kind": dict(sorted(kinds.items())),
        "theorems_and_lemmas": kinds.get("theorem", 0) + kinds.get("lemma", 0),
        "sorry_live": sorry,
        "admit_live": admit,
        "axiom_declarations": len(axioms),
        "axiom_names": sorted(axioms),
    }


def link_key(entry: dict[str, Any]) -> tuple[str, str]:
    formula = entry.get("formula") or entry.get("formula_id") or ""
    decl = entry.get("decl") or entry.get("declaration") or ""
    return str(formula), str(decl)


def link_stats(registry: dict[str, Any]) -> dict[str, Any]:
    sections = {s: registry.get(s, []) or [] for s in ("links", "adjacent", "weaker")}
    review: dict[str, int] = {}
    relation: dict[str, int] = {}
    for records in sections.values():
        for entry in records:
            review[str(entry.get("review_status"))] = review.get(str(entry.get("review_status")), 0) + 1
            relation[str(entry.get("relation"))] = relation.get(str(entry.get("relation")), 0) + 1
    return {
        "schema": registry.get("schema"),
        "total": sum(len(v) for v in sections.values()),
        "by_section": {k: len(v) for k, v in sections.items()},
        "by_review_status": dict(sorted(review.items())),
        "by_relation": dict(sorted(relation.items())),
    }


def reconcile(audit: dict[str, Any], registry: dict[str, Any]) -> dict[str, Any]:
    """Explain every audit record and every current record, record by record."""
    audit_entries = audit.get("links") or []
    current: dict[tuple[str, str], list[str]] = {}
    for section in ("links", "adjacent", "weaker"):
        for entry in registry.get(section, []) or []:
            current.setdefault(link_key(entry), []).append(section)

    audit_map: dict[tuple[str, str], dict[str, Any]] = {}
    duplicated_audit: list[list[str]] = []
    for entry in audit_entries:
        key = link_key(entry)
        if key in audit_map:
            duplicated_audit.append(list(key))
        audit_map[key] = entry

    missing = sorted(k for k in audit_map if k not in current)
    extra = sorted(k for k in current if k not in audit_map)
    duplicates = sorted((k, v) for k, v in current.items() if len(v) > 1)

    mismatches: list[dict[str, Any]] = []
    stronger_without_section: list[dict[str, Any]] = []
    for key, entry in audit_map.items():
        sections = current.get(key)
        if not sections:
            continue
        verdict = str(entry.get("verdict") or "")
        expected = VERDICT_SECTION.get(verdict)
        if verdict == "СИЛЬНЕЕ":
            stronger_without_section.append({"formula": key[0], "declaration": key[1], "sections": sections})
        elif expected is not None and expected not in sections:
            mismatches.append({
                "formula": key[0], "declaration": key[1], "verdict": verdict,
                "expected_section": expected, "actual_sections": sections,
            })

    current_total = sum(len(v) for v in current.values())
    return {
        "audit_total": len(audit_entries),
        "audit_unique": len(audit_map),
        "audit_duplicates": duplicated_audit,
        "registry_total": current_total,
        "registry_unique": len(current),
        "matched": len(audit_map) - len(missing),
        "missing_from_registry": [list(k) for k in missing],
        "added_after_audit": [list(k) for k in extra],
        "duplicate_in_registry": [{"key": list(k), "sections": v} for k, v in duplicates],
        "verdict_section_mismatches": mismatches,
        "stronger_without_dedicated_section": stronger_without_section,
        "explanation": (
            f"audit {len(audit_entries)} + added {len(extra)} = registry {current_total}; "
            f"missing {len(missing)}, duplicated {len(duplicates)}, "
            f"verdict/section mismatches {len(mismatches)}"
        ),
        "ok": not missing and not duplicates and not mismatches and not duplicated_audit,
    }


def kg_counts() -> dict[str, Any]:
    counts: dict[str, Any] = {"nodes": 0, "by_kind": {}, "by_epistemic": {}}
    if NODES.exists():
        for line in NODES.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            node = json.loads(line)
            counts["nodes"] += 1
            counts["by_kind"][node.get("kind", "?")] = counts["by_kind"].get(node.get("kind", "?"), 0) + 1
            counts["by_epistemic"][node.get("epistemic", "?")] = counts["by_epistemic"].get(node.get("epistemic", "?"), 0) + 1
    if META.exists():
        meta = read_json(META)
        counts["meta_counts"] = meta.get("counts", {})
        counts["meta_built_at"] = meta.get("built_at")
    return counts


def toolchain() -> dict[str, Any]:
    lean = "unknown"
    toolchain_file = LAWS / "lean-toolchain"
    if toolchain_file.exists():
        lean = toolchain_file.read_text(encoding="utf-8").strip()
    rc, out = sh(["/root/.elan/bin/lean", "--version"], timeout=30)
    runtime = out if rc == 0 else None
    mathlib = None
    if MANIFEST.exists():
        try:
            for package in read_json(MANIFEST).get("packages", []):
                if package.get("name") == "mathlib":
                    mathlib = package.get("rev")
                    break
        except (ValueError, OSError):
            pass
    return {"lean_toolchain": lean, "lean_runtime_version": runtime, "mathlib_revision": mathlib}


def build_snapshot() -> dict[str, Any]:
    rc, head = sh(["git", "rev-parse", "HEAD"])
    rc2, branch = sh(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    rc3, dirty = sh(["git", "status", "--porcelain"])
    files = law_files()
    registry = read_json(LINKS) if LINKS.exists() else {}
    audit = read_json(AUDIT) if AUDIT.exists() else {}
    snapshot = {
        "schema": "lean-baseline/v1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git": {
            "head": head if rc == 0 else None,
            "branch": branch if rc2 == 0 else None,
            "dirty_files": [line for line in dirty.splitlines() if line.strip()],
        },
        "toolchain": toolchain(),
        "laws": {
            "source_files": len(files),
            **declaration_stats(files),
        },
        "kg": kg_counts(),
        "links": link_stats(registry),
        "reconciliation": reconcile(audit, registry),
    }
    payload = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    snapshot["artifact_sha256"] = hashlib.sha256(payload).hexdigest()
    return snapshot


def selftest() -> int:
    audit = {"links": [
        {"formula": "F-1", "decl": "D1", "verdict": "СОВПАДАЕТ"},
        {"formula": "F-2", "decl": "D2", "verdict": "ДРУГАЯ_МОДЕЛЬ"},
        {"formula": "F-3", "decl": "D3", "verdict": "СЛАБЕЕ"},
    ]}
    registry = {
        "links": [{"formula_id": "F-1", "declaration": "D1"}, {"formula_id": "F-9", "declaration": "D9"}],
        "adjacent": [{"formula_id": "F-2", "declaration": "D2"}],
        "weaker": [{"formula_id": "F-3", "declaration": "D3"}],
    }
    got = reconcile(audit, registry)
    ok = (
        got["audit_total"] == 3 and got["registry_total"] == 4 and got["matched"] == 3
        and got["added_after_audit"] == [["F-9", "D9"]]
        and got["missing_from_registry"] == [] and got["ok"]
    )
    bad = {
        "links": [{"formula_id": "F-1", "declaration": "D1"}],
        "adjacent": [{"formula_id": "F-2", "declaration": "D2"}],
        "weaker": [],
    }
    bad_audit = {"links": [{"formula": "F-3", "decl": "D3", "verdict": "СЛАБЕЕ"}]}
    bad_got = reconcile(bad_audit, bad)
    ok = ok and not bad_got["ok"] and bad_got["missing_from_registry"] == [["F-3", "D3"]]
    print(f"selftest: {'OK' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=None)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()

    snapshot = build_snapshot()
    if args.output:
        out = Path(args.output)
        if not out.is_absolute():
            out = ROOT / out
    else:
        short = (snapshot["git"]["head"] or "nogit")[:12]
        out = ROOT / "lab" / "state" / "lean-baseline" / f"baseline-{short}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8")

    laws = snapshot["laws"]
    rec = snapshot["reconciliation"]
    print("=== lean_baseline ===")
    print(f"  commit:      {snapshot['git']['head']} ({snapshot['git']['branch']})")
    print(f"  dirty:       {len(snapshot['git']['dirty_files'])} files")
    print(f"  source:      {laws['source_files']} Lean files, {laws['declarations']} declarations")
    print(f"  theorems:    {laws['theorems_and_lemmas']}, sorry={laws['sorry_live']}, admit={laws['admit_live']}")
    print(f"  kg:          {snapshot['kg']['nodes']} nodes")
    print(f"  links:       {snapshot['links']['by_section']} total={snapshot['links']['total']}")
    print(f"  review:      {snapshot['links']['by_review_status']}")
    print(f"  reconcile:   {rec['explanation']}")
    print(f"  ok:          {rec['ok']}")
    if rec["added_after_audit"]:
        print(f"  added:       {rec['added_after_audit']}")
    if rec["stronger_without_dedicated_section"]:
        print(f"  stronger:    {rec['stronger_without_dedicated_section']}")
    print(f"  output:      {out}")
    return 0 if rec["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
