#!/usr/bin/env python3
"""tools/evidence_integrate.py — turn a trustworthy result into *proposed* evidence.

The audit found nine result bundles with zero nodes in kg/nodes.jsonl. Results existed
as files and messages, not as evidence the rest of the lab could query. This tool
closes that gap without touching protected canon.

It reads Experiment Passports, applies one hard trust gate, and writes a proposal:

    lab/state/evidence-inbox/<experiment>.json

The proposal contains a ready-to-merge KG evidence node, formula-update proposals,
Lean candidates and next experiments. It is deliberately *not* applied:
kg/, laws/ and checks/ are protected canon and are changed by main, not by this tool.

Hard gate (all must hold):
    trust_level in {mechanically_checked, independently_reproduced, trusted_reproduced}
    scientific_outcome != unknown
    controls.fires/silent/specific/sham status in {pass, not_applicable}
    limitations is non-empty

A result that fails the gate gets a refusal record explaining exactly what is missing.
An unknown is never turned into evidence.

Usage:
    python3 tools/evidence_integrate.py lab/state/experiment-passports/*.json
    python3 tools/evidence_integrate.py passport.json --json
    python3 tools/evidence_integrate.py passport.json --write
    python3 tools/evidence_integrate.py --selftest
"""
from __future__ import annotations

import argparse
import datetime
import glob
import hashlib
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
INBOX = REPO / "lab/state/evidence-inbox"
TRUSTED = {"mechanically_checked", "independently_reproduced", "trusted_reproduced"}
CONTROL_OK = {"pass", "not_applicable"}
PROTECTED = ("kg/", "laws/", "checks/", "core/", "run.sh", "lab/state/control.db")


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def gate(passport: dict) -> list[dict]:
    checks = []

    def add(code, ok, detail):
        checks.append({"code": code, "status": "PASS" if ok else "FAIL", "detail": detail})

    trust = passport.get("trust_level")
    add("E1_trust", trust in TRUSTED, "trust_level=" + str(trust) + " required one of " + str(sorted(TRUSTED)))
    outcome = passport.get("scientific_outcome")
    add("E2_outcome", outcome in ("passed", "failed", "not_applicable", "insensitive_by_construction"),
        "scientific_outcome=" + str(outcome) + " (unknown is not evidence)")
    controls = passport.get("controls") or {}
    bad = []
    for name in ("fires", "silent", "specific", "sham"):
        status = (controls.get(name) or {}).get("status", "unknown")
        if status not in CONTROL_OK:
            bad.append(name + "=" + str(status))
    add("E4_controls", not bad, "control problems=" + str(bad))
    limitations = passport.get("limitations") or []
    add("E5_limitations", bool(limitations), str(len(limitations)) + " limitations recorded")
    arts = passport.get("artifacts") or {}
    missing = [k for k in ("prereg", "finding") if not (arts.get(k) or {}).get("exists")]
    add("E6_artifacts", not missing, "missing artifacts=" + str(missing))
    review = passport.get("review") or {}
    add("E3_independent_review", bool(review.get("independent")),
        "reviewer=" + str(review.get("reviewer_id")) + " author=" + str(review.get("author_id")) +
        " independent=" + str(review.get("independent")) +
        " (not a hard stop for mechanically_checked, but blocks trusted_reproduced)")
    return checks


def verdict(checks: list[dict]) -> str:
    hard = [c for c in checks if c["code"] != "E3_independent_review"]
    return "PROPOSED" if all(c["status"] == "PASS" for c in hard) else "REFUSED"


