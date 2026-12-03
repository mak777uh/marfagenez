#!/usr/bin/env python3
"""checks/review_integrity.py — ревью, которого нет, и ревью, которое ссылается не туда.

## Зачем (свой аудит 02.12, §3 П5 и §4)

Аудит зафиксировал два разных дефекта, которые выглядят как один:

* **П5 «независимость видна в файле и не проверяется».** `v2_ops.py` пишет
  `reviewed_object_sha` без сверки, `record_review` проверяет только
  `reviewer_id == actor` и `author_id == agent_id`. То есть ревью может
  ссылаться на ДРУГОЙ объект, и никто не заметит.
* **Доверие.** `review_artifacts` = 0 при 13 решениях: ни одно принятое решение
  не имеет записанного ревью, а `validations` все `trust_level=manual`
  (`local_build`/`two_independent_builds` = 0).

Правило здесь такое же, как у `checks/finding_artifacts.py`: **сначала измерить,
потом ограничивать**. Унаследованный долг (accepted без ревью) печатается числом
и не красит гейт; НОВЫЙ дефект красит. Иначе гейт красный с первого дня и его
перестают читать.

## Что считается дефектом (жёстко, всегда RED)

1. `review_artifacts.reviewed_object_sha` не совпадает с `bundle_sha256`
   submission, на который ревью ссылается — ревью не того объекта.
2. Ревью ссылается на несуществующий `submission_id`.
3. `reviewer_id == author_id` — независимости нет, хотя она заявлена.
4. `verdict` вне известного набора.

## Что считается долгом (WARN, RED при росте сверх DEBT_LIMIT)

`decisions.decision = 'accepted'` без `review_artifact` на тот же submission.
Долг измерен 02.12.2026 и зафиксирован в `docs/PROBLEMS.md` (P-037).

## Использование

    python3 checks/review_integrity.py            # --check, по умолчанию
    python3 checks/review_integrity.py --strict    # любой долг = RED
    python3 checks/review_integrity.py --selftest
    python3 checks/review_integrity.py --db /tmp/copy.db   # для planted-проверок

`--db` существует именно для того, чтобы доказательство «умеет краснеть» не
трогало живую `lab/state/control.db`.
"""
from __future__ import annotations

import argparse
import pathlib
import sqlite3
import sys

DEFAULT_DB = "lab/state/control.db"

#: Унаследованный долг: столько принятых решений без записанного ревью было на
#: 02.12.2026 (принятых решений 8, и ни у одного нет записанного ревью). Рост сверх этого числа — новый дефект, а не долг. При починке
#: ОПУСКАТЬ (проверка сама об этом напомнит).
DEBT_LIMIT = 8

#: Словарь рекомендаций ревью. Первые семь — исторические (так писали ревью
#: руками и чужие инструменты). `accepted` / `needs_work` добавлены 03.12:
#: это ровно enum поля `verdict`, заданный в
#: `lab/schemas/v1/common.schema.json#/$defs/recommendation`. До правки схема
#: и гейт требовали разного, и ревью, проходящее схему, гейт объявлял
#: дефектом (P-088 — тот же класс, что P-086).
VERDICTS = {"approve", "approved", "reject", "rejected", "request_changes",
            "comment", "accept", "accepted", "needs_work"}


