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
                              Неприменима (`not_applicable`, rc=0), если контракт задачи не
                              требует FINDING: отсутствие отчёта — не дефект формы.

  5. `validator_pinned`     — версия задачи объявляет ровно один `validator`
                              profile/version; иначе валидация не воспроизводима
                              (P-134: профиль выводился из непустого `task_id`).

  6. `research_cycle_receipt` — только для opt-in профиля `<department>-cycle-v1`:
                                  receipt/v1 связан с неизменяемой TaskVersion,
                                  bundle bytes и сообщениями Control Plane.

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
import fnmatch
import hashlib
import json
import subprocess
import os
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO.parent if (REPO.parent / "lab").exists() else REPO))
sys.path.insert(0, str(REPO))

from lab.service.v2_ops import ControlPlane2  # noqa: E402
from lab.validators.research_cycle_receipt import check_submission_receipt  # noqa: E402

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
    """Путь внутри write_scope: `dir/**` — каталог, шаблон с `*?[` — fnmatch, иначе точно.

    До 04.12 шаблоны (`docs/designs/EXP-*-F1.json`) не понимались вовсе, и сдача с
    законными артефактами получала `needs_work` по построению (P-131). `dir/**`
    теперь требует границу каталога: `docs/**` не покрывает `docsfoo/x`.
    """
    for pat in patterns:
        if pat.endswith("/**"):
            head = pat[:-3]
            if rel == head or rel.startswith(head + "/"):
                return True
            continue
        if any(ch in pat for ch in "*?["):
            if fnmatch.fnmatchcase(rel, pat):
                return True
            continue
        if rel == pat:
            return True
    return False


def finding_required(patterns: list[str]) -> bool:
    """Обязан ли контракт задачи сдавать FINDING: иначе проверка неприменима, а не красная."""
    return any(re.search(r"FINDING", pat) for pat in patterns)


def validation_seq(conn, submission_id: str) -> int:
    """Номер проверки этой сдачи (P-143).

    До этой правки id был жёстко VAL-<sub>-01, поэтому вторую проверку того же
    submission записать было нельзя: record_validation отказывал по дублю id.
    В результате уточняющая проверка (например, после появления новой
    обязательной проверки bundle_manifest) либо не делалась, либо подменяла
    первую, и в базе оставался вердикт, которого прибор уже не воспроизводит.
    """
    row = conn.execute("SELECT COUNT(*) FROM validations WHERE submission_id=?",
                       (submission_id,)).fetchone()
    return int(row[0]) + 1


def blob_sha256(rel_path: str) -> str | None:
    """sha256 файла ИЗ КОММИТА, а не с диска (P-160).

    Валидатор раньше читал байты с диска, поэтому чужая незакоммиченная правка в общем
    чекауте переворачивала вердикт уже принятой сдачи. Вердикт обязан зависеть от байтов
    коммита; расхождение с рабочей копией — отдельный факт, а не приговор сдаче.
    """
    proc = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{rel_path}"],
                          capture_output=True)
    if proc.returncode != 0:
        return None
    return hashlib.sha256(proc.stdout).hexdigest()


def check_blobs(row) -> dict:
    artifacts = json.loads(row["artifacts_json"] or "[]")
    bad, missing, drift, untracked = [], [], [], []
    for art in artifacts:
        rel = art["path"]
        path = REPO / rel
        got_commit = blob_sha256(rel)
        if got_commit is None:
            untracked.append(rel)
            if not path.exists():
                missing.append(rel)
                continue
            got_commit = sha256_file(path)
        elif path.exists():
            on_disk = sha256_file(path)
            if on_disk != got_commit:
                drift.append(rel)
        if got_commit != art["sha256"]:
            bad.append(f"{rel} ({got_commit[:12]} != {art['sha256'][:12]})")
    if bad or missing:
        evidence = f"mismatch: {bad[:3]}; missing: {missing[:3]}"
    else:
        evidence = f"{len(artifacts)}/{len(artifacts)} artifacts verified against the commit bytes"
        if untracked:
            evidence += f"; не в коммите, сверено по диску: {untracked[:3]}"
        if drift:
            evidence += f"; working_tree_drift: {drift[:3]} (вердикт сдачи не затронут, P-160)"
    return {
        "name": "blobs_sha256",
        "rc": 0 if not (bad or missing) else 1,
        "evidence": evidence,
    }


