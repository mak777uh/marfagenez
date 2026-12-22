"""Одно определение счётчика теорем — и только оно.

PROTOCOL.md §12 записывает это определение словами; здесь оно записано кодом,
и других счётчиков теорем в репозитории быть не должно: `checks/log_check.py`,
`checks/doc_numbers.py` и `tools/live_numbers.py` вызывают этот модуль, а не
считают сами. Три числа (633 / 613 / 595) ходили по документам именно потому,
что у каждого прибора было своё определение, и спор шёл о числах, а не о том,
что считается.

## Что считается (определение, PROTOCOL §12)

1. **Единица счёта** — объявление с ключевым словом `theorem` или `lemma` в
   НАЧАЛЕ строки, то есть в первом столбце (`^theorem` / `^lemma`). Локальная
   лемма с отступом (`have`, `lemma` внутри `where`, `  lemma aux`) объявлением
   библиотеки не является: у неё нет имени в пространстве имён модуля, и
   `#print axioms` её не видит. Поэтому `^`, а не `\\s*theorem`.
2. **Комментарии вырезаются до счёта**: закомментированная теорема — не
   теорема, `sorry`-обязательство в комментарии — не обязательство.
   Вырезаются блочные `/- … -/` (включая докстроки `/-- … -/`) и строчные
   `-- …`. Вложенные блочные комментарии Lean (`/- /- … -/ -/`) не
   поддерживаются; в `laws/` их нет — проверено, числа с вырезанием и без
   совпадают (Medium 709, Legacy 35, PortProbe 96 на 2026-12-02).
3. **Что входит в число**: `laws/Medium` + `laws/Legacy`. Это «наши» законы.
4. **Что не входит и считается отдельно**: `laws/PortProbe` — порт внешней
   библиотеки mcdoll/DynamicalSystems; `laws/*.integration.lean` —
   интеграционные копии существующих модулей (это не новые утверждения,
   у них тот же набор имён; за дрейфом следит отдельная проверка).

## Файлы — два числа, оба обязательны

Файлов «вообще» не бывает: у каждой библиотеки их два разных числа, и
документ обязан назвать, какое он имеет в виду.

* `files_on_disk` — сколько `.lean` лежит в каталоге (рекурсивно, без `.lake`);
* `files_with_theorems` — сколько из них несут хотя бы одно объявление.

`Medium`: 113 на диске, 111 несут теоремы. Фраза «113 файлов с теоремами» —
не мелкая неточность, а подмена одного числа другим, поэтому ворота принимают
оба числа только тогда, когда рядом стоит уточнение (см. PROTOCOL §12).

## Как этим пользоваться

    from theorem_count import count_tree
    t = count_tree(ROOT)
    t["total"].theorems          # 744 = Medium + Legacy
    t["libraries"]["Medium"]     # Counts(files_on_disk=113, ...)

`--selftest` проверяет модуль на временном дереве: закомментированная теорема
не считается, лемма с отступом не считается, теорема без отступа считается.
"""

from __future__ import annotations

import fnmatch
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: библиотеки, которые входят в живое число теорем
LIBRARIES = ("Medium", "Legacy")

#: каталоги, которые считаются отдельно и в живое число не входят
SEPARATE = ("PortProbe",)

#: объявление с первого столбца. `\\s` после слова, а не ` `: в Lean допустим
#: таб, и `theorem\\tfoo` — объявление.
DECL_RE = re.compile(r"^(?:theorem|lemma)\s", re.MULTILINE)

#: блочный комментарий вместе с докстрокой `/-- … -/`
BLOCK_COMMENT_RE = re.compile(r"/-.*?-/", re.DOTALL)

#: строчный комментарий
LINE_COMMENT_RE = re.compile(r"--[^\n]*")


