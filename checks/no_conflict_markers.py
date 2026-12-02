#!/usr/bin/env python3
"""checks/no_conflict_markers.py — в документах не должно быть маркеров merge.

## Зачем

02.12: в четырёх файлах (`README.md`, `NOT-CLAIMED.md`, `PROTOCOL.md`,
`docs/agent/AGENT-HISTORY.md`) остались маркеры merge-конфликта
`<<<<<<< HEAD`, `=======`, `>>>>>>> master`. Кто-то разрешил конфликт,
оставив ОБЕ стороны и маркеры.

Это не мелочь: `README` — лицо репозитория, и мусор от merge виден каждому,
кто его открывает. Хуже: маркеры ломают `doc_numbers` и `log_check`, потому
что числа появляются дважды.

## Что проверяет

В `*.md`, `*.lean`, `*.rs`, `*.py`, `*.json`, `*.toml`, `*.sh` — начало строки
`<<<<<<<`, `=======` (ровно семь), `>>>>>>>`.

Исключения: `.lake/`, `target/`, `node_modules/`, `.git/`.

## Использование

    python3 checks/no_conflict_markers.py
    python3 checks/no_conflict_markers.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent

PATTERNS = re.compile(r"^(?:<<<<<<< |=======$|>>>>>>> )", re.M)
SUFFIXES = {".md", ".lean", ".rs", ".py", ".json", ".toml", ".sh"}
SKIP = {".lake", "target", "node_modules", ".git", ".cache", "build"}


def scan(root: pathlib.Path) -> list[str]:
    bad: list[str] = []
    for f in root.rglob("*"):
        if not f.is_file() or f.suffix not in SUFFIXES:
            continue
        if any(part in SKIP for part in f.parts):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        hits = PATTERNS.findall(text)
        if hits:
            rel = f.relative_to(root)
            bad.append(f"{rel}: маркеров {len(hits)}")
    return bad


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("начало блока ловится", bool(PATTERNS.search("<<<<<<< HEAD\n")))
    case("разделитель ловится", bool(PATTERNS.search("=======\n")))
    case("конец блока ловится", bool(PATTERNS.search(">>>>>>> master\n")))
    case("обычная строка не ловится", not PATTERNS.search("текст ===== текст\n"))
    case("шесть знаков не ловится", not PATTERNS.search("======\n"))
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    bad = scan(REPO)
    if not bad:
        print("маркеров merge-конфликта нет")
        return 0
    print(f"МАРКЕРЫ MERGE в {len(bad)} файлах:")
    for b in bad[:15]:
        print(f"  {b}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
