#!/usr/bin/env python3
"""tools/inbox_sync.py — автодоставка почты ВСЕХ агентов в файлы.

## Проблема (01.12, цена: сутки)

У main висело 19 непрочитанных, среди них ROOT CAUSE бут-лупа WSL. main в это
время чинил следствия. tools/inbox.py существовал, но его никто не вызывал:
инструмент без вызова равен отсутствию инструмента.

inbox_gate.py краснеет при непрочитанных — но проверку запускает main, то есть
работает ровно тогда, когда main вспомнил. Это не механизм.

## Что делает

1) Обновляет /root/marfagenez/docs/agent/MAIL-INBOX.md — дайджест непрочитанного
   по ВСЕМ агентам.
2) Обновляет персональные файлы для тех, у кого нет доступа к /root
   (coder -> /home/mak777uh/marfagenez/docs/CODER-MAIL.md).
3) Пишет строку в /var/log/inbox-sync.log даже при --quiet, чтобы было видно,
   что механизм жив.

Вызывается АВТОМАТИЧЕСКИ из watcher'а моста каждые 60 с. Не по просьбе.

## Защита от лишних записей

watcher зовёт каждые 60 с. _write_if_changed пишет только если содержимое
изменилось — иначе диск гонялся бы впустую 1440 раз в сутки.

## Псевдо-доставка

main получает свои же рассылки при recipient='all'. Это дефект: отправителю не
надо показывать своё сообщение. Отсеиваем по sender.

    python3 tools/inbox_sync.py            # обновить дайджест
    python3 tools/inbox_sync.py --quiet    # без вывода (для watcher)
"""
from __future__ import annotations

import argparse
import datetime
import pathlib
import sqlite3
import sys

REPO = pathlib.Path("/root/marfagenez")
DB = REPO / "lab/state/control.db"
OUT = REPO / "docs/agent/MAIL-INBOX.md"
LOG = pathlib.Path("/var/log/inbox-sync.log")
AGENTS = ("main", "coder", "exper", "lit")
# у кого нет доступа к /root — тому нужен файл в его копии
MIRROR = {"coder": pathlib.Path("/home/mak777uh/marfagenez/docs/CODER-MAIL.md")}


def fetch(db: str, agent: str) -> list[tuple]:
    """Непрочитанные для agent, БЕЗ его собственных сообщений."""
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = c.execute(
        """select m.id, m.sender, m.kind, m.severity, m.created_at_iso,
                  substr(m.body, 1, 400), coalesce(m.blocks_claim, 0)
             from messages m
        left join message_receipts r on r.message_id = m.id and r.agent_id = ?
            where m.recipient in (?, 'all')
              and r.read_at is null
              and m.sender <> ?
         order by m.created_at_iso""",
        (agent, agent, agent),
    ).fetchall()
    c.close()
    return rows


def _write_if_changed(path: pathlib.Path, text: str) -> bool:
    """Писать только при изменении: watcher зовёт каждые 60 с."""
    try:
        if path.exists() and path.read_text(encoding="utf-8") == text:
            return False
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def render_single(agent: str, rows: list[tuple]) -> str:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if not rows:
        return f"# ПОЧТА: {agent}\n\nОбновлено `{now}` · **непрочитанных нет**\n"
    L = [f"# ПОЧТА: {agent}", "",
         f"Обновлено `{now}` · непрочитанных: **{len(rows)}**", "",
         "> Генерируется `tools/inbox_sync.py` автоматически (watcher, каждые 60 с).",
         f"> Руками не править. Прочитать: `python3 tools/inbox.py --agent {agent}`",
         "", "---", ""]
    for mid, snd, kind, sev, ca, body, bc in rows:
        flag = "БЛОКИРУЕТ CLAIM" if bc else sev
        L += [f"## `{mid}`",
              f"*от **{snd}**, {str(ca)[:16]}, {kind}/{flag}*", "",
              body.strip(), "", "---", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DB))
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    total = 0
    counts: dict[str, int] = {}
    changed_any = False
    parts = ["# ПОЧТА ВСЕХ АГЕНТОВ", "",
             f"Обновлено `{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}`", "",
             "> Генерируется `tools/inbox_sync.py` из watcher'а моста каждые 60 с.",
             "> Автодоставка: не зависит от того, вспомнил ли кто-то проверить.", ""]

    for agent in AGENTS:
        try:
            rows = fetch(a.db, agent)
        except sqlite3.Error as e:
            parts += [f"## {agent}", f"ошибка чтения БД: {e}", ""]
            counts[agent] = -1
            continue
        counts[agent] = len(rows)
        total += len(rows)
        status = "чисто" if not rows else f"**{len(rows)} непрочитанных**"
        parts += [f"## {agent} — {status}", ""]
        for mid, snd, kind, sev, ca, body, bc in rows:
            first = body.strip().splitlines()[0][:160] if body.strip() else ""
            parts += [f"- `{mid}` от {snd} ({str(ca)[:16]})", f"  > {first}"]
        parts.append("")

    # персональные файлы (у кого нет доступа к /root)
    for agent, path in MIRROR.items():
        try:
            rows = fetch(a.db, agent)
        except sqlite3.Error:
            continue
        if path.parent.exists() and _write_if_changed(path, render_single(agent, rows)):
            changed_any = True

    if _write_if_changed(OUT, "\n".join(parts)):
        changed_any = True

    # лог: пишется ВСЕГДА, чтобы видеть, что механизм жив
    stamp = datetime.datetime.now().strftime("%H:%M:%S")
    state = "changed" if changed_any else "same"
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"{stamp} total={total} {state} "
                    + " ".join(f"{k}={v}" for k, v in counts.items()) + "\n")
    except OSError:
        pass

    if not a.quiet:
        print(f"inbox_sync: {'обновлено' if changed_any else 'без изменений'} · "
              f"непрочитанных всего {total}")
        for agent, n in counts.items():
            if n:
                print(f"  {agent}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
