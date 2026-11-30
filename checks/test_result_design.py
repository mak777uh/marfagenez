#!/usr/bin/env python3
"""Regression tests for result role/phase metadata."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "checks"))
import result as result_module
import contract as contract_module


class ResultDesignTests(unittest.TestCase):
    def fixture(self, schema: str, role=None, phase=None):
        data = {
            "schema": schema,
            "arithmetic": {"threshold": 1.0},
            "controls": {name: {"passed": True} for name in contract_module.CONTROL_TESTS},
            "verdict": {"kind": "passed", "reason": "synthetic fixture"},
            "hashes": {"A": "a", "B": "b", "C": "c"},
            "limitations": ["synthetic fixture"],
        }
        if role is not None:
            data["role"] = role
        if phase is not None:
            data["phase"] = phase
        return data

    def test_new_result_defaults_to_verification_exploratory(self):
        item = result_module.new_result("TEST-DESIGN", 1, {}, "selftest")
        self.assertEqual(item["schema"], "marfagenez.experiment-result.v3")
        self.assertEqual((item["role"], item["phase"]), ("verification", "exploratory"))

    def test_verification_confirmatory_is_allowed(self):
        item = result_module.new_result(
            "TEST-DESIGN", 1, {}, "selftest",
            role="verification", phase="confirmatory",
        )
        self.assertEqual((item["role"], item["phase"]), ("verification", "confirmatory"))

    def test_validation_confirmatory_is_rejected_by_constructor(self):
        with self.assertRaises(ValueError):
            result_module.new_result(
                "TEST-DESIGN", 1, {}, "selftest",
                role="validation", phase="confirmatory",
            )

    def test_invalid_enums_are_rejected(self):
        with self.assertRaises(ValueError):
            result_module.new_result("X", 1, {}, "test", role="unknown", phase="exploratory")
        with self.assertRaises(ValueError):
            result_module.new_result("X", 1, {}, "test", role="verification", phase="pilot")


    def test_new_result_persists_question(self):
        item = result_module.new_result(
            "TEST-QUESTION", 1, {}, "selftest",
            question="Which boundary decides survival?",
        )
        self.assertEqual(item["question"], "Which boundary decides survival?")

    def test_legacy_new_result_without_question_keeps_legacy_fingerprint_shape(self):
        item = result_module.new_result("TEST-LEGACY-QUESTION", 1, {}, "selftest")
        self.assertNotIn("question", item)

    def test_experiment_persists_its_required_question(self):
        from checks.experiment import Experiment, ExperimentError
        item = Experiment(
            experiment_id="TEST-QUESTION",
            question="Does repair capacity set the survival boundary?",
            arithmetic={"threshold": 1.0},
            arms={"A": "control"},
            seed=7,
            command="selftest",
        )
        self.assertEqual(
            item.result["question"],
            "Does repair capacity set the survival boundary?",
        )
        with self.assertRaises(ExperimentError):
            Experiment(
                experiment_id="TEST-EMPTY-QUESTION", question=" ",
                arithmetic={"threshold": 1.0}, arms={"A": "control"},
                seed=7, command="selftest",
            )

    def test_run_ids_are_unique_even_within_one_second(self):
        first = result_module.new_result("TEST-RUN-ID", 1, {}, "selftest")
        second = result_module.new_result("TEST-RUN-ID", 1, {}, "selftest")
        self.assertNotEqual(first["run_id"], second["run_id"])

    def test_save_does_not_overwrite_a_colliding_run_id(self):
        with tempfile.TemporaryDirectory(prefix="result-identity-") as directory:
            with patch.object(result_module, "RESULTS_DIR", Path(directory)):
                with patch.object(result_module, "_git_state", return_value=("a" * 40, False)):
                    first = result_module.new_result(
                        "TEST-COLLISION", 1, {}, "selftest", question="first question"
                    )
                    first.update({
                        "run_id": "run-fixed-id",
                        "verdict": {"kind": "failed", "reason": "first"},
                        "limitations": ["synthetic"],
                    })
                    first_path = result_module.save(first)
                    first_bytes = first_path.read_bytes()

                    second = result_module.new_result(
                        "TEST-COLLISION", 1, {}, "selftest", question="second question"
                    )
                    second.update({
                        "run_id": "run-fixed-id",
                        "verdict": {"kind": "failed", "reason": "second"},
                        "limitations": ["synthetic"],
                    })
                    second_path = result_module.save(second)

                    self.assertNotEqual(first_path, second_path)
                    self.assertEqual(first_path.read_bytes(), first_bytes)
                    self.assertEqual(
                        json.loads(second_path.read_text(encoding="utf-8"))["question"],
                        "second question",
                    )
                    self.assertFalse(list(Path(directory).glob("*/*.tmp")))

    def test_question_participates_in_result_fingerprint(self):
        first = result_module.new_result(
            "TEST-FINGERPRINT", 1, {}, "selftest", question="question one"
        )
        second = result_module.new_result(
            "TEST-FINGERPRINT", 1, {}, "selftest", question="question two"
        )
        self.assertNotEqual(
            result_module._fingerprint(first),
            result_module._fingerprint(second),
        )

    def test_result_identifiers_reject_path_traversal(self):
        for identifier in ("../escape", "/absolute", "sub/path", ".."):
            with self.assertRaises(ValueError):
                result_module.new_result(identifier, 1, {}, "selftest")

    def test_contract_accepts_valid_v3(self):
        problems = contract_module.check_one(
            Path("valid.json"),
            self.fixture("marfagenez.experiment-result.v3", "verification", "confirmatory"),
        )
        self.assertFalse(any("§3:" in p for p in problems))

    def test_contract_rejects_missing_v3_role_or_phase(self):
        for data in (
            self.fixture("marfagenez.experiment-result.v3", None, "exploratory"),
            self.fixture("marfagenez.experiment-result.v3", "verification", None),
        ):
            problems = contract_module.check_one(Path("missing.json"), data)
            self.assertTrue(any("§3:" in p for p in problems))

    def test_contract_rejects_validation_confirmatory(self):
        data = self.fixture("marfagenez.experiment-result.v3", "validation", "confirmatory")
        problems = contract_module.check_one(Path("invalid.json"), data)
        self.assertTrue(any("validation cannot be confirmatory" in p for p in problems))

    def test_legacy_v2_is_not_forced_to_have_role_phase(self):
        data = self.fixture("marfagenez.experiment-result.v2")
        problems = contract_module.check_one(Path("legacy.json"), data)
        self.assertFalse(any("§3:" in p for p in problems))


    # --- B6 (PLAN-AUDIT-MERGE-2026-11-30): confirmatory design discipline ---

    def strict_confirmatory_fixture(self, **overrides):
        data = self.fixture("marfagenez.experiment-result.v3", "verification", "confirmatory")
        data["created_at"] = "2026-12-01T00:00:00+00:00"
        data["environment_id"] = "env-baseline-01"
        data["regime"] = "resource-sweep"
        data["held_out"] = [
            {"environment_id": "env-poor-07", "outside_window": "half the baseline income"},
        ]
        data["log_bf"] = {
            "predictor": "survival falls linearly in the intake deficit",
            "value": 2.5,
            "observed": "arms A/B contrast 0.31 at 30 seeds",
        }
        data.update(overrides)
        return data

    def test_strict_confirmatory_requires_b6_design_fields(self):
        data = self.fixture("marfagenez.experiment-result.v3", "verification", "confirmatory")
        data["created_at"] = "2026-12-01T00:00:00+00:00"
        problems = contract_module.check_one(Path("strict.json"), data)
        joined = "\n".join(problems)
        for token in ("environment_id", "regime", "held_out", "log_bf"):
            self.assertIn(token, joined)

    def test_strict_confirmatory_complete_record_has_no_b6_violations(self):
        data = self.strict_confirmatory_fixture()
        problems = contract_module.check_one(Path("strict-ok.json"), data)
        self.assertEqual(
            [p for p in problems if p.startswith("confirmatory:")], []
        )

    def test_confirmatory_without_readable_timestamp_fails_closed(self):
        data = self.strict_confirmatory_fixture(created_at="not-a-timestamp")
        for field in ("environment_id", "regime", "held_out", "log_bf"):
            data.pop(field, None)
        problems = contract_module.check_one(Path("strict-ts.json"), data)
        joined = "\n".join(problems)
        self.assertIn("environment_id", joined)
        self.assertIn("held_out", joined)

    def test_legacy_confirmatory_created_before_cutoff_is_grandfathered(self):
        data = self.fixture("marfagenez.experiment-result.v3", "verification", "confirmatory")
        data["created_at"] = "2026-11-01T00:00:00+00:00"
        problems = contract_module.check_one(Path("legacy-confirmatory.json"), data)
        self.assertEqual([p for p in problems if p.startswith("confirmatory:")], [])

    def test_argmax_is_forbidden_for_strict_confirmatory(self):
        data = self.strict_confirmatory_fixture(argmax={"x": 0.42})
        problems = contract_module.check_one(Path("argmax.json"), data)
        self.assertTrue(any("argmax" in p for p in problems))

    def test_optimal_set_without_bootstrap_violates_strict_confirmatory(self):
        data = self.strict_confirmatory_fixture(optimal_set={
            "epsilon": 0.1,
            "entries": [{"x": 0.4, "metric": 3.34}, {"x": 0.5, "metric": 3.30}],
        })
        problems = contract_module.check_one(Path("no-bootstrap.json"), data)
        self.assertTrue(any("bootstrap" in p for p in problems))

    def test_optimal_set_entry_beyond_epsilon_is_reported(self):
        data = self.strict_confirmatory_fixture(optimal_set={
            "epsilon": 0.05,
            "entries": [{"x": 0.4, "metric": 3.34}, {"x": 0.9, "metric": 2.10}],
            "bootstrap": {"resamples": 200, "ci": [0.30, 0.50]},
        })
        problems = contract_module.check_one(Path("beyond-epsilon.json"), data)
        self.assertTrue(any("ε-optimal" in p for p in problems))

    def test_set_held_out_validates_entries(self):
        item = result_module.new_result("TEST-HELDOUT", 1, {}, "selftest")
        with self.assertRaises(ValueError):
            result_module.set_held_out(item, [])
        with self.assertRaises(ValueError):
            result_module.set_held_out(
                item, [{"environment_id": "env-x", "outside_window": " "}]
            )
        result_module.set_held_out(
            item, [{"environment_id": "env-x", "outside_window": "poor regime"}]
        )
        self.assertEqual(item["held_out"][0]["environment_id"], "env-x")

    def test_set_environment_requires_non_empty_strings(self):
        item = result_module.new_result("TEST-ENV", 1, {}, "selftest")
        with self.assertRaises(ValueError):
            result_module.set_environment(item, "  ", "regime")
        with self.assertRaises(ValueError):
            result_module.set_environment(item, "env", None)
        result_module.set_environment(item, "env-rich-01", "resource-sweep")
        self.assertEqual(
            (item["environment_id"], item["regime"]),
            ("env-rich-01", "resource-sweep"),
        )

    def test_set_mde_environments_clusters_by_environment(self):
        item = result_module.new_result("TEST-MDE-ENV", 1, {}, "selftest")
        n = result_module.set_mde_environments(item, sigma=0.2, effect=0.1)
        self.assertGreater(n, 0)
        self.assertEqual(item["mde"]["clustering"], "environment")
        self.assertIn("sigma_between_environments", item["mde"])

    def test_set_optimal_set_rejects_entries_beyond_epsilon(self):
        item = result_module.new_result("TEST-OPTSET", 1, {}, "selftest")
        with self.assertRaises(ValueError):
            result_module.set_optimal_set(
                item,
                [{"x": 1, "metric": 1.0}, {"x": 2, "metric": 0.2}],
                epsilon=0.5,
            )
        result_module.set_optimal_set(
            item,
            [{"x": 1, "metric": 1.0}, {"x": 2, "metric": 0.9}],
            epsilon=0.2,
            bootstrap={"resamples": 100, "ci": [0.8, 1.0]},
        )
        self.assertEqual(len(item["optimal_set"]["entries"]), 2)

    def test_set_log_bf_rejects_long_predictors_and_bad_values(self):
        item = result_module.new_result("TEST-LOGBF", 1, {}, "selftest")
        with self.assertRaises(ValueError):
            result_module.set_log_bf(item, "x" * 241, 1.0, "observed")
        with self.assertRaises(ValueError):
            result_module.set_log_bf(item, "short", float("nan"), "observed")
        with self.assertRaises(ValueError):
            result_module.set_log_bf(item, "short", 1.0, "  ")
        result_module.set_log_bf(
            item,
            "survival falls linearly in the intake deficit",
            2.5,
            "arms A/B contrast 0.31",
            p_mechanism=0.01,
        )
        self.assertEqual(item["log_bf"]["value"], 2.5)
        self.assertEqual(item["log_bf"]["p_mechanism"], 0.01)

    def test_q018_close_line_stopping_rule(self):
        self.assertTrue(result_module.q018_close_line(0.4, 1.0))
        self.assertFalse(result_module.q018_close_line(2.0, 1.0))
        with self.assertRaises(ValueError):
            result_module.q018_close_line(float("nan"), 1.0)

    # --- B4 (PLAN-AUDIT-MERGE-2026-11-30): toolchain provenance ---

    def test_new_result_stamps_toolchain(self):
        item = result_module.new_result("TEST-TOOLCHAIN", 1, {}, "selftest")
        tc = item["toolchain"]
        self.assertIn("rustc", tc)
        self.assertIn("lean", tc)
        for value in tc.values():
            self.assertIsInstance(value, str)
            self.assertTrue(value.strip())

    def test_toolchain_shape_is_validated_at_any_age(self):
        data = self.fixture("marfagenez.experiment-result.v3", "verification", "exploratory")
        data["toolchain"] = 42
        problems = contract_module.check_one(Path("toolchain-shape.json"), data)
        self.assertTrue(any(p.startswith("toolchain:") for p in problems))

    def test_strict_toolchain_is_required_after_the_cutoff(self):
        data = self.fixture("marfagenez.experiment-result.v3", "verification", "exploratory")
        data["created_at"] = "2026-12-02T00:00:00+00:00"
        problems = contract_module.check_one(Path("toolchain-missing.json"), data)
        self.assertTrue(any(p.startswith("toolchain:") for p in problems))

    def test_strict_toolchain_complete_record_has_no_toolchain_violations(self):
        data = self.fixture("marfagenez.experiment-result.v3", "verification", "exploratory")
        data["created_at"] = "2026-12-02T00:00:00+00:00"
        data["toolchain"] = {
            "rustc": "rustc 1.100.0-nightly",
            "lean": "Lean (version 4.36.0-rc2)",
            "lean_toolchain": "leanprover/lean4:v4.36.0-rc2",
            "verus": "leanprover--lean4---v4.36.0-rc2",
        }
        problems = contract_module.check_one(Path("toolchain-ok.json"), data)
        self.assertEqual([p for p in problems if p.startswith("toolchain:")], [])


if __name__ == "__main__":
    unittest.main()
