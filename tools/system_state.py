"""tools/system_state.py — один снимок состояния исследовательской системы.

Отчёт «deep-research (3)» просит единую панель: состояние разбросано по
`control.db`, `kg/`, `docs/`, `results/`, `docs/agent/METRICS.md`. Скрипт
собирает их в один снимок и печатает. Ничего не меняет — только читает.

    python3 tools/system_state.py            # снимок
    python3 tools/system_state.py --json     # машинный вид
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = ROOT / "lab" / "state" / "control.db"


def _count(pattern: str) -> int:
    return len(list((ROOT / "docs").glob(pattern)))


def collect() -> dict:
    out = {
        "schema": "system-state/v1",
        "root": str(ROOT),
        "db_present": DB.exists(),
    }
    if DB.exists():
        try:
            c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            out["tasks"] = dict(c.execute("select status, count(*) from tasks group by status"))
            out["agents"] = c.execute("select count(*) from agents").fetchone()[0]
            c.close()
        except sqlite3.OperationalError as e:
            out["db_error"] = str(e)
    else:
        out["db_error"] = "БД недоступна"
    out["findings"] = _count("FINDING-*.md")
    out["kg_nodes"] = sum(1 for _ in (ROOT / "kg" / "nodes.jsonl").open(encoding="utf-8"))
    out["derived"] = sorted(p.name for p in (ROOT / "docs" / "agent").glob("*.md"))
    return out


def render(m: dict) -> str:
    L = [
        "# СОСТОЯНИЕ СИСТЕМЫ — снимок, не редактировать",
        "",
        "> Генерируется tools/system_state.py. Один взгляд — что болит.",
        "",
    ]
    if m.get("db_error"):
        L.append("- **НЕ ПОСЧИТАНО**: " + m["db_error"])
    else:
        L.append("## Задачи")
        L.append("")
        L.append("| статус | задач |")
        L.append("|---|---|")
        for k, v in sorted(m.get("tasks", {}).items()):
            L.append(f"| `" + k + "` | " + str(v) + " |")
        L.append("")
        L.append("Агентов: " + str(m.get("agents", 0)))
    L.append("")
    L.append("## Инвентарь")
    L.append("")
    L.append("- находок: " + str(m.get("findings", 0)))
    L.append("- узлов KG: " + str(m.get("kg_nodes", 0)))
    L.append("- сводок docs/agent: " + str(len(m.get("derived", []))))
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    m = collect()
    if "--json" in sys.argv:
        print(json.dumps(m, ensure_ascii=False, indent=2))
    else:
        print(render(m))
