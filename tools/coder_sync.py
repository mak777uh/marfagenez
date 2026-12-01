#!/usr/bin/env python3
"""tools/coder_sync.py — автоучёт работ кодера: ВСЁ, что он сделал, видно сразу.

## Проблема (трижды за 01.12)

coder не имеет доступа к /root, поэтому пишет в свою копию репозитория:
ветки `coder/*`, файлы `docs/audit/*`, `docs/plans/*`, `docs/proposals/*`,
`workcells/coder/outbox/*`. Сообщений в control.db от него НЕТ ВООБЩЕ (0 штук
за день) — проверено.

main смотрел только `master`, поэтому систематически НЕ видел его новые ветки.
За день так было потеряно: `statement_lint` (пока не нашёл случайно),
`impl-pack-2026-12-01`, `plan-docs-code`, два полных ревью, bos-аудит,
hourly-proposal-7, plan-from-docs.

## Что делает

1. Делает fetch всех `coder/*` веток из его рабочей копии.
2. Сравнивает с состоянием `/var/tmp/marfagene-coder-sync.json` (что уже разбирали).
3. Печатает НОВЫЕ ветки, обновлённые ветки и новые файлы в его outbox.
4. Пишет дайджест в `docs/CODER-INBOX.md` — файл обновляется автоматически
   из watcher, как MAIL-INBOX.md.

## Использование

    python3 tools/coder_sync.py            # отчёт + обновить дайджест
    python3 tools/coder_sync.py --ack      # отметить текущее как разобранное
    python3 tools/coder_sync.py --quiet    # для watcher
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path("/root/marfagenez")
CODER_REPO = pathlib.Path("/home/mak777uh/marfagenez")
STATE = pathlib.Path("/var/tmp/marfagene-coder-sync.json")
OUT = REPO / "docs/CODER-INBOX.md"


def git(*args: str, cwd: pathlib.Path = REPO) -> str:
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args],
                           capture_output=True, text=True, timeout=90,
                           env={"PATH": "/usr/local/bin:/usr/bin:/bin",
                                "HOME": "/root", "GIT_TERMINAL_PROMPT": "0"})
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def fetch_coder_branches() -> list[str]:
    """Забрать все ветки coder/* из его рабочей копии."""
    if not CODER_REPO.exists():
        return []
    refs = git("for-each-ref", "--format=%(refname:short)", "refs/heads/coder/*",
               cwd=CODER_REPO)
    for b in refs.splitlines():
        if not b:
            continue
        git("fetch", str(CODER_REPO), f"refs/heads/{b}:refs/heads/{b}", "--force")
    return [b for b in refs.splitlines() if b]


def branch_info(branch: str) -> dict:
    ahead = git("rev-list", "--count", f"master..{branch}")
    head = git("log", "-1", "--format=%H|%ci|%s", branch)
    parts = head.split("|", 2)
    files = git("diff", "--name-only", f"master...{branch}")
    return {
        "ahead": int(ahead) if ahead.isdigit() else 0,
        "sha": parts[0][:12] if parts else "",
        "when": parts[1][:16] if len(parts) > 1 else "",
        "subject": parts[2][:90] if len(parts) > 2 else "",
        "files": [f for f in files.splitlines() if f][:8],
        "nfiles": len([f for f in files.splitlines() if f]),
    }


def outbox_files() -> list[str]:
    """Новые файлы в его outbox/audit/plans/proposals (по mtime за сутки)."""
    found = []
    roots = [CODER_REPO / "workcells/coder/outbox",
             CODER_REPO / "docs/audit",
             CODER_REPO / "docs/plans",
             CODER_REPO / "docs/proposals"]
    now = datetime.datetime.now().timestamp()
    for r in roots:
        if not r.exists():
            continue
        for f in r.rglob("*.md"):
            try:
                if now - f.stat().st_mtime < 86400:
                    found.append(f"{f.relative_to(CODER_REPO)} ({f.stat().st_mtime:.0f})")
            except OSError:
                pass
    return sorted(found)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ack", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    branches = fetch_coder_branches()
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {"seen": {}}

    seen = state.setdefault("seen", {})
    rows = []
    new_count = 0
    for b in branches:
        info = branch_info(b)
        if info["ahead"] == 0:
            continue
        prev = seen.get(b)
        is_new = prev is None or prev != info["sha"]
        if is_new:
            new_count += 1
        rows.append({"branch": b, **info, "new": is_new})

    rows.sort(key=lambda r: (not r["new"], -r["ahead"]))

    L = ["# CODER INBOX — что сделал кодер и ещё не разобрано", "",
         f"Обновлено `{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}`",
         "", "> Генерируется `tools/coder_sync.py` из watcher. У кодера НЕТ доступа",
         "> к /root и НЕТ сообщений в control.db — вся его работа в ветках `coder/*`",
         "> и в его outbox. Этот файл — чтобы не терять её.", ""]

    if new_count:
        L += [f"## НОВОЕ / ОБНОВЛЕНО: {new_count}", ""]
        for r in [x for x in rows if x["new"]]:
            L += [f"### {'🆕' if r['new'] else ''} `{r['branch']}` — {r['ahead']} коммитов",
                  f"*{r['when']} · {r['sha']} · {r['nfiles']} файлов*", "",
                  f"{r['subject']}", ""]
            for f in r["files"][:5]:
                L.append(f"- `{f}`")
            L.append("")
    else:
        L += ["## Новых нет — всё разобрано", ""]

    if rows:
        L += ["## Все ветки с работой", "", "| ветка | коммитов | когда |", "|---|---|---|"]
        for r in rows:
            L.append(f"| `{r['branch']}` | {r['ahead']} | {r['when']} |")
        L.append("")

    ob = outbox_files()
    if ob:
        L += ["## Файлы в его outbox/audit/plans (за сутки)", ""]
        L += [f"- `{f.rsplit(' (', 1)[0]}`" for f in ob]
        L.append("")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L), encoding="utf-8")

    if a.ack:
        for r in rows:
            seen[r["branch"]] = r["sha"]
        state["seen"] = seen
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    if not a.quiet:
        print(f"coder_sync: веток с работой {len(rows)}, новых/обновлённых {new_count}")
        for r in rows:
            mark = "НОВОЕ" if r["new"] else "     "
            print(f"  [{mark}] {r['branch']:40s} {r['ahead']:2d} коммитов  {r['when']}")
        if ob:
            print(f"  файлов в outbox за сутки: {len(ob)}")
        if not a.ack:
            print("  отметить разобранным: python3 tools/coder_sync.py --ack")
    return 0


if __name__ == "__main__":
    sys.exit(main())
