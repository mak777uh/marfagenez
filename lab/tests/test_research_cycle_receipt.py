from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import sqlite3
import subprocess
import tempfile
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
            "artifact_path": "evidence/query-log.json",
            "sha256": "c" * 64,
        }]
        self.assertTrue(any("bounded query record" in item for item in self.errors()))

    def test_checked_no_match_query_must_resolve_to_submission_artifact(self):
        self.receipt["surfaces"]["literature"]["evidence"][0]["artifact_path"] = "missing/query.json"
        self.assertTrue(any("absent from the submission manifest" in item for item in self.errors()))

    def test_query_artifact_hash_must_match_submission_manifest(self):
        self.receipt["surfaces"]["literature"]["evidence"][0]["sha256"] = "e" * 64
        self.assertTrue(any("SHA-256" in item for item in self.errors()))

    def test_no_match_query_log_and_snapshot_must_be_distinct_artifacts(self):
        evidence = self.receipt["surfaces"]["literature"]["evidence"][0]
        evidence["snapshot_artifact_path"] = evidence["artifact_path"]
        self.assertTrue(any("must be separate artifacts" in item for item in self.errors()))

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



class SubmissionReceiptIntegrationTest(unittest.TestCase):
    """The opt-in path reads trusted TaskVersion, message rows and committed bytes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        schema_target = self.root / "lab" / "schemas" / "v1"
        profile_target = self.root / "lab" / "validators" / "profiles"
        schema_target.mkdir(parents=True)
        profile_target.mkdir(parents=True)
        (schema_target / SCHEMA.name).write_bytes(SCHEMA.read_bytes())
        for profile in (REPO / "lab" / "validators" / "profiles").glob("*-cycle-v1-1.0.0.json"):
            (profile_target / profile.name).write_bytes(profile.read_bytes())

        self.receipt, _, _, _ = fixture()
        self.base_commit = "b" * 40
        self.task_payload = {
            "schema": "task/v1",
            "id": "MATH-2026-0001",
            "department": "formulas",
            "version": 2,
            "base_commit": self.base_commit,
            "validators": [{"profile": "formulas-cycle-v1", "version": "1.0.0"}],
        }
        unsigned = dict(self.task_payload)
        self.task_sha = hashlib.sha256(json.dumps(
            unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")).hexdigest()
        self.task_payload["task_version_sha256"] = self.task_sha

        query_path = self.root / "evidence" / "query-log.json"
        snapshot_path = self.root / "evidence" / "search-index-snapshot.json"
        query_path.parent.mkdir(parents=True)
        query_bytes = b'{"query":"DOI and repair constraint relation"}\\n'
        snapshot_bytes = b'{"source":"Europe PMC","snapshot":"pinned"}\\n'
        query_path.write_bytes(query_bytes)
        snapshot_path.write_bytes(snapshot_bytes)
        evidence = self.receipt["surfaces"]["literature"]["evidence"][0]
        evidence["sha256"] = hashlib.sha256(query_bytes).hexdigest()
        evidence["snapshot_sha256"] = hashlib.sha256(snapshot_bytes).hexdigest()
        self.receipt_path = self.root / "results" / "MATH-2026-0001" / "research-cycle" / "receipt.json"
        self.receipt_path.parent.mkdir(parents=True)
        self.receipt_bytes = json.dumps(
            self.receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        self.receipt_path.write_bytes(self.receipt_bytes)

        self.artifacts = [
            {"path": "evidence/query-log.json", "sha256": evidence["sha256"],
             "media_type": "application/json", "bytes": len(query_bytes)},
            {"path": "evidence/search-index-snapshot.json", "sha256": evidence["snapshot_sha256"],
             "media_type": "application/json", "bytes": len(snapshot_bytes)},
            {"path": "results/MATH-2026-0001/research-cycle/receipt.json",
             "sha256": hashlib.sha256(self.receipt_bytes).hexdigest(),
             "media_type": "application/json", "bytes": len(self.receipt_bytes)},
        ]

        subprocess.run(["git", "init", str(self.root)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.email", "test@example.invalid"],
                       check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.name", "Receipt Test"],
                       check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-m", "fixture"],
                       check=True, capture_output=True)

        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            "CREATE TABLE tasks(id TEXT PRIMARY KEY, department TEXT NOT NULL);"
            "CREATE TABLE task_versions(task_id TEXT, version INTEGER, task_version_sha256 TEXT, payload_json TEXT);"
            "CREATE TABLE messages(id TEXT, sender TEXT, recipient TEXT, thread_id TEXT, ref TEXT, created_at_iso TEXT);"
        )
        self.conn.execute(
            "INSERT INTO tasks(id,department) VALUES(?,?)",
            ("MATH-2026-0001", "formulas"),
        )
        self.conn.execute(
            "INSERT INTO task_versions(task_id,version,task_version_sha256,payload_json) VALUES(?,?,?,?)",
            ("MATH-2026-0001", 2, self.task_sha, json.dumps(self.task_payload)),
        )
        self.conn.execute(
            "INSERT INTO messages(id,sender,recipient,thread_id,ref,created_at_iso) VALUES(?,?,?,?,?,?)",
            ("MSG-CYCLE-1", "formulas-1", "main",
             "research-cycle/MATH-2026-0001", "MATH-2026-0001",
             "2026-12-22T10:03:30Z"),
        )
        self.conn.commit()
        self.submission = {
            "task_id": "MATH-2026-0001",
            "task_version": 2,
            "task_version_sha256": self.task_sha,
            "agent_id": "formulas-1",
            "base_commit": self.base_commit,
            "artifacts_json": json.dumps(self.artifacts),
            "submitted_at": "2026-12-22T10:05:00Z",
        }

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def check(self, validator=("formulas-cycle-v1", "1.0.0")):
        return check_submission_receipt(self.root, self.conn, self.submission, validator)

    def test_opt_in_profile_accepts_one_content_addressed_receipt(self):
        result = self.check()
        self.assertEqual(result["rc"], 0, result["evidence"])

    def test_opt_in_profile_rejects_missing_receipt(self):
        self.submission["artifacts_json"] = json.dumps(self.artifacts[:-1])
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("exactly one", result["evidence"])

    def test_opt_in_profile_rejects_corrupted_task_version_payload(self):
        self.conn.execute(
            "UPDATE task_versions SET payload_json=? WHERE task_id=? AND version=?",
            (json.dumps({**self.task_payload, "title": "mutated"}),
             "MATH-2026-0001", 2),
        )
        self.conn.commit()
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("content hash", result["evidence"])

    def test_wrong_department_cycle_profile_fails_closed(self):
        result = self.check(("knowledge-cycle-v1", "1.0.0"))
        self.assertEqual(result["rc"], 1)
        self.assertIn("does not match the task department", result["evidence"])

    def test_changed_evidence_bytes_in_new_commit_are_rejected(self):
        (self.root / "evidence" / "query-log.json").write_bytes(
            b'{"query":"tampered"}' + bytes([10])
        )
        subprocess.run(["git", "-C", str(self.root), "add", "evidence/query-log.json"],
                       check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-m", "tamper evidence"],
                       check=True, capture_output=True)
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("committed bytes", result["evidence"])

    def test_duplicate_json_keys_in_receipt_are_rejected_even_when_manifest_matches(self):
        duplicate_json = b'{"schema":"research-cycle-receipt/v1","schema":"research-cycle-receipt/v1"}'
        self.receipt_path.write_bytes(duplicate_json)
        self.artifacts[-1]["sha256"] = hashlib.sha256(duplicate_json).hexdigest()
        self.artifacts[-1]["bytes"] = len(duplicate_json)
        self.submission["artifacts_json"] = json.dumps(self.artifacts)
        subprocess.run(["git", "-C", str(self.root), "add", str(self.receipt_path.relative_to(self.root))],
                       check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-m", "duplicate receipt JSON key"],
                       check=True, capture_output=True)
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("duplicate JSON key", result["evidence"])

    def test_symlink_evidence_is_rejected(self):
        evidence_path = self.root / "evidence" / "query-log.json"
        evidence_path.unlink()
        evidence_path.symlink_to("search-index-snapshot.json")
        subprocess.run(["git", "-C", str(self.root), "add", "-A", "evidence/query-log.json"],
                       check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-m", "replace evidence with symlink"],
                       check=True, capture_output=True)
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("symlink", result["evidence"])

if __name__ == "__main__":
    unittest.main()
