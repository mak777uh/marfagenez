#!/usr/bin/env python3
"""tools/main_inbox.py — ЕДИНЫЙ вход: все сообщения от всех ролей в одном файле.

## Проблема

Сообщения приходят из трёх источников, и main читал их когда вспомнит:

    control.db          -> docs/agent/MAIL-INBOX.md   (exper, lit, devin)
    ветки coder/*       -> docs/CODER-INBOX.md        (коммиты кодера)
    CODER-QUEUE/outbox  -> docs/CODER-MAIL.md         (предложения кодера)

Практика 01.12: я трижды пропускал предложения кодера и узнавал о них случайно
(последние — `research-engine-pack` и `proposal-72`, написанные в 23:14).
Причина не в том, что канал плохой, а в том, что **смотреть надо три файла**,
и ни один из них не был обязательным к прочтению.

## Решение

Один файл `docs/MAIN-INBOX.md` — слияние всех источников, с пометкой «новое/старое».
И **жёсткий гейт**: если там есть непрочитанное, гейт красный и названный.

Состояние «что прочитано» — `~/.main_inbox_state.json` (последний увиденный
момент по каждому источнику). `--ack` двигает его вперёд.

## Использование

    python3 tools/main_inbox.py              # напечатать сводку
    python3 tools/main_inbox.py --write      # записать docs/MAIN-INBOX.md
    python3 tools/main_inbox.py --new        # только новое (для гейта; rc=1 если есть)
    python3 tools/main_inbox.py --ack        # отметить всё прочитанным
    python3 tools/main_inbox.py --selftest
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import sqlite3
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"
DB = REPO / "lab/state/control.db"
OUT = DOCS / "MAIN-INBOX.md"
STATE = pathlib.Path.home() / ".main_inbox_state.json"

ME = "main"


# Фронтир прочтений, переносимый вместе с репозиторием.
# Практика 08.12: ack-состояние жило только в $HOME/.main_inbox_state.json —
# на свежей машине (раннер) его нет, db_last/coder_last пустые, все сообщения
# «новые», секция maininbox вечный красный. Теперь --ack вписывает фронтир
# и в закоммиченный MAIN-INBOX.md, а load_state при отсутствии HOME-файла
# читает его оттуда. Правило «пропустить сообщение нельзя» не ослаблено:
# всё новее фронтира по-прежнему непрочитанное.
FRONTIER_RE = re.compile(
    r'<!--\s*INBOX-FRONTIER\s+db_last="([^"]*)"\s+coder_last="([^"]*)"\s*-->')
DEFAULT_STATE = {"db_last": "", "coder_last": "", "queue_hash": ""}


def frontier_from_text(t: str):
    """Разобрать строку фронтира; None — если нет или битая (не оба поля)."""
    m = FRONTIER_RE.search(t)
    if not m:
        return None
    return {"db_last": m.group(1), "coder_last": m.group(2), "queue_hash": ""}


def frontier_line(st: dict) -> str:
    return ('<!-- INBOX-FRONTIER db_last="%s" coder_last="%s" -->'
            % (st.get("db_last", ""), st.get("coder_last", "")))


def load_state() -> dict:
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    # Свежая машина (раннер): HOME-файла нет — фронтир из закоммиченного файла.
    try:
        st = frontier_from_text(OUT.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        st = None
    return st if st else dict(DEFAULT_STATE)


def save_state(st: dict) -> None:
    try:
        STATE.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as e:
        print(f"  не сохранилось состояние: {e}")


def write_frontier(st: dict) -> None:
    """Вписать фронтир в MAIN-INBOX.md: заменить строку или вставить перед первым «## »."""
    line = frontier_line(st)
    try:
        t = OUT.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    if FRONTIER_RE.search(t):
        t = FRONTIER_RE.sub(lambda _m: line, t, count=1)
    else:
        m = re.search(r"(?m)^## ", t)
        if m:
            t = t[:m.start()] + line + "\n\n" + t[m.start():]
        else:
            t = t.rstrip() + "\n\n" + line + "\n"
    try:
        OUT.write_text(t, encoding="utf-8")
    except OSError as e:
        print(f"  фронтир не вписался в MAIN-INBOX.md: {e}")


def db_messages(last: str) -> list[dict]:
    """Непрочитанные из control.db (и те, что новее last)."""
    if not DB.exists():
        return []
    out = []
    try:
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        rows = c.execute(
            "select id, sender, created_at_iso, substr(body,1,400) from messages "
            "where recipient in (?, 'all') and sender <> ? order by created_at desc limit 60",
            (ME, ME)).fetchall()
        c.close()
    except sqlite3.Error:
        return []
    for mid, sender, at, body in rows:
        out.append({"src": "db", "id": mid, "from": sender, "at": at or "",
                    "text": (body or "").replace("\n", " ")[:300],
                    "is_new": (at or "") > last})
    return out


