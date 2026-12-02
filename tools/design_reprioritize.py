#!/usr/bin/env python3
"""tools/design_reprioritize.py — очередь дизайнов можно ПЕРЕПИСАТЬ по Lean-контексту.

## Правило владельца (02.12)

> «Лаба может после чтения теорем или графа перед дизайном МЕНЯТЬ сами дизайны
> и их очередь, так как импактнее для цели.»

Это не «прочитать и продолжить». Это **право переписать план**: если Lean уже
доказал то, что дизайн собирался проверять, — дизайн снимается или
переписывается; если Lean открыл следствие, которое никто не проверял, — оно
поднимается в очереди.

## Что делает

    --report                  что доказано / что стало неактуальным / что новое
    --propose                 показать новую очередь (было → стало → причина), файл НЕ менять
    --apply                   переставить пункты очереди в docs/DESIGN-QUEUE.md (+ блок отчёта)

`--propose` и `--apply` считают порядок ОДНОЙ функцией `plan()` — что видно,
то и пишется. `--apply` не «добавляет совет в маркеры», он:

1. переставляет секции `## … D-Qn — …` в приоритетном порядке;
2. переносит снятые (дубль, уже закрытый) в хвост и снимает у них статус
   кандидата — заголовок `## Кандидат в майнинге D-Qn — …` становится
   `## Снято D-Qn — … (vLean)`. Это не косметика: `tools/strict_front.py`
   считает живыми дизайны, чей заголовок содержит `D-Qn`, и живой снятый дизайн
   продолжал бы активировать узлы фронта;
3. перенумеровывает ручной список «Импактный порядок прогонов», если он есть;
4. дописывает блок отчёта между маркерами `REPRIORITIZE:auto` (без маркеров —
   создаёт их).

Блок отчёта несёт машинную базовую линию (`REPRIORITIZE:baseline`): порядок,
который был в файле ДО первой перестановки. Позиции «было» берутся из неё, а не
из текущего расположения секций — иначе второй `--apply` объявлял бы новое
«было» и переписывал блок на каждом запуске.

Повторный `--apply` на уже переписанном файле ничего не меняет.

## Три сигнала (по ним меняется очередь)

1. **ДУБЛЬ.** Дизайн спрашивает то, что уже есть теоремой. Снимается. Признак:
   слова вопроса дизайна пересекаются с именами теорем — **≥2 общих слова ≥6
   букв**, та же эвристика, что в `lean_context --check-design`. Сравнение — по
   общей основе (префикс ≥6), поэтому «формы/форма» совпадают, а «division/
   деление» — нет (разные языки).
2. **СЛЕДСТВИЕ.** Формула, которую называет дизайн, имеет **принятую** связь с
   Lean (`lab/lean-formula-links.json`: `review_status ∈ ACCEPTED`, `relation ∈
   FORMAL_RELATIONS`), но эта формула **не покрыта** проверкой. Поднимается.
3. **ПРОБЕЛ.** Формула без принятого Lean и без проверки — самый ценный дизайн.
   Поднимается выше всего.

## Что считается «покрыто» (проверено), а что нет

Внешний аудит 02.12 верно указал на дефект: «`F-\\d{3}` упомянут в любом
FINDING» — не проверка. FINDING бывает литературной сверкой, аудитом схемы или
списком ссылок. Здесь формула считается покрытой, если верно ЛЮБОЕ:

* `P1 lean-accepted` — в `lab/lean-formula-links.json` есть связь с
  `review_status ∈ ACCEPTED` и формализующей `relation`: то, что формула
  утверждает, **доказано** (при условиях связи);
* `P2 finding-run` — FINDING упоминает формулу **в проверяющем контексте**:
  в имени файла, в шапке (первые непустые строки до первого `##`), в строке
  шапки со «Статус/Исполнитель/Задача/Гипотеза/Предсказание/Результат», или в
  разделе «Предсказание/Результат/Проверка», — И в этом же FINDING есть след
  прогона: слово `passed|failed|refuted|confirmed|scientific_outcome`;
* `P3 kg-run-checked` — в `kg/nodes.jsonl` у узла этой формулы записан
  `math.checked.kind` ≠ `none` (прогон S3 зафиксирован в узле).

Формулы, упомянутые только «в списке ссылок» FINDING, в покрытие НЕ попадают.
Отчёт перечисляет их строкой «упоминание без проверки» — с именами файлов.

## Почему это не «переписать очередь под себя»

Правило простое: **дизайн, который проверяет доказанное, — потерянный прогон.**
Право переписать очередь нужно, чтобы эту потерю устранить. Но переписывать
можно ТОЛЬКО на основании Lean/графа, не на основании «мне так интереснее».
Каждое изменение записывается с причиной; `--propose` показывает ровно то, что
запишет `--apply`.

## Чего инструмент НЕ делает

* Не выдумывает новые дизайны под следствия: если формула доказана и не
  проверена, а дизайна под неё нет, это видно в блоке «Следствия без дизайна»,
  но дизайн не пишется — это работа лабы.
* Не удаляет снятые дизайны из файла: правило «НЕ удалять старые, они
  предрегистрационны» (`docs/DESIGN-QUEUE.md`, ПЕРЕСБОРКА 26.11) остаётся.
* Не утверждает, что «дубль» — доказанный дубль: это эвристика по словам, как и
  была; но она называет теорему-основание в каждой причине.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
QUEUE = REPO / "docs/DESIGN-QUEUE.md"
LINKS = REPO / "lab/lean-formula-links.json"
LAWS = REPO / "laws"
FINDINGS = REPO / "docs"
KG_NODES = REPO / "kg" / "nodes.jsonl"

DECL = re.compile(r"^\s*(?:theorem|lemma)\s+([A-Za-z_][\w'.]*)", re.M)
DESIGN = re.compile(r"^## (?:Кандидат в майнинге |Кандидат |Черновик )?(D-Q\d+[a-z]?)\s*[—–-]\s*(.+)$", re.M)
DESIGN_HEAD = re.compile(
    r"^## (?:Кандидат в майнинге |Кандидат |Черновик |Снято )?(D-Q\d+[a-z]?)\s*(?:\(.*?\)\s*)?[—–-]"
)
HEAD = re.compile(r"^## ", re.M)
FID = re.compile(r"\bF-(\d{3})\b")

ACCEPTED = {"main_accepted", "steward_reviewed", "accepted"}
FORMAL_RELATIONS = {"formalizes", "proves_under_assumptions", "implements"}

RUN_TRACE = re.compile(r"\b(passed|failed|refuted|confirmed|scientific_outcome)\b", re.I)
CONTEXT_LINE = re.compile(
    r"(?i)(статус|исполнител|задач|гипотез|предсказан|результат|прогон|outcome|гейт|gate)"
)
RESULT_SECTION = re.compile(r"(?i)(предсказан|результат|проверка|проверено)")
HEADER_LINES = 12

MARKER_START = "<!-- REPRIORITIZE:auto:start -->"
MARKER_END = "<!-- REPRIORITIZE:auto:end -->"
# Базовая линия: порядок дизайнов ДО первой перестановки. Живёт внутри блока
# отчёта, поэтому strip_marker_block() её не оставляет в теле очереди.
BASELINE_RE = re.compile(r"<!--\s*REPRIORITIZE:baseline:\s*([^>]*?)\s*-->")

REWIND = 10_000   # закрытый дизайн — в самый хвост
DEMOTE = -1_000   # дубль — снимается
CONSEQ = -500     # следствие доказанной, но непроверенной формулы
GAP = -100        # пробел


# --------------------------------------------------------------------------- data


def theorems() -> dict[str, str]:
    """Имя теоремы/леммы -> файл. Комментарии вырезаются перед сканированием."""
    out: dict[str, str] = {}
    for f in LAWS.rglob("*.lean"):
        if ".lake" in f.parts or "PortProbe" in f.parts:
            continue
        try:
            t = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        t = re.sub(r"/-.*?-/", "", t, flags=re.S)
        step = re.sub(r"--[^\n]*", "", t)
        m = re.search(r"^namespace\s+([A-Za-z_][\w.]*)", step, re.M)
        ns = m.group(1) if m else ""
        for d in DECL.findall(step):
            out[d if ("." in d or not ns) else f"{ns}.{d}"] = str(f.relative_to(REPO))
    return out


def links(path: pathlib.Path | None = None) -> list[dict]:
    """Все записи о связях: links + adjacent + weaker (у каждой есть _section)."""
    path = path or LINKS
    if not path.exists():
        return []
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return []
    if not isinstance(doc, dict):
        return []
    out: list[dict] = []
    for section in ("links", "adjacent", "weaker"):
        for entry in doc.get(section) or []:
            if isinstance(entry, dict):
                out.append({**entry, "_section": section})
    return out


def link_state() -> dict[str, dict]:
    """formula -> {'accepted': [decl…], 'pending': [decl…]}."""
    out: dict[str, dict] = {}
    for l in links():
        fid = l.get("formula_id")
        if not isinstance(fid, str):
            continue
        slot = out.setdefault(fid, {"accepted": [], "pending": []})
        decl = str(l.get("declaration") or "?")
        status = str(l.get("review_status") or "")
        rel = str(l.get("relation") or "")
        # «formalizing» = запись лежит в links ИЛИ relation формализующий
        formal = l.get("_section") == "links" or rel in FORMAL_RELATIONS
        (slot["accepted"] if (status in ACCEPTED and formal) else slot["pending"]).append(decl)
    return out


def verdicts() -> dict[str, dict]:
    if not LINKS.exists():
        return {}
    try:
        doc = json.loads(LINKS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}
    if not isinstance(doc, dict):
        return {}
    return {k: v for k, v in (doc.get("verdicts") or {}).items() if isinstance(v, dict)}


TITLE_PREFIX = re.compile(
    r"^(?:Кандидат в майнинге|Кандидат|Черновик|Снято)\s+"
)
TITLE_DID = re.compile(r"^D-Q\d+[a-z]?\s*(?:\([^)]*\)\s*)?[—–-]\s*")


def clean_title(heading_line: str) -> str:
    """Чистое описание дизайна из строки-заголовка.

    Снимает статус-префикс («Снято», «Кандидат…»), сам D-Qn и хвост-пометку
    «(vLean; статус кандидата снят)». Без этого отчёт печатал заголовок,
    который `rewrite()` уже переписал: «Снято D-Q11 — Снято D-Q11 — …», и
    запись переставала быть идемпотентной на ровном месте.
    """
    t = heading_line[3:] if heading_line.startswith("## ") else heading_line
    t = TITLE_PREFIX.sub("", t)
    t = TITLE_DID.sub("", t)
    t = re.sub(r"\s*\((?:vLean|ЗАКРЫТ)[^)]*\)\s*$", "", t, flags=re.I)
    return t.strip()


def split_sections(text: str) -> list[dict]:
    """Все секции «## » до конца файла (тело — до следующего «## », НЕ до 800 символов)."""
    heads = list(HEAD.finditer(text))
    out = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        line = text[h.start():].split("\n", 1)[0]
        raw = text[h.start():end]
        m = DESIGN.match(line + "\n")
        mh = DESIGN_HEAD.match(line + "\n")
        # «## Снято D-Q11 … (vLean)» — та же секция дизайна, но без статуса
        # кандидата. DESIGN её не видит (нет «— описание» сразу за id), и
        # снятая секция выпадала из перестановки: оставалась на старом месте
        # с прежним дублем. DESIGN_HEAD видит; removed помечает.
        out.append({
            "heading_line": line,
            "id": (m.group(1) if m else (mh.group(1) if mh else None)),
            "title": clean_title(line),
            "start": h.start(),
            "end": end,
            "body": raw,
            "closed": bool(re.search(r"закрыт", line, re.I)),
            "removed": bool(re.match(r"^## Снято ", line)),
        })
    return out


