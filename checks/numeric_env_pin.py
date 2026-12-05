#!/usr/bin/env python3
"""checks/numeric_env_pin.py — числовое окружение артефакта обязано быть записано (P-147).

## Дефект, для которого это написано

Перепрогон драйвера `lab/workcells/experiments/results/DQ7V/dq7v.py` (сдача
`SUB-EXP-2026-4117-1`) в дереве без пина потоков BLAS дал 10 из 37 строк,
отличающихся от закоммиченного `dq7v_points.jsonl`: на `N=128` собственное
значение расходится в 9-м знаке (`0.004543132948` против `0.004543134323`), а
предрегистрированная ячейка `Pe25_N128` переворачивается из pass в fail
(`9.8e-09` против `3.1e-07`). С `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
MKL_NUM_THREADS=1` — 0 из 37, и два прогона побайтно равны. То есть артефакт
воспроизводим, но только в окружении, которого не записывал ни драйвер, ни
`environment.json` сдачи. Величина «пол» по построению равна разнице численного
и точного λ, то есть лежала ровно на уровне этого шума.

## Правило

Если драйвер сдачи — файл `results/experiments/<task>/**/*.py`, названный
манифестом сдачи (`submission.json`/`bundle.json`, поле `artifacts[].path`) —
импортирует `numpy` или `scipy`, то `results/experiments/<task>/environment.json`
обязан содержать

    OMP_NUM_THREADS, OPENBLAS_NUM_THREADS, MKL_NUM_THREADS   — число потоков
    numpy, scipy                                             — версии библиотек

Отсутствие поля — отказ, в котором названы ИМЯ ПОЛЯ и ПУТЬ ДРАЙВЕРА, который
его требует: «нет поля `MKL_NUM_THREADS` … драйвер … импортирует numpy».
Отказ без адреса — не отказ, а жалоба.

Версии принимаются в двух написаниях (`numpy` или `numpy_version`), потому что
оба встречаются в дереве; поле, которого нет вовсе, не принимается ни в каком.

Каталог `results/experiments/<task>/` без манифеста — тоже сдача (манифест мог
не сохраниться, а числа остались): тогда драйверами считаются все `*.py` под
каталогом, потому что сужать список нечем. Это не строгость ради строгости:
именно такой каталог (`EXP-2026-4115`, `raw/cheb_dq7x.py`) иначе выпал бы из
проверки ровно там, где запись слабее всего.

Сдача без `numpy`/`scipy` в драйверах — `not_applicable`, `rc=0`: правило к ней
не применяется, и это записано, а не подразумевается. Код `3` (проверять нечего)
здесь не используется: сдачи есть всегда, «нечего» — это свойство дерева, а не
сдачи.

## Унаследованный долг назван, а не спрятан — и объяснён

Замер 05.12.2026 на коммите 2dbd4204: драйверы с numpy/scipy есть у восьми сдач,
полей не было ни у одной. `EXP-2026-4117` починена работой X2. Остальные семь —
тот же класс дефекта, и они внесены в `DEBT` по именам, а не числом: число
скрывает, КТО именно в долгу.

Имени мало (`P-163`). У каждой записи есть **причина и владелец** в
`DEBT_REASONS`: почему это терпим и кто снимет. Имя без причины — красное, а не
тихое послабление: «мы это уже видели» без «почему и кто» превращает список в
свалку, где новое имя прячется за старыми.

    в долге, причина есть, всё ещё без пина → WARN, гейт зелёный (унаследованное не красит прогон)
    в долге, но уже с пином                → напоминание убрать имя из списка (и зелено)
    в долге, а причины в DEBT_REASONS нет   → RED: долг без причины — не долг
    причина есть, а имени в DEBT нет        → NOTE: мёртвая строка, убрать (не красное)
    НЕ в долге и без пина                   → RED: это новый дефект, а не наследство
    `--strict`                              → RED на любой дефект, включая долг

`--check` печатает причину рядом с именем, а не голое имя: иначе «долг» звучит
как «решено не смотреть».

Долг обязан уменьшаться: имя из `DEBT` убирается тем коммитом, который ставит
поля в `environment.json` сдачи, вместе со строкой в `DEBT_REASONS`.

## Проверено в обе стороны

    python3 checks/numeric_env_pin.py --check                     # дерево, rc=0
    python3 checks/numeric_env_pin.py --check --root <копия>      # копия без поля, rc=1
    python3 checks/numeric_env_pin.py --selftest                  # фикстуры в /tmp

`--selftest` печатает каждую пробу по имени: вердикты записи и обе стороны
долга (с причиной — WARN, без причины — RED).

## Использование

    python3 checks/numeric_env_pin.py             # то же, что --check
    python3 checks/numeric_env_pin.py --check      # дерево, гейт
    python3 checks/numeric_env_pin.py --strict     # долг тоже красный
    python3 checks/numeric_env_pin.py --list       # все сдачи и их вердикты
    python3 checks/numeric_env_pin.py --json       # машинный вывод
    python3 checks/numeric_env_pin.py --root DIR   # другое дерево (копия для пробы)
    python3 checks/numeric_env_pin.py --selftest   # проба прибора, дерево не читается

Коды возврата: 0 — зелено; 1 — красное; 3 — нет каталога `results/experiments`.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import pathlib
import re
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXP_SUBDIR = ("results", "experiments")

THREAD_FIELDS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
NUMERIC_LIBS = ("numpy", "scipy")
MANIFESTS = ("submission.json", "bundle.json")

#: Долг P-147/P-163: сдачи, чей драйвер импортирует numpy/scipy, а
#: `environment.json` не пинит потоки. Замер 05.12.2026 на коммите 2dbd4204 —
#: семь имён, из них `EXP-2026-4117` починена в X2 и потому в списке её нет.
#: Список только вниз: имя уходит тем коммитом, который ставит поля.
DEBT = frozenset({
    "EXP-2026-4110",
    "EXP-2026-4111",
    "EXP-2026-4112",
    "EXP-2026-4113",
    "EXP-2026-4114",
    "EXP-2026-4115",
    "EXP-2026-4120",
})
DEBT_MEASURED_AT = "05.12.2026"
DEBT_MEASURED_COMMIT = "2dbd4204"

#: Причина и владелец у каждого имени долга. Имя без причины — не долг
#: (fail-closed): «мы это уже видели» без «почему это терпим и кто снимет»
#: превращает список в свалку, где новое имя прячется за старыми.
DEBT_REASONS = {
    "EXP-2026-4110":
        "влита до P-147 без пина потоков (замер 7fa99127); владелец experiments; "
        "без пина не принимается и не перепринимается — поля ставит тот, кто "
        "перепрогонит драйвер",
    "EXP-2026-4111":
        "влита до P-147 без пина потоков (замер 7fa99127); владелец experiments; "
        "драйверы только в копиях sources/, пина нет — поля ставит перепрогон",
    "EXP-2026-4112":
        "влита до P-147 без пина потоков (замер 7fa99127); владелец experiments; "
        "без пина не перепринимается",
    "EXP-2026-4113":
        "влита 2dbd4204 (merge experiments-worker-2) до пина: environment.json без "
        "OMP/OPENBLAS/MKL и без версий numpy/scipy; владелец experiments; без пина "
        "не принимается — устройство уже названо в ревью этой сдачи",
    "EXP-2026-4114":
        "влита 2dbd4204 (merge experiments-worker-2) до пина: environment.json без "
        "OMP/OPENBLAS/MKL и без версий numpy/scipy; владелец experiments; у сдачи "
        "нет ни submission.json, ни bundle.json — пинять нечем, пока не переделана",
    "EXP-2026-4115":
        "влита до P-147 без пина потоков (замер 7fa99127); владелец experiments; "
        "без пина не перепринимается",
    "EXP-2026-4120":
        "влита до P-147 без пина потоков (замер 7fa99127); владелец experiments; "
        "без пина не перепринимается",
}
DEBT_NO_REASON = ("долг без причины — не долг: причина и владелец обязательны "
                  "(DEBT_REASONS в checks/numeric_env_pin.py)")


def reason_of(name: str, reasons: dict | None) -> str:
    """Причина долга строкой; пустая строка — причины нет (это красное)."""
    value = (reasons or {}).get(name)
    return str(value).strip() if value is not None else ""

IMPORT_DOTTED = re.compile(r"^from\s+([A-Za-z_][A-Za-z0-9_.]*)\s+import\b")
IMPORT_PLAIN = re.compile(r"^import\s+(.+)$")


# --------------------------------------------------------------- импорты

def imported_libs(text: str) -> list[str]:
    """Какие из numsci-библиотек импортирует исходник (по строкам `import`)."""
    found: set[str] = set()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = IMPORT_PLAIN.match(line)
        if match:
            for part in match.group(1).split(","):
                name = part.strip().split(" as ")[0].strip()
                name = name.strip("()[]\\ ").split(".")[0]
                if name in NUMERIC_LIBS:
                    found.add(name)
            continue
        match = IMPORT_DOTTED.match(line)
        if match:
            top = match.group(1).split(".")[0]
            if top in NUMERIC_LIBS:
                found.add(top)
    return [lib for lib in NUMERIC_LIBS if lib in found]


# --------------------------------------------------------------- сдача

def manifest_paths(submission: pathlib.Path) -> tuple[list[str], list[str]]:
    """Пути, названные манифестами сдачи; второй список — жалобы на манифест."""
    paths: list[str] = []
    problems: list[str] = []
    for name in MANIFESTS:
        path = submission / name
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except ValueError as exc:
            problems.append(f"{name}: не читается как JSON ({exc})")
            continue
        artifacts = data.get("artifacts") if isinstance(data, dict) else None
        if not isinstance(artifacts, list):
            continue
        for item in artifacts:
            if isinstance(item, dict) and isinstance(item.get("path"), str):
                paths.append(item["path"])
    return paths, problems


def driver_files(root: pathlib.Path, submission: pathlib.Path) -> list[pathlib.Path]:
    """`*.py` сдачи, на которые ссылается манифест; без манифеста — все подряд."""
    paths, _problems = manifest_paths(submission)
    rel_dir = submission.relative_to(root).as_posix()
    drivers: list[pathlib.Path] = []
    if paths:
        for rel in paths:
            if not rel.endswith(".py"):
                continue
            if rel != rel_dir and not rel.startswith(rel_dir + "/"):
                continue
            full = root / rel
            if full.is_file() and full not in drivers:
                drivers.append(full)
        return drivers
    return sorted(p for p in submission.rglob("*.py") if p.is_file())


def field_name(env: dict, wanted: str) -> str | None:
    """Настоящее имя поля, если оно есть (вариант `<имя>_version` тоже годится)."""
    for key in (wanted, wanted + "_version"):
        value = env.get(key)
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return key
    return None


def check_submission(root: pathlib.Path, submission: pathlib.Path) -> dict:
    """Вердикт по одной сдаче. Ничего не печатает: печать — дело отчёта."""
    rel_dir = submission.relative_to(root).as_posix()
    entry = {
        "submission": rel_dir,
        "name": submission.name,
        "status": "not_applicable",
        "libs": [],
        "drivers": [],
        "missing": [],
        "notes": [],
    }

    drivers = driver_files(root, submission)
    entry["drivers"] = [d.relative_to(root).as_posix() for d in drivers]

    numeric: list[pathlib.Path] = []
    libs: set[str] = set()
    for driver in drivers:
        text = driver.read_text(encoding="utf-8", errors="replace")
        hit = imported_libs(text)
        if hit:
            numeric.append(driver)
            libs.update(hit)
    if not numeric:
        entry["status"] = "not_applicable"
        entry["notes"].append(
            "драйверы не импортируют numpy/scipy" if drivers
            else "в сдаче нет ни одного *.py"
        )
        return entry

    entry["libs"] = [lib for lib in NUMERIC_LIBS if lib in libs]
    entry["numeric_drivers"] = [d.relative_to(root).as_posix() for d in numeric]

    env_path = submission / "environment.json"
    rel_env = env_path.relative_to(root).as_posix()
    if not env_path.is_file():
        entry["status"] = "defect"
        entry["missing"] = list(THREAD_FIELDS) + entry["libs"]
        entry["notes"].append(f"нет файла {rel_env}")
        return entry

    text = env_path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        entry["status"] = "defect"
        entry["missing"] = list(THREAD_FIELDS) + entry["libs"]
        entry["notes"].append(f"пустой файл {rel_env}")
        return entry
    try:
        env = json.loads(text)
    except ValueError as exc:
        entry["status"] = "defect"
        entry["missing"] = list(THREAD_FIELDS) + entry["libs"]
        entry["notes"].append(f"{rel_env}: не читается как JSON ({exc})")
        return entry
    if not isinstance(env, dict):
        entry["status"] = "defect"
        entry["missing"] = list(THREAD_FIELDS) + entry["libs"]
        entry["notes"].append(f"{rel_env}: не объект JSON")
        return entry

    missing = [name for name in list(THREAD_FIELDS) + entry["libs"]
               if field_name(env, name) is None]
    if missing:
        entry["status"] = "defect"
        entry["missing"] = missing
        return entry

    entry["status"] = "clean"
    entry["fields"] = {name: field_name(env, name)
                       for name in list(THREAD_FIELDS) + entry["libs"]}
    return entry


def check_tree(root: pathlib.Path, debt=frozenset(), strict: bool = False,
               reasons: dict | None = None) -> dict:
    """Обойти все сдачи дерева и посчитать вердикты."""
    reasons = dict(reasons or {})
    exp_dir = root.joinpath(*EXP_SUBDIR)
    stats = {
        "root": str(root),
        "submissions": 0,
        "checked": 0,
        "not_applicable": 0,
        "clean": 0,
        "debt": [],
        "debt_unexplained": [],
        "debt_names": sorted(debt),
        "reasons": reasons,
        "defects": [],
        "units": [],
        "strict": strict,
        "missing_dir": not exp_dir.is_dir(),
    }
    stats["debt_unexplained"] = [name for name in sorted(debt)
                                 if not reason_of(name, reasons)]
    if stats["missing_dir"]:
        return stats

    for submission in sorted(p for p in exp_dir.iterdir() if p.is_dir()):
        entry = check_submission(root, submission)
        stats["submissions"] += 1
        if entry["status"] == "not_applicable":
            stats["not_applicable"] += 1
        else:
            stats["checked"] += 1
            if entry["status"] == "clean":
                stats["clean"] += 1
                if entry["name"] in debt:
                    entry["note_debt_closed"] = True
            elif (entry["name"] in debt and not strict
                  and reason_of(entry["name"], reasons)):
                entry["debt"] = True
                entry["reason"] = reason_of(entry["name"], reasons)
                stats["debt"].append(entry)
            else:
                if entry["name"] in debt and not reason_of(entry["name"], reasons):
                    entry["notes"].append(DEBT_NO_REASON)
                stats["defects"].append(entry)
        stats["units"].append(entry)

    # Имена долга проверяются на СВОЁМ дереве: на чужой копии (--root) сдач
    # EXP-2026-41xx нет по построению, и «долг исчез» было бы ложной записью.
    if root.resolve() == ROOT.resolve():
        for name in sorted(debt):
            if name not in {u["name"] for u in stats["units"]}:
                stats["units"].append({
                    "submission": f"{EXP_SUBDIR[0]}/{EXP_SUBDIR[1]}/{name}",
                    "name": name,
                    "status": "gone",
                    "libs": [], "drivers": [], "missing": [],
                    "notes": ["имя в DEBT, а сдачи в этом дереве нет: на этой "
                              "ветке она ещё не влита или переименована; снимает "
                              "долг тот, кто видит канон с её файлами"],
                })
    return stats


# --------------------------------------------------------------- отчёт

def defect_line(entry: dict) -> str:
    """Отказ с адресом: имя поля И путь драйвера, который поля требует."""
    names = entry.get("numeric_drivers") or entry["drivers"]
    drivers = ", ".join(names) or "?"
    many = len(names) > 1
    libs = ", ".join(entry["libs"]) or "numpy/scipy"
    missing = ", ".join(entry["missing"])
    head = (f"{entry['name']}: нет поля {missing} в "
            f"{entry['submission']}/environment.json")
    return (f"{head}; драйвер{'' if not many else 'ы'} {drivers} "
            f"импортир{('уют' if many else 'ует')} {libs}"
            + (" (" + "; ".join(entry["notes"]) + ")" if entry["notes"] else ""))


def report_text(stats: dict) -> str:
    """Тот же отчёт строкой: пробам нужно проверять слова, а не только rc."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        report(stats)
    return buf.getvalue()


