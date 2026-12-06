import sys
import tempfile
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
import apply_patch as ap  # noqa: E402


class TestApplyPatch(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.td.name)
        ap.RECEIPT = self.root / "receipts.jsonl"

    def tearDown(self):
        self.td.cleanup()

    def _file(self, content="alpha = 1\nbeta = 2\n"):
        f = self.root / "code.py"
        f.write_text(content)
        return f

    def test_applied_once_with_receipt(self):
        f = self._file()
        before = f.read_bytes()
        rc, msg = ap.apply_patch(str(f), "alpha = 1", "alpha = 2")
        self.assertEqual(rc, 0)
        self.assertNotEqual(f.read_bytes(), before)
        self.assertEqual(f.read_text().count("alpha = 2"), 1)
        self.assertTrue(ap.RECEIPT.exists())

    def test_refuse_old_not_found_untouched(self):
        f = self._file()
        before = f.read_bytes()
        rc, _ = ap.apply_patch(str(f), "GAMMA = 3", "GAMMA = 4")
        self.assertEqual(rc, 1)
        self.assertEqual(f.read_bytes(), before)

    def test_refuse_count_mismatch(self):
        f = self._file("dup\ndup\n")
        before = f.read_bytes()
        rc, _ = ap.apply_patch(str(f), "dup", "x", expect_count=1)
        self.assertEqual(rc, 1)
        self.assertEqual(f.read_bytes(), before)

    def test_refuse_non_ascii_old(self):
        f = self._file()
        before = f.read_bytes()
        rc, _ = ap.apply_patch(str(f), "alpha = " + chr(0x4E2D), "alpha = 2")
        self.assertEqual(rc, 1)
        self.assertEqual(f.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
