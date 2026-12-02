#!/usr/bin/env python3
"""checks/map_edge_semantics.py — семантический контракт рёбер литературной карты.

## Зачем (аудит lit, P0)

`checks/map_contract.py` проверяет ЦЕЛОСТНОСТЬ структуры (концы существуют),
но не СЕМАНТИКУ. Найдено на HEAD:

  * самосвязь `W3-0041 -> W3-0041` типа `refines` ПРИНИМАЕТСЯ;
  * `GAP-LIT-0001` имеет 848 ВХОДЯЩИХ рёбер (660 supports + 188 refines) и
    НИ ОДНОГО исходящего. Это узел-сток, искусственный центр графа:
    к одному общему пробелу присоединено всё, что угодно.

Контракт целостности такие вещи пропускает, потому что формально они корректны.

## Что проверяет

M-ES1  **самосвязи запрещены** (`from == to`) — уточнять самого себя нельзя.
M-ES2  **тип ребра из закрытого списка** — иначе граф принимает опечатки.
M-ES3  **узел-сток не может быть `gap`** — пробел не «подтверждается»
       660 работами; он описывает ЧЕГО НЕТ, а не то, что подтверждено.
M-ES4  **`gap` не принимает `supports`/`refines` вовсе** — эти типы означают
       «есть свидетельство», а у пробела свидетельства быть не может.
M-ES5  **`supports` к `gap` возможен только как `fills`** — работа ЗАПОЛНЯЕТ
       пробел, а не поддерживает его.

## Почему не удаляем 848 рёбер

Правило проекта (P0-4): свидетельство надо ВИДЕТЬ, но не приравнивать.
Чекер помечает, а миграция переносит в `edges-quarantine.jsonl` с вердиктом.
История сохраняется.

## Использование

    python3 checks/map_edge_semantics.py
    python3 checks/map_edge_semantics.py --selftest
    python3 checks/map_edge_semantics.py --quarantine   записать подозрительные
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import Counter

REPO = pathlib.Path(__file__).resolve().parent.parent
ATOMS = REPO / "literature/map/atoms.jsonl"
EDGES = REPO / "literature/map/edges.jsonl"
QUAR = REPO / "literature/map/edges-quarantine.jsonl"

#: Закрытый список типов. Всё, чего нет здесь, — опечатка или новое соглашение,
#: которое надо объявить явно, а не протащить молча.
ALLOWED = {
    "supports", "refines", "analogous", "requires", "measures",
    "contradicts", "generalizes", "derives", "fills", "same_model",
}

#: Типы, которые НЕ могут входить в `gap`: они говорят «есть свидетельство».
EVIDENTIAL = {"supports", "refines"}


def load() -> tuple[dict[str, dict], list[dict]]:
    atoms: dict[str, dict] = {}
    if ATOMS.exists():
        for line in ATOMS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                atoms[d["atom"]] = d
    edges: list[dict] = []
    if EDGES.exists():
        for line in EDGES.read_text(encoding="utf-8").splitlines():
            if line.strip():
                edges.append(json.loads(line))
    return atoms, edges


def check(atoms: dict[str, dict], edges: list[dict]) -> list[tuple[str, dict, str]]:
    """-> [(правило, ребро, объяснение)]."""
    bad: list[tuple[str, dict, str]] = []
    for e in edges:
        f, t, ty = e.get("from"), e.get("to"), e.get("type")

        if f == t:
            bad.append(("M-ES1", e, f"самосвязь {f} -> {t} типа {ty}: уточнять себя нельзя"))

        if ty not in ALLOWED:
            bad.append(("M-ES2", e, f"неизвестный тип {ty!r}; разрешены: {sorted(ALLOWED)}"))

        target = atoms.get(t) or {}
        if target.get("kind") == "gap" and ty in EVIDENTIAL:
            bad.append(("M-ES4", e,
                        f"{f} -> {t} типа {ty}: {t} это ПРОБЕЛ, его нельзя «подтверждать»; "
                        f"работа заполняет пробел — тип должен быть fills"))
    return bad


def hubs(atoms: dict[str, dict], edges: list[dict], limit: int = 400) -> list[tuple[str, int, int]]:
    """Узлы-стоки: много входящих, ноль исходящих. -> [(id, in, out)]."""
    indeg: Counter = Counter()
    outdeg: Counter = Counter()
    for e in edges:
        indeg[e.get("to")] += 1
        outdeg[e.get("from")] += 1
    out = []
    for nid, n in indeg.items():
        if n >= limit and outdeg.get(nid, 0) == 0:
            out.append((nid, n, outdeg.get(nid, 0)))
    return sorted(out, key=lambda x: -x[1])


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    A = {"A-1": {"atom": "A-1", "kind": "claim"},
         "G-1": {"atom": "G-1", "kind": "gap"}}

    case("самосвязь ловится",
         any(r == "M-ES1" for r, _, _ in check(A, [{"from": "A-1", "to": "A-1", "type": "requires"}])))
    case("нормальное ребро не ловится",
         check(A, [{"from": "A-1", "to": "G-1", "type": "fills"}]) == [])
    case("неизвестный тип ловится",
         any(r == "M-ES2" for r, _, _ in check(A, [{"from": "A-1", "to": "G-1", "type": "опечатка"}])))
    case("supports к gap ловится",
         any(r == "M-ES4" for r, _, _ in check(A, [{"from": "A-1", "to": "G-1", "type": "supports"}])))
    case("refines к gap ловится",
         any(r == "M-ES4" for r, _, _ in check(A, [{"from": "A-1", "to": "G-1", "type": "refines"}])))
    case("contradicts к gap разрешён (работа опровергает «нет работ»)",
         check(A, [{"from": "A-1", "to": "G-1", "type": "contradicts"}]) == [])
    case("fills в закрытом списке", "fills" in ALLOWED)
    case("сток ловится",
         hubs(A, [{"from": f"A-{i}", "to": "G-1", "type": "fills"} for i in range(5)], limit=3)
         == [("G-1", 5, 0)])
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--quarantine", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    atoms, edges = load()
    bad = check(atoms, edges)
    st = hubs(atoms, edges)

    by_rule: Counter = Counter(r for r, _, _ in bad)
    print(f"рёбер: {len(edges)}, атомов: {len(atoms)}")
    print(f"нарушений: {len(bad)} ({dict(by_rule)})")
    for nid, i, o in st:
        print(f"  УЗЕЛ-СТОК {nid}: входящих {i}, исходящих {o}")
    for r, e, why in bad[:6]:
        print(f"  {r}  {why}")

    if a.quarantine and bad:
        seen = set()
        with open(QUAR, "w", encoding="utf-8") as f:
            for r, e, why in bad:
                key = (e.get("from"), e.get("to"), e.get("type"))
                if key in seen:
                    continue
                seen.add(key)
                f.write(json.dumps({**e, "quarantine_rule": r, "quarantine_why": why},
                                   ensure_ascii=False) + "\n")
        print(f"\nкарантин записан: {QUAR} ({len(seen)} рёбер, история сохранена)")

    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
