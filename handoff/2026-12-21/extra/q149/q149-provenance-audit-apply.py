#!/usr/bin/env python3
"""Q-149 C4/C5 provenance/audit transformation — DRY-RUN BY DEFAULT.

Transactional, idempotent transformer for a candidate tree (temp copy or repo):
  * lab/lean-formula-links.json  — provenance backfill for the 105 accepted records
                                   (origin/source/review_ref/provenance_basis) + F-013 note fix
  * lab/lean-link-audit.json     — regeneration to 344 rows (9 re-verdicted, 3 F-029 rows moved
                                   to top-level "superseded", 3+36 new rows, metadata recomputed)
  * docs/LEAN-LINK-PROVENANCE-BASELINE.json — new ratchet baseline (239 without provenance)

Safety properties:
  * dry-run unless --apply is passed; nothing is written in dry-run mode;
  * all assertions run BEFORE any write; any unexpected state aborts with a precise message;
  * writes are atomic (temp file + os.replace) with in-memory rollback on failure;
  * idempotent: a second --apply on an already-transformed tree reports "no changes"
    and writes nothing (byte-level comparison);
  * judgment fields are write-once: existing different values abort, never overwritten;
  * mirror fields (review_status, relation on touched rows) re-sync from the registry;
  * no ambient touches: only the three target files under --root are ever written;
    sys.dont_write_bytecode is set; git usage is read-only (log); no staging;
  * unique (formula_id, declaration) key assertions before and after.

Usage:
  python3 q149-provenance-audit-apply.py --root /path/to/tree            # dry-run plan
  python3 q149-provenance-audit-apply.py --root /path/to/tree --apply    # write
  python3 q149-provenance-audit-apply.py --root /path/to/tree --apply --verify
  python3 q149-provenance-audit-apply.py --root /path/to/tree --report plan.json
  python3 q149-provenance-audit-apply.py --root /path/to/tree --expect-head <sha>  # C-6: assert final HEAD

Expected counts are hard-asserted (CONFIG below); if the base moved, re-verify and
update CONFIG — the script fails closed rather than transforming a drifted tree.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ anywhere (ambient-touch discipline)

# ----------------------------------------------------------------------------
# CONFIG — expected state, verified live on HEAD 75f595bfe01a288a3f2381c7f715b34d9286bc35
# ----------------------------------------------------------------------------
CFG = {
    "registry_schema": "lean-formula-links/v1",
    "audit_schema": "lean-link-audit/v1",
    "registry_total": 344,
    "registry_by_section": {"links": 105, "adjacent": 188, "weaker": 51},
    "accepted_total": 105,
    "accepted_by_section": {"links": 101, "adjacent": 3, "weaker": 1},
    "audit_total": 308,
    "reconcile_pre": {"matched": 305, "missing": 3, "added": 39, "mismatches": 9, "stronger": 1},
    "f029_decls": ["Medium.moiety_conservation", "Medium.shadow_prices_shift_by_w", "Medium.wv_not_conserved"],
    "f023_reattr_decls": ["Medium.moiety_conservation", "Medium.shadow_prices_shift_by_w", "Medium.wv_not_conserved"],
    "mismatch_keys": [
        ["F-008", "Medium.three_not_in_oneStep"], ["F-008", "Medium.K_not_subset_viab"],
        ["F-008", "Medium.two_stays"], ["F-008", "Medium.zero_stays"],
        ["F-010", "Medium.IsRAF"], ["F-020", "Medium.alpha_for_eight_years"],
        ["F-025", "Medium.nonneg_parts_incompatible"], ["F-025", "Medium.gap_positive_at_flip_one"],
        ["F-025", "Medium.iind_may_exceed_full"],
    ],
    "stronger_key": ["F-013", "Medium.geom_median_unique_of_strict"],
    "f012_git_decls": ["Medium.selection_identity", "Medium.transmission_identity", "Medium.price_identity_unnormalised"],
    "link_review_commit": "fa140ce3db8a5511298a2f5455551e039a39e79f",
    "link_review_ref": "LINK-REVIEW 2026-12-08, commit fa140ce3db8a5511298a2f5455551e039a39e79f",
    "audit_ref": "audit 2026-12-02 (lab/lean-link-audit.json)",
    "expected_without_provenance": 239,
    "verdict_order": ["СОВПАДАЕТ", "ДРУГАЯ_МОДЕЛЬ", "СЛАБЕЕ", "СИЛЬНЕЕ", "НЕ_ПРОВЕРЕНО"],
    "f013_old_prefix": "[аудит 02.12: ДРУГАЯ_МОДЕЛЬ — НЕ формализует эту формулу]",
    "f013_new_prefix": "[аудит 02.12: СИЛЬНЕЕ — теорема сильнее записи (уточнение: формула должна сослаться на строгую версию)]",
}
ACCEPTED = {"accepted", "main_accepted", "steward_reviewed"}
SECTIONS = ("links", "adjacent", "weaker")
VERDICT_SECTION = {"СОВПАДАЕТ": "links", "ДРУГАЯ_МОДЕЛЬ": "adjacent", "СЛАБЕЕ": "weaker"}

ISO_DATE_RE = re.compile(r"20\d\d-\d\d-\d\d")
DMY_DATE_RE = re.compile(r"\b\d{1,2}\.\d{1,2}\.\d{4}\b")
CYCLE_RE = re.compile(r"цикл (\d+)")
#: Review-hand keywords attested in the registry notes (verified by full scan of all 105
#: accepted records on HEAD 75f595bf: LINK-REVIEW, ORG-KG, RAF-STRICT, цикл N).
HAND_KEYWORDS = ("LINK-REVIEW", "ORG-KG", "RAF-STRICT")


class Abort(Exception):
    """Fail-closed abort: nothing has been written."""


def key_of(entry: dict) -> tuple[str, str]:
    return (str(entry.get("formula") or entry.get("formula_id") or ""),
            str(entry.get("decl") or entry.get("declaration") or ""))


def reg_key_of(entry: dict) -> tuple[str, str]:
    return (str(entry.get("formula_id") or ""), str(entry.get("declaration") or ""))


def key_str(k: tuple[str, str]) -> str:
    return f"{k[0]}|{k[1]}"


def load_json(path: Path):
    """Fail-closed JSON load: unreadable path or invalid JSON aborts with a clear message."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise Abort(f"cannot read {path}: {exc}") from exc
    except ValueError as exc:
        raise Abort(f"invalid JSON in {path}: {exc}") from exc


