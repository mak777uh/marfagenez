"""CLI adapter for the Verification Plane."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from lab.verification.plane import (
    REGISTRY_SCHEMA,
    TIERS,
    VerificationError,
    build_plan,
    explain_path,
    list_receipts,
    load_registry,
    run_selected,
    validate_registry,
    write_receipt,
)


def _print(value: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        print(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2))


def _plan_text(plan: dict[str, Any]) -> str:
    lines = [
        f"VERIFICATION PLAN {plan['status']}  tier={plan['tier']}",
        f"plan: {plan['plan_sha256']}",
        f"head: {plan['head_commit']}",
        f"trusted environment: {plan.get('trusted_environment_head', 'unknown')}",
        f"base: {plan['base_ref']} ({plan['base_commit'] or 'working-tree only'})",
        f"changes: {len(plan['changed_paths'])}; route coverage: {plan['routing_coverage_pct']:.1f}%",
        f"artifacts: {', '.join(plan['impacted_artifacts']) or '(none)'}",
        f"selected: {', '.join(plan['selected_checks']) or '(none)'}",
        f"deferred: {', '.join(plan['deferred_checks']) or '(none)'}",
        f"cache: {plan['cache_policy']}",
        f"legacy gate: {plan['legacy_gate_inventory'].get('invocation_count', 0)} invocations "
        f"({plan['legacy_gate_inventory'].get('preflight_count', 0)} preflight + "
        f"{plan['legacy_gate_inventory'].get('run_timed_count', 0)} timed + "
        f"{plan['legacy_gate_inventory'].get('direct_count', 0)} direct) / "
        f"{plan['legacy_gate_inventory'].get('section_count', 0)} sections "
        f"(opaque; full-gate owned)",
    ]
    for check_id, detail in plan.get("check_selection_reasons", {}).items():
        reasons = []
        for reason in detail.get("reasons", []):
            if reason["kind"] == "impacted_artifact":
                reasons.append("changed artifacts: " + ", ".join(reason["artifact_ids"]))
            elif reason["kind"] == "always_check":
                reasons.append("always check")
            elif reason["kind"] == "check_dependency":
                reasons.append("required by: " + ", ".join(reason["required_by_checks"]))
        if reasons:
            lines.append(f"WHY {check_id}: " + "; ".join(reasons))
    if plan["unmatched_paths"]:
        lines.append("UNMAPPED: " + ", ".join(plan["unmatched_paths"]))
    if plan["full_gate_required_paths"]:
        lines.append("FULL GATE REQUIRED: " + ", ".join(plan["full_gate_required_paths"]))
    if plan["manual_review_required"]:
        lines.append("HUMAN REVIEW: " + ", ".join(plan["manual_review_required"]))
    if plan["informational_paths"]:
        lines.append("informational: " + ", ".join(plan["informational_paths"]))
    for blocker in plan["blockers"]:
        lines.append(f"BLOCKER {blocker['code']}: {blocker['reason']}")
    lines.append(plan["interpretation"])
    return "\n".join(lines)


def _selftest_registry() -> dict[str, Any]:
    return {
        "schema": REGISTRY_SCHEMA,
        "version": 1,
        "artifacts": [
            {"id": "code", "kind": "code", "paths": ["src/**"], "depends_on": []},
        ],
        "checks": [
            {
                "id": "smoke",
                "tier": "smoke",
                "command": ["{python}", "-c", "print('ok')"],
                "watches": ["code"],
                "timeout_seconds": 5,
                "parallel_safe": True,
            },
        ],
        "always_checks": ["smoke"],
    }


def run_selftest(repo_root: Path) -> dict[str, Any]:
    """Validate the real registry and prove synthetic controls can fail.

    This is deliberately Git-independent and writes only to a temporary
    directory. It is a tool selftest, not a replacement for the canonical gate.
    """
    from lab.verification.plane import _run_one

    cases: list[dict[str, str]] = []

    def record(name: str, control) -> None:
        try:
            detail = control()
            cases.append({"name": name, "result": "PASS", "detail": detail})
        except Exception as exc:
            cases.append({
                "name": name,
                "result": "FAIL",
                "detail": f"{type(exc).__name__}: {exc}",
            })

    def real_registry() -> str:
        registry, registry_sha = load_registry(repo_root)
        return (
            f"valid registry sha256={registry_sha}; "
            f"artifacts={len(registry['artifacts'])}; checks={len(registry['checks'])}"
        )

    def registry_controls() -> str:
        document = _selftest_registry()
        validate_registry(document)
        planted = copy.deepcopy(document)
        planted["artifacts"][0]["depends_on"] = ["missing"]
        try:
            validate_registry(planted)
        except VerificationError as exc:
            if "unknown artifact dependencies" not in str(exc):
                raise
            return f"valid fixture accepted; planted defect rejected: {exc}"
        raise VerificationError("planted unknown artifact dependency was accepted")

    def execution_controls() -> str:
        with tempfile.TemporaryDirectory(prefix="marfagenez-verify-selftest-") as tmp:
            root = Path(tmp)

            def check(check_id: str, source: str, *, rc2: bool = False) -> dict[str, Any]:
                return {
                    "id": check_id,
                    "command": ["{python}", "-c", source],
                    "cwd": ".",
                    "timeout_seconds": 5,
                    "rc2_is_inconclusive": rc2,
                }

            passed = _run_one(root, check("clean", "print('selftest-ok')"), None)
            planted = _run_one(root, check("planted", "raise SystemExit(1)"), None)
            inconclusive = _run_one(
                root, check("inconclusive", "raise SystemExit(2)", rc2=True), None
            )
        observed = (passed["result"], planted["result"], inconclusive["result"])
        expected = ("PASS", "FAIL", "INCONCLUSIVE")
        if observed != expected:
            raise VerificationError(f"execution verdicts {observed}, expected {expected}")
        return "clean=PASS; planted failure=FAIL; rc2 with contract=INCONCLUSIVE"

    record("real repository registry", real_registry)
    record("registry positive and planted-negative controls", registry_controls)
    record("execution positive and planted-negative controls", execution_controls)
    result = "PASS" if all(case["result"] == "PASS" for case in cases) else "FAIL"
    return {
        "schema": "marfagenez.verification-selftest/v1",
        "result": result,
        "cases": cases,
        "boundary": (
            "Real registry validation plus synthetic controls only; "
            "not the canonical full gate or scientific review."
        ),
    }


def main(args, repo_root: Path) -> int:
    base = None if getattr(args, "no_base", False) else getattr(args, "base", "origin/master")
    try:
        if getattr(args, "selftest", False) or args.verify_action == "selftest":
            report = run_selftest(repo_root)
            _print(report, getattr(args, "json", False))
            return 0 if report["result"] == "PASS" else 1

        if args.verify_action is None:
            raise VerificationError(
                "verify action is required; choose a subcommand or use --selftest"
            )

        if args.verify_action == "plan":
            workspace_root = args.workspace_root
            if workspace_root is not None and not workspace_root.is_absolute():
                workspace_root = Path.cwd() / workspace_root
            workspace_root = (workspace_root or repo_root).resolve()
            plan = build_plan(
                workspace_root, base_ref=base, tier=args.tier,
                registry_root=repo_root,
            )
            if args.json:
                _print(plan, True)
            else:
                print(_plan_text(plan))
            return 2 if plan["status"] in {"BLOCKED", "ESCALATE"} else 0

        if args.verify_action == "explain":
            explanation = explain_path(repo_root, args.path)
            _print(explanation, args.json)
            return 2 if explanation["unmapped"] or explanation["requires_full_gate"] else 0

        if args.verify_action == "run":
            plan = build_plan(repo_root, base_ref=base, tier=args.tier)
            if args.plan_sha256 and args.plan_sha256 != plan["plan_sha256"]:
                raise VerificationError(
                    f"plan SHA mismatch: supplied {args.plan_sha256}, current {plan['plan_sha256']}"
                )
            receipt = run_selected(
                repo_root, plan, max_workers=args.max_workers
            )
            receipt_path = write_receipt(repo_root, receipt)
            output = {**receipt, "receipt_path": str(receipt_path.relative_to(repo_root))}
            _print(output, args.json)
            return 0 if receipt["result"] == "PASS" else 2 if receipt["result"] in {"PARTIAL", "INCONCLUSIVE", "BLOCKED", "ESCALATED"} else 1

        if args.verify_action == "inventory":
            from lab.verification.legacy_inventory import render_inventory
            inventory = render_inventory(
                repo_root, include_all=args.all, limit=args.limit
            )
            _print(inventory, args.json)
            return 0 if inventory.get("available") else 2

        if args.verify_action == "action-audit":
            from lab.verification.action_audit import render_action_audit
            report = render_action_audit(
                repo_root, include_all=args.all, limit=args.limit
            )
            _print(report, args.json)
            return 0 if (
                report["consistency"]["callsite_count_matches_legacy_inventory"]
                and report["consistency"]["counts_match_legacy_inventory"]
            ) else 2

        if args.verify_action == "actions":
            from lab.verification.contracts import action_registry_report
            report = action_registry_report(repo_root)
            _print(report, args.json)
            # VALID_EMPTY is intentional, but it is never described as migrated.
            return 0

        if args.verify_action == "receipts":
            rows = list_receipts(repo_root, args.limit)
            _print({"schema": "marfagenez.verification-receipt-list/v1", "receipts": rows}, args.json)
            return 0

        raise VerificationError(f"unknown verify action: {args.verify_action}")
    except (VerificationError, OSError, ValueError) as exc:
        print(f"VERIFICATION BLOCKED: {exc}", file=sys.stderr)
        return 2
