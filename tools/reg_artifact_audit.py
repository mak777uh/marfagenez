#!/usr/bin/env python3
"""tools/reg_artifact_audit.py — чем перепроверить каждую строку REGISTRY.md.

## Зачем

`lab/workcells/experiments/results/REGISTRY.md` до 02.12.2026 отвечал только на
вопрос «что нашли». На вопрос «чем это перепроверить» не отвечала **ни одна**
строка, и внешний разбор (`docs/audit/2026-12-02-external-review.md`) нашёл там
три разных класса долга: девять бандлов DQ7I..DQ7Q без описанных контролей,
четыре строки (DQ10/DQ12/DQ13/DQ14), существующие только текстом, и бандлы
(DQ7O/P/Q), лежащие вне git.

Разные классы нельзя закрывать одной записью в прозе: «артефакта нет» и
«контролей нет» — это две разные болезни с двумя разными лекарствами.

## Что делает

1. Читает основную таблицу реестра (все строки, начинающиеся с `| DQ…`).
2. Читает таблицу-легенду «Чем перепроверить» в том же файле.
3. Сверяет каждое утверждение легенды с деревом:

   * `бандл `PATH` (в git)` / `(вне git)` — каталог существует, и git-статус
     совпадает с заявленным;
   * `контролей нет (N/M)` — N = бандлов с `controls*.json`, M = строк-бандлов
     (это свойство серии, а не строки, поэтому одинаково во всех строках);
   * `ссылки MSG-* в `control.db`: отсутствуют N из M` — пересчитано по таблице
     `messages` в `lab/state/control.db`;
   * `артефакта нет` — нет каталога бандла, нет FINDING по этому id, нет
     `summary.json`;
   * `только текст `PATH`, … машинного `PATH2` нет, в отличие от EXP-…` —
     первый файл есть, второй отсутствует, контрастный прогон существует и
     имеет `analysis/summary.json`.

4. `--report` печатает числа, `--check` падает, если легенда разошлась с
   деревом ИЛИ строка реестра осталась без ответа.

## Числа не пишутся руками

Все числа легенды — вывод `--report`, и `--check` их пересчитывает. Правишь
число руками — проверка краснеет. Договор: цифра в документе проверяема, а не
декоративна.

## Чего проверить нечем — и это сказано вслух, а не закрашено

* `lab/state/control.db` — состояние, **не в git**. В чистом клоне его нет,
  а на hosted-раннере он пуст (seed схемы без данных): в обоих случаях
  утверждения про MSG-* печатаются как «НЕ ПРОВЕРЕНО», а не «ok» — пустая
  таблица не есть доказательство отсутствия.
* git-статус бандла проверяется только внутри git-дерева.

## Что этот инструмент НЕ делает

Не пишет в реестр (`--write` нет намеренно: правку легенды делает человек, а
инструмент только судит). Не решает, верна ли находка — только есть ли у неё
след и описан ли он.

    python3 tools/reg_artifact_audit.py --report
    python3 tools/reg_artifact_audit.py --check
    python3 tools/reg_artifact_audit.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
EXPS = REPO / "lab" / "workcells" / "experiments" / "results"
REG = EXPS / "REGISTRY.md"
DB = REPO / "lab" / "state" / "control.db"
RUNS = REPO / "results" / "experiments"
DOCS = REPO / "docs"

#: Начало секции-легенды. Всё, что после неё, читается как таблицы утверждений.
LEGEND_HEAD = "## Чем перепроверить"

MSG_RE = re.compile(r"MSG-[A-Z0-9-]+")
DQ_ROW_RE = re.compile(r"^\|\s*\**\s*(DQ[0-9A-Z]+)\s*\|")
CONTROLS_FILE_RE = re.compile(r"^controls.*\.json$", re.IGNORECASE)
MISSING_CLAIM_RE = re.compile(r"отсутствуют\s+(\d+)\s+из\s+(\d+)")
CONTROLS_CLAIM_RE = re.compile(r"контролей нет\s*\((\d+)\s*/\s*(\d+)\)")
TRACKED_RE = re.compile(r"\((в git|вне git)")
BACKTICK_RE = re.compile(r"`([^`]+)`")
CONTRAST_RE = re.compile(r"в отличие от\s+([A-Z0-9-]{4,})")
GATE4_RE = re.compile(r"GATE\s*4", re.IGNORECASE)


# --------------------------------------------------------------------------- #
# чтение файлов
# --------------------------------------------------------------------------- #
def split_row(line: str) -> list[str]:
    """Разбить строку markdown-таблицы на клетки (грубая, но честная разбивка)."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [c.strip() for c in body.split("|")]


