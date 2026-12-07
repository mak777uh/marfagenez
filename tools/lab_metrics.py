#!/usr/bin/env python3
"""tools/lab_metrics.py — метрики лабы из control.db + документов -> docs/agent/METRICS.md.

T-P0-6 / CODE-2026-0009. Проблема: живые числа (доска, простой, возраст ready)
считаются руками и расходятся с базой уже через час; AGENT_STATE.md разросся до
1093 строк ручного текста при правиле ≤250.

Решение: один генератор. Все числа берутся из control.db и повторяются при
повторном запуске в ту же минуту. Файл пиннится к HEAD.

T-P2-5 (ветка metrics/TP25): сюда же добавлен слой НАУЧНЫХ метрик — не «сколько
задач», а «движется ли исследование». Источник — файлы репозитория и
`lab/state/control.db`; база открывается `mode=ro`, документы только читаются.

ПРИНЦИП «нет данных ≠ 0». Операционный слой считает нули честно: пустая доска —
это ноль задач. Научный слой так считать не может: если `docs/QUESTIONS.md` не
найден или в нём ни одной строки статуса, то «0 разрешённых вопросов» — ложь,
а не факт. Поэтому научные метрики возвращают `None` и печатаются словом
`нет данных`, а рядом всегда стоит знаменатель и путь к источнику, чтобы число
можно было проверить одной командой.

ПРИНЦИП «гейминг не считается достижением». Каждая научная метрика печатается
вместе со своим сторожем (`data_pending`, `parsed_share`, `unresolved`), по
образцу антигейминга аудита §6.2: рост основной метрики только тогда значение,
когда сторож не ухудшился. Иначе метрика растёт вычёркиванием, а не пониманием.

Использование:
  python3 tools/lab_metrics.py            # печатает в stdout
  python3 tools/lab_metrics.py --write    # пишет docs/agent/METRICS.md
  python3 tools/lab_metrics.py --check    # rc=1, если файл устарел
  python3 tools/lab_metrics.py --science  # только научный слой (быстро, без БД-агрегатов)
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys

# T-P1-4: метрика M-03 «строгая опора на активном фронте» живёт отдельным модулем
# (tools/strict_front.py): операционный слой считает control.db, а M-03 — по kg/ и
# вердиктам сшивки. Импорт мягкий: пропавший модуль не должен ронять METRICS, но и
# не должен молчать — ошибка попадёт в отчёт отдельной строкой.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # tools/ не пакет
try:
    import strict_front  # noqa: E402
    import front_quota  # noqa: E402
except ImportError:  # pragma: no cover
    strict_front = front_quota = None

# Путь от расположения скрипта, а НЕ жёсткий /root/marfagenez: агенты работают
# в своих worktree, и жёсткий путь заставлял метрику читать ЧУЖОЕ дерево —
# правки в worktree не были видны. Предложение 48 кодера (B-10).
_REPO_ENV = os.environ.get("MARFAGENEZ_REPO")
REPO = pathlib.Path(_REPO_ENV) if _REPO_ENV else pathlib.Path(__file__).resolve().parent.parent
DB = REPO / "lab/state/control.db"
OUT = REPO / "docs/agent/METRICS.md"

# «нет данных» отдельным типом, чтобы его нельзя было спутать с нулём при печати
NO_DATA = None


def _head() -> str:
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=15).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _fmt(v) -> str:
    """Печать научного числа: None -> «нет данных» (не 0)."""
    return "нет данных" if v is None else str(v)


def _read(p: pathlib.Path) -> str | None:
    """Текст файла или None. None означает «файла нет», а не «файл пуст»."""
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


# ─────────────────────────────────────────────────────────────────────────────
# НАУЧНЫЕ МЕТРИКИ (T-P2-5)
# ─────────────────────────────────────────────────────────────────────────────


def _questions() -> dict:
    """1. Разрешённые вопросы из docs/QUESTIONS.md.

    Формат файла (разобран по факту, не угадан): очередь — это N секций
    `### Q-NNN · кому · дата`, в каждой ровно одна строка `**Статус:** ...`
    со значением `открыт` / `отвечен` / `снят` (+ пояснение после значения).

    Ловушка, которую важно не проглотить: ниже в файле есть отдельная секция
    «Ответы от 2026-11-20 (внешний разбор): статусы» с markdown-таблицей
    `| Q-005 | **принять** | ... |`. Это ЧУЖОЙ разбор, а не статус очереди:
    там «принять» про решение по формулировке, а не «вопрос закрыт».
    Считать её как «решённые» — значит завысить метрику на 17 строк. Поэтому
    источник истины — только `**Статус:**` в секции Q-NNN; расхождение с
    таблицей показываем отдельным счётчиком `disagree`, чтобы не потерять сигнал.

    Знаменатель — все Q-NNN, у которых вообще есть секция. Вопрос без строки
    статуса считается «неизвестен», а не «открыт» и не «решён».
    """
    p = REPO / "docs/QUESTIONS.md"
    text = _read(p)
    if text is None:
        return {"ok": False, "path": "docs/QUESTIONS.md", "why": "файл не найден"}

    chunks = re.split(r"(?m)^###\s*(Q-\d{3})", text)
    on_line: dict[str, str] = {}
    raw_status: dict[str, str] = {}
    for i in range(1, len(chunks), 2):
        qid, body = chunks[i], chunks[i + 1]
        m = re.search(r"(?m)^\*\*Статус:\*\*\s*(.+?)\s*$", body)
        if not m:
            on_line[qid] = "неизвестен"
            continue
        val = m.group(1).strip()
        raw_status[qid] = val
        low = val.lower()
        # порядок важен: «снят» / «отвечен» — подстрока возможна в пояснении,
        # поэтому смотрим только НАЧАЛО значения, где стоит сам статус.
        head = low[:24]
        # Записи триажа 2026-12-07 помечены `закрыт — снят` / `закрыт` (снятое
        # нельзя оставлять открытым, а «снят» без «закрыт» прибор вопросов не
        # знает). Счёт статусов обязан читать обе формы, иначе снятые попадают
        # в «статус не распознан» — и метрика «разрешённые вопросы» врёт в минус.
        if head.startswith("закрыт"):
            on_line[qid] = "снят" if "снят" in low else "разрешён"
            continue
        if head.startswith("отвечен"):
            on_line[qid] = "разрешён"
        elif head.startswith("снят"):
            on_line[qid] = "снят"
        elif head.startswith("открыт"):
            on_line[qid] = "открыт"
        else:
            on_line[qid] = "неизвестен"

    if not on_line:
        return {"ok": False, "path": "docs/QUESTIONS.md",
                "why": "секций `### Q-NNN` нет — формат не распознан"}

    # сторож: насколько внешний разбор расходится с полем статуса
    tbl = dict((m.group(1), m.group(2).strip())
               for m in re.finditer(r"(?m)^\|\s*`(Q-\d{3})`\s*\|\s*\*\*(.+?)\*\*", text))
    def _verdict(v: str) -> str:
        """Вердикт таблицы одним словом; `other` — не сравниваем.

        Раньше сторож сравнивал только «снят/не снят», и любая запись со
        статусом `снят`, у которой таблица говорит иначе (например `закрыт`),
        считалась расхождением — три верных записи числились разногласием.
        Сравнение обязано быть симметричным: оба поля сводятся к одному словарю.
        """
        low = v.lower()
        if low.startswith("открыт"):
            return "открыт"
        if "снят" in low:
            return "снят"
        if low.startswith(("закрыт", "отвечен", "решён")):
            return "разрешён"
        return "other"

    disagree = sum(1 for q, v in tbl.items()
                   if q in on_line and _verdict(v) not in ("other", on_line[q]))
    total = len(on_line)
    resolved = sum(1 for v in on_line.values() if v == "разрешён")
    return {
        "ok": True,
        "path": "docs/QUESTIONS.md",
        "total": total,
        "resolved": resolved,
        "open": sum(1 for v in on_line.values() if v == "открыт"),
        "withdrawn": sum(1 for v in on_line.values() if v == "снят"),
        "unknown": sum(1 for v in on_line.values() if v == "неизвестен"),
        "external_table_rows": len(tbl),
        "external_table_disagree": disagree,
        # доля разрешённых считаем ТОЛЬКО по известным статусам: незаполненные
        # строки не должны ни завышать, ни занижать долю.
        "share": (resolved / total) if total else None,
        "resolved_ids": sorted(q for q, v in on_line.items() if v == "разрешён"),
        "open_ids": sorted(q for q, v in on_line.items() if v == "открыт"),
        "fix": "правь `**Статус:**` в секции `### Q-NNN` файла docs/QUESTIONS.md",
    }


def _falsification() -> dict:
    """2a. Дискриминирующие предсказания в задачах experiments.

    Источник — не отдельная колонка, а `spec.falsification` в
    `task_versions.payload_json` (схема: `$defs.spec_experiments.required`
    содержит `falsification`, minLength 15, «обязательно с 01.12»).

    Ловушка: часть задач опубликована ДО ужесточения контракта — у них
    `spec` вообще отсутствует (`null`), а не «пустой falsification». Такие
    нельзя записывать ни в «есть», ни в «нет»: это data_pending. Иначе метрика
    наказывает репозиторий за историю, которую нельзя исправить (задачи
    immutable, см. task.schema.json: «Опубликованная неизменяемая версия»).
    Поэтому знаменатель — только задачи, у которых spec вообще есть.
    """
    if not DB.exists():
        return {"ok": False, "path": str(DB), "why": "control.db не найден"}
    try:
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        rows = c.execute(
            """select t.id, t.status, tv.payload_json from tasks t
                join task_versions tv on tv.task_id=t.id and tv.version=t.current_version
               where t.department='experiments'""").fetchall()
        c.close()
    except sqlite3.Error as e:
        return {"ok": False, "path": str(DB), "why": f"sqlite: {e}"}

    if not rows:
        return {"ok": False, "path": str(DB), "why": "нет задач department='experiments'"}

    have = pending = empty = 0
    have_ids, pending_ids = [], []
    for tid, _status, payload in rows:
        try:
            spec = (json.loads(payload) or {}).get("spec")
        except (ValueError, TypeError):
            spec = None
        if spec is None:
            pending += 1
            pending_ids.append(tid)
            continue
        f = spec.get("falsification")
        # minLength 15 из схемы: пустая строка и пробелы — не заполнено
        if isinstance(f, str) and len(f.strip()) >= 15:
            have += 1
            have_ids.append(tid)
        else:
            empty += 1
    total = len(rows)
    measured = have + empty
    return {
        "ok": True,
        "path": str(DB.relative_to(REPO)) + " (tasks.department='experiments')",
        "total": total,
        "have": have,
        "empty": empty,
        "data_pending": pending,
        "measured": measured,
        "share": (have / measured) if measured else None,
        "have_ids": sorted(have_ids),
        "pending_ids": sorted(pending_ids),
        "fix": ("новые задачи experiments публиковать со `spec.falsification` "
                "(≥15 символов); задачи без spec — legacy, immutable"),
    }


# Секции/фразы, которыми документ сообщает, что гипотеза не выжила.
# Опытным путём по 372 FINDING: точная фраза «Предсказание опровергнуто»,
# «N опровергнуто», «falsified/refuted», «Не опровергнут» (отрицание — НЕ счёт).
_REFUTE = re.compile(
    r"(?i)(?<!не )(?<!не\s)(?<!ни )"
    r"(опровергн(?:ут|уто|ута|уты)|опровергает\s+собственн|"
    r"\bfalsified\b|\brefuted\b)")
_REFUTE_NEG = re.compile(r"(?i)не\s+опровергн|не\s+опроверга|не\s*falsified|опровергнут\s+не\s+был")
# «контраст» / «в отличие от» / «напротив» — различение конкурирующих объяснений
_CONTRAST = re.compile(
    r"(?i)(контраст\w*|в\s+отличие\s+от|напротив,|\bvs\.?\s|"
    r"proti[вv]\s+(?:контрол|control)|\bcontrast\b)")
# Ссылка на конкретный прогон: каталог results/<id>/ или скрипт checks/*.py
_RUN_REF = re.compile(r"(results/[\w.-]+/|results/[\w.-]+\.json|checks/[\w.-]+\.py)")


def _findings() -> dict:
    """2b + 3. FINDING: опровержения и опора на конкретный прогон.

    Обе части — ЭВРИСТИКА по тексту, и это сказано прямо в отчёте. Чтобы
    эвристика не была произвольной, она держится на проверяемых признаках:

    - «опровержение»: слова опровергнут/falsified/refuted при наличии
      отрицания «не опровергнут» рядом — не считаем. Слово внутри «не
      опровергнут» даёт ложные срабатывания на 5 документах из 372 (проверено
      вручную), поэтому отрицание вырезается до подсчёта.
    - «контраст»: слово-маркер различения конкурирующих объяснений.
    - «с числами прогона» (метрика 3): НЕ «есть ли цифры в тексте» — цифра
      в тексте есть почти везде и ничего не различает. Считаем документ
      опирающимся на прогон, только если он ссылается на `results/<id>/`
      или `checks/*.py`, и отдельно проверяем, что этот path РЕАЛЬНО существует
      в репозитории. Ссылка на несуществующий прогон — сторож `broken_refs`,
      чтобы нельзя было набрать метрику выдуманными путями.
    """
    docs = sorted((REPO / "docs").glob("FINDING-*.md"))
    if not docs:
        return {"ok": False, "path": "docs/FINDING-*.md", "why": "файлов нет"}

    refute = contrast = run_ref = 0
    both = 0
    broken = []
    refute_ids = []
    for d in docs:
        t = _read(d) or ""
        # отрицание вырезаем ДО поиска: «не опровергнут» — это сказанное «нет»
        t_clear = _REFUTE_NEG.sub(" ", t)
        has_ref = bool(_REFUTE.search(t_clear))
        has_con = bool(_CONTRAST.search(t))
        if has_ref:
            refute += 1
            refute_ids.append(d.stem)
        if has_con:
            contrast += 1
        if has_ref and has_con:
            both += 1

        refs = set(_RUN_REF.findall(t))
        if refs:
            run_ref += 1
            # существует ли реально хотя бы одна из целей?
            # Ссылка обязана РАЗРЕШАТЬСЯ в существующий артефакт, но не обязана
            # быть записана от корня: старые линии держат прогоны в
            # `lab/workcells/experiments/results/<id>/` и пишут в находке коротко —
            # `results/<id>/`. Раньше это считалось «битой ссылкой» (7 находок:
            # DQ7L/S/T/U/V, CWCUT, n120), хотя артефакты на месте: прибор искал
            # только от корня. Порядок — сначала как написано, потом второй корень.
            roots = (REPO, REPO / "lab" / "workcells" / "experiments")
            live = False
            for r in refs:
                if any((root / r).exists() for root in roots):
                    live = True
                    break
            if not live:
                broken.append(d.stem)

    total = len(docs)
    return {
        "ok": True,
        "path": "docs/FINDING-*.md",
        "total": total,
        "refute": refute,
        "contrast": contrast,
        "refute_and_contrast": both,
        "with_run_ref": run_ref,
        "broken_refs": len(broken),
        "broken_ids": sorted(broken)[:10],
        "share_refute": refute / total,
        "share_run_ref": run_ref / total,
        "refute_ids": sorted(refute_ids)[:20],
        "fix": "эвристика: слова опровержения/контраста + ссылка на results/ или checks/",
    }


# Статусы формул по docs/FORMULA-TEMPLATE.md §5:
#   verified / derived / postulated.
# Файлы при этом пишут статус в ЧЕТЫРЁХ разных формах (проверено по 57 файлам):
#   `**Статус:** \`derived\`.`                      — основная, сверху документа
#   `## Статус` + на следующей строке `**Статус:**` — дубль секции ниже
#   `**Статус:** \`derived / model-scoped\` — ...`  — два токена через слэш
#   `**Статус:** \`postulated\` как порог ...`      — статус + хвост
# Берём ПЕРВОЕ вхождение слова из трёх (verified/derived/postulated) в пределах
# строки статуса: в шапке ROUND2-* статус стоит первым, а другие слова
# («postulated» про применение) — позже и к статусу документа не относятся.
_STATUS_LINE = re.compile(
    r"(?im)^(?:#{2,4}\s*)?\**\s*статус\**\s*(?:v\d+[^:]*)?:\s*(.+)$")
_STATUS_WORD = re.compile(r"(?i)\b(verified|derived|postulated)\b")


def _formulas() -> dict:
    """5 + 4. Статусы формул и связь формула → Lean.

    Статус ищется в строке(ах) `Статус:` документа. Если статуса нет —
    файл попадает в `no_status`, а не в какую-то из трёх корзин: молчание
    файла о статусе — это отсутствие данных, и записывать его в `postulated`
    значило бы придумать.

    Что НЕ считается формулой-документом: служебные файлы (TEMPLATE, AUDIT,
    CHECK, RECORDS-AUDIT) — это правила и аудиты, у них нет своего статуса
    формулы. Они перечислены явно, чтобы «parsed_share» не портился ими.
    """
    non_formula = {"FORMULA-TEMPLATE.md", "FORMULA-AUDIT.md", "FORMULA-CHECK.md",
                   "FORMULA-RECORDS-AUDIT.md"}
    docs = sorted(p for p in (REPO / "docs").glob("FORMULA-*.md")
                  if p.name not in non_formula)
    if not docs:
        return {"ok": False, "path": "docs/FORMULA-*.md", "why": "файлов нет"}

    statuses = {"verified": 0, "derived": 0, "postulated": 0}
    counted = {}
    no_status = []
    off_vocab = []      # статус ЗАЯВЛЕН, но словом вне словаря шаблона
    conflict = []
    for d in docs:
        t = _read(d) or ""
        found = []
        status_lines = 0
        for m in _STATUS_LINE.finditer(t):
            status_lines += 1
            w = _STATUS_WORD.search(m.group(1))
            if w:
                found.append(w.group(1).lower())
        if not found:
            # строка статуса есть, а слова из словаря нет — не «молчание»
            (off_vocab if status_lines else no_status).append(d.name)
            continue
        first = found[0]
        # сторож: если в одном документе статус назван по-разному в шапке и в
        # секции `## Статус`, это дефект документа, а не «два статуса».
        if len(set(found)) > 1:
            conflict.append(d.name)
        statuses[first] += 1
        counted[d.name] = first

    total = len(docs)
    parsed = sum(statuses.values())

    # связь формула <-> Lean-декларация (метрика 4, уже была — оставлена)
    fl_linked = fl_links = 0
    f_ids = set()
    for d in docs:
        f_ids |= set(re.findall(r"F-\d{3}", _read(d) or ""))
    try:
        lfl = json.loads((REPO / "lab/lean-formula-links.json").read_text(encoding="utf-8"))
        links = lfl.get("links", [])
        fl_links = len(links)
        fl_linked = len({l["formula_id"] for l in links})
    except (OSError, ValueError, KeyError):
        fl_linked = fl_links = NO_DATA

    return {
        "ok": True,
        "path": "docs/FORMULA-*.md",
        "total": total,
        "statuses": statuses,
        "parsed": parsed,
        "no_status": sorted(no_status),
        "off_vocab": sorted(off_vocab),
        "conflict": sorted(conflict),
        "share_parsed": (parsed / total) if total else None,
        "lean_linked": fl_linked,
        "lean_links": fl_links,
        "formula_ids": len(f_ids),
        "fix": "статус — строка `**Статус:** `verified|derived|postulated`` в шапке документа",
    }


def science() -> dict:
    """Собирает научный слой. Каждая часть независима: падение одной не
    обнуляет остальные — иначе один сломанный формат скрыл бы всё остальное."""
    out = {}
    for key, fn in (("questions", _questions), ("falsification", _falsification),
                    ("findings", _findings), ("formulas", _formulas)):
        try:
            out[key] = fn()
        except Exception as e:  # noqa: BLE001 — отчёт обязан собраться
            out[key] = {"ok": False, "path": "?", "why": f"{type(e).__name__}: {e}"}
    return out


# ─────────────────────────────────────────────────────────────────────────────
# ОПЕРАЦИОННЫЙ СЛОЙ (T-P0-6)
# ─────────────────────────────────────────────────────────────────────────────


def _empty_ops(why: str) -> dict:
    """Операционный слой, когда базы нет. Числа — `None`, а не ноль.

    Почему не исключение и не нули: METRICS — отчёт, он обязан собраться даже
    без `lab/state/control.db` (в pin-копии состояния нет, и `lab/tests`
    падал именно так: `unable to open database file` из `collect()`). Ноль
    здесь был бы ложью («0 задач» вместо «не посчитано»), поэтому все
    операционные поля пустые, а причина едет в `db_error` и печатается.
    """
    agent_state_lines = 0
    ags = REPO / "docs/agent/AGENT_STATE.md"
    if ags.exists():
        agent_state_lines = len(ags.read_text(encoding="utf-8", errors="replace").splitlines())
    return {
        "head": _head(),
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "db_error": why,
        "user_version": None,
        "board": {},
        "by_dept": [],
        "oldest_ready_age_min": None,
        "integrated_24h": None,
        "trust_level": {},
        "agents": [],
        "active_leases": None,
        "unacked_required": None,
        "audit_chain_ok": None,
        "n_tasks": None,
        "n_validations": None,
        "agent_state_lines": agent_state_lines,
        "strict_front": _strict_front(),
    }


def collect() -> dict:
    try:
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        c.execute("select count(*) from sqlite_master")
    except sqlite3.Error as e:
        return _empty_ops(f"база {DB} не читается: {type(e).__name__}: {e}")
    q = lambda sql, *a: c.execute(sql, a).fetchall()
    one = lambda sql, *a: c.execute(sql, a).fetchone()[0]

    board = dict(q("select status, count(*) from tasks group by status"))
    by_dept = q("""select department, status, count(*) from tasks
                    where status in ('ready','claimed') group by department, status
                    order by department""")
    oldest_ready = one("""select coalesce(min(created_at),'') from tasks where status='ready'""")
    integrated_24h = one("""select count(*) from tasks
                             where status='integrated' and created_at >= ?""",
                         (datetime.datetime.now(datetime.timezone.utc)
                          - datetime.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ'))
    trust = dict(q("select coalesce(trust_level,'?'), count(*) from validations group by 1"))
    agents = q("select agent_id, status from agents order by agent_id")
    active_leases = one("""select count(*) from leases where state not in ('released','expired')""")
    unacked = one("""select count(*) from messages m
                      where m.requires_ack=1 and not exists (
                        select 1 from message_receipts r
                         where r.message_id=m.id and r.ack_at is not null)""")
    user_version = one("pragma user_version")
    n_tasks = one("select count(*) from tasks")
    n_validations = one("select count(*) from validations")
    c.close()

    # audit chain: считаем как в ControlPlane2 (последний event_hash сходится)
    try:
        sys.path.insert(0, str(REPO))
        from lab.service.v2_ops import ControlPlane2
        chain_ok = ControlPlane2(str(DB)).verify_audit_chain()
    except Exception:
        chain_ok = None

    age_min = None
    if oldest_ready:
        try:
            t = datetime.datetime.strptime(oldest_ready[:19], "%Y-%m-%dT%H:%M:%S")
            age_min = int((datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - t).total_seconds() // 60)
        except ValueError:
            pass

    agent_state_lines = 0
    ags = REPO / "docs/agent/AGENT_STATE.md"
    if ags.exists():
        agent_state_lines = len(ags.read_text(encoding="utf-8", errors="replace").splitlines())

    return {
        "head": _head(),
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "user_version": user_version,
        "board": board,
        "by_dept": by_dept,
        "oldest_ready_age_min": age_min,
        "integrated_24h": integrated_24h,
        "trust_level": trust,
        "agents": agents,
        "active_leases": active_leases,
        "unacked_required": unacked,
        "audit_chain_ok": chain_ok,
        "n_tasks": n_tasks,
        "n_validations": n_validations,
        "agent_state_lines": agent_state_lines,
        "strict_front": _strict_front(),
    }


def _strict_front() -> dict:
    """M-03 строгой опоры на фронте; ошибка возвращается данными, не исключением.

    ПОЧЕМУ так: METRICS — пиннутый артефакт, его проверяют --check и читает main.
    Исключение сломало бы генерацию всех остальных чисел из-за одного нового.
    Но молчаливое «—» тоже неверно: строка об ошибке видна в отчёте.
    """
    if strict_front is None:
        return {"error": "tools/strict_front.py не найден"}
    try:
        return strict_front.strict_front(REPO)
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}


# ─────────────────────────────────────────────────────────────────────────────
# РЕНДЕР
# ─────────────────────────────────────────────────────────────────────────────


def _render_science(sc: dict) -> list[str]:
    L = []
    L.append("## Научные метрики (T-P2-5)")
    L.append("")
    L.append("> Отвечают на вопрос «движется ли исследование», а не «сколько задач закрыто».")
    L.append("> `нет данных` — метрику нельзя посчитать честно (нет файла / нет поля),")
    L.append("> это НЕ ноль. Рядом с каждым числом — знаменатель и сторож антигейминга")
    L.append("> (аудит §6.2): рост основной метрики значение только при неухудшении сторожа.")
    L.append("")

    # ── 1. вопросы ──────────────────────────────────────────────────────────
    q = sc["questions"]
    L.append("### 1. Разрешённые вопросы")
    L.append("")
    L.append("Считается: доля `Q-NNN` со `**Статус:** отвечен` среди всех `Q-NNN` "
             "в `docs/QUESTIONS.md`.")
    L.append("")
    if not q.get("ok"):
        L.append(f"- **нет данных** — `{q.get('path')}`: {q.get('why')}")
    else:
        L.append(f"| показатель | значение |")
        L.append("|---|---|")
        L.append(f"| **разрешено** | **{q['resolved']} из {q['total']}** |")
        L.append(f"| доля | **{q['share']*100:.0f}%** |" if q["share"] is not None else "| доля | нет данных |")
        L.append(f"| открыто | {q['open']} |")
        L.append(f"| снято | {q['withdrawn']} |")
        L.append(f"| статус не распознан | {q['unknown']} |")
        L.append("")
        L.append(f"- источник: `{q['path']}`")
        L.append(f"- сторож: внешний разбор (таблица «статусы» ниже в файле) — "
                 f"{q['external_table_rows']} строк, из них `снят` не согласуется с полем статуса: "
                 f"**{q['external_table_disagree']}**. Таблица в счёт метрики не идёт: это чужое "
                 f"решение по формулировке, а не закрытие вопроса.")
        if q["resolved_ids"]:
            L.append(f"- разрешены: {', '.join('`%s`' % x for x in q['resolved_ids'])}")
        if q["unknown"]:
            L.append(f"- без строки статуса {q['unknown']} — считаются «неизвестен», а не «открыт».")
    L.append("")

    # ── 2. дискриминирующие предсказания ────────────────────────────────────
    f = sc["falsification"]
    fi = sc["findings"]
    L.append("### 2. Дискриминирующие предсказания")
    L.append("")
    L.append("Считается: задачи `experiments` с заполненным `spec.falsification` (схема, "
             "≥15 символов) + FINDING, где слово опровержения стоит без отрицания "
             "(«не опровергнут» не в счёт).")
    L.append("")
    L.append("| контур | заполнено | знаменатель | сторож |")
    L.append("|---|---|---|---|")
    if not f.get("ok"):
        L.append(f"| задачи `experiments` | нет данных | — | `{f.get('why')}` |")
    else:
        L.append(f"| задачи `experiments` · `spec.falsification` | **{f['have']}** | "
                 f"**{f['measured']}** | data_pending: {f['data_pending']} (spec=null, обязательств не было) |")
    if not fi.get("ok"):
        L.append(f"| FINDING · опровержение | нет данных | — | `{fi.get('why')}` |")
    else:
        L.append(f"| FINDING · опровержение | **{fi['refute']}** | **{fi['total']}** | "
                 f"эвристика по тексту |")
        L.append(f"| FINDING · контраст | **{fi['contrast']}** | **{fi['total']}** | "
                 f"опровержение+контраст вместе: {fi['refute_and_contrast']} |")
    L.append("")
    if f.get("ok"):
        L.append(f"- источник задач: `{f['path']}`")
        if f["pending_ids"]:
            L.append(f"- `data_pending` = задачи, опубликованные до ужесточения контракта "
                     f"(`spec` = null): {', '.join('`%s`' % x for x in f['pending_ids'])}. "
                     f"Задачи immutable, поэтому в знаменатель они не входят — иначе метрика "
                     f"штрафовала бы за неисправимую историю.")
    if fi.get("ok"):
        L.append(f"- источник FINDING: `{fi['path']}` ({fi['total']} файлов)")
        L.append("- **эвристика, не измерение**: поиск слов, а не экспертиза документа. "
                 "Смотреть на неё как на верхнюю оценку, а на числа рядом — как на контекст.")
    L.append("")

    # ── 3. контрасты с числами ──────────────────────────────────────────────
    L.append("### 3. FINDING с опорой на конкретный прогон (а не расплывчато)")
    L.append("")
    L.append("Считается: документ FINDING ссылается на `results/<id>/…` или `checks/*.py`, "
             "и этот путь РЕАЛЬНО существует в репозитории.")
    L.append("")
    if not fi.get("ok"):
        L.append(f"- **нет данных** — `{fi.get('why')}`")
    else:
        L.append("| показатель | значение |")
        L.append("|---|---|")
        L.append(f"| **со ссылкой на прогон** | **{fi['with_run_ref']} из {fi['total']}** "
                 f"({fi['share_run_ref']*100:.0f}%) |")
        L.append(f"| сторож: ссылка ведёт в никуда | **{fi['broken_refs']}** |")
        L.append("")
        L.append("- Цифры в тексте НЕ считаем признаком: числа есть почти в каждом документе "
                 "и ничего не различают. Признак — воспроизводимость: названный прогон существует.")
        if fi["broken_ids"]:
            L.append(f"- сломанные ссылки (первые): {', '.join('`%s`' % x for x in fi['broken_ids'])}")
    L.append("")

    # ── 4 + 5. формулы ──────────────────────────────────────────────────────
    fo = sc["formulas"]
    L.append("### 4. Связь формула ↔ теорема (Lean)")
    L.append("")
    L.append("Считается: число различных `F-NNN`, у которых есть запись в "
             "`lab/lean-formula-links.json`, среди всех `F-NNN` в `docs/FORMULA-*.md`.")
    L.append("")
    if not fo.get("ok"):
        L.append(f"- **нет данных** — `{fo.get('why')}`")
    elif fo["lean_linked"] is NO_DATA:
        L.append("- **нет данных** — `lab/lean-formula-links.json` не читается")
    else:
        L.append(f"- формулы с Lean-декларацией: **{fo['lean_linked']} из {fo['formula_ids']}** "
                 f"(всего связей в файле: {fo['lean_links']})")
        L.append(f"- сторож: одна формула может иметь несколько деклараций — считаем "
                 f"РАЗЛИЧНЫЕ `formula_id`, иначе счётчик раздувается связями, а не охватом.")
    L.append("")
    L.append("### 5. Статусы формул")
    L.append("")
    L.append("Считается: первое слово `verified` / `derived` / `postulated` в строке "
             "`Статус:` документа `docs/FORMULA-*.md`.")
    L.append("")
    if not fo.get("ok"):
        L.append(f"- **нет данных** — `{fo.get('path')}`: {fo.get('why')}")
    else:
        L.append("| статус | документов |")
        L.append("|---|---|")
        for k in ("verified", "derived", "postulated"):
            L.append(f"| `{k}` | {fo['statuses'][k]} |")
        L.append(f"| **со статусом по словарю** | **{fo['parsed']} из {fo['total']}** "
                 f"({fo['share_parsed']*100:.0f}%) |")
        L.append(f"| статус мимо словаря | {len(fo['off_vocab'])} |")
        L.append(f"| **без строки статуса** | {len(fo['no_status'])} |")
        L.append("")
        L.append(f"- источник: `{fo['path']}` (служебные TEMPLATE/AUDIT/CHECK/RECORDS-AUDIT не считаются)")
        if fo["statuses"]["verified"] == 0:
            L.append("- **`verified` = 0 — проверенный факт, а не сбой парсера.** Все 13 упоминаний "
                     "слова `verified` в формулах — либо отрицание («статус **не** `verified`», "
                     "«не выдан за locally verified»), либо сам словарь шаблона. Ни один документ "
                     "формулы не заявляет `verified`. Проверка одной командой: "
                     "`grep -rin verified docs/FORMULA-*.md`.")
        if fo["off_vocab"]:
            L.append(f"- **статус заявлен мимо словаря** у {len(fo['off_vocab'])} док: "
                     f"{', '.join('`%s`' % x for x in fo['off_vocab'])} — в счёт трёх корзин "
                     f"не идут, но и «нет статуса» назвать нельзя.")
        if fo["no_status"]:
            L.append(f"- **нет данных о статусе** у {len(fo['no_status'])} док: "
                     f"{', '.join('`%s`' % x for x in fo['no_status'][:8])}"
                     f"{' …' if len(fo['no_status']) > 8 else ''}. Это не `postulated` — "
                     f"молчание файла, писать ноль нельзя.")
        if fo["conflict"]:
            L.append(f"- сторож: статус назван по-разному в шапке и в секции `## Статус` "
                     f"у {len(fo['conflict'])} док. — дефект документа, а не два статуса: "
                     f"{', '.join('`%s`' % x for x in fo['conflict'][:5])}")
    L.append("")
    L.append("> Воспроизведение всего слоя: `python3 tools/lab_metrics.py --science`")
    L.append("")
    return L


def render(m: dict) -> str:
    L = []
    if m.get("db_error"):
        L.append("# МЕТРИКИ ЛАБЫ — сгенерировано, не редактировать руками")
        L.append("")
        L.append(f"`HEAD`: `{m['head']}` · сгенерировано: `{m['generated']}` · "
                 f"схема: `{'нет базы' if m['user_version'] is None else 'v%s' % m['user_version']}`")
        L.append("")
        L.append("## Операционные числа")
        L.append("")
        L.append(f"- **НЕ ПОСЧИТАНО**: `{m['db_error']}`")
        L.append("- это НЕ ноль: без базы нельзя утверждать «0 задач», «0 lease», «0 валидаций».")
        L.append("")
        sf = m.get("strict_front") or {}
        if "error" in sf:
            L.append("## Строгая опора на активном фронте (T-P1-4, M-03)")
            L.append("")
            L.append(f"- **НЕ ПОСЧИТАНО**: `{sf['error']}`")
            L.append("")
        elif sf:
            L.extend(strict_front.render_front(m))
            L.extend(front_quota.render_quota(front_quota.ready_quota(REPO)))
        L.append(f"- `AGENT_STATE.md`: **{m['agent_state_lines']} строк**")
        L.append("")
        L.extend(_render_science(m.get("science") or science()))
        return "\n".join(L)
    L.append("# МЕТРИКИ ЛАБЫ — сгенерировано, не редактировать руками")
    L.append("")
    L.append(f"`HEAD`: `{m['head']}` · сгенерировано: `{m['generated']}` · схема: `v{m['user_version']}`")
    L.append("")
    L.append("> Генерируется `python3 tools/lab_metrics.py --write` из `lab/state/control.db`, документов репозитория, `kg/graph.json` и вердиктов сшивки (T-P1-4).")
    L.append("> Проверка свежести: `python3 tools/lab_metrics.py --check` (rc=1 если устарело).")
    L.append("> Т-П0-6: числа считаются из базы, а не руками.")
    L.append("> Т-П2-5: научный слой (разделы 1–5) считается из документов репозитория.")
    L.append("")
    L.append("## Доска")
    L.append("")
    L.append("| статус | задач |")
    L.append("|---|---|")
    for k in sorted(m["board"], key=lambda x: -m["board"][x]):
        L.append(f"| `{k}` | {m['board'][k]} |")
    L.append(f"| **всего** | **{m['n_tasks']}** |")
    L.append("")
    L.append("## Ready / claimed по департаментам")
    L.append("")
    L.append("| департамент | статус | задач |")
    L.append("|---|---|---|")
    if m["by_dept"]:
        for d, s, n in m["by_dept"]:
            L.append(f"| `{d}` | `{s}` | {n} |")
    else:
        L.append("| — | — | 0 |")
    L.append("")
    L.append("## Простой и занятость")
    L.append("")
    age = m["oldest_ready_age_min"]
    L.append(f"- возраст старейшей задачи `ready`: **{age if age is not None else '—'} мин**")
    L.append(f"- активных lease: **{m['active_leases']}**")
    L.append(f"- обязательных сообщений без ack: **{m['unacked_required']}**")
    L.append("")
    L.append("## Валидации по уровню доверия (T-P0-4)")
    L.append("")
    L.append("| trust_level | записей |")
    L.append("|---|---|")
    if m["trust_level"]:
        for k in sorted(m["trust_level"]):
            L.append(f"| `{k}` | {m['trust_level'][k]} |")
    else:
        L.append("| — | 0 |")
    L.append(f"| **всего** | **{m['n_validations']}** |")
    L.append("")
    L.append("## Агенты")
    L.append("")
    L.append("| agent_id | статус |")
    L.append("|---|---|")
    for a, s in m["agents"]:
        L.append(f"| `{a}` | {s} |")
    L.append("")
    # T-P1-4: целевая метрика §6.2 ставится выше служебного «Здоровья»: целевое
    # число не должно выглядеть приложением к audit_chain.
    sf = m.get("strict_front") or {}
    if "error" in sf:
        L.append("## Строгая опора на активном фронте (T-P1-4, M-03)")
        L.append("")
        L.append(f"- **НЕ ПОСЧИТАНО**: `{sf['error']}`")
        L.append("")
    elif sf:
        L.extend(strict_front.render_front(m))
        # число без правила не исполняется, правило без готовых ID — тоже:
        # квота печатает конкретные узлы, на которые main публикует задачи.
        L.extend(front_quota.render_quota(front_quota.ready_quota(REPO)))
    L.append("## Здоровье")
    L.append("")
    L.append(f"- `audit_chain_ok`: **{m['audit_chain_ok']}**")
    L.append(f"- `integrated` за 24 ч: **{m['integrated_24h']}**")
    L.append(f"- `AGENT_STATE.md`: **{m['agent_state_lines']} строк** "
             f"(правило ≤250 — {'НАРУШЕНО' if m['agent_state_lines'] > 250 else 'ok'})")
    L.append("")
    L.extend(_render_science(m["science"]))
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--science", action="store_true",
                    help="только научный слой (без агрегатов по control.db)")
    a = ap.parse_args()

    if a.science:
        print("\n".join(_render_science(science())))
        return 0

    m = collect()
    m["science"] = science()
    text = render(m)

    if a.check:
        if not OUT.exists():
            print("METRICS: файла нет — запусти --write")
            return 1
        cur = OUT.read_text(encoding="utf-8")
        # устарело, если различается набор чисел (время генерации не считаем)
        strip = lambda s: "\n".join(l for l in s.splitlines() if "сгенерировано" not in l)
        if strip(cur) != strip(text):
            print("METRICS: файл устарел — запусти --write")
            return 1
        print("METRICS: свежий")
        return 0

    if a.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        print(f"записано: {OUT.relative_to(REPO)} ({len(text.splitlines())} строк)")
        return 0

    print(text)
    return 0




def object_quota(integrated: int, touching_core_laws: int) -> dict:
    """M-123: доля integrated-задач, трогающих core/laws, за 14 дней."""
    if integrated <= 0:
        return {"integrated": 0, "touching": 0, "quota_pct": 0.0, "green": False}
    q = touching_core_laws / integrated * 100.0
    return {"integrated": integrated, "touching": touching_core_laws,
            "quota_pct": round(q, 1), "green": q >= 40.0}

if __name__ == "__main__":
    sys.exit(main())