class Counts(tuple):
    """(файлов на диске, из них с теоремами, теорем) — три числа, всегда вместе."""

    __slots__ = ()

    def __new__(cls, files_on_disk: int, files_with_theorems: int, theorems: int):
        return super().__new__(cls, (files_on_disk, files_with_theorems, theorems))

    @property
    def files_on_disk(self) -> int:
        return self[0]

    @property
    def files_with_theorems(self) -> int:
        return self[1]

    @property
    def theorems(self) -> int:
        return self[2]

    def __add__(self, other: "Counts") -> "Counts":  # type: ignore[override]
        return Counts(*[a + b for a, b in zip(self, other)])

    def __str__(self) -> str:
        return (f"{self.theorems} теорем в {self.files_with_theorems} файлах "
                f"(на диске {self.files_on_disk})")


ZERO = Counts(0, 0, 0)


def strip_comments(text: str) -> str:
    """Код без комментариев — то, что видит Lean, а не читатель."""
    return LINE_COMMENT_RE.sub("", BLOCK_COMMENT_RE.sub("", text))


def declarations(text: str) -> int:
    """Сколько объявлений `theorem`/`lemma` в первом столбце этого текста."""
    return len(DECL_RE.findall(strip_comments(text)))


#: Переменные, которые git выставляет хуку и которые подменяют дерево/индекс.
#: С ними `git -C <подкаталог> rev-parse --show-toplevel` отвечает САМИМ
#: подкаталогом, и префикс каталога перестаёт совпадать с путями индекса:
#: счётчик молча получал 0, а `--write` вписывал нули в документы (05.12,
#: поймано отказом хука: «живое число исправлено прибором, но файл не в индексе»).
_GIT_ENV = (
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
)


def _git_env() -> dict[str, str]:
    """Окружение без GIT_*: считаем дерево, в котором лежим, а не то, что задал хук."""
    return {k: v for k, v in os.environ.items() if k not in _GIT_ENV}


def indexed(anchor: pathlib.Path) -> tuple[pathlib.Path, set[str]] | None:
    """(корень git-дерева, пути индекса от него) или None, если `anchor` вне git.

    Счётчик обязан видеть ровно то, что попадёт в историю. Untracked
    `docs/FINDING-EXP-2026-4113.md` соседнего агента лежит в каталоге, но в
    истории его нет — и число 384 в коммите чистый клон не воспроизведёт
    (P-150: за один цикл трижды).

    None — временное дерево selftest'а: истории там нет, и обход диска
    единственный источник. Ошибку самого git скрывать нельзя: молчаливый
    возврат к каталогу вернул бы ровно тот дефект, ради которого функция написана.
    """
    try:
        top = subprocess.run(
            ["git", "-C", str(anchor), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=False, env=_git_env(),
        )
    except OSError as exc:                            # git не установлен
        raise RuntimeError(f"git недоступен, индекс не прочитать: {exc}") from exc
    if top.returncode != 0:                           # не git-дерево
        return None
    root = pathlib.Path(top.stdout.strip())
    # Листинг запускается ОТ КОРНЯ, а не от anchor: `git -C docs ls-files`
    # печатает пути относительно docs, и префикс каталога перестал бы совпадать
    # с ними (проверено: 0 находок вместо 383).
    listing = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=False,
        env=_git_env(),
    )
    if listing.returncode != 0:
        raise RuntimeError(
            "git ls-files не отработал в " + str(root) + ": "
            + listing.stderr.decode("utf-8", "replace").strip()
        )
    paths = {p for p in listing.stdout.decode("utf-8", "surrogateescape").split("\0") if p}
    return root, paths


