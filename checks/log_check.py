"""The numbers in the docs must match the numbers in the tree.

`docs/PLAN-NEXT.md` §2 A3 records the problem this file exists for: three
documents claimed three different theorem counts (317, 290, 281) and none of
them said which tree they were counting. A number in prose is a claim like any
other, and an unchecked claim drifts.

## What is checked

The **live** claims — the ones a reader would take as a statement about the
tree today. Everything else is a dated record and is skipped.

A file is **frozen** when its name says it is a record of a past state:
`docs/FINDING-*.md`, `docs/SYNTHESIS-*.md`, `LESSONS.md`, `docs/ELIMINATED.md`,
`docs/VISION.md`, `docs/PLAN.md`, `docs/PLAN-EXPERIMENTS.md`,
`docs/MASTER_PLAN.md`. These carry a date and a count from that date; rewriting
them would be falsifying the record. `docs/PLAN-NEXT.md` is frozen too — it is
the plan that *describes* this drift, and its numbers are quotations of the
wrong claims.

A line inside a live file is skipped when it is marked historical by wording:
`HISTORICAL`, `историческ`, `предыдущ`, `previous`, `ранее`, `было`, `→`.

Everything else must match one of the three counts the tree actually gives
(`Medium`, `Legacy`, their sum).

## Why tests are counted too

The first version of this gate counted theorems and files only. Four live
documents then claimed `127 тестов Rust` — the number of *inline* `#[test]`
items in `core/src/` — while the tree had 210, because `core/tests/` holds 83
more that no `grep` over `src/` can see. The gate was built to stop exactly
this drift and left the neighbouring number unguarded, which is the failure
mode it exists for: a checked number reads as "the numbers are checked".

The test count is measured by running the tests, not by counting attributes.
`#[test]` is a marker, not a test: `#[ignore]` and `#[cfg(...)]` decide
whether it runs, and the claim in `docs/CLAIMS.md` is about what passes.
Running takes minutes, so the count is cached by the hash of `core/` and
recomputed when the source changes; `--no-test-count` skips it entirely and
then the test claims are not checked at all (and the gate says so).

## What is NOT checked

Whether a theorem is *interesting*. `docs/MASTER_PLAN.md` says "198 theorems
are 198 statements, not 198 substantive laws" — a different question, and no
script answers it.

## Why the file count is checked separately

`317 теорем в 66 файлах` was wrong: 66 is the number of `.lean` files under
`laws/`, but 317 = 290 (Medium) + 27 (Legacy), and Medium is 56 files. The
number of files that *contain* the theorems is 64. Counting files and theorems
with the same glob is the mistake; this script counts them with the same
function so they cannot disagree.

Usage:
    python3 checks/log_check.py
    python3 checks/log_check.py --selftest
    python3 checks/log_check.py --no-test-count
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: Счётчик теорем — ОДИН на репозиторий: `checks/theorem_count.py` держит код и
#: selftest, PROTOCOL.md §12 держит то же определение словами. Здесь оно не
#: повторяется: три копии одного счёта и дали 633 / 613 / 595 / 744 сразу.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from theorem_count import Counts, count as count_library  # noqa: E402

#: Files that are a dated record of a past state, not a live claim.
FROZEN = (
    "LESSONS.md",
    "docs/ELIMINATED.md",
    "docs/MASTER_PLAN.md",
    "docs/PLAN.md",
    "docs/PLAN-EXPERIMENTS.md",
    "docs/PLAN-NEXT.md",
    "docs/VISION.md",
    # The journal of past states: its numbers describe the tree as it was on a date, exactly like a
    # finding. Rewriting them would be falsifying the record, and the live numbers are checked in the
    # documents that state them as current.
    "docs/agent/AGENT-HISTORY.md",
    # Журнал циклов — такой же датированный снимок, как AGENT-HISTORY, и по
    # правилу audit_append_only прошлые записи НЕЛЬЗЯ править. Пока журнала не
    # было в этом списке, две проверки требовали противоположного: log_check
    # краснел на «803 теоремы» в записи от 04.12 (в дереве уже 826), а
    # audit_append_only краснел на самой попытке это исправить. Противоречие
    # двух судей — дефект гейта, а не запись; живое число проверяется там, где
    # оно заявлено как живое (PROTOCOL, CLAIMS, LAWS, BRIEF-for-models).
    "docs/agent/AGENT_LOG.md",
)
FROZEN_PREFIX = (
    "docs/FINDING-", "docs/SYNTHESIS-", "docs/LAW-",
    # Записи прогонов внутри бандлов экспериментов: их числа — про модули ЭТОГО
    # прогона (DriftKernel, BmEigen), а не про дерево; переписывать
    # = подделывать запись (тот же принцип, что у docs/FINDING-*). 03.12 бандлы
    # DQ7O/P/Q вошли в git (P-065) — до этого проверка не видела их вовсе.
    "lab/workcells/experiments/results/",
    # Зеркала почты и исторические аудиты: их числа описывают момент записи, а не
    # текущее дерево. Переписывать их = подделывать запись (тот же принцип, что у
    # FINDING). CODER-INBOX/CODER-MAIL генерируются watcher'ом из сообщений агентов
    # и цитируют то, что агент писал в тот момент.
    "docs/CODER-INBOX.md", "docs/CODER-MAIL.md", "docs/audit/",
    # MAIN-INBOX и MAIL-INBOX генерируются watcher-ом каждую минуту из
    # control.db и веток coder/*. Они ЦИТИРУЮТ сообщения агентов с их числами
    # на момент записи — переписывать их значило бы подделывать переписку.
    "docs/MAIN-INBOX.md", "docs/agent/MAIL-INBOX.md",
    # PROBE-TRIAGE генерируется tools/probe_bridge.py (маркер GENERATED_MARKER
    # в шапке): его числа — снимок очереди probe на момент генерации, не
    # притязания о дереве. Тот же принцип, что MAIN-INBOX/MAIL-INBOX.
    "docs/PROBE-TRIAGE.md",
    # AGENT_STATE и AUDIT-VERIFY — датированные снимки состояния:
    # их числа описывают момент записи, переписывать = подделывать.
    "docs/agent/AGENT_STATE.md", "docs/agent/AUDIT-VERIFY-2026-11-30.md",
    # laws/README.md содержит историю разбора restatement-деклараций:
    # числа там — состояние на момент того разбора, а не текущее дерево.
    "laws/README.md",
    # Снимки измерения на дату (карта Python, профиль гейта, блокеры):
    # их числа описывают состояние НА МОМЕНТ замера, а не текущее дерево.
    # Переписывать их значило бы подделать измерение.
    # Отчёты формализатора — датированные снимки на 02.12.
    "docs/agent/LEAN-MODULES.md", "docs/agent/REPORT-LEAN-INTEGRATION.md", "docs/agent/LEAN-RESEARCH-WORKFLOW.md",
    "docs/PYTHON-MAP.md", "docs/GATE-PROFILE.md", "docs/PLAN-LANGUAGES.md",
    "docs/P0-BLOCKERS.md", "docs/CANON-REGISTRY.md", "docs/LINT-AS-DATA.md",
    # Реестр инструментов описывает ВНЕШНИЕ библиотеки (Physlib: 1621 файл, 488
    # теорем не в нашем дереве) и историю их внедрения. Числа там — про чужое.
    "docs/TOOLS-REGISTRY.md",
    "docs/agent/METRICS.md",  # генерируется tools/lab_metrics.py: числа отражают его определения, а не log_check
    # Аудиты записей PROBLEMS: датированные снимки замера (тот же принцип, что AGENT_STATE и
    # AUDIT-VERIFY). Числа в них — цитаты команд на дату, и переписывать их значило бы
    # подделывать измерение. 04.12 такой отчёт уронил гейт на фразе «файлов 152» из
    # цитаты вывода, то есть проверка читала доказательство как притязание.
    "docs/agent/PROBLEMS-AUDIT-",
    # Внешние аудиты с датой в имени (docs/AUDIT-2026-12-04-EXTERNAL.md) —
    # цитаты чужого разбора на дату; их числа не про сегодняшнее дерево.
    "docs/AUDIT-2026-",
)

#: Wording that marks a mention as a record of the past, not a live claim.
#: A marker that the gate does not recognise is worse than no marker: the
#: sentence LOOKS annotated and still fails. `на эту дату` is here because it
#: is the wording `laws/README.md` actually uses.
#:
#: `до` and `было` earn their place by the same rule: `PROTOCOL.md` and
#: `docs/CLAIMS.md` describe the state *before* the 2026-11-13 fix ("До
#: 2026-11-13 там лежали 50 файлов", "раньше 35 из 48 ни разу не собирались").
#: Those are the evidence for the fix, not claims about the tree today.
HISTORICAL = (
    "historical", "историческ", "предыдущ", "previous", "ранее", "раньше",
    "было", "до 2026", "датированная запись", "на эту дату", "на ту дату",
    "по состоянию на", "→",
)

#: `317 теорем`, `290 theorems`, `281 теорема`
THEOREM_RE = re.compile(r"\b(\d{2,4})\s*(?:теорем|theorem)", re.IGNORECASE)
#: `66 файлах`, `56 files`
FILE_RE = re.compile(r"\b(\d{2,4})\s*(?:файл|file)", re.IGNORECASE)

#: A count that is part of a name, not a claim about the tree: `11 теорем-
#: тавтологий` names the set that was removed, and `306 теорем` in the same
#: table is `317 − 11` — an arithmetic identity, not a fresh measurement.
#: Flagging those teaches the reader to ignore the gate.
DERIVED_RE = re.compile(r"теорем-тавтолог|тавтологий из", re.IGNORECASE)

#: `210 тестов`, `192 tests`, `127 тестов Rust`. `тест` alone is enough: the
#: drift that motivated this pattern wrote `127 тестов Rust` and `192 теста`.
#:
#: The `\W*` is not decoration. In `| Rust тестов | **192** |` the number is
#: separated from the noun by `**`, and `\s*` does not step over it — so the
#: first version of this pattern matched `192 тестов` in prose and missed every
#: bolded table cell, which is where the stale numbers actually live. The
#: selftest caught it: two `fires` cases stayed silent.
#:
#: The negative lookbehind is there because `\W*` stepped over `§` and
#: `.` too. `> Правка ... по разбору шестого круга §1.11).** Тест «тривиальное
#: ядро» снят` was read as the claim "11 тестов" and reported as a drift: a
#: false positive in the gate, not a stale number in the document. A number
#: that is the tail of a section reference is not a claim about the tree.
#:
#: `\W*` also steps over `|`, which is why a table row is matched as a whole
#: and not cell by cell: in `| Rust тестов | **192** |` the noun comes BEFORE
#: the number, so a number-first pattern cannot see it. `TABLE_ROW_RE` handles
#: that shape; `TEST_RE` handles prose.
# Класс дефекта, найденный аудитом 03.12: `\W*` перешагивал и `·`, и `|`, поэтому
# «tools **177** · тестов **…**» и «64 тестовых средах» читались как заявка о
# числе тестов дерева. `[^\w·|]*` держит жирный (`**`) и пробелы, но
# останавливается на разделителе колонок и на маркере списка; `(?!ов\w)`
# отсекает прилагательное «тестовых».
TEST_RE = re.compile(r"(?<![\d.§])\b(\d{2,4})[^\w·|]*(?:тест|test)(?!ов\w)", re.IGNORECASE)

#: A markdown table row whose header cell names the unit and whose value cell
#: carries the number: `| Rust тестов | **210** |`. The unit may be in any
#: cell, so the row is matched as a whole and the number is taken from the
#: cell that is not the unit cell.
#:
#: This is the shape every count table in `docs/CLAIMS.md` uses, and it is the
#: shape the prose pattern cannot see. Matching rows instead of cells is the
#: difference between a gate that checks the tables and one that appears to.
TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
TEST_UNIT_RE = re.compile(r"(?:тест\w*|test\w*)", re.IGNORECASE)

#: Where the cached test count lives. Under `target/` because it is derived
#: from `core/` and must not be committed — a stale committed count would be
#: the same defect this gate is about.
TEST_CACHE = ROOT / "core" / "target" / "log_check-test-count.json"


def count_theorems(directory: Path) -> Counts:
    """Три числа одной библиотеки — по ОДНОМУ определению (PROTOCOL.md §12).

    **Что считается.**

    * Объявление с ключевым словом `theorem` или `lemma` в НАЧАЛЕ строки
      (`^theorem` / `^lemma`, первый столбец). Локальная лемма с отступом
      (`have`, `lemma` внутри `where`) объявлением библиотеки НЕ является: у
      неё нет имени в пространстве имён модуля, и `#print axioms` её не видит.
    * Комментарии вырезаются ДО счёта: закомментированная теорема — не
      теорема, и `sorry` в комментарии — не `sorry`.
    * В живое число входят `laws/Medium` + `laws/Legacy`. `laws/PortProbe`
      (порт внешней библиотеки mcdoll/DynamicalSystems) считается ОТДЕЛЬНО и
      в число не входит; интеграционные копии `laws/*.integration.lean` — тоже
      (это те же утверждения под теми же именами, за их дрейфом следит
      отдельная проверка).
    * Файлы — ДВА числа, оба обязательны и оба живут в возврате:
      `files_on_disk` (сколько `.lean` лежит в каталоге) и
      `files_with_theorems` (сколько из них несут хотя бы одно объявление).
      `laws/Medium` — 113 на диске, 111 с теоремами; фраза «113 файлов с
      теоремами» подменяет одно число другим, и это дефект документа, а не
      округление.

    **Почему одна функция.** Их было три: своя здесь, своя в
    `tools/live_numbers.py` (`^(theorem|lemma)`, Medium+Legacy) и своя в
    `checks/doc_numbers.py` (всё `laws/`, вместе с PortProbe и копиями). Из
    трёх приборов вышли 633 / 613 / 595 / 744 в документах — спорили не числа,
    а определения. Поэтому счёт живёт в `checks/theorem_count.py`, здесь —
    определение словами и вызов; `--selftest` модуля краснеет на подложенной
    теореме в комментарии, на лемме с отступом и на файле без объявлений.

    `rglob`, а не `glob`: `laws/PortProbe` лежит в ПОДКАТАЛОГАХ
    (`PortProbe/Stability/Lyapunov.lean` и т.д.). С `glob` порт давал (0, 0),
    и разница с `doc_numbers` (595 против 499) объяснялась ошибкой прибора,
    а не определением (proposal 92 кодера).
    """
    return count_library(directory)


def test_counts_in(line: str) -> list[int]:
    """Every number in `line` that claims to be a test count.

    Two shapes, because the docs use two:

    * prose — `127 тестов Rust`, `192 tests`: number then unit;
    * a table row — `| Rust тестов | **210** |`: unit in one cell, number in
      another. The row is matched whole, and the number is taken from any cell
      that is not the unit cell. Restricting it to the row is what keeps
      `| 317 теорем Lean | собираются |` from being read as a test count.

    In a table the unit and the number may share a cell (`| Rust тестов: 210 |`),
    so the unit is cut out of the cell instead of the cell being skipped. What
    is left must still be a bare number: `| 7 утверждений |` and
    `| `cargo test` |` produce nothing.
    """
    out = [int(m.group(1)) for m in TEST_RE.finditer(line)]
    # An inline code span is a name, not a claim: `preflight/build/test/lean`
    # made TEST_UNIT_RE see a unit in a table of contents whose bare `12` cell
    # was then read as a test count (PLAN-AUDIT-MERGE, the c1008 probe). The
    # unit search runs on the row with its code spans removed; a real count
    # outside a span is still a count.
    unit_line = re.sub(r"`[^`]*`", " ", line)
    if TABLE_ROW_RE.match(unit_line) and TEST_UNIT_RE.search(unit_line):
        cells = unit_line.strip().strip("|").split("|")
        for i, cell in enumerate(cells):
            if not TEST_UNIT_RE.search(cell):
                continue
            rest = TEST_UNIT_RE.sub(" ", cell)
            # The unit takes its colon with it, and a bare `Rust` qualifier is
            # allowed in front: `| Rust тестов: 210 |` is one claim.
            rest = re.sub(r"[\s:]*[:：][\s:]*", " ", rest)
            rest = re.sub(r"\bRust\b", " ", rest)
            m = re.fullmatch(r"\s*\**\s*(\d{2,4})\s*\**\s*", rest)
            if m:
                out.append(int(m.group(1)))
                continue
            # Число в СОСЕДНЕЙ ячейке — только если эта ячейка состоит из одной
            # единицы (`| Rust тестов | **210** |`). Раньше бралось любое «голое»
            # число в строке, где вообще упомянуты тесты, и строка
            # `| `lab/` | 290 | … тесты |` читалась как «290 тестов» — ложное
            # срабатывание на сгенерированной карте репозитория (аудит 03.12).
            if (re.fullmatch(r"\s*\**\s*(?:Rust\s+)?(?:тест\w*|test\w*)\s*\**\s*", cell)
                    and i + 1 < len(cells)):
                m2 = re.fullmatch(r"\s*\**\s*(\d{2,4})\s*\**\s*", cells[i + 1])
                if m2:
                    out.append(int(m2.group(1)))
    return out


def source_hash(directory: Path) -> str:
    """Hash of every source file that can change the test count.

    `Cargo.toml` is in because a new `[[test]]` target or a feature flag
    changes what runs. `build.rs` is in because it decides whether the Lean
    bridge or the stub is linked, and the two have different tests.
    """
    h = hashlib.sha256()
    for f in sorted(directory.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(directory).as_posix()
        if rel.startswith("target/") or "/target/" in rel:
            continue
        if f.suffix not in (".rs", ".toml", ".lean"):
            continue
        h.update(rel.encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def count_tests(core: Path, allow_run: bool = True) -> tuple[int, int, str]:
    """(passed, failed, how) for the Rust tests, measured or from cache.

    Counting `#[test]` attributes answers a different question than the docs
    ask. `docs/CLAIMS.md` says "210 passed, 0 failed", so the only honest
    source is the runner. It costs minutes, hence the cache keyed by source
    hash; `how` says whether the number was measured now, reused, or refused.
    """
    key = source_hash(core)
    # A skipped run must not be re-enabled by a cache another run left behind:
    # c1008's preflight checked the test claims it was told to skip because a
    # probe had warmed `core/target/log_check-test-count.json`. The flag says
    # the claims are not verified this run; a warm cache is not consent.
    if not allow_run:
        return 0, 0, "skipped"
    cache = TEST_CACHE
    try:
        cached = json.loads(cache.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cached = None
    if cached and cached.get("source_hash") == key:
        return cached["passed"], cached["failed"], "cache"

    if not allow_run:
        return 0, 0, "skipped"

    env = dict(os.environ)
    # Without lean on PATH `build.rs` writes the stub and the bridge tests are
    # not the bridge tests. The same trap `docs/CLAIMS.md` records.
    elan = Path.home() / ".elan" / "bin"
    if elan.is_dir():
        env["PATH"] = f"{elan}{os.pathsep}{env.get('PATH', '')}"
    proc = subprocess.run(
        ["cargo", "test", "--release", "--tests", "--", "--test-threads=1"],
        cwd=core, capture_output=True, text=True, env=env,
    )
    # `cargo test` prints one `test result:` line per binary. Summing them is
    # the only way to get the total; the last line alone is one binary.
    passed = failed = 0
    for m in re.finditer(r"test result: \w+\. (\d+) passed; (\d+) failed", proc.stdout):
        passed += int(m.group(1))
        failed += int(m.group(2))
    if passed == 0 and proc.returncode != 0:
        return 0, 0, "failed-to-run"
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(
            json.dumps({"source_hash": key, "passed": passed, "failed": failed}),
            encoding="utf-8",
        )
    except OSError:
        pass
    return passed, failed, "measured"


def live_sorry(directory: Path) -> list[str]:
    """`sorry` that is code, not prose.

    Both current hits in `laws/Medium/FoldPeriodic.lean` are inside the module
    docstring, explaining that a `sorry` was removed. Counting them would make
    the "0 живых sorry" claim permanently false.
    """
    hits = []
    for f in sorted(directory.rglob("*.lean")):
        # 09.12: на раннере `laws/.lake/packages` — НАСТОЯЩИЙ каталог после сборки
        # (локально это симлинк на общий кэш, и rglob в него не заходит). Без этой
        # строки `sorry` из исходников Mathlib читается как наш живой `sorry`, и
        # гейт краснеет только на CI (прогоны 48170360303: «НО: есть живые sorry»).
        if ".lake" in f.parts:
            continue
        in_doc = False
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("/-"):
                in_doc = True
            if in_doc:
                if stripped.endswith("-/"):
                    in_doc = False
                continue
            if stripped.startswith("--"):
                continue
            if re.search(r"\bsorry\b", line):
                # Путь может быть вне репозитория (selftest собирает дерево во
                # временном каталоге): `relative_to` там бросает исключение, и
                # прибор падал вместо ответа.
                try:
                    shown = f.relative_to(ROOT)
                except ValueError:
                    shown = f
                hits.append(f"{shown}:{n}: {stripped}")
    return hits


def is_frozen(rel: str) -> bool:
    return rel in FROZEN or rel.startswith(FROZEN_PREFIX)


def markdown_files() -> list[Path]:
    """Every tracked `.md`, with Git's quoting undone.

    `git ls-files` quotes any path that holds non-ASCII bytes (Cyrillic file
    names are the norm in `.dsh-switchman/`) and escapes each byte as `\\NNN`.
    Splitting that stdout on whitespace yields a path that does not exist, and
    the gate died with `FileNotFoundError` — a crash, not a verdict. `-z`
    turns the quoting off and separates names with NUL, which cannot occur in
    a path, so the split is exact.
    """
    out = subprocess.run(
        ["git", "ls-files", "-z", "*.md"],
        cwd=ROOT, capture_output=True, check=True,
    )
    names = out.stdout.decode("utf-8").split("\0")
    # `literature/` is data, not documentation: external research reports carry years and counts
    # ("... (2014, Testing Turing's theory ...)") that are not claims about the tree. Scanning them
    # produced false drift twice, and silencing the report instead would mean editing someone else's
    # record. The same goes for `probes/`, which is scratch work by definition.
    # `.coord/` — операционный слой: карточки задач, RESULT и письма агентов. Там числа относятся к
    # процессу («10 файлов», «областей с *»), а не к дереву, и попытка сверять их с миром дала ложный
    # дрейф сразу после того, как эти файлы попали в git (цикл 635).
    skip = ("literature/", "probes/", ".coord/")
    return [ROOT / p for p in names if p and not p.startswith(skip)]


#: A section is dated when its heading carries a date (`## 15. Из сессии
#: 2026-11-11`) or says so in words. The marker then covers the whole section,
#: not the three lines above the number: a table of six failures cannot carry
#: the marker on every row, and a marker that only works three lines up is a
#: marker nobody will place.
SECTION_DATE_RE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
SECTION_MARK = "датированная запись"
HEADING_RE = re.compile(r"^#{1,6}\s")


def dated_sections(lines: list[str]) -> list[bool]:
    """Per line: is this line inside a section declared to be a dated record?"""
    inside = []
    dated = False
    for line in lines:
        if HEADING_RE.match(line):
            # A new heading resets the scope; only a heading can open one.
            dated = bool(
                SECTION_DATE_RE.search(line) or SECTION_MARK in line.lower()
            )
        inside.append(dated)
    return inside


LOG = "docs/agent/AGENT_LOG.md"
LOG_DIR = "docs/agent/AGENT_LOG.d"
CYCLE_RE = re.compile(r"^###\s+Цикл\s+(\d+)\b", re.MULTILINE)


def combine_journal_text(primary: str, supplements: list[str]) -> str:
    """Read commit receipts from the main journal and append-only sidecars."""
    return "\n".join([primary, *supplements])


def journal_text_from_worktree() -> str:
    primary = (ROOT / LOG).read_text(encoding="utf-8") if (ROOT / LOG).exists() else ""
    directory = ROOT / LOG_DIR
    supplements = [p.read_text(encoding="utf-8") for p in sorted(directory.glob("*.md"))] if directory.is_dir() else []
    return combine_journal_text(primary, supplements)


def journal_text_at_head() -> str | None:
    """Read the same journal set from HEAD, excluding uncommitted sidecars."""
    try:
        names = [LOG]
        listing = subprocess.run(
            ["git", "ls-tree", "-r", "--name-only", "HEAD", "--", LOG_DIR],
            cwd=ROOT, capture_output=True, text=True, timeout=30, check=True,
        ).stdout
        names.extend(line for line in listing.splitlines() if line.endswith(".md"))
        parts = []
        for name in names:
            out = subprocess.run(
                ["git", "show", "HEAD:" + name], cwd=ROOT,
                capture_output=True, text=True, timeout=30,
            )
            if out.returncode == 0:
                parts.append(out.stdout)
        return combine_journal_text(parts[0] if parts else "", parts[1:])
    except (OSError, subprocess.SubprocessError):
        return None


def strip_fences(text: str) -> str:
    """Drop fenced code blocks: an example is not a record.

    The journal opens with a template that shows the six-field format inside a
    ``` fence, and the template line reads exactly like a cycle heading. A gate
    that counts it as cycle N reads its own instructions as data -- and then
    reports a numbering gap that does not exist. Fenced blocks are examples,
    quoted output and shell snippets; none of them are records.
    """
    out, inside = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            inside = not inside
            continue
        if not inside:
            out.append(line)
    return "\n".join(out)


def cycles_in_log(text: str) -> list[int]:
    """Cycle numbers declared in the journal, in file order."""
    return [int(m.group(1)) for m in CYCLE_RE.finditer(strip_fences(text))]


def commits_named_in_log(text: str) -> set[str]:
    """Short hashes the journal names, outside fenced examples."""
    return set(re.findall(r"`([0-9a-f]{7,40})`", strip_fences(text)))


def parse_journal_backlog(raw: str) -> list[tuple[str, str]]:
    """Keep authored commits; ignore only GitHub's synthetic PR merge ref.

    The PR merge ref subject is exactly 'Merge <head-sha> into <base-sha>'.
    Ordinary merge commits (including 'Merge pull request #N ...') are real
    project history and must still receive a journal receipt.
    """
    out: list[tuple[str, str]] = []
    synthetic_pr_merge = re.compile(r"^Merge [0-9a-f]{40} into [0-9a-f]{40}$")
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split(" ", 1)
        if len(parts) != 2:
            raise ValueError(f"unparseable git log record: {line!r}")
        short_hash, subject = parts
        if synthetic_pr_merge.fullmatch(subject):
            continue
        out.append((short_hash, subject))
    return out


def commits_since_log() -> list[tuple[str, str]]:
    """Commits after the one the journal itself was last touched in.

    The main journal is kept intact; oversized append-only records may live in
    docs/agent/AGENT_LOG.d/*.md. The last commit touching either location is the
    last commit that had a record. Everything after it is the backlog.
    """
    last = subprocess.run(
        ["git", "log", "-1", "--format=%H", "--", LOG, LOG_DIR],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.strip()
    rng = "HEAD" if not last else f"{last}..HEAD"
    raw = subprocess.run(
        ["git", "log", "--format=%h %s", rng],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    return parse_journal_backlog(raw)


def _head_text() -> str | None:
    """Версия журнала из HEAD — для одного вопроса (P-158): покрыт ли бэклог
    записью, которая уже в истории, или только незакоммиченной правкой."""
    return journal_text_at_head()


def uncommitted_coverage(backlog: list[tuple[str, str]], covered_tree: set[str],
                         covered_committed: set[str]) -> list[str]:
    """Хэши бэклога, покрытые ТОЛЬКО незакоммиченной правкой журнала (P-158).

    Журнал читается из рабочего дерева, а бэклог считается по git, поэтому одна
    незакоммиченная строка делает прогон зелёным ЗДЕСЬ и красным в чистом клоне.
    Запретить это нельзя: запись пишут до коммита, и назвать собственный коммит
    она не может — с запретом гейт неудовлетворим. Но и молчать нельзя: зелёный,
    который держится на несохранённом, не отличим от зелёного по факту.
    """
    return [h for h, _ in backlog if h in covered_tree and h not in covered_committed]


def log_drift() -> tuple[list[str], list[str]]:
    """Two questions, both about the journal being a record or a decoration.

    (a) Numbering: cycles are 1, 2, 3, ... A gap or a repeat means the journal
        is not a sequence and cannot be read as one.
    (b) Backlog: every commit after the last one that touched the journal must
        have a cycle record. This is docs/PLAN-NEXT.md A1 -- without it the
        journal silently stops being written and nothing notices. It did stop:
        one cycle was written while commits kept coming.
    """
    out: list[str] = []
    notes: list[str] = []
    path = ROOT / LOG
    if not path.exists():
        return [f"{LOG}: нет файла журнала"], notes
    raw = path.read_text(encoding="utf-8")
    nums = cycles_in_log(raw)
    # A fence that never closes turns the whole journal into one code block, and an empty list of
    # cycles passes every numbering rule: that is a check that cannot fail. Name it instead.
    # An odd number of fences means some part of the journal is inside a code block. It may be the tail
    # only: then the numbering still looks continuous and the last cycles silently disappear. The count
    # is checked on its own, not only when nothing parsed.
    if raw.count("```") % 2 == 1:
        out.append(f"{LOG}: незакрытый блок ``` — часть журнала не разбирается")
    # A duplicate number is the failure mode this check missed once: 367 headings on 359 cycles passed
    # as long as the length still happened to line up. Name it separately from a gap, and name the
    # out-of-order case too, so the repair is obvious from the message.
    unique = sorted(set(nums))
    dupes = sorted({n for n in nums if nums.count(n) > 1})
    if dupes:
        out.append(f"{LOG}: повторяющиеся номера циклов: {dupes[:8]}{'...' if len(dupes) > 8 else ''}")
    if nums != unique:
        out.append(f"{LOG}: циклы идут не по порядку: {nums[:8]}{'...' if len(nums) > 8 else ''}")
    if unique != list(range(1, len(unique) + 1)):
        out.append(
            f"{LOG}: нумерация циклов {unique[:8]}{'...' if len(unique) > 8 else ''}, "
            f"ожидалось 1..{len(nums)}"
        )
    backlog = commits_since_log()
    if backlog:
        # A cycle record names the commits it covers. If every commit after the
        # journal's last touch is named by some record, the backlog is covered
        # even though the file itself has not been committed since -- which is
        # exactly the state you are in while writing the record for the current
        # cycle, before the commit that carries it. Without this the gate is
        # unsatisfiable: writing the record is what the gate demands, and the
        # record cannot name its own commit.
        covered = commits_named_in_log(journal_text_from_worktree())
        missing = [(h, subj) for h, subj in backlog if h not in covered]
        # P-158: бэклог может быть покрыт строкой, которой в HEAD нет. Тогда
        # вердикт зависит от незакоммиченного состояния дерева, и это надо
        # назвать вслух, а не оставлять читателю догадываться, почему чистый
        # клон красный, а рабочее дерево зелёное.
        if not missing:
            head = _head_text()
            if head is not None:
                only_tree = uncommitted_coverage(backlog, covered, commits_named_in_log(head))
                if only_tree:
                    shown = ", ".join(only_tree[:3]) + (" …" if len(only_tree) > 3 else "")
                    notes.append(
                        f"{LOG}: бэклог покрыт записью, которой НЕТ в HEAD ({shown}) — "
                        f"этот зелёный держится на незакоммиченной правке журнала; "
                        f"в чистом клоне тот же коммит красный. Коммит запись.")
        if missing:
            out.append(
                f"{LOG}: {len(missing)} коммитов после последней записи цикла "
                f"не названы ни одной записью -- журнал отстал"
            )
            for h, subj in missing[:8]:
                out.append(f"    {h} {subj[:70]}")
            if len(missing) > 8:
                out.append(f"    ... и ещё {len(missing) - 8}")
    return out, notes


