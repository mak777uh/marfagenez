#!/usr/bin/env python3
"""tools/fix_prose_numbers.py — прозаические числа Lean: проверка (по умолчанию) и привод к дереву.

## Дефект, который это лечит

`tools/live_numbers.py` правит только маркеры `<!-- live:X -->`. Проза рядом
(«79 `.lean`», «71 файл с теоремами») стареет молча, и `checks/doc_numbers.py`
краснеет на каждом коммите формализатора — а агент обходит через `--no-verify`,
и защита перестаёт работать. Этот инструмент закрывает ровно тот разрыв: он
правит те же шаблоны, которые `doc_numbers` умеет проверять. Шаблон, которого
гейт не проверяет, здесь не чинится: правило, которое не может покраснеть, —
не правило.

## Флаги (как у остальных инструментов репозитория)

    python3 tools/fix_prose_numbers.py --check    # по умолчанию: НИЧЕГО не пишет, rc=1 при расхождении
    python3 tools/fix_prose_numbers.py --write    # заменить расходящиеся числа и прогнать doc_numbers
    python3 tools/fix_prose_numbers.py --selftest

Без флагов — `--check`: инструмент только читает. Раньше он писал семь файлов
всегда, без флага и без режима проверки, — то есть жил вне `--check`-контура
остальных инструментов и вне защиты `checks/tool_artifacts.py` (аудит 02.12,
дефект 4).

## Что считается

Числа теорем и файлов берутся из ОДНОГО счётчика — `checks/theorem_count.py`
(определение — `PROTOCOL.md` §12.2): `^theorem`/`^lemma` с первого столбца,
комментарии вырезаны, Medium+Legacy, `PortProbe` отдельно; у файлов ДВА числа —
на диске и «несут теоремы». Поэтому «N Lean files» и «в дереве N `.lean`»
получают число на диске, а «N файлов с теоремами» — число с теоремами:
подменять одно другим нельзя, это и есть дефект, который ловит `doc_numbers`.

Правится только само число; слово сохраняет своё склонение — как в
`checks/doc_numbers.py --write`: переход через границу склонения (…1, …2–4
против остальных) остаётся правкой автора в диффе, потому что угадывать падеж
по числу — это писать за автора. Верное число не переписывается (иначе
`--write` трогал бы файлы на каждом прогоне и `mtime` перестал бы что-либо
значить).
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent

#: определение счёта — одно на репозиторий (`PROTOCOL.md` §12.2)
sys.path.insert(0, str(REPO / "checks"))
from theorem_count import count_tree  # noqa: E402
from doc_numbers import _tree_counts  # noqa: E402

#: документы, в которых живёт проза о Lean
FILES = (
    "PROTOCOL.md",
    "NOT-CLAIMED.md",
    "laws/README.md",
    "README.md",
    "docs/LEAN-RESEARCH.md",
    "docs/UNREPRODUCIBLE.md",
    "docs/LAWS.md",
    # 03.12 (P-067): здесь живут «N находок» — счётчик, который doc_numbers уже
    # проверяет, но чинить было нечем.
    "docs/BRIEF-for-models.md",
)


def rules(total_files: int, with_theorems: int,
          counts: dict[str, int]) -> list[tuple[re.Pattern[str], int, str]]:
    """(шаблон, число которого требует дерево, что это за число).

    Группа 1 — само число. Шаблоны повторяют `LEAN_FILE_PATTERNS` из
    `checks/doc_numbers.py`: чинится только то, что гейт умеет красить.
    """
    return [
        (re.compile(r"\b(\d+) Lean files\b"),
         total_files, "файлов `.lean` на диске"),
        # `(?<!в )` — иначе «в 71 файлах с теоремами» поймают ДВА правила, и
        # первое испортит падеж («в 3 файлов с теоремами»): selftest ловил это
        # как «предложный падеж не приведён».
        (re.compile(r"(?<!в )\b(\d+) файл[а-яё]* с теоремами\b"),
         with_theorems, "файлов, которые несут теоремы"),
        (re.compile(r"в (\d+) файлах с теоремами"),
         with_theorems, "то же в предложном падеже"),
        (re.compile(r"в дереве (\d+) `\.lean`"),
         total_files, "файлов `.lean` на диске"),
        # P-067: doc_numbers проверяет эти счётчики (COUNT_CLAIM), а чинить их было
        # нечем — прибор говорил «расхождение», инструмент не знал, чем заменить.
        # Числа берутся из _tree_counts, то есть из того же определения, что у гейта.
        (re.compile(r"\b(\d{1,4})[ 	]+(тест\w*)"),
         counts["tests"], "тестов в дереве"),
        (re.compile(r"\b(\d{1,4})[ 	]+(наход\w*)"),
         counts["findings"], "находок в docs/"),
        # «373 FINDING» — та же единица по-английски (NOT-CLAIMED.md так и пишет);
        # doc_numbers ловит её через `finding`, поэтому чинить тоже надо.
        (re.compile(r"\b(\d{1,4})[ 	]+(FINDING\w*)"),
         counts["findings"], "находок в docs/ (англ.)"),
        (re.compile(r"\b(\d{1,4})[ 	]+(провер\w*)"),
         counts["checks"], "проверок, которые зовёт run.sh"),
        (re.compile(r"\b(\d{1,4})[ 	]+(фигур\w*)"),
         counts["figures"], "фигур в docs/figures"),
    ]


def _with_number(m: re.Match[str], want: int) -> str:
    """Тот же текст с числом `want` вместо найденного."""
    start = m.start(1) - m.start(0)
    end = m.end(1) - m.start(0)
    return m.group(0)[:start] + str(want) + m.group(0)[end:]


def stale_spots(root: pathlib.Path,
                files: tuple[str, ...] = FILES) -> list[tuple[str, int, str, str, str]]:
    """[(файл, строка, что стоит, что должно, что это)] — только расхождения."""
    tree = count_tree(root)["total"]
    out: list[tuple[str, int, str, str, str]] = []
    for rel in files:
        path = root / rel
        if not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8", newline="")
        except OSError:
            continue
        for pattern, want, what in rules(tree.files_on_disk, tree.files_with_theorems,
                                         _tree_counts(root)):
            for m in pattern.finditer(text):
                if int(m.group(1)) == want:
                    continue                      # число верное — не расхождение
                line = text.count("\n", 0, m.start()) + 1
                out.append((rel, line, m.group(0), _with_number(m, want), what))
    return out


def check(root: pathlib.Path, files: tuple[str, ...] = FILES) -> list[str]:
    tree = count_tree(root)["total"]
    return [
        f"{rel}:{line}: «{found}», а в дереве — «{want}» ({what}; "
        f"на диске {tree.files_on_disk}, с теоремами {tree.files_with_theorems})"
        for rel, line, found, want, what in stale_spots(root, files)
    ]


def coverage(root: pathlib.Path, files: tuple[str, ...] = FILES) -> tuple[int, int]:
    """(сколько мест под правила вообще нашлось, сколько из них верные).

    Без этого «зелено» у прибора с нулевым покрытием неотличимо от «проверено»:
    03.12 сумма попаданий по всем правилам и файлам была 0, а вердикт звучал как
    «Прозаические числа Lean совпадают с деревом» — то есть обещание больше
    измерения (P-067). Теперь оба числа печатаются.
    """
    tree = count_tree(root)["total"]
    rs = rules(tree.files_on_disk, tree.files_with_theorems, _tree_counts(root))
    total = 0
    ok = 0
    for rel in files:
        path = root / rel
        if not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8", newline="")
        except OSError:
            continue
        for pattern, want, _what in rs:
            for m in pattern.finditer(text):
                total += 1
                if int(m.group(1)) == want:
                    ok += 1
    return total, ok


def write(root: pathlib.Path, files: tuple[str, ...] = FILES) -> int:
    """Заменить расходящиеся числа. Возвращает число изменённых файлов."""
    tree = count_tree(root)["total"]
    rs = rules(tree.files_on_disk, tree.files_with_theorems, _tree_counts(root))
    changed = 0
    for rel in files:
        path = root / rel
        if not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8", newline="")
        except OSError:
            continue
        new = text
        for pattern, want, _what in rs:
            def _fix(m: re.Match[str], want: int = want) -> str:
                return m.group(0) if int(m.group(1)) == want else _with_number(m, want)
            new = pattern.sub(_fix, new)
        if new != text:
            path.write_text(new, encoding="utf-8", newline="")
            changed += 1
            print(f"  обновлён: {rel}")
    return changed


def selftest() -> list[str]:
    """Оба режима на временном дереве: --check только читает, --write правит, верное не трогает."""
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="prose-numbers-") as temp:
        root = pathlib.Path(temp)
        (root / "laws" / "Medium").mkdir(parents=True)
        (root / "laws" / "Legacy").mkdir(parents=True)
        (root / "laws" / "Medium" / "A.lean").write_text(
            "theorem a : True := by trivial\n", encoding="utf-8")
        (root / "laws" / "Medium" / "B.lean").write_text(
            "theorem b : True := by trivial\n", encoding="utf-8")
        (root / "laws" / "Legacy" / "C.lean").write_text(
            "theorem c : True := by trivial\n", encoding="utf-8")
        (root / "laws" / "Legacy" / "D.lean").write_text(
            "def d : Nat := 0\n", encoding="utf-8")
        # дерево: 4 `.lean` на диске, 3 несут теоремы
        doc = root / "PROTOCOL.md"
        doc.write_text(
            "в дереве 9 `.lean`\n"
            "79 Lean files\n"
            "71 файл с теоремами\n"
            "в 71 файлах с теоремами\n"
            "4 Lean files\n",                  # верное число: трогать нельзя
            encoding="utf-8")
        before_text = doc.read_text(encoding="utf-8")
        before_mtime = doc.stat().st_mtime_ns

        found = check(root)
        if len(found) != 4:
            problems.append(f"check: найдено {len(found)} расхождений, ожидалось 4: {found}")
        if any(f[2] == "4 Lean files" for f in found):
            problems.append("check: верное число названо расхождением")
        if doc.read_text(encoding="utf-8") != before_text or doc.stat().st_mtime_ns != before_mtime:
            problems.append("check изменил файл — проверка обязана только читать")

        changed = write(root, files=("PROTOCOL.md",))
        if changed != 1:
            problems.append(f"write: изменено {changed} файлов, ожидался 1")
        after = doc.read_text(encoding="utf-8")
        if "в дереве 4 `.lean`" not in after:
            problems.append("write: «в дереве N .lean» не приведено к числу на диске")
        if "4 Lean files" not in after:
            problems.append("write: «N Lean files» не приведено к числу на диске")
        if "3 файл с теоремами" not in after:
            problems.append("write: «N файл с теоремами» не приведено к числу с теоремами")
        if "в 3 файлах с теоремами" not in after:
            problems.append("write: предложный падеж не приведён")
        if after.count("4 Lean files") != 2:
            problems.append("write: верное число было переписано (должно остаться как есть)")
        if check(root):
            problems.append(f"после write проверка всё ещё красная: {check(root)}")
        if doc.stat().st_mtime_ns == before_mtime:
            problems.append("write не тронул файл (проверка mtime была бы пустой)")
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="прозаические числа Lean: проверка и запись")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true",
                      help="только проверить (по умолчанию); ничего не пишет")
    mode.add_argument("--write", action="store_true", help="привести прозу к дереву")
    mode.add_argument("--selftest", action="store_true", help="регрессия на временном дереве")
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"  WRONG {p}")
        print(f"selftest: {'OK' if not problems else str(len(problems)) + ' проблем'}")
        return 1 if problems else 0

    tree = count_tree(REPO)["total"]
    print(f"дерево: {tree.files_on_disk} `.lean` на диске, "
          f"{tree.files_with_theorems} несут теоремы (PROTOCOL §12.2)")

    if args.write:
        changed = write(REPO)
        print(f"файлов изменено: {changed}")
        r = subprocess.run([sys.executable, "checks/doc_numbers.py"], cwd=str(REPO),
                           capture_output=True, text=True, timeout=300)
        lines = (r.stdout + r.stderr).strip().splitlines()
        print(lines[-1] if lines else "(нет вывода)")
        return r.returncode

    problems = check(REPO)
    for p in problems:
        print(f"  WRONG {p}")
    total, ok = coverage(REPO)
    print()
    print(f"покрытие: мест под правила {total}, из них верных {ok}"
          + ("  <-- НЕЧЕГО ПРОВЕРЯТЬ: зелёный вердикт ниже означает не «проверено», а «правил не нашлось»"
             if total == 0 else ""))
    if problems:
        print(f"РАСХОЖДЕНИЙ: {len(problems)} — python3 tools/fix_prose_numbers.py --write")
        return 1
    if total == 0:
        print("Прозаические числа Lean: совпадений нет, проверять нечего (это не подтверждение).")
        return 0
    print("Прозаические числа Lean совпадают с деревом.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
