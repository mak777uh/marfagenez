#!/usr/bin/env python3
"""checks/declared_source_addresses.py — адрес в объявлении обязан разрешаться в дерево.

## Зачем (P-161, класс P-159)

`checks/transfer_pairs_declared.json` объявляет множитель Y·L и указывает, ГДЕ
источник объявлен в коде: `core/src/organ.rs:407-409` для `yield_rate`,
`core/src/organ.rs:414-417,450` для `lift`. Объявление при этом формально верно
при любом содержании `organ.rs`: никто не проверял, что по адресу всё ещё живёт
объявленное. Это класс P-159 — ссылка, которая не разрешается в дерево: код
перепишут, адрес останется, смысл уедет.

## Правило

Для каждого объявления берутся `sources`: имя множителя + адрес вида `path:line`
или `path:from-to` (в одной строке адресов может быть несколько — берутся все).
Каждый адрес обязан:

  * указывать на существующий файл;
  * попадать в файл (строка или диапазон существует);
  * быть под git — файл в индексе, а не untracked;
  * содержать в тексте по адресу ожидаемый идентификатор, то есть имя источника
    (`yield_rate` -> подстрока `yield_rate`, `lift` -> `lift`).

Не разрешилось — RED с именем источника, адресом и тем, что там на самом деле:
«по адресу нет `lift`; там: `pub support: f64,`». Адрес без номера строки — тоже
RED: нельзя проверить — значит не проверено.

## Что здесь НЕ проверяется (и почему это записано)

  * Смысл объявления — арифметику множителя проверяет `checks/transfer_pairs.py
    --algebra`, у него своя проба. Здесь только «жив ли адрес».
  * Поле `where` самого объявления (проза для человека): адреса в нём не
    машиночитаемы, и делать их вид ответственным за вердикт значило бы
    разбирать прозу.

## Использование

    python3 checks/declared_source_addresses.py             # --check, гейт
    python3 checks/declared_source_addresses.py --root DIR   # другое дерево (проба)
    python3 checks/declared_source_addresses.py --selftest   # фикстуры в /tmp

Коды возврата: 0 — каждый адрес разрешается; 1 — есть неразрешённые; 3 — нет
файла объявлений.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
DECLARED = "checks/transfer_pairs_declared.json"
ADDRESS = re.compile(r"([A-Za-z0-9_][\w./-]*\.[A-Za-z0-9]+):(\d+)(?:-(\d+))?")
SHOWN = 90


def addresses(where: str) -> list[tuple[str, int, int]]:
    """Все адреса из строки объявления: `path:line` и `path:from-to`."""
    found = []
    for match in ADDRESS.finditer(where or ""):
        start = int(match.group(2))
        end = int(match.group(3) or start)
        found.append((match.group(1), start, end))
    return found


def tracked_files(root: pathlib.Path) -> set[str] | None:
    """Пути в индексе git; `None` — корень не git-дерево (тогда это RED)."""
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"],
                             capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return {path for path in out.stdout.split("\0") if path}


def actually_there(lines: list[str], start: int, end: int) -> str:
    """Что там на самом деле: первая непустая строка диапазона."""
    shown = [line.strip() for line in lines[start - 1:end] if line.strip()]
    if not shown:
        return "пусто"
    tail = " и ещё строки" if len(shown) > 1 else ""
    return f"`{shown[0][:SHOWN]}`{tail}"


def format_address(path: str, start: int, end: int) -> str:
    return f"{path}:{start}-{end}" if end != start else f"{path}:{start}"


def check_address(root: pathlib.Path, path: str, start: int, end: int, ident: str,
                  tracked: set[str] | None) -> list[str]:
    """Пусто — адрес разрешается; иначе причины, каждая с самим адресом."""
    at = format_address(path, start, end)
    target = root / path
    if not target.is_file():
        return [f"{at}: файла нет"]
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    if start < 1 or end < start or end > len(lines):
        return [f"{at}: в файле {len(lines)} строк — диапазон не разрешается"]
    problems = []
    if tracked is None:
        problems.append(f"{at}: каталог не git-дерево — нельзя проверить, что файл под git")
    elif path not in tracked:
        problems.append(f"{at}: файл не в git (untracked)")
    if ident not in "\n".join(lines[start - 1:end]):
        problems.append(f"{at}: по адресу нет `{ident}`; там: {actually_there(lines, start, end)}")
    return problems


def check_tree(root: pathlib.Path) -> dict:
    """Разрешить каждый объявленный адрес. Ничего не печатает."""
    declared = root / DECLARED
    stats = {"root": str(root), "declarations": 0, "sources": 0, "addresses": 0,
             "resolved": [], "problems": [],
             "missing_file": not declared.is_file()}
    if stats["missing_file"]:
        return stats
    try:
        data = json.loads(declared.read_text(encoding="utf-8"))
    except ValueError as exc:
        stats["problems"].append(f"{DECLARED}: не читается как JSON ({exc})")
        return stats

    tracked = tracked_files(root)
    for declaration in data.get("declarations") or []:
        stats["declarations"] += 1
        sources = declaration.get("sources") if isinstance(declaration, dict) else None
        for ident, source in sorted((sources or {}).items()):
            stats["sources"] += 1
            where = str((source or {}).get("where") or "")
            found = addresses(where)
            if not found:
                stats["problems"].append(
                    f"{ident}: адреса вида path:line нет ({where!r}) — "
                    f"нельзя проверить, значит не проверено")
                continue
            for path, start, end in found:
                stats["addresses"] += 1
                problems = check_address(root, path, start, end, ident, tracked)
                if problems:
                    stats["problems"].extend(f"{ident}: {line}" for line in problems)
                else:
                    stats["resolved"].append(
                        f"{ident} -> {format_address(path, start, end)}")
    return stats


def report(stats: dict) -> int:
    if stats["missing_file"]:
        print(f"declared_source_addresses: нет файла {DECLARED} в {stats['root']}")
        return 3
    print(f"declared_source_addresses: объявлений {stats['declarations']}, "
          f"источников {stats['sources']}, адресов {stats['addresses']}")
    for line in stats["resolved"]:
        print(f"  ok   {line}")
    for line in stats["problems"]:
        print(f"  RED  {line}")
    if stats["problems"]:
        print(f"declared_source_addresses: КРАСНОЕ — проблем {len(stats['problems'])}, "
              f"адресов проверено {stats['addresses']}")
        return 1
    print("declared_source_addresses: зелено — каждый адрес разрешается в дерево")
    return 0


def selftest() -> int:
    """Пробы на /tmp-фикстурах в настоящем git-репозитории: две стороны адреса."""
    failures: list[str] = []
    probes: list[str] = []
    BODY = (
        "pub struct Flow {\n"
        "    pub yield_rate: f64,\n"
        "    pub support: f64,\n"
        "}\n"
        "fn step() {\n"
        "    let lift = 1.0 + self.support;\n"
        "}\n"
    )

    def git(root: pathlib.Path, *argv: str) -> None:
        out = subprocess.run(["git", "-C", str(root)] + list(argv),
                             capture_output=True, text=True)
        if out.returncode != 0:
            raise RuntimeError("git " + " ".join(argv) + ": " + out.stderr.strip()[-200:])

    def fixture(tmp: pathlib.Path, where: str, ident: str = "lift",
                add: bool = True) -> dict:
        (tmp / "core/src").mkdir(parents=True)
        (tmp / "core/src/organ.rs").write_text(BODY)
        (tmp / "checks").mkdir()
        (tmp / "checks/transfer_pairs_declared.json").write_text(json.dumps(
            {"declarations": [{"name": "Y·L",
                               "sources": {ident: {"name": ident, "where": where}}}]}))
        git(tmp, "init", "-q")
        if add:
            git(tmp, "add", "core/src/organ.rs", "checks/transfer_pairs_declared.json")
        return check_tree(tmp)

    def probe(label: str, fn) -> None:
        before = len(failures)
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="declared_addr_"))
        try:
            fn(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        probes.append(label)
        print(f"  {'ok  ' if len(failures) == before else 'FAIL'} {label}")

    def want(label: str, stats: dict, expect: int, must: str = "") -> None:
        """Вердикт и слова проверяются молча: печатает только сама проба."""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = report(stats)
        text = buf.getvalue()
        if rc != expect:
            failures.append(f"{label}: rc={rc}, ждали {expect} — {text.strip()}")
        if must and must not in text:
            failures.append(f"{label}: в тексте нет «{must}»: {text.strip()}")

    def case_all_resolve(tmp: pathlib.Path) -> None:
        (tmp / "core/src").mkdir(parents=True)
        (tmp / "core/src/organ.rs").write_text(BODY)
        (tmp / "checks").mkdir()
        (tmp / "checks/transfer_pairs_declared.json").write_text(json.dumps(
            {"declarations": [{"name": "Y·L", "sources": {
                "yield_rate": {"name": "Y", "where": "core/src/organ.rs:2"},
                "lift": {"name": "L", "where": "core/src/organ.rs:6 (вычисление)"}}}]}))
        git(tmp, "init", "-q")
        git(tmp, "add", "core/src/organ.rs", "checks/transfer_pairs_declared.json")
        stats = check_tree(tmp)
        want("все адреса разрешаются", stats, 0)
        if len(stats["resolved"]) != 2:
            failures.append("все адреса разрешаются: разрешилось " + str(stats["resolved"]))

    def case_beyond_eof(tmp: pathlib.Path) -> None:
        stats = fixture(tmp, "core/src/organ.rs:9-10")
        want("адрес за пределами файла", stats, 1, "диапазон не разрешается")

    def case_name_absent(tmp: pathlib.Path) -> None:
        stats = fixture(tmp, "core/src/organ.rs:2-3", ident="lift")
        want("адрес есть, а имени там нет", stats, 1, "по адресу нет `lift`")

    def case_untracked(tmp: pathlib.Path) -> None:
        stats = fixture(tmp, "core/src/organ.rs:5-7", add=False)
        want("файл не в git", stats, 1, "не в git")

    def case_no_line(tmp: pathlib.Path) -> None:
        stats = fixture(tmp, "core/src/organ.rs")
        want("адрес без номера строки", stats, 1, "нельзя проверить")

    def case_missing_file(tmp: pathlib.Path) -> None:
        stats = fixture(tmp, "core/src/gone.rs:1")
        want("адрес на несуществующий файл", stats, 1, "файла нет")

    probe("все адреса разрешаются -> rc=0", case_all_resolve)
    probe("адрес за пределами файла -> RED", case_beyond_eof)
    probe("адрес есть, а имени там нет -> RED", case_name_absent)
    probe("файл не в git -> RED", case_untracked)
    probe("адрес без номера строки -> RED", case_no_line)
    probe("адрес на несуществующий файл -> RED", case_missing_file)

    if failures:
        for line in failures:
            print(f"  SELFTEST FAIL {line}")
        print(f"declared_source_addresses --selftest: провалов {len(failures)} "
              f"из {len(probes)} проб")
        return 1
    print(f"declared_source_addresses --selftest: {len(probes)} проб, обе стороны на месте")
    return 0


def report_rc(stats: dict) -> int:
    """Тот же вердикт, что `report`, без печати — для проб."""
    if stats["missing_file"]:
        return 3
    return 1 if stats["problems"] else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="проверить дерево")
    parser.add_argument("--root", default=str(ROOT), help="другое дерево")
    parser.add_argument("--selftest", action="store_true", help="фикстуры в /tmp")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    return report(check_tree(pathlib.Path(args.root).resolve()))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