def is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c)


def registry_rows(text: str) -> list[tuple[str, str]]:
    """Строки основной таблицы: (id, вся строка).

    Только ДО легенды: её строки тоже начинаются с `| DQ…`, и если их считать
    строками реестра, то легенда (где MSG-ссылок нет) перезаписывает факты
    основной таблицы нулями. Этот дефект ловился только тем, что сверка чисел
    краснела на верных числах — то есть ложным красным.
    """
    head = text.split(LEGEND_HEAD, 1)[0]
    out = []
    for line in head.splitlines():
        m = DQ_ROW_RE.match(line)
        if m:
            out.append((m.group(1), line))
    return out


def legend_rows(text: str) -> list[tuple[str, list[str]]]:
    """Строки таблиц-легенд: (первая клетка как ключ, клетки)."""
    if LEGEND_HEAD not in text:
        return []
    tail = text.split(LEGEND_HEAD, 1)[1]
    out = []
    for line in tail.splitlines():
        if not line.startswith("|"):
            continue
        cells = split_row(line)
        if not cells or not cells[0] or cells[0].startswith("---"):
            continue
        if is_separator(cells):
            continue
        key = cells[0].strip().strip("`").strip()
        if key.lower() in {"id", "файл"}:
            continue
        out.append((key, cells))
    return out


def git_tracked(root: pathlib.Path, rel: str) -> bool | None:
    """True/False — git знает/не знает путь; None — спросить не у кого."""
    try:
        done = subprocess.run(["git", "-C", str(root), "ls-files", "--", rel],
                              capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return bool(done.stdout.strip())


def db_message_ids(db: pathlib.Path) -> set[str] | None:
    """Все MSG-идентификаторы, которые БД помнит. None — БД недоступна."""
    if not db.exists():
        return None
    ids: set[str] = set()
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    except sqlite3.Error:
        return None
    try:
        # Пустая таблица messages (seed схемы без данных, hosted-раннер) — не
        # доказательство отсутствия ссылок: сверять нечем, как и при
        # отсутствующем файле. Иначе пустая БД объявляет все ссылки
        # отсутствующими и легенда живого бокса «врёт» без данных.
        try:
            n_rows = con.execute("select count(*) from messages").fetchone()[0]
        except sqlite3.Error:
            con.close()
            return None
        if n_rows == 0:
            con.close()
            return None
        for table in ("messages",):
            try:
                rows = con.execute(f"select id, body, ref from {table}").fetchall()
            except sqlite3.Error:
                continue
            for mid, body, ref in rows:
                for value in (mid, body, ref):
                    if isinstance(value, str):
                        ids.update(MSG_RE.findall(value))
                        if value.startswith("MSG-"):
                            ids.add(value)
    finally:
        con.close()
    return ids


def finding_for(root: pathlib.Path, bid: str) -> pathlib.Path | None:
    """FINDING по id бандла — три способа хранения, как в controls_extract.py."""
    bundle = root / "lab" / "workcells" / "experiments" / "results" / bid
    if bundle.is_dir():
        local = [p for p in bundle.iterdir()
                 if p.name.upper().startswith("FINDING") and p.suffix == ".md"]
        if local:
            return sorted(local)[0]
    docs = root / "docs"
    for name in (f"FINDING-{bid}.md", f"FINDING-{bid.lower()}.md",
                 f"FINDING-EXP-{bid}.md"):
        p = docs / name
        if p.exists():
            return p
    for p in docs.glob("FINDING-*.md"):
        if bid.lower() in p.name.lower():
            return p
    return None


# --------------------------------------------------------------------------- #
# измерения
# --------------------------------------------------------------------------- #
def _tracked_bundles(root: pathlib.Path, exps: pathlib.Path) -> set[str] | None:
    """Имена каталогов-бандлов, в которых есть хотя бы один файл в индексе git.

    Знаменатель легенды («контролей нет 0/M») обязан быть свойством КОММИТА, а не
    диска: 03.12 в `results/` появился каталог `DQ7S/` от другого агента, и число
    бандлов в чекауте (10) разошлось с числом из чистого worktree (6). Легенда,
    которая верна только в одном дереве, не воспроизводится — это класс P-051/P-065.
    None означает «git недоступен»: тогда считаем по диску, как раньше.
    """
    try:
        rel = exps.relative_to(root).as_posix().rstrip("/") + "/"
    except ValueError:
        return None
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "--", rel],
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    out: set[str] = set()
    for line in r.stdout.splitlines():
        if line.startswith(rel):
            rest = line[len(rel):]
            if "/" in rest:
                out.add(rest.split("/", 1)[0])
    return out


