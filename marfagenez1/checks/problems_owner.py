#!/usr/bin/env python3
"""Открытая запись `PROBLEMS.md` обязана иметь владельца, а id — быть уникальным.

Зачем этот прибор существует.

1. Десять открытых записей жили без владельца (`M-72`, аудит 04.12): запись без
   имени не закрывается никогда, потому что закрывать её некому. Владелец,
   названный в прозе («Владелец — main»), машиной не читается и в счёте не
   участвует — поэтому поле обязано быть отдельной строкой со словарным
   значением.
2. `P-019` существовал дважды: `Tempfile финализации` (fixed) и `RLIMIT_AS`
   (open). Один id на две разные проблемы — ссылаться на него нельзя, а
   `grep P-019` даёт два ответа. Это поймано аудитом вручную; здесь — правилом.

Правила:

  1. `### P-NNN.` встречается в файле один раз.
  2. Открытая запись (`**Статус:** open…`) содержит `- **Владелец:** <роль>`,
     роль из словаря, комбинация через `+`.
  3. Закрытая запись (`fixed`, `отвечен`, `снят`) владельца не требует: у неё
     владелец — тот, кто закрыл, и он назван в тексте.

`--selftest` проверяет обе стороны: чистое зелёное, три подложенных дефекта
(нет владельца, роль вне словаря, повтор id), закрытая без владельца и
комбинация ролей через `+`.

Чтение статуса с цикла 1441 (P-223) общее с `problems_closure.py`: модуль
`checks/problems_status.py` — первая ЯКОРЁННАЯ строка `- **Статус:**` и отдельное
слово `open` в её тексте. Собственных регулярных выражений для статуса здесь
больше нет: одинаковый open-set у обоих приборов — машинно проверяемое
свойство (кросс-парсерный selftest), а не договорённость.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import problems_status  # noqa: E402  общее чтение статуса записи (P-223)

REPO = pathlib.Path(__file__).resolve().parents[1]
PROBLEMS = pathlib.Path("docs") / "PROBLEMS.md"

ROLES = ("main", "code", "experiments", "lit", "owner")
ID_RE = re.compile(r"^### (P-\d{3})\.")
OWNER_RE = re.compile(r"^-\s+\*\*Владелец:\*\*\s*(.+?)\s*$")


def entries(text: str) -> list[dict]:
    """Записи файла: id, номер строки заголовка, тело."""
    out: list[dict] = []
    current: dict | None = None
    for lineno, line in enumerate(text.splitlines(), 1):
        match = ID_RE.match(line)
        if match:
            current = {"id": match.group(1), "line": lineno, "body": []}
            out.append(current)
            continue
        if current is not None:
            current["body"].append(line)
    for entry in out:
        entry["status"] = _status(entry["body"])
        entry["owner"] = _owner(entry["body"])
    return out


def _status(body: list[str]) -> str:
    """Статус записи — по общему модулю (P-223): первая якорённая строка маркера."""
    return problems_status.extract_status(body)


def _owner(body: list[str]) -> str:
    for line in body:
        match = OWNER_RE.match(line.strip())
        if match:
            return match.group(1)
    return ""


def is_open(status: str) -> bool:
    """Открытость — по общему модулю (P-223), чтобы open-set совпал с closure."""
    return problems_status.is_open(status)


def check_text(text: str) -> list[str]:
    problems: list[str] = []
    items = entries(text)
    if not items:
        return [f"{PROBLEMS.as_posix()}: не найдено ни одной записи `### P-NNN.`"]

    seen: dict[str, int] = {}
    for entry in items:
        if entry["id"] in seen:
            problems.append(
                f"{entry['id']}: id повторён (строки {seen[entry['id']]} и {entry['line']}) — "
                "один id на две проблемы, ссылаться нельзя")
        else:
            seen[entry["id"]] = entry["line"]

    open_count = 0
    for entry in items:
        if not is_open(entry["status"]):
            continue
        open_count += 1
        owner = entry["owner"]
        if not owner:
            problems.append(
                f"{entry['id']} (строка {entry['line']}): открытая запись без `- **Владелец:**` — "
                "закрывать её некому")
            continue
        roles = [r.strip() for r in owner.replace(",", "+").split("+") if r.strip()]
        for role in roles:
            if role not in ROLES:
                problems.append(
                    f"{entry['id']}: владелец «{role}» вне словаря {ROLES}")

    if open_count == 0:
        problems.append("в файле нет ни одной открытой записи — это не состояние, а потеря")
    return problems


def measure(root: pathlib.Path) -> dict:
    path = root / PROBLEMS
    if not path.is_file():
        return {"entries": 0, "open": 0, "problems": [f"{PROBLEMS.as_posix()} отсутствует"]}
    text = path.read_text(encoding="utf-8", errors="replace")
    items = entries(text)
    return {
        "entries": len(items),
        "open": sum(1 for e in items if is_open(e["status"])),
        "problems": check_text(text),
    }


def check(root: pathlib.Path, as_json: bool = False) -> int:
    import json

    result = measure(root)
    rc = 1 if result["problems"] else 0
    if as_json:
        print(json.dumps({**result, "rc": rc}, ensure_ascii=False, sort_keys=True))
        return rc
    print(f"записи PROBLEMS: {result['entries']}; открытых: {result['open']}")
    for problem in result["problems"]:
        print(f"  WRONG {problem}")
    if result["problems"]:
        print(f"РАСХОЖДЕНИЙ: {len(result['problems'])}")
        return rc
    print("Владельцы: у каждой открытой записи есть имя из словаря, id не повторяются.")
    return rc


HEAD = "### P-001. первая проблема\n- **Статус:** open. План.\n- **Владелец:** main\n"


def selftest() -> int:
    ok = bad = 0

    def chk(name: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "docs").mkdir(parents=True)

        def run(body: str) -> int:
            (root / PROBLEMS).write_text(body, encoding="utf-8")
            return check(root)

        chk("чистая запись с владельцем — зелено", run(HEAD) == 0)

        chk("нет владельца — красное",
            run("### P-001. одна\n- **Статус:** open. План.\n") == 1)

        chk("роль вне словаря — красное",
            run("### P-001. одна\n- **Статус:** open.\n- **Владелец:** кто-нибудь\n") == 1)

        chk("повтор id — красное",
            run(HEAD + "\n### P-001. вторая, с тем же номером\n- **Статус:** open.\n- **Владелец:** main\n") == 1)

        chk("закрытая без владельца — зелено",
            run(HEAD + "\n### P-002. починена\n- **Статус:** fixed 03.12.\n") == 0)

        chk("`_close_open_submissions` в статусе — не открытая запись",
            run(HEAD + "\n### P-002. починена\n- **Статус:** fixed 04.12. В `cancel_task` добавлен `_close_open_submissions`.\n") == 0)

        chk("комбинация ролей через плюс — зелено",
            run("### P-001. одна\n- **Статус:** open.\n- **Владелец:** main + code\n") == 0)

        chk("частично open с владельцем — зелено (запись открыта)",
            run("### P-001. одна\n- **Статус:** частично open: остаток — ждёт артефакта.\n- **Владелец:** main\n") == 0)

        chk("смешанный fixed … open с владельцем — зелено (открытая часть доминирует)",
            run("### P-001. одна\n- **Статус:** измерение — fixed 03.12, вопрос о приборе — open.\n- **Владелец:** main\n") == 0)

        chk("маркер в середине строки «Что:» — не статус (якорение, P-223)",
            run("### P-001. одна\n- **Что:** closure требует `**Статус:**` сразу followed by `open`.\n- **Статус:** fixed 04.12.\n"
                "### P-002. открытая\n- **Статус:** open.\n- **Владелец:** main\n") == 0)

        chk("строка истории с литералом маркера — не статус",
            run("### P-001. одна\n- **История статусов:** ранее: «**Статус:** open (snapshot)».\n"
                "### P-002. открытая\n- **Статус:** open.\n- **Владелец:** main\n") == 0)

        # Кросс-парсерная эквивалентность (P-223): один fixture обязан давать
        # одинаковый open-set у owner и closure.
        import problems_closure as _pc  # лениво: только selftest
        fixture = (
            "### P-001. обычная\n- **Статус:** open. План.\n- **Владелец:** main\n"
            "### P-002. частично\n- **Статус:** частично open: остаток.\n- **Владелец:** main\n"
            "### P-003. смешанный\n- **Статус:** измерение — fixed, вопрос — open.\n- **Владелец:** main\n"
            "### P-004. не-статус\n- **Статус:** fixed 04.12. Добавлен `_close_open_submissions`.\n"
            "### P-005. mid-line\n- **Что:** маркер `**Статус:**` в середине, слово open.\n- **Статус:** fixed 05.12.\n"
            "### P-006. история\n- **Статус:** fixed 06.12.\n- **История статусов:** ранее: «**Статус:** open».\n"
        )
        owner_set = {e["id"] for e in entries(fixture) if is_open(e["status"])}
        closure_set = {pid for pid, r in _pc.parse_problems(fixture).items() if r["open"]}
        chk("open-set owner == open-set closure на fixture с edge-cases",
            owner_set == closure_set == {"P-001", "P-002", "P-003"})

        (root / PROBLEMS).unlink()
        chk("файла нет — красное", check(root) == 1)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="владельцы и уникальность id в PROBLEMS.md")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    return check(REPO, args.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
