#!/usr/bin/env python3
"""checks/proposals_applied.py — не осталось ли ПРЕДЛОЖЕНИЙ в статусе «не применено».

## Зачем (инцидент 02.12, дважды за заход)

Владелец трижды спросил «всё доделал?», и дважды проверка нашла пропуск:

1. `docs/agent/PROPOSED-LINKS-F001-F004.json` имел `"status": "pending_commit"`,
   хотя все 12 связей уже были внесены в реестр. Файл ВВОДИЛ В ЗАБЛУЖДЕНИЕ:
   читающий думает «работа не сделана», а она сделана.
2. `F-019` не был помечен как импорт: запись в источнике исправлена, но связь
   в реестре отсутствовала.

Оба — ОДИН класс: **предложение сделано, статус не обновлён**. Глазами это
ищется долго, машиной — за секунду.

## Что проверяет

M-PA1  файл `*PROPOSED*.json` со `status`, отличным от ФиНАЛЬНЫХ значений
       (`applied`, `rejected`, `withdrawn`), но у которого ВСЕ записи уже
       присутствуют в целевом реестре -> статус устарел, это ДЕФЕКТ
M-PA2  файл `*PROPOSED*.json` со `status: applied`, но записи НЕ в реестре ->
       ЛОЖНЫЙ статус, это дефект хуже
M-PA3  запись `apply_after_commit` существует, а шаги не видны
       (файлы не в git) -> план не выполнен

## Почему это чекер, а не скрипт

Класс повторится: формализатор оставил план, следующий агент оставит свой.
Проверка должна стоять в гейте, а не быть разовым усилием.

## Использование

    python3 checks/proposals_applied.py
    python3 checks/proposals_applied.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent

#: Статусы, означающие «работа завершена» (успешно или осознанно нет).
FINAL = {"applied", "rejected", "withdrawn", "accepted", "done"}

#: Где искать предложения. Только известные каталоги, чтобы не сканировать всё.
SEARCH = ("docs/agent", "docs", "lab")

#: Куда обычно применяются записи.
DEFAULT_TARGET = REPO / "lab" / "lean-formula-links.json"


def _tracked(path: pathlib.Path) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(REPO), capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _load_target(target: pathlib.Path) -> set[tuple[str, str]] | None:
    if not target.exists():
        return None
    try:
        d = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    out: set[tuple[str, str]] = set()
    for l in d.get("links", []):
        out.add((l.get("formula_id", ""), l.get("declaration", "")))
    return out


def find_proposals() -> list[pathlib.Path]:
    seen: set[pathlib.Path] = set()
    for rel in SEARCH:
        d = REPO / rel
        if not d.exists():
            continue
        for p in d.glob("*PROPOSED*.json"):
            seen.add(p)
    return sorted(seen)


def check(proposals: list[pathlib.Path], target: pathlib.Path) -> list[str]:
    bad: list[str] = []
    have = _load_target(target)
    if have is None:
        return [f"целевой реестр не читается: {target}"]

    for p in proposals:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            bad.append(f"M-PA0 {p.name}: JSON не читается ({e})")
            continue

        status = str(d.get("status", "")).strip().lower()
        recs = d.get("records") or d.get("links") or d.get("proposed") or []
        keys: set[tuple[str, str]] = set()
        for r in recs:
            if isinstance(r, dict):
                keys.add((r.get("formula_id", ""), r.get("declaration", "")))

        present = keys & have if keys else set()
        all_present = bool(keys) and present == keys

        # M-PA1: статус не финальный, но всё уже применено
        if status not in FINAL and all_present:
            bad.append(
                f"M-PA1 {p.name}: status={status!r}, но ВСЕ {len(keys)} записей уже "
                f"в {target.name} — статус устарел, файл вводит в заблуждение")

        # M-PA2: статус applied, но записи НЕ применены
        if status == "applied" and keys and not all_present:
            miss = sorted(keys - have)
            bad.append(
                f"M-PA2 {p.name}: status='applied', но {len(miss)} записей НЕ в "
                f"{target.name}: {miss[:3]} — ложный статус")

        # M-PA3: план apply_after_commit, а шаги не выполнены
        steps = d.get("apply_after_commit") or []
        if steps and status not in FINAL:
            for s in steps:
                if isinstance(s, str) and s.startswith("git add "):
                    for f in s.split()[2:]:
                        fp = REPO / f
                        if fp.suffix == ".lean" and not _tracked(fp):
                            bad.append(f"M-PA3 {p.name}: план требует git add {f}, файл НЕ в git")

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

    import tempfile
    with tempfile.TemporaryDirectory(prefix="pa-sel-") as tmp:
        root = pathlib.Path(tmp)
        tgt = root / "links.json"
        tgt.write_text(json.dumps({"links": [
            {"formula_id": "F-1", "declaration": "Medium.a"},
            {"formula_id": "F-1", "declaration": "Medium.b"},
        ]}), encoding="utf-8")

        # 1. pending, но всё применено -> M-PA1
        p1 = root / "X-PROPOSED-1.json"
        p1.write_text(json.dumps({"status": "pending_commit", "records": [
            {"formula_id": "F-1", "declaration": "Medium.a"},
        ]}), encoding="utf-8")
        case("M-PA1: pending при применённом ловится",
             any("M-PA1" in e for e in check([p1], tgt)))

        # 2. applied, но не применено -> M-PA2
        p2 = root / "X-PROPOSED-2.json"
        p2.write_text(json.dumps({"status": "applied", "records": [
            {"formula_id": "F-9", "declaration": "Medium.zzz"},
        ]}), encoding="utf-8")
        case("M-PA2: applied при неприменённом ловится",
             any("M-PA2" in e for e in check([p2], tgt)))

        # 3. applied и применено -> чисто
        p3 = root / "X-PROPOSED-3.json"
        p3.write_text(json.dumps({"status": "applied", "records": [
            {"formula_id": "F-1", "declaration": "Medium.a"},
        ]}), encoding="utf-8")
        case("applied + применено -> чисто", check([p3], tgt) == [])

        # 4. pending и не применено -> чисто (работа ещё идёт, это норма)
        p4 = root / "X-PROPOSED-4.json"
        p4.write_text(json.dumps({"status": "pending_commit", "records": [
            {"formula_id": "F-7", "declaration": "Medium.new"},
        ]}), encoding="utf-8")
        case("pending + не применено -> чисто (работа идёт)", check([p4], tgt) == [])

        # 5. битый JSON ловится
        p5 = root / "X-PROPOSED-5.json"
        p5.write_text("{не json", encoding="utf-8")
        case("битый JSON ловится", any("M-PA0" in e for e in check([p5], tgt)))

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    props = find_proposals()
    if not props:
        print("предложений не найдено — проверять нечего")
        return 0

    bad = check(props, DEFAULT_TARGET)
    if not bad:
        print(f"предложений: {len(props)}; все статусы согласованы с реестром")
        return 0

    print(f"ПРЕДЛОЖЕНИЯ: {len(bad)} проблем")
    for b in bad[:10]:
        print(f"  {b}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