def measure(root: pathlib.Path, db: pathlib.Path | None = None) -> dict:
    """Всё, что дерево знает о долге реестра. Один источник чисел."""
    exps = root / "lab" / "workcells" / "experiments" / "results"
    db = db if db is not None else root / "lab" / "state" / "control.db"
    runs = root / "results" / "experiments"

    on_disk = sorted(p.name for p in exps.iterdir() if p.is_dir()) if exps.is_dir() else []
    tracked = _tracked_bundles(root, exps)
    if tracked is None:
        bundles, untracked_bundles = on_disk, []
    else:
        bundles = [b for b in on_disk if b in tracked]
        untracked_bundles = [b for b in on_disk if b not in tracked]
    with_controls = []
    with_gate4 = []
    for name in bundles:
        files = [p for p in (exps / name).iterdir() if p.is_file()]
        if any(CONTROLS_FILE_RE.match(p.name) for p in files):
            with_controls.append(name)
        f = finding_for(root, name)
        if f is not None:
            try:
                if GATE4_RE.search(f.read_text(encoding="utf-8", errors="replace")):
                    with_gate4.append(name)
            except OSError:
                pass

    reg = exps / "REGISTRY.md"
    text = reg.read_text(encoding="utf-8") if reg.exists() else ""
    rows = registry_rows(text)
    ids = db_message_ids(db)
    msg_facts: dict[str, tuple[int, int]] = {}
    for rid, line in rows:
        refs = set(MSG_RE.findall(line))
        if ids is None:
            # -1 в первой клетке: «сколько отсутствует» проверить нечем. Число
            # ссылок при этом известно всегда — иначе отчёт печатает
            # отрицательное «ссылок в реестре», что читается как поломка.
            msg_facts[rid] = (-1, len(refs))
        else:
            msg_facts[rid] = (sum(1 for r in refs if r not in ids), len(refs))

    run_dirs = sorted(p.name for p in runs.iterdir() if p.is_dir()) if runs.is_dir() else []
    with_summary = [n for n in run_dirs if (runs / n / "analysis" / "summary.json").exists()]

    return {
        "rows": [rid for rid, _ in rows],
        "bundles": bundles,
        "untracked_bundles": untracked_bundles,
        "with_controls": with_controls,
        "with_gate4": with_gate4,
        "msg": msg_facts,
        "db_available": ids is not None,
        "run_dirs": run_dirs,
        "with_summary": with_summary,
        "registry_text": text,
    }


