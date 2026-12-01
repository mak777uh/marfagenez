#!/usr/bin/env python3
"""T-P2-4: майнинг накопленного KG вместо расширения — пять направлений.

ЗАЧЕМ ИНСТРУМЕНТ. Аудит (§8.2, строка T-P2-4) говорит: 2184 атома и 1212 узлов —
уже достаточный субстрат, расширять корпус бессмысленно, надо добывать из того, что
накоплено. Приёмка аудита жёсткая и единственная: **каждый выход майнинга — кандидат
задачи с `discriminating_prediction`, иначе это инвентарь.** (В схеме `task.schema.json`
это поле называется `falsification` — см. `$defs.spec_experiments.falsification`:
«аудит называл его discriminating_prediction; в проекте имя falsification, второе не
вводим». Инструмент пишет `discriminating_prediction` в кандидата и одновременно
`spec.falsification` — чтобы кандидат сразу лёг в схему.)

ЧТО НЕ ДЕЛАЕТ. Не публикует задачи, не пишет в канон (`literature/map/`, `kg/`,
`laws/`, `.coord/`, `lab/state/control.db` — только читает). Выход — `docs/`.

ПОЧЕМУ ПЯТЬ НАПРАВЛЕНИЙ ИМЕННО ТАКИЕ. §8.2 перечисляет А–Д: скрытые количественные
связи, противоречия с восстановлением условий применимости, отсутствующие мосты,
пределы модели, новые критерии жизни. Наш граф такой:
  * количественных связей в атомах 646 из 2184 (атомы с `formula`), а измерений без
    формулы — 431, и у 71 атома есть 2+ `kg_ref` на узлы. Значит «скрытая связь»
    здесь — это **конъюнкция опор, которой нет ни в одном узле**: два атома, каждый
    про один фактор, оба указывают на разные узлы, а узла «оба вместе» нет. Это
    проверяемо формулой/прогоном и не требует новых статей;
  * `contradicts` в карте — 27 пар, и ни одна из них не восстановлена до условий
    (у пар разные системы/режимы, см. note). Значит направление Б — **не пересказать
    противоречие, а разделить его режимом**: эксперимент, в котором обе стороны
    верны в своих условиях и расходятся в общем;
  * висячих атомов (нет ни `works`, ни `kg_ref`) всего 19 из 2184 — это **мало**,
    поэтому «висячие узлы» как отдельное направление дало бы почти ничего и было бы
    инвентарём. Сильнее и по существу: **неиспользованная опора** — атом с сильной
    опорой (`works`+`locator`+`kg_ref`), который поддерживает узел, а узел не имеет
    ни одного ребра ни в `kg/graph.json`, ни в `relations`. Таких 295 атомов на
    137 узлов — это должно двигать содержимое, а не число;
  * открытых вопросов в проекте 14+ (`docs/QUESTIONS.md`, статус `открыт`) и 71 атом
    вида `gap`; на нашей стороне `Q-NNN` упомянуты в 3 узлах на фронте (`F-020`,
    `L-063`, `L-075` — Q-01…Q-04, `GAP-02` — Q-024, `C-009` — Q-021). Значит
    неразрешённый вопрос — там, где **узел фронта уже ссылается на вопрос, но
    отсутствие ответа блокирует конкретную величину**. Без узла это чужой вопрос, а
    не наш;
  * разрывы: у узла есть вход, но нет выхода из цепочки фронта. Это уже не дублирует
    `tools/strict_front.py`, а отталкивается от него: **фронт там определён** как
    множество, здесь он источник рёбер, из которых виден разрыв. Дублировать
    определение запрещено (второй модуль — вторая правда, X-07): `active_front` и
    `strict_verdicts` **импортируются** из `strict_front.py`, а не переписываются.

ГЛАВНОЕ ПРАВИЛО ЧЕСТНОСТИ. `discriminating_prediction` строится только из данных:
для каждого направления оно указывает конкретное наблюдение (что, где, какой
порог), которое опровергнет кандидата. Если данных не хватает (у источника нет
числа, нет текста, нет режима), кандидат **отбрасывается и учитывается в
`dropped`** — с причиной. Число отброшенных печатается в отчёте рядом с числом
принятых: это и есть показатель честности из приёмки.

ЗАПУСК.
  python3 tools/kg_mining.py --selftest            # синтетика, без дерева
  python3 tools/kg_mining.py                       # реальный KG -> docs/KG-MINING-CANDIDATES.*
  python3 tools/kg_mining.py --json-path ... --md-path ...
  python3 tools/kg_mining.py --check               # только проверка схемы кандидатов

Все функции принимают `repo` первым аргументом: так инструмент проверяется на
синтетическом дереве, не трогая канон.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import pathlib
import re
import sys

# --- 1. Направления ----------------------------------------------------------
# Порядок направлений = порядок §8.2, по которому их нумерует аудит. Буква нужна в
# ID кандидата (M-A-001), чтобы можно было сказать «по направлению Б нашлось N»,
# не сверяя названия.
DIRECTIONS = {
    "A": {"title": "Скрытые количественные связи",
          "ru": "две опоры из разных областей описывают одну величину, узла-следствия нет",
          "audit": "§8.2 А"},
    "B": {"title": "Противоречия с восстановлением условий применимости",
          "ru": "пара `contradicts` в карте, у которой восстановим режим, разделяющий стороны",
          "audit": "§8.2 Б"},
    "C": {"title": "Неиспользованные опоры",
          "ru": "сильный атом поддерживает узел, на который никто не ссылается",
          "audit": "§8.2 В (мост к содержимому)"},
    "D": {"title": "Неразрешённые вопросы",
          "ru": "узел ссылается на открытый Q-NNN, а свидетельства в узле нет",
          "audit": "§8.2 Д"},
    "E": {"title": "Разрывы фронта",
          "ru": "узел фронта имеет вход без выхода (или выход без входа)",
          "audit": "§8.2 Г (предел модели)"},
}

# Короткие индексы — в кандидате, чтобы не таскать длинный текст по всему файлу.
MIN_FALSIFICATION = 15      # зеркало task.schema.json: falsification minLength 15

# Слова, которые не несут наблюдения: если опровержение сводится к ним, это инвентарь.
EMPTY_PROMISES = ("нужно больше", "будет показано", "следует изучить", "требует уточнения",
                  "надо исследовать", "может быть")


# --- 2. Чтение канона (только чтение) ----------------------------------------
def _read_jsonl(path: pathlib.Path) -> list[dict]:
    """JSONL в список dict. Пустые строки пропускаем, битые — ошибка, а не «пропустим».

    ПОЧЕМУ ошибка: молчаливая потеря записи занизит число кандидатов, и отчёт станет
    неправдой — ровно та болезнь, из-за которой аудит назвал «12%» без генератора.
    """
    if not path.exists():
        return []
    out: list[dict] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{line_no}: битый JSONL: {exc}")
        if not isinstance(obj, dict):
            raise SystemExit(f"{path}:{line_no}: запись не объект")
        out.append(obj)
    return out


def load_corpus(repo: pathlib.Path) -> dict:
    """Всё, что читает майнинг: атомы, рёбра карты, узлы, рёбра графа.

    `kg/claims.jsonl` отдельно не читаем: это подмножество `kg/nodes.jsonl`
    (9 из 1212, те же ID), и второй проход по нему дал бы двойной счёт.
    ПОЧЕМУ не `kg/graph.json` вместо `nodes.jsonl`: `graph.json` — проекция, а
    `relations` живут в `nodes.jsonl`; берём оба и считаем рёбра объединением,
    потому что «нет рёбер» в одном источнике не значит «нет рёбер» вообще.
    """
    atoms = _read_jsonl(repo / "literature/map/atoms.jsonl")
    map_edges = _read_jsonl(repo / "literature/map/edges.jsonl")
    nodes = _read_jsonl(repo / "kg/nodes.jsonl")
    graph_path = repo / "kg/graph.json"
    graph_edges = []
    if graph_path.exists():
        graph_edges = json.loads(graph_path.read_text(encoding="utf-8")).get("edges", []) or []
    return {"atoms": atoms, "map_edges": map_edges, "nodes": nodes, "graph_edges": graph_edges}


def questions(repo: pathlib.Path) -> dict[str, dict]:
    """Открытые/закрытые вопросы из `docs/QUESTIONS.md`.

    ПОЧЕМУ парсим текст, а не заводим `docs/questions.json`: второй источник правды
    без генератора — уже дважды проблема проекта (VALIDATION C-15, X-07). Статус
    читается из строки `**Статус:**` внутри блока вопроса; блок кончается на следующем
    `### Q-` или `## `.
    """
    path = repo / "docs/QUESTIONS.md"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8", errors="replace")
    out: dict[str, dict] = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"^###\s+(Q-\d+)\b", line)
        if m:
            cur = m.group(1)
            out[cur] = {"id": cur, "head": line, "status": "", "lines": [line]}
            continue
        if line.startswith("## "):
            cur = None
            continue
        if cur and re.match(r"^\*\*Статус:\*\*", line):
            out[cur]["status"] = line[len("**Статус:**"):].strip()
        if cur:
            out[cur]["lines"].append(line)
    for q in out.values():
        # «отвечен»/«снят» — не открыт; всё прочее (в т.ч. «открыт, но понижен») открыто.
        s = q["status"].lower()
        q["open"] = not (s.startswith("отвечен") or s.startswith("снят") or "закрыт" in s[:40])
    return out


# --- 3. Рёбра: единая проекция -------------------------------------------------
def build_graph(corpus: dict) -> dict:
    """Рёбра узлов = `kg/graph.json` ∪ `relations` из `nodes.jsonl`.

    ПОЧЕМУ объединение, а не «одно из»: `graph.json` собирается из `relations`, но
    отстаёт (проекция), а `relations` бывают у узлов, которых в `graph.json` нет.
    Двойной счёт одного ребра снимаем ключом (from,to,type).
    """
    nodes = {n["id"]: n for n in corpus["nodes"] if isinstance(n.get("id"), str)}
    seen = set()
    edges = []
    for e in corpus["graph_edges"]:
        key = (e.get("from"), e.get("to"), e.get("type"))
        if key in seen or not key[0] or not key[1]:
            continue
        seen.add(key)
        edges.append({"from": key[0], "to": key[1], "type": key[2] or "unspecified", "source": "graph.json"})
    for nid, n in nodes.items():
        for r in n.get("relations") or []:
            if not isinstance(r, dict):
                continue
            key = (nid, r.get("target"), r.get("type"))
            if not key[1] or key in seen:
                continue
            seen.add(key)
            edges.append({"from": nid, "to": key[1], "type": key[2] or "unspecified",
                          "source": "relations", "note": r.get("note")})
    indeg = collections.Counter()
    outdeg = collections.Counter()
    for e in edges:
        outdeg[e["from"]] += 1
        indeg[e["to"]] += 1
    return {"nodes": nodes, "edges": edges, "indeg": indeg, "outdeg": outdeg}


def active_front(repo: pathlib.Path, graph: dict) -> tuple[set, dict]:
    """Фронт — ИМЕННО из `tools/strict_front.py`, не второй формулой.

    ПОЧЕМУ падаем, если модуля нет: без него «разрыв фронта» превратился бы в
    «узел без рёбер», то есть в инвентарь, а не в направление. Fail-loud лучше
    молча ставшего другим числа.
    """
    tools = repo / "tools"
    if not (tools / "strict_front.py").exists():
        raise SystemExit("tools/strict_front.py не найден: определение активного фронта живёт только там")
    if str(tools) not in sys.path:
        sys.path.insert(0, str(tools))
    import strict_front  # noqa: WPS433 — импорт по месту, чтобы --selftest работал без дерева

    synthetic = {"nodes": [{"id": k, **v} for k, v in graph["nodes"].items()],
                 "edges": graph["edges"]}
    return strict_front.active_front(repo, synthetic)


# --- 4. Проверка «это задача или инвентарь» ------------------------------------
def discriminating_prediction(text: str, *, source_kind: str) -> str | None:
    """-> строка предсказания или None, если его нельзя сформулировать.

    Правило одно и проверяемое: предсказание должно **назвать наблюдение** —
    величину/текст/режим и то, что будет видно. Минимальная длина — зеркало схемы
    (15 символов), плюс запрет на пустые обещания. Правило не «на глаз»: слишком
    короткая строка отсекается как отсутствие предсказания, и это видно в `dropped`.
    """
    if not isinstance(text, str):
        return None
    s = text.strip()
    if len(s) < MIN_FALSIFICATION:
        return None
    low = s.lower()
    if any(p in low for p in EMPTY_PROMISES):
        # Пустая формулировка — не предсказание: она не говорит, что и где смотреть.
        return None
    # Наблюдение обязано указывать предмет: ID (A-/C-/F-/L-/Q-/node) или число.
    if not (re.search(r"\b[A-Z]{1,8}-\d", s) or re.search(r"\d", s)):
        return None
    return s


def make_candidate(cid: str, direction: str, *, title: str, spec: dict,
                   prediction: str | None, refs: dict, why: str, source_kind: str) -> dict | None:
    """Собрать кандидата; вернуть None, если предсказания нет (и не выдумывать его).

    ПОЧЕМУ None, а не кандидат с пустым полем: приёмка говорит «иначе это инвентарь»,
    и кандидат без предсказания никто не должен иметь возможности опубликовать —
    проще не отдавать его вовсе, чем надеяться на дисциплину потребителя.
    """
    pred = discriminating_prediction(prediction, source_kind=source_kind)
    if pred is None:
        return None
    spec = dict(spec)
    spec.setdefault("kg_refs", [])
    spec["falsification"] = pred              # имя в схеме, см. шапку
    return {
        "id": cid,
        "direction": direction,
        "direction_title": DIRECTIONS[direction]["title"],
        "title": title,
        "spec": spec,
        "discriminating_prediction": pred,
        "refs": refs,
        "why_candidate_not_inventory": why,
        "schema_target": "$defs/spec_experiments" if spec.get("mode") == "experiment" else "$defs/spec_knowledge",
    }


def _drop(dropped: list, direction: str, reason: str, refs: dict) -> None:
    dropped.append({"direction": direction, "reason": reason, "refs": refs})


# --- 5. Направление А: скрытые количественные связи ---------------------------
# ЧТО СЧИТАЕМ СВЯЗЬЮ, А ЧТО ИНВЕНТАРЕМ. Первая версия связывала атомы по общему тегу
# и дала 1196 пар — почти все ложные («mouse», «efficiency», «in-vivo» общий, а
# величин нет). Это ровно инвентарь, против которого написана приёмка. Настоящая
# скрытая связь — когда два атома ИЗ РАЗНЫХ ОБЛАСТЕЙ описывают ОДНУ И ТУ ЖЕ величину
# (общие символы в `symbols`/`formula`) независимо, и вместе они предсказывают то,
# чего не предсказывает ни один из них: Km·Vmax деградации против Da перицеллюлярного
# кислорода, Bi·kf криовиала против критерия однородности. Таких пар на нашем KG
# 7 — мало, и это честное число, а не 1196.
STOP_SYMBOLS = {
    "and", "or", "the", "of", "for", "with", "from", "at", "in", "is", "to", "as",
    "by", "on", "eq", "see", "formula", "measured", "value", "total", "rate", "time",
    "per", "unit", "deg", "log", "exp", "max", "min", "mean", "std", "vs", "cf",
    "corr", "ratio", "frac", "approx", "where", "then", "this", "that", "which",
}


def quantity_symbols(atom: dict) -> set[str]:
    """Величины атома: ключи `symbols` + латинские идентификаторы из `formula`.

    ПОЧЕМУ так, а не по тексту: текст на русском, и общее слово в тексте («ремонт»)
    не значит общей величины. Символ — значит: `Km` у двух атомов — одна величина.
    Английские служебные слова отбрасываются списком: иначе «the» свяжет статью со статьёй.
    """
    out: set[str] = set()
    sym = atom.get("symbols")
    if isinstance(sym, dict):
        out |= {str(k) for k in sym}
    elif isinstance(sym, list):
        out |= {str(k) for k in sym}
    for v in re.findall(r"\b([A-Za-z][A-Za-z0-9_{}]{0,6})\b", atom.get("formula") or ""):
        out.add(v)
    # Единицы измерения — не величина: `mg`, `day`, `dry` свяжут любые две работы про
    # массу и время. Единицу убираем: оценивается не размерность, а совпадение величины.
    #  Сравнение РЕГИСТРОЗАВИСИМОЕ: `Km` (величина) и `km` (километр) — разные вещи, а
    #  `mM`, `uM` пишутся как единицы; приведение к нижнему регистру стёрло бы величину.
    UNITS = {"mg", "kg", "g", "day", "days", "h", "hr", "min", "year", "yr", "dry", "wet",
             "mm", "cm", "m", "km", "ml", "l", "um", "nm", "degc", "kelvin", "pa", "mpa",
             "kpa", "j", "kj", "w", "kw", "mol", "mM", "uM", "nM", "pM", "per"}
    # Русский текст даёт словами, что такое величина; латиница с заглавной внутри или
    # из одного-двух символов — это символ, а не слово. `minimal`, `perfect`, `cost`,
    # `glucose` — английские слова из подписей формул, величинами они не становятся и
    # связывать по ним нельзя (это ровно та ошибка, что дала 1196 ложных пар).
    def is_symbol(v: str) -> bool:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_()]{0,5}", v):
            return False
        if v.islower() and len(v) > 2:
            return False
        return True

    return {v for v in out if len(v) >= 2 and not v.isdigit() and is_symbol(v)
            and v.lower() not in STOP_SYMBOLS and v not in UNITS}


def direction_a(corpus: dict, g: dict, used: set) -> tuple[list, list]:
    atoms = {a["atom"]: a for a in corpus["atoms"] if isinstance(a.get("atom"), str)}
    syms = {aid: quantity_symbols(a) for aid, a in atoms.items() if a.get("formula")}
    # Индекс «символ -> атомы с этой величиной»: связь ищем по величине, а не по тегу.
    users: dict[str, list[str]] = collections.defaultdict(list)
    for aid, ss in syms.items():
        for v in ss:
            users[v].append(aid)
    # Кандидаты пересечений: пары атомов, делящие >= 2 величины.
    shared_pairs: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    for v, ids in users.items():
        if len(ids) > 40:          # величина настолько частая, что символ не различителен
            continue
        for i, x in enumerate(sorted(ids)):
            for y in sorted(ids)[i + 1:]:
                shared_pairs[(x, y)].add(v)
    linked = {(e["from"], e["to"]) for e in corpus["map_edges"]} | \
             {(e["to"], e["from"]) for e in corpus["map_edges"]}
    kg_nodes = g["nodes"]
    # Пары «по общему тегу, без общих величин» тоже проходят через отбор и
    # попадают в `dropped` с причиной: иначе молчание выглядело бы как «связей нет»,
    # хотя связей-кандидатов было много и они отклонены.
    by_tag: dict[str, list[str]] = collections.defaultdict(list)
    for aid, a in atoms.items():
        tags = a.get("tags")
        if isinstance(tags, list):
            for t in tags:
                if isinstance(t, str) and not t.startswith("GAP-LIT") and len(t) > 2:
                    by_tag[t].append(aid)
    tag_pairs: dict[tuple[str, str], str] = {}
    for t, ids in by_tag.items():
        ids = sorted(set(ids))
        if not (2 <= len(ids) <= 6):
            continue
        for i, x in enumerate(ids):
            for y in ids[i + 1:]:
                tag_pairs.setdefault((x, y), t)
    cands, dropped = [], []
    for (x, y), tag in sorted(tag_pairs.items()):
        if (x, y) in shared_pairs:
            continue
        _drop(dropped, "A", "общий тег без общих величин — одна величина, связь не различима",
              {"atoms": [x, y], "tag": tag})
    for (x, y), shared in sorted(shared_pairs.items()):
        ax, ay = atoms[x], atoms[y]
        refs = {"atoms": [x, y], "quantities": sorted(shared),
                "domains": [ax.get("domain"), ay.get("domain")]}
        if len(shared) < 2:
            _drop(dropped, "A", "общая только одна величина — связь не различима", refs)
            continue
        if (x, y) in linked:
            _drop(dropped, "A", "ребро атом-атом уже есть в карте", refs)
            continue
        if ax.get("domain") == ay.get("domain"):
            _drop(dropped, "A", "одна область — это одна линия, а не скрытая связь", refs)
            continue
        nx = [k for k in (ax.get("kg_ref") or []) if k in kg_nodes]
        ny = [k for k in (ay.get("kg_ref") or []) if k in kg_nodes]
        if set(nx) & set(ny):
            _drop(dropped, "A", "у обоих атомов уже есть общий узел kg_ref", refs)
            continue
        # Предсказание строится на числах: обе стороны обязаны дать число.
        num_x = re.findall(r"\d+(?:[.,]\d+)?", ax.get("statement") or "")
        num_y = re.findall(r"\d+(?:[.,]\d+)?", ay.get("statement") or "")
        if not (num_x and num_y):
            _drop(dropped, "A", "у опоры нет числа — совместного предсказания не построить", refs)
            continue
        if (x, y) in used:
            _drop(dropped, "A", "пара уже вошла в кандидата другого направления", refs)
            continue
        used.add((x, y))
        qs = ", ".join(f"`{v}`" for v in sorted(shared))
        title = f"Общая величина {qs}: {x} ({ax.get('domain')}) × {y} ({ay.get('domain')})"
        pred = (f"Если {x} и {y} говорят об одной величине ({qs}), их числа обязаны быть "
                f"согласованы после перевода единиц: {num_x[:2]} от {x} и {num_y[:2]} от {y} "
                f"должны дать одинаковое значение {next(iter(sorted(shared)))} в одной системе "
                f"единиц. Если расхождение сохраняется после нормировки — общий символ "
                f"омоним, связи нет, и узел-следствие строить нельзя.")
        c = make_candidate(
            f"M-A-{len(cands) + 1:03d}", "A", title=title,
            spec={
                "mode": "experiment",
                "hypothesis": (f"{x} и {y} описывают одну величину ({qs}) в разных областях; "
                               f"совместное предсказание согласовано."),
                "target_setup": (f"Атомы {x} (область {ax.get('domain')}) и {y} "
                                 f"(область {ay.get('domain')}); общие величины: {qs}. "
                                 f"Прогон — перевод обеих формул в одну систему единиц и сверка чисел."),
                "expected_effect": ("Совместное значение совпадает в пределах заявленной точности "
                                    "каждой опоры; расхождение больше — сигнал омонимии или ошибки."),
                "controls": {
                    "fires": f"перевод единиц сводит {num_x[0]} и {num_y[0]} к одному значению",
                    "silent": "замена одной стороны на атом с тем же тегом, но другой величиной — совпадения нет",
                    "specific": "символ присутствует только у одной стороны — связи не объявлять",
                },
                "kg_refs": [x, y] + sorted(set(nx) | set(ny)),
                "prior_results": [f"атом {x}", f"атом {y}"],
            },
            prediction=pred, refs=refs,
            why="одна величина независимо описана в двух областях, а узла-следствия нет — либо связь, либо омоним символа",
            source_kind="atom")
        if c is None:
            _drop(dropped, "A", "discriminating_prediction не сформулирован", refs)
        else:
            cands.append(c)
    return cands, dropped


# --- 6. Направление Б: противоречия, восстановленные условиями -----------------
def direction_b(corpus: dict, g: dict, used: set) -> tuple[list, list]:
    """Пары `contradicts` — но кандидат только там, где у сторон есть ЧТО разделить.

    ПОЧЕМУ именно так: противоречие «A несовместимо с B» без режима — это инвентарь
    (список пар уже есть в `edges.jsonl`). Задача появляется, когда можно назвать
    РЕЖИМ (условие), в котором обе стороны верны, и режим, где они расходятся.
    Режим берём из `conditions` атомов и из `note` ребра; если ни из одного нельзя
    вытащить сравнимую величину/систему — кандидата нет.
    """
    amap = {a["atom"]: a for a in corpus["atoms"] if isinstance(a.get("atom"), str)}
    nodes = g["nodes"]
    cands, dropped = [], []
    pairs, seen = [], set()
    for e in corpus["map_edges"]:
        if e.get("type") != "contradicts":
            continue
        key = frozenset((e.get("from"), e.get("to")))
        if key in seen or len(key) < 2:
            continue
        seen.add(key)
        pairs.append((e["from"], e["to"], e.get("note") or ""))
    for x, y, note in sorted(pairs):
        a, b = amap.get(x), amap.get(y)
        refs = {"atoms": [x, y], "nodes": [n for n in (x, y) if n in nodes]}
        if not (a and b):
            _drop(dropped, "B", "сторона пары — не атом карты (нет условий для восстановления)", refs)
            continue
        if (x, y) in used:
            _drop(dropped, "B", "пара уже вошла в кандидата другого направления", refs)
            continue
        # Что разделять: условия сторон + текст ребра. Нужен хотя бы один числовой
        # или системный признак, иначе режим не назвать и предсказание будет пустым.
        side_a = " / ".join((a.get("conditions") or []) + ([a.get("mechanism")] if a.get("mechanism") else []))
        side_b = " / ".join((b.get("conditions") or []) + ([b.get("mechanism")] if b.get("mechanism") else []))
        nums = re.findall(r"\d+(?:[.,]\d+)?", f"{a.get('statement')} {b.get('statement')} {note}")
        if not (side_a and side_b) or not nums:
            _drop(dropped, "B", "нет различимого режима/числа — восстановление условий невозможно", refs)
            continue
        used.add((x, y))
        title = f"Режим разделяет противоречие {x} ↔ {y}"
        pred = (f"Если обе стороны верны, режим разделяет их: при условиях A ({side_a[:60]}) "
                f"воспроизводится величина A ({nums[0]}), при условиях B ({side_b[:60]}) — "
                f"величина B; если при ПЕРЕСЕЧЕНИИ условий (общая часть) одна из сторон не "
                f"воспроизводится — восстановление неверно, и пара остаётся истинным "
                f"противоречием, а не двумя режимами.")
        c = make_candidate(
            f"M-B-{len(cands) + 1:03d}", "B", title=title,
            spec={
                "mode": "experiment",
                "hypothesis": f"{x} и {y} не противоречат: они верны в разных режимах, а не одновременно.",
                "target_setup": f"Условия A: {side_a}. Условия B: {side_b}. Проверка в трёх точках: только A, только B, пересечение.",
                "expected_effect": f"Величина A ({nums[0]}) воспроизводится в режиме A и не воспроизводится в B; величина B — наоборот.",
                "controls": {
                    "fires": "режим A воспроизводит величину A, режим B — величину B",
                    "silent": "пересечение условий: ни одна сторона не воспроизводится «как в своём режиме»",
                    "specific": "посторонний режим (третья система из той же карты) — величина не появляется",
                },
                "kg_refs": [x, y] + refs["nodes"],
                "prior_results": [note[:200]] if note else [],
                "axes": [{"name": "режим", "values": ["A", "B", "пересечение"]}],
            },
            prediction=pred, refs=refs,
            why="противоречие в карте уже помечено, но режим не восстановлен — прогон даёт либо разделение, либо подтверждение противоречия",
            source_kind="conflict")
        if c is None:
            _drop(dropped, "B", "discriminating_prediction не сформулирован", refs)
        else:
            cands.append(c)
    return cands, dropped


# --- 7. Направление В: неиспользованные опоры ---------------------------------
def direction_c(corpus: dict, g: dict, used: set) -> tuple[list, list]:
    """Сильный атом поддерживает узел, у которого нет ни одного ребра.

    ПОЧЕМУ это не «висячие атомы»: висячих атомов в карте 19 (мелочь), а сильных
    опор на изолированные узлы — сотни. Различие важное: висячий атом ничего не
    поддерживает (его не жалко), а неиспользованная опора УЖЕ утверждает связь,
    которая в графе отсутствует. Задача — не «добавить ребро», а проверить, нельзя
    ли из этой опоры поставить проверяемое предсказание (если нельзя — опора
    декоративна, и это тоже вывод).
    """
    nodes = g["nodes"]
    by_ref: dict[str, list[dict]] = collections.defaultdict(list)
    for a in corpus["atoms"]:
        if not isinstance(a.get("atom"), str):
            continue
        for k in a.get("kg_ref") or []:
            if k in nodes:
                by_ref[k].append(a)
    isolated = {nid for nid in nodes if g["indeg"][nid] == 0 and g["outdeg"][nid] == 0}
    cands, dropped = [], []
    for nid in sorted(isolated):
        node = nodes[nid]
        if node.get("kind") in ("evidence", "experiment"):
            # Прогон/свидетельство без рёбер — не узел утверждения; ссылаться не на что.
            _drop(dropped, "C", "узел-свидетельство без утверждения (нечего поддерживать)", {"node": nid})
            continue
        strong = [a for a in by_ref.get(nid, [])
                  if a.get("works") and a.get("confidence") in ("high", "medium")
                  and all(w.get("locator") for w in (a.get("works") or []))]
        refs = {"node": nid, "atoms": [a["atom"] for a in strong], "n_atoms": len(strong)}
        if not strong:
            _drop(dropped, "C", "нет сильной опоры с локатором и confidence ≥ medium", refs)
            continue
        # Предсказание: опора должна превратиться в ребро/формулу или признаться
        # декоративной. Требуем числовой факт у опоры — иначе прогноз не проверяем.
        with_num = [a for a in strong if re.search(r"\d", a.get("statement") or "")]
        if not with_num:
            _drop(dropped, "C", "сильная опора без числа — предсказание не формулируется", refs)
            continue
        if node.get("epistemic") == "refuted":
            _drop(dropped, "C", "узел опровергнут — связи не нужны", refs)
            continue
        if (nid, "C") in used:
            _drop(dropped, "C", "узел уже вошёл в кандидата другого направления", refs)
            continue
        used.add((nid, "C"))
        a0 = with_num[0]
        title = f"Опора без ребра: {a0['atom']} → {nid}"
        pred = (f"Узел {nid} без рёбер («{(node.get('text') or '')[:70]}») обязан предсказывать "
                f"величину из опоры {a0['atom']} — если при построении ребра узел не даёт "
                f"числового предсказания, отличного от самой опоры, опора декоративна и узел "
                f"не нужно связывать; если даёт — ребро обязано появиться в kg/, иначе "
                f"утверждение существует в двух несвязанных местах.")
        c = make_candidate(
            f"M-C-{len(cands) + 1:03d}", "C", title=title,
            spec={
                "mode": "propose_edge",
                "required_evidence": [
                    f"Формула/величина, которую {nid} предсказывает сверх опоры {a0['atom']}",
                    f"Точный локатор опоры: {[w.get('doi') or w.get('locator') for w in (a0.get('works') or [])][:3]}",
                    "источник, из которого восстановлено направление ребра",
                ],
                "kg_nodes": [nid],
                "atoms": [a["atom"] for a in strong],
                "questions": [],
                "kg_refs": [nid],
            },
            prediction=pred, refs=refs,
            why="опора уже утверждает связь, ребра в графе нет — проверка даёт либо ребро, либо признание опоры декоративной",
            source_kind="atom")
        if c is None:
            _drop(dropped, "C", "discriminating_prediction не сформулирован", refs)
        else:
            cands.append(c)
    return cands, dropped


# --- 8. Направление D: неразрешённые вопросы ----------------------------------
def direction_d(corpus: dict, g: dict, used: set, qs: dict[str, dict]) -> tuple[list, list]:
    """Узел (лучше — узел фронта) ссылается на ОТКРЫТЫЙ `Q-NNN`.

    ПОЧЕМУ не все 14 открытых вопросов: вопрос, на который не ссылается ни один узел,
    — это пожелание, а не разрыв знаний; он живёт в `docs/QUESTIONS.md` и решается
    владельцем. Кандидат майнинга — там, где ответ вопроса **разблокирует величину**
    в узле, то есть где вопрос уже врос в граф.
    """
    cands, dropped = [], []
    refs_by_q: dict[str, list[str]] = collections.defaultdict(list)
    for nid, n in g["nodes"].items():
        blob = json.dumps(n, ensure_ascii=False)
        for q in set(re.findall(r"\bQ-\d{3}\b", blob)):
            refs_by_q[q].append(nid)
    for qid in sorted(refs_by_q):
        q = qs.get(qid)
        node_ids = sorted(refs_by_q[qid])
        refs = {"question": qid, "nodes": node_ids}
        if q is None:
            _drop(dropped, "D", "вопрос не найден в docs/QUESTIONS.md — статус неизвестен", refs)
            continue
        if not q["open"]:
            _drop(dropped, "D", "вопрос закрыт (отвечен/снят) — разрыва нет", refs)
            continue
        # Что именно разблокируется: узел, у которого нет evidence нужного вида.
        blocked = []
        for nid in node_ids:
            n = g["nodes"][nid]
            if not n.get("evidence") or n.get("epistemic") in ("hypothesis", None):
                blocked.append(nid)
        if not blocked:
            _drop(dropped, "D", "узлы уже имеют свидетельства — ответ не разблокирует величину", refs)
            continue
        if (qid, "D") in used:
            _drop(dropped, "D", "вопрос уже вошёл в кандидата", refs)
            continue
        used.add((qid, "D"))
        nums = re.findall(r"\d+(?:[.,]\d+)?", (g["nodes"][blocked[0]].get("text") or ""))
        qtext = " ".join(l.strip() for l in q["lines"][:8] if l.strip())[:240]
        title = f"Открытый {qid} блокирует {', '.join(blocked[:3])}"
        pred = (f"Ответ на {qid} должен назвать величину/критерий, которого нет в "
                f"{blocked[0]}: если после ответа {blocked[0]} не получает проверяемого "
                f"числа (сейчас в тексте числа: {nums[:3] or 'нет'}), вопрос к KG отношения "
                f"не имеет и из очереди блокеров его надо снять; если получает — узел "
                f"переходит из hypothesis в проверяемое состояние, и это видно по evidence.")
        c = make_candidate(
            f"M-D-{len(cands) + 1:03d}", "D", title=title,
            spec={
                "mode": "resolve_gap",
                "questions": [qid],
                "required_evidence": [
                    f"Ответ на {qid} с величиной/критерием, применимым к {blocked[0]}",
                    "ссылка на источник ответа (DOCTYPE/DOI/запись владельца)",
                ],
                "kg_nodes": node_ids,
                "atoms": sorted({a for nid in node_ids for a in (g["nodes"][nid].get("data") or {}).get("lit_ref", [])
                                 if isinstance(a, str)})[:10],
                "kg_refs": node_ids,
                "question_excerpt": qtext,
            },
            prediction=pred, refs=refs,
            why="вопрос уже врос в узел (узел ссылается на Q-NNN), а свидетельства нет — ответ либо разблокирует величину, либо снимает вопрос из блокеров",
            source_kind="atom")
        if c is None:
            _drop(dropped, "D", "discriminating_prediction не сформулирован", refs)
        else:
            cands.append(c)
    return cands, dropped


# --- 9. Направление E: разрывы фронта -----------------------------------------
def direction_e(corpus: dict, g: dict, used: set, front: set) -> tuple[list, list]:
    """Узел фронта: вход есть, выхода нет (или наоборот).

    ПОЧЕМУ фронт, а не все 1212 узлов: «нет выхода» у узла вне фронта — это политика
    курации, а не разрыв знания (§8.2 Г: то, что мешает модели расти). Граница
    фронта чужая — из `strict_front.py`; здесь только её использование.
    """
    cands, dropped = [], []
    for nid in sorted(front):
        n = g["nodes"][nid]
        indeg, outdeg = g["indeg"][nid], g["outdeg"][nid]
        refs = {"node": nid, "in": indeg, "out": outdeg, "kind": n.get("kind"), "epistemic": n.get("epistemic")}
        if indeg and outdeg:
            _drop(dropped, "E", "узел полон (есть вход и выход) — разрыва нет", refs)
            continue
        if not indeg and not outdeg:
            _drop(dropped, "E", "узел полностью изолирован — не разрыв, а орфан (и фронт его уже отсекает)", refs)
            continue
        # ПОЧЕМУ так: если вход есть, а выхода нет — разрыв «текст без следствия»;
        # если выхода есть, а входа нет — узел не выведен ни из чего (гораздо хуже).
        side = "выход" if indeg else "вход"     # чего НЕ ХВАТАЕТ
        if (nid, "E") in used:
            _drop(dropped, "E", "узел уже вошёл в кандидата", refs)
            continue
        # Что наблюдать: узел обязан либо дать следствие (был вход, нет выхода), либо
        # назвать причину, из которой он следует (нет входа). Нужен конкретный вход/выход.
        # Партнёры — те, от кого узел ЗАВИСИТ: при разрыве по выходу это входы,
        # при разрыве по входу — те, на кого узел сам указывает (выходы).
        partners = [e["from"] for e in g["edges"] if e["to"] == nid] if indeg else \
                   [e["to"] for e in g["edges"] if e["from"] == nid]
        partners = list(dict.fromkeys(partners))
        nums = re.findall(r"\d+(?:[.,]\d+)?", (n.get("text") or ""))
        if not partners:
            _drop(dropped, "E", "нет ни одного ребра-партнёра — разрыв нечем адресовать", refs)
            continue
        used.add((nid, "E"))
        # side — чего НЕ ХВАТАЕТ. Собираем обе формулировки из фактов, а не текстом,
        # чтобы вторая переделка не перевернула смысл ещё раз.
        has = "вход" if indeg else "выход"
        lacks = "выход" if side == "выход" else "вход"
        partner_word = "входы от" if indeg else "выходы к"
        title = f"Разрыв фронта: {nid} без {lacks}а"
        pred = (f"{nid} ({n.get('kind')}, {n.get('epistemic')}; «{(n.get('text') or '')[:70]}») "
                f"имеет {has} ({partner_word} {', '.join(partners[:4])}), но не имеет {lacks}а. "
                f"Предсказание: узел обязан дать то, чего не хватает — {'следствие' if lacks == 'выход' else 'основание'}, — "
                f"проверяемое на величине партнёров {', '.join(partners[:2])}; если такого "
                f"{lacks}а нет (числа {nums[:3] or 'нет'} не продолжаются ни в одном "
                f"направлении), узел терминален, и это свойство класса, а не дефект ребра.")
        c = make_candidate(
            f"M-E-{len(cands) + 1:03d}", "E", title=title,
            spec={
                "mode": "experiment",
                "hypothesis": (f"{nid} — не терминальный факт: у него есть {'следствие' if side == 'выход' else 'основание'}, "
                               f"которое можно проверить на {'его входах' if side == 'выход' else 'его выходах'}."),
                "target_setup": f"Узел {nid}, партнёры: {', '.join(partners[:6])}; прогон по условиям узла.",
                "expected_effect": (f"{'Следствие' if side == 'выход' else 'Основание'} узла меняется при изменении "
                                    f"{partners[0]}; терминальность дала бы независимость."),
                "controls": {
                    "fires": f"изменение партнёра {partners[0]} меняет {'выход' if side == 'выход' else 'вход'} узла {nid}",
                    "silent": "изменение несвязанного узла фронта на выход не влияет",
                    "specific": "второй узел с тем же входом — эффект есть, т.е. не артефакт прогона",
                },
                "kg_refs": [nid] + partners[:6],
                "prior_results": [f"{(n.get('context') or {}).get('scope', '')}"],
            },
            prediction=pred, refs=refs,
            why=f"узел фронта с {side}ом и без {side}а — либо ребро нужно, либо узел терминальный и это вывод о классе",
            source_kind="node")
        if c is None:
            _drop(dropped, "E", "discriminating_prediction не сформулирован", refs)
        else:
            cands.append(c)
    return cands, dropped


# --- 10. Сборка ---------------------------------------------------------------
def mine(repo: pathlib.Path) -> dict:
    """Пять направлений в один отчёт. `used` общий: пара/узел не входит дважды.

    ПОЧЕМУ общий `used`: иначе одна пара атомов, найденная направлением А и В, дала бы
    два кандидата, а число кандидатов в отчёте стало бы больше работы.
    """
    corpus = load_corpus(repo)
    g = build_graph(corpus)
    front, front_diag = active_front(repo, g)
    qs = questions(repo)
    used: set = set()
    cands, dropped = [], []
    for fn, kw in ((direction_a, {}), (direction_b, {}), (direction_c, {}),
                   (direction_d, {"qs": qs}), (direction_e, {"front": front})):
        c, d = fn(corpus, g, used, **kw)
        cands.extend(c)
        dropped.extend(d)
    # Инвентарь — то, что нашлось ПО СТРУКТУРЕ, но кандидатом не стало: без этого
    # числа нельзя отличить «майнинг нашёл мало» от «майнинг отбросил».
    by_dir_c = collections.Counter(c["direction"] for c in cands)
    by_dir_d = collections.Counter(d["direction"] for d in dropped)
    by_reason = collections.Counter(d["reason"] for d in dropped)
    per = {k: {"title": v["title"], "ru": v["ru"], "audit": v["audit"],
               "candidates": by_dir_c.get(k, 0), "dropped": by_dir_d.get(k, 0)}
           for k, v in DIRECTIONS.items()}
    return {
        "schema": "kg-mining/v1",
        "tool": "tools/kg_mining.py",
        "task": "T-P2-4",
        "acceptance": "каждый выход — кандидат с discriminating_prediction; без него выход исключён и посчитан в dropped",
        "inputs": {
            "atoms": len(corpus["atoms"]),
            "map_edges": len(corpus["map_edges"]),
            "nodes": len(g["nodes"]),
            "graph_edges": len(g["edges"]),
            "questions_known": len(qs),
            "questions_open": sum(1 for q in qs.values() if q["open"]),
            "front": len(front),
            "front_diag": {"by_line": front_diag.get("by_line"), "by_dqn": len(front_diag.get("by_dqn") or []),
                           "live_designs": front_diag.get("live_designs")},
        },
        "directions": per,
        "totals": {"candidates": len(cands), "dropped": len(dropped),
                   "dropped_for_no_prediction": sum(1 for d in dropped
                                                    if "prediction не сформулирован" in d["reason"])},
        "dropped_by_reason": dict(sorted(by_reason.items(), key=lambda kv: -kv[1])),
        "candidates": cands,
        "dropped": dropped,
    }


# --- 11. Проверка формы кандидата ---------------------------------------------
def validate_candidates(doc: dict, repo: pathlib.Path | None = None) -> list[str]:
    """Проверка, что выход ложится в `task.schema.json` и что предсказание есть у ВСЕХ.

    ПОЧЕМУ своя проверка, а не `jsonschema`: он не обязан стоять в окружении, а
    правила, которые решают судьбу приёмки, немногочисленны и их надо видеть глазами.
    Если `jsonschema` есть и схема найдена — проверяем `spec` настоящей схемой тоже.
    """
    errors: list[str] = []
    ids = set()
    for c in doc["candidates"]:
        cid = c.get("id")
        if not cid or cid in ids:
            errors.append(f"{cid}: пустой или повторный id")
        ids.add(cid)
        if c.get("direction") not in DIRECTIONS:
            errors.append(f"{cid}: направление вне A..E")
        pred = c.get("discriminating_prediction")
        if not pred or len(pred) < MIN_FALSIFICATION:
            errors.append(f"{cid}: нет discriminating_prediction (это инвентарь, а не кандидат)")
        spec = c.get("spec") or {}
        if spec.get("falsification") != pred:
            errors.append(f"{cid}: spec.falsification не совпадает с discriminating_prediction")
        if spec.get("mode") == "experiment":
            for k in ("mode", "hypothesis", "controls", "falsification"):
                if not spec.get(k):
                    errors.append(f"{cid}: spec_experiments без {k}")
            ctl = spec.get("controls") or {}
            for k in ("fires", "silent", "specific"):
                if not ctl.get(k):
                    errors.append(f"{cid}: controls без {k}")
            if len(spec.get("falsification", "")) < 15:
                errors.append(f"{cid}: falsification короче 15 символов")
        else:
            if not spec.get("mode"):
                errors.append(f"{cid}: spec_knowledge без mode")
            if not spec.get("required_evidence"):
                errors.append(f"{cid}: spec_knowledge без required_evidence")
    if doc["totals"]["candidates"] != len(doc["candidates"]):
        errors.append("totals.candidates не совпадает с числом записей")
    if repo is not None:
        errors.extend(_validate_with_jsonschema(doc, repo))
    return errors


def _validate_with_jsonschema(doc: dict, repo: pathlib.Path) -> list[str]:
    """Настоящая схема, если `jsonschema` установлен.

    ПОЧЕМУ не падаем без него: инструмент обязан работать в лаборатории без pip-пакетов;
    собственная проверка выше покрывает те же правила, а схема — вторая линия.
    """
    try:
        import jsonschema  # type: ignore
    except Exception:
        return []
    path = repo / "lab/schemas/v1/task.schema.json"
    if not path.exists():
        return []
    schema = json.loads(path.read_text(encoding="utf-8"))
    defs = schema.get("$defs") or {}
    out = []
    for c in doc["candidates"]:
        sub = "$defs/spec_experiments" if c["spec"].get("mode") == "experiment" else "$defs/spec_knowledge"
        target = defs.get(sub.split("/")[-1])
        if not target:
            continue
        try:
            jsonschema.validate(c["spec"], target)
        except Exception as exc:            # ValidationError и его наследники
            out.append(f"{c['id']}: не проходит {sub}: {str(exc).splitlines()[0]}")
    return out


# --- 12. Отчёт -----------------------------------------------------------------
def render_md(doc: dict) -> str:
    """Человекочитаемый отчёт: числа, потом кандидаты, потом отброшенное."""
    t, i = doc["totals"], doc["inputs"]
    L = [
        "# KG-MINING-CANDIDATES — T-P2-4: майнинг накопленного вместо расширения",
        "",
        "> Генерируется `python3 tools/kg_mining.py`. Руками не править: правка здесь не",
        "> переживёт следующий прогон, а число без генератора — та самая болезнь, из-за",
        "> которой аудит отверг «12%» (VALIDATION C-15).",
        "",
        f"**Приёмка аудита:** {doc['acceptance']}.",
        "",
        f"**Вход:** {i['atoms']} атомов карты, {i['map_edges']} рёбер карты, {i['nodes']} узлов KG,",
        f"{i['graph_edges']} рёбер графа (объединение `graph.json` и `relations`), "
        f"{i['questions_known']} вопросов ({i['questions_open']} открытых), "
        f"активный фронт {i['front']} узлов (определение — `tools/strict_front.py`).",
        "",
        f"## Итог",
        "",
        f"| что | число |",
        f"|---|---|",
        f"| кандидатов с `discriminating_prediction` | **{t['candidates']}** |",
        f"| отброшено всего | {t['dropped']} |",
        f"| из них — предсказание не сформулировать | **{t['dropped_for_no_prediction']}** |",
        "",
        "## Пять направлений",
        "",
        "| # | направление | §8.2 | кандидатов | отброшено |",
        "|---|---|---|---|---|",
    ]
    for k in "ABCDE":
        d = doc["directions"][k]
        L.append(f"| {k} | {d['title']} — {d['ru']} | {d['audit']} | **{d['candidates']}** | {d['dropped']} |")
    L += ["", "## Кандидаты", ""]
    if not doc["candidates"]:
        L += ["Кандидатов нет. Это законный результат, но он означает, что либо вход пуст,",
              "либо предсказания не строятся — смотреть `dropped_by_reason` ниже.", ""]
    for c in doc["candidates"]:
        spec = c["spec"]
        L += [
            f"### {c['id']} — {c['title']}",
            "",
            f"- **направление:** {c['direction']} · {c['direction_title']}",
            f"- **цель схемы:** `{c['schema_target']}` (mode `{spec.get('mode')}`)",
            f"- **ссылки:** " + ", ".join(f"`{v}`" for v in sorted({x for xs in c["refs"].values()
                                                                  if isinstance(xs, list) for x in xs
                                                                  if isinstance(x, str)})) or "-",
            f"- **discriminating_prediction:** {c['discriminating_prediction']}",
            f"- **почему это не инвентарь:** {c['why_candidate_not_inventory']}",
            "",
        ]
        if spec.get("mode") == "experiment":
            ctl = spec["controls"]
            L += [f"- гипотеза: {spec['hypothesis']}",
                  f"- fires: {ctl['fires']}",
                  f"- silent: {ctl['silent']}",
                  f"- specific: {ctl['specific']}",
                  ""]
        else:
            L += [f"- mode: `{spec['mode']}` · evidence: " + "; ".join(spec.get("required_evidence", [])), ""]
    L += ["## Отброшено (и почему)", "",
          "Причина — не «плохой вход», а именно невозможность сформулировать наблюдение,",
          "которое опровергнет. Это и есть показатель честности: без него число кандидатов",
          "было бы инвентарём.", "",
          "| причина | сколько |", "|---|---|"]
    for reason, n in doc["dropped_by_reason"].items():
        L.append(f"| {reason} | {n} |")
    L.append("")
    return "\n".join(L)


def write_outputs(doc: dict, json_path: pathlib.Path, md_path: pathlib.Path) -> None:
    """Запись атомарно: сначала tmp, потом rename — отчёт не должен exist в половине."""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    tmp = json_path.with_suffix(json_path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(json_path)
    tmp = md_path.with_suffix(md_path.suffix + ".tmp")
    tmp.write_text(render_md(doc), encoding="utf-8")
    tmp.replace(md_path)


def fingerprint(doc: dict) -> str:
    """SHA-256 содержательного ядра — чтобы отчёт можно было сверить между прогонами.

    ПОЧЕМУ не хеш всего файла: ID кандидатов зависят от порядка, а порядок задан
    сортировкой; хеш ядра меняется только при смене содержимого.
    """
    core = [(c["direction"], c["title"], c["discriminating_prediction"]) for c in doc["candidates"]]
    return hashlib.sha256(json.dumps(core, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


# --- 13. Selftest -------------------------------------------------------------
def _synth(repo: pathlib.Path) -> None:
    """Синтетическое дерево: по одному управляемому случаю на каждое правило.

    ПОЧЕМУ руками, а не из реального KG: на реальном нельзя отличить «направление
    работает» от «данные такие». Здесь у каждого кандидата и каждого отброшенного
    есть известная причина.
    """
    def w(rel: str, text: str) -> None:
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    atoms = [
        # A: пара по тегу shared-tag с числом и формулой -> кандидат
        {"atom": "A-1", "statement": "Скорость ремонта падает в 2 раза при грузе 30%.", "kind": "measurement",
         "domain": "d", "requires": [], "contradicts": [], "tags": ["shared-tag"],
         "formula": "F-001", "symbols": {}, "conditions": ["c1"], "mechanism": "m1",
         "works": [{"doi": "10.1/x", "locator": "L-1", "access": "abstract"}],
         "confidence": "high", "locator_status": "verified", "kg_ref": ["N-orphan"]},
        {"atom": "A-2", "statement": "Стоимость поддержания растёт на 5% на градус.", "kind": "measurement",
         "domain": "d", "requires": [], "contradicts": [], "tags": ["shared-tag"],
         "formula": "F-002", "symbols": {}, "conditions": ["c2"], "mechanism": "m2",
         "works": [{"doi": "10.2/y", "locator": "L-2", "access": "abstract"}],
         "confidence": "high", "locator_status": "verified", "kg_ref": ["N-orphan2"]},
        # A: пара по тегу без числа -> отбрасывание
        {"atom": "A-3", "statement": "Ремонт зависит от повреждения.", "kind": "claim", "domain": "d",
         "requires": [], "contradicts": [], "tags": ["numless"], "formula": None, "symbols": {},
         "conditions": ["c3"], "mechanism": "m3", "works": [{"doi": "10.3", "locator": "L-3"}],
         "confidence": "low", "locator_status": "verified", "kg_ref": []},
        {"atom": "A-4", "statement": "Ошибка репликации растёт с темпом.", "kind": "claim", "domain": "d",
         "requires": [], "contradicts": [], "tags": ["numless"], "formula": None, "symbols": {},
         "conditions": ["c4"], "mechanism": "m4", "works": [{"doi": "10.4", "locator": "L-4"}],
         "confidence": "low", "locator_status": "verified", "kg_ref": []},
        # A: положительный случай — общий тег, числа, формулы, ребра нет
        {"atom": "A-5", "statement": "Деградация субстрата насыщаема: Km = 12 мкМ, Vmax = 3.4 нМ/с.",
         "kind": "measurement", "domain": "bio.information_error", "requires": [], "contradicts": [],
         "tags": ["shared2"], "formula": "v = Vmax * S / (Km + S)",
         "symbols": {"Km": "M", "Vmax": "M/s"}, "conditions": ["клетки линии L"], "mechanism": "m5",
         "works": [{"doi": "10.5", "locator": "L-5"}], "confidence": "high",
         "locator_status": "verified", "kg_ref": []},
        {"atom": "A-6", "statement": "Поток кислорода к ткани задан Da = 0.7 при Vmax = 1.1, Km = 0.05.",
         "kind": "measurement", "domain": "bio.membrane", "requires": [], "contradicts": [],
         "tags": ["shared2"], "formula": "Da = rho * Vmax * h / (D * C)",
         "symbols": {"Km": "M", "Vmax": "M/s", "Da": "1"}, "conditions": ["срез ткани"],
         "mechanism": "m6", "works": [{"doi": "10.6", "locator": "L-6"}], "confidence": "high",
         "locator_status": "verified", "kg_ref": []},
        # A: та же область -> НЕ скрытая связь (это одна линия), проверка фильтра
        {"atom": "A-7", "statement": "Деградация второго субстрата: Km = 9, Vmax = 2.0.", "kind": "measurement",
         "domain": "bio.information_error", "requires": [], "contradicts": [], "tags": ["shared2"],
         "formula": "v = Vmax * S / (Km + S)", "symbols": {"Km": "M", "Vmax": "M/s"},
         "conditions": ["клетки линии M"], "mechanism": "m7",
         "works": [{"doi": "10.7", "locator": "L-7"}], "confidence": "high",
         "locator_status": "verified", "kg_ref": []},
        # B: противоречие с режимами и числами -> кандидат
        {"atom": "B-1", "statement": "В CHO-K1 при 4 Гр/ч эффект исчезает.", "kind": "measurement", "domain": "d",
         "requires": [], "contradicts": [], "tags": [], "formula": None, "symbols": {},
         "conditions": ["CHO-K1", "низкая мощность дозы"], "mechanism": "порог", "works": [],
         "confidence": "medium", "locator_status": "verified", "kg_ref": []},
        {"atom": "B-2", "statement": "В фибробластах при 4 Гр/ч эффект виден.", "kind": "measurement", "domain": "d",
         "requires": [], "contradicts": [], "tags": [], "formula": None, "symbols": {},
         "conditions": ["фибробласты", "высокая мощность дозы"], "mechanism": "порог", "works": [],
         "confidence": "medium", "locator_status": "verified", "kg_ref": []},
        # B: противоречие без условий -> отбрасывание
        {"atom": "B-3", "statement": "Ремонт улучшает состояние.", "kind": "claim", "domain": "d",
         "requires": [], "contradicts": [], "tags": [], "formula": None, "symbols": {},
         "conditions": [], "mechanism": "", "works": [], "confidence": "low",
         "locator_status": "verified", "kg_ref": []},
        {"atom": "B-4", "statement": "Ремонт ухудшает состояние.", "kind": "claim", "domain": "d",
         "requires": [], "contradicts": [], "tags": [], "formula": None, "symbols": {},
         "conditions": [], "mechanism": "", "works": [], "confidence": "low",
         "locator_status": "verified", "kg_ref": []},
    ]
    map_edges = [
        {"from": "A-1", "to": "A-2", "type": "supports", "note": ""},          # ребро есть -> A не должен появиться
        {"from": "B-1", "to": "B-2", "type": "contradicts", "note": "противоположные знаки при 4 Гр/ч"},
        {"from": "B-3", "to": "B-4", "type": "contradicts", "note": "нет режима"},
    ]
    nodes = [
        # фронт, полный узел: входящее ребро живёт ТОЛЬКО в graph.json (см. ниже), выход — к C-5
        {"id": "C-1", "kind": "claim", "text": "Тень цена ноль при неконкурентном ограничении.", "epistemic": "established",
         "evidence": [{"kind": "result", "ref": "FINDING-1"}], "relations": [],
         "lines": ["granica"], "data": {"lit_ref": ["A-1"]}},
        # фронт, разрыв посередине: входы из C-1 (graph.json) и C-4, выхода нет -> E
        {"id": "C-2", "kind": "claim", "text": "Ширина полосы равна 0.25 доли дохода.", "epistemic": "bounded",
         "evidence": [], "relations": [], "lines": ["vybor"], "data": {}},
        # фронт, разрыв на конце: вход есть (C-1), выхода нет; вход идёт от узла с выходом,
        # поэтому C-1 остаётся полным (in 0? нет: C-1 получает вход от C-5)
        {"id": "C-3", "kind": "claim", "text": "Полоса закрывается при доходе 1.5 от минимума.", "epistemic": "established",
         "evidence": [{"kind": "result", "ref": "FINDING-2"}], "relations": [{"type": "supports", "target": "C-6"}],
         "lines": ["vybor"], "data": {}},
        # вне фронта (нет линии, нет D-Qn): принимает вход от C-3, чтобы у C-3 был выход
        {"id": "C-6", "kind": "evidence", "text": "Свидетельство 1.5 от минимума.", "epistemic": "established",
         "evidence": [], "relations": [], "lines": [], "data": {}},
        # фронт, полный узел: вход из C-2, выход к C-5
        {"id": "C-4", "kind": "formula", "text": "Граница выживания при доходе 2.0.", "epistemic": "established",
         "evidence": [], "relations": [], "lines": ["vybor"], "data": {}},
        # фронт, ПОСЛЕДНИЙ узел цепочки: вход из C-4, выхода нет -> разрыв направления E
        {"id": "C-5", "kind": "formula", "text": "Цена удержания 1.0 при доходе 2.0.", "epistemic": "established",
         "evidence": [], "relations": [], "lines": ["vybor"], "data": {}},
        # неиспользованная опора -> C
        {"id": "N-orphan", "kind": "claim", "text": "Груз 30% снижает активность протеасомы.", "epistemic": "hypothesis",
         "evidence": [], "relations": [], "lines": [], "data": {}},
        {"id": "N-orphan2", "kind": "formula", "text": "Стоимость поддержания растёт.", "epistemic": "hypothesis",
         "evidence": [], "relations": [], "lines": [], "data": {}},
        # ссылается на открытый вопрос -> D; и на закрытый -> отбрасывание
        {"id": "F-9", "kind": "formula", "text": "Порог при Q-021 неизвестен.", "epistemic": "hypothesis",
         "evidence": [], "relations": [], "lines": [], "data": {}},
        {"id": "F-10", "kind": "formula", "text": "Закрытый вопрос Q-001 больше не блокирует.", "epistemic": "hypothesis",
         "evidence": [], "relations": [], "lines": [], "data": {}},
    ]
    w("literature/map/atoms.jsonl", "\n".join(json.dumps(a, ensure_ascii=False) for a in atoms))
    w("literature/map/edges.jsonl", "\n".join(json.dumps(e, ensure_ascii=False) for e in map_edges))
    w("kg/nodes.jsonl", "\n".join(json.dumps(n, ensure_ascii=False) for n in nodes))
    w("kg/claims.jsonl", json.dumps(nodes[0], ensure_ascii=False))
    # Ребра синтетики: C-6 (вне фронта) -> C-1 -> C-2 -> C-4 -> C-5 и C-1 -> C-3 -> C-6.
    # Единственный разрыв: у C-5 вход есть, выхода нет (терминальный узел фронта).
    graph_edges = [
        {"from": "C-6", "to": "C-1", "type": "supports"},
        {"from": "C-1", "to": "C-2", "type": "supports"},
        {"from": "C-1", "to": "C-3", "type": "supports"},
        {"from": "C-2", "to": "C-4", "type": "measures"},
        {"from": "C-4", "to": "C-5", "type": "measures"},
    ]
    w("kg/graph.json", json.dumps({"nodes": nodes, "edges": graph_edges}, ensure_ascii=False))
    w("docs/DESIGN-QUEUE.md", "## D-Q4 — тестовый дизайн\n\nссылка на C-2\n")
    w("docs/QUESTIONS.md",
      "# QUESTIONS\n\n## Открытые\n\n### Q-021 · исследователь · 2026-11-20\n\n"
      "**Вопрос.** Существует ли порог 0.5 для способности?\n\n**Статус:** открыт.\n\n---\n\n"
      "### Q-001 · владелец · 2026-11-15\n\n**Вопрос.** Отправлять ли бриф?\n\n**Статус:** отвечен 2026-11-19.\n")
    w("docs/REDTEAM-STITCH-VERDICTS.json", json.dumps({"A-1|N-orphan": "S"}))
    w("docs/STITCH-OVERRIDES.json", "{}")
    # strict_front импортируется по пути tools/; в синтетике кладём настоящий файл
    src = pathlib.Path(__file__).resolve().parent / "strict_front.py"
    if src.exists():
        w("tools/strict_front.py", src.read_text(encoding="utf-8"))


def selftest() -> int:
    """Синтетика: каждое правило проверено на управляемом случае. -> rc."""
    import tempfile
    fails = []

    def check(name: str, cond: bool) -> None:
        if not cond:
            fails.append(name)

    with tempfile.TemporaryDirectory() as tmp:
        repo = pathlib.Path(tmp)
        _synth(repo)
        doc = mine(repo)
        errs = validate_candidates(doc, repo)
        check("схема без ошибок: " + "; ".join(errs[:3]), not errs)
        dirs = {c["direction"] for c in doc["candidates"]}
        check(f"найдены все пять направлений (есть {sorted(dirs)})", dirs == set("ABCDE"))
        # A: общая величина Km/Vmax в разных областях -> кандидат; та же область -> нет
        a_ok = [c for c in doc["candidates"] if c["direction"] == "A" and c["refs"]["atoms"] == ["A-5", "A-6"]]
        check("A находит пару с общими величинами в разных областях", len(a_ok) == 1)
        a_pairs = [c["refs"]["atoms"] for c in doc["candidates"] if c["direction"] == "A"]
        # A-5 и A-7 в одной области (bio.information_error) — связью не считаются
        check("A не связывает атомы одной области", ["A-5", "A-7"] not in a_pairs)
        check("A отбрасывает пару одной области",
              any(d["direction"] == "A" and "одна область" in d["reason"] for d in doc["dropped"]))
        # A-1/A-2 делят только тег, величин нет — отброшены как «одна величина»
        check("A отбрасывает общий тег без общих величин",
              any(d["direction"] == "A" and "одна величина" in d["reason"] for d in doc["dropped"]))
        # B: режимы
        check("B нашёл противоречие с режимом",
              any(c["refs"]["atoms"] == ["B-1", "B-2"] for c in doc["candidates"] if c["direction"] == "B"))
        check("B отбрасывает противоречие без режима",
              any(d["direction"] == "B" and "режима" in d["reason"] for d in doc["dropped"]))
        # C: опора
        check("C нашёл сильную опору на изолированный узел",
              any(c["refs"].get("node") in ("N-orphan", "N-orphan2") for c in doc["candidates"] if c["direction"] == "C"))
        # D: открытый вопрос
        check("D нашёл открытый Q-021",
              any(c["refs"].get("question") == "Q-021" for c in doc["candidates"] if c["direction"] == "D"))
        check("D отбрасывает закрытый Q-001",
              any(d["direction"] == "D" and d["refs"].get("question") == "Q-001" for d in doc["dropped"]))
        # E: разрыв фронта — C-5 (вход C-4, выхода нет) и C-2 после удаления исходов:
        # C-1 и C-4 полные, их E трогать не должен
        e_nodes = [c["refs"].get("node") for c in doc["candidates"] if c["direction"] == "E"]
        check(f"E находит разрыв и не трогает полные узлы (есть {e_nodes})",
              e_nodes == ["C-5"] and "C-1" not in e_nodes and "C-4" not in e_nodes)
        # Главное правило: кандидат без предсказания не проходит
        bad = make_candidate("M-X-000", "A", title="t", spec={"mode": "experiment"}, prediction="",
                             refs={}, why="", source_kind="atom")
        check("кандидат с пустым предсказанием = None", bad is None)
        bad2 = make_candidate("M-X-001", "A", title="t", spec={"mode": "experiment"},
                              prediction="нужно больше данных", refs={}, why="", source_kind="atom")
        check("пустое обещание = None", bad2 is None)
        ok = make_candidate("M-X-002", "A", title="t", spec={"mode": "experiment"},
                            prediction="величина 0.5 не воспроизводится при грузе 30%", refs={}, why="", source_kind="atom")
        check("настоящее предсказание проходит", ok is not None)
        # детерминированность: два прогона совпадают
        doc2 = mine(repo)
        check("детерминированность", fingerprint(doc) == fingerprint(doc2))
        # md рендерится и содержит числа
        md = render_md(doc)
        check("md содержит итог", "кандидатов с `discriminating_prediction`" in md)
        # валидатор ловит кандидата без controls
        broken = {"candidates": [dict(ok, id="M-X-9", spec={"mode": "experiment", "hypothesis": "h",
                                                            "falsification": ok["discriminating_prediction"]})],
                  "totals": {"candidates": 1}, "dropped": []}
        check("валидатор ловит отсутствие controls", any("controls" in e for e in validate_candidates(broken)))
    for f in fails:
        print(f"SELFTEST FAIL: {f}")
    print(f"KG-MINING SELFTEST: {'OK' if not fails else str(len(fails)) + ' FAIL'} (5 направлений, {7 + 6} проверок)")
    return 0 if not fails else 1


# --- 14. CLI -------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="T-P2-4: майнинг накопленного KG — пять направлений")
    ap.add_argument("--repo", default=str(pathlib.Path(__file__).resolve().parents[1]))
    ap.add_argument("--json-path", default=None, help="по умолчанию docs/KG-MINING-CANDIDATES.json")
    ap.add_argument("--md-path", default=None, help="по умолчанию docs/KG-MINING-CANDIDATES.md")
    ap.add_argument("--check", action="store_true", help="только проверить форму существующего JSON")
    ap.add_argument("--selftest", action="store_true", help="синтетическая проверка без дерева")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    repo = pathlib.Path(a.repo).resolve()
    json_path = pathlib.Path(a.json_path) if a.json_path else repo / "docs/KG-MINING-CANDIDATES.json"
    md_path = pathlib.Path(a.md_path) if a.md_path else repo / "docs/KG-MINING-CANDIDATES.md"
    if a.check:
        doc = json.loads(json_path.read_text(encoding="utf-8"))
        errs = validate_candidates(doc, repo)
        for e in errs:
            print("FAIL:", e)
        print(f"{'OK' if not errs else 'FAIL'}: {len(doc['candidates'])} кандидатов, {len(errs)} ошибок")
        return 0 if not errs else 1
    doc = mine(repo)
    errs = validate_candidates(doc, repo)
    doc["fingerprint_sha256"] = fingerprint(doc)
    write_outputs(doc, json_path, md_path)
    if errs:
        # Не пишем «с задачей всё хорошо», если форма нарушена: файл уже есть, но rc≠0.
        for e in errs:
            print("FAIL:", e)
        return 1
    if not a.quiet:
        t = doc["totals"]
        print(f"{json_path}")
        print(f"{md_path}")
        print(f"кандидатов: {t['candidates']} · отброшено: {t['dropped']} "
              f"(без предсказания: {t['dropped_for_no_prediction']}) · fingerprint {doc['fingerprint_sha256'][:12]}")
        for k in "ABCDE":
            d = doc["directions"][k]
            print(f"  {k} {d['title']}: кандидатов {d['candidates']}, отброшено {d['dropped']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
