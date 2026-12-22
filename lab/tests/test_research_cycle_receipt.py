from __future__ import annotations

import copy
import json
import pathlib
import unittest

from lab.validators.research_cycle_receipt import (
    check_submission_receipt,
    validate_receipt_payload,
)

REPO = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = REPO / "lab" / "schemas" / "v1" / "research-cycle-receipt.schema.json"


def fixture():
    receipt = {
        "schema": "research-cycle-receipt/v1",
        "completion_status": "complete",
        "task_id": "MATH-2026-0001",
        "task_version": 2,
        "task_version_sha256": "a" * 64,
        "agent_id": "formulas-1",
        "department": "formulas",
        "base_commit": "b" * 40,
        "cycle_started_at": "2026-12-22T10:00:00Z",
        "cycle_completed_at": "2026-12-22T10:04:00Z",
        "stages": {
            "before": {
                "recorded_at": "2026-12-22T10:01:00Z",
                "actions": ["Reviewed the task references and the three evidence surfaces."],
            },
            "during": {
                "recorded_at": "2026-12-22T10:02:00Z",
                "actions": ["Compared relevant inputs and recorded the bounded search scope."],
            },
            "after": {
                "recorded_at": "2026-12-22T10:03:00Z",
                "actions": ["Recorded the result and routed the cross-role finding to main."],
            },
        },
        "surfaces": {
            "literature": {
                "status": "checked_no_match",
                "evidence": [{
                    "kind": "query",
                    "reference": "Europe PMC",
                    "access_level": "query_record",
                    "summary": "A bounded search was recorded; it is not an exhaustive search claim.",
                    "query": "DOI and repair constraint relation",
                    "scope": "Europe PMC and the local literature map snapshot",
                    "artifact_path": "evidence/query-log.json",
                    "sha256": "c" * 64,
                    "snapshot_artifact_path": "evidence/search-index-snapshot.json",
                    "snapshot_sha256": "d" * 64,
                }],
            },
            "formal": {
                "status": "not_applicable",
                "reason": "The task does not introduce or depend on a mathematical statement.",
                "evidence": [],
            },
            "empirical": {
                "status": "unavailable",
                "reason": "No relevant dataset was available in the pinned task inputs.",
                "evidence": [],
            },
        },
        "handoffs": {
            "items": [{
                "message_id": "MSG-CYCLE-1",
                "thread_id": "research-cycle/MATH-2026-0001",
                "purpose": "Route the cross-surface finding to the main coordinator.",
            }],
        },
        "limitations": "This receipt records the process performed and does not establish scientific validity.",
    }
    expected = {
        "task_id": "MATH-2026-0001",
        "task_version": 2,
        "task_version_sha256": "a" * 64,
        "agent_id": "formulas-1",
        "department": "formulas",
        "base_commit": "b" * 40,
        "submitted_at": "2026-12-22T10:05:00Z",
    }
    artifacts = {
        "evidence/query-log.json": {
            "sha256": "c" * 64,
            "media_type": "application/json",
            "bytes": 42,
        },
        "evidence/search-index-snapshot.json": {
            "sha256": "d" * 64,
            "media_type": "application/json",
            "bytes": 88,
        },
    }
    messages = {
        "MSG-CYCLE-1": {
            "id": "MSG-CYCLE-1",
            "sender": "formulas-1",
            "recipient": "main",
            "ref": "MATH-2026-0001",
            "thread_id": "research-cycle/MATH-2026-0001",
            "created_at_iso": "2026-12-22T10:03:30Z",
        },
    }
    return receipt, expected, artifacts, messages


def errors_for(receipt, expected=None, artifacts=None, messages=None):
    base_receipt, base_expected, base_artifacts, base_messages = fixture()
    return validate_receipt_payload(
        receipt,
        expected=expected or base_expected,
        artifacts=artifacts or base_artifacts,
        messages=messages or base_messages,
        schema_path=SCHEMA,
    )


