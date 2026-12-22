#!/usr/bin/env python3
"""checks/p199_cancel_timeout.py — отмена задачи с исчезнувшим исполнителем (P-199).

## Зачем

`cancel_task` переводит claimed/waiting_main в cancellation_requested, но
подтверждение (acknowledge_cancel) требует живой лиз исполнителя: лиз истёк —
подтвердить некому. При этом второй `cancel_task` из cancellation_requested
падал (Conflict: ветки статуса не было), а `reap` истёкшие лизы помечал, но
статус задачи не трогал. Итог дефекта: задача навсегда занимает статус
cancellation_requested, вернуть в очередь легальным действием нельзя
(EXP-2026-4118 с 06.12).

## Что проверяется (обе стороны дефекта)

1. `cancel_task` идемпотентен: повторный cancel из cancellation_requested с тем
   же reason возвращает rc=0 и не меняет статус.
2. `reap` переводит cancellation_requested с лизом, только что перешедшим в
   expired, в cancelled; в аудите — причина lease_expired_cancel_timeout.
3. Живой-проверка (EXP-2026-4118, исторический лиз): лиз УЖЕ state='expired'
   (reaped до появления ветки cancellation_requested) — reap всё равно
   закрывает задачу, потому что активного лиза нет.

## Использование

    python3 checks/p199_cancel_timeout.py             # rc=1 при регрессии

На базе без фикса прибор красный: повторный cancel падал Conflict, а reap
оставлял cancellation_requested навсегда.
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from lab.service.v2_ops import ControlPlane2  # noqa: E402

REASON = "исполнитель исчез, подтверждать некому"
TASK_ID = "EXP-2026-4199"
TASK_ID_LEGACY = "EXP-2026-4200"


class Clock:
    """Инъекционные часы: wall и mono двигаются вместе."""

    def __init__(self) -> None:
        self.wall_t = 1_800_000_000.0
        self.mono_t = 50_000.0

    def wall(self) -> float:
        return self.wall_t

    def mono(self) -> float:
        return self.mono_t

    def advance(self, seconds: float) -> None:
        self.wall_t += seconds
        self.mono_t += seconds


def task_payload(task_id: str) -> dict:
    return {
        "schema": "task/v1",
        "id": task_id,
        "department": "experiments",
        "version": 1,
        "priority": 5,
        "title": "P-199 selftest",
        "created_by": "main",
        "published_by": "main",
        "published_at": "2026-12-06T00:00:00Z",
        "created_at": "2026-12-06T00:00:00Z",
        "base_commit": "a8514e587fccf431e5db33b82268e8eaeb784665",
        "write_scope": [f"results/experiments/{task_id}/**"],
        "spec": {
            "statement": "P-199 selftest: закрыть отмену с исчезнувшим исполнителем",
            "hypothesis": "reap закрывает cancellation_requested по таймауту лиза",
            "controls": {"fires": "selftest", "sham": "selftest",
                         "silent": "selftest", "specific": "selftest"},
            "falsification": "reap оставил cancellation_requested после истечения лиза",
            "analysis_plan": "publish -> claim -> cancel x2 -> таймаут лиза -> reap",
            "discriminating_prediction": "reap закрывает cancellation_requested с "
                                         "истёкшим лизом в cancelled, а не в ready",
            "decision_delta": "задача с исчезнувшим исполнителем больше не занимает "
                              "статус навсегда",
            "mode": "experiment",
        },
        "validators": [{"profile": "experiments-v1", "version": "1.0.0"}],
        "dependencies": [],
        "budget": {"cpu_seconds": 60, "ram_bytes": 1 << 20,
                   "disk_bytes": 1 << 20, "network_allowlist": []},
        "network_profile": "none",
        "lease": {"ttl_seconds": 60, "heartbeat_seconds": 30,
                  "max_attempts": 3, "max_lease_seconds": 3600},
    }


def status_of(cp: ControlPlane2, task_id: str) -> str:
    return cp.connect().execute(
        "SELECT status FROM tasks WHERE id=?", (task_id,)).fetchone()[0]


def fresh_expiry(tmp: pathlib.Path) -> list[str]:
    """Лиз истекает во время reap (обычный путь)."""
    found: list[str] = []
    clock = Clock()
    cp = ControlPlane2(pathlib.Path(tmp) / "control.sqlite3",
                       artifacts=pathlib.Path(tmp) / "artifacts",
                       wall=clock.wall, mono=clock.mono)
    cp.init()
    cp.register_agent("agent-p199")
    try:
        payload = task_payload("EXP-2026-4199")
        cp.publish_task(payload)
        claim = cp.claim("agent-p199", "inst-1", "experiments", "idem-p199-a")
        lease = claim.get("claimed") or {}
        if not lease:
            return [f"claim не выдал лиз: {claim}"]

        cp.cancel_task(payload["id"], "main", REASON)
        if status_of(cp, payload["id"]) != "cancellation_requested":
            found.append("после первого cancel статус не cancellation_requested")

        # (b) идемпотентность: повторный cancel с тем же reason
        try:
            again = cp.cancel_task(payload["id"], "main", REASON)
        except Exception as exc:
            found.append(f"повторный cancel упал {type(exc).__name__}: {exc}")
        else:
            if again.get("status") != "cancellation_requested":
                found.append("повторный cancel вернул не cancellation_requested")
        if status_of(cp, payload["id"]) != "cancellation_requested":
            found.append("повторный cancel сломал статус")

        # (a) reap закрывает cancellation_requested по таймауту лиза
        clock.advance(120)
        cp.reap()
        if status_of(cp, payload["id"]) != "cancelled":
            found.append("reap оставил cancellation_requested "
                         f"(сейчас {status_of(cp, payload['id'])})")
        else:
            audit = cp.connect().execute(
                "SELECT details_json FROM audit_events "
                "WHERE action='task.cancel_lease_timeout'").fetchall()
            reasons = [json.loads(r[0]).get("reason") for r in audit]
            if "lease_expired_cancel_timeout" not in reasons:
                found.append("в аудите нет причины lease_expired_cancel_timeout")
        if cp.verify_audit_chain() is not True:
            found.append("цепочка аудита сломана")
    finally:
        cp.close()
    return found


def historical_expiry(tmp: pathlib.Path) -> list[str]:
    """Лиз УЖЕ expired (reaped до фикса) — EXP-2026-4118: задача без активного
    лиза в cancellation_requested обязана закрываться reap'ом."""
    found: list[str] = []
    clock = Clock()
    cp = ControlPlane2(pathlib.Path(tmp) / "legacy.sqlite3",
                       artifacts=pathlib.Path(tmp) / "artifacts",
                       wall=clock.wall, mono=clock.mono)
    cp.init()
    cp.register_agent("agent-p199")
    try:
        payload = task_payload("EXP-2026-4200")
        cp.publish_task(payload)
        claim = cp.claim("agent-p199", "inst-2", "experiments", "idem-p199-b")
        lease_id = (claim.get("claimed") or {}).get("lease_id")
        if not lease_id:
            return [f"claim не выдал лиз: {claim}"]

        # Исторический случай: лиз засчитан истёкшим reaper'ом ДО того, как
        # в reap появилась ветка cancellation_requested. В RETURNING он
        # больше не попадёт — ловим отсутствие активного лиза.
        cp.connect().execute(
            "UPDATE leases SET state='expired' WHERE lease_id=?", (lease_id,))

        cp.cancel_task(payload["id"], "main", REASON)
        if status_of(cp, payload["id"]) != "cancellation_requested":
            found.append("legacy: после cancel статус не cancellation_requested")
        stuck_without_lease = cp.connect().execute(
            "SELECT COUNT(*) FROM tasks WHERE status='cancellation_requested' "
            "AND claimed_by IS NOT NULL AND NOT EXISTS (SELECT 1 FROM leases l "
            "WHERE l.task_id=tasks.id AND l.state='active')").fetchone()[0]
        if stuck_without_lease != 1:
            found.append(f"ловушка не приготовлена: stuck_without_lease="
                         f"{stuck_without_lease}")
        cp.reap()
        if status_of(cp, payload["id"]) != "cancelled":
            found.append("historical: reap не закрыл задачу без активного лиза "
                         f"(сейчас {status_of(cp, payload['id'])})")
        else:
            audit = cp.connect().execute(
                "SELECT details_json FROM audit_events "
                "WHERE action='task.cancel_lease_timeout'").fetchall()
            reasons = [json.loads(r[0]).get("reason") for r in audit]
            if "lease_expired_cancel_timeout" not in reasons:
                found.append("historical: в аудите нет lease_expired_cancel_timeout")
        if cp.verify_audit_chain() is not True:
            found.append("цепочка аудита сломана (historical)")
    finally:
        cp.close()
    return found


def check() -> int:
    found: list[str] = []
    with tempfile.TemporaryDirectory(prefix="p199-cancel-") as tmp:
        found += fresh_expiry(pathlib.Path(tmp))
    with tempfile.TemporaryDirectory(prefix="p199-legacy-") as tmp:
        found += historical_expiry(pathlib.Path(tmp))
    if found:
        for item in found:
            print(f"  РАСХОЖДЕНИЕ: {item}")
        print("P199_CANCEL_TIMEOUT_RED")
        return 1
    print("P199_CANCEL_TIMEOUT_GREEN: отмена с исчезнувшим исполнителем закрывается")
    return 0


def main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(
        description="P-199: таймаут отмены и идемпотентный cancel")
    ap.parse_args(argv)
    return check()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
