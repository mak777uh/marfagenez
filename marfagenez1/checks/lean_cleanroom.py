#!/usr/bin/env python3
"""checks/lean_cleanroom.py — чистая пересборка модуля из того, что лежит в git.

## Зачем

`#print axioms` (`checks/lean_axioms.py`) и доверенная база (`checks/lean_tcb.py`)
отвечают на вопрос «на чём стоит доказательство». Оба смотрят в каталог агента:
в нём же лежит `laws/.lake` — собранное раньше, собранное из того, что агент
правил по дороге. Классический дефект внешних обзоров (AutoformBench,
Paper2Lean §5.2) ровно на этой границе: результат проходит проверку в том
окружении, где родился, и **не воспроизводится из git**. Зелёный `lake build`
тут не помогает: он собирает то, что уже лежит в кэше, и о том, что в коммите
лежит другое, не узнает.

## Что делает (три шага, каждый печатается)

1. **Источник.** `git archive HEAD laws | tar -x` в отдельный каталог: в чистый
   каталог попадает только закоммиченное. Отдельно проверяется, что
   `laws/lean-toolchain` и `laws/lake-manifest.json` попали в архив и что их
   содержимое **побайтово совпадает** с рабочим деревом. Расхождение — красное
   с отдельной причиной «собираем не то, что лежит у агента»: незакоммиченная
   правка пина означает, что чистая сборка проверит не тот коммит, который
   агент считает своим.
2. **Зависимости.** `.lake/packages` — симлинк на общий магазин
   `/root/lean/medium/.lake/packages` (устройство магазина — `tools/lake_cache.sh`).
   Сеть запрещена: репозитории не качаются. Это **единственное**, что берётся не
   из git, и печатается это явно — «не из git: пакеты по пинам манифеста», с
   проверкой, что каждый пакет из `lake-manifest.json` в магазине есть.
3. **Сборка и аксиомы.** `lake build <модуль>`, затем `lake env lean` с
   `#print axioms` для каждой теоремы модуля. В отчёте: rc сборки, набор
   аксиом, число `sorryAx`, главная теорема модуля. Если источник не тот (шаг 1
   красный), сборка не запускается вовсе: минуты на проверку не того коммита
   ничего не докажут.

## Вердикт

`LEAN_CLEANROOM_GREEN` — сборка rc=0 и каждая теорема модуля опирается только
на `propext`, `Classical.choice`, `Quot.sound` (тот же список, что у
`checks/lean_axioms.py`; здесь он импортируется, а не переписывается).
Иначе `LEAN_CLEANROOM_RED` с причинами, rc=1.

## Использование

    python3 checks/lean_cleanroom.py --module Medium.Dq7ChainSpectral
    python3 checks/lean_cleanroom.py --file laws/Medium/Dq7ChainSpectral.lean --workdir /tmp/cleanroom-real
    python3 checks/lean_cleanroom.py --module Medium.Dq7ChainSpectral --json
    python3 checks/lean_cleanroom.py --selftest      # без Lean и без сети

Главная теорема: `--main <полное имя>`, иначе теорема, чьё имя совпадает с
именем модуля, иначе — последняя объявленная в файле (печатается, какая взята).
Вердикт при этом считается по ВСЕМ теоремам модуля: `sorry`, спрятанный в
лемме, доходит до главной через `sorryAx` и без выбора не пропадает.

## Границы

Полный прогон требует собранного магазина пакетов и минут времени, поэтому в
гейт он **не** поставлен: в `preflight` стоит только `--selftest`, а полный
прогон — ручной (или цикловый), как в §12.3 PROTOCOL.md «у проверки обязано
быть место, где она исполняется».

`--selftest` проверяет логику прибора, а не Lean: движок сборки/аксиом
инъектируется параметром, и подставной движок доказывает обе стороны на
временном репозитории-фикстуре (13 кейсов) — чистое дерево зелено, а
подложенный `sorryAx` (и в главной, и в неглавной лемме модуля), rc≠0 сборки,
rc≠0 аксиомного слоя, неизвестная константа, расхождение пинов, отсутствующий
магазин пакетов, модуль не из git и `--main` с именем, которого в модуле нет,
краснеют — каждый раз с названной причиной.
Настоящий `lake` этим не покрыт: selftest не отличает «lake собрал» от «lake
не смог» — он доказывает, что прибор правильно читает ответ движка.

## Что подтверждено живым прогоном (04.12.2026)

    python3 checks/lean_cleanroom.py --module Medium.Dq7ChainSpectral --workdir /tmp/cleanroom-real

`git archive HEAD laws` (138 .lean, пины совпали), симлинк на магазин (9 из 9
пакетов), `lake build` rc=0 за 223 с в каталоге, где не было ни одного olean
репозитория, 20 теорем модуля, `sorryAx` 0, аксиомы главной
`Medium.dq7_decomp_gb08` — `propext`; `LEAN_CLEANROOM_GREEN`. Сборка дешёвая
не по волшебству: сборка mathlib уже лежит в общем магазине пакетов, чистый
каталог компилирует только модули репозитория. Красная сторона там же: `--main`
с именем, которого в модуле нет, даёт `LEAN_CLEANROOM_RED` с названной
причиной — этот дефект (зелёное по имени, которое нечем проверить) и был
найден живым прогоном, а не selftest.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))

# Один список разрешённых аксиом и один разборщик вывода `#print axioms` на
# репозиторий: `checks/lean_axioms.py`. Вторая копия разошлась бы с первой
# ровно на премьер-апострофах и переносах списка.
from lean_axioms import (  # noqa: E402
    ALLOWED_AXIOMS,
    _find_lake,
    decl_names,
    parse_print_output,
)

LAWS = "laws"
PINS = ("laws/lean-toolchain", "laws/lake-manifest.json")
SHARED_PACKAGES = Path("/root/lean/medium/.lake/packages")
BUILD_TIMEOUT = 1800
AXIOMS_TIMEOUT = 900
LOG_TAIL = 25


@dataclass
class EngineResult:
    """Ответ движка: то, что прибор не имеет права выдумывать сам."""

    build_rc: int = 0
    build_seconds: float = 0.0
    axioms_rc: int = 0
    theorems: dict[str, list[str]] = field(default_factory=dict)
    unknown: list[str] = field(default_factory=list)
    log_tail: str = ""


@dataclass
class Report:
    module: str = ""
    file: str = ""
    workdir: str = ""
    source: dict = field(default_factory=dict)
    deps: dict = field(default_factory=dict)
    build: dict = field(default_factory=dict)
    axioms: dict = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    @property
    def green(self) -> bool:
        return not self.problems

    @property
    def verdict(self) -> str:
        return "LEAN_CLEANROOM_GREEN" if self.green else "LEAN_CLEANROOM_RED"


def module_of_file(name: str) -> str:
    """`laws/Medium/X.lean` -> `Medium.X`."""
    rel = name.replace("\\", "/").strip()
    if rel.startswith(LAWS + "/"):
        rel = rel[len(LAWS) + 1:]
    if rel.endswith(".lean"):
        rel = rel[:-5]
    return rel.replace("/", ".")


def file_of_module(module: str) -> str:
    """`Medium.Dq7ChainSpectral` -> `laws/Medium/Dq7ChainSpectral.lean`."""
    return LAWS + "/" + module.replace(".", "/") + ".lean"


def archive_source(repo: Path, workdir: Path) -> tuple[list[str], dict]:
    """Шаг 1: только то, что в git. Возвращает (нарушения, сведения)."""
    problems: list[str] = []
    info: dict = {}
    proc = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=tar", "HEAD", LAWS],
        capture_output=True,
    )
    if proc.returncode != 0:
        tail = proc.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
        return [f"git archive HEAD {LAWS}: rc={proc.returncode} — {chr(10).join(tail)}"], info
    extract = subprocess.run(["tar", "-x", "-C", str(workdir)], input=proc.stdout,
                             capture_output=True)
    if extract.returncode != 0:
        tail = extract.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
        problems.append(f"tar -x в {workdir}: rc={extract.returncode} — {chr(10).join(tail)}")

    laws = workdir / LAWS
    if not laws.is_dir():
        problems.append(f"в архиве HEAD нет каталога {LAWS}/ — распаковывать нечего")
        return problems, info
    lean = sorted(p for p in laws.rglob("*.lean") if ".lake" not in p.parts)
    info["lean_files"] = len(lean)
    info["archive_bytes"] = len(proc.stdout)

    for rel in PINS:
        archived = laws / rel.split("/", 1)[1]
        live = repo / rel
        if not archived.is_file():
            problems.append(f"{rel}: в архив HEAD не попал — пин собирается не из коммита")
            continue
        if not live.is_file():
            problems.append(f"{rel}: есть в коммите, но нет в рабочем дереве")
            continue
        if archived.read_bytes() != live.read_bytes():
            problems.append(
                f"{rel}: рабочее дерево отличается от архивного — "
                "собираем не то, что лежит у агента"
            )
        info[rel] = archived.read_text(encoding="utf-8", errors="replace")

    toolchain = laws / "lean-toolchain"
    if toolchain.is_file():
        lines = toolchain.read_text(encoding="utf-8", errors="replace").strip().splitlines()
        info["toolchain"] = lines[0] if lines else ""
    info["package_names"] = manifest_packages(laws / "lake-manifest.json", problems)
    info["pins_match"] = not any("рабочее дерево отличается" in p for p in problems)
    return problems, info


def manifest_packages(path: Path, problems: list[str]) -> list[str]:
    """Имена пакетов из архивного манифеста: по ним сверяется магазин."""
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        problems.append(f"laws/lake-manifest.json: не читается — {exc}")
        return []
    entries = data.get("packages") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        problems.append("laws/lake-manifest.json: нет списка packages")
        return []
    return [str(e.get("name")) for e in entries if isinstance(e, dict) and e.get("name")]


def stage_packages(workdir: Path, shared: Path, names: list[str]) -> tuple[list[str], dict]:
    """Шаг 2: единственное, что не из git. Симлинк на общий магазин, без сети."""
    problems: list[str] = []
    info: dict = {"shared": str(shared), "linked": False, "missing": []}
    target = workdir / LAWS / ".lake" / "packages"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or target.exists():
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        else:
            target.unlink()
    if not shared.is_dir():
        problems.append(
            f"общего магазина пакетов {shared} нет — сборка потянула бы сеть, а сеть запрещена"
        )
        return problems, info
    os.symlink(shared.resolve(), target)
    info["linked"] = True
    if names:
        missing = [n for n in names if not (shared / n).is_dir()]
        info["missing"] = missing
        if missing:
            problems.append(
                "в магазине нет пакетов из манифеста: " + ", ".join(missing)
                + " — сборка потребовала бы сети, а сеть запрещена"
            )
    info["packages"] = len(names)
    return problems, info


def pick_main(module: str, names: list[str], override: str | None) -> tuple[str, str]:
    """Какая теорема считается главной и по какому правилу она выбрана."""
    if override:
        return override, "--main"
    short = re.sub(r"[^a-z0-9]", "", module.rsplit(".", 1)[-1].lower())
    for name in names:
        if re.sub(r"[^a-z0-9]", "", name.rsplit(".", 1)[-1].lower()) == short:
            return name, "по имени модуля"
    if names:
        return names[-1], "последняя объявленная (модуль не назвал главную; --main переопределяет)"
    return "", "нет теорем"


def engine_problems(module: str, names: list[str], result: EngineResult) -> list[str]:
    """Причины красного, которые приносит движок. Чистая функция — её и судит selftest."""
    problems: list[str] = []
    if result.build_rc != 0:
        problems.append(
            f"lake build {module}: rc={result.build_rc} — "
            "из одних закоммиченных файлов модуль не собирается"
        )
    if not names:
        problems.append(f"в {module} не нашлось ни одной теоремы — #print axioms не о чем спросить")
        return problems
    if result.axioms_rc != 0:
        problems.append(f"lake env lean (#print axioms): rc={result.axioms_rc}")
    for name in result.unknown:
        problems.append(f"#print axioms: неизвестная константа {name}")
    for name in names:
        if name not in result.theorems:
            problems.append(f"нет вывода #print axioms для {name}")
            continue
        extra = [a for a in result.theorems[name] if a not in ALLOWED_AXIOMS]
        if extra:
            problems.append(
                f"{name} опирается на аксиомы вне разрешённого набора: {', '.join(extra)}"
            )
    return problems


def real_engine(workdir: Path, module: str, names: list[str],
                build_timeout: int = BUILD_TIMEOUT) -> EngineResult:
    """Настоящий движок: `lake build` и `lake env lean` в чистом каталоге."""
    laws = workdir / LAWS
    lake = _find_lake()
    result = EngineResult()
    started = time.time()
    try:
        build = subprocess.run(
            [lake, "build", module], cwd=laws, capture_output=True, text=True,
            timeout=build_timeout,
        )
    except subprocess.TimeoutExpired:
        result.build_rc = 124
        result.build_seconds = time.time() - started
        result.log_tail = f"таймаут сборки {build_timeout}с"
        return result
    result.build_rc = build.returncode
    result.build_seconds = round(time.time() - started, 1)
    result.log_tail = "\n".join((build.stdout + "\n" + build.stderr).splitlines()[-LOG_TAIL:])
    if result.build_rc != 0 or not names:
        return result

    probe = workdir / "axioms_probe.lean"
    probe.write_text(
        f"import {module}\n" + "".join(f"#print axioms {n}\n" for n in names),
        encoding="utf-8",
    )
    try:
        axioms = subprocess.run(
            [lake, "env", "lean", str(probe)], cwd=laws, capture_output=True, text=True,
            timeout=AXIOMS_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        result.axioms_rc = 124
        return result
    result.axioms_rc = axioms.returncode
    seen, unknown = parse_print_output(axioms.stdout + "\n" + axioms.stderr)
    result.theorems = seen
    result.unknown = unknown
    if axioms.returncode != 0 or unknown:
        result.log_tail += "\n" + "\n".join(
            line for line in (axioms.stdout + "\n" + axioms.stderr).splitlines()
            if "error" in line.lower() or "Unknown" in line
        )[-2000:]
    return result


def cleanroom(repo: Path, module: str, workdir: Path,
              engine=real_engine, shared: Path = SHARED_PACKAGES,
              main: str | None = None) -> Report:
    """Три шага над чистым каталогом. Движок — параметр: его подставляет selftest."""
    report = Report(module=module, file=file_of_module(module), workdir=str(workdir))
    workdir.mkdir(parents=True, exist_ok=True)
    source_problems, report.source = archive_source(repo, workdir)
    report.problems += source_problems

    deps_problems, report.deps = stage_packages(
        workdir, shared, report.source.get("package_names", []))
    report.problems += deps_problems

    laws = workdir / LAWS
    target = laws / report.file[len(LAWS) + 1:]
    names = decl_names(laws, [target]) if target.is_file() else []
    if not target.is_file():
        report.problems.append(f"{report.file}: в чистом каталоге нет — модуль не из git")

    chosen, how = pick_main(module, names, main)
    # Названная главная теорема обязана быть объявлена: иначе --main уводит
    # вердикт в зелёное по имени, которого в модуле нет (найдено живым прогоном).
    if chosen and chosen not in names:
        shown = ", ".join(names[:6]) + (f" и ещё {len(names) - 6}" if len(names) > 6 else "")
        report.problems.append(
            f"главная теорема {chosen} не объявлена в {report.file} — "
            f"--main называет не то имя (в модуле: {shown or 'ни одной'})"
        )

    if source_problems:
        # Собирать нечего: в чистом каталоге не тот источник. Минуты сборки
        # потрачены были бы на проверку не того коммита.
        report.build = {"rc": None, "seconds": 0.0, "module": module, "log_tail": ""}
        report.axioms = {"main": chosen, "main_how": how, "main_axioms": [],
                         "theorems": len(names), "unknown": [], "sorryAx": 0,
                         "theorems_with_sorryAx": 0, "axioms_rc": None}
        report.problems.append(
            "сборка и #print axioms не запускались: источник не тот (см. причины шага 1)")
        return report

    result = engine(workdir, module, names)

    report.build = {
        "rc": result.build_rc,
        "seconds": result.build_seconds,
        "module": module,
        "log_tail": result.log_tail,
    }
    main_axioms = list(result.theorems.get(chosen, [])) if chosen else []
    report.axioms = {
        "main": chosen,
        "main_how": how,
        "main_axioms": main_axioms,
        "theorems": len(names),
        "unknown": list(result.unknown),
        "sorryAx": main_axioms.count("sorryAx"),
        "theorems_with_sorryAx": sum(
            1 for n in names if "sorryAx" in result.theorems.get(n, [])),
        "axioms_rc": result.axioms_rc,
    }
    report.problems += engine_problems(module, names, result)
    return report


def print_report(report: Report) -> None:
    src, deps, build, ax = report.source, report.deps, report.build, report.axioms
    print("=== 1. источник: только то, что в git ===")
    print(f"  git archive HEAD {LAWS} -> {report.workdir}/{LAWS}: "
          f"{src.get('lean_files', 0)} .lean файлов, {src.get('archive_bytes', 0)} байт архива")
    print(f"  из git: laws/lean-toolchain = {src.get('toolchain') or 'НЕТ В АРХИВЕ'}")
    print(f"  из git: laws/lake-manifest.json = {len(src.get('package_names', []))} пакетов")
    print("  пины в архиве совпадают с рабочим деревом"
          if src.get("pins_match") else
          "  ПИНЫ РАСХОДЯТСЯ с рабочим деревом (подробности в причинах ниже)")

    print("=== 2. зависимости: не из git ===")
    print(f"  не из git: пакеты по пинам манифеста — .lake/packages -> {deps.get('shared')}"
          f" ({deps.get('packages', 0)} пакетов манифеста, "
          f"нет в магазине: {len(deps.get('missing', []))})")
    print("  сеть не использовалась: репозитории не качаются" if deps.get("linked") else
          "  СИМЛИНК НЕ СОЗДАН: магазина пакетов нет")

    print("=== 3. сборка и аксиомы: чистый каталог ===")
    if build.get("rc") is None:
        print(f"  lake build {build.get('module')}: не запускалась (источник не тот)")
    else:
        print(f"  lake build {build.get('module')}: rc={build.get('rc')} "
              f"({build.get('seconds')}с)")
    print(f"  главная теорема: {ax.get('main') or 'НЕТ'} ({ax.get('main_how')})")
    print(f"  аксиомы главной: {', '.join(ax.get('main_axioms') or []) or 'нет'}")
    print(f"  sorryAx в главной: {ax.get('sorryAx')}; "
          f"теорем в модуле: {ax.get('theorems')}, из них с sorryAx: {ax.get('theorems_with_sorryAx')}")
    print(f"  разрешено: {', '.join(sorted(ALLOWED_AXIOMS))}")

    if report.problems:
        print()
        for problem in report.problems:
            print(f"  ПРИЧИНА: {problem}")
    print()
    print(report.verdict)


def selftest() -> int:
    """Обе стороны на временном репозитории-фикстуре: без Lean и без сети."""
    ok = bad = 0

    def chk(name: str, condition: bool) -> None:
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    def git(repo: Path, *args: str) -> None:
        subprocess.run(
            ["git", "-C", str(repo), "-c", "user.name=selftest",
             "-c", "user.email=selftest@example.invalid", "-c", "commit.gpgsign=false",
             *args], capture_output=True, check=True)

    with tempfile.TemporaryDirectory(prefix="lean-cleanroom-") as tmp:
        base = Path(tmp)
        repo = base / "repo"
        (repo / LAWS / "Medium").mkdir(parents=True)
        (repo / LAWS / "Medium" / "Clean.lean").write_text(
            "namespace Medium\n"
            "theorem clean : True := trivial\n"
            "theorem helper : 1 = 1 := rfl\n"
            "end Medium\n", encoding="utf-8")
        (repo / LAWS / "lean-toolchain").write_text(
            "leanprover/lean4:v4.36.0-rc2\n", encoding="utf-8")
        manifest = {"version": "1.3.0",
                    "packages": [{"name": "mathlib", "rev": "0" * 40}]}
        (repo / LAWS / "lake-manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8")
        git(repo, "init", "-q")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "selftest fixture")

        shared = base / "shared"
        (shared / "mathlib").mkdir(parents=True)

        clean = {
            "Medium.clean": ["propext", "Classical.choice", "Quot.sound"],
            "Medium.helper": [],
        }

        def fake(theorems: dict | None = None, build_rc: int = 0, axioms_rc: int = 0,
                 unknown: list | None = None):
            def engine(workdir: Path, module: str, names: list[str]) -> EngineResult:
                return EngineResult(
                    build_rc=build_rc, build_seconds=0.0, axioms_rc=axioms_rc,
                    theorems=dict(theorems if theorems is not None else clean),
                    unknown=list(unknown or []), log_tail="selftest")
            return engine

        # (а) чистое дерево + rc=0 + разрешённые аксиомы -> GREEN
        good = cleanroom(repo, "Medium.Clean", base / "w-clean",
                         engine=fake(), shared=shared)
        chk("чистый модуль из git + rc=0 + разрешённые аксиомы -> GREEN",
            good.green and good.verdict == "LEAN_CLEANROOM_GREEN")
        chk("главная теорема найдена по имени модуля",
            good.axioms.get("main") == "Medium.clean")
        chk("шаг 1: пины сравнены и совпали",
            good.source.get("pins_match") is True
            and good.source.get("lean_files") == 1)
        chk("шаг 2: магазин пакетов подключён симлинком",
            good.deps.get("linked") is True
            and (base / "w-clean" / LAWS / ".lake" / "packages").is_symlink())

        # (б) подложенный sorryAx -> RED с названной аксиомой
        sorry = dict(clean)
        sorry["Medium.clean"] = ["sorryAx"]
        injected = cleanroom(repo, "Medium.Clean", base / "w-sorry",
                             engine=fake(theorems=sorry), shared=shared)
        chk("подложенный sorryAx в главной -> RED и аксиома названа",
            not injected.green and "sorryAx" in " ".join(injected.problems))

        # (б2) sorryAx в лемме, не в главной: доходит через вердикт по всем теоремам
        hidden = dict(clean)
        hidden["Medium.helper"] = ["sorryAx"]
        sneaky = cleanroom(repo, "Medium.Clean", base / "w-hidden",
                           engine=fake(theorems=hidden), shared=shared)
        chk("sorryAx в неглавной лемме модуля -> RED",
            not sneaky.green and "Medium.helper" in " ".join(sneaky.problems))

        # (в) движок вернул rc != 0 -> RED
        broken = cleanroom(repo, "Medium.Clean", base / "w-build",
                           engine=fake(theorems={}, build_rc=3), shared=shared)
        chk("сборка rc=3 -> RED с rc в причине",
            not broken.green and "rc=3" in " ".join(broken.problems))

        # (в2) сборка зелёная, аксиомный слой упал
        noax = cleanroom(repo, "Medium.Clean", base / "w-axiomsrc",
                         engine=fake(theorems={}, axioms_rc=1), shared=shared)
        chk("аксиомный слой rc=1 -> RED",
            not noax.green and "#print axioms" in " ".join(noax.problems))

        # (в3) движок не назвал главную теорему
        unknown = cleanroom(repo, "Medium.Clean", base / "w-unknown",
                            engine=fake(theorems={"Medium.helper": []},
                                        unknown=["Medium.clean"]), shared=shared)
        chk("нет вывода для теоремы -> RED и имя названо",
            not unknown.green and "Medium.clean" in " ".join(unknown.problems))

        # (г) пины в рабочем дереве отличаются от архивных -> RED отдельной причиной
        (repo / LAWS / "lean-toolchain").write_text(
            "leanprover/lean4:v4.99.0\n", encoding="utf-8")
        drifted = cleanroom(repo, "Medium.Clean", base / "w-pins",
                            engine=fake(), shared=shared)
        joined = " ".join(drifted.problems)
        chk("незакоммиченный пин -> RED с причиной «собираем не то, что лежит у агента»",
            not drifted.green and "не то, что лежит у агента" in joined)

        # (д) магазина пакетов нет -> RED: сеть запрещена, а не «соберём как-нибудь»
        (repo / LAWS / "lean-toolchain").write_text(
            "leanprover/lean4:v4.36.0-rc2\n", encoding="utf-8")
        nowhere = cleanroom(repo, "Medium.Clean", base / "w-nostore",
                            engine=fake(), shared=base / "no-such-store")
        chk("нет общего магазина пакетов -> RED про сеть",
            not nowhere.green and "сеть" in " ".join(nowhere.problems))

        # (е) модуля нет в коммите -> RED, а не зелёный по пустому месту
        ghost = cleanroom(repo, "Medium.Ghost", base / "w-ghost",
                          engine=fake(theorems={}), shared=shared)
        chk("модуль не из git -> RED",
            not ghost.green and "Medium.Ghost" in " ".join(ghost.problems))

        # (ж) --main называет теорему, которой в модуле нет -> RED, а не зелёный
        # по имени, которое нечем проверить (найдено живым прогоном 04.12)
        hollow = cleanroom(repo, "Medium.Clean", base / "w-hollow",
                           engine=fake(), shared=shared, main="Medium.nope")
        chk("--main называет несуществующую теорему -> RED",
            not hollow.green and "Medium.nope" in " ".join(hollow.problems))

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Чистая пересборка Lean-модуля из того, что в git")
    parser.add_argument("--module", help="имя модуля, напр. Medium.Dq7ChainSpectral")
    parser.add_argument("--file", help="или путь к файлу, напр. laws/Medium/X.lean")
    parser.add_argument("--main", help="полное имя главной теоремы (иначе по имени модуля)")
    parser.add_argument("--workdir", type=Path, default=None,
                        help="чистый каталог (по умолчанию временный)")
    parser.add_argument("--repo", type=Path, default=ROOT, help="репозиторий-источник")
    parser.add_argument("--packages", type=Path, default=SHARED_PACKAGES,
                        help="общий магазин пакетов (симлинк .lake/packages)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true",
                        help="обе стороны на фикстуре: без Lean и без сети")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    module = args.module or (module_of_file(args.file) if args.file else "")
    if not module:
        print("нужен --module или --file (или --selftest)", file=sys.stderr)
        return 2

    temporary = args.workdir is None
    if temporary:
        workdir = Path(tempfile.mkdtemp(prefix="lean-cleanroom-"))
    else:
        workdir = args.workdir
        workdir.mkdir(parents=True, exist_ok=True)

    report = cleanroom(args.repo, module, workdir, main=args.main,
                       shared=args.packages)
    if args.json:
        print(json.dumps({
            "verdict": report.verdict,
            "module": report.module,
            "file": report.file,
            "workdir": report.workdir,
            "source": report.source,
            "deps": report.deps,
            "build": report.build,
            "axioms": report.axioms,
            "problems": report.problems,
        }, ensure_ascii=False, indent=2))
    else:
        print_report(report)
    if temporary and not args.json:
        shutil.rmtree(workdir, ignore_errors=True)
    return 0 if report.green else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