def report(stats: dict) -> int:
    if stats["missing_dir"]:
        print(f"numeric_env_pin: нет каталога {EXP_SUBDIR[0]}/{EXP_SUBDIR[1]} "
              f"в {stats['root']} — проверять нечего")
        return 3

    print(f"numeric_env_pin: сдач {stats['submissions']}, "
          f"проверено {stats['checked']} (драйвер импортирует numpy/scipy), "
          f"not_applicable {stats['not_applicable']}")
    pinned = f"чисто {stats['clean']}"
    debt = f"унаследованный долг {len(stats['debt'])}"
    new = f"новых дефектов {len(stats['defects'])}"
    print(f"  {pinned}, {debt}, {new}")

    debt_names = stats.get("debt_names") or []
    reasons = stats.get("reasons") or {}
    if debt_names:
        explained = len([n for n in debt_names if reason_of(n, reasons)])
        print(f"  долг P-147/P-163 (замер {DEBT_MEASURED_AT}, коммит "
              f"{DEBT_MEASURED_COMMIT}): {len(debt_names)} имён, причина и владелец "
              f"есть у {explained}")
        for entry in stats["debt"]:
            # причина РЯДОМ с именем, а не голое имя: «долг» без «почему» — свалка
            print(f"    WARN {entry['name']} — причина: {entry['reason']}")
            print(f"      {defect_line(entry)}")
    for entry in stats["units"]:
        if entry.get("note_debt_closed"):
            print(f"    NOTE {entry['name']}: долг закрыт (поля на месте) — "
                  f"убери имя из DEBT в checks/numeric_env_pin.py")
        if entry["status"] == "gone":
            print(f"    NOTE {entry['name']}: {entry['notes'][0]}")

    for entry in stats["defects"]:
        kind = "RED (--strict)" if stats["strict"] else "RED"
        print(f"  {kind} {defect_line(entry)}")

    defect_names = {e["name"] for e in stats["defects"]}
    unexplained = [n for n in (stats.get("debt_unexplained") or [])
                   if n not in defect_names]
    for name in unexplained:
        print(f"  RED {name}: {DEBT_NO_REASON}")
    for name in sorted(reasons):
        if name not in set(debt_names):
            print(f"    NOTE {name}: причина записана, а имени в DEBT нет — "
                  f"мёртвая строка, убери её (NOTE, не красное)")

    bad = len(stats["defects"]) + len(unexplained)
    if bad:
        print(f"numeric_env_pin: КРАСНОЕ — {bad}: сдача без пина вне долга или имя "
              f"долга без причины")
        return 1
    print("numeric_env_pin: зелено")
    return 0


