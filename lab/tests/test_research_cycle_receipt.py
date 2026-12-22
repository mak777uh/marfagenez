from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import sqlite3
import tempfile
import unittest

from lab.service.control import ArtifactStore
from lab.validators.research_cycle_receipt import (
    _safe_relative_path,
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

    def test_evidence_paths_reject_traversal_windows_and_nul(self):
        for value in ("../escape.json", "/absolute.json", r"evidence\\file.json",
                      "evidence/" + chr(0) + "file.json"):
            with self.subTest(path=value):
                with self.assertRaises(ValueError):
                    _safe_relative_path(value)

    def test_positive_surface_status_checked_relevant_is_supported(self):
        self.receipt["surfaces"]["formal"] = {
            "status": "checked_relevant",
            "evidence": [{
                "kind": "artifact",
                "reference": "formula-opportunity/F-1",
                "access_level": "repository_snapshot",
                "summary": "A pinned local formal artifact was checked against the task assumptions.",
                "locator": "laws/Medium/Example.lean#L1-L5",
                "artifact_path": "evidence/formula-snapshot.json",
                "sha256": "e" * 64,
            }],
        }
        self.artifacts["evidence/formula-snapshot.json"] = {
            "sha256": "e" * 64,
            "media_type": "application/json",
            "bytes": 96,
        }
        self.assertEqual(self.errors(), [])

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

    def test_handoff_sender_must_match_control_plane_submission_agent(self):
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
    """Validation must read the exact uploaded blobs, not files from a checkout."""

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

        self.store = ArtifactStore(self.root / "artifact-store")
        self.receipt, _, _, _ = fixture()
        self.base_commit = "b" * 40
        self.task_payload = {
            "schema": "task/v1",
            "id": "MATH-2026-0001",
            "department": "formulas",
            "version": 2,
            "base_commit": self.base_commit,
            "write_scope": ["research-cycle/receipt.json"],
            "validators": [{"profile": "formulas-cycle-v1", "version": "1.0.0"}],
        }
        unsigned = dict(self.task_payload)
        self.task_sha = hashlib.sha256(json.dumps(
            unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")).hexdigest()
        self.task_payload["task_version_sha256"] = self.task_sha
        # Bind the receipt to the real immutable TaskVersion hash used by the integration test.
        self.receipt["task_version_sha256"] = self.task_sha

        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            "CREATE TABLE tasks(id TEXT PRIMARY KEY, department TEXT NOT NULL);"
            "CREATE TABLE task_versions(task_id TEXT, version INTEGER, task_version_sha256 TEXT, payload_json TEXT);"
            "CREATE TABLE messages(id TEXT, sender TEXT, recipient TEXT, thread_id TEXT, ref TEXT, created_at_iso TEXT);"
            "CREATE TABLE artifacts(sha256 TEXT PRIMARY KEY, bytes INTEGER, media_type TEXT, blob_id TEXT, upload_id TEXT, created_at TEXT);"
            "CREATE TABLE uploads(upload_id TEXT PRIMARY KEY, agent_id TEXT, state TEXT, created_at TEXT);"
            "CREATE TABLE upload_artifacts(upload_id TEXT, sha256 TEXT, media_type TEXT, created_at TEXT);"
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
        self.upload_id = "UPL-CYCLE-1"
        self.conn.execute(
            "INSERT INTO uploads(upload_id,agent_id,state,created_at) VALUES(?,?,?,?)",
            (self.upload_id, "formulas-1", "closed", "2026-12-22T10:05:00Z"),
        )

        query_bytes = json.dumps(
            {"query": "DOI and repair constraint relation"}, sort_keys=True
        ).encode("utf-8") + bytes([10])
        snapshot_bytes = json.dumps(
            {"source": "Europe PMC", "snapshot": "pinned"}, sort_keys=True
        ).encode("utf-8") + bytes([10])
        evidence = self.receipt["surfaces"]["literature"]["evidence"][0]
        evidence["sha256"] = hashlib.sha256(query_bytes).hexdigest()
        evidence["snapshot_sha256"] = hashlib.sha256(snapshot_bytes).hexdigest()
        receipt_bytes = json.dumps(
            self.receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")

        self.artifacts = []
        self.blob_digests = {}
        self._register_blob("evidence/query-log.json", query_bytes, "application/json")
        self._register_blob("evidence/search-index-snapshot.json", snapshot_bytes, "application/json")
        self._register_blob("research-cycle/receipt.json", receipt_bytes, "application/json")
        self.submission = {
            "task_id": "MATH-2026-0001",
            "task_version": 2,
            "task_version_sha256": self.task_sha,
            "agent_id": "formulas-1",
            "base_commit": self.base_commit,
            "artifacts_json": json.dumps(self.artifacts),
            "submitted_at": "2026-12-22T10:05:00Z",
        }

        # Decoy working-tree copies are deliberately separate from uploaded blobs.
        for item in self.artifacts:
            target = self.root / item["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"checkout decoy; not the uploaded artifact")
        self.conn.commit()

    def _register_blob(self, path, data, media_type):
        digest = self.store.put(data)
        descriptor = {
            "path": path, "sha256": digest,
            "media_type": media_type, "bytes": len(data),
        }
        self.artifacts.append(descriptor)
        self.blob_digests[path] = digest
        self.conn.execute(
            "INSERT INTO artifacts(sha256,bytes,media_type,blob_id,upload_id,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (digest, len(data), media_type, digest, self.upload_id, "2026-12-22T10:04:00Z"),
        )
        self.conn.execute(
            "INSERT INTO upload_artifacts(upload_id,sha256,media_type,created_at) VALUES(?,?,?,?)",
            (self.upload_id, digest, media_type, "2026-12-22T10:04:00Z"),
        )
        return descriptor

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def check(self, validator=("formulas-cycle-v1", "1.0.0")):
        self.submission["artifacts_json"] = json.dumps(self.artifacts)
        return check_submission_receipt(
            self.root, self.conn, self.submission, validator,
            artifact_store=self.store,
        )

    def test_missing_control_plane_tables_fail_closed_without_crashing(self):
        broken = sqlite3.connect(":memory:")
        try:
            result = check_submission_receipt(
                self.root, broken, self.submission,
                ("formulas-cycle-v1", "1.0.0"),
                artifact_store=self.store,
            )
            self.assertEqual(result["rc"], 1)
            self.assertIn("OperationalError", result["evidence"])
        finally:
            broken.close()

    def test_opt_in_profile_accepts_uploaded_content_addressed_receipt(self):
        result = self.check()
        self.assertEqual(result["rc"], 0, result["evidence"])

    def test_checkout_file_tampering_does_not_replace_uploaded_bytes(self):
        (self.root / "evidence" / "query-log.json").write_bytes(b'{"query":"checkout tamper"}')
        result = self.check()
        self.assertEqual(result["rc"], 0, result["evidence"])

    def test_opt_in_profile_rejects_missing_receipt(self):
        self.artifacts = self.artifacts[:-1]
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

    def test_receipt_blob_cannot_be_reused_from_another_agent_upload(self):
        self.conn.execute(
            "UPDATE uploads SET agent_id=? WHERE upload_id=?",
            ("different-agent", self.upload_id),
        )
        self.conn.commit()
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("not uploaded by the submitting agent", result["evidence"])

    def test_receipt_metadata_media_type_must_match_submission(self):
        receipt = next(x for x in self.artifacts if x["path"] == "research-cycle/receipt.json")
        receipt["media_type"] = "text/plain"
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("metadata disagrees", result["evidence"])

    def test_receipt_excess_size_is_rejected_before_blob_read(self):
        receipt = next(x for x in self.artifacts if x["path"] == "research-cycle/receipt.json")
        receipt["bytes"] = 64 * 1024 + 1
        self.conn.execute(
            "UPDATE artifacts SET bytes=? WHERE sha256=?",
            (receipt["bytes"], receipt["sha256"]),
        )
        self.conn.commit()
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("exceeds the 65536-byte limit", result["evidence"])

    def test_tampered_uploaded_evidence_blob_is_rejected(self):
        digest = self.blob_digests["evidence/query-log.json"]
        self.store.path(digest).write_bytes(b'{"query":"tampered blob"}')
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("SHA-256", result["evidence"])

    def test_duplicate_json_keys_in_uploaded_receipt_are_rejected(self):
        duplicate_json = b'{"schema":"research-cycle-receipt/v1","schema":"research-cycle-receipt/v1"}'
        old_receipt = next(x for x in self.artifacts if x["path"] == "research-cycle/receipt.json")
        self.artifacts.remove(old_receipt)
        self._register_blob("research-cycle/receipt.json", duplicate_json, "application/json")
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("duplicate JSON key", result["evidence"])

    def test_symlink_uploaded_evidence_blob_is_rejected(self):
        digest = self.blob_digests["evidence/query-log.json"]
        other = self.blob_digests["evidence/search-index-snapshot.json"]
        path = self.store.path(digest)
        path.unlink()
        path.symlink_to(self.store.path(other))
        result = self.check()
        self.assertEqual(result["rc"], 1)
        self.assertIn("symlink", result["evidence"])

if __name__ == "__main__":
    unittest.main()
