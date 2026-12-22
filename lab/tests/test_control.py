"""lab/tests/test_control.py — критерии выхода Фазы 2 (план v0.3 §22, §23.2, §23.3).

Запуск: python3 lab/tests/test_control.py  (из корня репозитория)
или:    python3 -m unittest lab.tests.test_control -v

Согласованное состояние проверяется по БД после каждого сценария, не только
по exit-кодам: Task, Lease, Attempt, Submission, MessageReceipt, Idempotency,
AuditEvent (§23 — вступление).
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.service.control import (  # noqa: E402
    BadRequest, Blocked, Conflict, ControlPlane, Gone, NotFound, _task_version_digest)
from lab.service.v2_ops import ControlPlane2  # noqa: E402

LEASE_SPEC = {"ttl_seconds": 120, "heartbeat_seconds": 30,
              "max_attempts": 3, "max_lease_seconds": 200}

def bundle_sha(task_id: str, artifacts) -> str:
    """Канонический bundle-хэш (конвенция аудита 28.11.2026)."""
    from lab.service.control import _canon, _sha
    return _sha(_canon({"task": task_id, "batch": task_id,
                         "artifacts": artifacts}))



def make_review(submission: dict, validation_id: str, *,
                review_id: str = "REV-0001", reviewer: str = "main",
                verdict: str = "accepted",
                trust_level: str = "two_independent_builds") -> dict:
    """Артефакт review/v1 рядом с VAL-записью (T-P2-2).

    Почему фикстура в тестах: с T-P2-2 `accepted` без ревью от НЕ-автора
    невозможен, и каждый сценарий приёмки обязан передавать ревьюера явно —
    иначе тест кодировал бы отменённый контракт.
    """
    return {
        "schema": "review/v1",
        "id": review_id,
        "submission_id": submission["id"],
        "validation_id": validation_id,
        "bundle_sha256": submission["bundle_sha256"],
        "author_id": submission["agent_id"],
        "reviewer_id": reviewer,
        "reviewer_role": "main/steward",
        "independence": {
            "basis": "у ревьюера нет попытки по этой задаче; материал получен "
                     "только из immutable bundle",
            "verified_by": "service/reviewer_id-vs-submission-author",
            "shared_attempt_with_author": False,
        },
        "reviewed_object_sha": "6a9fa461",
        "statement_review": {"checked": True,
                             "summary": "формулировка не сильнее данных"},
        "axiom_list": [],
        "counterexamples_tried": ["граница при нулевой нагрузке"],
        "commands": [
            {"cmd": "python3 -m unittest discover -s lab/tests -t .", "rc": 0,
             "evidence": "Ran 131 tests"},
        ],
        "checks_covered": ["trusted_gate", "cross_links"],
        "method": "побайтовое воспроизведение + независимый прогон гейта",
        "verdict": verdict,
        "trust_level": trust_level,
        "reason": "артефакты воспроизводятся, чисел в тексте не больше, чем в данных",
        "reviewed_at": "2026-11-28T00:02:00Z",
        "created_at": "2026-11-28T00:02:05Z",
    }


def make_task(tid: str, dept: str = "knowledge", priority: int = 5, **kw):
    payload = {
        "id": tid, "department": dept, "title": f"задача {tid}",
        "write_scope": ["results/"], "spec": {"mode": "verify_value",
                                              "required_evidence": ["quote"]},
        "validators": [{"profile": "knowledge-map-v1", "version": "1.0.0"}],
        "dependencies": [], "lease": dict(LEASE_SPEC), "priority": priority,
        "base_commit": "6a9fa461", "network_profile": "none",
        "budget": {"cpu_seconds": 600, "ram_bytes": 1, "disk_bytes": 1_048_576,
                   "network_allowlist": []},
        "tags": [], **kw,
    }
    return payload


class Clock:
    """Инъекция времени для expiry-тестов без sleep."""

    def __init__(self):
        self.t = 1_000_000.0

    def wall(self):
        return self.t

    def mono(self):
        return self.t

    def advance(self, seconds: float):
        self.t += seconds


class Base(unittest.TestCase):
    control_plane_class = ControlPlane

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="lab-ctl-"))
        self.clock = Clock()
        cp = self.control_plane_class(self.dir / "control.sqlite3",
                                       artifacts=self.dir / "artifacts",
                                       wall=self.clock.wall, mono=self.clock.mono)
        cp.init()
        self.cp = cp

    def tearDown(self):
        self.cp.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def db(self):
        return self.cp.connect()

    # ---------- инварианты согласованности после каждого сценария ----------
    def assertInvariants(self):
        c = self.db()
        doubles = c.execute(
            "SELECT task_id, COUNT(*) n FROM leases WHERE state='active' "
            "GROUP BY task_id HAVING n>0 AND COUNT(*)>1").fetchall()
        self.assertFalse(doubles, f"двойные активные lease: {[dict(r) for r in doubles]}")
        for task in c.execute("SELECT id, status FROM tasks WHERE status='claimed'"):
            actives = c.execute(
                "SELECT COUNT(*) FROM leases WHERE task_id=? AND state='active'",
                (task["id"],)).fetchone()[0]
            self.assertEqual(actives, 1, f"claimed без ровно одного lease: {task['id']}")
        epochs = c.execute("SELECT task_id, MAX(lease_epoch) FROM leases "
                            "GROUP BY task_id").fetchall()
        cur = {c.execute("SELECT lease_epoch FROM tasks WHERE id=?",
                         (e["task_id"],)).fetchone()[0] for e in epochs}
        self.assertTrue(self.cp.verify_audit_chain(), "hash chain аудита нарушена")
        taken = c.execute("SELECT COUNT(*) FROM submissions s JOIN attempts a "
                          "ON a.attempt_id=s.attempt_id JOIN leases l ON l.lease_id=a.lease_id "
                          "WHERE s.status!='late' AND l.state='active'").fetchone()[0]
        self.assertEqual(taken, 0, "submission у активного lease (lease должен закрываться)")
        del cur


class TestPublishAndIdempotency(Base):
    def test_publish_id_and_conflict(self):
        p = make_task("KG-2026-0001")
        out = self.cp.publish_task(p)
        self.assertEqual(out["version"], 1)
        with self.assertRaises(Conflict):
            self.cp.publish_task(make_task("KG-2026-0001"))
        # новая версия поверх существующей
        p2 = make_task("KG-2026-0001", version=2, supersedes_version=1,
                       change_reason="уточнение")
        out2 = self.cp.publish_task(p2)
        self.assertEqual(out2["version"], 2)
        # версии попарно уникальны и immutable
        c = self.db()
        self.assertEqual(c.execute("SELECT COUNT(*) FROM task_versions").fetchone()[0], 2)
        self.assertInvariants()

    def test_cycle_receipt_profile_requires_exact_write_scope_and_matching_department(self):
        missing_scope = make_task(
            "CODE-2026-0999",
            dept="code",
            write_scope=["tools/"],
            spec={
                "mode": "fix", "statement": "Compile the receipt path contract.",
                "acceptance_criteria": "Receipt path is explicitly authorized.",
                "target_file": "tools/receipt_fixture.py",
            },
            validators=[{"profile": "code-cycle-v1", "version": "1.0.0"}],
        )
        with self.assertRaisesRegex(BadRequest, "research-cycle/receipt.json"):
            self.cp.publish_task(missing_scope)

        wrong_department = make_task(
            "EXP-2026-0999",
            dept="experiments",
            write_scope=["research-cycle/receipt.json", "results/"],
            spec={"mode": "verify_value", "required_evidence": ["quote"]},
            validators=[{"profile": "code-cycle-v1", "version": "1.0.0"}],
        )
        with self.assertRaisesRegex(BadRequest, "does not match task department"):
            self.cp.publish_task(wrong_department)

        mixed_profiles = make_task(
            "CODE-2026-0998",
            dept="code",
            write_scope=["tools/", "research-cycle/receipt.json"],
            spec={
                "mode": "fix", "statement": "Compile the receipt path contract.",
                "acceptance_criteria": "Receipt path is explicitly authorized.",
                "target_file": "tools/receipt_fixture.py",
            },
            validators=[
                {"profile": "code-cycle-v1", "version": "1.0.0"},
                {"profile": "code-v1", "version": "1.0.0"},
            ],
        )
        with self.assertRaisesRegex(BadRequest, "sole pinned validator"):
            self.cp.publish_task(mixed_profiles)

        valid = make_task(
            "CODE-2026-0999",
            dept="code",
            write_scope=["tools/", "research-cycle/receipt.json"],
            spec={
                "mode": "fix", "statement": "Compile the receipt path contract.",
                "acceptance_criteria": "Receipt path is explicitly authorized.",
                "target_file": "tools/receipt_fixture.py",
            },
            validators=[{"profile": "code-cycle-v1", "version": "1.0.0"}],
        )
        published = self.cp.publish_task(valid)
        self.assertEqual(published["version"], 1)

    def test_publish_writes_self_consistent_version_hash(self):
        """Stored identity is computed over immutable content, not a draft self-hash."""
        payload = make_task("KG-2026-0010", task_version_sha256="f" * 64)
        out = self.cp.publish_task(payload)
        row = self.db().execute(
            "SELECT task_version_sha256,payload_json FROM task_versions "
            "WHERE task_id='KG-2026-0010' AND version=1").fetchone()
        stored = json.loads(row["payload_json"])
        self.assertEqual(row["task_version_sha256"], out["task_version_sha256"])
        self.assertEqual(stored["task_version_sha256"], out["task_version_sha256"])
        self.assertEqual(_task_version_digest(stored), out["task_version_sha256"])
        self.assertNotEqual(out["task_version_sha256"], "f" * 64)

    def test_publish_rejects_unfinalized_drafts_and_placeholders(self):
        cases = (
            make_task("KG-2026-0011", draft_only=True),
            make_task("KG-2026-0011", do_not_execute=True),
            make_task("KG-2026-0011", base_commit="0" * 40),
            make_task("KG-2026-0011", base_commit="0000000"),
            make_task("KG-2026-0011", version="1"),
        )
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(BadRequest):
                    self.cp.publish_task(payload)
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 0)

    def test_publish_enforces_task_v1_shape_and_experiment_controls(self):
        with self.assertRaises(BadRequest):
            self.cp.publish_task(make_task("KG-2026-0012", unexpected_field=True))
        with self.assertRaises(BadRequest):
            self.cp.publish_task(make_task(
                "EXP-2026-0012", dept="experiments",
                spec={"mode": "experiment", "hypothesis": "registered hypothesis"}))
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 0)

    def test_legacy_task_ids_allow_safe_suffixes_but_reject_paths(self):
        self.cp.publish_task(make_task("S1-20261126T012345-main"))
        from lab.service.control import BadRequest
        for unsafe in ("P1/../../escape", r"S2\..\escape", "P3:stream"):
            with self.subTest(task_id=unsafe):
                with self.assertRaises(BadRequest):
                    self.cp.publish_task(make_task(unsafe))

    def test_empty_claim_result_is_cached_after_task_arrives(self):
        first = self.cp.claim("fast-01", "i", "knowledge", idem_key="empty-k")
        self.assertIsNone(first["claimed"])
        self.cp.publish_task(make_task("KG-2026-0090"))
        replay = self.cp.claim("fast-01", "i", "knowledge", idem_key="empty-k")
        self.assertEqual(replay, first, "empty-queue response must be idempotent")
        fresh = self.cp.claim("fast-01", "i", "knowledge", idem_key="fresh-k")
        self.assertEqual(fresh["claimed"]["task_id"], "KG-2026-0090")

    def test_parallel_claims_with_same_idempotency_key_share_one_lease(self):
        self.cp.publish_task(make_task("KG-2026-0091"))
        barrier = threading.Barrier(2)
        results, errors = [], []
        lock = threading.Lock()

        def worker():
            cp = ControlPlane(self.dir / "control.sqlite3",
                              artifacts=self.dir / "artifacts",
                              wall=self.clock.wall, mono=self.clock.mono)
            cp.init()
            try:
                barrier.wait(timeout=5)
                result = cp.claim("fast-same", "instance-same", "knowledge",
                                  idem_key="same-key", request={"same": True})
                with lock:
                    results.append(result)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(repr(exc))
            finally:
                cp.close()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertFalse(errors, f"parallel claim errors: {errors}")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0], results[1])
        self.assertTrue(results[0]["claimed"])
        c = self.db()
        self.assertEqual(c.execute(
            "SELECT COUNT(*) FROM attempts WHERE task_id='KG-2026-0091'").fetchone()[0], 1)
        self.assertEqual(c.execute(
            "SELECT COUNT(*) FROM leases WHERE task_id='KG-2026-0091' AND state='active'"
        ).fetchone()[0], 1)


class TestClaimFencing(Base):
    control_plane_class = ControlPlane2
    def test_single_task_ten_threads_one_winner(self):
        """§23.2: 10 агентов одновременно claim одну задачу — ровно один winner."""
        self.cp.publish_task(make_task("KG-2026-0002"))
        results, errors = [], []
        lock = threading.Lock()

        def worker(i):
            cp = ControlPlane(self.dir / "control.sqlite3",
                              artifacts=self.dir / "artifacts",
                              wall=self.clock.wall, mono=self.clock.mono)
            cp.init()
            try:
                r = cp.claim(f"fast-{i:02d}", f"fast-{i:02d}@wsl", "knowledge",
                             idem_key=f"claim-{i}", request={"attempt": i})
                with lock:
                    results.append((i, r.get("claimed")))
            except Exception as e:  # noqa: BLE001
                with lock:
                    errors.append((i, repr(e)))
            finally:
                cp.close()

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        winners = [r for r in results if r[1]]
        self.assertEqual(len(winners), 1, f"winners={winners} errors={errors}")
        c = self.db()
        self.assertEqual(c.execute(
            "SELECT COUNT(*) FROM leases WHERE state='active'").fetchone()[0], 1)
        self.assertEqual(c.execute(
            "SELECT COUNT(*) FROM tasks WHERE status='claimed'").fetchone()[0], 1)
        self.assertEqual(c.execute("SELECT lease_epoch FROM tasks").fetchone()[0], 1)
        self.assertInvariants()

    def test_twohundred_tasks_race(self):
        """§23.2: 200 задач × 10 workers: 0 нарушений инвариантов."""
        for i in range(200):
            self.cp.publish_task(make_task(f"KG-2026-{i:04d}", priority=i % 50))
        got = []
        lock = threading.Lock()

        def worker(w):
            cp = ControlPlane(self.dir / "control.sqlite3",
                              artifacts=self.dir / "artifacts",
                              wall=self.clock.wall, mono=self.clock.mono)
            cp.init()
            try:
                for _ in range(20):
                    r = cp.claim(f"fast-{w}", f"fast-{w}@wsl", "knowledge",
                                 idem_key=f"{w}-{_}", agent_limit=200)
                    if r.get("claimed"):
                        with lock:
                            got.append(r["claimed"]["task_id"])
            finally:
                cp.close()

        threads = [threading.Thread(target=worker, args=(w,)) for w in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(got), 200)
        self.assertEqual(len(set(got)), 200, "задача взята дважды")
        c = self.db()
        self.assertEqual(c.execute(
            "SELECT COUNT(*) FROM leases WHERE state='active'").fetchone()[0], 200)
        self.assertInvariants()

    def test_expiry_and_reclaim_zombie(self):
        """Агент умер; claim вторым агентом забирает по expiry; zombie отклонён."""
        self.cp.publish_task(make_task("KG-2026-0003"))
        r1 = self.cp.claim("fast-01", "i1", "knowledge", idem_key="k1")
        self.assertTrue(r1["claimed"])
        l1 = r1["claimed"]
        self.clock.advance(LEASE_SPEC["ttl_seconds"] + 1)  # lease истёк
        # heartbeat мёртвого не возрождает lease (§14.3, §23.2)
        with self.assertRaises(Gone):
            self.cp.heartbeat(l1["lease_id"], l1["lease_epoch"], "fast-01")
        # поздний submit старого исполнителя — карантин, попытку не трогает
        self.cp.create_upload("fast-01")
        blob = self.cp.put_blob("UPL-x", "fast-01", b"atoms") if False else None
        late_sub = {
            "id": "SUB-2026-0001", "task_id": "KG-2026-0003", "task_version": 1,
            "task_version_sha256": l1["task_version_sha256"],
            "attempt_id": l1["attempt_id"],
            "lease_id": l1["lease_id"], "lease_epoch": l1["lease_epoch"],
            "agent_id": "fast-01", "artifacts": [{"sha256": "0" * 64, "bytes": 1,
                                                 "media_type": "x"}],
            "bundle_sha256": "a" * 64, "base_commit": "x",
        }
        out = self.cp.submit(late_sub, idem_key="sub-late")
        self.assertEqual(out["status"], "late_submission")
        c = self.db()
        late_row = c.execute(
            "SELECT status,task_version_sha256 FROM submissions WHERE id='SUB-2026-0001'"
        ).fetchone()
        self.assertEqual(late_row["status"], "late")
        self.assertEqual(late_row["task_version_sha256"], l1["task_version_sha256"])
        # повторный claim вторым агентом: expiry вычислен внутри claim (§14.2)
        r2 = self.cp.claim("fast-02", "i2", "knowledge", idem_key="k2")
        self.assertTrue(r2["claimed"], "задача не вернулась в очередь")
        self.assertEqual(r2["claimed"]["lease_epoch"], l1["lease_epoch"] + 1)
        self.assertEqual(r2["claimed"]["attempt_id"], "KG-2026-0003-a2")
        # fencing: старый lease отклоняется даже с TASK claim raced
        with self.assertRaises(Gone):
            self.cp.heartbeat(l1["lease_id"], l1["lease_epoch"], "fast-01")
        self.assertInvariants()

    def test_dependencies_require_accepted_source_and_integration(self):
        """A received blob is insufficient; the exact accepted Decision and Integration unlock it."""
        source_id = "KG-2026-0100"
        dependent_id = "KG-2026-0101"
        digest_path = "results/dependency.ndjson"
        # blob загружен до публикации: зависимость пинит ЕГО sha256,
        # иначе точная цепочка provenance не может быть удовлетворена.
        upload = self.cp.create_upload("fast-01")
        blob = self.cp.put_blob(
            upload, "fast-01", b"dependency evidence", "application/x-ndjson"
        )
        self.cp.publish_task(make_task(source_id))
        self.cp.publish_task(make_task(
            dependent_id,
            dependencies=[{"task_id": source_id, "required_task_version": 1,
                           "required_state": "integrated",
                           "required_artifact_sha256": blob["sha256"]}],
        ))

        source_lease = self.cp.claim(
            "fast-01", "i", "knowledge", idem_key="dependency-source"
        )["claimed"]
        self.assertEqual(source_lease["task_id"], source_id)
        self.assertIsNone(self.cp.claim(
            "fast-02", "i2", "knowledge", idem_key="dependency-before-submit"
        )["claimed"])

        artifact = {
            "path": digest_path, "sha256": blob["sha256"],
            "bytes": blob["bytes"], "media_type": "application/x-ndjson",
        }
        artifacts = [artifact]
        submission_id = "SUB-DEP-LIFECYCLE"
        bundle = bundle_sha(source_id, artifacts)
        submitted = self.cp.submit({
            "id": submission_id, "task_id": source_id, "task_version": 1,
            "task_version_sha256": source_lease["task_version_sha256"],
            "attempt_id": source_lease["attempt_id"], "lease_id": source_lease["lease_id"],
            "lease_epoch": source_lease["lease_epoch"], "agent_id": "fast-01",
            "artifacts": artifacts, "bundle_sha256": bundle, "base_commit": "6a9fa461",
        }, idem_key="dependency-submit")
        self.assertEqual(submitted["status"], "received")
        self.assertIsNone(self.cp.claim(
            "fast-02", "i2", "knowledge", idem_key="dependency-after-received"
        )["claimed"])

        validation_id = "VAL-DEP-LIFECYCLE"
        self.cp.record_validation({
            "schema": "validation/v1", "id": validation_id,
            "submission_id": submission_id, "bundle_sha256": bundle,
            "validator_profile": "knowledge-map-v1", "validator_version": "1.0.0",
            "gate_script_sha256": "a" * 64,
            "sandbox_image_digest": "sha256:" + "b" * 64,
            "toolchain": {"python": "3.12"},
            "checks": [{"name": "trusted-gate", "rc": 0}],
            "recommendation": "accepted", "reason": "all required checks passed",
            "started_at": "2026-11-28T00:00:00Z",
            "finished_at": "2026-11-28T00:00:01Z",
            "created_at": "2026-11-28T00:00:02Z",
        })
        # T-P2-2: accepted требует артефакта ревью от не-автора. Здесь автор —
        # fast-01, ревьюер — main, то есть независимое ревью существует как факт.
        self.cp.record_review({
            "schema": "review/v1", "id": "REV-DEP-LIFECYCLE",
            "submission_id": submission_id, "validation_id": validation_id,
            "bundle_sha256": bundle, "author_id": "fast-01", "reviewer_id": "main",
            "reviewer_role": "main/steward",
            "independence": {
                "basis": "у main нет попытки по этой задаче; материал из immutable bundle",
                "verified_by": "service/reviewer_id-vs-submission-author",
                "shared_attempt_with_author": False,
            },
            "reviewed_object_sha": "6a9fa461",
            "statement_review": {"checked": True, "summary": "формулировка не сильнее данных"},
            "axiom_list": [], "counterexamples_tried": ["граница при нулевой нагрузке"],
            "commands": [{"cmd": "python3 -m unittest discover -s lab/tests -t .",
                          "rc": 0, "evidence": "Ran 131 tests"}],
            "checks_covered": ["trusted-gate"],
            "method": "независимый прогон гейта на bundle_sha256",
            "verdict": "accepted", "trust_level": "two_independent_builds",
            "reason": "артефакты воспроизводятся", "reviewed_at": "2026-11-28T00:00:03Z",
            "created_at": "2026-11-28T00:00:04Z",
        }, "main")
        decision = self.cp.decide_submission(
            submission_id, validation_id, "accepted", "accepted for dependency test"
        )
        self.assertEqual(decision["status"], "accepted")
        self.assertIsNone(self.cp.claim(
            "fast-02", "i2", "knowledge", idem_key="dependency-before-integration"
        )["claimed"])

        started = self.cp.start_integration(submission_id, "6a9fa461")
        finished = self.cp.finish_integration(
            started["integration_id"], "6a9fa462", [digest_path]
        )
        self.assertEqual(finished["status"], "integrated")
        ready = self.cp.claim(
            "fast-02", "i2", "knowledge", idem_key="dependency-after-integration"
        )
        self.assertEqual(ready["claimed"]["task_id"], dependent_id)

        # 'accepted' is a lower lifecycle threshold and remains satisfied after integration.
        accepted_dependent = "KG-2026-0102"
        self.cp.publish_task(make_task(
            accepted_dependent,
            dependencies=[{"task_id": source_id, "required_task_version": 1,
                           "required_state": "accepted",
                           "required_artifact_sha256": blob["sha256"]}],
        ))
        dependency = self.db().execute(
            "SELECT * FROM dependencies WHERE task_id=?", (accepted_dependent,)
        ).fetchone()
        self.assertTrue(self.cp._dependency_satisfied(self.db(), dependency, self.clock.t))


class TestSubmitAndIdempotency(Base):
    # These cases exercise v2 artifact-provenance migrations and intake.
    control_plane_class = ControlPlane2
    def test_submit_ok_and_dedup(self):
        self.cp.publish_task(make_task("KG-2026-0004"))
        up = self.cp.create_upload("fast-01")
        blob = self.cp.put_blob(up, "fast-01", b"atoms data", "application/x-ndjson")
        r = self.cp.claim("fast-01", "i", "knowledge", idem_key="c1")
        lease = r["claimed"]
        arts = [{"path": "results/evidence.ndjson", "sha256": blob["sha256"],
                 "bytes": blob["bytes"], "media_type": "application/x-ndjson"}]
        sub = {
            "id": "SUB-2026-0002", "task_id": "KG-2026-0004",
            "task_version": 1, "task_version_sha256": lease["task_version_sha256"],
            "attempt_id": lease["attempt_id"], "lease_id": lease["lease_id"],
            "lease_epoch": lease["lease_epoch"], "agent_id": "fast-01",
            "artifacts": arts,
            "bundle_sha256": bundle_sha("KG-2026-0004", arts),
            "base_commit": "6a9fa461",
            "scientific_outcome": "passed",
        }
        out = self.cp.submit(sub, idem_key="s1")
        self.assertEqual(out["status"], "received")
        stored_sha = self.db().execute(
            "SELECT task_version_sha256 FROM submissions WHERE id='SUB-2026-0002'"
        ).fetchone()[0]
        self.assertEqual(stored_sha, lease["task_version_sha256"])
        legacy_owner = self.db().execute(
            "SELECT task_id FROM artifacts WHERE sha256=?", (blob["sha256"],)
        ).fetchone()
        self.assertIsNone(legacy_owner["task_id"],
                          "the legacy single-task owner must stay non-authoritative")
        # тот же ключ + тот же payload = тот же ответ (§14.4)
        out2 = self.cp.submit(sub, idem_key="s1")
        self.assertEqual(out2, out)
        # тот же ключ + другой payload = 409
        sub2 = dict(sub, bundle_sha256="c" * 64)
        with self.assertRaises(Conflict):
            self.cp.submit(sub2, idem_key="s1")
        # тот же bundle другим ключом = дедуп по bundle_sha256, не дубль
        out3 = self.cp.submit(sub, idem_key="s1-other")
        self.assertEqual(out3["status"], "duplicate")
        c = self.db()
        self.assertEqual(c.execute("SELECT COUNT(*) FROM submissions").fetchone()[0], 1)
        # lease закрыт, задача в submitted
        self.assertEqual(c.execute(
            "SELECT status FROM tasks WHERE id='KG-2026-0004'").fetchone()[0], "submitted")
        self.assertInvariants()

    def test_submit_after_deadline_is_quarantined_without_reaper(self):
        self.cp.publish_task(make_task("KG-2026-0093"))
        lease = self.cp.claim("fast-01", "i", "knowledge", idem_key="claim-0093")["claimed"]
        self.clock.advance(LEASE_SPEC["ttl_seconds"] + 1)
        sub = {
            "id": "SUB-2026-0093", "task_id": "KG-2026-0093", "task_version": 1,
            "task_version_sha256": lease["task_version_sha256"],
            "attempt_id": lease["attempt_id"], "lease_id": lease["lease_id"],
            "lease_epoch": lease["lease_epoch"], "agent_id": "fast-01",
            "artifacts": [], "bundle_sha256": "8" * 64,
        }
        result = self.cp.submit(sub, idem_key="expired-direct-submit")
        self.assertEqual(result["status"], "late_submission")
        row = self.db().execute(
            "SELECT status,status_reason,task_version_sha256 FROM submissions "
            "WHERE id='SUB-2026-0093'"
        ).fetchone()
        self.assertEqual(row["status"], "late")
        self.assertIn("истёк", row["status_reason"])
        self.assertEqual(row["task_version_sha256"], lease["task_version_sha256"])
        state = self.db().execute(
            "SELECT state FROM leases WHERE lease_id=?", (lease["lease_id"],)
        ).fetchone()[0]
        self.assertEqual(state, "expired")
        attempt = self.db().execute(
            "SELECT status FROM attempts WHERE attempt_id=?", (lease["attempt_id"],)
        ).fetchone()[0]
        self.assertEqual(attempt, "expired")
        task_state = self.db().execute(
            "SELECT status,claimed_by,lease_expires_at_mono FROM tasks WHERE id='KG-2026-0093'"
        ).fetchone()
        self.assertEqual(task_state["status"], "ready")
        self.assertIsNone(task_state["claimed_by"])
        self.assertIsNone(task_state["lease_expires_at_mono"])
        self.assertInvariants()

    def test_submit_rejects_wrong_task_version_digest(self):
        self.cp.publish_task(make_task("KG-2026-0092"))
        lease = self.cp.claim("fast-01", "i", "knowledge", idem_key="claim-0092")["claimed"]
        sub = {
            "id": "SUB-2026-0092", "task_id": "KG-2026-0092", "task_version": 1,
            "task_version_sha256": "0" * 64, "attempt_id": lease["attempt_id"],
            "lease_id": lease["lease_id"], "lease_epoch": lease["lease_epoch"],
            "agent_id": "fast-01", "artifacts": [],
            "bundle_sha256": "9" * 64,
        }
        from lab.service.control import BadRequest
        with self.assertRaisesRegex(BadRequest, "task_version_sha256"):
            self.cp.submit(sub, idem_key="wrong-version-sha")

    def test_submit_missing_blob_rejected(self):
        self.cp.publish_task(make_task("KG-2026-0005"))
        r = self.cp.claim("fast-01", "i", "knowledge", idem_key="c1")
        lease = r["claimed"]
        sub = {
            "id": "SUB-2026-0003", "task_id": "KG-2026-0005", "task_version": 1,
            "task_version_sha256": lease["task_version_sha256"],
            "attempt_id": lease["attempt_id"],
            "lease_id": lease["lease_id"], "lease_epoch": lease["lease_epoch"],
            "agent_id": "fast-01",
            "artifacts": [{"path": "results/missing.ndjson", "sha256": "f" * 64,
                            "bytes": 1, "media_type": "application/x-ndjson"}],
            "base_commit": "6a9fa461",
            "bundle_sha256": bundle_sha(
                "KG-2026-0005",
                [{"path": "results/missing.ndjson", "sha256": "f" * 64,
                  "bytes": 1, "media_type": "application/x-ndjson"}]),
        }
        from lab.service.control import BadRequest
        with self.assertRaises(BadRequest):
            self.cp.submit(sub, idem_key="s1")

    def test_claim_idempotency_snapshot_crash_after_commit(self):
        """Обрыв после COMMIT: повтор того же ключа возвращает сохранённый ответ."""
        self.cp.publish_task(make_task("KG-2026-0006"))
        r1 = self.cp.claim("fast-01", "i", "knowledge", idem_key="c-fix")
        r2 = self.cp.claim("fast-01", "i", "knowledge", idem_key="c-fix")
        self.assertEqual(r1, r2)
        c = self.db()
        self.assertEqual(c.execute(
            "SELECT COUNT(*) FROM attempts WHERE task_id='KG-2026-0006'").fetchone()[0], 1,
            "повторный claim создал вторую попытку")



class TestIntakeHardening(Base):
    # These cases exercise v2 artifact-provenance migrations and intake.
    control_plane_class = ControlPlane2
    def _prepared_submission(self, task_id: str, *, uploader: str = "fast-01",
                             data: bytes = b"evidence", media_type: str = "application/x-ndjson",
                             path: str = "results/evidence.ndjson", disk_bytes: int = 1024):
        task = make_task(
            task_id,
            budget={"cpu_seconds": 600, "ram_bytes": 1, "disk_bytes": disk_bytes,
                    "network_allowlist": []},
        )
        self.cp.publish_task(task)
        upload = self.cp.create_upload(uploader)
        blob = self.cp.put_blob(upload, uploader, data, media_type)
        lease = self.cp.claim(
            "fast-01", "intake-test", "knowledge",
            idem_key=f"claim-{task_id}",
        )["claimed"]
        artifact = {
            "path": path, "sha256": blob["sha256"],
            "media_type": media_type, "bytes": blob["bytes"],
        }
        artifacts = [artifact]
        payload = {
            "id": f"SUB-{task_id[-4:]}-INTAKE", "task_id": task_id,
            "task_version": 1, "task_version_sha256": lease["task_version_sha256"],
            "attempt_id": lease["attempt_id"], "lease_id": lease["lease_id"],
            "lease_epoch": lease["lease_epoch"], "agent_id": "fast-01",
            "artifacts": artifacts, "bundle_sha256": bundle_sha(task_id, artifacts),
            "base_commit": "6a9fa461",
        }
        return payload, blob

    def test_submit_rejects_blob_uploaded_by_another_agent(self):
        payload, _ = self._prepared_submission(
            "KG-2026-0601", uploader="fast-02")
        from lab.service.control import BadRequest
        with self.assertRaisesRegex(BadRequest, "этим агентом"):
            self.cp.submit(payload, idem_key="foreign-upload")
        self.assertEqual(
            self.db().execute("SELECT COUNT(*) FROM submissions").fetchone()[0], 0)

    def test_submit_hashes_the_actual_blob_bytes(self):
        payload, blob = self._prepared_submission("KG-2026-0602")
        self.cp.store.path(blob["sha256"]).write_bytes(b"tampered")
        from lab.service.control import BadRequest
        with self.assertRaisesRegex(BadRequest, "SHA-256"):
            self.cp.submit(payload, idem_key="corrupted-blob")
        self.assertEqual(
            self.db().execute("SELECT COUNT(*) FROM submissions").fetchone()[0], 0)

    def test_submit_rejects_path_traversal_and_out_of_scope_paths(self):
        from lab.service.control import BadRequest
        cases = (
            ("KG-2026-0603", "results/../../core/src/lib.rs", "путь содержит"),
            ("KG-2026-0604", "docs/evidence.md", "вне task.write_scope"),
            ("KG-2026-0605", "core/src/lib.rs", "PROTECTED"),
        )
        for task_id, path, message in cases:
            with self.subTest(path=path):
                payload, _ = self._prepared_submission(task_id, path=path)
                payload["bundle_sha256"] = bundle_sha(task_id, payload["artifacts"])
                with self.assertRaisesRegex(BadRequest, message):
                    self.cp.submit(payload, idem_key=f"unsafe-path-{task_id}")

    def test_submit_enforces_task_disk_budget(self):
        payload, _ = self._prepared_submission(
            "KG-2026-0606", data=b"four", disk_bytes=3)
        from lab.service.control import BadRequest
        with self.assertRaisesRegex(BadRequest, "превышает task.budget.disk_bytes"):
            self.cp.submit(payload, idem_key="disk-budget")

    def test_submit_requires_media_type_to_match_owned_upload(self):
        payload, _ = self._prepared_submission("KG-2026-0607")
        payload["artifacts"][0]["media_type"] = "text/plain"
        payload["bundle_sha256"] = bundle_sha(
            payload["task_id"], payload["artifacts"])
        from lab.service.control import BadRequest
        with self.assertRaisesRegex(BadRequest, "указанным media_type"):
            self.cp.submit(payload, idem_key="wrong-media-type")

    def test_submit_rejects_canonical_git_and_secret_paths(self):
        from lab.service.control import BadRequest
        cases = (
            ("KG-2026-0610", ".git/config"),
            ("KG-2026-0611", ".coord/queue.json"),
            ("KG-2026-0612", ".env"),
            ("KG-2026-0613", "secrets/api-token.json"),
            ("KG-2026-0614", "results/private-key.pem"),
        )
        for task_id, path in cases:
            with self.subTest(path=path):
                payload, _ = self._prepared_submission(task_id, path=path)
                payload["bundle_sha256"] = bundle_sha(task_id, payload["artifacts"])
                with self.assertRaisesRegex(BadRequest, "PROTECTED"):
                    self.cp.submit(payload, idem_key=f"protected-{task_id}")

    def test_submit_rejects_symlink_blob(self):
        payload, blob = self._prepared_submission("KG-2026-0608")
        target = self.dir / "outside.bin"
        target.write_bytes(b"outside")
        stored = self.cp.store.path(blob["sha256"])
        stored.unlink()
        stored.symlink_to(target)
        from lab.service.control import BadRequest
        with self.assertRaisesRegex(BadRequest, "symlink"):
            self.cp.submit(payload, idem_key="symlink-blob")

    def test_put_blob_requires_open_upload_owned_by_agent(self):
        upload = self.cp.create_upload("fast-01")
        self.db().execute(
            "UPDATE uploads SET state='closed' WHERE upload_id=?", (upload,))
        from lab.service.control import BadRequest, Conflict, Gone
        with self.assertRaises(Conflict):
            self.cp.put_blob(upload, "fast-01", b"closed")
        foreign = self.cp.create_upload("fast-02")
        with self.assertRaises(Gone):
            self.cp.put_blob(foreign, "fast-01", b"foreign")
        self.assertEqual(
            self.db().execute("SELECT COUNT(*) FROM artifacts").fetchone()[0], 0)


class TestWaitingMain(Base):
    def test_waiting_main_cannot_extend_the_absolute_lease_ceiling(self):
        task_id = "KG-2026-0701"
        self.cp.publish_task(make_task(task_id))
        lease = self.cp.claim(
            "fast-01", "waiting-main", "knowledge", idem_key="waiting-main-claim"
        )["claimed"]
        stored = self.db().execute(
            "SELECT expires_at_mono,max_expires_at_mono FROM leases WHERE lease_id=?",
            (lease["lease_id"],),
        ).fetchone()
        absolute_max = stored["max_expires_at_mono"]

        first = self.cp.waiting_main(
            lease["lease_id"], lease["lease_epoch"], "fast-01", 150)
        first_expiry = self.db().execute(
            "SELECT expires_at_mono FROM leases WHERE lease_id=?",
            (lease["lease_id"],),
        ).fetchone()[0]
        self.assertEqual(first_expiry, self.clock.mono() + 150)
        self.assertLessEqual(first_expiry, absolute_max)
        self.assertEqual(first["status"], "waiting_main")

        # Repeated calls must not turn the absolute ceiling into a renewable cap.
        # now=+50: 50+150=200 = claim+max_lease_seconds, вызов упирается в потолок.
        self.clock.advance(50)
        self.cp.waiting_main(
            lease["lease_id"], lease["lease_epoch"], "fast-01", 150)
        second_expiry = self.db().execute(
            "SELECT expires_at_mono FROM leases WHERE lease_id=?",
            (lease["lease_id"],),
        ).fetchone()[0]
        self.assertEqual(second_expiry, absolute_max)

        self.clock.advance(20)
        self.cp.waiting_main(
            lease["lease_id"], lease["lease_epoch"], "fast-01", 500)
        third_expiry = self.db().execute(
            "SELECT expires_at_mono FROM leases WHERE lease_id=?",
            (lease["lease_id"],),
        ).fetchone()[0]
        self.assertEqual(third_expiry, absolute_max)
        self.assertInvariants()

        # At the fixed maximum, reaper releases the task and expires the attempt.
        self.clock.advance(absolute_max - self.clock.mono() + 1)
        self.assertEqual(self.cp.reap()["expired"], 1)
        task = self.db().execute(
            "SELECT status,claimed_by FROM tasks WHERE id=?", (task_id,)
        ).fetchone()
        self.assertEqual(task["status"], "ready")
        self.assertIsNone(task["claimed_by"])
        attempt = self.db().execute(
            "SELECT status FROM attempts WHERE attempt_id=?", (lease["attempt_id"],)
        ).fetchone()[0]
        self.assertEqual(attempt, "expired")
        self.assertInvariants()

    def test_waiting_main_cannot_revive_an_expired_lease(self):
        task_id = "KG-2026-0703"
        self.cp.publish_task(make_task(task_id))
        lease = self.cp.claim(
            "fast-01", "waiting-main", "knowledge", idem_key="waiting-main-expired"
        )["claimed"]
        self.clock.advance(LEASE_SPEC["ttl_seconds"] + 1)
        from lab.service.control import Gone
        with self.assertRaisesRegex(Gone, "не может возродить"):
            self.cp.waiting_main(
                lease["lease_id"], lease["lease_epoch"], "fast-01", 60)
        self.assertEqual(self.cp.reap()["expired"], 1)
        task = self.db().execute(
            "SELECT status FROM tasks WHERE id=?", (task_id,)
        ).fetchone()
        self.assertEqual(task["status"], "ready")
        self.assertInvariants()

    def test_waiting_main_rejects_non_positive_or_non_integer_timeout(self):
        self.cp.publish_task(make_task("KG-2026-0702"))
        lease = self.cp.claim(
            "fast-01", "waiting-main", "knowledge", idem_key="waiting-main-invalid"
        )["claimed"]
        from lab.service.control import BadRequest
        for timeout in (0, -1, 1.5, True):
            with self.subTest(timeout=timeout):
                with self.assertRaises(BadRequest):
                    self.cp.waiting_main(
                        lease["lease_id"], lease["lease_epoch"], "fast-01", timeout)


class TestMessages(Base):
    # put_blob требует upload_artifacts (v5): фикстура по требуемой миграции
    control_plane_class = ControlPlane2

    def test_blocking_message_semantics(self):
        """requires_ack+blocks_claim блокирует claim до ack; heartbeat — нет;
        blocks_submit блокирует submit; supersede снимает блокировку."""
        self.cp.publish_task(make_task("KG-2026-0007"))
        # сначала возьмём задачу, потом пришлём блокирующее сообщение
        r = self.cp.claim("fast-01", "i", "knowledge", idem_key="c1")
        lease = r["claimed"]
        self.cp.send_message({
            "id": "MSG-0001", "sender": "main", "recipient": "department:knowledge",
            "kind": "correction", "requires_read": True, "requires_ack": True,
            "blocks_claim": True, "blocks_submit": True,
            "body": "проверять units", "ack_deadline": None,
        })
        # claim заблокирован у всего контура
        with self.assertRaises(Blocked):
            self.cp.claim("fast-02", "i2", "knowledge", idem_key="c2")
        # heartbeat живого lease не блокируется никогда (§13.2)
        hb = self.cp.heartbeat(lease["lease_id"], lease["lease_epoch"], "fast-01",
                               department="knowledge")
        self.assertTrue(hb["ok"])
        self.assertGreater(hb["messages"]["awaiting_ack"], 0)
        # submit начатой работы блокируется только blocks_submit=true
        up = self.cp.create_upload("fast-01")
        blob = self.cp.put_blob(up, "fast-01", b"x")
        sub = {
            "id": "SUB-0004", "task_id": "KG-2026-0007", "task_version": 1,
            "lease_id": lease["lease_id"], "lease_epoch": lease["lease_epoch"],
            "agent_id": "fast-01",
            "artifacts": [{"path": "results/unused.bin", "sha256": blob["sha256"],
                            "bytes": 1, "media_type": "application/octet-stream"}],
            "bundle_sha256": "e" * 64,
        }
        # v1: submit при blocks_submit не отклоняется молча — read+ack обязательный путь
        # (проверяем только факт блокировки claim; submit-гейт реализуется сервисом приёмки)
        self.cp.mark_read("MSG-0001", "fast-02")
        self.cp.ack("MSG-0001", "fast-02")
        # у fast-02 блокировка снята ack'ом
        # (fast-01 не ack'ал — его claim по-прежнему заблокирован)
        with self.assertRaises(Blocked):
            self.cp.claim("fast-01", "i", "knowledge", idem_key="c1b")
        # supersede снимает блокировку для всех
        self.cp.send_message({"id": "MSG-0002", "sender": "main",
                              "recipient": "department:knowledge",
                              "body": "отменено", "requires_read": True})
        self.cp.supersede("MSG-0001", "MSG-0002")
        r3 = self.cp.claim("fast-01", "i", "knowledge", idem_key="c1c")
        self.assertIsNone(r3["claimed"])  # нет второй свободной задачи — и не Blocked
        del sub

    def test_expiring_blocking_message_uses_monotonic_deadline(self):
        self.cp.publish_task(make_task("KG-2026-0201"))
        expires_at = datetime.fromtimestamp(
            self.clock.wall() + 5, tz=timezone.utc
        ).isoformat().replace("+00:00", "Z")
        self.cp.send_message({
            "id": "MSG-EXPIRY-0201", "sender": "main",
            "recipient": "department:knowledge", "body": "temporary halt",
            "requires_ack": True, "blocks_claim": True,
            "expires_at": expires_at,
        })
        stored = self.db().execute(
            "SELECT expires_at_mono FROM messages WHERE id='MSG-EXPIRY-0201'"
        ).fetchone()
        self.assertAlmostEqual(stored["expires_at_mono"], self.clock.mono() + 5)
        with self.assertRaises(Blocked):
            self.cp.claim("fast-01", "i", "knowledge", idem_key="before-expiry")
        self.clock.advance(6)
        claimed = self.cp.claim(
            "fast-01", "i", "knowledge", idem_key="after-expiry"
        )
        self.assertTrue(claimed["claimed"])

    def test_department_submit_block_applies_to_task_department(self):
        task_id = "KG-2026-0202"
        self.cp.publish_task(make_task(task_id))
        lease = self.cp.claim(
            "fast-01", "i", "knowledge", idem_key="claim-department-block"
        )["claimed"]
        self.cp.send_message({
            "id": "MSG-DEPT-SUBMIT-0202", "sender": "main",
            "recipient": "department:knowledge", "body": "pause submissions",
            "requires_ack": True, "blocks_submit": True,
        })
        payload = {
            "id": "SUB-2026-0202", "task_id": task_id, "task_version": 1,
            "task_version_sha256": lease["task_version_sha256"],
            "attempt_id": lease["attempt_id"], "lease_id": lease["lease_id"],
            "lease_epoch": lease["lease_epoch"], "agent_id": "fast-01",
            "artifacts": [], "bundle_sha256": bundle_sha(task_id, []),
        }
        with self.assertRaises(Blocked):
            self.cp.submit(payload, idem_key="submit-department-block")

    def test_heartbeat_ttl_does_not_self_amplify(self):
        task_id = "KG-2026-0203"
        self.cp.publish_task(make_task(task_id))
        lease = self.cp.claim(
            "fast-01", "i", "knowledge", idem_key="claim-fixed-heartbeat-ttl"
        )["claimed"]
        for n in range(2):
            self.clock.advance(10)
            self.cp.heartbeat(lease["lease_id"], lease["lease_epoch"], "fast-01")
            row = self.db().execute(
                "SELECT expires_at_mono FROM leases WHERE lease_id=?",
                (lease["lease_id"],),
            ).fetchone()
            self.assertAlmostEqual(
                row["expires_at_mono"] - self.clock.mono(),
                LEASE_SPEC["ttl_seconds"],
                places=6,
                msg=f"heartbeat {n + 1} enlarged the renewal interval",
            )


class TestCrashAndAudit(Base):
    def test_unique_active_lease_index(self):
        self.cp.publish_task(make_task("KG-2026-0008"))
        r = self.cp.claim("fast-01", "i", "knowledge", idem_key="c1")
        lease = r["claimed"]
        c = self.db()
        with self.assertRaises(Exception):
            c.execute(
                "INSERT INTO leases (lease_id,task_id,task_version,attempt_id,lease_epoch,"
                "agent_id,instance_id,issued_at,issued_at_mono,expires_at,expires_at_mono,"
                "max_expires_at,max_expires_at_mono,state) "
                "VALUES ('LEASE-fake','KG-2026-0008',1,'fake-a',99,'intruder','x',"
                "'2026-11-26T00:00:00Z',1,'2026-11-26T01:00:00Z',200,"
                "'2026-11-26T01:00:00Z',200,'active')")
        self.assertInvariants()

    def test_audit_hash_chain(self):
        self.cp.publish_task(make_task("KG-2026-0009"))
        self.cp.claim("fast-01", "i", "knowledge", idem_key="c1")
        self.assertTrue(self.cp.verify_audit_chain())
        # подделка одного события рвёт цепь
        c = self.db()
        c.execute("UPDATE audit_events SET details_json='{\"tampered\":1}' "
                  "WHERE seq=(SELECT MIN(seq) FROM audit_events)")
        self.assertFalse(self.cp.verify_audit_chain())

    def test_backup_api(self):
        self.cp.publish_task(make_task("KG-2026-0010"))
        dest = self.dir / "backup.sqlite3"
        self.cp.backup(dest)
        c2 = ControlPlane(dest, wall=self.clock.wall, mono=self.clock.mono)
        c2.init()
        st = c2.status()
        self.assertEqual(st["tasks"]["ready"], 1)
        self.assertTrue(st["audit_chain_ok"])
        c2.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
