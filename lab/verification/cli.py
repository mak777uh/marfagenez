"""CLI adapter for the Verification Plane."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from lab.verification.plane import (
    TIERS,
    VerificationError,
    build_plan,
    explain_path,
    list_receipts,
    run_selected,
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


def main(args, repo_root: Path) -> int:
    base = None if getattr(args, "no_base", False) else getattr(args, "base", "origin/master")
    try:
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