def files_in(directory: pathlib.Path, pattern: str,
             recursive: bool = True) -> list[pathlib.Path]:
    """Файлы каталога по маске — из индекса, а не из рабочего дерева (P-150).

    `docs.glob("FINDING-*.md")` считал и файл, которого в индексе нет, поэтому
    число в документе зависело от того, кто что успел положить в общий чекаут.
    Здесь источник — `git ls-files`: ровно то, что уедет в коммит.

    Индекс ∩ диск: у файла, удалённого из каталога, числа нет (счётчик зовётся
    `files_on_disk`), а файл, добавленный в индекс и ещё не закоммиченный, число
    двигает — он попадёт в историю именно этим коммитом.
    """
    if not directory.exists():
        return []
    found = indexed(directory)
    if found is None:                                 # не git: временное дерево
        naively = directory.rglob(pattern) if recursive else directory.glob(pattern)
        return sorted(p for p in naively if p.is_file())
    top, paths = found
    try:
        prefix = directory.resolve().relative_to(top.resolve()).as_posix()
    except ValueError:                                # каталог вне дерева (симлинк)
        prefix = ""
    prefix = "" if prefix in ("", ".") else prefix + "/"
    out = []
    for rel in paths:
        if not rel.startswith(prefix):
            continue
        rest = rel[len(prefix):]
        if not recursive and "/" in rest:             # glob вместо rglob
            continue
        if not fnmatch.fnmatchcase(rest, pattern):
            continue
        candidate = directory / rest
        if candidate.is_file():
            out.append(candidate)
    return sorted(out)


def lean_files(directory: pathlib.Path) -> list[pathlib.Path]:
    """`.lean` файлы каталога рекурсивно, без сборочного `.lake` — по индексу."""
    return [f for f in files_in(directory, "*.lean") if ".lake" not in f.parts]


def count(directory: pathlib.Path) -> Counts:
    """Три числа одной библиотеки по определению выше."""
    files = lean_files(directory)
    theorems = 0
    with_theorems = 0
    for f in files:
        n = declarations(f.read_text(encoding="utf-8", errors="replace"))
        theorems += n
        if n:
            with_theorems += 1
    return Counts(len(files), with_theorems, theorems)


def count_tree(root: pathlib.Path = ROOT) -> dict:
    """{libraries: {lib: Counts}, total: Counts, separate: {lib: Counts}}.

    `total` — только `LIBRARIES`; `separate` — каталоги, которые в живое число
    не входят ни при каких условиях.
    """
    libraries = {lib: count(root / "laws" / lib) for lib in LIBRARIES}
    separate = {lib: count(root / "laws" / lib) for lib in SEPARATE}
    total = ZERO
    for lib in LIBRARIES:
        total = total + libraries[lib]
    return {"libraries": libraries, "total": total, "separate": separate}


