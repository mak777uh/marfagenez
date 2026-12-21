from __future__ import annotations

import argparse
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from lab.cli.main import (
    MATH_CONSUMER_BATCH_LIMIT,
    MATH_CONSUMER_MAX_BATCHES,
    _drain_pending_math_events,
    main,
    run,
)


class FakeControlPlane:
    def __init__(self):
        self.calls = []

    def register_event_consumer(self, consumer_id):
        self.calls.append(("register", consumer_id))
        return {"status": "registered", "consumer_id": consumer_id, "last_seq": 12}

    def finish_integration(self, integration_id, head_after, files, actor="main"):
        self.calls.append(("finish", integration_id, head_after, files, actor))
        return {"status": "integrated", "integration_id": integration_id}

    def close(self):
        self.calls.append(("close",))


class CliIntegrationMathDispatchTests(unittest.TestCase):
    def _args(self, tmp: str):
        files_path = Path(tmp) / "changed-files.json"
        files_path.write_text(json.dumps(["kg/nodes.jsonl"]), encoding="utf-8")
        return argparse.Namespace(
            cmd="integration-finish",
            integration="INT-001",
            head_after="b" * 40,
            files_json=str(files_path),
            db=str(Path(tmp) / "control.db"),
        )

    def test_integration_registers_before_finish_and_drains_after(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self._args(tmp)
            cp = FakeControlPlane()
            order = []

            def drain(db_path, consumer_runner=None):
                order.append(("drain", db_path))
                return {
                    "status": "completed",
                    "consumer_id": "formula-opportunity-detector",
                    "batches": 1,
                    "events_read": 1,
                    "events_processed": 1,
                    "opportunities_written": 1,
                }

            with patch("lab.cli.main._drain_pending_math_events", side_effect=drain):
                result = run(args, cp)

            self.assertEqual([call[0] for call in cp.calls], ["register", "finish"])
            self.assertEqual(cp.calls[0][1], "formula-opportunity-detector")
            self.assertEqual(cp.calls[1][1], "INT-001")
            self.assertEqual(cp.calls[1][4], "main")
            self.assertEqual(order, [("drain", args.db)])
            self.assertEqual(result["status"], "integrated")
            self.assertEqual(result["event_consumer_registration"], "registered")
            self.assertEqual(result["math_postprocess"]["status"], "completed")

    def test_consumer_failure_preserves_accepted_integration_and_requests_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self._args(tmp)
            cp = FakeControlPlane()

            def fail(db_path, consumer_runner=None):
                raise RuntimeError("math scout output conflict")

            with patch("lab.cli.main._drain_pending_math_events", side_effect=fail):
                result = run(args, cp)

            self.assertEqual(cp.calls[-1][0], "finish")
            self.assertEqual(result["integration"]["status"], "integrated")
            self.assertEqual(result["math_postprocess"]["status"], "failed_pending_replay")
            self.assertEqual(result["math_postprocess"]["error_type"], "RuntimeError")
            self.assertIn("formula_opportunity_detector.py", result["math_postprocess"]["retry_command"])

    def test_cli_returns_nonzero_when_postprocess_fails_but_keeps_integration_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = self._args(tmp)
            cp = FakeControlPlane()
            stdout = io.StringIO()
            argv = [
                "--db", args.db,
                "integration-finish",
                "--integration", args.integration,
                "--head-after", args.head_after,
                "--files-json", args.files_json,
            ]
            with patch("lab.service.v2_ops.ControlPlane2", return_value=cp):
                with patch(
                    "lab.cli.main._drain_pending_math_events",
                    side_effect=RuntimeError("pinned math artifact conflict"),
                ):
                    with redirect_stdout(stdout):
                        exit_code = main(argv)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(exit_code, 2)
            self.assertEqual(payload["status"], "integrated")
            self.assertEqual(payload["math_postprocess"]["status"], "failed_pending_replay")
            self.assertIn(("close",), cp.calls)

    def test_drain_processes_multiple_batches_until_cursor_is_caught_up(self):
        calls = []

        def fake_runner(args):
            calls.append(args)
            if len(calls) == 1:
                return {
                    "events_read": MATH_CONSUMER_BATCH_LIMIT,
                    "events_processed": 98,
                    "opportunities_written": 7,
                }
            return {"events_read": 2, "events_processed": 2, "opportunities_written": 1}

        with tempfile.TemporaryDirectory() as tmp:
            result = _drain_pending_math_events(Path(tmp) / "control.db", fake_runner)

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["batches"], 2)
        self.assertEqual(result["events_read"], 102)
        self.assertEqual(result["events_processed"], 100)
        self.assertEqual(result["opportunities_written"], 8)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(call.limit == MATH_CONSUMER_BATCH_LIMIT for call in calls))
        self.assertTrue(all(call.dry_run is False and call.register is False for call in calls))

    def test_drain_is_bounded_and_reports_remaining_backlog(self):
        calls = []

        def full_runner(args):
            calls.append(args)
            return {
                "events_read": MATH_CONSUMER_BATCH_LIMIT,
                "events_processed": MATH_CONSUMER_BATCH_LIMIT,
                "opportunities_written": 0,
            }

        with tempfile.TemporaryDirectory() as tmp:
            result = _drain_pending_math_events(Path(tmp) / "control.db", full_runner)

        self.assertEqual(result["status"], "backlog_remaining")
        self.assertEqual(result["batches"], MATH_CONSUMER_MAX_BATCHES)
        self.assertEqual(len(calls), MATH_CONSUMER_MAX_BATCHES)
        self.assertIn("formula_opportunity_detector.py", result["retry_command"])

    def test_invalid_consumer_summary_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "invalid events_read"):
                _drain_pending_math_events(
                    Path(tmp) / "control.db",
                    lambda args: {
                        "events_read": "one",
                        "events_processed": 0,
                        "opportunities_written": 0,
                    },
                )


if __name__ == "__main__":
    unittest.main()
