#!/usr/bin/env python3
"""checks/design_queue.py — очередь дизайнов существует в git (T9 плана 02.12).

## Зачем

T9 требовал: «`docs/designs/` целиком untracked» исправить и удержать. Приёмка плана
состояла из двух критериев, и оба оказались плохими: первый (`git status --porcelain --
docs/designs/` пуст) не имеет прибора вовсе, второй («каждая спека, упомянутая в
`DESIGN-QUEUE.md`, существует») **вакуумный** — в `DESIGN-QUEUE.md` ноль упоминаний файлов
из `docs/designs/`, поэтому он истинен при любом содержимом каталога (P-064).

Хуже: `git status --porcelain` возвращает rc=0 и в чистом, и в грязном состоянии,
различает только пустота вывода. Проверка, написанная как `git status ... && echo OK`,
всегда зелёная.

## Почему правило 1 пришлось разделить (04.12.2026)

До 04.12 правило звучало так: «каждый файл в `docs/designs/` (кроме `README.md`) обязан
быть в индексе git». Оно путало два разных состояния и потому само стало ловушкой:

  * спека **опубликованной** задачи вне индекса — потеря: в чистом клоне её нет;
  * **черновик** спеки задачи, которой ещё нет в `tasks` (`lab/state/control.db`) —
    нормальная работа исполнителя: он пишет спеку на диске, пока задача не опубликована.

Замер 04.12.2026: `docs/designs/EXP-DQ7T-F1.json` и
`docs/designs/EXP-DQ7T-F1-formula-context.json` лежат на диске и вне индекса, id
`EXP-DQ7T-F1` в `tasks` отсутствует; проверка печатала `РАСХОЖДЕНИЙ: 2`, rc=1 и краснила
весь preflight, пока черновик пишется. Это третье такое семейство подряд (до него
`EXP-DQ7L-F1`, `EXP-DQ7X-F1`), и каждый раз неправ был гейт, а не агент: черновик
непубликованной задачи — не потерянная спека. Хуже: гейт толкал чужие черновики в коммит
«чтобы preflight позеленел», хотя коммитить их было нечего.

## Правило

1. Каждый файл в `docs/designs/` (кроме `README.md`), чей id — **опубликованная** задача
   (id есть в таблице `tasks` базы `lab/state/control.db`), обязан быть **в индексе git**:
   спека опубликованной задачи, лежащая только на диске, при чистом клоне утрачивается.
2. Файл, чьего id в `tasks` нет, — **черновик**: печатается числом (`drafts: N`) и гейт не
   краснит.
3. Каждый `*.json`, упомянутый в `docs/designs/README.md` или в `docs/DESIGN-QUEUE.md`,
   обязан существовать: ссылка на несуществующую спеку — обещание, которого нет.
4. Обе стороны печатаются числом: файлов на диске / в индексе / черновиков, упомянуто /
   отсутствует.

## Чей id у файла

id файла собирается из двух источников и объединяется:

  * поля JSON верхнего уровня `id`, `design_id`, `task_id` (`experiment-spec/v2` пишет
    `id`, `formula-context/v1` ссылается на тот же дизайн через `design_id`);
  * имя файла: basename без `.json` и все его префиксы по дефису, поэтому
    `EXP-2026-4116-PLANTED.json` принадлежит задаче `EXP-2026-4116`.

Опубликованность = пересечение собранных id с `tasks.id`. Префиксное правило намеренно
консервативно: файл, чьё имя начинается с id опубликованной задачи, считается её спекой —
лишний красный лучше спрятанной потери.

## Состояния `lab/state/control.db` (P-091)

`lab/state/` в git не лежит (`lab/.gitignore`), поэтому в чистом worktree и в CI базы нет.
Состояния не равны друг другу, и в выводе печатается то, которое взято:

  * база есть и читается — полное измерение (ветка `БД: читается`);
  * базы нет — классифицировать нечем. Если спек вне индекса нет, правило 1 уже
    выполнено, а правило 2 от базы не зависит: вердикт зелёный. Если спеки вне индекса
    есть, вернуть 0 значило бы молча объявить черновиками то, чего мы не читали, поэтому
    rc=3 (`PREFLIGHT_SKIP` — «проверять нечего», как у `checks/review_integrity.py`), и
    каждый неклассифицированный файл печатается поимённо;
  * база есть, но `tasks` пуста — то же, что «базы нет» (ветка `БД: есть, но tasks
    пуста`): пустое множество опубликованных задач иначе объявило бы черновиками все
    спеки, и удаление строк из `control.db` зеленело бы гейт;
  * база есть, но `tasks` не читается — это **поломка**, а не долг: rc=2.

Почему rc=3 не прячет потерянную спеку: в рабочем дереве лаборатории (там, где черновики и
появляются) база есть, и там классификация идёт полностью; отсутствие базы печатается
строкой `PREFLIGHT_SKIP design_queue` в логе preflight, то есть это видимое «не проверено»,
а не зелёное «проверено». Спеку опубликованной задачи, потерянную в дереве без базы, этот
прибор не ловит — это названный остаток, а не молчание.

## Использование

    python3 checks/design_queue.py            # rc=1 при расхождении (по умолчанию --check)
    python3 checks/design_queue.py --json     # то же машинно
    python3 checks/design_queue.py --selftest # временное дерево и временная БД: все ветки
    python3 checks/design_queue.py --db /tmp/copy.db   # для planted-проверок

`--db` существует для того же, для чего он в `checks/review_integrity.py`: доказательство
«умеет краснеть» не должно трогать живую `lab/state/control.db`.

## Что этот прибор НЕ ловит

  * спеку опубликованной задачи, у которой нет ни файла на диске, ни записи в индексе: по
    чему понять, что спека обязана существовать, у проверки нет;
  * файл, у которого не читается JSON, нет полей `id`/`design_id`/`task_id` и чьё имя не
    начинается с id опубликованной задачи, — он считается черновиком: объявить его потерей
    значило бы вернуть ту же ловушку. Такие файлы печатаются отдельным счётом.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
DESIGNS = pathlib.Path("docs") / "designs"
REF_FILES = (pathlib.Path("docs") / "designs" / "README.md",
             pathlib.Path("docs") / "DESIGN-QUEUE.md")
DB_DEFAULT = pathlib.Path("lab") / "state" / "control.db"
MENTION = re.compile(r"(?<![A-Za-z0-9_.\-/])[A-Za-z0-9_.\-/]+\.json(?!l|[A-Za-z0-9_\-])")

#: Поля, которыми спека называет свою задачу. `experiment-spec/v2` пишет `id`,
#: `formula-context/v1` — `design_id` на тот же дизайн, task-drafts — `id`.
ID_KEYS = ("id", "design_id", "task_id")

DB_OK = "ok"
DB_MISSING = "missing"
DB_EMPTY = "empty"
DB_BROKEN = "broken"

DB_BRANCH = {
    DB_OK: "БД: читается",
    DB_MISSING: "БД: нет",
    DB_EMPTY: "БД: есть, но tasks пуста",
    DB_BROKEN: "БД: не читается",
}


def _git(args: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                              text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None


def tracked_files(root: pathlib.Path, rel: pathlib.Path) -> set[str] | None:
    """Файлы под rel, известные индексу git. None — git недоступен."""
    r = _git(["ls-files", "--", rel.as_posix()], root)
    if r is None or r.returncode != 0:
        return None
    prefix = rel.as_posix().rstrip("/") + "/"
    return {line[len(prefix):] for line in r.stdout.splitlines() if line.startswith(prefix)}


def published_ids(db_path: pathlib.Path) -> tuple[set[str] | None, str, str]:
    """id опубликованных задач из `tasks`; состояние БД; примечание.

    Состояния не равны друг другу (P-091): файла нет — это СОСТОЯНИЕ (`lab/state/` в git
    не лежит, в свежем worktree базы законно нет); файл есть и читается — измеряем; файл
    есть, но `tasks` пуста — измерять нечего (не «все черновики»); файл есть, но `tasks`
    не читается — ПОЛОМКА, а не долг. Открытие только на чтение (`mode=ro`), как в
    `checks/review_integrity.py`: живая база лаборатории не должна меняться от проверки.
    """
    if not db_path.is_file():
        return None, DB_MISSING, (
            f"{db_path.as_posix()} нет (lab/state/ не версионируется) — "
            f"id опубликованных задач неизвестны")
    try:
        con = sqlite3.connect("file:%s?mode=ro" % db_path.as_posix(), uri=True)
    except sqlite3.Error as exc:
        return None, DB_BROKEN, f"{db_path.as_posix()} есть, но не открывается только на чтение: {exc}"
    try:
        ids = {row[0] for row in con.execute("SELECT id FROM tasks") if row[0]}
    except sqlite3.Error as exc:
        return None, DB_BROKEN, f"{db_path.as_posix()} есть, но tasks не читается: {exc}"
    finally:
        con.close()
    if not ids:
        # Пустая tasks — не «всё черновики»: иначе удаление строк из control.db
        # зеленело бы гейт (fail-open, болезнь gate_wiring). Опубликованного
        # множества нет — классифицировать нечем, значит та же ветка, что без базы.
        return None, DB_EMPTY, (
            f"{db_path.as_posix()} есть, но tasks пуста — "
            f"опубликованных задач ноль, классифицировать нечем")
    return ids, DB_OK, f"{db_path.as_posix()}: опубликованных задач {len(ids)}"


def declared_ids(path: pathlib.Path) -> tuple[set[str], bool]:
    """id, которые файл объявляет о себе: поля JSON и имя. Второе — прочитался ли JSON.

    Имя раскладывается на префиксы по дефису, поэтому `EXP-2026-4116-PLANTED.json` и
    `EXP-2026-4116-v2.json` называют задачу `EXP-2026-4116`, а `EXP-DQ7T-F1.json` не
    называет ни одной опубликованной задачи.
    """
    ids: set[str] = set()
    readable = False
    try:
        doc = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        doc = None
    if isinstance(doc, dict):
        readable = True
        for key in ID_KEYS:
            value = doc.get(key)
            if isinstance(value, str) and value.strip():
                ids.add(value.strip())
    base = path.name[:-len(".json")] if path.name.endswith(".json") else path.name
    parts = base.split("-")
    for i in range(1, len(parts) + 1):
        ids.add("-".join(parts[:i]))
    return ids, readable



def referenced_specs(db_path: pathlib.Path) -> dict[str, list[str]]:
    """Спеки, которые опубликованные задачи называют в своём `write_scope`.

    Поле связи design_id в дизайне не обязано существовать (P-107), а `write_scope`
    в версии задачи есть всегда и называет файл точно: `docs/designs/<имя>.json`.
    Поэтому связь читается со стороны задачи: правило 1 перестаёт зависеть от того,
    совпало ли имя спеки с id задачи.
    """
    if not db_path.is_file():
        return {}
    try:
        con = sqlite3.connect("file:%s?mode=ro" % db_path.as_posix(), uri=True)
    except sqlite3.Error:
        return {}
    try:
        rows = con.execute("SELECT task_id, payload_json FROM task_versions").fetchall()
    except sqlite3.Error:
        return {}
    finally:
        con.close()
    prefix = "docs/designs/"
    out: dict[str, list[str]] = {}
    for task_id, payload in rows:
        try:
            doc = json.loads(payload)
        except (TypeError, ValueError):
            continue
        for entry in doc.get("write_scope") or []:
            if isinstance(entry, str) and entry.startswith(prefix) and entry.endswith(".json"):
                name = entry[len(prefix):]
                if "/" not in name:
                    out.setdefault(name, []).append(task_id)
    return out

def measure(root: pathlib.Path, db_path: pathlib.Path | None = None) -> dict:
    designs = root / DESIGNS
    on_disk = sorted(p.name for p in designs.iterdir() if p.is_file()) if designs.is_dir() else []
    tracked = tracked_files(root, DESIGNS)
    tracked = None if tracked is None else {t for t in tracked if "/" not in t}

    published, db_state, db_note = published_ids(db_path if db_path is not None
                                                 else root / DB_DEFAULT)

    mentioned: dict[str, list[str]] = {}
    for rel in REF_FILES:
        p = root / rel
        if not p.exists():
            continue
        for name in MENTION.findall(p.read_text(encoding="utf-8", errors="replace")):
            if "/" in name:
                # Путь с каталогом (literature/map/atoms.json) — не спека: он живёт
                # там, где написан. Искать его basename в docs/designs значит
                # объявлять битой живую ссылку.
                if not (root / name).exists():
                    mentioned.setdefault(name, []).append(rel.as_posix())
                continue
            mentioned.setdefault(name, []).append(rel.as_posix())

    # README.md — описание каталога, а не спека: он и сам живёт на диске, и не обязан
    # быть спекой. Всё остальное — вход очереди.
    specs = [n for n in on_disk if n != "README.md"]
    untracked_all = [n for n in specs if tracked is not None and n not in tracked]
    lost: list[str] = []      # спека опубликованной задачи вне индекса — расхождение
    drafts: list[str] = []    # id не в tasks — черновик, гейт не краснит
    no_id: list[str] = []     # черновик, у которого даже JSON не прочитался
    unclassified: list[str] = []  # спек вне индекса, а БД нет: классифицировать нечем
    if published is None:
        unclassified = list(untracked_all)
    else:
        for name in untracked_all:
            ids, readable = declared_ids(designs / name)
            if ids & published:
                lost.append(name)
            else:
                drafts.append(name)
                if not readable:
                    no_id.append(name)

    db_for_scope = db_path if db_path is not None else root / DB_DEFAULT
    referenced = referenced_specs(db_for_scope)
    if published is not None:
        for name in untracked_all:
            if name in referenced and name not in lost:
                lost.append(name)
                drafts = [d for d in drafts if d != name]

    missing_refs = sorted(n for n in mentioned if n not in on_disk)
    # Обе стороны счёта — про ОДНО множество: спеки на диске и те из них, что в индексе.
    # Иначе в «из них в индексе» попадал README.md и висячие записи индекса, и число
    # было больше числа спек (16 против 15) без всякого дефекта.
    in_index = None if tracked is None else sorted(n for n in specs if n in tracked)
    return {
        "specs": specs, "on_disk": on_disk, "tracked": tracked, "in_index": in_index,
        "published": published,
        "db_state": db_state, "db_note": db_note,
        "untracked_all": untracked_all, "untracked": lost, "drafts": drafts,
        "no_id": no_id, "unclassified": unclassified, "referenced": referenced,
        "mentioned": mentioned, "missing_refs": missing_refs,
    }


def check(root: pathlib.Path, db_path: pathlib.Path | None = None,
          as_json: bool = False) -> int:
    m = measure(root, db_path)
    problems: list[str] = []
    if m["tracked"] is None:
        problems.append("git недоступен: проверить принадлежность спек индексу нечем")
    problems += [f"спека {n} опубликованной задачи лежит на диске, но не в индексе git"
                 for n in m["untracked"]]
    problems += [f"ссылка на {n} ({', '.join(m['mentioned'][n])}), а файла нет"
                 for n in m["missing_refs"]]

    # rc=3 — не провал и не зелёный: опубликованного множества нет (базы нет или tasks
    # пуста), классифицировать нечем, и вернуть 0 значило бы объявить черновиками то,
    # чего мы не читали.
    skipped = m["db_state"] in (DB_MISSING, DB_EMPTY) and bool(m["unclassified"])
    if problems:
        rc = 1
    elif m["db_state"] == DB_BROKEN:
        rc = 2
    elif skipped:
        rc = 3
    else:
        rc = 0

    if as_json:
        print(json.dumps({
            "db": m["db_state"],
            "specs": len(m["specs"]),
            "tracked": 0 if m["in_index"] is None else len(m["in_index"]),
            "drafts": m["drafts"],
            "drafts_count": len(m["drafts"]),
            "untracked_published": m["untracked"],
            "unclassified": m["unclassified"],
            "missing_json": m["no_id"],
            "mentioned": len(m["mentioned"]),
            "missing_refs": m["missing_refs"],
            "problems": len(problems),
            "rc": rc,
        }, ensure_ascii=False, sort_keys=True))
        return rc

    print(f"control.db: {DB_BRANCH[m['db_state']]} — {m['db_note']}")
    print(f"спек на диске: {len(m['specs'])}; "
          f"из них в индексе git: {'нет данных' if m['in_index'] is None else len(m['in_index'])}")
    line = (f"опубликованных задач вне индекса: {len(m['untracked'])}; "
            f"drafts: {len(m['drafts'])}")
    if m["unclassified"]:
        line += f"; неклассифицировано: {len(m['unclassified'])} (БД не даёт id задач)"
    print(line)
    for n in m["drafts"]:
        print(f"  draft {n} — id не в tasks, гейт не краснит")
    for n in m["no_id"]:
        print(f"  draft {n} — JSON не прочитался, id взят только из имени")
    print("спек названо в write_scope опубликованных задач: %d" % len(m["referenced"]))
    print(f"спек упомянуто в README/DESIGN-QUEUE: {len(m['mentioned'])}, "
          f"отсутствует: {len(m['missing_refs'])}")
    if problems:
        for p in problems:
            print(f"  WRONG {p}")
        print(f"РАСХОЖДЕНИЙ: {len(problems)}")
        if m["db_state"] != DB_OK:
            print(f"DESIGN_QUEUE_NOTE: {m['db_note']}")
        return rc
    if m["db_state"] == DB_BROKEN:
        print(f"DESIGN_QUEUE_BROKEN: {m['db_note']}")
        print("DESIGN_QUEUE_BROKEN: база есть, но не читается — это поломка, а не долг (P-091)")
        return rc
    if skipped:
        print(f"DESIGN_QUEUE_SKIP: классифицировать нечем ({m['db_note']}), "
              f"спек вне индекса: {len(m['unclassified'])}")
        for n in m["unclassified"]:
            print(f"  НЕ ПРОВЕРЕНО {n} — черновик или потерянная спека, решает tasks в control.db")
        print("DESIGN_QUEUE_SKIP: правило 2 проверено, правило 1 — нет: "
              "PREFLIGHT_SKIP design_queue, не зелёный")
        return rc
    print("Очередь дизайнов в git: спеки опубликованных задач в индексе, "
          "ссылки разрешаются, черновики непубликованных задач учтены числом.")
    return rc


def _make_db(path: pathlib.Path, ids: list[str]) -> None:
    """Минимальная копия схемы для selftest: только `tasks`, которую читает проверка."""
    con = sqlite3.connect(str(path))
    con.execute("create table tasks (id text primary key, department text)")
    con.executemany("insert into tasks values (?, 'experiments')", [(i,) for i in ids])
    con.commit()
    con.close()




def _add_scope_reference(db: pathlib.Path, task_id: str, spec_name: str) -> None:
    """Добавить в базу версию задачи, которая называет спеку в write_scope (P-107)."""
    payload = json.dumps({"id": task_id, "write_scope": ["docs/designs/" + spec_name]})
    con = sqlite3.connect(db)
    con.execute("create table if not exists task_versions (task_id text, payload_json text)")
    con.execute("insert into task_versions values (?, ?)", (task_id, payload))
    con.commit()
    con.close()

def _capture(fn) -> tuple[int, str]:
    """Вызвать check() и вернуть (rc, stdout) — чтобы проверять и текст, а не только код."""
    import contextlib
    import io

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn()
    return rc, buf.getvalue()


def selftest() -> int:
    ok = bad = 0

    def chk(name: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp) / "repo"
        designs = root / "docs" / "designs"
        designs.mkdir(parents=True)
        # Временная база: EXP-2026-0001 и EXP-2026-4116 опубликованы, EXP-DQ7T-F1 — нет.
        db = pathlib.Path(tmp) / "control.db"
        _make_db(db, ["EXP-2026-0001", "EXP-2026-4116"])
        absent = pathlib.Path(tmp) / "absent.db"
        broken = pathlib.Path(tmp) / "broken.db"
        broken.write_bytes(b"this is not a sqlite database\n")

        (designs / "EXP-2026-0001.json").write_text('{"id": "EXP-2026-0001"}\n', encoding="utf-8")
        (designs / "README.md").write_text(
            "Спеки: `EXP-2026-0001.json` и `literature/map/atoms.json`.\n", encoding="utf-8")
        if _git(["init", "-q"], root) is None:
            print("  SELFTEST: git недоступен")
            return 1
        _git(["add", "docs/designs/EXP-2026-0001.json"], root)
        (root / "literature" / "map").mkdir(parents=True)
        (root / "literature" / "map" / "atoms.json").write_text("{}\n", encoding="utf-8")

        chk("чистое дерево: спека в индексе, ссылки разрешаются", check(root, db) == 0)
        chk("путь с каталогом не считается спекой", measure(root, db)["missing_refs"] == [])

        # --- направление 1: черновик непубликованной задачи не краснит -------------
        (designs / "EXP-DQ7T-F1.json").write_text('{"id": "EXP-DQ7T-F1"}\n', encoding="utf-8")
        (designs / "EXP-DQ7T-F1-formula-context.json").write_text(
            '{"schema": "formula-context/v1", "design_id": "EXP-DQ7T-F1"}\n', encoding="utf-8")
        m = measure(root, db)
        chk("черновик непубликованной задачи — не расхождение",
            m["untracked"] == [] and m["drafts"] == ["EXP-DQ7T-F1-formula-context.json",
                                                     "EXP-DQ7T-F1.json"])
        rc, out = _capture(lambda: check(root, db))
        chk("и вердикт зелёный (было красным до 04.12)", rc == 0)
        chk("и печатает drafts: 2", "drafts: 2" in out)
        rc, out = _capture(lambda: check(root, db, as_json=True))
        payload = json.loads(out)
        chk("--json отдаёт drafts_count=2 и rc=0",
            rc == 0 and payload["drafts_count"] == 2 and payload["rc"] == 0)

        # --- направление 2: спека опубликованной задачи вне индекса — красное ------
        (designs / "EXP-2026-4116-PLANTED.json").write_text("{\n", encoding="utf-8")
        m = measure(root, db)
        chk("id опубликованной задачи берётся из имени файла (даже без JSON)",
            m["untracked"] == ["EXP-2026-4116-PLANTED.json"])
        rc, out = _capture(lambda: check(root, db))
        chk("и делает вердикт красным с именем файла",
            rc == 1 and "EXP-2026-4116-PLANTED.json" in out and "РАСХОЖДЕНИЙ: 1" in out)
        (designs / "notes-exp-4116.json").write_text('{"task_id": "EXP-2026-4116"}\n',
                                                     encoding="utf-8")
        chk("id опубликованной задачи берётся и из поля task_id",
            "notes-exp-4116.json" in measure(root, db)["untracked"])
        (designs / "notes-exp-4116.json").unlink()
        (designs / "EXP-2026-4116-PLANTED.json").unlink()
        chk("после снятия дефекта снова зелено", check(root, db) == 0)

        # --- правило 2 ------------------------------------------------------------
        (designs / "README.md").write_text(
            "Спеки: `EXP-2026-0001.json`, `EXP-2026-9999.json`.\n", encoding="utf-8")
        chk("битая ссылка ловится (EXP-2026-9999.json)",
            any("EXP-2026-9999.json" in n for n in measure(root, db)["missing_refs"]))
        chk("и делает вердикт красным", check(root, db) == 1)
        (designs / "README.md").write_text(
            "Спеки: `EXP-2026-0001.json` и `literature/map/atoms.json`.\n", encoding="utf-8")

        # --- направление 3: базы нет ---------------------------------------------
        m = measure(root, absent)
        chk("без БД: состояние missing, спеки вне индекса неклассифицируемы",
            m["db_state"] == DB_MISSING and m["unclassified"] == m["untracked_all"]
            and len(m["unclassified"]) == 2)
        rc, out = _capture(lambda: check(root, absent))
        chk("без БД и с черновиками — rc=3, а не зелёный", rc == 3)
        chk("и печатает взятую ветку", "БД: нет" in out and "DESIGN_QUEUE_SKIP" in out)
        (designs / "README.md").write_text(
            "Спеки: `EXP-2026-0001.json`, `EXP-2026-9999.json`.\n", encoding="utf-8")
        chk("без БД правило 2 работает (битая ссылка — rc=1)", check(root, absent) == 1)
        (designs / "README.md").write_text(
            "Спеки: `EXP-2026-0001.json`.\n", encoding="utf-8")

        # --- направление 4: база есть, но не читается — поломка -------------------
        rc, out = _capture(lambda: check(root, broken))
        chk("поломка БД — rc=2, а не зелёный и не skip", rc == 2)
        chk("и называет поломку", "DESIGN_QUEUE_BROKEN" in out)

        # --- пустая tasks: всё черновиками не объявляется -------------------------
        empty = pathlib.Path(tmp) / "empty.db"
        _make_db(empty, [])
        rc, out = _capture(lambda: check(root, empty))
        chk("пустая tasks не делает все спеки черновиками (rc=3, не 0)", rc == 3)
        chk("и печатает, что tasks пуста", "tasks пуста" in out)

        # --- черновики в индексе -> зелено и с базой, и без -----------------------
        _git(["add", "docs/designs/EXP-DQ7T-F1.json",
              "docs/designs/EXP-DQ7T-F1-formula-context.json"], root)
        chk("после индексации черновиков — зелено с базой", check(root, db) == 0)
        chk("и зелено без базы: спек вне индекса нет, правило 1 выполнено",
            check(root, absent) == 0)
        chk("в чужих деревьях git не путается",
            measure(root, db)["specs"] == ["EXP-2026-0001.json", "EXP-DQ7T-F1-formula-context.json",
                                           "EXP-DQ7T-F1.json"])

        # P-107: связь дизайна с задачей читается из write_scope, а не из имени файла.
        (designs / "EXP-DQ7U-F1.json").write_text('{"id": "EXP-DQ7U-F1"}', encoding="utf-8")
        chk("спека семейства без ссылки из задачи — черновик, не расхождение",
            check(root, db) == 0)
        scoped = pathlib.Path(tmp) / "scoped.db"
        _make_db(scoped, ["EXP-2026-0001", "EXP-2026-4116"])
        _add_scope_reference(scoped, "EXP-2026-4116", "EXP-DQ7U-F1.json")
        rc_scoped, out_scoped = _capture(lambda: check(root, scoped))
        chk("названа в write_scope опубликованной задачи и вне индекса — расхождение",
            rc_scoped == 1 and "EXP-DQ7U-F1.json" in out_scoped)
        _git(["add", "docs/designs/EXP-DQ7U-F1.json"], root)
        chk("та же спека в индексе — снова зелено",
            check(root, scoped) == 0)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Очередь дизайнов в git: спеки, черновики и ссылки на них")
    ap.add_argument("--check", action="store_true", help="пройти и покраснеть при расхождении (по умолчанию)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--db", default=None, help="путь к control.db (только чтение)")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    return check(REPO, pathlib.Path(a.db) if a.db else None, as_json=a.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
