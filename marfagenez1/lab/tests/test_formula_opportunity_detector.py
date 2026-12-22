"""Tests for the P1 KG -> formula-opportunity detector."""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from lab.formula_opportunity_detector import (
    DetectorError,
    detect_opportunities,
    parse_nodes,
    process_event,
    run_pinned_math_scout,
    validate_opportunity_shape,
)


def make_formula():
    return {
        "id": "F-001",
        "kind": "formula",
        "text": "Пороговая зависимость",
        "epistemic": "hypothesis",
        "provenance": "extracted",
        "context": {"scope": "minimal test model"},
        "math": {
            "latex": "x = y / (1 - h)",
            "structure": "",
            "units": {"x": "1", "y": "1", "h": "1"},
            "checked": {"kind": "none", "ref": ""},
        },
        "evidence": [],
        "relations": [],
        "data": {"lit_ref": ["L-001"]},
    }


def make_claim():
    return {
        "id": "C-001",
        "kind": "claim",
        "text": "Величина растёт при приближении h к единице.",
        "epistemic": "hypothesis",
        "provenance": "verified_agent",
        "context": {
            "scope": "discrete threshold model",
            "conditions": "0 <= h < 1 and y > 0",
        },
        "evidence": [{"kind": "formula", "ref": "F-001", "strength": "weak"}],
        "relations": [],
    }


def make_gap(status="open"):
    return {
        "id": "GAP-001",
        "kind": "gap",
        "text": "Не построен переход от формулы к утверждению.",
        "epistemic": "hypothesis",
        "provenance": "verified_agent",
        "context": {"scope": "threshold bridge"},
        "data": {
            "left": "C-001",
            "right": "L-001",
            "missing_relation": "асимптотическая граница ↔ поведение модели",
            "required_test": "вывести предельное поведение и проверить контрпример",
            "existing_evidence": ["F-001"],
            "status": status,
        },
        "evidence": [{"kind": "experiment", "ref": "C-001", "strength": "weak"}],
        "relations": [],
    }


def make_event(changed_files=None):
    return {
        "seq": 17,
        "actor": "main",
        "action": "integration.finish",
        "entity": "integration",
        "entity_id": "INT-17",
        "event_hash": "c" * 64,
        "created_at": "2026-11-30T00:00:00Z",
        "details": {
            "submission_id": "SUB-17",
            "task_id": "KG-2026-0017",
            "task_version": 1,
            "department": "knowledge",
            "bundle_sha256": "d" * 64,
            "head_before": "a" * 40,
            "head_after": "b" * 40,
            "changed_files": changed_files if changed_files is not None else ["kg/nodes.jsonl"],
        },
    }


def nodes_map(*nodes):
    return {n["id"]: n for n in nodes}


class FakeControlPlane:
    def __init__(self, out_root=None, expected_candidate_ids=None, expected_scout_path=None):
        self.acks = []
        self.out_root = out_root
        self.expected_candidate_ids = expected_candidate_ids or []
        self.expected_scout_path = expected_scout_path

    def acknowledge_domain_event(self, consumer, seq, event_hash):
        if self.out_root is not None:
            receipt = self.out_root / "events" / f"{seq}-{event_hash[:12]}.json"
            if not receipt.is_file():
                raise AssertionError("receipt must be durable before ack")
            for candidate_id in self.expected_candidate_ids:
                candidate = self.out_root / "candidates" / f"{candidate_id}.json"
                if not candidate.is_file():
                    raise AssertionError("candidate must be durable before ack")
            if self.expected_scout_path is not None:
                scout = self.out_root / self.expected_scout_path
                if not scout.is_file():
                    raise AssertionError("math scout artifact must be durable before ack")
        self.acks.append((consumer, seq, event_hash))
        return {"status": "acked" if len(self.acks) == 1 else "duplicate"}


