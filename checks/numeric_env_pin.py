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

## Правило, первый слой: поля в `environment.json`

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

## Правило, второй слой (M-143): пин в самом драйвере, ДО импорта

Запись в `environment.json` говорит, каким окружение БЫЛО, и ничего не делает с
рантаймом: сдача с полным манифестом и драйвером без пина по-прежнему считает
на всех доступных потоках, а различие видно только при перепрогоне. Поэтому:

    драйвер, импортирующий numpy/scipy, обязан выставить OMP_NUM_THREADS,
    OPENBLAS_NUM_THREADS, MKL_NUM_THREADS в os.environ ДО первого такого импорта

Проверка статическая, по AST (`driver_pin_report`), и сравнивает ПОЗИЦИИ
(строка, колонка). Признаются операторы с литеральным именем переменной:

    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.update({"OMP_NUM_THREADS": "1", ...})

Пин засчитывается, только если он стоит раньше по тексту **и** в той же или
объемлющей функции, что первый импорт: пин, спрятанный в `def main()` ниже
модульного `import numpy`, импорт уже не опережает — к моменту вызова `main`
BLAS давно выбрал потоки. Из того же правила следует и обратное ограничение,
названное вслух: пин на верхнем уровне, стоящий в тексте ПОСЛЕ функции, внутри
которой лежит импорт, тоже не засчитывается (позиции в разных областях не
сравнимы) — такой драйвер надо переписать, а не уговаривать прибор.

Проверяется НАЛИЧИЕ оператора, а не его значение: вопрос «одни ли потоки в
прогоне и в артефакте» решается прогоном, а не чтением кода. Имя, выставленное
нелитерально (`os.environ[name] = "1"`), засчитано быть не может и называется в
отказе — иначе «пин есть» означало бы «где-то что-то присвоено».

Отказ называет ФАЙЛ драйвера, СТРОКУ первого импорта и ОТСУТСТВУЮЩИЕ
переменные; имя, выставленное ПОСЛЕ импорта, называется отдельно — это не
пропуск, а пин мимо цели.

Драйвер, который не разбирается парсером, вердикта по второму слою не
получает: позицию пина измерить нечем. Это записывается примечанием, а не
прощается молча — и первый слой к такой сдаче применяется как обычно.

## Унаследованный долг назван, а не спрятан — и у каждого слоя свой список

Замер 04.12.2026 на коммите `7fa99127`: драйверы с numpy/scipy есть у шести
сдач, полей не было ни у одной. `EXP-2026-4117` починена работой X2 (поля), и
потому её нет в `DEBT`. Ещё пять — тот же класс дефекта (`P-147`), их починка
не входит в X2, и они внесены в `DEBT` по именам, а не числом: число скрывает,
КТО именно в долгу.

    в долге и всё ещё без пина → WARN, гейт зелёный (унаследованное не красит прогон)
    в долге, но уже с пином    → напоминание убрать имя из списка (и зелено)
    НЕ в долге и без пина      → RED: это новый дефект, а не наследство
    `--strict`                 → RED на любой дефект, включая долг

Второй слой замерен отдельно — 04.12.2026 на `0da39090`: пина в драйвере нет НИ
У ОДНОЙ из шести сдач, включая починенную по полям 4117. Поэтому `DEBT_DRIVER`
— шесть имён, и списки РАЗДЕЛЬНЫЕ: имя в `DEBT` (поля) не прощает отсутствие
пина в драйвере, и наоборот. Иначе один список долга прикрывал бы два разных
дефекта, и «мы это уже знаем» стало бы ответом на новый (P-148).

Долг обязан уменьшаться: имя из `DEBT` убирается тем коммитом, который ставит
поля в `environment.json` сдачи; имя из `DEBT_DRIVER` — тем, который ставит пин
в драйвер.

## Проверено в обе стороны

    python3 checks/numeric_env_pin.py --check                     # дерево, rc=0
    python3 checks/numeric_env_pin.py --check --root <копия>      # копия без поля, rc=1
    python3 checks/numeric_env_pin.py --check --root <копия>      # копия без пина в драйвере, rc=1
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
import ast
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

