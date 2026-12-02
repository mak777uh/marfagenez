#!/usr/bin/env python3
"""checks/lean_lab_contract.py — A4: связь принимается только с `lab_implication`.

## Дефект (аудит 02.12, A4)

Цикл Lean -> лаба был замкнут БЕЗ контракта: `lab/lean-formula-links.json`
хранил 99 связей, 95 `unreviewed`, 4 `main_accepted` — и `lab_implication`
(предсказание / наблюдаемая / фальсификатор / условия / единицы) жил как
поле, которое НИКТО не обязан был заполнять. `tools/lean_lab_handoff.py`
отбирает кандидатов именно по нему, поэтому одна связь, принятая без
`lab_implication`, делает вывод формализатора недоступным для
экспериментатора — и никто об этом не узнаёт.

## Правило

Связь со статусом `main_accepted` ОБЯЗАНА иметь `lab_implication` с
обязательными полями:

    prediction, observable, falsifier, conditions, units

`range` и `discriminating_against` полезны, но не обязательны: без `range`
предсказание нельзя измерить, но его отсутствие — научный долг, а не
нарушение контракта приёмки.

Необязательный выход: `no_lab_implication_reason` — строка, объясняющая,
почему у принятой связи нет лабораторного следствия (например «чистая
теорема о числах»). Это не лазейка: причина обязана быть, и она видна в
отчёте. Пустая строка причиной не считается.

## Что НЕ проверяется

`unreviewed`: ещё не принятые связи не обязаны ничего. Правило про приёмку,
а не про инвентарь.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LINKS = ROOT / "lab" / "lean-formula-links.json"

ACCEPTED = ("main_accepted", "accepted")

#: Обязательные поля лабораторного следствия.
REQUIRED = ("prediction", "observable", "falsifier", "conditions", "units")

#: Полезные, но не обязательные.
OPTIONAL = ("range", "discriminating_against")

#: Причина отсутствия следствия у принятой связи.
EXEMPT = "no_lab_implication_reason"


def load_links(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(doc, dict):
        return list(doc.get("links") or [])
    return list(doc or [])


def missing_fields(li: dict) -> list[str]:
    """Обязательные поля, которые пусты по существу, а не по наличию ключа.

    `""` и `[]` — это «поле есть, значения нет»: ключ присутствует, а
    предсказания нет. Считать такое заполненным значит объявлять контракт
    выполненным там, где он не выполнен.
    """
    out = []
    for k in REQUIRED:
        v = li.get(k)
        if v is None:
            out.append(k)
        elif isinstance(v, str) and not v.strip():
            out.append(k)
        elif isinstance(v, (list, dict, tuple)) and len(v) == 0:
            out.append(k)
    return out


def problems(links: list[dict]) -> tuple[list[str], list[str], dict]:
    red: list[str] = []
    info: list[str] = []
    stats = {"links": len(links), "accepted": 0, "with_implication": 0, "exempt": 0}
    for i, link in enumerate(links):
        status = str(link.get("review_status") or "")
        if status not in ACCEPTED:
            continue
        stats["accepted"] += 1
        fid = link.get("formula_id") or "?"
        decl = link.get("declaration") or f"#{i}"
        li = link.get("lab_implication")
        if not isinstance(li, dict) or not li:
            reason = link.get(EXEMPT)
            if isinstance(reason, str) and reason.strip():
                stats["exempt"] += 1
                info.append(f"{fid} / {decl}: принята без следствия, причина: {reason.strip()[:60]}")
                continue
            red.append(
                f"{fid} / {decl}: main_accepted без lab_implication и без "
                f"{EXEMPT} — вывод формализатора недоступен лабе"
            )
            continue
        miss = missing_fields(li)
        if miss:
            red.append(f"{fid} / {decl}: lab_implication неполон, пусто: {', '.join(miss)}")
            continue
        stats["with_implication"] += 1
    return red, info, stats


def selftest() -> int:
    ok = bad = 0

    def check(cond: bool, label: str) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok    {label}")
        else:
            bad += 1
            print(f"  FAIL  {label}")

    good = {k: f"v_{k}" for k in REQUIRED}

    check(missing_fields(good) == [], "полный lab_implication проходит")
    check(missing_fields({k: "" for k in REQUIRED}) == list(REQUIRED),
          "пустые строки считаются отсутствующими")
    check("prediction" in missing_fields({"observable": "x", "falsifier": "y",
                                          "conditions": "z", "units": "u"}),
          "недостающее поле названо")

    # красное: принята без следствия
    red, info, st = problems([{"formula_id": "F-1", "declaration": "D",
                               "review_status": "main_accepted"}])
    check(len(red) == 1, "принятая без lab_implication — красная")

    # не красная: есть причина
    red, info, st = problems([{"formula_id": "F-1", "declaration": "D",
                               "review_status": "main_accepted",
                               "no_lab_implication_reason": "чистая теорема о числах"}])
    check(not red and st["exempt"] == 1, "причина снимает красное и видна в отчёте")

    # не красная: пустая причина не считается
    red, _, _ = problems([{"formula_id": "F-1", "declaration": "D",
                           "review_status": "main_accepted",
                           "no_lab_implication_reason": "   "}])
    check(len(red) == 1, "пустая причина НЕ снимает красное")

    # не красная: unreviewed
    red, _, _ = problems([{"formula_id": "F-1", "declaration": "D",
                           "review_status": "unreviewed"}])
    check(not red, "unreviewed не проверяется")

    # красное: неполный
    part = dict(good)
    del part["falsifier"]
    red, _, _ = problems([{"formula_id": "F-1", "declaration": "D",
                           "review_status": "main_accepted", "lab_implication": part}])
    check(len(red) == 1 and "falsifier" in red[0], "неполный lab_implication — красный")

    print(f"SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="A4: lab_implication обязателен для приёма")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--path", default=str(LINKS))
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    links = load_links(pathlib.Path(args.path))
    red, info, st = problems(links)
    print(f"связей: {st['links']}, принято: {st['accepted']}, "
          f"со следствием: {st['with_implication']}, с причиной: {st['exempt']}")
    if red:
        print(f"КРАСНОЕ ({len(red)}):")
        for line in red:
            print(f"  - {line}")
    if info and (args.report or args.strict):
        print(f"К СВЕДЕНИЮ ({len(info)}):")
        for line in info:
            print(f"  - {line}")
    if red:
        return 1
    if args.strict and info:
        return 1
    print("Каждая принятая связь либо имеет полное lab_implication, либо назвала причину.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
