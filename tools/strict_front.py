#!/usr/bin/env python3
"""Метрика M-03 «строгая опора на узлах активного фронта» — часть `tools/lab_metrics.py`.

ЗАЧЕМ ВЫНЕСЕНО. T-P1-4 требует число, которое аудит повторил («12%, цель 30%»), но
сам же аудит в `docs/audit/2026-12-01-VALIDATION.md` (C-15) признал: «метрика без
генератора, определения не нашёл». Значит задача правки — не «посчитать 12%», а
объявить определение в коде так, чтобы его нельзя было подкрутить в отчёте.

ЧТО ЗДЕСЬ ЗАФИКСИРОВАНО (и почему именно так, см. комментарии по месту):
  * строгая опора = пара «атом ↔ узел» с вердиктом `S` (величина совпадает),
    вердикты берутся из тех же файлов, что `tools/stitch_audit.py` — не пересчитываются;
  * активный фронт = утверждения (claim/formula/gap/correspondence) линии карты слона
    из `FRONT_LINES`, плюс узлы, явно привязанные к живому дизайну `D-Qn`,
    минус `refuted` и минус узлы без рёбер.

Все функции принимают `repo` первым аргументом (даже если `lab_metrics.py` знает
путь сам): так метрику можно посчитать на снапшоте и проверить тестом без правки
канона.
"""
from __future__ import annotations

import collections
import json
import pathlib
import re

# --- Определение активного фронта -------------------------------------------
# ПОЧЕМУ ЭТИ ЛИНИИ. Аудит (§8.2) перечисляет пять направлений майнинга: скрытые
# количественные связи (стоимость поддержания, повреждение, ремонт, бюджет — всё это
# карта слона часть 1 «Граница» и часть 8 «Выбор»), пределы модели (часть 7 «Порог и
# критичность»), новые критерии жизни — сходятся в те же части. Часть 6 «Смерть»
# добавлена потому, что §6.2 называет антигейминг именно для неё (μ(q), плато
# смертности, M-02/M-03 в одной связке). Часть 9 «Прошлое» (D-Q4) — тоже магистраль,
# поэтому D-Q4…D-Q12 добавляются отдельным, НЕзависимым признаком: если steward
# уберёт ссылку на узел из раздела D-Qn, множества не совпадут, и это видно.
# Знаменатель — решение этой правки, а не цитата: «12%» из аудита невоспроизводимо
# (нет генератора), поэтому агентство (часть 10) исключено — оно по карте не измерено.
FRONT_LINES = ("granica", "smert", "porog", "vybor")
FRONT_WHY = ("карта слона ч.1/6/7/8 + §8.2 А/Г; D-Q-привязка — отдельным признаком; "
             "«12%» аудита не имело генератора (VALIDATION C-15)")
# D-Q1 закрыт как дубликат FINDING-313 (`docs/DESIGN-QUEUE.md`, строка СТАТУС):
# его (нет) узлы не делают узел фронтом. Живые дизайны читаются из текста, а не
# переписываются списком — иначе список отстанет от очереди дизайнов.
DEAD_DESIGN = {"D-Q1"}
STATED_KINDS = ("claim", "formula", "gap", "correspondence")


def strict_verdicts(repo: pathlib.Path) -> tuple[dict, dict]:
    """-> ({node_id: 'S'|'Ch'|'N'}, {node_id: [вердикты]}).

    ПОЧЕМУ не пересчитываем по тексту: «величина совпадает» — суждение Red Team
    (`docs/REDTEAM-STITCH-VERDICTS.json`) плюс ручной арбитраж (`docs/STITCH-OVERRIDES.json`).
    Второй процедуры подсчёта быть не должно: две процедуры = две правды = дрейф (X-07).
    Итоговый вердикт узла — лучший из его пар, ровно как в `tools/stitch_audit.py`
    (`S` > `Ch` > `N`), чтобы числа сходились с уже опубликованным `STITCH-AUDIT.md`.
    """
    verdicts = json.loads((repo / "docs/REDTEAM-STITCH-VERDICTS.json").read_text(encoding="utf-8"))
    ov = repo / "docs/STITCH-OVERRIDES.json"
    if ov.exists():
        for key, o in json.loads(ov.read_text(encoding="utf-8")).items():
            # Арбитраж по паре, которую Red Team не смотрел: без него пары «не задан»
            # невидимы метрике, и рост покрытия нельзя отличить от роста незаметности.
            if o.get("verdict"):
                verdicts[key] = o["verdict"]
    by_node: dict[str, list[str]] = collections.defaultdict(list)
    for key, v in verdicts.items():
        if "|" in key:                      # ключ пары «атом|узел», служебное пропускаем
            by_node[key.split("|", 1)[1]].append(v)
    best = {n: ("S" if "S" in vs else ("Ch" if "Ch" in vs else "N")) for n, vs in by_node.items()}
    return best, {k: list(v) for k, v in by_node.items()}


