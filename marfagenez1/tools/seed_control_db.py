#!/usr/bin/env python3
"""Идемпотентный seed схемы lab/state/control.db для холодного окружения (HOSTED-C).

Зачем: lab/.gitignore исключает state/* (состояние лаборатории не версионируется),
поэтому на чистом клоне control.db нет, и проверки краснеют «no such table»:
agents_fresh (agents, leases), design_queue (tasks), inbox_gate/main_briefing/
experiment_metrics (messages, message_receipts), receipt --check (submissions,
validations, decisions и др.).

Скрипт создаёт БД с фактической схемой и БЕЗ ДАННЫХ: только CREATE TABLE IF NOT
EXISTS; существующие таблицы и строки не трогаются (безопасно и на живом дереве,
и на CI-раннере).

Источник схемы — не выдумка: tools/seed_control_db.json содержит DDL, снятые как
есть из sqlite_master живой control.db, которую создают lab-инструменты;
агентские таблицы совпадают по использованию с checks/agents_fresh.py, таблицы
сдач — с tools/receipt.py. Содержимое (строки сдач, агенты, письма) seed не
подменяет: если проверке нужны данные, а не схема, это отдельное решение
владельца (HOSTED-C п.3).

Запуск: python3 tools/seed_control_db.py   (rc=0 — схема готова)
"""
from __future__ import annotations

import json
import pathlib
import sqlite3

ROOT = pathlib.Path(__file__).resolve().parents[1]
DB = ROOT / "lab" / "state" / "control.db"
SCHEMA = ROOT / "tools" / "seed_control_db.json"


def main() -> int:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    created: list[str] = []
    existed: list[str] = []
    for name, ddl in schema["tables"].items():
        was = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type=\x27table\x27 AND name=?",
            (name,),
        ).fetchone()[0]
        conn.execute(ddl.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ", 1))
        (existed if was else created).append(name)
    conn.commit()
    conn.close()
    if created:
        print("схема готова: создано " + ", ".join(created))
    else:
        print("схема готова: все таблицы уже были")
    if existed:
        print("уже существовали (не тронуты): " + ", ".join(existed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