def designs(text: str) -> list[dict]:
    return [s for s in split_sections(text) if s["id"]]


def formula_ids() -> set[str]:
    ids: set[str] = set()
    for p in (REPO / "docs").glob("FORMULA-*.md"):
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:300]
        except OSError:
            continue
        for m in FID.finditer(head):
            ids.add(f"F-{m.group(1)}")
    return ids


def finding_mentions() -> dict[str, list[dict]]:
    """formula -> [{file, why:[…], run_trace, checked}]."""
    out: dict[str, list[dict]] = {}
    for p in sorted(FINDINGS.glob("FINDING-*.md")):
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        fids = {f"F-{m.group(1)}" for m in FID.finditer(t)}
        if not fids:
            continue
        lines = t.splitlines()
        has_run = bool(RUN_TRACE.search(t))
        header: list[str] = []
        for ln in lines:
            if ln.startswith("## ") and header:
                break
            header.append(ln)
            if len(header) >= HEADER_LINES:
                break
        # разделы: заголовок + его тело (предсказание/результат/проверка)
        sec_body: list[str] = []
        keep = False
        for ln in lines:
            if ln.startswith("## "):
                keep = bool(RESULT_SECTION.search(ln))
                if keep:
                    sec_body.append(ln)
            elif keep:
                sec_body.append(ln)
        for fid in fids:
            pat = re.compile(r"(?<![\w-])" + re.escape(fid) + r"(?!\d)")
            why: list[str] = []
            # шапка проверяется ВЕСЬ текстом, а не только первыми 12 строками:
            # в FINDING-EXP-2026-4108 «Статус: … passed» стоит на 3-й строке,
            # а сам F-032 — только в заголовке # и в разделе «Гипотеза».
            if pat.search(p.name):
                why.append("в имени файла")
            head_hit = next((h for h in header if pat.search(h) and CONTEXT_LINE.search(h)), None)
            if head_hit:
                why.append(f"в шапке: «{head_hit.strip()[:70]}»")
            else:
                # F-032 назван в заголовке уровня #, а прогон — в той же шапке
                # («Статус: … passed»): считаем контекстом, если формула названа
                # выше первого «## » и в шапке есть строка со статусом.
                if any(pat.search(h) for h in header) and any(CONTEXT_LINE.search(h) for h in header):
                    why.append("в шапке (формула в заголовке, статус в шапке)")
            sec = next((h for h in sec_body if pat.search(h)), None)
            if sec:
                why.append(f"в разделе результата: «{sec.strip()[:70]}»")
            out.setdefault(fid, []).append({
                "file": p.name,
                "why": why,
                "run_trace": has_run,
                "checked": bool(why) and has_run,
            })
    return out


