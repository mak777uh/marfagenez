#!/usr/bin/env python3
"""tools/lean_lab_handoff.py - turn accepted Lean links into testable lab candidates.

A theorem is not a prediction. This tool only exports a candidate when the link
carries an explicit lab_implication object with all required fields. Everything
else is reported as not_ready; nothing is invented and no experiment is published.

Required lab_implication fields:
    prediction   measurable statement, >= 20 characters
    observable   what is measured
    falsifier    what result would refute the prediction
    conditions   non-empty list of applicability conditions
    units        object mapping symbol -> unit (non-empty)

Optional: range, discriminating_against, protocol_hint.

Usage:
    python3 tools/lean_lab_handoff.py
    python3 tools/lean_lab_handoff.py --require-candidates
    python3 tools/lean_lab_handoff.py --selftest
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LINKS = ROOT / "lab" / "lean-formula-links.json"
ACCEPTED = {"main_accepted", "steward_reviewed", "accepted"}
REQUIRED = ("prediction", "observable", "falsifier", "conditions", "units")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_implication(value: Any) -> list[str]:
    missing: list[str] = []
    if not isinstance(value, dict):
        return ["lab_implication is not an object"]
    for field in REQUIRED:
        if field not in value or value[field] in (None, "", []):
            missing.append(field)
    prediction = value.get("prediction")
    if isinstance(prediction, str) and prediction.strip() and len(prediction.strip()) < 20:
        missing.append("prediction_too_short")
    conditions = value.get("conditions")
    if conditions is not None and not isinstance(conditions, list):
        missing.append("conditions_not_list")
    units = value.get("units")
    if units is not None and not isinstance(units, dict):
        missing.append("units_not_object")
    return sorted(set(missing))


def build_handoff(registry: dict[str, Any]) -> dict[str, Any]:
    ready: list[dict[str, Any]] = []
    not_ready: list[dict[str, Any]] = []
    for section in ("links", "adjacent", "weaker"):
        for entry in registry.get(section) or []:
            status = str(entry.get("review_status") or "")
            if status not in ACCEPTED:
                continue
            implication = entry.get("lab_implication")
            missing = validate_implication(implication)
            record = {
                "formula_id": entry.get("formula_id"),
                "declaration": entry.get("declaration"),
                "relation": entry.get("relation"),
                "review_status": status,
            }
            if missing:
                not_ready.append({**record, "missing": missing})
            else:
                ready.append({
                    **record,
                    "prediction": implication["prediction"],
                    "observable": implication["observable"],
                    "falsifier": implication["falsifier"],
                    "conditions": implication["conditions"],
                    "units": implication["units"],
                    "range": implication.get("range"),
                    "discriminating_against": implication.get("discriminating_against") or [],
                })
    return {
        "schema": "lean-lab-handoff/v1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "not_published_as_experiment": True,
        "candidates": ready,
        "not_ready": not_ready,
        "stats": {"accepted_links": len(ready) + len(not_ready), "ready": len(ready), "not_ready": len(not_ready)},
    }


def selftest() -> int:
    good = {
        "formula_id": "F-1", "declaration": "D", "relation": "formalizes",
        "review_status": "main_accepted",
        "lab_implication": {
            "prediction": "at p below pstar the energy margin is negative",
            "observable": "energy margin sign at fixed p",
            "falsifier": "positive margin below pstar",
            "conditions": ["p > 0", "parameters as listed"],
            "units": {"margin": "J/s"},
        },
    }
    bad = {"formula_id": "F-2", "declaration": "E", "relation": "formalizes",
           "review_status": "main_accepted", "lab_implication": {"prediction": "short"}}
    out = build_handoff({"links": [good, bad], "adjacent": [], "weaker": []})
    codes = {m for item in out["not_ready"] for m in item["missing"]}
    ok = out["stats"]["ready"] == 1 and out["stats"]["not_ready"] == 1
    ok = ok and {"observable", "falsifier", "conditions", "units", "prediction_too_short"} <= codes
    ok = ok and out["not_published_as_experiment"] is True
    print(f"selftest: {'OK' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--links", type=Path, default=LINKS)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--require-candidates", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()

    result = build_handoff(load_json(args.links))
    out = args.output or (ROOT / "lab" / "state" / "lean-handoff" / "handoff-latest.json")
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("=== lean_lab_handoff ===")
        print(f"  stats:      {result['stats']}")
        for item in result["not_ready"][:10]:
            print(f"    not ready: {item['declaration']} -> {item['formula_id']} missing={item['missing']}")
        print(f"  output:     {out}")
    if args.require_candidates and not result["candidates"]:
        print("  FAIL: no ready lab candidates", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
