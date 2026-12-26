# WORKBENCH v0 — реализованный контракт (P0 prototype)

**Статус:** начальная реализация 2026-12-24; не полный Workbench. Проект: `src/Marfagenez.Workbench`; тесты: `tests/Marfagenez.Workbench.Tests`.

## 1. Назначение

Тонкий локальный слой долговременного состояния для агентов. Не заменяет harness, не содержит собственного agent loop. На первом срезе реализованы:

- Audit Ledger: ingest сырого аудита, разбиение на блоки, решения с закрытым enum, программная проверка покрытия, закрытие аудита;
- Goal Queue: Goals с deps, приоритетом, статусом; `next` учитывает зависимости;
- Decision Log;
- Project Goal: главная цель проекта (L1–L4 + практическая полезность), доступная всем ролям;
- `bootstrap`: роль получает project goal и открытую очередь; `can_edit_goals` только у Main.

## 2. Хранилище

По умолчанию: `C:\MarfagenezData\workbench.db` (override: `MARFAGENEZ_HOME`/`MZF_HOME`/`--db`). Старый `%USERPROFILE%\.marfagenez` — исторический каталог; его БД скопирована в новый путь как baseline.
SQLite WAL, foreign keys, busy_timeout=5000. Схема создаётся идемпотентно (`EnsureSchema`).

Таблицы: `meta`, `audit`, `audit_block`, `disposition`, `audit_closure`, `goal`, `decision`, `project_goal`, `event` (заготовка). 
Audit ingest: SHA-256 raw, заголовок, блоки — непустые строки, кроме markdown-заголовков/код-фенсов/разделителей таблиц/HTML-комментариев; каждая строка получает `line_start`, `text_sha256`, детерминированный `block_id` (`<audit>-b0001`).

## 3. Закрытый enum вердиктов

`accept | modify | reject | defer | verify | not_applicable`.

`audit close` невозможен, пока есть блоки без disposition. `audit coverage` возвращает exit 1 при пропусках. Это программная проверка, не самоотчёт LLM.

## 4. Команды

```text
mzf init|status
mzf audit ingest <path> [--id ID] [--title TITLE]
mzf audit list|blocks|coverage|close ...
mzf audit dispose <block-id> <verdict> --rationale TEXT
mzf goal add <title> [--type TYPE] [--priority N] [--deps id1,id2] [--source TEXT]
mzf goal list [--all] | next | reorder <id> <priority> | done <id> | set-status <id> <status>
mzf decision add <decision> [--context TEXT] [--rationale TEXT] [--links TEXT]
mzf decision list
mzf project-goal show|set ...
mzf bootstrap [--role main|mathematician|literature|lab|worker]
```

`goal next`: только `open`, все deps должны быть `done`; порядок priority, created_at.

## 5. Видимость цели и очереди

`mzf bootstrap --role <role>` возвращает `project_goal`, открытые `goals`, `can_read_goals=true`, `can_edit_goals = (role == main)`, `can_propose_goals=true`. Главная цель seeded из `marfagenez1/GOAL.md` (L1–L4) и практической оси; источники: `GOAL.md`, разбор четвёртого раунда, `GOAL-QUEUE.md`.

## 6. Тесты

`scripts/verify-workbench.ps1` → 22 проверки: init, project goal, goal deps/next/reorder, bootstrap visibility, decision log, audit ingest/dedup/coverage/close, status. Тесты — исполняемый консольный проект.

## 7. Что ещё не реализовано (следующие срезы)

- cabinets/identity/invite/env, `HarnessInstanceId`/`SessionId`/`RoleProfileId`/`AttemptId`;
- WorkItems/Attempts, lease/heartbeat/handoff, mailbox/ack/dedup, artifacts CAS, checkpoints/events hash-chain;
- full Audit Ledger extraction (LLM-assisted + span anchors), миграция прошлых разборов, audit dogfood на больших файлах;
- graph schemas (MathGraph, Literature/Publication/Evidence), import pipeline, Lean;
- universal harness adapter; role impact tests; experiment resource/optimization history;
- run.ps1 integration and full CI.