class ResearchCycleReceiptTest(unittest.TestCase):
    def setUp(self):
        self.receipt, self.expected, self.artifacts, self.messages = fixture()

    def errors(self):
        return validate_receipt_payload(
            self.receipt,
            expected=self.expected,
            artifacts=self.artifacts,
            messages=self.messages,
            schema_path=SCHEMA,
        )

    def test_valid_receipt_checks_all_three_surfaces_and_handoff(self):
        self.assertEqual(self.errors(), [])

    def test_legacy_profile_does_not_require_a_receipt(self):
        self.assertIsNone(check_submission_receipt(
            REPO, None, None, ("experiments-v1", "1.0.0")
        ))

    def test_missing_surface_is_rejected_by_schema(self):
        del self.receipt["surfaces"]["formal"]
        self.assertTrue(any("formal" in item for item in self.errors()))

    def test_not_checked_is_rejected_for_completed_cycle(self):
        self.receipt["surfaces"]["formal"] = {
            "status": "not_checked", "evidence": [],
        }
        self.assertTrue(any("not_checked" in item for item in self.errors()))

    def test_checked_no_match_requires_query_evidence(self):
        self.receipt["surfaces"]["literature"]["evidence"] = [{
            "kind": "source",
            "reference": "unavailable source",
            "access_level": "metadata_only",
            "summary": "Only metadata was inspected.",
        }]
        self.assertTrue(any("bounded query record" in item for item in self.errors()))

    def test_checked_no_match_query_must_resolve_to_submission_artifact(self):
        self.receipt["surfaces"]["literature"]["evidence"][0]["artifact_path"] = "missing/query.json"
        self.assertTrue(any("absent from the submission manifest" in item for item in self.errors()))

    def test_query_artifact_hash_must_match_submission_manifest(self):
        self.receipt["surfaces"]["literature"]["evidence"][0]["sha256"] = "e" * 64
        self.assertTrue(any("SHA-256" in item for item in self.errors()))

    def test_query_snapshot_must_resolve_to_submission_artifact(self):
        self.receipt["surfaces"]["literature"]["evidence"][0]["snapshot_artifact_path"] = "missing/snapshot.json"
        self.assertTrue(any("source snapshot is absent" in item for item in self.errors()))

    def test_query_snapshot_hash_must_match_submission_manifest(self):
        self.receipt["surfaces"]["literature"]["evidence"][0]["snapshot_sha256"] = "e" * 64
        self.assertTrue(any("source snapshot SHA-256" in item for item in self.errors()))

    def test_full_text_claim_requires_snapshot_and_locator(self):
        self.receipt["surfaces"]["formal"] = {
            "status": "checked_relevant",
            "evidence": [{
                "kind": "source",
                "reference": "doi:10.0000/example",
                "access_level": "full_text_snapshot",
                "summary": "The full text was checked.",
            }],
        }
        self.assertTrue(self.errors())

    def test_checked_relevant_requires_a_concrete_source(self):
        self.receipt["surfaces"]["formal"] = {
            "status": "checked_relevant",
            "evidence": [{
                "kind": "query",
                "reference": "generic query",
                "access_level": "query_record",
                "summary": "A query record was preserved.",
                "query": "some query terms",
                "scope": "one selected local file",
                "artifact_path": "evidence/query-log.json",
                "sha256": "c" * 64,
                "snapshot_artifact_path": "evidence/search-index-snapshot.json",
                "snapshot_sha256": "d" * 64,
            }],
        }
        self.assertTrue(any("concrete source" in item for item in self.errors()))

    def test_unavailable_cannot_be_relabelled_as_no_match_without_query_record(self):
        self.receipt["surfaces"]["empirical"] = {
            "status": "checked_no_match",
            "evidence": [],
        }
        self.assertTrue(self.errors())

    def test_task_version_hash_is_bound_to_trusted_submission(self):
        self.expected["task_version_sha256"] = "f" * 64
        self.assertTrue(any("task_version_sha256" in item for item in self.errors()))

    def test_base_commit_is_bound_to_trusted_task(self):
        self.expected["base_commit"] = "f" * 40
        self.assertTrue(any("base_commit" in item for item in self.errors()))

    def test_stages_must_be_ordered_and_not_after_submission(self):
        self.receipt["stages"]["after"]["recorded_at"] = "2026-12-22T10:00:30Z"
        self.assertTrue(any("timestamps must be ordered" in item for item in self.errors()))

    def test_completion_cannot_follow_submission(self):
        self.receipt["cycle_completed_at"] = "2026-12-22T10:06:00Z"
        self.receipt["stages"]["after"]["recorded_at"] = "2026-12-22T10:05:30Z"
        self.assertTrue(any("later than the trusted submission" in item for item in self.errors()))

    def test_handoff_must_exist_and_be_addressed_to_main(self):
        self.messages["MSG-CYCLE-1"]["recipient"] = "experiments-worker-2"
        self.assertTrue(any("not addressed to main" in item for item in self.errors()))

    def test_handoff_must_be_bound_to_same_task(self):
        self.messages["MSG-CYCLE-1"]["ref"] = "EXP-2026-0002"
        self.assertTrue(any("not bound to this task" in item for item in self.errors()))

    def test_handoff_sender_must_match_authenticated_agent(self):
        self.messages["MSG-CYCLE-1"]["sender"] = "different-agent"
        self.assertTrue(any("sender does not match" in item for item in self.errors()))

    def test_handoff_thread_must_match_control_plane(self):
        self.messages["MSG-CYCLE-1"]["thread_id"] = "other-thread"
        self.assertTrue(any("thread ID does not match" in item for item in self.errors()))

    def test_handoff_message_must_be_created_inside_cycle(self):
        self.messages["MSG-CYCLE-1"]["created_at_iso"] = "2026-12-22T10:05:30Z"
        self.assertTrue(any("outside the recorded cycle" in item for item in self.errors()))

    def test_empty_handoffs_need_explicit_reason(self):
        self.receipt["handoffs"] = {"items": []}
        self.assertTrue(self.errors())

    def test_empty_handoffs_are_valid_with_reason(self):
        self.receipt["handoffs"] = {
            "items": [],
            "none_reason": "No actionable cross-role finding was produced.",
        }
        self.assertEqual(self.errors(), [])

    def test_unknown_fields_fail_closed(self):
        self.receipt["unreviewed_guess"] = "must not be accepted"
        self.assertTrue(any("Additional properties" in item for item in self.errors()))

    def test_duplicate_handoff_ids_are_rejected(self):
        self.receipt["handoffs"]["items"].append(copy.deepcopy(
            self.receipt["handoffs"]["items"][0]
        ))
        self.assertTrue(any("duplicate handoff" in item for item in self.errors()))

    def test_untrusted_or_unavailable_access_level_is_not_a_valid_no_match(self):
        self.receipt["surfaces"]["literature"]["evidence"][0]["access_level"] = "unavailable"
        self.assertTrue(self.errors())

    def test_profile_files_are_opt_in_and_registered(self):
        expected = {
            "experiments-cycle-v1", "formulas-cycle-v1",
            "knowledge-cycle-v1", "code-cycle-v1",
        }
        found = set()
        for path in (REPO / "lab" / "validators" / "profiles").glob("*-cycle-v1-1.0.0.json"):
            profile = json.loads(path.read_text(encoding="utf-8"))
            found.add(profile["profile"])
            self.assertEqual(profile["version"], "1.0.0")
            self.assertIn("research_cycle_receipt", {x["name"] for x in profile["checks"]})
        self.assertEqual(found, expected)


if __name__ == "__main__":
    unittest.main()
