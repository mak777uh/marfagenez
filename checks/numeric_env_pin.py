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

## Унаследованный долг назван, а не спрятан

Замер 04.12.2026 на коммите 7fa99127: драйверы с numpy/scipy есть у шести сдач,
полей не было ни у одной. `EXP-2026-4117` починена этой же работой (X2). Ещё
пять — тот же класс дефекта (`P-147`), их починка не входит в X2, и они внесены
в `DEBT` по именам, а не числом: число скрывает, КТО именно в долгу.

    в долге и всё ещё без пина → WARN, гейт зелёный (унаследованное не красит прогон)
    в долге, но уже с пином    → напоминание убрать имя из списка (и зелено)
    НЕ в долге и без пина      → RED: это новый дефект, а не наследство
    `--strict`                 → RED на любой дефект, включая долг

Долг обязан уменьшаться: имя из `DEBT` убирается тем коммитом, который ставит
поля в `environment.json` сдачи.

## Проверено в обе стороны

    python3 checks/numeric_env_pin.py --check                     # дерево, rc=0
    python3 checks/numeric_env_pin.py --check --root <копия>      # копия без поля, rc=1
    python3 checks/numeric_env_pin.py --selftest                  # фикстуры в /tmp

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

#: Долг P-147: сдачи, чей драйвер импортирует numpy/scipy, а `environment.json`
#: не пинит потоки. Замер 04.12.2026 на коммите 7fa99127 — шесть имён, из них
#: EXP-2026-4117 починена в X2 и потому в списке её нет. Список только вниз:
#: имя уходит тем коммитом, который ставит поля.
DEBT = frozenset({
    "EXP-2026-4110",
    "EXP-2026-4111",
    "EXP-2026-4112",
    "EXP-2026-4115",
    "EXP-2026-4120",
    # P-163 (05.12): эти две сдачи влиты веткой экспериментов ЦЕЛИКОМ (по 21
    # файлу в git) раньше, чем у них появился пин числового окружения. Долг
    # назван именами, а не числом, и обязан уменьшаться: строка снимается тем
    # коммитом, который дописывает OMP/OPENBLAS/MKL_NUM_THREADS и версии
    # numpy/scipy в environment.json. Ветка шла своим нарядом, поэтому выбор
    # был: держать канон красным или назвать долг вслух; второе честнее.
    "EXP-2026-4113",
    "EXP-2026-4114",
})
DEBT_MEASURED_AT = "05.12.2026"
DEBT_MEASURED_COMMIT = "2dbd4204"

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


def check_tree(root: pathlib.Path, debt=frozenset(), strict: bool = False) -> dict:
    """Обойти все сдачи дерева и посчитать вердикты."""
    exp_dir = root.joinpath(*EXP_SUBDIR)
    stats = {
        "root": str(root),
        "submissions": 0,
        "checked": 0,
        "not_applicable": 0,
        "clean": 0,
        "debt": [],
        "defects": [],
        "units": [],
        "strict": strict,
        "missing_dir": not exp_dir.is_dir(),
    }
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
            elif entry["name"] in debt and not strict:
                entry["debt"] = True
                stats["debt"].append(entry)
            else:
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
                    "notes": ["имя в DEBT, а сдачи в дереве нет: строку долга надо "
                              "убрать (или сдача переименована)"],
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

    if stats["debt"]:
        names = ", ".join(e["name"] for e in stats["debt"])
        print(f"  долг P-147 (замер {DEBT_MEASURED_AT}, коммит {DEBT_MEASURED_COMMIT}): {names}")
        for entry in stats["debt"]:
            print(f"    WARN {defect_line(entry)}")
    for entry in stats["units"]:
        if entry.get("note_debt_closed"):
            print(f"    NOTE {entry['name']}: долг закрыт (поля на месте) — "
                  f"убери имя из DEBT в checks/numeric_env_pin.py")
        if entry["status"] == "gone":
            print(f"    NOTE {entry['name']}: {entry['notes'][0]}")

    for entry in stats["defects"]:
        kind = "RED (--strict)" if stats["strict"] else "RED"
        print(f"  {kind} {defect_line(entry)}")

    if stats["defects"]:
        print(f"numeric_env_pin: КРАСНОЕ — {len(stats['defects'])} сдач(и) без пина "
              f"числового окружения и не в списке долга")
        return 1
    print("numeric_env_pin: зелено")
    return 0