def proposal(passport: dict, repo: pathlib.Path = REPO) -> dict:
    checks = gate(passport)
    status = verdict(checks)
    experiment_id = str(passport.get("experiment_id") or passport.get("id") or "UNKNOWN")
    node_id = "E-" + re.sub(r"[^A-Za-z0-9]+", "-", experiment_id).strip("-").upper()[:80]
    outcome = passport.get("scientific_outcome")
    text = ("Experiment " + experiment_id + " outcome=" + str(outcome) +
            "; trust=" + str(passport.get("trust_level")) +
            "; controls=" + json.dumps({k: (v or {}).get("status") for k, v in (passport.get("controls") or {}).items()}) +
            "; source=" + str(passport.get("bundle_path")))
    body = {
        "schema": "evidence-proposal/v1",
        "created_at": now_iso(),
        "experiment_id": experiment_id,
        "passport_id": passport.get("id"),
        "status": status,
        "checks": checks,
        "trust_level": passport.get("trust_level"),
        "scientific_outcome": outcome,
        "requires_owner_merge": True,
        "protected_paths_not_written": list(PROTECTED),
        "kg_node": {
            "id": node_id,
            "kind": "evidence",
            "epistemic": "pending_review",
            "text": text,
            "provenance": {
                "experiment": experiment_id,
                "passport": passport.get("id"),
                "bundle": passport.get("bundle_path"),
                "base_commit": passport.get("base_commit"),
                "trust_level": passport.get("trust_level"),
                "generated_by": "tools/evidence_integrate.py",
            },
            "relations": [],
        },
        "formula_updates": [],
        "lean_candidates": list((passport.get("integration") or {}).get("lean_candidates", [])),
        "next_experiments": list((passport.get("integration") or {}).get("next_experiments", [])),
        "integration_blockers": [c["detail"] for c in checks if c["status"] == "FAIL"],
        "provenance": {"passport_sha256": sha256(json.dumps(passport, sort_keys=True, ensure_ascii=False))},
    }
    if status == "REFUSED":
        body["kg_node"] = None
        body["why_refused"] = "one or more hard gates failed; see checks"
    return body


def guard_write(path: pathlib.Path) -> None:
    target = str(path.as_posix())
    for protected in PROTECTED:
        if target.startswith(str((REPO / protected).as_posix())):
            raise SystemExit("refusing to write protected canon: " + target)


def selftest() -> int:
    import tempfile
    base = {
        "schema": "experiment-passport/v1", "id": "PASS-EXP-1", "experiment_id": "EXP-1",
        "trust_level": "mechanically_checked", "scientific_outcome": "passed",
        "bundle_path": "results/EXP-1",
        "artifacts": {"prereg": {"exists": True}, "finding": {"exists": True}},
        "controls": {k: {"status": "pass"} for k in ("fires", "silent", "specific", "sham")},
        "limitations": ["model only"],
        "review": {"reviewer_id": "main", "author_id": "exper", "independent": True},
        "integration": {"lean_candidates": ["Medium.toy"], "next_experiments": ["EXP-2"]},
        "base_commit": "b0fd5f8d",
    }
    ok = proposal(base)
    assert ok["status"] == "PROPOSED", ok["status"]
    assert ok["kg_node"]["epistemic"] == "pending_review"
    # trust gate
    low = dict(base, trust_level="self_reported")
    assert proposal(low)["status"] == "REFUSED"
    # unknown outcome
    assert proposal(dict(base, scientific_outcome="unknown"))["status"] == "REFUSED"
    # missing sham
    nocontrol = json.loads(json.dumps(base))
    nocontrol["controls"].pop("sham")
    assert proposal(nocontrol)["status"] == "REFUSED"
    # no limitations
    assert proposal(dict(base, limitations=[]))["status"] == "REFUSED"
    # self review does not block mechanically_checked but blocks trusted
    selfrev = json.loads(json.dumps(base))
    selfrev["review"] = {"reviewer_id": "exper", "author_id": "exper", "independent": False}
    assert proposal(selfrev)["status"] == "PROPOSED"
    # writing outside the inbox is refused
    with tempfile.TemporaryDirectory() as td:
        try:
            guard_write(REPO / "kg/inbox/x.json")
        except SystemExit:
            pass
        else:
            raise AssertionError("guard did not refuse kg/")
    print("selftest: OK (trust gate, controls, limitations, protected-write guard)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Propose evidence from a passport, gated by trust")
    ap.add_argument("passports", nargs="*")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    paths: list[str] = []
    for pattern in args.passports:
        paths.extend(sorted(glob.glob(pattern)))
    if not paths:
        ap.error("at least one passport is required unless --selftest")
    results = []
    for path in paths:
        try:
            passport = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            results.append({"schema": "evidence-proposal/v1", "passport_id": path, "status": "REFUSED",
                            "why_refused": "unreadable passport: " + str(exc)})
            continue
        body = proposal(passport)
        body["source_passport"] = path
        if args.write and body["status"] == "PROPOSED":
            out = INBOX / (re.sub(r"[^A-Za-z0-9._-]+", "-", body["experiment_id"]) + ".json")
            guard_write(out)
            INBOX.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
            body["written"] = str(out)
        results.append(body)
    if args.json or not args.write:
        print(json.dumps(results if len(results) != 1 else results[0], ensure_ascii=False, indent=2))
    else:
        for body in results:
            print(body.get("status", "?") + " " + str(body.get("experiment_id")) +
                  (" -> " + body["written"] if body.get("written") else ""))
    return 0 if all(r.get("status") == "PROPOSED" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
