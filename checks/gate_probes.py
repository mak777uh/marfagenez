#!/usr/bin/env python3
"""checks/gate_probes.py — у каждой проверки гейта есть подложенный дефект.

## Зачем

`--selftest` есть у десятков приборов, но никем не проверяется, что у проверки
ГЕЙТА проба существует. Правило проекта («каждая проверка обязана краснеть на
подложенном дефекте и зеленеть на чистом состоянии») держалось практикой, а не
прибором: три случая одного цикла показали цену — `design_queue` краснел от
чужой работы, `log_check` читал доказательство как притязание, `doc_numbers`
держался на несохранённой правке. Проверка без пробы краснеет не там и не тем,
и заметить это нечем.

## Что делает

Читает `run.sh` (строки `preflight_check <метка> <команда>` — то, что реально
исполняется перед тяжёлым гейтом), собирает ПРИБОРЫ (скрипт `checks/*.py` или
`tools/*.py`, для однострочников — метка) и для каждого требует объявленную
пробу двумя разрешёнными способами:

1. **`--selftest` в гейте** — прибор сам носит пару «дефект → красное»
   (проектное правило, проверяется его собственным selftest-ом);
2. **запись в `docs/GATE-PROBES.json`** — `{check, defect, expected,
   clean_command, defect_command}`: команда на чистом состоянии обязана дать
   rc=0, команда с подложенным дефектом — ненулевой.

Печатаются ДВЕ меры рядом, как у источника идеи (33 пробы на 32 гейта):

    проб объявлено N из M     — проба есть (selftest в гейте или запись);
    проб исполнено K из M     — проба ИСПОЛНЕНА прибором и записан исход.

Вторая мера не выводится из первой: объявленная проба — обещание, исполненная
— наблюдение с rc. `--run` исполняет пробы на одноразовой копии дерева
(`git worktree add --detach` в `/tmp`, копия для не-git фикстуры) и записывает
наблюдение в реестр. Копия одноразовая нарочно: проба мутирует дерево, и
делать это в общем чекауте нельзя.

## Долг и `DEBT_LIMIT`

Проверок без пробы в дереве много, и объявить их все одним коммитом нельзя —
это была бы не работа, а её имитация. Поэтому долг назван числом:
`DEBT_LIMIT` — измеренное на коммит `MEASURED_COMMIT` число приборов без
объявленной пробы. Правило «только вниз» исполняется прибором, а не памятью:

* необъявленных БОЛЬШЕ лимита → rc=1 (новая проверка пришла без пробы);
* необъявленных МЕНЬШЕ лимита → rc=1 (лимит обязан опуститься до измерения);
* равно → зелено.

Значит лимит нельзя «подкрутить»: и вверх, и вниз он краснеет.

## Использование

    python3 checks/gate_probes.py                 # гейт: обе меры, долг, rc
    python3 checks/gate_probes.py --json
    python3 checks/gate_probes.py --run           # исполнить пробы на копии
    python3 checks/gate_probes.py --run --only checks/doc_links.py
    python3 checks/gate_probes.py --selftest

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего (нет `run.sh`).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
REGISTRY_REL = pathlib.PurePosixPath("docs/GATE-PROBES.json")
SCHEMA = "gate-probes/v1"

#: Измеренное число приборов гейта без объявленной пробы на коммите
#: MEASURED_COMMIT. Только вниз: см. правило в docstring.
DEBT_LIMIT = 0  # 06.12.2026: последние два прибора без пробы закрыты, а не прощены.
# У `audit_append_only` и `guard_self_test` свои selftest'ы с ПОДЛОЖЕННЫМ дефектом
# (перезапись строки журнала; ошибка формата, пропавшая проверка протокола, незасеянный
# random) — они подключены к гейту, поэтому проба у них есть и спрашивается каждый прогон.
# Ноль — не «долга нет по объявлению», а «каждый прибор гейта приносит свою пробу».
# Лимит по-прежнему опускается только вниз.
MEASURED_AT = "2026-12-04"
#: Исторический факт: коммит, на котором долг 10 был измерен вручную
#: (`b957c1da` — приёмка сдачи `code-worker`). Заглушка `@…@` недопустима:
#: прибор печатал её в отчёте как «измерено на коммите @MEASURED_COMMIT@».
MEASURED_COMMIT = "b957c1da"

#: Метка, которую обязана напечатать команда подложенного дефекта. Она
#: доказывает, что дефект ДЕЙСТВИТЕЛЬНО подложен, а не что сломалась сама
#: команда: `sed` по исчезнувшему шаблону даёт ненулевой rc и выдал бы себя за
#: «проверка покраснела».
PLANTED = "PROBE_PLANTED"

CALL_RE = re.compile(r"^\s*preflight_check\s+(\S+)\s+(.+?)\s*$")
INSTRUMENT_RE = re.compile(r"((?:checks|tools)/[A-Za-z0-9_./-]+\.py)")
REQUIRED_PROBE_FIELDS = ("check", "defect", "expected", "clean_command", "defect_command")
MAX_CMD_SECONDS = 900


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(
        timespec="seconds").replace("+00:00", "Z")


# ---------------------------------------------------------------- разбор run.sh

def gate_calls(run_text: str) -> list[dict]:
    """Строки `preflight_check`, которые исполняются (комментарии не считаются)."""
    calls = []
    for lineno, line in enumerate(run_text.splitlines(), 1):
        code = line.split("#", 1)[0]
        match = CALL_RE.match(code)
        if not match:
            continue
        label, command = match.group(1), match.group(2)
        found = INSTRUMENT_RE.search(command)
        calls.append({
            "label": label,
            "command": command,
            "unit": found.group(1) if found else label,
            "selftest": "--selftest" in command,
            "line": lineno,
        })
    return calls


def units_of(calls: list[dict]) -> dict[str, dict]:
    units: dict[str, dict] = {}
    for call in calls:
        unit = units.setdefault(call["unit"], {"labels": [], "selftest": False,
                                                "commands": []})
        unit["labels"].append(call["label"])
        unit["commands"].append(call["command"])
        unit["selftest"] = unit["selftest"] or call["selftest"]
    return units


# ---------------------------------------------------------------- реестр

def load_registry(path: pathlib.Path) -> tuple[list[dict], list[str]]:
    if not path.is_file():
        return [], [f"нет реестра проб {path.name}: проба не объявлена ни одной записью"]
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [], [f"{path.name}: не читается как JSON ({exc})"]
    if not isinstance(raw, dict) or not isinstance(raw.get("probes"), list):
        return [], [f"{path.name}: нет списка probes"]
    probes: list[dict] = []
    problems: list[str] = []
    for index, probe in enumerate(raw["probes"]):
        if not isinstance(probe, dict):
            problems.append(f"{path.name}: запись {index} не объект")
            continue
        missing = [f for f in REQUIRED_PROBE_FIELDS
                   if not str(probe.get(f) or "").strip()]
        if missing:
            problems.append(f"{path.name}: запись {probe.get('check') or index} "
                            f"без полей {missing} — это не проба")
            continue
        probes.append(probe)
    return probes, problems


def observed_ok(probe: dict) -> bool:
    seen = probe.get("observed") or {}
    clean = seen.get("clean_rc")
    defect = seen.get("defect_rc")
    if not isinstance(clean, int) or not isinstance(defect, int):
        return False
    return clean == 0 and defect != 0


# ---------------------------------------------------------------- оценка

def evaluate(units: dict[str, dict], probes: list[dict], debt_limit: int) -> dict:
    wired_probes = {}
    problems: list[str] = []
    for probe in probes:
        check = str(probe["check"]).strip()
        if check not in units:
            problems.append(f"запись реестра для {check} — такой проверки в гейте нет "
                            f"(мёртвая проба: реестр обещает больше гейта)")
            continue
        if check in wired_probes:
            problems.append(f"две записи реестра для {check}")
            continue
        wired_probes[check] = probe

    declared = {u for u, unit in units.items() if unit["selftest"]}
    declared |= set(wired_probes)
    executed = {u for u, probe in wired_probes.items() if observed_ok(probe)}
    unprobed = sorted(set(units) - declared)

    for unit, probe in sorted(wired_probes.items()):
        seen = probe.get("observed") or {}
        if not seen:
            continue
        if not observed_ok(probe):
            problems.append(
                f"{unit}: наблюдение не подтверждает пробу "
                f"(clean_rc={seen.get('clean_rc')}, defect_rc={seen.get('defect_rc')})")

    if len(unprobed) > debt_limit:
        problems.append(
            f"проверок без пробы {len(unprobed)} > DEBT_LIMIT {debt_limit}: "
            f"новая проверка обязана прийти со своей пробой — {unprobed[:5]}")
    elif len(unprobed) < debt_limit:
        problems.append(
            f"проверок без пробы {len(unprobed)} < DEBT_LIMIT {debt_limit}: "
            f"лимит обязан опуститься до {len(unprobed)} (только вниз)")

    return {
        "calls": sum(len(u["labels"]) for u in units.values()),
        "units": len(units),
        "declared": len(declared),
        "declared_selftest": len({u for u, unit in units.items() if unit["selftest"]}),
        "declared_registry": len(wired_probes),
        "executed": len(executed),
        "unprobed": len(unprobed),
        "unprobed_list": unprobed,
        "debt_limit": debt_limit,
        "problems": problems,
    }


def report(stats: dict, measured_at: str, measured_commit: str) -> None:
    print(f"gate_probes: строк гейта {stats['calls']}, приборов {stats['units']}")
    print(f"  проб объявлено {stats['declared']} из {stats['units']} "
          f"(selftest в гейте: {stats['declared_selftest']}, "
          f"записи реестра: {stats['declared_registry']})")
    print(f"  проб исполнено {stats['executed']} из {stats['units']} "
          f"(запись с машинным наблюдением: clean rc=0, дефект rc≠0)")
    print(f"  необъявленных (долг): {stats['unprobed']}, "
          f"DEBT_LIMIT = {stats['debt_limit']} "
          f"(измерено {measured_at} на {measured_commit})")
    if stats["unprobed_list"]:
        shown = ", ".join(stats["unprobed_list"][:12])
        tail = "" if stats["unprobed"] <= 12 else f" … +{stats['unprobed'] - 12}"
        print(f"  без пробы: {shown}{tail}")
    for problem in stats["problems"]:
        print(f"  FAIL: {problem}")


# ---------------------------------------------------------------- исполнение проб

IGNORED = shutil.ignore_patterns(".git", "__pycache__")


def make_copy(root: pathlib.Path, tmp: pathlib.Path):
    """Одноразовая копия дерева: (путь, способ, снимок). worktree — git, иначе copytree."""
    target = tmp / "tree"
    if (root / ".git").exists():
        proc = subprocess.run(
            ["git", "-C", str(root), "worktree", "add", "--detach", str(target), "HEAD"],
            capture_output=True, text=True, timeout=600)
        if proc.returncode != 0:
            raise RuntimeError(f"git worktree add не удался: {proc.stderr[-300:]}")
        return target, "git worktree", {"entries": {}, "outside": []}
    shutil.copytree(root, target, symlinks=True, ignore=IGNORED)
    return target, "copytree", snapshot(target)


def snapshot(root: pathlib.Path) -> dict:
    """Снимок дерева: путь -> описание. Каталоги и права тоже, не только файлы и mtime.

    Почему не «размер + mtime»: parsec-проверка может сменить права (`chmod 000`), заменить файл
    симлинком, перенацелить симлинк или превратить каталог в файл. Каждый такой случай — порча,
    которую следующий `sync_restore` обязан уметь отменить, а «размер + mtime» их не видит (нашёл
    sceptic, цикл 1163).

    Симлинк-каталоги НЕ обходятся (`rglob` в них не заходит): их содержимое лежит вне дерева, и
    восстанавливать его нечем. Такие каталоги называются отдельно, в `outside`.
    """
    out: dict = {}
    outside: list = []
    for path in root.rglob("*"):
        rel = path.relative_to(root).as_posix()
        try:
            if path.is_symlink():
                target = os.readlink(path)
                out[rel] = ("link", target)
                real = (path.parent / target).resolve() if not os.path.isabs(target) else                     pathlib.Path(target).resolve()
                try:
                    real.relative_to(root.resolve())
                except ValueError:
                    outside.append(rel)
            elif path.is_dir():
                out[rel] = ("dir", stat.S_IMODE(path.stat().st_mode))
            elif path.is_file():
                st = path.stat()
                out[rel] = ("file", st.st_size, st.st_mtime_ns, stat.S_IMODE(st.st_mode))
        except OSError:
            continue
    return {"entries": out, "outside": sorted(outside)}


def _clear(path: pathlib.Path) -> None:
    """Убрать что угодно: симлинк, файл, каталог. Симлинк снимается, не разыменовываясь."""
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _real_dirs(copy: pathlib.Path, rel: str) -> bool:
    """Сделать всех родителей настоящими каталогами.

    Симлинк на пути — не «дырка в дереве», а выход НАРУЖУ: запись через него испортит чужой файл
    (так `copy2` сквозь ссылку испортил файл вне копии в пробе sceptic'а). Поэтому родитель-симлинк
    не разыменовывается, а заменяется каталогом; если это не удалось — отказ, а не тихая запись.
    """
    cur = copy
    for part in pathlib.PurePosixPath(rel).parts[:-1]:
        cur = cur / part
        try:
            if cur.is_symlink() or cur.is_file():
                _clear(cur)
                cur.mkdir(parents=True)
            elif not cur.exists():
                cur.mkdir(parents=True)
        except OSError:
            return False
    return True


def sync_restore(source: pathlib.Path, copy: pathlib.Path, taken: dict):
    """Вернуть копию к снимку без git: (восстановлено, удалено, названные отказы).

    Замена `git checkout -f` + `git clean -fdq` там, где репозитория нет. Правила:
    права и типы файлов восстанавливаются вместе с содержимым; под симлинк-каталог запись
    запрещена (иначе порча уходит за пределы копии); неудача называется, а не глотается.
    """
    entries = taken.get("entries", {})
    restored = deleted = 0
    refused: list = []
    for rel, stamp in sorted(entries.items()):
        src = source / rel
        dst = copy / rel
        kind = stamp[0]
        try:
            if kind == "dir":
                if dst.is_symlink() or dst.is_file():
                    _clear(dst)
                    restored += 1
                if not dst.exists():
                    dst.mkdir(parents=True)
                    restored += 1
                if stat.S_IMODE(dst.stat().st_mode) != stamp[1]:
                    os.chmod(dst, stamp[1])
                    restored += 1
                continue
            if kind == "link":
                if dst.is_symlink() and os.readlink(dst) == stamp[1]:
                    continue
                if not _real_dirs(copy, rel):
                    refused.append(rel)
                    continue
                if dst.exists() or dst.is_symlink():
                    _clear(dst)
                os.symlink(stamp[1], dst)
                restored += 1
                continue
            # обычный файл
            if dst.is_file() and not dst.is_symlink():
                st = dst.stat()
                if (st.st_size, st.st_mtime_ns, stat.S_IMODE(st.st_mode)) == stamp[1:]:
                    continue
            if not _real_dirs(copy, rel):
                refused.append(rel)
                continue
            # Назначение убирается ВСЕГДА, а не только когда это каталог или симлинк: файл с
            # правами 0o000 нельзя открыть на запись, если прогон идёт не от root, и `copy2`
            # молча падал бы отказом (нашёл CI 48396380538 на раннере, локально root это скрывал).
            if dst.is_symlink() or dst.exists():
                _clear(dst)
            shutil.copy2(src, dst)
            os.chmod(dst, stamp[3])
            restored += 1
        except OSError as exc:
            refused.append(f"{rel}: {exc.__class__.__name__}")
    # фаза 2: убрать то, чего в источнике нет
    for path in sorted(copy.rglob("*"), key=lambda x: len(x.parts), reverse=True):
        rel = path.relative_to(copy).as_posix()
        if rel in entries:
            continue
        try:
            if path.is_symlink() or path.is_file():
                path.unlink()
                deleted += 1
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
                deleted += 1
        except OSError:
            continue
    return restored, deleted, refused


def reset_copy(copy: pathlib.Path, source=None, taken=None) -> str:
    """Сбросить копию. Возвращает способ: 'git' | 'sync' | 'noop'.

    'noop' — только если копия без `.git` и без снимка: это названный отказ, а не тишина,
    вызывающий обязан такой случай напечатать.
    """
    if (copy / ".git").exists():
        subprocess.run(["git", "-C", str(copy), "checkout", "-f", "-q", "HEAD"],
                       capture_output=True, text=True, timeout=600)
        subprocess.run(["git", "-C", str(copy), "clean", "-fdq"],
                       capture_output=True, text=True, timeout=600)
        return "git"
    if source is not None and taken is not None:
        restored, deleted, refused = sync_restore(source, copy, taken)
        if refused:
            print(f"  ПРЕДУПРЕЖДЕНИЕ reset_copy: не восстановлено {len(refused)}: "
                  f"{', '.join(refused[:4])}")
        return "sync"
    return "noop"


def run_command(copy: pathlib.Path, command: str) -> tuple[int, str]:
    started = time.time()
    try:
        proc = subprocess.run(["bash", "-lc", command], cwd=str(copy),
                              capture_output=True, text=True,
                              timeout=MAX_CMD_SECONDS)
        rc, out = proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        rc, out = 124, f"таймаут {MAX_CMD_SECONDS} с"
    elapsed = time.time() - started
    return rc, out, elapsed


def git_needing(root: pathlib.Path) -> set:
    """Проверки, которые зовут git: список ведёт `lab/machine-assumptions.json`.

    Один реестр на два прибора: `checks/machine_agnostic.py` требует, чтобы такие проверки были
    названы, а здесь тот же список решает, что на копии без `.git` проба невозможна. Двух
    источников правды нет нарочно.
    """
    path = root / "lab/machine-assumptions.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    out = set()
    for name in (data.get("git") or {}).get("files") or []:
        text = str(name)
        out.add(text if "/" in text else "checks/" + text)
    return out


def run_probes(root: pathlib.Path, registry: pathlib.Path, only, dry_run: bool):

    probes, problems = load_registry(registry)
    if only:
        probes = [p for p in probes if p["check"] == only]
        if not probes:
            return [f"нет пробы для {only}"], [], {"run": 0, "ok": 0}
    results: list[dict] = []
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="gate-probes-"))
    worked, kind, taken = None, "", {}
    needs_git = git_needing(root)
    skipped = 0

    def skip(check: str, why: str, probe: dict) -> dict:
        return {"check": check, "clean_rc": None, "defect_rc": None, "planted": False,
                "clean_seconds": 0.0, "defect_seconds": 0.0, "ok": False,
                "skipped": why, "defect": probe.get("defect", "")}

    try:
        for probe in probes:
            check = probe["check"]
            if worked is None:
                worked, kind, taken = make_copy(root, tmp)
                for rel in taken.get("outside", [])[:6]:
                    print(f"  ВНИМАНИЕ: {rel} — симлинк за пределы копии, его содержимое "
                          f"вне снимка и не восстанавливается")
            if kind != "git worktree" and check in needs_git:
                # Копия без репозитория: проверка, которая зовёт git, даст красное по машинной
                # причине. Это не провал пробы, а её невозможность — и она называется.
                skipped += 1
                results.append(skip(check, f"копия без .git ({kind}): проверка зовёт git", probe))
                continue
            if reset_copy(worked, root, taken) == "noop":
                skipped += 1
                results.append(skip(check, "копию нечем сбросить: нет .git и нет снимка", probe))
                continue
            clean_rc, clean_out, clean_sec = run_command(worked, probe["clean_command"])
            reset_copy(worked, root, taken)
            defect_rc, defect_out, defect_sec = run_command(worked, probe["defect_command"])
            planted = PLANTED in defect_out
            ok = clean_rc == 0 and defect_rc != 0 and planted
            results.append({"check": check, "clean_rc": clean_rc,
                            "defect_rc": defect_rc, "planted": planted,
                            "clean_seconds": round(clean_sec, 2),
                            "defect_seconds": round(defect_sec, 2),
                            "ok": ok,
                            "defect": probe["defect"]})
            if not ok:
                why = []
                if clean_rc != 0:
                    why.append(f"чистое состояние rc={clean_rc} (ожидалось 0)")
                if defect_rc == 0:
                    why.append("дефект НЕ покраснел (rc=0)")
                if not planted:
                    why.append(f"дефект не подложен: нет метки {PLANTED}")
                problems.append(f"{check}: проба не подтвердилась — {'; '.join(why)}")
            probe["observed"] = {"clean_rc": clean_rc, "defect_rc": defect_rc,
                                 "planted": planted, "at": now_iso(),
                                 "copy": kind,
                                 "commit": git_head(root)}
            probe["observed_seconds"] = {"clean": round(clean_sec, 2),
                                         "defect": round(defect_sec, 2)}
        if probes and not dry_run:
            write_registry(registry, probes, only)
    finally:
        if worked:
            subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force",
                            str(worked)], capture_output=True, text=True, timeout=600)
        shutil.rmtree(tmp, ignore_errors=True)
    executed = sum(1 for r in results if r["ok"])
    return problems, results, {"run": len(results) - skipped, "ok": executed, "copy": kind,
                               "skipped": skipped}


def git_head(root: pathlib.Path) -> str:
    try:
        proc = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=60)
        return proc.stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001 — фикстура может быть не репозиторием
        return "unknown"


def write_registry(path: pathlib.Path, probes: list[dict], only: str | None) -> None:
    """Записать наблюдения, сохранив остальные записи реестра как есть."""
    existing, _ = load_registry(path)
    merged: list[dict] = []
    updated = {p["check"]: p for p in probes}
    for probe in existing:
        merged.append(updated.pop(probe["check"], probe))
    merged.extend(updated.values())
    raw = {}
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            raw = {}
    raw["schema"] = SCHEMA
    raw["probes"] = merged
    path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


# ---------------------------------------------------------------- selftest

def _write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fixture(tmp: pathlib.Path) -> pathlib.Path:
    root = tmp / "fixture"
    (root / "checks").mkdir(parents=True)
    (root / "docs").mkdir()
    _write(root / "data" / "x.txt", "good\n")
    _write(root / "checks" / "alpha.py", (
        "import pathlib, sys\n"
        "text = pathlib.Path('data/x.txt').read_text()\n"
        "if 'bad' in text:\n"
        "    print('alpha: данные испорчены'); sys.exit(1)\n"
        "print('alpha: ok')\n"))
    _write(root / "checks" / "beta.py", "print('beta selftest: 3 ok')\n")
    _write(root / "checks" / "gamma.py", (
        "import pathlib, sys\n"
        "if not pathlib.Path('docs/g.md').is_file():\n"
        "    print('gamma: нет docs/g.md'); sys.exit(1)\n"
        "print('gamma: ok')\n"))
    _write(root / "checks" / "omega.py", "print('omega: ok')\n")
    _write(root / "docs" / "g.md", "# g\n")
    _write(root / "run.sh", (
        "#!/usr/bin/env bash\n"
        "preflight_check alpha python3 checks/alpha.py\n"
        "preflight_check beta_selftest python3 checks/beta.py --selftest\n"
        "# preflight_check commented python3 checks/never.py\n"
        "preflight_check gamma python3 checks/gamma.py\n"
        "preflight_check omega python3 checks/omega.py\n"))
    registry = {
        "schema": SCHEMA,
        "probes": [
            {"check": "checks/alpha.py",
             "defect": "в data/x.txt подставлено слово bad",
             "expected": "red",
             "clean_command": "python3 checks/alpha.py",
             "defect_command": (f"printf 'bad\\n' > data/x.txt && echo {PLANTED} "
                                "&& python3 checks/alpha.py")},
            {"check": "checks/gamma.py",
             "defect": "удалён docs/g.md",
             "expected": "red",
             "clean_command": "python3 checks/gamma.py",
             "defect_command": (f"rm docs/g.md && echo {PLANTED} "
                                "&& python3 checks/gamma.py")},
        ],
    }
    _write(root / REGISTRY_REL, json.dumps(registry, ensure_ascii=False, indent=2))
    return root


def _measure(root: pathlib.Path, debt: int) -> tuple[dict, list[str]]:
    text = (root / "run.sh").read_text(encoding="utf-8")
    units = units_of(gate_calls(text))
    probes, problems = load_registry(root / REGISTRY_REL)
    stats = evaluate(units, probes, debt)
    return stats, problems + stats["problems"]


def selftest() -> int:
    cases: list[tuple[str, bool, str]] = []

    def case(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001 — проба обязана назвать падение
            ok, detail = False, f"исключение: {exc!r}"
        cases.append((name, ok, detail))

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="gate-probes-selftest-"))
    try:
        root = _fixture(tmp)

        def clean_fixture_green():
            stats, problems = _measure(root, debt=1)
            if problems:
                return False, f"на чистом реестре красное: {problems}"
            if (stats["units"], stats["declared"], stats["executed"],
                    stats["unprobed"]) != (4, 3, 0, 1):
                return False, f"числа не те: {stats}"
            return True, ("приборов 4, объявлено 3, исполнено 0, "
                          "необъявленных 1 = DEBT_LIMIT")

        def planted_check_without_probe_red():
            original = (root / "run.sh").read_text(encoding="utf-8")
            extra = "preflight_check delta python3 checks/delta.py\n"
            (root / "run.sh").write_text(original + extra, encoding="utf-8")
            try:
                _write(root / "checks" / "delta.py", "print('delta ok')\n")
                stats, problems = _measure(root, debt=1)
                if not problems:
                    return False, "проверка без пробы не покраснила"
                if not any("checks/delta.py" in p for p in problems):
                    return False, f"красное без имени проверки: {problems}"
                return True, f"красное назвало checks/delta.py, необъявленных {stats['unprobed']}"
            finally:
                (root / "run.sh").write_text(original, encoding="utf-8")
                (root / "checks" / "delta.py").unlink(missing_ok=True)

        def selftest_only_check_declared():
            original = (root / "run.sh").read_text(encoding="utf-8")
            (root / "run.sh").write_text(
                original + "preflight_check eps_selftest python3 checks/beta.py --selftest\n",
                encoding="utf-8")
            try:
                stats, problems = _measure(root, debt=1)
                if problems:
                    return False, f"--selftest-проверка не считается объявленной: {problems}"
                if stats["declared"] != 3:
                    return False, f"объявлено {stats['declared']}, ожидалось 3"
                return True, "проверка с --selftest в гейте объявлена без записи реестра"
            finally:
                (root / "run.sh").write_text(original, encoding="utf-8")

        def registry_entry_removed_red():
            path = root / REGISTRY_REL
            original = path.read_text(encoding="utf-8")
            raw = json.loads(original)
            raw["probes"] = [p for p in raw["probes"] if p["check"] != "checks/gamma.py"]
            path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
            try:
                stats, problems = _measure(root, debt=1)
                if not problems:
                    return False, "удаление записи реестра не покраснило"
                if not any("checks/gamma.py" in p for p in problems):
                    return False, f"красное без имени проверки: {problems}"
                return True, f"красное назвало checks/gamma.py, необъявленных {stats['unprobed']}"
            finally:
                path.write_text(original, encoding="utf-8")

        def debt_limit_measured():
            too_low = _measure(root, debt=0)[1]
            too_high = _measure(root, debt=2)[1]
            exact = _measure(root, debt=1)[1]
            if not any("новая проверка обязана" in p for p in too_low):
                return False, f"долг вырос над лимитом, а красного нет: {too_low}"
            if not any("лимит обязан опуститься" in p for p in too_high):
                return False, f"долг ниже лимита, а красного нет: {too_high}"
            if exact:
                return False, f"лимит = измерению, а красное: {exact}"
            return True, ("долг 1: лимит 0 → красное (не покрывает), "
                          "лимит 2 → красное (обязан опуститься), лимит 1 → зелено")

        def measured_declared_and_executed_counts():
            registry_path = root / REGISTRY_REL
            original = registry_path.read_text(encoding="utf-8")
            problems, results, summary = run_probes(root, registry_path, None,
                                                    dry_run=False)
            if problems:
                return False, f"пробы не исполнились: {problems}"
            if (summary["run"], summary["ok"]) != (2, 2):
                return False, f"исполнено {summary}"
            stats, problems = _measure(root, debt=1)
            if problems:
                return False, f"записанные пробы не дают зелено: {problems}"
            if (stats["declared"], stats["executed"]) != (3, 2):
                return False, f"меры не те: {stats['declared']}/{stats['executed']}"
            registry_path.write_text(original, encoding="utf-8")
            return True, ("объявлено 3 из 4, исполнено 2 из 4: "
                          "clean rc=0, дефект rc≠0 в обоих случаях")

        def probe_without_planted_marker_red():
            registry = {
                "schema": SCHEMA,
                "probes": [{
                    "check": "checks/alpha.py",
                    "defect": "команда не подкладывает дефект, а просто падает",
                    "expected": "red",
                    "clean_command": "python3 checks/alpha.py",
                    "defect_command": "false",
                }],
            }
            tmp_registry = root / "docs" / "probes-broken.json"
            tmp_registry.write_text(json.dumps(registry, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
            try:
                problems, results, summary = run_probes(root, tmp_registry, None,
                                                        dry_run=True)
                if not problems:
                    return False, "проба без метки подложенного дефекта зачтена"
                if not any("нет метки" in p for p in problems):
                    return False, f"красное без причины: {problems}"
                return True, "команда, которая просто падает, пробой не считается"
            finally:
                tmp_registry.unlink(missing_ok=True)

        def sync_restore_returns_copy_to_source():
            base = pathlib.Path(tempfile.mkdtemp(prefix="sync-", dir=str(tmp)))
            src = base / "src"
            _write(src / "a.txt", "clean\n")
            _write(src / "sub" / "b.txt", "b\n")
            _write(src / "sub" / "deep" / "d.txt", "d\n")
            (src / "emptydir").mkdir()
            copy = base / "copy"
            shutil.copytree(src, copy, symlinks=True)
            taken = snapshot(copy)
            _write(copy / "a.txt", "defect\n")
            _write(copy / "new.txt", "лишний\n")
            (copy / "sub" / "b.txt").unlink()
            restored, deleted, refused = sync_restore(src, copy, taken)
            if refused:
                return False, f"сброс отказал на простом случае: {refused}"
            if (copy / "a.txt").read_text(encoding="utf-8") != "clean\n":
                return False, "испорченный файл не восстановлен — дефект поедет в следующую пробу"
            if (copy / "new.txt").exists():
                return False, "лишний файл остался — копия не равна источнику"
            if not (copy / "sub" / "b.txt").is_file():
                return False, "удалённый файл не восстановлен"
            if not (copy / "emptydir").is_dir():
                return False, "пустой каталог источника удалён — копия перестала быть копией"
            return True, f"восстановлено {restored}, удалено {deleted}: копия равна источнику"

        def sync_restore_covers_sceptic_cases():
            """Четыре порчи, которые первый сброс не отменял (нашёл sceptic, цикл 1163)."""
            base = pathlib.Path(tempfile.mkdtemp(prefix="sceptic-", dir=str(tmp)))
            src = base / "src"
            _write(src / "mode.txt", "m\n")
            _write(src / "swap.txt", "s\n")
            _write(src / "linkme.txt", "l\n")
            _write(src / "sub" / "keep.txt", "k\n")
            outside = base / "outside.txt"
            _write(outside, "чужой файл\n")
            copy = base / "copy"
            shutil.copytree(src, copy, symlinks=True)
            taken = snapshot(copy)

            # 1. права сняты
            os.chmod(copy / "mode.txt", 0o000)
            # 2. файл заменён симлинком НАРУЖУ
            (copy / "swap.txt").unlink()
            os.symlink(str(outside), copy / "swap.txt")
            # 3. симлинк перенацелен
            os.symlink("first", copy / "linkme.txt.tmp")
            (copy / "linkme.txt").unlink()
            os.symlink("sub/keep.txt", copy / "linkme.txt")
            # 4. каталог заменён файлом — вместе с поддеревом
            shutil.rmtree(copy / "sub")
            _write(copy / "sub", "я теперь файл\n")

            restored, deleted, refused = sync_restore(src, copy, taken)
            problems = []
            # Права сравниваются с ИСТОЧНИКОМ, а не с 0o644: umask раннера другой, и жёсткое
            # 0o644 краснело на CI при зелёном локальном прогоне (поймал прогон 48390311232).
            want_mode = stat.S_IMODE((src / "mode.txt").stat().st_mode)
            got_mode = stat.S_IMODE((copy / "mode.txt").stat().st_mode)
            if got_mode != want_mode:
                problems.append(f"права не восстановлены: в источнике {oct(want_mode)}, "
                                f"в копии {oct(got_mode)} (chmod 000 остался)")
            if (copy / "swap.txt").is_symlink():
                problems.append("файл остался симлинком")
            if outside.read_text(encoding="utf-8") != "чужой файл\n":
                problems.append("ИСПОРЧЕН ФАЙЛ ВНЕ КОПИИ — запись прошла сквозь симлинк")
            if (copy / "linkme.txt").is_symlink():
                problems.append("перенацеленный симлинк не восстановлен")
            if not (copy / "sub").is_dir() or not (copy / "sub" / "keep.txt").is_file():
                problems.append("поддерево, заменённое файлом, не восстановлено")
            if problems:
                return False, "; ".join(problems)
            return True, ("права, симлинк наружу, перенацеленный симлинк и каталог-в-файл отменены "
                          f"(restored {restored}, deleted {deleted}, refused {len(refused)})")

        def reset_copy_without_repo_is_named_not_silent():
            base = pathlib.Path(tempfile.mkdtemp(prefix="noop-", dir=str(tmp)))
            plain = base / "plain"
            _write(plain / "x.txt", "x\n")
            if reset_copy(plain) != "noop":
                return False, "копия без .git и без снимка сброшена молча"
            taken = snapshot(plain)
            if reset_copy(plain, plain, taken) != "sync":
                return False, "снимок не включил sync-сброс"
            return True, "без .git и без снимка — названный noop, со снимком — sync"

        def git_needing_normalises_registry_names():
            base = pathlib.Path(tempfile.mkdtemp(prefix="gitneed-", dir=str(tmp)))
            _write(base / "lab" / "machine-assumptions.json",
                   json.dumps({"schema": 1, "paths": [],
                               "git": {"reason": "дерево — git-репозиторий",
                                       "files": ["doc_numbers.py"]}}))
            got = git_needing(base)
            if got != {"checks/doc_numbers.py"}:
                return False, f"имя из реестра не приведено к пути проверки: {sorted(got)}"
            return True, "запись реестра `doc_numbers.py` стала `checks/doc_numbers.py`"

        case("clean_fixture_green", clean_fixture_green)
        case("sync_restore_returns_copy_to_source", sync_restore_returns_copy_to_source)
        case("sync_restore_covers_sceptic_cases", sync_restore_covers_sceptic_cases)
        case("reset_copy_without_repo_is_named_not_silent", reset_copy_without_repo_is_named_not_silent)
        case("git_needing_normalises_registry_names", git_needing_normalises_registry_names)
        case("planted_check_without_probe_red", planted_check_without_probe_red)
        case("selftest_only_check_declared", selftest_only_check_declared)
        case("registry_entry_removed_red", registry_entry_removed_red)
        case("debt_limit_measured", debt_limit_measured)
        case("measured_declared_and_executed_counts", measured_declared_and_executed_counts)
        case("probe_without_planted_marker_red", probe_without_planted_marker_red)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    bad = [name for name, ok, _ in cases if not ok]
    for name, ok, detail in cases:
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: {detail}")
    print(f"SELFTEST gate_probes: {len(cases) - len(bad)} ok, {len(bad)} bad")
    return 0 if not bad else 1


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gate_probes", description="У каждой проверки гейта есть подложенный дефект")
    parser.add_argument("--root", default=None, help="корень (для фикстур)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--run", action="store_true", help="исполнить пробы на копии")
    parser.add_argument("--only", default=None, help="одна проверка для --run")
    parser.add_argument("--dry-run", action="store_true",
                        help="не записывать наблюдения в реестр")
    parser.add_argument("--debt-limit", type=int, default=None,
                        help="перекрыть DEBT_LIMIT (только для фикстур)")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    root = pathlib.Path(args.root).resolve() if args.root else REPO
    run_sh = root / "run.sh"
    if not run_sh.is_file():
        print(f"нет {run_sh}: проверять нечего")
        return 3
    debt_limit = DEBT_LIMIT if args.debt_limit is None else args.debt_limit
    registry = root / REGISTRY_REL

    if args.run:
        problems, results, summary = run_probes(root, registry, args.only,
                                                args.dry_run)
        if args.json:
            print(json.dumps({"results": results, "summary": summary,
                              "problems": problems}, ensure_ascii=False, indent=2))
        else:
            for item in results:
                if item.get("skipped"):
                    print(f"  SKIP {item['check']}: {item['skipped']}")
                    continue
                mark = "ok  " if item["ok"] else "FAIL"
                print(f"  {mark} {item['check']}: clean rc={item['clean_rc']} "
                      f"({item['clean_seconds']}с), дефект rc={item['defect_rc']} "
                      f"({item['defect_seconds']}с), метка "
                      f"{'есть' if item['planted'] else 'НЕТ'}")
            for problem in problems:
                print(f"  FAIL: {problem}")
            print(f"исполнено проб: {summary['ok']} из {summary['run']} "
                  f"(копия: {summary.get('copy') or 'нет'}, "
                  f"пропущено по машине: {summary.get('skipped', 0)})")
            if not args.dry_run and results:
                print(f"наблюдения записаны в {REGISTRY_REL}")
        return 0 if not problems else 1

    units = units_of(gate_calls(run_sh.read_text(encoding="utf-8")))
    probes, registry_problems = load_registry(registry)
    stats = evaluate(units, probes, debt_limit)
    problems = registry_problems + stats["problems"]
    if args.json:
        print(json.dumps({"stats": stats, "problems": problems,
                          "measured_at": MEASURED_AT,
                          "measured_commit": MEASURED_COMMIT},
                         ensure_ascii=False, indent=2))
    else:
        report(stats, MEASURED_AT, MEASURED_COMMIT)
        for problem in registry_problems:
            print(f"  FAIL: {problem}")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
