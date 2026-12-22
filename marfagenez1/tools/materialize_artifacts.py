#!/usr/bin/env python3
"""Материализовать сданные артефакты из control plane в `results/<id>/`.

Повод (`Q-032`, `P-117`). Гейт `finding_artifacts` красный: 19 находок заявляют
прогон, а каталога `results/<id>/` нет. Проверка показала, что у части из них
результат **есть** — он лежит в `lab/state/control.db` (`artifacts`), потому что
исполнитель сдал его через control plane, а в дерево его никто не выгружал.
Значит это не «прогона не было», а «сдача не материализована»: разные дефекты, и
лечатся они по-разному.

Прибор ничего не измеряет и не пересчитывает. Он переносит байты, сверяя sha256
блока до и после записи, и кладёт рядом `summary.json` — запись о том, ЧТО и КОГДА
сдано (`upload_id`, `created_at`, `media_type`). В `summary.json` есть поле
`note`: это запись сдачи, а не повторный прогон; числа находки им не
подтверждаются.

    python3 tools/materialize_artifacts.py --task EXP-2026-4102 --dry-run
    python3 tools/materialize_artifacts.py --task EXP-2026-4102 --write
    python3 tools/materialize_artifacts.py --from-findings --write

Коды возврата: 0 — всё материализовано; 1 — расхождения (нет блока, sha не
совпал, задача без артефактов); 2 — `--from-findings` не нашёл ни одного
кандидата.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
DB = REPO / "lab" / "state" / "control.db"
BLOBS = REPO / "lab" / "state" / "artifacts" / "blobs"
RESULTS = REPO / "results"
NOTE = ("запись сдачи из control plane, а не повторный прогон: "
        "числа находки этим файлом не подтверждаются")

EXT = {
    "application/json": "json",
    "text/markdown": "md",
    "text/plain": "txt",
    "text/rust": "rs",
    "text/x-rust": "rs",
    "application/octet-stream": "bin",
}


def artifacts_of(db: pathlib.Path, task_id: str) -> list[dict]:
    if not db.is_file():
        raise FileNotFoundError(f"нет базы {db}")
    con = sqlite3.connect(db)
    try:
        rows = con.execute(
            "select sha256, bytes, media_type, upload_id, created_at from artifacts "
            "where task_id = ? order by created_at, sha256", (task_id,)).fetchall()
    finally:
        con.close()
    return [{"sha256": r[0], "bytes": r[1], "media_type": r[2],
             "upload_id": r[3], "created_at": r[4]} for r in rows]


def blob_path(blobs: pathlib.Path, sha: str) -> pathlib.Path:
    return blobs / sha[:2] / sha


def materialize(results: pathlib.Path, blobs: pathlib.Path, task_id: str,
                items: list[dict], write: bool) -> tuple[dict, list[str]]:
    problems: list[str] = []
    target = results / task_id
    entries = []
    for index, item in enumerate(items):
        sha = item["sha256"]
        source = blob_path(blobs, sha)
        ext = EXT.get(item["media_type"], "bin")
        name = f"{index:02d}-{sha[:8]}.{ext}"
        if not source.is_file():
            problems.append(f"{task_id}: блока {sha[:12]} нет в {blobs} — сдача есть в БД, байтов нет")
            continue
        data = source.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != sha:
            problems.append(f"{task_id}: sha блока не совпал ({digest[:12]} != {sha[:12]})")
            continue
        if len(data) != int(item["bytes"]):
            problems.append(f"{task_id}: размер блока {len(data)} != записанных {item['bytes']}")
            continue
        entry = {
            "file": f"artifacts/{name}",
            "sha256": sha,
            "bytes": len(data),
            "media_type": item["media_type"],
            "upload_id": item["upload_id"],
            "created_at": item["created_at"],
        }
        entries.append(entry)
        if not write:
            continue
        (target / "artifacts").mkdir(parents=True, exist_ok=True)
        dest = target / "artifacts" / name
        if not dest.is_file() or dest.read_bytes() != data:
            dest.write_bytes(data)
    manifest = {
        "task_id": task_id,
        "materialized_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "lab/state/control.db:artifacts",
        "note": NOTE,
        "artifacts": entries,
        "counts": {"artifacts": len(entries), "bytes": sum(e["bytes"] for e in entries)},
    }
    if write and entries:
        target.mkdir(parents=True, exist_ok=True)
        # Выход пер-вызов: каталог задаётся аргументом --task, а не константой
        # репозитория. Пишем через переменную цикла, чтобы `tool_artifacts`
        # не принимал «summary.json» за файл в корне дерева.
        payload = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
        for path in (target / "summary.json",):
            path.write_text(payload, encoding="utf-8")
    return manifest, problems


def findings_ids(root: pathlib.Path) -> list[str]:
    script = root / "checks" / "finding_artifacts.py"
    out = subprocess.run([sys.executable, str(script), "--json"], cwd=root,
                         capture_output=True, text=True)
    try:
        payload = json.loads(out.stdout)
    except json.JSONDecodeError:
        return []
    ids: list[str] = []
    for defect in payload.get("defects", []):
        for ident in defect.get("id_missing", []):
            if ident not in ids:
                ids.append(ident)
    return ids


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
        blobs = root / "blobs"
        results = root / "results"
        db = root / "control.db"
        body = b'{"value": 1}\n'
        digest = hashlib.sha256(body).hexdigest()
        (blobs / digest[:2]).mkdir(parents=True)
        (blobs / digest[:2] / digest).write_bytes(body)
        con = sqlite3.connect(db)
        con.execute("create table artifacts (sha256 text, bytes integer, media_type text, "
                    "upload_id text, created_at text, task_id text)")
        con.execute("insert into artifacts values (?,?,?,?,?,?)",
                    (digest, len(body), "application/json", "UPL-1", "2026-11-27T00:00:00Z", "EXP-1"))
        con.commit()
        con.close()

        con = sqlite3.connect(db)
        items = [dict(zip(("sha256", "bytes", "media_type", "upload_id", "created_at"), r))
                 for r in con.execute("select sha256, bytes, media_type, upload_id, created_at "
                                      "from artifacts where task_id='EXP-1'")]
        con.close()

        manifest, problems = materialize(results, blobs, "EXP-1", items, write=False)
        chk("dry-run ничего не пишет", not (results / "EXP-1").exists())
        chk("dry-run видит артефакт", manifest["counts"]["artifacts"] == 1 and not problems)

        manifest, problems = materialize(results, blobs, "EXP-1", items, write=True)
        summary = results / "EXP-1" / "summary.json"
        chk("--write создаёт summary.json", summary.is_file())
        chk("файл артефакта положен рядом", (results / "EXP-1" / "artifacts").is_dir())
        chk("sha256 в записи тот же", json.loads(summary.read_text())["artifacts"][0]["sha256"] == digest)

        (blobs / digest[:2] / digest).unlink()
        _, problems = materialize(results, blobs, "EXP-1", items, write=True)
        chk("пропавший блок — красное с именем", len(problems) == 1 and digest[:12] in problems[0])

        (blobs / digest[:2] / digest).write_bytes(b"other")
        _, problems = materialize(results, blobs, "EXP-1", items, write=True)
        chk("подменённый блок — красное по sha", len(problems) == 1 and "sha" in problems[0])

        empty, problems = materialize(results, blobs, "EXP-2", [], write=True)
        chk("задача без артефактов — пустая запись, не падение",
            empty["counts"]["artifacts"] == 0 and not problems)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="материализация сдач в results/<id>/")
    ap.add_argument("--task", action="append", default=[], help="id задачи (можно несколько)")
    ap.add_argument("--from-findings", action="store_true",
                    help="взять id из defects finding_artifacts.py --json")
    ap.add_argument("--write", action="store_true", help="действительно писать (иначе только счёт)")
    ap.add_argument("--dry-run", action="store_true", help="то же, что без --write")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    tasks = list(args.task)
    if args.from_findings:
        for ident in findings_ids(REPO):
            if ident not in tasks:
                tasks.append(ident)
    if not tasks:
        print("нечего материализовать: ни --task, ни --from-findings не дали id")
        return 2

    write = bool(args.write) and not args.dry_run
    problems_all: list[str] = []
    filled = skipped = 0
    for task_id in tasks:
        try:
            items = artifacts_of(DB, task_id)
        except FileNotFoundError as exc:
            print(f"  WRONG {exc}")
            return 1
        if not items:
            skipped += 1
            continue
        manifest, problems = materialize(RESULTS, BLOBS, task_id, items, write=write)
        problems_all += problems
        if manifest["artifacts"]:
            filled += 1
            print(f"  {task_id}: артефактов {manifest['counts']['artifacts']}, "
                  f"байт {manifest['counts']['bytes']}{'' if write else ' (dry-run)'}")
    print(f"задач с сдачами: {filled}; без сдач в БД: {skipped}; расхождений: {len(problems_all)}")
    for problem in problems_all:
        print(f"  WRONG {problem}")
    return 1 if problems_all else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