def kg_checked(path: pathlib.Path | None = None) -> dict[str, str]:
    """formula -> kind, если у узла этой формулы math.checked.kind ≠ none."""
    path = path or KG_NODES
    out: dict[str, str] = {}
    if not path.exists():
        return out
    try:
        raw = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    bad = 0
    for i, ln in enumerate(raw, 1):
        if not ln.strip():
            continue
        try:
            node = json.loads(ln)
        except json.JSONDecodeError:
            bad += 1
            continue
        if not isinstance(node, dict):
            continue
        nid = str(node.get("id") or "")
        m = re.fullmatch(r"(F-\d{3})(?:[-#].*)?", nid)
        if not m:
            continue
        math = node.get("math")
        kind = None
        if isinstance(math, dict) and isinstance(math.get("checked"), dict):
            kind = math["checked"].get("kind")
        if isinstance(kind, str) and kind and kind != "none":
            out.setdefault(m.group(1), kind)
    if bad:
        print(f"  warn: {path}: {bad} строк(и) не JSON — пропущены", file=sys.stderr)
    return out


def coverage(ls=None, mentions=None, kgs=None, ids=None) -> dict[str, dict]:
    """formula -> {covered, by:[P1..P3], mention_only:[files]}.

    Все четыре источника можно подставить (None — живые данные репозитория).
    Без этого самопроверка проверяла бы не формулу, а то, что сегодня лежит в
    `lab/lean-formula-links.json` и `docs/`: статус формулы в репозитории
    меняется, кейс — нет.
    """
    ls = link_state() if ls is None else ls
    mentions = finding_mentions() if mentions is None else mentions
    kgs = kg_checked() if kgs is None else kgs
    ids = formula_ids() if ids is None else ids
    out: dict[str, dict] = {}
    for fid in sorted(set(ids) | set(ls) | set(mentions) | set(kgs)):
        by: list[str] = []
        if ls.get(fid, {}).get("accepted"):
            by.append("P1 lean-accepted")
        hits = [m for m in mentions.get(fid, []) if m["checked"]]
        if hits:
            by.append(f"P2 finding-run ({hits[0]['file']})")
        if fid in kgs:
            by.append(f"P3 kg-run ({kgs[fid]})")
        out[fid] = {
            "covered": bool(by),
            "by": by,
            "mention_only": [m["file"] for m in mentions.get(fid, []) if not m["checked"]],
        }
    return out


def _stems(words: set[str], n: int = 6) -> set[str]:
    return {w[:n] for w in words if len(w) >= n}


def duplicate_hits(title: str, th: dict[str, str]) -> list[tuple[str, set[str]]]:
    """≥2 общих слова ≥6 букв (по общей основе). Возвращает [(теорема, слова)].

    Регэксп `[a-zа-я]` с `re.I` (флаг был в старой версии через .lower(), но
    класс символов содержит одиночные буквы, а не диапазоны) — буквы ищутся
    явно, иначе «форма» разбивалась на «орм», «рма» и т. п.
    """
    raw = {w for w in re.findall(r"[A-Za-zА-Яа-яЁё]{6,}", title)}
    raw = {w.lower() for w in raw}
    stems = _stems(raw)
    hits = []
    for name in th:
        parts = {p.lower() for p in re.split(r"[_\W]+", name) if len(p) >= 6}
        common = stems & _stems(parts)
        if len(common) >= 2:
            words = {w for w in raw if any(w.startswith(s) for s in common)}
            hits.append((name, words or common))
    return hits


# --------------------------------------------------------------------------- plan


def strip_marker_block(text: str) -> str:
    """Текст без блока отчёта между маркерами.

    Без этого `plan()` считается от уже переставленного файла: второй
    `--apply` даёт другие номера «было» и другой порядок — запись перестаёт
    быть идемпотентной. Идемпотентность важна не для красоты: `--apply`
    запускается после каждого чтения Lean, и неидемпотентная запись гоняет
    очередь по кругу.
    """
    mi, mj = text.find(MARKER_START), text.find(MARKER_END)
    if mi >= 0 and mj > mi:
        return text[:mi] + text[mj + len(MARKER_END):]
    return text


def baseline_ids(text: str) -> list[str] | None:
    """Порядок дизайнов, записанный прошлым `--apply`. None — записи нет."""
    m = BASELINE_RE.search(text)
    if not m:
        return None
    raw = m.group(1).strip()
    if not raw or raw == "-":
        return []
    return [x for x in re.split(r"[,\s]+", raw) if x]