def safe_read_bytes(path: Path) -> bytes:
    """Fail-closed read: any OSError (e.g. path is a directory) aborts with a clear message."""
    try:
        return path.read_bytes()
    except OSError as exc:
        raise Abort(f"cannot read {path}: {exc}") from exc


def git_log_s(root: Path, term: str) -> list[str]:
    """Read-only: commits whose diff changes the occurrence count of `term` in the registry."""
    if not (root / ".git").exists():
        return []
    proc = subprocess.run(
        ["git", "-C", str(root), "log", "--follow", "-S", term, "--format=%H", "--", "lab/lean-formula-links.json"],
        capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise Abort(f"git log -S failed for {term!r}: {proc.stderr.strip()[:200]}")
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def extract_note_ref(note: str) -> tuple[str | None, list[str], list[str]]:
    """Deterministic extraction of (ref_part, hands, dates) from a review_note."""
    hands: list[str] = [h for h in HAND_KEYWORDS if h in note]
    m = CYCLE_RE.search(note)
    if m:
        hands.append(f"цикл {m.group(1)}")
    dates = ISO_DATE_RE.findall(note) + DMY_DATE_RE.findall(note)
    if hands and dates:
        return f"{'+'.join(hands)} {dates[0]}", hands, dates
    if hands:
        return f"{'+'.join(hands)} (без даты в note)", hands, dates
    return None, hands, dates


# ----------------------------------------------------------------------------
# Registry transformation
# ----------------------------------------------------------------------------
def transform_registry(registry: dict, audit_keys: set, root: Path, plan: dict) -> tuple[dict, list[str]]:
    warnings: list[str] = []
    reg = json.loads(json.dumps(registry, ensure_ascii=False))  # deep copy, order preserved

    # index registry records
    records: list[tuple[str, dict]] = []
    for sec in SECTIONS:
        for e in reg.get(sec) or []:
            records.append((sec, e))
    keys = [reg_key_of(e) for _, e in records]
    if len(keys) != len(set(keys)):
        dupes = sorted({k for k in keys if keys.count(k) > 1})
        raise Abort(f"registry duplicate keys: {dupes}")
    if len(records) != CFG["registry_total"]:
        raise Abort(f"registry total {len(records)} != expected {CFG['registry_total']} (base drift — re-verify)")

    accepted = [(sec, e) for sec, e in records if e.get("review_status") in ACCEPTED]
    if len(accepted) != CFG["accepted_total"]:
        raise Abort(f"accepted {len(accepted)} != expected {CFG['accepted_total']} (base drift — re-verify)")

    # git proof for F-012 trio (read-only; skipped with loud warning when .git absent)
    git_ok = (root / ".git").exists()
    if git_ok:
        for decl in CFG["f012_git_decls"]:
            commits = git_log_s(root, decl)
            if commits != [CFG["link_review_commit"]]:
                raise Abort(f"git proof failed for {decl}: commits={commits}, expected exactly [{CFG['link_review_commit']}]")
        plan["git_proof"] = "OK: F-012 trio history == single commit " + CFG["link_review_commit"]
    else:
        warnings.append("WARNING: no .git at --root — F-012 git-history proof SKIPPED. "
                        "Final implementation MUST run in the real repo.")
        plan["git_proof"] = "SKIPPED (no .git)"

    f012_keys = {("F-012", d) for d in CFG["f012_git_decls"]}
    f023_keys = {("F-023", d) for d in CFG["f023_reattr_decls"]}

    backfilled, skipped_existing = [], []
    for sec, e in accepted:
        k = reg_key_of(e)
        has_origin = bool(str(e.get("origin") or "").strip())
        has_source = bool(str(e.get("source") or "").strip())
        if has_origin or has_source:
            skipped_existing.append(key_str(k))
            continue  # composability: never overwrite another session's provenance
        note = str(e.get("review_note") or "")
        if k in f012_keys:
            ref, basis = CFG["link_review_ref"], "git-history"
        elif k in f023_keys:
            ref, basis = CFG["link_review_ref"] + " (переатрибуция с F-029)", "review-note"
        else:
            ref_part, hands, dates = extract_note_ref(note)
            in_audit = k in audit_keys
            if in_audit:
                ref = CFG["audit_ref"] + (f"; {ref_part}" if ref_part else "")
                basis = "audit-row+review-note" if ref_part else "audit-row"
            else:
                if not ref_part:
                    raise Abort(f"accepted record {key_str(k)} has no audit row and no dated hand in note — "
                                f"refusing to invent provenance")
                ref, basis = ref_part, "review-note"
        # write-once semantics
        for field, value in (("origin", "human"), ("source", "human"),
                             ("review_ref", ref), ("provenance_basis", basis)):
            if field in e and e[field] != value:
                raise Abort(f"record {key_str(k)} already has {field}={e[field]!r} != planned {value!r} — aborting (write-once)")
            e[field] = value
        backfilled.append({"key": key_str(k), "section": sec, "review_ref": ref, "provenance_basis": basis})

    if len(backfilled) + len(skipped_existing) != CFG["accepted_total"]:
        raise Abort("accepted accounting mismatch")
    plan["registry_backfill"] = {
        "backfilled": len(backfilled), "skipped_existing": skipped_existing,
        "by_basis": {b: sum(1 for r in backfilled if r["provenance_basis"] == b)
                     for b in sorted({r["provenance_basis"] for r in backfilled})},
        "rows": backfilled,
    }

    # F-013 note fix (exactly one record)
    hits = [(sec, e) for sec, e in records
            if reg_key_of(e) == tuple(CFG["stronger_key"]) and sec == "adjacent"]
    if len(hits) != 1:
        raise Abort(f"F-013 adjacent record count {len(hits)} != 1")
    sec, e = hits[0]
    note = str(e.get("review_note") or "")
    if note.startswith(CFG["f013_old_prefix"]):
        e["review_note"] = CFG["f013_new_prefix"] + note[len(CFG["f013_old_prefix"]):]
        plan["f013_note_fix"] = "applied"
    elif note.startswith(CFG["f013_new_prefix"]):
        plan["f013_note_fix"] = "already applied (idempotent skip)"
    else:
        raise Abort(f"F-013 note has unexpected prefix: {note[:80]!r}")

    # post-condition: unique keys still, provenance counts
    keys2 = [reg_key_of(e) for _, e in
             [(s, x) for s in SECTIONS for x in (reg.get(s) or [])]]
    if len(keys2) != len(set(keys2)):
        raise Abort("registry keys not unique after transformation")
    with_prov = [reg_key_of(e) for s in SECTIONS for e in (reg.get(s) or [])
                 if str(e.get("origin") or "").strip() or str(e.get("source") or "").strip()]
    plan["provenance_after"] = {"with": len(with_prov), "without": len(records) - len(with_prov),
                                "with_keys": sorted(key_str(k) for k in with_prov)}
    if len(records) - len(with_prov) != CFG["expected_without_provenance"] and not skipped_existing:
        raise Abort(f"without-provenance {len(records) - len(with_prov)} != expected "
                    f"{CFG['expected_without_provenance']}")
    return reg, warnings


# ----------------------------------------------------------------------------
# Audit transformation
# ----------------------------------------------------------------------------
def transform_audit(audit: dict, registry: dict, root: Path, plan: dict,
                    unlinked_mode: str) -> tuple[dict, list[str]]:
    warnings: list[str] = []
    au = json.loads(json.dumps(audit, ensure_ascii=False))

    reg_map: dict[tuple[str, str], dict] = {}
    for sec in SECTIONS:
        for e in registry.get(sec) or []:
            reg_map[reg_key_of(e)] = {"section": sec, "status": str(e.get("review_status") or ""),
                                      "relation": str(e.get("relation") or ""), "entry": e}

    rows = au.get("links") or []
    if len(rows) != CFG["audit_total"] and not au.get("superseded"):
        raise Abort(f"audit links {len(rows)} != expected {CFG['audit_total']} (base drift — re-verify)")
    akeys = [key_of(e) for e in rows]
    if len(akeys) != len(set(akeys)):
        raise Abort("audit duplicate keys")

    # --- classify (reconcile-equivalent logic) ---
    audit_key_set = set(akeys)
    reg_key_set = set(reg_map)
    missing = sorted(audit_key_set - reg_key_set)
    added = sorted(reg_key_set - audit_key_set)
    expected_missing = sorted(("F-029", d) for d in CFG["f029_decls"])
    if missing != expected_missing and not au.get("superseded"):
        raise Abort(f"missing keys {missing} != expected {expected_missing}")
    reattr = sorted(k for k in added if k[0] == "F-023" and k[1] in CFG["f023_reattr_decls"])
    other_added = sorted(k for k in added if k not in reattr)
    if not au.get("superseded"):
        if len(added) != CFG["reconcile_pre"]["added"] or len(reattr) != 3 or len(other_added) != 36:
            raise Abort(f"added classification drift: total={len(added)} reattr={len(reattr)} other={len(other_added)}")

    # mismatches per reconcile semantics
    mismatches = []
    stronger = []
    for e in rows:
        k = key_of(e)
        if k not in reg_map:
            continue
        verdict = str(e.get("verdict") or "")
        actual = reg_map[k]["section"]
        if verdict == "СИЛЬНЕЕ":
            stronger.append(k)
        elif verdict in VERDICT_SECTION and VERDICT_SECTION[verdict] != actual:
            mismatches.append(k)
    if not au.get("superseded"):
        if sorted(map(list, mismatches)) != sorted(CFG["mismatch_keys"]):
            raise Abort(f"mismatch keys drift: {sorted(map(list, mismatches))}")
        if sorted(map(list, stronger)) != [CFG["stronger_key"]]:
            raise Abort(f"stronger drift: {sorted(map(list, stronger))}")
    mismatch_set = {tuple(k) for k in CFG["mismatch_keys"]}

    # --- transform rows ---
    new_rows: list[dict] = []
    superseded: list[dict] = list(au.get("superseded") or [])
    superseded_keys = {key_of(e) for e in superseded}
    n_status_mirror = n_reverdict = n_moved = 0
    out_rows: list[dict] = []
    for e in rows:
        k = key_of(e)
        e = dict(e)  # copy, order preserved
        if k in expected_missing and k not in reg_map:
            # move to superseded (write-once: skip if already there)
            if k in superseded_keys:
                continue
            line = ""
            m = re.search(r"Duality\.lean:(\d+)", str(reg_map.get(("F-023", k[1]), {}).get("entry", {}).get("review_note") or ""))
            if m:
                line = m.group(1)
            sup = dict(e)
            sup["superseded_by"] = {"formula": "F-023", "decl": k[1]}
            sup["reason"] = (f"переатрибуция LINK-REVIEW 2026-12-08 (commit {CFG['link_review_commit']}); "
                             f"декларация — строка записи F-023, laws/Medium/Duality.lean:{line or '?'}")
            sup["date"] = "2026-12-08"
            sup["review_ref"] = CFG["link_review_ref"]
            superseded.append(sup)
            superseded_keys.add(k)
            n_moved += 1
            continue
        if k in reg_map:
            # mirror review_status (mechanical mirror; write-once not applicable — mirror by design)
            cur = reg_map[k]["status"]
            if e.get("review_status") != cur:
                e["review_status"] = cur
                n_status_mirror += 1
            if k in mismatch_set:
                if e.get("verdict") == "СОВПАДАЕТ" and "previous_verdict" not in e:
                    e["verdict"] = "СЛАБЕЕ"
                    e["previous_verdict"] = "СОВПАДАЕТ"
                    e["verdict_superseded_by"] = CFG["link_review_ref"]
                    e["relation"] = reg_map[k]["relation"]
                    n_reverdict += 1
                elif e.get("verdict") == "СЛАБЕЕ" and e.get("previous_verdict") == "СОВПАДАЕТ":
                    pass  # already re-verdicted (idempotent)
                else:
                    raise Abort(f"row {key_str(k)} in unexpected re-verdict state: "
                                f"verdict={e.get('verdict')!r} previous={e.get('previous_verdict')!r}")
        out_rows.append(e)

    # --- new rows for added keys (write-once: skip keys already present) ---
    present = {key_of(e) for e in out_rows}
    n_new = 0
    for k in reattr + other_added:
        if k in present:
            continue
        info = reg_map[k]
        entry = info["entry"]
        note = str(entry.get("review_note") or "")
        if k in reattr:
            m = re.search(r"Duality\.lean:(\d+)", note)
            row = {
                "formula": k[0], "decl": k[1], "verdict": "СОВПАДАЕТ",
                "why": (f"переатрибутировано с F-029 на F-023 при LINK-REVIEW 2026-12-08; "
                        f"декларация — строка записи F-023 (laws/Medium/Duality.lean:{m.group(1) if m else '?'})"),
                "action": "оставить", "source": "human",
                "review_status": info["status"], "relation": info["relation"],
                "review_ref": CFG["link_review_ref"], "provenance_basis": "review-note",
            }
        else:
            if k in f012_keys_global:
                ref, basis = CFG["link_review_ref"], "git-history"
            else:
                ref_part, _, _ = extract_note_ref(note)
                if not ref_part:
                    raise Abort(f"added key {key_str(k)} has no dated hand and no git override — aborting")
                ref, basis = ref_part, "review-note"
            row = {
                "formula": k[0], "decl": k[1], "verdict": "НЕ_ПРОВЕРЕНО",
                "why": f"запись добавлена после аудита 2026-12-02; вердикт не присвоен; provenance: {ref}",
                "action": "оставить до присвоения вердикта ревью", "source": "human",
                "review_status": info["status"], "relation": info["relation"],
                "review_ref": ref, "provenance_basis": basis,
            }
        out_rows.append(row)
        present.add(k)
        n_new += 1

    au["links"] = out_rows
    if superseded:
        au["superseded"] = superseded
    plan["audit_rows"] = {"status_mirrored": n_status_mirror, "reverdicted": n_reverdict,
                          "moved_to_superseded": n_moved, "new_rows": n_new,
                          "final_links": len(out_rows), "superseded_total": len(superseded)}
    if len(out_rows) != CFG["registry_total"]:
        raise Abort(f"final audit links {len(out_rows)} != registry total {CFG['registry_total']}")

    # --- metadata recomputation (mechanical) ---
    def verdict_counts(rows_):
        c = {v: 0 for v in CFG["verdict_order"]}
        for e in rows_:
            v = str(e.get("verdict") or "")
            if v not in c:
                raise Abort(f"unknown verdict {v!r} in row {key_of(e)}")
            c[v] += 1
        return c

    by_verdict = verdict_counts(out_rows)
    sources = sorted({str(e.get("source") or "") for e in out_rows})
    if not set(sources) <= {"human", "auto"}:
        raise Abort(f"unexpected source values: {sources}")
    by_source = {}
    for s in (["human", "auto"] if set(sources) <= {"human", "auto"} else sources):
        sub = [e for e in out_rows if str(e.get("source") or "") == s]
        if sub or s in (au.get("by_source") or {}):
            by_source[s] = verdict_counts(sub)
    status_order = ["main_accepted", "unreviewed", "weaker", "broken"]
    seen_status = sorted({str(e.get("review_status") or "") for e in out_rows})
    by_review_status = {}
    for s in status_order + [x for x in seen_status if x not in status_order]:
        sub = [e for e in out_rows if str(e.get("review_status") or "") == s]
        if sub:
            by_review_status[s] = verdict_counts(sub)
    acc_rows = [e for e in out_rows if str(e.get("review_status") or "") in ACCEPTED]
    main_accepted_total = len(acc_rows)
    main_accepted_wrong = sum(1 for e in acc_rows if e.get("verdict") == "ДРУГАЯ_МОДЕЛЬ")
    critical = au.get("critical") or []
    if main_accepted_wrong != len(critical):
        raise Abort(f"main_accepted_wrong {main_accepted_wrong} != len(critical) {len(critical)} — review required")

    au["audited"] = len(out_rows)
    au["by_verdict"] = by_verdict
    au["by_source"] = by_source
    au["by_review_status"] = by_review_status
    au["main_accepted_total"] = main_accepted_total
    au["main_accepted_wrong"] = main_accepted_wrong

    # formulas_kg_no_lean_link — mechanical rule (verified to reproduce current value)
    nodes_path = root / "kg" / "nodes.jsonl"
    if nodes_path.exists():
        kg_formulas = set()
        for line in nodes_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                n = json.loads(line)
                if n.get("kind") == "formula":
                    kg_formulas.add(str(n.get("id")))
        reg_formulas = {k[0] for k in reg_map}
        au["formulas_kg_no_lean_link"] = sorted(kg_formulas - reg_formulas)
    else:
        warnings.append("kg/nodes.jsonl not found under --root — formulas_kg_no_lean_link left unchanged")

    # formulas_left_unlinked — M1 default: preserve historical list; optional drop-f001
    if unlinked_mode == "drop-f001":
        cur = list(au.get("formulas_left_unlinked") or [])
        au["formulas_left_unlinked"] = [f for f in cur if f != "F-001"]
        plan["unlinked_mode"] = "drop-f001 (M2): F-001 removed (gained 10 accepted links 2026-12-08)"
    else:
        plan["unlinked_mode"] = "keep (M1): historical list preserved; F-001 staleness noted in regeneration block"

    # regeneration block — WRITE-ONCE documentation of the first application.
    # Preserved byte-identical on re-runs (idempotency); mirror re-syncs on later
    # runs are mechanical and implied by the mirror semantics note below.
    if "regeneration" not in au:
        au["regeneration"] = {
            "regenerated_at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "base_commit": _git_head(root),
            "supersedes": "audit 2026-12-02 (audited=308)",
            "review_ref": CFG["link_review_ref"],
            "changes": {
                "rows_total": len(out_rows),
                "reverdicted_SOVPADAET_to_SLABEE": n_reverdict,
                "moved_to_superseded": n_moved,
                "new_rows": n_new,
                "review_status_mirrored_from_registry": n_status_mirror,
            },
            "notes": [
                "review_status на строках — зеркало текущего реестра (механическое копирование поля).",
                "verdict/why/action/source — исторические суждения аудита 02.12; изменены только задокументированные пере-verdict'ы (previous_verdict + verdict_superseded_by).",
                "relation на нетронутых старых строках — историческое значение на момент аудита; актуальное relation — в реестре.",
                "kept/removal/critical/formulas_left_unlinked — исторические итоги чистки 02.12 (сумма 308), сохранены без изменений (M1); F-001 с тех пор получил 10 принятых links-записей (LINK-REVIEW 2026-12-08).",
                "superseded — строки, ушедшие из реестра переатрибуцией; reconcile читает только links.",
                "Схема: documented extension of lean-link-audit/v1 (новые top-level ключи superseded/regeneration, новые опциональные поля строк); единственный читатель tools/lean_baseline.py игнорирует неизвестные ключи.",
            ],
        }
    plan["audit_metadata"] = {
        "audited": au["audited"], "by_verdict": by_verdict, "by_source": by_source,
        "by_review_status": by_review_status, "main_accepted_total": main_accepted_total,
        "main_accepted_wrong": main_accepted_wrong,
        "formulas_kg_no_lean_link": au.get("formulas_kg_no_lean_link"),
        "formulas_left_unlinked": au.get("formulas_left_unlinked"),
    }
    return au, warnings


def _git_head(root: Path) -> str | None:
    if not (root / ".git").exists():
        return None
    proc = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                          capture_output=True, text=True, timeout=30)
    return proc.stdout.strip() or None


