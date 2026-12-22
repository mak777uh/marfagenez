from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from lab.cli.main import build_parser, run
from lab.service.control import BadRequest, Conflict, _canon, _sha
from lab.service.v2_ops import ControlPlane2


class ArtifactUploadCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cp = ControlPlane2(self.root / "control.db")
        self.cp.init()
        self.parser = build_parser()

    def tearDown(self):
        self.cp.close()
        self.tmp.cleanup()

    def invoke(self, argv):
        return run(self.parser.parse_args(argv), self.cp)

    def test_open_put_close_and_bundle_hash_round_trip(self):
        source = self.root / "receipt.json"
        payload = b'{"schema":"research-cycle-receipt/v1"}\n'
        source.write_bytes(payload)

        opened = self.invoke(["upload-open", "--agent", "formulas-1"])
        upload_id = opened["upload_id"]
        self.assertTrue(upload_id.startswith("UPL-"))

        uploaded = self.invoke([
            "upload-put",
            "--upload", upload_id,
            "--agent", "formulas-1",
            "--file", str(source),
            "--path", "research-cycle/receipt.json",
            "--media-type", "application/json",
            "--max-bytes", "4096",
        ])
        descriptor = uploaded["artifact"]
        self.assertEqual(descriptor["path"], "research-cycle/receipt.json")
        self.assertEqual(descriptor["bytes"], len(payload))
        self.assertEqual(descriptor["sha256"], _sha(payload))
        self.assertEqual(descriptor["media_type"], "application/json")

        closed = self.invoke(["upload-close", "--upload", upload_id, "--agent", "formulas-1"])
        self.assertEqual(closed["state"], "closed")
        self.assertFalse(closed["already_closed"])

        descriptors_path = self.root / "artifacts.json"
        descriptors_path.write_text(json.dumps([descriptor]), encoding="utf-8")
        hashed = self.invoke([
            "bundle-hash", "--task", "MATH-2026-0001",
            "--artifacts", str(descriptors_path),
        ])
        expected = _sha(_canon({
            "task": "MATH-2026-0001",
            "batch": "MATH-2026-0001",
            "artifacts": [descriptor],
        }))
        self.assertEqual(hashed["bundle_sha256"], expected)

        with self.assertRaisesRegex(Conflict, "upload уже закрыт"):
            self.invoke([
                "upload-put", "--upload", upload_id, "--agent", "formulas-1",
                "--file", str(source), "--path", "evidence/late.json",
                "--max-bytes", "4096",
            ])

    def test_upload_put_rejects_unsafe_bundle_paths(self):
        source = self.root / "input.txt"
        source.write_text("data", encoding="utf-8")
        upload_id = self.invoke(["upload-open", "--agent", "worker-1"])["upload_id"]
        for unsafe in ("../escape.txt", "/absolute.txt", r"evidence\evil.txt",
                       "evidence/" + chr(0) + "evil.txt"):
            with self.subTest(path=unsafe):
                with self.assertRaises(BadRequest):
                    self.invoke([
                        "upload-put", "--upload", upload_id, "--agent", "worker-1",
                        "--file", str(source), "--path", unsafe, "--max-bytes", "4096",
                    ])

    def test_upload_put_rejects_symlink_source_files(self):
        source = self.root / "real.txt"
        source.write_text("data", encoding="utf-8")
        link = self.root / "link.txt"
        link.symlink_to(source)
        upload_id = self.invoke(["upload-open", "--agent", "worker-1"])["upload_id"]
        with self.assertRaisesRegex(ValueError, "обычным файлом без symlink"):
            self.invoke([
                "upload-put", "--upload", upload_id, "--agent", "worker-1",
                "--file", str(link), "--path", "results/file.txt", "--max-bytes", "4096",
            ])

    def test_bundle_hash_rejects_empty_artifact_array(self):
        manifest = self.root / "artifacts.json"
        manifest.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "хотя бы один descriptor"):
            self.invoke(["bundle-hash", "--task", "MATH-1", "--artifacts", str(manifest)])

    def test_bundle_hash_rejects_duplicate_paths_and_malformed_descriptors(self):
        descriptor = {
            "path": "results/evidence.json",
            "sha256": "a" * 64,
            "media_type": "application/json",
            "bytes": 12,
        }
        manifest = self.root / "artifacts.json"
        manifest.write_text(json.dumps([descriptor, descriptor]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "повторный artifact.path"):
            self.invoke(["bundle-hash", "--task", "MATH-1", "--artifacts", str(manifest)])

        bad = dict(descriptor, sha256="not-a-sha")
        manifest.write_text(json.dumps([bad]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "lowercase SHA-256"):
            self.invoke(["bundle-hash", "--task", "MATH-1", "--artifacts", str(manifest)])

        bad = dict(descriptor, bytes=True)
        manifest.write_text(json.dumps([bad]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "bytes должен быть целым"):
            self.invoke(["bundle-hash", "--task", "MATH-1", "--artifacts", str(manifest)])

    def test_bundle_hash_rejects_path_traversal_and_extra_descriptor_fields(self):
        descriptor = {
            "path": "../outside.json",
            "sha256": "a" * 64,
            "media_type": "application/json",
            "bytes": 12,
        }
        manifest = self.root / "artifacts.json"
        manifest.write_text(json.dumps([descriptor]), encoding="utf-8")
        with self.assertRaises(BadRequest):
            self.invoke(["bundle-hash", "--task", "MATH-1", "--artifacts", str(manifest)])

        descriptor["path"] = "results/evidence.json"
        descriptor["unchecked"] = True
        manifest.write_text(json.dumps([descriptor]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ровно path/sha256/media_type/bytes"):
            self.invoke(["bundle-hash", "--task", "MATH-1", "--artifacts", str(manifest)])

    def test_upload_put_enforces_local_max_bytes_before_storage(self):
        source = self.root / "large.txt"
        source.write_bytes(b"x" * 20)
        upload_id = self.invoke(["upload-open", "--agent", "worker-1"])["upload_id"]
        with self.assertRaisesRegex(ValueError, "превышает --max-bytes"):
            self.invoke([
                "upload-put", "--upload", upload_id, "--agent", "worker-1",
                "--file", str(source), "--path", "results/file.txt", "--max-bytes", "10",
            ])
        self.assertEqual(
            self.cp.connect().execute("SELECT COUNT(*) FROM artifacts").fetchone()[0],
            0,
        )


if __name__ == "__main__":
    unittest.main()
