#!/usr/bin/env python3
"""checks/lean_graph.py - semantic validator for the formula <-> Lean registry.

This is deliberately NOT wired into run.sh yet. It validates the *meaning* of the
relation, not just that a Lean file exists:

  E001 index schema
  E002 duplicate declaration
  E003 link -> missing declaration
  E004 link -> missing formula node
  E005 relation not allowed in its section
  E006 section/relation mismatch
  E007 same (formula, declaration) in two sections
  E008 missing provenance (review_status / assumptions)
  E009 auto-generated link promoted to accepted
  E010 index commit differs from the expected --commit
  E011 stale source hash
  E012 unknown section
  E013 unknown review status

  W001 formalizes but unreviewed (error under --strict)
  W002 lean_declaration is not a registered KG kind yet
  W003 index base_commit is not current HEAD
  W004 audit verdict "stronger" filed under adjacent (no dedicated section)

Exit 1 on errors (or warnings under --strict), 0 otherwise.

Usage:
    python3 checks/lean_graph.py
    python3 checks/lean_graph.py --ensure-index     # гейт: пересобрать индекс под HEAD
    python3 checks/lean_graph.py --index <index.json> --json
    python3 checks/lean_graph.py --strict
    python3 checks/lean_graph.py --selftest
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INDEX_DIR = ROOT / "lab" / "state" / "lean-index"
LINKS = ROOT / "lab" / "lean-formula-links.json"
NODES = ROOT / "kg" / "nodes.jsonl"
KG_PY = ROOT / "kg" / "kg.py"

SECTION_RELATIONS = {
    "links": {"formalizes", "proves_under_assumptions", "implements"},
    "adjacent": {"adjacent_model"},
    "weaker": {"weaker_case"},
}
REVIEW_STATUSES = {"unreviewed", "main_accepted", "steward_reviewed", "accepted", "rejected",
                    "weaker", "broken", "revoked"}  # weaker/broken/revoked — вердикты LINK-REVIEW (08.12)
AUTO_VALUES = {"auto", "automatic", "generated", "fuzzy", "heuristic"}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def latest_index() -> Path:
    """Newest artifact, preferring one pinned to HEAD (a stale index gives false E003)."""
    candidates = sorted(INDEX_DIR.glob("index-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        raise SystemExit("no lean index artifact; run lab/lean_formula_index.py first")
    head = current_head()
    if head:
        for path in candidates:
            try:
                if json.loads(path.read_text(encoding="utf-8")).get("base_commit") == head:
                    return path
            except (OSError, ValueError):
                continue
    return candidates[0]


def index_for_head(head: str) -> Path | None:
    """Индекс, приколотый ровно к HEAD, если он уже построен."""
    for path in INDEX_DIR.glob("index-*.json"):
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("base_commit") == head:
                return path
        except (OSError, ValueError):
            continue
    return None


def ensure_index() -> tuple[Path | None, str | None]:
    """Построить индекс для HEAD, если артефакта под этот коммит ещё нет.

    Зачем: `lab/state/lean-index/` не коммитится, поэтому артефакт живёт только
    на машине, где его построили. До 14.12 никто не требовал свежести, и весь
    Lean-контур (реестр 343 связи, 805 деклараций) с 02.12 оценивался по индексу
    двухнедельной давности — молча. Пересборка стоит ~1.3 с, поэтому гейт её
    делает сам, а `--commit HEAD` (E010) превращает устаревший индекс в КРАСНОЕ,
    а не в предупреждение W003.
    """
    head = current_head()
    if not head:
        return None, "cannot resolve HEAD"
    existing = index_for_head(head)
    if existing:
        return existing, None
    proc = subprocess.run([sys.executable, str(ROOT / "lab" / "lean_formula_index.py")],
                          cwd=ROOT, text=True, encoding="utf-8", stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, check=False)
    if proc.returncode != 0:
        return None, (proc.stdout or "").strip()[-400:]
    return index_for_head(head), None


def load_formulas(path: Path) -> set[str]:
    out: set[str] = set()
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            node = json.loads(line)
            if node.get("kind") == "formula":
                out.add(str(node.get("id")))
    return out


def registered_kinds() -> set[str]:
    if not KG_PY.exists():
        return set()
    text = KG_PY.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"^KINDS\s*=\s*\{([^}]*)\}", text, re.MULTILINE)
    if not match:
        return set()
    return set(re.findall(r'"([^"]+)"', match.group(1)))


def current_head() -> str | None:
    proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                          encoding="utf-8", stdout=subprocess.PIPE, check=False)
    return proc.stdout.strip() or None


def validate(index: dict[str, Any], registry: dict[str, Any], formulas: set[str],
             kinds: set[str], expected_commit: str | None, head: str | None,
             strict: bool) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    def err(code: str, detail: str) -> None:
        errors.append({"code": code, "detail": detail})

    def warn(code: str, detail: str) -> None:
        warnings.append({"code": code, "detail": detail})

    if index.get("schema") != "lean-formula-index/v1":
        err("E001", f"index schema is {index.get('schema')!r}")

    declarations: dict[str, Any] = {}
    for decl in index.get("declarations") or []:
        name = decl.get("full_name")
        if not name:
            err("E002", f"declaration without full_name: {str(decl)[:100]}")
        elif name in declarations:
            err("E002", f"duplicate declaration {name}")
        else:
            declarations[name] = decl

    for section in ("links", "adjacent", "weaker"):
        records = registry.get(section) or []
        if not isinstance(records, list):
            err("E012", f"section {section} is not a list")
            continue
        for entry in records:
            formula = str(entry.get("formula_id") or "")
            declaration = str(entry.get("declaration") or "")
            relation = str(entry.get("relation") or "")
            status = str(entry.get("review_status") or "")
            if declaration not in declarations:
                err("E003", f"{section}: {declaration} -> {formula} (declaration not in index)")
            if formula and formulas and formula not in formulas:
                err("E004", f"{section}: {declaration} -> {formula} (no KG formula node)")
            allowed = SECTION_RELATIONS.get(section, set())
            if relation not in allowed:
                err("E006", f"{section}: relation={relation!r} not in {sorted(allowed)} ({declaration})")
            if status and status not in REVIEW_STATUSES:
                err("E013", f"{section}: review_status={status!r} ({declaration})")
            if not status:
                err("E008", f"{section}: missing review_status ({declaration} -> {formula})")
            if not isinstance(entry.get("assumptions"), list):
                err("E008", f"{section}: assumptions must be a list ({declaration})")
            origin = str(entry.get("origin") or entry.get("source") or "").lower()
            if origin in AUTO_VALUES and status in {"accepted", "main_accepted", "steward_reviewed"}:
                err("E009", f"auto-generated link promoted to {status} ({declaration})")
            stale_hash = entry.get("signature_hash")
            if stale_hash:
                current = (declarations.get(declaration) or {}).get("statement_source_sha256")
                if current and stale_hash != current:
                    err("E011", f"stale signature hash ({declaration})")
            if section == "links" and relation == "formalizes" and status == "unreviewed":
                if strict:
                    err("W001", f"formalizes is unreviewed ({declaration} -> {formula})")
                else:
                    warn("W001", f"formalizes is unreviewed ({declaration} -> {formula})")

    seen: dict[tuple[str, str], list[str]] = {}
    for section in ("links", "adjacent", "weaker"):
        for entry in registry.get(section) or []:
            key = (str(entry.get("formula_id") or ""), str(entry.get("declaration") or ""))
            seen.setdefault(key, []).append(section)
    for key, sections in seen.items():
        if len(sections) > 1:
            err("E007", f"{key} appears in {sections}")

    if "lean_declaration" not in kinds:
        warn("W002", "KINDS in kg/kg.py has no lean_declaration (integration pending)")
    if expected_commit and index.get("base_commit") != expected_commit:
        err("E010", f"index base_commit {index.get('base_commit')} != expected {expected_commit}")
    if head and index.get("base_commit") and index.get("base_commit") != head:
        warn("W003", f"index commit {str(index.get('base_commit'))[:12]} != HEAD {head[:12]}")

    return {
        "schema": "lean-graph-report/v1",
        "ok": not errors,
        "strict": strict,
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "declarations": len(declarations),
            "formulas": len(formulas),
            "registry": sum(len(registry.get(s) or []) for s in ("links", "adjacent", "weaker")),
        },
    }


def selftest() -> int:
    def decl(name: str, h: str = "a" * 64) -> dict[str, Any]:
        return {"full_name": name, "statement_source_sha256": h}

    index = {"schema": "lean-formula-index/v1", "base_commit": "a" * 40,
             "declarations": [decl("Medium.ok"), decl("Medium.ok")]}
    registry = {
        "links": [
            {"formula_id": "F-1", "declaration": "Medium.missing", "relation": "formalizes",
             "assumptions": [], "review_status": "unreviewed", "review_note": "x"},
            {"formula_id": "F-404", "declaration": "Medium.ok", "relation": "adjacent_model",
             "assumptions": [], "review_status": "unreviewed", "review_note": "x"},
            {"formula_id": "F-1", "declaration": "Medium.ok", "relation": "formalizes",
             "assumptions": [], "review_status": "accepted", "review_note": "x", "origin": "auto"},
            {"formula_id": "F-1", "declaration": "Medium.ok", "relation": "formalizes",
             "assumptions": [], "review_status": "accepted", "review_note": "x",
             "signature_hash": "b" * 64},
        ],
        "adjacent": [{"formula_id": "F-1", "declaration": "Medium.ok", "relation": "adjacent_model",
                      "assumptions": [], "review_status": "unreviewed", "review_note": "x"}],
        "weaker": [{"formula_id": "F-1", "declaration": "Medium.ok", "relation": "weaker_case",
                    "assumptions": [], "review_status": "bogus", "review_note": "x"}],
    }
    report = validate(index, registry, {"F-1"}, {"formula"}, "c" * 40, "a" * 40, strict=True)
    codes = {e["code"] for e in report["errors"]}
    expected = {"E002", "E003", "E004", "E006", "E009", "E010", "E011", "E007", "E013", "W001"}
    ok = expected <= codes
    # Q-149/C1 (Option B; precedent F-033, 14.12): relation `derived` must NOT be
    # accepted in section links — E006 stays red for it — while the reclassification
    # target `proves_under_assumptions` must be accepted (no E006).
    def relation_error_codes(relation: str) -> set[str]:
        reg = {"links": [{"formula_id": "F-1", "declaration": "Medium.ok",
                          "relation": relation, "assumptions": [],
                          "review_status": "main_accepted", "review_note": "x"}]}
        rep = validate(index, reg, {"F-1"}, {"formula"}, None, None, strict=False)
        return {e["code"] for e in rep["errors"]}
    if "E006" not in relation_error_codes("derived"):
        ok = False
    if "E006" in relation_error_codes("proves_under_assumptions"):
        ok = False
    if "derived" in SECTION_RELATIONS["links"]:
        ok = False
    if "W002" not in {w["code"] for w in report["warnings"]}:
        ok = False
    print(f"selftest: {'OK' if ok else 'FAIL'} codes={sorted(codes)}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=None)
    parser.add_argument("--links", type=Path, default=LINKS)
    parser.add_argument("--nodes", type=Path, default=NODES)
    parser.add_argument("--commit", default=None)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--ensure-index", action="store_true",
                        help="построить индекс под HEAD, если его нет (гейт)")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()

    expected_commit = args.commit
    if args.ensure_index and not args.index:
        built, why = ensure_index()
        if built is None:
            print("=== lean_graph ===")
            print(f"  ERROR E014: индекс под HEAD не построен: {why}")
            return 1
        args.index = built
        if not expected_commit:
            expected_commit = current_head()
    index_path = args.index or latest_index()
    report = validate(
        load_json(index_path), load_json(args.links), load_formulas(args.nodes),
        registered_kinds(), expected_commit, current_head(), args.strict,
    )
    report["index"] = str(index_path)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("=== lean_graph ===")
        print(f"  index:      {index_path}")
        print(f"  stats:      {report['stats']}")
        print(f"  errors:     {len(report['errors'])}")
        for item in report["errors"][:20]:
            print(f"    ERROR {item['code']}: {item['detail']}")
        print(f"  warnings:   {len(report['warnings'])}")
        for item in report["warnings"][:10]:
            print(f"    WARN  {item['code']}: {item['detail']}")
        print(f"  ok:         {report['ok']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