f012_keys_global: set[tuple[str, str]] = set()  # set in main


# ----------------------------------------------------------------------------
# Baseline
# ----------------------------------------------------------------------------
def build_baseline(registry: dict, plan: dict) -> dict:
    records = [e for s in SECTIONS for e in (registry.get(s) or [])]
    with_prov = sorted(key_str(reg_key_of(e)) for e in records
                       if str(e.get("origin") or "").strip() or str(e.get("source") or "").strip())
    without = len(records) - len(with_prov)
    baseline = {
        "without_provenance": without,
        "total": len(records),
        "with_provenance": with_prov,
        "date": _dt.date.today().isoformat(),
        "scope": "записи lab/lean-formula-links.json (sections links/adjacent/weaker) без непустых origin/source",
        "note": ("Храповик provenance-долга Q-149 C4: рост числа записей без origin/source — красное; "
                 "появление provenance у новой записи — красное до ручного понижения потолка (--update); "
                 "потеря provenance у записанной записи — красное. Читатель: checks/lean_link_review.py "
                 "(provenance_check), preflight run.sh:977."),
        "generated_by": "q149-provenance-audit-apply.py",
    }
    plan["baseline"] = {"without_provenance": without, "total": len(records),
                        "with_provenance_count": len(with_prov)}
    if without != CFG["expected_without_provenance"]:
        raise Abort(f"baseline without_provenance {without} != expected {CFG['expected_without_provenance']}")
    if len(with_prov) != CFG["accepted_total"]:
        raise Abort(f"baseline with_provenance {len(with_prov)} != accepted {CFG['accepted_total']}")
    return baseline


