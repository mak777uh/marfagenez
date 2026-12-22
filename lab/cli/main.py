#!/usr/bin/env python3
"""lab/cli/main.py — CLI через сервис (план v0.3 §22: писатель один — сервис).

Каждый вызов — короткое in-process соединение с ControlPlane2 (тот же
сервисный слой, что используют агенты). Вывод: JSON в stdout; ошибка
контракта (CtlError) — JSON в stderr и код 1. Файлы-аргументы читаются как
UTF-8 JSON. БД по умолчанию: LAB_DB или lab/state/control.db.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path


def _json_file(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


MATH_CONSUMER_BATCH_LIMIT = 100
MATH_CONSUMER_MAX_BATCHES = 10
MATH_CONSUMER_MAX_OPPORTUNITIES = 25


def _drain_pending_math_events(db_path: str | Path, consumer_runner=None) -> dict:
    """Drain accepted integration events in bounded one-shot batches.

    This is called by main's integration-finish CLI path, not by the Control
    Plane transaction itself. The cursor is advanced by the consumer only
    after immutable artifacts and event receipts are durable.
    """
    from lab.formula_opportunity_detector import CONSUMER_DEFAULT, run_consumer

    runner = run_consumer if consumer_runner is None else consumer_runner
    repo_root = Path(__file__).resolve().parents[2]
    output_root = repo_root / "lab" / "state" / "formula-opportunities"
    totals = {"events_read": 0, "events_processed": 0, "opportunities_written": 0}
    batches = 0

    for batches in range(1, MATH_CONSUMER_MAX_BATCHES + 1):
        result = runner(argparse.Namespace(
            db=str(db_path),
            repo=str(repo_root),
            out=str(output_root),
            consumer=CONSUMER_DEFAULT,
            limit=MATH_CONSUMER_BATCH_LIMIT,
            max_opportunities=MATH_CONSUMER_MAX_OPPORTUNITIES,
            register=False,
            from_seq=None,
            dry_run=False,
        ))
        if not isinstance(result, dict):
            raise RuntimeError("math consumer returned a non-object result")
        for key in totals:
            value = result.get(key)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise RuntimeError(f"math consumer returned invalid {key}: {value!r}")
            totals[key] += value
        if result["events_read"] < MATH_CONSUMER_BATCH_LIMIT:
            return {
                "status": "completed",
                "consumer_id": CONSUMER_DEFAULT,
                "batches": batches,
                **totals,
            }

    return {
        "status": "backlog_remaining",
        "consumer_id": CONSUMER_DEFAULT,
        "batches": batches,
        **totals,
        "retry_command": "python3 lab/formula_opportunity_detector.py",
    }


def _finish_integration_with_math(cp, args, consumer_runner=None) -> dict:
    # Register BEFORE finish: first registration starts at the current audit
    # head, so the integration.finish event emitted below is guaranteed to be
    # visible. Re-registration is idempotent and never resets an existing cursor.
    from lab.formula_opportunity_detector import CONSUMER_DEFAULT

    registration = cp.register_event_consumer(CONSUMER_DEFAULT)
    integration = cp.finish_integration(
        args.integration, args.head_after, _json_file(args.files_json), actor="main"
    )
    try:
        postprocess = _drain_pending_math_events(args.db, consumer_runner)
    except Exception as exc:
        # The Integration is already committed. Do NOT roll it back or ack the
        # event; report the partial outcome so main can retry the one-shot
        # consumer safely after correcting the cause.
        postprocess = {
            "status": "failed_pending_replay",
            "error_type": type(exc).__name__,
            "message": str(exc),
            "retry_command": "python3 lab/formula_opportunity_detector.py",
        }
    # Preserve the existing integration-finish JSON contract at top level;
    # add post-processing metadata without nesting/removing status or id.
    return {
        **integration,
        "event_consumer_registration": registration.get("status"),
        "math_postprocess": postprocess,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lab-cli",
        description="CLI лаборатории: единственный писатель — сервис control plane")
    p.add_argument("--db", default=os.environ.get("LAB_DB", "lab/state/control.db"))
    sub = p.add_subparsers(dest="cmd", required=True)

    # ---- T-P2-2: steward-ревью и резолюция manual_review
    rr = sub.add_parser("review-record",
                        help="записать артефакт review/v1 рядом с VAL-записью")
    rr.add_argument("file")
    rr.add_argument("--reviewer", required=True,
                    help="agent_id ревьюера; обязан совпадать с reviewer_id в файле")
    rr.add_argument("--dry-run", action="store_true",
                    help="только проверить артефакт валидатором, не записывая")

    rg = sub.add_parser("review-get", help="артефакт review/v1 целиком")
    rg.add_argument("--id", required=True)

    rf = sub.add_parser("reviews-for", help="какие артефакты ревью есть у submission")
    rf.add_argument("--submission", required=True)

    mr = sub.add_parser("manual-review-status", help="что стоит в manual_review")
    mr.add_argument("--json", action="store_true")

    rm = sub.add_parser("resolve-manual-review",
                        help="резолвировать задачу в manual_review (только main)")
    rm.add_argument("--task", required=True)
    rm.add_argument("--resolution", required=True,
                    choices=["cancelled", "reissued", "dismissed", "retried"])
    rm.add_argument("--reason", required=True)
    rm.add_argument("--actor", default="main")
    rm.add_argument("--successor", default=None,
                    help="задача-преемник (обязателен для reissued)")
    rm.add_argument("--evidence", default="")

    sub.add_parser("init", help="создать/мигрировать БД")

    er = sub.add_parser("events-register", help="зарегистрировать event consumer")
    er.add_argument("--consumer", required=True)
    er.add_argument("--from-seq", type=int, default=None,
                    help="явный replay cursor; по умолчанию начать с текущего audit head")

    en = sub.add_parser("events-next", help="прочитать интеграционные события без ack")
    en.add_argument("--consumer", required=True)
    en.add_argument("--limit", type=int, default=20)

    ea = sub.add_parser("events-ack", help="подтвердить ровно следующее событие")
    ea.add_argument("--consumer", required=True)
    ea.add_argument("--seq", type=int, required=True)
    ea.add_argument("--event-hash", required=True)


    st = sub.add_parser("status", help="сводка очереди")
    st.add_argument("--json", action="store_true")

    rp = sub.add_parser("reprioritize",
                        help="main двигает очередь: приоритет задачи с причиной (lab/MAIN.md §18 п.8)")
    rp.add_argument("--task", required=True)
    rp.add_argument("--priority", type=int, required=True)
    rp.add_argument("--reason", required=True)
    rp.add_argument("--actor", default="main")

    sub.add_parser("refinement-idle", help="read-only gate for main-owned idle-time refinement")

    en = sub.add_parser("enter", help="read-only entry: compile a version-pinned context for a claimed task")
    en.add_argument("--task", default=None, help="immutable task ID; omit only for the main coordinator snapshot")
    en.add_argument("--agent", required=True)
    en.add_argument(
        "--workspace-root", type=Path, default=None,
        help="worker checkout at the task's exact base_commit; CLI and current policy/runtime remain in this checkout",
    )
    en.add_argument("--format", choices=("json", "text"), default="json")

    # Verification Plane is read-only while planning; running a registered
    # selective plan is explicit and never opens the Control Plane writer.
    vf = sub.add_parser("verify", help="plan or run dependency-aware scientific/code verification")
    vsub = vf.add_subparsers(dest="verify_action", required=True)
    vp = vsub.add_parser("plan", help="show the checks required by the current Git diff")
    vp.add_argument("--base", default="origin/master")
    vp.add_argument("--no-base", action="store_true", help="plan only the working tree against HEAD")
    vp.add_argument("--tier", choices=("smoke", "targeted", "integration"), default="targeted")
    vp.add_argument("--workspace-root", type=Path, default=None,
                    help="optional same-repository worker worktree; planning only, execution remains trusted-checkout-only")
    vp.add_argument("--json", action="store_true")
    ve = vsub.add_parser("explain", help="explain which verification routes a path activates")
    ve.add_argument("--path", required=True)
    ve.add_argument("--json", action="store_true")
    vr = vsub.add_parser("run", help="execute a safe registered plan; human-review plans remain ESCALATED, full-gate plans are refused")
    vr.add_argument("--base", default="origin/master")
    vr.add_argument("--no-base", action="store_true")
    vr.add_argument("--tier", choices=("smoke", "targeted", "integration"), default="targeted")
    vr.add_argument("--max-workers", type=int, default=4)
    vr.add_argument("--plan-sha256", default=None, help="refuse if the freshly computed plan differs")
    vr.add_argument("--json", action="store_true")
    vaa = vsub.add_parser("action-audit", help="group legacy run.sh call sites into unreviewed ActionSpec candidates")
    vaa.add_argument("--all", action="store_true", help="include all call sites and candidate groups")
    vaa.add_argument("--limit", type=int, default=30)
    vaa.add_argument("--json", action="store_true")
    vac = vsub.add_parser("actions", help="validate the reviewed ActionSpec registry")
    vac.add_argument("--json", action="store_true")
    vi = vsub.add_parser("inventory", help="inspect legacy run.sh checks without executing them")
    vi.add_argument("--all", action="store_true", help="include all recorded legacy preflight commands")
    vi.add_argument("--limit", type=int, default=25)
    vi.add_argument("--json", action="store_true")
    vs = vsub.add_parser("receipts", help="list local immutable verification receipts")
    vs.add_argument("--limit", type=int, default=20)
    vs.add_argument("--json", action="store_true")

    pub = sub.add_parser("publish", help="опубликовать task/v1 из JSON-файла")
    pub.add_argument("file")

    cl = sub.add_parser("claim", help="взять задачу")
    cl.add_argument("--agent", required=True)
    cl.add_argument("--instance", default="")
    cl.add_argument("--department", required=True)
    cl.add_argument("--idem-key", default=None)

    hb = sub.add_parser("heartbeat", help="продлить lease")
    hb.add_argument("--lease", required=True)
    hb.add_argument("--epoch", type=int, required=True)
    hb.add_argument("--agent", required=True)
    hb.add_argument("--department", default=None)

    rel = sub.add_parser("release", help="добровольно вернуть задачу")
    rel.add_argument("--lease", required=True)
    rel.add_argument("--epoch", type=int, required=True)
    rel.add_argument("--agent", required=True)
    rel.add_argument("--reason", default="")

    uo = sub.add_parser("upload-open", help="открыть upload-сессию для артефактов")
    uo.add_argument("--agent", required=True)

    up = sub.add_parser("upload-put", help="загрузить файл и получить descriptor для submission")
    up.add_argument("--upload", required=True)
    up.add_argument("--agent", required=True)
    up.add_argument("--file", required=True, help="локальный путь к файлу")
    up.add_argument("--path", required=True, help="относительный POSIX-путь артефакта в bundle/write_scope")
    up.add_argument("--media-type", default="application/octet-stream")
    up.add_argument("--max-bytes", type=int, required=True,
                    help="обязательный предел чтения в байтах; обычно не выше остатка task.budget.disk_bytes")

    uc = sub.add_parser("upload-close", help="закрыть upload-сессию после загрузки всех файлов")
    uc.add_argument("--upload", required=True)
    uc.add_argument("--agent", required=True)

    bh = sub.add_parser("bundle-hash", help="вычислить канонический bundle_sha256 для массива descriptors")
    bh.add_argument("--task", required=True)
    bh.add_argument("--artifacts", required=True, help="JSON-файл с массивом descriptors")

    sb = sub.add_parser("submit", help="отправить submission из JSON-файла")
    sb.add_argument("file")
    sb.add_argument("--idem-key", required=True)

    wm = sub.add_parser("waiting-main", help="задача ждёт решение main")
    wm.add_argument("--lease", required=True)
    wm.add_argument("--epoch", type=int, required=True)
    wm.add_argument("--agent", required=True)
    wm.add_argument("--timeout", type=int, required=True)

    cx = sub.add_parser("cancel", help="отмена задачи main (graceful; manual_review закрывается сразу)")
    cx.add_argument("--task", required=True)
    cx.add_argument("--actor", default="main")
    cx.add_argument("--reason", default="")

    ac = sub.add_parser("acknowledge-cancel", help="исполнитель подтверждает отмену")
    ac.add_argument("--lease", required=True)
    ac.add_argument("--epoch", type=int, required=True)
    ac.add_argument("--agent", required=True)

    pc = sub.add_parser("proposal-create", help="создать proposal/v1 из файла")
    pc.add_argument("file")

    pu = sub.add_parser("proposal-update", help="CAS-обновление draft-части")
    pu.add_argument("file")
    pu.add_argument("--author", required=True)
    pu.add_argument("--revision", type=int, required=True)

    pr = sub.add_parser("proposal-review", help="решение main по proposal")
    pr.add_argument("--id", required=True)
    pr.add_argument("--actor", default="main")
    pr.add_argument("--decision", required=True,
                    choices=["published", "rejected", "changes_requested"])
    pr.add_argument("--revision", type=int, required=True)
    pr.add_argument("--note", default="")

    pg = sub.add_parser("proposal-get", help="proposal/v1 целиком")
    pg.add_argument("--id", required=True)

    dc = sub.add_parser("decision", help="Decision/v1: решение main по submission")
    dc.add_argument("--submission", required=True)
    dc.add_argument("--validation", required=True)
    dc.add_argument("--decision", required=True,
                    choices=["accepted", "needs_work", "rejected"])
    dc.add_argument("--reason", required=True)

    ist = sub.add_parser("integration-start", help="зафиксировать начало Integration")
    ist.add_argument("--submission", required=True)
    ist.add_argument("--head-before", required=True)

    ifn = sub.add_parser("integration-finish", help="зафиксировать успешную Integration")
    ifn.add_argument("--integration", required=True)
    ifn.add_argument("--head-after", required=True)
    ifn.add_argument("--files-json", required=True,
                     help="JSON-файл с массивом фактически изменённых относительных путей")

    ifl = sub.add_parser("integration-fail", help="зафиксировать integration_failed")
    ifl.add_argument("--integration", required=True)
    ifl.add_argument("--reason", required=True)

    rd = sub.add_parser("message-read", help="отметить прочитанным")
    rd.add_argument("--message", required=True)
    rd.add_argument("--agent", required=True)
    rd.add_argument("--department", action="append", default=None,
                    choices=["research", "experiments", "formulas", "knowledge", "code"])

    ak = sub.add_parser("message-ack", help="подтвердить сообщение")
    ak.add_argument("--message", required=True)
    ak.add_argument("--agent", required=True)
    ak.add_argument("--department", action="append", default=None,
                    choices=["research", "experiments", "formulas", "knowledge", "code"])

    sm = sub.add_parser("message-send", help="отправить сообщение из файла")
    sm.add_argument("file")

    mi = sub.add_parser("message-inbox", help="read-only inbox for an agent")
    mi.add_argument("--agent", required=True)
    mi.add_argument("--department", action="append", default=None,
                    choices=["research", "experiments", "formulas", "knowledge", "code"])
    mi.add_argument("--limit", type=int, default=20)
    mi.add_argument("--offset", type=int, default=0)

    mg = sub.add_parser("message-get", help="read the complete body of one addressed message")
    mg.add_argument("--message", required=True)
    mg.add_argument("--agent", required=True)
    mg.add_argument("--department", action="append", default=None,
                    choices=["research", "experiments", "formulas", "knowledge", "code"])


    ra = sub.add_parser("role-audit-status", help="check whether this agent's 24-hour audit is due")
    ra.add_argument("--agent", required=True)

    rcp = sub.add_parser("research-cycle", help="print the common research loop for a role")
    rcp.add_argument("--department", required=True,
                     choices=["main", "experiments", "formulas", "knowledge", "code"])
    rcp.add_argument("--ref", action="append", default=[],
                     help="explicit literature/formula/experiment/dataset/evidence ID; repeatable")

    mesh = sub.add_parser("agent-mesh-sim", help="run deterministic one-to-five agent protocol scenarios")


    sub.add_parser("reap", help="просрочить leases и вернуть задачи в очередь")

    pj = sub.add_parser("projections", help="выгрузить файловые проекции")
    pj.add_argument("--out", default="lab/state/projections")

    gc = sub.add_parser("gc", help="sweep нессылочных blobs и .part")
    gc.add_argument("--grace", type=float, default=3600.0)

    bk = sub.add_parser("backup", help="снапшот БД через Backup API")
    bk.add_argument("--dest", required=True)

    return p


def run(args, cp) -> dict:
    cmd = args.cmd
    # ---- T-P2-2
    if cmd == "review-record":
        doc = _json_file(args.file)
        if args.dry_run:
            # Почему dry-run здесь: агент должен увидеть отказ ДО записи,
            # тем же валидатором, что использует сервис, — иначе «проверено»
            # и «записано» станут разными вещами.
            from lab.validators.review_artifact import validate_review
            try:
                validate_review(doc)
            except Exception as exc:  # noqa: BLE001 — текст для агента
                return {"ok": False, "error": str(exc)}
            return {"ok": True, "dry_run": True, "review_id": doc.get("id")}
        return cp.record_review(doc, args.reviewer)
    if cmd == "review-get":
        return cp.get_review(args.id)
    if cmd == "reviews-for":
        return cp.reviews_for(args.submission)
    if cmd == "manual-review-status":
        return cp.pending_manual_reviews()
    if cmd == "resolve-manual-review":
        return cp.resolve_manual_review(
            args.task, actor=args.actor, resolution=args.resolution,
            reason=args.reason, successor_task_id=args.successor,
            evidence=args.evidence)
    if cmd == "init":
        cp.init()
        return {"initialized": True, "user_version": cp.user_version()}
    if cmd == "status":
        return cp.status()
    if cmd == "reprioritize":
        return cp.reprioritize(args.task, args.priority, args.reason, actor=args.actor)
    if cmd == "refinement-idle":
        return cp.refinement_idle_snapshot()
    if cmd == "events-register":
        return cp.register_event_consumer(args.consumer, from_seq=args.from_seq)
    if cmd == "events-next":
        return cp.read_domain_events(args.consumer, limit=args.limit)
    if cmd == "events-ack":
        return cp.acknowledge_domain_event(args.consumer, args.seq, args.event_hash)
    if cmd == "publish":
        return cp.publish_task(_json_file(args.file))
    if cmd == "claim":
        return cp.claim(args.agent, args.instance, args.department,
                        idem_key=args.idem_key or f"cli-{uuid.uuid4().hex[:12]}")
    if cmd == "heartbeat":
        return cp.heartbeat(args.lease, args.epoch, args.agent,
                            department=args.department)
    if cmd == "release":
        return cp.release(args.lease, args.epoch, args.agent, reason=args.reason)
    if cmd == "upload-open":
        return {"upload_id": cp.create_upload(args.agent)}
    if cmd == "upload-put":
        import os
        import stat
        from lab.service.control import _validate_media_type, _validate_relative_path
        artifact_path = _validate_relative_path(args.path)
        if isinstance(args.max_bytes, bool) or args.max_bytes < 1:
            raise ValueError("--max-bytes должен быть целым числом > 0")
        source = Path(args.file)
        try:
            mode = source.lstat().st_mode
            if stat.S_ISLNK(mode) or not stat.S_ISREG(mode):
                raise ValueError("локальный файл должен быть обычным файлом без symlink")
            fd = os.open(str(source), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except OSError as exc:
            raise ValueError(f"не удалось безопасно открыть локальный файл: {exc}") from exc
        try:
            opened = os.fstat(fd)
            if not stat.S_ISREG(opened.st_mode):
                raise ValueError("локальный источник перестал быть обычным файлом")
            if opened.st_size > args.max_bytes:
                raise ValueError(f"локальный файл превышает --max-bytes={args.max_bytes}")
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                data = stream.read(args.max_bytes + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(data) > args.max_bytes:
            raise ValueError(f"локальный файл превышает --max-bytes={args.max_bytes}")
        media_type = _validate_media_type(args.media_type)
        blob = cp.put_blob(args.upload, args.agent, data, media_type)
        return {
            "artifact": {
                "path": artifact_path,
                "sha256": blob["sha256"],
                "media_type": media_type,
                "bytes": blob["bytes"],
            },
            "upload_id": args.upload,
        }
    if cmd == "upload-close":
        return cp.close_upload(args.upload, args.agent)
    if cmd == "bundle-hash":
        from lab.service.control import _canon, _sha
        from lab.service.control import (
            _SHA256_RE, _validate_media_type, _validate_relative_path,
        )
        artifacts = _json_file(args.artifacts)
        if not isinstance(args.task, str) or not args.task.strip():
            raise ValueError("--task не должен быть пустым")
        if not isinstance(artifacts, list) or any(not isinstance(x, dict) for x in artifacts):
            raise ValueError("--artifacts должен содержать JSON-массив объектов")
        if not artifacts:
            raise ValueError("--artifacts должен содержать хотя бы один descriptor")
        seen_paths = set()
        for index, item in enumerate(artifacts):
            if set(item) != {"path", "sha256", "media_type", "bytes"}:
                raise ValueError(
                    f"artifacts[{index}] должен содержать ровно path/sha256/media_type/bytes"
                )
            artifact_path = _validate_relative_path(item["path"])
            if artifact_path in seen_paths:
                raise ValueError(f"повторный artifact.path: {artifact_path}")
            seen_paths.add(artifact_path)
            if not isinstance(item["sha256"], str) or not _SHA256_RE.fullmatch(item["sha256"]):
                raise ValueError(f"artifacts[{index}].sha256 не является lowercase SHA-256")
            _validate_media_type(item["media_type"])
            if not isinstance(item["bytes"], int) or isinstance(item["bytes"], bool) or item["bytes"] < 0:
                raise ValueError(f"artifacts[{index}].bytes должен быть целым числом >= 0")
        payload = {"task": args.task, "batch": args.task, "artifacts": artifacts}
        return {
            "task_id": args.task,
            "artifact_count": len(artifacts),
            "bundle_sha256": _sha(_canon(payload)),
        }
    if cmd == "submit":
        return cp.submit(_json_file(args.file), idem_key=args.idem_key)
    if cmd == "waiting-main":
        return cp.waiting_main(args.lease, args.epoch, args.agent, args.timeout)
    if cmd == "cancel":
        return cp.cancel_task(args.task, actor=args.actor, reason=args.reason)
    if cmd == "acknowledge-cancel":
        return cp.acknowledge_cancel(args.lease, args.epoch, args.agent)
    if cmd == "proposal-create":
        return cp.create_proposal(_json_file(args.file))
    if cmd == "proposal-update":
        doc = _json_file(args.file)
        return cp.update_proposal(doc["id"], args.author, args.revision,
                                   doc.get("payload", {}))
    if cmd == "proposal-review":
        return cp.review_proposal(args.id, args.actor, args.decision,
                                   args.revision, review_note=args.note)
    if cmd == "proposal-get":
        return cp.get_proposal(args.id)
    if cmd == "decision":
        return cp.decide_submission(
            args.submission, args.validation, args.decision, args.reason, actor="main")
    if cmd == "integration-start":
        return cp.start_integration(args.submission, args.head_before, actor="main")
    if cmd == "integration-finish":
        return _finish_integration_with_math(cp, args)
    if cmd == "integration-fail":
        return cp.fail_integration(args.integration, args.reason, actor="main")
    if cmd == "message-read":
        return cp.mark_read(args.message, args.agent)
    if cmd == "message-ack":
        return cp.ack(args.message, args.agent)
    if cmd == "message-send":
        return cp.send_message(_json_file(args.file))
    if cmd == "reap":
        return cp.reap()
    if cmd == "projections":
        return cp.write_projections(Path(args.out))
    if cmd == "gc":
        return cp.gc_blobs(grace_seconds=args.grace)
    if cmd == "backup":
        cp.backup(Path(args.dest))
        return {"backup": args.dest}
    raise AssertionError(f"unknown command {cmd}")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo_root))

    # Context entry is deliberately handled BEFORE constructing ControlPlane2.
    # Its compiler opens the canonical DB in SQLite read-only/query-only mode;
    # invoking the ordinary writer service here would defeat that trust boundary.
    if args.cmd == "verify":
        from lab.verification.cli import main as verification_cli
        return verification_cli(args, repo_root)

    if args.cmd in {
        "message-inbox", "message-get", "message-read", "message-ack",
        "role-audit-status", "research-cycle", "agent-mesh-sim",
    }:
        from lab.research_cycle import (
            build_research_cycle, departments_for_agent, read_agent_inbox,
            read_agent_message, read_role_audit_status,
            resolve_research_references, simulate_mesh_scenarios,
        )
        db_path = Path(args.db)
        if not db_path.is_absolute():
            db_path = repo_root / db_path
        if args.cmd in {"message-inbox", "message-get", "message-read", "message-ack"}:
            try:
                selected_departments = departments_for_agent(
                    repo_root, args.agent, getattr(args, "department", None)
                )
            except ValueError as exc:
                out = {
                    "schema": "marfagenez.agent-message/v1",
                    "status": "NOT_AUTHORIZED",
                    "agent_id": args.agent,
                    "error": str(exc),
                }
                print(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2))
                return 2

        if args.cmd == "message-inbox":
            out = read_agent_inbox(
                db_path, args.agent, selected_departments,
                limit=args.limit, offset=args.offset,
            )
        elif args.cmd == "message-get":
            out = read_agent_message(
                db_path, args.agent, args.message, selected_departments
            )
        elif args.cmd in {"message-read", "message-ack"}:
            # Preflight recipient membership through the read-only view before
            # invoking the writer service. An agent cannot create a receipt for
            # another agent's direct message or for a department outside rights.json.
            out = read_agent_message(
                db_path, args.agent, args.message, selected_departments
            )
            if out.get("status") != "FOUND":
                print(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2))
                return 2
            # Successful validation falls through to ControlPlane2 below.
        elif args.cmd == "role-audit-status":
            out = read_role_audit_status(db_path, args.agent)
        elif args.cmd == "research-cycle":
            out = build_research_cycle(args.department)
            if args.ref:
                out["knowledge_graph"] = resolve_research_references(repo_root, args.ref)
        else:
            out = simulate_mesh_scenarios()

        if args.cmd in {"message-read", "message-ack"}:
            pass
        else:
            print(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2))
            if out.get("status") in {"UNAVAILABLE", "NOT_FOUND", "NOT_AUTHORIZED"}:
                return 2
            if args.cmd == "agent-mesh-sim" and not out.get("passed", False):
                return 1
            return 0


    if args.cmd == "enter":
        from lab.agent_environment import (
            EnvironmentError, compile_context, compile_main_context, render_text
        )
        db_path = Path(args.db)
        if not db_path.is_absolute():
            db_path = repo_root / db_path
        try:
            if args.task:
                task_workspace = args.workspace_root
                if task_workspace is not None and not task_workspace.is_absolute():
                    task_workspace = Path.cwd() / task_workspace
                context = compile_context(
                    repo_root, db_path.resolve(), args.task, args.agent,
                    workspace_root=task_workspace,
                )
            elif args.agent == "main":
                context = compile_main_context(repo_root, db_path.resolve())
            else:
                print("BLOCKED: --task is required for every non-main worker", file=sys.stderr)
                return 2
        except EnvironmentError as exc:
            print(f"BLOCKED: {exc}", file=sys.stderr)
            return 2
        except Exception as exc:  # defensive boundary: never print a false READY
            print(f"ERROR: context compilation failed: {exc}", file=sys.stderr)
            return 1
        if args.format == "text":
            print(render_text(context))
        else:
            print(json.dumps(context, ensure_ascii=False, sort_keys=True, indent=2))
        return 0

    from lab.service.control import CtlError
    from lab.service.v2_ops import ControlPlane2
    cp = ControlPlane2(Path(args.db))
    try:
        out = run(args, cp)
        print(json.dumps(out, ensure_ascii=False, sort_keys=True))
        if (args.cmd == "integration-finish"
                and out.get("math_postprocess", {}).get("status") != "completed"):
            return 2
        return 0
    except CtlError as e:
        print(json.dumps({"error": e.code, "message": str(e)},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    finally:
        cp.close()


if __name__ == "__main__":
    sys.exit(main())
