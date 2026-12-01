"""lab/tests/test_review_artifact.py — T-P2-2 (аудит 01.12).

Приёмка аудита: «`manual_review=1` резолвится командой; «независимое ревью» —
аудируемый факт».

Проверяется три вещи, каждая как красно-до/зелёно-после:
  1. ревьюер не может быть автором — запрет в коде, не в доке;
  2. артефакт ревью машиночитаем и привязан к VAL/bundle, а не к слову;
  3. manual_review закрывается командой с записью в БД и аудите.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.v2_ops import (  # noqa: E402
    BadRequest, Conflict, ControlPlane2, NotFound)
from lab.tests.test_v2_ops import (  # noqa: E402
    Clock, bundle_sha, make_review, make_task)
from lab.validators.review_artifact import (  # noqa: E402
    ReviewArtifactError, validate_review)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="lab-p22-"))
        self.clock = Clock()
        cp = ControlPlane2(self.dir / "control.sqlite3",
                           artifacts=self.dir / "artifacts",
                           wall=self.clock.wall, mono=self.clock.mono)
        cp.init()
        self.cp = cp

    def tearDown(self):
        self.cp.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def db(self):
        return self.cp.connect()

    def _submit(self, task_id: str, agent: str = "fast-01"):
        self.cp.publish_task(make_task(task_id))
        upload = self.cp.create_upload(agent)
        blob = self.cp.put_blob(upload, agent, b"p2-2 evidence", "application/x-ndjson")
        lease = self.cp.claim(agent, f"i-{task_id}", "knowledge",
                              idem_key=f"claim-{task_id}")["claimed"]
        artifacts = [{"path": "results/e.ndjson", "sha256": blob["sha256"],
                      "media_type": "application/x-ndjson", "bytes": blob["bytes"]}]
        payload = {
            "id": f"SUB-{task_id[-4:]}", "task_id": task_id, "task_version": 1,
            "task_version_sha256": lease["task_version_sha256"],
            "attempt_id": lease["attempt_id"], "lease_id": lease["lease_id"],
            "lease_epoch": lease["lease_epoch"], "agent_id": agent,
            "artifacts": artifacts, "bundle_sha256": bundle_sha(task_id, artifacts),
            "base_commit": "6a9fa461", "scientific_outcome": "passed",
        }
        assert self.cp.submit(payload, idem_key=f"sub-{task_id}")["status"] == "received"
        return payload

    def _validation(self, submission, vid="VAL-0901", recommendation="accepted"):
        return {
            "schema": "validation/v1", "id": vid,
            "submission_id": submission["id"],
            "bundle_sha256": submission["bundle_sha256"],
            "validator_profile": "knowledge-map-v1", "validator_version": "1.0.0",
            "gate_script_sha256": "a" * 64,
            "sandbox_image_digest": "sha256:" + "0123456789abcdef",
            "toolchain": {"python": "3.12"},
            "checks": [{"name": "trusted_gate", "rc": 0},
                       {"name": "cross_links", "rc": 0}],
            "recommendation": recommendation, "reason": "воспроизведено",
            "started_at": "2026-11-28T00:00:00Z",
            "finished_at": "2026-11-28T00:01:00Z",
            "created_at": "2026-11-28T00:01:01Z",
        }


class TestReviewerIsNotAuthor(Base):
    """Правило T-P2-2 в коде: ревьюер не может быть автором сдачи."""

    def test_author_cannot_review_own_submission(self):
        sub = self._submit("KG-2026-0901", agent="fast-01")
        self.cp.record_validation(self._validation(sub))
        # Автор пытается подписать ревью сам — это то, что запрещено.
        doc = make_review(sub, "VAL-0901", reviewer="fast-01")
        with self.assertRaisesRegex(BadRequest, "совпадает с автором"):
            self.cp.record_review(doc, "fast-01")

    def test_reviewer_id_must_match_principal(self):
        sub = self._submit("KG-2026-0902")
        self.cp.record_validation(self._validation(sub, "VAL-0902"))
        doc = make_review(sub, "VAL-0902", reviewer="main")
        # Подписать чужим именем нельзя: иначе «независимый ревьюер» — фикция.
        with self.assertRaisesRegex(BadRequest, "не совпадает с principal"):
            self.cp.record_review(doc, "intruder")

    def test_author_id_cannot_be_forged(self):
        sub = self._submit("KG-2026-0903")
        self.cp.record_validation(self._validation(sub, "VAL-0903"))
        doc = make_review(sub, "VAL-0903", reviewer="main")
        doc["author_id"] = "somebody-else"  # прячем, что автор — fast-01
        with self.assertRaisesRegex(BadRequest, "не совпадает с автором сдачи"):
            self.cp.record_review(doc, "main")

    def test_shared_attempt_is_not_independent(self):
        sub = self._submit("KG-2026-0904")
        self.cp.record_validation(self._validation(sub, "VAL-0904"))
        doc = make_review(sub, "VAL-0904", reviewer="main")
        doc["independence"]["shared_attempt_with_author"] = True
        with self.assertRaisesRegex(BadRequest, "shared_attempt_with_author"):
            self.cp.record_review(doc, "main")

    def test_accepted_requires_independent_review(self):
        sub = self._submit("KG-2026-0905")
        self.cp.record_validation(self._validation(sub, "VAL-0905"))
        # Красно до: решение accepted без артефакта ревью невозможно.
        with self.assertRaisesRegex(Conflict, "review/v1"):
            self.cp.decide_submission("SUB-0905", "VAL-0905", "accepted", "ок")
        # Зелёно после: ревью от не-автора записано — решение проходит.
        self.cp.record_review(make_review(sub, "VAL-0905", review_id="REV-0905"), "main")
        out = self.cp.decide_submission("SUB-0905", "VAL-0905", "accepted", "ок")
        self.assertEqual(out["status"], "accepted")

    def test_db_index_is_second_line_of_defence(self):
        """Инвариант держится и при записи мимо сервиса."""
        sub = self._submit("KG-2026-0906")
        self.cp.record_validation(self._validation(sub, "VAL-0906"))
        c = self.db()
        common = (sub["id"], "VAL-0906", sub["bundle_sha256"], "fast-01",
                  "fast-01", "main/steward", "accepted", "manual",
                  "6a9fa461", "x", "{}", "2026-11-28T00:00:00Z")
        c.execute(
            "INSERT INTO review_artifacts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("REV-RAW-1",) + common)
        # Вторая запись с тем же «ревьюер=автор» (другой регистр) обязана упасть.
        with self.assertRaises(Exception):
            c.execute(
                "INSERT INTO review_artifacts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("REV-RAW-2",) + (sub["id"], "VAL-0906", sub["bundle_sha256"],
                                  " FAST-01 ", "fast-01", "main/steward",
                                  "accepted", "manual", "6a9fa461", "y", "{}",
                                  "2026-11-28T00:00:00Z"))


class TestReviewArtifactContract(Base):
    def test_review_is_pinned_to_validation_and_bundle(self):
        sub = self._submit("KG-2026-0911")
        self.cp.record_validation(self._validation(sub, "VAL-0911"))
        doc = make_review(sub, "VAL-0911", review_id="REV-0911")
        doc["bundle_sha256"] = "b" * 64
        with self.assertRaisesRegex(BadRequest, "bundle_sha256"):
            self.cp.record_review(doc, "main")

    def test_unknown_validation_is_rejected(self):
        sub = self._submit("KG-2026-0912")
        self.cp.record_validation(self._validation(sub, "VAL-0912"))
        with self.assertRaises(NotFound):
            self.cp.record_review(
                make_review(sub, "VAL-9999", review_id="REV-0912"), "main")

    def test_review_without_commands_is_not_a_fact(self):
        sub = self._submit("KG-2026-0913")
        self.cp.record_validation(self._validation(sub, "VAL-0913"))
        doc = make_review(sub, "VAL-0913", review_id="REV-0913")
        doc["commands"] = []
        with self.assertRaisesRegex(BadRequest, "commands"):
            self.cp.record_review(doc, "main")

    def test_checks_covered_must_exist_in_validation(self):
        sub = self._submit("KG-2026-0914")
        self.cp.record_validation(self._validation(sub, "VAL-0914"))
        doc = make_review(sub, "VAL-0914", review_id="REV-0914")
        doc["checks_covered"] = ["ghost_check"]
        with self.assertRaisesRegex(BadRequest, "которых нет в VAL"):
            self.cp.record_review(doc, "main")

    def test_record_is_idempotent_and_audited(self):
        sub = self._submit("KG-2026-0915")
        self.cp.record_validation(self._validation(sub, "VAL-0915"))
        doc = make_review(sub, "VAL-0915", review_id="REV-0915")
        self.assertEqual(self.cp.record_review(doc, "main"),
                         {"status": "recorded", "review_id": "REV-0915"})
        self.assertEqual(self.cp.record_review(doc, "main"),
                         {"status": "duplicate", "review_id": "REV-0915"})
        event = self.db().execute(
            "SELECT details_json FROM audit_events WHERE action='review.record' "
            "ORDER BY seq DESC LIMIT 1").fetchone()
        details = json.loads(event["details_json"])
        self.assertEqual(details["reviewer_id"], "main")
        self.assertEqual(details["author_id"], "fast-01")
        self.assertTrue(self.cp.verify_audit_chain())

    def test_reviews_for_shows_absence_explicitly(self):
        sub = self._submit("KG-2026-0916")
        self.cp.record_validation(self._validation(sub, "VAL-0916"))
        empty = self.cp.reviews_for(sub["id"])
        self.assertEqual(empty["reviews"], [])
        self.assertEqual(empty["independent"], 0)
        self.cp.record_review(make_review(sub, "VAL-0916", review_id="REV-0916"), "main")
        got = self.cp.reviews_for(sub["id"])
        self.assertEqual(got["independent"], 1)
        self.assertEqual(got["reviews"][0]["reviewer_id"], "main")


class TestManualReviewResolution(Base):
    def _exhaust(self, task_id: str, agent: str = "fast-01"):
        """Загнать задачу в manual_review исчерпанием max_attempts.

        Почему max_attempts=1 явно: фикстура в этом файле — про резолюцию
        manual_review, а не про бюджет попыток. Иначе три doomed-попытки
        маскировали бы суть сценария.
        """
        task = make_task(task_id)
        task["lease"] = dict(task["lease"], max_attempts=1)
        self.cp.publish_task(task)
        self.assertTrue(self.cp.claim(agent, "i", "knowledge",
                                      idem_key=f"c1-{task_id}")["claimed"])
        self.clock.advance(1000)  # lease истёк -> attempt завершён
        r = self.cp.claim("fast-02", "i2", "knowledge", idem_key=f"c2-{task_id}")
        self.assertIsNone(r["claimed"])
        self.assertIn("manual_review", r["reason"])

    def test_status_lists_pending(self):
        self._exhaust("KG-2026-0921")
        snap = self.cp.pending_manual_reviews()
        self.assertEqual([t["id"] for t in snap["manual_review"]], ["KG-2026-0921"])
        self.assertEqual([t["id"] for t in snap["pending"]], ["KG-2026-0921"])

    def test_cancelled_resolution_closes_task_and_records(self):
        self._exhaust("KG-2026-0922")
        out = self.cp.resolve_manual_review(
            "KG-2026-0922", resolution="cancelled", reason="superseded by v2")
        self.assertEqual(out["status"], "cancelled")
        self.assertEqual(self.db().execute(
            "SELECT status FROM tasks WHERE id='KG-2026-0922'").fetchone()[0],
            "cancelled")
        row = self.db().execute(
            "SELECT resolution,reason,actor FROM manual_review_resolutions "
            "WHERE task_id='KG-2026-0922'").fetchone()
        self.assertEqual((row["resolution"], row["actor"]), ("cancelled", "main"))
        self.assertEqual(self.cp.pending_manual_reviews()["pending"], [])
        self.assertTrue(self.cp.verify_audit_chain())

    def test_dismissed_keeps_task_but_marks_reviewed(self):
        self._exhaust("KG-2026-0923")
        out = self.cp.resolve_manual_review(
            "KG-2026-0923", resolution="dismissed", reason="рассмотрено, ждёт владельца")
        self.assertEqual(out["status"], "manual_review")
        snap = self.cp.pending_manual_reviews()
        self.assertEqual([t["id"] for t in snap["manual_review"]], ["KG-2026-0923"])
        # Осознанно оставленное — не «висящее».
        self.assertEqual(snap["pending"], [])

    def test_reissued_requires_existing_successor(self):
        self._exhaust("KG-2026-0924")
        with self.assertRaisesRegex(BadRequest, "successor_task_id"):
            self.cp.resolve_manual_review("KG-2026-0924", resolution="reissued",
                                          reason="переиздана")
        with self.assertRaisesRegex(BadRequest, "не существует"):
            self.cp.resolve_manual_review("KG-2026-0924", resolution="reissued",
                                          reason="переиздана",
                                          successor_task_id="KG-1999-0001")
        self.cp.publish_task(make_task("KG-2026-0925"))
        out = self.cp.resolve_manual_review(
            "KG-2026-0924", resolution="reissued", reason="переиздана",
            successor_task_id="KG-2026-0925")
        self.assertEqual(out["status"], "cancelled")

    def test_only_main_and_only_from_manual_review(self):
        self._exhaust("KG-2026-0926")
        with self.assertRaisesRegex(BadRequest, "только main"):
            self.cp.resolve_manual_review("KG-2026-0926", actor="fast-01",
                                          reason="x")
        with self.assertRaisesRegex(BadRequest, "reason обязателен"):
            self.cp.resolve_manual_review("KG-2026-0926", reason="   ")
        with self.assertRaisesRegex(BadRequest, "resolution должен"):
            self.cp.resolve_manual_review("KG-2026-0926", resolution="whatever",
                                          reason="x")
        with self.assertRaises(NotFound):
            self.cp.resolve_manual_review("KG-1999-9999", reason="x")
        # Задача вне manual_review резолюцию не принимает.
        self.cp.publish_task(make_task("KG-2026-0927"))
        with self.assertRaisesRegex(Conflict, "не в manual_review"):
            self.cp.resolve_manual_review("KG-2026-0927", reason="x")

    def test_second_resolution_is_conflict(self):
        """Закрывающая резолюция одна; dismissed — только отметка о рассмотрении.

        Почему так: dismissed не меняет статус, значит задача остаётся в
        manual_review и позднее решение (отмена/переиздание) обязано быть
        возможным. Иначе «рассмотрено, ждём владельца» запирало бы задачу
        навсегда — тот самый вечный тупик, который T-P2-2 и убирает.
        """
        self._exhaust("KG-2026-0928")
        self.cp.resolve_manual_review("KG-2026-0928", resolution="dismissed",
                                      reason="рассмотрено, ждёт владельца")
        # Закрывающая резолюция после отметки — разрешена.
        out = self.cp.resolve_manual_review("KG-2026-0928",
                                           resolution="cancelled",
                                           reason="владелец решил: закрыть")
        self.assertEqual(out["status"], "cancelled")
        # А вот вторая ЗАКРЫВАЮЩАЯ — уже конфликт: закрыто однажды, навсегда.
        # Вторая закрывающая резолюция отклонена: задача уже cancelled, и
        # сначала срабатывает именно проверка статуса — резолвится только то,
        # что действительно стоит в manual_review.
        with self.assertRaisesRegex(Conflict, "не в manual_review"):
            self.cp.resolve_manual_review("KG-2026-0928",
                                          resolution="cancelled",
                                          reason="ещё раз закрываю")

    def test_retried_refuses_instead_of_faking_budget(self):
        """retried не должен делать вид, что попытки вернулись."""
        self._exhaust("KG-2026-0929")
        with self.assertRaisesRegex(BadRequest, "retried недоступен"):
            self.cp.resolve_manual_review("KG-2026-0929", resolution="retried",
                                          reason="ещё разок")
        # Отказ не меняет состояние и ничего не пишет.
        self.assertEqual(self.db().execute(
            "SELECT status FROM tasks WHERE id='KG-2026-0929'").fetchone()[0],
            "manual_review")
        self.assertEqual(self.db().execute(
            "SELECT COUNT(*) FROM manual_review_resolutions").fetchone()[0], 0)


class TestValidatorStandalone(unittest.TestCase):
    """Валидатор отдельно от БД: его же использует CLI --dry-run."""

    def _doc(self, **over):
        base = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "v1" /
                           "review.example.json").read_text(encoding="utf-8"))
        base.update(over)
        return base

    def test_example_is_green(self):
        validate_review(self._doc(), validation_checks=["trusted_gate", "cross_links"])

    def test_self_review_is_red(self):
        doc = self._doc()
        doc["reviewer_id"] = doc["author_id"]
        with self.assertRaisesRegex(ReviewArtifactError, "совпадает с автором"):
            validate_review(doc)

    def test_case_difference_does_not_create_new_agent(self):
        doc = self._doc()
        doc["reviewer_id"] = doc["author_id"].upper()
        with self.assertRaisesRegex(ReviewArtifactError, "совпадает с автором"):
            validate_review(doc)

    def test_unknown_field_fails_closed(self):
        with self.assertRaisesRegex(ReviewArtifactError, "неизвестные поля"):
            validate_review(self._doc(everything_verified=True))

    def test_accepted_with_failed_command_is_red(self):
        doc = self._doc()
        doc["commands"][0]["rc"] = 1
        with self.assertRaisesRegex(ReviewArtifactError, "rc!=0"):
            validate_review(doc)


if __name__ == "__main__":
    unittest.main()