def _rows(con: sqlite3.Connection, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    return list(con.execute(sql, args))


def audit(db_path: str) -> dict:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row

    reviews = _rows(con, "select * from review_artifacts")
    subs = {r["id"]: r for r in _rows(con, "select id, bundle_sha256, agent_id from submissions")}
    accepted = _rows(con, "select * from decisions where decision = 'accepted'")
    validations = _rows(con, "select trust_level, count(*) c from validations group by 1")

    defects: list[str] = []
    reviewed_subs = set()
    for r in reviews:
        sid = r["submission_id"]
        reviewed_subs.add(sid)
        sub = subs.get(sid)
        if sub is None:
            defects.append(f"{r['id']}: ревью ссылается на несуществующий submission {sid}")
            continue
        sha = r["reviewed_object_sha"] or ""
        if sha and sha != (sub["bundle_sha256"] or ""):
            defects.append(
                f"{r['id']}: reviewed_object_sha не совпадает с бандлом {sid} "
                f"({sha[:12]}… vs {(sub['bundle_sha256'] or '')[:12]}…) — ревью не того объекта"
            )
        if r["reviewer_id"] and r["author_id"] and r["reviewer_id"] == r["author_id"]:
            defects.append(f"{r['id']}: reviewer_id == author_id ({r['reviewer_id']}) — независимости нет")
        if (r["verdict"] or "").lower() not in VERDICTS:
            defects.append(f"{r['id']}: неизвестный verdict {r['verdict']!r}")

    unreviewed = [d for d in accepted if d["submission_id"] not in reviewed_subs]
    return {
        "reviews": len(reviews),
        "accepted": len(accepted),
        "accepted_without_review": len(unreviewed),
        "unreviewed_ids": [d["submission_id"] for d in unreviewed][:10],
        "validations_by_trust": {r["trust_level"]: r["c"] for r in validations},
        "defects": defects,
    }


def report(a: dict, strict: bool) -> int:
    print(f"ревью записано: {a['reviews']}, принятых решений: {a['accepted']}")
    trust = a["validations_by_trust"]
    print(f"валидации по trust_level: {trust} (local_build / two_independent_builds — отдельно, не в этом счёте)")
    print(f"МЕСТО РЕВЬЮ (вердикт, который произносится): проверка ревью-целостности")
    print(f"ДОЛГ: принятых без записанного ревью: {a['accepted_without_review']} из {a['accepted']} (записано {DEBT_LIMIT})")
    if a["unreviewed_ids"]:
        print(f"  первые: {', '.join(a['unreviewed_ids'])}")
    if a["defects"]:
        print(f"ДЕФЕКТ (жёстко): {len(a['defects'])}")
        for d in a["defects"][:10]:
            print(f"  {d}")
        print("REVIEW_INTEGRITY_RED: ревью ссылается не на тот объект, либо независимости нет")
        return 1
    debt = a["accepted_without_review"]
    if strict and debt:
        print(f"REVIEW_INTEGRITY_RED: --strict и {debt} принятых без ревью")
        return 1
    if debt > DEBT_LIMIT:
        print(
            f"REVIEW_INTEGRITY_RED: принятых без ревью {debt}, а долг записан как {DEBT_LIMIT} "
            f"— это новый дефект (docs/PROBLEMS.md P-037)"
        )
        return 1
    if debt < DEBT_LIMIT:
        print(
            f"REVIEW_INTEGRITY_NOTE: долг уменьшился ({DEBT_LIMIT} → {debt}): опусти DEBT_LIMIT "
            f"в checks/review_integrity.py, иначе новое решение без ревью спрячется за старым числом"
        )
    print(f"REVIEW_INTEGRITY_WARN: долг {debt} из {DEBT_LIMIT} — унаследованный, не отказ")
    return 0


def _make_db(path: str, rows: list[tuple]) -> None:
    """Минимальная копия схемы для selftest: submissions + review_artifacts + decisions."""
    con = sqlite3.connect(path)
    con.executescript(
        """
        create table submissions (id text primary key, bundle_sha256 text, agent_id text);
        create table review_artifacts (id text primary key, submission_id text,
            bundle_sha256 text, reviewer_id text, author_id text, verdict text,
            reviewed_object_sha text);
        create table decisions (id text primary key, submission_id text, decision text);
        create table validations (trust_level text);
        """
    )
    con.executemany("insert into submissions values (?,?,?)", rows[0])
    con.executemany("insert into review_artifacts values (?,?,?,?,?,?,?)", rows[1])
    con.executemany("insert into decisions values (?,?,?)", rows[2])
    con.executemany("insert into validations values (?)", rows[3])
    con.commit()
    con.close()


def selftest() -> int:
    import os
    import tempfile

    ok = bad = 0
    sha = "a" * 64
    base_rows = (
        [("S1", sha, "exper")],
        [("R1", "S1", sha, "main", "exper", "approved", sha)],
        [("D1", "S1", "accepted")],
        [("manual",)],
    )

    def case(desc: str, rows, expect_red: bool) -> None:
        nonlocal ok, bad
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            _make_db(path, rows)
            a = audit(path)
            red = bool(a["defects"]) or a["accepted_without_review"] > DEBT_LIMIT
            if red == expect_red:
                ok += 1
            else:
                bad += 1
                print(f"  FAIL {desc}: ожидалось red={expect_red}, получено {red} ({a['defects'][:2]})")
        finally:
            os.unlink(path)

    case("чистое ревью того же объекта — не красное", base_rows, False)
    case(
        "reviewed_object_sha чужой — красное",
        ([("S1", sha, "exper")], [("R1", "S1", sha, "main", "exper", "approved", "b" * 64)],
         [("D1", "S1", "accepted")], [("manual",)]),
        True,
    )
    case(
        "ревью ссылается на несуществующий submission — красное",
        ([("S1", sha, "exper")], [("R1", "S9", sha, "main", "exper", "approved", sha)],
         [("D1", "S1", "accepted")], [("manual",)]),
        True,
    )
    case(
        "reviewer == author — красное",
        ([("S1", sha, "exper")], [("R1", "S1", sha, "exper", "exper", "approved", sha)],
         [("D1", "S1", "accepted")], [("manual",)]),
        True,
    )
    case(
        "verdict из схемы (accepted) — не красное",
        ([("S1", sha, "exper")], [("R1", "S1", sha, "main", "exper", "accepted", sha)],
         [("D1", "S1", "accepted")], [("manual",)]),
        False,
    )
    case(
        "неизвестный verdict — красное",
        ([("S1", sha, "exper")], [("R1", "S1", sha, "main", "exper", "looks_fine", sha)],
         [("D1", "S1", "accepted")], [("manual",)]),
        True,
    )
    # долговая граница: accepted без ревью ровно DEBT_LIMIT — зелёное, +1 — красное
    many = [("S%d" % i, sha, "exper") for i in range(DEBT_LIMIT + 1)]
    decs = [("D%d" % i, "S%d" % i, "accepted") for i in range(DEBT_LIMIT + 1)]
    case("accepted без ревью ровно DEBT_LIMIT — не красное", (many, [], decs[:DEBT_LIMIT], [("manual",)]), False)
    case("accepted без ревью на один больше — красное", (many, [], decs, [("manual",)]), True)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Целостность ревью и долг «accepted без ревью».")
    ap.add_argument("--check", action="store_true", help="проверить (по умолчанию)")
    ap.add_argument("--strict", action="store_true", help="любой долг = RED")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--db", default=DEFAULT_DB)
    a = ap.parse_args(argv[1:])
    if a.selftest:
        return selftest()
    db_path = pathlib.Path(a.db)
    if not db_path.is_file():
        # Состояние лаборатории не в git, поэтому в чистом worktree базы нет. Это
        # не вердикт о ревью, а отсутствие объекта проверки: код 3, который
        # preflight читает как SKIP. Битая база (файл есть, читать нельзя) ниже
        # остаётся RED — «нет предмета» и «предмет сломан» разные вещи (P-091).
        print(f"REVIEW_INTEGRITY_SKIP: базы нет ({db_path}) — проверять нечего")
        return 3
    try:
        data = audit(a.db)
    except sqlite3.Error as exc:
        print(f"REVIEW_INTEGRITY_BROKEN: база недоступна: {exc}")
        return 2
    return report(data, a.strict)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
