from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path

from lab.verification.action_audit import audit_text, build_action_audit
from lab.verification.plane import REGISTRY_SCHEMA, _selection_reasons, validate_registry
from lab.agent_environment import _verification_frontier
import subprocess
from lab.verification.contracts import (
    ACTIONS_SCHEMA,
    ActionContractError,
    action_registry_report,
    validate_action_registry,
)

def minimal_action(**overrides):
    action = {
        "id": "python.check-a",
        "version": 1,
        "kind": "check",
        "executor": "python",
        "argv": ["checks/a.py", "--strict"],
        "requires": [],
        "requires": [],
        "inputs": [{"path": "checks/a.py", "mode": "content"}],
        "outputs": [{"path": "lab/state/audit/a.json", "kind": "audit_report"}],
        "toolchain": {"python": "3.14"},
        "environment": {},
        "effect_class": "read_only",
        "determinism": "deterministic",
        "resources": {"parallel_safe": True, "group": "python-read-only"},
        "timeout_seconds": 30,
        "obligations": {"triggers": ["artifact:check-a"], "human_review": False},
        "result_semantics": {"exit_codes": {"0": "PASS", "1": "FAIL", "2": "INCONCLUSIVE"}},
        "cache_policy": "content_addressed_candidate",
        "review_status": "reviewed",
    }
    action.update(overrides)
    return action

class LegacyActionAuditTests(unittest.TestCase):
    def test_groups_exact_argv_but_preserves_each_callsite_context(self):
        source = """
do_probe() {
  section "Probe contracts"
  preflight_check probe python3 checks/probe.py --selftest
  run_timed "probe" python3 checks/probe.py --selftest
  python3 checks/probe.py --selftest
}
"""
        report = audit_text(source)
        self.assertTrue(report["consistency"]["callsite_count_matches_legacy_inventory"])
        self.assertEqual(report["callsite_count"], 3)
        self.assertEqual(report["action_candidate_count"], 1)
        group = report["action_candidates"][0]
        self.assertEqual(group["callsite_count"], 3)
        self.assertEqual(set(group["wrappers"]), {"preflight_check", "run_timed", "shell_direct"})
        self.assertEqual(set(group["sections"]), {"Probe contracts"})
        self.assertEqual(set(group["functions"]), {"do_probe"})
        self.assertFalse(group["migration_eligible"])
        self.assertEqual(len(group["callsites"]), 3)

    def test_shell_control_and_runtime_variables_are_opaque(self):
        source = r"""
do_probe() {
  preflight_check variable python3 "$ROOT/checks/a.py"
  run_timed "pipeline" python3 checks/b.py | tee /tmp/b.log
  run_timed "branch" python3 checks/c.py || { echo "LANE1_FAIL"; bad=1; }
}
"""
        report = audit_text(source)
        self.assertEqual(report["callsite_count"], 3)
        self.assertEqual(report["action_candidate_count"], 3)
        for group in report["action_candidates"]:
            self.assertTrue(group["opaque"])
            self.assertFalse(group["migration_eligible"])
            self.assertIsNone(group["argv_candidate"])
        features = {feature for row in report["callsite_records"] for feature in row["shell_features"]}
        self.assertIn("runtime_variable_expansion", features)
        self.assertIn("shell_operator:|", features)
        self.assertIn("shell_operator:||", features)

    def test_report_counts_match_legacy_inventory_counts(self):
        source = """
preflight_check a python3 checks/a.py
run_timed "b" cargo test --manifest-path core/Cargo.toml
python3 tools/c.py --check
"""
        report = audit_text(source)
        self.assertEqual(report["counts_by_kind"], {"preflight": 1, "run_timed": 1, "direct": 1})
        self.assertTrue(report["consistency"]["counts_match_legacy_inventory"])
        self.assertFalse(report["review_status"].startswith("reviewed"))

    def test_unparsed_shell_construct_is_never_promoted(self):
        source = """run_timed "here" python3 - <<'PY'
print(1)
PY
"""
        report = audit_text(source)
        self.assertEqual(report["callsite_count"], 1)
        row = report["callsite_records"][0]
        self.assertTrue(row["shell_features"])
        self.assertFalse(report["action_candidates"][0]["migration_eligible"])