def selftest() -> list[str]:
    """Модуль проверяет себя на временном дереве: три правила, каждое в обе стороны."""
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="theorem-count-") as temp:
        root = pathlib.Path(temp)
        medium = root / "laws" / "Medium"
        medium.mkdir(parents=True)
        nested = medium / "Deep"
        nested.mkdir()
        (medium / "A.lean").write_text(
            "theorem a : True := by trivial\n"
            "lemma b : True := by trivial\n"
            "-- theorem commented_out : False := by sorry\n"
            "/- theorem in_block : False := by sorry\n"
            "   lemma also_in_block : False := by trivial -/\n"
            "theorem c : True := by\n  have h : True := by trivial\n  exact h\n"
            "  lemma indented_local : True := by trivial\n",
            encoding="utf-8")
        (nested / "B.lean").write_text(
            "theorem d : True := by trivial\n", encoding="utf-8")
        (medium / "Empty.lean").write_text(
            "-- only a comment\ntheorem_not_a_decl : False := by sorry\n",
            encoding="utf-8")
        port = root / "laws" / "PortProbe" / "Stability"
        port.mkdir(parents=True)
        (port / "C.lean").write_text("theorem e : True := by trivial\n", encoding="utf-8")

        got = count(medium)
        if got.files_on_disk != 3:
            problems.append(f"files_on_disk: got {got.files_on_disk}, want 3 (rglob через подкаталог)")
        if got.files_with_theorems != 2:
            problems.append(f"files_with_theorems: got {got.files_with_theorems}, want 2 "
                            f"(файл без объявлений не считается)")
        if got.theorems != 4:
            problems.append(f"theorems: got {got.theorems}, want 4 "
                            f"(a, b, c в A.lean + d в B.lean; комментарии вырезаны, "
                            f"локальная лемма с отступом не считается)")

        tree = count_tree(root)
        if tree["total"].theorems != 4:
            problems.append(f"total: got {tree['total'].theorems}, want 4 (PortProbe отдельно)")
        if tree["separate"]["PortProbe"].theorems != 1:
            problems.append(f"separate PortProbe: got "
                            f"{tree['separate']['PortProbe'].theorems}, want 1")

        # Правило, которое не краснеет на подложенном дефекте, не правило:
        # объявление в первом столбце обязано попасть в счёт.
        (medium / "A.lean").write_text(
            (medium / "A.lean").read_text(encoding="utf-8")
            + "theorem planted : True := by trivial\n", encoding="utf-8")
        if count(medium).theorems != 5:
            problems.append("planted ^theorem в первом столбце не попал в счёт")

        # и обратное: та же строка с отступом — не объявление библиотеки
        (medium / "A.lean").write_text(
            (medium / "A.lean").read_text(encoding="utf-8")
            + "  theorem planted_indented : True := by trivial\n", encoding="utf-8")
        if count(medium).theorems != 5:
            problems.append("лемма с отступом посчитана как объявление библиотеки")

        # ── P-150: чей файл видит счёт. Обе стороны. ────────────────────────
        # Untracked файл число двигать НЕ имеет права (считается индекс), иначе
        # в коммит уезжает число, которого в чистом клоне нет. Файл из индекса
        # двигать ОБЯЗАН — иначе счётчик говорит не об истории, а ни о чём.
        def git(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", str(root), *args],
                                  capture_output=True, text=True, check=False)

        if git("init", "-q").returncode or git("add", "-A").returncode:
            problems.append("git init/add не отработали: индекс в selftest недоступен")
        else:
            before = count(medium)
            (medium / "Untracked.lean").write_text(
                "theorem u : True := by trivial\n", encoding="utf-8")
            after = count(medium)
            if (after.files_on_disk, after.theorems) != (before.files_on_disk,
                                                         before.theorems):
                problems.append(
                    "untracked `.lean` сдвинул счёт: читается каталог, а не индекс")
            git("add", "laws/Medium/Untracked.lean")
            staged = count(medium)
            if (staged.files_on_disk, staged.theorems) != (before.files_on_disk + 1,
                                                           before.theorems + 1):
                problems.append(
                    "`.lean` из индекса не попал в счёт: untracked и закоммиченный "
                    "файл неразличимы")

            # Те же числа ПОД ОКРУЖЕНИЕМ ХУКА: git выставляет GIT_DIR и
            # GIT_INDEX_FILE, и с ними git считает корнем текущий подкаталог.
            # Счётчик обязан читать своё дерево, а не то, что ему подсказали:
            # иначе он молча отдаёт 0 и `--write` пишет нули в документы.
            saved = {k: os.environ[k] for k in _GIT_ENV if k in os.environ}
            os.environ["GIT_DIR"] = str(root / ".git")
            os.environ["GIT_INDEX_FILE"] = str(root / ".git" / "index")
            try:
                hooked = count(medium)
            finally:
                for k in _GIT_ENV:
                    os.environ.pop(k, None)
                os.environ.update(saved)
            if (hooked.files_on_disk, hooked.theorems) != (staged.files_on_disk,
                                                           staged.theorems):
                problems.append(
                    "окружение хука (GIT_DIR/GIT_INDEX_FILE) сбило счёт: "
                    f"{hooked.files_on_disk} файлов вместо {staged.files_on_disk}")
    return problems


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        problems = selftest()
        for p in problems:
            print(f"  WRONG {p}")
        print(f"theorem_count selftest: {'OK' if not problems else str(len(problems)) + ' проблемы'}")
        return 1 if problems else 0
    tree = count_tree(ROOT)
    for lib, c in tree["libraries"].items():
        print(f"{lib}: {c}")
    print(f"Всего (Medium+Legacy): {tree['total']}")
    for lib, c in tree["separate"].items():
        print(f"{lib} (отдельно, в живое число не входит): {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
