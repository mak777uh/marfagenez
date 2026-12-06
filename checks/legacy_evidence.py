#!/usr/bin/env python3
"""checks/legacy_evidence.py — ведомость леджаси-доказательства (GC-3).

Зачем. Базовый список kg/legacy-isolated.json — замороженное наследие графа:
новые узлы в него молча добавлять нельзя (см. note в самом файле). Прибор
делает список видимым: генерирует docs/LEGACY-EVIDENCE.md и краснеет, если
документ отстал от данных, id задублирован или id не стоит в графе и не
покрыт задокументированным rename.

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ALLOWLIST = ROOT / "kg/legacy-isolated.json"
NODES = ROOT / "kg/nodes.jsonl"
DOC = ROOT / "docs/LEGACY-EVIDENCE.md"


def render(data: dict, nodes: list[str]) -> str:
    ids = data["ids"]
    ns = set(nodes)
    by_prefix: dict[str, int] = {}
    for i in ids:
        by_prefix[i.split("-", 1)[0]] = by_prefix.get(i.split("-", 1)[0], 0) + 1
    present = sum(1 for i in ids if i in ns)
    renames = data.get("renames") or {}
    lines = [
        "# LEGACY EVIDENCE — ведомость изолированного леджаси (GC-3)",
        "",
        f"- базовый коммит: `{data.get('baseline_master_commit', '?')}`",
        f"- узлов в графе: {len(nodes)}; id в списке: {len(ids)}; разрешено в графе: {present}",
        f"- префиксы: " + ", ".join(f"`{k}` {v}" for k, v in sorted(by_prefix.items())),
        f"- переименований учтено: {len(renames)}",
        "",
        "Список только уменьшается: леджаси-узел, вошедший в живое доказательство, покидает список.",
        "Новые узлы в список добавить молча нельзя — это красное.",
        "",
        "| id | в графе |",
        "|---|---|",
    ]
    for i in ids:
        lines.append(f"| {i} | {'да' if i in ns else 'нет (rename?)'} |")
    if renames:
        lines += ["", "## Переименования", "", "| было | стало |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in renames.items()]
    return "\n".join(lines) + "\n"


def run() -> int:
    if not ALLOWLIST.is_file() or not NODES.is_file():
        print("legacy_evidence: проверять нечего — нет kg/legacy-isolated.json или kg/nodes.jsonl")
        return 3
    data = json.loads(ALLOWLIST.read_text(encoding="utf-8"))
    nodes = [json.loads(l)["id"] for l in NODES.read_text(encoding="utf-8").splitlines() if l.strip()]
    ids = data["ids"]
    ns = set(nodes)
    errors: list[str] = []

    if len(ids) != len(set(ids)):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        errors.append(f"дубликаты id в базовом списке: {dupes[:5]}")

    renames = data.get("renames") or {}
    dead_targets = [v for v in renames.values() if v not in ns]
    if dead_targets:
        errors.append(f"цели rename не стоят в графе: {dead_targets[:5]}")

    unresolved = [i for i in ids if i not in ns and i not in renames]
    if unresolved:
        errors.append(f"{len(unresolved)} id не стоят в графе и не покрыты rename: {unresolved[:5]}")

    doc = render(data, nodes)
    if "--write" in sys.argv:
        DOC.write_text(doc, encoding="utf-8")
        print(f"записано docs/LEGACY-EVIDENCE.md: {len(ids)} леджаси-id, "
              f"в графе {sum(1 for i in ids if i in ns)}")
        return 1 if errors else 0

    if DOC.read_text(encoding="utf-8") != doc:
        errors.append("docs/LEGACY-EVIDENCE.md отстал от данных — запусти --write")
    for e in errors:
        print("  КРАСНОЕ:", e)
    print(f"legacy_evidence: id {len(ids)}, в графе {sum(1 for i in ids if i in ns)}, "
          f"проблем {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(run())