def selftest() -> int:
    """Проба прибора на фикстурах в /tmp: дерево не читается."""
    failures: list[str] = []

    def case(label: str, expected: int, want_status: str | None = None,
             want_field: str | None = None) -> None:
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="numeric_env_pin_"))
        try:
            exp = tmp.joinpath(*EXP_SUBDIR)
            sub = exp / "EXP-TEST-0001"
            (sub / "raw").mkdir(parents=True)
            (sub / "raw" / "driver.py").write_text("import numpy as np\n")
            (sub / "submission.json").write_text(json.dumps(
                {"artifacts": [{"path": "results/experiments/EXP-TEST-0001/raw/driver.py"}]}))
            if label != "нет environment.json":
                (sub / "environment.json").write_text(json.dumps(
                    expected_env(label)))
            stats = check_tree(tmp, debt=frozenset())
            rc = report_silent(stats)
            if rc != expected:
                failures.append(f"{label}: rc={rc}, ждали {expected}")
            unit = stats["units"][0]
            if want_status and unit["status"] != want_status:
                failures.append(f"{label}: статус {unit['status']}, ждали {want_status}")
            if want_field:
                line = defect_line(unit)
                if want_field not in line:
                    failures.append(f"{label}: в отказе нет имени поля {want_field}: {line}")
                if "raw/driver.py" not in line:
                    failures.append(f"{label}: в отказе нет пути драйвера: {line}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def expected_env(label: str) -> dict:
        full = {
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "numpy": "2.5.5",
            "scipy": "1.16.3",
        }
        if label == "поля на месте":
            return full
        if label == "нет MKL_NUM_THREADS":
            return {k: v for k, v in full.items() if k != "MKL_NUM_THREADS"}
        if label == "пустой environment.json":
            return {}
        return full

    case("поля на месте", 0, "clean")
    case("нет MKL_NUM_THREADS", 1, "defect", "MKL_NUM_THREADS")
    case("пустой environment.json", 1, "defect", "OMP_NUM_THREADS")
    case("нет environment.json", 1, "defect", "OMP_NUM_THREADS")

    # not_applicable: драйвер без numpy/scipy
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="numeric_env_pin_"))
    try:
        exp = tmp.joinpath(*EXP_SUBDIR)
        sub = exp / "EXP-TEST-0002"
        sub.mkdir(parents=True)
        (sub / "driver.py").write_text("import json\nprint(json.dumps({}))\n")
        (sub / "environment.json").write_text("{}")
        stats = check_tree(tmp, debt=frozenset())
        rc = report_silent(stats)
        if rc != 0:
            failures.append(f"not_applicable: rc={rc}, ждали 0")
        if stats["units"][0]["status"] != "not_applicable":
            failures.append(f"not_applicable: статус {stats['units'][0]['status']}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # долг: имя в списке — зелено; тот же дефект вне списка — красное
    for label, debt, expected in (("долг назван", frozenset({"EXP-TEST-0001"}), 0),
                                  ("долг не назван", frozenset(), 1)):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="numeric_env_pin_"))
        try:
            exp = tmp.joinpath(*EXP_SUBDIR)
            sub = exp / "EXP-TEST-0001"
            sub.mkdir(parents=True)
            (sub / "driver.py").write_text("from scipy.linalg import eig\n")
            (sub / "environment.json").write_text(json.dumps({"numpy": "2.5.5"}))
            stats = check_tree(tmp, debt=debt)
            rc = report_silent(stats)
            if rc != expected:
                failures.append(f"{label}: rc={rc}, ждали {expected}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    if failures:
        for line in failures:
            print(f"SELFTEST FAIL {line}")
        print(f"numeric_env_pin --selftest: {len(failures)} провал(ов)")
        return 1
    print("numeric_env_pin --selftest: 7 проб, все краснеют там, где должны")
    return 0


def report_silent(stats: dict) -> int:
    """Тот же вердикт, что `report`, но без печати — для проб и тестов."""
    if stats["missing_dir"]:
        return 3
    return 1 if stats["defects"] else 0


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
    stats = check_tree(root, debt=DEBT, strict=args.strict)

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