## 8. Второй срез (2026-12-24): кабинеты, WorkItems, mailbox, CAS, checkpoint, events

Добавлены таблицы `cabinet`, `work_item`, `attempt`, `message`, `artifact`, `checkpoint` и команды:

```text
mzf cabinet create <name> [--role ROLE] [--workspace PATH] [--id ID]
mzf cabinet list
mzf work add <title> --role ROLE [--goal GOAL] [--id ID]
mzf work list [--role ROLE] [--status STATUS]
mzf work next [--role ROLE]
mzf work claim <id> --cabinet CABINET
mzf work heartbeat <id>
mzf work done|submit <id> --result-ref REF | mzf work accept <id> | mzf work fail|cancel <id>
mzf msg send <to> <body> --from CABINET [--type TYPE] [--thread THREAD] [--key KEY]
mzf msg inbox <cabinet> [--all]
mzf msg ack <id> --cabinet CABINET
mzf artifact put <path> [--kind TYPE]
mzf artifact list
mzf artifact get <sha256> --out PATH
mzf checkpoint add --cabinet CABINET --summary TEXT [--work-item ID] [--cursor CURSOR]
mzf checkpoint list [--cabinet CABINET]
mzf event list
```

- `cabinet create` создаёт постоянный кабинет, workspace и invite-файл в `<data-root>/invites/<id>.json` (identity — данные, не security).
- `work claim` — compare-and-set: только `queued`→`running`, увеличивает `attempt_no`, создаёт Attempt, ставит lease на 10 минут. Вторая попытка claim отклоняется.
- `message` имеет `idempotency_key UNIQUE`; повторный ключ возвращает `duplicate=true`, не создаёт второе сообщение; `inbox` показывает unacked, `ack` закрывает.
- `artifact put` пишет в CAS `<data-root>/cas/<sha256>` через temp+rename без overwrite; `artifact get` копирует.
- `checkpoint` сохраняет summary/cursor/work-item; `event` — hash-chain append-only (prev_hash → hash) для ключевых операций.
- `bootstrap --cabinet ID` возвращает кабинет/workspace, project goal, открытую очередь, work items роли/кабинета и unread inbox.
- Тесты: 41 проверка, включая double-claim rejection, message dedup/ack, artifact round-trip, checkpoint, event chain.

## 9. Третий срез (2026-12-24): универсальный адаптер и таблицы графов

Добавлены таблицы `harness_profile`, `math_node`, `math_edge`, `publication_work`, `publication_work_version`, `provider_snapshot`, `evidence_passage`, `stance_edge`.

```text
mzf adapter add <name> [--id ID] [--transports mcp,cli,acp,api] [--status candidate] [--version VERSION] [--notes TEXT]
mzf adapter list | mzf adapter show <id>
mzf math add <kind> <canonical_text> [--id ID] [--lifecycle imported_unverified] [--formal ...] [--computational ...] [--empirical ...] [--literature ...]
mzf math list [--kind KIND] [--lifecycle LIFECYCLE] | mzf math show <id> | mzf math edges
mzf math link <src> <rel> <dst> [--status candidate] [--rationale TEXT] [--provenance JSON]
mzf lit work add <title> [--id ID] [--type article] [--year YEAR] [--doi DOI] [--locator LOCATOR]
mzf lit work list
mzf lit stance add <work-id> <target-kind> <target-id> <rel> <decision-delta> --quote TEXT --locator TEXT
mzf lit stance list
```

- `adapter add` — универсальный harness profile (транспорты/статус/версия/заметки); имя harness не зашито в ядро.
- `math add` — 7 типов узлов и раздельные оси статусов; `math link` — 8 типов рёбер, только candidate по умолчанию, FK на узлы, уникальность (src,rel,dst).
- `lit work add` — работа + версия DOI; `lit stance add` — evidence passage с точным locator/quote hash и candidate stance-edge к target.
- 53 проверки проходят.

## 10. Четвёртый срез (2026-12-24): ресурсы и оптимизация экспериментов