#: Долг P-147, первый слой: сдачи, чей драйвер импортирует numpy/scipy, а
#: `environment.json` не пинит потоки. Замер 04.12.2026 на коммите 7fa99127 —
#: шесть имён, из них EXP-2026-4117 починена в X2 и потому в списке её нет.
#: Список только вниз: имя уходит тем коммитом, который ставит поля.
DEBT = frozenset({
    "EXP-2026-4110",
    "EXP-2026-4111",
    "EXP-2026-4112",
    "EXP-2026-4115",
    "EXP-2026-4120",
})
DEBT_MEASURED_AT = "04.12.2026"
DEBT_MEASURED_COMMIT = "7fa99127"

#: Долг P-147, второй слой (M-143): сдачи, чей драйвер импортирует numpy/scipy и
#: себя НЕ пинит. Замер 04.12.2026 на коммите 0da39090 — шесть имён, и 4117
#: здесь есть: поля она записала, драйвер — нет. Список отдельный от DEBT.
DEBT_DRIVER = frozenset({
    "EXP-2026-4110",
    "EXP-2026-4111",
    "EXP-2026-4112",
    "EXP-2026-4115",
    "EXP-2026-4117",
    "EXP-2026-4120",
})
DEBT_DRIVER_MEASURED_AT = "04.12.2026"
DEBT_DRIVER_MEASURED_COMMIT = "0da39090"

#: Выключатель второго слоя. В дереве — True и только True: False ставит
#: `lab/tests/test_numeric_env_pin.py`, который копирует прибор, выключает
#: правило в копии и требует, чтобы `--selftest` копии покраснел. Если правило
#: выключено в самом дереве, `report` говорит это первой строкой, а `--strict`
#: красит прогон: выключить молча нельзя.
RULE_DRIVER_PIN = True

IMPORT_DOTTED = re.compile(r"^from\s+([A-Za-z_][A-Za-z0-9_.]*)\s+import\b")
IMPORT_PLAIN = re.compile(r"^import\s+(.+)$")

#: Фикстуры пробы: драйвер с пином до импорта, с пином после, без пина вовсе.
PINNED_DRIVER = (
    "import os\n"
    "os.environ.setdefault(\"OMP_NUM_THREADS\", \"1\")\n"
    "os.environ.setdefault(\"OPENBLAS_NUM_THREADS\", \"1\")\n"
    "os.environ.setdefault(\"MKL_NUM_THREADS\", \"1\")\n"
    "import numpy as np\n"
    "from scipy.linalg import eig\n"
)
UNPINNED_DRIVER = "import json\nimport numpy as np\nfrom scipy.linalg import eig\n"
LATE_PIN_DRIVER = (
    "import numpy as np\n"
    "import os\n"
    "os.environ[\"OMP_NUM_THREADS\"] = \"1\"\n"
    "os.environ[\"OPENBLAS_NUM_THREADS\"] = \"1\"\n"
    "os.environ[\"MKL_NUM_THREADS\"] = \"1\"\n"
)
FUNCTION_PIN_DRIVER = (
    "import os\n"
    "def main():\n"
    "    return run()\n"
    "def pin():\n"
    "    os.environ[\"OMP_NUM_THREADS\"] = \"1\"\n"
    "    os.environ[\"OPENBLAS_NUM_THREADS\"] = \"1\"\n"
    "    os.environ[\"MKL_NUM_THREADS\"] = \"1\"\n"
    "import numpy as np\n"
    "pin()\n"
    "main()\n"
)
UPDATE_PIN_DRIVER = (
    "import os\n"
    "os.environ.update({\"OMP_NUM_THREADS\": \"1\",\n"
    "                   \"OPENBLAS_NUM_THREADS\": \"1\",\n"
    "                   \"MKL_NUM_THREADS\": \"1\"})\n"
    "import numpy as np\n"
)
NONLITERAL_PIN_DRIVER = (
    "import os\n"
    "for _name in (\"OMP_NUM_THREADS\", \"OPENBLAS_NUM_THREADS\", \"MKL_NUM_THREADS\"):\n"
    "    os.environ[_name] = \"1\"\n"
    "import numpy as np\n"
)


# --------------------------------------------------------------- импорты
#
# Первый слой спрашивает «импортирует ли файл numpy/scipy» по строкам `import`:
# список драйверов сдачи решается манифестом и текстом, а не разбором, потому
# что файл с чужим синтаксисом всё равно остаётся драйвером (и его поля в
# `environment.json` нужны). Второй слой спрашивает «где именно» — там AST.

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


# --------------------------------------------------------------- пин в драйвере

