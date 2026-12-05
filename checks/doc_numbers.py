"""Do the documents' numbers match the tree?

Three times in three cycles a document was found to state something that had stopped being true:
the README denied features that existed, section 9.7 denied a space of configurations that existed,
and PROTOCOL described a gate of four checks while the gate ran twenty-eight. Each was fixed by hand
and guarded in its own way.

This is the generalisation: the countable facts that documents state - tests, findings, figures,
checks - are compared with the tree here, in one place, for every document that states them.

The test count is taken from `#[test]` in the sources rather than from a run: it is deterministic,
costs nothing, and the run itself is already a separate gate step.

## What --write may touch, and what it must not (B7, PLAN-AUDIT-MERGE-2026-11-30)

The unit-word counts (tests/findings/figures/checks/theorems) are tree state:
a document quoting yesterday's count is stale, not honest, so `--write` syncs
the number with the tree. It replaces the NUMBER only - the word keeps its
declension, so a transition across a declension boundary (...1, ...2-4 versus
the rest) is the author's edit to review in the diff.

Fail-closed, never written:
* the four-outcome wording (a contract, not a count);
* the Lean file-count constructions: a document may mean either the total
  or the with-theorems count, and a writer cannot know which;
* numbers guarded by «на тот момент» / «at that time»: deliberate history.
  The marker must stand in the SAME SENTENCE as the number: a wide character
  window once excused a stale count that merely stood near a historical
  sentence (caught by the selftest).

The noun stems cover the fugitive-vowel forms: «проверок» and «находок» are
not `проверк...`/`находк...` - a stem that stops at the к misses the genitive
plural and lets a stale count through («65 проверок» sailed past the old
stems while the tree had 71).

    python3 checks/doc_numbers.py              # check (this is what the gate runs)
    python3 checks/doc_numbers.py --write      # sync the cosmetic counts in place
    python3 checks/doc_numbers.py --selftest
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

# Счётчик теорем — ОДИН на репозиторий: `checks/theorem_count.py` (определение —
# PROTOCOL.md §12). Здесь он только вызывается: своя копия счёта была третьей,
# и именно она давала «864», пока README показывал 744 — документы спорили не о
# числе, а о приборе. Импорт после DOCS, чтобы sys.path не влиял на чтение файлов.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from theorem_count import count_tree, files_in  # noqa: E402

DOCS = [
    "README.md",
    "PROTOCOL.md",
    "AGENTS.md",
    "NOT-CLAIMED.md",
    "docs/BRIEF-for-models.md",
    "docs/CLAIMS.md",
    "docs/LAWS.md",
    "docs/MODEL.md",
    "docs/UNREPRODUCIBLE.md",
    "docs/WHERE-WE-ARE.md",
    "docs/PAPER-draft.md",
    "laws/README.md",
]

# a claim is "N <unit>" in Russian or English; the capture is wider than the
# stems on purpose - _unit_key rejects verbs (проверил, находит) afterwards
UNITS = {
    "тест": "tests",
    "test": "tests",
    "находк": "findings",
    "находок": "findings",
    "finding": "findings",
    "проверк": "checks",
    "проверок": "checks",
    "check": "checks",
    "фигур": "figures",
    "figure": "figures",
    "теорем": "theorems",
    "theorem": "theorems",
}

# numbers above this in a document are almost always data, not a count of artefacts
MAX_ARTEFACT = 5000

# Verdict vocabulary is part of the protocol contract: the current system has
# five outcomes. Any Markdown statement that it has four is stale, wherever it
# appears (including archival/status documents).
OLD_FOUR_OUTCOMES = re.compile(
    r"(?:\bчетыр(?:е|ё|ех|ёх)\s+исход(?:а|ов)?\b|\bfour\s+outcomes?\b)",
    re.IGNORECASE,
)

# «488 тестов», «371 findings», … - a countable claim about the tree
COUNT_CLAIM = re.compile(
    # `tests whether` / `tests if` are verbs, not counts
    r"\b(\d{1,4})\s+(тест\w*|test\w*\b(?!\s+(?:whether|if|that))|наход\w*|finding\w*|провер\w*|check\w*|фигур\w*|figure\w*)",
    re.IGNORECASE,
)

#: Табличная форма, которую «число-потом-слово» не видит: единица стоит в ячейке
#: ДО числа — `| Rust теста | **488** |` или `| Rust теста: 488 |`. Живёт здесь,
#: потому что ровно эти две строки оставались несогласованными, пока `--write`
#: печатал «синхронизировано», а `log_check` краснел на них же: два прибора
#: расходились на одной и той же лжи.
UNIT_TABLE = re.compile(
    # Между единицей и числом стоит либо граница ячейки, либо двоеточие:
    # `| Rust теста | **488** |` и `| Rust теста: 488 |` — обе формы живые.
    r"\|\s*(?:\*\*)?(?:Rust\s+)?(тест\w*|test\w*)(?:\*\*)?\s*(?:\||:)\s*(?:\*\*)?\s*(\d{1,4})",
    re.IGNORECASE,
)


def _unit_claims(text: str, real: dict[str, int]) -> list[tuple[int, int, str, str]]:
    """Все заявки «число артефактов» с промежутком, где стоит само число.

    Две формы: число перед единицей (`COUNT_CLAIM`) и число в табличной строке
    после ячейки с единицей (`UNIT_TABLE`). Возвращает (start, end, key, как_написано).
    """
    out: list[tuple[int, int, str, str]] = []
    for m in COUNT_CLAIM.finditer(text):
        num = int(m.group(1))
        if num > MAX_ARTEFACT:
            continue
        key = _unit_key(m.group(2))
        if key is None:
            continue
        out.append((m.start(1), m.end(1), key, f"{m.group(1)} {m.group(2)}"))
    for m in UNIT_TABLE.finditer(text):
        num = int(m.group(2))
        if num > MAX_ARTEFACT:
            continue
        key = _unit_key(m.group(1))
        if key is None:
            continue
        out.append((m.start(2), m.end(2), key, f"{m.group(1)} | {m.group(2)}"))
    out.sort()
    return out


# The Lean file count is ambiguous by nature: a document may state the total
# or the with-theorems count, so the writer must never guess (B7: fail-closed).
LEAN_FILE_PATTERNS = [
    r"теорем\w*\s+в\s+(\d{1,4})\s+файл",
    r"(\d{1,4})\s+файл\w*\s+с\s+теорем",
    r"теорем\w*\s+в\s+(\d{1,4})\s+файлах",
]


def check_outcome_wording(root: pathlib.Path) -> list[str]:
    problems = []
    for path in sorted(root.rglob("*.md")):
        if any(part in {".git", "target", ".lake"} for part in path.parts):
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            problems.append(f"{path}: cannot read Markdown")
            continue
        for match in OLD_FOUR_OUTCOMES.finditer(content):
            line = content.count("\n", 0, match.start()) + 1
            rel = path.relative_to(root).as_posix()
            problems.append(f"{rel}:{line}: outdated four-outcome wording")
    return problems


def count_theorems(root: pathlib.Path) -> int:
    """Живое число теорем — по определению PROTOCOL.md §12, а не своё.

    Считает `checks/theorem_count.py`: `^theorem`/`^lemma` с первого столбца,
    комментарии вырезаны, `laws/Medium` + `laws/Legacy`, `PortProbe` отдельно.

    Прежняя версия этой функции считала ВСЁ `laws/` (`rglob`): Medium+Legacy,
    PortProbe и интеграционные копии вместе — 864 на дереве 02.12, тогда как
    README показывал 744, и оба числа были «верны» каждый по своему прибору.
    Разница и была тем спором о 633/613/595, который закрывает §12.
    """
    return count_tree(root)["total"].theorems


def count_tests(root: pathlib.Path) -> int:
    # Feature-gated tests (lean-ffi bridge) do not compile in the default
    # mode, so the default `cargo test` run cannot see them; count only the
    # tests the gate actually runs.
    n = 0
    # Источник файлов — индекс (P-150): untracked `.rs` соседа в чистом клоне
    # не компилируется, значит и числа тестов он двигать не должен.
    for p in files_in(root / "core" / "src", "*.rs") + files_in(
        root / "core" / "tests", "*.rs"
    ):
        lines = p.read_text(encoding="utf-8").splitlines()
        gated = next(
            (i for i, ln in enumerate(lines)
             if "#[cfg(" in ln and 'feature = "lean-ffi"' in ln),
            len(lines),
        )
        for i, line in enumerate(lines[:gated]):
            if "#[test]" in line:
                n += 1
    return n


def _unit_key(unit_word: str) -> str | None:
    low = unit_word.lower()
    for stem, kind in UNITS.items():
        if low.startswith(stem):
            return kind
    return None


def _is_historical(text: str, start: int, end: int) -> bool:
    """A document may quote a historical number deliberately.

    The marker («на тот момент» / «at that time») must stand in the same
    sentence as the number: a wide character window would also exempt a
    stale count that merely stands NEAR a historical sentence (caught by
    the B7 selftest: a stale test count two sentences away was excused).
    """
    separators = re.compile(r"[.!?\n]")
    bstart = 0
    for m in separators.finditer(text, 0, start):
        i = m.start()
        if (
            m.group(0) == "."
            and i > 0
            and i + 1 < len(text)
            and text[i - 1].isdigit()
            and text[i + 1].isdigit()
        ):
            continue  # a decimal point, not a sentence end
        bstart = m.end()
    bend = len(text)
    for m in separators.finditer(text, end):
        i = m.start()
        if (
            m.group(0) == "."
            and i > 0
            and i + 1 < len(text)
            and text[i - 1].isdigit()
            and text[i + 1].isdigit()
        ):
            continue
        bend = m.end()
        break
    sentence = text[bstart:bend].lower()
    return "на тот момент" in sentence or "at that time" in sentence


def _tree_counts(root: pathlib.Path) -> dict[str, int]:
    return {
        "tests": count_tests(root),
        # P-150: находки и фигуры — по индексу. `glob` по каталогу считал
        # untracked `docs/FINDING-EXP-…md` соседнего агента, и `--write` вписывал
        # в документ число, которого в чистом клоне нет (383 -> 384, трижды).
        "findings": len(files_in(root / "docs", "FINDING-*.md", recursive=False)),
        "figures": len(files_in(root / "docs" / "figures", "*.svg", recursive=False)),
        "theorems": count_theorems(root),
        # run.sh может отсутствовать — во временном дереве selftest'а его нет.
        # Тогда проверок ноль, а не FileNotFoundError: `fix_prose_numbers.py
        # --selftest` падал именно здесь, и этого никто не видел, потому что
        # selftest прозы не подключён в run.sh (найдено 05.12 при P-150).
        "checks": len(
            set(re.findall(r"checks/([a-z_0-9]+\.py)",
                           (root / "run.sh").read_text(encoding="utf-8")
                           if (root / "run.sh").exists() else ""))
        ),
    }


def _lean_counts(root: pathlib.Path) -> tuple[int, int, int, int]:
    """(файлов Medium, файлов Legacy, всего на диске, из них с теоремами)."""
    tree = count_tree(root)
    medium = tree["libraries"]["Medium"].files_on_disk
    legacy = tree["libraries"]["Legacy"].files_on_disk
    return medium, legacy, tree["total"].files_on_disk, tree["total"].files_with_theorems


#: Markdown-таблица библиотек Lean: | `Medium` | 61 | 311 | ... .
#: Первый столбец — библиотека, второй — файлы, третий — теоремы. Таблица
#: живёт в README и раньше не попадала ни под один маркер: счётчик «317 в
#: 67 файлах» был верен, а строка «Medium | 61 | 311» — нет, и гейт молчал.
#: Таблица библиотек Lean: `| `Medium` | 113 | 111 | 709 | … |` — библиотека,
#: файлов на диске, из них с теоремами, теорем. Два столбца файлов, а не один:
#: PROTOCOL §12 требует называть оба числа, потому что «113 файлов с теоремами»
#: и «111 файлов с теоремами» — разные утверждения об одном дереве (на диске
#: 113, несут теоремы 111). Пока столбец был один, таблица принимала любое из
#: двух чисел молча — то есть не проверяла ни одного осмысленно.
BT = chr(96)
_CELL = r"[^|]*?(\d{1,4})[^|]*"
LEAN_TABLE_ROW = re.compile(
    "^\\|\\s*" + BT + "(Medium|Legacy)" + BT + "\\s*\\|"
    + _CELL + "\\|" + _CELL + "\\|" + _CELL + "\\|",
    re.MULTILINE,
)


def _lean_table_problems(root: pathlib.Path) -> list[str]:
    """Таблицу Lean читаем по столбцам и сверяем все три числа с деревом."""
    tree = count_tree(root)
    bad: list[str] = []
    seen: set[tuple[str, str]] = set()
    for rel in DOCS:
        path = root / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for m in LEAN_TABLE_ROW.finditer(text):
            lib = m.group(1)
            on_disk, with_th, thms = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
            want = tree["libraries"][lib]
            seen.add((rel, lib))
            if on_disk != want.files_on_disk:
                bad.append(rel + ": таблица Lean, " + lib + ": файлов на диске " + str(on_disk)
                           + ", а в дереве " + str(want.files_on_disk))
            if with_th != want.files_with_theorems:
                bad.append(rel + ": таблица Lean, " + lib + ": из них с теоремами " + str(with_th)
                           + ", а в дереве " + str(want.files_with_theorems))
            if thms != want.theorems:
                bad.append(rel + ": таблица Lean, " + lib + ": теорем " + str(thms)
                           + ", а в дереве " + str(want.theorems))
    # Таблица — единственное место, где проверяются ОБА числа файлов. Если она
    # исчезла (или переехала), проверка не должна молча стать пустой.
    for lib in ("Medium", "Legacy"):
        if ("README.md", lib) not in seen:
            bad.append("README.md: нет строки таблицы Lean для `" + lib + "` — "
                       "проверка двух чисел файлов не работала бы")
    return bad


def check(root: pathlib.Path) -> list[str]:
    """Every problem: wording, unit counts, Lean file counts. The red list."""
    real = _tree_counts(root)
    print("tree:", ", ".join(f"{k} {v}" for k, v in real.items()))
    print()
    problems: list[str] = list(check_outcome_wording(root))
    for rel in DOCS:
        path = root / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for start, end, key, shown in _unit_claims(text, real):
            num = int(text[start:end])
            if num == real[key]:
                continue
            if _is_historical(text, start, end):
                continue
            # Номер строки: без него в PROTOCOL.md на две тысячи строк искать
            # расхождение глазами. У live-маркеров и у log_check номер есть — значит
            # и здесь должен быть (P-069, п.4).
            line = text.count("\n", 0, start) + 1
            problems.append(f"{rel}:{line}: claims {shown} but the tree has {real[key]} {key}")
    medium, legacy, lean_all, lean_with = _lean_counts(root)
    print(f"      lean: {lean_all} files in Medium+Legacy ({medium}+{legacy}), "
          f"{lean_with} with theorems")
    for rel in DOCS:
        path = root / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for pat in LEAN_FILE_PATTERNS:
            for m in re.finditer(pat, text):
                num = int(m.group(1))
                if num not in (lean_all, lean_with):
                    line = text.count("\n", 0, m.start()) + 1
                    problems.append(
                        f"{rel}:{line}: claims {num} Lean files but the tree has "
                        f"{lean_all} ({lean_with} with theorems)"
                    )
    problems += _lean_table_problems(root)
    return problems


def write(root: pathlib.Path) -> tuple[list[str], list[str]]:
    """Sync the cosmetic unit-word counts. Returns (updated files, remaining problems).

    Only the NUMBER is replaced and only in spans the check would flag;
    `newline=""` keeps each document's line endings untouched. Wording,
    Lean file counts and history-marked numbers are never written.
    """
    real = _tree_counts(root)
    updated: list[str] = []
    for rel in DOCS:
        path = root / rel
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8", newline="") as f:
            text = f.read()
        stale = []
        for start, end, key, shown in _unit_claims(text, real):
            if int(text[start:end]) == real[key]:
                continue
            if _is_historical(text, start, end):
                continue
            stale.append((start, end, key, shown))
        if not stale:
            continue
        out = []
        last = 0
        for start, end, key, shown in stale:
            out.append(text[last:start])
            out.append(str(real[key]))
            last = end
            print(f"UPDATED {rel}: {shown} -> {real[key]} {key}")
        out.append(text[last:])
        with path.open("w", encoding="utf-8", newline="") as f:
            f.write("".join(out))
        updated.append(rel)
    problems = check(root)
    return updated, problems


def selftest() -> list[str]:
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="docnum-") as temp:
        root = pathlib.Path(temp)
        (root / "core" / "src" / "bin").mkdir(parents=True)
        (root / "core" / "tests").mkdir(parents=True)
        (root / "docs" / "figures").mkdir(parents=True)
        (root / "laws" / "Medium").mkdir(parents=True)
        (root / "laws" / "Legacy").mkdir(parents=True)
        (root / "checks").mkdir(parents=True)
        (root / "core" / "src" / "lib.rs").write_text("#[test]\n", encoding="utf-8")
        (root / "core" / "tests" / "one.rs").write_text("#[test]\n#[test]\n", encoding="utf-8")
        (root / "docs" / "FINDING-a.md").write_text("one finding\n", encoding="utf-8")
        (root / "docs" / "figures" / "f.svg").write_text("<svg/>\n", encoding="utf-8")
        (root / "laws" / "Medium" / "A.lean").write_text(
            "theorem a : True := by trivial\n", encoding="utf-8")
        (root / "laws" / "Legacy" / "B.lean").write_text(
            "theorem b : True := by trivial\n", encoding="utf-8")
        (root / "run.sh").write_text(
            "python3 checks/foo.py\npython3 checks/bar.py\n", encoding="utf-8")
        # tests=3, findings=1, figures=1, theorems=2, checks=2
        (root / "README.md").write_text(
            "Дерево держит 2 теста, 4 находки и 9 проверок.\n"
            "Раньше было 40 проверок (на тот момент).\n"
            "теорем в 7 файлах\n"
            "четыре исхода\n",
            encoding="utf-8")
        before = check(root)
        joined = "\n".join(before)
        if "claims 2 теста" not in joined:
            problems.append("check did not flag the stale test count")
        if "claims 9 проверок" not in joined:
            problems.append("check did not flag the stale check count")
        if "7 Lean files" not in joined:
            problems.append("check did not flag the stale Lean file count")
        if "four-outcome" not in joined:
            problems.append("check did not flag the four-outcome wording")
        if "40 проверок" in joined:
            problems.append("check flagged the historical number that must be exempt")
        updated, remaining = write(root)
        if "README.md" not in updated:
            problems.append("write did not update the stale counts")
        after = (root / "README.md").read_text(encoding="utf-8")
        if "3 теста" not in after:
            problems.append("write did not sync the test count to the tree")
        if "2 проверок" not in after:
            problems.append("write did not sync the check count to the tree")
        if "1 находки" not in after:
            problems.append("write did not sync the finding count to the tree")
        if "40 проверок (на тот момент)" not in after:
            problems.append("write touched the historical number")
        if "теорем в 7 файлах" not in after:
            problems.append("write touched the ambiguous Lean file count")
        if "четыре исхода" not in after:
            problems.append("write touched the outcome wording")
        rejoined = "\n".join(remaining)
        if "7 Lean files" not in rejoined:
            problems.append("remaining problems lost the Lean file count")
        if "four-outcome" not in rejoined:
            problems.append("remaining problems lost the outcome wording")

        # ── P-150: находки считаются по индексу. Обе стороны. ───────────────
        def git(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", str(root), *args],
                                  capture_output=True, text=True, check=False)

        if git("init", "-q").returncode or git("add", "-A").returncode:
            problems.append("git init/add не сработали: индекс в selftest недоступен")
        else:
            base = _tree_counts(root)["findings"]
            readme_before = (root / "README.md").read_text(encoding="utf-8")
            # Сторона 1: чужая untracked находка не двигает ни число, ни документ.
            (root / "docs" / "FINDING-EXP-9999.md").write_text(
                "proof\n", encoding="utf-8")
            if _tree_counts(root)["findings"] != base:
                problems.append(
                    "untracked FINDING сдвинул число находок: считается каталог, а не индекс")
            touched, _ = write(root)
            if "README.md" in touched:
                problems.append(
                    "писатель переписал документ из-за untracked FINDING (P-150)")
            if (root / "README.md").read_text(encoding="utf-8") != readme_before:
                problems.append("untracked FINDING изменил число находок в документе")
            # Сторона 2: находка, вошедшая в историю, двигает и число, и документ.
            git("add", "docs/FINDING-EXP-9999.md")
            git("-c", "user.name=selftest", "-c", "user.email=selftest@local",
                "-c", "commit.gpgsign=false", "commit", "-q", "-m", "finding")
            committed = _tree_counts(root)["findings"]
            if committed != base + 1:
                problems.append(
                    f"закоммиченный FINDING не попал в число: {committed}, "
                    f"ожидалось {base + 1}")
            write(root)
            if f"{committed} находки" not in (root / "README.md").read_text(encoding="utf-8"):
                problems.append("после коммита писатель не привёл число находок к индексу")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Do the documents' numbers match the tree?")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="fail when a document is stale (default)")
    group.add_argument("--write", action="store_true", help="sync the cosmetic unit-word counts")
    group.add_argument("--selftest", action="store_true", help="run a temporary-tree regression test")
    args = parser.parse_args(argv)
    root = pathlib.Path(__file__).resolve().parents[1]
    if args.selftest:
        problems = selftest()
        if problems:
            for problem in problems:
                print(f"  WRONG {problem}")
            print(f"РАСХОЖДЕНИЙ: {len(problems)}")
            return 1
        print("doc_numbers selftest passed")
        return 0
    if args.write:
        _, problems = write(root)
        for problem in problems:
            print(f"  WRONG {problem}")
        print()
        if problems:
            print(f"РАСХОЖДЕНИЙ: {len(problems)} (write их не трогает: fail-closed)")
            return 1
        print("Числа в документах синхронизированы с деревом.")
        return 0
    problems = check(root)
    for problem in problems:
        print(f"  WRONG {problem}")
    print()

    # Живые маркеры проверяет tools/live_numbers.py, но вердикт печатает ЭТОТ файл.
    # До 03.12 делегирование стояло в __main__ уже ПОСЛЕ печати, поэтому вывод
    # «Числа в документах совпадают с деревом» сопровождал rc=1, а провал live-проверки
    # не входил в РАСХОЖДЕНИЙ (P-069). Теперь один вердикт и один счёт.
    live_rc, live_out = _live_numbers_check(root)
    if live_out:
        print(live_out.rstrip())
    live_failed = live_rc != 0
    if problems or live_failed:
        total = len(problems) + (1 if live_failed else 0)
        suffix = " (включая tools/live_numbers.py --check)" if live_failed else ""
        print(f"РАСХОЖДЕНИЙ: {total}{suffix}")
        return 1
    print("Числа в документах совпадают с деревом.")
    return 0


def _live_numbers_check(root: pathlib.Path) -> tuple[int, str]:
    """Вернуть (rc, вывод) проверки живых маркеров. Отсутствие инструмента — провал."""
    tool = root / "tools" / "live_numbers.py"
    if not tool.exists():
        return 1, "WRONG tools/live_numbers.py отсутствует: живые маркеры не проверены"
    import subprocess
    try:
        r = subprocess.run([sys.executable, str(tool), "--check"], cwd=root,
                           capture_output=True, text=True, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, f"WRONG tools/live_numbers.py не запустился: {exc}"
    return r.returncode, (r.stdout or "") + (r.stderr or "")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
