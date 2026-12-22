from __future__ import annotations

import json
import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path

from lab.verification.plane import (
    REGISTRY_SCHEMA,
    VerificationError,
    build_plan,
    collect_changes,
    explain_path,
    list_receipts,
    run_selected,
    validate_registry,
    write_receipt,
    load_registry,
    _requires_full_gate,
)
from lab.verification.legacy_inventory import inventory_text, render_inventory


def registry_fixture() -> dict:
    return {
        "schema": REGISTRY_SCHEMA,
        "version": 1,
        "always_checks": ["smoke"],
        "artifacts": [
            {"id": "code", "kind": "code", "paths": ["src/**"], "depends_on": []},
            {"id": "data", "kind": "data", "paths": ["kg/**"], "depends_on": []},
            {"id": "results", "kind": "data", "paths": ["results/**"],
             "depends_on": ["code", "data"]},
            {"id": "gate", "kind": "ci", "paths": ["checks/**", "run.sh"],
             "depends_on": []},
            {"id": "verification", "kind": "runtime", "paths": ["lab/verification/**"],
             "depends_on": []},
        ],
        "checks": [
            {"id": "smoke", "tier": "smoke",
             "command": ["{python}", "-c", "print('smoke')"],
             "watches": ["verification"], "timeout_seconds": 5, "parallel_safe": True},
            {"id": "code-check", "tier": "targeted",
             "command": ["{python}", "-c", "print('code')"],
             "watches": ["code"], "requires": ["smoke"],
             "timeout_seconds": 5, "parallel_safe": True},
            {"id": "data-check", "tier": "targeted",
             "command": ["{python}", "-c", "print('data')"],
             "watches": ["data"], "timeout_seconds": 5, "parallel_safe": True},
            {"id": "results-check", "tier": "integration",
             "command": ["{python}", "-c", "print('results')"],
             "watches": ["results"], "timeout_seconds": 5, "parallel_safe": True},
            {"id": "gate-check", "tier": "targeted",
             "command": ["{python}", "-c", "print('gate')"],
             "watches": ["gate"], "timeout_seconds": 5, "parallel_safe": True},
        ],
    }


class VerificationPlaneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "lab/verification").mkdir(parents=True)
        (self.root / "src").mkdir()
        (self.root / "kg").mkdir()
        (self.root / "results").mkdir()
        (self.root / "checks").mkdir()
        (self.root / "src/model.py").write_text("BASE = 1\n", encoding="utf-8")
        (self.root / "kg/nodes.jsonl").write_text("{}\n", encoding="utf-8")
        (self.root / "lab/verification/registry.json").write_text(
            json.dumps(registry_fixture(), sort_keys=True), encoding="utf-8"
        )
        self.git("init", "-q")
        self.git("config", "user.name", "Verification test")
        self.git("config", "user.email", "verification@example.invalid")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture base")
        self.base = self.git("rev-parse", "HEAD")

    def tearDown(self):
        worker = getattr(self, "worker_worktree", None)
        if worker is not None and worker.exists():
            subprocess.run(
                ["git", "-C", str(self.root), "worktree", "remove", "--force", str(worker)],
                check=False, capture_output=True, text=True,
            )
        self.tmp.cleanup()

    def git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.root), *args],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
        return result.stdout.strip()

    def test_repository_registry_marks_scientific_changes_for_human_review(self):
        root = Path(__file__).resolve().parents[2]
        registry, _ = load_registry(root)
        for artifact_id in (
            "literature_map", "experiment_results", "formula_links", "evidence_claims",
        ):
            self.assertTrue(registry["artifacts"][artifact_id]["manual_review"])

    def test_verification_runtime_changes_escalate_to_full_gate(self):
        for path in (
            "lab/verification/plane.py",
            "lab/verification/registry.json",
            "lab/cli/main.py",
            "lab/agent_environment.py",
            "lab/tests/test_verification_plane.py",
        ):
            self.assertTrue(_requires_full_gate(path), path)

    def test_registry_is_valid_and_always_check_is_enforced(self):
        registry = validate_registry(registry_fixture())
        self.assertTrue(registry["checks"]["smoke"]["always"])

    def test_duplicate_artifact_id_is_rejected(self):
        doc = registry_fixture()
        doc["artifacts"].append(dict(doc["artifacts"][0]))
        with self.assertRaisesRegex(VerificationError, "duplicate id"):
            validate_registry(doc)

    def test_unknown_artifact_dependency_is_rejected(self):
        doc = registry_fixture()
        doc["artifacts"][0]["depends_on"] = ["missing"]
        with self.assertRaisesRegex(VerificationError, "unknown artifact dependencies"):
            validate_registry(doc)

    def test_artifact_dependency_cycle_is_rejected(self):
        doc = registry_fixture()
        doc["artifacts"][0]["depends_on"] = ["results"]
        with self.assertRaisesRegex(VerificationError, "artifact dependency cycle"):
            validate_registry(doc)

    def test_unknown_check_dependency_is_rejected(self):
        doc = registry_fixture()
        doc["checks"][1]["requires"] = ["not-registered"]
        with self.assertRaisesRegex(VerificationError, "unknown check dependencies"):
            validate_registry(doc)

    def test_check_dependency_cycle_is_rejected(self):
        doc = registry_fixture()
        doc["checks"][1]["tier"] = "integration"
        doc["checks"][1]["tier"] = "integration"
        doc["checks"][1]["requires"] = ["results-check"]
        doc["checks"][3]["requires"] = ["code-check"]
        with self.assertRaisesRegex(VerificationError, "check dependency cycle"):
            validate_registry(doc)

    def test_unknown_command_executable_is_rejected(self):
        doc = registry_fixture()
        doc["checks"][0]["command"] = ["bash", "-c", "echo unsafe"]
        with self.assertRaisesRegex(VerificationError, "not in the trusted adapter allowlist"):
            validate_registry(doc)

    def test_unsafe_path_glob_is_rejected(self):
        doc = registry_fixture()
        doc["artifacts"][0]["paths"] = ["../outside/**"]
        with self.assertRaisesRegex(VerificationError, "safe relative glob"):
            validate_registry(doc)

    def test_change_to_code_activates_downstream_result_checks(self):
        (self.root / "src/model.py").write_text("BASE = 2\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base, tier="integration")
        self.assertEqual(plan["status"], "READY")
        self.assertEqual(
            plan["impacted_artifacts"], ["code", "results"]
        )
        self.assertIn("code-check", plan["selected_checks"])
        self.assertIn("results-check", plan["selected_checks"])

    def test_data_change_activates_downstream_result_checks(self):
        (self.root / "kg/nodes.jsonl").write_text('{"id":"C-1"}\n', encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base, tier="integration")
        self.assertEqual(plan["impacted_artifacts"], ["data", "results"])
        self.assertIn("data-check", plan["selected_checks"])
        self.assertIn("results-check", plan["selected_checks"])

    def test_targeted_tier_reports_integration_check_as_deferred(self):
        (self.root / "src/model.py").write_text("BASE = 3\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base, tier="targeted")
        self.assertIn("results-check", plan["deferred_checks"])
        self.assertNotIn("results-check", plan["selected_checks"])

    def test_unmapped_executable_change_blocks_selective_pass(self):
        (self.root / "tools_new.py").write_text("print('unmapped')\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base)
        self.assertEqual(plan["status"], "BLOCKED")
        self.assertEqual(plan["unmatched_paths"], ["tools_new.py"])

    def test_unmapped_scientific_data_change_blocks_selective_pass(self):
        path = self.root / "literature/unregistered/new-experiment.csv"
        path.parent.mkdir(parents=True)
        path.write_text("x,y\n1,2\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base)
        self.assertEqual(plan["status"], "BLOCKED")
        self.assertIn("literature/unregistered/new-experiment.csv", plan["unmatched_paths"])

    def test_unmapped_lab_configuration_path_blocks_selective_pass(self):
        (self.root / "lab/new-policy.json").write_text('{"mode":"new"}\\n', encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base)
        self.assertEqual(plan["status"], "BLOCKED")
        self.assertEqual(plan["unmatched_paths"], ["lab/new-policy.json"])

    def test_unmapped_scientific_documentation_path_blocks_selective_pass(self):
        docs = self.root / "docs"
        docs.mkdir()
        (docs / "new-finding.md").write_text("# New scientific claim\\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base)
        self.assertEqual(plan["status"], "BLOCKED")
        self.assertEqual(plan["unmatched_paths"], ["docs/new-finding.md"])

    def test_gate_change_requires_full_gate(self):
        (self.root / "checks/new_check.py").write_text("print('check')\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base)
        self.assertEqual(plan["status"], "ESCALATE")
        self.assertEqual(plan["full_gate_required_paths"], ["checks/new_check.py"])

    def test_run_sh_change_requires_full_gate(self):
        (self.root / "run.sh").write_text("# changed\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base)
        self.assertEqual(plan["status"], "ESCALATE")
        self.assertIn("run.sh", plan["full_gate_required_paths"])

    def test_untracked_and_deleted_paths_are_included(self):
        new_path = self.root / "src/new.py"
        new_path.write_text("x = 1\n", encoding="utf-8")
        (self.root / "kg/nodes.jsonl").unlink()
        changes = collect_changes(self.root, self.base)
        by_path = {row["path"]: row["status"] for row in changes["changed_paths"]}
        self.assertEqual(by_path["src/new.py"], "A")
        self.assertEqual(by_path["kg/nodes.jsonl"], "D")

    def test_no_change_plan_still_contains_smoke_check(self):
        plan = build_plan(self.root, base_ref=self.base)
        self.assertEqual(plan["status"], "NO_CHANGES")
        self.assertEqual(plan["selected_checks"], ["smoke"])

    def test_plan_hash_is_deterministic_for_identical_tree(self):
        (self.root / "src/model.py").write_text("BASE = 7\n", encoding="utf-8")
        first = build_plan(self.root, base_ref=self.base)
        second = build_plan(self.root, base_ref=self.base)
        self.assertEqual(first["plan_sha256"], second["plan_sha256"])

    def test_legacy_inventory_records_exact_preflight_commands_without_executing(self):
        run_sh = """#!/bin/bash
do_test() {
  preflight_check sample python3 checks/sample.py --selftest
  preflight_check quoted python3 tools/example.py --arg "value with spaces" # comment
}
do_lab() {
  preflight_check sample python3 checks/duplicate.py
}
"""
        result = inventory_text(run_sh)
        self.assertEqual(result["preflight_count"], 3)
        self.assertEqual(result["unique_labels"], 2)
        self.assertEqual(result["duplicate_labels"], ["sample"])
        self.assertEqual(result["section_count"], 2)
        quoted = next(x for x in result["checks"] if x["label"] == "quoted")
        self.assertEqual(quoted["argv"], ["python3", "tools/example.py", "--arg", "value with spaces"])
        self.assertEqual(quoted["routing_status"], "legacy_opaque")
        self.assertFalse(quoted["cacheable"])

    def test_legacy_inventory_captures_timed_and_direct_invocations_without_execution(self):
        run_sh = """#!/bin/bash
do_example() {
  run_timed "sample.py" python3 checks/sample.py --selftest || { echo FAIL; }
  python3 tools/example.py --strict
  bash tools/example.sh
}
"""
        result = inventory_text(run_sh)
        self.assertEqual(result["preflight_count"], 0)
        self.assertEqual(result["run_timed_count"], 1)
        self.assertEqual(result["direct_count"], 2)
        self.assertEqual(result["invocation_count"], 3)
        timed = next(x for x in result["checks"] if x["kind"] == "run_timed")
        self.assertEqual(timed["argv"], ["python3", "checks/sample.py", "--selftest"])
        self.assertFalse(any(x["cacheable"] for x in result["checks"]))

    def test_inventory_defaults_to_bounded_command_listing(self):
        run_sh = "\n".join(
            f"preflight_check check_{i} python3 checks/check_{i}.py"
            for i in range(30)
        )
        (self.root / "run.sh").write_text(run_sh, encoding="utf-8")
        result = render_inventory(self.root, limit=5)
        self.assertEqual(result["preflight_count"], 30)
        self.assertEqual(len(result["checks"]), 5)
        self.assertTrue(result["checks_truncated"])

    def test_worker_worktree_can_be_planned_with_canonical_registry(self):
        worker = self.root.parent / (self.root.name + "-worker")
        self.git("worktree", "add", "--detach", str(worker), self.base)
        self.worker_worktree = worker
        (worker / "src/model.py").write_text("BASE = 42\n", encoding="utf-8")
        plan = build_plan(
            worker, base_ref=self.base, tier="integration",
            registry_root=self.root,
        )
        self.assertEqual(plan["status"], "READY")
        self.assertEqual(plan["trusted_registry_root"], str(self.root))
        self.assertEqual(plan["head_commit"], self.base)
        self.assertIn("code", plan["impacted_artifacts"])

    def test_worker_worktree_plan_cannot_execute_in_candidate_checkout(self):
        worker = self.root.parent / (self.root.name + "-worker")
        self.git("worktree", "add", "--detach", str(worker), self.base)
        self.worker_worktree = worker
        (worker / "src/model.py").write_text("BASE = 43\n", encoding="utf-8")
        plan = build_plan(
            worker, base_ref=self.base, tier="integration",
            registry_root=self.root,
        )
        with self.assertRaisesRegex(
            VerificationError, "candidate worktrees are plan-only"
        ):
            run_selected(worker, plan, registry_root=self.root)

    def test_changed_symlink_path_blocks_selective_plan(self):
        outside = self.root.parent / (self.root.name + "-outside")
        outside.mkdir()
        (outside / "new.py").write_text("print('outside')\n", encoding="utf-8")
        link = self.root / "src-link"
        link.symlink_to(outside, target_is_directory=True)
        plan = build_plan(self.root, base_ref=self.base)
        self.assertEqual(plan["status"], "BLOCKED")
        blocker = next(x for x in plan["blockers"] if x["code"] == "changed_symlink")
        self.assertIn("src-link", blocker["paths"])
        link.unlink()
        (outside / "new.py").unlink()
        outside.rmdir()

    def test_explain_path_shows_downstream_dependencies(self):
        result = explain_path(self.root, "src/model.py")
        self.assertEqual(result["artifacts"], ["code"])
        self.assertEqual(result["downstream_artifacts"], ["results"])
        self.assertIn("results-check", result["checks"])

    def test_lean_command_expands_changed_module_paths(self):
        from lab.verification.plane import _resolve_command
        check = {
            "id": "lean", "command": ["{python}", "tools/lean_impact.py",
                                      "--changed", "{changed:lean}", "--run", "fast"]
        }
        command = _resolve_command(
            check, self.root, self.base,
            [{"path": "laws/Medium/A.lean", "status": "M"},
             {"path": "src/model.py", "status": "M"}],
        )
        self.assertEqual(command[-3:], ["laws/Medium/A.lean", "--run", "fast"])

    def test_selective_runner_executes_registered_argv(self):
        (self.root / "src/model.py").write_text("BASE = 10\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base, tier="integration")
        receipt = run_selected(self.root, plan, max_workers=2)
        self.assertEqual(receipt["result"], "PASS")
        self.assertEqual(receipt["summary"]["passed"], 3)
        self.assertEqual(receipt["checks"][0]["id"], "smoke")
        self.assertEqual(
            receipt["provenance"]["completeness"],
            "partial; command outputs are hashed but file inputs/outputs are not yet declared",
        )
        self.assertEqual(receipt["execution_environment"]["platform"], sys.platform)
        self.assertRegex(receipt["checks"][0]["stdout_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(receipt["checks"][0]["stderr_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(receipt["checks"][0]["working_directory"], ".")

    def test_targeted_receipt_is_partial_when_integration_checks_are_deferred(self):
        (self.root / "src/model.py").write_text("BASE = 10\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base, tier="targeted")
        receipt = run_selected(self.root, plan, max_workers=2)
        self.assertEqual(receipt["result"], "PARTIAL")
        self.assertIn("results-check", receipt["deferred_checks"])

    def test_runner_refuses_stale_working_tree(self):
        (self.root / "src/model.py").write_text("BASE = 11\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base)
        (self.root / "src/model.py").write_text("BASE = 12\n", encoding="utf-8")
        with self.assertRaisesRegex(VerificationError, "working tree changed after planning"):
            run_selected(self.root, plan)

    def test_human_review_plan_runs_mechanical_checks_but_never_returns_pass(self):
        document = registry_fixture()
        next(item for item in document["artifacts"] if item["id"] == "results")["manual_review"] = True
        (self.root / "lab/verification/registry.json").write_text(
            json.dumps(document, sort_keys=True), encoding="utf-8"
        )
        self.git("add", "lab/verification/registry.json")
        self.git("commit", "-qm", "manual review baseline")
        self.base = self.git("rev-parse", "HEAD")
        (self.root / "src/model.py").write_text("BASE = 12\\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base, tier="integration")
        self.assertEqual(plan["status"], "ESCALATE")
        self.assertEqual(plan["manual_review_required"], ["results"])
        receipt = run_selected(self.root, plan, max_workers=2)
        self.assertEqual(receipt["result"], "ESCALATED")
        self.assertEqual(receipt["summary"]["passed"], 3)

    def test_runner_refuses_gate_escalation(self):
        (self.root / "run.sh").write_text("# changed\n", encoding="utf-8")
        plan = build_plan(self.root, base_ref=self.base)
        with self.assertRaisesRegex(VerificationError, "full-gate escalation"):
            run_selected(self.root, plan)

    def test_inconclusive_exit_code_is_not_green(self):
        from lab.verification.plane import _run_one
        check = {
            "id": "inconclusive", "command": ["{python}", "-c", "raise SystemExit(2)"],
            "cwd": ".", "timeout_seconds": 5, "rc2_is_inconclusive": True,
        }
        result = _run_one(self.root, check, self.base)
        self.assertEqual(result["result"], "INCONCLUSIVE")
        self.assertEqual(result["returncode"], 2)

    def test_receipt_is_immutable_and_listable(self):
        plan = {"plan_sha256": "a" * 64}
        receipt = {
            "schema": "marfagenez.verification-receipt/v1",
            "plan_sha256": plan["plan_sha256"],
            "head_commit": self.base,
            "result": "PASS",
            "summary": {"passed": 1},
        }
        path = write_receipt(self.root, receipt)
        self.assertTrue(path.is_file())
        self.assertEqual(write_receipt(self.root, receipt), path)
        changed_receipt = {**receipt, "result": "FAIL"}
        with self.assertRaisesRegex(
            VerificationError, "immutable receipt already exists"
        ):
            write_receipt(self.root, changed_receipt)
        rows = list_receipts(self.root)
        self.assertEqual(rows[0]["plan_sha256"], plan["plan_sha256"])

    def test_symlinked_receipt_directory_is_refused(self):
        state = self.root / "lab/state"
        state.parent.mkdir(parents=True, exist_ok=True)
        outside = self.root / "outside"
        outside.mkdir()
        state.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(VerificationError, "symlink receipt parent"):
            write_receipt(self.root, {"plan_sha256": "b" * 64})


class RepositoryVerificationContractTests(unittest.TestCase):
    def test_research_cycle_paths_route_to_the_focused_suite(self):
        root = Path(__file__).resolve().parents[2]
        for path in ("lab/research_cycle.py", "lab/tests/test_research_cycle.py"):
            with self.subTest(path=path):
                result = explain_path(root, path)
                self.assertFalse(result["unmapped"])
                self.assertIn("research_cycle", result["artifacts"])
                self.assertIn("research-cycle-unit", result["checks"])
                self.assertFalse(result["requires_full_gate"])
        registry, _ = load_registry(root)
        command = registry["checks"]["research-cycle-unit"]["command"]
        self.assertEqual(
            command,
            ["{python}", "-m", "unittest", "-q", "lab.tests.test_research_cycle"],
        )

    def test_verify_selftest_supports_flag_and_subcommand(self):
        root = Path(__file__).resolve().parents[2]
        for argv in (("verify", "--selftest"), ("verify", "selftest", "--json")):
            with self.subTest(argv=argv):
                proc = subprocess.run(
                    [sys.executable, "lab/cli/main.py", *argv],
                    cwd=root, capture_output=True, text=True, check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                report = json.loads(proc.stdout)
                self.assertEqual(report["result"], "PASS")
                self.assertTrue(all(case["result"] == "PASS" for case in report["cases"]))
                execution = next(
                    case for case in report["cases"]
                    if case["name"] == "execution positive and planted-negative controls"
                )
                self.assertIn("planted failure=FAIL", execution["detail"])

    def test_verify_selftest_is_wired_into_canonical_and_fast_gates(self):
        root = Path(__file__).resolve().parents[2]
        command = "python3 lab/cli/main.py verify selftest --json"
        run_text = (root / "run.sh").read_text(encoding="utf-8")
        lab_body = run_text.split("do_lab() {", 1)[1].split("\n}", 1)[0]
        self.assertIn(command, lab_body)
        self.assertLess(
            lab_body.index(command),
            lab_body.index("python3 -m unittest discover -s lab/tests -t ."),
        )
        self.assertIn("FAIL: Verification Plane selftest rc=", lab_body)
        workflow = (root / ".github" / "workflows" / "verify-fast.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn(command, workflow)

    def test_selftest_fail_closed_when_the_real_registry_is_invalid(self):
        from lab.verification.cli import run_selftest

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry_dir = root / "lab" / "verification"
            registry_dir.mkdir(parents=True)
            document = registry_fixture()
            document["artifacts"][0]["depends_on"] = ["missing"]
            (registry_dir / "registry.json").write_text(
                json.dumps(document), encoding="utf-8"
            )
            report = run_selftest(root)
        self.assertEqual(report["result"], "FAIL")
        real = next(case for case in report["cases"] if case["name"] == "real repository registry")
        self.assertEqual(real["result"], "FAIL")
        self.assertIn("unknown artifact dependencies", real["detail"])

    def test_verify_without_an_action_is_refused(self):
        root = Path(__file__).resolve().parents[2]
        proc = subprocess.run(
            [sys.executable, "lab/cli/main.py", "verify"],
            cwd=root, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("verify action is required", proc.stderr)


if __name__ == "__main__":
    unittest.main()
