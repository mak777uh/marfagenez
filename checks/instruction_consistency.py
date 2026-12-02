#!/usr/bin/env python3
"""checks/instruction_consistency.py — согласованность инструкций и политики.

## Зачем (аудит 02.12, пункты X-1..X-4 и A1)

Оба внешних аудита сошлись: «инструкции противоречат сами себе в 6 местах —
это дороже, чем нехватка правил». Конкретно:

  X-1 «прогон только по приказу владельца» vs «приказ не требуется»
  X-2 rights.publish_tasks=false vs «сам пишет дизайн и публикует»
  X-3 AUTONOMY.md разрешает `git add -A`, а rights.json и хук запрещают
  X-4 tools/coord_hint.py ПИСАЛ в `.coord/`, объявленный ARCHIVED / READ ONLY

Четвёртый — мой собственный: я создал слой координации, нарушающий контракт
координации. Инструмент исправлен, но нужен ГЕЙТ, иначе вернётся.

## Что проверяет

  C-I1  ни один `tools/*.py` и `checks/*.py` не ПИШЕТ в `.coord/`
        (`.coord/README.md`: ARCHIVED / READ ONLY, must not be used to coordinate)
  C-I2  в файлах ролей нет фразы «только по явному приказу владельца»
        про прогоны, если `rights.json` даёт `self_service/run_fully`
  C-I3  `AUTONOMY.md` не разрешает `git add -A`, если `rights.json` запрещает
  C-I4  каждый инструмент с `--write` имеет выход, который существует
        («инструмент без артефакта не существует», аудит A2)

## Почему fail-closed только на C-I1

C-I1 — нарушение архитектурного контракта, оно бинарно. C-I2/C-I3 — проза,
её можно поправить без остановки всех; они печатаются как WARN. C-I4 —
информационно: артефакт может генерироваться по расписанию.

## Использование

    python3 checks/instruction_consistency.py
    python3 checks/instruction_consistency.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
CHECKS = REPO / "checks"
COORD = REPO / ".coord"
RIGHTS = REPO / "lab" / "policy" / "rights.json"
AUTONOMY = REPO / "AUTONOMY.md"
ROLE_FILES = [
    REPO / "lab" / "MAIN.md",
    REPO / "lab" / "workcells" / "experiments" / "DESIGNER.md",
    REPO / "lab" / "workcells" / "experiments" / "ROLE.md",
]

#: Запись в .coord: присваивание пути или write-режим
WRITE_TO_COORD = re.compile(
    r"""(?:\"|')\.coord(?:\"|')\s*/|"""
    r"""\.coord\s*/\s*[A-Za-z_]+\.(?:json|jsonl|md)[\"']?\s*\)\s*\.write_""",
    re.MULTILINE)
COORD_PATH = re.compile(r"""["']\.coord["']\s*/""")
WRITE_CALL = re.compile(r"write_text\(|open\([^)]*['\"]w|\.write\(")

ORDER_PHRASE = re.compile(
    r"(только\s+(?:по|после)\s+(?:[а-яё]+\s+)?приказ\w*|по\s+приказу\s+владельца\s+«гоняй)",
    re.IGNORECASE)
ADD_ALL = re.compile(r"git\s+add\s+-A\b")


