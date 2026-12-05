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
совпадения с объявленным числом;
`R7` у КАЖДОЙ ячейки контроль обязан назвать команду, которая его ПРОИЗВОДИТ
(`control.produced_by`), а `--verify` обязан эту команду ИСПОЛНИТЬ и сравнить
напечатанное число с объявленным. Нет команды — красное (fail-closed:
«не воспроизводится» значит «не зарегистрировано»); команда не исполняется —
красное с её названием; команда даёт другое число — красное с ОБОИМИ числами;
команда печатает больше одного числа — красное («какое из них контроль, не
объявлено»: иначе подставляется число, случайно совпавшее с заявленным).

ПОЧЕМУ R7, а не «достаточно R6». `P-171`: ячейка `D3` прожила с контролем
`t_cross = 1283`, которого не производит ни один прибор дерева (объявленное
расписание отказов даёт `10`). R6 пересчитывал только матричное семейство
(`r = 0`), поэтому величина, задаваемая ПРОГОНОМ, не проверялась вообще.
Контроль без производящей команды не может ни подтвердиться, ни провалиться:
он число в тексте.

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
import subprocess
import sys
import tempfile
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
#: R7: команда, ПРОИЗВОДЯЩАЯ контроль, обязана называть файл дерева — свободная форма
#: (`python3 -c "print(1283)"`) тогда контролем не считается: число, напечатанное ниоткуда,
#: не отличается от числа в тексте.
PRODUCER_RE = re.compile(r"((?:checks|tools|core|laws|results|lab)/[\w./-]+\.(?:py|rs|lean|json|csv|sh))")
PRODUCE_TIMEOUT = 180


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
    notes = []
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

    produced_by = str(control.get("produced_by") or "").strip()
    # R7 можно отложить ТОЛЬКО вслух: --defer-produced-by называет долг (P-171)
    # по имени, и проверка присутствия превращается в замечание. Это ослабление,
    # произнесённое в командной строке, а не подразумеваемое молчанием.
    if not produced_by and DEFER_PRODUCED_BY[0]:
        notes.append("R7 отложен (--defer-produced-by): контроль %s без производящей "
                     "команды — долг P-171" % cid)
    elif not produced_by:
        problems.append(
            "R7 контроль без производящей команды: число не произведено ни одним прибором "
            "(fail-closed: «не воспроизводится» значит «не зарегистрировано»)")
    else:
        producer = PRODUCER_RE.search(produced_by)
        if not producer:
            problems.append("R7 производящая команда не называет файл дерева "
                            "(checks/, tools/, core/, laws/, results/, lab/)")
        elif not (ROOT / producer.group(1)).exists():
            problems.append(f"R7 мёртвая производящая команда: {producer.group(1)} в дереве нет")

    return {"id": cid, "problems": problems, "notes": notes,
            "prediction": prediction_text or ", ".join(str(v) for v in values),
            "control": f"{control.get('quantity')} = {control_value}",
            "failure": f"{operator} {failure.get('value')}",
            "verify": cell.get("verify"), "produced_by": produced_by}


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


def _fmt(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value} (≈{float(value):.6f})"


DEFER_PRODUCED_BY = [False]


