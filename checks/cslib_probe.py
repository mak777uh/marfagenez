#!/usr/bin/env python3
"""checks/cslib_probe.py — гейт пилота CSLib (наряд CSLIB-PROBE).

Пилот живёт в `cslib-probe/` — отдельном Lake-пакете со своим тулчейном
(`leanprover/lean4:v4.36.0`) и CSLib по тегу `v4.36.0`. Наш `laws/` он не
трогает и в живое число теорем не входит, и это не обещание, а то, что здесь
проверяется:

    A1  laws/** не импортирует ни пилота, ни CSLib
    A2  пилот не импортирует наши модули (Medium/Legacy/PortProbe)
    A3  в коде пилота нет sorry/admit (комментарии и строки не считаются)
    A4  PREREG.md существует, а его sha256 записан в REPORT.md
    A5  счётчик теорем пилота отдельный: `checks/theorem_count.py` читает только
        `laws/Medium` и `laws/Legacy`, каталог пилота в них не входит; число
        теорем пилота печатается своим числом
    A6  (--build, по требованию) `lake build` пакета возвращает 0

Почему A1 и A2 — гейт, а не пожелание: пилот на другом тулчейне. Импорт из
`laws/` в пилот (или обратно) означал бы, что 826 теорем проекта зависят от
внешней библиотеки, чего вердикт `docs/REVIEW-CSLIB-AUDIT.md` §3 прямо не
разрешает.

Режимы:

    python3 checks/cslib_probe.py            # A1–A5 (быстро, без сборки)
    python3 checks/cslib_probe.py --build    # + A6, lake build пакета
    python3 checks/cslib_probe.py --selftest # обе стороны на синтетическом дереве

Код возврата: 0 — чисто; 1 — нарушение. Сборка, для которой нет условий
(тулчейн не установлен, `.lake` не материализован), печатает `N/A` с причиной
и код не меняет: это «не измерено», а не «прошло». Молчаливого успеха нет ни в
одной ветке.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: Каталог пилота и его модули.
PROBE = "cslib-probe"
PROBE_LIB = "CslibProbe"

#: Что пилоту запрещено импортировать: наши библиотеки.
OURS = ("Medium", "Legacy", "PortProbe")

#: Что запрещено импортировать из laws/: пилот и сам CSLib.
PROBE_IMPORT = re.compile(r"^\s*import\s+(?:CslibProbe|Cslib)\b", re.MULTILINE)
OURS_IMPORT = re.compile(r"^\s*import\s+(?:%s)\b" % "|".join(OURS), re.MULTILINE)

#: Тулчейн пилота — тот, что записан в его `lean-toolchain`.
TOOLCHAIN = "leanprover--lean4---v4.36.0"


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lean_sources(directory: pathlib.Path) -> list[pathlib.Path]:
    """Все .lean под каталогом, кроме артефактов сборки."""
    if not directory.is_dir():
        return []
    return sorted(p for p in directory.rglob("*.lean")
                  if p.is_file() and not any(part in {".lake", "target", ".git"}
                                             for part in p.relative_to(directory).parts))


def _checks_module(name: str):
    """Импорт прибора из `checks/` — так же, как это делает tools/live_numbers.py."""
    sys.path.insert(0, str(ROOT / "checks"))
    return __import__(name)


def count_probe_theorems(root: pathlib.Path) -> tuple[int, int]:
    """(теорем в пилоте, файлов с теоремами) — по определению `checks/theorem_count.py`.

    Определение одно на репозиторий (PROTOCOL §12), и своего второго счётчика
    здесь нет: `count()` вызывается на каталоге пилота.
    """
    theorem_count = _checks_module("theorem_count")
    counts = theorem_count.count(root / PROBE / PROBE_LIB)
    return counts.theorems, counts.files_with_theorems


def violations(root: pathlib.Path = ROOT) -> list[str]:
    """A1–A5. Пустой список — чисто."""
    bad: list[str] = []
    probe = root / PROBE
    laws = root / "laws"

    if not probe.is_dir():
        return [f"{PROBE}/ отсутствует: лейн fail-closed, пилот — часть репозитория"]

    # A1: laws/** не импортирует пилот и CSLib
    for path in lean_sources(laws):
        text = path.read_text(encoding="utf-8", errors="replace")
        if PROBE_IMPORT.search(text):
            bad.append(f"A1: {path.relative_to(root)} импортирует пилот или CSLib")

    # A2: пилот не импортирует наши модули
    for path in lean_sources(probe):
        text = path.read_text(encoding="utf-8", errors="replace")
        if OURS_IMPORT.search(text):
            bad.append(f"A2: {path.relative_to(root)} импортирует наш модуль")

    # A3: sorry/admit в коде пилота (комментарии и строки вырезаются прибором laws/)
    sorry_code = _checks_module("sorry_code")
    for path in lean_sources(probe):
        code = sorry_code.strip_comments_and_strings(
            path.read_text(encoding="utf-8", errors="replace"))
        for num, line in enumerate(code.splitlines(), start=1):
            for found in sorry_code.TOKEN.finditer(line):
                bad.append(f"A3: {path.relative_to(root)}:{num}: {found.group(1)}")

    # A4: критерии заморожены ДО прогона и хэш записан в отчёт
    prereg = probe / "PREREG.md"
    report = probe / "REPORT.md"
    if not prereg.is_file():
        bad.append(f"A4: {PROBE}/PREREG.md отсутствует — критерии не заморожены")
    elif not report.is_file():
        bad.append(f"A4: {PROBE}/REPORT.md отсутствует — хэш критериев не записан")
    else:
        digest = sha256_file(prereg)
        if digest not in report.read_text(encoding="utf-8", errors="replace"):
            bad.append(f"A4: sha256(PREREG.md)={digest} не найден в REPORT.md — "
                       f"критерии правились после прогона")

    # A5: счётчик пилота отдельный, живое число читает только laws/
    theorem_count = _checks_module("theorem_count")
    if tuple(theorem_count.LIBRARIES) != ("Medium", "Legacy"):
        bad.append(f"A5: счётчик теорем изменил область: {theorem_count.LIBRARIES}")
    probe_rel = probe.relative_to(root)
    if probe_rel.parts[:1] == ("laws",):
        bad.append("A5: каталог пилота лежит внутри laws/ — живое число под угрозой")
    theorems, files = count_probe_theorems(root)
    if theorems == 0:
        bad.append(f"A5: в {PROBE}/{PROBE_LIB} нет ни одного объявления theorem/lemma — "
                   f"пилот пуст")
    return bad


def build_report(root: pathlib.Path = ROOT) -> tuple[int, str]:
    """A6: `lake build` пакета. Возвращает (код, строка-итог).

    Код -1 — «не измерено» (N/A): нет тулчейна или нет `.lake`. Это не успех.
    """
    probe = root / PROBE
    toolchain = pathlib.Path.home() / ".elan" / "toolchains" / TOOLCHAIN
    if not toolchain.is_dir():
        return -1, f"N/A: тулчейн {TOOLCHAIN} не установлен (elan toolchain list)"
    if not (probe / ".lake" / "packages" / "mathlib").is_dir():
        return -1, f"N/A: {PROBE}/.lake не материализован (lake update не запускался)"
    lake = pathlib.Path.home() / ".elan" / "bin" / "lake"
    if not lake.is_file():
        return -1, "N/A: lake не найден в ~/.elan/bin"
    proc = subprocess.run([str(lake), "build"], cwd=str(probe),
                          capture_output=True, text=True)
    tail = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode, (tail[-1] if tail else "lake build: без вывода")


def run(args: argparse.Namespace) -> int:
    bad = violations(ROOT)
    theorems, files = count_probe_theorems(ROOT)
    print(f"    пилот: {theorems} теорем в {files} файлах "
          f"({PROBE}/{PROBE_LIB}) — в живое число проекта не входят")
    for line in bad:
        print(f"    FAIL: {line}")
    rc = 1 if bad else 0
    if args.build:
        code, line = build_report(ROOT)
        if code == -1:
            print(f"    {line}")
        elif code == 0:
            print("    ok: lake build пилота вернул 0")
        else:
            print(f"    FAIL: lake build пилота вернул {code}: {line}")
            rc = 1
    if rc == 0:
        print("    ok: направление импортов одностороннее, sorry нет, критерии заморожены")
    return rc


# ---------------------------------------------------------------------------
# selftest: обе стороны — подложенный дефект краснеет, здоровое дерево молчит.


def _write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fixture(root: pathlib.Path) -> None:
    """Здоровое дерево: laws/ с одной теоремой, пилот с одной и тем же хэшем в отчёте."""
    _write(root / "laws" / "Medium" / "A.lean",
           "import Mathlib\ntheorem a : True := by trivial\n")
    _write(root / "laws" / "lean-toolchain", "leanprover/lean4:v4.36.0-rc2\n")
    _write(root / PROBE / PROBE_LIB / "P1.lean",
           "import Cslib.Foundations.Semantics.LTS.Basic\n"
           "theorem p1 : True := by trivial\n")
    _write(root / PROBE / "PREREG.md", "# критерии\nP1: …\n")
    _write(root / PROBE / "REPORT.md",
           f"sha256(PREREG): {sha256_file(root / PROBE / 'PREREG.md')}\n")


def selftest(verbose: bool = False) -> int:
    """A1–A5 в обе стороны: fires (дефект краснеет), silent (здоровое молчит),
    specific (краснеет именно тот дефект, который подложен)."""
    problems: list[str] = []
    cases: list[tuple[str, str, str]] = [
        # (имя, что подкладываем, что обязано покраснеть)
        ("clean", "", ""),
        ("laws_imports_probe", "laws", "A1"),
        ("probe_imports_ours", "probe", "A2"),
        ("probe_sorry", "sorry", "A3"),
        ("prereg_missing", "noprereg", "A4"),
        ("report_hash_stale", "hash", "A4"),
        ("probe_empty", "empty", "A5"),
    ]
    for name, defect, expect in cases:
        with tempfile.TemporaryDirectory(prefix="cslib-probe-") as temp:
            root = pathlib.Path(temp)
            _fixture(root)
            digest_before = sha256_file(root / PROBE / "PREREG.md") \
                if (root / PROBE / "PREREG.md").is_file() else ""
            if defect == "laws":
                _write(root / "laws" / "Medium" / "B.lean",
                       "import CslibProbe.P1\ntheorem b : True := by trivial\n")
            elif defect == "probe":
                _write(root / PROBE / PROBE_LIB / "P2.lean",
                       "import Medium\ntheorem p2 : True := by trivial\n")
            elif defect == "sorry":
                _write(root / PROBE / PROBE_LIB / "P3.lean",
                       "theorem p3 : False := by sorry\n")
            elif defect == "noprereg":
                (root / PROBE / "PREREG.md").unlink()
            elif defect == "hash":
                _write(root / PROBE / "PREREG.md", "# критерии\nP1: переписано после прогона\n")
            elif defect == "empty":
                _write(root / PROBE / PROBE_LIB / "P1.lean",
                       "import Cslib.Foundations.Semantics.LTS.Basic\n")
            found = violations(root)
            tags = [line.split(":")[0] for line in found]
            if expect == "":
                if found:
                    problems.append(f"selftest/{name}: здоровое дерево красное: {found}")
            elif expect not in tags:
                problems.append(f"selftest/{name}: ждали {expect}, получили {found}")
            elif len([t for t in tags if t == expect]) != len(found):
                # specific: подложенный дефект не должен тянуть за собой чужие
                problems.append(f"selftest/{name}: красное не специфично: {found}")
            elif defect == "hash" and digest_before == sha256_file(
                    root / PROBE / "PREREG.md"):
                problems.append("selftest/hash: подложенный дефект не изменил файл")
    for line in problems:
        print(f"    FAIL: {line}")
    if verbose:
        print(f"    cases: {len(cases)}, problems: {len(problems)}")
    return 1 if problems else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="гейт пилота CSLib (CSLIB-PROBE)")
    parser.add_argument("--build", action="store_true",
                        help="выполнить lake build пакета (A6); без условий — N/A с причиной")
    parser.add_argument("--selftest", action="store_true", help="обе стороны на синтетике")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest(verbose=True)
    return run(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