def plan(text: str, *, th=None, ls=None, cov=None, verd=None, fids=None) -> dict:
    """Единственный источник истины для --report, --propose и --apply.

    Считается от текста БЕЗ блока отчёта: иначе порядок зависит от того, что
    записал прошлый `--apply`, и повторный прогон даёт другой результат.

    Позиции «было» берутся из БАЗОВОЙ ЛИНИИ, записанной прошлым `--apply`
    (маркер `REPRIORITIZE:baseline` в блоке отчёта), а не из текущего
    расположения секций: после первой перестановки файл уже переставлен, и без
    базовой линии второй прогон объявлял бы «было» заново — блок отчёта
    переписывался бы на каждом запуске. Нет базовой линии — позиции текущие.

    Состояние ПОДСТАВЛЯЕМО: th (теоремы), ls (связи), cov (покрытие), verd
    (вердикты), fids (вселенная формул). None — живые данные репозитория.
    Самопроверка обязана гонять кейсы на подставленном состоянии: иначе она
    проверяет не формулу, а то, что сегодня лежит в lab/lean-formula-links.json
    (F-011 там с 02.12 заморожен вердиктом «не формализуемо», и «пробела
    F-011» в живом репо просто нет — порядок переставал меняться).
    """
    baseline = baseline_ids(text)
    text = strip_marker_block(text)
    th = theorems() if th is None else th
    ls = link_state() if ls is None else ls
    verd = verdicts() if verd is None else verd
    cov = coverage(ls=ls) if cov is None else cov
    universe = formula_ids() if fids is None else set(fids)
    ds = designs(text)
    fids = set(universe) | {f"F-{m.group(1)}" for m in FID.finditer(text)}

    consequence = {f for f in fids
                   if ls.get(f, {}).get("accepted") and not cov.get(f, {}).get("covered")}
    nf = {f for f, v in verd.items()
          if v.get("verdict") == "not_formalizable" and v.get("reason")}
    gaps = sorted(f for f in fids
                  if not ls.get(f, {}).get("accepted")
                  and not cov.get(f, {}).get("covered") and f not in nf)
    consequences = sorted(consequence)
    frozen = sorted(nf & fids)

    base_pool: dict[str, list[int]] = {}
    for i, did in enumerate(baseline or []):
        base_pool.setdefault(did, []).append(i)

    rows = []
    for pos, d in enumerate(ds):
        body_f = {f"F-{m.group(1)}" for m in FID.finditer(d["body"])}
        slots = base_pool.get(d["id"])
        base = pos if baseline is None else (slots.pop(0) if slots else None)
        dup = duplicate_hits(d["title"], th)
        c_hit = sorted(body_f & consequence)
        g_hit = sorted(body_f & set(gaps))
        if d["closed"]:
            kind, score = "closed", REWIND + pos
            reason = "закрыт ранее, снят до Lean-анализа — вне очереди"
        elif dup:
            kind, score = "duplicate", DEMOTE + pos
            reason = "; ".join(f"дубль теоремы `{n}` (общие слова: {', '.join(sorted(c))})"
                               for n, c in dup[:2])
        elif d["removed"]:
            # Уже снят прошлым прогоном. Без этой ветви секция «## Снято …»
            # переставала считаться снятой (слова «закрыт» в заголовке нет, а
            # дубля может не быть) и возвращалась в живую очередь — ровно то,
            # что `--apply` только что отменил. Из-за этого второй прогон и
            # давал другой файл.
            kind, score = "closed", REWIND + pos
            reason = "снят прошлым прогоном (vLean), Lean-сигналов против снятия нет"
        elif g_hit:
            kind, score = "gap", GAP + pos
            reason = f"пробел: {', '.join(g_hit)} — нет Lean и нет проверки"
        elif c_hit:
            kind, score = "consequence", CONSEQ + pos
            names = [f"{f} ← `{ls[f]['accepted'][0]}`" for f in c_hit if ls.get(f, {}).get("accepted")]
            reason = f"следствие: {', '.join(names)} доказана в Lean, но не проверена"
        else:
            kind, score = "keep", pos
            reason = "Lean-сигналов нет — держит исходное место"
        rows.append({
            "id": d["id"], "title": d["title"], "pos": pos, "base": base,
            "kind": kind, "score": score,
            "reason": reason, "formulas": sorted(body_f), "dup": dup,
            "consequence": c_hit, "gap": g_hit, "closed": d["closed"],
            "removed": d["removed"], "heading_line": d["heading_line"],
        })

    # Снятые (дубль / закрыт) идут В ХВОСТ, а не по своему score: снятие —
    # это решение, а не результат скоринга. Первая версия сортировала всё
    # одним ключом, и дубль D-Q11 с положительным score вставал В ГОЛОВУ
    # очереди, хотя именно его работа объявлена лишней. Порядок обязан
    # выражать решение: сначала то, что делать, потом то, чего не делать.
    def _dead(r: dict) -> int:
        return 0 if r["kind"] in ("duplicate", "closed") else 1

    order = sorted(rows, key=lambda r: (_dead(r), r["score"], r["pos"]))
    # хвост — тоже по score, чтобы снятые не шли в обратном порядке
    alive = [r for r in order if _dead(r)]
    dead = sorted([r for r in order if not _dead(r)], key=lambda r: (-r["score"], r["pos"]))
    order = alive + dead
    order_ids = [r["id"] for r in order]
    removed = [r["id"] for r in dead]
    actions = []
    for new_pos, r in enumerate(order):
        # «было» — позиция в БАЗОВОЙ линии, не в текущем файле: иначе повторный
        # прогон объявляет другие «было» и файл меняется на каждом запуске.
        if r["base"] != new_pos:
            actions.append({"id": r["id"], "kind": r["kind"],
                            "was": None if r["base"] is None else r["base"] + 1,
                            "now": new_pos + 1, "reason": r["reason"]})
    absent = [c for c in consequences
              if not any(c in r["formulas"] for r in rows)]

    p = {"rows": rows, "order": order_ids, "removed": removed, "actions": actions,
         "gaps": gaps, "consequences": consequences, "frozen": frozen,
         "absent": absent, "covered": cov, "ls": ls, "th": th, "designs": ds,
         "baseline": baseline if baseline is not None else [d["id"] for d in ds]}
    p["text"] = build_text(p)
    return p


