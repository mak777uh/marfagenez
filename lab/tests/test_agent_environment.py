from __future__ import annotations
import hashlib, json, sqlite3, subprocess, tempfile, time, unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from lab.agent_environment import (
    EnvironmentError, compile_context, compile_main_context, render_text, _select_role_profile
)
from lab.service.control import _canon, _sha, _task_schemas, current_boot_id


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
            "GOAL.md", "NOT-CLAIMED.md", "PROTOCOL.md", "AGENTS.md", "AUTONOMY.md",
            "lab/CHARTER.md", "lab/MAIN.md", "lab/MAIN-REFERENCE.md",
            "lab/workcells/graph/ROLE.md", "lab/policy/rights.json", "lab/schemas/v1/task.schema.json",
            "lab/schemas/v1/common.schema.json", "lab/service/control.py",
            "lab/agent_environment.py", "lab/cli/main.py", "tools/agent_enter.py",
            "docs/COMMON-OBLIGATIONS.md", "docs/RESEARCH-CYCLE-AND-AGENT-MESH.md",
            "docs/MATH-CONTOUR-ROLE-001.md",
            "lab/research_cycle.py", "docs/TOOLS-REGISTRY.md",
            "docs/ATLAS.md", "docs/QUEUE.md", "lab/workcells/coder/ROLE.md",
            "tools/fixture.py", "kg/claims.jsonl", "kg/nodes.jsonl", "kg/meta.json",
        ]
        for rel in files:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n")
        (self.root / "docs/MATH-CONTOUR-ROLE-001.md").write_text(
            "# MATH-CONTOUR-ROLE-001 — North Star\n\n"
            "## 0. Текущая фаза внедрения — только обвязка\n\n"
            "Сейчас активна фаза `infrastructure_preparation`; научные действия заблокированы до решения main.\n\n"
            "## 1. Главная цель, которую агент должен видеть\n\n"
            "Строим математическую картину явления: систему законов, ограничений, "
            "зависимостей, инвариантов и границ применимости. Математика помогает "
            "объяснять и предсказывать наблюдаемое, а эксперименты проверяют соответствие "
            "этой картины миру и обнаруживают пропущенные механизмы.\n"
        )
        required = {
            "GOAL.md": [
                "1. Вопрос", "1a. Слон", "2. Что НЕ является критерием успеха",
                "3. Четыре принципа", "4. Три уровня, которые нельзя смешивать",
                "5. Правило двух формулировок", "6. Правило честного счёта",
                "7. Чего мы не утверждаем", "8. Что значит «получилось»",
                "10. Поток задач, ресурсная экономика и внутреннее время",
            ],
            "NOT-CLAIMED.md": [
                "О среде", "О математике", "О результатах про других",
                "О новизне и эмерджентности", "О коде", "О проекте", "Итог",
            ],
            "PROTOCOL.md": [
                "0. Всё в WSL", "1. Арифметика до прогона",
                "2. Контроль проходит три теста", "3. Читай числа до вывода",
                "4. Пять исходов, не два", "5. Каждое плечо пишет хэш динамики",
                "6. Каждый отчёт содержит «что это не доказывает»",
                "7. Не заполнять пробел правдоподобным числом",
                "8. Невысказанное условие — неопределённость, а не допущение",
                "9. Readout — камера, не рука", "10. Ничего наружу без явного «да»",
                "11. Проверь простое прежде сложного", "12. Что считается проверкой",
                "13. Не коммитить артефакты",
                "14. Режимы отказа, против которых построен этот файл",
            ],
            "lab/CHARTER.md": [
                "1. Назначение", "2. Роли и права", "3. Контур доверия", "4. PROTECTED-зоны",
                "5. Идентификаторы и время", "6. Жизненный цикл задачи",
                "7. Claim, lease и fencing", "8. Сообщения",
                "9. Валидация и приёмка", "10. Интеграция", "11. Аудит",
                "12. Канонические схемы", "13. Не цели", "14. Открытые параметры",
                "15. Continuous Formalization и событийная маршрутизация",
            ],
            "lab/MAIN.md": [
                "1. Рабочий цикл (порядок обязателен; пропуск шага = цикл не закрыт)",
                "2. Решения", "3. Интеграция", "4. Публикация задач",
                "5. Сообщения", "6. Субагенты", "8. Неприкосновенные правила репозитория",
            ],
            "AGENTS.md": [
                "§1 Арифметика до прогона", "§2 Контроль проходит три теста",
                "§3 Каждое плечо пишет хэш динамики", "§4 Пять исходов, не два",
                "§5 Запись результата",
                "§6 Каждый отчёт содержит «что это не доказывает»",
                "Как это проверяется", "Квитанции на правки файлов (P-202)",
                "Как запускать прогоны (не ловушка)", "Чего здесь нет",
                "Обязанность: вести реестр проблем", "Субагенты и общие обязанности",
                "Обязанность: сверять инструмент с реестром",
                "Проверка в обе стороны: прибор обязан уметь краснеть",
                "Очередь дизайнов можно менять после чтения Lean",
            ],
            "AUTONOMY.md": [
                "0. Цикл работы", "1. Что делать каждый раунд",
                "2. Когда не получается", "3. Отдаляйся иногда", "4. Формулы",
                "5. Визуализация", "6. Память ноутбука", "7. Что писать в чат",
                "8. Инструменты", "9. Что делать, если застрял",
                "10. Чего не делать", "11. Что значит «работать автономно»",
            ],
            "docs/COMMON-OBLIGATIONS.md": [
                "1. Субагенты: используй, если доступно",
                "2. Обязанность: вести реестр проблем",
                "3. Обязанность: сверять инструмент с реестром",
                "4. Обязанность: суточный аудит своей работы",
                "5. Обязанность: память машины",
                "6. Обязанность: сообщать main о проблемах и предложениях",
                "7. Поток задач, обучение и ресурсная экономика",
            ],
            "docs/RESEARCH-CYCLE-AND-AGENT-MESH.md": [
                "1. One scientific cycle across all roles",
                "2. Before, during and after",
                "3. Demand-bounded retrieval and impact",
                "4. Inter-agent messages and safe boundaries",
                "5. Daily role audits and laboratory audit",
                "6. Terminal commands and operational limits",
                "7. Rollout and retirement of legacy paths",
                "8. Поток задач и ресурсная экономика",
            ],
            "docs/TOOLS-REGISTRY.md": [
                "1. Как понять, что инструмент живой",
                "3. Политика и доки",
                "9. Как добавить инструмент",
            ],
        }
        (self.root / "GOAL.md").write_text(
            "## 1. Вопрос\nL1 L2 L3 L4; witness + formal + control.\n"
            "**Где мы на этой лестнице**\nDO_NOT_LOAD_HISTORY\n" +
            "".join(f"## {h}\nrule\n" for h in required["GOAL.md"][1:])
        )
        ignored = {
            "AGENTS.md": ["README обновляется сам раз в сутки"],
            "docs/TOOLS-REGISTRY.md": [
                "2. Проверки (checks/) — в гейте",
                "4. Автоматика (работает из watcher, без вызова руками)",
                "5. Lean и Mathlib", "6. Данные и метрики",
                "7. Мост WSL ↔ Windows",
                "8. Внешние источники — что взято и что НЕТ",
            ],
        }
        for rel, headings in required.items():
            if rel != "GOAL.md":
                all_headings = headings + ignored.get(rel, [])
                (self.root / rel).write_text(
                    "".join(f"## {h}\nrule\n" for h in all_headings)
                )
        (self.root / "lab/policy/rights.json").write_text(json.dumps({
            "roles": {
                "coder": {"agent_id": "coder", "department": "code",
                          "write_scope_roots": ["tools/"]},
                "main": {"agent_id": "main", "department": "main"},
            }
        }))
        (self.root / "lab/workcells/coder/ROLE.md").write_text(
            "# Coder\n## Назначение\ncode\n## Правила работы\nscope\n"
            "## Обязанности перед main\nreport\n## Old history\nnot loaded\n"
        )
        task_schema, common_schema = _task_schemas()
        (self.root / "lab/schemas/v1/task.schema.json").write_text(
            json.dumps(task_schema, ensure_ascii=False), encoding="utf-8"
        )
        (self.root / "lab/schemas/v1/common.schema.json").write_text(
            json.dumps(common_schema, ensure_ascii=False), encoding="utf-8"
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
        workspace_tmp = getattr(self, "worktree_tmp", None)
        if workspace_tmp is not None:
            workspace_tmp.cleanup()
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
                CREATE TABLE tasks(id, department, status, priority, current_version, lease_epoch, claimed_by, created_at);
                CREATE TABLE task_versions(task_id, version, task_version_sha256, payload_json);
                CREATE TABLE leases(lease_id, task_id, task_version, lease_epoch, agent_id,
                    state, expires_at, expires_at_mono, max_expires_at_mono, boot_id, issued_at);
                CREATE TABLE dependencies(task_id, required_task_id, required_task_version,
                    required_state, required_artifact_sha256);
                CREATE TABLE messages(
                    id, sender, recipient, kind, severity, ref, body, requires_read,
                    requires_ack, halt, blocks_claim, blocks_submit, created_at_iso,
                    superseded_by, expires_at_mono, created_at);
                CREATE TABLE message_receipts(message_id, agent_id, read_at, ack_at);
                CREATE TABLE submissions(id, status);
                CREATE TABLE proposals(id, status);
                CREATE TABLE integrations(id, status);
                CREATE TABLE audit_events(seq INTEGER PRIMARY KEY, event_hash, created_at);
            """)
            c.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)",
                      (p["id"], "code", "claimed", 50, 1, 7, "coder", "2026-12-22T00:00:00Z"))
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

    def test_main_entry_is_a_read_only_snapshot_of_existing_control_plane(self):
        with self.dbx() as c:
            c.execute(
                "INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)",
                ("EXP-READY", "experiments", "ready", 90, 1, 0, None, "2026-12-22T00:00:01Z"),
            )
            c.execute(
                "INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)",
                ("KG-REVIEW", "knowledge", "waiting_main", 80, 2, 1, "exper", "2026-12-22T00:00:02Z"),
            )
            review_payload = self.payload()
            review_payload.update({
                "id": "KG-REVIEW", "department": "knowledge", "version": 2,
                "title": "Review a knowledge task", "write_scope": ["kg/"],
                "spec": {
                    "mode": "verify_value",
                    "statement": "Check the measured quantity.",
                    "required_evidence": ["source"],
                },
                "task_version_sha256": "0" * 64,
            })
            unsigned = dict(review_payload)
            unsigned.pop("task_version_sha256")
            review_payload["task_version_sha256"] = _sha(_canon(unsigned))
            c.execute(
                "INSERT INTO task_versions VALUES(?,?,?,?)",
                ("KG-REVIEW", 2, review_payload["task_version_sha256"], json.dumps(review_payload)),
            )
            c.execute(
                "INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("MSG-1", "exper", "main", "question", "high", "KG-REVIEW",
                 "Needs a decision.", 1, 1, 0, 0, 0,
                 "2026-12-22T00:00:00Z", None, time.monotonic() + 300, 1000.0),
            )
            c.execute(
                "INSERT INTO proposals VALUES(?,?)", ("PROP-1", "submitted")
            )
            c.execute(
                "INSERT INTO integrations VALUES(?,?)", ("INT-1", "started")
            )
        with self.dbx() as c:
            c.execute("UPDATE leases SET boot_id=? WHERE lease_id='L1'", ("test-boot",))
            c.execute(
                "INSERT INTO leases VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                ("L2", "EXP-READY", 1, 1, "exper", "active",
                 "2099-12-22T00:05:00Z", time.monotonic() + 300,
                 time.monotonic() + 600, "old-boot", "2026-12-22T00:00:01Z"),
            )
        before = hashlib.sha256(self.db.read_bytes()).hexdigest()
        with patch("lab.agent_environment.current_boot_id", return_value="test-boot"):
            x = compile_main_context(self.root, self.db)
        after = hashlib.sha256(self.db.read_bytes()).hexdigest()
        self.assertEqual(before, after)
        self.assertEqual(x["mode"], "coordinator")
        self.assertEqual(x["state"], "READY")
        self.assertEqual(x["control_plane"]["queue_by_department_and_status"]["experiments:ready"], 1)
        self.assertEqual(x["control_plane"]["tasks_requiring_main"][0]["id"], "KG-REVIEW")
        self.assertEqual(x["control_plane"]["tasks_requiring_main"][0]["title"], "Review a knowledge task")
        self.assertEqual(x["control_plane"]["tasks_requiring_main"][0]["spec_mode"], "verify_value")
        self.assertEqual(
            x["control_plane"]["tasks_requiring_main"][0]["task_summary"],
            "Check the measured quantity.",
        )
        self.assertEqual(x["control_plane"]["tasks_requiring_main"][0]["task_version_integrity"], "verified")
        self.assertEqual(x["control_plane"]["actionable_messages"][0]["id"], "MSG-1")
        self.assertEqual(x["control_plane"]["pending_counts"]["proposals"], 1)
        self.assertEqual(x["control_plane"]["pending_counts"]["integrations"], 1)
        self.assertEqual(x["control_plane"]["lease_health_counts"]["fresh_on_current_boot"], 1)
        self.assertEqual(x["control_plane"]["lease_health_counts"]["stale_other_boot"], 1)
        self.assertFalse(x["authorization"]["granted_by_context_compiler"])
        self.assertEqual(x["research_cycle"]["department"], "main")
        self.assertEqual(x["agent_inbox"]["status"], "UNAVAILABLE")
        self.assertEqual(
            set(x["agent_inbox"]["departments"]),
            {"research", "experiments", "formulas", "knowledge", "code"},
        )
        self.assertTrue(all(item["due"] for item in x["role_audits"]))
        self.assertEqual(x["agent"]["workcell"]["role_file"], "lab/MAIN.md")

    def test_coordinator_does_not_trust_a_matching_but_stale_task_hash_field(self):
        with self.dbx() as c:
            raw = c.execute(
                "SELECT payload_json FROM task_versions WHERE task_id=?",
                ("CODE-2026-9999",),
            ).fetchone()[0]
            payload = json.loads(raw)
            payload["spec"]["statement"] = "Payload changed without rehash."
            c.execute(
                "UPDATE task_versions SET payload_json=? WHERE task_id=?",
                (json.dumps(payload), "CODE-2026-9999"),
            )
        x = compile_main_context(self.root, self.db)
        worker = x["control_plane"]["claimed_worker_tasks"][0]
        self.assertEqual(worker["task_version_integrity"], "hash_digest_mismatch")
        self.assertEqual(worker["task_version_sha256"], self.payload()["task_version_sha256"])

    def test_graph_steward_is_a_task_profile_not_a_new_agent(self):
        path, kind = _select_role_profile(
            "lit", "knowledge", {"mode": "verify_value"}
        )
        self.assertEqual(path, "lab/workcells/graph/ROLE.md")
        self.assertEqual(kind, "specialist_profile")
        path, kind = _select_role_profile(
            "lit", "knowledge", {"mode": "expand_source"}
        )
        self.assertEqual(path, "lab/workcells/knowledge/ROLE.md")
        self.assertEqual(kind, "workcell")
        path, kind = _select_role_profile(
            "main", "code", {"mode": "fix"}
        )
        self.assertEqual(path, "lab/MAIN.md")
        self.assertEqual(kind, "coordinator")

    def test_existing_lab_cli_has_a_read_only_enter_command(self):
        from lab.cli.main import build_parser
        args = build_parser().parse_args([
            "enter", "--task", "CODE-2026-9999", "--agent", "coder",
            "--workspace-root", "../old-task-worktree", "--format", "text"
        ])
        self.assertEqual(args.cmd, "enter")
        self.assertEqual(args.task, "CODE-2026-9999")
        self.assertEqual(args.agent, "coder")
        self.assertEqual(args.workspace_root, Path("../old-task-worktree"))
        self.assertEqual(args.format, "text")
        main_args = build_parser().parse_args(["enter", "--agent", "main"])
        self.assertEqual(main_args.cmd, "enter")
        self.assertIsNone(main_args.task)
        main_args = build_parser().parse_args(["enter", "--agent", "main"])
        self.assertEqual(main_args.cmd, "enter")
        self.assertIsNone(main_args.task)

    def test_rejects_workspace_from_an_unrelated_git_repository(self):
        with tempfile.TemporaryDirectory() as other_dir:
            other = Path(other_dir)
            subprocess.run(["git", "-C", str(other), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(other), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(other), "config", "user.email", "t@invalid"], check=True)
            (other / "README.md").write_text("unrelated\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(other), "add", "."], check=True)
            subprocess.run(["git", "-C", str(other), "commit", "-qm", "unrelated"], check=True)
            with self.assertRaisesRegex(EnvironmentError, "must be a Git worktree of the current environment repository"):
                compile_context(
                    self.root, self.db, "CODE-2026-9999", "coder",
                    workspace_root=other,
                )

    def test_current_environment_enters_older_task_worktree_without_bootstrap_cli(self):
        self.worktree_tmp = tempfile.TemporaryDirectory()
        old_workspace = Path(self.worktree_tmp.name) / "legacy-task-worktree"
        self.git("worktree", "add", "--detach", str(old_workspace), self.head)
        removed = [
            "lab/agent_environment.py",
            "lab/cli/main.py",
            "tools/agent_enter.py",
        ]
        subprocess.run(
            ["git", "-C", str(old_workspace), "rm", "-q", "--", *removed],
            check=True,
        )
        subprocess.run(
            [
                "git", "-C", str(old_workspace),
                "-c", "user.name=Test", "-c", "user.email=t@invalid",
                "commit", "-qm", "legacy task base without the current entry runtime",
            ],
            check=True,
        )
        old_base = subprocess.run(
            ["git", "-C", str(old_workspace), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        self.mutate(lambda p: p.update(base_commit=old_base))

        role = self.root / "lab/workcells/coder/ROLE.md"
        role.write_text(
            role.read_text(encoding="utf-8") + "\nCURRENT ENVIRONMENT PROFILE\n",
            encoding="utf-8",
        )
        # Simulate a later schema tightening in the current environment.
        # The already-published task must still validate against its task-base schema.
        current_schema_path = self.root / "lab/schemas/v1/task.schema.json"
        current_schema = json.loads(current_schema_path.read_text(encoding="utf-8"))
        current_schema["properties"]["title"]["const"] = "new-schema-only-title"
        current_schema_path.write_text(
            json.dumps(current_schema, ensure_ascii=False), encoding="utf-8"
        )
        self.git("add", "lab/workcells/coder/ROLE.md", "lab/schemas/v1/task.schema.json")
        subprocess.run(
            [
                "git", "-C", str(self.root),
                "-c", "user.name=Test", "-c", "user.email=t@invalid",
                "commit", "-qm", "update current environment role",
            ],
            check=True,
        )
        environment_head = self.git("rev-parse", "HEAD")
        self.assertNotEqual(environment_head, old_base)
        for rel in removed:
            self.assertFalse((old_workspace / rel).exists())

        x = compile_context(
            self.root, self.db, "CODE-2026-9999", "coder",
            workspace_root=old_workspace,
        )
        self.assertEqual(x["environment"]["git_head"], environment_head)
        self.assertEqual(x["workspace"]["git_head"], old_base)
        self.assertEqual(x["workspace"]["required_base_commit"], old_base)
        self.assertIn(
            "CURRENT ENVIRONMENT PROFILE",
            x["agent"]["workcell"]["operational_context"],
        )
        pins = {item["path"]: item for item in x["sources"]}
        self.assertEqual(pins["lab/agent_environment.py"]["source_scope"], "environment")
        self.assertEqual(pins["kg/nodes.jsonl"]["source_scope"], "task_workspace")
        self.assertEqual(pins["kg/nodes.jsonl"]["source_revision"], old_base)
        self.assertEqual(pins["lab/schemas/v1/task.schema.json"]["source_scope"], "task_workspace")
        self.assertEqual(pins["lab/schemas/v1/task.schema.json"]["source_revision"], old_base)
        old_task_schema = json.loads(
            (old_workspace / "lab/schemas/v1/task.schema.json").read_text(encoding="utf-8")
        )
        self.assertNotIn("const", old_task_schema["properties"]["title"])
        self.assertFalse((old_workspace / "lab/agent_environment.py").exists())

    def test_ready_context_is_pinned_and_read_only(self):
        before = hashlib.sha256(self.db.read_bytes()).hexdigest()
        x = self.run_context()
        self.assertEqual(before, hashlib.sha256(self.db.read_bytes()).hexdigest())
        self.assertEqual(x["schema"], "agent-context/v1")
        self.assertEqual(x["state"], "READY")
        self.assertEqual(x["workspace"]["git_head"], self.head)
        self.assertFalse(x["authorization"]["granted_by_context_compiler"])
        self.assertIn("tools/fixture.py", {s["path"] for s in x["sources"]})
        self.assertIn("tools/fixture.py", x["task"]["expected_output_paths"])
        self.assertIn("Old history", x["agent"]["workcell"]["operational_context"])
        self.assertIn("L4", json.dumps(x["operating_frame"], ensure_ascii=False))
        self.assertEqual(x["research_cycle"]["department"], "code")
        self.assertEqual(
            {surface["id"] for surface in x["research_cycle"]["surfaces"]},
            {"literature", "formal", "empirical"},
        )
        self.assertEqual(x["agent_inbox"]["status"], "UNAVAILABLE")
        self.assertEqual(x["agent_inbox"]["departments"], ["code"])
        self.assertEqual(x["role_audit"]["status"], "UNKNOWN")
        self.assertIn(
            "docs/RESEARCH-CYCLE-AND-AGENT-MESH.md",
            {doc["path"] for doc in x["operating_frame"]["documents"]},
        )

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

    def test_accepts_schema_permitted_short_git_commit_reference(self):
        self.mutate(lambda p: p.update(base_commit=self.head[:8]))
        x = self.run_context()
        self.assertEqual(x["workspace"]["git_head"], self.head)
        self.assertEqual(x["workspace"]["required_base_commit"], self.head)
        self.assertEqual(x["task"]["base_commit"], self.head)
        self.assertEqual(x["workspace"]["task_base_commit_reference"], self.head[:8])

    def test_main_principal_receives_main_profile_not_worker_role(self):
        with self.dbx() as c:
            c.execute("UPDATE tasks SET claimed_by='main'")
            c.execute("UPDATE leases SET agent_id='main'")
        x = compile_context(self.root, self.db, "CODE-2026-9999", "main")
        self.assertEqual(x["agent"]["workcell"]["kind"], "coordinator")
        self.assertEqual(x["agent"]["workcell"]["role_file"], "lab/MAIN.md")
        self.assertIn("Рабочий цикл", x["agent"]["workcell"]["operational_context"])
        self.assertFalse(x["authorization"]["granted_by_context_compiler"])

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

    def test_rejects_out_of_scope_dirty_base_and_unsafe_paths(self):
        (self.root / "outside.txt").write_text("changed\n")
        with self.assertRaisesRegex(EnvironmentError, "outside task.write_scope"):
            self.run_context()
        (self.root / "outside.txt").unlink()
        self.mutate(lambda p: p.update(base_commit="b" * 40))
        with self.assertRaisesRegex(EnvironmentError, "task base_commit does not resolve to a local Git commit"):
            self.run_context()
        self.mutate(lambda p: p.update(base_commit=self.head))
        self.mutate(lambda p: p["spec"].update(target_file="../outside.py"))
        with self.assertRaisesRegex(EnvironmentError, "unsafe output path in task"):
            self.run_context()

    def test_reenter_after_in_scope_edit_and_keep_original_output_pin(self):
        first = self.run_context()
        (self.root / "tools/fixture.py").write_text("modified output\n")
        current = self.run_context()
        self.assertTrue(current["workspace"]["dirty"])
        self.assertEqual(
            current["workspace"]["dirty_paths"],
            [{"path": "tools/fixture.py", "status": " M"}],
        )
        pin = next(x for x in current["sources"] if x["path"] == "tools/fixture.py")
        self.assertEqual(pin["sha256"], hashlib.sha256(b"fixture\n").hexdigest())
        self.assertNotEqual(pin["working_tree_sha256"], pin["sha256"])
        self.assertEqual(pin["working_tree_state"], "modified")
        self.assertNotEqual(current["context_sha256"], first["context_sha256"])

    def test_pinned_policy_source_change_blocks_reentry(self):
        (self.root / "GOAL.md").write_text(
            (self.root / "GOAL.md").read_text(encoding="utf-8") + "\nchanged\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(EnvironmentError, "current environment source changed in its checkout|pinned context source changed in worktree"):
            self.run_context()

    def test_rejects_expected_output_outside_write_scope(self):
        self.mutate(lambda p: p["spec"].update(target_file="docs/should-not-write.md"))
        with self.assertRaisesRegex(EnvironmentError, "expected output path is outside task.write_scope"):
            self.run_context()

    def test_new_output_target_does_not_need_to_exist(self):
        self.mutate(lambda p: p["spec"].update(target_file="tools/new_tool.py"))
        x = self.run_context()
        self.assertIn("tools/new_tool.py", x["task"]["expected_output_paths"])
        self.assertNotIn(
            "tools/new_tool.py",
            {source["path"] for source in x["sources"]},
        )
        self.assertFalse((self.root / "tools/new_tool.py").exists())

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

    def test_experiment_dataset_and_source_refs_route_through_existing_kg(self):
        self.write_kg([
            {"id": "EXP-777", "kind": "experiment", "text": "experiment run 777",
             "epistemic": "empirical", "provenance": "verified_agent",
             "relations": [], "evidence": []},
        ])
        self.repin()
        self.mutate(lambda p: p["spec"].update(
            experiment_ids=["EXP-777"], dataset_ids=["DATASET-777"],
            source_refs=["doi:10.0000/example"],
        ))
        x = self.run_context()
        self.assertIn("EXP-777", x["knowledge_graph"]["resolved_refs"])
        self.assertIn("DATASET-777", x["knowledge_graph"]["unresolved_refs"])
        self.assertIn("doi:10.0000/example", x["knowledge_graph"]["unresolved_refs"])
        self.assertIn(
            "EXP-777",
            {node["id"] for node in x["knowledge_graph"]["nodes"]},
        )

    def test_task_source_identifiers_are_routed_to_literature_resolver(self):
        self.mutate(lambda p: p["spec"].update(sources=[
            {"doi": "10.0000/task-source", "locator": "Table 3", "url": "https://example.invalid/paper"},
        ]))
        x = self.run_context()
        requested = set(x["knowledge_graph"]["requested_refs"])
        self.assertIn("doi:10.0000/task-source", requested)
        self.assertIn("locator:Table 3", requested)
        self.assertIn("url:https://example.invalid/paper", requested)
        self.assertEqual(x["knowledge_graph"]["literature"]["status"], "UNAVAILABLE")
        self.assertTrue(x["knowledge_graph"]["literature"]["missing_paths"])

    def test_kg_refs_are_resolved_and_fail_closed(self):
        self.write_kg([
            {"id": "C-778", "kind": "claim", "text": "claim 778",
             "epistemic": "hypothesis", "provenance": "verified_agent",
             "relations": [], "evidence": []},
        ])
        self.repin()
        self.mutate(lambda p: p["spec"].update(kg_refs=["C-778"]))
        x = self.run_context()
        self.assertIn("C-778", x["knowledge_graph"]["resolved_refs"])
        self.mutate(lambda p: p["spec"].update(kg_refs=["C-999"]))
        with self.assertRaisesRegex(EnvironmentError, "explicit KG node IDs do not resolve"):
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
            handle.write("\n## 8a. Newly added canonical requirement\nNew rule.\n")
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


    def test_worker_context_renders_mathematical_north_star_content(self):
        x = self.run_context()
        self.assertEqual(
            x["north_star"]["source"], "docs/MATH-CONTOUR-ROLE-001.md"
        )
        self.assertIn(
            "## 1. Главная цель, которую агент должен видеть",
            x["north_star"]["content"],
        )
        source = next(
            item for item in x["sources"]
            if item["path"] == "docs/MATH-CONTOUR-ROLE-001.md"
        )
        self.assertEqual(source["sha256"], x["north_star"]["sha256"])
        terminal = render_text(x)
        self.assertIn("=== NORTH STAR — CURRENT SHARED SCIENTIFIC GOAL ===", terminal)
        self.assertIn("## 0. Текущая фаза внедрения — только обвязка", terminal)
        self.assertIn("## 1. Главная цель, которую агент должен видеть", terminal)
        self.assertIn("Строим математическую картину явления:", terminal)
        self.assertEqual(x["north_star"]["phase"], "infrastructure_preparation")
        self.assertNotIn("\\n", terminal)
        self.assertIn("=== ROLE CONTRACT — lab/workcells/coder/ROLE.md ===", terminal)
        self.assertIn("## Правила работы", terminal)
        self.assertIn("=== CANONICAL GOAL.md — CURRENT PINNED PROJECTION ===", terminal)
        self.assertIn("## 1. Вопрос", terminal)

    def test_opt_in_cycle_profile_is_visible_with_exact_identity_pins(self):
        self.mutate(lambda p: p.update(
            validators=[{"profile": "code-cycle-v1", "version": "1.0.0"}],
            write_scope=["tools/", "research-cycle/receipt.json"],
        ))
        x = self.run_context()
        self.assertTrue(x["research_cycle"]["receipt_contract"]["required_for_submission"])
        terminal = render_text(x)
        self.assertIn("RESEARCH-RECEIPT-REQUIRED", terminal)
        self.assertIn("code-cycle-v1@1.0.0", terminal)
        self.assertIn("task_version_sha256=" + x["task"]["version_sha256"], terminal)
        self.assertIn("agent_id=coder", terminal)
        self.assertIn("artifact and SHA-256", terminal)
        self.assertIn("cannot establish or promote scientific validity/status", terminal)

    def test_opt_in_cycle_profile_is_refused_when_mixed_with_another_validator(self):
        self.mutate(lambda p: p.update(
            validators=[
                {"profile": "code-cycle-v1", "version": "1.0.0"},
                {"profile": "code-v1", "version": "1.0.0"},
            ],
            write_scope=["tools/", "research-cycle/receipt.json"],
        ))
        with self.assertRaisesRegex(EnvironmentError, "sole pinned task validator"):
            self.run_context()

    def test_opt_in_cycle_profile_is_refused_when_receipt_path_is_not_authorized(self):
        self.mutate(lambda p: p.update(
            validators=[{"profile": "code-cycle-v1", "version": "1.0.0"}],
        ))
        with self.assertRaisesRegex(EnvironmentError, "exact write_scope entry"):
            self.run_context()

    def test_main_context_renders_the_same_mathematical_north_star(self):
        x = compile_main_context(self.root, self.db)
        self.assertEqual(
            x["north_star"]["source"], "docs/MATH-CONTOUR-ROLE-001.md"
        )
        self.assertIn("математическую картину", x["north_star"]["content"])
        self.assertTrue(x["north_star"]["sha256"])
        terminal = render_text(x)
        self.assertIn("=== NORTH STAR — CURRENT SHARED SCIENTIFIC GOAL ===", terminal)
        self.assertIn("## 1. Главная цель, которую агент должен видеть", terminal)
        self.assertEqual(x["north_star"]["phase"], "infrastructure_preparation")
        self.assertNotIn("\\n", terminal)
        self.assertIn("=== ROLE CONTRACT — lab/MAIN.md ===", terminal)
        self.assertIn("=== CANONICAL GOAL.md — CURRENT PINNED PROJECTION ===", terminal)
        self.assertIn("## 1. Вопрос", terminal)


if __name__ == "__main__":
    unittest.main()
