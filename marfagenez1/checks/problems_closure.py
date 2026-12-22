"""Открытая запись, у которой уже есть коммит «fixed», — это не долг, а забытая запись.

Зачем прибор. `docs/PROBLEMS.md` держит 47 открытых записей, и 26 из них названы коммитами.
Часть коммитов прямо говорит «fixed» (P-160, P-170, P-143, P-139, P-141, P-171 …), то есть
работа сделана, а запись осталась открытой. Такой список перестаёт быть очередью: по нему
нельзя понять, что действительно осталось. Прибор различает три случая:

    R1  открытая запись названа коммитом, в заголовке которого есть метка исправления
        (`fixed|fix|закрыт|исправлен|closed|решён`) — КРАСНО, поимённо: исправление записано,
        запись открыта
    R2  открытая запись просто названа коммитом (обсуждение, разбор, новая задача) — считается,
        печатается, но не краснеет: это не долг гейта, это очередь чтения
    R3  число «названных» записей сверяется с потолком `NAMED_LIMIT`, который опускается только
        вниз: очередь не должна расти молча

Чтение статуса с цикла 1441 (P-223) общее с `problems_owner.py`: модуль
`checks/problems_status.py` — первая ЯКОРЁННАЯ строка `- **Статус:**` и отдельное
слово `open` в её тексте. Прежний поиск по ВСЕМУ блоку удалён: строки истории
и маркеры в середине строки статусом больше не являются, поэтому open-set
обоих приборов совпадает машинно (кросс-парсерный selftest ниже).

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего (нет файла или истории).

Usage:
    python3 checks/problems_closure.py
    python3 checks/problems_closure.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import problems_status  # noqa: E402  общее чтение статуса записи (P-223)

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBLEMS = ROOT / "docs" / "PROBLEMS.md"

#: Измерено 06.12.2026: открытых записей 45, из них названы коммитами 29 (после закрытия
#: P-160 и P-170). Потолок опускается только вниз.
#: МЕРА СМЕНИЛАСЬ в цикле 970: считается по ВСЕЙ истории, а не по окну 600 коммитов.
#: Причина: окно сдвигается само, и число падало от наших же коммитов, не от работы
#: над очередью — прибор требовал опускать потолок через каждый коммит (циклы 969/970).
#: Поэтому 22 — это ИЗМЕРЕНИЕ НОВОЙ меры на коммите цикла 970, а не подъём старого
#: потолка 9 (9 было «названных в последних 600 коммитах», 22 — «названных когда-либо»).
#: Дальше правило прежнее: только вниз, и вверх краснит.
NAMED_LIMIT = 19  # 08.12 цикл 1005: P-002 закрыт (ветки в архив-теги, решение владельца)  # 08.12 цикл 1004: P-128, P-129 закрыты (MAP-FIX)  # 20.12 цикл 1443: P-202 закрыт (прибор apply_patch + patch_receipts в preflight, evidence в карточке); named 20 -> 19 по факту, храповик вниз
#: Красным было бы «закрой всё», но закрытие требует ПРОВЕРКИ, что исправление держится, —
#: это отдельная работа, а не переименование статуса. Поэтому просрочка ограничена числом,
#: которое опускается только вниз: 10 измерено 06.12.2026, после закрытия P-160 и P-170 — 8.
STALE_LIMIT = 0  # измерено 06.12.2026: 2; цикл 878: 1 — закрыты P-141 и P-200
#: Сколько коммитов смотреть назад: очередь — про недавнюю работу, а не про всю историю.
HISTORY = 600

ID_RE = re.compile(r"^###\s+(P-\d+)\.", re.MULTILINE)
FIX_MARK = re.compile(r"(?i)\b(fixed|fix|закрыт[оаы]?|исправлен[оаы]?|closed|решён[оаы]?)\b")
MAX_NAMED = 8


def parse_problems(text: str) -> dict[str, dict]:
    """`P-NNN` -> {title, open}."""
    out: dict[str, dict] = {}
    matches = list(ID_RE.finditer(text))
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[start:end]
        status = problems_status.extract_status(block.splitlines())
        out[match.group(1)] = {
            "title": block.splitlines()[0][:90],
            "open": problems_status.is_open(status),
            "status": status,
            "body": block,
        }
    return out


def commit_subjects(root: pathlib.Path, history: int) -> list[tuple[str, str]]:
    """`history > 0` — окно последних коммитов, `history <= 0` — вся история.

    Окно нужно там, где важно «что происходит сейчас» (просрочка: открытая
    запись против недавнего коммита «fix»). Для СЧЁТА названных окно неверно:
    оно сдвигается само, и число падает от наших же коммитов, а не от работы над
    очередью. Ровно этот дефект прибор и показал в циклах 969/970: он требовал
    опускать потолок через каждый коммит, хотя ни одна запись не закрывалась.
    """
    args = ["git", "-C", str(root), "log", "--format=%h\t%s"]
    if history > 0:
        args.append(f"-{history}")
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode != 0:
        return []
    rows = []
    for line in proc.stdout.splitlines():
        if "\t" in line:
            sha, subject = line.split("\t", 1)
            rows.append((sha, subject))
    return rows


def names(subject: str, problem_id: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9])" + re.escape(problem_id) + r"(?![0-9])", subject) is not None


def judge(problems: dict[str, dict], commits: list[tuple[str, str]],
          limit: int = NAMED_LIMIT, stale_limit: int = STALE_LIMIT,
          named_commits: list[tuple[str, str]] | None = None) -> tuple[list[str], dict]:
    """`commits` — окно для просрочки; `named_commits` — база для счёта названных.

    По умолчанию обе роли играет один список (так работают selftest-кейсы).
    """
    if named_commits is None:
        named_commits = commits
    window_shas = {sha for sha, _subject in commits}
    errors: list[str] = []
    notes: list[str] = []
    stale = []
    named = []
    for pid, record in sorted(problems.items()):
        if not record["open"]:
            continue
        hits = [(sha, subject) for sha, subject in named_commits if names(subject, pid)]
        # Коммит-создатель записи (назван в «Открыл: … коммит <sha8>») — это
        # регистрация дефекта, а не притязание на исправление: не считаем.
        opened = re.search(r"Открыл:[^\n]*коммит\w*\s+([0-9a-f]{8})", record.get("body", ""))
        if opened:
            hits = [(sha, subject) for sha, subject in hits if not sha.startswith(opened.group(1))]
        if not hits:
            continue
        named.append(pid)
        # Просрочка — про НЕДАВНИЙ коммит об исправлении, поэтому она смотрится
        # только в окне; счёт названных — по всей истории. Разные вопросы, разные базы.
        recent_hits = [(sha, subject) for sha, subject in hits if sha in window_shas]
        fixed_by = [(sha, subject) for sha, subject in recent_hits if FIX_MARK.search(subject)]
        if fixed_by:
            sha, subject = fixed_by[0]
            stale.append(f"{pid}: открыта, а коммит {sha} говорит об исправлении — «{subject[:80]}»")
    notes.extend(stale[:MAX_NAMED])
    if len(stale) > MAX_NAMED:
        notes.append(f"… и ещё {len(stale) - MAX_NAMED} таких записей")
    if len(stale) > stale_limit:
        errors.append(f"просроченных записей {len(stale)} > потолка {stale_limit} — "
                      f"исправление записано, а запись не проверена и не закрыта")
    elif len(stale) < stale_limit:
        errors.append(f"просроченных записей {len(stale)} < потолка {stale_limit} — "
                      f"потолок обязан опуститься до {len(stale)} (только вниз)")
    if len(named) > limit:
        errors.append(f"открытых записей, названных коммитами: {len(named)} > потолка {limit} — стало хуже")
    elif len(named) < limit:
        errors.append(f"открытых записей, названных коммитами: {len(named)} < потолка {limit} — "
                      f"потолок обязан опуститься до {len(named)} (только вниз)")
    return errors, notes, {"open": sum(1 for r in problems.values() if r["open"]),
                           "named": len(named), "failed": len(stale), "limit": limit,
                           "stale_limit": stale_limit}


def run() -> tuple[int, str]:
    if not PROBLEMS.is_file():
        return 3, "problems_closure: проверять нечего — нет docs/PROBLEMS.md"
    commits = commit_subjects(ROOT, HISTORY)
    if not commits:
        return 3, "problems_closure: проверять нечего — нет истории git"
    problems = parse_problems(PROBLEMS.read_text(encoding="utf-8"))
    errors, notes, stats = judge(problems, commits, named_commits=commit_subjects(ROOT, 0))
    lines = [f"записей {len(problems)}, открытых {stats['open']}, названы коммитами {stats['named']} "
             f"(потолок {stats['limit']}), из них с меткой исправления {stats['failed']} "
             f"(потолок просрочки {stats['stale_limit']})"]
    lines.extend("  очередь: " + note for note in notes)
    if errors:
        lines.append(f"КРАСНОЕ: нарушений {len(errors)}")
        lines.extend("  " + message for message in errors)
        return 1, "\n".join(lines)
    lines.append("problems_closure: зелено — просроченных записей не больше потолка, и он опускается "
                 "по мере проверки")
    return 0, "\n".join(lines)


def selftest() -> int:
    import tempfile

    failures = []
    commits = [
        ("aaa111", "P-001 fixed: the wrapper asks the metric"),
        ("bbb222", "P-002: разбор записи, закрытия нет"),
        ("ccc333", "docs: карточки рабочих больше не держат правила main (P-003)"),
    ]
    problems = {
        "P-001": {"title": "open + fixed", "open": True},
        "P-002": {"title": "open + named", "open": True},
        "P-003": {"title": "open + named", "open": True},
        "P-004": {"title": "closed + fixed", "open": False},
    }
    text = "\n".join(
        f"### {pid}. {rec['title']}\n\n- **Статус:** {'open' if rec['open'] else 'fixed deadbeef'}.\n"
        for pid, rec in problems.items())
    cases = [
        ("просрочка не больше потолка — зелено", text, 3, 1, 3, 0),
        ("просрочка больше потолка — красное", text, 3, 0, 3, 1),
        ("просрочка меньше потолка — потолок обязан опуститься", text, 3, 2, 3, 1),
        ("пустой реестр — зелено", "### P-500. пусто\n\n- **Статус:** open.\n", 0, 0, 0, 0),
        ("потолок «названных» ниже факта — красное", text, 0, 1, 3, 1),
    ]
    for title, case_text, limit, stale_limit, expected_named, expected_code in cases:
        parsed = parse_problems(case_text)
        errors, _notes, stats = judge(parsed, commits, limit, stale_limit)
        code = 0 if not errors else 1
        ok = stats["named"] == expected_named and code == expected_code
        print(f"  {'ok' if ok else 'ПРОВАЛ':12s} {title}")
        if not ok:
            failures.append(f"{title}: named={stats['named']}, code={code}, errors={errors}")
    # Счёт названных не зависит от окна просрочки: запись, названная только старым
    # коммитом ВНЕ окна, всё равно считается названной. Иначе потолок «поедет» от
    # наших же коммитов, а не от работы над очередью — дефект циклов 969/970.
    # В окне — только «спокойный» коммит (слово «закрыт» в заголовке сделало бы
    # запись просроченной: FIX_MARK ищет «закрыт» внутри «закрытия»).
    window_only_p002 = [("eee555", "P-002: обсуждение очереди чтения")]
    errors, _notes, stats = judge(
        parse_problems(text), window_only_p002, 3, 0,
        named_commits=commits + [("ddd444", "P-002: ещё одно обсуждение")])
    ok = stats["named"] == 3 and not errors
    print(f"  {'ok' if ok else 'ПРОВАЛ':12s} счёт названных не зависит от окна просрочки")
    if not ok:
        failures.append(f"окно: named={stats['named']}, errors={errors}")

    # P-223: единое чтение статуса — edge-cases и совпадение с owner.
    edge = (
        "### P-001. обычная\n\n- **Статус:** open.\n"
        "### P-002. частично\n\n- **Статус:** частично open: остаток.\n"
        "### P-003. смешанный\n\n- **Статус:** измерение — fixed 03.12, вопрос — open.\n"
        "### P-004. не-статус\n\n- **Статус:** fixed 04.12. Добавлен `_close_open_submissions`.\n"
        "### P-005. mid-line\n\n- **Что:** маркер `**Статус:**` в середине, слово open.\n- **Статус:** fixed 05.12.\n"
        "### P-006. история\n\n- **Статус:** fixed 06.12.\n- **История статусов:** ранее: «**Статус:** open».\n"
    )
    got_edge = {pid for pid, r in parse_problems(edge).items() if r["open"]}
    want_edge = {"P-001", "P-002", "P-003"}
    ok = got_edge == want_edge
    print(f"  {'ok' if ok else 'ПРОВАЛ':12s} edge-cases статуса (частично/смешанный/mid-line/история)")
    if not ok:
        failures.append(f"edge: got={sorted(got_edge)}")

    import problems_owner as _po  # лениво: только selftest
    owner_edge = {e["id"] for e in _po.entries(edge) if _po.is_open(e["status"])}
    ok = owner_edge == got_edge
    print(f"  {'ok' if ok else 'ПРОВАЛ':12s} open-set closure == open-set owner на том же fixture")
    if not ok:
        failures.append(f"equivalence: owner={sorted(owner_edge)} closure={sorted(got_edge)}")

    if failures:
        print(f"selftest: ПРОВАЛ {len(failures)}: {failures}")
        return 1
    print(f"selftest: OK ({len(cases)} случаев)")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    code, report = run()
    print(report)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
