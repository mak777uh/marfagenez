#!/usr/bin/env python3
"""Generate/check live numeric markers in Markdown from the repository tree.

Числа теорем и Lean-файлов здесь не считаются: их считает
`checks/theorem_count.py` по определению `PROTOCOL.md` §12 (`^theorem`/`^lemma`
с первого столбца, комментарии вырезаны, `Medium`+`Legacy`, `PortProbe`
отдельно; файлы — ДВА числа: на диске и «несут теоремы»). Три прибора со своим
счётом дали в документах 633 / 613 / 595 / 744 одновременно; четвёртого быть
не должно.

Examples:
    python3 tools/live_numbers.py --write
    python3 tools/live_numbers.py --check
    python3 tools/live_numbers.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

#: Определение счётчика теорем — одно на репозиторий (`checks/theorem_count.py`,
#: PROTOCOL.md §12). Путь добавляется так же, как в `tools/map_ingest.py`.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "checks"))
from theorem_count import count_tree, files_in  # noqa: E402

MARKER = re.compile(
    r"<!--\s*live:([a-z][a-z0-9_]*)\s*-->(\d+)<!--\s*/live\s*-->"
)
REQUIRED_DOCS = ("README.md", "laws/README.md")


def _files(path: pathlib.Path, suffix: str) -> list[pathlib.Path]:
    """Где вообще искать маркеры — по диску.

    Документ — не счётчик: новый документ существует до `git add`, и `--write`
    обязан уметь поправить маркер в нём, иначе вне хука инструмент бесполезен.
    """
    if not path.exists():
        return []
    return sorted(p for p in path.rglob(f"*{suffix}") if p.is_file()
                  and not any(part in {".git", "target", ".lake"} for part in p.parts))


def _counted(path: pathlib.Path, pattern: str, recursive: bool = True) -> list[pathlib.Path]:
    """Что попадает в СЧЁТ — индекс, а не каталог (P-150).

    Число из документа уезжает в коммит, поэтому untracked файл соседнего агента
    не имеет права его двигать: в истории этого файла нет, и чистый клон число
    не воспроизведёт.
    """
    return files_in(path, pattern, recursive=recursive)


def measure(root: pathlib.Path) -> dict[str, int]:
    core_src = root / "core" / "src"
    test_sources = _counted(core_src, "*.rs") + _counted(root / "core" / "tests", "*.rs")
    def _count_default_tests(p: pathlib.Path) -> int:
        lines = p.read_text(encoding="utf-8").splitlines()
        gated = next(
            (i for i, ln in enumerate(lines)
             if "#[cfg(" in ln and 'feature = "lean-ffi"' in ln),
            len(lines),
        )
        return sum(1 for line in lines[:gated] if "#[test]" in line)
    tests = sum(_count_default_tests(p) for p in test_sources)
    test_files = len(_counted(root / "core" / "tests", "*.rs"))
    src_files = len(_counted(core_src, "*.rs", recursive=False))
    bin_files = len(_counted(core_src / "bin", "*.rs", recursive=False))
    tree = count_tree(root)
    medium = tree["libraries"]["Medium"]
    legacy = tree["libraries"]["Legacy"]
    total = tree["total"]
    port = tree["separate"]["PortProbe"]

    gate = (root / "run.sh").read_text(encoding="utf-8")
    python_checks = len(set(re.findall(
        r"preflight_check\s+\S+.*?(checks/[a-z_0-9]+\.py)", gate)))
    return {
        "python_checks": python_checks,
        "tests": tests,
        "test_files": test_files,
        "src_files": src_files,
        "bin_files": bin_files,
        # Два числа файлов на библиотеку (PROTOCOL §12): «на диске» и «несут
        # теоремы». Оба — живые числа, и оба обязаны быть в документе, иначе
        # одно из них пишется рукой и стареет.
        "medium_files": medium.files_on_disk,
        "medium_with_theorems": medium.files_with_theorems,
        "medium_theorems": medium.theorems,
        "legacy_files": legacy.files_on_disk,
        "legacy_with_theorems": legacy.files_with_theorems,
        "legacy_theorems": legacy.theorems,
        "lean_files": total.files_on_disk,
        "lean_with_theorems": total.files_with_theorems,
        "lean_theorems": total.theorems,
        # внешний порт: считается, но в живое число не входит (§12)
        "portprobe_files": port.files_on_disk,
        "portprobe_theorems": port.theorems,
        "exp_scripts": len(_counted(root / "checks", "exp*.py", recursive=False)),
    }


def scan_documents(root: pathlib.Path) -> list[pathlib.Path]:
    return _files(root, ".md")


def update_or_check(root: pathlib.Path, write: bool) -> list[str]:
    values = measure(root)
    problems: list[str] = []
    seen_docs: set[str] = set()

    for path in scan_documents(root):
        try:
            content = path.read_text(encoding="utf-8")
        except OSError as exc:
            problems.append(f"{path}: cannot read: {exc}")
            continue

        matches = list(MARKER.finditer(content))
        if not matches:
            continue
        rel = path.relative_to(root).as_posix()
        seen_docs.add(rel)

        unknown = sorted({m.group(1) for m in matches if m.group(1) not in values})
        if unknown:
            problems.append(f"{rel}: unknown live marker(s): {', '.join(unknown)}")
            continue

        def replacement(match: re.Match[str]) -> str:
            return match.group(0).replace(match.group(2), str(values[match.group(1)]), 1)

        updated = MARKER.sub(replacement, content)
        if write:
            if updated != content:
                path.write_text(updated, encoding="utf-8")
                print(f"UPDATED {rel}")
        elif updated != content:
            for match in MARKER.finditer(content):
                name, found = match.group(1), int(match.group(2))
                expected = values.get(name)
                if expected is not None and found != expected:
                    line = content.count("\n", 0, match.start()) + 1
                    problems.append(f"{rel}:{line}: {name} is {found}, tree has {expected}")

    for required in REQUIRED_DOCS:
        if required not in seen_docs:
            problems.append(f"{required}: required live markers are missing")

    if write and not problems:
        print("live numbers updated:", ", ".join(f"{k}={v}" for k, v in values.items()))
    return problems


def selftest() -> list[str]:
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="live-numbers-") as temp:
        root = pathlib.Path(temp)
        (root / "run.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
        (root / "core" / "src" / "bin").mkdir(parents=True)
        (root / "core" / "tests").mkdir(parents=True)
        (root / "laws" / "Medium").mkdir(parents=True)
        (root / "laws" / "Legacy").mkdir(parents=True)
        (root / "checks").mkdir(parents=True)
        (root / "README.md").write_text(
            "tests <!-- live:tests -->999<!-- /live -->\n"
            "bins <!-- live:bin_files -->999<!-- /live -->\n", encoding="utf-8")
        (root / "laws" / "README.md").write_text(
            "lean <!-- live:lean_theorems -->999<!-- /live -->\n", encoding="utf-8")
        (root / "core" / "src" / "lib.rs").write_text(
            "#[test]\n#[test]\n", encoding="utf-8")
        (root / "core" / "tests" / "one.rs").write_text(
            "#[test]\n", encoding="utf-8")
        (root / "core" / "src" / "bin" / "run.rs").write_text("", encoding="utf-8")
        (root / "laws" / "Medium" / "A.lean").write_text(
            "theorem a : True := by trivial\nlemma b : True := by trivial\n",
            encoding="utf-8")
        (root / "laws" / "Legacy" / "B.lean").write_text(
            "theorem c : True := by trivial\n", encoding="utf-8")
        (root / "checks" / "exp_one.py").write_text("", encoding="utf-8")

        write_errors = update_or_check(root, write=True)
        if write_errors:
            problems.extend(write_errors)
        check_errors = update_or_check(root, write=False)
        if check_errors:
            problems.extend(check_errors)
        readme = (root / "README.md").read_text(encoding="utf-8")
        if "<!-- live:tests -->3<!-- /live -->" not in readme:
            problems.append("write selftest did not update tests marker")
        (root / "README.md").write_text(
            readme.replace("<!-- live:tests -->3<!-- /live -->",
                           "<!-- live:tests -->2<!-- /live -->"),
            encoding="utf-8")
        stale = update_or_check(root, write=False)
        if not any("tests is 2, tree has 3" in p for p in stale):
            problems.append("check selftest did not detect a stale value")

        # ── P-150: счётчики читают индекс. Обе стороны. ─────────────────────
        def git(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", str(root), *args],
                                  capture_output=True, text=True, check=False)

        if git("init", "-q").returncode or git("add", "-A").returncode:
            problems.append("git init/add не сработали: индекс в selftest недоступен")
        else:
            before = measure(root)
            (root / "checks" / "exp_two.py").write_text("", encoding="utf-8")
            (root / "core" / "tests" / "two.rs").write_text("#[test]\n",
                                                            encoding="utf-8")
            stray = measure(root)
            if (stray["exp_scripts"], stray["tests"]) != (before["exp_scripts"],
                                                          before["tests"]):
                problems.append(
                    "untracked файл сдвинул счёт (exp_scripts/tests): читается каталог")
            git("add", "checks/exp_two.py", "core/tests/two.rs")
            staged = measure(root)
            if (staged["exp_scripts"], staged["tests"]) != (before["exp_scripts"] + 1,
                                                            before["tests"] + 1):
                problems.append(
                    "файл из индекса не попал в счёт: untracked и закоммиченный "
                    "неразличимы")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="update every live marker")
    mode.add_argument("--check", action="store_true", help="fail when a marker is stale")
    mode.add_argument("--selftest", action="store_true", help="run a temporary-tree regression test")
    args = parser.parse_args(argv)
    if args.selftest:
        problems = selftest()
    else:
        root = pathlib.Path(__file__).resolve().parents[1]
        problems = update_or_check(root, write=args.write)
    if problems:
        for problem in problems:
            print("WRONG", problem)
        return 1
    if args.check:
        print("live-number markers match the tree")
    elif args.selftest:
        print("live-number generator selftest passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
