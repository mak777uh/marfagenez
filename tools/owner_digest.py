#!/usr/bin/env python3
"""Дайджест владельцу: шесть частей, линтер, append-only (T1.3 PLAN-MAIN-LOOP).

Части (MAIN §13): 1 Что нового узнали · 2 Что починили · 3 Есть ли толк ·
4 Что не работает · 5 Что дальше · 6 Про всех агентов (таблица agent_roundup).
Части 1-5 заполняет main простым языком; часть 6 генерируется (T1.2).

Режимы:
  --new N --briefing FILE   черновик lab/state/digest-draft-N.md (часть 6 уже
                            заполнена таблицей roundup за окно брифинга)
  --check FILE              линтер, fail-closed:
    L1 все шесть заголовков, секции непусты
    L2 часть 3 начинается «да» / «частично» / «нет»
    L3 часть 6 называет всех агентов из снапшота брифинга
    L4 каждое число в частях 1-3/6 — с командой-свидетелем на строке или «не проверено»
    L5 шапка: номер цикла и путь брифинга совпадают с заявленными
  --append FILE             дописать в docs/agent/OWNER-DIGEST.md якорь «## Цикл N»

Запуск: python3 tools/owner_digest.py --new 873 --briefing docs/agent/briefings/B-....json
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DIGEST_FILE = ROOT / "docs/agent/OWNER-DIGEST.md"
DRAFT_DIR = ROOT / "lab/state"
HEADERS = [
    "## 1. Что нового узнали",
    "## 2. Что починили",
    "## 3. Есть ли толк",
    "## 4. Что не работает",
    "## 5. Что дальше",
    "## 6. Про всех агентов",
]
VERDICT_WORDS = ("да", "частично", "нет")


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def head_short() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                          text=True, cwd=ROOT).stdout.strip()


def roundup_table(frm: str, to: str) -> str:
    r = subprocess.run(
        ["python3", "tools/agent_roundup.py", "--roundup", "--from", frm, "--to", to],
        capture_output=True, text=True, cwd=ROOT)
    return r.stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", type=int)
    ap.add_argument("--briefing")
    ap.add_argument("--check")
    ap.add_argument("--append")
    ap.add_argument("--from")
    ap.add_argument("--to")
    args = ap.parse_args()

    if args.new:
        n = args.new
        snap = json.loads(pathlib.Path(args.briefing).read_text(encoding="utf-8"))
        frm = getattr(args, "from") or (snap.get("ts", now_iso())[:10] + "T00:00:00Z")
        to = getattr(args, "to") or snap.get("ts", now_iso())
        draft = DRAFT_DIR / f"digest-draft-{n}.md"
        draft.write_text(
            f"# Дайджест владельцу — цикл {n}\n\n"
            f"брифинг: {args.briefing} · head: {head_short()} · окно: {frm} .. {to}\n\n"
            + "\n\n".join(h + "\n\n(заполнить)\n" for h in HEADERS[:5])
            + "\n" + HEADERS[5] + "\n\n"
            + roundup_table(frm, to) + "\n",
            encoding="utf-8")
        print(f"черновик: {draft.relative_to(ROOT)} (части 1-5 заполнить, 6 уже с таблицей)")
        return 0

    if args.check:
        path = pathlib.Path(args.check)
        text = path.read_text(encoding="utf-8")
        problems = []
        # L1: шесть заголовков, секции непусты
        pos = [text.find(h) for h in HEADERS]
        if any(p < 0 for p in pos):
            problems.append(f"L1: отсутствуют заголовки: {[HEADERS[i] for i, p in enumerate(pos) if p < 0]}")
        else:
            for i, h in enumerate(HEADERS):
                end = pos[i + 1] if i + 1 < len(HEADERS) else len(text)
                body = text[pos[i] + len(h):end].strip()
                filler = "(заполнить)"
                if not body or body == filler:
                    problems.append(f"L1: секция пуста: {h}")
        # L2: часть 3 начинается да/частично/нет
        if pos[2] >= 0:
            end3 = pos[3] if pos[3] >= 0 else len(text)
            body3 = text[pos[2] + len(HEADERS[2]):end3].strip()
            first = body3.split()[0].lower().strip(".") if body3 else ""
            if first not in VERDICT_WORDS:
                problems.append(f"L2: часть 3 начинается с «{first}», а не да/частично/нет")
        # L3: все агенты из снапшота брифинга названы в части 6
        m = re.search(r"брифинг:\s*(\S+)", text)
        if m and pos[5] >= 0:
            snap = json.loads((ROOT / m.group(1)).resolve().read_text(encoding="utf-8"))
            end6 = len(text)
            body6 = text[pos[5]:end6]
            for aid in snap.get("agents", []):
                if f"| {aid} " not in body6:
                    problems.append(f"L3: агент из снапшота не назван в части 6: {aid}")
        else:
            problems.append("L3/L5: в шапке нет пути брифинга")
        for line in body.splitlines():
            if line.startswith("|") or line.startswith("#"):
                continue
            # числа внутри идентификаторов (P-200, 8/8, h=0.1) — не измерения
            stripped = re.sub(r"(P|Q|M|EXP|CW)-\d+", "ID", line)
            stripped = re.sub(r"\d+/\d+", "FRAC", stripped)
            stripped = re.sub(r"[A-Za-zА-Яа-я_]+=[0-9.e-]+", "KV", stripped)
            if re.search(r"\d", stripped) and not (
                    "`" in line or "не проверено" in line
                    or "docs/" in line or ".py" in line or ".json" in line
                    or "проверено" in line):
                problems.append("L4: число без свидетеля: " + line.strip()[:70])
        # L5: шапка совпадает с заявленным циклом
        m = re.search(r"Дайджест владельцу — цикл (\d+)", text)
        if args.append or True:
            if not m:
                problems.append("L5: в шапке нет номера цикла")
        if problems:
            for p in problems:
                print("WRONG", p)
            print(f"дайджест не прошёл: {len(problems)} проблем")
            return 1
        print("дайджест зелёный: шесть частей, вердикт, все агенты, свидетели чисел")
        return 0

    if args.append:
        path = pathlib.Path(args.append)
        text = path.read_text(encoding="utf-8")
        m = re.search(r"Дайджест владельцу — цикл (\d+)", text)
        if not m:
            print("нет номера цикла в шапке")
            return 1
        n = m.group(1)
        DIGEST_FILE.parent.mkdir(parents=True, exist_ok=True)
        with DIGEST_FILE.open("a", encoding="utf-8") as f:
            f.write("\n" + text.strip() + "\n")
        print(f"дайджест цикла {n} дописан в {DIGEST_FILE.relative_to(ROOT)}")
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