def check_bundle_manifest(row) -> dict:
    """Манифест бандла, а не только загруженные блобы (P-146).

    До этой проверки валидатор сверял artifacts_json сдачи с деревом, но не
    bundle.json, лежащий в дереве, а он описывает, что именно исполнялось.
    Сдача SUB-EXP-2026-4119-1 проходила с «24/24 artifacts verified», хотя её
    манифест перечислял review.json 3905 байт и дизайн 19134 байта, тогда как в
    дереве было 4152 и 19116.

    Три сверки: (а) записи манифеста существуют, их sha256 и bytes совпадают с
    деревом; (б) набор путей манифеста равен набору путей artifacts_json;
    (в) дайджест бандла сходится.

    Про (в) отдельно, потому что здесь я сам сначала ошибся (P-148). Дайджест
    бандла — это sha256 КАНОНИЧЕСКОЙ записи {task,batch,artifacts}, а не sha
    байтов файла: файл пишется pretty (indent=2), сервис считает по канону,
    поэтому sha файла и дайджест различаются по построению. Первая версия
    проверки сравнивала sha файла с дайджестом и краснела на всех сдачах
    истории — то есть мерила не тот предмет.
    """
    bundle_path = REPO / "results" / "experiments" / row["task_id"] / "bundle.json"
    if not row["task_id"].startswith("EXP"):
        # Раскладка манифеста определена для экспериментов; кодовые сдачи
        # депонируются через artifact store, и их байты сверяет blobs_sha256.
        return {"name": "bundle_manifest", "rc": 0,
                "evidence": (f"not_applicable: сдача {row['task_id']} — не эксперимент, "
                             f"манифест-файл не предусмотрен; байты сверены blobs_sha256")}
    if not bundle_path.exists():
        return {"name": "bundle_manifest", "rc": 1,
                "evidence": f"нет файла бандла: {bundle_path.relative_to(REPO)}"}
    declared = (row["bundle_sha256"] or "").strip()
    try:
        payload = json.loads(bundle_path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"name": "bundle_manifest", "rc": 1,
                "evidence": f"bundle.json не разбирается: {exc}"}
    entries = []
    for key in ("artifacts", "files", "blobs"):
        if isinstance(payload.get(key), list):
            entries = payload[key]
            break
    problems = []
    canonical = hashlib.sha256(json.dumps(
        {"task": row["task_id"], "batch": row["task_id"], "artifacts": entries},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
    if canonical != declared:
        problems.append(f"дайджест бандла {canonical[:12]} != заявленный {declared[:12]}")
    manifest_paths = set()
    for art in entries:
        if not isinstance(art, dict) or "path" not in art:
            continue
        rel = art["path"]
        manifest_paths.add(rel)
        path = REPO / rel
        if not path.exists():
            problems.append(f"нет файла: {rel}")
            continue
        real = sha256_file(path)
        if art.get("sha256") and real != art["sha256"]:
            problems.append(f"{rel} sha {real[:12]} != {str(art['sha256'])[:12]}")
        if art.get("bytes") is not None and int(art["bytes"]) != path.stat().st_size:
            problems.append(f"{rel} bytes {path.stat().st_size} != {art['bytes']}")
    uploaded = {a["path"] for a in json.loads(row["artifacts_json"] or "[]") if "path" in a}
    if entries and uploaded and manifest_paths != uploaded:
        only_manifest = sorted(manifest_paths - uploaded)[:3]
        only_upload = sorted(uploaded - manifest_paths)[:3]
        problems.append(f"наборы путей разные: только в бандле {only_manifest}, только в сдаче {only_upload}")
    evidence = ("; ".join(problems[:5]) if problems else
                f"манифест сходится с деревом: {len(entries)} записей, дайджест {canonical[:12]}")
    return {"name": "bundle_manifest", "rc": 0 if not problems else 1, "evidence": evidence}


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


def pick_validator(conn, row) -> tuple[str, str] | None:
    """Профиль валидатора = закреплённый в версии задачи, а не выведенный из task_id.

    `record_validation` отказывает, если профиль не объявлен в `validators` версии
    задачи; до 04.12 скрипт подставлял `experiments-v1` для любой непустой задачи
    и падал на первой же сдаче другой роли (P-134).
    """
    ver = conn.execute(
        "SELECT payload_json FROM task_versions WHERE task_id=? AND version=?",
        (row["task_id"], row["task_version"])).fetchone()
    if ver is None:
        return None
    validators = json.loads(ver["payload_json"]).get("validators") or []
    pinned = [(v.get("profile"), v.get("version")) for v in validators
              if isinstance(v, dict) and v.get("profile") and v.get("version")]
    if len(pinned) != 1:
        return None
    return pinned[0]


def task_scope(conn, row) -> list[str]:
    ver = conn.execute(
        "SELECT payload_json FROM task_versions WHERE task_id=? AND version=?",
        (row["task_id"], row["task_version"])).fetchone()
    if ver is None:
        return []
    return json.loads(ver["payload_json"]).get("write_scope") or []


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


def check_finding(row, scope: list[str]) -> dict:
    artifacts = json.loads(row["artifacts_json"] or "[]")
    findings = [a["path"] for a in artifacts
                if re.search(r"(^|/)FINDING[-_A-Za-z0-9.]*\.md$", a["path"])]
    if not findings:
        if not finding_required(scope):
            return {"name": "finding_final", "rc": 0,
                    "evidence": (f"not applicable: write_scope={scope} "
                                 f"не требует FINDING-*.md")}
        return {"name": "finding_final", "rc": 1,
                "evidence": "контракт требует FINDING-*.md, в bundle его нет"}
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

    validator = pick_validator(conn, row)
    checks = [check_blobs(row), check_bundle_manifest(row), check_version(conn, row),
              check_write_scope(conn, row), check_finding(row, task_scope(conn, row))]
    if validator is not None:
        receipt_check = check_submission_receipt(REPO, conn, row, validator, artifact_store=cp.store)
        if receipt_check is not None:
            checks.append(receipt_check)
    if validator is None:
        checks.append({"name": "validator_pinned", "rc": 1,
                       "evidence": ("версия задачи не объявляет ровно один validator "
                                    "profile/version — валидация не воспроизводима")})
    blocking = {c["name"] for c in checks if c["rc"] != 0}
    hard = blocking & {"blobs_sha256", "bundle_manifest", "version_pinned",
                       "write_scope_contract"}
    recommendation = "needs_work" if blocking else "accepted"

    report = {
        "schema": "validation/v1",
        "id": f"VAL-{row['id']}-{validation_seq(conn, row['id']):02d}",
        "submission_id": row["id"],
        "bundle_sha256": row["bundle_sha256"],
        "validator_profile": validator[0] if validator else "unpinned",
        "validator_version": validator[1] if validator else "0.0.0",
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