def _is_os_environ(node: ast.AST) -> bool:
    """Узел — именно `os.environ` (а не `environ` из `from os import environ`)."""
    return (isinstance(node, ast.Attribute) and node.attr == "environ"
            and isinstance(node.value, ast.Name) and node.value.id == "os")


def _subscript_key(subscript: ast.Subscript) -> ast.AST:
    """Ключ подписки. До 3.9 он лежал в `ast.Index`, и обе формы надо понимать."""
    inner = subscript.slice
    index_cls = getattr(ast, "Index", None)
    if index_cls is not None and isinstance(inner, index_cls):   # pragma: no cover
        return inner.value
    return inner


def _literal_str(node: ast.AST | None) -> str | None:
    """Строка, если узел — строковый литерал; иначе None (имя не проверяемо)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


class _PinVisitor(ast.NodeVisitor):
    """Первый numsci-импорт и все выставления потоков — с позициями и областью.

    Позиция нужна, потому что вопрос не «есть ли пин», а «стоит ли он ДО
    импорта»; область (цепочка объемлющих функций) — потому что пин в `main()`
    ниже модульного импорта стоит в тексте раньше, а выполняется позже.
    """

    def __init__(self) -> None:
        self.scopes: list[str] = []
        self.imports: list[dict] = []
        self.pins: list[dict] = []
        self.notes: list[str] = []

    # -- области -----------------------------------------------------------
    def _visit_scope(self, node: ast.AST, label: str) -> None:
        self.scopes.append(label)
        self.generic_visit(node)
        self.scopes.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_scope(node, node.name)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_scope(node, node.name)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        self._visit_scope(node, "<lambda>")

    # -- импорты -----------------------------------------------------------
    def _record_import(self, node: ast.AST, modules: set[str]) -> None:
        hit = [lib for lib in NUMERIC_LIBS if lib in modules]
        if hit:
            self.imports.append({"pos": (node.lineno, node.col_offset),
                                 "libs": hit, "scopes": tuple(self.scopes)})

    def visit_Import(self, node: ast.Import) -> None:
        self._record_import(node, {alias.name.split(".")[0] for alias in node.names})
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level == 0 and node.module:
            self._record_import(node, {node.module.split(".")[0]})
        self.generic_visit(node)

    # -- выставления -------------------------------------------------------
    def _record_pin(self, node: ast.AST, name: str | None, form: str) -> None:
        if name is None:
            self.notes.append(f"строка {node.lineno}: {form} с нелитеральным именем — "
                              f"переменную не проверить, пин не засчитан")
            return
        if name not in THREAD_FIELDS:
            return                       # PATH/HOME и прочее к потокам BLAS не относятся
        self.pins.append({"name": name, "pos": (node.lineno, node.col_offset),
                          "scopes": tuple(self.scopes), "form": form})

    def visit_Assign(self, node: ast.Assign) -> None:
        for target in node.targets:
            if isinstance(target, ast.Subscript) and _is_os_environ(target.value):
                self._record_pin(node, _literal_str(_subscript_key(target)),
                                 "os.environ[...] =")
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        target = node.target
        if isinstance(target, ast.Subscript) and _is_os_environ(target.value):
            self._record_pin(node, _literal_str(_subscript_key(target)),
                             "os.environ[...] =")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        func = node.func
        if isinstance(func, ast.Attribute) and _is_os_environ(func.value):
            if func.attr == "setdefault" and node.args:
                self._record_pin(node, _literal_str(node.args[0]), "os.environ.setdefault")
            elif func.attr == "update" and node.args:
                for arg in node.args:
                    if isinstance(arg, ast.Dict):
                        for key in arg.keys:
                            self._record_pin(node, _literal_str(key), "os.environ.update")
                    else:
                        self.notes.append(
                            f"строка {node.lineno}: os.environ.update(...) без словаря-"
                            f"литерала — переменные не проверить, пин не засчитан")
        self.generic_visit(node)


def _precedes(pin: dict, import_scopes: tuple[str, ...],
              import_pos: tuple[int, int]) -> bool:
    """Пин стоит раньше импорта: та же или объемлющая функция И меньшая позиция."""
    scopes = pin["scopes"]
    if len(scopes) > len(import_scopes):
        return False                              # пин внутри вложенной функции
    if scopes != import_scopes[:len(scopes)]:
        return False                              # пин в чужой области
    return pin["pos"] < import_pos


def driver_pin_report(source: str) -> dict | None:
    """Вердикт второго слоя по одному файлу драйвера.

    None — файл не импортирует numpy/scipy, правило к нему не применяется.
    Иначе — где первый импорт, что выставлено до него и чего не хватает.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"libs": [], "parsed": False, "import_line": None, "import_col": None,
                "pinned": [], "missing": [], "late": [],
                "notes": [f"не разбирается парсером ({exc.msg}, строка {exc.lineno}): "
                          f"позицию пина измерить нечем, второй слой не применён"]}

    visitor = _PinVisitor()
    visitor.visit(tree)
    if not visitor.imports:
        return None

    first = min(visitor.imports, key=lambda item: item["pos"])
    import_pos, import_scopes = first["pos"], first["scopes"]

    early: set[str] = set()
    late: set[str] = set()
    for pin in visitor.pins:
        if _precedes(pin, import_scopes, import_pos):
            early.add(pin["name"])
        else:
            late.add(pin["name"])

    return {
        "libs": first["libs"],
        "parsed": True,
        "import_line": import_pos[0],
        "import_col": import_pos[1],
        "pinned": [name for name in THREAD_FIELDS if name in early],
        "missing": [name for name in THREAD_FIELDS if name not in early],
        "late": [name for name in THREAD_FIELDS if name in late and name not in early],
        "notes": visitor.notes,
    }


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


