#!/usr/bin/env python3
"""tools/change_eval.py - P-10: журнал «до/после» для структурных изменений.

Проблема: решения P-1..P-8 принимались текстом; нельзя отличить улучшение от
вкусового решения, регресс виден поздно. Документ 1 (раздел Quality Gates) и
документ 2 (Eval-Gated Learning, стр. 5/23/24) требуют замера на отложенном
наборе и сравнения с базой.

Формат: docs/agent/CHANGE-EVAL.jsonl, одна JSON-запись на строку, только
дописывание. Обязательные поля:
    id        "P-9" / "CODE-2026-0011"
    date      YYYY-MM-DD
    base      commit, на котором снят before
    change    что именно меняется (одна фраза)
    command   команда замера (python3/bash/git/cargo/make)
    before    число/строка ДО
    after     число/строка ПОСЛЕ
    rollback  git revert <sha> или иной откат
    verdict   accepted | rejected | no-change | pending
    evidence  путь к отчёту/чеку (необязательно, но рекомендуется)

Запуск:
    python3 tools/change_eval.py --check          # схема + уникальность id
    python3 tools/change_eval.py --report         # markdown-таблица
    python3 tools/change_eval.py --append rec.json
    python3 tools/change_eval.py --init           # создать пустой журнал
    python3 tools/change_eval.py --selftest

rc=0 ок; rc=1 нарушение схемы; rc=2 ошибка входа. Файла ещё нет -> SKIP rc=0
(бутстрап: main создаёт его первым --init).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import tempfile
from pathlib import Path

DEFAULT = "docs/agent/CHANGE-EVAL.jsonl"
REQUIRED = ("id", "date", "base", "change", "command", "before", "after", "rollback", "verdict")
VERDICTS = ("accepted", "rejected", "no-change", "pending")
CMD_MARKERS = ("python3", "bash ", "git ", "cargo ", "make ", "node ")


def validate(rec: dict, where: str = "record") -> list[str]:
    errs: list[str] = []
    if not isinstance(rec, dict):
        return [f"{where}: не JSON-объект"]
    for k in REQUIRED:
        v = rec.get(k)
        if v is None or (isinstance(v, str) and not v.strip()) or v == []:
            errs.append(f"{where}: пустое поле {k!r}")
    if rec.get("verdict") not in VERDICTS:
        errs.append(f"{where}: verdict={rec.get('verdict')!r}, ожидается одно из {VERDICTS}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(rec.get("date", ""))):
        errs.append(f"{where}: date={rec.get('date')!r}, нужен YYYY-MM-DD")
    cmd = str(rec.get("command", ""))
    if cmd and not any(m in cmd for m in CMD_MARKERS):
        errs.append(f"{where}: command не содержит запускаемой команды ({', '.join(CMD_MARKERS)})")
    if rec.get("verdict") != "no-change" and str(rec.get("before")) == str(rec.get("after")):
        errs.append(f"{where}: before == after ({rec.get('before')!r}) при verdict != no-change")
    if rec.get("id") and not re.fullmatch(r"[A-Za-z0-9_.-]{3,40}", str(rec["id"])):
        errs.append(f"{where}: id={rec['id']!r} (разрешены буквы/цифры/_.-, 3..40)")
    return errs


def load(path: Path) -> list[dict]:
    recs = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            recs.append(json.loads(line))
        except json.JSONDecodeError as e:
            recs.append({"_parse_error": f"строка {n}: {e}"})
    return recs


def check(path: Path) -> int:
    if not path.exists():
        print(f"SKIP: {path} ещё нет (main создаёт: python3 tools/change_eval.py --init)")
        return 0
    recs = load(path)
    errs: list[str] = []
    ids: dict[str, int] = {}
    for i, rec in enumerate(recs, 1):
        if "_parse_error" in rec:
            errs.append(rec["_parse_error"])
            continue
        errs += validate(rec, f"строка {i}")
        rid = str(rec.get("id", ""))
        if rid in ids:
            errs.append(f"строка {i}: id {rid!r} уже был в строке {ids[rid]}")
        ids[rid] = i
    for e in errs[:20]:
        print("FAIL " + e)
    if len(errs) > 20:
        print(f"... ещё {len(errs) - 20}")
    if errs:
        print(f"CHANGE_EVAL_RED: записей {len(recs)}, ошибок {len(errs)}")
        return 1
    if not recs:
        print("CHANGE_EVAL_EMPTY: журнал пуст (ok для бутстрапа)")
        return 0
    print(f"CHANGE_EVAL_GREEN: записей {len(recs)}, id уникальны, поля полные")
    return 0


def report(path: Path) -> int:
    if not path.exists():
        print(f"SKIP: {path} ещё нет")
        return 0
    print("| id | date | change | before -> after | verdict |")
    print("|---|---|---|---|---|")
    for rec in load(path):
        if "_parse_error" in rec:
            continue
        print(f"| {rec['id']} | {rec['date']} | {rec['change']} | "
              f"{rec['before']} -> {rec['after']} | {rec['verdict']} |")
    return 0


def append(path: Path, src: Path) -> int:
    try:
        rec = json.loads(src.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {src}: {e}", file=sys.stderr)
        return 2
    errs = validate(rec)
    if errs:
        for e in errs:
            print("FAIL " + e)
        return 1
    if path.exists():
        for old in load(path):
            if old.get("id") == rec["id"]:
                print(f"FAIL: id {rec['id']!r} уже есть — журнал не переписывается; "
                      "новое изменение = новый id")
                return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"APPENDED {rec['id']} -> {path}")
    return 0


def selftest() -> int:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "j.jsonl"
        good = {"id": "P-9", "date": "2026-12-01", "base": "abc1234",
                "change": "recall в песочнице", "command": "bash run.sh recall",
                "before": "7/8", "after": "8/8", "rollback": "git revert deadbee",
                "verdict": "accepted", "evidence": "docs/agent/GATE-RECALL.md"}
        p.write_text(json.dumps(good) + "\n", encoding="utf-8")
        if check(p) != 0:
            print("selftest FAIL: корректная запись отвергнута")
            return 1
        bad = dict(good)
        bad["before"] = bad["after"]
        errs = validate(bad)
        if not any("before == after" in e for e in errs):
            print("selftest FAIL: before==after не пойман")
            return 1
        bad2 = dict(good)
        bad2["command"] = "смотрим глазами"
        if not validate(bad2):
            print("selftest FAIL: команда без запуска не поймана")
            return 1
        print("selftest OK: схема, before/after и запускаемая команда проверяются")
        return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="журнал до/после для структурных изменений")
    ap.add_argument("--path", default=DEFAULT)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--append", metavar="JSON")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    path = Path(args.path)
    if args.init:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)
        print(f"INIT {path} (append-only, одна JSON-запись на строку)")
        return 0
    if args.append:
        return append(path, Path(args.append))
    if args.report:
        return report(path)
    return check(path)


if __name__ == "__main__":
    sys.exit(main())
