#!/usr/bin/env python3
"""tools/inbox_gate.py — почта, которую НЕЛЬЗЯ не прочитать, и её слив без потерь.

## Проблема

01.12: у main висело 19 непрочитанных, среди них ROOT CAUSE бут-лупа
(MSG-EXPER-ENV-BOOTLOOP-ROOTCAUSE) и сообщение о его фиксе — main в это время
чинил то, что причиной не было. `tools/inbox.py` существовал, но его не звали.

03.12: то же в большем масштабе — 89 непрочитанных у main и 4 неподтверждённых
блокирующих сообщения (`MSG-EXPER-S3-*`: они с `blocks_submit=1`, то есть
физически мешают main сдавать работу). При этом ни секция `inbox`
(`tools/inbox_gate.py`), ни `maininbox` (`tools/main_inbox.py`) не входили в
`run.sh all`: почту не читал никто и никогда, очередь росла, а гейт был зелёным.
Это болезнь T1 в чистом виде — проверка есть, покраснеть не может, потому что
её не запускают.

## Что делает

  * rc=1 при непрочитанных — исходный смысл гейта (секция `inbox`);
  * `--blocking` — rc=1 ТОЛЬКО на блокирующих (`blocks_claim`, `blocks_submit`,
    `halt`) и не acked. Это различие важнее счётчика: «накопилось 89 писем» —
    повод прочитать, «висит блокирующее» — работа невозможна прямо сейчас;
  * `--drain` — прочитать и подтвердить через сервис
    (`ControlPlane2.mark_read`/`ack`) и напечатать сводку. Постоянная запись
    остаётся в `docs/MAIN-INBOX.md` (её пишет `tools/main_inbox.py`), поэтому
    слив снимает флаг, а не текст: содержимое не теряется;
  * `--selftest` — классификация на временной БД: непрочитанное, прочитанное без
    ack, подтверждённое, блокирующее.

## Путь к БД

От расположения файла и `LAB_DB`, а не зашитый `/root/marfagenez/...`: зашитый
путь означал, что из worktree гейт проверял чужое дерево, — тот же класс, что
P-056 у `tools/lean_changed.sh`.

Использование:

    python3 tools/inbox_gate.py --agent main              # rc=1 если есть непрочитанные
    python3 tools/inbox_gate.py --agent main --quiet      # только код возврата
    python3 tools/inbox_gate.py --agent main --blocking   # rc=1 только на блокирующих
    python3 tools/inbox_gate.py --agent main --drain      # прочитать и подтвердить
    python3 tools/inbox_gate.py --selftest
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sqlite3
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_DB = REPO / "lab" / "state" / "control.db"

PENDING_SQL = """
select m.id, coalesce(m.sender,''), coalesce(m.kind,''), coalesce(m.severity,''),
       coalesce(m.blocks_claim,0), coalesce(m.blocks_submit,0), coalesce(m.halt,0),
       coalesce(m.requires_ack,0), coalesce(m.created_at_iso,''), coalesce(m.body,''),
       case when r.read_at is null then 0 else 1 end
  from messages m
  left join message_receipts r on r.message_id=m.id and r.agent_id=?
 where m.recipient in (?, 'all')
   and m.superseded_by is null
   and (r.read_at is null or (coalesce(m.requires_ack,0)=1 and r.ack_at is null))
 order by m.created_at_iso