def selftest() -> int:
    """Проба прибора на фикстурах в /tmp: дерево не читается.

    Каждая проба печатается по имени: проба без имени не отличается от
    отсутствующей. Внешние вердикты (clean/defect/not_applicable) держат
    правило, внутренние (а)-(д) — долг: с причиной, без причины, вне долга, под
    `--strict` и мёртвая причина без имени.
    """
    failures: list[str] = []
    probes: list[str] = []
    NAME = "EXP-TEST-0001"
    FULL_ENV = {
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "numpy": "2.5.5",
        "scipy": "1.16.3",
    }
    REASON = ("влита до пина потоков; владелец experiments; без пина не "
              "принимается")

    def build(tmp, env=None, driver="import numpy as np\n", with_manifest=True):
        sub = tmp.joinpath(*EXP_SUBDIR) / NAME
        (sub / "raw").mkdir(parents=True)
        (sub / "raw" / "driver.py").write_text(driver)
        if with_manifest:
            rel = f"{EXP_SUBDIR[0]}/{EXP_SUBDIR[1]}/{NAME}/raw/driver.py"
            (sub / "submission.json").write_text(json.dumps({"artifacts": [{"path": rel}]}))
        if env is not False:
            (sub / "environment.json").write_text(json.dumps({} if env is None else env))
        return sub

    def run(tmp, debt=frozenset(), reasons=None, strict=False):
        stats = check_tree(tmp, debt=debt, reasons=reasons, strict=strict)
        return stats, report_silent(stats)

    def case(label, fn) -> None:
        before = len(failures)
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="numeric_env_pin_"))
        try:
            fn(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        probes.append(label)
        print(f"  {'ok  ' if len(failures) == before else 'FAIL'} {label}")

    # -- вердикты записи ---------------------------------------------------
    def p_fields_present(tmp) -> None:
        build(tmp, env=FULL_ENV)
        stats, rc = run(tmp)
        if rc != 0:
            failures.append(f"поля на месте: rc={rc}, ждали 0")
        if stats["units"][0]["status"] != "clean":
            failures.append("поля на месте: статус " + stats["units"][0]["status"])

    def p_missing_field(tmp) -> None:
        env = {k: v for k, v in FULL_ENV.items() if k != "MKL_NUM_THREADS"}
        build(tmp, env=env)
        stats, rc = run(tmp)
        unit = stats["units"][0]
        if rc != 1:
            failures.append(f"нет MKL_NUM_THREADS: rc={rc}, ждали 1")
        if unit["missing"] != ["MKL_NUM_THREADS"]:
            failures.append("нет MKL_NUM_THREADS: missing=" + str(unit["missing"]))
        line = defect_line(unit)
        if "MKL_NUM_THREADS" not in line or "raw/driver.py" not in line:
            failures.append("нет MKL_NUM_THREADS: отказ без адреса: " + line)

    def p_empty_env(tmp) -> None:
        build(tmp, env={})
        stats, rc = run(tmp)
        if rc != 1:
            failures.append(f"пустой environment.json: rc={rc}, ждали 1")
        if "OMP_NUM_THREADS" not in defect_line(stats["units"][0]):
            failures.append("пустой environment.json: в отказе нет имени поля")

    def p_no_env(tmp) -> None:
        build(tmp, env=False)
        stats, rc = run(tmp)
        if rc != 1:
            failures.append(f"нет environment.json: rc={rc}, ждали 1")
        if not any("нет файла" in note for note in stats["units"][0]["notes"]):
            failures.append("нет environment.json: причина не названа")

    def p_not_applicable(tmp) -> None:
        build(tmp, driver="import json\nprint(json.dumps({}))\n", env={})
        stats, rc = run(tmp)
        if rc != 0:
            failures.append(f"numpy не импортируется: rc={rc}, ждали 0")
        if stats["units"][0]["status"] != "not_applicable":
            failures.append("numpy не импортируется: статус "
                            + stats["units"][0]["status"])

    # -- долг: причина обязательна -----------------------------------------
    def p_debt_with_reason(tmp) -> None:
        build(tmp, env={})
        stats, rc = run(tmp, debt=frozenset({NAME}), reasons={NAME: REASON})
        if rc != 0:
            failures.append(f"(а) долг с причиной: rc={rc}, ждали 0")
        if len(stats["debt"]) != 1 or stats["defects"]:
            failures.append("(а) долг с причиной: вердикт не WARN")
        out = report_text(stats)
        if "причина:" not in out or REASON not in out:
            failures.append("(а): причина не напечатана рядом с именем")
        if "владелец experiments" not in out:
            failures.append("(а): владелец не назван в выводе")
        if stats["debt"][0]["reason"] != REASON:
            failures.append("(а): причина не приложена к записи долга")

    def p_debt_without_reason(tmp) -> None:
        build(tmp, env={})
        stats, rc = run(tmp, debt=frozenset({NAME}), reasons={})
        if rc != 1:
            failures.append(f"(б) долг без причины: rc={rc}, ждали 1")
        if stats["debt_unexplained"] != [NAME]:
            failures.append("(б): имя не попало в debt_unexplained")
        if stats["debt"]:
            failures.append("(б): имя без причины всё равно попало в WARN")
        out = report_text(stats)
        if "долг без причины" not in out:
            failures.append("(б): в тексте нет «долг без причины»")
        if "обязательн" not in out:
            failures.append("(б): не сказано, что причина и владелец обязательны")

    def p_red_outside_debt(tmp) -> None:
        build(tmp, env={})
        stats, rc = run(tmp, debt=frozenset(), reasons=DEBT_REASONS)
        if rc != 1:
            failures.append(f"(в) без пина вне долга: rc={rc}, ждали 1")
        if stats["units"][0]["status"] != "defect" or not stats["defects"]:
            failures.append("(в): сдача без пина вне долга не покраснела")

    def p_strict(tmp) -> None:
        build(tmp, env={})
        stats, rc = run(tmp, debt=frozenset({NAME}), reasons={NAME: REASON},
                        strict=True)
        if rc != 1:
            failures.append(f"(г) --strict: rc={rc}, ждали 1")
        if stats["debt"] or len(stats["defects"]) != 1:
            failures.append("(г) --strict: долг не покраснел")

    def p_orphan_reason(tmp) -> None:
        build(tmp, env=FULL_ENV)
        stats, rc = run(tmp, debt=frozenset(), reasons={"EXP-TEST-9999": REASON})
        if rc != 0:
            failures.append(f"(д) причина без имени: rc={rc}, ждали 0")
        out = report_text(stats)
        if "NOTE EXP-TEST-9999" not in out or "мёртвая строка" not in out:
            failures.append("(д): мёртвая причина не названа")

    case("запись: поля на месте -> clean, rc=0", p_fields_present)
    case("запись: нет MKL_NUM_THREADS -> отказ с именем поля и драйвером", p_missing_field)
    case("запись: пустой environment.json -> отказ", p_empty_env)
    case("запись: нет environment.json -> отказ", p_no_env)
    case("numpy не импортируется -> not_applicable, rc=0", p_not_applicable)
    case("(а) имя в DEBT + причина -> WARN, rc=0, причина в выводе", p_debt_with_reason)
    case("(б) имя в DEBT без причины -> RED, rc=1, причина обязательна",
         p_debt_without_reason)
    case("(в) сдача без пина вне DEBT -> RED, rc=1", p_red_outside_debt)
    case("(г) --strict -> RED на долге", p_strict)
    case("(д) причина без имени в DEBT -> NOTE, rc не меняется", p_orphan_reason)

    if failures:
        for line in failures:
            print(f"  SELFTEST FAIL {line}")
        print(f"numeric_env_pin --selftest: провалов {len(failures)} из {len(probes)} проб")
        return 1
    print(f"numeric_env_pin --selftest: {len(probes)} проб, обе стороны долга на месте")
    return 0


def report_silent(stats: dict) -> int:
    """Тот же вердикт, что `report`, но без печати — для проб и тестов."""
    if stats["missing_dir"]:
        return 3
    return 1 if (stats["defects"] or stats.get("debt_unexplained")) else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="проверить дерево (по умолчанию)")
    parser.add_argument("--strict", action="store_true",
                        help="долг P-147 тоже красный")
    parser.add_argument("--list", action="store_true",
                        help="напечатать все сдачи с вердиктами")
    parser.add_argument("--json", action="store_true", help="машинный вывод")
    parser.add_argument("--root", default=str(ROOT),
                        help="другое дерево (копия для пробы)")
    parser.add_argument("--selftest", action="store_true",
                        help="проба прибора на фикстурах")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    root = pathlib.Path(args.root).resolve()
    stats = check_tree(root, debt=DEBT, strict=args.strict, reasons=DEBT_REASONS)

    if args.json:
        print(json.dumps(stats, ensure_ascii=False, indent=1, sort_keys=True))
        return report_silent(stats)
    if args.list:
        for entry in stats["units"]:
            print(f"{entry['status']:<14} {entry['submission']} "
                  f"libs={entry['libs']} missing={entry['missing']}")
        print()
    return report(stats)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