class ActionContractTests(unittest.TestCase):
    def test_empty_registry_is_valid_but_explicitly_empty(self):
        doc = {"schema": ACTIONS_SCHEMA, "version": 1, "actions": []}
        validated = validate_action_registry(doc)
        self.assertEqual(validated["action_count"], 0)

    def test_complete_reviewed_action_contract_is_valid(self):
        doc = {"schema": ACTIONS_SCHEMA, "version": 1, "actions": [minimal_action()]}
        validated = validate_action_registry(doc)
        self.assertEqual(validated["action_count"], 1)
        self.assertEqual(validated["cache_candidate_count"], 1)

    def test_missing_input_contract_is_rejected(self):
        action = minimal_action()
        action.pop("inputs")
        with self.assertRaisesRegex(ActionContractError, "inputs must be an array"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1, "actions": [action]})

    def test_path_traversal_in_input_is_rejected(self):
        action = minimal_action()
        action["inputs"] = [{"path": "checks/../../outside.py", "mode": "content"}]
        with self.assertRaisesRegex(ActionContractError, "safe relative path"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1, "actions": [action]})

    def test_nondeterministic_action_cannot_be_a_cache_candidate(self):
        action = minimal_action(determinism="seeded")
        with self.assertRaisesRegex(ActionContractError, "must be deterministic"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1, "actions": [action]})

    def test_external_side_effect_action_cannot_be_a_cache_candidate(self):
        action = minimal_action(effect_class="external_side_effects")
        with self.assertRaisesRegex(ActionContractError, "bounded effects"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1, "actions": [action]})

    def test_zero_exit_must_explicitly_mean_pass(self):
        action = minimal_action(result_semantics={"exit_codes": {"0": "INCONCLUSIVE", "1": "FAIL"}})
        with self.assertRaisesRegex(ActionContractError, "exit code 0"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1, "actions": [action]})

    def test_unreviewed_candidate_cannot_enter_action_registry(self):
        action = minimal_action(review_status="unreviewed")
        with self.assertRaisesRegex(ActionContractError, "must be reviewed"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1, "actions": [action]})

    def test_duplicate_action_ids_are_rejected(self):
        action = minimal_action(cache_policy="disabled")
        duplicate = dict(action)
        with self.assertRaisesRegex(ActionContractError, "duplicate action id"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1,
                                      "actions": [action, duplicate]})

    def test_registry_report_does_not_claim_migration_when_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "lab/verification/actions.json"
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps({"schema": ACTIONS_SCHEMA, "version": 1, "actions": []}),
                              encoding="utf-8")
            report = action_registry_report(root)
            self.assertEqual(report["status"], "VALID_EMPTY")
            self.assertEqual(report["action_count"], 0)
            self.assertIn("no legacy action", report["interpretation"])

if __name__ == "__main__":
    unittest.main()


class SelectionReasonTests(unittest.TestCase):
    def test_plan_can_explain_direct_and_dependency_triggers(self):
        def check(check_id, watches, requires=None, always=False):
            return {
                "id": check_id, "tier": "smoke",
                "command": ["python3", "-c", "pass"],
                "watches": watches, "requires": requires or [],
                "timeout_seconds": 10, "parallel_safe": True, "always": always,
            }
        registry = validate_registry({
            "schema": REGISTRY_SCHEMA, "version": 1,
            "artifacts": [
                {"id": "code", "kind": "code", "paths": ["src/**"], "depends_on": []},
            ],
            "checks": [
                check("foundation-check", []),
                check("code-check", ["code"], ["foundation-check"]),
                check("always-check", [], always=True),
            ],
        })
        reasons = _selection_reasons(
            registry, {"code"}, ["foundation-check", "code-check", "always-check"], []
        )
        self.assertEqual(reasons["code-check"]["direct_artifacts"], ["code"])
        self.assertIn("impacted_artifact", {x["kind"] for x in reasons["code-check"]["reasons"]})
        self.assertEqual(reasons["foundation-check"]["required_by_checks"], ["code-check"])
        self.assertIn("check_dependency", {x["kind"] for x in reasons["foundation-check"]["reasons"]})
        self.assertIn("always_check", {x["kind"] for x in reasons["always-check"]["reasons"]})