def report(root: pathlib.Path, db: pathlib.Path | None = None) -> dict:
    m = measure(root, db)
    rows = m["rows"]
    inside = [r for r in rows if r in m["bundles"]]
    outside = [r for r in rows if r not in m["bundles"]]
    tracked = {b: git_tracked(root, f"lab/workcells/experiments/results/{b}")
               for b in m["bundles"]}
    untracked = [b for b, t in tracked.items() if t is False]
    total_refs = sum(v[1] for v in m["msg"].values())
    # -1 в измерениях значит «проверить нечем»: суммировать его нельзя, иначе
    # отчёт печатает отрицательное число ссылок и читается как поломка.
    total_missing = sum(v[0] for v in m["msg"].values() if v[0] >= 0)
    print(f"строк реестра: {len(rows)}")
    print(f"бандлов в дереве: {len(m['bundles'])} "
          f"(в git: {len([b for b, t in tracked.items() if t is True])}, "
          f"вне git: {len(untracked)})")
    print(f"строк без каталога: {len(outside)} -> {', '.join(outside)}")
    print(f"контролей: {len(m['with_controls'])} из {len(m['bundles'])} бандлов "
          f"с `controls.json`, {len(m['with_gate4'])} с GATE 4 в FINDING")
    if m["db_available"]:
        print(f"ссылок MSG-* в реестре: {total_refs}, из них отсутствуют в control.db: "
              f"{total_missing}")
    else:
        print(f"ссылок MSG-* в реестре: {total_refs} "
              f"(control.db нет или пуста: НЕ ПРОВЕРЕНО)")
    print(f"прогонов в results/experiments: {len(m['run_dirs'])}, "
          f"с analysis/summary.json: {len(m['with_summary'])} -> "
          f"{', '.join(m['with_summary']) if m['with_summary'] else '—'}")
    return m