Добавлены таблицы `resource_profile`, `experiment_spec`, `experiment_plan`, `optimization_attempt`, `run_manifest` и команды:

```text
mzf resource add <id> --kind cpu|gpu --model MODEL [--memory TEXT] [--availability available] [--cost-rate TEXT] [--notes TEXT]
mzf resource list
mzf experiment add <title> --requester CABINET --size small|big [--id ID] [--protocol VERSION] [--workload TEXT] [--budget TEXT] [--expected-runtime TEXT] [--expected-cost TEXT] [--success-criteria TEXT]
mzf experiment list | mzf experiment show <id>
mzf experiment plan <exp-id> --resource RES --engine ENGINE --rationale TEXT [--expected-runtime TEXT] [--expected-cost TEXT]
mzf experiment optimize <exp-id> --kind KIND --description TEXT [--expected-saving TEXT] [--measured-saving TEXT] [--status attempted]
mzf experiment start <plan-id>
mzf experiment finish <run-id> --status success|failed [--actual-runtime TEXT] [--actual-cost TEXT] [--outputs JSON] [--limitations TEXT]
mzf experiment plans | mzf experiment runs
```

- `experiment plan` фиксирует выбранный ресурс/движок/ожидания и rationale; недоступный ресурс отклоняется.
- `experiment start` для `big` **отклоняется**, если нет хотя бы одной записи `optimization_attempt`; это машинная проверка требования владельца.
- `run_manifest` фиксирует план/ресурс/время/стоимость/выходы/ограничения; `experiment finish` закрывает run.
- 63 проверки проходят, включая отказ big-run без оптимизации.

## 11. Пятый срез (2026-12-24): impact и ролевой сценарий

Добавлена таблица `impact` и команды:

```text
mzf impact add --from CABINET --target math|lab|literature|main|queue --summary TEXT [--evidence-ref REF] [--status proposed]
mzf impact list [--from CABINET] [--target TARGET]
```

`tests/Marfagenez.RoleScenarios` — сквозной сценарий 51 проверки:

- Main создаёт кабинеты Main/математик/литература/лаборатория, цель и WorkItems;
- математик видит главную цель/очередь, не может её менять, claim-ит работу, создаёт definition/formula/claim и связи, пишет artifact, отправляет сообщение и impact в lab/literature;
- литературный агент добавляет work + stance к MathObject, пишет impact математику/Main;
- лаборатория получает работу, выбирает CPU, получает отказ на недоступный GPU, создаёт большой эксперимент, получает отказ на start без оптимизации, записывает оптимизацию, запускает/завершает run, пишет impact математике/литературе;
- Main видит сообщения/impact, меняет приоритет, закрывает работы; состояние читается после повторного открытия DB; отчёт-артефакт сохраняется в CAS.

`scripts/verify-workbench.ps1` запускает оба набора: 66 Workbench + 53 role scenario checks.

`mzf capabilities` — машиночитаемая точка входа для любого harness: protocol/schema, transports, bootstrap command, roles, commands, state/identity/provider-auth rules. Она не зависит от имени harness.

## 12. Шестой срез (2026-12-24): dogfood Audit Ledger и права ролей

- `scripts/dogfood-audit-ledger.ps1`: ingest реального off-target аудита (151 блок), disposition `not_applicable` с обоснованием «чужой репозиторий MindOfqc/agent-workbench», coverage 151/151, `audit close`; воспроизводимо на временной/боевой БД. Это первый реальный dogfood Audit Ledger: программное покрытие и закрытие работают.
- Права ролей: `goal add/reorder/done/set-status`, `project-goal set`, `work add` при `--cabinet` требуют роль `main`; worker получает отказ и должен предложить через сообщение. `work claim` проверяет соответствие роли кабинета роли WorkItem (Main может встать в любую роль).
- Role scenario: 53 проверки, включая отказ worker-у на запись цели/создание work.

## 13. Седьмой срез (2026-12-24): импорт старого kg и валидация MathGraph