"""


def db_path(explicit: str | None) -> pathlib.Path:
    if explicit:
        return pathlib.Path(explicit)
    env = os.environ.get("LAB_DB")
    if env:
        return pathlib.Path(env)
    return DEFAULT_DB


def pending(db: pathlib.Path, agent: str) -> list[dict]:
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = c.execute(PENDING_SQL, (agent, agent)).fetchall()
    except sqlite3.OperationalError:
        # старая БД без message_receipts: считать всё непрочитанным нельзя —
        # это скрыло бы поломку схемы. Падаем явно.
        raise
    finally:
        c.close()
    out = []
    for r in rows:
        out.append({
            "id": r[0], "sender": r[1], "kind": r[2], "severity": r[3],
            "blocks_claim": bool(r[4]), "blocks_submit": bool(r[5]),
            "halt": bool(r[6]), "requires_ack": bool(r[7]),
            "created_at": r[8], "body": r[9], "was_read": bool(r[10]),
        })
    return out


def is_blocking(m: dict) -> bool:
    return bool(m["blocks_claim"] or m["blocks_submit"] or m["halt"])


def flag_of(m: dict) -> str:
    if m["halt"]:
        return "!!HALT"
    if m["blocks_claim"] and m["blocks_submit"]:
        return "!!БЛОКИРУЕТ claim+submit"
    if m["blocks_submit"]:
        return "!!БЛОКИРУЕТ submit"
    if m["blocks_claim"]:
        return "!!БЛОКИРУЕТ claim"
    return m["severity"] or m["kind"] or "info"


def print_rows(agent: str, rows: list[dict], limit: int, quiet: bool) -> None:
    if quiet:
        return
    print(f"=== НЕПРОЧИТАННЫЕ: {agent} — {len(rows)} ===")
    for m in rows[:limit]:
        print(f"  [{flag_of(m)}] {m['id']}")
        print(f"      от {m['sender']}, {m['created_at'][:16]}")
        print(f"      {m['body'].strip().splitlines()[0][:95] if m['body'].strip() else ''}")
    if len(rows) > limit:
        print(f"  ... и ещё {len(rows) - limit}")
    print()
    print(f"Прочитать и подтвердить: python3 tools/inbox_gate.py --agent {agent} --drain")


def drain(db: pathlib.Path, agent: str, rows: list[dict]) -> list[dict]:
    sys.path.insert(0, str(REPO))
    from lab.service.v2_ops import ControlPlane2

    cp = ControlPlane2(db)
    done = []
    try:
        for m in rows:
            cp.mark_read(m["id"], agent)
            acked = False
            if m["requires_ack"]:
                cp.ack(m["id"], agent)
                acked = True
            done.append({"id": m["id"], "sender": m["sender"],
                         "blocking": is_blocking(m), "acked": acked})
    finally:
        cp.close()
    return done


def run_selftest() -> int:
    ok = bad = 0

    def check(name: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    with tempfile.TemporaryDirectory() as tmp:
        db = pathlib.Path(tmp) / "t.db"
        c = sqlite3.connect(db)
        c.executescript("""
            create table messages(id text primary key, sender text, recipient text,
                kind text, severity text, requires_read int, requires_ack int,
                blocks_claim int, blocks_submit int, halt int, body text,
                superseded_by text, created_at_iso text);
            create table message_receipts(message_id text, agent_id text,
                read_at text, ack_at text, primary key(message_id, agent_id));
        """)
        rows = [
            ("A", "exper", "main", "status", "normal", 1, 0, 0, 1, 0, "блокирует submit", None, "2026-12-01T00:00:00Z"),
            ("B", "lit", "main", "report", "normal", 1, 0, 0, 0, 0, "обычный отчёт", None, "2026-11-30T00:00:00Z"),
            ("C", "lit", "main", "ask", "high", 1, 1, 0, 0, 0, "требует ack", None, "2026-12-02T00:00:00Z"),
            ("D", "lit", "main", "info", "normal", 1, 1, 0, 0, 0, "уже подтверждено", None, "2026-11-29T00:00:00Z"),
            ("E", "lit", "main", "info", "normal", 1, 0, 0, 0, 0, "заменено", "A", "2026-11-28T00:00:00Z"),
            ("F", "main", "all", "status", "normal", 1, 1, 1, 1, 0, "всем", None, "2026-11-27T00:00:00Z"),
        ]
        c.executemany("insert into messages(id,sender,recipient,kind,severity,requires_read,"
                      "requires_ack,blocks_claim,blocks_submit,halt,body,superseded_by,"
                      "created_at_iso) values (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        c.execute("insert into message_receipts values ('D','main','2026-11-29T01:00:00Z','2026-11-29T01:00:00Z')")
        c.execute("insert into message_receipts values ('B','main','2026-11-30T01:00:00Z',null)")
        c.commit()
        c.close()

        p = pending(db, "main")
        ids = [m["id"] for m in p]
        check("непрочитанное A попало в очередь", "A" in ids)
        check("прочитанное без ack C остаётся (requires_ack)", "C" in ids)
        check("прочитанное B без requires_ack снято", "B" not in ids)
        check("подтверждённое D снято", "D" not in ids)
        check("заменённое E снято (superseded_by)", "E" not in ids)
        check("сообщение для 'all' попало в очередь", "F" in ids)
        check("блокирующее A распознано", is_blocking(next(m for m in p if m["id"] == "A")))
        check("обычное C не блокирующее", not is_blocking(next(m for m in p if m["id"] == "C")))
        check("флаг halt печатается как HALT",
              flag_of({"halt": True, "blocks_claim": False, "blocks_submit": False,
                       "severity": "", "kind": ""}) == "!!HALT")

        c = sqlite3.connect(db)
        c.execute("insert into message_receipts values ('C','main','2026-12-02T00:30:00Z',null)")
        c.execute("update message_receipts set ack_at='2026-12-02T01:00:00Z' where message_id='C'")
        c.commit()
        c.close()
        ids2 = [m["id"] for m in pending(db, "main")]
        check("после ack C уходит из очереди", "C" not in ids2)

        empty = pathlib.Path(tmp) / "empty.db"
        sqlite3.connect(empty).executescript("""
            create table messages(id text, sender text, recipient text, kind text,
                severity text, requires_read int, requires_ack int, blocks_claim int,
                blocks_submit int, halt int, body text, superseded_by text,
                created_at_iso text);
            create table message_receipts(message_id text, agent_id text, read_at text, ack_at text);
        """)
        check("пустая БД: очередь пуста", pending(empty, "main") == [])

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent")
    ap.add_argument("--db")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--limit", type=int, default=8)
    ap.add_argument("--blocking", action="store_true",
                    help="красный только на блокирующих (claim/submit/halt)")
    ap.add_argument("--drain", action="store_true",
                    help="прочитать и подтвердить через сервис (снимает флаги, не текст)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return run_selftest()
    if not a.agent:
        ap.error("--agent обязателен (кроме --selftest)")

    db = db_path(a.db)
    if not db.is_file():
        # Состояние лаборатории не версионируется: в чистом клоне базы нет, и это
        # не «блокирующих писем ноль» и не «почта сломана». Отдельный код 3 —
        # «проверять нечего»; preflight читает его как SKIP, а не как провал (P-091).
        if not a.quiet:
            print(f"inbox[{a.agent}]: базы нет ({db}) — проверять нечего")
        return 3
    rows = pending(db, a.agent)
    if a.blocking:
        rows = [m for m in rows if is_blocking(m)]

    if a.json:
        print(json.dumps({"agent": a.agent, "pending": len(rows),
                          "ids": [m["id"] for m in rows]}, ensure_ascii=False))
    else:
        print_rows(a.agent, rows, a.limit, a.quiet)

    if a.drain:
        if not rows:
            if not a.quiet:
                print(f"inbox[{a.agent}]: сливать нечего")
            return 0
        done = drain(db, a.agent, rows)
        if not a.quiet:
            print(f"=== СЛИТО: {a.agent} — {len(done)} ===")
            for d in done:
                mark = "блокирующее" if d["blocking"] else "обычное"
                ack = "ack" if d["acked"] else "read"
                print(f"  {d['id']} — {mark}, {ack}, от {d['sender']}")
        left = [m for m in pending(db, a.agent) if is_blocking(m)]
        if left:
            if not a.quiet:
                print(f"ВНИМАНИЕ: блокирующих осталось {len(left)}: "
                      + ", ".join(m["id"] for m in left))
            return 1
        return 0

    return 0 if not rows else 1


if __name__ == "__main__":
    sys.exit(main())
