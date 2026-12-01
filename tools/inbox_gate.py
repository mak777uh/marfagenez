#!/usr/bin/env python3
"""tools/inbox_gate.py — почта, которую НЕЛЬЗЯ не прочитать.

Проблема 01.12: у main висело 19 непрочитанных, среди них ROOT CAUSE бут-лупа
(MSG-EXPER-ENV-BOOTLOOP-ROOTCAUSE) и сообщение об его фиксе. main в это время
чинил то, что причиной не было. tools/inbox.py существовал, но его не звали.

Это не отчёт, а ГЕЙТ: rc=1 при непрочитанных, чтобы «цикл завершён» без чтения
почты был невозможен. Подключается в run.sh секцией `inbox` и вызывается
в начале каждого цикла main.

Использование:
  python3 tools/inbox_gate.py --agent main          # rc=1 если есть непрочитанные
  python3 tools/inbox_gate.py --agent coder --quiet
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

DB = "/root/marfagenez/lab/state/control.db"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", required=True)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--limit", type=int, default=8)
    a = ap.parse_args()

    c = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    rows = c.execute(
        """select m.id, m.sender, m.severity, substr(m.body,1,100), m.created_at_iso,
                  coalesce(m.blocks_claim,0)
             from messages m
        left join message_receipts r on r.message_id=m.id and r.agent_id=?
            where m.recipient in (?, 'all') and r.read_at is null
         order by m.created_at_iso""", (a.agent, a.agent)).fetchall()
    c.close()

    if not rows:
        if not a.quiet:
            print(f"inbox[{a.agent}]: непрочитанных нет")
        return 0

    if not a.quiet:
        print(f"=== НЕПРОЧИТАННЫЕ: {a.agent} — {len(rows)} ===")
        for mid, snd, sev, prev, ca, bc in rows[:a.limit]:
            flag = "!!БЛОКИРУЕТ" if bc else sev
            print(f"  [{flag}] {mid}")
            print(f"      от {snd}, {str(ca)[:16]}")
            print(f"      {prev.strip()[:95]}")
        if len(rows) > a.limit:
            print(f"  ... и ещё {len(rows)-a.limit}")
        print()
        print(f"Прочитать: python3 tools/inbox.py --agent {a.agent}")
        print(f"Или аккнуть: python3 tools/inbox.py --agent {a.agent} --ack-all --yes")
    return 1


if __name__ == "__main__":
    sys.exit(main())
