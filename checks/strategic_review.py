#!/usr/bin/env python3
"""T2.5: strategic_review — проверка наличия Strategic Review в журнале.

P-222 (цикл 1442) заменяет legacy-предикат «≥2 из 6 подстрок в последних
20000 символах» на содержательную проверку последней main-записи. Explicit rules
(каждое правило закреплено кейсом в `--selftest`):

1. Журнал режется на cycle-записи: от заголовка `### Цикл N` до следующего
   заголовка ЛЮБОГО уровня или конца файла. Fenced-блоки вырезаются ДО разбора
   каноническим `log_check.strip_fences` — пример в ограде не является записью
   (журнал открывается fenced-шаблоном, чья строка читается как заголовок цикла).
2. Main-запись — cycle-запись с контрактным полем `- **target:**` (то же поле,
   которое cycle_contract требует у циклов ≥ adoption_cycle=1010). Предикат судит
   ТОЛЬКО последнюю main-запись: более поздние agent-записи (без target) не могут
   замаскировать отсутствие обзора, а исторические записи никогда не пересуживаются
   — ретроактивного RED нет по конструкции. Caveat: agent-запись, подделавшая поле
   target, будет судима как main, но подделка target на новой записи включает
   полную проверку FIELDS cycle_contract'ом (signature/read/predicted_delta/
   artifact/outcome + target из goal-vector), то есть обязана быть настоящим
   контрактным циклом.
3. Внутри последней main-записи секция обзора начинается со строки, содержащей
   «Strategic Review» или «Стратегический обзор» (регистр не важен). Считаются
   только нумерованные пункты ПОСЛЕ этой строки.
4. Шесть канонических групп ответов §26.1 с явным списком допустимых вариантов
   метки (подстрока по метке в `**...**`, регистр не важен):
     1 «новое» / «new»
     2 «изменившийся вывод» / «вывод изменился» / «changed conclusion» / «conclusion changed»
     3 «главное неизвестное» / «main unknown»
     4 «различающих действий» / «distinguishing actions»
     5 «выбор и цена» / «choice and price» / «choice & price»
     6 «stopping rule» / «правило остановки»
5. Пункт засчитывается только если: номер `N.` равен позиции группы (нельзя
   свалить шесть меток под одним номером); метка в bold `**...:**`; содержание
   после метки непусто, содержит ≥ 20 непробельных символов и не состоит solely
   из токенов-отрицаний (нет/не/no/nothing/none/n/a/—/-/н/д). Каждая группа
   засчитывается не более одного раза — повтор метки не добавляет группу.
6. Зелёный тогда и только тогда, когда найдены все шесть групп; красный
   диагноз называет номер цикла и недостающие группы.

Out of scope этого инкремента (осознанно, измерено на реальном журнале):
применение предиката к последним K main-записям (K≥2) — conformance последних
12 main-записей 3/12, поэтому K≥2 дал бы ретроактивный RED; расширение на K —
отдельный будущий инкремент после роста conformance. Полное пересуживание
истории запрещено карточкой P-222.

Использование:
    python3 checks/strategic_review.py
    python3 checks/strategic_review.py --selftest
    python3 checks/strategic_review.py --journal /path/to/AGENT_LOG-copy.md
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from log_check import strip_fences  # noqa: E402  канонический вырезатель fenced-блоков

LOG = ROOT / "docs" / "agent" / "AGENT_LOG.md"

HEADING_RE = re.compile(r"^#{1,6}\s")
CYCLE_RE = re.compile(r"^###\s+Цикл\s+(\d+)\b")
TARGET_RE = re.compile(r"^-\s*\*\*target:\*\*", re.IGNORECASE)
REVIEW_RE = re.compile(r"strategic review|стратегический обзор", re.IGNORECASE)
ITEM_RE = re.compile(r"^\s*(\d+)\.\s+\*\*(.+?)\*\*:?\s*(.*)$")

#: (позиция, допустимые варианты метки) — подстрока по метке, регистр не важен.
GROUPS = [
    (1, ("новое", "new")),
    (2, ("изменившийся вывод", "вывод изменился", "changed conclusion", "conclusion changed")),
    (3, ("главное неизвестное", "main unknown")),
    (4, ("различающих действий", "distinguishing actions")),
    (5, ("выбор и цена", "choice and price", "choice & price")),
    (6, ("stopping rule", "правило остановки")),
]

#: Содержание, состоящее solely из этих токенов, — не содержательный ответ.
NEGATION_TOKENS = {"нет", "не", "no", "nothing", "none", "n/a", "—", "-", "–", "н/д"}

#: Минимум непробельных символов в содержательном ответе.
MIN_CONTENT_CHARS = 20


def parse_entries(text: str) -> list[dict]:
    """Cycle-записи: от `### Цикл N` до следующего заголовка любого уровня."""
    entries, cur = [], None
    for line in text.splitlines():
        if HEADING_RE.match(line):
            m = CYCLE_RE.match(line)
            if m:
                cur = {"n": int(m.group(1)), "head": line, "body": [], "target": False}
                entries.append(cur)
            else:
                cur = None  # любой другой заголовок закрывает текущую запись
            continue
        if cur is not None:
            cur["body"].append(line)
            if TARGET_RE.match(line):
                cur["target"] = True
    return entries


def group_of(label: str) -> int | None:
    low = label.lower()
    for pos, variants in GROUPS:
        if any(v in low for v in variants):
            return pos
    return None


def content_ok(content: str) -> bool:
    stripped = content.strip()
    if not stripped:
        return False
    if len(re.sub(r"\s+", "", stripped)) < MIN_CONTENT_CHARS:
        return False
    tokens = {t.strip(".,;:!?»«\"'").lower() for t in stripped.split()}
    tokens.discard("")
    if tokens and tokens <= NEGATION_TOKENS:
        return False
    return True


def evaluate(text: str) -> tuple[bool, list[int], list[str]]:
    """Новый предикат P-222: (green, найденные позиции групп, диагнозы)."""
    entries = parse_entries(strip_fences(text))
    mains = [e for e in entries if e["target"]]
    if not mains:
        return False, [], ["no main entry (нет cycle-записи с полем - **target:**)"]
    last = mains[-1]
    body = last["body"]
    review_at = None
    for i, line in enumerate(body):
        if REVIEW_RE.search(line):
            review_at = i
            break
    if review_at is None:
        return False, [], [f"цикл {last['n']}: нет строки-заголовка Strategic Review"]
    found: dict[int, str] = {}
    for line in body[review_at + 1:]:
        m = ITEM_RE.match(line)
        if not m:
            continue
        num, label, content = int(m.group(1)), m.group(2), m.group(3)
        pos = group_of(label)
        if pos is None or pos != num or pos in found:
            continue
        if not content_ok(content):
            continue
        found[pos] = label
    missing = [pos for pos, _ in GROUPS if pos not in found]
    diag = [] if not missing else [f"цикл {last['n']}: нет групп {missing}"]
    return (not missing), sorted(found), diag


def check(journal: pathlib.Path) -> int:
    if not journal.is_file():
        print(f"strategic_review: журнал нет: {journal}")
        return 1
    text = journal.read_text(encoding="utf-8")
    green, found, diag = evaluate(text)
    if not green:
        print("  КРАСНОЕ: последняя main-запись не содержит шести содержательных ответов §26.1")
        for line in diag:
            print(f"    {line}")
        return 1
    print(f"strategic_review: зелено — группы {found} содержательных ответов §26.1 "
          f"в последней main-записи (P-222 semantics)")
    return 0


MAIN_HEAD = "### Цикл 100 [harness] — test\n- **target:** open_evolution\n- **signature:** 100k01\n"
AGENT_HEAD = "### Цикл 101 [science] — agent entry\n- **artifact:** none — agent work\n"

SIX = (
    "- **Strategic Review / Стратегический обзор (§26.1):**\n"
    "  1. **Новое:** hosted run завершён success, required job зелёный на текущем HEAD.\n"
    "  2. **Изменившийся вывод:** вывод об инструменте усилен фактическим прогоном, а не перепиской.\n"
    "  3. **главное неизвестное:** останется ли named на потолке после входа коммита в историю окна.\n"
    "  4. **различающих действий:** (а) фикс прибора; (б) миграция записей; (в) независимый review; (г) full gate.\n"
    "  5. **Выбор и цена:** миграция записей дороже regex-правки, но не трогает потолки и видна обоим парсерам.\n"
    "  6. **stopping rule / правило остановки:** линия останавливается при RED gate, blocker reviewer или расходе set'ов.\n"
)


def selftest() -> int:
    """Migration fixture P-222: synthetic only; the live journal is never read."""
    ok = bad = 0

    def chk(name: str, condition: bool) -> None:
        nonlocal ok, bad
        ok += bool(condition)
        bad += not condition
        print(f"  {'ok ' if condition else 'BAD'}  {name}")

    def green_of(text: str) -> bool:
        return evaluate(text)[0]

    chk("two bare substrings without structure/content -> RED",
        not green_of(MAIN_HEAD + "главное неизвестное stopping rule\n"))
    chk("six numbered substantive answers in last main entry -> GREEN",
        green_of(MAIN_HEAD + SIX))
    chk("agent entry after main cannot mask missing review -> RED",
        not green_of(MAIN_HEAD + "- **decision:** plain work without any review section\n" + AGENT_HEAD + SIX))
    chk("main with review + later agent entry -> GREEN",
        green_of(MAIN_HEAD + SIX + AGENT_HEAD + "- **artifact:** none — agent tail\n"))
    chk("case-variant labels accepted by explicit rule -> GREEN",
        green_of(MAIN_HEAD + SIX.replace("**Новое:**", "**НОВОЕ:**")
                 .replace("**главное неизвестное:**", "**Главное Неизвестное:**")
                 .replace("**stopping rule / правило остановки:**", "**Stopping Rule / Правило Остановки:**")))
    repeated = SIX + "  7. **главное неизвестное:** повтор метки не добавляет новую группу ответа.\n"
    five_distinct = repeated.replace(
        "  5. **Выбор и цена:** миграция записей дороже regex-правки, но не трогает потолки и видна обоим парсерам.\n", "")
    chk("label repeat does not add a group; five distinct -> RED",
        not green_of(MAIN_HEAD + five_distinct))
    chk("fenced perfect example does not count -> RED",
        not green_of(MAIN_HEAD + "- **decision:** example below is fenced\n```\n" + SIX + "```\n"))
    neg = (
        "- **Strategic Review / Стратегический обзор (§26.1):**\n"
        "  1. **Новое:** нет\n"
        "  2. **Изменившийся вывод:** —\n"
        "  3. **главное неизвестное:** none\n"
        "  4. **различающих действий:** no\n"
        "  5. **Выбор и цена:** n/a\n"
        "  6. **stopping rule:** нет\n"
    )
    chk("negation-only contents -> RED", not green_of(MAIN_HEAD + neg))
    old = "### Цикл 99 [harness] — old\n- **target:** open_evolution\n- **decision:** old entry without any review\n"
    chk("old non-compliant history is not re-judged -> GREEN",
        green_of(old + MAIN_HEAD + SIX))
    chk("label under wrong item number -> RED",
        not green_of(MAIN_HEAD + SIX.replace("  3. **главное неизвестное:**", "  9. **главное неизвестное:**")))
    chk("no main entry (no target field) -> RED",
        not green_of(AGENT_HEAD + SIX))
    chk("keyword stuffing in a later agent entry -> RED",
        not green_of(MAIN_HEAD + "- **decision:** no review here\n" + AGENT_HEAD
                     + ("главное неизвестное stopping rule Strategic Review\n" * 50)))
    chk("too-short content -> RED",
        not green_of(MAIN_HEAD + SIX.replace(
            "hosted run завершён success, required job зелёный на текущем HEAD.", "ok done.")))

    with tempfile.TemporaryDirectory(prefix="strategic-review-") as td:
        missing = pathlib.Path(td) / "missing.md"
        chk("missing --journal file -> RED", check(missing) == 1)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Strategic Review journal check")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--journal", type=pathlib.Path, default=LOG)
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    return check(args.journal)


if __name__ == "__main__":
    sys.exit(main())