def _md(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def _by_base(rows: list[dict]) -> list[dict]:
    """Порядок строк отчёта — по базовой линии, а не по текущему файлу.

    Иначе таблица «было → стало» переставляется вместе с очередью, и второй
    `--apply` пишет другой отчёт на том же знании: запись не идемпотентна.
    """
    return sorted(rows, key=lambda r: (r["base"] is None,
                                       r["base"] if r["base"] is not None else 0,
                                       r["pos"]))


def _was(base: int | None) -> str:
    """Позиция «было» для отчёта: — если дизайна не было в базовой линии."""
    return "—" if base is None else str(base + 1)


def build_text(p: dict) -> str:
    th, ls, cov = p["th"], p["ls"], p["covered"]
    rows, order_ids = _by_base(p["rows"]), p["order"]
    L = ["# Очередь дизайнов: что изменилось после чтения Lean", ""]
    L.append(f"Теорем: **{len(th)}**. Связей с формулами: **{len(ls)}** "
             f"(формул с принятой связью: **{sum(1 for v in ls.values() if v['accepted'])}**). "
             f"Дизайнов в очереди: **{len(p['designs'])}**.")
    L.append("")
    L.append("«Покрыто» = проверено, по одному из трёх признаков: `P1` принятая "
             "Lean-связь (`main_accepted*`), `P2` FINDING с признаком прогона в "
             "контексте формулы, `P3` `math.checked.kind≠none` в kg-узле. "
             "Упоминание формулы в списке ссылок FINDING проверкой НЕ считается.")
    L.append("")

    dup = [r for r in rows if r["kind"] == "duplicate"]
    L.append(f"## 1. ДУБЛИ: дизайн проверяет доказанное ({len(dup)})")
    L.append("")
    if not dup:
        L.append("нет")
    for r in dup:
        L.append(f"- **{r['id']}** — «{r['title'][:80]}»")
        for name, common in r["dup"][:3]:
            L.append(f"    ⟶ `{name}` (общие слова: {', '.join(sorted(common))})")
    L.append("")

    L.append(f"## 2. ПРОБЕЛЫ: формула без Lean и без проверки ({len(p['gaps'])})")
    L.append("")
    L.append("Самый ценный дизайн: ничего не доказано и ничего не проверено.")
    L.append("")
    L.append(", ".join(f"`{g}`" for g in p["gaps"]) if p["gaps"] else "нет")
    L.append("")

    L.append(f"## 3. СЛЕДСТВИЯ: формула доказана, но не проверена ({len(p['consequences'])})")
    L.append("")
    L.append("Lean знает, эксперимент — нет. Поднять в очереди.")
    L.append("")
    if p["consequences"]:
        for f in p["consequences"]:
            acc = ls.get(f, {}).get("accepted") or []
            L.append(f"- `{f}` ← " + (f"`{acc[0]}`" if acc else "—"))
    else:
        L.append("нет")
    L.append("")

    if p["frozen"]:
        L.append(f"## 4. ЗАМОРОЖЕНЫ вердиктом «не формализуемо» ({len(p['frozen'])})")
        L.append("")
        L.append("Не долг и не пробел: закрыть Lean нельзя, причина записана.")
        L.append("")
        L.append(", ".join(f"`{f}`" for f in p["frozen"]))
        L.append("")

    if p["absent"]:
        L.append(f"## 5. СЛЕДСТВИЯ БЕЗ ДИЗАЙНА ({len(p['absent'])})")
        L.append("")
        L.append("Доказано Lean, не проверено — и ни один дизайн на эту формулу не ссылается. "
                 "Инструмент дизайн не выдумывает: это работа лабы.")
        L.append("")
        L.append(", ".join(f"`{a}`" for a in p["absent"]))
        L.append("")

    mention_only = {f: v for f, v in cov.items() if v["mention_only"] and not v["by"]}
    if mention_only:
        L.append(f"## 5б. УПОМИНАНИЕ БЕЗ ПРОВЕРКИ ({len(mention_only)})")
        L.append("")
        L.append("Формула названа в FINDING, но признаков проверки нет: ни принятой "
                 "Lean-связи, ни прогона в контексте, ни `math.checked` в kg.")
        L.append("Такие FINDING не «закрывают» формулу.")
        L.append("")
        for f, v in sorted(mention_only.items())[:20]:
            L.append(f"- `{f}` — " + ", ".join(f"`{x}`" for x in v["mention_only"][:3]))
        if len(mention_only) > 20:
            L.append(f"- … ещё {len(mention_only) - 20}")
        L.append("")

    L.append(f"## 6. ПРЕДЛОЖЕНИЕ ПОРЯДКА ({len(order_ids)} пунктов)")
    L.append("")
    if not rows:
        L.append("В очереди нет пунктов `D-Q…`.")
        L.append("")
        return "\n".join(L)
    L.append("| было | стало | пункт | тип | почему |")
    L.append("|---|---|---|---|---|")
    pos_of = {}
    for i, did in enumerate(order_ids, 1):
        pos_of.setdefault(did, i)
    for r in rows:
        L.append(f"| {_was(r['base'])} | {pos_of.get(r['id'], '—')} | **{r['id']}** — "
                 f"{_md(r['title'][:60])} | {r['kind']} | {_md(r['reason'])} |")
    L.append("")

    if p["actions"]:
        L.append(f"## 7. ЧТО МЕНЯЕТСЯ ({len(p['actions'])})")
        L.append("")
        L.append("| дизайн | было | стало | тип | причина |")
        L.append("|---|---|---|---|---|")
        for a in p["actions"]:
            L.append(f"| **{a['id']}** | {a['was'] if a['was'] is not None else '—'} | "
                     f"{a['now']} | {a['kind']} | {_md(a['reason'])} |")
        L.append("")
    if p["removed"]:
        L.append(f"## 8. СНЯТЫ (хвост очереди, статус кандидата снят): {', '.join(p['removed'])}")
        L.append("")

    L.append("## Как менять очередь")
    L.append("")
    L.append("1. **Дубль** → снять или переписать вопрос так, чтобы он проверял")
    L.append("   СЛЕДСТВИЕ теоремы, а не теорему.")
    L.append("2. **Пробел** → поднять: ничего не известно, любой ответ нов.")
    L.append("3. **Следствие** → поднять: теорема предсказывает, прогон проверяет.")
    L.append("4. **Каждое изменение — с причиной** (какой теоремой обосновано).")
    L.append("5. `--propose` — показать, `--apply` — записать; обе команды считают")
    L.append("   порядок одной функцией, поэтому показанное и записанное совпадает.")
    return "\n".join(L)


def propose_text(p: dict) -> str:
    L = ["# ПРЕДЛОЖЕНИЕ ОЧЕРЕДИ (файл не изменён)", ""]
    if not p["rows"]:
        L.append("В очереди нет пунктов `D-Q…` — предлагать нечего.")
        return "\n".join(L)
    L.append("| было | стало | пункт | тип | причина |")
    L.append("|---|---|---|---|---|")
    pos_of: dict[str, int] = {}
    for i, did in enumerate(p["order"], 1):
        pos_of.setdefault(did, i)
    for r in _by_base(p["rows"]):
        now = pos_of.get(r["id"])
        mark = "" if (now is not None and r["base"] is not None and now == r["base"] + 1) else " ⟵"
        L.append(f"| {_was(r['base'])}{mark} | {now if now is not None else '—'} | **{r['id']}** — "
                 f"{_md(r['title'][:55])} | {r['kind']} | {_md(r['reason'])} |")
    L.append("")
    if p["actions"]:
        L.append(f"Меняется мест: **{len(p['actions'])}**. Снимается: "
                 f"**{', '.join(p['removed']) or '—'}**.")
    else:
        L.append("Порядок не меняется: Lean-сигналов, двигающих места, нет.")
    L.append("")
    L.append("Записать: `python3 tools/design_reprioritize.py --apply`.")
    L.append("")
    L.append("---")
    L.append("")
    L.append(p["text"])
    return "\n".join(L)


# --------------------------------------------------------------------------- rewrite


def reorder_priority_block(text: str, order: list[str]) -> tuple[str, int]:
    """Перенумеровать ручной список «Импактный порядок прогонов» под приоритет.

    Пункт без `D-Qn` (например «Перенос в core: Compartment») держит место ровно
    относительно дизайнов, между которыми он стоял. Приоритет внутри пунктов,
    не упоминающих дизайн, не меняется — инструмент не имеет права решать, что
    разработка важнее прогона.
    """
    m = re.search(r"^\*\*Импактный порядок прогонов[^\n]*\*\*\s*$", text, re.M)
    if not m or not order:
        return text, 0
    start = m.end()
    tail = text[start:]
    lines = tail.split("\n")
    items: list[str] = []
    consumed = 0
    for ln in lines[1:]:
        if re.match(r"^\d+[.)]\s", ln):
            items.append(ln)
            consumed += 1
        elif items and (ln.startswith("  ") or ln.startswith("\t")):
            items[-1] += "\n" + ln
            consumed += 1
        elif items and ln.strip() == "":
            break
        else:
            break
    if not items:
        return text, 0

    rank = {d: i for i, d in enumerate(order)}
    n = len(items)

    def key(i: int) -> tuple:
        refs = set(re.findall(r"D-Q\d+[a-z]?", items[i]))
        ranked = [rank[d] for d in refs if d in rank]
        if ranked:
            return (min(ranked), 0, i)
        prev_prev = None
        prev = None
        for j in range(i - 1, -1, -1):
            r = [rank[d] for d in set(re.findall(r"D-Q\d+[a-z]?", items[j])) if d in rank]
            if r:
                prev = min(r)
                break
        for j in range(i + 1, n):
            r = [rank[d] for d in set(re.findall(r"D-Q\d+[a-z]?", items[j])) if d in rank]
            if r:
                return (min(r) - 0.5, 0, i)
        # без дизайнов вовсе — после всех
        return (len(order) + i / max(n, 1), 1, i)

    idx = sorted(range(n), key=key)
    new_items = [items[i] for i in idx]
    if new_items == items:
        return text, 0
    out = [re.sub(r"^\d+", str(k), it) for k, it in enumerate(new_items, 1)]
    chunk_end = tail.index(items[0])
    # найти конец исходного чанка: позиция начала первой непопавшей строки
    orig_chunk = "\n".join(items)
    i0 = tail.find(orig_chunk)
    if i0 < 0:
        return text, 0
    new_tail = tail[:i0] + "\n".join(out) + tail[i0 + len(orig_chunk):]
    return text[:start] + new_tail, 1


def rewrite(text: str, p: dict) -> str:
    """Переписать очередь: порядок секций, снятие статуса, список, блок отчёта."""
    # 0. убрать старый блок отчёта — одна и та же операция, что в plan()
    text = strip_marker_block(text)

    # 1. снять статус кандидата у снятых
    removed = set(p["removed"])
    for r in p["rows"]:
        if r["id"] not in removed:
            continue
        old = r["heading_line"]
        if old.startswith("## Снято "):
            continue          # уже снят: повторная обёртка давала «Снято … — Снято …»
        head = old[3:]
        # D-Qn обязан остаться в заголовке: он — идентичность секции.
        # Первая версия строила `## Снято <хвост> (vLean…)` и теряла D-Qn:
        # при повторном разборе секция становилась невидимой, порядок
        # сокращался с 4 до 3, и запись переставала быть идемпотентной.
        mid = re.match(r"(?:Кандидат в майнинге|Кандидат|Черновик)\s+(D-Q\d+[a-z]?)", head)
        did = mid.group(1) if mid else r["id"]
        head = re.sub(r"^(?:Кандидат в майнинге|Кандидат|Черновик)\s+", "", head)
        m = re.match(r"D-Q\d+[a-z]?\s*(\([^)]*\))?\s*[—–-]\s*(.*)$", head)
        # Скобка после id («(ЗАКРЫТ 26.11, дубликат)», «(v2, уточнён…)») — часть
        # заголовка и часто ПРИЧИНА снятия. Терять её нельзя: без слова
        # «ЗАКРЫТ» следующий plan() переставал видеть, что секция закрыта,
        # дизайн возвращался в живую очередь, и запись переставала быть
        # идемпотентной.
        paren = (m.group(1) or "") if m else ""
        tail = m.group(2) if m else head
        new = (f"## Снято {did}{(' ' + paren) if paren else ''} — "
               f"{tail.rstrip()} (vLean; статус кандидата снят)")
        if old != new:
            idx = text.find(old)
            if idx >= 0:
                text = text[:idx] + new + text[idx + len(old):]

    # 2. переставить секции
    secs = split_sections(text)
    if secs:
        prefix = text[:secs[0]["start"]]
        ds_secs = [s for s in secs if s["id"]]
        other_secs = [s for s in secs if not s["id"]]
        first_design_start = ds_secs[0]["start"] if ds_secs else len(text)
        # Секции ПЕРЕД первым дизайном («## ПЕРЕСБОРКА …», «## СТАТУС …») — это
        # шапка файла: они остаются в голове. Прочие не-дизайновые секции
        # («## Предложение агента …») держатся при том дизайне, перед которым
        # стояли; те, что после всех дизайнов, — в хвосте. Прежняя версия
        # сгребала их ВСЕ в конец: перестановка очереди молча переписывала
        # структуру файла.
        lead = [s for s in other_secs if s["start"] < first_design_start]
        anchored = [s for s in other_secs if s["start"] > first_design_start]
        anchor_of: dict[int, str | None] = {}
        nxt: str | None = None
        for s in reversed(secs):
            if s["id"] is not None:
                nxt = s["id"]
            elif s["start"] > first_design_start:
                anchor_of[s["start"]] = nxt
        head_of: dict[str, list[str]] = {}
        for s in anchored:
            a = anchor_of.get(s["start"])
            if a is not None:
                head_of.setdefault(a, []).append(s["body"])
        tail_text = "".join(s["body"] for s in anchored if anchor_of.get(s["start"]) is None)
        by_id: dict[str, list[dict]] = {}
        for s in ds_secs:
            by_id.setdefault(s["id"], []).append(s)
        chunks: list[str] = []
        taken: list[dict] = []
        emitted: set[str] = set()
        for did in p["order"]:
            pool = by_id.get(did) or []
            if not pool:
                continue
            s = pool.pop(0)
            taken.append(s)
            if did not in emitted:
                chunks.extend(head_of.get(did, []))
                emitted.add(did)
            chunks.append(s["body"])
        for s in ds_secs:          # дубликаты секций с тем же id — как есть, в конец
            if not any(s is t for t in taken):
                chunks.append(s["body"])
        lead_text = "".join(s["body"] for s in lead)
        text = prefix + lead_text + "".join(chunks) + tail_text

    # 3. ручной список
    text, _ = reorder_priority_block(text, p["order"])

    # 4. блок отчёта (+ базовая линия, чтобы повторный прогон считал «было»
    #    от исходного порядка, а не от уже переставленного файла)
    base = ",".join(p.get("baseline") or []) or "-"
    block = (MARKER_START + "\n\n"
             + f"<!-- REPRIORITIZE:baseline: {base} -->" + "\n\n"
             + p["text"] + "\n\n" + MARKER_END)
    return text.rstrip() + "\n\n" + block + "\n"


# --------------------------------------------------------------------------- selftest
SAMPLE_QUEUE = """# DESIGN-QUEUE

**Импактный порядок прогонов (валидирован владельцем):**
1. **Перенос в core: Compartment** — это разработка, не прогон.
2. **D-Q4 = план-пункт I-065** — слиты.
3. **D-Q2** — остаются в майнинге.
4. **D-Q7 (НОВЫЙ)** — синхронизация.

---

## Кандидат в майнинге D-Q2 — Число делений до потери формы
Тело: ссылка на `F-032`.

## Черновик D-Q4 — Равное состояние, разные пути
Тело: ссылка на `F-032`.

## Кандидат D-Q9 — Замыкание через формулы
Тело: упоминает `F-011`.

## Правила пересборки
НЕ-ДИЗАЙН-МАРКЕР: держится при дизайне, перед которым стояла.

## Кандидат в майнинге D-Q11 — medium.division.of.form and repair.memory sweep
Тело: `D-Q11` теория.
"""

# Синтетическое состояние для сампл-кейсов. Нужно потому, что «пробел F-011» —
# это свойство ПОДСТАВЛЕННОГО состояния, а не репозитория: с 02.12 у F-011 в
# lab/lean-formula-links.json стоит вердикт «не формализуемо», в живом репо
# пробела нет, порядок не меняется — и кейс молча проверял «всё как было».
SYN_FIDS = frozenset({"F-011", "F-032"})
SYN_TH = {                                   # таблица теорем для сигнала «дубль»
    "Medium.division_of_form_memory_sweep": "laws/Medium/Division.lean",
    "Medium.other_thing": "laws/Medium/Other.lean",
}
SYN_LS = {                                   # F-032 принята, F-011 без принятой связи
    "F-032": {"accepted": ["Medium.CompartmentDiscrete.repair_capacity_floor_iff"],
              "pending": ["Medium.SelfSupporting"]},
}
SYN_COV = {                                  # F-032 покрыта, F-011 — нет
    "F-011": {"covered": False, "by": [], "mention_only": []},
    "F-032": {"covered": True, "by": ["P1 lean-accepted"], "mention_only": []},
}
SYN_VERD: dict[str, dict] = {}               # вердиктов нет: F-011 не заморожен
SYN = dict(th=SYN_TH, ls=SYN_LS, cov=SYN_COV, verd=SYN_VERD, fids=SYN_FIDS)


def selftest() -> int:
    """Самопроверка: позитивные кейсы на живом репо + НЕГАТИВНЫЕ кейсы на
    синтетике (пустая очередь, нет маркеров, дубль, нет файла, битый json).
    Негативные кейсы не зависят от состояния репозитория: они гоняют функции
    напрямую на подставленных данных."""
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    # ---- позитивные (живой репо) -------------------------------------------
    case("теоремы читаются", len(theorems()) > 0)
    case("сигнатура D-Q", bool(DESIGN.match("## Кандидат в майнинге D-Q2 — Название\n")))
    case("сигнатура черновика", bool(DESIGN.match("## Черновик D-Q5 — Название\n")))
    case("формулы найдены", len(formula_ids()) > 0)
    live_text = QUEUE.read_text(encoding="utf-8", errors="replace") if QUEUE.exists() else ""
    live = plan(live_text)
    case("живая очередь: plan строится", isinstance(live["order"], list) and len(live["order"]) > 0)
    case("живая очередь: у каждого сдвига есть причина",
         all(a.get("reason") for a in live["actions"]))
    case("живая очередь: rewrite идемпотентен",
         rewrite(live_text, live) == rewrite(rewrite(live_text, live), plan(rewrite(live_text, live))))
    live_once = rewrite(live_text, live)
    case("живая очередь: снятый дизайн не возвращается в живую очередь",
         plan(live_once)["removed"] == live["removed"])
    case("живая очередь: базовая линия записана один раз",
         live_once.count("REPRIORITIZE:baseline") == 1
         and baseline_ids(live_once) == [s["id"] for s in split_sections(live_text) if s["id"]])
    case("живая очередь: --apply не теряет ни одного дизайна",
         sorted(plan(rewrite(live_text, live))["order"]) == sorted(live["order"]))
    case("покрытие: F-032 покрыта (P1 или P2)",
         bool(live["covered"].get("F-032", {}).get("covered")))

    # ---- «упоминание ≠ проверка» -------------------------------------------
    mt = finding_mentions()
    case("F-031 в FINDING-456 — список ссылок, не проверка",
         all(not m["checked"] for m in mt.get("F-031", []) if m["file"].startswith("FINDING-456")))
    case("F-032 в FINDING-EXP-2026-4108 — прогон в контексте, проверка",
         any(m["checked"] for m in mt.get("F-032", []) if m["file"] == "FINDING-EXP-2026-4108.md"))

    # ---- негативный: нет файла ---------------------------------------------
    case("нет файла: designs('') = []", designs("") == [])
    case("нет файла: plan('') не падает и пуст", plan("")["order"] == [])
    saved_q = globals()["QUEUE"]
    try:
        globals()["QUEUE"] = pathlib.Path(tempfile.gettempdir()) / "nope-DESIGN-QUEUE.md"
        case("нет файла: main --apply возвращает 2",
             _run_main(["--apply"]) == 2)
        case("нет файла: main --propose не падает", _run_main(["--propose"]) in (0, 2))
    finally:
        globals()["QUEUE"] = saved_q

    # ---- негативный: пустая очередь ----------------------------------------
    ep = plan("")
    case("пустая очередь: order пуст", ep["order"] == [])
    case("пустая очередь: отчёт строится", "ДУБЛИ" in ep["text"] and "ПРОБЕЛЫ" in ep["text"])
    case("пустая очередь: rewrite не падает", isinstance(rewrite("", ep), str))
    case("пустая очередь: propose сообщает «нечего»", "нечего" in propose_text(ep))

    # ---- негативный: очередь без маркеров ----------------------------------
    bare = "# Очередь\n\n## Кандидат D-Q1 — Что-то\n\nтело\n"
    bp = plan(bare)
    case("без маркеров: дизайн найден", bp["order"] == ["D-Q1"])
    rw = rewrite(bare, bp)
    case("без маркеров: запись добавляет маркеры", MARKER_START in rw and MARKER_END in rw)
    case("без маркеров: тело секции сохранено", "тело" in rw)
    case("без маркеров: повтор идемпотентен", rw == rewrite(rw, plan(rw)))
    case("без маркеров: ровно один блок", rw.count(MARKER_START) == 1 and rw.count(MARKER_END) == 1)

    # ---- негативный: дубль --------------------------------------------------
    # В репозитории имена теорем латинские, а заголовки дизайнов русские:
    # реальная пара «слово в слово» невозможна. Кейс проверяет ЭВРИСТИКУ на
    # подставных данных, а не «в репо есть дубль».
    fake_th = {"Medium.division_of_form_memory_sweep": "laws/x.lean",
               "Medium.other_thing": "laws/y.lean"}
    dh = duplicate_hits("medium.division of form memory sweep", fake_th)
    case("дубль ловится (≥2 общих слова)",
         any(h[0] == "Medium.division_of_form_memory_sweep" for h in dh))
    case("одного общего слова мало", not duplicate_hits("division", fake_th))
    case("несвязанный заголовок не дубль", not duplicate_hits("цена кожи и ремонт", fake_th))

    # ---- негативный: битый json связей -------------------------------------
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        f.write("{ broken")
        broken = pathlib.Path(f.name)
    old_links = globals()["LINKS"]
    try:
        globals()["LINKS"] = broken
        case("битый lean-formula-links.json: links() пуст, не падает", links() == [])
        case("битый json: link_state() пуст", link_state() == {})
    finally:
        globals()["LINKS"] = old_links
        broken.unlink(missing_ok=True)

    # ---- синтетическая очередь: порядок ДЕЙСТВИТЕЛЬНО меняется -------------
    # Всё состояние подставлено (SYN_*): кейс не зависит от того, что сейчас
    # лежит в lab/lean-formula-links.json и docs/.
    sp = plan(SAMPLE_QUEUE, **SYN)
    case("сампл: 4 дизайна", len(sp["order"]) == 4)
    case("сампл: дубль D-Q11 снят и стоит последним", sp["order"][-1] == "D-Q11")
    case("сампл: снят ровно дубль", sp["removed"] == ["D-Q11"])
    case("сампл: D-Q9 классифицирован как пробел (F-011)",
         [r["kind"] for r in sp["rows"] if r["id"] == "D-Q9"] == ["gap"])
    case("сампл: D-Q2 классифицирован как keep (F-032 принята и покрыта)",
         [r["kind"] for r in sp["rows"] if r["id"] == "D-Q2"] == ["keep"])
    case("сампл: D-Q2 без Lean-сигналов не поднимается выше D-Q9 (пробел F-011)",
         sp["order"].index("D-Q9") < sp["order"].index("D-Q2"))
    case("сампл: есть сдвиги с причинами", bool(sp["actions"]) and all(a["reason"] for a in sp["actions"]))
    # Контроль: механизм обязан и краснеть. Если F-011 покрыта, пробела нет и
    # сдвига нет — тот же кейс перестаёт выполняться, значит он не тавтология.
    covered011 = {**SYN_COV, "F-011": {"covered": True, "by": ["P1 lean-accepted"],
                                       "mention_only": []}}
    sp_no = plan(SAMPLE_QUEUE, th=SYN_TH, ls=SYN_LS, cov=covered011,
                 verd=SYN_VERD, fids=SYN_FIDS)
    case("контроль: при покрытой F-011 пробел исчезает и D-Q9 НЕ поднимается",
         sp_no["order"] == ["D-Q2", "D-Q4", "D-Q9", "D-Q11"] and not sp_no["actions"])
    rw2 = rewrite(SAMPLE_QUEUE, sp)
    i2, i9, i11 = rw2.find("D-Q2 —"), rw2.find("D-Q9 —"), rw2.find("D-Q11 —")
    case("сампл: в файле D-Q9 раньше D-Q2", -1 < i9 < i2)
    case("сампл: снятый D-Q11 последний", -1 < i2 < i11)
    case("сампл: статус кандидата у дубля снят", "## Снято " in rw2 and "(vLean" in rw2)
    case("сампл: тела секций сохранены", "`D-Q11` теория." in rw2 and "ссылка на `F-032`" in rw2)
    case("сампл: повторный план по результату = тот же порядок", plan(rw2, **SYN)["order"] == sp["order"])
    case("сампл: запись идемпотентна", rewrite(rw2, plan(rw2, **SYN)) == rw2)
    case("сампл: список «Импактный порядок» перенумерован",
         bool(re.search(r"\n1\. .*\n2\. .*\n3\. .*\n4\. ", rw2)))
    case("сампл: заголовок снятого не оставляет «Кандидат в майнинге D-Q11»",
         "## Кандидат в майнинге D-Q11" not in rw2)
    # «Секции не потерялись» — про секции ОЧЕРЕДИ, а не про строки отчёта:
    # прежняя проверка считала `^## .*D-Q\d+` по всему файлу и ловила заголовок
    # отчёта «## 8. СНЯТЫ …: D-Q11» как пятую «секцию».
    case("сампл: секции не потерялись (4 секции ## D-Q)",
         [s["id"] for s in designs(strip_marker_block(rw2))]
         == ["D-Q9", "D-Q2", "D-Q4", "D-Q11"])
    q_part = strip_marker_block(rw2)
    dmark, q11 = q_part.find("НЕ-ДИЗАЙН-МАРКЕР"), q_part.find("## Снято D-Q11")
    case("сампл: не-дизайновая секция осталась при своём дизайне, а не в хвосте",
         -1 < dmark < q11 and "\n## " not in q_part[dmark:q11])

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def _run_main(argv: list[str]) -> int:
    """Вызвать main() с подставленными argv, не выходя из процесса."""
    saved = sys.argv
    sys.argv = ["design_reprioritize.py", *argv]
    try:
        return main()
    except SystemExit as e:
        return int(e.code or 0)
    finally:
        sys.argv = saved


# --------------------------------------------------------------------------- main


def main() -> int:
    ap = argparse.ArgumentParser(description="Переприоритизация очереди дизайнов по Lean.")
    ap.add_argument("--report", action="store_true", help="отчёт (по умолчанию)")
    ap.add_argument("--propose", action="store_true",
                    help="показать, как изменится очередь: было → стало → причина; файл НЕ пишется")
    ap.add_argument("--apply", action="store_true",
                    help="переставить пункты в docs/DESIGN-QUEUE.md")
    ap.add_argument("--selftest", action="store_true", help="самопроверка, включая негативные кейсы")
    ap.add_argument("--queue", type=pathlib.Path, default=None, help="альтернативный путь к очереди")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    global QUEUE
    if a.queue is not None:
        QUEUE = a.queue

    if not QUEUE.exists():
        print(f"нет очереди: {QUEUE}")
        return 2

    text = QUEUE.read_text(encoding="utf-8", errors="replace")
    p = plan(text)

    if a.apply:
        new = rewrite(text, p)
        if new == text:
            print(f"{QUEUE}: уже в приоритетном порядке, файл не изменён")
            return 0
        QUEUE.write_text(new, encoding="utf-8")
        print(f"{QUEUE}: записано. Пунктов: {len(p['order'])}, "
              f"сдвинуто: {len(p['actions'])}, снято: {len(p['removed'])}")
        for r in p["removed"]:
            print(f"  снят: {r}")
        return 0

    if a.propose:
        # Позиции «было» считаются от базовой линии: на уже переписанном файле
        # это история последнего `--apply`, а не работа, которую ещё нужно
        # сделать. Сказать об этом прямо — иначе «меняется мест: 4» на готовом
        # файле читается как «ничего не записано».
        if rewrite(text, p) == text:
            print("# Файл уже в предложенном порядке. Таблица ниже — история "
                  "относительно базовой линии.")
            print()
        print(propose_text(p))
        return 0

    print(p["text"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
