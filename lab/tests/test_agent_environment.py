from __future__ import annotations
import hashlib, json, sqlite3, subprocess, tempfile, time, unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from lab.agent_environment import EnvironmentError, compile_context
from lab.service.control import _canon, _sha, current_boot_id


class AgentEnvironmentTests(unittest.TestCase):
    @contextmanager
    def dbx(self):
        c = sqlite3.connect(self.db)
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args], check=True,
            capture_output=True, text=True
        ).stdout.strip()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".git").mkdir()
        files = [
            "GOAL.md", "NOT-CLAIMED.md", "PROTOCOL.md", "lab/CHARTER.md",
            "lab/MAIN.md", "lab/policy/rights.json", "lab/schemas/v1/task.schema.json",
            "lab/schemas/v1/common.schema.json", "lab/service/control.py",
            "docs/ATLAS.md", "docs/QUEUE.md", "lab/workcells/coder/ROLE.md",
            "tools/fixture.py", "kg/claims.jsonl", "kg/nodes.jsonl", "kg/meta.json",
        ]
        for rel in files:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n")
        required = {
            "GOAL.md": [
                "1. Вопрос", "2. Что НЕ является критерием успеха", "3. Четыре принципа",
                "4. Три уровня, которые нельзя смешивать", "7. Чего мы не утверждаем",
                "8. Что значит «получилось»",
            ],
            "NOT-CLAIMED.md": [
                "О среде", "О математике", "О результатах про других",
                "О новизне и эмерджентности", "О коде", "Итог",
            ],
            "PROTOCOL.md": [
                "1. Арифметика до прогона", "2. Контроль проходит три теста",
                "3. Читай числа до вывода", "4. Пять исходов, не два",
                "5. Каждое плечо пишет хэш динамики",
                "6. Каждый отчёт содержит «что это не доказывает»",
                "7. Не заполнять пробел правдоподобным числом",
                "8. Невысказанное условие — неопределённость, а не допущение",
                "9. Readout — камера, не рука", "10. Ничего наружу без явного «да»",
            ],
            "lab/CHARTER.md": [
                "1. Назначение", "2. Роли и права", "3. Контур доверия", "4. PROTECTED-зоны",
                "6. Жизненный цикл задачи", "7. Claim, lease и fencing",
                "9. Валидация и приёмка", "10. Интеграция", "11. Аудит",
                "15. Continuous Formalization и событийная маршрутизация",
            ],
            "lab/MAIN.md": [
                "2. Решения", "3. Интеграция", "4. Публикация задач",
                "5. Сообщения", "6. Субагенты", "8. Неприкосновенные правила репозитория",
            ],
        }
        (self.root / "GOAL.md").write_text(
            "## 1. Вопрос\nL1 L2 L3 L4; witness + formal + control.\n"
            "**Где мы на этой лестнице**\nDO_NOT_LOAD_HISTORY\n" +
            "".join(f"## {h}\nrule\n" for h in required["GOAL.md"][1:])
        )
        for rel, headings in required.items():
            if rel != "GOAL.md":
                (self.root / rel).write_text(
                    "".join(f"## {h}\nrule\n" for h in headings)
                )
        (self.root / "lab/policy/rights.json").write_text(json.dumps({
            "roles": {"coder": {"agent_id": "coder", "department": "code",
                                "write_scope_roots": ["tools/"]}}
        }))
        (self.root / "lab/workcells/coder/ROLE.md").write_text(
            "# Coder\n## Назначение\ncode\n## Правила работы\nscope\n"
            "## Обязанности перед main\nreport\n## Old history\nnot loaded\n"
        )
        self.write_kg([])
        (self.root / ".gitignore").write_text("lab/state/\n")
        subprocess.run(["git", "-C", str(self.root), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.name", "Test"], check=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.email", "t@invalid"], check=True)
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-qm", "fixture"], check=True)
        self.head = self.git("rev-parse", "HEAD")
        self.db = self.root / "lab/state/control.db"
        self.db.parent.mkdir(parents=True)
        self.make_db()

    def tearDown(self):
        self.tmp.cleanup()

    def write_kg(self, nodes):
        (self.root / "kg/nodes.jsonl").write_text(
            "".join(json.dumps(n) + "\n" for n in nodes)
        )
        stamp = hashlib.sha256(
            json.dumps(nodes, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()[:16]
        (self.root / "kg/meta.json").write_text(
            json.dumps({"hashes": {"graph": stamp}})
        )

    def payload(self):
        p = {
            "schema": "task/v1", "id": "CODE-2026-9999", "department": "code",
            "version": 1, "title": "context test", "created_by": "main",
            "published_by": "main", "published_at": "2026-12-22T00:00:00Z",
            "base_commit": self.head, "write_scope": ["tools/"],
            "spec": {"mode": "fix", "statement": "Compile context.",
                     "acceptance_criteria": "Pinned/read-only.",
                     "target_file": "tools/fixture.py"},
            "validators": [{"profile": "code-v1", "version": "1.0.0"}],
            "dependencies": [],
            "budget": {"cpu_seconds": 60, "ram_bytes": 1048576,
                       "disk_bytes": 1048576, "network_allowlist": []},
            "network_profile": "none",
            "lease": {"ttl_seconds": 300, "heartbeat_seconds": 30,
                      "max_attempts": 1, "max_lease_seconds": 600},
            "created_at": "2026-12-22T00:00:00Z",
            "task_version_sha256": "0" * 64,
        }
        unsigned = dict(p)
        unsigned.pop("task_version_sha256")
        p["task_version_sha256"] = _sha(_canon(unsigned))
        return p

    def make_db(self):
        p = self.payload()
        with self.dbx() as c:
            c.executescript("""
                CREATE TABLE tasks(id, department, status, current_version, lease_epoch, claimed_by);
                CREATE TABLE task_versions(task_id, version, task_version_sha256, payload_json);
                CREATE TABLE leases(lease_id, task_id, task_version, lease_epoch, agent_id,
                    state, expires_at, expires_at_mono, max_expires_at_mono, boot_id, issued_at);
                CREATE TABLE dependencies(task_id, required_task_id, required_task_version,
                    required_state, required_artifact_sha256);
            """)
            c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?)",
                      (p["id"], "code", "claimed", 1, 7, "coder"))
            c.execute("INSERT INTO task_versions VALUES(?,?,?,?)",
                      (p["id"], 1, p["task_version_sha256"], json.dumps(p)))
            c.execute("INSERT INTO leases VALUES(?,?,?,?,?,?,?,?,?,?,?)", (
                "L1", p["id"], 1, 7, "coder", "active", "2099-12-22T00:05:00Z",
                time.monotonic() + 300, time.monotonic() + 600,
                current_boot_id(), "2026-12-22T00:00:00Z",
            ))

    def mutate(self, fn):
        with self.dbx() as c:
            raw = c.execute(
                "SELECT payload_json FROM task_versions WHERE task_id=?",
                ("CODE-2026-9999",),
            ).fetchone()[0]
            p = json.loads(raw)
            fn(p)
            unsigned = dict(p)
            unsigned.pop("task_version_sha256")
            p["task_version_sha256"] = _sha(_canon(unsigned))
            c.execute(
                "UPDATE task_versions SET task_version_sha256=?, payload_json=?",
                (p["task_version_sha256"], json.dumps(p)),
            )

    def repin(self):
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)
        if subprocess.run(
            ["git", "-C", str(self.root), "diff", "--cached", "--quiet"]
        ).returncode:
            subprocess.run(
                ["git", "-C", str(self.root), "commit", "-qm", "fixture change"],
                check=True,
            )
        self.head = self.git("rev-parse", "HEAD")
        self.mutate(lambda p: p.update(base_commit=self.head))

    def run_context(self):
        return compile_context(self.root, self.db, "CODE-2026-9999", "coder")

    def test_ready_context_is_pinned_and_read_only(self):
        before = hashlib.sha256(self.db.read_bytes()).hexdigest()
        x = self.run_context()
        self.assertEqual(before, hashlib.sha256(self.db.read_bytes()).hexdigest())
        self.assertEqual(x["schema"], "agent-context/v1")
        self.assertEqual(x["state"], "READY")
        self.assertEqual(x["workspace"]["git_head"], self.head)
        self.assertFalse(x["authorization"]["granted_by_context_compiler"])
        self.assertIn("tools/fixture.py", {s["path"] for s in x["sources"]})
        self.assertNotIn("Old history", x["agent"]["workcell"]["operational_context"])
        self.assertIn("L4", json.dumps(x["operating_frame"], ensure_ascii=False))

    def test_rejects_task_identity_hash_and_lease_failures(self):
        with self.dbx() as c:
            c.execute("UPDATE tasks SET claimed_by='other'")
        with self.assertRaisesRegex(EnvironmentError, "not currently claimed"):
            self.run_context()
        with self.dbx() as c:
            c.execute("UPDATE tasks SET claimed_by='coder'")
            c.execute("UPDATE leases SET lease_epoch=6")
        with self.assertRaisesRegex(EnvironmentError, "lease epoch"):
            self.run_context()
        with self.dbx() as c:
            c.execute("UPDATE leases SET lease_epoch=7, expires_at_mono=0")
        with self.assertRaisesRegex(EnvironmentError, "expired on the current monotonic clock"):
            self.run_context()
        with self.dbx() as c:
            c.execute("UPDATE leases SET expires_at_mono=?, boot_id='old'",
                      (time.monotonic() + 300,))
        with self.assertRaisesRegex(EnvironmentError, "different kernel boot"):
            self.run_context()
        with self.assertRaisesRegex(EnvironmentError, "cannot verify active lease boot identity"):
            with patch("lab.agent_environment.current_boot_id", return_value="unknown"):
                self.run_context()
        with self.dbx() as c:
            c.execute("UPDATE leases SET boot_id=?", (current_boot_id(),))
            c.execute("UPDATE task_versions SET task_version_sha256=?", ("f" * 64,))
        with self.assertRaisesRegex(EnvironmentError, "hash field does not match"):
            self.run_context()

    def test_rejects_multiple_active_leases_and_missing_boot_pin(self):
        with self.dbx() as c:
            c.execute(
                "INSERT INTO leases VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                ("L2", "CODE-2026-9999", 1, 7, "other", "active",
                 "2099-12-22T00:05:00Z", time.monotonic() + 300,
                 time.monotonic() + 600, current_boot_id(), "2026-12-22T00:00:01Z"),
            )
        with self.assertRaisesRegex(EnvironmentError, "exactly one active lease"):
            self.run_context()
        with self.dbx() as c:
            c.execute("DELETE FROM leases WHERE lease_id='L2'")
            c.execute("UPDATE leases SET boot_id=NULL")
        with self.assertRaisesRegex(EnvironmentError, "has no boot_id"):
            self.run_context()

    def test_rejects_multiple_active_leases_and_missing_boot_pin(self):
        with self.dbx() as c:
            c.execute(
                "INSERT INTO leases VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                ("L2", "CODE-2026-9999", 1, 7, "other", "active",
                 "2099-12-22T00:05:00Z", time.monotonic() + 300,
                 time.monotonic() + 600, current_boot_id(), "2026-12-22T00:00:01Z"),
            )
        with self.assertRaisesRegex(EnvironmentError, "exactly one active lease"):
            self.run_context()
        with self.dbx() as c:
            c.execute("DELETE FROM leases WHERE lease_id='L2'")
            c.execute("UPDATE leases SET boot_id=NULL")
        with self.assertRaisesRegex(EnvironmentError, "has no boot_id"):
            self.run_context()

    def test_rejects_dirty_base_and_unsafe_paths(self):
        (self.root / "tools/fixture.py").write_text("changed\n")
        with self.assertRaisesRegex(EnvironmentError, "worktree is dirty"):
            self.run_context()
        (self.root / "tools/fixture.py").write_text("fixture\n")
        self.mutate(lambda p: p.update(base_commit="b" * 40))
        with self.assertRaisesRegex(EnvironmentError, "checkout HEAD differs"):
            self.run_context()
        self.mutate(lambda p: p.update(base_commit=self.head))
        self.mutate(lambda p: p["spec"].update(target_file="../outside.py"))
        with self.assertRaisesRegex(EnvironmentError, "unsafe repository path"):
            self.run_context()

    def test_kg_exact_reference_neighbourhood_and_stale_fail_closed(self):
        self.write_kg([
            {"id": "C-777", "kind": "claim", "text": "claim", "epistemic": "hypothesis",
             "provenance": "verified_agent", "relations": [{"target": "F-777"}], "evidence": []},
            {"id": "F-777", "kind": "formula", "text": "formula", "epistemic": "hypothesis",
             "provenance": "verified_agent", "relations": [], "evidence": []},
        ])
        self.repin()
        self.mutate(lambda p: p["spec"].update(kg_nodes=["C-777"]))
        x = self.run_context()
        self.assertEqual({n["id"] for n in x["knowledge_graph"]["nodes"]}, {"C-777", "F-777"})
        self.mutate(lambda p: p["spec"].update(kg_nodes=["C-999"]))
        with self.assertRaisesRegex(EnvironmentError, "explicit KG node IDs do not resolve"):
            self.run_context()
        self.mutate(lambda p: p["spec"].update(kg_nodes=["C-777"]))
        (self.root / "kg/meta.json").write_text('{"hashes":{"graph":"0000000000000000"}}')
        self.repin()
        with self.assertRaisesRegex(EnvironmentError, "node index is stale or unstamped"):
            self.run_context()

    def test_never_truncates_explicit_kg_references(self):
        nodes = [
            {"id": f"C-{i:03d}", "kind": "claim", "text": f"claim {i}",
             "epistemic": "hypothesis", "provenance": "verified_agent",
             "relations": [], "evidence": []}
            for i in range(25)
        ]
        self.write_kg(nodes)
        self.repin()
        self.mutate(lambda p: p["spec"].update(kg_nodes=[n["id"] for n in nodes]))
        with self.assertRaisesRegex(EnvironmentError, "explicitly references 25 KG nodes"):
            self.run_context()

    def test_rejects_unclassified_new_canonical_rule_section(self):
        with (self.root / "GOAL.md").open("a", encoding="utf-8") as handle:
            handle.write("\\n## 8a. Newly added canonical requirement\\nNew rule.\\n")
        self.repin()
        with self.assertRaisesRegex(EnvironmentError, "unclassified operating-frame sections"):
            self.run_context()

    def test_rejects_dependency_drift_and_missing_canonical_rule(self):
        with self.dbx() as c:
            c.execute(
                "INSERT INTO dependencies VALUES(?,?,?,?,?)",
                ("CODE-2026-9999", "EXP-1", 1, "accepted", "a" * 64),
            )
        with self.assertRaisesRegex(EnvironmentError, "dependencies differ"):
            self.run_context()
        with self.dbx() as c:
            c.execute("DELETE FROM dependencies")
        (self.root / "GOAL.md").write_text("## 1. Вопрос\nL1-L4\n")
        self.repin()
        with self.assertRaisesRegex(EnvironmentError, "required operating-frame sections missing"):
            self.run_context()


if __name__ == "__main__":
    unittest.main()
