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

import pathlib
import re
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


def lean_files(directory: pathlib.Path) -> list[pathlib.Path]:
    """`.lean` файлы каталога рекурсивно, без сборочного `.lake`."""
    if not directory.exists():
        return []
    return [f for f in sorted(directory.rglob("*.lean")) if ".lake" not in f.parts]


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
