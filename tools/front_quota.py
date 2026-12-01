#!/usr/bin/env python3
"""Квота ready-доски по T-P1-4: чем публиковать knowledge-задачи.

Аудит (§8.3, T-P1-4): «`verify_value` / `resolve_gap` на узлах активного фронта
важнее `expand_source`». До правки `expand_source` шёл впереди — потому что режим
задачи выбирался по инерции шаблона, а не по вкладу в `M-03`. Здесь правило
делается считаемым: функция берёт узлы фронта из `tools/strict_front.py` и отдаёт
упорядоченный список задач под публикацию.

ПОЧЕМУ отдельная функция, а не примечание в MAIN.md: протокол пополнения доски
(`lab/MAIN.md` §11) исполняет main руками; правило, которое нельзя посчитать, не
исполняется (за день три раза: `inbox.py`, `policy_check`, `map_findings` —
написаны и не подключены, `docs/TOOLS-REGISTRY.md`). Квота должна выдавать
конкретные ID.
"""
from __future__ import annotations

import pathlib

import strict_front

# Порядок режимов = порядок приоритета. ПОЧЕМУ именно так:
#  1. verify_value на узле фронта — единственный режим, который может превратить
#     `Ch`/`no_pair` в `S` и сдвинуть M-03 вверх при неизменном знаменателе;
#  2. resolve_gap на узле фронта — закрытие `gap` возвращает узел в счёт утверждений
#     с опорой (тот же знаменатель, но узел перестаёт быть разрывом);
#  3. propose_edge на узле фронта — добавляет парам узлы, но не доказывает величину:
#     новая пара родится без вердикта, то есть в числитель не идёт до verify;
#  4. expand_source — растёт только знаменатель, доля при равных условиях ПАДАЕТ
#     (§6.2 «математика бедствия»); допустим только на узле фронта без пары;
#  5. expand_source вне фронта — запрещён квотой, пока M-03 < цели.
QUOTA_ORDER = ("verify_value", "resolve_gap", "propose_edge", "expand_source")


def ready_quota(repo: pathlib.Path, limit: int = 5) -> dict:
    """-> {'now': [...], 'blocked': [...], 'rule': ..., 'front': <метрика>}.

    `now` — что публиковать в первую очередь (по узлам с наименьшим вкладом в M-03);
    `blocked` — что квота не пропускает и почему.
    """
    metric = strict_front.strict_front(repo)
    # Частичная опора идёт первой: verify_value переводит Ch -> S, знаменатель тот же,
    # значит КАЖДЫЙ такой узел — прямой плюс 1/19 в метрике.
    tasks: list[dict] = []
    for nid in metric["ids_partial"]:
        tasks.append({"node": nid, "mode": "verify_value",
                      "why": "вердикт `Ch`: проверить, что литература меряет ту же величину — единственный путь к `S`"})
    for nid in metric["ids_no_pair"]:
        tasks.append({"node": nid, "mode": "verify_value",
                      "why": "пары нет вообще: `expand_source` в чужом месте не даёт плюса, пара здесь даёт шанс на `S`"})
    # `propose_edge` сюда сознательно НЕ ставим: новая пара рождается без вердикта и
    # до `verify_value` в числитель не идёт, а знаменатель может вырасти (D-07:
    # механические рёбра не несут эпистемического веса). Узлы фронта без `lit_ref`
    # тоже не задачи: у них нет величины, с которой сравнивать «совпадает/нет».
    blocked = [{"mode": "expand_source",
                "why": ("узел вне активного фронта: при M-03 < цели каждый новый источник "
                        "растит знаменатель, а не числитель (§6.2, математика бедствия)")}]
    return {
        "rule": ("verify_value / resolve_gap на узлах активного фронта приоритетнее expand_source; "
                 "expand_source вне фронта не публикуется, пока строгая опора фронта < 30%"),
        "order": list(QUOTA_ORDER),
        "strict_pct": round(metric["pct"], 1),
        "target_pct": metric["target_pct"],
        "status": metric["status"],
        "now": tasks[:limit],
        "rest": max(0, len(tasks) - limit),
        "expand_outside_front_allowed": metric["pct"] >= metric["target_pct"],
        "front_without_lit": metric["front_without_lit"],
        "blocked": blocked,
        "partial_ids": metric["ids_partial"],
        "no_pair_ids": metric["ids_no_pair"],
    }


def render_quota(q: dict) -> list[str]:
    L = [
        "## Квота ready-доски по T-P1-4 (что публиковать первым)",
        "",
        f"Правило: **{q['rule']}**",
        "",
        f"Строгая опора фронта сейчас **{q['strict_pct']:.1f}%** против цели **{q['target_pct']:.0f}%** — "
        f"статус **{q['status']}**; `expand_source` вне фронта: "
        f"**{'разрешён' if q['expand_outside_front_allowed'] else 'запрещён квотой'}**.",
        "",
        "| приоритет | режим | узел | почему |",
        "|---|---|---|---|",
    ]
    for i, t in enumerate(q["now"], 1):
        L.append(f"| {i} | `{t['mode']}` | `{t['node']}` | {t['why']} |")
    if not q["now"]:
        L.append("| — | — | — | заготовок нет: фронт отвечен, публикуй следующую линию |")
    L += ["", f"Остаток заготовок сверх показанных: **{q['rest']}**.", ""]
    return L