# ----------------------------------------------------------------------------
# Verify (reconcile target) — imports tools/lean_baseline.py from the candidate root
# ----------------------------------------------------------------------------
def verify_reconcile(root: Path, plan: dict) -> dict:
    tool = root / "tools" / "lean_baseline.py"
    if not tool.exists():
        raise Abort("tools/lean_baseline.py not found under --root — cannot run reconcile verify")
    spec = importlib.util.spec_from_file_location("lb_candidate", tool)
    lb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lb)
    audit = load_json(root / "lab" / "lean-link-audit.json")
    registry = load_json(root / "lab" / "lean-formula-links.json")
    rec = lb.reconcile(audit, registry)
    target = {
        "audit_total": CFG["registry_total"], "audit_unique": CFG["registry_total"],
        "registry_total": CFG["registry_total"], "registry_unique": CFG["registry_total"],
        "matched": CFG["registry_total"],
        "missing_from_registry": [], "added_after_audit": [],
        "duplicate_in_registry": [], "verdict_section_mismatches": [],
        "ok": True,
    }
    got = {k: rec[k] for k in target}
    ok = got == target and len(rec["stronger_without_dedicated_section"]) == 1 \
        and rec["stronger_without_dedicated_section"][0]["formula"] == CFG["stronger_key"][0] \
        and len(audit.get("superseded") or []) == 3
    plan["verify"] = {"ok": ok, "reconcile": {k: rec[k] for k in
                                              ("audit_total", "audit_unique", "registry_total", "registry_unique",
                                               "matched", "missing_from_registry", "added_after_audit",
                                               "duplicate_in_registry", "verdict_section_mismatches",
                                               "stronger_without_dedicated_section", "ok")},
                      "superseded_total": len(audit.get("superseded") or [])}
    if not ok:
        raise Abort(f"reconcile target NOT met: {json.dumps(plan['verify'], ensure_ascii=False)[:800]}")
    return plan["verify"]


