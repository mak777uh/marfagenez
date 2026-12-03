#!/usr/bin/env python3
"""lab/workcells/main/validate_submission.py — механическая валидация submission для main.

ЗАЧЕМ. До 03.12 все 13 валидаций записаны с `trust_level=manual`, то есть писал их человек
(или агент) «руками», и повторно проверить их нельзя: в БД лежит вердикт без процедуры.
Это ровно тот дефект, который аудит 02.12 назвал в пункте П3: «валидация не нужна и
обязательна» — прибор есть, а воспроизводимого прогона нет. Скрипт делает проверку
повторяемой: те же четыре проверки, тот же порядок, тот же вывод, и его sha256
попадает в `validation.gate_script_sha256`.

ЧТО ПРОВЕРЯЕТСЯ (только то, что проверяется машинно, без научных суждений):

  1. `blobs_sha256`         — каждый артефакт bundle существует и его sha256 совпадает;
  2. `version_pinned`       — submission ссылается на ТЕКУЩУЮ версию задачи;
  3. `write_scope_contract` — пути артефактов внутри `write_scope` версии задачи;
  4. `finding_final`        — отчёт FINDING в `docs/` не носит статус «RUN IN PROGRESS/PENDING»
                              (сданный прогон с «числа будут вписаны» — не результат).

ЧЕГО НЕ ДЕЛАЕТСЯ: научное решение. Рекомендация здесь — только про форму сдачи:
`accepted` (все проверки rc=0) или `needs_work` (любая rc=1). `rejected` машинно НЕ
выставляется никогда — это прерогатива main, и подменять её прибором значит отдавать
научное решение скрипту. Расхождение блобов выставляет `escalate_to_main=true`.

ИСПОЛЬЗОВАНИЕ

    python3 lab/workcells/main/validate_submission.py SUB-EXP-2026-4110-1
    python3 lab/workcells/main/validate_submission.py SUB-... --write --decision needs_work \
        --reason "FINDING сдан со статусом RUN IN PROGRESS"

Без `--write` ничего не пишет (по умолчанию — проверка, как у остальных инструментов).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO.parent if (REPO.parent / "lab").exists() else REPO))
sys.path.insert(0, str(REPO))

from lab.service.v2_ops import ControlPlane2  # noqa: E402

DB = pathlib.Path(os.environ.get("LAB_DB") or REPO / "lab" / "state" / "control.db")

PENDING_MARKS = re.compile(r"RUN IN PROGRESS|\bPENDING\b|числа будут вписаны", re.IGNORECASE)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scope_match(rel: str, patterns: list[str]) -> bool:
    """Путь внутри write_scope: `dir/**` — префикс, иначе точное совпадение пути."""
    for pat in patterns:
        if pat.endswith("/**") and rel.startswith(pat[:-3]):
            return True
        if rel == pat:
            return True
    return False


def check_blobs(row) -> dict:
    artifacts = json.loads(row["artifacts_json"] or "[]")
    bad, missing = [], []
    for art in artifacts:
        path = REPO / art["path"]
        if not path.exists():
            missing.append(art["path"])
            continue
        got = sha256_file(path)
        if got != art["sha256"]:
            bad.append(f"{art['path']} ({got[:12]} != {art['sha256'][:12]})")
    return {
        "name": "blobs_sha256",
        "rc": 0 if not (bad or missing) else 1,
        "evidence": (f"{len(artifacts)}/{len(artifacts)} artifacts verified against the tree"
                     if not (bad or missing)
                     else f"mismatch: {bad[:3]}; missing: {missing[:3]}"),
    }


def check_version(conn, row) -> dict:
    task = conn.execute("SELECT current_version FROM tasks WHERE id=?",
                        (row["task_id"],)).fetchone()
    ok = task is not None and int(task["current_version"]) == int(row["task_version"])
    return {
        "name": "version_pinned",
        "rc": 0 if ok else 1,
        "evidence": (f"submission pins task v{row['task_version']}, "
                     f"current_version={task['current_version'] if task else 'missing'}"),
    }


def check_write_scope(conn, row) -> dict:
    ver = conn.execute(
        "SELECT payload_json FROM task_versions WHERE task_id=? AND version=?",
        (row["task_id"], row["task_version"])).fetchone()
    if ver is None:
        return {"name": "write_scope_contract", "rc": 1, "evidence": "task version not found"}
    payload = json.loads(ver["payload_json"])
    scope = payload.get("write_scope") or []
    artifacts = json.loads(row["artifacts_json"] or "[]")
    outside = [a["path"] for a in artifacts if not scope_match(a["path"], scope)]
    return {
        "name": "write_scope_contract",
        "rc": 0 if not outside else 1,
        "evidence": (f"write_scope={scope}; artifact paths outside scope: {outside[:5]}"
                     if outside else f"write_scope={scope}; all artifacts inside"),
    }


def check_finding(row) -> dict:
    artifacts = json.loads(row["artifacts_json"] or "[]")
    findings = [a["path"] for a in artifacts
                if re.search(r"(^|/)FINDING[-_A-Za-z0-9.]*\.md$", a["path"])]
    if not findings:
        return {"name": "finding_final", "rc": 1, "evidence": "в bundle нет FINDING-*.md"}
    hits = []
    for rel in findings:
        path = REPO / rel
        if not path.exists():
            hits.append(f"{rel}: файл отсутствует")
            continue
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if PENDING_MARKS.search(line):
                hits.append(f"{rel}:{i}: {line.strip()[:120]}")
    return {
        "name": "finding_final",
        "rc": 0 if not hits else 1,
        "evidence": (f"находка сдана с финальным статусом: {', '.join(findings)}"
                     if not hits else "; ".join(hits[:3])),
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("submission_id")
    ap.add_argument("--db", default=str(DB))
    ap.add_argument("--write", action="store_true", help="записать validation (и решение, если --decision)")
    ap.add_argument("--decision", choices=["accepted", "needs_work", "rejected"])
    ap.add_argument("--reason", default="")
    args = ap.parse_args(argv)

    cp = ControlPlane2(pathlib.Path(args.db))
    conn = cp.connect()
    row = conn.execute("SELECT * FROM submissions WHERE id=?", (args.submission_id,)).fetchone()
    if row is None:
        print(f"нет такого submission: {args.submission_id}", file=sys.stderr)
        return 2

    checks = [check_blobs(row), check_version(conn, row),
              check_write_scope(conn, row), check_finding(row)]
    blocking = {c["name"] for c in checks if c["rc"] != 0}
    hard = blocking & {"blobs_sha256", "version_pinned", "write_scope_contract"}
    recommendation = "needs_work" if blocking else "accepted"

    report = {
        "schema": "validation/v1",
        "id": f"VAL-{row['id']}-01",
        "submission_id": row["id"],
        "bundle_sha256": row["bundle_sha256"],
        "validator_profile": f"{row['task_id'] and 'experiments-v1' or 'manual'}",
        "validator_version": "1.0.0",
        "gate_script_sha256": sha256_file(pathlib.Path(__file__).resolve()),
        "sandbox_image_digest": "n/a — проверка в дереве, без контейнера",
        "toolchain": {"python": sys.version.split()[0]},
        "checks": checks,
        "recommendation": recommendation,
        "reason": (args.reason or
                   ("форма сдачи в порядке" if recommendation == "accepted"
                    else "проверки с rc=1: " + ", ".join(sorted(blocking)))),
        "started_at": utc_now(),
        "finished_at": utc_now(),
        "created_at": utc_now(),
        "escalate_to_main": bool(hard),
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if not args.write:
        print("\n(dry run: ничего не записано; добавьте --write)", file=sys.stderr)
        return 0 if recommendation == "accepted" else 1

    cp.record_validation(report, actor="validation-service")
    print(f"validation записана: {report['id']} ({recommendation})", file=sys.stderr)
    if args.decision:
        cp.decide_submission(row["id"], report["id"], args.decision,
                             args.reason or report["reason"], actor="main")
        print(f"decision записан: {args.decision}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
