#!/usr/bin/env python3
"""Старение очереди Q (AUD-T9, решение Q-045 07.12).

Вопрос владельцу, который висит N=10 циклов без ответа, принимается по дефолту
с записанным допущением; после принятия действует окно вето владельца 3 цикла.
Прибор называет просроченные вопросы по имени — очередь не буксует молча.

Источник состояния: lab/state/q-queue.json.
Текущий цикл берётся из docs/agent/AGENT_LOG.md (последний «### Цикл N»).

Usage:
    python3 checks/q_aging.py             # проверка по очереди
    python3 checks/q_aging.py --selftest  # просроченный вопрос -> назван
"""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUEUE = ROOT / "lab/q-queue.json"
LOG = ROOT / "docs/agent/AGENT_LOG.md"


def current_cycle() -> int:
    last = 0
    for m in re.finditer(r"^### Цикл (\d+)", LOG.read_text(encoding="utf-8"), re.M):
        last = max(last, int(m.group(1)))
    return last


def check(data, cycle):
    policy = data["policy"]
    aging = int(policy["aging_cycles"])
    veto = int(policy["veto_cycles"])
    problems, vetoing = [], []
    for q in data["questions"]:
        age = cycle - int(q["raised_cycle"])
        if q.get("decided_at_cycle") is None:
            if age >= aging:
                problems.append(
                    f"Q_AGING RED: {q['id']} висит {age} циклов (>= {aging}) — дефолт «{q['default']}» вступает; вето {veto} цикла"
                )
        else:
            d = int(q["decided_at_cycle"])
            if age < aging and cycle - d <= veto:
                vetoing.append(q["id"])
    return problems, vetoing


def main() -> int:
    data = json.loads(QUEUE.read_text(encoding="utf-8"))
    if "--selftest" in sys.argv[1:]:
        planted = json.loads(json.dumps(data))
        planted["questions"].append(
            {"id": "Q-9999", "raised_cycle": 1, "default": "planted", "decided_at_cycle": None}
        )
        problems, _ = check(planted, current_cycle())
        named = any("Q-9999" in p for p in problems)
        print(f"selftest overdue named: {named}")
        return 0 if named else 1
    cycle = current_cycle()
    problems, vetoing = check(data, cycle)
    print(f"Q-AGING: цикл {cycle}; вопросов в очереди: {len(data['questions'])}; в окне вето: {len(vetoing)}")
    if problems:
        for p in problems:
            print(p)
        return 1
    print("Q_AGING GREEN: просроченных вопросов без дефолта нет")
    return 0


if __name__ == "__main__":
    sys.exit(main())
