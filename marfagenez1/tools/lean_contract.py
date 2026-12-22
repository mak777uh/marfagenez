#!/usr/bin/env python3
"""tools/lean_contract.py - validate lean-task/v2 and lean-result/v2 documents.

The repo already pins JSON Schemas in docs/agent/schemas/, but no checker exists
and adding a dependency on the jsonschema package is not acceptable here. This
module implements the subset of JSON Schema those two files actually use (type,
required, properties, additionalProperties, enum, const, pattern, minLength,
minItems, minProperties, uniqueItems, minimum, maximum, items, allOf, if/then,
contains) and then applies the project rules that are not expressible in schema:

  R001 forbidden axiom (sorryAx, Lean.ofReduceBool, Lean.trustCompiler)
  R002 result=proved needs at least one declaration and build status ok
  R003 relation formalizes needs semantic_audit_status=passed
  R004 declaration names must be unique across lean_declarations
  R005 result=refuted needs a counterexample
  R006 m_class=M3 needs at least one new consequence
  R007 task target_statement must not merely repeat research_question (warning)
  R008 every task variable symbol should have a unit (warning)
  R009 lean_declarations should be fully qualified (warning)

Usage:
    python3 tools/lean_contract.py --task docs/agent/templates/LEAN-TASK.example.json
    python3 tools/lean_contract.py --result docs/agent/templates/LEAN-RESULT.example.json
    python3 tools/lean_contract.py --task a.json --result b.json --json
    python3 tools/lean_contract.py --selftest

Exit 0 when there are no errors (warnings alone still exit 0).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "docs" / "agent" / "schemas"
TASK_SCHEMA = SCHEMAS / "lean-task-v2.schema.json"
RESULT_SCHEMA = SCHEMAS / "lean-result-v2.schema.json"

FORBIDDEN_AXIOMS = {"sorryAx", "Lean.ofReduceBool", "Lean.trustCompiler"}


# --------------------------------------------------------------------------- #
# JSON Schema subset
# --------------------------------------------------------------------------- #
def _is_type(value: Any, name: str) -> bool:
    if name == "null":
        return value is None
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "array":
        return isinstance(value, list)
    if name == "object":
        return isinstance(value, dict)
    return False


def schema_errors(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    errors: list[str] = []

    for sub in schema.get("allOf") or []:
        errors.extend(schema_errors(value, sub, path))

    if "if" in schema:
        condition = schema["if"]
        if not schema_errors(value, condition, path):
            errors.extend(schema_errors(value, schema.get("then") or {}, path))

    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {value!r}")

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in {schema['enum']}")

    declared = schema.get("type")
    if declared is not None:
        names = declared if isinstance(declared, list) else [declared]
        if not any(_is_type(value, name) for name in names):
            errors.append(f"{path}: expected type {declared}, got {type(value).__name__}")
            return errors

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: longer than maxLength {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: {value!r} does not match {schema['pattern']}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: below minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: above maximum {schema['maximum']}")

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: fewer than minItems {schema['minItems']}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: more than maxItems {schema['maxItems']}")
        if schema.get("uniqueItems"):
            seen: list[str] = []
            for item in value:
                key = json.dumps(item, sort_keys=True, ensure_ascii=False)
                if key in seen:
                    errors.append(f"{path}: duplicate item {key[:80]}")
                seen.append(key)
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                errors.extend(schema_errors(item, item_schema, f"{path}[{index}]"))
        contains = schema.get("contains")
        if isinstance(contains, dict) and not any(not schema_errors(item, contains, path) for item in value):
            errors.append(f"{path}: no item satisfies contains")

    if isinstance(value, dict):
        if "minProperties" in schema and len(value) < schema["minProperties"]:
            errors.append(f"{path}: fewer than minProperties {schema['minProperties']}")
        for name in schema.get("required") or []:
            if name not in value:
                errors.append(f"{path}: missing required property {name!r}")
        properties = schema.get("properties") or {}
        for name, sub in properties.items():
            if name in value:
                errors.extend(schema_errors(value[name], sub, f"{path}.{name}"))
        extra = schema.get("additionalProperties")
        if extra is False:
            for name in value:
                if name not in properties:
                    errors.append(f"{path}: unexpected property {name!r}")
        elif isinstance(extra, dict):
            for name in value:
                if name not in properties:
                    errors.extend(schema_errors(value[name], extra, f"{path}.{name}"))

    return errors


# --------------------------------------------------------------------------- #
# Project rules
# --------------------------------------------------------------------------- #
def task_errors(task: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if task.get("target_statement") and task.get("target_statement") == task.get("research_question"):
        warnings.append("R007: target_statement repeats research_question; state the theorem, not the question")
    symbols = {
        str(v.get("symbol"))
        for v in task.get("variables") or []
        if isinstance(v, dict) and v.get("symbol")
    }
    units = task.get("units") or {}
    for symbol in sorted(symbols):
        if symbol not in units:
            warnings.append(f"R008: variable {symbol!r} has no entry in units")
    if task.get("status") in {"ready", "claimed", "in_progress"} and not task.get("related_lean_declarations"):
        warnings.append("R008b: task is ready but names no related Lean declaration; duplicate check is manual")
    return errors, warnings


def result_errors(result: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    axioms = [str(item) for item in result.get("axioms_used") or []]
    bad = sorted(set(axioms) & FORBIDDEN_AXIOMS)
    if bad:
        errors.append(f"R001: forbidden axiom(s) declared: {bad}")

    declarations = [str(item) for item in result.get("lean_declarations") or []]
    if len(declarations) != len(set(declarations)):
        errors.append("R004: duplicate declaration names in lean_declarations")

    if result.get("result") == "proved":
        if not declarations:
            errors.append("R002: result=proved but lean_declarations is empty")
        if result.get("proof_build_status") != "ok":
            errors.append(f"R002: result=proved but proof_build_status={result.get('proof_build_status')!r}")

    if "formalizes" in (result.get("relation_types") or []) and result.get("semantic_audit_status") != "passed":
        errors.append("R003: relation formalizes requires semantic_audit_status=passed")

    if result.get("result") == "refuted" and not result.get("counterexamples"):
        errors.append("R005: result=refuted but no counterexample is recorded")

    if result.get("m_class") == "M3" and not result.get("new_consequences"):
        errors.append("R006: m_class=M3 but new_consequences is empty")

    for name in declarations:
        if not (name.startswith("Medium.") or name.startswith("Legacy.")):
            warnings.append(f"R009: declaration {name!r} is not fully qualified")

    if result.get("semantic_audit_status") == "passed" and not result.get("semantic_audit_reason"):
        errors.append("R003b: semantic audit passed without a reason")

    return errors, warnings


# --------------------------------------------------------------------------- #
# Entry points
# --------------------------------------------------------------------------- #
def check(document: Any, schema_path: Path, kind: str) -> dict[str, Any]:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors = schema_errors(document, schema)
    if isinstance(document, dict):
        extra_errors, warnings = (task_errors if kind == "task" else result_errors)(document)
        errors.extend(extra_errors)
    else:
        warnings = []
        errors.append("$: document is not a JSON object")
    return {
        "schema": "lean-contract-report/v1",
        "kind": kind,
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
    }


def selftest() -> int:
    task = json.loads((ROOT / "docs" / "agent" / "templates" / "LEAN-TASK.example.json").read_text(encoding="utf-8"))
    result = json.loads((ROOT / "docs" / "agent" / "templates" / "LEAN-RESULT.example.json").read_text(encoding="utf-8"))

    good_task = check(task, TASK_SCHEMA, "task")
    good_result = check(result, RESULT_SCHEMA, "result")

    bad_task = json.loads(json.dumps(task))
    bad_task["status"] = "ready"
    bad_task["target_statement"] = None
    bad_task["units"] = {}
    bad_task.pop("blocked_conditions")
    bad_task_report = check(bad_task, TASK_SCHEMA, "task")

    bad_result = json.loads(json.dumps(result))
    bad_result["axioms_used"] = ["sorryAx"]
    bad_result["proof_build_status"] = "failed"
    bad_result["lean_declarations"] = ["Medium.x", "Medium.x"]
    bad_result["semantic_audit_status"] = "pending"
    bad_result_report = check(bad_result, RESULT_SCHEMA, "result")

    codes = " ".join(bad_result_report["errors"])
    ok = (
        good_task["ok"] and good_result["ok"]
        and not bad_task_report["ok"] and not bad_result_report["ok"]
        and "R001" in codes and "R002" in codes and "R004" in codes and "R003" in codes
        and any("target_statement" in e for e in bad_task_report["errors"])
        and any("units" in e for e in bad_task_report["errors"])
    )
    print(f"selftest: {'OK' if ok else 'FAIL'}")
    if not ok:
        print(json.dumps({"task": bad_task_report, "result": bad_result_report}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, action="append", default=[])
    parser.add_argument("--result", type=Path, action="append", default=[])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.task and not args.result:
        parser.error("give at least one --task or --result")

    reports = []
    for path in args.task:
        reports.append(check(json.loads(path.read_text(encoding="utf-8")), TASK_SCHEMA, "task"))
    for path in args.result:
        reports.append(check(json.loads(path.read_text(encoding="utf-8")), RESULT_SCHEMA, "result"))

    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        for report in reports:
            print(f"=== {report['kind']} ===")
            print(f"  ok:       {report['ok']}")
            for item in report["errors"]:
                print(f"  ERROR    {item}")
            for item in report["warnings"]:
                print(f"  WARN     {item}")
    return 0 if all(report["ok"] for report in reports) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
