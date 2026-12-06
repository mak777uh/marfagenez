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


def selftest() -> int:
    import pathlib
    import tempfile
    global DB
    old_db = DB
    with tempfile.TemporaryDirectory() as tmp:
        DB = str(pathlib.Path(tmp) / "c.db")
        c = sqlite3.connect(DB)
        c.execute("CREATE TABLE agents (agent_id TEXT, status TEXT, created_at TEXT)")
        c.execute("CREATE TABLE leases (agent_id TEXT)")
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        c.execute("INSERT INTO agents VALUES ('probe-fresh','active',?)", (now,))
        c.commit()
        c.close()
        if main() != 0:
            DB = old_db
            print("selftest: fresh agent reddened", file=sys.stderr)
            return 1
        c = sqlite3.connect(DB)
        stale = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)).isoformat()
        c.execute("UPDATE agents SET created_at=? WHERE agent_id='probe-fresh'", (stale,))
        c.commit()
        c.close()
        if main() == 0:
            DB = old_db
            print("selftest: stale agent stayed green", file=sys.stderr)
            return 1
    DB = old_db
    print("selftest: OK (fresh green, stale red)")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