```text
mzf math import-kg <kg-dir> [--dry-run] [--limit N] [--batch NAME] [--commit SHA]
mzf math validate
```

- `import-kg` читает первичные `definitions.jsonl` и `claims.jsonl`; `nodes.jsonl`/`graph.json` не используются как источник.
- Каждый узел: новый id `kg-<legacy_id>`, `lifecycle=imported_unverified`, `formal=none`, `computational=untested`, `empirical=none`, `literature=unlinked`; legacy epistemic/provenance/context/evidence/relations/lines сохраняются в `data_json`; provenance — file/line/commit/SHA-256/batch/extractor_version.
- Связи старого kg маппятся в candidate-рёбра (`extends→depends_on`, `qualifies→qualifies`, `contradicts→refutes`, `equivalent_to`, `uses`, `depends_on`, `supports`) только если оба узла импортированы; остальные пропускаются. Ни одна связь не становится accepted.
- Проверка на временной БД: 153 узла / 88 candidate-рёбер, 0 dangling, 0 imported-with-formal-status, <1с. В тестах — `--limit 10`, затем `math validate` OK.
- 66 Workbench + 53 role scenario проверок.

## 14. Восьмой срез (2026-12-24): надёжность, права графов, stress

```text
mzf work claim <id> --cabinet CABINET [--lease-seconds N]
mzf work stale | mzf work requeue-stale
mzf work release <id> --cabinet CABINET
mzf work handoff <id> --from CABINET --to CABINET
mzf event verify
mzf artifact verify <sha256>
mzf math validate | mzf lit validate | mzf experiment validate
```

- `work requeue-stale` атомарно возвращает running с истёкшим lease в queued, закрывает Attempt как `stale`; `work release`/`handoff` поддерживают явный отказ и передачу.
- `work done`/`work submit` требуют `--result-ref` и переводят running → submitted (владелец/lease очищаются, Attempt закрывается как submitted). `work accept` доступен Main/system, требует submitted+result_ref и выставляет `accepted_at` + status=done.
- `event verify` пересчитывает hash-chain; `artifact verify`/`get` проверяют SHA-256 CAS-файла.
- `--cabinet` actor: math mutations — mathematician/main, lit — literature/main, resource/experiment — lab/main; Main может любую роль.
- Валидаторы math/lit/experiment проверяют инварианты; bad accepted edge, malformed import, unavailable GPU, big-run без optimization отклоняются.
- `mzf capabilities` transports = `cli`, `mcp_stdio`; `acp`/`api` указаны только как future. `mzf mcp` реализует read-only tools (capabilities/bootstrap/context-bundle/goal list/work list/msg inbox/artifact list/event verify) и bound-cabinet mutating tools (work claim/heartbeat/finish/accept, msg send/ack, artifact put, checkpoint add).
- Итог последнего среза (2026-12-25, раунд 42): 289 Workbench + 60 role scenario + 85 stress = 393 PASS; `run.ps1 verify` exit 0; реальный Lean checker check — PASS (`scripts/verify-proof-checker.ps1`); optional hardened profile — `scripts/verify-hardened.ps1`; актуальный closeout — [normal-contour-closeout.md](../reports/2026-12-25-normal-contour-closeout.md), ответ на аудит — [normal-contour-audit-response.md](../audits/2026-12-25-normal-contour-audit-response.md).

## Recovery boundary (G2 closure)

- `event rebuild --to <fresh-db>` rebuilds the **Graph V1 tables** from `graph.v1.row` and restores `object_registry`/`object_link` rows whose endpoints are V1 objects; it verifies integrity/FK/event chain and compares canonical digests.
- Legacy positional row envelopes, missing/future `schema_version`, non-empty target and corrupt source chains fail closed. Additive schema changes are mapped by column name; there is no ambiguous positional upcast.
- V0 workbench tables, non-V1 registry/links, search/cache/Markdown projections are **snapshot-only**: use `backup`/`restore` for full Workbench recovery. They are reported as skipped by `event rebuild`; `--require-full` exits 1 when such links exist. `event rebuild` must not be described as full-database recovery.