def env_layer(submission: pathlib.Path, libs: list[str]) -> dict:
    """Первый слой: каких полей `environment.json` не хватает и почему."""
    wanted = list(THREAD_FIELDS) + list(libs)
    env_path = submission / "environment.json"
    name = env_path.name
    if not env_path.is_file():
        return {"missing": wanted, "notes": [f"нет файла {name}"], "fields": {}}
    text = env_path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return {"missing": wanted, "notes": [f"пустой файл {name}"], "fields": {}}
    try:
        env = json.loads(text)
    except ValueError as exc:
        return {"missing": wanted,
                "notes": [f"{name}: не читается как JSON ({exc})"], "fields": {}}
    if not isinstance(env, dict):
        return {"missing": wanted, "notes": [f"{name}: не объект JSON"], "fields": {}}
    found = {wanted_name: field_name(env, wanted_name) for wanted_name in wanted}
    missing = [wanted_name for wanted_name, actual in found.items() if actual is None]
    return {"missing": missing, "notes": [], "fields": found}


def driver_layer(root: pathlib.Path, drivers: list[pathlib.Path]) -> tuple[list[dict], list[str]]:
    """Второй слой: у кого пина нет — с адресом (файл, строка импорта, переменные)."""
    defects: list[dict] = []
    notes: list[str] = []
    if not RULE_DRIVER_PIN:
        return defects, notes
    for driver in drivers:
        rel = driver.relative_to(root).as_posix()
        report = driver_pin_report(driver.read_text(encoding="utf-8", errors="replace"))
        if report is None:
            notes.append(f"{rel}: строки `import` называют numpy/scipy, а разбор их не "
                         f"видит — пин в драйвере не проверен")
            continue
        if not report["parsed"]:
            notes.extend(f"{rel}: {note}" for note in report["notes"])
            continue
        if report["missing"]:
            defects.append({"driver": rel,
                            "line": report["import_line"],
                            "libs": report["libs"],
                            "missing": report["missing"],
                            "late": report["late"],
                            "notes": report["notes"]})
    return defects, notes


