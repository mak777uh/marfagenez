"""Проверка свежести реестра агентов (авто-срок годности регистрации).

Агент с `status=active`, у которого нет ни одного lease за TTL_DAYS дней,
считается мёртвым: проверка краснеет и требует либо revoke, либо
переактивации (живой агент ставит lease — это и есть активность).
Постоянные агенты против правила X-08 (постоянных не заводим): любой
`active` должен либо иметь свежие leases, либо быть отозван.
Запуск: python3 checks/agents_fresh.py   (rc=0 — реестр свежий)
"""
from __future__ import annotations

import datetime
import sqlite3
import sys

TTL_DAYS = 14
DB = "lab/state/control.db"
NEVER_REVIVE = {"fast", "lit", "probe", "ver", "exper"}  # легаси: реанимация запрещена


def main() -> int:
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    now = datetime.datetime.now(datetime.timezone.utc)
    failures = []

    for r in c.execute("SELECT agent_id, status, created_at FROM agents"):
        aid, status = r["agent_id"], r["status"]
        if status == "revoked":
            if aid in NEVER_REVIVE:
                continue  # отозван и запрещён к реанимации — норм
        if status != "active":
            continue
        # активность = наличие lease (живой агент ставит lease при работе)
        lease = c.execute(
            "SELECT COUNT(*) n FROM leases WHERE agent_id=?", (aid,)
        ).fetchone()["n"]
        if lease == 0:
            age_days = (now - datetime.datetime.fromisoformat(
                r["created_at"].replace("Z", "+00:00"))).days
            if age_days > TTL_DAYS:
                print(f"FAIL: {aid} active, leases 0, регистрация {age_days} дн. "
                      f"> TTL {TTL_DAYS} дн. — отозвать или переактивировать")
                failures.append(aid)
            else:
                print(f"ok: {aid} active, регистрация {age_days} дн. (в TTL)")
        else:
            print(f"ok: {aid} active, leases: {lease}")

    print()
    if failures:
        print(f"ИТОГ: FAIL ({', '.join(failures)}) — мёртвые active-агенты в реестре")
        return 1
    print("ИТОГ: реестр агентов свежий")
    return 0


if __name__ == "__main__":
    sys.exit(main())
