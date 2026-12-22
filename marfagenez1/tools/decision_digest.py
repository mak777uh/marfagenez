#!/usr/bin/env python3
"""tools/decision_digest.py — что ждёт решения main, одним экраном (T-P0-7).

Проблема: решения принимаются, но копятся в БД без обзора; proposals published
висят; сообщения с requires_ack не имеют SLA. Аудит T-P0-7 требует «consent
agenda» и отчёт unacked.

Генерирует docs/agent/DECISION-DIGEST.md: ожидающие proposals, последние решения,
неподтверждённые обязательные сообщения с возрастом.
"""
from __future__ import annotations

import datetime
import pathlib
import sqlite3
import sys

REPO = pathlib.Path("/root/marfagenez")
DB = REPO / "lab/state/control.db"
OUT = REPO / "docs/agent/DECISION-DIGEST.md"
SLA_HOURS = 24


def main() -> int:
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)

    props = c.execute("""select id, status, created_at from proposals
                          where status='published' order by created_at""").fetchall()
    decs = c.execute("""select id, created_at from decisions
                         order by created_at desc limit 10""").fetchall()
    unacked = c.execute("""select m.id, m.sender, m.recipient, m.created_at_iso,
                                  coalesce(m.blocks_claim,0)
                             from messages m
                            where m.requires_ack=1 and not exists (
                              select 1 from message_receipts r
                               where r.message_id=m.id and r.ack_at is not null)
                            order by m.created_at_iso""").fetchall()
    c.close()

    def age(ts):
        try:
            t = datetime.datetime.strptime(str(ts)[:19], "%Y-%m-%dT%H:%M:%S")
            return int((now - t).total_seconds() // 3600)
        except Exception:
            return None

    L = ["# DECISION DIGEST — что ждёт решения main", "",
         f"сгенерировано: `{now.strftime('%Y-%m-%dT%H:%M:%SZ')}` · "
         f"`python3 tools/decision_digest.py`", "",
         "> T-P0-7: consent agenda и отчёт unacked. Генерируется, не редактировать руками.", ""]

    L += ["## Proposals published — ОДОБРЕНЫ, ждут не решения, а исполнителя", "",
          "> `published` — терминальный статус (v2_ops.review_proposal): решение уже принято.",
          "> Такие proposals превращаются в задачи через publish_task; если задача не создана —"
          "> это работа main, если создана и не берётся — работа исполнителя.", "",
          "| proposal | ждёт, ч |", "|---|---|"]
    if props:
        for pid, st, ca in props:
            L.append(f"| `{pid}` | {age(ca) if age(ca) is not None else '—'} |")
    else:
        L.append("| — нет | — |")
    L.append("")

    L += ["## Обязательные сообщения без ack (ACK-SLA %d ч)" % SLA_HOURS, "",
          "| сообщение | от | кому | ждёт, ч | блокирует claim | SLA |",
          "|---|---|---|---|---|---|"]
    if unacked:
        for mid, snd, rcp, ca, bc in unacked:
            a = age(ca)
            breach = "**ПРОСРОЧЕНО**" if (a is not None and a > SLA_HOURS) else "ok"
            L.append(f"| `{mid}` | {snd} | {rcp} | {a if a is not None else '—'} | "
                     f"{'да' if bc else 'нет'} | {breach} |")
    else:
        L.append("| — нет | — | — | — | — | — |")
    L.append("")

    L += ["## Последние решения (10)", ""]
    if decs:
        for did, ca in decs:
            L.append(f"- `{did}` — {str(ca)[:16]}")
    else:
        L.append("- решений нет")
    L.append("")
    text = "\n".join(L)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"записано: {OUT.relative_to(REPO)} ({len(text.splitlines())} строк)")
    print(f"  proposals ждут: {len(props)} | unacked: {len(unacked)} | решений: {len(decs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
