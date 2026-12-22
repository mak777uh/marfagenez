"""lab/service/v2_ops.py — вторая серия операций Фазы 2 (план v0.3 §22).

Расширяет lab.service.control.ControlPlane без правки уже зафиксированного
ядра (mixin + подкласс):

- proposals по контракту proposal/v1: revision = optimistic concurrency,
  любая мутация только при совпадении revision (иначе 409), ревизии
  монотонны, published/rejected — терминальные ревизии main;
- cancellation: ready/manual_review -> cancelled сразу (manual_review —
  прямой выход из тупика исчерпанных попыток, решение владельца 2026-11-30),
  claimed/waiting_main -> cancellation_requested (исполнитель подтверждает
  fencing-safe acknowledge_cancel), submitted и далее — решение за main (409);
- миграции схемы через PRAGMA user_version (v2 = таблица proposals);
- файловые проекции: детерминированный снимок БД, восстановление из БД
  повторным вызовом, атомарная подмена каталога;
- GC blobs: mark-and-sweep с grace-периодом, ссылочность по artifacts.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from lab.service.control import (  # noqa: F401 (re-export для cli/tests)
    BadRequest, Conflict, ControlPlane, CtlError, Gone, NotFound,
    _canon, _path_in_write_scope, _path_is_protected, _scope_grants, _sha,
    _validate_relative_path)
# T-P2-2: тот же валидатор, которым CLI проверяет артефакт до записи. Один код
# на две точки — иначе «проверено в CLI» и «проверено в сервисе» разъезжаются.
from lab.validators.review_artifact import ReviewArtifactError, validate_review

PROPOSAL_ID_RE = re.compile(r"^PROP-[A-Za-z0-9._-]+$")
DECISIONS = ("published", "rejected", "changes_requested")

SCHEMA_V2 = """
CREATE TABLE IF NOT EXISTS proposals (
  id TEXT PRIMARY KEY,
  author TEXT NOT NULL,
  revision INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'submitted'
    CHECK (status IN ('submitted','changes_requested','rejected','published')),
  payload_json TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL,
  review_note TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL);

PRAGMA user_version=2;
"""

SCHEMA_V3 = """
-- standing-задачи legacy S* — recurring template (план v0.3 §22, Фаза 3.5):
-- раунды main создаёт при активации; шаблон неизменяем, история append-only.
CREATE TABLE IF NOT EXISTS standing_templates (
  id TEXT PRIMARY KEY,
  department TEXT NOT NULL
    CHECK (department IN ('experiments','formulas','knowledge','code')),
  card_json TEXT NOT NULL,
  history_json TEXT NOT NULL,
  latest_round TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL);

PRAGMA user_version=3;
"""


SCHEMA_V10 = """
-- T-P2-2 (аудит 01.12): два пробела, которые не закрывались состоянием.
-- 1) review_artifacts — машиночитаемый артефакт steward-ревью рядом с VAL-записью
--    (аудит §4.7: «независимое ревью» — артефакт, а не декларация). Таблица, а не
--    файл на диске: ревью обязано жить в той же транзакции, что и VAL, иначе
--    ссылка «ревью есть» разъезжается с реальностью.
-- 2) manual_review_resolutions — резолюция manual_review как запись (какая задача,
--    чем кончилась, кто решил, почему), а не строка в reason отмены.
CREATE TABLE IF NOT EXISTS review_artifacts (
  id TEXT PRIMARY KEY,
  submission_id TEXT NOT NULL REFERENCES submissions(id),
  validation_id TEXT NOT NULL REFERENCES validations(id),
  bundle_sha256 TEXT NOT NULL,
  reviewer_id TEXT NOT NULL,
  author_id TEXT NOT NULL,
  reviewer_role TEXT NOT NULL,
  verdict TEXT NOT NULL
    CHECK (verdict IN ('accepted','needs_work','rejected')),
  trust_level TEXT NOT NULL,
  reviewed_object_sha TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL);

-- Почему индекс, а не только код: инвариант «ревьюер != автор» должен держаться
-- и при записи мимо сервиса (импорт, ручной SQL), иначе он снова декларация.
-- lower(trim()) — регистр и пробелы не создают нового агента.
CREATE UNIQUE INDEX IF NOT EXISTS ux_review_artifacts_independence
  ON review_artifacts(lower(trim(reviewer_id)), lower(trim(author_id)))
  WHERE lower(trim(reviewer_id)) = lower(trim(author_id));

CREATE INDEX IF NOT EXISTS ix_review_artifacts_submission
  ON review_artifacts(submission_id,created_at,id);

CREATE TABLE IF NOT EXISTS manual_review_resolutions (
  task_id TEXT NOT NULL REFERENCES tasks(id),
  resolution TEXT NOT NULL
    CHECK (resolution IN ('reissued','cancelled','retried','dismissed')),
  reason TEXT NOT NULL,
  actor TEXT NOT NULL,
  successor_task_id TEXT,
  payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL);

CREATE INDEX IF NOT EXISTS ix_manual_review_resolutions_task
  ON manual_review_resolutions(task_id,created_at);