def selftest() -> int:
    """fires / silent / specific, done in memory so no file is needed.

    A gate that cannot fail is a slogan. These three cases are the smallest
    ones that would catch the two ways this gate could be wrong: matching
    nothing (fires) and matching everything (silent).
    """
    cases = [
        # (name, line, neighbours, should_flag)
        ("fires: a stale live count", "| 198 теорем Lean | собираются |", [], True),
        ("fires: a stale file count", "**48 файлов. 180 теорем.**", [], True),
        ("silent: the live count", "| 317 теорем Lean | собираются |", [], False),
        ("silent: marked on the line", "Итог *(числа на эту дату)*: 180 теорем", [], False),
        ("silent: marked above", "180 теорем в 48 файлах", ["**2026-11-11** *(числа на эту дату)*"], False),
        ("specific: a theorem count is not a file count", "317 теорем в 63 файлах", [], False),
        ("specific: a file count alone", "48 файлов", [], True),
        # The test count. `127` is the inline-only number that four live
        # documents carried; `210` is what the runner reports.
        ("fires: the inline-only test count", "Rust `#[test]` = 127 тестов.", [], True),
        # The count is written before the unit in a sentence, and after it in
        # a table cell. Both are live claims; the first version of the pattern
        # saw only the first shape.
        ("fires: a test count in a table row", "| Rust тестов | **192** |", [], True),
        # A row that mentions tests but carries no count must stay silent, or
        # every command column becomes a false positive.
        ("silent: a command row, not a count", "| `cargo test` | 210 тестов |", [], False),
        ("fires: unit and number in one cell", "| Rust тестов: 192 | `cargo test` | все |", [], True),
        ("silent: unit and number in one cell, correct",
         "| Rust тестов: 210 | `cargo test` | все |", [], False),
        ("fires: a stale test count in a table", "| Rust тестов | **192** |", [], True),
        ("silent: the measured test count", "| Rust тестов | **210** |", [], False),
        ("silent: a dated test count", "было 192 теста", [], False),
        # The gate reported `docs/PROTOCOL-0.md:383` as "тестов 11": the 11 came
        # from the section reference §1.11, not from a count. A section number
        # before the word is not a claim.
        ("silent: a section reference before the word",
         "> **Правка (по разбору шестого круга §1.11).** Тест «тривиальное ядро» снят.",
         [], False),
        ("fires: a real count after a section reference",
         "> **Правка (§1.11).** осталось 192 теста", [], True),
        # The c1008 probe: a code span is a name, not a unit, and a bare
        # index cell is not a test count.
        ("silent: a code span is not a unit",
         "| 12 | `preflight/build/test/lean` | ok |", [], False),
        ("fires: a real count beside a code span",
         "| Rust тестов | **192** | `cargo test` |", [], True),
    ]
    bad = 0
    for name, line, above, should_flag in cases:
        lines = above + [line]
        window = " ".join(lines).lower()
        marked = any(h in window for h in HISTORICAL)
        # The real gate compares against the counts the tree gives; the
        # selftest pins the same numbers so a change in the tree does not
        # silently change what the test means.
        flagged = not marked and (
            any(int(m.group(1)) not in (290, 27, 317) for m in THEOREM_RE.finditer(line))
            or any(int(m.group(1)) not in (56, 7, 63) for m in FILE_RE.finditer(line))
            or any(v != 210 for v in test_counts_in(line))
        )
        ok = flagged == should_flag
        if not ok:
            bad += 1
        print(f"  {'OK  ' if ok else 'FAIL'} {name}  (flagged={flagged}, "
              f"marked={marked}, want={should_flag})")
    print()
        # The journal checker: numbering, in memory.
    for name, nums, ok in [
        ("1,2,3", [1, 2, 3], True),
        ("1,3", [1, 3], False),
        ("1,2,2", [1, 2, 2], False),
        ("empty", [], True),
    ]:
        got = nums == list(range(1, len(nums) + 1))
        if got != ok:
            bad += 1
            print(f"  FAIL seq {name}: {nums} -> {got}, ожидалось {ok}")

    # The two ways the journal checker was wrong when it was first written.
    # Both are about reading the file as data: the template inside a fence is
    # an example, and a commit the journal names is covered even when the file
    # itself has not been committed since.
    journal = [
        # (name, text, expected cycle numbers)
        ("fires: the template fence is not a cycle",
         "```\n### Цикл N — <дата> — <коммит>\n```\n\n"
         "### Цикл 1 — 2026-11-14 — `aaaaaaa`\n", [1]),
        ("silent: two real cycles after a template",
         "```\n### Цикл N — <дата>\n```\n"
         "### Цикл 1 — `aaaaaaa`\n### Цикл 2 — `bbbbbbb`\n", [1, 2]),
        ("specific: a fenced cycle is not a real one",
         "### Цикл 1 — `aaaaaaa`\n```\n### Цикл 2 — пример\n```\n", [1]),
    ]
    for name, text, want in journal:
        got = cycles_in_log(text)
        ok = got == want
        if not ok:
            bad += 1
        print(f"  {'OK  ' if ok else 'FAIL'} {name}  (got={got}, want={want})")

    # `sorry` в сборочном каталоге не наш. На раннере `laws/.lake/packages` —
    # настоящий каталог с исходниками Mathlib (локально симлинк, и rglob в него
    # не заходит), поэтому без исключения гейт краснел ТОЛЬКО на CI: прогон
    # 48170360303 показал «НО: есть живые sorry», хотя в нашем коде их 0.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "laws"
        (root / "Medium").mkdir(parents=True)
        (root / "Medium" / "Real.lean").write_text(
            "theorem a : True := by\n  sorry\n", encoding="utf-8")
        vendored = root / ".lake" / "packages" / "mathlib" / "Mathlib"
        vendored.mkdir(parents=True)
        (vendored / "Foo.lean").write_text(
            "theorem b : True := by\n  sorry\n", encoding="utf-8")
        got = live_sorry(root)
        ok = len(got) == 1 and "Real.lean" in got[0]
        if not ok:
            bad += 1
        print(f"  {'OK  ' if ok else 'FAIL'} specific: sorry в .lake не наш, наш — найден  "
              f"(hits={[str(x) for x in got]})")

    backlog_probe = (
        "1111111 Merge 1111111111111111111111111111111111111111 into "
        "2222222222222222222222222222222222222222\\n"
        "3333333 Merge pull request #45 from owner/feature\\n"
        "4444444 Merge branch 'release'\\n"
        "5555555 Q-149 semantic graph check"
    )
    backlog_expected = [
        ("3333333", "Merge pull request #45 from owner/feature"),
        ("4444444", "Merge branch 'release'"),
        ("5555555", "Q-149 semantic graph check"),
    ]
    backlog_actual = parse_journal_backlog(backlog_probe)
    backlog_ok = backlog_actual == backlog_expected
    if not backlog_ok:
        bad += 1
    print(
        f"  {'OK  ' if backlog_ok else 'FAIL'} only GitHub synthetic PR merge is ignored "
        f"(got={backlog_actual!r})"
    )

    coverage = [
        # (name, journal text, backlog hashes, expected missing)
        ("silent: a named commit is covered",
         "### Цикл 1 — `aaaaaaa`", ["aaaaaaa"], []),
        ("silent: append-only sidecar covers its commit",
         combine_journal_text("### Цикл 1 — `aaaaaaa`", ["Q-149 record for `bbbbbbb`"]),
         ["bbbbbbb"], []),
        ("fires: an unnamed commit is a backlog",
         "### Цикл 1 — `aaaaaaa`", ["aaaaaaa", "bbbbbbb"], ["bbbbbbb"]),
        ("specific: a hash inside a fence does not cover",
         "### Цикл 1 — `aaaaaaa`\n```\n`ccccccc`\n```", ["ccccccc"], ["ccccccc"]),
    ]
    for name, text, backlog, want in coverage:
        named = commits_named_in_log(text)
        got = [h for h in backlog if h not in named]
        ok = got == want
        if not ok:
            bad += 1
        print(f"  {'OK  ' if ok else 'FAIL'} {name}  (got={got}, want={want})")

    # P-158: покрытие, которое держится на незакоммиченной правке, обязано быть
    # названо — и обязано НЕ называться, когда та же строка уже в HEAD.
    p158 = [
        # (name, journal text in tree, journal text in HEAD, backlog, expected)
        ("fires: covered only by an uncommitted line",
         "### Цикл 1 — `aaaaaaa`\n  `bbbbbbb`", "### Цикл 1 — `aaaaaaa`",
         ["bbbbbbb"], ["bbbbbbb"]),
        ("silent: the same line is already committed",
         "### Цикл 1 — `aaaaaaa`\n  `bbbbbbb`", "### Цикл 1 — `aaaaaaa`\n  `bbbbbbb`",
         ["bbbbbbb"], []),
        ("specific: a commit outside the backlog is not coverage",
         "### Цикл 1 — `aaaaaaa`\n  `zzzzzzz`", "### Цикл 1 — `aaaaaaa`",
         ["bbbbbbb"], []),
    ]
    for name, tree_text, head_text, backlog, want in p158:
        got = uncommitted_coverage([(h, "s") for h in backlog],
                                   commits_named_in_log(tree_text),
                                   commits_named_in_log(head_text))
        ok = got == want
        if not ok:
            bad += 1
        print(f"  {'OK  ' if ok else 'FAIL'} {name}  (got={got}, want={want})")

    # `--no-test-count` must beat a warm cache: the c1008 preflight checked
    # test claims it was told to skip because a probe had warmed the cache.
    tmp = Path(tempfile.mkdtemp(prefix="log-check-"))
    core = tmp / "core"
    core.mkdir()
    (core / "Cargo.toml").write_text("[package]\n", encoding="utf-8")
    (core / "src").mkdir()
    (core / "src" / "lib.rs").write_text("", encoding="utf-8")
    key = source_hash(core)
    cache = tmp / "target" / "log_check-test-count.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(
        json.dumps({"source_hash": key, "passed": 488, "failed": 0}),
        encoding="utf-8")
    global TEST_CACHE
    saved = TEST_CACHE
    TEST_CACHE = cache
    passed, failed, how = count_tests(core, allow_run=False)
    TEST_CACHE = saved
    cache_ok = (passed, failed, how) == (0, 0, "skipped")
    if not cache_ok:
        bad += 1
    print(f"  {'OK  ' if cache_ok else 'FAIL'} skipped despite a warm cache  "
          f"(got={(passed, failed, how)})")

    total = len(cases) + 4 + len(journal) + len(coverage) + len(p158) + 1
    print(f"selftest: {total - bad}/{total}")
    return 1 if bad else 0


