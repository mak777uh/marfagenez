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

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBLEMS = ROOT / "docs" / "PROBLEMS.md"

#: Измерено 06.12.2026: открытых записей 45, из них названы коммитами 29 (после закрытия
#: P-160 и P-170). Потолок опускается только вниз.
NAMED_LIMIT = 10  # 06.12.2026: 19; цикл 878: 17; цикл 879: 15 — закрыты P-141 и P-200;
                    # 07.12.2026 (циклы 957/960): 14; (цикл 964): 13 — прибор сам потребовал шаг вниз;
                    # 07.12.2026 (RECEIPT-DRIFT): 12 -> 10 — окно HISTORY=600 сдвинулось моими
                    # двумя коммитами (444c4f8d, 70747815), прибор потребовал оба шага
#: Просрочка: открытая запись, у которой в истории уже есть коммит об исправлении.
#: Красным было бы «закрой всё», но закрытие требует ПРОВЕРКИ, что исправление держится, —
#: это отдельная работа, а не переименование статуса. Поэтому просрочка ограничена числом,
#: которое опускается только вниз: 10 измерено 06.12.2026, после закрытия P-160 и P-170 — 8.
STALE_LIMIT = 0  # измерено 06.12.2026: 2; цикл 878: 1 — закрыты P-141 и P-200
#: Сколько коммитов смотреть назад: очередь — про недавнюю работу, а не про всю историю.
HISTORY = 600

ID_RE = re.compile(r"^###\s+(P-\d+)\.", re.MULTILINE)
OPEN_RE = re.compile(r"\*\*Статус:\*\*\s*open")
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
        out[match.group(1)] = {
            "title": block.splitlines()[0][:90],
            "open": bool(OPEN_RE.search(block)),
            "body": block,
        }
    return out


def commit_subjects(root: pathlib.Path, history: int) -> list[tuple[str, str]]:
    proc = subprocess.run(["git", "-C", str(root), "log", "--format=%h\t%s", f"-{history}"],
                          capture_output=True, text=True)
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
          limit: int = NAMED_LIMIT, stale_limit: int = STALE_LIMIT) -> tuple[list[str], dict]:
    errors: list[str] = []
    notes: list[str] = []
    stale = []
    named = []
    for pid, record in sorted(problems.items()):
        if not record["open"]:
            continue
        hits = [(sha, subject) for sha, subject in commits if names(subject, pid)]
        # Коммит-создатель записи (назван в «Открыл: … коммит <sha8>») — это
        # регистрация дефекта, а не притязание на исправление: не считаем.
        opened = re.search(r"Открыл:[^\n]*коммит\w*\s+([0-9a-f]{8})", record.get("body", ""))
        if opened:
            hits = [(sha, subject) for sha, subject in hits if not sha.startswith(opened.group(1))]
        if not hits:
            continue
        named.append(pid)
        fixed_by = [(sha, subject) for sha, subject in hits if FIX_MARK.search(subject)]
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
    errors, notes, stats = judge(problems, commits)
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
    if failures:
        print(f"selftest: ПРОВАЛ {len(failures)} из {len(cases)}: {failures}")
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