PRAGMA user_version=10;
"""

class V2OpsMixin:
    """Фаза 2, вторая серия: proposals/CAS, cancellation, projections, GC."""

    # --------------------------------------------------------- миграции
    def init(self) -> None:
        super().init()
        self._migrate()

    def user_version(self) -> int:
        return self.connect().execute("PRAGMA user_version").fetchone()[0]

    def _migrate(self) -> None:
        c = self.connect()
        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 2:
            c.executescript(SCHEMA_V2)
            self._audit_migration(c, v, 2)
        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 3:
            c.executescript(SCHEMA_V3)
            self._audit_migration(c, v, 3)
        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 4:
            c.execute("BEGIN IMMEDIATE")
            try:
                c.execute(
                    "CREATE TABLE IF NOT EXISTS submission_artifacts ("
                    "submission_id TEXT NOT NULL REFERENCES submissions(id), "
                    "artifact_index INTEGER NOT NULL CHECK (artifact_index >= 0), "
                    "sha256 TEXT NOT NULL REFERENCES artifacts(sha256), "
                    "PRIMARY KEY (submission_id, artifact_index))"
                )
                c.execute(
                    "CREATE INDEX IF NOT EXISTS ix_submission_artifacts_sha "
                    "ON submission_artifacts(sha256)"
                )
                linked = 0
                unresolved = 0
                legacy = c.execute(
                    "SELECT id, artifacts_json FROM submissions "
                    "WHERE artifacts_json IS NOT NULL ORDER BY id"
                ).fetchall()
                for submission in legacy:
                    try:
                        descriptors = json.loads(submission["artifacts_json"])
                    except (TypeError, ValueError, json.JSONDecodeError):
                        unresolved += 1
                        continue
                    if not isinstance(descriptors, list):
                        unresolved += 1
                        continue
                    for index, descriptor in enumerate(descriptors):
                        digest = descriptor.get("sha256") if isinstance(descriptor, dict) else None
                        if not isinstance(digest, str) or len(digest) != 64:
                            unresolved += 1
                            continue
                        artifact = c.execute(
                            "SELECT bytes, upload_id FROM artifacts WHERE sha256=?",
                            (digest,),
                        ).fetchone()
                        if not artifact:
                            unresolved += 1
                            continue
                        descriptor_bytes = descriptor.get("bytes")
                        if (not isinstance(descriptor_bytes, int)
                                or isinstance(descriptor_bytes, bool)
                                or descriptor_bytes != artifact["bytes"]):
                            unresolved += 1
                            continue
                        if not isinstance(artifact["upload_id"], str):
                            unresolved += 1
                            continue
                        upload_exists = c.execute(
                            "SELECT 1 FROM uploads WHERE upload_id=?",
                            (artifact["upload_id"],),
                        ).fetchone()
                        if not upload_exists:
                            unresolved += 1
                            continue
                        inserted = c.execute(
                            "INSERT OR IGNORE INTO submission_artifacts "
                            "(submission_id,artifact_index,sha256) VALUES (?,?,?)",
                            (submission["id"], index, digest)
                        )
                        linked += inserted.rowcount
                c.execute("PRAGMA user_version=4")
                self._audit(c, "schema", "schema.migrate", "db", str(self.db_path),
                            {"from": 3, "to": 4,
                             "submission_artifact_links": linked,
                             "unresolved_legacy_artifacts": unresolved})
                c.execute("COMMIT")
            except Exception:
                self._safe_rollback(c)
                raise
        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 5:
            c.execute("BEGIN IMMEDIATE")
            try:
                c.execute(
                    "CREATE TABLE IF NOT EXISTS upload_artifacts ("
                    "upload_id TEXT NOT NULL REFERENCES uploads(upload_id), "
                    "sha256 TEXT NOT NULL REFERENCES artifacts(sha256), "
                    "media_type TEXT NOT NULL, created_at TEXT NOT NULL, "
                    "PRIMARY KEY (upload_id,sha256,media_type))"
                )
                c.execute(
                    "CREATE INDEX IF NOT EXISTS ix_upload_artifacts_sha "
                    "ON upload_artifacts(sha256,upload_id)"
                )
                linked = 0
                unresolved = 0
                legacy = c.execute(
                    "SELECT a.upload_id,a.sha256,a.media_type,a.created_at "
                    "FROM artifacts a WHERE a.upload_id IS NOT NULL ORDER BY a.sha256"
                ).fetchall()
                for artifact in legacy:
                    exists = c.execute(
                        "SELECT 1 FROM uploads WHERE upload_id=?",
                        (artifact["upload_id"],),
                    ).fetchone()
                    if not exists:
                        unresolved += 1
                        continue
                    inserted = c.execute(
                        "INSERT OR IGNORE INTO upload_artifacts "
                        "(upload_id,sha256,media_type,created_at) VALUES (?,?,?,?)",
                        (artifact["upload_id"], artifact["sha256"],
                         artifact["media_type"], artifact["created_at"]),
                    )
                    linked += inserted.rowcount
                c.execute("PRAGMA user_version=5")
                self._audit(
                    c, "schema", "schema.migrate", "db", str(self.db_path),
                    {"from": 4, "to": 5, "upload_artifact_links": linked,
                     "unresolved_legacy_uploads": unresolved},
                )
                c.execute("COMMIT")
            except Exception:
                self._safe_rollback(c)
                raise

        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 6:
            c.execute("BEGIN IMMEDIATE")
            try:
                c.execute(
                    "CREATE TABLE IF NOT EXISTS validations ("
                    "id TEXT PRIMARY KEY, "
                    "submission_id TEXT NOT NULL REFERENCES submissions(id), "
                    "bundle_sha256 TEXT NOT NULL, "
                    "validator_profile TEXT NOT NULL, "
                    "validator_version TEXT NOT NULL, "
                    "recommendation TEXT NOT NULL "
                    "CHECK (recommendation IN ('accepted','needs_work','rejected')), "
                    "actor TEXT NOT NULL, payload_sha256 TEXT NOT NULL, "
                    "payload_json TEXT NOT NULL, created_at TEXT NOT NULL)"
                )
                c.execute(
                    "CREATE INDEX IF NOT EXISTS ix_validations_submission "
                    "ON validations(submission_id,created_at,id)"
                )
                c.execute(
                    "CREATE TABLE IF NOT EXISTS decisions ("
                    "id TEXT PRIMARY KEY, "
                    "submission_id TEXT NOT NULL UNIQUE REFERENCES submissions(id), "
                    "validation_id TEXT NOT NULL REFERENCES validations(id), "
                    "decision TEXT NOT NULL "
                    "CHECK (decision IN ('accepted','needs_work','rejected')), "
                    "reason TEXT NOT NULL, actor TEXT NOT NULL, "
                    "payload_sha256 TEXT NOT NULL, payload_json TEXT NOT NULL, "
                    "created_at TEXT NOT NULL)"
                )
                c.execute(
                    "CREATE TABLE IF NOT EXISTS integrations ("
                    "id TEXT PRIMARY KEY, "
                    "submission_id TEXT NOT NULL REFERENCES submissions(id), "
                    "decision_id TEXT NOT NULL REFERENCES decisions(id), "
                    "attempt_no INTEGER NOT NULL CHECK (attempt_no >= 1), "
                    "status TEXT NOT NULL "
                    "CHECK (status IN ('started','integrated','integration_failed')), "
                    "base_commit TEXT NOT NULL, head_before TEXT NOT NULL, head_after TEXT, "
                    "changed_files_json TEXT NOT NULL DEFAULT '[]', error TEXT, "
                    "actor TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT, "
                    "UNIQUE (submission_id,attempt_no))"
                )
                c.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ux_integrations_started_submission "
                    "ON integrations(submission_id) WHERE status='started'"
                )
                c.execute(
                    "CREATE INDEX IF NOT EXISTS ix_integrations_submission "
                    "ON integrations(submission_id,attempt_no)"
                )
                c.execute("PRAGMA user_version=6")
                self._audit(
                    c, "schema", "schema.migrate", "db", str(self.db_path),
                    {"from": 5, "to": 6,
                     "tables": ["validations", "decisions", "integrations"]},
                )
                c.execute("COMMIT")
            except Exception:
                self._safe_rollback(c)
                raise

        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 7:
            c.execute("BEGIN IMMEDIATE")
            try:
                c.execute(
                    "CREATE TABLE IF NOT EXISTS event_cursors ("
                    "consumer_id TEXT PRIMARY KEY, "
                    "last_seq INTEGER NOT NULL CHECK (last_seq >= 0), "
                    "updated_at TEXT NOT NULL)"
                )
                c.execute(
                    "CREATE INDEX IF NOT EXISTS ix_audit_events_action_seq "
                    "ON audit_events(action,seq)"
                )
                c.execute("PRAGMA user_version=7")
                self._audit(
                    c, "schema", "schema.migrate", "db", str(self.db_path),
                    {"from": 6, "to": 7,
                     "tables": ["event_cursors"],
                     "event_source": "audit_events.integration.finish"},
                )
                c.execute("COMMIT")
            except Exception:
                self._safe_rollback(c)
                raise
        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 8:
            # v8 (2026-12-01, решение владельца): департамент `code` — инженерная
            # реализация. SQLite не умеет ALTER CHECK, поэтому перестройка таблиц
            # с сохранением строк. PRAGMA foreign_keys=OFF обязан выполняться ДО
            # BEGIN: внутри транзакции SQLite молча игнорирует смену режима, и
            # DROP TABLE tasks падает на REFERENCES tasks(id) из task_versions.
            fk_was = c.execute("PRAGMA foreign_keys").fetchone()[0]
            c.execute("PRAGMA foreign_keys=OFF")
            c.execute("BEGIN IMMEDIATE")
            try:
                c.execute(
                    "CREATE TABLE tasks__v8 ("
                    "id TEXT PRIMARY KEY, "
                    "department TEXT NOT NULL CHECK (department IN "
                    "('experiments','formulas','knowledge','code')), "
                    "status TEXT NOT NULL CHECK (status IN "
                    "('ready','blocked','claimed','submitted','validating','waiting_main',"
                    "'cancellation_requested','cancelled','manual_review',"
                    "'accepted','integrating','integration_failed','integrated','rejected')), "
                    "priority INTEGER NOT NULL DEFAULT 0 CHECK (priority BETWEEN 0 AND 100), "
                    "current_version INTEGER NOT NULL, "
                    "lease_epoch INTEGER NOT NULL DEFAULT 0, "
                    "lease_expires_at_mono REAL, "
                    "max_expires_at_mono REAL, "
                    "claimed_by TEXT, "
                    "created_at TEXT NOT NULL)"
                )
                c.execute(
                    "INSERT INTO tasks__v8 SELECT id,department,status,priority,"
                    "current_version,lease_epoch,lease_expires_at_mono,"
                    "max_expires_at_mono,claimed_by,created_at FROM tasks"
                )
                c.execute(
                    "CREATE TABLE standing_templates__v8 ("
                    "id TEXT PRIMARY KEY, "
                    "department TEXT NOT NULL CHECK (department IN "
                    "('experiments','formulas','knowledge','code')), "
                    "card_json TEXT NOT NULL, "
                    "history_json TEXT NOT NULL, "
                    "latest_round TEXT, "
                    "created_at TEXT NOT NULL, "
                    "updated_at TEXT NOT NULL)"
                )
                c.execute(
                    "INSERT INTO standing_templates__v8 SELECT id,department,card_json,"
                    "history_json,latest_round,created_at,updated_at FROM standing_templates"
                )
                n_tasks = c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
                n_stand = c.execute("SELECT COUNT(*) FROM standing_templates").fetchone()[0]
                n_tasks_new = c.execute("SELECT COUNT(*) FROM tasks__v8").fetchone()[0]
                n_stand_new = c.execute("SELECT COUNT(*) FROM standing_templates__v8").fetchone()[0]
                if n_tasks != n_tasks_new or n_stand != n_stand_new:
                    raise RuntimeError(
                        f"v8: потеря строк при перестройке "
                        f"(tasks {n_tasks}->{n_tasks_new}, standing {n_stand}->{n_stand_new})")
                c.execute("DROP TABLE tasks")
                c.execute("ALTER TABLE tasks__v8 RENAME TO tasks")
                c.execute("DROP TABLE standing_templates")
                c.execute("ALTER TABLE standing_templates__v8 RENAME TO standing_templates")
                c.execute("PRAGMA user_version=8")
                self._audit(
                    c, "schema", "schema.migrate", "db", str(self.db_path),
                    {"from": 7, "to": 8,
                     "tables": ["tasks", "standing_templates"],
                     "reason": "департамент code (инженерная реализация), решение владельца 2026-12-01",
                     "rows_preserved": {"tasks": n_tasks, "standing_templates": n_stand}},
                )
                c.execute("COMMIT")
            except Exception:
                self._safe_rollback(c)
                raise
            finally:
                # вернуть FK-режим в любом случае (PRAGMA — вне транзакции)
                c.execute("PRAGMA foreign_keys=ON" if fk_was else "PRAGMA foreign_keys=OFF")

        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 9:
            # v9 (2026-12-01, T-P0-4): уровень доверия записи валидации. До этого поля
            # «проверено» не различало ручной прогон, локальную сборку и две независимые
            # сборки — ссылка на «доверенное воспроизведение» была словом, а не фактом.
            # ALTER TABLE ADD COLUMN достаточно: перестройка (как в v8) не нужна, CHECK
            # таблицы не меняется. Историческим записям — 'manual': занижать доверие
            # безопаснее, чем завышать.
            cols = {r[1] for r in c.execute("PRAGMA table_info(validations)")}
            if "trust_level" not in cols:
                c.execute(
                    "ALTER TABLE validations ADD COLUMN trust_level TEXT NOT NULL "
                    "DEFAULT 'manual' CHECK (trust_level IN "
                    "('manual','local_build','two_independent_builds','unknown'))")
            c.execute("PRAGMA user_version=9")
            self._audit(
                c, "schema", "schema.migrate", "db", str(self.db_path),
                {"from": 8, "to": 9, "tables": ["validations"],
                 "reason": "trust_level (T-P0-4): различать ручную проверку, локальную сборку, две сборки"},
            )


        v = c.execute("PRAGMA user_version").fetchone()[0]
        if v < 10:
            # v10 (T-P2-2, аудит 01.12): артефакты steward-ревью и записи
            # резолюции manual_review. Только CREATE: исторические VAL-записи
            # получают пустую таблицу ревью честно — ревью, которого не было,
            # нельзя дописать задним числом.
            c.executescript(SCHEMA_V10)
            self._audit_migration(c, v, 10)

    @staticmethod
    def _validate_relative_projection_path(value: Any) -> str:
        if (not isinstance(value, str) or not value or value.startswith("/")
                or "\\" in value or "\0" in value or ":" in value):
            raise BadRequest("invalid path in projection manifest")
        parts = value.split("/")
        if any(part in ("", ".", "..") for part in parts):
            raise BadRequest("invalid path segment in projection manifest")
        return value


    def _audit_migration(self, c, from_v: int, to_v: int) -> None:
        c.execute("BEGIN IMMEDIATE")
        try:
            self._audit(c, "schema", "schema.migrate", "db", str(self.db_path),
                        {"from": from_v, "to": to_v})
            c.execute("COMMIT")
        except Exception:
            self._safe_rollback(c)
            raise

    # ---------------------------------------------- transactional event stream
    @staticmethod
    def _validate_event_consumer(consumer_id: Any) -> str:
        if (not isinstance(consumer_id, str)
                or not re.fullmatch(r"[a-z][a-z0-9._-]{0,63}", consumer_id)):
            raise BadRequest("consumer_id должен быть lowercase id длиной 1..64")
        return consumer_id

    def register_event_consumer(self, consumer_id: str,
                                from_seq: int | None = None,
                                actor: str = "main") -> dict:
        """Register a durable consumer; by default start at the current audit head.

        Historical replay is explicit (from_seq=0). Re-registering never resets
        an existing cursor, so deployment cannot silently replay old integrations.
        """
        if actor != "main":
            raise BadRequest("регистрировать event consumer может только main")
        consumer_id = self._validate_event_consumer(consumer_id)
        if from_seq is not None and (
                not isinstance(from_seq, int) or isinstance(from_seq, bool) or from_seq < 0):
            raise BadRequest("from_seq должен быть неотрицательным integer")
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            existing = c.execute(
                "SELECT last_seq FROM event_cursors WHERE consumer_id=?",
                (consumer_id,),
            ).fetchone()
            if existing:
                c.execute("COMMIT")
                return {"status": "duplicate", "consumer_id": consumer_id,
                        "last_seq": existing["last_seq"]}
            head = c.execute(
                "SELECT COALESCE(MAX(seq),0) FROM audit_events"
            ).fetchone()[0]
            initial = head if from_seq is None else from_seq
            if initial > head:
                raise BadRequest("from_seq не может быть впереди текущего audit head")
            c.execute(
                "INSERT INTO event_cursors(consumer_id,last_seq,updated_at) VALUES (?,?,?)",
                (consumer_id, initial, now_iso),
            )
            self._audit(
                c, actor, "event.consumer.register", "event_consumer", consumer_id,
                {"last_seq": initial, "replay_history": from_seq == 0},
            )
            c.execute("COMMIT")
            return {"status": "registered", "consumer_id": consumer_id,
                    "last_seq": initial}
        except Exception:
            self._safe_rollback(c)
            raise

    def read_domain_events(self, consumer_id: str, limit: int = 20) -> dict:
        """Read pending integration events without advancing the cursor.

        Consumers must process an event idempotently, then acknowledge it. A
        crash before acknowledgement intentionally causes a replay.
        """
        consumer_id = self._validate_event_consumer(consumer_id)
        if (not isinstance(limit, int) or isinstance(limit, bool)
                or limit < 1 or limit > 100):
            raise BadRequest("limit должен быть integer в диапазоне 1..100")
        c = self.connect()
        cursor = c.execute(
            "SELECT last_seq FROM event_cursors WHERE consumer_id=?",
            (consumer_id,),
        ).fetchone()
        if cursor is None:
            raise NotFound(f"event consumer не зарегистрирован: {consumer_id}")
        rows = c.execute(
            "SELECT seq,actor,action,entity,entity_id,event_hash,created_at,details_json "
            "FROM audit_events WHERE seq>? AND action='integration.finish' "
            "ORDER BY seq LIMIT ?",
            (cursor["last_seq"], limit),
        ).fetchall()
        events = []
        for row in rows:
            try:
                details = json.loads(row["details_json"])
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                raise BadRequest(f"event {row['seq']} содержит некорректный JSON") from exc
            events.append({
                "seq": row["seq"], "actor": row["actor"], "action": row["action"],
                "entity": row["entity"], "entity_id": row["entity_id"],
                "event_hash": row["event_hash"], "created_at": row["created_at"],
                "details": details,
            })
        return {"consumer_id": consumer_id, "last_seq": cursor["last_seq"],
                "events": events}

    def acknowledge_domain_event(self, consumer_id: str, seq: int,
                                 event_hash: str) -> dict:
        """Advance one cursor over exactly the next integration event (CAS)."""
        consumer_id = self._validate_event_consumer(consumer_id)
        if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
            raise BadRequest("seq должен быть положительным integer")
        if not isinstance(event_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", event_hash):
            raise BadRequest("event_hash должен быть lowercase SHA-256")
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            cursor = c.execute(
                "SELECT last_seq FROM event_cursors WHERE consumer_id=?",
                (consumer_id,),
            ).fetchone()
            if cursor is None:
                raise NotFound(f"event consumer не зарегистрирован: {consumer_id}")
            current = cursor["last_seq"]
            if seq <= current:
                previous = c.execute(
                    "SELECT event_hash FROM audit_events "
                    "WHERE seq=? AND action='integration.finish'", (seq,)
                ).fetchone()
                if previous and previous["event_hash"] == event_hash:
                    c.execute("COMMIT")
                    return {"status": "duplicate", "consumer_id": consumer_id,
                            "last_seq": current}
                raise Conflict("event уже пройден курсором с другим hash")
            next_event = c.execute(
                "SELECT seq,event_hash FROM audit_events "
                "WHERE seq>? AND action='integration.finish' ORDER BY seq LIMIT 1",
                (current,),
            ).fetchone()
            if (next_event is None or next_event["seq"] != seq
                    or next_event["event_hash"] != event_hash):
                raise Conflict("ack должен указывать на следующее непройденное событие")
            c.execute(
                "UPDATE event_cursors SET last_seq=?,updated_at=? "
                "WHERE consumer_id=? AND last_seq=?",
                (seq, now_iso, consumer_id, current),
            )
            if c.execute("SELECT changes()").fetchone()[0] != 1:
                raise Conflict("event cursor изменён конкурентным consumer")
            self._audit(
                c, "event-consumer", "event.consumer.ack", "event",
                str(seq), {"consumer_id": consumer_id, "event_hash": event_hash},
            )
            c.execute("COMMIT")
            return {"status": "acked", "consumer_id": consumer_id, "last_seq": seq}
        except Exception:
            self._safe_rollback(c)
            raise

    # -------------------------------------------------------- proposals
    def create_proposal(self, payload: dict) -> dict:
        """Создание proposal/v1. Идемпотентно: тот же id+payload -> duplicate."""
        for field in ("id", "author", "payload"):
            if field not in payload:
                raise BadRequest(f"proposal missing field: {field}")
        pid = payload["id"]
        if not PROPOSAL_ID_RE.match(pid):
            raise BadRequest(f"proposal id не по контракту: {pid}")
        body = payload["payload"]
        if not isinstance(body, dict) or not body.get("kind"):
            raise BadRequest("proposal.payload.kind обязателен")
        sha = _sha(_canon(body))
        now_iso, _ = self._now()
        c = self.connect()
        c.execute("BEGIN IMMEDIATE")
        try:
            row = c.execute(
                "SELECT revision,status,payload_sha256 FROM proposals WHERE id=?",
                (pid,)).fetchone()
            if row:
                if row["payload_sha256"] != sha:
                    raise Conflict(f"{pid} уже существует с другим payload")
                c.execute("COMMIT")
                return {"proposal_id": pid, "revision": row["revision"],
                        "status": row["status"], "duplicate": True}
            c.execute(
                "INSERT INTO proposals "
                "(id,author,revision,status,payload_json,payload_sha256,review_note,"
                "created_at,updated_at) VALUES (?,?,1,'submitted',?,?,NULL,?,?)",
                (pid, payload["author"], _canon(body), sha, now_iso, now_iso))
            self._audit(c, payload["author"], "proposal.create", "proposal", pid,
                        {"kind": body["kind"], "sha256": sha})
            c.execute("COMMIT")
            return {"proposal_id": pid, "revision": 1, "status": "submitted"}
        except Exception:
            self._safe_rollback(c)
            raise

    def update_proposal(self, proposal_id: str, author: str,
                        expected_revision: int, payload: dict) -> dict:
        """CAS-обновление payload: revision ожидается, иначе 409."""
        if not isinstance(payload, dict) or not payload.get("kind"):
            raise BadRequest("proposal.payload.kind обязателен")
        sha = _sha(_canon(payload))
        now_iso, _ = self._now()
        c = self.connect()
        c.execute("BEGIN IMMEDIATE")
        try:
            cur = c.execute(
                "UPDATE proposals SET payload_json=?, payload_sha256=?, "
                "revision=revision+1, updated_at=? WHERE id=? AND author=? "
                "AND revision=? AND status IN ('submitted','changes_requested')",
                (_canon(payload), sha, now_iso, proposal_id, author, expected_revision))
            if cur.rowcount != 1:
                raise Conflict(
                    f"устаревшая ревизия {expected_revision}, автор или статус "
                    f"{proposal_id}; перечитай и повтори")
            self._audit(c, author, "proposal.update", "proposal", proposal_id,
                        {"expected_revision": expected_revision,
                         "new_revision": expected_revision + 1})
            c.execute("COMMIT")
            return {"proposal_id": proposal_id,
                    "revision": expected_revision + 1}
        except Exception:
            self._safe_rollback(c)
            raise

    def review_proposal(self, proposal_id: str, actor: str, decision: str,
                        expected_revision: int, review_note: str = "") -> dict:
        """Решение main по proposal/v1. CAS по revision; published — терминальный."""
        if decision not in DECISIONS:
            raise BadRequest(f"decision должен быть одним из {DECISIONS}")
        now_iso, _ = self._now()
        c = self.connect()
        c.execute("BEGIN IMMEDIATE")
        try:
            cur = c.execute(
                "UPDATE proposals SET status=?, review_note=?, revision=revision+1, "
                "updated_at=? WHERE id=? AND revision=? "
                "AND status IN ('submitted','changes_requested')",
                (decision, review_note or None, now_iso,
                 proposal_id, expected_revision))
            if cur.rowcount != 1:
                raise Conflict(
                    f"устаревшая ревизия {expected_revision} или уже решённое "
                    f"{proposal_id}")
            self._audit(c, actor, "proposal.review", "proposal", proposal_id,
                        {"decision": decision,
                         "new_revision": expected_revision + 1})
            c.execute("COMMIT")
            out = {"proposal_id": proposal_id, "status": decision,
                   "revision": expected_revision + 1}
            if decision == "published":
                out["note"] = ("main публикует draft самостоятельно через "
                               "publish_task; proposal сам задачи не публикует")
            return out
        except Exception:
            self._safe_rollback(c)
            raise

    def get_proposal(self, proposal_id: str) -> dict:
        row = self.connect().execute(
            "SELECT * FROM proposals WHERE id=?", (proposal_id,)).fetchone()
        if not row:
            raise NotFound(f"нет proposal {proposal_id}")
        return {"schema": "proposal/v1", "id": row["id"], "author": row["author"],
                "revision": row["revision"], "status": row["status"],
                "payload": json.loads(row["payload_json"]),
                "review_note": row["review_note"],
                "created_at": row["created_at"], "updated_at": row["updated_at"]}

    # ----------------------------------------------------- cancellation
    def _close_open_submissions(self, c, task_id: str, now_iso: str,
                                reason: str) -> list[str]:
        """Сдачи, которые уже некому валидировать: получены, но задача отменена.

        Почему `late`, а не `rejected`: научного вердикта тут нет и не будет —
        прогон мог быть честным, отменили задачу. `late` в схеме значит именно
        «сдача пришла в контур, где её уже не примут», и он же ставится, когда
        сдача приходит после отмены (P-097).
        """
        rows = c.execute(
            "SELECT id FROM submissions WHERE task_id=? AND status IN "
            "('received','validating')", (task_id,)).fetchall()
        ids = [r["id"] for r in rows]
        for sid in ids:
            c.execute(
                "UPDATE submissions SET status='late', status_reason=? "
                "WHERE id=? AND status IN ('received','validating')",
                (f"task cancelled before validation: {reason}", sid))
        return ids

    def close_orphan_submissions(self, actor: str = "main",
                                 reason: str = "") -> dict:
        """Сдачи, которые уже некому валидировать: задача терминальна (P-097).

        `received` и `validating` у такой задачи — не «ожидает проверки», а
        мёртвый груз: record_validation требует `submitted/validating` у задачи,
        decision требует `validating`. Прибор не может починить это сам, потому
        что валидировать нечего; закрыть может только main, явно.
        """
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            rows = c.execute(
                "SELECT s.id AS sid, s.task_id, t.status AS tstatus "
                "FROM submissions s JOIN tasks t ON t.id=s.task_id "
                "WHERE s.status IN ('received','validating') AND t.status IN "
                "('cancelled','integrated','rejected','accepted')").fetchall()
            ids = []
            for row in rows:
                c.execute(
                    "UPDATE submissions SET status='late', status_reason=? "
                    "WHERE id=? AND status IN ('received','validating')",
                    (f"orphan: задача {row['task_id']} в статусе "
                     f"{row['tstatus']}, валидировать нечего", row["sid"]))
                ids.append(row["sid"])
            if ids:
                self._audit(c, actor, "submission.close_orphans", "submissions",
                            ",".join(ids)[:200],
                            {"count": len(ids), "reason": reason})
            c.execute("COMMIT")
            return {"closed": ids, "count": len(ids)}
        except Exception:
            self._safe_rollback(c)
            raise

    def cancel_task(self, task_id: str, actor: str, reason: str = "") -> dict:
        """Отмена: ready/manual_review -> сразу (manual_review — выход из тупика
        исчерпанных попыток, решение владельца 2026-11-30); claimed/waiting_main
        -> graceful (исполнитель подтверждает); submitted и дальше — 409
        (решение за main-review), кроме сдачи до контракта неизменяемых версий:
        у неё нет другого выхода, и она закрывается здесь явно (P-096)."""
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            row = c.execute("SELECT status FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not row:
                raise NotFound(f"нет задачи {task_id}")
            st = row["status"]
            if st in ("ready", "manual_review"):
                c.execute(
                    "UPDATE tasks SET status='cancelled' WHERE id=? AND status=?",
                    (task_id, st))
                closed = self._close_open_submissions(c, task_id, now_iso, reason)
                self._audit(c, actor, "task.cancel", "task", task_id,
                            {"reason": reason, "immediate": 1,
                             "submissions_closed": ",".join(closed)})
                c.execute("COMMIT")
                return {"task_id": task_id, "status": "cancelled",
                        "submissions_closed": closed}
            if st in ("claimed", "waiting_main"):
                c.execute("UPDATE tasks SET status='cancellation_requested' "
                          "WHERE id=? AND status=?", (task_id, st))
                self._audit(c, actor, "task.cancel_request", "task", task_id,
                            {"reason": reason})
                c.execute("COMMIT")
                return {"task_id": task_id, "status": "cancellation_requested",
                        "note": "исполнитель подтверждает через acknowledge_cancel"}
            if st in ("submitted", "validating"):
                subs = c.execute(
                    "SELECT id,task_version_sha256,status FROM submissions "
                    "WHERE task_id=?", (task_id,)).fetchall()
                if subs and not any(r["task_version_sha256"] for r in subs):
                    ids = [r["id"] for r in subs]
                    for sid in ids:
                        c.execute(
                            "UPDATE submissions SET status='rejected', "
                            "status_reason=? WHERE id=? AND status IN "
                            "('received','validating')",
                            (f"legacy-close: {reason}", sid))
                    c.execute(
                        "UPDATE attempts SET status='rejected', ended_at=?, "
                        "failure_reason=? WHERE task_id=? AND status='submitted'",
                        (now_iso, f"legacy-close: {reason}", task_id))
                    c.execute(
                        "UPDATE leases SET state='released', released_at=? "
                        "WHERE task_id=? AND state='active'", (now_iso, task_id))
                    c.execute(
                        "UPDATE tasks SET status='cancelled', claimed_by=NULL, "
                        "lease_expires_at_mono=NULL WHERE id=? AND status=?",
                        (task_id, st))
                    self._audit(c, actor, "task.cancel_legacy", "task", task_id,
                                {"reason": reason, "submissions": ",".join(ids),
                                 "why": "submissions predate the immutable "
                                        "version-pin contract, so no validation "
                                        "and no decision can ever be recorded"})
                    c.execute("COMMIT")
                    return {"task_id": task_id, "status": "cancelled",
                            "legacy_submissions": ids,
                            "note": "закрыта сдача до контракта неизменяемых версий"}
            if st == "cancellation_requested":
                # P-199: идемпотентный повторный cancel — тот же reason не ошибка
                # и статус не ломает; закрытие по таймауту лиза делает reap.
                self._audit(c, actor, "task.cancel_request_idempotent", "task", task_id,
                            {"reason": reason})
                c.execute("COMMIT")
                return {"task_id": task_id, "status": "cancellation_requested",
                        "idempotent": True,
                        "note": "уже в cancellation_requested; повторный cancel "
                                "ничего не меняет"}
            raise Conflict(
                f"задача {task_id} в статусе {st}: отмена на этом этапе — "
                f"решение main-review (validating/accepted/...)")
        except Exception:
            self._safe_rollback(c)
            raise

    def acknowledge_cancel(self, lease_id: str, lease_epoch: int, agent_id: str,
                           instance_id: str | None = None,
                           remark: str = "") -> dict:
        """Исполнитель подтверждает отмену; fencing: чужой epoch/агент -> 410."""
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            row = self._check_lease(c, lease_id, lease_epoch, agent_id, instance_id)
            if row["task_status"] != "cancellation_requested":
                raise Conflict(
                    f"задача не в cancellation_requested "
                    f"(сейчас {row['task_status']})")
            c.execute(
                "UPDATE tasks SET status='cancelled', claimed_by=NULL, "
                "lease_expires_at_mono=NULL WHERE id=? AND status='cancellation_requested'",
                (row["task_id"],))
            c.execute("UPDATE leases SET state='released', released_at=? WHERE lease_id=?",
                      (now_iso, lease_id))
            c.execute("UPDATE attempts SET status='void', ended_at=?, failure_reason=? "
                      "WHERE attempt_id=? AND status='claimed'",
                      (now_iso, remark or "cancelled by main", row["attempt_id"]))
            closed = self._close_open_submissions(
                c, row["task_id"], now_iso, remark or "cancelled by main")
            self._audit(c, agent_id, "task.cancel_ack", "lease", lease_id,
                        {"task": row["task_id"],
                         "submissions_closed": ",".join(closed)})
            c.execute("COMMIT")
            return {"task_id": row["task_id"], "status": "cancelled"}
        except Exception:
            self._safe_rollback(c)
            raise

    # -------------------------- manual_review (T-P2-2)
    RESOLUTIONS = ("reissued", "cancelled", "retried", "dismissed")

    def pending_manual_reviews(self) -> dict:
        """Что стоит в manual_review и что из этого ещё без записи-резолюции.

        ПОЧЕМУ две выборки, а не одна: статус задачи и факт решения — разные
        вещи. Задачу мог закрыть `cancel` и без резолюции (тогда она не висит),
        а задача, оставленная решением `dismissed`, остаётся в manual_review
        осознанно — и не должна снова попадать в «висящие».
        """
        c = self.connect()
        rows = c.execute(
            "SELECT id,department,current_version,created_at FROM tasks "
            "WHERE status='manual_review' ORDER BY created_at,id").fetchall()
        resolved = {r[0] for r in c.execute(
            "SELECT DISTINCT task_id FROM manual_review_resolutions")}
        return {"manual_review": [dict(r) for r in rows],
                "pending": [dict(r) for r in rows if r["id"] not in resolved],
                "resolutions_total": c.execute(
                    "SELECT COUNT(*) FROM manual_review_resolutions").fetchone()[0]}

    def resolve_manual_review(self, task_id: str, actor: str = "main",
                              resolution: str = "cancelled", reason: str = "",
                              successor_task_id: str | None = None,
                              evidence: str = "") -> dict:
        """Резолюция задачи в manual_review — командой, с записью в БД и аудите.

        resolution:
          cancelled  — задача закрыта отменой; решение main;
          reissued   — закрыта, работа продолжена новой задачей (нужен successor);
          retried    — возвращена в ready для новой попытки; допускается только
                       когда текущая версия это разрешает (см. проверку ниже);
          dismissed  — рассмотрена и оставлена в manual_review осознанно.

        ПОЧЕМУ статус меняет только сервис: manual_review — точка, где кончается
        автоматика (CHARTER §6), и выход из неё обязан оставить след, иначе
        тупик закрывается молча.
        """
        if actor != "main":
            raise BadRequest("manual_review резолвит только main")
        if resolution not in self.RESOLUTIONS:
            raise BadRequest(f"resolution должен быть одним из {list(self.RESOLUTIONS)}")
        if not isinstance(reason, str) or not reason.strip():
            # Приёмка аудита: резолюция — решение с основанием, а не молчаливый flip.
            raise BadRequest("resolve_manual_review: reason обязателен")
        if resolution == "reissued" and not successor_task_id:
            raise BadRequest("resolution=reissued требует successor_task_id")
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            row = c.execute(
                "SELECT t.id,t.status,t.current_version,t.department,"
                "tv.lease_json AS lease_json FROM tasks t "
                "LEFT JOIN task_versions tv ON tv.task_id=t.id "
                "AND tv.version=t.current_version WHERE t.id=?", (task_id,)).fetchone()
            if row is None:
                raise NotFound(f"нет задачи {task_id}")
            if row["status"] != "manual_review":
                # Резолюция — только выход из тупика. Задачу в другом статусе
                # никто не ждёт: подменять состояние без причины нельзя.
                raise Conflict(
                    f"задача {task_id} не в manual_review (сейчас {row['status']})")
            # Запрет двойной резолюции относится к ЗАКРЫВАЮЩЕЙ записи. `dismissed` —
            # только отметка о рассмотрении (статус не меняется), поэтому закрывающая
            # резолюция после неё возможна по-прежнему. `retried` — «вернули в работу»:
            # если после неё задача снова оказалась в manual_review (например, прежняя
            # правка конвейера ещё не действовала и claim вернул её назад), это новый
            # заход и новое решение, а не повторная запись того же.
            last = c.execute(
                "SELECT resolution FROM manual_review_resolutions WHERE task_id=? "
                "ORDER BY rowid DESC LIMIT 1", (task_id,)).fetchone()
            if last is not None and last["resolution"] not in ("dismissed", "retried"):
                raise Conflict(
                    f"manual_review для {task_id} уже резолвлен ({last['resolution']})")
            if successor_task_id:
                if successor_task_id == task_id:
                    raise BadRequest("successor_task_id не может совпадать с task_id")
                if not c.execute("SELECT 1 FROM tasks WHERE id=?",
                                 (successor_task_id,)).fetchone():
                    raise BadRequest(
                        f"successor_task_id {successor_task_id} не существует")

            new_status = None
            if resolution == "retried":
                # P-084: бюджет попыток считается ПО ТЕКУЩЕЙ ВЕРСИИ задачи, а не по
                # task_id через все версии. Иначе новая версия с max_attempts=3 была
                # бы бесполезна: spent прошлых версий исчерпывал её бюджет ещё до
                # claim, и задача навсегда оставалась в manual_review — конвейер
                # стоял при опубликованной версии. Возврат в ready допустим, только
                # если текущая версия действительно допускает ещё попытку, иначе
                # claim немедленно вернул бы задачу обратно.
                lease = json.loads(row["lease_json"] or "{}")
                max_attempts = int(lease.get("max_attempts", 1))
                spent_current = c.execute(
                    "SELECT COUNT(*) FROM attempts WHERE task_id=? AND task_version=? "
                    "AND status!='claimed'", (task_id, row["current_version"])).fetchone()[0]
                if spent_current >= max_attempts:
                    raise BadRequest(
                        f"resolution=retried недоступен: у текущей версии "
                        f"{row['current_version']} потрачено {spent_current} из "
                        f"{max_attempts} попыток; публикуй новую версию (max_attempts) "
                        f"или reissued")
                c.execute("UPDATE tasks SET status='ready' WHERE id=? "
                          "AND status='manual_review'", (task_id,))
                new_status = "ready"
            if resolution == "cancelled" and new_status is None:
                c.execute("UPDATE tasks SET status='cancelled' WHERE id=? "
                          "AND status='manual_review'", (task_id,))
                new_status = "cancelled"
            elif resolution == "reissued" and new_status is None:
                c.execute("UPDATE tasks SET status='cancelled' WHERE id=? "
                          "AND status='manual_review'", (task_id,))
                new_status = "cancelled"
            elif new_status is None:  # dismissed
                new_status = "manual_review"

            record = {"schema": "manual-review-resolution/v1", "task_id": task_id,
                      "resolution": resolution, "reason": reason.strip(),
                      "actor": actor, "successor_task_id": successor_task_id,
                      "evidence": evidence, "task_version": row["current_version"],
                      "from": "manual_review", "to": new_status,
                      "resolved_at": now_iso}
            c.execute(
                "INSERT INTO manual_review_resolutions "
                "(task_id,resolution,reason,actor,successor_task_id,payload_json,"
                "created_at) VALUES (?,?,?,?,?,?,?)",
                (task_id, resolution, reason.strip(), actor, successor_task_id,
                 _canon(record), now_iso))
            self._audit(c, actor, f"task.manual_review_{resolution}", "task", task_id,
                        {"resolution": resolution, "reason": reason.strip(),
                         "successor_task_id": successor_task_id,
                         "from": "manual_review", "to": new_status})
            c.execute("COMMIT")
            return {"task_id": task_id, "resolution": resolution,
                    "status": new_status, "recorded": True}
        except Exception:
            self._safe_rollback(c)
            raise

    def submit(self, payload: dict, idem_key: str) -> dict:
        """Cancellation fencing is checked atomically by the core submit transaction."""
        return super().submit(payload, idem_key)

    # -------------------------------------- Validation / Decision / Integration
    @staticmethod
    def _require_rfc3339(value: Any, field: str) -> datetime:
        if not isinstance(value, str) or not value:
            raise BadRequest(f"{field} должен быть RFC3339")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise BadRequest(f"{field} должен быть RFC3339") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise BadRequest(f"{field} должен содержать timezone")
        return parsed

    @staticmethod
    def _require_git_sha(value: Any, field: str) -> str:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{7,40}", value):
            raise BadRequest(f"{field} должен быть lowercase git SHA длиной 7..40")
        return value

    def record_validation(self, payload: dict, actor: str = "validation-service") -> dict:
        """Store a validator report; it records a recommendation, never a decision."""
        if actor != "validation-service":
            raise BadRequest("validation может записывать только validation-service")
        if not isinstance(payload, dict):
            raise BadRequest("validation payload должен быть объектом")

        required = {
            "schema", "id", "submission_id", "bundle_sha256",
            "validator_profile", "validator_version", "gate_script_sha256",
            "sandbox_image_digest", "toolchain", "checks", "recommendation",
            "reason", "started_at", "finished_at", "created_at",
        }
        optional = {
            "network_log_artifact", "escalate_to_main", "logs_artifact",
        }
        missing = required - set(payload)
        extra = set(payload) - required - optional
        if missing:
            raise BadRequest(f"validation missing fields: {sorted(missing)}")
        if extra:
            raise BadRequest(f"validation has unknown fields: {sorted(extra)}")
        if payload["schema"] != "validation/v1":
            raise BadRequest("validation.schema должен быть validation/v1")
        if not isinstance(payload["id"], str) or not re.fullmatch(
                r"VAL-[A-Za-z0-9._-]+", payload["id"]):
            raise BadRequest("validation.id должен иметь вид VAL-*")
        if not isinstance(payload["submission_id"], str) or not payload["submission_id"]:
            raise BadRequest("validation.submission_id обязателен")
        for field in ("bundle_sha256", "gate_script_sha256"):
            if not isinstance(payload[field], str) or not re.fullmatch(
                    r"[0-9a-f]{64}", payload[field]):
                raise BadRequest(f"validation.{field} должен быть lowercase SHA-256")
        for field in ("validator_profile", "sandbox_image_digest", "reason"):
            if not isinstance(payload[field], str) or not payload[field].strip():
                raise BadRequest(f"validation.{field} обязателен")
        if not isinstance(payload["validator_version"], str) or not re.fullmatch(
                r"\d+\.\d+\.\d+", payload["validator_version"]):
            raise BadRequest("validation.validator_version должен быть semver")
        if not isinstance(payload["toolchain"], dict):
            raise BadRequest("validation.toolchain должен быть объектом")
        if payload["recommendation"] not in ("accepted", "needs_work", "rejected"):
            raise BadRequest("неизвестная recommendation")
        escalate = payload.get("escalate_to_main", False)
        if not isinstance(escalate, bool):
            raise BadRequest("validation.escalate_to_main должен быть boolean")
        for optional_field in ("network_log_artifact", "logs_artifact"):
            if optional_field in payload and not isinstance(payload[optional_field], str):
                raise BadRequest(f"validation.{optional_field} должен быть строкой")

        checks = payload["checks"]
        if not isinstance(checks, list) or not checks:
            raise BadRequest("validation.checks должен быть непустым массивом")
        all_checks_green = True
        for index, check in enumerate(checks):
            if not isinstance(check, dict) or not {"name", "rc"} <= set(check):
                raise BadRequest(f"validation.checks[{index}] missing name/rc")
            if set(check) - {"name", "rc", "skipped_reason", "evidence"}:
                raise BadRequest(f"validation.checks[{index}] содержит неизвестные поля")
            if not isinstance(check["name"], str) or not check["name"].strip():
                raise BadRequest(f"validation.checks[{index}].name обязателен")
            if not isinstance(check["rc"], int) or isinstance(check["rc"], bool):
                raise BadRequest(f"validation.checks[{index}].rc должен быть integer")
            skipped = check.get("skipped_reason")
            if skipped is not None and (
                    not isinstance(skipped, str) or not skipped.strip()):
                raise BadRequest("skipped_reason должен содержать объяснение")
            if "evidence" in check and not isinstance(check["evidence"], str):
                raise BadRequest("check.evidence должен быть строкой")
            if check["rc"] != 0 or skipped:
                all_checks_green = False

        started = self._require_rfc3339(payload["started_at"], "started_at")
        finished = self._require_rfc3339(payload["finished_at"], "finished_at")
        created = self._require_rfc3339(payload["created_at"], "created_at")
        if finished < started or created < finished:
            raise BadRequest("validation timestamps нарушают порядок started <= finished <= created")
        if payload["recommendation"] == "accepted" and (
                not all_checks_green or escalate):
            raise BadRequest(
                "recommendation=accepted невозможна при failed/skipped checks или escalate_to_main")

        payload_json = _canon(payload)
        payload_sha = _sha(payload_json)
        c = self.connect()
        c.execute("BEGIN IMMEDIATE")
        try:
            existing = c.execute(
                "SELECT payload_sha256 FROM validations WHERE id=?", (payload["id"],)
            ).fetchone()
            if existing:
                if existing["payload_sha256"] != payload_sha:
                    raise Conflict("validation id уже использован с другим payload")
                c.execute("COMMIT")
                return {"status": "duplicate", "validation_id": payload["id"]}

            row = c.execute(
                "SELECT s.id,s.task_id,s.task_version,s.task_version_sha256,"
                "s.bundle_sha256,s.status AS submission_status,"
                "t.status AS task_status,t.current_version,"
                "tv.task_version_sha256 AS pinned_task_sha,tv.payload_json "
                "FROM submissions s JOIN tasks t ON t.id=s.task_id "
                "JOIN task_versions tv ON tv.task_id=s.task_id AND tv.version=s.task_version "
                "WHERE s.id=?",
                (payload["submission_id"],),
            ).fetchone()
            if row is None:
                raise NotFound(f"нет submission {payload['submission_id']}")
            if row["submission_status"] not in ("received", "validating"):
                raise Conflict("submission не находится в состоянии received/validating")
            if row["task_status"] not in ("submitted", "validating"):
                raise Conflict(f"task status не допускает validation: {row['task_status']}")
            if row["bundle_sha256"] != payload["bundle_sha256"]:
                raise BadRequest("validation.bundle_sha256 не совпадает с submission")
            if (not row["task_version_sha256"]
                    or row["task_version_sha256"] != row["pinned_task_sha"]):
                raise BadRequest("submission не pin'ит SHA immutable task version")

            task_payload = json.loads(row["payload_json"])
            validators = task_payload.get("validators")
            profile_pinned = (
                isinstance(validators, list)
                and any(
                    isinstance(v, dict)
                    and v.get("profile") == payload["validator_profile"]
                    and v.get("version") == payload["validator_version"]
                    for v in validators
                )
            )
            if not profile_pinned:
                raise BadRequest("validator profile/version не закреплён в task version")
            if c.execute(
                    "SELECT 1 FROM decisions WHERE submission_id=?",
                    (payload["submission_id"],)).fetchone():
                raise Conflict("submission уже имеет Decision")

            c.execute(
                "INSERT INTO validations "
                "(id,submission_id,bundle_sha256,validator_profile,validator_version,"
                "recommendation,actor,payload_sha256,payload_json,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (payload["id"], payload["submission_id"], payload["bundle_sha256"],
                 payload["validator_profile"], payload["validator_version"],
                 payload["recommendation"], actor, payload_sha, payload_json,
                 payload["created_at"]),
            )
            c.execute(
                "UPDATE submissions SET status='validating' "
                "WHERE id=? AND status IN ('received','validating')",
                (payload["submission_id"],),
            )
            c.execute(
                "UPDATE tasks SET status='validating' "
                "WHERE id=? AND status IN ('submitted','validating')",
                (row["task_id"],),
            )
            self._audit(
                c, actor, "validation.record", "submission", payload["submission_id"],
                {"validation_id": payload["id"], "bundle_sha256": payload["bundle_sha256"],
                 "profile": payload["validator_profile"],
                 "version": payload["validator_version"],
                 "recommendation": payload["recommendation"],
                 "payload_sha256": payload_sha},
            )
            c.execute("COMMIT")
            return {"status": "recorded", "validation_id": payload["id"]}
        except Exception:
            self._safe_rollback(c)
            raise

    # ------------------------------------- review/v1 (T-P2-2)
    def record_review(self, payload: dict, actor: str) -> dict:
        """Записать артефакт steward-ревью рядом с VAL-записью того же bundle.

        Инвариант «ревьюер != автор» проверяется здесь, а не только в документе
        аудита: reviewer_id обязан совпадать с principal, который пишет, а
        author_id — с submissions.agent_id. Иначе артефакт стал бы формой,
        которую можно заполнить чужим именем.
        """
        if not isinstance(payload, dict):
            raise BadRequest("review payload должен быть объектом")
        if not isinstance(actor, str) or not actor.strip():
            raise BadRequest("review: записывающий principal обязателен")
        if payload.get("schema") != "review/v1":
            raise BadRequest("review.schema должен быть review/v1")
        if payload.get("reviewer_id") != actor.strip():
            # Ревьюер — это тот, кто подписал. Документ, подписанный не тем, кого
            # он называет, — не независимое ревью, а чужая подпись.
            raise BadRequest(
                f"review.reviewer_id={payload.get('reviewer_id')!r} не совпадает "
                f"с principal {actor.strip()!r}")
        c = self.connect()
        row = c.execute(
            "SELECT id AS submission_id,agent_id AS author_id,bundle_sha256,task_id "
            "FROM submissions WHERE id=?", (payload.get("submission_id"),)
        ).fetchone()
        if row is None:
            raise NotFound(f"нет submission {payload.get('submission_id')}")
        if payload.get("author_id") != row["author_id"]:
            raise BadRequest(
                f"review.author_id={payload.get('author_id')!r} не совпадает "
                f"с автором сдачи {row['author_id']!r}")
        if payload.get("bundle_sha256") != row["bundle_sha256"]:
            raise BadRequest("review.bundle_sha256 не совпадает с submission")
        val = c.execute(
            "SELECT submission_id,bundle_sha256,payload_json FROM validations "
            "WHERE id=?", (payload.get("validation_id"),)).fetchone()
        if val is None:
            raise NotFound(f"нет validation {payload.get('validation_id')}")
        if val["submission_id"] != row["submission_id"]:
            raise BadRequest("review.validation_id относится к другому submission")
        if val["bundle_sha256"] != row["bundle_sha256"]:
            raise BadRequest("review.validation_id относится к другому bundle")
        validation = json.loads(val["payload_json"])
        checks = [ch["name"] for ch in validation.get("checks", [])
                  if isinstance(ch, dict) and "name" in ch]
        try:
            validate_review(payload, validation_checks=checks,
                            expected_author_id=row["author_id"])
        except ReviewArtifactError as exc:
            # Текст валидатора уже человеческий: агент видит, ЧТО нарушено,
            # а не код схемы.
            raise BadRequest(f"review/v1 validation failed: {exc}") from exc

        payload_json = _canon(payload)
        payload_sha = _sha(payload_json)
        c.execute("BEGIN IMMEDIATE")
        try:
            existing = c.execute(
                "SELECT payload_sha256 FROM review_artifacts WHERE id=?",
                (payload["id"],)).fetchone()
            if existing:
                if existing["payload_sha256"] != payload_sha:
                    raise Conflict("review id уже использован с другим payload")
                c.execute("COMMIT")
                return {"status": "duplicate", "review_id": payload["id"]}
            try:
                c.execute(
                    "INSERT INTO review_artifacts "
                    "(id,submission_id,validation_id,bundle_sha256,reviewer_id,"
                    "author_id,reviewer_role,verdict,trust_level,"
                    "reviewed_object_sha,payload_sha256,payload_json,created_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (payload["id"], payload["submission_id"], payload["validation_id"],
                     payload["bundle_sha256"], payload["reviewer_id"],
                     payload["author_id"], payload["reviewer_role"],
                     payload["verdict"], payload["trust_level"],
                     payload["reviewed_object_sha"], payload_sha, payload_json,
                     payload["created_at"]))
            except sqlite3.IntegrityError as exc:
                # Страховка второго уровня: индекс независимости поймает запись,
                # если правило когда-нибудь обойдут в обход сервиса.
                raise Conflict(f"review отклонён БД: {exc}") from exc
            self._audit(
                c, actor.strip(), "review.record", "submission",
                payload["submission_id"],
                {"review_id": payload["id"],
                 "validation_id": payload["validation_id"],
                 "reviewer_id": payload["reviewer_id"],
                 "author_id": payload["author_id"],
                 "verdict": payload["verdict"],
                 "trust_level": payload["trust_level"],
                 "payload_sha256": payload_sha})
            c.execute("COMMIT")
            return {"status": "recorded", "review_id": payload["id"]}
        except Exception:
            self._safe_rollback(c)
            raise

    def get_review(self, review_id: str) -> dict:
        row = self.connect().execute(
            "SELECT payload_json FROM review_artifacts WHERE id=?",
            (review_id,)).fetchone()
        if not row:
            raise NotFound(f"нет review {review_id}")
        return json.loads(row["payload_json"])

    def reviews_for(self, submission_id: str) -> dict:
        """Все артефакты ревью submission: пустой список = ревью не состоялось.

        Именно это делает «независимое ревью» аудируемым фактом: отсутствие
        видно, а не предполагается.
        """
        rows = self.connect().execute(
            "SELECT id,reviewer_id,author_id,verdict,trust_level,created_at "
            "FROM review_artifacts WHERE submission_id=? ORDER BY created_at,id",
            (submission_id,)).fetchall()
        independent = sum(
            1 for r in rows
            if r["reviewer_id"].strip().casefold() != r["author_id"].strip().casefold())
        return {"submission_id": submission_id,
                "reviews": [dict(r) for r in rows],
                "independent": independent}

    def decide_submission(self, submission_id: str, validation_id: str,
                          decision: str, reason: str, actor: str = "main") -> dict:
        """Append main's scientific decision after a pinned validation report."""
        if actor != "main":
            raise BadRequest("Decision может принимать только main")
        if decision not in ("accepted", "needs_work", "rejected"):
            raise BadRequest("decision должен быть accepted/needs_work/rejected")
        if not isinstance(reason, str) or not reason.strip():
            raise BadRequest("decision reason обязателен")
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            row = c.execute(
                "SELECT s.id,s.task_id,s.task_version,s.task_version_sha256,"
                "s.bundle_sha256,s.status AS submission_status,s.attempt_id,"
                "t.status AS task_status,t.current_version,"
                "v.id AS validation_id,v.bundle_sha256 AS validation_bundle_sha,"
                "v.payload_json AS validation_payload,v.actor AS validation_actor "
                "FROM submissions s JOIN tasks t ON t.id=s.task_id "
                "JOIN validations v ON v.submission_id=s.id AND v.id=? "
                "WHERE s.id=?",
                (validation_id, submission_id),
            ).fetchone()
            if row is None:
                raise NotFound("submission/validation pair does not exist")
            existing_decision = c.execute(
                "SELECT id,validation_id,decision,reason,actor FROM decisions "
                "WHERE submission_id=?", (submission_id,)
            ).fetchone()
            if existing_decision:
                if (existing_decision["validation_id"] == validation_id
                        and existing_decision["decision"] == decision
                        and existing_decision["reason"] == reason.strip()
                        and existing_decision["actor"] == actor):
                    c.execute("COMMIT")
                    return {"status": "duplicate",
                            "decision_id": existing_decision["id"]}
                raise Conflict("submission уже имеет неизменяемый Decision")
            if row["validation_actor"] != "validation-service":
                raise BadRequest("validation record has no validation-service principal")
            if row["submission_status"] != "validating" or row["task_status"] != "validating":
                raise Conflict("Decision допустим только после перехода в validating")
            if row["bundle_sha256"] != row["validation_bundle_sha"]:
                raise BadRequest("validation относится к другому bundle")
            if row["task_version_sha256"] is None:
                raise BadRequest("submission не pin'ит task version")

            validation = json.loads(row["validation_payload"])
            checks = validation.get("checks", [])
            all_checks_green = (
                isinstance(checks, list) and bool(checks)
                and all(isinstance(check, dict)
                        and check.get("rc") == 0
                        and not check.get("skipped_reason")
                        for check in checks)
            )
            if decision == "accepted":
                if row["current_version"] != row["task_version"]:
                    raise Conflict("stale task version не может быть accepted/integrated")
                if validation.get("escalate_to_main") is True:
                    raise Conflict("escalate_to_main блокирует accepted")
                if not all_checks_green:
                    raise Conflict("accepted требует все checks passed без skipped/N/A")

            # T-P2-2: «независимое ревью» — аудируемый факт. Решение accepted без
            # артефакта ревью от НЕ-автора невозможно: иначе отчёт «проверено
            # независимо» держится на слове, и сдача автором самого себя проходит
            # молча. Проверка в коде, а не в доке.
            review_count = c.execute(
                "SELECT COUNT(*) FROM review_artifacts "
                "WHERE submission_id=? AND validation_id=? "
                "AND lower(trim(reviewer_id))<>lower(trim(author_id))",
                (submission_id, validation_id)).fetchone()[0]
            if decision == "accepted" and not review_count:
                raise Conflict(
                    "accepted требует артефакта review/v1 от ревьюера, который "
                    "не является автором сдачи (lab-cli review-record; T-P2-2)")
            if review_count:
                review_trust = c.execute(
                    "SELECT trust_level FROM review_artifacts "
                    "WHERE submission_id=? AND validation_id=? "
                    "AND lower(trim(reviewer_id))<>lower(trim(author_id)) "
                    "ORDER BY created_at DESC LIMIT 1",
                    (submission_id, validation_id)).fetchone()["trust_level"]
            else:
                review_trust = None

            decision_id = f"DEC-{uuid.uuid4().hex[:16]}"
            record = {
                "schema": "decision/v1", "id": decision_id,
                "submission_id": submission_id, "validation_id": validation_id,
                "actor": actor, "decision": decision, "reason": reason.strip(),
                "decided_at": now_iso,
            }
            payload_json = _canon(record)
            payload_sha = _sha(payload_json)
            c.execute(
                "INSERT INTO decisions "
                "(id,submission_id,validation_id,decision,reason,actor,"
                "payload_sha256,payload_json,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (decision_id, submission_id, validation_id, decision, reason.strip(),
                 actor, payload_sha, payload_json, now_iso),
            )
            task_status = {
                "accepted": "accepted",
                "needs_work": "ready",
                "rejected": "rejected",
            }[decision]
            c.execute(
                "UPDATE submissions SET status=?,status_reason=? WHERE id=?",
                (decision, reason.strip(), submission_id),
            )
            c.execute(
                "UPDATE tasks SET status=?,claimed_by=NULL,lease_expires_at_mono=NULL "
                "WHERE id=? AND status='validating'",
                (task_status, row["task_id"]),
            )
            if row["attempt_id"]:
                c.execute(
                    "UPDATE attempts SET status=?,ended_at=?,failure_reason=? "
                    "WHERE attempt_id=? AND status='submitted'",
                    (decision, now_iso, reason.strip(), row["attempt_id"]),
                )
            self._audit(
                c, actor, "submission.decision", "submission", submission_id,
                {"decision_id": decision_id, "validation_id": validation_id,
                 "decision": decision, "reason": reason.strip(),
                 "payload_sha256": payload_sha,
                 "review_trust": review_trust,
                 "independent_review": bool(review_count)},
            )
            c.execute("COMMIT")
            return {"status": decision, "decision_id": decision_id}
        except Exception:
            self._safe_rollback(c)
            raise

    def start_integration(self, submission_id: str, head_before: str,
                          actor: str = "main") -> dict:
        """Create a fenced integration attempt; this records intent, not a git push."""
        if actor != "main":
            raise BadRequest("Integration может запускать только main")
        head_before = self._require_git_sha(head_before, "head_before")
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            row = c.execute(
                "SELECT s.id,s.task_id,s.task_version,s.status AS submission_status,"
                "t.status AS task_status,t.current_version,"
                "tv.payload_json,d.id AS decision_id,d.decision "
                "FROM submissions s JOIN tasks t ON t.id=s.task_id "
                "JOIN task_versions tv ON tv.task_id=s.task_id AND tv.version=s.task_version "
                "JOIN decisions d ON d.submission_id=s.id "
                "WHERE s.id=?",
                (submission_id,),
            ).fetchone()
            if row is None:
                raise NotFound(f"нет accepted submission {submission_id}")
            if row["submission_status"] != "accepted" or row["decision"] != "accepted":
                raise Conflict("Integration требует accepted submission и Decision")
            if row["current_version"] != row["task_version"]:
                raise Conflict("stale task version нельзя интегрировать")
            task_payload = json.loads(row["payload_json"])
            base_commit = self._require_git_sha(task_payload.get("base_commit"), "base_commit")
            if not head_before.startswith(base_commit):
                raise Conflict("head_before не совпадает с pinned task base_commit")

            active = c.execute(
                "SELECT id,decision_id,base_commit,head_before,actor,attempt_no "
                "FROM integrations WHERE submission_id=? AND status='started'",
                (submission_id,),
            ).fetchone()
            if active:
                if (row["task_status"] == "integrating"
                        and active["decision_id"] == row["decision_id"]
                        and active["base_commit"] == base_commit
                        and active["head_before"] == head_before
                        and active["actor"] == actor):
                    c.execute("COMMIT")
                    return {"status": "duplicate", "integration_id": active["id"],
                            "attempt_no": active["attempt_no"]}
                raise Conflict("у submission уже есть другая активная integration")
            if row["task_status"] not in ("accepted", "integration_failed"):
                raise Conflict(f"task status не допускает integration: {row['task_status']}")

            attempt_no = c.execute(
                "SELECT COALESCE(MAX(attempt_no),0)+1 FROM integrations WHERE submission_id=?",
                (submission_id,),
            ).fetchone()[0]
            integration_id = f"INT-{uuid.uuid4().hex[:16]}"
            c.execute(
                "INSERT INTO integrations "
                "(id,submission_id,decision_id,attempt_no,status,base_commit,head_before,"
                "changed_files_json,actor,started_at) "
                "VALUES (?,?,?,?, 'started',?,?, '[]',?,?)",
                (integration_id, submission_id, row["decision_id"], attempt_no,
                 base_commit, head_before, actor, now_iso),
            )
            c.execute(
                "UPDATE tasks SET status='integrating' WHERE id=? "
                "AND status IN ('accepted','integration_failed')",
                (row["task_id"],),
            )
            self._audit(
                c, actor, "integration.start", "integration", integration_id,
                {"submission_id": submission_id, "decision_id": row["decision_id"],
                 "attempt_no": attempt_no, "base_commit": base_commit,
                 "head_before": head_before},
            )
            c.execute("COMMIT")
            return {"status": "started", "integration_id": integration_id,
                    "attempt_no": attempt_no}
        except Exception:
            self._safe_rollback(c)
            raise

    def finish_integration(self, integration_id: str, head_after: str,
                           changed_files: list[str], actor: str = "main") -> dict:
        """Record a successful main-owned integration after final trusted gates."""
        if actor != "main":
            raise BadRequest("finish Integration может только main")
        head_after = self._require_git_sha(head_after, "head_after")
        if not isinstance(changed_files, list) or any(
                not isinstance(path, str) for path in changed_files):
            raise BadRequest("changed_files должен быть массивом строк")
        if len(changed_files) != len(set(changed_files)):
            raise BadRequest("changed_files содержит дубликаты")

        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            row = c.execute(
                "SELECT i.*,s.task_id,s.task_version,s.bundle_sha256,"
                "t.current_version,t.department,t.status AS task_status,tv.payload_json "
                "FROM integrations i JOIN submissions s ON s.id=i.submission_id "
                "JOIN tasks t ON t.id=s.task_id "
                "JOIN task_versions tv ON tv.task_id=s.task_id AND tv.version=s.task_version "
                "WHERE i.id=?",
                (integration_id,),
            ).fetchone()
            if row is None:
                raise NotFound(f"нет integration {integration_id}")
            changed_json = _canon(changed_files)
            if row["status"] == "integrated":
                if row["head_after"] == head_after and row["changed_files_json"] == changed_json:
                    c.execute("COMMIT")
                    return {"status": "duplicate", "integration_id": integration_id}
                raise Conflict("integration уже завершена с другим содержимым")
            if row["status"] != "started" or row["task_status"] != "integrating":
                raise Conflict("integration не находится в started/integrating")
            if row["current_version"] != row["task_version"]:
                raise Conflict("task version изменилась во время integration")

            task_payload = json.loads(row["payload_json"])
            scopes = task_payload.get("write_scope")
            seen = set()
            for index, path in enumerate(changed_files):
                try:
                    _validate_relative_path(path)
                except BadRequest as exc:
                    raise BadRequest(f"changed_files[{index}]: {exc}") from exc
                if path in seen:
                    raise BadRequest(f"повторный changed file: {path}")
                seen.add(path)
                if _path_is_protected(path) and not _scope_grants(path, scopes):
                    raise BadRequest(f"integration затрагивает PROTECTED path: {path}")
                    raise BadRequest(f"integration затрагивает PROTECTED path: {path}")
                if not _path_in_write_scope(path, scopes):
                    raise BadRequest(f"integration path вне task.write_scope: {path}")

            c.execute(
                "UPDATE integrations SET status='integrated',head_after=?,"
                "changed_files_json=?,finished_at=? WHERE id=? AND status='started'",
                (head_after, changed_json, now_iso, integration_id),
            )
            c.execute(
                "UPDATE tasks SET status='integrated' WHERE id=? AND status='integrating'",
                (row["task_id"],),
            )
            self._audit(
                c, actor, "integration.finish", "integration", integration_id,
                {"submission_id": row["submission_id"], "task_id": row["task_id"],
                 "task_version": row["task_version"], "department": row["department"],
                 "bundle_sha256": row["bundle_sha256"],
                 "head_before": row["head_before"], "head_after": head_after,
                 "changed_files": changed_files},
            )
            c.execute("COMMIT")
            return {"status": "integrated", "integration_id": integration_id}
        except Exception:
            self._safe_rollback(c)
            raise

    def fail_integration(self, integration_id: str, reason: str,
                         actor: str = "main") -> dict:
        """Record a failed integration; an explicit retry creates a new attempt."""
        if actor != "main":
            raise BadRequest("отметить integration_failed может только main")
        if not isinstance(reason, str) or not reason.strip():
            raise BadRequest("integration failure reason обязателен")
        c = self.connect()
        now_iso, _ = self._now()
        c.execute("BEGIN IMMEDIATE")
        try:
            row = c.execute(
                "SELECT i.*,s.task_id,t.status AS task_status "
                "FROM integrations i JOIN submissions s ON s.id=i.submission_id "
                "JOIN tasks t ON t.id=s.task_id WHERE i.id=?",
                (integration_id,),
            ).fetchone()
            if row is None:
                raise NotFound(f"нет integration {integration_id}")
            if row["status"] == "integration_failed":
                if row["error"] == reason.strip():
                    c.execute("COMMIT")
                    return {"status": "duplicate", "integration_id": integration_id}
                raise Conflict("integration уже помечена failed с другой причиной")
            if row["status"] != "started" or row["task_status"] != "integrating":
                raise Conflict("можно завершить ошибкой только started integration")
            c.execute(
                "UPDATE integrations SET status='integration_failed',error=?,finished_at=? "
                "WHERE id=? AND status='started'",
                (reason.strip(), now_iso, integration_id),
            )
            c.execute(
                "UPDATE tasks SET status='integration_failed' "
                "WHERE id=? AND status='integrating'",
                (row["task_id"],),
            )
            self._audit(
                c, actor, "integration.fail", "integration", integration_id,
                {"submission_id": row["submission_id"], "reason": reason.strip()},
            )
            c.execute("COMMIT")
            return {"status": "integration_failed", "integration_id": integration_id}
        except Exception:
            self._safe_rollback(c)
            raise

    # ------------------------------------------------ файловые проекции
    @staticmethod
    def _fsync_directory(path: Path) -> None:
        try:
            fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            # молчаливо: каталог без fsync — поддержка файловой системы, не прибора
            # Some supported filesystems/platforms do not implement directory fsync.
            pass

    @staticmethod
    def _write_fsynced(path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except Exception:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

    def _verify_projection_snapshot(self, snapshot: Path, snapshot_id: str) -> None:
        """Verify every file against the immutable snapshot content address."""
        if snapshot.is_symlink() or not snapshot.is_dir():
            raise NotFound(f"projection snapshot is missing: {snapshot_id}")
        manifest_path = snapshot / "manifest.json"
        if manifest_path.is_symlink() or not manifest_path.is_file():
            raise BadRequest("projection snapshot manifest is missing or unsafe")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise BadRequest("projection snapshot manifest cannot be read") from exc
        if not isinstance(manifest, dict) or manifest.get("schema") != "projection/v1":
            raise BadRequest("unsupported projection manifest")
        expected_files = manifest.get("files")
        if not isinstance(expected_files, dict):
            raise BadRequest("projection manifest files must be an object")

        actual_files: dict[str, bytes] = {}
        for path in snapshot.rglob("*"):
            if path.is_symlink():
                raise BadRequest(f"symlink in immutable projection: {path.relative_to(snapshot)}")
            if path.is_file():
                rel = path.relative_to(snapshot).as_posix()
                actual_files[rel] = path.read_bytes()
            elif not path.is_dir():
                raise BadRequest(f"special file in immutable projection: {path.relative_to(snapshot)}")

        if set(actual_files) != set(expected_files) | {"manifest.json"}:
            raise BadRequest("projection snapshot files do not match manifest")
        for rel, expected_sha in expected_files.items():
            self._validate_relative_projection_path(rel)
            if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
                raise BadRequest("projection manifest contains an invalid file hash")
            if _sha(actual_files[rel]) != expected_sha:
                raise BadRequest(f"projection file hash mismatch: {rel}")

        hasher = hashlib.sha256()
        for rel in sorted(actual_files):
            hasher.update(rel.encode("utf-8"))
            hasher.update(b"\0")
            hasher.update(actual_files[rel])
        if hasher.hexdigest() != snapshot_id:
            raise BadRequest("projection snapshot content hash does not match CURRENT")

    def resolve_projections(self, target: Path) -> Path:
        """Resolve and verify the immutable snapshot named by CURRENT."""
        target = Path(target)
        if target.is_symlink() or not target.is_dir():
            raise BadRequest("projection root must be a real directory")
        current = target / "CURRENT"
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError as exc:
            raise NotFound(f"projection CURRENT is missing: {target}") from exc
        if current.is_symlink() or not os.path.isfile(current):
            raise BadRequest("projection CURRENT must be a regular file")
        snapshot_id = current.read_text(encoding="ascii").strip()
        if not re.fullmatch(r"[0-9a-f]{64}", snapshot_id):
            raise BadRequest("projection CURRENT contains an invalid snapshot id")
        snapshots = target / "snapshots"
        if snapshots.is_symlink() or not snapshots.is_dir():
            raise BadRequest("projection snapshots directory is missing or unsafe")
        snapshot = snapshots / snapshot_id
        self._verify_projection_snapshot(snapshot, snapshot_id)
        return snapshot

    def write_projections(self, target: Path) -> dict:
        """Build a consistent immutable snapshot and atomically publish CURRENT.

        Consumers must resolve the snapshot with resolve_projections(); the
        root directory is persistent and CURRENT is the single publication point.
        An interrupted build can leave an unreferenced snapshot, never a missing
        or partially replaced current projection.
        """
        target = Path(target)
        if target.is_symlink():
            raise BadRequest("projection root must not be a symlink")
        target.mkdir(parents=True, exist_ok=True)
        if not target.is_dir():
            raise BadRequest("projection root must be a directory")
        snapshots_dir = target / "snapshots"
        if snapshots_dir.is_symlink():
            raise BadRequest("projection snapshots directory must not be a symlink")
        snapshots_dir.mkdir(exist_ok=True)
        if not snapshots_dir.is_dir():
            raise BadRequest("projection snapshots path is not a directory")

        # Fetch every table under one SQLite read snapshot. Commit before the
        # slower filesystem write so writers are not held behind projection I/O.
        c = self.connect()
        c.execute("BEGIN")
        try:
            tasks = c.execute(
                "SELECT id,department,status,current_version,lease_epoch,created_at "
                "FROM tasks ORDER BY id"
            ).fetchall()
            versions = c.execute(
                "SELECT task_id,version,payload_json FROM task_versions "
                "ORDER BY task_id, version"
            ).fetchall()
            submissions = c.execute(
                "SELECT id,task_id,attempt_id,agent_id,status,bundle_sha256,submitted_at "
                "FROM submissions ORDER BY id"
            ).fetchall()
            messages = c.execute(
                "SELECT id,recipient,kind,severity,requires_ack,blocks_claim,"
                "blocks_submit,halt,superseded_by,created_at_iso "
                "FROM messages ORDER BY created_at, id"
            ).fetchall()
            validations = c.execute(
                "SELECT id,submission_id,bundle_sha256,validator_profile,validator_version,"
                "recommendation,actor,payload_sha256,created_at "
                "FROM validations ORDER BY created_at,id"
            ).fetchall()
            decisions = c.execute(
                "SELECT id,submission_id,validation_id,decision,reason,actor,created_at "
                "FROM decisions ORDER BY created_at,id"
            ).fetchall()
            integrations = c.execute(
                "SELECT id,submission_id,decision_id,attempt_no,status,base_commit,"
                "head_before,head_after,changed_files_json,error,actor,started_at,finished_at "
                "FROM integrations ORDER BY submission_id,attempt_no"
            ).fetchall()
            head = c.execute(
                "SELECT event_hash FROM audit_events ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            audit_head = head["event_hash"] if head else "GENESIS"
            c.execute("COMMIT")
        except Exception:
            self._safe_rollback(c)
            raise

        files: dict[str, bytes] = {}
        files["tasks.jsonl"] = "".join(
            _canon({k: row[k] for k in row.keys()}) + "\n" for row in tasks
        ).encode("utf-8")
        files["submissions.jsonl"] = "".join(
            _canon({k: row[k] for k in row.keys()}) + "\n" for row in submissions
        ).encode("utf-8")
        files["messages.jsonl"] = "".join(
            _canon({k: row[k] for k in row.keys()}) + "\n" for row in messages
        ).encode("utf-8")
        files["validations.jsonl"] = "".join(
            _canon({k: row[k] for k in row.keys()}) + "\n" for row in validations
        ).encode("utf-8")
        files["decisions.jsonl"] = "".join(
            _canon({k: row[k] for k in row.keys()}) + "\n" for row in decisions
        ).encode("utf-8")
        files["integrations.jsonl"] = "".join(
            _canon({k: row[k] for k in row.keys()}) + "\n" for row in integrations
        ).encode("utf-8")
        files["audit_head.txt"] = audit_head.encode("ascii")

        for version in versions:
            rel = f"task_versions/{version['task_id']}/v{version['version']}.json"
            self._validate_relative_projection_path(rel)
            files[rel] = version["payload_json"].encode("utf-8")

        manifest = {
            "schema": "projection/v1",
            "files": {rel: _sha(data) for rel, data in sorted(files.items())},
        }
        files["manifest.json"] = _canon(manifest).encode("utf-8")
        snapshot_hasher = hashlib.sha256()
        for rel in sorted(files):
            snapshot_hasher.update(rel.encode("utf-8"))
            snapshot_hasher.update(b"\0")
            snapshot_hasher.update(files[rel])
        snapshot_id = snapshot_hasher.hexdigest()
        snapshot_dir = snapshots_dir / snapshot_id

        if snapshot_dir.is_symlink():
            raise BadRequest("snapshot id path must not be a symlink")
        if not snapshot_dir.exists():
            tmp = snapshots_dir / f".tmp-{uuid.uuid4().hex}"
            tmp.mkdir(mode=0o700)
            try:
                for rel, data in sorted(files.items()):
                    self._write_fsynced(tmp / rel, data)
                # Persist nested directory entries bottom-up before publishing
                # the immutable snapshot directory itself.
                dirs = [p for p in tmp.rglob("*") if p.is_dir()]
                for directory in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
                    self._fsync_directory(directory)
                self._fsync_directory(tmp)
                try:
                    os.rename(tmp, snapshot_dir)
                    self._fsync_directory(snapshots_dir)
                except OSError:
                    # Another writer may have published the same content hash.
                    if not snapshot_dir.is_dir() or snapshot_dir.is_symlink():
                        raise
            finally:
                if tmp.exists():
                    shutil.rmtree(tmp, ignore_errors=True)
        elif not snapshot_dir.is_dir():
            raise BadRequest("snapshot id path is not a directory")

        # Verify the completed immutable tree before publishing the pointer.
        self._verify_projection_snapshot(snapshot_dir, snapshot_id)

        # One small, fsynced pointer is the only mutable publication artifact.
        # If the replace fails, the previous CURRENT remains readable.
        current_tmp = target / f".CURRENT-{uuid.uuid4().hex}.tmp"
        current_path = target / "CURRENT"
        try:
            self._write_fsynced(current_tmp, (snapshot_id + "\n").encode("ascii"))
            os.replace(current_tmp, current_path)
            self._fsync_directory(target)
        finally:
            try:
                current_tmp.unlink(missing_ok=True)
            except OSError:
                pass

        snapshot_path = self.resolve_projections(target)
        return {
            "path": str(target),
            "snapshot_path": str(snapshot_path),
            "snapshot_id": snapshot_id,
            "tasks": len(tasks),
            "task_versions": len(versions),
            "submissions": len(submissions),
            "messages": len(messages),
            "validations": len(validations),
            "decisions": len(decisions),
            "integrations": len(integrations),
        }

    # -------------------------------------------------------- GC blobs
    def gc_blobs(self, grace_seconds: float = 3600.0) -> dict:
        """Mark-and-sweep: .part старше grace; blob без артефакт-ссылки старше
        grace. Ссылочность определяется по таблице artifacts (mark на upload)."""
        c = self.connect()
        self.store.ensure()
        deadline = time.time() - grace_seconds
        deleted_tmp = 0
        deleted_blobs = 0
        for p in self.store.tmp.glob("*.part"):
            try:
                if p.stat().st_mtime < deadline:
                    p.unlink()
                    deleted_tmp += 1
            except FileNotFoundError:
                pass
        for p in self.store.blobs.glob("*/*"):
            if not p.is_file():
                continue
            if c.execute("SELECT 1 FROM artifacts WHERE sha256=?",
                         (p.name,)).fetchone():
                continue
            try:
                if p.stat().st_mtime < deadline:
                    p.unlink()
                    deleted_blobs += 1
            except FileNotFoundError:
                pass
        if deleted_blobs or deleted_tmp:
            c.execute("BEGIN IMMEDIATE")
            try:
                self._audit(c, "gc", "blob.sweep", "store", str(self.store.root),
                            {"blobs": deleted_blobs, "tmp": deleted_tmp})
                c.execute("COMMIT")
            except Exception:
                self._safe_rollback(c)
                raise
        return {"deleted_blobs": deleted_blobs, "deleted_tmp": deleted_tmp}


    # ------------------------------------------------------ main idle-time gate
    def refinement_idle_snapshot(self) -> dict:
        """Read-only, fail-closed snapshot for main-owned mathematical refinement.

        Ready work and leases held by other workers do not block main from
        doing independent refinement. Messages, tasks awaiting main, pending
        submissions, unreviewed proposals, in-flight integrations and
        main-owned leases do block it. Missing schema or an invalid audit
        chain also blocks. No state is written.
        """
        c = self.connect()
        c.execute("BEGIN")
        now_iso, now_mono = self._now()
        version = int(c.execute("PRAGMA user_version").fetchone()[0])
        required_tables = {
            "tasks", "leases", "submissions", "messages",
            "message_receipts", "proposals", "integrations", "audit_events",
        }
        present = {
            row[0] for row in c.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        missing = sorted(required_tables - present)
        audit_ok = False
        if not missing and version >= 7:
            audit_ok = bool(self.verify_audit_chain())
        schema_blocker = 0 if not missing and version >= 7 else 1
        if schema_blocker:
            blockers = {
                "main_messages": 0, "main_tasks": 0,
                "pending_submissions": 0, "proposals": 0,
                "integrations": 0, "main_leases": 0, "main_claims": 0, "claim_integrity": 0,
                "schema": 1, "audit_chain": 0,
            }
            c.execute("COMMIT")
            return {
                "schema": "main-refinement-idle-snapshot/v1",
                "as_of": now_iso,
                "database_user_version": version,
                "idle": False,
                "blockers": blockers,
                "nonblocking": {"ready_tasks": 0, "worker_claimed_tasks": 0},
                "audit_chain_ok": False,
                "missing_tables": missing,
            }

        main_messages = c.execute(
            "SELECT COUNT(*) FROM messages m "
            "WHERE m.recipient IN ('main','all') "
            "AND m.sender NOT IN ('main','main-exec') "
            "AND m.superseded_by IS NULL "
            "AND (m.expires_at_mono IS NULL OR m.expires_at_mono>?) "
            "AND ((m.requires_read=1 AND NOT EXISTS ("
            "  SELECT 1 FROM message_receipts r WHERE r.message_id=m.id "
            "  AND r.agent_id IN ('main','main-exec') AND r.read_at IS NOT NULL)) "
            " OR (m.requires_ack=1 AND NOT EXISTS ("
            "  SELECT 1 FROM message_receipts r WHERE r.message_id=m.id "
            "  AND r.agent_id IN ('main','main-exec') AND r.ack_at IS NOT NULL)) "
            " OR m.halt=1 OR m.blocks_claim=1 OR m.blocks_submit=1)",
            (now_mono,),
        ).fetchone()[0]
        main_tasks = c.execute(
            "SELECT COUNT(*) FROM tasks WHERE status IN "
            "('submitted','validating','waiting_main','manual_review',"
            "'integrating','integration_failed','cancellation_requested')"
        ).fetchone()[0]
        pending_submissions = c.execute(
            "SELECT COUNT(*) FROM submissions WHERE status IN ('received','validating')"
        ).fetchone()[0]
        proposals = c.execute(
            "SELECT COUNT(*) FROM proposals WHERE status='submitted'"
        ).fetchone()[0]
        integrations = c.execute(
            "SELECT COUNT(*) FROM integrations WHERE status='started'"
        ).fetchone()[0]
        main_leases = c.execute(
            "SELECT COUNT(*) FROM leases WHERE state='active' "
            "AND agent_id IN ('main','main-exec')"
        ).fetchone()[0]
        main_claims = c.execute(
            "SELECT COUNT(*) FROM tasks WHERE status='claimed' "
            "AND claimed_by IN ('main','main-exec')"
        ).fetchone()[0]
        claim_integrity = c.execute(
            "SELECT COUNT(*) FROM tasks WHERE status='claimed' "
            "AND (claimed_by IS NULL OR TRIM(claimed_by)='')"
        ).fetchone()[0]
        blockers = {
            "main_messages": int(main_messages),
            "main_tasks": int(main_tasks),
            "pending_submissions": int(pending_submissions),
            "proposals": int(proposals),
            "integrations": int(integrations),
            "main_leases": int(main_leases),
            "main_claims": int(main_claims),
            "claim_integrity": int(claim_integrity),
            "schema": 0,
            "audit_chain": 0 if audit_ok else 1,
        }
        ready_tasks = c.execute(
            "SELECT COUNT(*) FROM tasks WHERE status='ready'"
        ).fetchone()[0]
        worker_claimed = c.execute(
            "SELECT COUNT(*) FROM tasks WHERE status='claimed' "
            "AND claimed_by IS NOT NULL AND TRIM(claimed_by)<>'' "
            "AND claimed_by NOT IN ('main','main-exec')"
        ).fetchone()[0]
        c.execute("COMMIT")
        return {
            "schema": "main-refinement-idle-snapshot/v1",
            "as_of": now_iso,
            "database_user_version": version,
            "idle": all(value == 0 for value in blockers.values()),
            "blockers": blockers,
            "nonblocking": {
                "ready_tasks": int(ready_tasks),
                "worker_claimed_tasks": int(worker_claimed),
            },
            "audit_chain_ok": audit_ok,
        }


class ControlPlane2(V2OpsMixin, ControlPlane):
    """Ядро Фазы 2 + вторая серия операций; единый писатель для CLI и агентов."""
