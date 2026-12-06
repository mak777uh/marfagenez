import sys
import tempfile
import pathlib
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "checks"))
import payload_charset  # noqa: E402


class TestPayloadCharset(unittest.TestCase):
    def test_clean_tree_green(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "a.py").write_text("# русский комментарий разрешён\nx = 1\n")
            (root / "b.json").write_text('{"k": "русские данные"}\n')
            self.assertEqual(payload_charset.scan(root), [])

    def test_cjk_in_identifier_red(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "a.py").write_text("x" + chr(0x4E2D) + "s = 1\n")
            self.assertTrue(payload_charset.scan(root))

    def test_cjk_planted_red(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "a.py").write_text("x = 1  # " + chr(0x4E2D) + chr(0x6587) + "\n")
            problems = payload_charset.scan(root)
            self.assertTrue(any("U+4E2D" in s or "CJK" in s for s in problems))

    def test_zero_width_red(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "a.py").write_text("x" + chr(0x200B) + "y = 1\n")
            self.assertTrue(any("U+200B" in s for s in payload_charset.scan(root)))

    def test_crlf_red(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "a.sh").write_bytes(b"x=1\r\n")
            self.assertTrue(payload_charset.scan(root))


if __name__ == "__main__":
    unittest.main()
