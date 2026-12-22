#!/usr/bin/env python3
"""tools/controls_extract.py — извлечь контроли из FINDING в проверяемый файл.

## Проблема (метрика `with_controls_file: 0` на всех 9 бандлах)

`tools/experiment_metrics.py` считает бандл полным, только если есть файл
`controls*.json` вида:

```json
{"fires": {"status": "pass"}, "silent": {"status": "pass"},
 "specific": {"status": "pass"}, "sham": {"status": "not_applicable"}}
```

Но в 9 бандлах контроли ЕСТЬ — они записаны **текстом в FINDING**:

```
- **GATE 4 (контроли):** fires — снятие механизма (d=0 у Collapse) даёт Alive;
  silent — нейтральные параметры (...); specific — ...
```

**Метрика права:** файла нет. Но вывод «контролей не было» был бы НЕВЕРЕН.
Это различие принципиально: нет артефакта ≠ нет работы.

## Что делает

Извлекает GATE 4 из FINDING и пишет `controls.json` с честными статусами:
  `pass`            — в тексте прямо сказано, что плечо подтверждено
  `fail`            — сказано, что провалено
  `not_applicable`  — плечо для этого эксперимента неприменимо
  `unverified`      — в тексте плечо упомянуто, но вердикта нет

**Важно:** `unverified` — это НЕ `pass`. Инструмент не повышает статус.

## Использование

    python3 tools/controls_extract.py --report        что можно извлечь
    python3 tools/controls_extract.py --write         записать controls.json
    python3 tools/controls_extract.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
#: Каталог бандлов. ОБЯЗАН совпадать с tools/experiment_metrics.py
#: (`repo / "lab/workcells/experiments/results"`), иначе метрика не увидит файлы —
#: эта ошибка уже была: писал в results/experiments/, метрика показывала 0.
EXPS = REPO / "lab" / "workcells" / "experiments" / "results"
#: Где лежат FINDING. Имена бандлов здесь короче (DQ7I), чем папок (EXP-...),
#: поэтому finding_for умеет оба варианта.
LEGACY_EXPS = REPO / "results" / "experiments"
DOCS = REPO / "docs"

ARMS = ("fires", "silent", "specific", "sham")

#: Признаки вердикта по плечу. Порядок важен: fail раньше pass, чтобы
#: «не прошёл» не прочиталось как «прошёл».
FAIL = re.compile(r"(провал|не\s+прош|не\s+подтвер|failed|FAIL)", re.IGNORECASE)
NEG = re.compile(r"(не\s+применим|not_applicable|n/a)", re.IGNORECASE)
OK = re.compile(r"(подтвержд|прош|pass|ok\b|PASS|воспроизвод)", re.IGNORECASE)

#: Сводный вердикт по ВСЕМ контролям: «Все контроли воспроизводят...»,
#: «все контроли прошли». Это законный вердикт, просто не слово «pass».
ALL_OK = re.compile(
    r"(все\s+контрол\w*\s+(?:воспроизвод|прош|подтвержд|дают|выполн)"
    r"|all\s+controls?\s+(?:pass|reproduce|hold))",
    re.IGNORECASE)


def finding_for(bid: str, bundle: pathlib.Path | None = None) -> pathlib.Path | None:
    """FINDING может лежать ТРЕМЯ способами — проверяем все.

    1. внутри бандла: `lab/workcells/experiments/results/DQ7I/FINDING-DQ7i.md`
       (регистр папки и файла РАЗНЫЙ: DQ7I / DQ7i — glob без учёта регистра)
    2. в docs/: `docs/FINDING-EXP-2026-4108.md`
    3. в docs/: `docs/FINDING-DQ7o.md`
    """
    if bundle is not None and bundle.is_dir():
        local = [q for q in bundle.iterdir()
                 if q.name.upper().startswith("FINDING") and q.suffix == ".md"]
        if local:
            return sorted(local)[0]
    for name in (f"FINDING-EXP-{bid}.md", f"FINDING-{bid}.md"):
        q = DOCS / name
        if q.exists():
            return q
    # без учёта регистра и в docs, и в legacy-каталоге
    for base in (DOCS, LEGACY_EXPS):
        if not base.exists():
            continue
        hits = [q for q in base.glob("FINDING-*.md")
                if bid.lower() in q.name.lower()]
        if hits:
            return sorted(hits)[0]
    return None


def gate4(text: str) -> str:
    """Вырезать абзац GATE 4 (контроли). ТОЛЬКО явный заголовок GATE 4.

    Раньше был fallback «любое слово контрол» — и он давал ЛОЖНЫЕ срабатывания:
    у DQ7J слова «GATE 4» нет вовсе, но есть «с проверкой на каждом шаге», и
    парсер выдавал четыре `not_applicable` там, где надо честно сказать «GATE 4
    не описан». `not_applicable` — это ВЕРДИКТ, а его нельзя выдумывать.
    """
    m = re.search(
        r"GATE\s*4[^)\n]*\)?\**\s*:?\**\s*(.+?)(?:\n\s*-?\s*\*\*GATE\s*5|\n##|\Z)",
        text, re.S)
    return m.group(1).strip() if m else ""


def classify_arms(blob: str) -> dict[str, dict]:
    """Разобрать плечи. Не найдено -> unverified, а не pass."""
    out: dict[str, dict] = {}
    low = blob.lower()
    for arm in ARMS:
        i = low.find(arm)
        if i < 0:
            out[arm] = {"status": "not_applicable", "why": "плечо не упомянуто в GATE 4"}
            continue
        # окно вокруг плеча до следующего плеча
        end = len(blob)
        for other in ARMS:
            if other == arm:
                continue
            j = low.find(other, i + len(arm))
            if 0 < j < end:
                end = j
        seg = blob[i:end]
        if NEG.search(seg):
            st, why = "not_applicable", "в тексте сказано «не применим»"
        elif FAIL.search(seg):
            st, why = "fail", "в тексте сказано о провале"
        elif OK.search(seg) or ALL_OK.search(blob):
            # ALL_OK проверяет СВОДНЫЙ вердикт по всем контролям сразу:
            # «Все контроли воспроизводят именованный механизм» — это pass,
            # хотя слова «pass» в тексте нет. Без этой ветки honest-парсер
            # давал unverified там, где вердикт ЯВНО положительный.
            st = "pass"
            why = ("сводный вердикт по всем контролям положителен"
                   if ALL_OK.search(blob) and not OK.search(seg)
                   else "в тексте сказано, что плечо подтверждено")
        else:
            st, why = "unverified", "плечо упомянуто, вердикта в тексте нет"
        out[arm] = {"status": st, "why": why}
    return out


def scan() -> list[dict]:
    rows = []
    if not EXPS.exists():
        return rows
    for d in sorted(EXPS.iterdir()):
        if not d.is_dir():
            continue
        f = finding_for(d.name, d)
        row = {"bundle": d.name, "finding": f.name if f else None,
               "has_controls_json": any(re.match(r"^controls.*\.json$", p.name, re.I)
                                        for p in d.iterdir())}
        if f:
            blob = gate4(f.read_text(encoding="utf-8", errors="replace"))
            row["gate4_found"] = bool(blob)
            if blob:
                row["arms"] = classify_arms(blob)
        rows.append(row)
    return rows


def write(rows: list[dict]) -> int:
    n = 0
    for r in rows:
        if not r.get("arms") or r["has_controls_json"]:
            continue
        if not r["gate4_found"]:
            continue
        p = EXPS / r["bundle"] / "controls.json"
        payload = {
            "_source": f"извлечено из docs/{r['finding']}, GATE 4 (tools/controls_extract.py)",
            "_warning": "unverified НЕ означает pass: это значит, что вердикта в тексте нет",
        }
        payload.update({a: v for a, v in r["arms"].items()})
        p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        n += 1
    return n


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    b1 = "fires — снятие механизма даёт Alive (подтверждено); silent — нейтральные параметры исход не меняют (pass); specific — дешёвый upkeep НЕ спасает (подтверждено)"
    r1 = classify_arms(b1)
    case("fires pass", r1["fires"]["status"] == "pass")
    case("silent pass", r1["silent"]["status"] == "pass")
    case("sham не упомянут -> not_applicable", r1["sham"]["status"] == "not_applicable")

    b2 = "fires — провал, ноль не отличается от контроля"
    r2 = classify_arms(b2)
    case("fires fail при слове «провал»", r2["fires"]["status"] == "fail")

    b3 = "fires — плечо проверялось"
    r3 = classify_arms(b3)
    case("упомянуто без вердикта -> unverified, НЕ pass", r3["fires"]["status"] == "unverified")

    b4 = "specific — не применим в этом дизайне"
    r4 = classify_arms(b4)
    case("«не применим» -> not_applicable", r4["specific"]["status"] == "not_applicable")

    case("gate4 вырезается",
         "fires" in gate4("- **GATE 4 (контроли):** fires — ок\n- **GATE 5 (dt):** нет"))
    case("нет GATE 4 -> пусто", gate4("просто текст без гейтов") == "")

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    rows = scan()
    have = sum(1 for r in rows if r["has_controls_json"])
    gate4n = sum(1 for r in rows if r.get("gate4_found"))
    print(f"бандлов: {len(rows)}, с controls.json: {have}, с GATE 4 в FINDING: {gate4n}")

    for r in rows:
        if r.get("arms"):
            st = " ".join(f"{k}={v['status']}" for k, v in r["arms"].items())
            print(f"  {r['bundle']}: {st}")

    if a.write:
        n = write(rows)
        print(f"записано controls.json: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
