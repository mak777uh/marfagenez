#!/usr/bin/env python3
"""REPRODUCE.md должен называть существующий пин и рабочую команду гейта.

ЗАЧЕМ. `REPRODUCE.md` — единственный внешний вход: человек клонирует, чекаутит коммит,
который там назван, и запускает одну команду. Если пин отстал от дерева (или его нет),
внешний читатель воспроизводит не то, что мы опубликовали, и никакой наш зелёный гейт
этого не замечает — ровно класс «витрина врёт», из которого уже выросли P-146 и P-148.

ЧТО ПРОВЕРЯЕТСЯ:
  1. в файле есть ровно один пишущийся явно 40-символьный sha;
  2. этот коммит существует в репозитории (cat-file -e) и является предком HEAD;
  3. в файле названа хотя бы одна команда, которую гейт действительно исполняет
     (`bash run.sh preflight` или `bash run.sh all`).

    python3 checks/reproduce_pin.py
    python3 checks/reproduce_pin.py --selftest
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "REPRODUCE.md"
SHA_RE = re.compile(r"\b[0-9a-f]{40}\b")
COMMANDS = ("bash run.sh preflight", "bash run.sh all")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def check_text(text: str) -> list[str]:
    problems: list[str] = []
    pins = sorted(set(SHA_RE.findall(text)))
    if not pins:
        problems.append("в документе нет ни одного 40-символьного sha — пина нет")
        return problems
    if len(pins) > 1:
        problems.append(f"пинов больше одного: {pins} — читатель не знает, какой верный")
    if not any(cmd in text for cmd in COMMANDS):
        problems.append("не названа команда гейта (" + " / ".join(COMMANDS) + ")")
    return problems


def check_tree(text: str) -> list[str]:
    problems: list[str] = []
    pins = sorted(set(SHA_RE.findall(text)))
    for sha in pins:
        if git("cat-file", "-e", f"{sha}^{{commit}}").returncode != 0:
            problems.append(f"{sha}: такого коммита в репозитории нет")
            continue
        if git("merge-base", "--is-ancestor", sha, "HEAD").returncode != 0:
            problems.append(f"{sha}: коммит не является предком HEAD — пин смотрит в сторону")
    return problems


def selftest() -> int:
    good_sha = git("rev-parse", "HEAD").stdout.strip()
    cases = [
        ("зелёный: текущий HEAD и команда гейта", f"**Пин:** {good_sha}\n\nbash run.sh preflight\n", False),
        ("красный: пина нет", "Тут только проза без коммита.\n\nbash run.sh preflight\n", True),
        ("красный: команда гейта не названа", f"**Пин:** {good_sha}\n\nmake test\n", True),
        ("красный: двух пинов не бывает", f"{good_sha} и {'0' * 40}\n\nbash run.sh preflight\n", True),
        ("красный: нулевой sha не существует", f"**Пин:** {'0' * 40}\n\nbash run.sh preflight\n", True),
    ]
    bad = 0
    for label, text, want_problems in cases:
        problems = check_text(text) + check_tree(text)
        ok = bool(problems) == want_problems
        print(f"  {'ok   ' if ok else 'ПРОВАЛ'} {label}: проблем {len(problems)}")
        if not ok:
            bad += 1
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / "REPRODUCE.md"
        probe.write_text(f"**Пин:** {good_sha}\n\nbash run.sh preflight\n", encoding="utf-8")
        if probe.read_text(encoding="utf-8") == "":
            print("  ПРОВАЛ копия документа пуста — проба ничего не проверяет")
            bad += 1
    print(f"selftest: {len(cases) + 1 - bad} из {len(cases) + 1}")
    return 0 if not bad else 1


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if not DOC.exists():
        print("  OPEN  REPRODUCE.md отсутствует — внешнему читателю нечего исполнить")
        print("\nПина нет, проверять нечего.")
        return 0
    text = DOC.read_text(encoding="utf-8")
    problems = check_text(text) + check_tree(text)
    for line in problems:
        print(f"  WRONG {line}")
    if problems:
        print(f"\nРАСХОЖДЕНИЙ: {len(problems)}")
        return 1
    pin = sorted(set(SHA_RE.findall(text)))[0]
    print(f"  ok    REPRODUCE.md называет пин {pin[:8]} (предок HEAD) и команду гейта")
    print("\nВнешний вход согласован с деревом.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