class TestOpportunityGeneration(unittest.TestCase):
    def setUp(self):
        self.event = make_event()
        self.formula = make_formula()
        self.claim = make_claim()
        self.gap = make_gap()
        self.nodes = nodes_map(self.formula, self.claim, self.gap)

    def test_open_gap_candidate_is_data_pending_not_a_proof(self):
        candidates = detect_opportunities(
            self.event, {}, self.nodes, "e" * 64, max_opportunities=25
        )
        gap_candidates = [
            item for item in candidates
            if "detector_kind=open_gap_bridge" in item["notes"]
        ]
        self.assertEqual(len(gap_candidates), 1)
        item = gap_candidates[0]
        self.assertEqual(item["opportunity_status"], "data_pending")
        self.assertEqual(item["knowledge_status"], "hypothesis")
        self.assertEqual(item["formal_status"], "not_started")
        validate_opportunity_shape(item)
        malformed = dict(item, formal_status="refuted")
        with self.assertRaisesRegex(DetectorError, "invalid formal_status"):
            validate_opportunity_shape(malformed)
        self.assertFalse(item["readiness"]["ready_for_formalization"])
        self.assertFalse(item["readiness"]["exact_statement"])
        self.assertIn("GAP-001", item["links"]["kg_node_ids"])
        self.assertIn("F-001", item["links"]["formula_ids"])
        self.assertIn("C-001", item["links"]["claim_ids"])
        self.assertTrue(item["missing_items"])
        self.assertNotIn("PROVEN", item["opportunity_status"])

    def test_formula_record_candidate_does_not_claim_exact_statement(self):
        candidates = detect_opportunities(
            self.event, {}, {"F-001": self.formula}, "e" * 64
        )
        self.assertEqual(len(candidates), 1)
        item = candidates[0]
        self.assertIn("detector_kind=formula_record", item["notes"])
        self.assertFalse(item["readiness"]["exact_statement"])
        self.assertFalse(item["readiness"]["definitions_complete"])
        self.assertEqual(item["formal_status"], "not_started")

    def test_formula_only_becomes_ready_with_explicit_statement_ast_symbols_units_and_conditions(self):
        rich = dict(self.formula)
        rich["context"] = {"scope": "typed model", "conditions": "x >= 0, y > 0"}
        rich["math"] = {
            "latex": "x = y / (1 - h)",
            "structure": {"op": "eq", "lhs": "x", "rhs": {"op": "div", "a": "y", "b": {"op": "sub", "a": 1, "b": "h"}}},
            "statement": "∀ y h : ℝ, 0 ≤ h → h < 1 → x = y / (1 - h)",
            "symbols": {
                "x": {"meaning": "state threshold", "description": "output"},
                "y": {"meaning": "resource input", "description": "input"},
                "h": {"meaning": "retention fraction", "description": "parameter"},
            },
            "units": {"x": "1", "y": "1", "h": "1"},
        }
        candidates = detect_opportunities(
            self.event, {}, {"F-001": rich}, "e" * 64
        )
        item = candidates[0]
        self.assertTrue(item["readiness"]["exact_statement"])
        self.assertTrue(item["readiness"]["definitions_complete"])
        self.assertTrue(item["readiness"]["units_complete"])
        self.assertTrue(item["readiness"]["assumptions_explicit"])
        self.assertTrue(item["readiness"]["ready_for_formalization"])
        self.assertEqual(item["opportunity_status"], "ready_for_formalization")
        self.assertEqual(
            item["candidate"]["statement"],
            "∀ y h : ℝ, 0 ≤ h → h < 1 → x = y / (1 - h) Формульные записи: F-001: x = y / (1 - h)",
        )
        self.assertEqual(
            item["candidate"]["statement_sha256"],
            hashlib.sha256(rich["math"]["statement"].encode("utf-8")).hexdigest(),
        )

    def test_closed_gap_is_not_emitted(self):
        closed = make_gap(status="closed")
        before = {"C-001": self.claim, "F-001": self.formula}
        after = {**before, "GAP-001": closed}
        self.assertEqual(detect_opportunities(self.event, before, after, "e" * 64), [])

    def test_unchanged_nodes_do_not_retrigger_candidates(self):
        self.assertEqual(
            detect_opportunities(self.event, self.nodes, self.nodes, "e" * 64), []
        )

    def test_duplicate_jsonl_ids_fail_closed(self):
        raw = (
            json.dumps(self.formula) + "\n" +
            json.dumps(self.formula) + "\n"
        ).encode("utf-8")
        with self.assertRaisesRegex(DetectorError, "duplicate node id"):
            parse_nodes(raw, "fixture")