# --------------------------------------------------------------------------- #
# сверка легенды с деревом
# --------------------------------------------------------------------------- #
def audit(root: pathlib.Path, db: pathlib.Path | None = None
          ) -> tuple[list[str], list[str], dict]:
    """problems, notes, измерения. Пустой problems == легенда не врёт."""
    problems: list[str] = []
    notes: list[str] = []
    m = measure(root, db)
    text = m["registry_text"]
    rows = m["rows"]
    legend = legend_rows(text)
    if not legend:
        return (["легенды «Чем перепроверить» нет: строки реестра не отвечают, "
                 "чем их перепроверить"], notes, m)

    dq_legend = {k: c for k, c in legend if k.startswith("DQ")}
    other = {k: c for k, c in legend if not k.startswith("DQ")}

    missing_rows = [r for r in rows if r not in dq_legend]
    extra_rows = [r for r in dq_legend if r not in rows]
    if missing_rows:
        problems.append("строки без ответа «чем перепроверить»: "
                        + ", ".join(missing_rows))
    if extra_rows:
        problems.append("в легенде есть строки, которых нет в реестре: "
                        + ", ".join(extra_rows))

    # Знаменатель легенды — ЕЁ СОБСТВЕННЫЕ строки со словом «бандл», а не все каталоги
    # на диске: иначе число меняется, когда другой агент заводит новый бандл (03.12 так
    # случилось дважды: DQ7S появился на диске, потом вошёл в git — 9 → 10, 0/9 → 1/10),
    # и легенда врёт не потому, что она неверна, а потому что её никто не переписал.
    # Теперь счёт устойчив и проверяется по самому файлу реестра.
    legend_bundle_rows = [rid for rid, cells in dq_legend.items()
                          if any("бандл" in str(v).lower() for v in cells)]
    n_bundles = len(legend_bundle_rows) or len(m["bundles"])
    n_controls = sum(1 for rid in legend_bundle_rows if rid in set(m["with_controls"]))
    n_gate4 = len(m["with_gate4"])

    for rid, cells in dq_legend.items():
        # проверяется клетка «артефакт»; «чем перепроверить» — проза и команды,
        # и если читать её как утверждение, то слово `ls` в команде становится
        # «путём», а число из команды — «числом из легенды».
        claim = cells[1] if len(cells) > 1 else ""
        where = f"легенда {rid}"

        nums = MISSING_CLAIM_RE.search(claim)
        if nums:
            got_missing, got_total = m["msg"].get(rid, (0, 0))
            want_missing, want_total = int(nums.group(1)), int(nums.group(2))
            if got_missing < 0:
                notes.append(f"{where}: MSG-* не проверены (control.db нет или пуста), "
                             f"в легенде {want_missing} из {want_total}")
            elif (got_missing, got_total) != (want_missing, want_total):
                problems.append(
                    f"{where}: написано «отсутствуют {want_missing} из {want_total}», "
                    f"в дереве {got_missing} из {got_total}")

        ctrl = CONTROLS_CLAIM_RE.search(claim)
        if ctrl:
            want_n, want_m = int(ctrl.group(1)), int(ctrl.group(2))
            if (want_n, want_m) != (n_controls, n_bundles):
                problems.append(
                    f"{where}: написано «контролей нет ({want_n}/{want_m})», "
                    f"в дереве {n_controls}/{n_bundles}"
                    + (f" ({', '.join(m['with_gate4'])}: GATE 4 в тексте)"
                       if n_gate4 else ""))

        if "артефакта нет" in claim:
            bundle = root / "lab" / "workcells" / "experiments" / "results" / rid
            if bundle.is_dir():
                problems.append(f"{where}: «артефакта нет», а каталог "
                                f"{bundle.relative_to(root)} существует")
            f = finding_for(root, rid)
            if f is not None:
                problems.append(f"{where}: «артефакта нет», а FINDING есть "
                                f"({f.relative_to(root)})")
            hits = [p for p in (root / "results" / "experiments").glob(f"*{rid}*")] \
                if (root / "results" / "experiments").is_dir() else []
            if hits:
                problems.append(f"{where}: «прогона в репо нет», а есть "
                                + ", ".join(h.relative_to(root).as_posix() for h in hits))
            continue

        # Класс, которого не было до 03.12: FINDING есть, а прогона нет. Синтез
        # серии D-Q7 (спектральное замыкание) оформлен артефактом, хотя бандла
        # прогона окна χ по этой строке не существует. Без этого класса легенда
        # вынуждена врать в одну из сторон: «артефакта нет» — ложь (FINDING есть),
        # «бандл» — ссылка на несуществующий каталог.
        if "FINDING без бандла" in claim:
            paths = [q for q in BACKTICK_RE.findall(claim) if q.endswith(".md")]
            if not paths:
                problems.append(f"{where}: «FINDING без бандла», а файл не назван")
                continue
            for rel in paths:
                if not (root / rel).exists():
                    problems.append(f"{where}: названного FINDING {rel} нет")
            bundle = root / "lab" / "workcells" / "experiments" / "results" / rid
            if bundle.is_dir():
                problems.append(f"{where}: «FINDING без бандла», а каталог "
                                f"{bundle.relative_to(root)} существует")
            continue

        if "бандл" in claim.lower():
            bundle = root / "lab" / "workcells" / "experiments" / "results" / rid
            if not bundle.is_dir():
                problems.append(f"{where}: заявлен бандл, а каталога нет")
                continue
            want_tracked = TRACKED_RE.search(claim)
            if want_tracked:
                want = want_tracked.group(1) == "в git"
                got = git_tracked(root, f"lab/workcells/experiments/results/{rid}")
                if got is None:
                    notes.append(f"{where}: git-статус не проверен (не git-дерево)")
                elif got != want:
                    problems.append(
                        f"{where}: написано «{want_tracked.group(1)}», "
                        f"а git {'знает' if got else 'не знает'} этот каталог")
            for part, label in (("FINDING", "FINDING"), ("PREREG", "PREREG")):
                if not any(p.name.upper().startswith(part) for p in bundle.iterdir()):
                    notes.append(f"{where}: в бандле нет {label} (заявлен «FINDING + "
                                 f"драйвер + confirmatory.csv»)")
            continue

        problems.append(f"{where}: клетка «артефакт» не распознана: {claim[:60]!r}")

    for key, cells in other.items():
        claim = cells[1] if len(cells) > 1 else ""
        where = f"легенда {key}"
        paths = [p for p in BACKTICK_RE.findall(claim) if "/" in p]
        if "/" in key and key not in paths:
            paths = [key] + paths   # в строке FINDING путь стоит в первой клетке
        if "только текст" not in claim:
            problems.append(f"{where}: не распознан класс утверждения: {claim[:60]!r}")
            continue
        if not paths:
            problems.append(f"{where}: «только текст», а файл не назван")
            continue
        first = root / paths[0]
        if not first.exists():
            problems.append(f"{where}: названного файла {paths[0]} нет")
        absent = [p for p in paths[1:] if p.startswith("results/")]
        for rel in absent:
            if (root / rel).exists():
                problems.append(f"{where}: «{rel} нет», а он есть")
            elif (root / pathlib.Path(rel).parent).is_dir():
                problems.append(f"{where}: «{rel} нет», а каталог прогона есть")
        contrast = CONTRAST_RE.search(claim)
        if contrast:
            run = root / "results" / "experiments" / contrast.group(1)
            if not (run / "analysis" / "summary.json").exists():
                problems.append(f"{where}: контраст {contrast.group(1)} не имеет "
                                f"analysis/summary.json — сравнение не с чем")
    return problems, notes, m