def verify_produced_by(cells: list) -> tuple:
    """R7: исполнить команду контроля и сравнить напечатанное число с объявленным.

    Правила сравнения (fail-closed — здесь легче всего получить ложное зелёное):
      * команды нет — красное с названием величины и числа;
      * команда упала (rc != 0) — красное с командой и последней строкой вывода;
      * команда не напечатала чисел — красное;
      * команда напечатала БОЛЬШЕ одного числа — красное: какое из них контроль, не объявлено
        (иначе подставляется число, случайно совпавшее, — ровно болезнь `P-171`);
      * напечатанное число не равно объявленному — красное с ОБОИМИ числами.
    """
    bad, done = [], []
    for cell in cells:
        cid = cell.get("id")
        control = cell.get("control") or {}
        quantity = control.get("quantity") or "?"
        declared_raw = str(control.get("value"))
        cmd = str(control.get("produced_by") or "").strip()
        if not cmd:
            bad.append(f"{cid}: контроль «{quantity} = {declared_raw}» не произведён ни одной "
                       f"командой (R7, fail-closed)")
            continue
        try:
            proc = subprocess.run(cmd, shell=True, cwd=str(ROOT), capture_output=True,
                                  text=True, timeout=PRODUCE_TIMEOUT)
        except subprocess.TimeoutExpired:
            bad.append(f"{cid}: команда контроля не исполняется за {PRODUCE_TIMEOUT} с: {cmd}")
            continue
        except OSError as exc:
            bad.append(f"{cid}: команда контроля не исполняется: {cmd} — {exc}")
            continue
        if proc.returncode != 0:
            tail = ((proc.stderr or "").strip() or (proc.stdout or "").strip()).splitlines()
            bad.append(f"{cid}: команда контроля упала (rc={proc.returncode}): {cmd} — "
                       f"{tail[-1][:160] if tail else 'вывода нет'}")
            continue
        numbers = numbers_in(proc.stdout)
        if not numbers:
            bad.append(f"{cid}: команда контроля не напечатала ни одного числа: {cmd}")
            continue
        if len(numbers) > 1:
            bad.append(f"{cid}: команда контроля напечатала {len(numbers)} чисел "
                       f"({', '.join(str(n) for n in numbers[:6])}), а какое из них контроль — "
                       f"не объявлено: {cmd}")
            continue
        try:
            declared = Fraction(declared_raw)
        except (ValueError, ZeroDivisionError):
            bad.append(f"{cid}: объявленное число контроля {declared_raw!r} не разбирается "
                       f"как дробь")
            continue
        produced = numbers[0]
        if produced != declared:
            hint = "" if _fmt(declared) == declared_raw.strip() else f" ({_fmt(declared)})"
            bad.append(f"{cid}: команда контроля даёт {_fmt(produced)}, а предрегистрация "
                       f"объявляет {declared_raw}{hint} — {cmd}")
        else:
            done.append(f"{cid}: {quantity} = {declared_raw} — произведено командой {cmd}")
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
    # Отложенное ослабление обязано быть ВИДНО в выводе, а не только в флаге:
    # иначе «зелено» читается как «R7 пройден», хотя он отложен.
    for cell in cells:
        for note in (check_cell(cell).get("notes") or []):
            print("  INFO " + note)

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
                    "why": "тождество: оно не должно сдвигаться",
                    "produced_by": ("python3 checks/tcross_from_trace.py "
                                     "results/experiments/EXP-2026-4123/steps.csv")},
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

    # ---- R7: контроль обязан назвать команду, и она обязана дать заявленное число
    tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="prereg_cells_"))
    trace = tmpdir / "steps.csv"
    trace.write_text(chr(10).join(["arm,step,n_t", "A,0,3", "A,1,3", "A,2,1"]) + chr(10),
                     encoding="utf-8")
    good_cmd = f"python3 checks/tcross_from_trace.py {trace}"   # печатает 2

    cell_cmd = _cell(id="D11", control={"quantity": "t_cross", "value": "2",
                                        "why": "расписание общее", "produced_by": good_cmd})
    row_cmd = check_cell(cell_cmd)
    check("R7: команда названа и жива — R7 молчит",
          not [problem for problem in row_cmd["problems"] if problem.startswith("R7")],
          [p for p in row_cmd["problems"] if p.startswith("R7")])
    bad_ok, done_ok = verify_produced_by([cell_cmd])
    check("(а) команда даёт заявленное число — зелено", not bad_ok and done_ok,
          bad_ok or done_ok)

    cell_nocmd = _cell(id="D12", control={"quantity": "t_cross", "value": "2",
                                          "why": "расписание общее"})
    row_nocmd = check_cell(cell_nocmd)
    check("(б) контроль без команды краснеет по R7 (fail-closed)",
          any(p.startswith("R7") and "без производящей" in p for p in row_nocmd["problems"]),
          row_nocmd["problems"])
    bad_nocmd, _ = verify_produced_by([cell_nocmd])
    check("(б) --verify называет контроль без команды",
          any("не произведён ни одной" in b for b in bad_nocmd), bad_nocmd)

    cell_wrong = _cell(id="D13", control={"quantity": "t_cross", "value": "1283",
                                          "why": "расписание общее", "produced_by": good_cmd})
    bad_wrong, _ = verify_produced_by([cell_wrong])
    check("(в) другое число — красное с ОБОИМИ числами",
          any("даёт 2" in b and "объявляет 1283" in b for b in bad_wrong), bad_wrong)

    missing = tmpdir / "net-takoy.csv"
    cell_fail = _cell(id="D14", control={"quantity": "t_cross", "value": "2", "why": "w",
                                         "produced_by": f"python3 checks/tcross_from_trace.py {missing}"})
    bad_fail, _ = verify_produced_by([cell_fail])
    check("(г) команда падает — красное с её названием",
          any("упала (rc=" in b and "tcross_from_trace" in b for b in bad_fail), bad_fail)

    cell_dead = _cell(id="D15", control={"quantity": "q", "value": "2", "why": "w",
                                        "produced_by": "python3 checks/no_such_producer.py"})
    row_dead = check_cell(cell_dead)
    check("R7: мёртвая производящая команда краснеет",
          any("мёртвая производящая" in p for p in row_dead["problems"]), row_dead["problems"])

    cell_bare = _cell(id="D16", control={"quantity": "q", "value": "2", "why": "w",
                                         "produced_by": "python3 -c 'print(2)'"})
    row_bare = check_cell(cell_bare)
    check("R7: команда без файла дерева краснеет",
          any("не называет файл дерева" in p for p in row_bare["problems"]), row_bare["problems"])

    cell_many = _cell(id="D17", control={"quantity": "q", "value": "2", "why": "w",
                                         "produced_by": "python3 checks/tcross_from_trace.py --selftest"})
    bad_many, _ = verify_produced_by([cell_many])
    check("R7: несколько чисел в выводе — красное (какое из них контроль)",
          any("напечатала" in b and "чисел" in b for b in bad_many), bad_many)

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
    ap.add_argument("--defer-produced-by", action="store_true",
                    help="R7 отложить (долг P-171): контроль без производящей команды — замечание, а не красный")
    ap.add_argument("--doc", default=str(DOC))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    DEFER_PRODUCED_BY[0] = bool(args.defer_produced_by)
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
        bad_rho, done_rho = verify_rho_zero(cells)
        print("\n  --verify R6: контроль пересчитан прибором repair_polynomials.py")
        for line in done_rho:
            print(f"    ok   {line}")
        for line in bad_rho:
            print(f"    RED  {line}")

        bad_cmd, done_cmd = verify_produced_by(cells)
        print("\n  --verify R7: контроль ИСПОЛНЕН командой, которую назвала ячейка")
        for line in done_cmd:
            print(f"    ok   {line}")
        for line in bad_cmd:
            print(f"    RED  {line}")
        if bad_rho or bad_cmd:
            rc = 1

    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