#: Кэш скомпилированных паттернов границы слова: `nid` -> compiled regex.
#: ПОЧЕМУ кэш, а не повторный `re.search(f"(?<!...)" + ...)`: старая версия
#: компилировала регулярку НА КАЖДУЮ пару (узел × секция) — 1212 узлов × 12
#: живых D-Q = 14 544 компиляции, 15.0 с из 18.6 с под cProfile. Паттерн зависит
#: только от `nid` и не меняется ни внутри секции, ни между секциями.
_BOUNDARY_CACHE: dict[str, re.Pattern] = {}


def _boundary_hit(nid: str, blob: str) -> bool:
    """Встречается ли `nid` в `blob` как отдельный токен.

    Границы слова обязательны: без них `C-005` ловится внутри `C-0055`.
    Паттерн кешируется по `nid` — компиляции O(узлы), а не O(узлы × секции).
    """
    pat = _BOUNDARY_CACHE.get(nid)
    if pat is None:
        pat = re.compile(r"(?<![\w-])" + re.escape(nid) + r"(?![\w-])")
        _BOUNDARY_CACHE[nid] = pat
    return pat.search(blob) is not None


def design_bindings(repo: pathlib.Path) -> tuple[list[str], dict]:
    """-> (живые D-Qn, {node_id: [D-Qn]}).

    ПОЧЕМУ текст, а не JSON: очередь дизайнов — проза (`docs/DESIGN-QUEUE.md`, снапшот
    мастер-копии). Свой второй списки-источник стал бы ещё одним производным файлом
    без генератора. Признак привязки: ID узла встречается в разделе «## … D-Qn» —
    границы слова обязательны, иначе `C-005` ловится внутри `C-0055`.
    """
    nodes_path = repo / "kg/nodes.jsonl"
    path = repo / "docs/DESIGN-QUEUE.md"
    if not (nodes_path.exists() and path.exists()):
        return [], {}
    node_ids = [json.loads(l)["id"] for l in nodes_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    sections, cur = [], None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            cur = [line, []]
            sections.append(cur)
        elif cur is not None:
            cur[1].append(line)
    live: list[str] = []
    by_node: dict[str, list[str]] = collections.defaultdict(list)
    for head, body in sections:
        found = re.findall(r"D-Q\d+", head)
        if not found:
            continue
        dqn = found[0]
        if dqn in DEAD_DESIGN:              # закрытый дизайн не «активирует» узлы
            continue
        if dqn not in live:
            live.append(dqn)
        blob = "\n".join([head, *body])
        for nid in node_ids:
            # ВАЖНО: by_node — defaultdict, и `by_node[nid]` СОЗДАЁТ пустой
            # ключ. Проверяем через .get(), иначе у каждого узла в каждой секции
            # появится пустая привязка, и `set(by_design)` в active_front
            # посчитает узел фронтовым без единого дизайна (это ловил
            # test_live_design_activates_node_and_closed_design_does_not).
            if dqn not in by_node.get(nid, ()) and _boundary_hit(nid, blob):
                by_node[nid].append(dqn)
    return live, dict(by_node)


def active_front(repo: pathlib.Path, graph: dict) -> tuple[set, dict]:
    """-> (узлы фронта, диагностика).

    Узел фронта = (утверждение с линией из FRONT_LINES) ∪ (узел живого D-Qn)
                  − refuted − узел без рёбер.
    ПОЧЕМУ без рёбер вычитаем: изолированный узел не участвует ни в одном пути
    reachability (§6.2 M-03), значит работа над ним не растит цель. Это не «новый
    критерий», а то же определение, которым `tools/kg_reach.py` уже называет узел
    недостижимым.
    """
    nodes = {n["id"]: n for n in graph["nodes"]}
    degree = collections.Counter()
    for e in graph.get("edges", []):
        degree[e.get("from")] += 1
        degree[e.get("to")] += 1
    live, by_design = design_bindings(repo)
    by_line = {nid for nid, n in nodes.items()
               if n.get("kind") in STATED_KINDS and set(n.get("lines") or []) & set(FRONT_LINES)}
    by_dqn = set(by_design)
    refuted = {nid for nid in nodes if nodes[nid].get("epistemic") == "refuted"}
    orphan = {nid for nid in nodes if degree.get(nid, 0) == 0}
    front = (by_line | by_dqn) - refuted - orphan
    return front, {
        "lines": list(FRONT_LINES),
        "why": FRONT_WHY,
        "live_designs": live,
        "by_line": len(by_line),
        "by_dqn": sorted(by_dqn),
        "dqn_only": sorted(by_dqn - by_line),   # добавка от второй привязки — видна отдельно
        "refuted_dropped": sorted((by_line | by_dqn) & refuted),
        "orphan_dropped": sorted(((by_line | by_dqn) & orphan) - refuted),
        "designs_of": {k: v for k, v in sorted(by_design.items()) if k in front},
    }


def strict_front(repo: pathlib.Path, graph: dict | None = None) -> dict:
    """Главное число T-P1-4: сколько узлов фронта имеют строгую литературную опору.

    Знаменатель — узлы фронта, чей статус вообще задаётся литературой: узлы с
    `data.lit_ref`. ПОЧЕМУ так: у узла без ссылки на литературу вопрос «совпадает ли
    величина» не имеет смысла — его не с чем сравнивать, и вписывать его в
    знаменатель значит занижать долю структурой, а не опорой (обратная ошибка тоже
    запрещена — поэтому число «без lit_ref» печатается рядом, не прячется).
    """
    if graph is None:
        graph = json.loads((repo / "kg/graph.json").read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in graph["nodes"]}
    best, _ = strict_verdicts(repo)
    front, diag = active_front(repo, graph)
    with_lit = sorted(nid for nid in front if (nodes[nid].get("data") or {}).get("lit_ref"))
    strict = [nid for nid in with_lit if best.get(nid) == "S"]
    partial = [nid for nid in with_lit if best.get(nid) == "Ch"]
    none = [nid for nid in with_lit if nid not in best]
    n, total = len(strict), len(with_lit)
    pct = 100.0 * n / total if total else 0.0
    target = 30.0
    # Сколько узлов ещё нужно, чтобы было ровно ≥30%: ceil(total*0.30) — число, которое
    # steward обязан уменьшать, а не обсуждать.
    need = max(0, -(-total * 30 // 100) - n)
    return {
        "front_total": total,
        "front_all": len(front),
        "front_without_lit": sorted(front - set(with_lit)),
        "strict": n,
        "partial": len(partial),
        "no_pair": len(none),
        "pct": pct,
        "target_pct": target,
        "need": need,
        "status": "цель" if pct >= target else "отставание",
        "ids_strict": strict,
        "ids_partial": partial,
        "ids_no_pair": none,
        # Базовая точка §6.2 (все узлы, не фронт) — чтобы не путать её с числом фронта.
        "baseline_all_nodes": {"s_nodes": 37, "stated": 158,
                              "source": "docs/STITCH-AUDIT.md §Покрытие в двух счётах (25.11.2026)"},
        "note": "«12%» аудита генератора не имело (VALIDATION C-15); число считается только здесь",
        "diag": diag,
    }


def render_front(m: dict) -> list[str]:
    """Секция для `docs/agent/METRICS.md`: одно число, знаменатель и что мешает."""
    f = m["strict_front"]
    d = f["diag"]
    L = [
        "## Строгая опора на активном фронте (T-P1-4, M-03)",
        "",
        f"**{f['strict']} из {f['front_total']} = {f['pct']:.1f}%** · цель **{f['target_pct']:.0f}%** · "
        f"статус: **{f['status']}** · не хватает **{f['need']}** узлов",
        "",
        "| что | значение |",
        "|---|---|",
        f"| узлы фронта всего | {f['front_all']} |",
        f"| из них с `data.lit_ref` (знаменатель) | {f['front_total']} |",
        f"| без `lit_ref` (вне счёта: сравнивать не с чем) | {len(f['front_without_lit'])} |",
        f"| `S` — величина совпадает | **{f['strict']}** |",
        f"| `Ch` — совпадает частично | {f['partial']} |",
        f"| без пары вообще | {f['no_pair']} |",
        "",
        f"- определение фронта: линии `{', '.join(d['lines'])}` "
        f"({d['by_line']} узлов) + узлы живых дизайнов `{', '.join(d['live_designs'])}` "
        f"({len(d['by_dqn'])}), вычтено: `refuted` {len(d['refuted_dropped'])}, "
        f"без рёбер {len(d['orphan_dropped'])};",
        f"- почему такие границы: {d['why']};",
        f"- добавка от D-Q-привязки сверх линий: "
        f"{', '.join(f'`{x}`' for x in d['dqn_only']) or 'нет'} — именно сюда steward публикует "
        f"`verify_value`/`resolve_gap` первым;",
        f"- базовая точка §6.2 по всем узлам (не фронт): `S`-узлов "
        f"{f['baseline_all_nodes']['s_nodes']} из {f['baseline_all_nodes']['stated']} "
        f"(`{f['baseline_all_nodes']['source']}`);",
        f"- **{f['note']}** — число воспроизводится `python3 tools/lab_metrics.py`.",
        "",
    ]
    if f["ids_no_pair"]:
        L += [f"Без пары (`no_pair`), в порядке приоритета для доски ready: "
              + ", ".join(f"`{x}`" for x in f["ids_no_pair"]), ""]
    if f["ids_partial"]:
        L += ["Частичная (`Ch`) — `verify_value` может превратить её в `S`: "
              + ", ".join(f"`{x}`" for x in f["ids_partial"]), ""]
    return L