class TestEventProcessing(unittest.TestCase):
    def setUp(self):
        self.formula = make_formula()
        self.claim = make_claim()
        self.gap = make_gap()
        self.before = b""
        self.after = b"".join(
            json.dumps(node, ensure_ascii=False).encode("utf-8") + b"\n"
            for node in (self.formula, self.claim, self.gap)
        )
        self.graph_sha = hashlib.sha256(self.after).hexdigest()

    def fake_math_scout(self, repo_root, commit, dry_run):
        self.assertEqual(commit, "b" * 40)
        target = repo_root / "lab" / "state" / "math-scout" / "fixture.json"
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps({"fixture": "math-scout", "base_commit": commit}).encode("utf-8") + b"\n"
            if target.exists() and target.read_bytes() != payload:
                raise DetectorError("math scout fixture idempotency conflict")
            target.write_bytes(payload)
        return {
            "schema": "math-graph-scout-report/v1",
            "base_commit": commit,
            "formula_count": 1,
            "machine_ready_formulas": 0,
            "data_pending_formulas": 1,
            "formula_composition_candidates": 0,
            "crosswalk_candidates": 1,
            "external_evidence_cards": 1,
            "sha256": "e" * 64,
            "output": "lab/state/math-scout/fixture.json",
            "dry_run": dry_run,
            "trust_status": "candidate_only_no_canonical_mutations",
        }

    def test_ack_happens_after_candidate_and_receipt_are_written(self):
        with tempfile.TemporaryDirectory(prefix="formula-opportunity-") as tmp:
            out = Path(tmp)
            expected = [
                item["id"] for item in detect_opportunities(
                    make_event(), {}, nodes_map(self.formula, self.claim, self.gap), self.graph_sha
                )
            ]
            cp = FakeControlPlane(out, expected, "lab/state/math-scout/fixture.json")
            def reader(repo, commit, path):
                self.assertEqual(path, "kg/nodes.jsonl")
                return self.before if commit == "a" * 40 else self.after

            result = process_event(
                cp, make_event(), Path(tmp), out, "formula-opportunity-detector",
                git_reader=reader, math_scout_runner=self.fake_math_scout,
            )
            self.assertEqual(result["status"], "processed")
            self.assertEqual(result["ack"], "acked")
            self.assertEqual(result["candidate_ids"], expected)
            self.assertEqual(result["math_scout"]["base_commit"], "b" * 40)
            self.assertEqual(result["derived_artifacts"][0]["kind"], "math_graph_scout")
            self.assertEqual([x["id"] for x in result["candidate_artifacts"]], expected)
            self.assertEqual(len(cp.acks), 1)

            snapshots = {
                path.name: path.read_bytes()
                for path in (out / "candidates").glob("*.json")
            }
            replay = process_event(
                cp, make_event(), Path(tmp), out, "formula-opportunity-detector",
                git_reader=reader, math_scout_runner=self.fake_math_scout,
            )
            self.assertEqual(replay["candidate_ids"], expected)
            self.assertEqual(
                snapshots,
                {path.name: path.read_bytes() for path in (out / "candidates").glob("*.json")},
            )
            self.assertEqual(len(cp.acks), 2)

    def test_non_graph_integration_is_receipted_without_git_read(self):
        with tempfile.TemporaryDirectory(prefix="formula-opportunity-") as tmp:
            out = Path(tmp)
            cp = FakeControlPlane(out)
            def forbidden_reader(*args):
                raise AssertionError("irrelevant event must not read KG snapshot")
            result = process_event(
                cp, make_event(["results/experiment.json"]), Path(tmp), out,
                "formula-opportunity-detector", git_reader=forbidden_reader,
            )
            self.assertEqual(result["status"], "ignored_no_kg_nodes_change")
            self.assertEqual(result["candidate_ids"], [])
            self.assertEqual(result["ack"], "acked")
            self.assertEqual(len(cp.acks), 1)

    def test_dry_run_returns_preview_without_writes_or_ack(self):
        with tempfile.TemporaryDirectory(prefix="formula-opportunity-") as tmp:
            out = Path(tmp)
            cp = FakeControlPlane(out)
            def reader(repo, commit, path):
                return self.before if commit == "a" * 40 else self.after
            result = process_event(
                cp, make_event(), Path(tmp), out, "formula-opportunity-detector",
                git_reader=reader, dry_run=True, math_scout_runner=self.fake_math_scout,
            )
            self.assertTrue(result["preview"])
            self.assertTrue(result["math_scout"]["dry_run"])
            self.assertFalse((out / "lab/state/math-scout/fixture.json").exists())
            self.assertTrue(result["candidate_artifacts"])
            self.assertEqual(result["ack"], "not_acknowledged_dry_run")
            self.assertEqual(cp.acks, [])
            self.assertFalse((out / "candidates").exists())
            self.assertFalse((out / "events").exists())

    def test_math_scout_failure_does_not_ack_or_write_event_receipt(self):
        with tempfile.TemporaryDirectory(prefix="formula-opportunity-") as tmp:
            out = Path(tmp)
            cp = FakeControlPlane(out)
            def reader(repo, commit, path):
                return self.before if commit == "a" * 40 else self.after
            def failing_scout(repo_root, commit, dry_run):
                raise DetectorError("pinned math scout unavailable")
            with self.assertRaisesRegex(DetectorError, "pinned math scout unavailable"):
                process_event(
                    cp, make_event(), Path(tmp), out, "formula-opportunity-detector",
                    git_reader=reader, math_scout_runner=failing_scout,
                )
            self.assertEqual(cp.acks, [])
            self.assertFalse((out / "events" / "17-cccccccccccc.json").exists())

    def test_pre_scout_commit_is_explicitly_skipped_and_event_is_acked(self):
        with tempfile.TemporaryDirectory(prefix="formula-opportunity-old-snapshot-") as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.invalid"], check=True)
            (repo / "README.md").write_text("pre-Q-189\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True)
            subprocess.run(
                ["git", "-C", str(repo), "commit", "-m", "pre-scout fixture"],
                check=True, capture_output=True,
            )
            old_commit = subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
            ).strip()

            scout = run_pinned_math_scout(repo, old_commit, dry_run=True)
            self.assertEqual(scout["status"], "skipped_snapshot_predates_math_scout")
            self.assertEqual(scout["base_commit"], old_commit)
            self.assertEqual(scout["schema"], "math-graph-scout-skip/v1")

    def test_changed_runtime_scout_source_is_not_used_for_historical_commit(self):
        with tempfile.TemporaryDirectory(prefix="formula-opportunity-scout-version-") as tmp:
            repo = Path(tmp)
            lab = repo / "lab"
            lab.mkdir()
            scout_path = lab / "math_graph_scout.py"
            common_path = lab / "cf_common.py"
            scout_path.write_text("pinned scout source\n", encoding="utf-8")
            common_path.write_text("pinned helper source\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.invalid"], check=True)
            subprocess.run(["git", "-C", str(repo), "add", "lab"], check=True)
            subprocess.run(
                ["git", "-C", str(repo), "commit", "-m", "pinned scout fixture"],
                check=True, capture_output=True,
            )
            pinned_commit = subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
            ).strip()
            scout_path.write_text("different runtime scout source\n", encoding="utf-8")

            result = run_pinned_math_scout(repo, pinned_commit, dry_run=True)
            self.assertEqual(result["status"], "skipped_snapshot_scout_code_mismatch")
            self.assertEqual(result["base_commit"], pinned_commit)
            self.assertEqual(result["schema"], "math-graph-scout-skip/v1")

    def test_scout_code_mismatch_skip_has_no_fake_artifact_and_allows_cursor_progress(self):
        with tempfile.TemporaryDirectory(prefix="formula-opportunity-skip-") as tmp:
            out = Path(tmp)
            cp = FakeControlPlane(out)

            def reader(repo, commit, path):
                return self.before if commit == "a" * 40 else self.after

            def skipped_scout(repo_root, commit, dry_run):
                return {
                    "schema": "math-graph-scout-skip/v1",
                    "status": "skipped_snapshot_scout_code_mismatch",
                    "base_commit": commit,
                    "reason": "runtime scout code differs from historical pinned code",
                }

            result = process_event(
                cp, make_event(), Path(tmp), out, "formula-opportunity-detector",
                git_reader=reader, math_scout_runner=skipped_scout,
            )
            self.assertEqual(result["math_scout"]["status"], "skipped_snapshot_scout_code_mismatch")
            self.assertEqual(result["derived_artifacts"], [])
            self.assertEqual(result["ack"], "acked")
            self.assertEqual(len(cp.acks), 1)
            self.assertTrue((out / "events" / "17-cccccccccccc.json").is_file())

    def test_output_conflict_does_not_ack(self):
        with tempfile.TemporaryDirectory(prefix="formula-opportunity-") as tmp:
            out = Path(tmp)
            candidate_ids = [
                item["id"] for item in detect_opportunities(
                    make_event(), {}, nodes_map(self.formula, self.claim, self.gap), self.graph_sha
                )
            ]
            cp = FakeControlPlane(out, candidate_ids)
            (out / "candidates").mkdir(parents=True)
            for candidate_id in candidate_ids:
                (out / "candidates" / f"{candidate_id}.json").write_text("tampered", encoding="utf-8")
            def reader(repo, commit, path):
                return self.before if commit == "a" * 40 else self.after
            with self.assertRaisesRegex(DetectorError, "idempotency conflict"):
                process_event(
                    cp, make_event(), Path(tmp), out, "formula-opportunity-detector",
                    git_reader=reader, math_scout_runner=self.fake_math_scout,
                )
            self.assertEqual(cp.acks, [])


if __name__ == "__main__":
    unittest.main()
