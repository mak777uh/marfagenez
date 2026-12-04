"""lab/tests/test_canon_guard.py — X5 / P-133 / P-139: коммит в канон мимо ветки.

За сутки 11 коммитов легли прямо в `insurance/F-016` из сессий агентов. Правило
§18 п.6 было записано и повторено в задании, и всё равно нарушалось, потому что
проверка была ручная. Здесь проверяется механизм, который это закрывает:
`.githooks/pre-commit.d/10-canon-guard.sh`, подключённый из `.githooks/pre-commit`.

Тест намеренно смотрит в обе стороны:
  * отказ там, где должен быть отказ (канон без `MAIN_COMMIT=1`, worktree в канон);
  * проход там, где работа штатная (своя ветка в worktree, не канон-ветка);
  * прочие секции `pre-commit` по-прежнему работают (территория lit, приборы);
  * сам selftest не пустой: сломанное правило он называет провалом.

Гоняется без pytest, как остальные тесты каталога:
    python3 -m unittest lab.tests.test_canon_guard -v
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / ".githooks" / "pre-commit.d" / "10-canon-guard.sh"
PRE_COMMIT = REPO / ".githooks" / "pre-commit"
CANON_BRANCH = "insurance/F-016"

# Приборы в тестовой репе подменяются заглушками: тест про порядок отказа и про
# то, что цикл по .d не съел соседние секции, а не про живые числа канона.
STUB = "import sys\nsys.exit(0)\n"


def git(*args: str, cwd: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    base = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(cwd),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "canon-guard test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "canon-guard test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_AUTHOR_DATE": "2026-12-04T00:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-12-04T00:00:00+00:00",
    }
    if env:
        base.update(env)
    return subprocess.run(
        ["git", *args], cwd=str(cwd), env=base,
        capture_output=True, text=True, check=False,
    )


def make_repo(root: Path, branch: str = CANON_BRANCH) -> Path:
    """Рабочая репа с настоящими .githooks и заглушками приборов."""
    root.mkdir(parents=True, exist_ok=True)
    git("init", "-q", "-b", branch, ".", cwd=root)
    git("config", "user.name", "canon-guard test", cwd=root)
    git("config", "user.email", "test@example.invalid", cwd=root)
    git("config", "commit.gpgsign", "false", cwd=root)
    git("config", "core.hooksPath", ".githooks", cwd=root)

    shutil.copytree(REPO / ".githooks", root / ".githooks", dirs_exist_ok=True)
    (root / "tools").mkdir(parents=True, exist_ok=True)
    (root / "checks").mkdir(parents=True, exist_ok=True)
    (root / "tools" / "live_numbers.py").write_text(STUB, encoding="utf-8")
    (root / "tools" / "fix_prose_numbers.py").write_text(STUB, encoding="utf-8")
    (root / "checks" / "doc_numbers.py").write_text(STUB, encoding="utf-8")

    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    git("add", "seed.txt", ".githooks", "tools", "checks", cwd=root)
    first = git("commit", "-qm", "seed", cwd=root,
                env={"MAIN_COMMIT": "1", "CANON_GUARD_ROOT": str(root)})
    if first.returncode != 0:
        raise AssertionError("seed-коммит не прошёл: %s%s" % (first.stdout, first.stderr))
    return root


def guard_env(root: Path, **extra: str) -> dict:
    env = {
        "CANON_GUARD_ROOT": str(root),
        "CANON_GUARD_BRANCH": CANON_BRANCH,
        "CANON_GUARD_WT_ROOT": str(root.parent / "wt"),
    }
    env.update(extra)
    return env


class CanonGuardSelftestTest(unittest.TestCase):
    def test_selftest_green(self) -> None:
        out = subprocess.run(["sh", str(GUARD), "--selftest"],
                             capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("SELFTEST OK", out.stdout)
        self.assertIn("обязательных 4/4", out.stdout)
        self.assertNotIn("ПРОВАЛ", out.stdout)
        # Три кейса приёмки названы своими метками.
        for label in ("K1 канон", "K2 worktree", "K3 канон"):
            self.assertIn(label, out.stdout)

    def test_selftest_is_not_vacuous(self) -> None:
        """Сломанное правило selftest обязан назвать провалом, а не пропустить."""
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / "10-canon-guard.sh"
            text = GUARD.read_text(encoding="utf-8")
            head, sep, tail = text.rpartition("exit 1")
            self.assertTrue(sep, "в правиле должен быть финальный отказ")
            broken.write_text(head + "exit 0" + tail, encoding="utf-8")
            broken.chmod(0o755)
            out = subprocess.run(["sh", str(broken), "--selftest"],
                                 capture_output=True, text=True, check=False)
            self.assertNotEqual(out.returncode, 0, "selftest не заметил поломку")
            self.assertIn("ПРОВАЛ", out.stdout)


class CanonGuardHookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "canon"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _commit(self, root: Path, *, env: dict, message: str = "x") -> subprocess.CompletedProcess:
        (root / "work.txt").write_text(message + "\n", encoding="utf-8")
        added = git("add", "work.txt", cwd=root)
        self.assertEqual(added.returncode, 0, added.stderr)
        return git("commit", "-m", message, cwd=root, env=env)

    def _count(self, root: Path) -> int:
        return int(git("rev-list", "--count", "HEAD", cwd=root).stdout.strip())

    def test_canon_without_variable_is_refused(self) -> None:
        make_repo(self.root)
        before = self._count(self.root)
        out = self._commit(self.root, env=guard_env(self.root))
        self.assertNotEqual(out.returncode, 0, "коммит в канон без MAIN_COMMIT=1 прошёл")
        self.assertIn("ОТКАЗ canon-guard", out.stderr + out.stdout)
        self.assertIn("MAIN_COMMIT=1", out.stderr + out.stdout)
        self.assertEqual(self._count(self.root), before, "отказ, а коммит появился")

    def test_canon_with_variable_passes(self) -> None:
        make_repo(self.root)
        before = self._count(self.root)
        out = self._commit(self.root, env=guard_env(self.root, MAIN_COMMIT="1"))
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(self._count(self.root), before + 1)
        self.assertNotIn("ОТКАЗ canon-guard", out.stdout + out.stderr)

    def test_worktree_into_canon_is_refused_at_any_value(self) -> None:
        make_repo(self.root, branch="trunk")
        wt = Path(self.tmp.name) / "wt" / "agent"
        wt.parent.mkdir(parents=True, exist_ok=True)
        git("branch", CANON_BRANCH, cwd=self.root)
        added = git("worktree", "add", "-q", str(wt), CANON_BRANCH, cwd=self.root)
        self.assertEqual(added.returncode, 0, added.stderr)

        for value in ("0", "1", None):
            with self.subTest(main_commit=value):
                env = guard_env(self.root)
                env["CANON_GUARD_WT_ROOT"] = str(wt.parent)
                if value is None:
                    env.pop("MAIN_COMMIT", None)
                else:
                    env["MAIN_COMMIT"] = value
                before = self._count(wt)
                out = self._commit(wt, env=env, message="from-worktree-" + str(value))
                self.assertNotEqual(out.returncode, 0,
                                    "из worktree в канон пустили при MAIN_COMMIT=%s" % value)
                self.assertIn("ОТКАЗ canon-guard", out.stderr + out.stdout)
                self.assertIn("worktree", out.stderr + out.stdout)
                self.assertEqual(self._count(wt), before)

    def test_own_branch_in_worktree_passes(self) -> None:
        """Штатная работа агента не должна задеваться правилом."""
        make_repo(self.root, branch="trunk")
        wt = Path(self.tmp.name) / "wt" / "agent"
        wt.parent.mkdir(parents=True, exist_ok=True)
        added = git("worktree", "add", "-q", "-b", "vibe/test", str(wt), cwd=self.root)
        self.assertEqual(added.returncode, 0, added.stderr)
        env = guard_env(self.root)
        env["CANON_GUARD_WT_ROOT"] = str(wt.parent)
        out = self._commit(wt, env=env, message="own-branch")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_non_canon_branch_is_not_policed(self) -> None:
        make_repo(self.root, branch="vibe/test")
        out = self._commit(self.root, env=guard_env(self.root))
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_neighbour_sections_still_run(self) -> None:
        """Территория lit по-прежнему отказывает: цикл по .d не съел секции."""
        make_repo(self.root)
        lit = self.root / "literature" / "map" / "x.md"
        lit.parent.mkdir(parents=True, exist_ok=True)
        lit.write_text("lit\n", encoding="utf-8")
        self.assertEqual(git("add", "literature/map/x.md", cwd=self.root).returncode, 0)

        env = guard_env(self.root, MAIN_COMMIT="1")
        out = git("commit", "-m", "lit", cwd=self.root, env=env)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("территории lit", out.stderr + out.stdout)

        env["MAIN_TOUCH_LIT"] = "1"
        out = git("commit", "-m", "lit", cwd=self.root, env=env)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)


if __name__ == "__main__":
    unittest.main()