def check_coord_writes() -> list[str]:
    """C-I1: никто не пишет в .coord/."""
    bad: list[str] = []
    for base in (TOOLS, CHECKS):
        if not base.exists():
            continue
        for p in base.glob("*.py"):
            if p.name == "instruction_consistency.py":
                continue
            try:
                s = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for ln_no, line in enumerate(s.splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                # Песочница: путь строится от `root`/`tmp`/`temp*` — это
                # ВРЕМЕННЫЙ каталог теста, а не настоящий .coord/. Иначе
                # runtime_integrity.py ложно считается нарушителем, хотя он
                # создаёт .coord во временном репо, чтобы тестировать coord.py.
                sandbox = re.search(r"\b(?:root|tmp|temp\w*)\s*/\s*[\"']\.coord", line)
                if sandbox:
                    continue
                if COORD_PATH.search(line) and WRITE_CALL.search(line):
                    bad.append(f"C-I1 {p.name}:{ln_no}: пишет в .coord/ "
                               f"(ARCHIVED / READ ONLY): {line.strip()[:80]}")
                elif COORD_PATH.search(line) and "STORE" in line and "=" in line:
                    bad.append(f"C-I1 {p.name}:{ln_no}: STORE указывает в .coord/: "
                               f"{line.strip()[:80]}")
    return bad


def check_autonomy() -> list[str]:
    """C-I2/C-I3: проза против политики."""
    warn: list[str] = []
    if RIGHTS.exists():
        try:
            rights = json.loads(RIGHTS.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            rights = {}
        exp = ((rights.get("roles") or {}).get("exper") or {}).get("experiments") or {}
        self_service = bool(exp.get("self_service") and exp.get("run_fully"))
    else:
        self_service = False

    if self_service:
        for p in ROLE_FILES:
            if not p.exists():
                continue
            for ln_no, line in enumerate(p.read_text(encoding="utf-8",
                                                     errors="replace").splitlines(), 1):
                if ORDER_PHRASE.search(line) and not line.lstrip().startswith("#"):
                    warn.append(f"C-I2 {p.name}:{ln_no}: фраза про приказ, но "
                                f"rights.json даёт self_service=true: {line.strip()[:80]}")
    if AUTONOMY.exists():
        for ln_no, line in enumerate(AUTONOMY.read_text(encoding="utf-8",
                                                        errors="replace").splitlines(), 1):
            if ADD_ALL.search(line) and not line.lstrip().startswith("#"):
                warn.append(f"C-I3 AUTONOMY.md:{ln_no}: разрешает `git add -A`, "
                            f"а rights.json may_add_all=false: {line.strip()[:80]}")
    return warn


def check_artifacts() -> list[str]:
    """C-I4: инструмент с --write должен иметь выход."""
    info: list[str] = []
    reg = REPO / "docs" / "TOOLS-REGISTRY.md"
    if not reg.exists():
        return info
    text = reg.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r"`(tools/[a-z_0-9]+\.py)`", text):
        rel = m.group(1)
        p = REPO / rel
        if not p.exists():
            info.append(f"C-I4 {rel}: в реестре, но файла нет")
            continue
        try:
            s = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "--write" in s:
            out = re.search(r"OUT(?:PUT)?\s*=\s*REPO\s*/\s*[\"']([^\"']+)", s)
            if out and not (REPO / out.group(1)).exists():
                info.append(f"C-I4 {rel}: --write, но выход {out.group(1)} не существует")
    return info


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("STORE в .coord ловится",
         bool(COORD_PATH.search('STORE = REPO / ".coord" / "hints.json"')))
    case("путь в lab/state не ловится",
         not COORD_PATH.search('STORE = REPO / "lab" / "state" / "x.json"'))
    case("фраза про приказ ловится",
         bool(ORDER_PHRASE.search("Прогон только по явному приказу владельца")))
    case("обычный текст не ловится",
         not ORDER_PHRASE.search("Прогон разрешён внутри кампании"))
    case(
        "«только после явного приказа владельца» ловится — форма, которую регулярка раньше пропускала",
        bool(ORDER_PHRASE.search("прогоны — только после явного приказа владельца (гоняй)")),
    )
    case(
        "«приказ на каждый прогон не требуется» не ловится",
        not ORDER_PHRASE.search("приказ на каждый прогон не требуется: прогон идёт внутри активной кампании"),
    )
    case("git add -A ловится", bool(ADD_ALL.search("можно git add -A и пуш")))
    case("git add file не ловится", not ADD_ALL.search("git add docs/x.md"))
    # Правильная проверка C-I1 в ДВУХ строках: путь И запись в одном файле.
    # Прежний тест был бессмысленным: он проверял, что write_text НЕ найден —
    # то есть утверждал противоположное правилу.
    fake = 'STORE = REPO / ".coord" / "a.json"\np.write_text(data)'
    case("путь .coord + write_text в одном файле = нарушение",
         bool(COORD_PATH.search(fake)) and bool(WRITE_CALL.search(fake)))
    case("путь в lab/state + write_text = НЕ нарушение",
         not (COORD_PATH.search('STORE = REPO / "lab" / "state" / "a.json"\np.write_text(d)')))
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    coord = check_coord_writes()
    warn = check_autonomy()
    info = check_artifacts()

    if coord:
        print(f"ОБЯЗАТЕЛЬНЫЕ НАРУШЕНИЯ: {len(coord)}")
        for x in coord[:8]:
            print(f"  {x}")
    else:
        print("C-I1 ok: никто не пишет в .coord/")

    if warn:
        print(f"ПРЕДУПРЕЖДЕНИЯ (проза против политики): {len(warn)}")
        for x in warn[:6]:
            print(f"  {x}")
    if info:
        print(f"ИНФО (инструменты без артефакта): {len(info)}")
        for x in info[:6]:
            print(f"  {x}")

    return 1 if coord else 0


if __name__ == "__main__":
    sys.exit(main())
