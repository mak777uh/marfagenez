"""P-131 / P-134: контракт валидатора сдач.

Урок 1 (P-131). `scope_match` понимал только `dir/**` и точный путь, поэтому
шаблон `docs/designs/EXP-*-F1.json` в `write_scope` давал `needs_work`
по построению: сдача с законными артефактами не могла быть принята.
Урок 2 (P-134). Профиль валидатора выводился из «непустой task_id», а не из
закреплённой версии задачи: на первой же сдаче другой роли
`record_validation` падал «profile/version не закреплён».
Урок 3. Схема `validation.checks` закрыта (`additionalProperties`), поэтому
«неприменимо» нельзя выразить новым полем: только `rc=0` + текст в `evidence`.

Тесты краснеют и на исходных дефектах: каждый кейс назван по тому поведению,
которое было (или могло быть) сломано.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "validate_submission", REPO / "lab" / "workcells" / "main" / "validate_submission.py")
assert SPEC is not None and SPEC.loader is not None
vs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(vs)


class ScopeMatchTest(unittest.TestCase):
    def test_glob_pattern_accepted(self):
        # P-131: раньше шаблон не понимался вовсе.
        self.assertTrue(vs.scope_match("docs/designs/EXP-CWCUT-F1.json",
                                       ["docs/designs/EXP-*-F1.json"]))

    def test_glob_pattern_does_not_leak(self):
        self.assertFalse(vs.scope_match("docs/designs/OTHER.json",
                                        ["docs/designs/EXP-*-F1.json"]))

    def test_glob_does_not_cross_directories(self):
        self.assertFalse(vs.scope_match("docs/x/FINDING-A.md", ["docs/FINDING-*.md"]))

    def test_dir_prefix(self):
        self.assertTrue(vs.scope_match("results/experiments/EXP-1/bundle.json", ["results/**"]))

    def test_dir_prefix_needs_boundary(self):
        # Раньше `startswith("results")` пропускал `resultsfoo/x` — дыра в контракте.
        self.assertFalse(vs.scope_match("resultsfoo/x", ["results/**"]))

    def test_exact_path(self):
        self.assertTrue(vs.scope_match("a/b.py", ["a/b.py"]))
        self.assertFalse(vs.scope_match("a/b.py", ["a/b.pyc"]))

    def test_lit_inbox_glob(self):
        # Реальная сдача knowledge-worker: 4 сдачи были needs_work из-за этого.
        self.assertTrue(vs.scope_match(
            "literature/map/inbox/fast-S7-x-atoms.jsonl",
            ["literature/map/inbox/fast-*.jsonl"]))


class FindingContractTest(unittest.TestCase):
    ROW = {"artifacts_json": json.dumps([{"path": "docs/FORMULA-F-002.md"}])}

    def test_not_required_is_green_without_status_field(self):
        # Схема checks закрыта: только rc/evidence, иначе record_validation отказывает.
        res = vs.check_finding(self.ROW, ["literature/map/inbox/fast-*.jsonl"])
        self.assertEqual(res["rc"], 0)
        self.assertEqual(set(res) - {"name", "rc", "evidence"}, set())
        self.assertIn("not applicable", res["evidence"])

    def test_required_but_absent_is_red(self):
        res = vs.check_finding(self.ROW, ["docs/FINDING-*.md"])
        self.assertEqual(res["rc"], 1)

    def test_required_and_final_is_green(self):
        row = {"artifacts_json": json.dumps(
            [{"path": "docs/FINDING-S3-FORMULAS-V3-R1-VERIFY.md"}])}
        res = vs.check_finding(row, ["docs/FINDING-*.md"])
        self.assertEqual(res["rc"], 0)


class SchemaStrictnessTest(unittest.TestCase):
    def test_checks_fields_are_known(self):
        """Добавление поля в check обязано идти через схему, а не мимо неё."""
        src = (REPO / "lab" / "service" / "v2_ops.py").read_text(encoding="utf-8")
        self.assertIn('{"name", "rc", "skipped_reason", "evidence"}', src)


class BundleManifestTest(unittest.TestCase):
    """P-146: сверка манифеста бандла, а не только загруженных блобов."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / "docs").mkdir()
        self.artifact = self.root / "docs" / "A.json"
        self.artifact.write_text(chr(123) + chr(125) + chr(10))
        self.bundle = self.root / "results" / "experiments" / "EXP-1" / "bundle.json"
        self.bundle.parent.mkdir(parents=True)
        self.saved_repo = vs.REPO
        vs.REPO = self.root

    def tearDown(self):
        vs.REPO = self.saved_repo
        self.tmp.cleanup()

    def _write_bundle(self, entries, extra_paths=()):
        payload = {"artifacts": entries}
        self.bundle.write_text(json.dumps(payload))
        arts = [e for e in entries] + list(extra_paths)
        digest = hashlib.sha256(json.dumps(
            {"task": "EXP-1", "batch": "EXP-1", "artifacts": entries},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
        row = {"task_id": "EXP-1", "bundle_sha256": digest,
               "artifacts_json": json.dumps(arts), "status": "received"}
        return row

    def _entry(self):
        return {"path": "docs/A.json", "sha256": hashlib.sha256(self.artifact.read_bytes()).hexdigest(),
                "bytes": self.artifact.stat().st_size}

    def test_clean_manifest_is_green(self):
        res = vs.check_bundle_manifest(self._write_bundle([self._entry()]))
        self.assertEqual(res["rc"], 0, res["evidence"])
        self.assertEqual(res["name"], "bundle_manifest")

    def test_substituted_sha_is_red(self):
        entry = self._entry()
        entry["sha256"] = "0" * 64
        res = vs.check_bundle_manifest(self._write_bundle([entry]))
        self.assertEqual(res["rc"], 1)
        self.assertIn("docs/A.json", res["evidence"])

    def test_missing_file_is_red(self):
        entry = self._entry()
        entry["path"] = "docs/missing.json"
        res = vs.check_bundle_manifest(self._write_bundle([entry]))
        self.assertEqual(res["rc"], 1)
        self.assertIn("нет файла", res["evidence"])

    def test_path_set_disagreement_is_red(self):
        extra = {"path": "docs/B.json", "sha256": "1" * 64, "bytes": 1}
        res = vs.check_bundle_manifest(self._write_bundle([self._entry()], extra_paths=[extra]))
        self.assertEqual(res["rc"], 1)
        self.assertIn("наборы путей разные", res["evidence"])

    def test_digest_disagreement_is_red(self):
        row = self._write_bundle([self._entry()])
        second = self.root / "docs" / "B.json"
        second.write_text("{}")
        payload = json.loads(self.bundle.read_text())
        payload["artifacts"].append({"path": "docs/B.json",
                                     "sha256": hashlib.sha256(second.read_bytes()).hexdigest(),
                                     "bytes": second.stat().st_size})
        self.bundle.write_text(json.dumps(payload))
        res = vs.check_bundle_manifest(row)
        self.assertEqual(res["rc"], 1)
        self.assertIn("дайджест бандла", res["evidence"])

    def test_pretty_file_bytes_are_not_the_digest(self):
        """P-148: sha файла и дайджест — разные предметы, и это не дефект."""
        row = self._write_bundle([self._entry()])
        pretty = self.bundle.read_text()
        self.bundle.write_text(json.dumps(json.loads(pretty), indent=2, ensure_ascii=False))
        self.assertNotEqual(hashlib.sha256(self.bundle.read_bytes()).hexdigest(), row["bundle_sha256"])
        res = vs.check_bundle_manifest(row)
        self.assertEqual(res["rc"], 0, res["evidence"])


if __name__ == "__main__":
    unittest.main()
