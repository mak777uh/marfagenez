#!/usr/bin/env python3
"""tools/inbox.py — что у меня есть? Список НЕпрочитанных сообщений (без знания id).

Проблема 01.12: `lab-cli message-read` требует --message <id>, то есть id надо знать
ЗАРАНЕЕ. Агент не мог узнать, что ему написали: у lit последнее чтение было 30.11 00:14,
и 17 сообщений висели непрочитанными. Эта команда отвечает на вопрос «что у меня есть».

Использование:
  python3 tools/inbox.py --agent lit          # список непрочитанных
  python3 tools/inbox.py --agent lit --all    # все, включая прочитанные
  python3 tools/inbox.py --agent lit --ack-all --yes
"""
from __future__ import annotations

import argparse
import datetime
import json
import sqlite3
import sys

DB = "/root/marfagenez/lab/state/control.db"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", required=True)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--ack-all", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()

    c = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    rows = c.execute(
        """select m.id, m.sender, m.kind, m.severity, m.requires_ack,
                  coalesce(r.read_at,'') as read_at,
                  substr(m.body,1,120) as preview,
                  m.created_at_iso
             from messages m
        left join message_receipts r
               on r.message_id = m.id and r.agent_id = ?
            where m.recipient in (?, 'all')
         order by m.created_at_iso desc""",
        (a.agent, a.agent)).fetchall()
    c.close()

    unread = [r for r in rows if not r[5]]
    shown = rows if a.all else unread

    print(f"=== inbox: {a.agent} ===")
    print(f"  всего адресовано: {len(rows)} | непрочитано: {len(unread)}")
    if not shown:
        print("\n  непрочитанных нет")
        return 0

    print()
    for mid, sender, kind, sev, req_ack, read_at, preview, created in shown[:a.limit]:
        flag = "ACK-TREBUET" if req_ack and not read_at else "read" if read_at else "new"
        print(f"  [{flag:11s}] {mid}")
        print(f"       от {sender} / {kind} / {sev} / {str(created)[:16]}")
        print(f"       {preview.strip()[:110]}")
        print()

    if a.ack_all:
        if not a.yes:
            print("  добавь --yes чтобы подтвердить ack всех")
            return 1
        ids = [r[0] for r in unread]
        cw = sqlite3.connect(a.db)
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for mid in ids:
            cw.execute(
                "insert or replace into message_receipts (message_id, agent_id, read_at, ack_at) values (?,?,?,?)",
                (mid, a.agent, now, now))
        cw.commit(); cw.close()
        print(f"  ack проставлен для {len(ids)} сообщений")

    return 0


if __name__ == "__main__":
    sys.exit(main())
