#!/usr/bin/env python3
"""tools/executor_ready.py — может ли исполнитель ФИЗИЧЕСКИ взять задачу?

Урок 01.12: кодер «стоял» три цикла. Я проверял: есть ли задача в базе, доступен ли
канал, зарегистрирован ли агент. Всё было «да». Настоящий блокер — MSG-CUTOVER-1
(26.11, recipient=all, blocks_claim=1, requires_ack=1): у coder не было ack, поэтому
каждый claim возвращал 412. Новая роль родилась «после» рассылки и оказалась вне списка.

Этот инструмент отвечает на вопрос «может ли взять», а не «есть ли что взять».
ОН НИЧЕГО НЕ ЗАХВАТЫВАЕТ: не вызывает claim, только читает условия.

Проверки на исполнителя:
  1. зарегистрирован в agents (status=active);
  2. нет блокирующих сообщений без ack (blocks_claim=1, requires_ack=1);
  3. есть ready-задача в его департаменте;
  4. нет активного lease (иначе занят).

Выход: rc=0 все исполнители могут работать, rc=1 есть заблокированные.
"""
from __future__ import annotations

import sqlite3
import sys

DB = "/root/marfagenez/lab/state/control.db"

# какой департамент шитает исполнитель (расширяемо)
EXECUTOR_DEPTS = {
    "coder": ["code", "knowledge"],
    "exper": ["experiments", "formulas"],
    "lit": ["knowledge"],
}


def main() -> int:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    problems: list[str] = []

    print("=== может ли исполнитель взять задачу ===")

    active_agents = {r[0] for r in conn.execute("select agent_id from agents where status='active'")}
    # блокирующие сообщения: требует ack, блокирует claim, у агента нет ack
    blocking = conn.execute(
        """select m.id, m.recipient
             from messages m
            where m.blocks_claim=1 and m.requires_ack=1"""
    ).fetchall()

    for exec_name, depts in EXECUTOR_DEPTS.items():
        issues = []
        if exec_name not in active_agents:
            issues.append("не зарегистрирован в agents (или не active)")

        # блокирующие сообщения без ack
        for mid, recipient in blocking:
            if recipient not in ("all", exec_name, "agent"):
                continue
            ack = conn.execute(
                "select ack_at from message_receipts where message_id=? and agent_id=?",
                (mid, exec_name)).fetchone()
            if not ack or not ack[0]:
                issues.append(f"блокирует claim: {mid} (нет ack)")

        # активный lease
        lease = conn.execute(
            "select task_id from leases where agent_id=? and state not in ('released','expired')",
            (exec_name,)).fetchone()
        if lease:
            issues.append(f"занят: держит lease на {lease[0]}")

        # есть ли работа в его департаментах
        marks = ",".join("?" * len(depts))
        ready = conn.execute(
            f"select count(*) from tasks where status='ready' and department in ({marks})",
            depts).fetchone()[0]
        if ready == 0 and not lease:
            issues.append(f"нет ready-задач в {depts} — нечего брать")

        if issues:
            problems.append(f"{exec_name}: " + "; ".join(issues))
            print(f"  {exec_name:6s} [БЛОК] {'; '.join(issues)}")
        else:
            print(f"  {exec_name:6s} [OK   ] может взять ({ready} ready)")

    print()
    if problems:
        print("ВНИМАНИЕ:")
        for p in problems:
            print(f"  {p}")
        print("\nПроверять условия, а не звать claim: реальный claim захватывает задачу.")
        return 1
    print("OK: все исполнители физически могут взять задачу")
    return 0


if __name__ == "__main__":
    sys.exit(main())