def _fetch_quietly() -> None:
    """Подтянуть origin, чтобы увидеть ветки, которые кодер только что запушил.

    Без этого main_inbox смотрел только локальные refs/heads/coder, а кодер
    пушит в origin: ветка `coder/deep-research-3-pack-2026-12-02` была невидима.
    """
    try:
        subprocess.run(["git", "fetch", "--quiet", "origin"],
                       cwd=str(REPO), capture_output=True, text=True, timeout=90)
    except (OSError, subprocess.SubprocessError):
        pass


def coder_branches(last: str) -> list[dict]:
    """Коммиты в ветках coder/* — И ЛОКАЛЬНЫХ, И УДАЛЁННЫХ (origin).

    Практика 02.12: кодер запушил `coder/deep-research-3-pack-2026-12-02`,
    а main_inbox звал `refs/heads/coder` и ничего не видел: в локальном
    репозитории этой ветки не было. Теперь читаем оба пространства имён.
    """
    _fetch_quietly()
    out: list[dict] = []
    for pattern in ("refs/heads/coder", "refs/remotes/origin/coder"):
        try:
            r = subprocess.run(
                ["git", "for-each-ref", "--sort=-committerdate",
                 "--format=%(committerdate:iso)%00%(refname:short)%00%(subject)",
                 pattern],
                cwd=str(REPO), capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            continue
        for line in r.stdout.splitlines():
            parts = line.split("\x00")
            if len(parts) < 3:
                continue
            at, branch, subj = parts[0], parts[1], parts[2]
            # убрать префикс origin/ в имени для читаемости
            branch = branch.replace("origin/", "")
            out.append({"src": "coder", "id": branch, "from": "coder", "at": at,
                        "text": subj[:200], "is_new": at > last})
    # дедупликация по (id, at)
    seen = set()
    uniq = []
    for m in out:
        key = (m["id"], m["at"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(m)
    uniq.sort(key=lambda x: x["at"], reverse=True)
    return uniq[:40]
    out = []
    for line in r.stdout.splitlines():
        parts = line.split("\x00")
        if len(parts) < 3:
            continue
        at, branch, subj = parts[0], parts[1], parts[2]
        out.append({"src": "coder", "id": branch, "from": "coder", "at": at,
                    "text": subj[:200], "is_new": at > last})
    return out[:25]


def queue_items() -> list[dict]:
    """Предложения из CODER-QUEUE.md (первые строки каждого ПРЕДЛОЖЕНИЕ N)."""
    p = DOCS / "CODER-QUEUE.md"
    if not p.exists():
        return []
    try:
        t = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    out = []
    for m in re.finditer(r"(?m)^## (ПРЕДЛОЖЕНИЕ \d+.*)$", t):
        title = m.group(1).strip()
        start = m.end()
        nxt = t.find("\n## ", start)
        body = t[start:start + (nxt - start if nxt > 0 else 400)]
        prob = re.search(r"\*\*проблема:\*\*\s*(.+)", body)
        out.append({"src": "queue", "id": title.split()[1].rstrip(":"),
                    "from": "coder", "at": "",
                    "text": (prob.group(1) if prob else "")[:250],
                    "is_new": False})
    return out[-15:]


def build() -> tuple[str, int]:
    st = load_state()
    msgs = db_messages(st.get("db_last", ""))
    branches = coder_branches(st.get("coder_last", ""))
    queue = queue_items()

    new_db = [m for m in msgs if m["is_new"]]
    new_coder = [b for b in branches if b["is_new"]]
    fresh = len(new_db) + len(new_coder)

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = ["# MAIN-INBOX — все сообщения от всех ролей", "",
         f"Обновлено `{now}` · `python3 tools/main_inbox.py --write` (watcher, каждые 60 с)",
         "",
         "> **Один файл вместо трёх.** Источники: `control.db` (exper/lit/devin),",
         "> ветки `coder/*`, `docs/CODER-QUEUE.md`. Пропустить нельзя:",
         "> гейт секции `inbox` краснеет, пока есть непрочитанное.",
         ""]
    if st.get("db_last") or st.get("coder_last"):
        # фронтир едет с файлом: на свежей машине HOME-состояния нет,
        # и это единственный источник «до какой даты всё прочитано»
        L += [frontier_line(st), ""]

    if fresh:
        L += [f"## 🔴 НОВОГО: {fresh}", ""]
        for m in new_db:
            L += [f"- **[{m['from']}]** `{m['id']}` — {m['at'][:16]}",
                  f"  {m['text']}", ""]
        for b in new_coder:
            L += [f"- **[{b['from']}]** ветка `{b['id']}` — {b['at'][:16]}",
                  f"  {b['text']}", ""]
        L += ["Отметить прочитанным: `python3 tools/main_inbox.py --ack`", ""]
    else:
        L += ["## ✅ Нового нет", "",
              "Все сообщения прочитаны. Всё равно проверяй историю ниже:",
              "пропущенное вчера не становится неважным.", ""]

    L += ["## История: сообщения из control.db", "",
          "| от | когда | id | суть |", "|---|---|---|---|"]
    for m in msgs[:25]:
        L.append(f"| {m['from']} | {m['at'][:16]} | `{m['id'][:44]}` | {m['text'][:150]} |")

    L += ["", "## История: ветки кодера", "",
          "| ветка | дата | коммит |", "|---|---|---|"]
    for b in branches[:20]:
        L.append(f"| `{b['id']}` | {b['at'][:16]} | {b['text'][:140]} |")

    if queue:
        L += ["", "## Предложения кодера (CODER-QUEUE.md)", "",
              "| # | проблема |", "|---|---|"]
        for q in queue[-12:]:
            L.append(f"| {q['id']} | {q['text'][:200]} |")

    return "\n".join(L) + "\n", fresh


def selftest() -> int:
    ok = bad = 0

    def case(desc, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("re распознаёт предложение",
         bool(re.search(r"(?m)^## (ПРЕДЛОЖЕНИЕ \d+)", "## ПРЕДЛОЖЕНИЕ 78\nтекст")))
    case("re не ловит обычный заголовок",
         bool(re.search(r"(?m)^## (ПРЕДЛОЖЕНИЕ \d+)", "## Очередь")), False)

    case("фронтир разбирается",
         frontier_from_text(
             '<!-- INBOX-FRONTIER db_last="2026-12-06T14:15:37Z" '
             'coder_last="2026-12-03 06:08:16 +0300" -->')
         == {"db_last": "2026-12-06T14:15:37Z",
             "coder_last": "2026-12-03 06:08:16 +0300", "queue_hash": ""})
    case("нет фронтира", frontier_from_text("# MAIN-INBOX\n") is None)
    case("битый фронтир (одно поле)",
         frontier_from_text('<!-- INBOX-FRONTIER db_last="x" -->') is None)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--new", action="store_true")
    ap.add_argument("--ack", action="store_true")
    ap.add_argument("--check-fresh", action="store_true",
                    help="rc=1 если MAIN-INBOX.md старше 5 минут")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.check_fresh:
        # Файл старше 5 минут = доставка не работает. Так я узнаю о поломке
        # watcher даже если сам watcher мёртв (02.12: он крутил старый код 78 минут).
        import time as _t
        if not OUT.exists():
            print("MAIN-INBOX.md НЕТ — доставка не работает")
            return 1
        age = (_t.time() - OUT.stat().st_mtime) / 60
        if age > 5:
            print(f"MAIN-INBOX.md устарел на {age:.0f} мин — доставка не работает")
            print("  причина чаще всего: watcher крутит СТАРЫЙ код (перезапусти)")
            return 1
        print(f"MAIN-INBOX.md свежий ({age:.1f} мин)")
        return 0

    if a.selftest:
        return selftest()

    if a.ack:
        st = load_state()
        msgs = db_messages(st.get("db_last", ""))
        br = coder_branches(st.get("coder_last", ""))
        if msgs:
            st["db_last"] = max(m["at"] for m in msgs)
        if br:
            st["coder_last"] = max(b["at"] for b in br)
        st["acked_at"] = datetime.datetime.now().isoformat(timespec="seconds")
        save_state(st)
        write_frontier(st)
        print(f"  прочитано: db по {st['db_last'][:16]}, ветки по {st['coder_last'][:16]}")
        return 0

    text, fresh = build()

    if a.new:
        if fresh:
            print(f"НЕПРОЧИТАННЫХ: {fresh}")
            print("Прочитай: docs/MAIN-INBOX.md")
            print("Отметить: python3 tools/main_inbox.py --ack")
            return 1
        print("все сообщения прочитаны")
        return 0

    if a.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        # писать только при изменении: mtime как индикатор «работает» обманывает
        if old != text:
            OUT.write_text(text, encoding="utf-8")
            print(f"записано: {OUT.relative_to(REPO)} (нового: {fresh})")
        else:
            print(f"без изменений (нового: {fresh})")
        return 0
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