# ----------------------------------------------------------------------------
# Atomic transactional write with rollback
# ----------------------------------------------------------------------------
def write_atomic(path: Path, data: bytes, backups: dict[Path, bytes | None]) -> bool:
    """Write file atomically; record backup. Returns True if written, False if identical."""
    if path.exists() and not path.is_file():
        raise Abort(f"{path} exists and is not a regular file — refusing to write")
    old = safe_read_bytes(path) if path.exists() else None
    if old == data:
        return False
    backups[path] = old
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".q149-tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return True


def serialize_registry(reg: dict) -> bytes:
    return (json.dumps(reg, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def serialize_audit(au: dict) -> bytes:
    # original audit file: indent=1, no trailing newline
    return json.dumps(au, ensure_ascii=False, indent=1).encode("utf-8")


def serialize_baseline(b: dict) -> bytes:
    return (json.dumps(b, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main(argv: list[str]) -> int:
    global f012_keys_global
    f012_keys_global = {("F-012", d) for d in CFG["f012_git_decls"]}
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="candidate tree root (contains lab/, docs/, tools/)")
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    ap.add_argument("--verify", action="store_true", help="after apply, assert reconcile target")
    ap.add_argument("--report", default=None, help="write full plan JSON to this path")
    ap.add_argument("--unlinked-mode", choices=["keep", "drop-f001"], default="keep",
                    help="formulas_left_unlinked policy (M1 keep / M2 drop-f001)")
    ap.add_argument("--expect-head", default=None,
                    help="assert `git rev-parse HEAD` == this sha (fail-closed on mismatch; "
                         "use for the fresh dry-run at the final apply-time HEAD, C-6)")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if args.expect_head:
        head = _git_head(root)
        if head is None:
            print(f"WARNING: --expect-head {args.expect_head} given but no .git at {root} — head check SKIPPED",
                  file=sys.stderr)
        elif head != args.expect_head:
            raise Abort(f"--expect-head mismatch: HEAD is {head}, expected {args.expect_head} "
                        f"(base drift — re-validate CONFIG counts and re-run)")
        else:
            print(f"expect-head: OK ({head})")
    reg_path = root / "lab" / "lean-formula-links.json"
    audit_path = root / "lab" / "lean-link-audit.json"
    baseline_path = root / "docs" / "LEAN-LINK-PROVENANCE-BASELINE.json"
    for p in (reg_path, audit_path):
        if not p.exists():
            raise Abort(f"required file missing: {p}")

    plan: dict = {"root": str(root), "mode": "apply" if args.apply else "dry-run", "warnings": []}
    registry = load_json(reg_path)
    audit = load_json(audit_path)
    if registry.get("schema") != CFG["registry_schema"]:
        raise Abort(f"registry schema {registry.get('schema')!r} != {CFG['registry_schema']!r}")
    if audit.get("schema") != CFG["audit_schema"]:
        raise Abort(f"audit schema {audit.get('schema')!r} != {CFG['audit_schema']!r}")

    audit_keys = {key_of(e) for e in (audit.get("links") or [])}
    new_registry, w1 = transform_registry(registry, audit_keys, root, plan)
    new_audit, w2 = transform_audit(audit, new_registry, root, plan, args.unlinked_mode)
    baseline = build_baseline(new_registry, plan)
    plan["warnings"].extend(w1 + w2)

    # baseline write-once: existing baseline with different content aborts (composability);
    # identical-except-date keeps the original file byte-identical (cross-day idempotency)
    if baseline_path.exists():
        existing = load_json(baseline_path)
        strip = lambda d: {k: v for k, v in d.items() if k != "date"}
        if strip(existing) == strip(baseline):
            baseline = existing  # keep original date → no rewrite
        else:
            raise Abort(f"{baseline_path} exists with different content — refusing to overwrite "
                        f"(another session's baseline?). Diff keys: "
                        f"{sorted(set(existing) ^ set(baseline))}")

    # serialize + byte-compare (idempotency)
    outputs = [
        (reg_path, serialize_registry(new_registry)),
        (audit_path, serialize_audit(new_audit)),
        (baseline_path, serialize_baseline(baseline)),
    ]
    changed = []
    for p, d in outputs:
        if not p.exists():
            changed.append((p, d))
        elif not p.is_file():
            raise Abort(f"{p} exists and is not a regular file — refusing to continue")
        elif safe_read_bytes(p) != d:
            changed.append((p, d))
    plan["files_changed"] = [str(p) for p, _ in changed]
    plan["files_unchanged"] = [str(p) for p, d in outputs if p not in {q for q, _ in changed}]

    if args.report:
        Path(args.report).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- print plan ----
    print(f"=== Q-149 C4/C5 transformation plan ({plan['mode']}) root={root} ===")
    print(f"git proof: {plan.get('git_proof')}")
    rb = plan["registry_backfill"]
    print(f"registry backfill: {rb['backfilled']} records (skipped existing: {len(rb['skipped_existing'])}), "
          f"by basis: {rb['by_basis']}")
    print(f"F-013 note fix: {plan['f013_note_fix']}")
    pa = plan["provenance_after"]
    print(f"provenance after: with={pa['with']} without={pa['without']}")
    ar = plan["audit_rows"]
    print(f"audit rows: status_mirrored={ar['status_mirrored']} reverdicted={ar['reverdicted']} "
          f"moved_to_superseded={ar['moved_to_superseded']} new={ar['new_rows']} "
          f"final_links={ar['final_links']} superseded={ar['superseded_total']}")
    am = plan["audit_metadata"]
    print(f"audit metadata: audited={am['audited']} by_verdict={am['by_verdict']}")
    print(f"  by_review_status={json.dumps(am['by_review_status'], ensure_ascii=False)}")
    print(f"  main_accepted_total={am['main_accepted_total']} main_accepted_wrong={am['main_accepted_wrong']}")
    print(f"  formulas_kg_no_lean_link={am['formulas_kg_no_lean_link']}")
    print(f"  formulas_left_unlinked={am['formulas_left_unlinked']} ({plan['unlinked_mode']})")
    bl = plan["baseline"]
    print(f"baseline: without_provenance={bl['without_provenance']} total={bl['total']} "
          f"with={bl['with_provenance_count']}")
    for w in plan["warnings"]:
        print(f"  {w}")
    print(f"files to change: {[str(p) for p, _ in changed] or 'NONE (idempotent — already applied)'}")

    if not args.apply:
        print("DRY-RUN: nothing written. Re-run with --apply to write.")
        return 0

    if not changed:
        print("APPLY: no changes (already in target state) — nothing written.")
    else:
        backups: dict[Path, bytes | None] = {}
        written: list[Path] = []
        try:
            for p, data in changed:
                p.parent.mkdir(parents=True, exist_ok=True)
                if write_atomic(p, data, backups):
                    written.append(p)
        except BaseException as exc:
            # rollback
            for p in written:
                old = backups.get(p)
                if old is None:
                    try:
                        p.unlink()
                    except OSError:
                        pass
                else:
                    p.write_bytes(old)
            raise Abort(f"write failed ({exc}); rolled back {len(written)} file(s)") from exc
        print(f"APPLY: wrote {len(written)} file(s): {[str(p) for p in written]}")

    if args.verify:
        v = verify_reconcile(root, plan)
        print(f"VERIFY: reconcile ok={v['ok']} matched={v['reconcile']['matched']} "
              f"missing={v['reconcile']['missing_from_registry']} added={v['reconcile']['added_after_audit']} "
              f"mismatches={len(v['reconcile']['verdict_section_mismatches'])} "
              f"stronger={len(v['reconcile']['stronger_without_dedicated_section'])} "
              f"superseded={v['superseded_total']}")
        if args.report:
            Path(args.report).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Abort as exc:
        print(f"ABORT (nothing written): {exc}", file=sys.stderr)
        sys.exit(2)