# --------------------------------------------------------------------------- #
# selftest: каждый класс дефекта обязан покраснеть
# --------------------------------------------------------------------------- #
def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    with tempfile.TemporaryDirectory(prefix="reg-artifacts-") as temp:
        root = pathlib.Path(temp)
        exps = root / "lab" / "workcells" / "experiments" / "results"
        db_dir = root / "lab" / "state"
        runs = root / "results" / "experiments"
        for d in (exps / "DQ1", db_dir, runs / "EXP-2026-4106" / "analysis", root / "docs"):
            d.mkdir(parents=True, exist_ok=True)
        (exps / "DQ1" / "FINDING-DQ1.md").write_text("# DQ1\nбез GATE 4\n", encoding="utf-8")
        (exps / "DQ1" / "PREREG-DQ1.md").write_text("# prereg\n", encoding="utf-8")
        (exps / "DQ1" / "confirmatory.csv").write_text("a,b\n1,2\n", encoding="utf-8")
        (runs / "EXP-2026-4106" / "analysis" / "summary.json").write_text("{}", encoding="utf-8")
        (root / "docs" / "FINDING-900.md").write_text("# 900\ntext only\n", encoding="utf-8")

        con = sqlite3.connect(str(db_dir / "control.db"))
        con.execute("create table messages (id text, body text, ref text)")
        con.execute("insert into messages values ('MSG-1', 'body MSG-1', 'MSG-1')")
        con.commit()
        con.close()

        def legend(missing_line: str = "1 из 2", b2_kind: str = "none",
                   controls: str = "0/1", a1_tracked: str = "в git") -> str:
            b2 = ("артефакта нет: прогона в репо нет, ссылки MSG-* в `control.db`: "
                  "отсутствуют 1 из 1") if b2_kind == "none" else \
                 f"бандл `lab/workcells/experiments/results/DQ2/` ({a1_tracked}); " \
                 f"контролей нет ({controls}); ссылки MSG-* в `control.db`: " \
                 f"отсутствуют 1 из 1"
            return (
                "# REG\n\n| ID | дата | находка | вердикт | числа | сообщения |\n"
                "|---|---|---|---|---|---|\n"
                "| DQ1 | 02.12 | находка A | вердикт | 1 | MSG-1, MSG-2 |\n"
                "| DQ2 | 02.12 | находка B | вердикт | 2 | MSG-3 |\n"
                "\n" + LEGEND_HEAD + "\n\n"
                "| ID | артефакт | чем перепроверить |\n|---|---|---|\n"
                f"| DQ1 | бандл `lab/workcells/experiments/results/DQ1/` ({a1_tracked}); "
                f"контролей нет ({controls}); ссылки MSG-* в `control.db`: "
                f"отсутствуют {missing_line} | `--check` |\n"
                f"| DQ2 | {b2} | `--check` |\n"
                "\n### FINDING без машинного следа\n\n"
                "| файл | артефакт | чем перепроверить |\n|---|---|---|\n"
                "| `docs/FINDING-900.md` | только текст: числа в прозе; машинного "
                "`results/experiments/EXP-2026-4101/summary.json` нет, в отличие от "
                "EXP-2026-4106 | `--check` |\n"
            )

        reg = exps / "REGISTRY.md"
        reg.write_text(legend(), encoding="utf-8")

        clean, notes, _ = audit(root)
        case("чистая легенда не краснеет", not clean)
        if clean:
            print("   ", clean[:3])

        reg.write_text(legend(missing_line="2 из 2"), encoding="utf-8")
        got, _, _ = audit(root)
        case("неверное число MSG-* краснеет",
             any("отсутствуют" in p for p in got))

        # Пустая таблица messages (seed схемы без данных) — сверять нечем:
        # число легенды не объявляется ложью, печатается НЕ ПРОВЕРЕНО.
        con = sqlite3.connect(str(db_dir / "control.db"))
        con.execute("delete from messages")
        con.commit()
        con.close()
        reg.write_text(legend(missing_line="2 из 2"), encoding="utf-8")
        got, notes_empty, _ = audit(root)
        case("пустая БД — MSG-число не объявляется ложью",
             not any("отсутствуют" in p for p in got)
             and any("не проверены" in n for n in notes_empty))
        con = sqlite3.connect(str(db_dir / "control.db"))
        con.execute("insert into messages values ('MSG-1', 'body MSG-1', 'MSG-1')")
        con.commit()
        con.close()

        reg.write_text(legend(controls="0/2"), encoding="utf-8")
        got, _, _ = audit(root)
        case("неверное число контролей краснеет",
             any("контролей нет" in p for p in got))

        reg.write_text(legend(), encoding="utf-8")
        (exps / "DQ1" / "controls.json").write_text("{}", encoding="utf-8")
        got, _, _ = audit(root)
        case("появился controls.json — «контролей нет» краснеет",
             any("контролей нет" in p for p in got))
        (exps / "DQ1" / "controls.json").unlink()

        reg.write_text(legend(b2_kind="bundle"), encoding="utf-8")
        got, _, _ = audit(root)
        case("заявлен бандл, которого нет — краснеет",
             any("заявлен бандл" in p for p in got))

        reg.write_text(legend(), encoding="utf-8")
        (exps / "DQ2").mkdir()
        got, _, _ = audit(root)
        case("«артефакта нет», а каталог появился — краснеет",
             any("артефакта нет" in p for p in got))
        (exps / "DQ2").rmdir()

        reg.write_text(legend(), encoding="utf-8")
        (runs / "EXP-2026-4101").mkdir()
        got, _, _ = audit(root)
        case("«summary.json нет», а прогон появился — краснеет",
             any("EXP-2026-4101" in p for p in got))
        (runs / "EXP-2026-4101").rmdir()

        reg.write_text(legend(), encoding="utf-8")
        (root / "docs" / "FINDING-DQ2.md").write_text("# DQ2\n", encoding="utf-8")
        got, _, _ = audit(root)
        case("«артефакта нет», а FINDING нашёлся — краснеет",
             any("FINDING" in p for p in got))
        (root / "docs" / "FINDING-DQ2.md").unlink()

        finding_only = ("FINDING без бандла: прогона в репо нет, есть "
                        "`docs/FINDING-DQ4.md` — синтез, не прогон")
        reg.write_text(legend().replace(
            "артефакта нет: прогона в репо нет, ссылки MSG-* в `control.db`: "
            "отсутствуют 1 из 1", finding_only), encoding="utf-8")
        got, _, _ = audit(root)
        case("«FINDING без бандла», FINDING отсутствует — краснеет",
             any("названного FINDING" in x for x in got))
        (root / "docs" / "FINDING-DQ4.md").write_text("# DQ4" + chr(10), encoding="utf-8")
        got, _, _ = audit(root)
        case("«FINDING без бандла» с существующим FINDING — не краснеет",
             not any("названного FINDING" in x for x in got))
        (exps / "DQ2").mkdir()
        got, _, _ = audit(root)
        case("«FINDING без бандла», а каталог прогона появился — краснеет",
             any("а каталог" in x for x in got))
        (exps / "DQ2").rmdir()
        (root / "docs" / "FINDING-DQ4.md").unlink()

        # строка реестра, для которой в легенде нет ответа
        head, tail = legend().split(LEGEND_HEAD, 1)
        tail = chr(10).join(ln for ln in tail.splitlines()
                            if not ln.startswith("| DQ2 |"))
        reg.write_text(head + LEGEND_HEAD + tail, encoding="utf-8")
        got, _, _ = audit(root)
        case("строка без ответа — краснеет",
             any("без ответа" in x for x in got))

        # обратная сторона: ответ есть, а строки такой нет
        reg.write_text(legend() + "| DQ99 | артефакта нет: прогона нет | `--check` |",
                       encoding="utf-8")
        got, _, _ = audit(root)
        case("легенда про несуществующую строку — краснеет",
             any("которых нет в реестре" in x for x in got))

        reg.write_text(legend().split(LEGEND_HEAD)[0], encoding="utf-8")
        got, _, _ = audit(root)
        case("легенды нет вовсе — краснеет",
             any("легенды" in p for p in got))

        # git-статус: только если git есть
        reg.write_text(legend(a1_tracked="вне git"), encoding="utf-8")
        try:
            subprocess.run(["git", "init", "-q", str(root)], check=True,
                           capture_output=True, timeout=60)
            subprocess.run(["git", "-C", str(root), "add",
                            "lab/workcells/experiments/results/DQ1"],
                           check=True, capture_output=True, timeout=60)
            got, notes, _ = audit(root)
            case("«вне git» для отслеживаемого каталога краснеет",
                 any("git" in p for p in got))
        except (OSError, subprocess.SubprocessError):
            print("  (git недоступен — случай с git-статусом пропущен)")

    total = ok + bad
    print(f"selftest: {ok}/{total}")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true",
                      help="числа и состояние строк (ничего не меняет)")
    mode.add_argument("--check", action="store_true",
                      help="сверить легенду реестра с деревом")
    mode.add_argument("--selftest", action="store_true",
                      help="planted defect обязан покраснеть")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    root = pathlib.Path(__file__).resolve().parents[1]
    if args.report:
        report(root)
        return 0

    problems, notes, _ = audit(root)
    for note in notes:
        print(f"НЕ ПРОВЕРЕНО {note}")
    if problems:
        for problem in problems:
            print(f"ВРЁТ {problem}")
        print(f"РАСХОЖДЕНИЙ: {len(problems)}")
        return 1
    print("легенда реестра совпадает с деревом: каждая строка отвечает, чем себя "
          "перепроверить")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
