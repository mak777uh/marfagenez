from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from lab.validators.lean_candidate_runner import (
    RunnerFailure,
    allowed_lean_path,
    bwrap_command,
    check_source_policy,
    inspect_candidate,
    module_source_path,
    parse_axioms,
    parse_name_status_z,
    safe_write_new,
    strip_lean_non_code,
    validate_request,
)


def request_payload() -> dict:
    statement = "∀ n : Nat, n = n"
    return {
        "schema": "lean-validation-request/v1",
        "request_id": "LEAN-TEST-0001",
        "base_commit": "1" * 40,
        "candidate_commit": "2" * 40,
        "module": "Medium.Test",
        "declaration": "Medium.Test.identity",
        "expected_statement": statement,
        "expected_statement_sha256": hashlib.sha256(
            statement.encode("utf-8")
        ).hexdigest(),
    }


class TestRequestContract(unittest.TestCase):
    def test_accepts_exact_pinned_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "request.json"
            raw = json.dumps(request_payload(), ensure_ascii=False).encode("utf-8")
            path.write_bytes(raw)
            parsed = validate_request(path, hashlib.sha256(raw).hexdigest())
            self.assertEqual(parsed["request_id"], "LEAN-TEST-0001")

    def test_rejects_wrong_external_file_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "request.json"
            raw = json.dumps(request_payload()).encode("utf-8")
            path.write_bytes(raw)
            with self.assertRaisesRegex(RunnerFailure, "external pin"):
                validate_request(path, "0" * 64)

    def test_rejects_module_outside_project_libraries(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = request_payload()
            payload["module"] = "IO.FS"
            path = Path(tmp) / "request.json"
            raw = json.dumps(payload).encode("utf-8")
            path.write_bytes(raw)
            with self.assertRaisesRegex(RunnerFailure, "Medium or Legacy"):
                validate_request(path, hashlib.sha256(raw).hexdigest())

    def test_rejects_extra_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = request_payload()
            payload["run_command"] = "echo unsafe"
            path = Path(tmp) / "request.json"
            raw = json.dumps(payload).encode("utf-8")
            path.write_bytes(raw)
            with self.assertRaisesRegex(RunnerFailure, "exactly"):
                validate_request(path, hashlib.sha256(raw).hexdigest())

    def test_rejects_multiline_or_command_separated_statement(self):
        for statement in ("True\n#eval 1", "True; #eval 1", "True -- comment"):
            with self.subTest(statement=statement), tempfile.TemporaryDirectory() as tmp:
                payload = request_payload()
                payload["expected_statement"] = statement
                payload["expected_statement_sha256"] = hashlib.sha256(
                    statement.encode("utf-8")
                ).hexdigest()
                path = Path(tmp) / "request.json"
                raw = json.dumps(payload).encode("utf-8")
                path.write_bytes(raw)
                with self.assertRaisesRegex(RunnerFailure, "one line"):
                    validate_request(path, hashlib.sha256(raw).hexdigest())

    def test_rejects_symlink_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            actual = root / "actual.json"
            actual.write_text(json.dumps(request_payload()), encoding="utf-8")
            link = root / "request.json"
            link.symlink_to(actual)
            with self.assertRaisesRegex(RunnerFailure, "non-symlink"):
                validate_request(link, "0" * 64)


class TestLeanSourcePolicy(unittest.TestCase):
    def test_comments_and_strings_are_removed_but_code_remains(self):
        source = (
            "-- sorry and debug.skipKernelTC in line comment\n"
            "/- outer /- nested admit -/ still comment -/\n"
            'def harmless := "sorry admit debug.skipKernelTC"\n'
            "set_option maxRecDepth 999\n"
        )
        cleaned = strip_lean_non_code(source)
        self.assertNotIn("sorry", cleaned)
        self.assertNotIn("admit", cleaned)
        self.assertNotIn("debug.skipKernelTC", cleaned)
        self.assertIn("def harmless :=", cleaned)
        self.assertIn("set_option maxRecDepth", cleaned)

    def test_code_level_forbidden_tokens_are_rejected(self):
        for source in ("theorem t : True := by sorry",
                       "theorem t : True := by admit",
                       "axiom newLaw : True",
                       "set_option debug.skipKernelTC true",
                       "unsafe theorem unsafeLaw : True := by trivial"):
            with self.subTest(source=source):
                with self.assertRaises(RunnerFailure):
                    check_source_policy(source, "laws/Medium/Test.lean")

    def test_policy_ignores_forbidden_words_in_comments_and_strings(self):
        source = (
            "-- sorry" + chr(10) +
            "/- admit -/" + chr(10) +
            'def message := "debug.skipKernelTC"'
        )
        check_source_policy(source, "laws/Medium/Test.lean")

    def test_lean_path_allowlist(self):
        self.assertTrue(allowed_lean_path("laws/Medium/Model.lean"))
        self.assertTrue(allowed_lean_path("laws/Legacy/Old.lean"))
        self.assertFalse(allowed_lean_path("laws/lakefile.toml"))
        self.assertFalse(allowed_lean_path("laws/Medium/.hidden.lean"))
        self.assertFalse(allowed_lean_path("laws/Medium/../Secrets.lean"))
        self.assertFalse(allowed_lean_path("checks/evil.lean"))

    def test_module_maps_only_to_project_libraries(self):
        self.assertEqual(module_source_path("Medium.Model.Core"),
                         "laws/Medium/Model/Core.lean")
        self.assertEqual(module_source_path("Legacy"), "laws/Legacy.lean")
        with self.assertRaises(RunnerFailure):
            module_source_path("IO.FS")


class TestCandidateGitInspection(unittest.TestCase):
    def make_repo(self, root: Path) -> tuple[Path, str]:
        repo = root / "repo"
        repo.mkdir()
        def git(*args: str) -> str:
            proc = subprocess.run(
                ["git", "-C", str(repo), *args],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True,
            )
            return proc.stdout.strip()
        git("init", "--quiet")
        git("config", "user.name", "Lean runner tests")
        git("config", "user.email", "lean-runner-test@example.invalid")
        target = repo / "laws/Medium/Test.lean"
        target.parent.mkdir(parents=True)
        target.write_text("namespace Medium.Test\nend Medium.Test\n", encoding="utf-8")
        git("add", "laws/Medium/Test.lean")
        git("commit", "--quiet", "-m", "base")
        return repo, git("rev-parse", "HEAD")

    def commit_candidate(self, repo: Path, source: str) -> str:
        target = repo / "laws/Medium/Test.lean"
        target.write_text(source, encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "laws/Medium/Test.lean"],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        subprocess.run(["git", "-C", str(repo), "commit", "--quiet", "-m", "candidate"],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        proc = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                              check=True, stdout=subprocess.PIPE, text=True)
        return proc.stdout.strip()

    def test_accepts_changed_target_module_from_candidate_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, base = self.make_repo(Path(tmp))
            candidate = self.commit_candidate(
                repo,
                "namespace Medium.Test\ntheorem identity : \\u2200 n : Nat, n = n := by intro n; rfl\nend Medium.Test\n",
            )
            request = request_payload()
            request["base_commit"] = base
            request["candidate_commit"] = candidate
            tree_sha, changes, sources = inspect_candidate(repo, request)
            self.assertEqual(len(tree_sha), 40)
            self.assertIn(("M", "laws/Medium/Test.lean"), changes)
            self.assertEqual(sources[0][0], "laws/Medium/Test.lean")

    def test_rejects_symlinked_lean_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, base = self.make_repo(Path(tmp))
            target = repo / "laws/Medium/Test.lean"
            target.unlink()
            target.symlink_to("/etc/passwd")
            subprocess.run(["git", "-C", str(repo), "add", "laws/Medium/Test.lean"],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            subprocess.run(["git", "-C", str(repo), "commit", "--quiet", "-m", "symlink"],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            candidate = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                                       check=True, stdout=subprocess.PIPE, text=True).stdout.strip()
            request = request_payload()
            request["base_commit"] = base
            request["candidate_commit"] = candidate
            with self.assertRaisesRegex(RunnerFailure, "regular non-executable"):
                inspect_candidate(repo, request)

    def test_rejects_candidate_that_does_not_change_target_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, base = self.make_repo(Path(tmp))
            other = repo / "laws/Medium/Other.lean"
            other.write_text("namespace Medium.Other\nend Medium.Other\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "laws/Medium/Other.lean"],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            subprocess.run(["git", "-C", str(repo), "commit", "--quiet", "-m", "unrelated"],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            candidate = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                                       check=True, stdout=subprocess.PIPE, text=True).stdout.strip()
            request = request_payload()
            request["base_commit"] = base
            request["candidate_commit"] = candidate
            with self.assertRaisesRegex(RunnerFailure, "target module source"):
                inspect_candidate(repo, request)


class TestGitDiffAndAxioms(unittest.TestCase):
    def test_name_status_parser(self):
        parsed = parse_name_status_z(
            b"A\0laws/Medium/New.lean\0M\0laws/Medium/Old.lean\0"
        )
        self.assertEqual(parsed, [
            ("A", "laws/Medium/New.lean"),
            ("M", "laws/Medium/Old.lean"),
        ])

    def test_name_status_parser_rejects_truncated_input(self):
        with self.assertRaises(RunnerFailure):
            parse_name_status_z(b"A\0")

    def test_axiom_marker_empty_and_nonempty(self):
        self.assertEqual(
            parse_axioms("info: MARFA_AXIOMS_BEGIN::MARFA_AXIOMS_END"),
            [],
        )
        self.assertEqual(
            parse_axioms(
                "info: MARFA_AXIOMS_BEGIN:propext,Classical.choice:MARFA_AXIOMS_END"
            ),
            ["Classical.choice", "propext"],
        )

    def test_axiom_marker_must_be_exactly_once(self):
        with self.assertRaises(RunnerFailure):
            parse_axioms("no axiom marker")
        with self.assertRaises(RunnerFailure):
            parse_axioms(
                "MARFA_AXIOMS_BEGIN::MARFA_AXIOMS_END "
                "MARFA_AXIOMS_BEGIN::MARFA_AXIOMS_END"
            )


class TestSandboxCommand(unittest.TestCase):
    def test_requires_user_and_network_namespaces_and_clears_environment(self):
        argv = bwrap_command(
            "/usr/bin/bwrap",
            Path("/tmp/elan"),
            Path("/tmp/laws"),
            Path("/tmp/packages"),
            ["lake", "build"],
        )
        for required in ("--unshare-user", "--unshare-ipc", "--unshare-pid",
                         "--unshare-net", "--unshare-uts", "--clearenv"):
            self.assertIn(required, argv)
        self.assertIn("--cap-drop", argv)
        self.assertIn("ALL", argv)
        self.assertIn("HOME", argv)
        self.assertNotIn("GITHUB_TOKEN", argv)
        self.assertNotIn("OPENAI_API_KEY", argv)


class TestSafeOutput(unittest.TestCase):
    def test_creates_new_output_without_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.json"
            safe_write_new(path, b"first")
            self.assertEqual(path.read_bytes(), b"first")
            with self.assertRaisesRegex(RunnerFailure, "overwrite"):
                safe_write_new(path, b"second")
            self.assertEqual(path.read_bytes(), b"first")

    def test_rejects_symlink_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            actual = root / "actual"
            actual.write_bytes(b"preserve")
            link = root / "result"
            link.symlink_to(actual)
            with self.assertRaisesRegex(RunnerFailure, "overwrite"):
                safe_write_new(link, b"evil")
            self.assertEqual(actual.read_bytes(), b"preserve")

    def test_rejects_symlink_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            actual = root / "actual"
            actual.mkdir()
            link = root / "linked"
            link.symlink_to(actual, target_is_directory=True)
            with self.assertRaises(RunnerFailure):
                safe_write_new(link / "result", b"data")


if __name__ == "__main__":
    unittest.main(verbosity=2)
