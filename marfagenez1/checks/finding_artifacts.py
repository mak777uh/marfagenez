#!/usr/bin/env python3
"""checks/finding_artifacts.py — FINDING без артефакта не существует (T11, P2).

## Зачем

`checks/tool_artifacts.py` фиксирует правило A2: инструмент, у которого нет
закоммиченного выхода, не существует. Это его вторая половина, для находок.

Повод (аудит 02.12): EXP-2026-4106 имеет машинный след —
`results/experiments/EXP-2026-4106/analysis/summary.json` с оценками и CI, — а
FINDING-457 нет: числа `−43.9167 [−61.8333, −26.75]` живут только в тексте.
Проверить их нечем: ни один чекер не знает, что за ними стоял прогон.

## Правило

FINDING, который ЗАЯВЛЯЕТ прогон, обязан либо
  * ссылаться на существующий каталог `results/<id>/` с машинной записью
    (`summary.json`, `analysis/`/`primary/`/`deferred/` или хотя бы один
    `*.json`) — ссылка `results/...` или id `EXP-*`/`SUB-EXP-*`;
  * либо объявлять `artifact: none` С ПРИЧИНОЙ: строка
    `artifact: none — <почему машинной записи нет>`, причина не короче 4
    символов. Объявление без причины — не декларация: это отговорка.

Нет ни одного живого следа и нет декларации — дефект: находка ссылается на
прогон, которого в дереве нет, и её числа нельзя ни перемерить, ни опровергнуть.

Ссылка на несуществующий каталог `results/<...>` — дефект сама по себе, даже
если рядом есть живая ссылка: это битый указатель на артефакт, а не оттенок.
Декларация `artifact: none — причина` снимает и его: это запись о том, почему
записи нет, — ровно то, чего от находки требует правило.

## Замер до решения (02.12, дерево da516ec8): 372 FINDING

    заявляют прогон (results/<...> или id EXP-*)   106
      все ссылки живы, машинный след есть           50
      след есть, часть id не разрешается           34   (частичный след)
      ДЕФЕКТ                                       22
        каталога results/<...> нет                   5
        ни одна ссылка не разрешается               17
    прогона не заявляют                            266   (правило не применяется)
      из них ссылаются на переисполняемый checks/exp*.py  10
    declared «artifact: none» с причиной             0   (механизма не было)

18 дефектов из 106 заявляющих — это не «надо починить в этом цикле», а долг
(`docs/PROBLEMS.md` P-034). Поэтому у секции ДВЕ границы, и обе печатаются числом:

  * `DEBT_LIMIT` = 18 — измеренный долг. Ровно столько дефектов → WARN, гейт
    зелёный: унаследованный долг не красит прогон;
  * больше `DEBT_LIMIT` → RED: это НОВЫЙ дефект, а не унаследованный;
  * меньше `DEBT_LIMIT` → WARN и напоминание опустить границу: иначе следующая
    находка без артефакта спрячется за старым долгом;
  * `--strict` → RED на любой дефект: режим, в который секция переходит, когда
    долг закрыт (тогда и `DEBT_LIMIT` станет 0).

Молчаливый `return 0` отвергнут отдельно: это болезнь T1 — проверка есть, а
покраснеть не может.

## Что здесь НЕ дефект (и почему это записано)

  * шаблоны путей (`results/**/run-*.json`, `results/x/run-`) — не ссылка на
    запись, а описание схемы; пропускаются и считаются отдельно.
  * `core/results/…` — рабочий каталог прогона, а не артефакт в дереве; путь,
    перед которым стоит `/`, не считается ссылкой на `results/` репозитория.
  * каталог жив, а конкретный файл под ним переименован — это `stale`, не
    дефект: требование — каталог с машинной записью, не имя файла.
  * суффикс плеча (`EXP-2026-4106-a2`) разрешается по префиксу: плечи живут
    внутри бандла, отдельного каталога у них нет.
  * FINDING, у которого есть живой след и одновременно ссылка на соседний
    прогон без записи, — «частичный след» (34): собственные числа перемерить
    можно, висячая ссылка на соседа — долг соседа, он виден числом.

## Краснеть умеет — проверено в обе стороны

  * `--strict` — дефект есть → rc=1; planted defect (ссылка на несуществующий
    `results/<id>` без декларации) краснеет;
  * рост долга сверх `DEBT_LIMIT` — rc=1 и в обычном режиме: тот же planted
    defect краснеет через секцию гейта, а не только через флаг;
  * `--selftest` — фикстуры в памяти (planted defect, объявление без причины,
    каталог без записи, шаблон пути, частичный след, рост долга), дерево не
    читается.

Долг закрывается так: у находки-дефекта появляется либо ссылка на запись
прогона, либо `artifact: none — причина`; после каждой починки `DEBT_LIMIT`
опускается до нового числа, а на нуле секция переходит на `--strict`.

## Использование

    python3 checks/finding_artifacts.py            # warn: классы + число, rc=0
    python3 checks/finding_artifacts.py --strict   # дефект → rc=1
    python3 checks/finding_artifacts.py --list     # перечислить все дефекты
    python3 checks/finding_artifacts.py --json     # машинный вывод
    python3 checks/finding_artifacts.py --selftest # фикстуры, дерево не читается
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
RESULTS = ROOT / "results"

# `results/<...>` в репозитории; (?<![\w/.-]) отсекает `core/results/...`.
RES_PATH = re.compile(r"(?<![\w/.-])results/[A-Za-z0-9_.\-/]*[A-Za-z0-9_\-]")
# id прогона; суффикс плеча (`EXP-2026-4106-a2`) разрешается по префиксу.
EXP_ID = re.compile(r"(?:SUB-)?EXP-(?:\d{4}-)?\d+(?:-[A-Za-z0-9]+)*")
# переисполняемый скрипт прогона: это не запись, но и не «ничего»
EXP_SCRIPT = re.compile(r"checks/exp[a-z0-9_]+\.py")
# объявление «машинной записи нет» — с причиной
DECL = re.compile(r"artifact\s*:\s*none\b(.*)", re.IGNORECASE)
TEMPLATE_MARKS = ("*", "<", ">", "$", "{", "%")
REASON_MIN = 4
# Измеренный долг на 02.12 (HEAD da516ec8): 22 дефекта из 106 заявляющих прогон
# находок. Рост сверх этого числа — новый дефект, секция гейта краснеет.
# После починки — опустить; на нуле секция переходит на --strict.
# Запись долга: docs/PROBLEMS.md P-034.
DEBT_LIMIT = 18

CLASSES = ("no_claim", "trace", "partial", "declared", "defect")


def clean_ref(raw: str) -> str:
    return raw.rstrip(".,;:)*`»\"'/")


def is_template(ref: str) -> bool:
    return any(m in ref for m in TEMPLATE_MARKS) or ref.endswith("-")


def machine_record(d: pathlib.Path) -> str | None:
    """Машинная запись внутри каталога: summary.json / analysis/ / *.json."""
    if not d.is_dir():
        return None
    for cand in ("summary.json", "analysis/summary.json"):
        if (d / cand).is_file():
            return cand
    for sub in ("analysis", "primary", "deferred", "results"):
        sd = d / sub
        if sd.is_dir() and any(p.is_file() for p in sd.iterdir()):
            return sub + "/"
    for p in sorted(d.glob("*.json")):
        return p.name
    return None


def resolve_path(root: pathlib.Path, ref: str) -> tuple[bool, str | None, bool]:
    """results/<...> -> (каталог жив, запись в нём, процитированный файл жив).

    Каталогом считается САМЫЙ ГЛУБОКИЙ существующий префикс пути: у бандла lab
    машинная запись лежит в `results/experiments/<id>/analysis/`, а не в
    `results/experiments/`.
    """
    parts = ref.split("/")
    if len(parts) < 2:
        return False, None, False
    # Два пространства имён. Первое — корень репозитория (`results/experiments/<id>/`).
    # Второе — рабочий каталог экспериментов (`lab/workcells/experiments/`): FINDING
    # внутри бандла называет свои файлы относительно него — `results/DQ7S` в
    # FINDING-EXP-2026-4110.md это `lab/workcells/experiments/results/DQ7S`, тот же
    # артефакт, а не пропавший. Путь, который не разрешается НИ В ОДНОМ пространстве,
    # остаётся дефектом (P-090).
    for base in (root, root / "lab" / "workcells" / "experiments"):
        d = base.joinpath(*parts[:2])
        if not d.is_dir():
            continue
        depth = 2
        while depth < len(parts):
            nxt = base.joinpath(*parts[: depth + 1])
            if not nxt.is_dir():
                break
            d = nxt
            depth += 1
        return True, machine_record(d), base.joinpath(*parts).exists()
    return False, None, False


def resolve_id(root: pathlib.Path, rid: str) -> tuple[bool, str | None]:
    """EXP-id -> (каталог жив, запись в нём). Суффиксы плеч отбрасываются."""
    base = rid.replace("SUB-", "", 1)
    cands = [base]
    parts = base.split("-")
    while len(parts) > 2:
        parts = parts[:-1]
        cands.append("-".join(parts))
    for c in cands:
        for d in (root / "results" / "experiments" / c, root / "results" / c):
            if d.is_dir():
                return True, machine_record(d)
    return False, None


def references(text: str) -> tuple[list[str], list[str], int]:
    paths: list[str] = []
    ids: list[str] = []
    templates = 0
    for m in RES_PATH.finditer(text):
        ref = clean_ref(m.group(0))
        if ref in ("results", "results/"):
            continue
        if is_template(ref):
            templates += 1
            continue
        if ref not in paths:
            paths.append(ref)
    for m in EXP_ID.finditer(text):
        ref = clean_ref(m.group(0))
        if ref not in ids:
            ids.append(ref)
    return paths, ids, templates


def declaration(text: str) -> tuple[bool, str]:
    """(объявлено, причина). Причина короче REASON_MIN символов — не причина."""
    m = DECL.search(text)
    if not m:
        return False, ""
    rest = m.group(1).strip()
    rest = rest.lstrip("—–-:.,;").strip()
    rest = rest.splitlines()[0].strip() if rest.splitlines() else ""
    rest = re.split(r"[.]\s", rest, maxsplit=1)[0].strip()
    return True, rest


def classify(text: str, root: pathlib.Path, name: str = "") -> dict:
    paths, ids, templates = references(text)
    declared, reason = declaration(text)

    trace: list[str] = []
    stale: list[str] = []
    path_missing: list[str] = []
    record_missing: list[str] = []
    id_missing: list[str] = []

    for ref in paths:
        live, record, file_ok = resolve_path(root, ref)
        if not live:
            path_missing.append(ref)
            continue
        if record is None:
            record_missing.append(ref)
            continue
        trace.append(ref)
        if not file_ok:
            stale.append(ref)
    for ref in ids:
        live, record = resolve_id(root, ref)
        if live and record is not None:
            if ref not in trace:
                trace.append(ref)
            continue
        (record_missing if live else id_missing).append(ref)

    dangling = bool(path_missing or record_missing or id_missing)
    has_decl = declared and len(reason) >= REASON_MIN
    if not paths and not ids:
        klass = "no_claim"
    elif path_missing and has_decl:
        klass = "declared"
    elif path_missing:
        klass = "defect"
    elif trace:
        klass = "partial" if dangling else "trace"
    elif has_decl:
        klass = "declared"
    else:
        klass = "defect"

    return {
        "finding": name,
        "class": klass,
        "trace": trace,
        "stale": stale,
        "path_missing": path_missing,
        "record_missing": record_missing,
        "id_missing": id_missing,
        "declared": declared,
        "reason": reason,
        "templates": templates,
        "exp_script": bool(EXP_SCRIPT.search(text)),
    }


def defects_of(res: dict) -> list[tuple[str, str]]:
    out = [("path", r) for r in res["path_missing"]]
    out += [("record", r) for r in res["record_missing"]]
    out += [("id", r) for r in res["id_missing"]]
    return out


def scan(root: pathlib.Path) -> list[dict]:
    out = []
    for f in sorted((root / "docs").glob("FINDING-*.md")):
        text = f.read_text(encoding="utf-8", errors="replace")
        out.append(classify(text, root, f.name))
    return out


def summarise(results: list[dict]) -> dict:
    counts = {k: 0 for k in CLASSES}
    kinds = {"path_missing": 0, "record_missing": 0, "id_missing": 0}
    stale = templates = declared_no_reason = scripted = 0
    for r in results:
        counts[r["class"]] += 1
        stale += len(r["stale"])
        templates += r["templates"]
        if r["declared"] and len(r["reason"]) < REASON_MIN:
            declared_no_reason += 1
        if r["class"] == "no_claim" and r["exp_script"]:
            scripted += 1
        if r["class"] != "defect":
            continue
        # классы дефекта не пересекаются: 5 + 0 + 17 = 22, а не «5 и 20»
        if r["path_missing"]:
            kinds["path_missing"] += 1
        elif r["record_missing"]:
            kinds["record_missing"] += 1
        else:
            kinds["id_missing"] += 1
    return {
        "findings": len(results),
        "counts": counts,
        "kinds": kinds,
        "claiming": len(results) - counts["no_claim"],
        "stale": stale,
        "templates": templates,
        "declared_no_reason": declared_no_reason,
        "no_claim_with_script": scripted,
    }


def report(results: list[dict], summ: dict, show_all: bool) -> None:
    c, k = summ["counts"], summ["kinds"]
    defects = [r for r in results if r["class"] == "defect"]
    print(f"=== finding_artifacts: {summ['findings']} FINDING ===")
    print(f"  заявляют прогон (ссылка results/<...> или id EXP-*):  {summ['claiming']}")
    print(f"  правило не применяется, прогона не заявляют:          {c['no_claim']}")
    if summ["no_claim_with_script"]:
        print(f"      из них ссылаются на переисполняемый checks/exp*.py: {summ['no_claim_with_script']}")
    print(f"  машинный след есть, все ссылки живы:                  {c['trace']}")
    print(f"  машинный след есть, часть id не разрешается:          {c['partial']}")
    print(f"  declared 'artifact: none' с причиной:                 {c['declared']}")
    print(f"  ДЕФЕКТ (ни одного следа, либо битый указатель):       {c['defect']}")
    print(f"      каталога results/<...> нет:                       {k['path_missing']}")
    print(f"      каталог есть, машинной записи нет:                {k['record_missing']}")
    print(f"      ни одна ссылка не разрешается:                    {k['id_missing']}")
    print(f"  объявление без причины (декларацией не считается):    {summ['declared_no_reason']}")
    print(f"  не дефект: каталог жив, цитируемый файл переименован: {summ['stale']}")
    print(f"  не дефект: шаблоны путей (results/**/run-*.json):     {summ['templates']}")
    if not defects:
        print("OK: у каждой находки, заявляющей прогон, есть машинный след или декларация")
        return
    print()
    shown = defects if show_all else defects[:12]
    for r in shown:
        refs = [f"{kind}:{ref}" for kind, ref in defects_of(r)]
        tail = " …" if len(refs) > 3 else ""
        print(f"  {r['finding']}")
        print(f"    {', '.join(refs[:3])}{tail}")
    if not show_all and len(defects) > len(shown):
        print(f"  … ещё {len(defects) - len(shown)} (полный список: --list)")


def run(root: pathlib.Path, strict: bool, show_all: bool, as_json: bool) -> int:
    results = scan(root)
    summ = summarise(results)
    n = summ["counts"]["defect"]
    red = (n > 0) if strict else (n > DEBT_LIMIT)
    if as_json:
        payload = {
            "summary": summ,
            "debt_limit": DEBT_LIMIT,
            "strict": strict,
            "red": red,
            "defects": [r for r in results if r["class"] == "defect"],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if red else 0
    report(results, summ, show_all)
    if strict:
        if n:
            print(
                f"FINDING_ARTIFACTS_RED: {n} находок ссылаются на прогон без машинного следа "
                "и без 'artifact: none — причина'"
            )
            return 1
        return 0
    if n > DEBT_LIMIT:
        print(
            f"FINDING_ARTIFACTS_RED: дефектов {n}, а долг записан как {DEBT_LIMIT} "
            "(docs/PROBLEMS.md P-034) — это новый дефект, а не унаследованный"
        )
        return 1
    if n:
        print(
            f"FINDING_ARTIFACTS_WARN: {n} дефектов из {DEBT_LIMIT} записанных в долге — "
            "унаследованный долг, не отказ (строгий режим: --strict)"
        )
        if n < DEBT_LIMIT:
            print(
                f"FINDING_ARTIFACTS_NOTE: долг уменьшился ({DEBT_LIMIT} → {n}): "
                f"опусти DEBT_LIMIT в checks/finding_artifacts.py до {n}, "
                "иначе следующая находка без артефакта спрячется за старым числом"
            )
        return 0
    print("OK: все находки, заявляющие прогон, имеют машинный след или декларацию")
    if DEBT_LIMIT:
        print(
            "FINDING_ARTIFACTS_NOTE: долг закрыт полностью — переведи секцию на --strict "
            "и DEBT_LIMIT = 0"
        )
    return 0


def selftest() -> int:
    bad = 0

    def case(label: str, ok: bool, detail: str = "") -> None:
        nonlocal bad
        if not ok:
            bad += 1
        print("  " + ("OK  " if ok else "FAIL") + " " + label + ("" if ok else " — " + detail))

    with tempfile.TemporaryDirectory() as d:
        root = pathlib.Path(d)
        (root / "docs").mkdir()
        (root / "results").mkdir()

        bundle_ns = root / "lab" / "workcells" / "experiments" / "results" / "DQ77"
        bundle_ns.mkdir(parents=True)
        (bundle_ns / "run-dq77.json").write_text("{}", encoding="utf-8")
        r = classify("**Run:** `results/DQ77/run-dq77.json`\nчисла 1.5\n", root, "FINDING-DQ77.md")
        case("путь живой только в рабочем каталоге экспериментов → не дефект",
             r["class"] != "defect", r["class"])
        r = classify("**Run:** `results/NOPE77/run.json`\nчисла 1.5\n", root, "FINDING-NOPE77.md")
        case("путь не разрешается ни в одном пространстве → дефект",
             r["class"] == "defect", r["class"])

        r = classify("**Run:** `results/EXP-404/run-2026-11-01.json`\nчисла 1.5\n", root, "FINDING-1.md")
        case("planted: results/EXP-404 нет → дефект", r["class"] == "defect", r["class"])

        r = classify(
            "**Run:** `results/EXP-404/run-2026-11-01.json`\n"
            "artifact: none — запись прогона утеряна при переносе каталога\n",
            root,
            "FINDING-2.md",
        )
        case("declared с причиной → не дефект", r["class"] == "declared", r["class"])

        r = classify("**Run:** `results/EXP-404/run.json`\nartifact: none\n", root, "FINDING-3.md")
        case("declared без причины → дефект", r["class"] == "defect", r["class"])

        (root / "results" / "EXP-7").mkdir()
        (root / "results" / "EXP-7" / "notes.md").write_text("проза\n", encoding="utf-8")
        r = classify("**Run:** `results/EXP-7/`\n", root, "FINDING-4.md")
        case(
            "каталог без машинной записи → дефект",
            r["class"] == "defect" and bool(r["record_missing"]),
            r["class"],
        )

        (root / "results" / "EXP-8" / "analysis").mkdir(parents=True)
        (root / "results" / "EXP-8" / "analysis" / "summary.json").write_text("{}", encoding="utf-8")
        r = classify("**Run:** `results/EXP-8/analysis/summary.json`\n", root, "FINDING-5.md")
        case("analysis/summary.json → след", r["class"] == "trace", r["class"])

        r = classify("**Статус:** submission `SUB-EXP-2026-9999-1`\n", root, "FINDING-6.md")
        case("id без каталога → дефект", r["class"] == "defect" and bool(r["id_missing"]), r["class"])

        r = classify("Схема записи: `results/**/run-*.json`\n", root, "FINDING-7.md")
        case("шаблон пути → no_claim", r["class"] == "no_claim", r["class"])

        r = classify(
            "**Run:** `results/EXP-8/analysis/summary.json`, artifact: none — не нужно\n",
            root,
            "FINDING-8.md",
        )
        case("след + декларация → след, не дефект", r["class"] == "trace", r["class"])

        r = classify("Фон: `results/EXP-8/run-x.json`\n", root, "FINDING-9.md")
        case("каталог жив, файл переименован → след, не дефект", r["class"] == "trace", r["class"])

        r = classify(
            "**Run:** `results/EXP-8/analysis/summary.json`\nФон: EXP-99 у соседа.\n",
            root,
            "FINDING-10.md",
        )
        case("след + висячая ссылка на соседа → частичный", r["class"] == "partial", r["class"])

        r = classify("Рабочий каталог `core/results/sighted/` — не артефакт\n", root, "FINDING-11.md")
        case("core/results/… → no_claim", r["class"] == "no_claim", r["class"])

        (root / "docs" / "FINDING-A.md").write_text("**Run:** `results/EXP-404/run.json`\n", encoding="utf-8")
        (root / "docs" / "FINDING-B.md").write_text("Схема `results/**/run-*.json`\n", encoding="utf-8")
        (root / "docs" / "FINDING-C.md").write_text(
            "**Run:** `results/EXP-8/analysis/summary.json`\n", encoding="utf-8"
        )
        summ = summarise(scan(root))
        case(
            "scan: 1 дефект, 1 след, 1 вне правила",
            summ["counts"]["defect"] == 1
            and summ["counts"]["trace"] == 1
            and summ["counts"]["no_claim"] == 1,
            json.dumps(summ["counts"]),
        )

        with contextlib.redirect_stdout(io.StringIO()):
            rc_red = run(root, strict=True, show_all=True, as_json=False)
        case("strict с дефектом → rc=1", rc_red == 1, f"rc={rc_red}")

        with contextlib.redirect_stdout(io.StringIO()):
            rc_warn = run(root, strict=False, show_all=False, as_json=False)
        case("warn с дефектом → rc=0", rc_warn == 0, f"rc={rc_warn}")

        (root / "docs" / "FINDING-A.md").unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            rc_green = run(root, strict=True, show_all=False, as_json=False)
        case("strict без дефекта → rc=0", rc_green == 0, f"rc={rc_green}")

        # рост долга сверх DEBT_LIMIT — красный и без --strict
        have = summarise(scan(root))["counts"]["defect"]
        for i in range(DEBT_LIMIT + 1 - have):
            (root / "docs" / f"FINDING-G{i:02d}.md").write_text(
                f"**Run:** `results/EXP-55{i:02d}/run.json`\n", encoding="utf-8"
            )
        with contextlib.redirect_stdout(io.StringIO()):
            rc_grow = run(root, strict=False, show_all=False, as_json=False)
        case("рост долга сверх DEBT_LIMIT → rc=1 без --strict", rc_grow == 1, f"rc={rc_grow}")
        case(
            "дефектов ровно DEBT_LIMIT + 1",
            summarise(scan(root))["counts"]["defect"] == DEBT_LIMIT + 1,
            str(summarise(scan(root))["counts"]["defect"]),
        )

    print("selftest: " + ("OK" if bad == 0 else f"FAIL ({bad})"))
    return 0 if bad == 0 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="FINDING без артефакта не существует")
    ap.add_argument("--strict", action="store_true", help="дефект → rc=1 (когда долг закрыт)")
    ap.add_argument("--list", action="store_true", help="перечислить все дефекты")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    ap.add_argument("--selftest", action="store_true", help="фикстуры в памяти")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    return run(ROOT, strict=a.strict, show_all=a.list, as_json=a.json)


if __name__ == "__main__":
    sys.exit(main())
