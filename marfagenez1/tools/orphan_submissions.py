#!/usr/bin/env python3
"""tools/orphan_submissions.py — сдачи, которые некому валидировать (P-097).

## Что это за класс

Статус сдачи "received" читается как «ожидает валидации». Но валидация возможна
только у задачи в "submitted"/"validating" (record_validation это требует явно),
а решение — только в "validating". Значит сдача, чья задача уже отменена,
интегрирована или отвергнута, не «ждёт», а висит: ни прибор, ни main по обычному
пути её не закроют. На 04.12 таких было 33 — все от отменённых задач литературы,
и они печатались как ожидающая работа.

## Почему полная проверка не в гейте

Ей нужна база lab/state/control.db, которой нет в чистом клоне (класс P-091).
В preflight идёт только --selftest: он живёт на временной базе и проверяет сам
прибор. Полный прогон — шаг цикла main.

## Артефакт

--write не только закрывает сдачи, но и пишет docs/agent/ORPHAN-SUBMISSIONS.md:
инструмент с --write обязан оставлять закоммиченный след, иначе правка живёт в
базе и не видна следующему агенту (P-068).

## Использование

    python3 tools/orphan_submissions.py --check
    python3 tools/orphan_submissions.py --write [--reason ТЕКСТ] [--out ПУТЬ]
    python3 tools/orphan_submissions.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from lab.service.v2_ops import ControlPlane2  # noqa: E402

ARTIFACT = REPO / "docs" / "agent" / "ORPHAN-SUBMISSIONS.md"


def orphans(cp: ControlPlane2) -> list[dict]:
    rows = cp.connect().execute(
        "SELECT s.id, s.task_id, s.submitted_at, t.status AS task_status "
        "FROM submissions s JOIN tasks t ON t.id=s.task_id "
        "WHERE s.status IN ('received','validating') AND t.status IN "
        "('cancelled','integrated','rejected','accepted') "
        "ORDER BY s.submitted_at").fetchall()
    return [dict(r) for r in rows]


def check(db: pathlib.Path) -> int:
    cp = ControlPlane2(db)
    try:
        found = orphans(cp)
    finally:
        cp.close()
    if not found:
        print("ORPHAN_SUBMISSIONS_GREEN: висящих сдач нет")
        return 0
    print(f"ORPHAN_SUBMISSIONS_RED: {len(found)} сдач в received/validating "
          "уже не могут быть валидированы")
    for row in found[:5]:
        print(f"  {row['id']} — задача {row['task_id']} в {row['task_status']}")
    if len(found) > 5:
        print(f"  … ещё {len(found) - 5}")
    print("  закрыть: python3 tools/orphan_submissions.py --write")
    return 1


def write(db: pathlib.Path, reason: str, out: pathlib.Path | None = None) -> int:
    out = out or ARTIFACT
    cp = ControlPlane2(db)
    try:
        result = cp.close_orphan_submissions(actor="main", reason=reason)
    finally:
        cp.close()
    cp2 = ControlPlane2(db)
    try:
        left = orphans(cp2)
    finally:
        cp2.close()
    lines = [
        "# ОРФАННЫЕ СДАЧИ — что закрыто и что осталось",
        "",
        "Сгенерировано tools/orphan_submissions.py --write. Руками не редактировать.",
        "",
        "Правило (P-097): сдача, чья задача уже терминальна, не «ожидает валидации» —",
        "валидировать её нечем. Закрытие идёт через сервис и пишет событие в аудит.",
        "",
        "## Этот прогон",
        "",
        f"- причина: {reason}",
        f"- закрыто: **{result['count']}**",
    ]
    for sid in result["closed"][:50]:
        lines.append(f"  - {sid}")
    if len(result["closed"]) > 50:
        lines.append(f"  - … ещё {len(result['closed']) - 50}")
    lines += ["", "## Осталось висящих", ""]
    if not left:
        lines.append("- нет")
    else:
        lines.append(f"- **{len(left)}**")
        for row in left[:20]:
            lines.append(f"  - {row['id']} — задача {row['task_id']} "
                         f"в {row['task_status']}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"закрыто: {result['count']}")
    print(f"артефакт: {out}")
    return 0


def selftest() -> int:
    import tempfile

    ok = bad = 0

    def chk(name: str, condition: bool) -> None:
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    with tempfile.TemporaryDirectory(prefix="orphan-sub-") as tmp:
        root = pathlib.Path(tmp)
        cp = ControlPlane2(root / "control.sqlite3", artifacts=root / "artifacts")
        cp.init()
        c = cp.connect()
        c.execute(
            "INSERT INTO tasks (id,department,status,priority,current_version,"
            "lease_epoch,created_at) VALUES "
            "('KG-T1','knowledge','cancelled',5,1,0,'2026-11-26T00:00:00Z'),"
            "('KG-T2','knowledge','ready',5,1,0,'2026-11-26T00:00:00Z')")
        c.execute(
            "INSERT INTO submissions (id,task_id,task_version,agent_id,"
            "bundle_sha256,artifacts_json,submitted_at,status) VALUES "
            "('SUB-DEAD','KG-T1',1,'a',?,'[]','2026-11-26T06:00:00Z','received'),"
            "('SUB-LIVE','KG-T2',1,'a',?,'[]','2026-11-26T06:00:00Z','received')",
            ("d" * 64, "e" * 64))
        c.commit()
        chk("висящая сдача находится", [r["id"] for r in orphans(cp)] == ["SUB-DEAD"])
        report = root / "report.md"
        rc = write(root / "control.sqlite3", "selftest", report)
        chk("write вернул 0", rc == 0)
        chk("артефакт создан и непустой",
            report.exists() and report.stat().st_size > 100)
        closed = dict(c.execute(
            "SELECT id, status FROM submissions WHERE id IN ('SUB-DEAD','SUB-LIVE')"
        ).fetchall())
        chk("висящая стала late", closed["SUB-DEAD"] == "late")
        chk("живая осталась received", closed["SUB-LIVE"] == "received")
        chk("повторный прогон ничего не находит", orphans(cp) == [])
        chk("аудит цел", cp.verify_audit_chain())
        cp.close()

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Сдачи, которым уже некому выдать вердикт")
    ap.add_argument("--db", type=pathlib.Path,
                    default=REPO / "lab" / "state" / "control.db")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--reason", default="цикл main 04.12: висящие сдачи закрыты")
    ap.add_argument("--out", type=pathlib.Path, default=None,
                    help="куда писать артефакт (по умолчанию docs/agent/ORPHAN-SUBMISSIONS.md)")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.write:
        return write(args.db, args.reason, args.out)
    return check(args.db)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
