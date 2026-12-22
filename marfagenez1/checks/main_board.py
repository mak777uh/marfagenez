#!/usr/bin/env python3
"""checks/main_board.py — доска main жива и говорит правду о своих сроках.

## Зачем

`docs/agent/MAIN-BOARD.md` — список того, что держит координатор: ожидания чужой территории,
запросы владельцу, долги проекта. Файл заводится ровно потому, что память кончается. Значит у него
есть второй риск: он сам станет кладбищем, где строки висят годами и никто не замечает. Прибор
проверяет две вещи, которые без него не проверяются:

1. **Форма.** У каждой строки есть id, статус из словаря, непустая проверка и дата. Строка без
   проверки — пожелание, а не задача, и место ей не здесь.
2. **Срок.** Строка в статусе `сейчас` или `ждёт-*` не может не обновляться дольше
   `STALE_DAYS = 10` дней: если она висит, значит я её забыл, и это как раз тот случай, от
   которого доска заводилась.

Кроме формы печатается счёт по статусам и правило «не больше пяти `сейчас`»: при большем числе
это не приоритет, а свалка.

## Использование

    python3 checks/main_board.py            # rc=1 при нарушении формы или просрочке
    python3 checks/main_board.py --json
    python3 checks/main_board.py --selftest # временные доски: каждая проверка краснеет
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
BOARD = pathlib.Path("docs") / "agent" / "MAIN-BOARD.md"

STATUSES = ("сейчас", "ждёт-владельца", "ждёт-агента", "отложено", "закрыто")
ACTIVE = ("сейчас", "ждёт-владельца", "ждёт-агента")
STALE_DAYS = 10
MAX_NOW = 5

ID_RE = re.compile(r"^M-\d{2,3}$")
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
COLUMNS = ("id", "что", "статус", "владелец", "кому", "проверка", "обновлено")
ASSIGNEES = ("main", "сабагент", "исполнитель", "владелец")


def parse(text: str) -> tuple[list[dict], list[str]]:
    """Строки таблиц доски и нарушения формы."""
    rows: list[dict] = []
    problems: list[str] = []
    header_seen = False
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            # пустая строка внутри таблицы не закрывает её: иначе строки после
            # отбивки молча выпадали из проверки (доска: 66 из 72)
            if stripped:
                header_seen = False
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) == len(COLUMNS) and tuple(cells) == COLUMNS:
            header_seen = True
            continue
        if not header_seen:
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        if len(cells) != len(COLUMNS):
            problems.append(f"строка {lineno}: столбцов {len(cells)}, ожидалось {len(COLUMNS)}")
            continue
        row = dict(zip(COLUMNS, cells))
        row["line"] = lineno
        rows.append(row)
    return rows, problems


def check_rows(rows: list[dict], today: dt.date) -> list[str]:
    problems: list[str] = []
    for row in rows:
        ident = row["id"]
        if not ID_RE.match(ident):
            problems.append(f"строка {row['line']}: id «{ident}» не вида M-NN")
        if row["статус"] not in STATUSES:
            problems.append(f"{ident}: статус «{row['статус']}» вне словаря {STATUSES}")
        if not row["проверка"]:
            problems.append(f"{ident}: пустая колонка «проверка» — это пожелание, а не задача")
        if not row["владелец"]:
            problems.append(f"{ident}: пустой владелец")
        tokens = [t.strip() for t in row["кому"].split("+") if t.strip()]
        if not tokens:
            problems.append(f"{ident}: пустая колонка «кому» — у задачи нет адресата")
        for token in tokens:
            if token not in ASSIGNEES:
                problems.append(f"{ident}: «кому» = «{token}» вне словаря {ASSIGNEES}")
        match = DATE_RE.match(row["обновлено"])
        if not match:
            problems.append(f"{ident}: дата «{row['обновлено']}» не вида YYYY-MM-DD")
            continue
        try:
            stamped = dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            problems.append(f"{ident}: дата «{row['обновлено']}» не существует")
            continue
        if row["статус"] in ACTIVE:
            age = (today - stamped).days
            if age > STALE_DAYS:
                problems.append(
                    f"{ident}: статус «{row['статус']}» не обновлялся {age} дн (порог {STALE_DAYS}) — забыто")
            if age < 0:
                problems.append(f"{ident}: дата в будущем ({stamped}) — это не запись, а обещание")
    now_rows = [r for r in rows if r["статус"] == "сейчас"]
    if len(now_rows) > MAX_NOW:
        problems.append(f"строк «сейчас» {len(now_rows)} > {MAX_NOW}: это уже не приоритет")
    return problems


def measure(root: pathlib.Path, today: dt.date) -> dict:
    path = root / BOARD
    if not path.is_file():
        return {"rows": [], "problems": [f"{BOARD.as_posix()} отсутствует"], "counts": {}}
    text = path.read_text(encoding="utf-8", errors="replace")
    rows, problems = parse(text)
    problems += check_rows(rows, today)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["статус"]] = counts.get(row["статус"], 0) + 1
    return {"rows": rows, "problems": problems, "counts": counts}


def check(root: pathlib.Path, today: dt.date | None = None, as_json: bool = False) -> int:
    m = measure(root, today or dt.date.today())
    rows, problems, counts = m["rows"], m["problems"], m["counts"]
    rc = 1 if problems else 0
    if as_json:
        print(json.dumps({"rows": len(rows), "counts": counts, "problems": problems, "rc": rc},
                         ensure_ascii=False, sort_keys=True))
        return rc
    print(f"доска main: строк {len(rows)}; "
          + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    for p in problems:
        print(f"  WRONG {p}")
    if problems:
        print(f"РАСХОЖДЕНИЙ: {len(problems)}")
        return rc
    print("Доска main: форма полна, просроченных строк нет.")
    return rc


def selftest() -> int:
    ok = bad = 0

    def chk(name: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    today = dt.date(2026, 12, 4)
    head = ("| id | что | статус | владелец | кому | проверка | обновлено |" + chr(10)
            + "|---|---|---|---|---|---|---|" + chr(10))

    def row(ident="M-01", status="сейчас", check="команда", date="2026-12-04", who="main"):
        return (f"| {ident} | дело | {status} | main | {who} | {check} | {date} |" + chr(10))

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "docs" / "agent").mkdir(parents=True)

        def write(body: str) -> None:
            (root / BOARD).write_text(body, encoding="utf-8")

        write(head + row())
        chk("чистая доска — зелено", check(root, today) == 0)

        write(head + row(date="2026-11-01"))
        rc, = (check(root, today),)
        chk("строка «сейчас» старше порога — красное", rc == 1)

        write(head + row(check=""))
        chk("пустая проверка — красное", check(root, today) == 1)

        write(head + row(status="вроде-делаю"))
        chk("статус вне словаря — красное", check(root, today) == 1)

        write(head + row(who="сабагент + исполнитель"))
        chk("два адресата через плюс — зелено", check(root, today) == 0)

        write(head + row(who=""))
        chk("пустая колонка «кому» — красное", check(root, today) == 1)

        write(head + chr(10) + row())
        chk("пустая строка внутри таблицы не теряет строки", check(root, today) == 0)
        chk("строка после отбивки видна прибору", len(measure(root, today)["rows"]) == 1)

        write(head + row(who="кто-нибудь"))
        chk("адресат вне словаря — красное", check(root, today) == 1)

        write(head + "".join(row(ident=f"M-{i:02d}") for i in range(1, 7)))
        chk("шесть строк «сейчас» — красное", check(root, today) == 1)

        write(head + row(date="2026-12-20"))
        chk("дата в будущем — красное", check(root, today) == 1)

        write(head + row(status="закрыто", date="2020-01-01"))
        chk("закрытая строка не проверяется на срок", check(root, today) == 0)

        write(head + "| M-02 | дело | сейчас | main |" + chr(10))
        chk("недостаточно столбцов — красное", check(root, today) == 1)

        (root / BOARD).unlink()
        chk("файла нет — красное", check(root, today) == 1)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--today", default=None, help="проверить на дату YYYY-MM-DD (для тестов)")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    today = dt.date.fromisoformat(args.today) if args.today else None
    return check(REPO, today, args.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
