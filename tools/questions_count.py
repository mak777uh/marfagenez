"""tools/questions_count.py — счёт открытых вопросов из данных (X-07).

Шапка QUESTIONS.md заявляет «14 открытых», файл содержит другой набор.
Число — производный артефакт: считаем по записям, не правим руками.

    python3 tools/questions_count.py            # check
    python3 tools/questions_count.py --write    # синхронизировать шапку
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = ROOT / "docs" / "QUESTIONS.md"
HEAD = re.compile(r"\*\*Счёт:\s*(\d+)\s*открытых[^*]*\*\*")
STATUS = re.compile(r"\*\*Статус:\*\*\s*(открыт|отвечен|закрыт)")


def open_ids(text: str) -> list[str]:
    out = []
    for b in re.split(r"\n###\s+", text)[1:]:
        m = re.match(r"(Q-\d+)", b.splitlines()[0])
        if not m:
            continue
        st = STATUS.search(b)
        if st is None or st.group(1) == "открыт":
            out.append(m.group(1))
    return out


def main(argv: list[str]) -> int:
    text = Q.read_text(encoding="utf-8")
    n = len(open_ids(text))
    m = HEAD.search(text)
    if not m:
        print("  WRONG в QUESTIONS.md нет строки «Счёт: N открытых»")
        return 1
    claimed = int(m.group(1))
    if "--write" in argv:
        if claimed == n:
            print("уже совпадает: " + str(n))
            return 0
        Q.write_text(text[:m.start()] + "**Счёт: " + str(n) + " открытых.**" + text[m.end():],
                     encoding="utf-8")
        print("шапка обновлена: " + str(claimed) + " -> " + str(n))
        return 0
    if claimed != n:
        print("  WRONG QUESTIONS.md: заявляет " + str(claimed) + " открытых, записей " + str(n))
        print("РАСХОЖДЕНИЙ: 1")
        return 1
    print("счёт открытых вопросов совпадает: " + str(n))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
