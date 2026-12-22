#!/usr/bin/env python3
"""tools/receipt.py — квитанция приёмки: один файл с хешами вместо ручной сборки.

## Зачем

Чтобы ответить «почему эта сдача считается принятой», приходилось собирать
руками `submissions` + `task_versions` + `validations` + `decisions` +
`integrations` + файлы артефактов: пять таблиц и дерево. Сборка каждый раз
новая, поэтому проверить её нечем: у ответа нет ни формы, ни адреса, ни
свидетеля.

Квитанция — один файл `docs/receipts/<SUB>.receipt.json` на одну УЖЕ принятую
сдачу. В нём записаны хеши входа (`task_version_sha256`, `bundle_sha256`,
`design_sha256`), вердикт валидатора (`validator_profile`, `validator_version`,
`validator_command`, `validator_rc`), список файлов с sha256, решение
(`decision_id`) и интеграция (`integration_id`, `commit`), версия модели
(`model_version`) и провенанс каждого поля — имя таблицы и колонки, откуда
поле взято.

## Квитанция производная, а не источник истины

`decisions` и `integrations` остаются единственным источником истины. Правила,
которые держат это свойство, проверяются прибором, а не обещанием:

1. база открывается ТОЛЬКО на чтение (`mode=ro`): квитанция не может записать
   ни строки в `decisions`/`integrations`/`submissions`;
2. при `--check` истиной считается база: если квитанция разошлась с
   `decisions`, красное называет поле квитанции, а не «устаревшее решение»;
3. квитанция не создаётся для сдачи, у которой нет принятого решения и
   интеграции: нечего заверять.

## Проверка в обе стороны

`--check` пересчитывает sha256 файлов артефактов ИЗ РЕПОЗИТОРИЯ и сверяет с
квитанцией: подмена одного файла краснит с его именем. На чистой сдаче
`--check` зелёный и печатает число проверенных файлов, квитанций и сверок с
базой.

## Нормализация концов строк (Q-050, решение владельца наряда 2026-12-07)

Файл считается совпавшим с квитанцией, если записанный sha256 равен хешу
СЫРЫХ байтов, LF-нормы (`b'\r\n' -> b'\n'`) ИЛИ CRLF-нормы
(`b'\n' -> b'\r\n'`). CRLF-норма нужна потому, что квитанции 04.12 выпущены
против CRLF-байтов: у LF-файла LF-норма равна сырым байтам и записанного
CRLF-хеша не достигает. Допуск НЕ поднимается: правка одного символа ломает
все три варианта, красное печатает имя файла. Причина правила — циклы 895/948
нормализовали корпус в LF, контент квитанций не менялся; образец —
`checks/bridge_copies_match.py` («живой файл на 9p может прийти с CRLF — это
не дрейф»). Размер краснит только вместе с хешем: при совпавшем сыром хеше
размер равен по построению, при совпавшей норме отличается ровно на снятые
концы строк (не дрейф). При несовпадении хеша печатаются и sha256, и размер.

## Использование

    python3 tools/receipt.py --submission SUB-EXP-2026-4111-1        # выписать
    python3 tools/receipt.py --submission SUB-X --dry-run --json     # показать
    python3 tools/receipt.py --list                                  # что можно выписать
    python3 tools/receipt.py --check                                 # сверить все
    python3 tools/receipt.py --check --submission SUB-X
    python3 tools/receipt.py --selftest

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего (нет квитанций
или нет `lab/state/control.db`: состояние лаборатории не версионируется).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import shutil
import sqlite3
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
SCHEMA = "receipt/v1"
TOOL_VERSION = "1.0.0"
DEFAULT_DB = pathlib.PurePosixPath("lab/state/control.db")
RECEIPT_DIR = "docs/receipts"
DESIGN_DIR = "docs/designs"

#: Поля квитанции. Список — контракт: `--selftest` требует, чтобы каждое имя
#: было названо в `docs/migrations/MIG-H2-receipts.md`, иначе документ и прибор
#: расходятся молча (класс дефекта P-064).
FIELDS = (
    "schema",
    "generated_at",
    "generator",
    "submission_id",
    "task_id",
    "task_version",
    "task_version_sha256",
    "bundle_sha256",
    "design_sha256",
    "design",
    "validator_profile",
    "validator_version",
    "validator_command",
    "validator_command_source",
    "validator_rc",
    "validator_rc_source",
    "artifacts",
    "decision_id",
    "decision",
    "integration_id",
    "integration_status",
    "model_version",
    "model_version_source",
    "commit",
    "commit_base",
    "submission_scientific_outcome",
    "provenance",
    "not_source_of_truth",
)

#: Поля, которые `--check` сверяет с базой. Истина здесь — база.
DB_FIELDS = (
    "task_id",
    "task_version",
    "task_version_sha256",
    "bundle_sha256",
    "validator_profile",
    "validator_version",
    "validator_rc",
    "decision_id",
    "decision",
    "integration_id",
    "integration_status",
    "commit",
    "submission_scientific_outcome",
)

PROVENANCE = {
    "submission_id": "submissions.id",
    "task_id": "submissions.task_id",
    "task_version": "submissions.task_version",
    "task_version_sha256": "task_versions.task_version_sha256",
    "bundle_sha256": "submissions.bundle_sha256",
    "design_sha256": "docs/designs/<task_id>.json | task_versions.payload_json#/spec",
    "validator_profile": "validations.validator_profile",
    "validator_version": "validations.validator_version",
    "validator_rc": "validations.payload_json#/checks[].rc",
    "artifacts[].sha256": "пересчитан из файла в репозитории (этот файл)",
    "artifacts[].submitted_sha256": "submissions.artifacts_json[].sha256",
    "decision_id": "decisions.id",
    "decision": "decisions.decision",
    "integration_id": "integrations.id",
    "integration_status": "integrations.status",
    "commit": "integrations.head_after",
    "commit_base": "submissions.base_commit",
    "model_version": "validations.payload_json#/model_version | submissions.toolchain_json#/model_version | task_versions.payload_json#/spec/model_version",
    "submission_scientific_outcome": "submissions.scientific_outcome",
}

NOT_SOURCE = (
    "Квитанция производная: источник истины — decisions и integrations "
    "(lab/state/control.db). Приёмка квитанцию не читает. Расхождение "
    "разрешается в пользу decisions; --check показывает именно это."
)


# ---------------------------------------------------------------- утилиты

def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(
        timespec="seconds").replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str | None:
    try:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def sha256_variants(path: pathlib.Path) -> tuple[str | None, str | None, str | None]:
    """(сырой, LF-норма, CRLF-норма) sha256 одного файла (Q-050)."""
    try:
        data = path.read_bytes()
    except OSError:
        return None, None, None
    return (
        sha256_bytes(data),
        sha256_bytes(data.replace(b"\r\n", b"\n")),
        sha256_bytes(data.replace(b"\n", b"\r\n")),
    )


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"))


def connect_ro(db: pathlib.Path) -> sqlite3.Connection:
    """Только чтение. Квитанция не имеет права ничего записать в базу."""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _rows(conn: sqlite3.Connection, sql: str, args: tuple) -> list[sqlite3.Row]:
    try:
        return list(conn.execute(sql, args))
    except sqlite3.Error:
        return []


def _json(text) -> dict:
    if not text:
        return {}
    if isinstance(text, dict):
        return text
    try:
        value = json.loads(text)
    except (ValueError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}


def _json_list(text) -> list:
    if isinstance(text, list):
        return text
    try:
        value = json.loads(text or "[]")
    except (ValueError, TypeError):
        return []
    return value if isinstance(value, list) else []


# ---------------------------------------------------------------- цель

def chain(conn: sqlite3.Connection, submission_id: str) -> dict:
    """Цепочка substition -> validation -> decision -> integration из базы."""
    sub = _rows(conn, "SELECT * FROM submissions WHERE id=?", (submission_id,))
    if not sub:
        return {"error": f"нет сдачи {submission_id}"}
    submission = dict(sub[0])
    tv = _rows(conn, "SELECT task_version_sha256, payload_json FROM task_versions "
                     "WHERE task_id=? AND version=?",
               (submission["task_id"], submission["task_version"]))
    validation = _rows(conn, "SELECT * FROM validations WHERE submission_id=? "
                             "ORDER BY created_at DESC", (submission_id,))
    val = None
    for row in validation:
        if row["bundle_sha256"] == submission["bundle_sha256"]:
            val = dict(row)
            break
    if val is None and validation:
        val = dict(validation[0])
    decision = _rows(conn, "SELECT * FROM decisions WHERE submission_id=? "
                           "ORDER BY created_at DESC", (submission_id,))
    decisions = [dict(r) for r in decision]
    accepted = None
    if val is not None:
        for row in decisions:
            if row["decision"] == "accepted" and row["validation_id"] == val["id"]:
                accepted = row
                break
    if accepted is None:
        for row in decisions:
            if row["decision"] == "accepted":
                accepted = row
                break
    integration = None
    if accepted is not None:
        ints = _rows(conn, "SELECT * FROM integrations WHERE submission_id=? "
                           "AND decision_id=? ORDER BY started_at DESC",
                     (submission_id, accepted["id"]))
        if ints:
            integration = dict(ints[0])
    return {
        "submission": submission,
        "task_version": dict(tv[0]) if tv else None,
        "validation": val,
        "decisions": decisions,
        "decision": accepted,
        "integration": integration,
    }


def validator_rc_of(payload: dict) -> tuple[int, str]:
    """rc валидатора из записанных проверок: 0 тогда и только тогда, когда все 0."""
    if "validator_rc" in payload and isinstance(payload["validator_rc"], int):
        return payload["validator_rc"], "validations.payload_json#/validator_rc"
    checks = payload.get("checks")
    if not isinstance(checks, list) or not checks:
        return -1, "не записан (в validation.payload_json нет checks)"
    rcs = [c.get("rc") for c in checks if isinstance(c, dict)]
    rcs = [r for r in rcs if isinstance(r, int)]
    if not rcs:
        return -1, "не записан (в checks нет целых rc)"
    for rc in rcs:
        if rc != 0:
            return rc, "validations.payload_json#/checks[].rc (первый ненулевой)"
    return 0, "validations.payload_json#/checks[].rc (все нули)"


def validator_command_of(payload: dict, supplied: str | None) -> tuple[str | None, str]:
    for key in ("validator_command", "command"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value, f"validations.payload_json#/{key}"
    if supplied:
        return supplied, "аргумент --validator-command"
    return None, "не записана валидатором и не передана: квитанция не выдумывает команду"


def model_version_of(submission: dict, validation_payload: dict) -> tuple[str | None, str]:
    for value, source in (
        (validation_payload.get("model_version"), "validations.payload_json#/model_version"),
        (_json(submission.get("toolchain_json")).get("model_version"),
         "submissions.toolchain_json#/model_version"),
    ):
        if isinstance(value, str) and value.strip():
            return value, source
    return None, "не записана"


def design_block(root: pathlib.Path, link: dict) -> tuple[str, dict]:
    """(design_sha256, design). Файл спеки, если он есть; иначе запись из task_versions."""
    submission = link["submission"]
    task_id = submission["task_id"]
    rel = f"{DESIGN_DIR}/{task_id}.json"
    path = root / rel
    if path.is_file():
        digest = sha256_file(path)
        return digest, {"source": rel, "sha256": digest}
    payload = _json((link["task_version"] or {}).get("payload_json"))
    record = {
        "task_id": task_id,
        "task_version": submission["task_version"],
        "title": payload.get("title"),
        "spec": payload.get("spec"),
    }
    digest = sha256_bytes(canonical(record).encode("utf-8"))
    return digest, {"source": "task_versions.payload_json#/spec",
                    "sha256": digest, "record": record}


def artifacts_block(root: pathlib.Path, submission: dict) -> tuple[list[dict], list[str]]:
    items: list[dict] = []
    problems: list[str] = []
    for entry in _json_list(submission.get("artifacts_json")):
        if not isinstance(entry, dict):
            continue
        rel = entry.get("path") or ""
        path = root / rel
        actual = sha256_file(path) if rel else None
        item = {
            "path": rel,
            "sha256": actual,
            "submitted_sha256": entry.get("sha256"),
            "bytes": path.stat().st_size if path.is_file() else None,
            "submitted_bytes": entry.get("bytes"),
            "media_type": entry.get("media_type"),
        }
        items.append(item)
        if actual is None:
            problems.append(f"{rel}: файла нет в репозитории — квитанция без него невозможна")
        elif entry.get("sha256") and actual != entry["sha256"]:
            problems.append(
                f"{rel}: sha256 в дереве {actual[:12]} != заявленного в сдаче "
                f"{str(entry.get('sha256'))[:12]}")
    if not items:
        problems.append("у сдачи нет artifacts_json — заверять нечего")
    return items, problems


def build_receipt(db: pathlib.Path, root: pathlib.Path, submission_id: str,
                  validator_command: str | None = None) -> tuple[dict | None, list[str]]:
    """Квитанция для одной УЖЕ принятой сдачи. (квитанция | None, проблемы)."""
    conn = connect_ro(db)
    try:
        link = chain(conn, submission_id)
    finally:
        conn.close()
    if "error" in link:
        return None, [link["error"]]
    submission = link["submission"]
    problems: list[str] = []
    if submission.get("status") != "accepted":
        problems.append(
            f"сдача {submission_id} в статусе {submission.get('status')!r}, "
            "а не accepted: квитанция выдаётся только принятой сдаче")
    decision = link["decision"]
    if decision is None:
        problems.append("нет принятого решения (decisions.decision='accepted') — заверять нечем")
    integration = link["integration"]
    if integration is None:
        problems.append("нет интеграции (integrations) для принятого решения")
    elif integration.get("status") != "integrated" or not integration.get("head_after"):
        problems.append(
            f"интеграция {integration.get('id')} в статусе {integration.get('status')!r}"
            f" (head_after={integration.get('head_after')})")
    validation = link["validation"]
    if validation is None:
        problems.append("нет записи validations для этой сдачи")
    if problems:
        return None, problems

    payload = _json(validation.get("payload_json"))
    rc, rc_source = validator_rc_of(payload)
    command, command_source = validator_command_of(payload, validator_command)
    model_version, model_source = model_version_of(submission, payload)
    design_sha, design = design_block(root, link)
    artifacts, art_problems = artifacts_block(root, submission)
    problems.extend(art_problems)

    receipt = {
        "schema": SCHEMA,
        "generated_at": now_iso(),
        "generator": {"tool": "tools/receipt.py", "version": TOOL_VERSION},
        "submission_id": submission_id,
        "task_id": submission["task_id"],
        "task_version": submission["task_version"],
        "task_version_sha256": (link["task_version"] or {}).get("task_version_sha256"),
        "bundle_sha256": submission.get("bundle_sha256"),
        "design_sha256": design_sha,
        "design": design,
        "validator_profile": validation.get("validator_profile"),
        "validator_version": validation.get("validator_version"),
        "validator_command": command,
        "validator_command_source": command_source,
        "validator_rc": rc,
        "validator_rc_source": rc_source,
        "artifacts": artifacts,
        "decision_id": decision.get("id"),
        "decision": decision.get("decision"),
        "integration_id": integration.get("id"),
        "integration_status": integration.get("status"),
        "model_version": model_version,
        "model_version_source": model_source,
        "commit": integration.get("head_after"),
        "commit_base": submission.get("base_commit"),
        "submission_scientific_outcome": submission.get("scientific_outcome"),
        "provenance": PROVENANCE,
        "not_source_of_truth": NOT_SOURCE,
    }
    return receipt, problems


def receipt_path(root: pathlib.Path, submission_id: str) -> pathlib.Path:
    return root / RECEIPT_DIR / f"{submission_id}.receipt.json"


# ---------------------------------------------------------------- --list

def list_accepted(db: pathlib.Path) -> list[dict]:
    conn = connect_ro(db)
    try:
        rows = _rows(conn, "SELECT id, task_id, scientific_outcome FROM submissions "
                           "WHERE status='accepted' ORDER BY submitted_at DESC", ())
        out = []
        for row in rows:
            link = chain(conn, row["id"])
            out.append({
                "submission_id": row["id"],
                "task_id": row["task_id"],
                "decision_id": (link["decision"] or {}).get("id"),
                "integration_id": (link["integration"] or {}).get("id"),
                "commit": (link["integration"] or {}).get("head_after"),
            })
        return out
    finally:
        conn.close()


# ---------------------------------------------------------------- --check

def check_one(root: pathlib.Path, db: pathlib.Path | None, path: pathlib.Path
              ) -> tuple[list[str], dict]:
    """Сверить квитанцию с файлами репозитория и (если есть база) с decisions."""
    problems: list[str] = []
    stats = {"artifacts": 0, "db_compared": False}
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{path}: квитанция не читается как JSON ({exc})"], stats
    missing = [f for f in FIELDS if f not in receipt]
    if missing:
        problems.append(f"{path}: нет полей {missing} — квитанция неполна")
    if receipt.get("schema") != SCHEMA:
        problems.append(f"{path}: schema={receipt.get('schema')!r}, ожидалось {SCHEMA!r}")

    for item in receipt.get("artifacts") or []:
        rel = item.get("path") or ""
        stats["artifacts"] += 1
        target = root / rel
        actual = sha256_file(target)
        if actual is None:
            problems.append(f"{rel}: файла нет в репозитории")
            continue
        # Q-050: совпадение по сырым ИЛИ LF-норме ИЛИ CRLF-норме байтов.
        _, lf_sha, crlf_sha = sha256_variants(target)

        def _matches(recorded) -> bool:
            return recorded is not None and recorded in (actual, lf_sha, crlf_sha)

        rec = item.get("sha256")
        sub_sha = item.get("submitted_sha256")
        if not _matches(rec):
            problems.append(
                f"{rel}: sha256 файла {actual[:12]} != записанного в квитанции "
                f"{str(rec)[:12]}")
        elif sub_sha and not _matches(sub_sha):
            problems.append(
                f"{rel}: файл {actual[:12]} != заявленного при сдаче "
                f"{str(sub_sha)[:12]}")
        if item.get("bytes") is not None and target.is_file() \
                and target.stat().st_size != item["bytes"] \
                and not _matches(rec):
            # размер краснит только вместе с хешем: при совпавшем сыром хеше
            # размер равен по построению, при совпавшей норме отличается ровно
            # на снятые концы строк (не дрейф, Q-050).
            problems.append(f"{rel}: размер {target.stat().st_size} != {item['bytes']}")

    design = receipt.get("design") or {}
    source = design.get("source")
    if source and source.startswith(DESIGN_DIR):
        digest = sha256_file(root / source)
        if digest != receipt.get("design_sha256"):
            problems.append(
                f"{source}: sha256 файла спеки {digest} != design_sha256 "
                f"{receipt.get('design_sha256')}")
    elif source == "task_versions.payload_json#/spec":
        record = design.get("record")
        digest = sha256_bytes(canonical(record).encode("utf-8")) if record else None
        if digest != receipt.get("design_sha256"):
            problems.append(
                "design.record: sha256 записи спеки не совпал с design_sha256")
    else:
        problems.append(f"{path}: источник спеки не назван (design.source={source!r})")

    if db is not None and db.is_file():
        conn = connect_ro(db)
        try:
            link = chain(conn, receipt.get("submission_id") or "")
        finally:
            conn.close()
        if "error" in link:
            problems.append(f"база: {link['error']}")
        else:
            submission = link["submission"]
            val = link["validation"] or {}
            payload = _json(val.get("payload_json"))
            rc, _ = validator_rc_of(payload)
            truth = {
                "task_id": submission.get("task_id"),
                "task_version": submission.get("task_version"),
                "task_version_sha256": (link["task_version"] or {}).get("task_version_sha256"),
                "bundle_sha256": submission.get("bundle_sha256"),
                "validator_profile": val.get("validator_profile"),
                "validator_version": val.get("validator_version"),
                "validator_rc": rc,
                "decision_id": (link["decision"] or {}).get("id"),
                "decision": (link["decision"] or {}).get("decision"),
                "integration_id": (link["integration"] or {}).get("id"),
                "integration_status": (link["integration"] or {}).get("status"),
                "commit": (link["integration"] or {}).get("head_after"),
                "submission_scientific_outcome": submission.get("scientific_outcome"),
            }
            stats["db_compared"] = True
            for field in DB_FIELDS:
                if receipt.get(field) != truth[field]:
                    problems.append(
                        f"{path.name}: {field} в квитанции {receipt.get(field)!r} "
                        f"!= в базе {truth[field]!r} — истина в decisions")
            submitted = {e.get("path"): e.get("sha256")
                         for e in _json_list(submission.get("artifacts_json"))
                         if isinstance(e, dict)}
            in_receipt = {i.get("path"): i.get("submitted_sha256")
                          for i in receipt.get("artifacts") or []}
            if submitted != in_receipt:
                only = sorted(set(submitted) ^ set(in_receipt))
                problems.append(
                    f"{path.name}: список артефактов разошёлся со сдачей {only[:5]}")
    return problems, stats


def _submissions_empty(db: pathlib.Path) -> bool:
    """True, если сверять с базой нечем: таблицы submissions нет или она пуста.

    Пустая база — seed схемы без данных (hosted-раннер, Q-049/Q-050): она не
    доказывает утрату сдач. Частичная база (есть хоть одна сдача) сверяется
    строго, как раньше.
    """
    try:
        conn = connect_ro(db)
    except sqlite3.Error:
        return True
    try:
        n = conn.execute("select count(*) from submissions").fetchone()[0]
        return n == 0
    except sqlite3.Error:
        return True
    finally:
        conn.close()


def check_all(root: pathlib.Path, db: pathlib.Path | None,
              submission_id: str | None) -> tuple[list[str], dict]:
    problems: list[str] = []
    stats = {"receipts": 0, "artifacts": 0, "db_compared": 0, "no_db": False,
             "db_empty": False}
    if submission_id:
        paths = [receipt_path(root, submission_id)]
        if not paths[0].is_file():
            return [f"нет квитанции {paths[0].relative_to(root)}"], stats
    else:
        directory = root / RECEIPT_DIR
        paths = sorted(directory.glob("*.receipt.json")) if directory.is_dir() else []
        if not paths:
            return [], stats
    if db is not None and not db.is_file():
        db = None
    if db is not None and _submissions_empty(db):
        # Q-049/Q-050: пустая таблица submissions (seed схемы без данных) не
        # доказывает «нет сдачи SUB-…» — сверка с решениями не исполнена, как
        # при отсутствующем файле базы. Хеши файлов при этом проверяются
        # полностью. Частичная база сверяется строго.
        db = None
        stats["db_empty"] = True
    for path in paths:
        item_problems, item_stats = check_one(root, db, path)
        problems.extend(item_problems)
        stats["receipts"] += 1
        stats["artifacts"] += item_stats["artifacts"]
        stats["db_compared"] += 1 if item_stats["db_compared"] else 0
    if db is None and paths:
        stats["no_db"] = True
    return problems, stats


# ---------------------------------------------------------------- selftest

def _fixture(tmp: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """Дерево и база, повторяющие нужные колонки сервиса. Возврат: (root, db)."""
    root = tmp / "repo"
    (root / "results" / "demo").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "results" / "demo" / "one.json").write_text('{"a":1}\n', encoding="utf-8")
    (root / "results" / "demo" / "two.csv").write_text("x,y\n1,2\n", encoding="utf-8")
    (root / DESIGN_DIR).mkdir()
    db = tmp / "control.db"
    conn = sqlite3.connect(db)
    conn.executescript("""
        CREATE TABLE tasks (id TEXT PRIMARY KEY, department TEXT, status TEXT,
            priority INTEGER, current_version INTEGER);
        CREATE TABLE task_versions (task_id TEXT, version INTEGER,
            task_version_sha256 TEXT, payload_json TEXT);
        CREATE TABLE submissions (id TEXT PRIMARY KEY, task_id TEXT, task_version INTEGER,
            task_version_sha256 TEXT, bundle_sha256 TEXT, artifacts_json TEXT,
            toolchain_json TEXT, environment_json TEXT, scientific_outcome TEXT,
            base_commit TEXT, status TEXT, submitted_at TEXT);
        CREATE TABLE validations (id TEXT PRIMARY KEY, submission_id TEXT,
            bundle_sha256 TEXT, validator_profile TEXT, validator_version TEXT,
            recommendation TEXT, payload_json TEXT, created_at TEXT);
        CREATE TABLE decisions (id TEXT PRIMARY KEY, submission_id TEXT,
            validation_id TEXT, decision TEXT, reason TEXT, payload_json TEXT,
            created_at TEXT);
        CREATE TABLE integrations (id TEXT PRIMARY KEY, submission_id TEXT,
            decision_id TEXT, status TEXT, base_commit TEXT, head_before TEXT,
            head_after TEXT, changed_files_json TEXT, started_at TEXT, finished_at TEXT);
    """)
    one = sha256_file(root / "results" / "demo" / "one.json")
    two = sha256_file(root / "results" / "demo" / "two.csv")
    artifacts = [
        {"path": "results/demo/one.json", "sha256": one, "bytes": 8,
         "media_type": "application/json"},
        {"path": "results/demo/two.csv", "sha256": two, "bytes": 8,
         "media_type": "text/csv"},
    ]
    conn.execute("INSERT INTO tasks VALUES ('EXP-DEMO-1','experiments','integrated',1,1)")
    conn.execute("INSERT INTO task_versions VALUES ('EXP-DEMO-1',1,?,?)",
                 ("a" * 64, json.dumps({"title": "демо", "spec": {"statement": "s"}})))
    conn.execute("INSERT INTO submissions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                 ("SUB-DEMO-1", "EXP-DEMO-1", 1, "a" * 64, "b" * 64,
                  json.dumps(artifacts), json.dumps({"python": "3.14.4"}),
                  json.dumps({"os": "linux"}), "passed", "c" * 40, "accepted",
                  "2026-12-04T00:00:00Z"))
    conn.execute("INSERT INTO validations VALUES (?,?,?,?,?,?,?,?)",
                 ("VAL-SUB-DEMO-1-01", "SUB-DEMO-1", "b" * 64, "experiments-v1",
                  "1.0.0", "accepted",
                  json.dumps({"checks": [{"name": "a", "rc": 0},
                                         {"name": "b", "rc": 0}],
                              "validator_command": "python3 checks/demo.py"}),
                  "2026-12-04T00:01:00Z"))
    conn.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?,?)",
                 ("DEC-DEMO-1", "SUB-DEMO-1", "VAL-SUB-DEMO-1-01", "accepted",
                  "принято", "{}", "2026-12-04T00:02:00Z"))
    conn.execute("INSERT INTO integrations VALUES (?,?,?,?,?,?,?,?,?,?)",
                 ("INT-DEMO-1", "SUB-DEMO-1", "DEC-DEMO-1", "integrated", "c" * 40,
                  "c" * 40, "d" * 40, "[]", "2026-12-04T00:03:00Z",
                  "2026-12-04T00:10:00Z"))
    conn.commit()
    conn.close()
    return root, db


def selftest() -> int:
    cases: list[tuple[str, bool, str]] = []

    def case(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001 — проба обязана назвать падение
            ok, detail = False, f"исключение: {exc!r}"
        cases.append((name, ok, detail))

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="receipt-selftest-"))
    try:
        root, db = _fixture(tmp)

        def receipt_for_accepted_submission():
            receipt, problems = build_receipt(db, root, "SUB-DEMO-1")
            if problems or receipt is None:
                return False, f"проблемы: {problems}"
            for field in DB_FIELDS:
                if receipt.get(field) in (None, "", []):
                    return False, f"поле {field} пусто"
            if receipt["decision_id"] != "DEC-DEMO-1" or receipt["decision"] != "accepted":
                return False, f"решение не то: {receipt['decision_id']} {receipt['decision']}"
            if receipt["integration_id"] != "INT-DEMO-1" or receipt["commit"] != "d" * 40:
                return False, f"интеграция не та: {receipt['integration_id']} {receipt['commit']}"
            if receipt["validator_rc"] != 0:
                return False, f"validator_rc={receipt['validator_rc']}"
            if len(receipt["artifacts"]) != 2:
                return False, f"артефактов {len(receipt['artifacts'])}, ожидалось 2"
            assert set(receipt) == set(FIELDS), sorted(set(FIELDS) ^ set(receipt))
            return True, "поля на месте, decision/integration из базы"

        def fields_named_in_doc():
            doc = REPO / "docs" / "migrations" / "MIG-H2-receipts.md"
            if not doc.is_file():
                return False, f"нет документа {doc.name}"
            text = doc.read_text(encoding="utf-8")
            missing = [f for f in FIELDS if f"`{f}`" not in text]
            if missing:
                return False, f"документ не называет поля: {missing}"
            return True, f"документ называет все {len(FIELDS)} полей"

        def no_source_of_truth_duplication():
            before = _table_dump(db)
            receipt, problems = build_receipt(db, root, "SUB-DEMO-1")
            if receipt is None:
                return False, f"квитанция не собрана: {problems}"
            after = _table_dump(db)
            if before != after:
                return False, "квитанция изменила базу"
            conn = connect_ro(db)
            try:
                conn.execute("DELETE FROM decisions")
                return False, "запись в базу через квитанцию прошла — не read-only"
            except sqlite3.Error:
                pass
            finally:
                conn.close()
            not_accepted = db.parent / "not-accepted.db"
            shutil.copyfile(db, not_accepted)
            ref = sqlite3.connect(not_accepted)
            ref.execute("UPDATE submissions SET status='needs_work' WHERE id='SUB-DEMO-1'")
            ref.commit()
            ref.close()
            receipt, problems = build_receipt(not_accepted, root, "SUB-DEMO-1")
            if receipt is not None:
                return False, "квитанция выдана непринятой сдаче"
            if not any("accepted" in p for p in problems):
                return False, f"отказ без причины про accepted: {problems}"
            return True, "база не изменилась, запись отклонена, непринятой сдаче квитанции нет"

        def check_green_on_clean():
            receipt, problems = build_receipt(db, root, "SUB-DEMO-1")
            if receipt is None:
                return False, f"квитанция не собрана: {problems}"
            write_receipt(root, receipt)
            problems, stats = check_all(root, db, None)
            if problems:
                return False, f"на чистом дереве красное: {problems}"
            if stats["receipts"] != 1 or stats["artifacts"] != 2 or stats["db_compared"] != 1:
                return False, f"числа не те: {stats}"
            return True, f"квитанций 1, файлов 2, сверок с базой 1: {stats}"

        def check_detects_tampered_artifact():
            write_receipt(root, build_receipt(db, root, "SUB-DEMO-1")[0])
            target = root / "results" / "demo" / "one.json"
            original = target.read_bytes()
            target.write_bytes(original + b" ")
            try:
                problems, _ = check_all(root, db, None)
                if not problems:
                    return False, "подмена файла не покраснила"
                if not any("results/demo/one.json" in p for p in problems):
                    return False, f"красное без имени файла: {problems}"
                return True, f"красное назвало файл: {problems[0][:60]}…"
            finally:
                target.write_bytes(original)

        def check_decisions_win_over_receipt():
            write_receipt(root, build_receipt(db, root, "SUB-DEMO-1")[0])
            path = receipt_path(root, "SUB-DEMO-1")
            data = json.loads(path.read_text(encoding="utf-8"))
            data["decision_id"] = "DEC-FAKE"
            path.write_text(json.dumps(data), encoding="utf-8")
            try:
                problems, _ = check_all(root, db, None)
                if not any("decision_id" in p and "баз" in p for p in problems):
                    return False, f"подменённый decision_id не пойман: {problems}"
                return True, "квитанция разошлась с decisions — красное по decision_id"
            finally:
                write_receipt(root, build_receipt(db, root, "SUB-DEMO-1")[0])

        import hashlib as _h

        def _rec_variants(data: bytes) -> tuple[str, int, str, int]:
            crlf = data.replace(b"\n", b"\r\n")
            return _h.sha256(data).hexdigest(), len(data), _h.sha256(crlf).hexdigest(), len(crlf)

        def check_accepts_lf_against_crlf_receipt():
            # (а) LF-байты файла против CRLF-квитанции -> зелено (Q-050)
            write_receipt(root, build_receipt(db, root, "SUB-DEMO-1")[0])
            target = root / "results" / "demo" / "one.json"
            original = target.read_bytes()
            lf_sha, _, crlf_sha, crlf_len = _rec_variants(original)
            path = receipt_path(root, "SUB-DEMO-1")
            data = json.loads(path.read_text(encoding="utf-8"))
            for it in data["artifacts"]:
                if it["path"].endswith("one.json"):
                    it["sha256"] = crlf_sha
                    it["bytes"] = crlf_len
            path.write_text(json.dumps(data), encoding="utf-8")
            try:
                problems, _ = check_all(root, db, None)
                if problems:
                    return False, f"LF против CRLF-квитанции красное: {problems}"
                return True, "LF-файл совпал с CRLF-квитанцией через CRLF-норму"
            finally:
                target.write_bytes(original)

        def check_detects_one_char_in_crlf():
            # (б) один изменённый символ в CRLF-файле -> красное с именем
            write_receipt(root, build_receipt(db, root, "SUB-DEMO-1")[0])
            target = root / "results" / "demo" / "one.json"
            original = target.read_bytes()
            i = min(3, len(original) - 1)
            broken = original[:i] + bytes([original[i] ^ 0x01]) + original[i + 1:]
            crlf_sha, _, _, _ = _rec_variants(original)
            path = receipt_path(root, "SUB-DEMO-1")
            data = json.loads(path.read_text(encoding="utf-8"))
            for it in data["artifacts"]:
                if it["path"].endswith("one.json"):
                    it["sha256"] = crlf_sha
            path.write_text(json.dumps(data), encoding="utf-8")
            target.write_bytes(broken)
            try:
                problems, _ = check_all(root, db, None)
                if not any("results/demo/one.json" in x for x in problems):
                    return False, f"красное без имени файла: {problems}"
                return True, f"подмена в CRLF поймана: {problems[0][:50]}…"
            finally:
                target.write_bytes(original)

        def check_detects_size_neither_raw_nor_norm():
            # (в) размер не совпадает ни с raw, ни с нормой -> красное с именем
            write_receipt(root, build_receipt(db, root, "SUB-DEMO-1")[0])
            target = root / "results" / "demo" / "one.json"
            original = target.read_bytes()
            crlf_sha, crlf_len, _, _ = _rec_variants(original)
            target.write_bytes(original + b"extra\n")
            path = receipt_path(root, "SUB-DEMO-1")
            data = json.loads(path.read_text(encoding="utf-8"))
            for it in data["artifacts"]:
                if it["path"].endswith("one.json"):
                    it["sha256"] = crlf_sha
                    it["bytes"] = crlf_len
            path.write_text(json.dumps(data), encoding="utf-8")
            try:
                problems, _ = check_all(root, db, None)
                if not any("results/demo/one.json" in x for x in problems):
                    return False, f"красное без имени файла: {problems}"
                return True, "хвост сверх CRLF-версии пойман по имени"
            finally:
                target.write_bytes(original)

        def check_empty_db_degrades_honestly():
            # (г) пустая база (seed без данных) — сверить нечего, хеши файлов
            # проверяются; «нет сдачи» не объявляется
            import shutil as _sh
            empty_db = db.parent / "empty-seed.db"
            _sh.copyfile(db, empty_db)
            conn = sqlite3.connect(empty_db)
            conn.execute("DELETE FROM submissions")
            conn.execute("DELETE FROM validations")
            conn.execute("DELETE FROM decisions")
            conn.execute("DELETE FROM integrations")
            conn.execute("DELETE FROM task_versions")
            conn.commit()
            conn.close()
            write_receipt(root, build_receipt(db, root, "SUB-DEMO-1")[0])
            problems, stats = check_all(root, empty_db, None)
            if problems:
                return False, f"пустая база объявила сдачу утраченной: {problems}"
            if not stats.get("db_empty"):
                return False, f"db_empty не проставлен: {stats}"
            return True, "пустая база: сверка не исполнена, хеши файлов зелёные"

        def check_partial_db_stays_strict():
            # (д) частичная база (есть чужая сдача, нашей нет) — строго: «нет сдачи»
            import shutil as _sh
            partial_db = db.parent / "partial.db"
            _sh.copyfile(db, partial_db)
            conn = sqlite3.connect(partial_db)
            conn.execute("DELETE FROM submissions WHERE id = 'SUB-DEMO-1'")
            conn.execute("INSERT INTO submissions (id, status) VALUES ('SUB-OTHER-1', 'accepted')")
            conn.commit()
            conn.close()
            write_receipt(root, build_receipt(db, root, "SUB-DEMO-1")[0])
            problems, stats = check_all(root, partial_db, None)
            if not any("нет сдачи SUB-DEMO-1" in x or "SUB-DEMO-1" in x for x in problems):
                return False, f"частичная база не поймала утрату сдачи: {problems}"
            if stats.get("db_empty"):
                return False, "частичная база ошибочно помечена пустой"
            return True, "частичная база сверяется строго: нет сдачи SUB-DEMO-1"

        case("receipt_for_accepted_submission", receipt_for_accepted_submission)
        case("check_empty_db_degrades_honestly", check_empty_db_degrades_honestly)
        case("check_partial_db_stays_strict", check_partial_db_stays_strict)
        case("check_accepts_lf_against_crlf_receipt", check_accepts_lf_against_crlf_receipt)
        case("check_detects_one_char_in_crlf", check_detects_one_char_in_crlf)
        case("check_detects_size_neither_raw_nor_norm", check_detects_size_neither_raw_nor_norm)
        case("fields_named_in_doc", fields_named_in_doc)
        case("no_source_of_truth_duplication", no_source_of_truth_duplication)
        case("check_green_on_clean", check_green_on_clean)
        case("check_detects_tampered_artifact", check_detects_tampered_artifact)
        case("decisions_win_over_receipt", check_decisions_win_over_receipt)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    bad = [name for name, ok, _ in cases if not ok]
    for name, ok, detail in cases:
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: {detail}")
    print(f"SELFTEST receipt: {len(cases) - len(bad)} ok, {len(bad)} bad")
    return 0 if not bad else 1


def _table_dump(db: pathlib.Path) -> dict:
    conn = connect_ro(db)
    try:
        out = {}
        for table in ("submissions", "validations", "decisions", "integrations",
                      "task_versions"):
            rows = _rows(conn, f"SELECT * FROM {table}", ())
            out[table] = canonical([dict(r) for r in rows])
        return out
    finally:
        conn.close()


def write_receipt(root: pathlib.Path, receipt: dict) -> pathlib.Path:
    path = receipt_path(root, receipt["submission_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return path


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="receipt", description="Квитанция приёмки: один файл с хешами")
    parser.add_argument("--submission", help="id сдачи (SUB-…)")
    parser.add_argument("--check", action="store_true",
                        help="пересчитать хеши из репозитория и сверить с базой")
    parser.add_argument("--list", action="store_true",
                        help="принятые сдачи и их решения/интеграции")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="не писать файл")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--db", default=None, help="путь к control.db")
    parser.add_argument("--root", default=None, help="корень репозитория")
    parser.add_argument("--validator-command", default=None,
                        help="команда валидатора, если валидатор её не записал")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    root = pathlib.Path(args.root).resolve() if args.root else REPO
    db = pathlib.Path(args.db) if args.db else root / DEFAULT_DB

    if args.list:
        if not db.is_file():
            print(f"нет базы {db}: состояние лаборатории не версионируется")
            return 3
        rows = list_accepted(db)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            print(f"принятых сдач: {len(rows)}")
            for row in rows:
                mark = "квитанция есть" if receipt_path(root, row["submission_id"]).is_file() \
                    else "квитанции нет"
                print(f"  {row['submission_id']}: {row['decision_id']} / "
                      f"{row['integration_id']} @ {str(row['commit'])[:12]} — {mark}")
        return 0

    if args.check:
        problems, stats = check_all(root, db, args.submission)
        if args.json:
            print(json.dumps({"problems": problems, "stats": stats},
                             ensure_ascii=False, indent=2))
        else:
            for problem in problems:
                print(f"  РАСХОЖДЕНИЕ: {problem}")
            print(f"квитанций проверено: {stats['receipts']}, файлов: {stats['artifacts']}, "
                  f"сверок с базой: {stats['db_compared']}")
            if stats["no_db"] and stats.get("db_empty"):
                print("  сверка с decisions не исполнена: база пуста "
                      "(seed схемы без данных, Q-049) — хеши файлов проверены")
            elif stats["no_db"]:
                print("  сверка с decisions не исполнена: нет lab/state/control.db "
                      "(состояние лаборатории не версионируется)")
        if problems:
            return 1
        if stats["receipts"] == 0:
            print("квитанций нет — проверять нечего (docs/receipts/)")
            return 3
        if stats["db_compared"] == 0:
            return 3
        return 0

    if not args.submission:
        parser.error("нужен --submission, --check, --list или --selftest")

    if not db.is_file():
        print(f"нет базы {db}: состояние лаборатории не версионируется")
        return 3
    receipt, problems = build_receipt(db, root, args.submission, args.validator_command)
    if receipt is None:
        for problem in problems:
            print(f"  ОТКАЗ: {problem}")
        return 1
    if problems:
        for problem in problems:
            print(f"  ОТКАЗ: {problem}")
        return 1
    if args.dry_run:
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return 0
    path = write_receipt(root, receipt)
    if args.json:
        print(json.dumps({"written": str(path.relative_to(root)),
                          "artifacts": len(receipt["artifacts"])},
                         ensure_ascii=False))
    else:
        print(f"квитанция: {path.relative_to(root)} (артефактов "
              f"{len(receipt['artifacts'])}, решение {receipt['decision_id']}, "
              f"интеграция {receipt['integration_id']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