def check_submission(root: pathlib.Path, submission: pathlib.Path) -> dict:
    """Вердикт по одной сдаче. Ничего не печатает: печать — дело отчёта."""
    rel_dir = submission.relative_to(root).as_posix()
    entry = {
        "submission": rel_dir,
        "name": submission.name,
        "status": "not_applicable",
        "libs": [],
        "drivers": [],
        "numeric_drivers": [],
        "env_missing": [],
        "pin_defects": [],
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

    env = env_layer(submission, entry["libs"])
    entry["env_missing"] = env["missing"]
    entry["missing"] = env["missing"]          # имя поля — в отчёте первого слоя
    entry["notes"].extend(env["notes"])

    pin_defects, pin_notes = driver_layer(root, numeric)
    entry["pin_defects"] = pin_defects
    entry["notes"].extend(pin_notes)

    if not env["missing"] and not pin_defects:
        entry["status"] = "clean"
        entry["fields"] = env["fields"]
    else:
        entry["status"] = "defect"
    return entry


def check_tree(root: pathlib.Path, debt=frozenset(), strict: bool = False,
               debt_driver=None) -> dict:
    """Обойти все сдачи дерева и посчитать вердикты (долг — по слоям и по именам)."""
    if debt_driver is None:
        debt_driver = DEBT_DRIVER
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
        "rule_driver_pin": bool(RULE_DRIVER_PIN),
        "debt_driver_named": sorted(debt_driver),
        "missing_dir": not exp_dir.is_dir(),
    }
    if stats["missing_dir"]:
        return stats

    for submission in sorted(p for p in exp_dir.iterdir() if p.is_dir()):
        entry = check_submission(root, submission)
        stats["submissions"] += 1
        if entry["status"] == "not_applicable":
            stats["not_applicable"] += 1
            stats["units"].append(entry)
            continue

        stats["checked"] += 1
        has_env = bool(entry["env_missing"])
        has_pin = bool(entry["pin_defects"])
        in_debt_env = entry["name"] in debt
        in_debt_pin = entry["name"] in debt_driver
        if not has_env and not has_pin:
            entry["status"] = "clean"
            stats["clean"] += 1
            if in_debt_env:
                entry["note_env_debt_closed"] = True
            if in_debt_pin:
                entry["note_driver_debt_closed"] = True
        else:
            entry["debt_layers"] = [
                layer for layer, present, covered in
                (("environment.json", has_env, in_debt_env),
                 ("driver", has_pin, in_debt_pin))
                if present and covered]
            entry["free_layers"] = [
                layer for layer, present, covered in
                (("environment.json", has_env, in_debt_env),
                 ("driver", has_pin, in_debt_pin))
                if present and not covered]
            if not entry["free_layers"] and not strict:
                entry["status"] = "debt"
                stats["debt"].append(entry)
            else:
                entry["status"] = "defect"
                stats["defects"].append(entry)
        stats["units"].append(entry)

    # Имена долга проверяются на СВОЁМ дереве: на чужой копии (--root) сдач
    # EXP-2026-41xx нет по построению, и «долг исчез» было бы ложной записью.
    if root.resolve() == ROOT.resolve():
        present = {u["name"] for u in stats["units"]}
        for names, layer, attr in ((debt, "DEBT (поля environment.json)", "env"),
                                   (debt_driver, "DEBT_DRIVER (пин в драйвере)", "driver")):
            for name in sorted(names):
                if name in present:
                    continue
                stats["units"].append({
                    "submission": f"{EXP_SUBDIR[0]}/{EXP_SUBDIR[1]}/{name}",
                    "name": name,
                    "status": "gone",
                    "libs": [], "drivers": [], "numeric_drivers": [],
                    "env_missing": [], "pin_defects": [], "missing": [],
                    "notes": [f"имя в {layer}, а сдачи в дереве нет: строку долга "
                              f"надо убрать (или сдача переименована)"],
                    "debt_list": attr,
                })
    return stats


# --------------------------------------------------------------- отчёт

def defect_line(entry: dict) -> str:
    """Отказ первого слоя с адресом: имя поля И путь драйвера, который поля требует."""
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


def pin_defect_line(entry: dict, defect: dict) -> str:
    """Отказ второго слоя: файл драйвера, СТРОКА импорта И отсутствующие переменные."""
    libs = ", ".join(defect["libs"]) or "numpy/scipy"
    line = (f"{entry['name']}: драйвер {defect['driver']}:{defect['line']} импортирует "
            f"{libs}, а до импорта не выставляет в os.environ: "
            f"{', '.join(defect['missing'])}")
    if defect["late"]:
        line += (f"; после импорта выставлено: {', '.join(defect['late'])} — пин мимо "
                 f"цели: BLAS уже выбрал потоки")
    if defect.get("notes"):
        line += " (" + "; ".join(defect["notes"]) + ")"
    return line


def layer_lines(entry: dict) -> list[str]:
    """Все строки отказа сдачи, по обоим слоям."""
    lines: list[str] = []
    if entry.get("env_missing"):
        lines.append(defect_line(entry))
    for defect in entry.get("pin_defects") or []:
        lines.append(pin_defect_line(entry, defect))
    return lines


