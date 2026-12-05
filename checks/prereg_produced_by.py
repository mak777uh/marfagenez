#!/usr/bin/env python3
"""checks/prereg_produced_by.py — контроль предрегистрации обязан быть ПРОИЗВЕДЁН командой.

Зачем (P-171)
=============
Ячейка `D3` в `docs/REVISION-DQ9-prereg.md` объявляла контроль `t_cross = 1283`. Прогон
`EXP-2026-4123` дал `t_cross = 10` в обеих руках, а `1283` в дереве принадлежит другому прибору
(время жизни точки в `core/tests/sustainability.rs`). То есть зарегистрированное число не
производил НИ ОДИН прибор: оно было числом в тексте, и ячейка не могла ни подтвердиться, ни
провалиться по существу.

Этот прибор задаёт один вопрос по каждой ячейке — и отвечает на него исполнением, а не чтением:

    у контроля есть команда?   -> исполнить её (таймаут 120 с)
    команда напечатала число?  -> сравнить с объявленным ТОЧНО (Fraction, без допусков)
    нет команды                -> КРАСНОЕ: «команды нет, значение невоспроизводимо» (fail-closed)

Правило простое: «не воспроизводится» значит «не зарегистрировано». Число, которое не производит
никакая команда, — это не контроль, а утверждение о памяти автора.

Три исхода по ячейке (и ни одного молчаливого)
==============================================
| что видит прибор | строка отчёта |
|---|---|
| команда даёт объявленное число | `D1  OK   ... = 77/60 — произведено: python3 checks/...` |
| числа у контроля нет вовсе | `D1  RED  у контроля нет числа — сравнивать не с чем` |
| числа нет в команде, но есть у ячейки | `D3  RED  ... = 1283 — команды нет, значение невоспроизводимо` |
| команда упала (rc != 0) | `D4  RED  ... — команда упала (rc=1): <команда> — <последняя строка stderr>` |
| команда не напечатала чисел | `RED  команда не напечатала ни одного числа` |
| команда напечатала БОЛЬШЕ одного числа | `RED  напечатала 8 чисел (...), а какое из них контроль — не объявлено` |
| команда даёт другое число | `RED  команда даёт 10, а предрегистрация объявляет 1283` |
| команда не уложилась в таймаут | `RED  команда не уложилась в 120 с` |

Почему «больше одного числа» — красное, а не «возьмём последнее»
---------------------------------------------------------------
Ровно на этом ловятся ложные зелёные. Отчёт `checks/repair_polynomials.py` печатает много чисел,
и в его выводе встречается и заявленное значение, и соседние; «последнее число» или «любое
совпавшее» дают вердикт, зависящий от формата печати. Поэтому команда контроля обязана печатать
ОДНО число (для матричного семейства для этого добавлен `--value`), а иначе прибор честно
отказывается: какое из чисел контроль — не объявлено.

Режимы и код возврата (ослабление названо вслух)
================================================
    python3 checks/prereg_produced_by.py            # отчёт: rc=0, но каждая красная ячейка названа,
                                                    # и печатается строка INFO о том, что вердикт
                                                    # не блокирующий (так прибор не роняет preflight,
                                                    # пока предрегистрация не назовёт команды)
    python3 checks/prereg_produced_by.py --strict   # fail-closed: любая красная ячейка -> rc=1
    python3 checks/prereg_produced_by.py --doc FILE # другая предрегистрация
    python3 checks/prereg_produced_by.py --json     # машинный вывод (по ячейке)
    python3 checks/prereg_produced_by.py --selftest # пробы на /tmp-фикстурах, обе стороны

Ослабление именно такое и только такое: по умолчанию rc=0 (иначе прибор сразу уронил бы
preflight на живой предрегистрации, где ни у одной ячейки команды ещё нет), при этом красные
ячейки печатаются поимённо, а факт неблокирующего вердикта назван строкой `INFO`. Запись об этом
долге — в `docs/PROBLEMS.md`, `P-171`; блокирующий режим включается флагом `--strict`, когда
предрегистрация команды назовёт.

Сеть: прибор её не использует. Команды запускаются с очищенными прокси-переменными; полной
изоляции сети у прибора нет, и это названо здесь, а не подразумевается.

Чего прибор НЕ делает
=====================
* не судит ЯЧЕЙКУ (число в предсказании, контроль, условие провала) — это `checks/prereg_cells.py`;
* не требует, чтобы команда называла файл дерева: этот вопрос держит правило `R7` в
  `checks/prereg_cells.py`. Здесь, если команда ни на один файл дерева не ссылается, печатается
  `NOTE` (названо, но не вердикт): у прибора один вопрос — воспроизводится ли число;
* не правит предрегистрацию и ничего в ней не дописывает.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "REVISION-DQ9-prereg.md"
TIMEOUT = 120
NO_PRODUCER = "команды нет, значение невоспроизводимо"

JSON_BLOCK_RE = re.compile(r"```json\n(.*?)```", re.DOTALL)
NUMBER_RE = re.compile(r"[-+]?\d+(?:[.,]\d+)?(?:/\d+)?")
TREE_RE = re.compile(r"((?:checks|tools|core|laws|results|lab)/[\w./-]+\.(?:py|rs|lean|json|csv|sh))")


# --------------------------------------------------------------------------- числа и окружение

def numbers_in(text: str) -> list:
    """Все числа/дроби, которые реально парсятся. Точные дроби, а не float."""
    out = []
    for match in NUMBER_RE.finditer(text or ""):
        token = match.group(0)
        for normalise in (lambda s: s, lambda s: s.replace(",", ".")):
            try:
                out.append(Fraction(normalise(token)))
                break
            except (ValueError, ZeroDivisionError):
                continue
    return out


def clean_env() -> dict:
    """Окружение без прокси: прибор не использует сеть, и команда контроля тоже не должна."""
    env = {k: v for k, v in os.environ.items()
           if not k.lower().endswith("_proxy") and k.lower() not in
           ("http_proxy", "https_proxy", "all_proxy", "no_proxy")}
    env["PYTHONHASHSEED"] = "0"
    return env


def fmt(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value} (≈{float(value):.6f})"


# --------------------------------------------------------------------------- вердикт по ячейке

def decide(cell: dict, root: pathlib.Path, timeout: int = TIMEOUT) -> dict:
    """Один вопрос: производит ли объявленное число команда, которую назвала ячейка."""
    cid = str(cell.get("id") or "?")
    control = cell.get("control") or {}
    quantity = str(control.get("quantity") or "").strip()
    declared_raw = control.get("value")
    command = str(control.get("produced_by") or "").strip()
    row = {"id": cid, "quantity": quantity, "declared": declared_raw,
           "command": command, "status": "RED", "reason": "", "note": ""}

    if declared_raw is None or not numbers_in(str(declared_raw)):
        row["reason"] = "у контроля нет числа — сравнивать не с чем"
        return row

    produced = numbers_in(str(declared_raw))
    if len(produced) > 1:
        row["reason"] = (f"у контроля {len(produced)} чисел ({', '.join(fmt(n) for n in produced[:6])})"
                         f" — какое из них контроль, не объявлено")
        return row
    declared = produced[0]
    row["declared_fraction"] = str(declared)

    if not command:
        row["reason"] = f"{quantity or 'контроль'} = {declared_raw} — {NO_PRODUCER} (fail-closed)"
        return row

    if not TREE_RE.search(command):
        row["note"] = "команда не называет файл дерева (этот вопрос держит R7 в prereg_cells)"
    try:
        proc = subprocess.run(command, shell=True, cwd=str(root), capture_output=True, text=True,
                              timeout=timeout, env=clean_env())
    except subprocess.TimeoutExpired:
        row["reason"] = f"команда не уложилась в {timeout} с: {command}"
        return row
    except OSError as exc:
        row["reason"] = f"команда не исполняется: {command} — {exc}"
        return row

    if proc.returncode != 0:
        tail = ((proc.stderr or "").strip() or (proc.stdout or "").strip()).splitlines()
        row["reason"] = (f"команда упала (rc={proc.returncode}): {command} — "
                         f"{tail[-1][:160] if tail else 'вывода нет'}")
        return row

    got = numbers_in(proc.stdout)
    if not got:
        row["reason"] = f"команда не напечатала ни одного числа: {command}"
        return row
    if len(got) > 1:
        row["reason"] = (f"команда напечатала {len(got)} чисел "
                         f"({', '.join(fmt(n) for n in got[:6])}), а какое из них контроль — "
                         f"не объявлено: {command}")
        return row
    if got[0] != declared:
        row["reason"] = (f"команда даёт {fmt(got[0])}, а предрегистрация объявляет {declared_raw}"
                         f" — {command}")
        return row

    row["status"] = "OK"
    row["reason"] = f"{quantity or 'контроль'} = {declared_raw} — произведено: {command}"
    return row


# --------------------------------------------------------------------------- чтение предрегистрации

def parse_doc(path: pathlib.Path) -> tuple:
    """-> (cells, error). Читает машинную часть ```` ```json ... ``` ````."""
    if not path.is_file():
        return [], f"предрегистрации нет: {path}"
    text = path.read_text(encoding="utf-8")
    block = JSON_BLOCK_RE.search(text)
    if not block:
        return [], f"в {path.name} нет машинной части (блок ```json): проверять нечего"
    try:
        machine = json.loads(block.group(1))
    except json.JSONDecodeError as exc:
        return [], f"машинная часть {path.name} не разбирается: {exc}"
    cells = machine.get("cells") if isinstance(machine, dict) else None
    if not isinstance(cells, list) or not cells:
        return [], f"в машинной части {path.name} нет ячеек"
    return cells, ""


# --------------------------------------------------------------------------- отчёт

def report(root: pathlib.Path, doc_path: pathlib.Path, strict: bool, as_json: bool,
           timeout: int = TIMEOUT) -> int:
    cells, err = parse_doc(doc_path)
    if err:
        print(f"PREREG_PRODUCED_BY_RED: {err}")
        return 1
    rows = [decide(cell, root, timeout) for cell in cells]
    ok = [r for r in rows if r["status"] == "OK"]
    red = [r for r in rows if r["status"] != "OK"]

    if as_json:
        print(json.dumps({"doc": doc_path.name, "cells": rows, "ok": len(ok), "red": len(red),
                          "strict": strict, "rc": 1 if (strict and red) else 0},
                         ensure_ascii=False, indent=2))
        return 1 if (strict and red) else 0

    print("=== prereg_produced_by: контроль обязан быть произведён командой (P-171) ===")
    print(f"  предрегистрация: {doc_path}")
    print(f"  ячеек: {len(rows)}   таймаут команды: {TIMEOUT} с   сеть не используется")
    print("")
    for row in rows:
        mark = "OK  " if row["status"] == "OK" else "RED "
        print(f"  {row['id']:<6} {mark} {row['reason']}")
        if row["note"]:
            print(f"         NOTE {row['note']}")
    print("")
    print(f"  воспроизводимо командой: {len(ok)} из {len(rows)}")
    for row in red:
        if not row["command"]:
            print(f"    без команды: {row['id']} ({row['quantity'] or '?'})")
    if red and not strict:
        print(f"  INFO: вердикт НЕ блокирующий (rc=0): красных ячеек {len(red)} из {len(rows)}; "
              f"fail-closed включается флагом --strict, когда предрегистрация назовёт команды. "
              f"Долг записан в docs/PROBLEMS.md (P-171).")
        print("PREREG_PRODUCED_BY_REPORT: красных "
              f"{len(red)}, зелёных {len(ok)} — ослабление названо вслух, порог не снят")
        return 0
    if red:
        print(f"PREREG_PRODUCED_BY_RED: красных {len(red)} из {len(rows)} (--strict)")
        return 1
    print("PREREG_PRODUCED_BY_OK: у каждой ячейки контроль произведён названной командой и совпал")
    return 0


# --------------------------------------------------------------------------- selftest

def _doc(cells: list) -> str:
    return ("# проба\n\n```json\n"
            + json.dumps({"schema": "prereg-cells/v1", "cells": cells}, ensure_ascii=False)
            + "\n```\n")


def _cell(cid: str, value, produced_by=None, quantity: str = "t_cross") -> dict:
    control = {"quantity": quantity, "why": "проба"}
    if value is not None:
        control["value"] = value
    if produced_by is not None:
        control["produced_by"] = produced_by
    return {"id": cid, "prediction": {"values": ["1"], "text": "ровно 1"}, "control": control,
            "failure": {"operator": "≠", "value": "1"}, "measurement": {"command": "python3"}}


def selftest() -> int:
    ok = bad = 0
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="prereg_produced_by_"))

    def check(name: str, condition: bool, detail="") -> None:
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  проба ok — {name}")
        else:
            bad += 1
            print(f"  ПРОВАЛ — {name}" + (f"\n         {detail}" if detail else ""))

    def run_doc(cells: list, name: str = "prereg.md", strict: bool = False, timeout: int = TIMEOUT):
        """-> (строки вердиктов, rc, вывод отчёта). Отчёт перехвачен: проба печатает одну строку."""
        path = tmp / name
        path.write_text(_doc(cells), encoding="utf-8")
        rows = [decide(cell, tmp, timeout) for cell in cells]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = report(tmp, path, strict, False, timeout=timeout)
        return rows, rc, buf.getvalue()

    # производители-фикстуры
    good = tmp / "producer_ok.py"
    good.write_text("print(3)\n", encoding="utf-8")
    other = tmp / "producer_other.py"
    other.write_text("print(4)\n", encoding="utf-8")
    failing = tmp / "producer_fail.py"
    failing.write_text("import sys\nsys.stderr.write('данных нет\\n')\nsys.exit(3)\n", encoding="utf-8")
    many = tmp / "producer_many.py"
    many.write_text("print('3 4 5')\n", encoding="utf-8")
    silent = tmp / "producer_silent.py"
    silent.write_text("print('ни одного числа')\n", encoding="utf-8")
    slow = tmp / "producer_slow.py"
    slow.write_text("import time\ntime.sleep(5)\nprint(3)\n", encoding="utf-8")
    cmd_good = f"python3 {good}"
    cmd_other = f"python3 {other}"

    # (1) нет команды -> RED по имени, с формулировкой долга
    rows, rc, text = run_doc([_cell("D3", "1283")])
    check("(1) ячейка с числом и без produced_by — RED по имени (fail-closed)",
          rows[0]["status"] == "RED" and NO_PRODUCER in rows[0]["reason"], rows[0])
    check("(1) живой дефект D3 назван той же формулировкой, что просил наряд",
          "команды нет, значение невоспроизводимо" in rows[0]["reason"], rows[0]["reason"])

    # (2) команда даёт другое число -> RED с ОБОИМИ числами
    rows, rc, text = run_doc([_cell("D4", "1283", cmd_other)])
    check("(2) команда даёт другое число — RED с обоими числами",
          rows[0]["status"] == "RED" and "даёт 4" in rows[0]["reason"]
          and "объявляет 1283" in rows[0]["reason"], rows[0]["reason"])

    # (3) команда даёт объявленное -> OK
    rows, rc, text = run_doc([_cell("D5", "3", cmd_good)], strict=True)
    check("(3) команда даёт объявленное число — OK, документ зелёный",
          rows[0]["status"] == "OK" and rc == 0, (rows[0], rc))

    # (4) команда падает -> RED с rc и последней строкой
    rows, _, text = run_doc([_cell("D6", "3", f"python3 {failing}")])
    check("(4) команда падает — RED с названием и rc",
          rows[0]["status"] == "RED" and "упала (rc=3)" in rows[0]["reason"]
          and "данных нет" in rows[0]["reason"], rows[0]["reason"])

    # (5) команда печатает несколько чисел -> RED (какое из них контроль)
    rows, _, text = run_doc([_cell("D7", "3", f"python3 {many}")])
    check("(5) несколько чисел в выводе — RED, а не «возьмём одно из них»",
          rows[0]["status"] == "RED" and "напечатала 3 чисел" in rows[0]["reason"],
          rows[0]["reason"])

    # (6) команда не печатает чисел -> RED
    rows, _, text = run_doc([_cell("D8", "3", f"python3 {silent}")])
    check("(6) команда без чисел — RED", rows[0]["status"] == "RED"
          and "не напечатала ни одного числа" in rows[0]["reason"], rows[0]["reason"])

    # (7) таймаут
    rows, _, text = run_doc([_cell("D9", "3", f"python3 {slow}")], timeout=1)
    check("(7) команда не уложилась в таймаут — RED", rows[0]["status"] == "RED"
          and "не уложилась в 1 с" in rows[0]["reason"], rows[0]["reason"])

    # (8) у контроля нет числа
    rows, _, text = run_doc([_cell("D10", None, cmd_good)])
    check("(8) у контроля нет числа — RED", rows[0]["status"] == "RED"
          and "нет числа" in rows[0]["reason"], rows[0]["reason"])

    # (9) режимы: по умолчанию rc=0 с INFO, --strict rc=1
    path = tmp / "prereg_modes.md"
    path.write_text(_doc([_cell("D3", "1283"), _cell("D5", "3", cmd_good)]), encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_default = report(tmp, path, False, False)
        rc_strict = report(tmp, path, True, False)
    text_modes = buf.getvalue()
    check("(9) по умолчанию вердикт неблокирующий (rc=0) и это названо INFO, --strict блокирует",
          rc_default == 0 and rc_strict == 1 and "INFO:" in text_modes
          and "PREREG_PRODUCED_BY_RED" in text_modes,
          f"default={rc_default}, strict={rc_strict}")

    # (10) битая/отсутствующая машинная часть -> RED
    broken = tmp / "broken.md"
    broken.write_text("# нет машинной части\n", encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_broken = report(tmp, broken, False, False)
    check("(10) предрегистрация без машинной части — RED", rc_broken == 1, f"rc={rc_broken}")
    badjson = tmp / "badjson.md"
    badjson.write_text("```json\n{не json}\n```\n", encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        rc_badjson = report(tmp, badjson, False, False)
    check("(10б) битый JSON — RED", rc_badjson == 1, f"rc={rc_badjson}")

    # (11) NOTE о файле дерева не мешает вердикту
    rows, _, text = run_doc([_cell("D11", "3", cmd_good)])
    check("(11) команда без файла дерева — NOTE, но вердикт OK (вопрос дерева держит R7)",
          rows[0]["status"] == "OK" and rows[0]["note"], rows[0])

    frac = tmp / "producer_frac.py"
    frac.write_text("print('77/60')\n", encoding="utf-8")
    rows, rc, _ = run_doc([_cell("D12", "77/60", f"python3 {frac}")], strict=True)
    check("(12) точная дробь сравнивается как Fraction (77/60), а не как float",
          rows[0]["status"] == "OK" and rc == 0, (rows[0], rc))

    print(f"\n  SELFTEST: {ok} ok, {bad} bad ({ok + bad} случаев)")
    return 0 if bad == 0 else 1


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(
        description="контроль предрегистрации обязан быть произведён командой (P-171)",
        epilog="по умолчанию вердикт неблокирующий (rc=0) и это названо строкой INFO; "
               "--strict включает fail-closed")
    ap.add_argument("--selftest", action="store_true", help="пробы на /tmp-фикстурах")
    ap.add_argument("--doc", default=str(DOC), help="предрегистрация (по умолчанию %s)" % DOC.name)
    ap.add_argument("--root", default=None, help="корень дерева (по умолчанию корень репозитория)")
    ap.add_argument("--strict", action="store_true", help="fail-closed: любая красная ячейка -> rc=1")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    ap.add_argument("--timeout", type=int, default=TIMEOUT, help="таймаут команды, секунды")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    root = pathlib.Path(args.root).resolve() if args.root else ROOT
    return report(root, pathlib.Path(args.doc), args.strict, args.json, timeout=args.timeout)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