class LiveRunShAuditTests(unittest.TestCase):
    def test_live_run_sh_callsite_coverage_is_complete_and_never_auto_promoted(self):
        root = Path(__file__).resolve().parents[2]
        report = build_action_audit(root)
        self.assertEqual(report["callsite_count"], 422)
        self.assertEqual(report["legacy_inventory_counts"], {
            "preflight": 302, "run_timed": 53, "direct": 67, "sections": 52,
        })
        self.assertTrue(report["consistency"]["callsite_count_matches_legacy_inventory"])
        self.assertTrue(report["consistency"]["counts_match_legacy_inventory"])
        selftest_calls = [
            row for row in report["callsite_records"]
            if row["command_text"] == "python3 lab/cli/main.py verify selftest --json"
        ]
        self.assertEqual(len(selftest_calls), 1)
        selftest = selftest_calls[0]
        self.assertEqual(selftest["function"], "do_lab")
        self.assertEqual(selftest["section"], "Lab: тесты control plane (lab/tests)")
        self.assertEqual(selftest["argv_prefix"], [
            "python3", "lab/cli/main.py", "verify", "selftest", "--json",
        ])
        self.assertIsNone(selftest["parse_error"])
        self.assertEqual(selftest["contract_status"], "unreviewed")
        self.assertFalse(selftest["cacheable"])
        self.assertEqual(
            sum(group["callsite_count"] for group in report["action_candidates"]),
            report["callsite_count"],
        )
        self.assertTrue(all(not group["migration_eligible"] for group in report["action_candidates"]))
        self.assertTrue(all(not row["cacheable"] for row in report["callsite_records"]))
        helper_calls = [row for row in report["callsite_records"] if row["function"] == "exp_lane1"]
        self.assertTrue(helper_calls)
        self.assertTrue(all(row["section"] is None for row in helper_calls))
        self.assertTrue(all(
            row["section_context_status"] == "not_resolved_from_current_function"
            for row in helper_calls
        ))
        self.assertEqual(len({row["id"] for row in report["callsite_records"]}),
                         report["callsite_count"])


class AgentVerificationFrontierTests(unittest.TestCase):
    def test_frontier_is_compiled_from_current_registry_and_never_grants_worker_execution(self):
        root = Path(__file__).resolve().parents[2]
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        frontier = _verification_frontier(root, root, head, coordinator=False)
        self.assertEqual(frontier["status"], "NO_CHANGES")
        self.assertFalse(frontier["worker_execution_allowed"])
        self.assertFalse(frontier["coordinator_may_run_registered_plan"])
        self.assertEqual(frontier["changed_path_count"], 0)
        self.assertIn("does not grant capabilities", frontier["interpretation"])


    def test_frontier_unavailability_is_not_reported_as_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frontier = _verification_frontier(root, root, "missing-commit", coordinator=False)
        self.assertEqual(frontier["status"], "UNAVAILABLE")
        self.assertFalse(frontier["actionable"])
        self.assertFalse(frontier["worker_execution_allowed"])
        self.assertFalse(frontier["coordinator_may_run_registered_plan"])