def report(stats: dict) -> int:
    if stats["missing_dir"]:
        print(f"numeric_env_pin: нет каталога {EXP_SUBDIR[0]}/{EXP_SUBDIR[1]} "
              f"в {stats['root']} — проверять нечего")
        return 3

    if not stats["rule_driver_pin"]:
        print("numeric_env_pin: правило второго слоя (пин в драйвере ДО импорта) "
              "ВЫКЛЮЧЕНО константой RULE_DRIVER_PIN — это видно, а не спрятано")

    print(f"numeric_env_pin: сдач {stats['submissions']}, "
          f"проверено {stats['checked']} (драйвер импортирует numpy/scipy), "
          f"not_applicable {stats['not_applicable']}")
    pinned = f"чисто {stats['clean']}"
    debt = f"унаследованный долг {len(stats['debt'])}"
    new = f"новых дефектов {len(stats['defects'])}"
    print(f"  {pinned}, {debt}, {new}")

    if stats["debt"]:
        named = ", ".join(e["name"] for e in stats["debt"])
        layers = sorted({layer for e in stats["debt"] for layer in e.get("debt_layers", [])})
        print(f"  долг P-147 (поля: замер {DEBT_MEASURED_AT}, коммит {DEBT_MEASURED_COMMIT}; "
              f"пин в драйвере: замер {DEBT_DRIVER_MEASURED_AT}, коммит "
              f"{DEBT_DRIVER_MEASURED_COMMIT}): {named}")
        print(f"    слои долга: {', '.join(layers)}")
        for entry in stats["debt"]:
            for layer_line in layer_lines(entry):
                print(f"    WARN {layer_line}")
    for entry in stats["units"]:
        if entry.get("note_env_debt_closed"):
            print(f"    NOTE {entry['name']}: долг по полям закрыт (поля на месте) — "
                  f"убери имя из DEBT в checks/numeric_env_pin.py")
        if entry.get("note_driver_debt_closed"):
            print(f"    NOTE {entry['name']}: долг по пину закрыт (драйвер пинит сам) — "
                  f"убери имя из DEBT_DRIVER в checks/numeric_env_pin.py")
        if entry["status"] == "gone":
            print(f"    NOTE {entry['name']}: {entry['notes'][0]}")

    for entry in stats["defects"]:
        kind = "RED (--strict)" if stats["strict"] else "RED"
        for layer_line in layer_lines(entry):
            print(f"  {kind} {layer_line}")

    if stats["defects"]:
        print(f"numeric_env_pin: КРАСНОЕ — {len(stats['defects'])} сдач(и) без пина "
              f"числового окружения и не в списке долга")
        return 1
    print("numeric_env_pin: зелено")
    return 0


