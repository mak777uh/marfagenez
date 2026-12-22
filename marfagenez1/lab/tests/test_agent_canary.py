import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))
import agent_canary as ac  # noqa: E402


class TestAgentCanary(unittest.TestCase):
    """P-201: канарейка целостности хода -- обе стороны, без доверия к памяти."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.td.name)
        self.ledger = self.root / "perf-ledger.jsonl"
        ac.LEDGER = self.ledger
        self.path = self.root / "canary.txt"

    def tearDown(self):
        self.td.cleanup()

    def test_payload_is_exactly_809_bytes_of_printable_ascii(self):
        for seed in (0, 1, 2, 42):
            data = ac.payload(seed)
            self.assertEqual(len(data), 809)
            self.assertTrue(all(32 <= b <= 126 or b == 0x0A for b in data))

    def test_payload_is_deterministic_and_seed_sensitive(self):
        self.assertEqual(ac.payload(1), ac.payload(1))
        self.assertNotEqual(ac.payload(1), ac.payload(2))

    def test_write_then_verify_is_same(self):
        self.assertEqual(ac.do_write(1, self.path), 0)
        self.assertEqual(self.path.read_bytes(), ac.payload(1))
        self.assertEqual(ac.do_verify(1, self.path), 0)

    def test_repeat_write_with_same_seed_gives_same_bytes(self):
        ac.do_write(1, self.path)
        first = self.path.read_bytes()
        ac.do_write(1, self.path)
        self.assertEqual(self.path.read_bytes(), first)

    def test_planted_cjk_glyph_is_diff_with_codepoint(self):
        ac.do_write(1, self.path)
        raw = bytearray(self.path.read_bytes())
        raw[100:100] = "\u5f00".encode("utf-8")
        self.path.write_bytes(bytes(raw))
        self.assertEqual(ac.do_verify(1, self.path), 1)
        message = ac.first_diff(ac.payload(1), self.path.read_bytes())
        self.assertIn("U+5F00", message)
        self.assertIn("смещение 100", message)

    def test_truncated_file_is_diff_and_says_so(self):
        ac.do_write(1, self.path)
        self.path.write_bytes(ac.payload(1)[:-7])
        self.assertEqual(ac.do_verify(1, self.path), 1)
        self.assertIn("обрезано", ac.first_diff(ac.payload(1), self.path.read_bytes()))

    def test_missing_file_is_tool_failure_not_same(self):
        self.assertEqual(ac.do_verify(1, self.root / "absent.txt"), 2)

    def test_metric_lands_in_ledger(self):
        ac.main(["--write", "--seed", "1", "--path", str(self.path)])
        ac.main(["--verify", "--seed", "1", "--path", str(self.path)])
        lines = [l for l in self.ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(lines), 2)
        self.assertIn('"canary_failures": 0', lines[1])

        raw = bytearray(self.path.read_bytes())
        raw[0] = 0x21 if raw[0] != 0x21 else 0x3F  # гарантированно другое значение
        self.path.write_bytes(bytes(raw))
        ac.main(["--verify", "--seed", "1", "--path", str(self.path)])
        last = self.ledger.read_text(encoding="utf-8").splitlines()[-1]
        self.assertIn('"canary_failures": 1', last)

    def test_selftest_passes(self):
        self.assertEqual(ac.selftest(), 0)


if __name__ == "__main__":
    unittest.main()
