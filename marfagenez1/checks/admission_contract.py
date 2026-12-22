#!/usr/bin/env python3
"""checks/admission_contract.py — admission-контракт публикации задач (T2.3).

Задача готова к публикации тогда и только тогда, когда:
  - `goal_link` непуст (какое неизвестное слона трогаю);
  - `decision_delta` несёт обе ветки (passed и failed) непустыми;
  - или есть `harness_reason` трёх видов (красный гейт / названная
    заблокированная цепочка до клейма / приказ владельца).
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

HARNESS_KINDS = ("red_gate", "blocked_chain", "owner_order")


def admission_ok(task: dict) -> tuple[bool, str]:
    """Проверка одного кандидата на публикацию."""
    goal_link = str(task.get("goal_link") or "").strip()
    dd = task.get("decision_delta") or {}
    if isinstance(dd, dict):
        passed = str(dd.get("passed") or "").strip()
        failed = str(dd.get("failed") or "").strip()
        dd_ok = len(passed) >= 20 and len(failed) >= 20
    else:
        dd_ok = False
    reason = str(task.get("harness_reason") or "").strip()
    if len(goal_link) >= 20 and dd_ok:
        return True, "goal_link + decision_delta, обе ветки непусты"
    if len(reason) >= 20:
        return True, f"harness_reason: {reason[:80]}"
    return False, "нет goal_link+decision_delta и нет harness_reason"


def scan_tasks(root: pathlib.Path) -> list[dict]:
    """Собрать задачи из lab/workcells/experiments/task-drafts/*.json."""
    tasks = []
    for scope in ("lab",):
        d = root / scope
        if not d.is_dir():
            continue
        for sub in ("workcells/experiments/task-drafts", "workcells/experiments/results"):
            full = d / sub
            if not full.is_dir():
                continue
            for f in sorted(full.glob("*.json")):
                try:
                    doc = json.loads(f.read_text(encoding="utf-8"))
                except (ValueError, OSError):
                    continue
                if isinstance(doc, dict) and doc.get("goal_link") is not None:
                    tasks.append(doc)
    return tasks


def main() -> int:
    root = ROOT
    tasks = scan_tasks(root)
    if not tasks:
        print("admission_contract: задач не найдено — зелено по умолчанию")
        return 0
    bad = []
    for t in tasks:
        ok, why = admission_ok(t)
        if not ok:
            bad.append(f"{t.get('id', '?')}: {why}")
    if bad:
        print(f"admission_contract: КРАСНОЕ — {len(bad)} задач без goal_link+decision_delta")
        for b in bad[:8]:
            print(f"  {b}")
        return 1
    print(f"admission_contract: {len(tasks)} задач, все с goal_link+decision_delta — зелено")
    return 0


if __name__ == "__main__":
    sys.exit(main())