class ActionDependencyGraphTests(unittest.TestCase):
    def test_unknown_action_prerequisite_is_rejected(self):
        action = minimal_action(requires=["missing-action"], cache_policy="disabled")
        with self.assertRaisesRegex(ActionContractError, "unknown actions"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1, "actions": [action]})

    def test_action_dependency_cycle_is_rejected(self):
        first = minimal_action(
            id="first", requires=["second"], cache_policy="disabled",
            inputs=[{"path": "checks/first.py", "mode": "content"}],
            outputs=[{"path": "results/first.json", "kind": "result"}],
        )
        second = minimal_action(
            id="second", requires=["first"], cache_policy="disabled",
            inputs=[{"path": "checks/second.py", "mode": "content"}],
            outputs=[{"path": "results/second.json", "kind": "result"}],
        )
        with self.assertRaisesRegex(ActionContractError, "dependency cycle"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1,
                                      "actions": [first, second]})

    def test_exact_output_input_match_derives_producer_dependency(self):
        producer = minimal_action(
            id="producer",
            inputs=[{"path": "checks/producer.py", "mode": "content"}],
            outputs=[{"path": "results/shared.json", "kind": "dataset"}],
            cache_policy="disabled",
        )
        consumer = minimal_action(
            id="consumer",
            inputs=[{"path": "results/shared.json", "mode": "content"}],
            outputs=[{"path": "reports/consumer.json", "kind": "report"}],
            cache_policy="disabled",
        )
        validated = validate_action_registry({
            "schema": ACTIONS_SCHEMA, "version": 1, "actions": [producer, consumer]
        })
        self.assertEqual(validated["dependencies"]["producer"], [])
        self.assertEqual(validated["dependencies"]["consumer"], ["producer"])

    def test_two_actions_cannot_claim_the_same_output_path(self):
        first = minimal_action(id="first", cache_policy="disabled")
        second = minimal_action(id="second", cache_policy="disabled")
        with self.assertRaisesRegex(ActionContractError, "declared by both"):
            validate_action_registry({"schema": ACTIONS_SCHEMA, "version": 1,
                                      "actions": [first, second]})


    def test_helper_section_is_not_guessed_from_the_callers_lexical_position(self):
        source = """
do_parent() {
  section "Parent section"
  do_helper
}
do_helper() {
  python3 checks/helper.py
}
"""
        report = audit_text(source)
        row = report["callsite_records"][0]
        self.assertEqual(row["function"], "do_helper")
        self.assertIsNone(row["section"])
        self.assertEqual(row["section_context_status"], "not_resolved_from_current_function")
        self.assertEqual(report["action_candidates"][0]["section_context_unresolved_callsites"], 1)


class ActionRegistryReportTests(unittest.TestCase):
    def test_report_exposes_derived_dependency_graph_and_topological_layers(self):
        producer = minimal_action(
            id="producer",
            inputs=[{"path": "checks/producer.py", "mode": "content"}],
            outputs=[{"path": "results/shared.json", "kind": "dataset"}],
            cache_policy="disabled",
        )
        consumer = minimal_action(
            id="consumer",
            inputs=[{"path": "results/shared.json", "mode": "content"}],
            outputs=[{"path": "reports/consumer.json", "kind": "report"}],
            cache_policy="disabled",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "lab/verification/actions.json"
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps({
                "schema": ACTIONS_SCHEMA, "version": 1,
                "actions": [producer, consumer],
            }), encoding="utf-8")
            report = action_registry_report(root)
        self.assertEqual(report["dependencies"]["consumer"], ["producer"])
        consumer_view = next(item for item in report["actions"] if item["id"] == "consumer")
        self.assertEqual(consumer_view["spec"]["argv"], ["checks/a.py", "--strict"])
        self.assertRegex(consumer_view["spec_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(report["topological_layers"], [["producer"], ["consumer"]])
        self.assertEqual(
            {item["id"] for item in report["actions"]},
            {"producer", "consumer"},
        )


class DynamicSectionLabelTests(unittest.TestCase):
    def test_dynamic_section_label_is_not_promoted_to_literal_context(self):
        source = """
do_dynamic() {
  section "$runtime_section"
  python3 checks/dynamic.py
}
"""
        report = audit_text(source)
        row = report["callsite_records"][0]
        self.assertIsNone(row["section"])
        self.assertEqual(row["section_context_status"], "not_resolved_from_current_function")