def main() -> int:
    try:
        return _main()
    except Exception as exc:
        # LOGCHECK-PARADOX (прогон 48094624252): красный log_check на раннере,
        # чей вывод не содержит ни одной строки, которую ловит аннотационный
        # эммитер gate.yml (`^  docs/|^РАСХОЖДЕНИЙ|^ЖУРНАЛ`) -- падение без
        # названной строки остаётся невидимым: лог job'а без токена не читается.
        # fail-closed: называем причину строкой, которую эммитер ловит
        # (`^LOGCHECK_CRASH`), и возвращаем 1.
        print(f"LOGCHECK_CRASH: {type(exc).__name__}: {exc}")
        return 1


def _main() -> int:
    if "--selftest" in sys.argv:
        return selftest()

    run_tests = "--no-test-count" not in sys.argv
    tests_passed, tests_failed, how = count_tests(ROOT / "core", allow_run=run_tests)

    medium = count_theorems(ROOT / "laws" / "Medium")
    legacy = count_theorems(ROOT / "laws" / "Legacy")
    total = medium + legacy
    sorries = live_sorry(ROOT / "laws")

    known_thm = {medium.theorems, legacy.theorems, total.theorems}
    # Два числа файлов на библиотеку (PROTOCOL §12): «на диске» и «несут
    # теоремы». Оба законны как живое число — но только с уточнением, какое
    # именно; гейт уточнение прочитать не может, поэтому принимает оба, а
    # требует его §12. Обратная сторона честная: «113 файлов с теоремами»
    # здесь НЕ ловится — ловится оно в `checks/doc_numbers.py`, который знает
    # таблицу Lean по столбцам.
    known_files = {
        medium.files_on_disk, medium.files_with_theorems,
        legacy.files_on_disk, legacy.files_with_theorems,
        total.files_on_disk, total.files_with_theorems,
    }
    # A skipped or crashed run must not become a number that matches the docs
    # by accident: `0` would flag every claim, and any other guess would be
    # worse. When the count is unknown, test claims are not checked, and the
    # gate says so instead of passing silently.
    known_tests = {tests_passed} if how in ("measured", "cache") else set()

    print(f"Medium: {medium}")
    print(f"Legacy: {legacy}")
    print(f"Всего:  {total}")

    # ОПРЕДЕЛЕНИЕ (PROTOCOL.md §12, код — `checks/theorem_count.py`): живое
    # число — Medium+Legacy. PortProbe — порт mcdoll/DynamicalSystems — считается
    # ОТДЕЛЬНО и в число не входит; с 02.12 так считают все три прибора, и
    # «doc_numbers считает всё дерево» больше не отличие между ними.
    port = count_theorems(ROOT / "laws" / "PortProbe")
    if port.theorems:
        print(f"  (PortProbe, внешний порт, в живое число не входит: {port})")
    if how == "skipped":
        print("Rust тестов: не проверялись (--no-test-count)")
    elif how == "failed-to-run":
        print("Rust тестов: cargo test не отработал — числа тестов НЕ проверены")
    else:
        print(f"Rust тестов: {tests_passed} passed, {tests_failed} failed ({how})")
    print(f"Живых sorry: {len(sorries)}")
    for s in sorries:
        print(f"    {s}")
    print()

    drift = []
    skipped = 0
    for path in markdown_files():
        rel = path.relative_to(ROOT).as_posix()
        if is_frozen(rel):
            skipped += 1
            continue
        # Карточки очереди (`.coord/{pending,active,completed}`) отслеживаются git и законно
        # переезжают между состояниями при взятии задачи. `git ls-files` ещё какое-то время
        # перечисляет старый путь, и чтение падало с FileNotFoundError — проверка ломалась не
        # из-за расхождения чисел, а из-за нормального хода работы. Пропускаем исчезнувший путь.
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            skipped += 1
            continue
        dated = dated_sections(lines)
        for n, line in enumerate(lines, 1):
            # The marker may sit on the line itself or up to two lines above:
            # a wrapped sentence puts "*(числа на эту дату)*" on the first
            # line and the numbers on the next. Looking only at the current
            # line made the marker unusable for exactly the case it is for.
            # `n` is 1-based, so `lines[n - 1]` is the current line and
            # `lines[max(0, n - 3):n]` covers it plus the two above.
            window = " ".join(lines[max(0, n - 3):n]).lower()
            if dated[n - 1] or any(h in window for h in HISTORICAL):
                continue
            if DERIVED_RE.search(line):
                continue
            # Живые числа идут из `tools/live_numbers.py`, а не из этой проверки.
            # Два гейта, оба проверяющие «N теорем», — это два конфликтующих
            # владельца одного числа: пока формализатор растит `laws/`, эта
            # проверка и `doc_numbers` расходятся на одну единицу и красят
            # друг друга. Владелец живого числа — `doc_numbers` (он и
            # пересчитывает маркеры); здесь такие строки пропускаются.
            if "<!-- live:" in line or "<!-- /live -->" in line:
                continue
            for m in THEOREM_RE.finditer(line):
                if int(m.group(1)) not in known_thm:
                    drift.append((rel, n, "теорем", int(m.group(1)), line.strip()))
            for m in FILE_RE.finditer(line):
                if int(m.group(1)) not in known_files:
                    drift.append((rel, n, "файлов", int(m.group(1)), line.strip()))
            if known_tests:
                for v in test_counts_in(line):
                    if v not in known_tests:
                        drift.append((rel, n, "тестов", v, line.strip()))

    log_problems, log_notes = log_drift()
    for note in log_notes:
        print(f"  INFO: {note}")

    print(f"Заморожено файлов (датированные записи): {skipped}")
    if not drift:
        print("Живые числа в документации совпадают с деревом.")
        if log_problems:
            print(f"ЖУРНАЛ: {len(log_problems)} проблем")
            for p in log_problems:
                print(f"  {p}")
            return 1
        print("Журнал циклов: нумерация непрерывна, отставания нет.")
        if sorries:
            print("НО: есть живые sorry, а документация обещает 0.")
            return 1
        return 0

    if log_problems:
        print(f"ЖУРНАЛ: {len(log_problems)} проблем")
        for p in log_problems:
            print(f"  {p}")
        return 1

    print(f"РАСХОЖДЕНИЙ: {len(drift)}")
    for rel, n, kind, value, text in drift:
        print(f"  {rel}:{n}  {kind} {value}  {text[:90]}")
    # A gate that prints failures and exits 0 is a slogan: `run.sh` reads the
    # exit code, not the transcript.
    return 1


if __name__ == "__main__":
    sys.exit(main())
