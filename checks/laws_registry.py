#!/usr/bin/env python3
"""checks/laws_registry.py — реестр законов из литературы: машинная часть и человеческая совпадают.

## Зачем

Кусочки направлений (абиогенез, NCA, дрозофила) хранятся как **утверждения со статусом и границей
применимости** (`docs/LAWS-FROM-LITERATURE.md`). Пока это только проза, через месяц нельзя отличить
«проверили и подтвердили» от «прочитали и запомнили», а добавить кусочек можно, не назвав ни статус, ни
границу.

Машинная часть — `lab/laws-from-literature.json`. Этот чек держит два требования:

1. **состав совпадает:** у каждой записи JSON есть раздел `## <id>` в документе, и наоборот — раздела без
   записи быть не может (иначе документ и реестр рассказывают разные истории);
2. **запись полна:** статус из списка, у измеренного статуса есть измеримая формулировка и существующий
   прибор, все пути (приборы, артефакт, источник) существуют на диске.

3. **сшивка с журналом:** каждый номер цикла в записи существует в `docs/agent/AGENT_LOG.md`, а
   `updated_in_cycle` равен самому свежему циклу из записей и тоже существует. Так реестр не может
   ссылаться на несуществующую работу и не может молча отстать от журнала.

Чего чек НЕ проверяет: правдивость чисел. Это дело приборов и инвариантов (`T1`…`T8`); здесь только форма.

## Использование

    python3 checks/laws_registry.py
    python3 checks/laws_registry.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
JSON_PATH = "lab/laws-from-literature.json"
REQUIRED = ("id", "title", "statement", "source", "measurement", "status", "boundary",
            "instruments", "artifact", "cycles")


def load(rel: str) -> dict:
    return json.loads((REPO / rel).read_text(encoding="utf-8"))


def doc_headings(text: str) -> list[str]:
    """Заголовки вида `## L-RAF-1 — ...` из человеческой части."""
    out = []
    for line in text.splitlines():
        if line.startswith("## "):
            head = line[3:].strip()
            code = head.split(" ")[0].strip("`—").strip()
            if code.startswith("L-") or code.startswith("M-"):
                out.append(code)
    return out


def journal_cycles(text: str) -> list[int]:
    """Номера циклов из `docs/agent/AGENT_LOG.md` (`### Цикл N — ...`)."""
    out = []
    for line in text.splitlines():
        if line.startswith("### Цикл "):
            head = line[len("### Цикл "):].strip()
            num = head.split(" ")[0].split("—")[0].strip()
            if num.isdigit():
                out.append(int(num))
    return out


def check(data: dict, doc_text: str, repo: pathlib.Path,
          cycles_in_journal: list[int] | None = None) -> list[str]:
    bad: list[str] = []
    statuses = data.get("statuses") or []
    if not statuses:
        bad.append("в реестре нет списка статусов")
    laws = data.get("laws")
    if not isinstance(laws, list) or not laws:
        return bad + ["в реестре нет ни одного закона"]

    ids = []
    for law in laws:
        tag = law.get("id", "<без id>")
        for field in REQUIRED:
            if field not in law or law[field] in (None, "", [], {}):
                bad.append(f"{tag}: пустое поле {field}")
        if law.get("id"):
            ids.append(law["id"])
        status = law.get("status")
        if statuses and status not in statuses:
            bad.append(f"{tag}: статус {status!r} не из списка {statuses}")
        src = law.get("source") or {}
        if not src.get("locator"):
            bad.append(f"{tag}: у источника нет места (locator) — страница или раздел обязательны")
        for key in ("artifact", "doi"):
            if not src.get(key):
                bad.append(f"{tag}: у источника нет {key}")
        paths = list(law.get("instruments") or [])
        if law.get("artifact"):
            paths.append(law["artifact"])
        if src.get("artifact"):
            paths.append(src["artifact"])
        for rel in paths:
            if not (repo / rel).exists():
                bad.append(f"{tag}: путь не существует — {rel}")
        if status != "не проверено":
            if not law.get("measurement"):
                bad.append(f"{tag}: статус {status!r}, но замера нет")
            if not law.get("instruments"):
                bad.append(f"{tag}: статус {status!r}, но прибора нет")

    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        bad.append(f"повторяющиеся id: {dupes}")

    # Сшивка с журналом: реестр не ссылается на несуществующий цикл и не отстаёт от журнала.
    if cycles_in_journal is not None:
        known = set(cycles_in_journal)
        top = max(known) if known else 0
        claimed = []
        for law in laws:
            tag = law.get("id", "<без id>")
            for n in law.get("cycles") or []:
                claimed.append(n)
                if n not in known:
                    bad.append(f"{tag}: цикл {n} отсутствует в журнале")
        if claimed and max(claimed) > top:
            bad.append(f"закон ссылается на цикл {max(claimed)}, а журнал кончается на {top}")
        upd = data.get("updated_in_cycle")
        if upd is None:
            bad.append("в реестре нет updated_in_cycle — нельзя отличить свежий от забытого")
        else:
            if upd not in known:
                bad.append(f"updated_in_cycle={upd} отсутствует в журнале")
            if claimed and upd < max(claimed):
                bad.append(f"updated_in_cycle={upd} старше самого свежего закона ({max(claimed)}) "
                           f"— реестр отстал от своих же записей")

    in_doc = doc_headings(doc_text)
    for i in ids:
        if i not in in_doc:
            bad.append(f"{i}: есть в реестре, но нет раздела в документе")
    for i in in_doc:
        if i not in ids:
            bad.append(f"{i}: есть раздел в документе, но нет записи в реестре")
    return bad


def selftest() -> list[str]:
    problems: list[str] = []
    data = load(JSON_PATH)
    doc = (REPO / data["source_doc"]).read_text(encoding="utf-8")

    # Положительная сторона: настоящий реестр обязан быть зелёным.
    journal = journal_cycles((REPO / "docs/agent/AGENT_LOG.md").read_text(encoding="utf-8"))
    if not journal:
        problems.append("журнал не разобран: ни одного цикла — сшивка была бы мёртвой")
    if check(data, doc, REPO, journal):
        problems.append("настоящий реестр не проходит собственную проверку: %s"
                        % "; ".join(check(data, doc, REPO, journal)[:3]))

    def mutated(fn) -> list[str]:
        clone = json.loads(json.dumps(data))
        fn(clone)
        return check(clone, doc, REPO, journal)

    # Отрицательные контроли — по одному на правило.
    if not mutated(lambda d: d["laws"][0].update(status="почти замерено")):
        problems.append("неизвестный статус не краснеет")
    if not mutated(lambda d: d["laws"][0].pop("boundary")):
        problems.append("запись без границы применимости не краснеет")
    if not mutated(lambda d: d["laws"][0].update(artifact="docs/НЕТ-ТАКОГО.md")):
        problems.append("несуществующий путь не краснеет")
    if not mutated(lambda d: d["laws"][0].update(measurement="")):
        problems.append("статус с замером без замера не краснеет")
    if not mutated(lambda d: d["laws"].pop()):
        problems.append("запись, удалённая из реестра, не краснеет (документ разошёлся с реестром)")
    if not mutated(lambda d: d["laws"].append(dict(d["laws"][0]))):
        problems.append("дубликат id не краснеет")
    if not mutated(lambda d: d["laws"][0]["source"].pop("locator")):
        problems.append("источник без места (страницы/раздела) не краснеет")
    # Сшивка с журналом — три стороны.
    if not mutated(lambda d: d["laws"][0]["cycles"].append(999999)):
        problems.append("ссылка на несуществующий цикл не краснеет")
    if not mutated(lambda d: d.update(updated_in_cycle=999999)):
        problems.append("updated_in_cycle без такого цикла в журнале не краснеет")
    if not mutated(lambda d: d.update(updated_in_cycle=1000)):
        problems.append("отставший updated_in_cycle не краснеет")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Реестр законов: машинная и человеческая части совпадают")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("laws_registry selftest %s" % ("passed" if not problems else "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    try:
        data = load(JSON_PATH)
    except (OSError, json.JSONDecodeError) as e:
        print(f"РЕЕСТР ЗАКОНОВ: не читается {JSON_PATH}: {e}")
        return 1
    doc_text = (REPO / data["source_doc"]).read_text(encoding="utf-8")
    journal = journal_cycles((REPO / "docs/agent/AGENT_LOG.md").read_text(encoding="utf-8"))
    bad = check(data, doc_text, REPO, journal)
    if not bad:
        print("РЕЕСТР ЗАКОНОВ: %d записей, состав совпадает с документом, все пути на месте, "
              "сшивка с журналом (последний цикл %d)" % (len(data["laws"]), max(journal) if journal else 0))
        return 0
    print(f"РЕЕСТР ЗАКОНОВ: {len(bad)} проблем")
    for b in bad[:20]:
        print(f"  {b}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
