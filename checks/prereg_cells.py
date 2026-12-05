#!/usr/bin/env python3
"""checks/prereg_cells.py — предрегистрация обязана дискриминировать: число, контроль, условие провала.

Задача — продолжение `CODE-2026-0012`; файл, который проверяется —
`docs/REVISION-DQ9-prereg.md`.

## Зачем

`P-110` — про предсказание, которое не может провалиться: `5/6, 13/12, 77/60`
оказались гармонической суммой при `ρ = 0`, то есть тождеством. Урок шире
одного числа: **ячейка предрегистрации, сформулированная словами «изменится»,
«вырастет», «будет отличаться», неопровержима** — при любом исходе она
«подтвердится». Такую ячейку нельзя поймать научным прогоном: её надо ловить
до прогона, прибором.

## Три правила ячейки

    (а) предсказание — ЧИСЛО или ЗНАК (в том числе знак нуля: «ровно 0»);
    (б) контроль — величина, которая обязана НЕ сдвинуться, если предсказание
        верно, с её числом и с причиной;
    (в) условие провала — заранее и в терминах ИЗМЕРЕНИЯ (оператор сравнения
        и число), а не в терминах удобства («если результат нас устроит»).

Нет (а) — ячейка неопровержима. Нет (б) — предсказание не отличено от
«изменилось вообще всё». Нет (в) — провал нельзя распознать после прогона.

## Что проверяется

`R1` у ячейки есть число или знак в предсказании (слова «изменится»,
`вырастет`, `уменьшится`, `отличается`, `по-другому` без числа — красное);
`R2` у ячейки есть контроль с числом и названной величиной;
`R3` условие провала содержит оператор сравнения и число;
`R4` команда измерения существует в дереве (мёртвая команда — красное:
проверка, которую нельзя запустить, не проверка);
`R5` таблица для чтения и машинно-читаемый блок называют ОДНИ И ТЕ ЖЕ ячейки
(ячейка, спрятанная от машины, — красное);
`R6` `--verify` пересчитывает контроль ячеек, у которых объявлена проверка
`rho_zero`, прибором `checks/repair_polynomials.py` и требует точного
совпадения с объявленным числом.

## Использование

    python3 checks/prereg_cells.py                       # проверить предрегистрацию
    python3 checks/prereg_cells.py --selftest            # пробы, включая неопровержимую ячейку
    python3 checks/prereg_cells.py --verify              # пересчитать контроли прибором
    python3 checks/prereg_cells.py --doc FILE.md         # другая предрегистрация
    python3 checks/prereg_cells.py --json

Код возврата: 0 — все ячейки дискриминируют; 1 — есть ячейка без числа,
без контроля, без условия провала, с мёртвой командой или расхождение
таблицы с машинной частью.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "REVISION-DQ9-prereg.md"

#: Слова, которыми неопровержимость приходит в текст. Сами по себе они не
#: запрещены (в прозе они нормальны) — запрещена ЯЧЕЙКА, где предсказание
#: состоит только из них.
VAGUE = (
    "изменится", "изменятся", "измениться", "вырастет", "вырастут",
    "уменьшится", "уменьшатся", "увеличится", "снизится", "отличается",
    "отличаться", "будет отличаться", "будут отличаться", "по-другому",
    "иначе", "улучшится", "ухудшится", "сдвинется", "сдвинутся",
    "примерно", "около", "порядка",
)

OPERATORS = ("=", "≠", "<", "≤", ">", "≥", "==", "!=", "<=", ">=", "±")

NUMBER_RE = re.compile(r"[-+]?\d+(?:[.,]\d+)?(?:/\d+)?")
COMMAND_RE = re.compile(r"(checks/[\w./-]+\.py|laws/[\w./-]+\.lean|core/[\w./-]+\.rs|tools/[\w./-]+\.py)")


# ---------------------------------------------------------------------------
# Чтение предрегистрации
# ---------------------------------------------------------------------------

def parse_doc(text: str) -> dict:
    """Вытащить машинно-читаемый блок и id из таблицы для чтения."""
    block = re.search(r"```json\n(.*?)```", text, re.DOTALL)
    machine = json.loads(block.group(1)) if block else {"cells": []}

    table_ids = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [part.strip() for part in line.strip("|").split("|")]
        if not cells:
            continue
        first = cells[0].strip("`* ")
        if re.fullmatch(r"D\d+[a-z]?", first):
            table_ids.append(first)
    return {"machine": machine, "table_ids": table_ids}


def numbers_in(text: str) -> list:
    """Числа и точные дроби, которые реально парсятся."""
    found = []
    for match in NUMBER_RE.finditer(text or ""):
        token = match.group(0)
        for normalise in (lambda s: s, lambda s: s.replace(",", ".")):
            try:
                found.append(Fraction(normalise(token)))
                break
            except (ValueError, ZeroDivisionError):
                continue
    return found


# ---------------------------------------------------------------------------
# Проверка одной ячейки
# ---------------------------------------------------------------------------

def check_cell(cell: dict) -> dict:
    problems = []
    cid = cell.get("id", "?")

    prediction = cell.get("prediction") or {}
    values = prediction.get("values")
    if isinstance(values, str):
        values = [values]
    values = values or []
    prediction_text = prediction.get("text") or ""
    blinded = prediction_text or " ".join(str(v) for v in values)
    has_number = bool(numbers_in(" ".join(str(v) for v in values))) or bool(
        numbers_in(prediction_text))
    vague = [word for word in VAGUE if word in blinded.lower()]
    if not has_number:
        problems.append(
            "R1 неопровержимо: предсказание без числа или знака"
            + (f" (слова: {', '.join(vague)})" if vague else ""))

    control = cell.get("control") or {}
    control_value = control.get("value")
    if not control.get("quantity"):
        problems.append("R2 нет контроля: не названа величина, которая обязана не сдвинуться")
    if not control_value or not numbers_in(str(control_value)):
        problems.append("R2 контроль без числа: «не сдвинется» без числа не проверяется")
    if not control.get("why"):
        problems.append("R2 не сказано, почему контроль обязан не сдвинуться")

    failure = cell.get("failure") or {}
    operator = str(failure.get("operator") or "")
    if operator not in OPERATORS:
        problems.append("R3 условие провала без оператора сравнения")
    if not failure.get("value") or not numbers_in(str(failure.get("value"))):
        problems.append("R3 условие провала без числа: провал нельзя распознать измерением")

    measurement = cell.get("measurement") or {}
    command = measurement.get("command") or ""
    match = COMMAND_RE.search(command)
    if not match:
        problems.append("R4 измерение не называет прибор (checks/, laws/, core/, tools/)")
    elif not (ROOT / match.group(1)).exists():
        problems.append(f"R4 мёртвая команда: {match.group(1)} в дереве нет")
    if not measurement.get("quantity"):
        problems.append("R4 не названа измеряемая величина")

    return {"id": cid, "problems": problems,
            "prediction": prediction_text or ", ".join(str(v) for v in values),
            "control": f"{control.get('quantity')} = {control_value}",
            "failure": f"{operator} {failure.get('value')}",
            "verify": cell.get("verify")}


# ---------------------------------------------------------------------------
# --verify: контроль пересчитывается прибором
# ---------------------------------------------------------------------------

def verify_rho_zero(cells: list) -> tuple[list, list]:
    """Пересчитать контроль `r = 0` прибором и сравнить с объявленным числом."""
    sys.path.insert(0, str(ROOT / "checks"))
    import repair_polynomials as rp  # noqa: E402

    bad, done = [], []
    for cell in cells:
        if cell.get("verify") != "rho_zero":
            continue
        pairs = cell.get("verify_args") or {}
        k = int(pairs.get("k", 2))
        m = int(pairs.get("m", 3))
        got = rp.evaluate(k, m, Fraction(0))
        declared = str((cell.get("control") or {}).get("value"))
        if str(got) != declared:
            bad.append(f"{cell.get('id')}: контроль r = 0 у k={k}, m={m}: прибор даёт "
                       f"{got}, предрегистрация объявляет {declared}")
        else:
            done.append(f"{cell.get('id')}: r = 0 при k={k}, m={m} = {got} (совпало)")
    return bad, done


# ---------------------------------------------------------------------------
# Отчёт
# ---------------------------------------------------------------------------

def report(doc: dict, cells: list, strict_table: bool = True) -> int:
    machine = doc["machine"]
    table_ids = doc["table_ids"]
    print()
    print("=== prereg_cells: каждая ячейка предсказывает число или знак "
          "(REVISION-DQ9) ===")
    print(f"  предрегистрация: {doc.get('path', DOC.name)}")
    print(f"  ячеек в таблице: {len(table_ids)}   в машинной части: {len(cells)}")

    red = 0
    hidden = [cid for cid in table_ids if cid not in {c.get("id") for c in cells}]
    phantom = [c.get("id") for c in cells if c.get("id") not in table_ids]
    if hidden:
        red += len(hidden)
        print(f"  RED R5: ячейки в таблице, но не в машинной части: {', '.join(hidden)}")
    if phantom:
        red += len(phantom)
        print(f"  RED R5: ячейки в машинной части, но не в таблице: {', '.join(phantom)}")

    checked = [check_cell(cell) for cell in cells]
    for row in checked:
        if row["problems"]:
            red += len(row["problems"])
            print(f"\n  {row['id']}: {row['prediction']}")
            for problem in row["problems"]:
                print(f"    RED {problem}")

    discriminating = sum(1 for row in checked if not row["problems"])
    print(f"\n  дискриминирующих ячеек: {discriminating} из {len(checked)}")
    for row in checked:
        if not row["problems"]:
            print(f"    {row['id']}: предсказание {row['prediction']}; "
                  f"контроль {row['control']}; провал {row['failure']}")
    if red:
        print(f"\nPREREG_CELLS_RED: причин {red}")
        return 1
    print("\nPREREG_CELLS_OK: у каждой ячейки есть число, контроль и условие провала")
    return 0


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------

def _doc(cells: list, table_ids=None) -> str:
    ids = table_ids if table_ids is not None else [c["id"] for c in cells]
    rows = "\n".join(f"| {cid} | ячейка |" for cid in ids)
    return ("# проба\n\n| id | что |\n|---|---|\n" + rows +
            "\n\n```json\n" + json.dumps({"schema": "prereg-cells/v1", "cells": cells},
                                         ensure_ascii=False) + "\n```\n")


def _cell(**kw) -> dict:
    base = {
        "id": "D1",
        "measurement": {"command": "python3 checks/repair_polynomials.py --k 2 --m 3",
                        "quantity": "E[T]*delta_R при r = 0"},
        "prediction": {"values": ["5/6"], "text": "ровно 5/6"},
        "control": {"quantity": "E[T]*delta_R при r = 0, m = 4", "value": "13/12",
                    "why": "тождество: оно не должно сдвигаться"},
        "failure": {"condition": "значение не равно 5/6", "operator": "≠", "value": "5/6"},
    }
    base.update(kw)
    return base


def selftest() -> int:
    ok = bad = 0

    def check(name, condition, detail=""):
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  проба ok — {name}" + (f"\n         {detail}" if detail else ""))
        else:
            bad += 1
            print(f"  ПРОВАЛ — {name}" + (f"\n         {detail}" if detail else ""))

    clean = _cell()
    doc = parse_doc(_doc([clean]))
    row = check_cell(clean)
    check("чистая ячейка проходит все правила", not row["problems"], row["problems"] and row["problems"][0])

    unfalsifiable = _cell(id="D9", prediction={"values": ["изменится"], "text": "E[T] изменится с ростом m"})
    row9 = check_cell(unfalsifiable)
    check("неопровержимая ячейка («изменится») краснеет по R1",
          any("R1" in p and "неопровержимо" in p for p in row9["problems"]),
          row9["problems"][0] if row9["problems"] else "проблем нет")

    no_control = _cell(id="D8", control={"quantity": "", "value": "", "why": ""})
    row8 = check_cell(no_control)
    check("ячейка без контроля краснеет по R2",
          any("R2" in p for p in row8["problems"]),
          row8["problems"][0] if row8["problems"] else "проблем нет")

    no_failure = _cell(id="D7", failure={"condition": "если результат не устроит", "operator": "", "value": ""})
    row7 = check_cell(no_failure)
    check("условие провала без оператора и числа краснеет по R3",
          any("R3" in p for p in row7["problems"]),
          row7["problems"][0] if row7["problems"] else "проблем нет")

    dead = _cell(id="D6", measurement={"command": "python3 checks/no_such_probe.py",
                                       "quantity": "число"})
    row6 = check_cell(dead)
    check("мёртвая команда краснеет по R4",
          any("R4" in p for p in row6["problems"]),
          row6["problems"][0] if row6["problems"] else "проблем нет")

    doc_hidden = parse_doc(_doc([clean], table_ids=["D1", "D2"]))
    hidden = [cid for cid in doc_hidden["table_ids"] if cid not in {c["id"] for c in doc_hidden["machine"]["cells"]}]
    check("ячейка, спрятанная от машины, видна по R5", hidden == ["D2"], f"скрыто: {hidden}")

    good_doc = parse_doc(_doc([clean]))
    rc = report(good_doc, good_doc["machine"]["cells"])
    check("чистая предрегистрация зелёная", rc == 0, f"rc={rc}")

    bad_doc = parse_doc(_doc([clean, unfalsifiable]))
    rc = report(bad_doc, bad_doc["machine"]["cells"])
    check("предрегистрация с неопровержимой ячейкой краснеет", rc == 1, f"rc={rc}")

    print(f"\n  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--verify", action="store_true", help="пересчитать контроли прибором")
    ap.add_argument("--doc", default=str(DOC))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    path = pathlib.Path(args.doc)
    doc = parse_doc(path.read_text(encoding="utf-8"))
    doc["path"] = path.name
    cells = doc["machine"].get("cells") or []

    if args.json:
        print(json.dumps({"cells": [check_cell(cell) for cell in cells]},
                         ensure_ascii=False, indent=2))
        return 0 if all(not check_cell(cell)["problems"] for cell in cells) else 1

    rc = report(doc, cells)

    if args.verify:
        bad_verify, done = verify_rho_zero(cells)
        print("\n  --verify: контроль пересчитан прибором repair_polynomials.py")
        for line in done:
            print(f"    ok   {line}")
        for line in bad_verify:
            print(f"    RED  {line}")
        if bad_verify:
            rc = 1

    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