def selftest() -> int:
    """Проба прибора на фикстурах в /tmp: дерево не читается."""
    failures: list[str] = []
    probes: list[str] = []

    def case(label: str, expected: int, want_status: str | None = None,
             want_text: tuple[str, ...] = (), *,
             driver: str = PINNED_DRIVER, env: dict | str | None = None,
             has_env: bool = True, debt=frozenset(), debt_driver=frozenset()) -> None:
        probes.append(label)
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="numeric_env_pin_"))
        try:
            exp = tmp.joinpath(*EXP_SUBDIR)
            sub = exp / "EXP-TEST-0001"
            (sub / "raw").mkdir(parents=True)
            (sub / "raw" / "driver.py").write_text(driver, encoding="utf-8")
            (sub / "submission.json").write_text(json.dumps(
                {"artifacts": [{"path": "results/experiments/EXP-TEST-0001/raw/driver.py"}]}),
                encoding="utf-8")
            if has_env:
                if isinstance(env, str):
                    env_text = env
                else:
                    env_text = json.dumps(expected_env() if env is None else env)
                (sub / "environment.json").write_text(env_text, encoding="utf-8")
            stats = check_tree(tmp, debt=debt, strict=False, debt_driver=debt_driver)
            rc = report_silent(stats)
            if rc != expected:
                failures.append(f"{label}: rc={rc}, ждали {expected}")
            unit = stats["units"][0]
            if want_status and unit["status"] != want_status:
                failures.append(f"{label}: статус {unit['status']}, ждали {want_status}")
            text = "\n".join(layer_lines(unit))
            for fragment in want_text:
                if fragment not in text:
                    failures.append(f"{label}: в отказе нет {fragment!r}: {text}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def expected_env() -> dict:
        return {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1", "numpy": "2.5.5", "scipy": "1.16.3"}

    # -- первый слой: поля --------------------------------------------------
    case("поля на месте", 0, "clean")
    case("нет MKL_NUM_THREADS", 1, "defect",
         ("MKL_NUM_THREADS", "raw/driver.py"),
         env={k: v for k, v in expected_env().items() if k != "MKL_NUM_THREADS"})
    case("пустой environment.json", 1, "defect", ("OMP_NUM_THREADS",), env={})
    case("нет environment.json", 1, "defect", ("OMP_NUM_THREADS",), has_env=False)
    case("пустой файл environment.json", 1, "defect", ("пустой файл",), env="")

    # -- второй слой: пин в драйвере ----------------------------------------
    case("пин до импорта", 0, "clean")
    case("пин после импорта", 1, "defect",
         ("raw/driver.py:1", "OMP_NUM_THREADS", "пин мимо цели"),
         driver=LATE_PIN_DRIVER)
    case("пина нет", 1, "defect",
         ("raw/driver.py:2", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
          "MKL_NUM_THREADS"),
         driver=UNPINNED_DRIVER)
    case("пин в функции ниже импорта", 1, "defect",
         ("raw/driver.py:8", "OMP_NUM_THREADS"), driver=FUNCTION_PIN_DRIVER)
    case("пин через update", 0, "clean", driver=UPDATE_PIN_DRIVER)
    case("пин нелитеральный", 1, "defect", ("нелитеральным",),
         driver=NONLITERAL_PIN_DRIVER)

    # -- долг по слоям: имя в одном списке не прощает другой слой -----------
    case("долг по полям назван", 0, "debt", env={}, debt=frozenset({"EXP-TEST-0001"}))
    case("долг по полям не назван", 1, "defect", env={}, debt=frozenset())
    case("долг по пину назван", 0, "debt", driver=UNPINNED_DRIVER,
         debt_driver=frozenset({"EXP-TEST-0001"}))
    case("долг по пину не назван", 1, "defect", driver=UNPINNED_DRIVER,
         debt_driver=frozenset())
    case("долг по полям не прощает пин", 1, "defect", driver=UNPINNED_DRIVER, env={},
         debt=frozenset({"EXP-TEST-0001"}))
    case("долг по пину не прощает поля", 1, "defect", driver=UNPINNED_DRIVER, env={},
         debt_driver=frozenset({"EXP-TEST-0001"}))

    # -- not_applicable -----------------------------------------------------
    probes.append("not_applicable")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="numeric_env_pin_"))
    try:
        exp = tmp.joinpath(*EXP_SUBDIR)
        sub = exp / "EXP-TEST-0002"
        sub.mkdir(parents=True)
        (sub / "driver.py").write_text("import json\nprint(json.dumps({}))\n",
                                       encoding="utf-8")
        (sub / "environment.json").write_text("{}", encoding="utf-8")
        stats = check_tree(tmp, debt=frozenset(), debt_driver=frozenset())
        rc = report_silent(stats)
        if rc != 0:
            failures.append(f"not_applicable: rc={rc}, ждали 0")
        if stats["units"][0]["status"] != "not_applicable":
            failures.append(f"not_applicable: статус {stats['units'][0]['status']}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if not RULE_DRIVER_PIN:
        # Правило выключено: проба обязана это заметить, а не пройти пустой.
        failures.append("правило второго слоя выключено (RULE_DRIVER_PIN=False): "
                        "положительные пробы ничего не значат")

    if failures:
        for line in failures:
            print(f"SELFTEST FAIL {line}")
        print(f"numeric_env_pin --selftest: {len(failures)} провал(ов)")
        return 1
    print(f"numeric_env_pin --selftest: {len(probes)} проб, все краснеют там, где должны")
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
    stats = check_tree(root, debt=DEBT, strict=args.strict, debt_driver=DEBT_DRIVER)

    if args.json:
        print(json.dumps(stats, ensure_ascii=False, indent=1, sort_keys=True))
        return report_silent(stats)
    if args.list:
        for entry in stats["units"]:
            env = ",".join(entry["env_missing"]) or "-"
            pin = ";".join(f"{d['driver']}:{d['line']} {','.join(d['missing'])}"
                           for d in entry["pin_defects"]) or "-"
            print(f"{entry['status']:<14} {entry['submission']} "
                  f"libs={entry['libs']} env_missing={env} pin_missing={pin}")
        print()
    rc = report(stats)
    if args.strict and not RULE_DRIVER_PIN:
        print("numeric_env_pin: --strict и правило второго слоя выключено — КРАСНОЕ")
        return 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
