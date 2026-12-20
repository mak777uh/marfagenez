#!/usr/bin/env python3
"""T2.5: strategic_review — проверка наличия Strategic Review в журнале.

P-221 исправляет ложный selftest: раньше `--selftest` и неизвестные аргументы
игнорировались, а проверялся живой журнал. Теперь argparse отклоняет неизвестные
аргументы, `--selftest` использует только synthetic-фикстуры, а `--journal PATH`
позволяет проверить копию журнала без её изменения.

Live-semantics в этом инкременте СОХРАНЕНЫ: окно — последние WINDOW_CHARS
символов, порог — MIN_SIGNS различных подстрок из REQUIRED. Это не доказательство
шести содержательных ответов §26.1 и не окно «последних 10 циклов»; миграция
семантики зарегистрирована отдельно как P-222, чтобы не получить ретроактивный
RED и не подменить научный результат косметической правкой прибора.

Использование:
    python3 checks/strategic_review.py
    python3 checks/strategic_review.py --selftest
    python3 checks/strategic_review.py --journal /path/to/AGENT_LOG-copy.md
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOG = ROOT / "docs/agent/AGENT_LOG.md"
WINDOW_CHARS = 20000
MIN_SIGNS = 2
REQUIRED = (
    "главное неизвестное",
    "различающих действий",
    "stopping rule",
    "правило остановки",
    "Стратегический обзор",
    "Strategic Review",
)


def evaluate(text: str) -> tuple[bool, list[str]]:
    """Legacy live predicate; returns (green, unique signs found in the window)."""
    tail = text[-WINDOW_CHARS:]
    found = [sign for sign in REQUIRED if sign in tail]
    return len(found) >= MIN_SIGNS, found


def check(journal: pathlib.Path) -> int:
    if not journal.is_file():
        print(f"strategic_review: журнал нет: {journal}")
        return 1
    text = journal.read_text(encoding="utf-8")
    green, found = evaluate(text)
    if not green:
        print(
            f"  КРАСНОЕ: в окне последних {WINDOW_CHARS} символов журнала найдено "
            f"{len(found)} из {len(REQUIRED)} признаков §26.1; нужно не менее {MIN_SIGNS}"
        )
        return 1
    print(
        f"strategic_review: зелено — {len(found)} из {len(REQUIRED)} признаков §26.1 "
        f"в окне последних {WINDOW_CHARS} символов (legacy semantics; P-222)"
    )
    return 0


def selftest() -> int:
    """Fires/silent/specific on synthetic strings; the live journal is not read."""
    ok = bad = 0

    def chk(name: str, condition: bool) -> None:
        nonlocal ok, bad
        ok += bool(condition)
        bad += not condition
        print(f"  {'ok ' if condition else 'BAD'}  {name}")

    clean = "Strategic Review\nглавное неизвестное\n"
    green, found = evaluate(clean)
    chk("silent: ровно два различных признака зелёные", green and len(found) == 2)

    green, found = evaluate("Strategic Review\n")
    chk("fires: один признак красный", not green and len(found) == 1)

    green, found = evaluate("")
    chk("fires: пустой журнал красный", not green and not found)

    green, found = evaluate("\n".join(REQUIRED))
    chk("silent: все шесть признаков зелёные", green and len(found) == len(REQUIRED))

    green, _ = evaluate(clean + ("x" * WINDOW_CHARS))
    chk("fires: признаки вне char-window не считаются", not green)

    green, _ = evaluate(("x" * WINDOW_CHARS) + clean)
    chk("silent: признаки внутри char-window считаются", green)

    green, found = evaluate("Strategic Review\n" * 20)
    chk("specific: повтор одной подстроки не поднимает счёт", not green and len(found) == 1)

    with tempfile.TemporaryDirectory(prefix="strategic-review-") as td:
        missing = pathlib.Path(td) / "missing.md"
        chk("fires: отсутствующий --journal красный", check(missing) == 1)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Strategic Review journal check")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--journal", type=pathlib.Path, default=LOG)
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    return check(args.journal)


if __name__ == "__main__":
    sys.exit(main())
