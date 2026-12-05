#!/usr/bin/env python3
"""checks/kg_node_quotes.py — «цитата узла» обязана быть цитатой источника (P-168).

## Зачем

`text` узла графа собирается в `kg/migrate.py:392` как
`(title + " — " + statement)[:400]` — механическая склейка, иногда обрезанная на
середине слова. Такой текст выглядит цитатой, но ею не является: как единой
строки его в реестре нет, поэтому внешний аудит честно получил четыре
`dangling_quote` (`L-039`, `L-049`, `L-093`, `L-100`) — ложные срабатывания
парсера, а не расхождения источников.

## Правило

Узел различает пересказ (`text`) и дословные фрагменты (`quotes`):

    "quotes": [{"source": "docs/ELEPHANT-LITERATURE.md", "text": "<дословно>"}]
    "text_kind": "glued" | "verbatim"

  1. каждый фрагмент обязан находиться в указанном источнике дословно —
     иначе RED с именем узла, источника и фрагмента;
  2. у фрагмента обязаны быть `source` и текст: «дословно неизвестно где» —
     не цитата;
  3. узел с `quotes` и `text_kind: glued` одновременно — RED: склейка не может
     быть цитатой;
  4. узел с `text_kind: glued` и без `quotes` — законен, но прибор обязан
     сказать это вслух: «узлов с text_kind glued: N, их text не цитата», иначе
     пропуск выглядит как проверка.

Печатается и обратное: сколько узлов не несут маркера вовсе. Это не красное —
маркер внедряется в kg, а kg прибор не правит, — но и не тишина.

## Использование

    python3 checks/kg_node_quotes.py             # --check, гейт
    python3 checks/kg_node_quotes.py --root DIR   # другое дерево (проба)
    python3 checks/kg_node_quotes.py --selftest   # фикстуры в /tmp

Коды возврата: 0 — все фрагменты дословны; 1 — есть недословные или склейка с
quotes; 3 — нет `kg/nodes.jsonl`.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODES = "kg/nodes.jsonl"
GLUED = "glued"
SHOWN = 70


def load_jsonl(path: pathlib.Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def fragment_text(fragment: dict) -> str:
    for key in ("text", "quote", "fragment"):
        value = fragment.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def fragment_source(fragment: dict) -> str:
    for key in ("source", "file"):
        value = fragment.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def check_tree(root: pathlib.Path) -> dict:
    """Проверить фрагменты и маркер. Ничего не печатает."""
    nodes_path = root / NODES
    stats = {"root": str(root), "nodes": 0, "with_quotes": 0, "fragments": 0,
             "verbatim": 0, "glued": 0, "unmarked": 0, "problems": [],
             "missing_file": not nodes_path.is_file()}
    if stats["missing_file"]:
        return stats

    sources: dict[str, str] = {}
    for node in load_jsonl(nodes_path):
        stats["nodes"] += 1
        text_kind = str(node.get("text_kind") or "")
        if text_kind == GLUED:
            stats["glued"] += 1
        elif not text_kind:
            stats["unmarked"] += 1
        quotes = node.get("quotes")
        if not isinstance(quotes, list) or not quotes:
            continue
        stats["with_quotes"] += 1
        if text_kind == GLUED:
            stats["problems"].append(
                f"узел {node.get('id')}: text_kind glued и quotes одновременно — "
                f"склейка не может быть цитатой")
        for fragment in quotes:
            if not isinstance(fragment, dict):
                stats["problems"].append(
                    f"узел {node.get('id')}: фрагмент не объект — дословность не "
                    f"объявлена")
                continue
            stats["fragments"] += 1
            text = fragment_text(fragment)
            source = fragment_source(fragment)
            if not text:
                stats["problems"].append(
                    f"узел {node.get('id')}: у фрагмента нет текста — дословность "
                    f"не объявлена")
                continue
            if not source:
                stats["problems"].append(
                    f"узел {node.get('id')}: у фрагмента нет источника — "
                    f"«дословно неизвестно где» не цитата: {text[:SHOWN]!r}")
                continue
            if source not in sources:
                target = root / source
                sources[source] = (target.read_text(encoding="utf-8", errors="replace")
                                   if target.is_file() else "")
            if not sources[source]:
                stats["problems"].append(
                    f"узел {node.get('id')}: источника {source} нет в дереве — "
                    f"фрагмент не проверен")
            elif text not in sources[source]:
                stats["problems"].append(
                    f"узел {node.get('id')}: в {source} нет дословно {text[:SHOWN]!r}")
            else:
                stats["verbatim"] += 1
    return stats


def report(stats: dict) -> int:
    if stats["missing_file"]:
        print(f"kg_node_quotes: нет файла {NODES} в {stats['root']}")
        return 3
    print(f"kg_node_quotes: узлов {stats['nodes']}, с quotes {stats['with_quotes']}, "
          f"фрагментов {stats['fragments']}, найдено дословно {stats['verbatim']}")
    print(f"  узлов с text_kind glued: {stats['glued']}, их text не цитата")
    if stats["unmarked"]:
        print(f"  узлов без маркера text_kind: {stats['unmarked']} — их text тоже "
              f"не цитата (маркер в kg ещё не внедрён)")
    for line in stats["problems"]:
        print(f"  RED  {line}")
    if stats["problems"]:
        print(f"kg_node_quotes: КРАСНОЕ — проблем {len(stats['problems'])}")
        return 1
    print("kg_node_quotes: зелено — каждая объявленная цитата дословна")
    return 0


def selftest() -> int:
    """Пробы на /tmp-фикстурах: дословность, склейка и обе стороны счёта."""
    failures: list[str] = []
    probes: list[str] = []
    REGISTRY = "Вступление. Скалярная память: максимум смещён — Q-learning завышает оценки.\n"
    QUOTE = "Q-learning завышает оценки"

    def fixture(tmp: pathlib.Path, nodes: list[dict]) -> dict:
        (tmp / "kg").mkdir(parents=True)
        (tmp / "docs").mkdir(parents=True)
        (tmp / "docs/ELEPHANT-LITERATURE.md").write_text(REGISTRY)
        (tmp / NODES).write_text("".join(json.dumps(n, ensure_ascii=False) + "\n"
                                         for n in nodes))
        return check_tree(tmp)

    def want(label: str, stats: dict, expect: int, must: str = "") -> None:
        rc = report_rc(stats)
        text = " | ".join(stats["problems"])
        if rc != expect:
            failures.append(f"{label}: rc={rc}, ждали {expect}; {text}")
        if must and not any(must in line for line in stats["problems"]):
            failures.append(f"{label}: в отказе нет «{must}»: {text}")

    def case_verbatim(tmp: pathlib.Path) -> None:
        nodes = [{"id": "L-001", "text": "пересказ", "text_kind": "verbatim",
                  "quotes": [{"source": "docs/ELEPHANT-LITERATURE.md", "text": QUOTE}]}]
        stats = fixture(tmp, nodes)
        want("фрагмент дословен -> rc=0", stats, 0)
        if stats["verbatim"] != 1 or stats["fragments"] != 1:
            failures.append("фрагмент дословен: счёт " + json.dumps(stats["verbatim"]))

    def case_absent(tmp: pathlib.Path) -> None:
        nodes = [{"id": "L-002", "text": "пересказ", "text_kind": "verbatim",
                  "quotes": [{"source": "docs/ELEPHANT-LITERATURE.md",
                              "text": "такой строки в реестре нет"}]}]
        want("фрагмента в источнике нет -> RED по узлу",
             fixture(tmp, nodes), 1, "узел L-002")

    def case_glued_with_quotes(tmp: pathlib.Path) -> None:
        nodes = [{"id": "L-003", "text": "склейка", "text_kind": "glued",
                  "quotes": [{"source": "docs/ELEPHANT-LITERATURE.md", "text": QUOTE}]}]
        want("glued + quotes -> RED", fixture(tmp, nodes), 1, "склейка не может быть цитатой")

    def case_glued_without_quotes(tmp: pathlib.Path) -> None:
        stats = fixture(tmp, [{"id": "L-004", "text": "склейка", "text_kind": "glued"}])
        want("glued без quotes -> зелено", stats, 0)
        if stats["glued"] != 1:
            failures.append("glued без quotes: glued=" + str(stats["glued"]))

    def case_no_source(tmp: pathlib.Path) -> None:
        nodes = [{"id": "L-005", "text": "пересказ",
                  "quotes": [{"text": "фрагмент без адреса"}]}]
        want("у фрагмента нет источника -> RED", fixture(tmp, nodes), 1,
             "нет источника")

    def case_source_gone(tmp: pathlib.Path) -> None:
        nodes = [{"id": "L-006", "text": "пересказ",
                  "quotes": [{"source": "docs/NOPE.md", "text": QUOTE}]}]
        want("источника нет в дереве -> RED", fixture(tmp, nodes), 1, "нет в дереве")

    def probe(label: str, fn) -> None:
        before = len(failures)
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="kg_node_quotes_"))
        try:
            fn(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        probes.append(label)
        print(f"  {'ok  ' if len(failures) == before else 'FAIL'} {label}")

    probe("фрагмент дословен -> зелено", case_verbatim)
    probe("фрагмента в источнике нет -> RED по узлу", case_absent)
    probe("glued + quotes -> RED", case_glued_with_quotes)
    probe("glued без quotes -> зелено со счётом", case_glued_without_quotes)
    probe("у фрагмента нет источника -> RED", case_no_source)
    probe("источника нет в дереве -> RED", case_source_gone)

    if failures:
        for line in failures:
            print(f"  SELFTEST FAIL {line}")
        print(f"kg_node_quotes --selftest: провалов {len(failures)} из {len(probes)} проб")
        return 1
    print(f"kg_node_quotes --selftest: {len(probes)} проб, обе стороны на месте")
    return 0


def report_rc(stats: dict) -> int:
    """Тот же вердикт, что `report`, без печати — для проб."""
    if stats["missing_file"]:
        return 3
    return 1 if stats["problems"] else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="проверить дерево")
    parser.add_argument("--root", default=str(ROOT), help="другое дерево")
    parser.add_argument("--selftest", action="store_true", help="фикстуры в /tmp")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    return report(check_tree(pathlib.Path(args.root).resolve()))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
