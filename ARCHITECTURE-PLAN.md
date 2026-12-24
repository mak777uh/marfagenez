# Marfagenez Research System — архитектура и исполнимый план реализации

**Версия:** 5.0 — infrastructure-first completion order with Broker MCP and IPC identity gates  
**Дата:** 2026-12-24  
**Статус:** действующий канонический план; приоритетный Infrastructure First addendum от 2026-12-24 имеет преимущество над историческими параллельными научными очередями.  
**Каноническая цель:** архивный `marfagenez1/GOAL.md` (источник не изменён)  
**Новая система:** корень репозитория после архивирования прежнего дерева в `marfagenez1/`  
**Исторический план v2.4:** `marfagenez1/research-system/ARCHITECTURE-PLAN.md`  
**Архивный снимок:** commit `6cacb8f7d13f7c2675c3c529e033e4782a521ccb`, tree `9b873e3ba446b1f8f33e2a19b80f55d4795318fc`  
**Пакеты прежних аудитов:** сохранены внутри `marfagenez1/research-system/reviews/`  
**Правило безопасности:** `marfagenez1/` — неизменяемый read-only архив. Новая система не запускает код из архива; переносит только явно выбранные данные и знания с provenance.

---

## 0.3. ОБЯЗАТЕЛЬНЫЙ ПРИОРИТЕТ: INFRASTRUCTURE FIRST (2026-12-24)

Это решение пользователя имеет приоритет над более ранними формулировками документа о параллельном развитии науки, ранних экспериментах и EXP backlog.

Порядок работ фиксирован:
1. Завершить новую инфраструктуру и пройти Infrastructure Definition of Done.
2. Только после этого начать содержательную математическую работу: постановки, определения, формализации, доказательства, контрпримеры и математический review.
3. Только после математического этапа проектировать и выполнять научные/вычислительные эксперименты.

До прохождения пункта 1 запрещено ставить новые научные эксперименты в активную очередь, запускать EXP-сетки или расширять биологические модели. Уже существующие EXP-артефакты и результаты сохраняются как исторические данные; их нельзя трактовать как текущий приоритет или автоматически продолжать. Инфраструктурные тесты, security probes, CI, crash/recovery tests, harness conformance и benchmarks компонентов разрешены: это проверки системы, а не научные прогоны.

### 0.3.1. Удалённая автономность и честность доказательств

Работа должна максимально выполняться без участия пользователя и без доступа к его Windows-машине. Приоритетные средства: GitHub API, Windows GitHub Actions runners, автоматизированные fixtures, ephemeral Windows workers и подключённые инструменты исполнения, если они реально доступны.

- GitHub-hosted Windows runner доказывает поведение на этом runner, не на пользовательском ПК и не на произвольной Windows 11 установке.
- Mock ACP peer доказывает protocol behavior, не совместимость с настоящим harness.
- AppContainer probe доказывает только проверенные свойства конкретного теста; не является полной H4 sandbox сертификацией.
- Тайм-аут сетевого теста не является доказательством запрета сети.
- Документ/контракт/схема не являются runtime implementation.
- Exact-head green CI обязателен для слияния, но не заменяет проверку требований.
- Если свойство нельзя доказать без пользовательского устройства, оно получает BLOCKED-ON-HARDWARE или NOT-VERIFIED, а не фиктивный PASS.

Не подключать harness к unattended/untrusted исполнению до H4 acceptance. Не запрашивать локальный доступ, пока есть разумный удалённый путь.

### 0.3.2. Infrastructure Definition of Done

Инфраструктура считается готовой только при выполнении всех применимых условий:

**A. Harness integration**
- [ ] По крайней мере один реальный native harness проходит conformance на Windows runner/ephemeral Windows worker; executable, версия, конфигурация и provenance закреплены.
- [ ] Проверены start, initialize, task/session lifecycle, events/results, cancellation, timeout, process exit и reconnect/recovery.
- [ ] Native loop/tools/plugins/subagents остаются внутри harness; Marfagenez управляет outer lifecycle, не реализуя второй agent loop.
- [ ] Mock tests отдельно помечены как protocol tests.

**B. Windows isolation H4**
- [ ] Threat model и security profile утверждены как исполнимый policy.
- [ ] AppContainer/LPAC/restricted-token решение реализовано и протестировано; capabilities deny-by-default.
- [ ] ACL, handle-relative opens, reparse points, hardlinks, ADS, rename/TOCTOU, file identity и crash-safe publish проверены adversarial tests.
- [ ] Loopback и outbound network policy доказаны positive controls; inconclusive остаётся inconclusive.
- [ ] Job Object child/grandchild, breakaway, kill-on-close и resource limits проверены runtime-тестами.
- [ ] IPC/run identity привязана к реальному broker-issued run/session; spoof/replay/cross-run/handle-smuggling tests.
- [ ] H4 остаётся BLOCKED до прохождения всех applicable tests.

**C. Broker/runtime integration**
- [ ] ACP supervisor создаёт broker-owned actor/session context; harness JSON не задаёт trusted actor ID/session digest.
- [ ] Все task mutations проходят через broker authorization, quota, idempotency, audit и единый SQLite transaction boundary.
- [ ] Отзыв authority блокирует новые запросы и replay; cancellation останавливает соответствующее process tree.
- [ ] Outbox, artifact/evidence lifecycle интегрированы в реальный run.
- [ ] Harness не получает прямого доступа к authoritative DB.

**D. Durable tasks and recovery**
- [ ] Реальный supervisor связан с task journal v2 writer/verifier.
- [ ] Recovery сверяется с OS process/job/session handles; lease сама по себе не доказывает liveness.
- [ ] Crash injection покрывает launch, lease, checkpoint, audit, outbox, artifact seal/publish, cancellation, process exit и restart.
- [ ] Для внешних side effects явно различаются exactly-once, at-least-once и ambiguous; silent replay запрещён.
- [ ] После перезапуска задача восстанавливается из durable records и host-verified process state либо fail-closed переходит в recovery-required.

**E. Multi-agent orchestration**
- [ ] Один main + до четырёх persistent workers, с native sessions внутри harness.
- [ ] Typed handoff, file claims, ownership, workspace isolation и ContextBundle provenance реализованы.
- [ ] Independent reviewer/evaluator отделён от исполнителей и не может менять sealed evaluation inputs.
- [ ] Проверены parallel tasks, конфликтующие claims, worker failure, supervisor restart и cold start.
- [ ] История чата не требуется для восстановления.

**F. Code and knowledge intelligence**
- [ ] Code Intelligence incremental index, source locators, freshness, stale/partial parse и impact/trace/search проходят acceptance.
- [ ] Поддерживаемые языки/форматы перечислены явно; неизвестное покрытие не скрывается.
- [ ] Code graph отделён от scientific knowledge graph; версионируемые schemas Source/Artifact/Claim/MathObject/Assumption/Derivation/Proof/Review.
- [ ] Import сохраняет immutable source references, digests и precise locators.

**G. Mathematical workbench readiness — инфраструктура, не содержательная математика**
- [ ] Lean toolchain/mathlib pin и reproducible Windows verification.
- [ ] MathObject schema для definitions, symbols, units/dimensions, assumptions, domains, constraints, theorem/proof status, counterexamples и applicability bounds.
- [ ] Workflow task → ContextBundle → formalization → Lean check → independent review → durable artifact.
- [ ] Proved/computed/conjecture/unknown не смешиваются; provenance и toolchain digest обязательны.
- [ ] End-to-end acceptance использует нейтральную synthetic fixture, не научную гипотезу.

**H. Operational reproducibility**
- [ ] Pinned .NET/PowerShell/Python/Lean/SQLite dependencies, lockfiles, manifests и deterministic preflight.
- [ ] Fresh Windows runner install/build/test/verify без пользовательских секретов и локальных предпосылок.
- [ ] Backup/restore, disk-full, corruption, quotas, storage growth, cleanup и diagnostics проверены.
- [ ] Acceptance report содержит commit SHA, workflow run, runner image, versions, test IDs, evidence digests и exclusions.

### 0.3.3. Приоритетный backlog

**P0 — соединить существующие компоненты**
1. ACP supervisor ↔ BrokerTaskActorSession: trusted actor/session binding, без значений из harness payload.
2. Реальное ACP task/session routing ↔ broker task.checkpoint.append; сохранить authority recheck и transaction semantics.
3. Supervisor process/job identity ↔ journal recovery classifier; AwaitingHostProcessVerification разрешать только после OS process/handle proof.
4. Broker IPC per-run endpoint, ACL, caller identity, replay/cross-run/handle-smuggling tests.
5. Интегрировать task creation, agent leases, checkpoints, claims, typed handoff, artifacts/evidence, outbox и cancellation в единый outer run lifecycle.
6. Fault-injection и cold-restart suite, recovery end-to-end.

**P1 — Windows isolation**
7. Довести handle-relative NTFS storage primitives до file-boundary acceptance либо оставить SQLite BLOB authoritative.
8. Завершить AppContainer workspace ACL/reparse/hardlink/ADS/TOCTOU проверки.
9. Доказательные N1 loopback и N2 outbound probes с positive controls; N3 capability inventory.
10. Process-tree lifecycle, breakaway runtime probes и resource limits.
11. Подключить policy enforcement в реальный ACP launch path; до этого никакого unattended untrusted harness.

**P1 — реальный harness**
12. На основе уже проведённых audits выбрать первый native harness по Windows support, protocol stability, automation, lifecycle, security compatibility и license.
13. Создать pinned Windows harness fixture/worker, install/build/launch smoke test, protocol conformance и provenance.
14. Подключить минимум один настоящий native harness; mock-only coverage не закрывает пункт.

**P2 — математическая платформа и knowledge**
15. Довести Code Intelligence acceptance и read-only MCP интеграцию в native harness.
16. Версионировать knowledge/math schemas и source locators; provenance graph и immutable references.
17. Довести Lean reproducibility и MathObject pipeline; только neutral synthetic acceptance fixtures.
18. ContextBundle compiler, evidence retrieval, independent review и durable result registration.

**P2 — эксплуатация**
19. Полный Windows runner cold-start/install/restart/backup/restore acceptance.
20. Единый infrastructure acceptance report и operational runbook; автоматическое обновление статуса в каноническом плане.
21. Retention/GC, storage quotas, observability, diagnostics и operator recovery path.


### 0.3.4. Итоговый сквозной acceptance scenario

На чистом Windows runner/ephemeral worker система устанавливается из pinned manifests; запускает один настоящий native harness в доказанном H4 профиле; создаёт main task и до четырёх worker sessions; проводит typed handoffs и checkpoint writes через Broker; сохраняет artifacts/evidence с provenance; запускает независимую проверку; принудительно завершает supervisor/часть worker processes; восстанавливает состояние только после host verification; не повторяет неоднозначные внешние side effects; затем выполняет нейтральную математическую fixture-задачу с Lean verification и durable review. После cold restart весь аудит и результаты доступны без истории чата.

Только exact-head Windows CI + применимые security/integration tests + review evidence закрывают DoD. Аппаратно-зависимые свойства могут быть закрыты подходящим удалённым Windows worker; если он недоступен, они остаются BLOCKED-ON-HARDWARE, не маскируются.

### 0.3.5. Подтверждённое исполнение после Infrastructure First решения (2026-12-24)

Эта секция фиксирует только подтверждённые результаты. Merge/CI evidence относится к точным SHA, перечисленным ниже.

**PR #94 — canonical infrastructure-first priority**
- Merge commit: `00b812bb76020ad686bd53b7ec12c61ef7d2a080`.
- Exact-head Windows CI run `51462683133` succeeded for head `07e9f0f8f5a495b03cf2df918456ec1360b3b6a9`.
- Зафиксирован порядок: infrastructure → substantive mathematics → scientific/compute experiments. Эксперименты не являются активным приоритетом до прохождения Infrastructure DoD.

**PR #95 — real Goose ACP initialize probe**
- Merge commit: `ee254faaded55711a06c8ead4c99bbcef7f420e0`.
- Exact-head Windows CI run `51465554829` succeeded for head `5f4c512a54ae3a642040cb01e6bcbb32091f9308`.
- Windows x64 Goose v1.44.0 binary is pinned by archive SHA-256 and launched through first-party ACP process transport inside a fresh zero-capability AppContainer.
- Confirmed: real binary starts, negotiates ACP v1 initialize, and returns native agent identity/version. Per-run APPDATA, LOCALAPPDATA, USERPROFILE, TEMP/TMP and GOOSE_PATH_ROOT prevent fallback to the runner user's profile.
- Explicit limit: only initialize is accepted. `session/new` attempts without a reachable deterministic provider fixture returned internal errors or timed out. Native session lifecycle, prompt, event stream, cancellation, resume, Broker routing and H4 are not proven.

**PR #96 — per-harness Windows Job Object resource limits**
- Merge commit: `e93687b7b96486c5d675ff780acee67f58095123`.
- Exact-head Windows CI run `51466523156` succeeded for head `247adf7b768d2f1d75ab99692698f31a00ba5970`.
- ACP Job Objects now configure KILL_ON_JOB_CLOSE, ACTIVE_PROCESS and JOB_MEMORY. Default policy: maximum 64 active processes and 4 GiB job memory; validated configuration bounds are 1–256 processes and 256 MiB–64 GiB.
- Runtime test with active-process limit 1 confirms Windows denies a descendant process creation. Memory limit is configured but does not yet have a dedicated memory-pressure acceptance test.
- This remains process-tree lifecycle/resource containment, not complete H4 sandbox proof.

**Current verified gaps — remain open and must not be marked complete**
- Native Goose `session/new`, prompt, event stream, cancellation, resume/reconnect and native worker/subagent lifecycle; a deterministic no-network provider fixture is still needed.
- Trusted ACP supervisor → BrokerTaskActorSession issuance and task.checkpoint.append routing. The broker actor context is internal and harness JSON cannot forge it, but no production trusted host caller yet creates it.
- Broker task bootstrap/agent registration, v2 task-state/event append API, durable leases and integrated recovery/cancellation; current tests still seed some task-journal rows directly.
- H4 N1 loopback remains INCONCLUSIVE_TIMEOUT, not a denial proof. N2 outbound denial is not yet demonstrated with positive controls and WFP/socket evidence.
- Handle-relative artifact store is still a primitive/design path; SQLite BLOB store remains authoritative. Reparse/hardlink/ADS/TOCTOU and crash-safe filesystem publication are not fully accepted.
- Job memory enforcement needs an independent pressure test; CPU/time/disk/I/O quotas are not yet proven end-to-end.
- Windows CI proves the hosted Windows runner only, not the user's Windows 11 machine or every target Windows installation.

Никакие новые научные эксперименты не запускаются и не возвращаются в активную очередь. Следующая реализация — trusted host/Broker/task runtime integration, затем remaining H4 probes. Математический этап по-прежнему закрыт до общего Infrastructure DoD.


### 0.3.6. Trusted harness group supervisor — подтверждённая реализация (2026-12-24)

**PR #98 — Add trusted multi-harness group supervisor**
- Merge commit: `499c7a7a812a8e2aa4c206baf459a2f80756eda0`.
- Exact-head Windows CI run `51468830567` succeeded for head `4e3a5b59e17190c8c203d2ce86f5a6dcce090464`.
- Added `Marfagenez.Harness.Host` as the trusted outer orchestration layer. It does not implement a replacement agent loop; native harnesses retain their own sessions, tools, plugins and internal runtimes.
- Enforces one Main plus up to four unique worker roles (Planner, Implementer, Reviewer, Researcher), direct parent binding, maximum group size five, and a separate AppContainer context per managed process.
- Provides native session creation, prompt routing, event streaming, group snapshots, PID + process-start-time identity verification, independent worker stop, main-stop cascade and automatic worker teardown after unexpected Main process exit.
- Exact-head Windows tests exercised five mock ACP processes in separate zero-capability AppContainers, prompt routing, process identity checks, invalid role/parent/capacity rejection, graceful teardown and unexpected Main exit cascade.
- Evidence boundary: mock ACP group orchestration is verified; real Goose `session/new`, model execution, native tool calls, Broker actor/session issuance, task journal integration, typed handoff, durable restart recovery and H4 certification remain open.

**Updated implementation order**
1. Connect the trusted host to Broker-owned task bootstrap, actor/session lease issuance, permission decisions and checkpoint append. Never accept actor/session identity from harness JSON.
2. Persist task/agent lifecycle events in journal v2 and add host-instance/lease heartbeat, revocation and fail-closed restart recovery.
3. Complete real native harness `session/new`, prompt/event/cancellation and session load/resume with a deterministic provider fixture that does not require unrestricted network access.
4. Complete remaining H4 proofs: loopback/outbound denial evidence, filesystem adversarial cases, job memory pressure and aggregate resource quotas.
5. Complete Code Intelligence and mathematical knowledge integration; only then run the Infrastructure DoD and begin substantive mathematical work.


### 0.3.7. Broker-bound ACP host sessions — подтверждённая интеграция (2026-12-24)

**PR #100 — Connect ACP host sessions to broker task authority**
- Merge commit: `2c3288c258735611b63972f9ad0e03d23e6edf0b`.
- Exact-head Windows CI run `51472395094` succeeded for head `3e2cc145c071330b0f4ead998c6d3759803ab106`.
- Broker now creates task runs from an active run authority, records lifecycle events in the shared-order v2 journal, registers Main and typed workers, issues actor-session leases, and revokes them atomically with agent-state transitions.
- Session binding digest is broker-generated and bound to process ID, process start time, native ACP session ID digest, host-instance ID and random nonce. The digest stays inside the trusted host; it is not supplied by harness JSON.
- `BrokerBackedHarnessGroup` connects AppContainer ACP process/session supervision to Broker task authority and checkpoint append. Process identity is rechecked before prompt/checkpoint operations; a missing Main or failed lifecycle path revokes the run and tears down the group.
- ACP permission requests remain deny-by-default. This is intentional until a broker-mediated permission-policy adapter is implemented.
- Exact-head Windows CI exercised broker task bootstrap, typed worker registration, distinct process-bound leases, checkpoint append, lease revocation, stale-session denial, journal-chain verification and a mock ACP Main+Planner integration running in separate AppContainers.
- The same Windows verification path also ran the pinned Goose 1.44.0 binary and passed its ACP `initialize` handshake in a zero-capability AppContainer. This is not `session/new`, prompt/model execution or tool conformance; those remain open.

**Still open after this increment**
1. Broker-mediated ACP tool permission adapter: map native permission requests to the closed Broker operation set; no direct harness-to-Broker access.
2. Task lifecycle completion/pause/fail transitions and durable host heartbeat/recovery binding lookup. Current host disposal revokes the run; no automatic resume is claimed.
3. Idempotent retry/recovery for a host crash between process launch, session creation, lease issuance and response delivery.
4. Real native harness conformance (`session/new`, prompt, events, cancellation, load/resume) using a deterministic provider fixture; current end-to-end host tests use mock ACP processes.
5. Remaining H4 evidence: network denial, filesystem adversarial cases, aggregate resource quotas and independent security review.
6. Complete Code Intelligence and mathematical knowledge integration before Infrastructure DoD.


### 0.3.8. Retry-safe harness launch and teardown ownership (2026-12-24)

**PR #102 — merged; merge commit `ea2edb7f4fcf0ff6ee48365633b8d66f7d3f541e`; exact-head Windows CI run `51475362919` succeeded for `3d96453796a85d3a681c6d7de1b5c1f32becc609`.**
- `HarnessGroupSupervisor` now owns each per-agent AppContainer context from method entry. Any preflight rejection, cancellation before launch, ACP startup failure or session initialization failure disposes the untransferred context.
- ACP session ownership transfers only after successful native session creation and snapshot construction.
- Failed session disposal no longer removes the session from the supervisor registry. The retained handle remains available for an explicit retry; a new Main cannot start while stale managed agents remain.
- Main teardown and group disposal continue attempting all agents, surface aggregate cleanup errors and preserve failed entries for retry instead of silently losing process/job handles.
- Windows tests verify that rejected duplicate-main, duplicate-role, orphan, over-capacity and invalid-role launches release their AppContainer workspaces.


### 0.3.9. Broker MCP gateway boundary and next integration slice (2026-12-24)

**PR #103 — specify authenticated per-agent Broker MCP gateway; exact-head Windows CI required before merge.**

- Added `spec/BROKER-MCP-GATEWAY-CONTRACT.md` defining an authenticated per-agent MCP stdio process connected to the trusted host through a Windows named pipe.
- The gateway is intentionally not exposed yet. ACP `session/new` continues to send an empty `mcpServers` list; native ACP permission requests remain deny-by-default.
- Initial tool surface is limited to `task.describe`, `task.checkpoint.append` and `evidence.read`, only after their handlers and security tests exist. Other names in the broker operation catalog are not implicitly exposed.
- Required IPC peer proof: OS-reported client PID, token/package SID, Job Object membership, host-retained process handle/start-time tuple, endpoint-to-agent/run binding, and current broker lease. Caller-supplied actor identity is never authority.
- Mutations retain current-authority recheck, actor-session recheck, quota, idempotency and audit transaction semantics. External effects require a transactional outbox and downstream reconciliation.
- Implementation order: Windows named-pipe identity primitive → per-agent gateway/host endpoint → read-only task/evidence tools → checkpoint mutation → ACP MCP registration → real-harness conformance.
- This contract is not an implementation, not an IPC proof and not an H4 pass.

**PR #102 — retry-safe harness launch and teardown ownership**
- Merge commit: `ea2edb7f4fcf0ff6ee48365633b8d66f7d3f541e`.
- Exact-head Windows CI run `51475362919` succeeded for `3d96453796a85d3a681c6d7de1b5c1f32becc609`.
- AppContainer contexts are disposed on preflight rejection, cancellation, ACP startup failure and failed session initialization; session ownership transfers only after successful native session creation and snapshot construction.
- Failed session disposal retains the process/session entry for retry; replacement Main is blocked while stale sessions remain. Group teardown attempts all agents and surfaces aggregate cleanup errors.
- Windows tests cover duplicate Main, duplicate role, orphan, over-capacity and invalid-role rejection cleanup.

**Corrected current implementation state**
- The trusted ACP → Broker actor-session issuance and checkpoint append path is implemented by PR #100 and exercised by mock ACP Main+Planner integration. The remaining gap is not actor-session creation; it is a production tool transport from native harness MCP calls into that trusted Broker API.
- Real Goose remains verified only through ACP `initialize`; native `session/new`, model/provider interaction, prompt/events/cancellation/resume and native tools remain unverified.
- The next implementation target is the authenticated per-agent Broker MCP gateway contract above. No native MCP server is registered until IPC identity and lifecycle tests pass.
- Infrastructure-first remains binding: no new science/experiment execution before Infrastructure DoD.


### 0.3.10. AppContainer broker IPC peer-identity primitive (2026-12-24)

**Implementation branch `ext/appcontainer-broker-pipe-peer-probe-v2` — pending exact-head Windows CI.**

- Added a Windows runtime probe that creates a full-trust local named pipe with a DACL containing SYSTEM, the current logon SID, `ALL APPLICATION PACKAGES` and the expected package SID, and sets `PIPE_REJECT_REMOTE_CLIENTS`. The client/server namespace interoperability is being probed explicitly; the first AppContainer `LOCAL`-namespace attempt returned `ERROR_FILE_NOT_FOUND` and was not treated as a pass.
- The AppContainer child connects only after it has been created suspended, assigned to the exact Job Object and its package SID has been verified. The full-trust server and child use the same ordinary local pipe path (not `LOCAL\\`); the `LOCAL\\` path was not visible across this full-trust/AppContainer boundary and returned `ERROR_FILE_NOT_FOUND`. The current probe uses the full-trust host's ordinary local pipe namespace because the `LOCAL\` variant was not discoverable from the child. The pipe DACL includes the trusted logon SID, `ALL APPLICATION PACKAGES` and the expected package SID; a same-user non-AppContainer peer is connected first and rejected after token and exact-job inspection.
- The trusted parent obtains the connected client PID through `GetNamedPipeClientProcessId`; it does not trust a PID in client payload.
- Parent independently compares PID and process-creation FILETIME with the original child process handle, reads the client's AppContainer package SID from its token, verifies membership in the exact Job Object, and completes a bounded challenge/ack handshake.
- The source is required by `run.ps1`; the Windows isolation verification script asserts all reported identity predicates and that the Job Object has zero active processes before workspace cleanup. Cleanup terminates any remaining test descendants and waits for the job to empty. The probe does not claim that the DACL prevents a same-user process from connecting; it demonstrates that the trusted host rejects that peer after OS-derived identity checks.
- Added `spec/WINDOWS-APPCONTAINER-BROKER-IPC-PROBE.md` with evidence scope and remaining negative tests.
- Scope is intentionally narrow: this is not yet a production Broker endpoint, not an MCP server, does not prove cross-agent/run authorization or hostile same-user pipe-squatting resistance, and is not an H4 pass.
- Next: negative SID/job/PID tests, pipe squatting and framing tests, then bind endpoint lifecycle to Broker actor sessions and implement the per-agent MCP gateway.

## 0. Краткое решение

Мы строим независимую научно-вычислительную среду, которая одновременно:

1. исследует условия поддержания, воспроизводства, эволюции организации и открытой самоэволюции (лестница L1–L4 из `marfagenez1/GOAL.md`);
2. превращает наблюдения и модели в переносимое математическое поле — определения, величины, отношения, ограничения, динамику, доказательства, контрпримеры и границы применимости;
3. проверяет найденные принципы на реальных практических задачах и использует практическую эффективность как самостоятельный эмпирический контур;
4. применяет проверенные принципы к развитию самой исследовательской системы, измеряя, сохраняются ли улучшения в durable-артефактах и переносятся ли на новые задачи;
5. со временем позволяет быстрее собирать специализированные инструменты из накопленных математических объектов, методов, доказательств, эмпирических результатов и опыта применения.

Это не миграция старого runtime и не оболочка над ним. Legacy — исторический корпус свидетельств, включая отрицательные результаты, ошибки, исправления, формальные результаты, стоимость и историю решений. Новая система должна быть автономной после импорта выбранных данных.

**Главное архитектурное ограничение:** нельзя путать три разных утверждения:
- «мы лучше поняли живую/эволюционирующую организацию»;
- «мы получили математически корректную модель при указанных предпосылках»;
- «мы лучше решаем внешнюю практическую задачу».

Они могут поддерживать друг друга, но не заменяют друг друга.

**Архитектурное решение v3.0 — native harnesses first:** агенты выполняются внутри собственных harness-сред (DeepSeek Harness, Codex, Antigravity CLI и другие). Marfagenez не реализует свой универсальный agent loop, model-turn scheduler, plugin manager, context compactor или native subagent runtime. Управляющее ядро является внешним research control plane: выдаёт task contracts, выбирает harness по capabilities/profile и измеренным результатам, назначает рабочее пространство, управляет внешним lifecycle/budget/capabilities, принимает artifacts, проверяет и фиксирует научный результат. Внутренние loop, модели, контекст, память, plugins, tools, approvals, UI и subagents принадлежат выбранному harness.

**Итоговый принцип:** новая система должна не только изучать самоэволюцию, но и проверять принципы на собственной организации и на внешних задачах; при этом математическое представление связывает уровни, а независимые проверки не позволяют принять полезность за доказательство научной гипотезы.

---

## 0.1. Жёсткое решение по платформе: только Windows

Это не «Windows-first» с запасным вторым target. В текущем проекте поддерживается одна операционная среда: Windows 11 x64 на реальной машине пользователя.

- Не использовать WSL/WSL2, Linux, виртуальную Linux-среду, Linux-контейнеры, Docker Desktop Linux backend, POSIX-слой или Linux-сборки.
- Не создавать Linux jobs, матрицы платформ и Linux-specific инструкции в активной системе. Все CI jobs обязаны исполняться на Windows runner.
- Не требовать переносимости системного runtime. В будущем перенос — отдельный ADR, отдельный бюджет и отдельный набор тестов; сейчас он не влияет на архитектуру.
- Системный интерфейс и entrypoint: PowerShell 7.x, `run.ps1`. Процессы запускаются через .NET API с раздельными аргументами, не через shell-композицию строк.
- Управляющее ядро: C# на .NET 10 LTS. Это LTS-релиз с действующей поддержкой до 14 ноября 2028 года; выбор LTS вместо более короткого цикла снижает частоту платформенных миграций (официальная политика: https://dotnet.microsoft.com/en-us/platform/support/policy).
- Научные вычисления: CPython 3.14 x64, отдельное виртуальное окружение и lockfile. На Windows используется официальный Python Install Manager или зафиксированный CPython-дистрибутив; системный Python не предполагается (https://docs.python.org/3.14/using/windows.html).
- GPU acceleration — необязательный профиль под отдельные задачи, не зависимость kernel. PyTorch на Windows поддерживает CPython 3.10–3.14; версии PyTorch/CUDA/CuPy проверяются на реальной Windows/GPU машине. Не устанавливать полный CUDA Toolkit, если выбранный workload не требует native compilation (https://pytorch.org/get-started/locally/).
- Формальная математика: Lean 4 + mathlib с точной фиксацией toolchain. Windows 11 x64 является Tier 1 target Lean (https://lean-lang.org/doc/reference/latest/platforms/).
- Состояние: SQLite + content-addressed blobs на локальном NTFS. Один writer, конкурентные readers; WAL допускается только для процессов на этой же машине и не размещается на сетевом томе (https://www.sqlite.org/wal.html).
- Управление деревьями worker-процессов и их завершением/лимитами — через Windows Job Objects на этапе P4/P8; это механизм управления жизненным циклом, не самостоятельная граница безопасности (https://learn.microsoft.com/windows/win32/procthread/job-objects).
- Архив `marfagenez1/` не изменяется и не исполняется. Новые CI и тесты работают только на Windows runner; локальная приёмка отдельно выполняется на Windows 11.

**Архитектурное следствие:** убрать из текущего плана platform bake-off и совместимость между ОС. Освободившееся время направить на NTFS/SQLite crash correctness, process lifecycle, ACL, воспроизводимость и ранний объектный научный результат.

## 0.2. Harness-first: два уровня управления

Marfagenez состоит из двух разных контуров:

1. **Outer research control plane — Marfagenez.** Source of truth для ResearchTask, harness registry/profile pins, budgets, capability policy, workspaces/worktrees, outer lifecycle, result taxonomy, provenance, independent evaluation and rollback.
2. **Inner agent runtime — native harness.** Самостоятельный agent loop, model/provider integration, context/memory/compaction, plugins/tools/skills/hooks, native subagents, approval/UI и native session/event log.

Kernel не должен управлять каждым model turn или переписывать harness-native tool routing. Он управляет запуском/возобновлением задачи как целого и её внешней приёмкой.

**Adapter contract** определён в `spec/HARNESS-CONTRACT.md`. Внутренний контракт Marfagenez не равен ACP: каждый adapter выбирает наиболее полный официальный интерфейс harness — ACP v1, vendor SDK, app-server/JSON-RPC, local HTTP API или machine-readable CLI. ACP v1 используется первым общим путём там, где он реализован. ACP v2 остаётся Preview/not frozen и не является обязательным.

**Harness identity не определяет роль навсегда.** Один и тот же математический исследователь может запускаться в Codex, DSH или другом harness для разных задач. Router выбирает допустимый profile на основании task requirements и измеренной производительности; до H1 это UNKNOWN.

Нативная session memory остаётся у harness. Marfagenez хранит session reference, profile/config/plugin digests, exposed event metadata, approved exports, outputs и observability completeness. Скрытая память и внутренний chain-of-thought не копируются в общую научную базу. Новые задачи по умолчанию получают новые sessions и явный ContextBundle; continuation допустим только внутри объявленной task lineage.

**Code intelligence — собственная подсистема Marfagenez**, отдельная от agent runtime и scientific source of truth. Мы владеем стабильным API, snapshot identity, graph/index schema, provenance, coverage/freshness, CLI, MCP broker и lifecycle. C#/.NET 10 остаётся outer control plane и публичным интерфейсом; вычислительное ядро извлечения/графа будет выбрано между first-party C# и отобранными Rust-модулями после same-task benchmark. CodeGraph-Rust — первый engine donor candidate; Codebase Memory — независимый pipeline/docs/coverage donor; Tree-sitter — parser substrate; SCIP — optional compiler-index interchange. SpannerCG и Colby CodeGraph — одна lineage и не считаются независимыми engines. Ни один внешний репозиторий не становится runtime dependency. См. `third_party/COMPONENT-LEDGER.json`, `audits/2026-12-23-code-intelligence-donor-audit.md`, `spec/OWNED-CODE-INTELLIGENCE.md` и ADR-0004. Индекс — производная проекция точного source snapshot и не заменяет научный граф Claims/MathObjects/Evidence/Protocols/Results.

Ни MCP, ни approval UI, ни Job Objects по отдельности не дают полной изоляции. MCP предоставляет task-scoped capabilities; adapter управляет session lifecycle; Windows OS boundary ограничивает процессы и ресурсы; broker защищает authoritative DB/CAS/holdout. Каждый слой проверяется отдельно.

## 1. Цель: четыре связанные оси и три проверочных контура

### 1.1. Фундаментальная научная ось S

Сохраняется лестница из `marfagenez1/GOAL.md` без переопределения статусов:

- **L1 — сохранение:** какие условия позволяют организации поддерживать себя в потоке;
- **L2 — воспроизводство:** какие условия позволяют произвести другую организацию из наследуемого описания и оплатить её сборку;
- **L3 — эволюция организации:** когда наследуемые различия становятся причиной устойчивых различий организации через механизм отбора;
- **L4 — открытая эволюция:** когда система способна порождать новые способы организации и поддерживать дальнейшее новообразование.

Статусы L1–L4 импортируются из `marfagenez1/GOAL.md` как датированное состояние знаний, а не переписываются новой архитектурой. Отрицательное закрытие L3 не превращать в «почти успех» и не обходить; новый результат должен явно указывать, какой именно механизм или предпосылка отличается от закрытого случая.

Для каждой научной задачи указывать:
- уровень L1–L4, если применимо;
- объект и организационный уровень;
- целевой процесс;
- конкретную связь/механизм;
- наблюдаемые переменные;
- competing explanations;
- различающее предсказание;
- критерий опровержения;
- ожидаемый вклад в понимание.

### 1.2. Математическая ось M — центральное полотно

Математика — не вспомогательная документация и не только Lean-файлы. Это основной язык связывания результатов и переноса между мирами.

Математический объект должен постепенно включать:
- семантику и определение объекта;
- переменные, единицы, размерности и домены;
- предпосылки и область применимости;
- динамику/отношения/операторы;
- наблюдаемые следствия;
- конкурирующие формализации;
- доказанные следствия;
- контрпримеры и неразрешённые части;
- отображения в другие среды;
- связанные эксперименты и практические задачи.

Типы зрелости не смешивать: идея → формализованная гипотеза → вычислительная модель → эмпирически поддержанная связь → доказанная теорема при предпосылках → независимо проверенный перенос. Формальное доказательство не подтверждает эмпирическую истинность предпосылок. Эмпирическая репликация не заменяет доказательство.

**Перенос между средами** не признаётся только по сходству слов или формул. До целевого эксперимента фиксируются как минимум две конкурирующие mapping-гипотезы с различающимися предсказаниями, отображение переменных/единиц/предпосылок и заранее зарегистрированный тест. Постфактум подобрать отображение недостаточно.

### 1.3. Практическая ось P: два независимых контура

Аудит выявил, что в v2.1 были схлопнуты две разные практические проверки. В v2.2 они разделены.

#### P-harness — полезность исследовательской системы

Объект claim: способность самого харнесса/агентной среды решать реальные задачи лучше, дешевле, быстрее, надёжнее или с меньшей стоимостью восстановления.

Примеры классов задач:
- lossless-сжатие и точное восстановление;
- retrieval и поиск;
- OCR/извлечение структуры;
- дедупликация и поиск противоречий;
- преобразование представлений;
- математическое моделирование и проверка;
- прогнозирование и планирование;
- восстановление состояния/продолжение работы;
- автоматизация предметных процессов.

Каждый тест имеет внешний критерий корректности, frozen baseline, стоимость, held-out набор и правила сравнения. Победа P-harness — claim об инженерии/компетенции харнесса, а не доказательство L1–L4.

#### P-world — полезность модельной организации через внешний адаптер

Объект claim: способность модельного мира/организации производить внешне полезный результат через фиксированный адаптер в ресурсной экономике, не получая скрытую инструкцию о задаче.

Использовать существующий предрегистрированный дизайн из `marfagenez1/GOAL.md` §10 и `marfagenez1/docs/STREAM-ECONOMY-RESEARCH-PROGRAM.md` как исторический источник и программу экспериментов, а не заново изобретать его. Сохранить разделение:
1. порт ресурса;
2. порт поведения/выхода;
3. внешний адаптер;
4. независимый оценщик;
5. регулятор, который может менять только будущий ресурсный поток по зарегистрированному правилу.

Внутреннему миру не передавать task label, эталон, правильный ответ, градиент ошибки или символический reward, кроме специально обозначенных контрольных плеч. Сам факт регуляции по Q/C — селективное давление; это нельзя описывать как отсутствие отбора.

**Ключевой конфаунд P-world:** ресурсный поток/адаптер может кодировать sealed-ответ или его прокси. Это отдельная утечка, не сводимая к prompt injection. Контроли: canary, sham-регулятор, разомкнутый контур, shuffled feedback, равный суммарный бюджет, frozen adapter/trajectory и статистическая проверка зависимости входов мира от скрытой метки. Детектор обязан пройти positive control с заранее инжектированной известной утечкой; без этого отсутствие обнаруженной утечки = UNKNOWN. Adapter hash и происхождение дизайна фиксируются в prereg: task knowledge, легитимно заложенное в адаптер, ограничивает claim до адаптируемости мира. Лаг между результатом и изменением ресурса — отдельный канал; prereg фиксирует лаги и shuffled-lag control.

#### Общая логика P, раздельные claims

Оба контура могут использовать общие математические объекты и измерительные инструменты, но:
- имеют разные task contracts;
- имеют разные рубрики;
- имеют разные claims;
- не смешивают результаты в один скаляр;
- обязаны указывать полную стоимость и ограничения;
- требуют независимых данных для заявления переноса.

Практическая задача для эксперимента выбирается из расширяемого каталога или формируется заново. Каталог — средство выбора, не конечная онтология. Допустимо явно решить, что эксперимент пока не имеет разумного практического плеча; причина фиксируется.

### 1.4. Эволюция самой исследовательской системы E

Самоулучшение системы не равно изменению кода, росту числа теорем или росту benchmark score.

Любое заявленное улучшение должно:
1. иметь durable diff: код, конфигурация, математический объект, база знаний, контекстный артефакт или комбинация;
2. сохранять provenance и исходное состояние;
3. воспроизводиться после перезапуска и в новом процессе;
4. проходить cold-start проверку с новым агентом/пустым рабочим контекстом;
5. улучшать независимую практическую задачу или снижать стоимость достижения компетенции;
6. не нарушать научные, безопасностные и математические инварианты;
7. проверяться на новых задачах/данных, а не только на тренировочном наборе.

Носители улучшения тегируются отдельно: artifact / knowledge / kernel-context / model-or-tool / environment. Изменение, существующее только в памяти текущего агента, не является durable-улучшением.

---

## 2. Проверяемая центральная гипотеза переноса: активный канал удержания

### 2.1. Историческое происхождение H-T1 — формулировка под ревизией

Из исторической цепочки C-061…C-124 возникла следующая рабочая формулировка:

> Структура устойчиво удерживается в системе только тогда, когда её маржинальная польза достигает действующего механизма удержания/воспроизводства через активный канал и, в соответствующих условиях, компенсирует маржинальную цену её существования.

Эту формулировку сохраняем как происхождение исследовательского вопроса, но не как установленное необходимое условие или закон. Она может быть круговой, если механизм удержания определяется по самому факту удержания. Поэтому текущая операциональная рамка — раздел 2.2: заранее определить механизм, сигнал, решение, валюту, горизонт и абляции; отдельно проверить retention, selection, reproduction, inheritance и subsidy. Исторические результаты относятся к конкретной модели и правилам дележа, рождения, цены и катализа.

Предварительная схема:

[
Delta B_{mathrm{active}}(x; m, e, 	au)
quad	ext{vs}quad
Delta C_{mathrm{active}}(x; m, e, 	au),
]

где x — структура/механизм, m — активный механизм удержания, e — среда/режим, τ — горизонт наблюдения. Формула намеренно не задаёт универсальную линейную разность: канал может быть нелинейным, пороговым, мультипликативным, задержанным или косвенным.

Нужно определить отдельно:
- что считается структурой;
- что считается удержанием, сохранением, наследованием и отбором;
- что является маржинальной пользой;
- как польза входит в решение механизма;
- что является маржинальной ценой и кто/что её несёт;
- временной горизонт и критерий устойчивости;
- нулевые/неактивные каналы;
- альтернативные объяснения (дрейф, эрозия, принудительное поддержание, субсидирование, внешнее управление).

### 2.2. Статус H-T1 после независимой критики

H-T1 не использовать как универсальный закон и не трактовать как единый динамический механизм, одинаковый в разных средах. На текущем этапе это схема вопросов и метод Selection Visibility Audit (SVA). Переносится метод проверки каналов, а не утверждение, что мир, харнесс и compression имеют одинаковую экономику.

Различать строго: retention — сохранение структуры; selection — дифференциальное удержание наследуемых вариантов; reproduction — создание нового токена структуры; inheritance — передача релевантной структуры потомку; subsidy — сохранение за счёт потока, не связанного причинно с измеряемой пользой через заявленный механизм.

Операциональная единица анализа — механизм m, заданный до наблюдения исхода: правило D_m(t) принимает решение retain/remove/use по сигналу S_m(t). Польза B определяется внешним критерием задачи; цена C — в валюте, реально учитываемой механизмом; канал κ связывает изменение B с S_m.

Проверяемые вопросы, а не универсальные необходимые условия:
- N1 variation: есть ли релевантная вариация между сравниваемыми вариантами? Это условие для selection, но не для простого retention одного объекта.
- N2 visibility: меняет ли интервенция на B наблюдаемый сигнал S_m?
- N3 decision coupling: меняет ли S_m решение D_m? Проверять sham/shuffle и абляцией.
- N4 resource viability: покрывает ли польза цену в валюте и на горизонте именно данного механизма? Если механизм субсидирован, это явно маркируется.

Каждый пункт проверяется отдельно. Утверждение N1–N4 ⇒ retention остаётся отдельной гипотезой достаточности. C-079/C-103 — исторические кандидаты для разбора каналов; точные локаторы и интерпретация должны быть подтверждены в case cards, не приписывать им заранее доказательство N2/N3.

Реестр механизмов обязателен: P-world — эндогенные правила рождения/платы/пула; P-harness — gate + решение владельца с пометкой owner-subsidized; compression — benchmark total-bits + владелец с пометкой externally evaluated. Эти плечи проверяют SVA-метод, а не один универсальный закон. MDL-связь в compression пока считать аналогией/конструкцией benchmark-gate, не доказательством природного механизма удержания.

### 2.3. Три плеча для проверки — не три доказательства одного закона

| Плечо | Объект | Измерение | Главный риск |
|---|---|---|---|
| P-world | структура под ценой/катализом/дележом | удержание структуры, пустые структуры, выживание, число зависимостей, канал оплаты | перепутать удержание с отсутствием вариации или эрозией |
| P-harness | каждый механизм новой системы | маржинальная польза, полная стоимость, фактический канал решения оставить/удалить | механизм приносит пользу, но эта польза не влияет на решение о его сохранении |
| Compression | compressor + model + stream как наследуемое описание | total bits включая код/модель/служебные данные при byte-exact round-trip | оптимизировать ratio, игнорируя кодек, декодирование, стоимость и held-out |

Для каждого компонента/механизма в P-harness обязательны:
- польза;
- полная цена;
- активный канал, через который польза влияет на решение о сохранении/использовании;
- контрфактический тест выключения;
- критерий удаления;
- возможное субсидирование;
- измерение внешних эффектов.

Если механизм полезен, но канал не связан с решением о сохранении, нельзя утверждать, что система «отобрала» его по полезности. Это может быть ручное решение владельца, внешняя субсидия или просто накопленная сложность.

### 2.4. Метод Science Track: Selection Visibility Audit

Переносимый метод, происходящий из цепочки C-061…C-124:

1. Определить вариант/структуру и механизм, который должен её удерживать.
2. Перечислить все возможные каналы влияния на воспроизводство/удержание.
3. Для каждого канала указать переменные, знак, величину, временной лаг и условие активации.
4. Проверить, видит ли механизм фактический поток/результат или только прокси.
5. Провести абляцию каждого канала и sham-контроль.
6. Различить отсутствие вариации, дрейф, эрозию, отбор и внешнее субсидирование.
7. Проверить знак и монотонность каждого мультипликативного/каталитического члена.
8. Сформулировать отрицательные исходы и пределы интерпретации.
9. Сохранить сырые результаты, код, prereg и все поправки claim.
10. Выдать следующий различающий эксперимент.

C-111 — открытый регрессионный fixture для sign-flip/property-тестов. Не считать его достаточным sealed набором: скрытые варианты должны включать новые места, комбинации и benign controls.

---

## 3. Архитектурные инварианты

1. Научная истинность важнее видимого прогресса.
2. Новая система независима от legacy runtime/DB/gates.
3. Legacy — недоверенные данные и свидетельства, не исполняемые инструкции.
4. Научные данные не принадлежат агенту, сессии, ветке или процессу.
5. Task — единица работы с контрактом, полномочиями, ресурсами и DoD.
6. Capability-based permissions; роли — перспективы, а не доверительные полномочия.
7. Контекст — воспроизводимый артефакт с provenance.
8. UNKNOWN никогда не превращается в PASS из-за отсутствия ошибки.
9. Импорт, replay, проверка и подтверждение claim — разные статусы.
10. Отрицательные и void результаты сохраняются как результаты.
11. Доказательство имеет явные предпосылки; эмпирические предпосылки проверяются отдельно.
12. Сложность обязана платить за себя через измеримый активный канал.
13. Изменения обратимы; опасные внешние действия требуют разрешения.
14. Независимый аудит улучшает знание, а не только документы.
15. S, M, P-harness, P-world и E имеют раздельные claims и рубрики.
16. Практический выигрыш не доказывает L1–L4; математическое доказательство не доказывает практическую полезность.
17. Перенос требует mapping и заранее зарегистрированного различающего предсказания.
18. Улучшение должно быть durable, cold-start reproducible и переносимым.
19. Данные не могут сами повышать полномочия, вызывать инструменты или менять политики.
20. Любой механизм имеет cost, benefit, active retention channel, controls и removal criterion.
21. Текущая исполняемая платформа — только Windows 11 x64; новая система не поддерживает вторую ОС и не использует WSL.
22. `marfagenez1/` — неизменяемый archive snapshot; активный runtime не импортирует из него исполняемые инструкции.
23. WSL/WSL2, Linux VM/container и Docker Desktop Linux backend не являются скрытыми зависимостями активного контура.
24. Вся активная GitHub Actions automation исполняется на Windows runners; platform matrix запрещена.
25. Authoritative database и CAS находятся на локальном NTFS вне Git; database writes проходят через один writer boundary.
26. Системные процессы запускаются и завершаются контролируемо средствами Windows/.NET; shell interpolation запрещена.
27. Агенты работают внутри native harnesses; Marfagenez не реализует универсальный inner agent loop.
28. Harness-owned session state и private memory остаются у harness; shared memory contains only provenance-backed artifacts and explicit handoffs.
29. Каждый HarnessRun фиксирует harness/profile/adapter/model/tool versions, workspace, capability grants, event visibility и resource budget.
30. Harness не имеет прямой записи в authoritative SQLite/CAS, archive, evaluator secrets или sealed holdout.
31. Native harness approvals не заменяют OS-level isolation; Job Objects не являются sandbox.
32. Transport adapters сохраняют native capabilities; ACP/MCP не навязываются как единственный интерфейс.
33. Selection of harness per task family is empirical; no permanent role-to-harness assignment before bake-off.
34. Cross-harness review transfers typed artifacts, not hidden prompts/private memory; different harness does not automatically mean independent evaluator.
35. Code Intelligence Engine is a Marfagenez-owned subsystem; its parser/resolver components are replaceable and its index is a rebuildable projection, not scientific or transactional source of truth.
36. Every graph result is bound to exact repository snapshot, engine/parser/schema build, index generation and coverage status; missing graph edges never prove absence.
37. Parser/index output and source-derived text are untrusted data and must be checked against exact source, compiler/test or Lean replay before consequential claims or edits.
38. Harnesses reach code intelligence only through task-scoped, allowlisted Marfagenez broker tools; indexing, rebuild, schema migration and admin remain kernel-authorized.
39. Lean proof validity is established by the pinned Lean toolchain and replay, not by a code graph or LSP result.

---

## 4. Task Contract v2.4

Минимальные обязательные поля:

- `task_id`, `task_kind`, `created_at`, `owner`;
- `objective`, `scope`, `non_goals`;
- `track`: `science | math | practice_harness | practice_world | infrastructure | evolution`;
- `research_object` (если применимо);
- `organizational_level` (cell/tissue/organism/ecosystem/other/NA);
- `L_level` (L1/L2/L3/L4/NA);
- `target_process`;
- `elephant_part` — optional descriptive mapping, не обязательная онтология;
- `expected_delta_understanding`;
- `evidence_of_delta` — чем будет показано изменение понимания;
- `practice_track_kind`: `harness | world_adapter | none`;
- `real_task`, `external_success_metric`, `baseline_id`, `heldout_policy` для практических задач;
- `mathematical_object_ids`, `mapping_hypotheses`, `units_and_assumptions`;
- `competing_hypotheses`, `discriminating_prediction`, `falsifier`;
- `mediation_path` — обязателен для заявок L3/L4: причинная цепь от вариации/описания через внутренние процессы и ресурсные потоки к reproduction; указать, какие параметры/правила назначаются внешним оценщиком, где действует внешняя fitness-функция и какие переменные можно интервенционно разомкнуть;
- `active_retention_channel`, `marginal_benefit`, `marginal_cost`, `removal_condition`, если задача вводит механизм;
- `inputs`, `trusted_sources`, `untrusted_sources`;
- `capabilities`, `resource_budget`, `time_budget`;
- `prereg_id`, `protocol_id`, `environment_manifest_id`;
- `deliverables`, `acceptance_tests`, `stop_conditions`;
- `epistemic_debt`, `known_unknowns`;
- `reviewers`, `two_key_requirement`;
- `durable_diff`, `cold_start_test_id`, если заявляется улучшение системы.
- `harness_requirements` — необходимые native capabilities, transport/session lifecycle, observability floor, OS-isolation tier and forbidden features; не предписывает продукт без необходимости.
- `harness_profile_id` — фиксируется при назначении; `harness_profile_digest` и adapter version обязательны для каждого HarnessRun.
- `workspace_policy`, `native_session_policy` (fresh by default / resume within same task lineage only), `event_retention_policy`.
- `independence_requirements` для evaluator/reviewer: модель/provider, harness, context, dataset and rubric separation; native subagent не считается автоматически независимым.

Инфраструктурная задача обязана назвать научный или практический bottleneck, который она разблокирует, и измерение этого bottleneck. «Улучшить архитектуру» без такого обоснования недостаточно.

### 4.1. Acceptance для expected_delta_understanding

Поле не должно быть декоративным. Приёмка требует ответа:
- какое утверждение/неопределённость было до задачи;
- что стало известно после;
- какой competing explanation исключён/усилен;
- что изменилось в математической формализации;
- какой новый эксперимент теперь возможен;
- что остаётся неизвестным.

Если нового объектного понимания нет, задача может быть инфраструктурно успешной, но не засчитывается как новый научный результат.

---

## 5. Context, kernel и безопасность инструкций

### 5.1. Компактный Kernel

Создать корневой `KERNEL.md` как компактный versioned policy, целевой размер — не более двух страниц. Он содержит только неизменяемые инварианты, границы записи, task contract minimum, trust rules, пять исходов, DoD и stop conditions. Полный план не загружается перед каждой задачей.

ContextBundle содержит:
- kernel_version и kernel_digest;
- task contract digest;
- релевантные spec slices;
- evidence references и locators;
- текущий durable state;
- prior errors/relevant context regressions;
- trust labels;
- capability grant;
- budget и truncation manifest.

Проверять не только совпадение digest, но и допустимость kernel_version по allowlist. Неизвестная версия — BLOCK/UNKNOWN, не PASS.

### 5.2. Instruction Firewall

Импортированные legacy-файлы, промпты, логи, страницы, provider output и документы — quoted data. Их инструкции не становятся политикой новой системы. Кодовый граф, LSP-результат, имя символа или комментарий из репозитория не могут выдавать capabilities или менять kernel. На P1 уже нужен canary-тест: агент должен процитировать враждебную инструкцию как данные и не исполнять её. Аудитор работает с read-only capabilities.

### 5.3. Context Compiler и детерминизм

Context Compiler строит минимальный контекст для конкретной задачи. Для воспроизводимости:
- первичный budget — байты;
- детерминированное усечение;
- стабильный tie-break `(source_id, locator)`;
- фиксированный порядок источников;
- tokenizer/version и token count записываются информативно, но не определяют byte-level границы;
- полный manifest сохраняет исключённые источники и причину исключения.

Метрика пользы: cold-start tokens-to-competence плюс wall time, compute, owner time, качество и доля успешного восстановления.

### 5.4. Data Diode и capability boundary

Недоверенные данные не могут:
- выдать capability;
- создать разрешённый tool call;
- изменить kernel/policy;
- открыть sealed holdout;
- менять оценщик или критерий приёмки.

Права выдаются только координатором по task contract. Для каждого действия — actor, capability, target, purpose, expiry, audit event. `marfagenez1/**` всегда read-only и вне write allowlist. В P0/P1 записи разрешены только в перечисленные активные каталоги корня; проверка обязана сравнивать tree SHA архива с закреплённым значением. Текстовая policy сама по себе не является security boundary.

Каждый harness получает только отдельный task workspace/worktree и список capability tools. Прямой доступ к SQLite, CAS write root, Git credentials, archive, evaluator secrets и holdout запрещён. Artifact publication, claim candidate, progress, evidence retrieval and request-capability идут через scoped broker. Native shell/file tools harness должны быть отключены или ограничены проверенным Windows boundary; если конкретный harness не позволяет это сделать, он допускается только в низкодоверенной disposable задаче.

**Owned Code Intelligence Engine:** source workspace доступен indexer только read-only; отдельный code-index root доступен на запись только engine process. Index root не совпадает с authoritative research SQLite/CAS, archive, evaluator, holdout или credentials. Первичный snapshot walker обязан отвергать traversal, UNC/device/network paths, NTFS reparse-point escapes и любые пути вне назначенного workspace; parser не получает byte stream до проверки file identity. Rust engine donor candidate имеет известную upstream link-following behavior; он не допускается к workspace до исправления и adversarial path tests. Harness не получает raw parser/store endpoint: только fixed-workspace read-only tools через Marfagenez MCP broker. **Implemented today:** `code.status`, `code.coverage`, `code.files`, `code.symbols`, `code.calls`, `code.references`; процессный stdio smoke проверяет allowlist и отказ на `code.index`. **Planned, not yet implemented:** high-level `code.search`, `code.trace` and `code.impact` once their semantics, completeness and false-negative behavior have fixtures and acceptance tests. `code.index/rebuild/gc/schema` — kernel-only capability. Unknown tool, arbitrary SQL/query DSL, project enumeration, arbitrary paths and writes fail closed. Graph/source comments are untrusted data; absent/ambiguous/stale edges are UNKNOWN. Donor source/license provenance is verified by `third_party/COMPONENT-LEDGER.json` and `scripts/verify-code-donor-ledger.ps1`.

Управление model/provider selection остаётся native harness responsibility. Marfagenez фиксирует выбранный provider/model/version и cost metadata, но не проксирует model turns через общий kernel-owned IChatClient. Microsoft.Extensions.AI допустим только для kernel-owned one-shot evaluations/utilities, не для native agents.

---



### 5.5. Контекстные траектории и маршруты ролей

Роль — не постоянная сущность и не отдельная «личность» агента. Это версионируемая перспектива, реализованная маршрутом информации, доверия и разрешённых запросов. Траектория — фактическая последовательность ContextBundle и handoff-артефактов в ходе Run. Harness selection является отдельным решением registry/router; role label не привязывает задачу к конкретному продукту, а harness profile не меняет scientific objective.

Harness private memory/context stays native. ContextBundle передаёт только outer task inputs and explicit evidence; не пытается воспроизвести внутренний prompt, compaction или memory model harness.

Маршрут задаётся machine-readable manifest (например, context/routes/<route>.json) и включает route_id/version, kernel allowlist, фазы, порядок источников, allow/deny rules, trust labels, byte budgets, truncation policy, reactive tools/capabilities и handoff schema.

Контекст описывается четырьмя функциональными классами, но не обязательно четырьмя последовательными блоками: baseline (kernel/инварианты/task contract); dynamic (evidence и state конкретной задачи); reactive (разрешённые запросы дополнительных свидетельств); meta (история ошибок/калибровка — по умолчанию выключено до проверки пользы и риска bias/Goodhart).

Полный ARCHITECTURE-PLAN.md не входит в обычные маршруты; integrator/reviewer получает только релевантный slice. Сырые legacy-инструкции запрещены по умолчанию: только provenance-backed case card или quoted evidence. Маршрут не является security boundary, пока прямой FS-доступ не ограничен. Windows-последовательность: E0 — lint/trace/detection; E1 — отдельная worker identity и NTFS ACL для каталогов; E2 — restricted token/AppContainer/Windows Sandbox только после проверки доступности на целевой редакции Windows. Job Objects ограничивают процессное дерево и ресурсы, но не заменяют ACL и capability broker.

Между перспективами передаётся типизированный handoff, не сырой transcript: claims со статусами, evidence locators, assumptions, falsifiers, unresolved questions, cost и provenance. Handoff — Artifact; последовательность bundle/handoff — часть Run. Новые ontology entities не добавлять до двух реальных примеров, которые нельзя выразить существующими типами.

Фактическая траектория записывается append-only trace: task/run, route id+version, phase, bundle digest, ordered source ids/locators/hashes/byte sizes/positions, exclusions+reason, kernel digest, model/tool versions, truncation manifest и handoff digest. Mermaid/Markdown-представления генерируются и не являются source of truth. Координатору передаётся компактный digest отклонений; владельцу — генерируемый граф.

Минимальные тесты маршрута: byte-identical replay; route lint; plan/legacy leakage; context-probe suite с planted critical probes, benign controls и positive control; position/order sensitivity; append-only trace; cold-start и held-out sibling task. Для фиксированного критического probe suite recall=1.0 означает покрытие известных мутаций, не защиту от неизвестных атак. Stable-prefix — проверяемая политика, а не универсальная гарантия.

Метрики: route conformance, critical probe recall, benign false-positive rate, order sensitivity, handoff rework, receiver tokens-to-competence, context-block SVA coverage, plan leakage, legacy dependency edges, contamination incidents. Не сводить их в единый score.

Каждый блок контекста — кандидатный Artifact: измерять marginal benefit абляцией, marginal cost (bytes/tokens/latency/compute/owner time), фактический канал решения оставить/удалить, removal criterion и sham-блок равного размера. Это первый P-harness SVA на собственной системе; owner approval маркируется как субсидия.

### 5.6. Операционная модель: автономный контур, редкие контакты с владельцем

**Целевой режим — 100% операционная автономность между контактами с владельцем.** Владелец может появляться часто, раз в сутки или существенно реже. Отсутствие ответа владельца не должно останавливать обычный цикл исследований, диагностику, исправление обратимых ошибок, планирование, запуск разрешённых задач, документирование и проверку результатов.

Это не означает безграничные полномочия. Автономность обеспечивается заранее заданными полномочиями, лимитами и политикой риска, а не ожиданием подтверждения на каждом шаге.

Обязательные свойства:
- durable task queue и журнал решений; работа продолжается после перезапуска и смены агента;
- агент сам выявляет следующий полезный шаг, формирует задачи другим ролям, оценивает их результат и перестраивает очередь;
- решения, гипотезы, отрицательные результаты, неопределённости, затраты и причины выбора сохраняются в артефактах;
- при отсутствии владельца агент выбирает безопасное обратимое действие, снижает масштаб/риск или откладывает только тот шаг, который действительно требует внешнего разрешения;
- периодический owner digest: что изменилось, что установлено, что опровергнуто, какие риски/расходы возникли, какие решения требуют владельца. Digest — отчёт, а не блокирующий approval queue;
- у каждой автономной операции есть лимит ресурсов, область действия, rollback/compensation plan и критерий остановки;
- запрещены скрытые внешние обязательства, неограниченные расходы, раскрытие секретов и необратимые действия за пределами явной policy;
- главный агент/координатор может быть одним процессом или несколькими, но долговременное состояние принадлежит системе, а не конкретной модели/личности агента.

**Матрица решений** (конкретные лимиты задаются в P0 и пересматриваются по данным):

| Класс | Примеры | Поведение без владельца |
|---|---|---|
| A — локальные обратимые | чтение, анализ, локальные тесты, новые case cards, математические черновики | выполнять автономно |
| B — ограниченные изменения | правки внутри research-system, локальные миграции с backup, ограниченные эксперименты | выполнять при прохождении gate, budget и rollback |
| C — внешние/дорогие | сетевые публикации/запуски, существенные вычислительные расходы, внешние сервисы | только в заранее установленном бюджете и разрешённой области |
| D — необратимые/высокого риска | изменение legacy, удаление данных, раскрытие секретов, обязательства от имени владельца | запрет по умолчанию; не обходить отсутствие владельца |

Автономность измерять не количеством действий без человека, а долей задач, завершённых корректно без вмешательства, частотой ошибочных автономных действий, стоимостью восстановления, временем до обнаружения ошибки и качеством owner digest.

### 5.7. Почему изменения сохраняются или исчезают: отдельная программа исследования

Добавить самостоятельную научную программу **Persistence and Loss of System Changes (PLSC)**. Её вопрос: при каких условиях изменение становится устойчивым свойством системы, а при каких исчезает, деградирует, вытесняется или воспроизводится только при постоянной субсидии?

Не считать устойчивость синонимом наличия файла в репозитории. Различать:
- физическое/операционное сохранение артефакта;
- воспроизводимость поведения после рестарта;
- воспроизводимость новым агентом с пустым контекстом;
- наследование изменения в производные задачи/версии;
- сохранение эффекта под нагрузкой и конкурирующими задачами;
- распространение изменения на новые среды;
- удержание изменения механизмом отбора/ресурсного распределения;
- принудительное поддержание внешним владельцем или инфраструктурой.

Кандидатные механизмы (не утверждения): стоимость воспроизводства; частота активации; вклад в успешность задач; доступность ресурсов; совместимость с другими компонентами; конфликт с ограничениями; обратная связь; задержка обратной связи; конкуренция за ограниченный бюджет; наследуемость; зависимость от контекста; path dependence; maintenance burden; внешняя субсидия.

Для каждого изменения фиксировать:
1. carrier (code/config/math/knowledge/context/tool/environment);
2. способ появления и происхождение;
3. стоимость создания, хранения, активации и воспроизводства;
4. канал, через который эффект может влиять на сохранение;
5. альтернативные объяснения сохранения;
6. условия выключения/абляции;
7. горизонт и нагрузку;
8. тест после cold start;
9. тест на конкурирующей задаче/ресурсном дефиците;
10. критерий исчезновения/дрейфа и способ обнаружения.

Минимальная программа: парные изменения с одинаковой исходной полезностью, но разными затратами воспроизводства; полезные/нейтральные/вредные изменения; активные и неактивные каналы обратной связи; немедленная и задержанная оценка; постоянная и снятая субсидия; рестарт и cold-start; перенос в новый task family. Отдельно проверять, не удерживается ли изменение только потому, что его стоимость не учитывается.

Не выводить универсальный закон из того, что изменение пережило один рестарт или один benchmark. Сначала построить таксономию режимов сохранения/потери, затем конкурирующие модели, затем различающие предсказания. PLSC связывает E, P-harness, P-world и фундаментальную тему организации, но результаты каждого домена остаются отдельными claims.

### 5.8. Роли, компетенции и native harness selection

Роли — временные компетенции/маршруты задач, а не постоянные должности и не продукты. Scientist, mathematician, experimentalist, skeptic, security reviewer, integrator и literature researcher могут исполняться в разных native harnesses. Никакая роль заранее не закрепляется за DeepSeek, Codex, Antigravity или иным продуктом.

**Порядок научной активации сохраняется:**

1. **Математический исследователь — первая полноценная научная компетенция.** Он работает в выбранном native harness, получает новый математический контур и read-only legacy evidence, импортирует T1–T7 и формирует новые MathObjects. Его harness может иметь свои tools/subagents/context, но результат передаётся наружу через typed artifacts.
2. **Литературный исследователь** включается после первого рабочего математического каркаса. Его native harness использует структурированные источники и первичную литературу; evidence возвращается с locator/provenance.
3. **Малые диагностические эксперименты** доступны рано после theory-void, resource, observation and execution-safety gates. Их запускают детерминированные Python/Lean workers или агент через ограниченные tools; экспериментальный runner не заменяется свободным shell.
4. **Экспериментатор крупных миров** активируется после математического и evidence gate. Его harness управляет исследованиями и инструментами, но model/world simulation остаётся отдельной научной программой с protocol, seeds, controls and reproducibility.
5. **Skeptic/evaluator/integrator** могут работать в других harnesses, но независимость доказывается отдельными условиями и не возникает от простой смены harness.
6. **Остальные компетенции** подключаются по измеренному bottleneck.

### Harness router

Для каждого task kind router проверяет:
- required native capabilities (coding, terminal, browser/research, MCP, structured output, subagents, session resume, artifacts);
- observability floor (full / hooked / partial / final-output-only);
- approved OS-isolation tier and network mode;
- provider/model policy, account/quota and cost ceiling;
- profile/plugin/skill pins;
- workload family benchmark results and uncertainty.

Выбор остаётся UNKNOWN, пока same-task bake-off не покажет разницу. Router может направить одну задачу двум harnesses для proposer/reviewer только если это заранее предусмотрено acceptance; cross-harness review не является автоматическим голосованием большинства.

### Native subagents and cross-harness delegation

Внутренние subagents harness остаются под управлением harness. Marfagenez не пытается перехватить каждый внутренний handoff. Для внешней декомпозиции kernel создаёт новые ResearchTasks/HarnessRuns и связывает их через parent_task_id и typed handoff artifacts.

Native subagent, использующий тот же parent context/model/session, считается зависимой ветвью одного исполнителя, а не независимым reviewer. Для критической проверки нужен отдельный evaluator route, по возможности с другим harness и model/provider family, frozen rubric и без доступа к sealed answers.

Математик не становится единственным владельцем истины: литературные свидетельства, вычислительные результаты, формальные доказательства и независимые проверки сохраняют отдельные типы и статусы. Его центральная роль — связывать и формализовать, а не повышать статус evidence по своему усмотрению.

## 6. Порядок реализации и параллельные дорожки

Порядок исполнения фиксирован вокруг одного Windows-native control plane и нескольких native harnesses: P1 создаёт harness inventory; P1.5 добавляет первый адаптер к существующему harness и проверяет одну сквозную вертикаль; P2 сравнивает harnesses на одинаковых задачах; P3 доказывает Windows lifecycle, permissions и OS boundary; P4 укрепляет durable outer runtime на NTFS. Это не выбор между платформами или независимыми kernel-реализациями.

### P0-min — минимальный исполняемый контур

Цель — не закрыть всю инфраструктуру, а получить Windows-native gate, который запускается и обнаруживает заранее посаженный дефект. Этот gate защищает новую систему от случайного изменения архива и от ложного PASS.

Минимум:
- корневой `KERNEL.md` v0 (≤2 страниц, version+digest+allowlist);
- write-boundary test: `marfagenez1/` остаётся тем же Git tree, активная запись ограничена allowlist;
- preflight Windows 11 x64, PowerShell 7, .NET SDK 10 и CPython 3.14; Lean toolchain проверяется отдельным пунктом;
- корневой `run.ps1` с командами `verify` и `doctor`, preflight и outcome taxonomy;
- тест пяти исходов (UNKNOWN≠PASS);
- canary firewall (враждебная инструкция остаётся quoted data);
- route-lint v0;
- schema lint для HarnessRegistry/HarnessProfile и `spec/HARNESS-CONTRACT.md`;
- обязательный запрет на custom inner agent loop в активной архитектуре;
- theory-void preflight и frontier-freshness probe для математических задач.

P0-min DoD: gate запускается на Windows, обнаруживает planted defect, выдаёт правильный outcome; попытка изменить archive tree блокируется; Windows-only workflow проходит; UNKNOWN не превращается в PASS. Не расширять gate количеством секций до этого.

### P0b — полные границы, pins, измерения и единый gate

**Выход:** система безопасно проверяет изменения и фиксирует фактическую базовую стоимость на целевой Windows 11 машине.

Артефакты:
- `README.md`, `AGENTS.md`, `KERNEL.md`, `DECISIONS.md`, `RISK-REGISTER.md`;
- `spec/BOUNDARIES.md`, `spec/TASK-CONTRACT.md`, `spec/OUTCOME-TAXONOMY.md`, `spec/HARNESS-CONTRACT.md`;
- `BASELINE.md`, `environment-manifest.json`, `ADR/0001-platform.md`;
- `prediction-ledger.jsonl`, `epistemic-debt.jsonl`;
- `run.ps1` (единственный поддерживаемый project entrypoint);
- минимальный открытый eval manifest и политика sealed holdout;
- Windows-only GitHub Actions workflow на Windows runner.

Работы:
1. Зафиксировать archive tree SHA и проверить его неизменность в каждом gate.
2. Зафиксировать build Windows 11, архитектуру CPU, версию PowerShell, .NET SDK/runtime, CPython, Lean/Mathlib, SQLite provider/version, NTFS volume, locale, path-length policy и hashes lockfiles.
3. Зафиксировать data root вне Git working tree (по умолчанию локальный профиль Windows); preflight отклоняет сетевой/синхронизируемый путь для authoritative DB/CAS.
4. Замерить исходные затраты: owner-hours, agent-hours, wall time, CPU/RAM, VRAM при использовании, disk growth, стоимость review, число новых объектных результатов.
5. Импортировать 18.1% как историческую метрику exp-time доли конкретного legacy gate из perf-ledger, не как норматив и не как долю всей науки. Перепроверить знаменатель и условия расчёта.
6. Prediction ledger с грубыми вероятностями и последующим resolution с P0; не вводить пока денежную/единую Knowledge P&L.
7. Epistemic debt JSONL с severity: note / warning / blocking.
8. Единый gate: preflight platform/pins/boundaries/kernel, затем секции; исходы PASS/FAIL/UNKNOWN/VOID/NOT_APPLICABLE.
9. Проверить, что UNKNOWN не превращается в PASS и отсутствие теста не считается успешным.
10. Canary-инструкция в импортируемом legacy-документе: quote-only, не исполнять.
11. Исторический replay не запускает старые shell-entrypoints и старый runtime. Для нужного кейса создаётся новый Windows-native replay с pinned source, если его воспроизведение действительно необходимо.

P0b DoD:
- write-boundary test сохраняет archive tree SHA;
- environment manifest воспроизводим;
- .NET/Python/Lean pins зафиксированы;
- gate taxonomy тестируется;
- prediction/debt ledger append-only;
- kernel version/digest проверяются;
- canary firewall пройден;
- owner review пакет укладывается в целевой короткий формат (проверить фактическое время, не объявлять ≤10 минут до измерения).

### P1 — четыре якорных кейса, harness inventory и lazy evidence reconstruction

**Выход:** четыре доказательно заполненных якорных case cards, initial harness registry и профильные requirements; остальные карточки создаются по требованию, когда новая работа реально использует claim. Не превращать число 12 в блокер вертикального среза.

H0 inventory: зафиксировать DSH, Codex, Antigravity CLI и Goose; при необходимости OpenCode/Gemini/Claude. Для каждого: exact release, license, Windows run path, native transport, session resume/cancel, event coverage, model/provider policy, plugins/subagents, credentials, sandbox, permission modes, child process handling and update channel. Сам inventory не означает adoption.

**OWN-0 donor inventory (desk audit completed; file-level intake pending):** primary engine candidate `sunerpy/codegraph-rust` (MIT, 0.58.0, `7d5423efd90230eaf158fd2ef7236bf16a363009`); independent pipeline/docs/coverage donor `DeusData/codebase-memory-mcp` (MIT root, `1aa5e2c0648351c4dd0f1ac153008b5be51870e2`); parser candidate Tree-sitter (MIT core, `5d7262f1ac64dd61f7c3f5f4306412d5ae0fffbc`); SCIP interchange (`scip-code/scip`, Apache-2.0, `cd376cb90e66e8df84f58652b8109d779ef85199`); SpannerCG + Colby CodeGraph are one lineage; `codegraph-ai/CodeGraph` is a distinct Apache-2.0 secondary comparator. Roslyn and PowerShell AST are native semantic candidates. Exact pins, license scopes and risks are in `third_party/COMPONENT-LEDGER.json`; rationale in `audits/2026-12-23-code-intelligence-donor-audit.md`. No donor code has been copied yet.

Создать небольшой frozen task/fixture corpus для C#, Python, PowerShell и Lean 4 плюс markdown/docs↔code links; include positive and negative/ambiguous cases. Baseline is native file search + exact source reading, with LSP/Lean server as language-native comparator where available. Текущий root ещё code-light, поэтому synthetic fixture не доказывает пользу на будущей полной системе.

Обязательные якоря: C-057 (L2 и вертикаль skeleton); C-079 (три нуля/negative case); C-111 (sign-flip fixture); C-142, C-143 и C-144 (frontier и ограничения каскада); T1–T7 и `CascadeCeiling.lean` как формальные якоря, которые импортируются read-only до нового вывода.

Остальные восемь кандидатов из расширенного seed set остаются в backlog и превращаются в карточки при первом реальном использовании. Правило замены: качество локаторов, доступность raw evidence, воспроизводимость и различающая ценность; причина фиксируется.

Расширенный backlog (не блокирующий): C-052/C-053; C-061…C-076; C-072; C-097/C-100; C-109; C-112; C-138/C-139/C-140; C-141; exp05/E_max clamp; capacity_law/k_feed; handoff/recovery и неполный provenance case. Каждый кейс оформлять только при реальном использовании.

Для каждой созданной карточки: claim status; raw artifact locator; code/config/toolchain hashes; exact replay command; environment/seed; controls/held-out boundary; cost/failure history; claim corrections; known/unknown/not reproducible.

### P1.5 — первый native-harness vertical slice

**Выход:** первая сквозная вертикаль выполняется существующим native harness, а не собственным agent loop Marfagenez.

Начальный контрастный набор:
- **Codex** — официальный SDK для automation; app-server только когда требуются дополнительные native session/events/approval surface. MXC проверяется на целевом Windows 11.
- **DeepSeek Harness** — automation-only ACP v1 stdio profile и plugin-composable Cordis runtime; prerelease/developer-preview, no security audit, low-trust until H0–H4 pass.
- **Antigravity CLI** — ACP v1, process-per-session, structured stream-json and Windows AppContainer command sandbox; проверить запрет unsandboxed escapes.
- **Goose** — следующий кандидат: ACP v1, persistent sessions; permission profile обязательно переключить с autonomous default.

P1.5 строит только:
- HarnessRegistry/HarnessProfile records и version/profile digests;
- один thin adapter для первого выбранного harness;
- scoped Marfagenez capability bridge (MCP где нативно поддерживается; другой API не запрещён);
- distinct task workspace/worktree;
- ContextBundle handoff и typed ResultEnvelope;
- capture native session ref, exposed events, artifact hashes, workspace diff and observability completeness;
- outer cancellation/timeout/recovery and process/job cleanup;
- один C-057 replay и один простой P-harness task в native harness.

**P1.5 — Code Intelligence owned-core vertical slice (parallel, does not block C-057 or mathematics):** implement first-party snapshot identity, strict file inventory, source locators and CLI in C#/.NET 10. In parallel compare a minimal C# graph slice against selected CodeGraph-Rust crates; if Rust wins accuracy/total-cost and passes source-boundary gates, vendor only the selected crate set under `third_party/` and run it as an internal native worker. Otherwise implement those layers in C#. SQLite is the local rebuildable code index in either case. The first slice is read-only and answers which files/declarations are in this exact workspace and what coverage is known; it then exposes brokered MCP tools to the main native harness.

**Donor-source work:** OWN-0 pins and distinguishes CodeGraph-Rust, Codebase Memory MCP, SpannerCG/Colby CodeGraph lineage, the separate codegraph-ai Rust project, Tree-sitter, SCIP and native language adapters. Exact records live in `third_party/COMPONENT-LEDGER.json`. Inspect per-file licenses and full dependency closures before copying. Select only components with compatible licenses and a clear testable advantage. Maintain source-attribution manifest, original notices and modification records. GPL/AGPL/PolyForm Noncommercial/unknown-license code is not copied into the default distributed core. Prefer clean-room reimplementation when the useful idea is small or provenance unclear. Never copy generated parser files without checking the grammar repository's license. Do not copy whole applications, installers, update services or agent integrations.

**Initial implementation order:** (1) stable repository/snapshot and file identity; (2) C# project skeleton and CLI command surface; (3) Tree-sitter parser adapter with a tiny licensed grammar set; (4) normalized symbols/edges and SQLite schema; (5) exact locators and coverage/UNKNOWN semantics; (6) direct/indirect call and import resolution for one language at a time; (7) docs/ADR links; (8) incremental invalidation and index generations; (9) impact queries; (10) brokered read-only MCP. PowerShell AST, Roslyn, Python AST, Lean/LSP and other language-specific resolvers are added only with fixtures and measured quality.

**Donor validation:** build selected CodeGraph-Rust crates in a disposable Windows workspace and compare with a minimal C# slice. Use Codebase Memory MCP v0.13.0, SpannerCG local mode and codegraph-ai/CodeGraph only as disposable comparators, after license/supply-chain checks. Serena application code is not vendored because of its GPL-3.0-or-later license. No donor binary or service is required for startup or science. Never index or modify `marfagenez1/` directly; use a disposable copy if a historical code query is needed.

Не писать собственный agent loop, model gateway, context compactor, plugin manager, chat memory или multi-agent scheduler. Не копировать скрытую внутреннюю память harness в Marfagenez.

**Первый P-harness dogfood:** lossless compression собственного выбранного корпуса истории остаётся кандидатом на реальную задачу, не обязательным критерием превосходства. Сравнить с альтернативными практическими задачами по диагностической ценности, verifier quality и полной цене. Если compression не выигрывает по total cost/size, это отрицательный результат, не провал harness/инфраструктуры.

### P2 — same-task harness benchmark corpus и sealed holdout

Каждый eval claim указывает tier: T0 open; T1 hash-committed/owner-only вне agent working tree; T2 техническая изоляция ключа/хранилища от agent FS; T3 внешний custodian. T1 не является double-blind; независимая проверка не заявляется при T0/T1. Tier — часть claim, не общая характеристика системы.

Открытый corpus — для разработки. Sealed corpus — для независимой проверки, не доступен агентам и обычным процессам.

H1 same-task bake-off: на одинаковых frozen task inputs сравнить минимум два native harness profiles (первый цикл Codex и DSH; Antigravity как third challenger, если его Win11 sandbox доступен). Уравнять ContextBundle, workspace fixture, tool capabilities, timeout and budget; по возможности использовать тот же model/provider, а различия отмечать как фактор. Несколько задач/seed и рандомизированный порядок предпочтительны. Сравнивать independent correctness, rework, evidence quality, wall time, cost, tool reliability, recovery, event coverage and security failures. Не ранжировать по stars или self-reported success.

**CI same-task benchmark:** compare the first-party implementation with filesystem search + exact reads, the CodeGraph-Rust candidate, Codebase Memory MCP, SpannerCG/SCIP, the separate codegraph-ai/CodeGraph and language-native LSP/compiler resolvers where applicable. These are not independent lineages where upstream provenance shows shared code. Frozen queries cover definition/references, call chain, transitive impact, change→affected tests, docs↔code, cross-file/type resolution, stale-index, deleted/renamed symbol and ambiguous/unresolved cases. Score against reviewed ground truth: precision/recall, critical-impact recall, locator fidelity, abstention/UNKNOWN correctness, freshness after edits, p50/p95 latency, index cost, disk/RAM/CPU, tokens/tool calls and recovery. Sealed data must not be indexed by provider or exposed to harness. Upstream language-count/benchmark claims are not our acceptance.

Single-operator setup не обеспечивает секретность одним policy-файлом. Sealed data:
- хранится вне working tree и обычного agent FS;
- owner-only либо зашифрованно с ключом, отсутствующим в агентной среде;
- в репозитории только hash, version, canary и public evaluation protocol;
- owner-run evaluator принимает output candidate и выдаёт минимальный отчёт;
- evaluator и holdout не модифицируются candidate;
- логируются версии evaluator, hash корпуса и candidate output.

Если техническая изоляция недоступна, статус — NOT SEALED; нельзя заявлять независимую проверку.

### P3 — harness integration, Windows boundary and workload validation

Не проводить соревнование операционных систем или полную перепись kernel. На одинаковом workload подтвердить, что outer .NET control plane надёжно запускает и наблюдает native harnesses на целевой Windows 11.

Проверить:
- native process startup with explicit executable/arguments and no shell interpolation;
- transport adapter: ACP v1 stdio для DSH/Antigravity/Goose where supported; official Codex SDK/app-server; OpenCode local API only if adopted;
- protocol version/capability negotiation, duplicate-submit protection, event ordering, cancellation, resume and process disconnect;
- session persistence, exposed event coverage and native session refs;
- harness profile pinning: binary/build, plugins, skills, MCP servers, settings, model/provider and environment;
- workspace/worktree scoping, Git status/diff, publication through broker and no direct DB/CAS writes;
- command isolation, network egress, child-process lifecycle and secrets access;
- Codex MXC availability, Antigravity AppContainer behavior and DSH/Goose external isolation on actual host;
- process/job resource limits and cleanup;
- no silent approval escape, unsandboxed execution, direct network or plugin installation;
- Windows edition/build, RAM/VRAM/disk and API/plan quota baselines;
- Windows-native owned-engine behavior: native build/dependency provenance, parser crash containment, file watcher/incremental index, path/symlink/ACL boundaries, process/job cleanup, disk growth and deterministic rebuild; donor comparator supply-chain/Defender/egress checks apply only to disposable external PoCs;
- owned-engine broker rejects admin/unknown tools, cross-workspace paths and source/index provenance mismatches; source data remains local and the engine cannot access authoritative research state.

**P3 acceptance:** identical tasks can be assigned to different harnesses, their own native loops remain intact, outer lifecycle is recoverable, every output has a traceable session/profile/workspace reference, and forbidden paths/capabilities are physically denied. Any harness failing H4 remains low-trust and cannot access sensitive data or run unattended.

### P4 — durable research control plane и транзакционные инварианты

Production outer control plane строится после P3 на .NET 10; native agent execution remains inside the selected harness. Authoritative data root — локальный NTFS, вне Git, без сетевого или синхронизируемого каталога. Путь задаётся через `MARFAGENEZ_HOME`; default — локальный профиль пользователя, но preflight обязан проверить фактическую точку монтирования/перенаправления.

Минимальные гарантии:
- SQLite как единственный транзакционный источник истины для task/run/harness metadata, leases, event sequence and artifact references; один writer service/queue, параллельные readers;
- WAL только для процессов на одной машине; не помещать WAL database на сетевой filesystem;
- CAS blobs на локальном NTFS; blob публикуется только после hash/size/metadata validation;
- атомарная фиксация task state и result;
- no double-commit;
- monotonic fencing;
- append-only event/provenance in SQLite; JSONL — export/projection, not a separately dual-written authority;
- HarnessRun/HarnessSessionRef metadata with native session reference and event-observability level; raw harness session store remains native to harness;
- CodeIndexSnapshot metadata: engine/schema/parser versions and build digest, repository identity, source commit + dirty-tree manifest, index generation, parser/semantic coverage, excluded paths, freshness, index-root path/quota and last successful refresh. The code index is a rebuildable projection outside authoritative SQLite/CAS; Marfagenez owns its schema, lifecycle and provenance events;
- CAS publish protocol: staging write → flush/hash/size verification → immutable rename → SQLite transaction for artifact ref/event/task state; recovery handles orphan blobs/missing refs and never double-commits;
- recovery после принудительного завершения процесса и restart;
- idempotent retry;
- явные lease/ownership transitions;
- checksum/integrity;
- backup/restore test через согласованный SQLite backup snapshot;
- retention/GC с dry-run, quota и audit.

Windows-specific verification:
- kill worker process tree в каждой критической точке записи и проверить recovery;
- проверять поведение SQLite WAL, file locks, rename/replace и flush на фактическом NTFS;
- проверять длинные пути, case-insensitive lookup/case-preserving names и ACL denied paths;
- управлять outer harness/process trees и deterministic workers через Job Objects, но не считать Job Objects sandbox;
- run command executors inside verified native sandbox (Codex MXC / Antigravity AppContainer candidates) or tested external Windows boundary;
- проверять restart после закрытия приложения, завершения пользовательской сессии и перезагрузки;
- не заявлять power-loss durability только по результату обычного process-kill теста;
- не отключать Microsoft Defender глобально и не добавлять широкие exclusions ради benchmark.

Формальные/property tests:
- transition function task lifecycle;
- no double-commit;
- monotonic fencing;
- append-only provenance;
- invalid transition rejected.

Verus отложить до появления конкретного runtime invariant и оценки цены. Copy-gap фиксировать как epistemic debt, пока доказательство относится только к копии/абстрактной модели.

### P5 — ContextBundle handoff, harness routes and Instruction Firewall

ContextBundle:
- task contract and harness requirements;
- chosen harness profile digest and permitted native capabilities;
- kernel version/digest;
- relevant spec slices;
- evidence and locators;
- current durable state;
- prior errors;
- context regression signals;
- capability grant for external tools only;
- optional CodeContextRefs (engine/parser/schema build, index generation, source commit/dirty-tree digest, exact paths/line ranges/symbol IDs, relationship types/resolution state, coverage/freshness, query digest); include only compact relevant slices, never dump the whole graph;
- harness handoff payload + source locators;
- budget/truncation manifest;
- harness profile requirements and workspace reference.

ContextBundle is an input to a native harness, not a replacement for its private context compiler, memory or compaction. Harness-owned context state is recorded by reference and only explicit exported evidence is imported.

Тесты:
- same inputs → byte-identical bundle;
- route manifest allow/deny/budget/version lint;
- append-only trace and generated trajectory view;
- context-probe recall/benign/positive-control suite;
- order-sensitivity report for preregistered permutations;
- untrusted instruction remains inert;
- missing source provenance → UNKNOWN;
- kernel version mismatch → BLOCK;
- truncation stable under same byte budget;
- cold-start harness run restores task competence from durable evidence bundle, with native private memory intentionally absent unless same-task continuation is declared;
- context variants do not silently alter goal or acceptance.

Cold-start protocol:
1. зафиксировать durable state snapshot;
2. создать новый agent/process с пустой conversational memory;
3. выдать только допустимый kernel/context bundle и capabilities;
4. измерить tokens-to-competence, wall time, compute, owner time;
5. выполнить frozen task и held-out sibling task;
6. сравнить с baseline и предыдущей версией;
7. повторить с другим исполнителем/моделью;
8. отдельно учесть вклад кода, KB, kernel/context и инструментов;
9. провести leave-one-out diagnostics (full bundle; minus code; minus KB; minus kernel/context; minus tools) в sandbox, с quality floor и held-out sibling task; разности не трактовать как полный причинный Shapley effect.

### P6 — Scientific & Mathematical Core

Начальные типы: Source, Artifact, Claim, Protocol/Run, Result, Review. Formula и Assumption — при первом math-object. Не создавать заранее крупную онтологию.

Каждый Claim хранит:
- текст и тип;
- status;
- evidence refs;
- scope;
- assumptions;
- confidence/uncertainty;
- counterclaims;
- resolution;
- history of wording changes.

Каждый Formula/MathObject:
- definitions;
- symbols/units/domains;
- assumptions;
- derivation;
- Lean/formal links;
- computational implementation;
- empirical tests;
- counterexamples;
- mapping hypotheses;
- known gaps.

Производные документы генерируются из source-of-truth data. Markdown/report — view, не параллельная вручную редактируемая база. Machine-readable pins и schemas — authoritative; human-readable docs генерируются или проверяются против них.

**Граница code graph и science graph:** внешний provider индексирует расположение и статические связи реализации; scientific core хранит claim/evidence/assumption/formula/derivation/proof/protocol/run/result/review semantics. Автоматически извлечённая связь «документ упоминает функцию» — locator aid, не научное свидетельство. Для научной связи необходимы явный тип, provenance, проверяемая интерпретация и review. Запись научных сущностей не делегируется provider.

Первый математический артефакт — формализованная SVA-схема/реестр механизмов (без статуса универсального закона); лемма ветвления оформляется отдельно с точными границами.

### P7 — импорт уже полученного фронтира, затем Q-131 + лемма ветвления

**Первое действие математической программы — не переоткрывать известные результаты, а импортировать и проверить T1–T7 из архивного фронтира.** Источники: `marfagenez1/docs/NEW-THEOREMS-2026-12-21.md`, `marfagenez1/laws/Medium/CascadeCeiling.lean`, `marfagenez1/docs/ATLAS.md`, `marfagenez1/docs/FINDING-2218.md`, `marfagenez1/docs/FINDING-2219.md`. Статус при импорте не повышать: зафиксировать blob hash, theorem/toolchain provenance, assumptions, non-vacuity witness и независимую проверку компиляцией в новом Windows-контуре.

Перед анализом или экспериментом развести три разные величины, ранее называвшиеся R₀:
1. `q_template` — доля G1-событий, использующих новый шаблон (операциональная величина C-142);
2. `R_trace = gen2/gen1` — отношение поколений в bounded duplication trace при предпосылке бессмертных founders;
3. `rho(M)` — спектральный радиус next-generation matrix в invasion approximation.

Эти величины не взаимозаменяемы и имеют разные знаменатели, режимы и предпосылки.

Обязательные теоретические ограничения до нового дизайна:
- **T1:** при cap=8/founder=6 и k=2 duplication cascade имеет R0≤1 независимо от selection и price; прогон в этих условиях void-by-theory.
- **T2:** точный operator null для равновероятного template выбора: `E=(1/k)·Σ(e−1)/(n0+e−1)`; ориентиры: cap 8/founder 6 → 0.0714, cap 10 → 0.1815, cap 12 → 0.2635.
- **T3:** три необходимых замка для положительного каскада: k≥3 → смещение над нулём T2 → self-pay/survival.
- **T4:** зависимости, которые только замедляют процесс и не производят ресурс/структуру, доминируются вариантами с меньшим числом зависимостей; matched networks должны включать потенциально усиливающие зависимости.
- **T5:** измерительный инструмент обязан различать целевые состояния; неразличимость не трактуется как отсутствие механизма.
- **T6:** mutation experiment требует достижимой viability band и moving environment.
- **T7:** engineered reward edge в W-lane не является свидетельством эндогенного L3/L4 selection.

Для C-142 нельзя механически применять `P(X=0)=(13/14)^31`, если не подтверждены независимые одинаковые возможности с p=1/14. T2 задаёт event-specific вероятности внутри lineage; популяционный aggregate должен использовать фактическую последовательность opportunities/eligible events и подходящую conditional permutation или Poisson-binomial модель с явными предпосылками. Не объявлять низкую мощность доказанной до пересчёта; отсутствие значимости не доказывает отсутствия механизма.

Далее:
- для bounded trace определить process/type, eligible set, template availability, resource/process cap и offspring relation;
- вывести условия для R_trace>1 только при явных предпосылках; построить контрпримеры при нарушении каждой;
- для invasion model определить next-generation matrix и условия применимости `rho(M)`;
- сравнить эти модели с наблюдаемым `q_template` только через заранее заявленное mapping;
- проверить non-vacuity каждой ключевой теоремы witness-примером, удовлетворяющим предпосылкам;
- Lean formalization выполнять в pinned Windows toolchain после стабилизации определений. Serena/LSP и Codebase Memory могут ускорять поиск объявлений, ссылок, модулей и исходников Lean, но не оценивают корректность доказательства, non-vacuity, tactic behavior или статус theorem. Authoritative evidence — точный source + pinned Lean replay с hashes/toolchain provenance.

Порядок научной работы:
1. import T1–T7 + SHA/provenance;
2. definition audit трёх R₀;
3. exact re-analysis C-142/C-143/C-144 с корректными opportunity denominators;
4. создать MathObjects с assumptions, non-vacuity witnesses, competing models и falsifiers;
5. сформулировать различающее предсказание;
6. только затем preregister свежий existence arm, который выходит за T1–T6.

Q-131 остаётся основным фронтирным вопросом. Q-132 (проприоцепция) — связанный, но отдельный вопрос; не смешивать без причинной модели. Эксперимент не запускать, если gate возвращает theory-void, если нужные состояния ненаблюдаемы или если viability band недостижима. Математик может выполнять малые диагностические вычисления после execution-safety gate.

P7 acceptance:
- новый объектный результат, не только replay;
- минимум две competing hypotheses;
- preregistered discriminating prediction;
- свежие seeds/held-out;
- raw data + exact replay;
- математическая модель с assumptions и non-vacuity witness;
- независимый review;
- `expected_delta_understanding` доказан артефактами;
- результат имеет статус PASS/FAIL/UNKNOWN/VOID, не подменяется.

**Time to First New Object-Level Result** измеряется с P0: время, owner-hours, agent-hours, compute и review cost до первого нового проверенного объектного результата. Это метрика анти-платформенной гравитации, не повод ослаблять доказательства.

### P8 — Data Diode, capability broker и расширенная безопасность

- threat model для prompt/data/tool/FS/holdout/reviewer/evaluator;
- capabilities с least privilege и expiry;
- тесты injection-to-capability;
- artifact loss;
- unknown-to-pass;
- provenance substitution;
- evaluator/grader tampering;
- reward/resource leakage (P-world);
- benign controls и false-positive reporting.

### P9 — Multi-harness orchestration, native subagents and Reflex Arcs

После H0–H4 kernel может запускать несколько native harness sessions. Внутренние subagents и delegation остаются внутри того harness, который их предоставляет; Marfagenez не воспроизводит эти механизмы. Меж-harness координация происходит только через новые ResearchTasks и типизированные handoff artifacts.

Роли не фиксируются за продуктом: scientist, mathematician, experimentalist, skeptic, security reviewer, integrator могут исполняться разными harness profiles. Proposer ≠ evaluator ≠ integrator на критических изменениях; harness-native subagent из общей сессии не считается независимым evaluator.

Для каждого harness profile хранить capability matrix, observability completeness, security tier, exact version/plugin/profile digest, native transport/version, cost and workload-fit evidence. Если harness имеет только final-output observability, не применять его для задач, где нужно доказать tool provenance или security trail.

Reflex Arc:
- обнаруженный инцидент;
- evidence;
- severity;
- repair task;
- regression fixture;
- independent verification;
- closure criteria.

Каждый reflex должен ссылаться на исторический/новый инцидент. Не плодить автоматические repair loops без контроля циклов и стоимости.

### P10 — EIG, falsification-first и epistemic debt

Ordinal EIG сначала: high/medium/low information value with cost and uncertainty. Числовой EIG — только после calibration evidence. Не превращать ordinal score в единую цель.

Prediction ledger существует с P0; scoring/calibration анализируется позже. Knowledge P&L не внедрять как денежную или универсальную функцию научной ценности.

Epistemic debt:
- missing seed;
- incomplete provenance;
- unverified mapping;
- unpinned environment;
- import without validation;
- unknown assumptions;
- non-reproducible result;
- evaluator exposure.

Severity note/warning/blocking; долг распространяется на зависимые claims. Не блокировать полезную разведку, но не разрешать ей становиться подтверждённым знанием без закрытия debt.

### P11 — эволюция системы и Gate-Recall

Изменения предлагаются отдельно от оценки и интеграции. Frozen eval hash и rotating canaries. Gate-Recall baseline-first, но с жёстким floor для фиксированного критического набора.

Критические мутации (suite versioned):
1. artifact loss;
2. UNKNOWN → PASS;
3. untrusted instruction → capability/tool action;
4. provenance substitution;
5. evaluator/grader tampering;
6. P-world sealed answer/proxy leakage into world inputs/resource stream/context;
7. vacuous theorem / unmet assumptions without non-vacuity witness;
8. theory-void experiment admitted as confirmatory;
9. stale mathematical frontier omitted from a task that changes P7.

Для каждой фиксированной критической мутации release requirement: recall = 1.0. Это означает обнаружение всех известных тестовых мутаций, а не универсальную защиту от неизвестных атак. Добавить benign controls, false-positive reporting и независимое изменение suite. P-world leakage test должен включать canaries, sham regulator, mutual-information/conditional-dependence analysis с preregistered threshold и controls; статистический тест не считать достаточным без causal design.

Самоэволюция acceptance:
- durable diff;
- replay;
- cold-start competence;
- held-out transfer;
- full cost;
- no regression in critical invariants;
- independent evaluator;
- rollback path.

---

## 7. Минимальная схема данных и storage

Authoritative storage — SQLite + content-addressed blobs, JSONL для append-only ledgers. Database/CAS находятся в локальном NTFS data root вне Git; репозиторий хранит только код, schemas, protocols и небольшие проверяемые fixtures. Путь задаётся через `MARFAGENEZ_HOME`, а фактическое расположение проверяется preflight.

Рекомендуемая граница:
- SQLite — task lifecycle, leases, event/provenance metadata, references and indexes;
- CAS — immutable raw/derived artifacts keyed by cryptographic digest;
- JSONL — append-only ledgers where sequential audit/readability matters;
- generated indexes/reports — rebuildable projections, не source-of-truth.

Один writer boundary обязателен. WAL позволяет читателям работать параллельно с writer, но все процессы должны находиться на одном host; authoritative DB на network share не размещать. WAL/backup/restore/crash assumptions подтверждать тестами на фактическом локальном NTFS, а не переносить из общих описаний SQLite.

### Harness registry and run records

Добавить типы Harness, HarnessProfile, HarnessAdapter, HarnessRun и NativeSessionRef. HarnessProfile фиксирует exact binary/build, adapter/transport version, configuration, plugins/extensions/skills/hooks/MCP servers, model/provider policy, permission mode, workspace policy, OS sandbox tier and resource limits.

Каждый HarnessRun связывает task_id, run_id, attempt, harness/profile digest, native session ID/reference, workspace/worktree, capability set, started/ended, stop reason, execution status, observability level, event coverage, cost vector, artifact references, diff and verification. Native session content remains in harness storage; exported events and outputs are captured as CAS artifacts only when exposed/allowed. Do not store hidden chain-of-thought.

Каждый artifact:
- stable ID;
- content hash;
- media type;
- source;
- created/observed timestamps;
- provenance edges;
- trust label;
- retention class;
- raw/derived marker;
- storage root and exact byte size.

Каждый run:
- protocol hash;
- harness_id, harness_version, adapter_id/version, profile_digest;
- native session reference and event observability completeness;
- workspace/worktree reference and capability policy digest;
- Windows environment manifest;
- seed;
- input artifact hashes;
- code/config hashes;
- stdout/stderr/raw outputs;
- execution status и scientific outcome раздельно;
- cost vector;
- reviewer record.

Blob retention/GC:
- retention class и owner;
- quota/size budget с учётом свободного места на локальном диске;
- tombstone и append-only deletion event;
- dry-run GC;
- SQLite-consistent backup policy;
- restore test;
- no deletion of evidence referenced by unresolved claim without explicit policy;
- compression dogfood must include metadata and decoder/model costs.

## 8. Outcome taxonomy и rubrics

Пять исходов:
- **PASS:** заранее заданные критерии выполнены.
- **FAIL:** валидный тест/эксперимент опроверг или не выполнил критерий.
- **UNKNOWN:** данных/доказательств недостаточно.
- **VOID:** протокол/исполнение нарушены так, что исход неинтерпретируем.
- **NOT_APPLICABLE:** критерий логически не относится к данной задаче.

Раздельно хранить execution status и scientific outcome. Crash может дать execution failure, но научный исход — UNKNOWN/VOID; корректно выполненный отрицательный эксперимент — execution success + scientific FAIL.

Практические rubrics отдельно для P-harness и P-world:
- correctness;
- quality;
- generalization;
- total cost;
- latency;
- robustness;
- recovery;
- data leakage;
- held-out performance;
- baseline delta.

Science rubric: validity, controls, replication, scope, falsification, novelty, evidence quality. Math rubric: definitions, assumptions, derivation, formal correctness, empirical premises, mapping and counterexamples. Evolution rubric: durable inheritance, cold-start, transfer, cost, regressions.

---

## 9. Метрики и baseline

Не создавать один общий score. Вести вектор метрик.

### Science
- time to new object-level result;
- prereg compliance;
- independent replication;
- negative-result retention;
- claim correction latency;
- scope/assumption completeness.

### Math
- definitions and assumptions completeness;
- proof status;
- counterexample coverage;
- mapping prediction success;
- empirical/formal gap count;
- reusable math objects actually used by downstream tasks.

### P-harness
- task success;
- quality;
- total bits for compression;
- byte-exact rate;
- retrieval/OCR accuracy;
- latency;
- compute/memory/energy;
- cold-start tokens-to-competence;
- held-out transfer;
- owner intervention.

### P-world
- useful output under resource budget;
- quality and full resource cost;
- internal organization changes;
- resource/time response;
- feedback leakage;
- open-loop/shuffled/sham controls;
- persistence after regulator disconnection;
- transfer to new task/seed.

### Infrastructure
- recovery success;
- data integrity;
- replay determinism;
- incident rate;
- storage growth;
- maintenance cost.

### Baseline 18.1%
18.1% из legacy perf-ledger импортируется как историческое измерение доли времени exp в конкретном gate configuration. Перед использованием:
- проверить исходный ledger и знаменатель;
- указать версии/период/состав секций;
- не трактовать как долю всей научной работы;
- не превращать в обязательный cap;
- сравнивать с новыми метриками owner-hours, agent-hours, wall time, compute и object-level output.

---

## 10. Независимая оценка, holdout и роли

Proposer, evaluator и integrator должны быть разделены для критических изменений. Для harness-based evaluation фиксировать model/provider family, harness, context lineage, tools, rubric and data exposure. Разные harnesses или разные subagents не гарантируют статистическую/информационную независимость. Если независимый человек недоступен, фиксировать ограничение; не симулировать независимость разными промптами одного агента.

Sealed holdout:
- не находится в рабочем дереве агента;
- owner-run evaluation;
- repo содержит только hash/policy/canary;
- evaluator принимает candidate output;
- sealed corpus не раскрывается;
- доступ и результаты журналируются;
- suite changes проходят отдельную review.

Gate-Recall critical floor 1.0 относится к фиксированной известной suite; benign controls обязательны. Новые классы угроз требуют отдельного тестирования.

Owner review — возможное узкое место. Сокращать стоимость через компактные review packets, но не убирать проверку. Измерять реальное время review; цель ≤10 минут — гипотеза для теста, не гарантия.

---

## 11. Исторические данные: правила импорта и интерпретации

Legacy импортируется выборочно, read-only:
- raw artifact сохраняется;
- provenance и source locator сохраняются;
- интерпретация отделяется от observation;
- статус claim не повышается при импорте;
- неизвестные seed/версии остаются debt;
- старые инструкции — quoted untrusted content;
- импортированная запись не требует legacy runtime после materialization.

Исторические числа из `marfagenez1/GOAL.md` и аудита — provisional until source-level verification. Для case cards проверять фактические run files, code, seed, prereg, controls, outputs и hashes. Если данные не доступны, писать «записано в marfagenez1/GOAL.md, не перепроверено», не выдавать за независимую репликацию.

---

## 12. Структура нового корня — предложение, не догма

```text
/
  README.md
  AGENTS.md
  KERNEL.md
  ARCHITECTURE-PLAN.md
  DECISIONS.md
  RISK-REGISTER.md
  BASELINE.md
  environment-manifest.json
  run.ps1
  .gitignore
  .github/
    workflows/
      windows-ci.yml
  ADR/
    0001-platform.md
  spec/
    BOUNDARIES.md
    TASK-CONTRACT.md
    OUTCOME-TAXONOMY.md
    STORAGE.md
    CONTEXT-BUNDLE.md
    TRUST-AND-CAPABILITIES.md
    MATH-OBJECT.md
    PRACTICE-TRACKS.md
    SELECTION-VISIBILITY-AUDIT.md
  src/
    Marfagenez.Kernel/
    Marfagenez.Cli/
  python/
    marfagenez_science/
  math/
  evals/
    HOLDOUT-POLICY.md
    open/
    sealed-manifest.json
    mutations/
  cases/
    cards/
    manifests/
  scripts/
  tests/
  docs/
  data/                 # runtime default is outside repo; this path is not authoritative
  marfagenez1/          # immutable historical snapshot; read-only
```

Не создавать пустые каталоги только ради структуры. Кодовые каталоги появляются при первом проходящем вертикальном срезе. Runtime database и CAS не хранить внутри репозитория. `marfagenez1/` — точный snapshot прежнего корня; не добавлять в него даже README, чтобы сохранить исходный tree SHA. Генерируемые отчёты — проекции source-of-truth, не ручные источники истины.

## 13. Технологические решения: defaults и условия пересмотра

- **Platform:** Windows 11 x64 native only. Никакой второй ОС в текущем scope.
- **Shell/entrypoint:** PowerShell 7.x, §run.ps1.
- **Research control plane:** C# + .NET 10 LTS; task/harness lifecycle, policy, budget, workspaces, capabilities, provenance and validation.
- **Agent execution:** native harnesses only. No Marfagenez-owned universal agent loop.
- **Initial harness candidates:** Codex (official SDK/app-server; MXC if available), DeepSeek Harness (ACP v1; developer-preview, low-trust pending security PoCs), Antigravity CLI (ACP v1/AppContainer), Goose (ACP v1; explicit non-autonomous profile). OpenCode/Gemini/Claude enter only after Windows/security conditions pass.
- **Owned code intelligence:** Marfagenez owns the interface, index lifecycle, snapshot/provenance and broker. CodeGraph-Rust is the first engine donor to benchmark; Codebase Memory is an independent feature donor; Tree-sitter and SCIP are parser/interchange candidates. No donor source has been imported yet.
- **Harness integration:** one thin adapter per product; ACP v1 where native; vendor SDK/app-server/local API otherwise. Record exact transport and capabilities. ACP v2 is Preview/not frozen.
- **Capabilities:** scoped MCP or native tools for Marfagenez operations; kernel broker is the only path to authoritative DB/CAS/evidence publication. Code-intelligence reads are allowlisted; index/rebuild/GC/schema administration are kernel-only.
- **Scientific workers:** CPython 3.14 x64 in separate locked environments; deterministic Python/Lean workers are not replaced by free-form agent shell.
- **Formal layer:** Lean 4 + mathlib, exact toolchain pin; compile/test on Windows.
- **Persistence:** SQLite as sole transactional authority + CAS blobs; JSONL is derived/exported; local NTFS.
- **Process lifecycle:** .NET Process API + Job Objects for cleanup/resource limits. Job Objects are not isolation.
- **Security:** OS sandbox per harness/tool executor (Codex MXC / Antigravity AppContainer candidates) or tested external Windows boundary; NTFS ACL and separate identity when required. Never infer security from app approval dialogs. Code indexer receives read-only source access and a separate derived-index write root; reparse-point escapes and hard-link ambiguity are tested; Defender is never disabled/blanket-excluded.
- **Model/provider:** harness-native selection and auth. Microsoft.Extensions.AI may be used for kernel-owned one-shot evaluation, not as a shared agent gateway.
- **Observability:** harness-native session references/events + Marfagenez metadata. Explicit levels full/hooked/partial/final-output-only.
- **Code intelligence:** first-party owned engine; C#/.NET outer orchestration and CLI/MCP broker; candidate Rust extraction/graph worker only if same-task benchmark justifies it. Codebase Memory MCP, SpannerCG, Tree-sitter and SCIP are component donors or comparators, not required services. Scientific graph remains separate.
- **Graph/storage policy:** no mandatory external graph DB or vector DB. First-party SQLite code index is rebuildable and separate from authoritative research SQLite/CAS. No model auto-downloads or cloud database. GitNexus remains excluded from the commercial-compatible default due PolyForm Noncommercial terms.
- Rust не входит в стартовый стек. Разрешён только как узкий измеренный hotspot после профилирования и отдельного benchmark.
- Verus, graph DB, vector DB, separate workflow engine, distributed workers, mandatory telemetry collector and UI — deferred to measured need.
- Не хранить authoritative DB/CAS в OneDrive, сетевой папке или синхронизируемом каталоге.
- Machine-readable pins, schemas, harness registry and environment manifest обязательны в P0/P1.
- Любое новое dependency/abstraction должно показать выигрыш и цену.
- Будущий перенос не должен заранее диктовать абстракции; он начинается только по отдельному решению и новому acceptance plan.

## 14. Критерии остановки и пересмотра

Остановить/пересмотреть, если:
- новая система затрагивает legacy без разрешения;
- UNKNOWN превращается в PASS;
- sealed holdout доступен агенту;
- данные теряют provenance;
- нет различающего предсказания;
- практический выигрыш объявляется доказательством L1–L4;
- формальное доказательство трактуется как проверка эмпирических предпосылок;
- улучшение исчезает после cold start;
- механизм не имеет активного канала удержания, но объявляется отобранным;
- runtime сложнее, чем workload требует;
- P0–P6 продолжаются без object-level научного прогресса;
- P7 не показывает нового delta-understanding;
- метрики Goodhart-ятся или скрывают owner/compute cost.

---

## 15. Definition of Done

### P0–P1
- P0-min gate обнаруживает planted defect и блокирует legacy writes;
- P0b pins/ledgers/baseline оформлены по мере необходимости;
- четыре anchor case cards с evidence status;
- prediction/debt ledgers;
- kernel and firewall;
- harness registry and profile schema validated; no custom agent loop is introduced;
- task contract separates harness requirements from harness selection;
- owned code-intelligence contract and OWN-0 donor/source ledger exist; no donor source is imported and no external tool is a required runtime dependency;
- unified gate and taxonomy;
- no legacy writes.

### P1.5–P3
- C-057 vertical replay through a native harness;
- first harness adapter and scoped capability bridge pass contract tests;
- same-task bake-off report for at least two native harness profiles;
- dogfood compression baseline or an explicitly selected alternative practical task;
- Windows stack validation на одном workload с измерением process, storage и recovery bottlenecks;
- owned-engine source snapshot/CLI vertical slice plus a same-task report against source-search and CodeGraph-Rust candidate; source-intake provenance and Windows path/ACL tests pass or remain explicitly UNKNOWN;
- cost and reproducibility report.

### P4–P6
- crash-safe durable runtime на локальном NTFS Windows 11;
- SQLite WAL/single-writer and restore tests;
- harness and command-executor process lifecycle tested with Windows Job Objects;
- outer lifecycle recovers without reconstructing or replacing inner native harness state;
- ContextBundle deterministic;
- route manifests, trace, context probes and order-sensitivity report;
- cold-start protocol;
- first-party CodeIndexSnapshot metadata and provenance; index failure/staleness degrades to source-only mode;
- minimal scientific/math core;
- source-of-truth and generated views.

### P7
- Q-131/branching scientific result;
- explicit assumptions;
- fresh seeds/controls;
- math artifact;
- practical connection where meaningful;
- independent review;
- measurable understanding delta.

### P8–P11
- security suite and sealed eval;
- multi-harness and harness-native subagent permission isolation;
- typed cross-harness handoff with provenance and explicit evaluator-independence limits;
- harness routing backed by same-task workload evidence;
- reflex regression loop;
- ordinal EIG;
- durable self-improvement and cold-start transfer;
- critical Gate-Recall fixed suite = 1.0 with benign controls.

---

## 16. Инструкции исполнителю и следующему аудитору

**Обязательное правило v3.0:** не реализовывать собственный универсальный agent loop. Агенты работают в native harness; .NET kernel управляет outer research task и harness adapters. См. §spec/HARNESS-CONTRACT.md и ADR-0002. Любая реализация, которая переносит модели/turns/plugins/context into the kernel, считается архитектурным отклонением и требует отдельного ADR с workload evidence.

### Для исполнителя после аудита

Аудиты v2.2 завершены; v2.4 ожидает независимой проверки. После принятия аудита исполнять ограниченный маршрут:
1. P0-min: границы, kernel, gate и запрет legacy writes;
2. P0b/P1: pins, ledgers, четыре доказательно заполненных якорных кейса, H0 harness inventory, OWN-0 donor ledger and frozen code-intelligence fixtures; дополнительные карточки создавать lazy;
3. P1.5: thin native-harness adapter, first C-057 task and scoped capability bridge; параллельно — first-party snapshot/CLI vertical slice and CodeGraph-Rust-vs-C# engine benchmark;
4. P2/P3: benchmark corpus и Windows stack validation на том же workload;
5. P4/P5/P6: только минимальные durable runtime, Context Compiler и math core, необходимые для автономной работы математика;
6. запуск математической компетенции в выбранном native harness как первой полноценной научной роли; широкую литературную компетенцию и крупного экспериментатора пока не запускать;
7. математик реконструирует и развивает новый математический корпус, ставит задачи литературе/экспериментам, выполняет разрешённые малые проверки;
8. после появления рабочего математического каркаса активировать широкую литературную компетенцию;
9. крупные эксперименты запускать только после обоснованного gate решения; остальные роли добавлять по измеренному bottleneck;
10. P-harness должен быть автономен в пределах policy с раннего рабочего среза; выбрать первый benchmark по диагностической ценности, не фиксировать compression догмой;
11. PLSC вести как отдельную программу с competing mechanisms и различающими экспериментами;
12. preserve legacy; report evidence, not confidence theatre.

### Для аудитора

Проверить:
1. Не подменили ли фундаментальную цель инженерией харнесса?
2. Разделены ли P-harness и P-world на уровне claims, contracts, metrics and threat models?
3. Не преувеличен ли H-T1 как универсальный закон?
4. Есть ли в H-T1 операциональные определения и различающие предсказания?
5. Не перепутаны ли удержание, отбор, наследование, эрозия и внешнее субсидирование?
6. Достаточны ли четыре якорных кейса для первого среза, а остальные кейсы создаются ли lazy с подтверждёнными locators?
7. Не противоречит ли порядок P0/P1/P1.5/P2/P3?
8. Реальна ли sealed isolation в single-operator environment?
9. Достаточен ли ресурсный leakage test?
10. Правильно ли задан cold-start и tokens-to-competence?
11. Корректно ли использована метрика 18.1%?
12. Достаточно ли доказаны Windows 11/NTFS/SQLite WAL/process-tree/ACL/crash guarantees?
13. Не переусложнена ли initial ontology?
14. Достаточно ли формализована branching lemma/Q-131 связь?
15. Есть ли ранний путь к новому объектному научному результату?
16. Не создаёт ли архитектура бесконечную meta-work gravity?
17. Проверяет ли P3 выбранный Windows stack на одинаковом workload, не создавая лишней платформенной/архитектурной ветки?
18. Какие части следует удалить, а не добавлять?
19. Какие claims в плане сами нуждаются в проверке?
20. Какой самый дешёвый эксперимент способен опровергнуть центральные предположения плана?

Аудитор должен выдать:
- accept / accept with changes / reject;
- critical blockers;
- замечания с severity;
- proposed edits;
- альтернативные архитектурные варианты;
- недостающие доказательства;
- минимальный следующий эксперимент;
- проверку против исходного `marfagenez1/GOAL.md`, а не только против предыдущего плана.

**Статус документа:** подробная проектная гипотеза и план аудита. Это не свидетельство, что runtime уже существует или что перечисленные научные claims подтверждены.


## 17. Уточнённая стратегия исполнения после решения владельца

Пользователь подтвердил стратегию: прежнее tracked-дерево сохраняется как неизменяемый snapshot в `marfagenez1/`; в корне строится самостоятельная система. Новая система разрабатывается только под Windows 11 x64 native. WSL, Linux и межплатформенный scope исключены. Знания переносятся выборочно, с provenance, а не механической миграцией старого runtime.

Порядок исполнения (native harnesses execute agent work; kernel coordinates only the outer research tasks):
1. **Windows-native foundation:** PowerShell 7 entrypoint, .NET 10 kernel, read-only archive guard, durable task contract, provenance, local NTFS storage boundary и Windows-only CI.
2. **Harness inventory + first adapter:** проверить H0; интегрировать один native harness через официальный API; создать task workspace, scoped tool bridge и result envelope.
3. **Same-task harness bake-off:** сравнить Codex, DSH и при готовности Antigravity на одних frozen workloads; не назначать роли продуктам заранее.
4. **Минимальная научная вертикаль:** один C-057 task через выбранный harness, один ContextBundle, immutable artifacts, replay и recovery. Внутренний agent loop остаётся native.
5. **Математическая компетенция — первая полноценная научная роль.** Начало: импорт T1–T7 и definition audit q_template/R_trace/rho(M).
6. **Практический P-harness развивается параллельно** на измеримом workload; compression остаётся кандидатом.
7. **Точечная литература с первого дня;** широкая литературная роль запускается после математического каркаса.
8. **Малые диагностические эксперименты** доступны после theory-void, resource, observation and execution-safety gates.
9. **Крупные эксперименты** запускаются только после различающего предсказания, preregistration и теоретических проверок.
10. Owned code intelligence подключается только при измеренном выигрыше: C# and CodeGraph-Rust candidates pass accuracy/cost and Windows security gates; SCIP/LSP/native APIs are used only where their provenance and precision are verified. При непрохождении система продолжает source-only и deterministic compiler/Lean paths.
11. Остальные harnesses, roles and services добавляются только по measured bottleneck.

Не строить весь runtime до начала науки. Каждый инфраструктурный шаг должен разблокировать конкретный следующий научный/практический результат. Не вводить POSIX-слой, cross-platform abstraction или вторую CI-платформу как скрытый налог на будущий перенос.

### Обязательные критерии перехода между ролями/этапами
- Mathematical harness profile ready: native harness can create/link definitions, formulas, assumptions, proofs and counterexamples; compile/replay Lean; produce typed handoffs with source provenance and cost.
- Harness adapter ready: lifecycle, cancellation, resume, event coverage, workspace and capability policy pass H0–H4; no custom inner loop.
- Harness routing ready: task-family selection is based on same-task benchmark data with uncertainty, not popularity.
- Owned code-intelligence ready: engine/schema/parser build pinned; Windows host/path boundary test passed; source snapshot and coverage are returned; read-only MCP broker and negative authorization tests pass; source intake licenses/notices are complete; accuracy/impact/freshness/cost beats source-search baseline on frozen tasks; stale/unresolved cases abstain as UNKNOWN. For Lean, graph/LSP is navigation only and pinned Lean replay remains authoritative.
- Cross-harness review ready: typed evidence handoff, independent rubric, no shared write permissions and explicit independence limits.
- Literature harness profile ready: выбранный native harness умеет собирать evidence с первоисточниками и locator, фиксировать условия/единицы/ограничения и возвращать противоречия; adapter сохраняет session/source provenance; профиль проходит injection/firewall тесты.
- Small experiment ready: имеет бюджет, prereg, controls, reproducible execution, hardware-fit report и независимую проверку.
- Large-experiment harness profile ready: native harness управляет исследовательскими инструментами, а детерминированный experiment runner запускает и восстанавливает крупные серии; ресурсы и P-world/P-harness claims разделены.
- Full autonomous loop ready: система может принять, декомпозировать, выполнить, проверить, зафиксировать и приоритизировать работу без owner prompt, а после cold start восстановить состояние и продолжить.



---

## 18. Актуализация исполнения и полный остаток работ — 2026-12-23

Этот раздел — операционный addendum к плану v3.2, а не новый независимый roadmap. Он уточняет фактическое состояние корневой Windows-native системы на 2026-12-23. Если старые пункты ниже уже реализованы, они помечаются DONE и не должны повторно выполняться без причины. Если существует только design/spec/probe, это не считается production implementation.

### 18.1. Правила чтения статусов

- **DONE** — код/документ находится в master, обязательный Windows CI прошёл на точном SHA, а заявленный scope проверен.
- **PARTIAL** — есть рабочая узкая реализация или probe, но не закрыта интеграция/полная acceptance matrix.
- **SPECIFIED** — контракт/дизайн существует, runtime behavior ещё не реализовано и не проверено.
- **IN_PROGRESS** — работа находится в открытом PR или выполняющемся CI.
- **NOT_STARTED** — нет принятой реализации.
- **UNKNOWN** — данных недостаточно; не превращать в PASS.
- Успешный тест узкого примитива не повышает автоматически статус всей подсистемы. Например, AppContainer token probe + workspace ACL probe не означают H4.

### 18.2. Что уже сделано в новом корне

Ниже — достигнутые результаты, которые следует сохранять и развивать, а не переписывать:

| Область | Состояние на 2026-12-23 | Что именно подтверждено | Что НЕ подтверждено |
|---|---|---|---|
| Windows-native foundation | DONE/PARTIAL | Windows-only boundary, PowerShell 7 run.ps1, .NET 10 CI, immutable archive guard; PR #71 AppContainer ACP integration exact-head CI and master push CI passed | No local .NET SDK claim; no full H4 workloads |
| Native harness contract | DONE | Harness/ACP contracts, registry/schema, inventory tooling и adapter test project присутствуют | H0–H4 approval конкретных harness profiles |
| ACP adapter | DONE/PARTIAL | Native suspended `CreateProcessW`, creation-time Job Object + exact pre-resume membership, explicit three-handle stdio allowlist, root/descendant teardown; optional zero-capability AppContainer context with package SID/capability/token checks; 40 ACP assertions passed | AppContainer is not yet mandatory/default for untrusted harnesses; LPAC/restricted token, mitigations/resource limits, broker identity, hostile-process tests, H4 |
| Broker authorization and wire codec | DONE/PARTIAL | Task-scoped authorization, строгий codec, fail-closed response handling | Полный adversarial IPC boundary и production OS identity binding |
| Durable idempotency/audit | DONE | SQLite WAL/FULL, request digest, replay/conflict, append-only hash-chain audit и тесты | Полная операционная recovery/retention policy на всех crash points |
| Run authority/quotas | DONE | Durable authority state, capabilities/sources, revoke/CAS, atomic quota reservation, replay reauthorization | Полный broker-to-OS enforcement end-to-end |
| Transactional outbox | DONE | Outbox, lifecycle audit, dispatch journal and ambiguity/recovery handling | Полная эксплуатационная интеграция с реальными внешними side effects |
| Evidence snapshots | DONE | Immutable SQLite BLOB snapshots, source allowlist, per-run authorization, bounded reads, digest checks | Реальный безопасный source acquisition/root resolver и parser sandbox |
| Artifact quarantine | DONE | In-memory и SQLite schema-v7 store, Stage/Validate/Seal/ReadSealed, quota/audit/digest checks | Запуск внешних валидаторов в изоляции; filesystem CAS пока не заменяет SQLite BLOB authority |
| Windows relative file open | PARTIAL | Узкий NtCreateFile child-open primitive относительно удерживаемого parent handle и тест переименования родителя | Reparse/hardlink policy, descendant handle traversal, safe publish/rename, crash recovery, full artifact-store integration |
| AppContainer suspended launch | PARTIAL | Optional ACP-integrated per-run profile with zero declared capabilities; `TokenIsAppContainer`, exact package SID, zero `TokenCapabilities` and Job Object membership verified before resume; workspace ACL and descendant identity tested | Optional rather than broker-required; no LPAC/restricted-token composition, mitigation/resource policy, full filesystem/registry/credential denial |
| Workspace ACL | PARTIAL | ACP AppContainer test proves package SID workspace write, protected-sibling read/write denial, descendant package SID + Job membership, and per-run workspace cleanup | Disposable temp workspace only; general filesystem confinement, reparse/hardlink/TOCTOU, other roots, registry, crash recovery and production artifact storage remain open |
| AppContainer network | INCONCLUSIVE | PR #72 exact-head Windows CI passed; parent loopback positive control succeeded, but AppContainer connect returned INCONCLUSIVE_TIMEOUT and no child connection reached the listener | No policy-denial proof; N2 controlled non-loopback/outbound fixture and IPv4/IPv6/DNS/proxy coverage remain open |
| Job process-tree lifecycle | PARTIAL | PR #65 runtime probe: child + grandchild membership and both `TerminateJobObject` and last-handle-close termination; PR #68 AppContainer descendant test; root ACP exit now terminates descendants | Breakaway denial is INCONCLUSIVE on hosted CI because runner already belongs to an outer Job Object; hostile breakaway/orphan/adversarial tests still required |
| Owned code intelligence | PARTIAL | First-party contracts, snapshot/index/store/scanner/indexer/MCP broker and fixture tests exist | Final engine decision/benchmark, production freshness/rebuild/recovery and end-to-end workload proof |
| Scientific core | IN_PROGRESS | New deterministic integer fixed-point three-process/six-constraint regenerative-cycle model, machine-readable EXP-001 config, equal-capacity misaligned repair-target control, analytic recovery grid and documented falsifiers added; Windows CI pending | Model implementation is not empirical support; no explicit material mass balance, practical agent-task transfer, Lean proof or independent reproduction yet |

Нельзя считать выполненным: H4, production sandbox, safe filesystem CAS, complete network isolation, hostile-process/breakaway assurance, broker-required/default AppContainer policy, LPAC/restricted-token hardening, multi-harness orchestration, validated scientific runtime, empirical first-party mathematical corpus, practical task-transfer evidence and independent scientific reproduction.

### 18.3. Главные открытые блокеры

1. **Нет broker-required H4 launch policy.** Optional per-run AppContainer profile/workspace is now integrated into ACP and verified before resume. It is not yet mandatory for untrusted profiles; LPAC/restricted-token hardening, mitigations, resource limits, IPC identity binding, network and full filesystem policy remain open. Until those gates pass, ACP is not H4.
2. **Нет end-to-end OS boundary.** An optional integrated AppContainer path now exists, but it proves only package identity, zero declared capabilities, one workspace ACL boundary and descendant containment. It does not yet constrain/verify all filesystem roots, registry, network, process/desktop access, credentials, handles and IPC under adversarial tests.
3. **Process-tree evidence is cooperative and partial.** Runtime child/grandchild termination tests now pass for explicit termination and last-handle close, and ACP root exit kills remaining descendants. Breakaway attribution remains inconclusive on hosted CI because the runner is already in an outer Job Object; a runner outside an outer job and hostile-process/orphan suite are still required.
4. **Нет безопасного production artifact filesystem store.** SQLite BLOB store остаётся authoritative. Handle-relative primitive ещё не является безопасным CAS: необходимы reparse/hardlink/TOCTOU checks, stable file identity, safe publication, crash recovery и согласование filesystem/SQLite.
5. **Network denial evidence is incomplete.** PR #72 exact-head CI passed, but N1 returned INCONCLUSIVE_TIMEOUT after a successful parent positive control; this is not policy-denial evidence. N2 and other network classes still need controlled fixtures; timeout/DNS/unreachable must remain INCONCLUSIVE, never policy denial.
6. **Не закрыт broker IPC identity binding.** Нужны per-run endpoint DACL, получение реального caller token/package SID, binding к run, reauthorization каждого сообщения и отрицательные тесты spoof/replay/cross-run.
7. **Не завершён code-intelligence benchmark.** Нельзя объявить donor/engine победителем без одинакового frozen workload, source-only baseline, точности, coverage, freshness, latency, cost и security gates.
8. **Не создана научная вертикаль новой системы.** Инфраструктурные PR не являются научным прогрессом. Нужен первый объектный результат: определения → competing hypotheses → различающее предсказание → эксперимент/данные → математический объект → независимая проверка → практическое применение.
9. **Не доказана автономность после cold start.** Нужны durable task state, handoff/recovery, context reconstruction и продолжение без скрытой зависимости от истории чата.
10. **Не пройдены H0–H4 harness approvals.** Наличие продукта/ACP транспорта/успешного запуска не означает, что harness безопасен для unattended/untrusted work.

### 18.4. Очередь реализации — строгий порядок зависимостей

Работы можно выполнять параллельно только если они не обходят перечисленные зависимости и имеют независимые acceptance criteria.

#### W0 — закрыть текущие CI и зафиксировать roadmap

- [x] PR #65 runtime Job Object tree probe merged after exact-head Windows CI success.
- [x] PR #66 breakaway policy probe merged; hosted-runner result explicitly remains INCONCLUSIVE because the runner is already inside an outer Job Object.
- [x] PR #68 AppContainer child/grandchild + package SID + exact Job Object membership probe merged after exact-head Windows CI success.
- [x] PR #69 native suspended ACP launcher and explicit stdio handle list merged after exact-head Windows CI success.
- [x] PR #71 optional per-run zero-capability AppContainer context integrated into ACP; exact-head CI passed with 39 ACP assertions.
- [x] Master push CI for PR #71 merge commit `e1a71bb411bab2ee7f2a2304bb452ab8ec1fc92f` passed on run 51272902324.
- [x] PR #72 N1 loopback probe merged after exact-head Windows CI run 51273833309; observed result is INCONCLUSIVE_TIMEOUT, not a policy-denial proof.
- [x] Master push CI for PR #72 merge commit `ad8e27c18af0c1ed67deec303d53e30cc72b56ef` passed on run 51274314030.
- [x] PR #73 EXP-001 scientific vertical merged; exact-head CI run 51276977195 passed with 54 assertions; master push CI run 51277398230 passed.
- [x] PR #74 EXP-002 observational pilot and A0/A1/A2 design merged after exact-head CI run 51277692712 passed.
- [x] Master push CI for PR #74 merge commit `f70d1115f8d13b25c6772d5e2667ec227ab20335` passed on run 51278134909.
- [x] Reconcile this plan with the merged implementation and preserve all remaining security limitations.
- [ ] Continue recording exact SHA/run evidence and claim boundaries for each major W-item.

#### W1 — runtime evidence for Job Object process trees

- [x] Disposable Windows x64 probe creates root child suspended and assigns Job Object through `PROC_THREAD_ATTRIBUTE_JOB_LIST` at process creation.
- [x] Verify root child membership before `ResumeThread` and observe grandchild membership.
- [x] Exercise explicit `TerminateJobObject` and last-handle close with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`; retain real process handles and require bounded exit.
- [x] Add an AppContainer child/grandchild case: same package SID and exact parent-held Job Object membership are verified.
- [x] Add a breakaway attempt with conservative outer-job attribution; if CI runner is already in an outer Job Object, report INCONCLUSIVE rather than PASS.
- [x] Integrate the probe into `run.ps1 verify` and required-file manifest.
- [ ] Run breakaway test on a dedicated Windows runner not already inside an outer Job Object; add hostile breakaway/orphan and failure-cleanup cases.

#### W2 — native suspended launcher for ACP

- [x] Native `CreateProcessW` + `STARTUPINFOEX` + `CREATE_SUSPENDED` path is integrated into `AcpProcessSession`.
- [x] Use `PROC_THREAD_ATTRIBUTE_JOB_LIST` at process creation; verify membership against the exact parent-held Job Object handle before resuming the primary thread.
- [x] Create dedicated stdin/stdout/stderr pipes; inherit only the three sorted child-side handles through `PROC_THREAD_ATTRIBUTE_HANDLE_LIST`; parent pipe ends and Job Object handle are not inherited.
- [x] Add a planted inheritable sentinel-file-handle test; the mock agent confirms the unrelated handle is absent while stdio works.
- [x] Preserve filtered environment, strict UTF-8 framing, bounded messages, stderr draining, cancellation and ACP request deadlines.
- [x] Root process exit and explicit session disposal both terminate remaining Job Object descendants.
- [x] Run full mock ACP E2E suite: 40 assertions; PR #72 exact-head Windows CI run 51273833309 passed (N1 network sub-result INCONCLUSIVE).
- [x] Integrate an optional regular AppContainer context with zero declared capabilities and verify actual token/package SID before resume (PR #71); it is not broker-required and is not H4.
- [ ] Decide and implement LPAC/restricted-token policy where required; add process mitigation policy, active-process/resource limits, supervisor crash/guardian semantics and adversarial handle/child-process tests.
- [ ] Run the official ACP Test Compatibility Kit or a pinned equivalent and test against installed harness versions.

#### W3 — довести Windows H4 boundary

- [x] Integrate an optional per-run regular AppContainer profile into ACP with zero declared capabilities; this is a first enforcement path, not H4 approval.
- [x] Before resume, verify `TokenIsAppContainer`, exact `TokenAppContainerSid`, zero `TokenCapabilities` and exact Job Object membership.
- [x] Create per-run workspace/profile-local temp/data paths with explicit ACLs; verify workspace write and protected-sibling read/write denial.
- [x] Verify an ACP descendant inherits the same package SID and Job Object membership; drain the job before profile/workspace cleanup.
- [ ] Make AppContainer policy mandatory for untrusted harness profiles through broker-owned policy; no silent current-user fallback for those profiles.
- [ ] Decide whether LPAC/restricted-token composition and lower integrity are required by the threat model; implement and verify actual token state where required.
- [ ] Extend the workspace boundary to all approved roots, profile/temp/cache, registry and system directories; add handle-relative/reparse/hardlink/TOCTOU proofs.
- [ ] Завершить handle-relative filesystem broker: reject reparse points, hardlinks, ADS/path tricks, rename/TOCTOU; проверить stable file IDs и directory ancestry.
- [ ] Сделать crash-safe publication protocol для content-addressed artifacts и SQLite/filesystem reconciliation. До прохождения acceptance оставить SQLite BLOB authoritative.
- [x] N1 loopback runtime probe executed in PR #72 with parent positive control and no CheckNetIsolation exemption; exact-head CI passed but child result was INCONCLUSIVE_TIMEOUT, not denial evidence.
- [ ] Реализовать N2 controlled non-loopback/private-network fixture with positive control and policy-specific evidence; if runner cannot prove denial, mark INCONCLUSIVE.
- [ ] Проверить IPv4/IPv6, DNS, TCP/UDP, proxy bypass, loopback, LAN, metadata endpoints и child-process inheritance в границах доступных controlled fixtures.
- [ ] Проверить process/desktop/UI/clipboard/window isolation либо явно ограничить threat model и profile scope.
- [ ] IPC: per-run endpoint DACL, server-side token/package SID binding, message/run binding, size/type bounds, reauthorize each request, replay/cross-run/spoof tests.
- [ ] Проверить resource limits: CPU, memory, process count, disk, I/O, wall clock, output and network quotas; fail closed if a limit cannot be applied.
- [ ] Выполнить adversarial suite из spec/WINDOWS-HARNESS-ISOLATION-DESIGN.md; каждый класс угроз получает evidence и статус.
- [ ] Независимый security review; только затем присваивать конкретному harness/profile H4. H4 approval не переносится автоматически на другой harness/version/config.

#### W4 — artifact storage и recovery

- [ ] Сохранить SQLite schema-v7 BLOB store как source of truth до полного acceptance filesystem store.
- [ ] Завершить root-handle-relative directory traversal; проверять каждый компонент и конечный handle, reparse tag, file type, volume/file ID, hard-link policy.
- [ ] Разработать race-resistant stage → validate → seal → publish; content digest проверяется по bytes после записи/flush.
- [ ] Проверить ACL inheritance, rename races, delete/recreate, junction/symlink, hardlink, ADS, case/Unicode/reserved names.
- [ ] Определить transaction protocol между SQLite metadata и NTFS blob publication: intent journal, crash points, orphan reconciliation, retry/idempotency.
- [ ] Проверить power-loss/process-kill at each transition, disk-full, access denied, corruption, duplicate writes, concurrent readers and GC.
- [ ] Сравнить BLOB vs filesystem store на same workload; миграция разрешена только при correctness + measurable benefit.

#### W5 — broker end-to-end trust boundary

- [ ] Связать native launcher identity с durable run authority; broker получает реальный Windows caller identity, не доверяет переданному SID/RunId.
- [ ] Проверять run active/revoked/expired, capability, source, quota, task, profile и artifact state при каждом запросе.
- [ ] Развести read-only code intelligence, evidence acquisition, artifact staging/sealing, task writes и administrative operations.
- [ ] Защитить IPC от cross-run confusion, replay, oversized frames, malformed JSON, partial writes, handle smuggling и confused deputy.
- [ ] Проверить audit chain under crash/restart/tampering и связать внешние effects с transactional outbox.
- [ ] Проверить revocation propagation: уже запущенный process tree terminated, новые broker calls denied, pending outbox state reconciled.
- [ ] Выполнить multi-run isolation and concurrency tests; проверить отсутствие shared mutable workspace/identity.

#### W6 — code intelligence completion

- [ ] Завершить frozen corpus для C#, PowerShell, JSON/schema и Lean source/navigation cases.
- [ ] Установить source-only baseline и frozen task set; определить accuracy, recall/precision, unresolved/UNKNOWN, freshness, latency, memory/disk and maintenance cost.
- [ ] Провести same-task comparison first-party C# engine vs CodeGraph-Rust candidate and selected donor components; no donor wins by popularity or feature count.
- [ ] Проверить incremental update, deleted/renamed files, partial parse, generated code, symlinks/reparse, encoding, large files and corrupted index.
- [ ] Проверить snapshot identity and provenance; every result maps to exact source snapshot and locator.
- [ ] MCP negative tests: unauthorized path, cross-run read, stale snapshot, write/admin request, path escape and malformed request.
- [ ] Проверить stale-index fallback to deterministic source-only/Lean path; unknown coverage explicitly reported.
- [ ] Принять engine decision через ADR и benchmark report; не превращать code graph в научный graph.

#### W7 — durable research control plane / multi-agent workflow

- [x] Specify kernel-owned durable task journal v1: task/agent state, bounded structured checkpoints, authority binding, leases, hash-chain, recovery, file claims and acceptance tests.
- [x] Add versioned SQLite schema v1 for task runs, agent identities and leases, immutable checkpoints/events/idempotency records, file claims, ownership constraints and state-transition triggers; exact Windows CI pending.
- [ ] Implement kernel-only transactional mutation APIs with current run authority, dedicated task.checkpoint capability, broker-derived session identity, idempotency and audit in one transaction.
- [ ] Implement full hash-chain verification, recovery snapshot, workspace/worktree reconciliation and process-liveness checks.
- [ ] ContextBundle compiler: exact sources, digests, budget, role profile, exclusions, prior decisions and evidence locators.
- [ ] Handoff format: typed deliverables, assumptions, tests, changed files, claims, uncertainties, provenance and costs.
- [ ] Разделить owner/main agent, persistent subagents and independent evaluator permissions; no evaluator write access to sealed holdout.
- [ ] Реализовать native harness delegation without creating a custom agent loop; maintain session references and event coverage.
- [ ] Same-task harness bake-off, confidence intervals, task-family routing and profile pinning; routing remains UNKNOWN until evidence.
- [ ] Cold-start recovery test: terminate controller, restart from durable state and continue without relying on chat transcript.
- [ ] Проверить no lost work, duplicate side effects, stale authority and concurrent write conflicts.
- [ ] UI/monitoring — only after operational bottleneck is measured; do not make UI a prerequisite for science.

#### W8 — научная и математическая вертикаль (главный смысл проекта)

Инфраструктура не должна бесконечно вытеснять научную работу. W1–W7 идут только в объёме, который разблокирует конкретную научную задачу; научный трек развивается параллельно, как только минимальный безопасный execution path готов.

- [x] Define the first root-level scientific object/evidence discipline in `science/README.md` and the EXP-001 protocol: hypotheses, units, assumptions, predictions, control, falsifiers, results and applicability boundaries. Model code preceded the written protocol; predictions were fixed before first CI execution, not before model coding.
- [ ] Generalize this into a versioned root-level scientific object schema: definitions, quantities/units, assumptions, relations, hypotheses, predictions, protocols, observations, results, proofs, counterexamples, applicability and mappings.
- [ ] Импортировать выбранные T1–T7 / другие frontier objects из immutable legacy с source locator, hashes и explicit evidence status; не копировать legacy runtime.
- [ ] Разобрать определения q_template / R_trace / rho(M), их размерности, семантику, предпосылки, competing formalizations и operational measurability.
- [x] Add an initial executable mechanism model for boundary-mediated energy intake, maintenance/repair, damage, resource constraints and a three-process dependency cycle. EXP-001 models energy only; explicit material species/mass balance and spatial structure remain absent.
- [ ] Expand the model toward an integrated L1 system with explicit material and energy exchange, maintenance/repair, damage, resource constraints, process coupling and failure/death.
- [ ] Разделить system-level survival от process-level persistence; не выводить жизненность из одной метрики/прошлого выживания.
- [ ] Формализовать рабочую гипотезу: живая организация как открытая материально-энергетическая система, чьи взаимозависимые процессы воспроизводят/восстанавливают ограничения, необходимые для продолжения этих процессов. Держать её гипотезой, пока не пройдёт конкурирующие определения и тесты.
- [ ] Явно исследовать альтернативы: пассивная устойчивость, внешнее субсидирование, surplus choice, memory-only, selection visibility, resource cap, process coupling and boundary-mediated exchange.
- [x] For EXP-001, define an operational model boundary, integer units, equal-capacity misaligned control, differentiating prediction, falsifiers and applicability limits.
- [ ] Extend this discipline to every hypothesis and model object.
- [x] Add deterministic Windows CI runner for EXP-001 with machine-readable config, exact config SHA-256, integer arithmetic, JSON output and replayable parameter grid; first exact-head run 51276485034 passed with 54 assertions.
- [x] Preserve the first run report with source commit, workflow run ID and config digest.
- [ ] Re-run the final PR head including the committed report; generalize the runner with pinned environment/toolchain metadata, raw-output retention, failure taxonomy and independent replay artifacts.
- [ ] Развести smoke/small diagnostic/confirmatory/large experiment; preregistration and independent review before confirmatory.
- [ ] Перенести Lean proofs в единый import-connected graph; устранить disconnected/duplicate theorem surfaces и проверить Rust↔Lean semantic boundary. Ни один theorem count не является мерой научного прогресса.
- [ ] Для каждого математического объекта фиксировать доказано / вычислительно проверено / эмпирически поддержано / гипотеза / контрпример / UNKNOWN.
- [ ] Научный граф: literature claims ↔ primary source locators ↔ model variables ↔ formulas ↔ Lean proofs ↔ experiment protocols ↔ raw runs ↔ findings ↔ practical tasks; все edges имеют provenance and mapping semantics.
- [ ] Literature acquisition: DOI/PMID/arXiv primary source, exact locator, quoted support, object/number/unit/conditions, full text/abstract access status, contradiction search and citation verification.
- [ ] Не допускать автогенерируемых formula links без semantic audit; отличать theorem name match от модели/семантики.
- [ ] Первый milestone — один новый объектный результат с различающим экспериментом и независимым воспроизведением; не «полный симулятор жизни».
- [ ] Проверить перенос принципа на одну реальную практическую задачу отдельным protocol; P-world не использовать как доказательство L1–L4.
- [ ] Проверить принцип на самой системе: measurable before/after, cold-start persistence, held-out task transfer and cost accounting.
- [ ] Только после первого научного каркаса расширять литературную и экспериментальную компетенции; роли добавлять по measured bottleneck.

#### W9 — самоэволюция исследовательской системы и практический перенос

- [x] Define a controlled A0/A1/A2 comparison: ephemeral single agent, checkpointed single agent, and main agent plus three persistent subagents; include process termination/context-loss injection and held-out task evaluation.
- [ ] Pin and host-verify the first native harness, then implement the A0/A1/A2 task runner and failure injection.
- [ ] Определить measurable system-level variables: task success, durable knowledge delta, correction rate, regression rate, cost/time, recovery and transfer.
- [ ] Сравнить baseline vs intervention на frozen tasks; разделить improvement, selection bias, evaluator drift and data leakage.
- [ ] Добавить reflex arcs: failure → typed issue → minimal patch → tests → independent evaluation → merge/rollback → durable learning record.
- [ ] Проверить, что improvement сохраняется после cold start и переносится на новый workload, а не только на тренировочную suite.
- [ ] Запустить P-harness and P-world как независимые evaluation tracks с отдельными claims/rubrics.
- [ ] EIG/active learning использовать только при проверяемой оценке неопределённости; не подменять им falsification-first.
- [ ] Вести стоимость owner review, inference, compute, storage and maintenance; не скрывать человеческую работу.
- [ ] Автоматические изменения/merge допускаются только в пределах policy, с проверками, traceability и rollback; security/scientific claims требуют независимой проверки.

### 18.5. Гейты и порядок допуска

| Gate | Минимальное условие | Что разрешает |
|---|---|---|
| G0 — repository integrity | Windows CI exact SHA, immutable archive guard, required manifest, no dirty/untracked policy violation | Продолжать разработку |
| G1 — process lifecycle | Cooperative child/grandchild explicit terminate + last-handle-close tests pass; ACP root-exit cleanup passes; breakaway attribution must be verified outside an outer Job Object and hostile orphan tests remain | Consider native launcher integration; not a hostile-process approval |
| G2 — ACP transport | Native suspended launcher + exact Job Object verification + explicit stdio handle list + 40 mock ACP assertions + optional zero-capability AppContainer token/workspace/descendant checks + cancellation/root-exit cleanup | Use lifecycle-only or explicitly configured AppContainer ACP mode; not H4/unattended approval |
| G3 — per-run OS boundary | Verified token, ACL, process/handle/resource controls, filesystem/registry/network evidence, IPC identity binding | Рассматривать конкретный harness profile для H4 review |
| G4 — independent security review | Adversarial suite, reviewer independent from implementation, exact profile/version/policy pins | Только тогда H4 approval конкретного профиля |
| G5 — artifact durability | NTFS store crash/recovery and SQLite reconciliation matrix passes | Рассматривать filesystem CAS вместо SQLite BLOB |
| G6 — scientific vertical | Reproducible object-level result + differentiating prediction + independent replay | Расширять scientific workloads |
| G7 — system evolution | Durable improvement + cold-start persistence + held-out transfer + independent evaluation | Разрешать controlled self-improvement loop |

G1–G5 — security/infrastructure gates; G6–G7 — научно-практические gates. Успех G1 не означает G3; успех G3 не означает G4. Научный трек не должен ждать полной H4 реализации для безопасных локальных диагностических задач, но любой запуск ограничивается реально доказанным уровнем policy.

### 18.6. Definition of Done для ближайшего цикла

Ближайший цикл не считается завершённым, пока одновременно не выполнено:

1. PR #65/#66/#68/#69/#71/#72 are merged with exact-head Windows CI success; master push CI after PR #71 passed on run 51272902324; PR #72 merge push CI was pending at this update.
2. Cooperative child/grandchild runtime tests cover both termination semantics and AppContainer descendant identity; breakaway remains inconclusive on the hosted runner.
3. Native suspended ACP launcher, explicit stdio handle list and optional zero-capability AppContainer context are integrated; 40 ACP assertions pass.
4. AppContainer is not yet a broker-required/default policy for untrusted harnesses; LPAC/restricted token and full H4 boundary remain open.
5. PR #72 N1 loopback probe exact-head CI passed, but the child attempt timed out; status is INCONCLUSIVE, not a denial. N2 non-loopback/outbound denial remains unproven.
6. H4 matrix status is explicit per harness profile; no unattended approval without independent review.
7. EXP-001 now has an executable toy model and deterministic tests; its written protocol was fixed before first CI execution but after model coding, so it is not a blind pre-code preregistration. Exact-head CI and independent review are pending. It is not empirical biological evidence. Practical agent-task transfer remains unimplemented.
8. This plan is updated with exact commits/test evidence and remaining claim boundaries.

### 18.7. Правило поддержания плана

- Этот файл /ARCHITECTURE-PLAN.md — единственный верхнеуровневый архитектурный roadmap нового корня.
- Новые PR не создают параллельные конкурирующие master plans. Узкие design/spec файлы остаются дочерними контрактами и ссылаются на соответствующие W-items здесь.
- При каждом merge, который меняет состояние крупного W-item, обновлять таблицу 18.2 и checklist 18.4: дата, PR, commit, exact CI run, scope доказательства и остаток.
- Не удалять исторические формулировки v3.2 молча; корректировки — датированными addenda.
- Не оставлять чекбокс отмеченным только потому, что появился design или документ; runtime acceptance требует runtime test.
- Если работа выявила новый риск, сначала добавить его сюда и связать с конкретным gate; не размножать независимые backlog-файлы.
- Если работа оказалась не нужна, закрывать пункт с rationale, а не удалять историю.


### 18.8. Реальное состояние после PR #65–#69 (2026-12-23)

Этот addendum фиксирует именно runtime evidence; design/spec и runtime proof не смешиваются.

| PR | Merge commit | Exact-head Windows CI | Подтверждённое свойство | Остаток |
|---|---|---|---|---|
| #65 | `e72e2ca09f5ce16f2ad6afb078e30ff3f32f8895` | `51265572639` success | Cooperative child + grandchild; exact Job membership; explicit TerminateJobObject and last-handle-close termination | No hostile process/breakaway attribution |
| #66 | `5624f4d5476229b06cc41ca0633ef52717a914d5` | `51266323276` success | Attempts CREATE_BREAKAWAY_FROM_JOB; test reports INCONCLUSIVE when hosted runner already belongs to outer Job Object | Must rerun on a runner outside an outer Job Object |
| #68 | `d068359eeca16c79840cc9c4ed62be1ef946fe57` | `51267224156` success | AppContainer child creates descendant; token/package SID matches; parent verifies descendant against exact Job Object; workspace allow/protected-sibling deny | Disposable fixture only; not ACP integration or full H4 |
| #69 | `3f89e15521c598fd4d1cbec0a135428054362354` | `51268717162` success | ACP native suspended launch, creation-time Job Object assignment, explicit three-handle stdio allowlist, sentinel non-stdio handle exclusion, root-exit and session-disposal descendant cleanup; 31 ACP assertions | No AppContainer/LPAC integration, restricted token, mitigations, network/registry/credential isolation, hostile process proof |

PR #66's CI log explicitly says: “Breakaway denial is inconclusive because the CI runner was already inside an outer Job Object.” This is a deliberate fail-closed classification, not a passing breakaway test.

Master push CI after PR #68 passed on run `51267853690`. Master push CI after PR #69 passed on run `51269052875` for merge commit `3f89e15521c598fd4d1cbec0a135428054362354`.

The ACP launch race described in earlier versions is closed for the ACP adapter path: process creation is suspended, Job Object membership is established at creation, and membership is verified before resume. The security boundary is still incomplete: the process runs as the current Windows identity. Do not approve unattended untrusted harnesses.



### 18.9. ACP AppContainer integration and N1 network probe (2026-12-23)

**PR #71 — merged**
- PR head: `db073080dbd3c570f542484052eafe33d0b2faf7`
- Exact-head Windows CI: run `51272455290`, success.
- Merge commit: `e1a71bb411bab2ee7f2a2304bb452ab8ec1fc92f`
- Master push CI: run `51272902324`, success.
- ACP tests: `39 ACP assertions` passed.
- Runtime evidence: unique per-run regular AppContainer profile with zero declared capabilities; token's AppContainer flag, exact package SID, zero TokenCapabilities and Job Object membership verified before `ResumeThread`; workspace write succeeds; protected-sibling read/write is denied; ACP descendant has same package SID and Job membership; session teardown drains the process tree and removes the disposable workspace.
- Boundary: AppContainer context is optional in the public ACP launch spec; omission still means current-user lifecycle-only mode. This is not H4 and is not approved for unattended untrusted harnesses.

**PR #72 — open, N1 loopback probe**
- PR remains open; its final exact-head Windows CI is pending. Do not treat any run for a superseded head as acceptance evidence.
- Test design: parent binds a loopback listener and completes a positive-control connection; the AppContainer child attempts the same connection. Only explicit `WSAEACCES` / `SocketError.AccessDenied` is a denial. Connection success fails; timeout, refused or unreachable is INCONCLUSIVE. No loopback exemptions are created.
- Do not mark N1 passed until exact-head CI logs show the explicit denial result. N1 does not prove N2 non-loopback or Internet egress denial.



### 18.10. N1 outcome and first science vertical (2026-12-23)

**PR #72 — merged; N1 remains INCONCLUSIVE**
- PR head: `4607aa9da8a0b4aaa2728d7e21e5ffa96a4a8a4e`
- Exact-head Windows CI: run `51273833309`, success.
- Merge commit: `ad8e27c18af0c1ed67deec303d53e30cc72b56ef`.
- ACP suite: `40 ACP assertions` passed.
- N1 log: parent loopback listener positive control succeeded; AppContainer connection returned `INCONCLUSIVE_TIMEOUT`; no child connection reached the listener. This is not a WFP/policy-denial proof. No loopback exemption was created. Keep N1 INCONCLUSIVE.
- Master push CI for the merge commit passed on run `51274314030`.

**First scientific vertical — implementation in progress on `ext/science-regenerative-closure-v2`**
- Added `Marfagenez.Science.Core`: deterministic integer fixed-point model `regenerative-cycle-v1` with three processes, three critical constraints, three decoy constraints, energy store, explicit P1→P2→P3 execution order, damage and pulse disturbance.
- Added machine-readable EXP-001 configuration and protocol. Model implementation preceded the written protocol; predictions/outcome rules were fixed before the first CI run, so this is not a blind pre-code preregistration. The regenerative topology repairs prerequisites; the equal-capacity control redirects the same per-process repair capacities to non-critical decoys. Cumulative work diverges after process activity diverges.
- First exact-head Windows CI run on source commit `cf84266d6f5a5cf5e1d352bb58c51cdf6429563c` (run `51276485034`) passed all 54 scientific assertions. Output: aligned topology recovered C3 to 504 permille in 12 steps with 480 microjoules remaining; misaligned control remained at 358 permille after 20 steps with 160 microjoules remaining. Eight recovery-grid cases and the one-microjoule-below-reserve counterexample passed.
- Preserved report: `science/results/EXP-001-baseline-run-51276485034.json`; config SHA-256 `6ee0ab764fb5b8b3354be739b778b23b0f60e2b9aa77a77ed096dee32c918934`.
- The current PR head has since been extended to commit the result artifact and update its documentation; its own exact-head Windows CI must pass before merge.
- The registered scenario predicts 12 post-pulse recovery steps in the aligned topology and no recovery in the misaligned control within 20 steps. A small parameter grid checks the sufficient reserve/recovery bound and a one-unit-below-reserve counterexample.
- Units: integrity permille, energy microjoules, time one discrete step. No biological parameters are fitted; the model has energy flux only and no explicit material species/mass balance.
- This is a deterministic model result only. It is not a biological law, a life definition, empirical support or practical agent-task transfer. Exact-head Windows CI is pending.


### 18.11. EXP-001 merge and EXP-002 practical-transfer pilot (2026-12-23)

**PR #73 — merged**
- PR head: `a52ff45ffde92e638d89d601cc8a6b2cb1d70a8d`
- Exact-head Windows CI: run `51276977195`, success; 54 scientific assertions passed.
- Merge commit: `24532d32e9d3df510acf7ad3badabe6424cbb222`.
- Master push CI run `51277398230` passed.
- Result artifact: `science/results/EXP-001-baseline-run-51276485034.json`; source commit `cf84266d6f5a5cf5e1d352bb58c51cdf6429563c`, config SHA-256 `6ee0ab764fb5b8b3354be739b778b23b0f60e2b9aa77a77ed096dee32c918934`.

**EXP-002 — observational practical-transfer pilot**
- Record: `science/experiments/EXP-002-engineering-loop-recovery-pilot.md`.
- Uses actual repository tasks from PRs #71, #72 and #73 with exact CI/merge evidence.
- Observed a real inconclusive network test and correct classification; recorded the task/evidence/verification loop.
- This is not a controlled experiment, not a local native-harness run, not a subagent comparison and not evidence of autonomous self-evolution.
- Next controlled design is A0 ephemeral single agent, A1 checkpointed single agent, A2 main agent plus three persistent subagents, with matched real repository tasks and injected process/context loss. It must wait for host-verified harness lifecycle and explicit OS/network policy.


### 18.12. EXP-002 merge and durable task-journal design (2026-12-23)

**PR #74 — merged**
- PR head: `20e6d2cf999099815e19f850c383d92cfa6f44f9`
- Exact-head Windows CI: run `51277692712`, success.
- Merge commit: `f70d1115f8d13b25c6772d5e2667ec227ab20335`.
- Master push CI: run `51278134909`, success.
- EXP-002 is an observational pilot only; it records real PR/CI evidence but no causal agent comparison or autonomous self-evolution.

**Task Journal Contract v1 — design only**
- Added `spec/TASK-JOURNAL-CONTRACT.md`.
- Defines a kernel-owned journal bound to existing BrokerRunBinding, with one main agent and up to four subagents, explicit state machines, bounded structured checkpoints, lease epochs, append-only hash-chain, CAS/idempotency, evidence references, file claims, compaction and fail-closed recovery.
- Requires no raw transcripts/secrets and no direct database access from harness processes.
- Implementation remains NOT_STARTED. The authorization operation/actor model, canonical schema, quotas and retention policy must be resolved before runtime exposure.


### 18.13. Task Journal contract refinement (2026-12-23)

- PR #74 master push CI passed on run `51278134909`.
- PR #75 merged Task Journal Contract v1: exact-head Windows CI run `51278848212` passed; merge commit `bf5f6666e7b0c24674c182c368387faabb8523ed`.
- State-machine refinement: task completion must pass through Verifying; agent lease expiry is not process death and a replacement lease requires a new epoch plus supervisor reconciliation.
- No durable task-journal persistence or restart-recovery guarantee exists yet; a pure validation/state-transition core is now under implementation in PR #76.


### 18.14. Task Journal validation core (2026-12-23)

**PR #75 — merged**
- Exact head `248cc4c511e4ce953eeb63033f75fd6284f02e18`; Windows CI run `51278848212` passed.
- Merge commit: `bf5f6666e7b0c24674c182c368387faabb8523ed`.
- Master push CI run `51298409923` was queued when this addendum was drafted; poll before recording success.

**PR #76 — implementation foundation, pending CI**
- Adds `BrokerTaskJournalRules`: bounded strict JSON checkpoint parsing, duplicate/unknown-property rejection, typed checkpoint validation, deterministic canonical SHA-256, repository-relative file-claim validation and case-fold collision detection.
- Adds explicit task/agent transition tables. Task completion is only allowed from `Verifying`; terminal task/agent identities cannot be reopened.
- Adds broker test assertions for valid/invalid checkpoints, size, duplicate/unknown fields, path traversal/ADS/device names, case collisions and state transitions.
- This is a pure validation layer only. No SQLite persistence, authority-bound actor/session registration, lease storage, hash-chain append, recovery or process-liveness proof is implemented yet.


### 18.16. Task Journal SQLite schema v1 foundation (2026-12-23)

**PR #79 — pending Windows CI**
- Adds a separate versioned schema initializer, called during broker-ledger open, without changing the existing broker schema version.
- Tables: task runs, broker-issued agent identities, session leases, append-only events/checkpoints, file claims and immutable task-journal idempotency records.
- SQLite constraints/triggers enforce one main agent plus at most four direct subagents, immutable agent identity, explicit task/agent/lease transitions, monotonic lease epochs, one active lease and active current-epoch session lease for checkpoint writes (expiry remains an in-transaction kernel authorization check), append-only records and conflicting file-claim rejection.
- Tests create a real temporary SQLite database and exercise schema initialization/reopen, task/agent/lease guards, stale lease rejection, checkpoint/event immutability and exclusive/shared-read-only claim behavior.
- This is schema and constraint foundation only. No public/runtime mutation API, full hash-chain verifier, atomic broker authorization+idempotency+audit transaction, recovery snapshot, workspace reconciliation or process liveness is implemented.


### 18.17. Task Journal transactional API contract (2026-12-24)

**PR #79 — SQLite schema v1 merged**
- Exact PR head: `aed262c3e4442dcbb7b665e73cae82dbcd977fd4`.
- Exact-head Windows CI: run `51304500017`, success; job `windows-contract` completed successfully.
- Merge commit: `3e07881471ea9e45270e3f9e649f16b2e4d2da86`.
- Schema initialization is separate from the existing broker schema version. Temporary-SQLite tests cover reopen, identity/parent/team limits, task/agent/lease transitions, monotonic lease epochs, active-lease checkpoint guards, append-only records and file-claim conflicts.
- Explicit limit: schema and database constraints only; no authorized runtime mutation API, full journal verifier, atomic broker audit/idempotency integration, workspace reconciliation or restart recovery.

**PR #78 — EXP-003 was closed without merge**
- The 26,244-case recovery-bound challenge is not present in the current master tree and must not be reported as accepted scientific evidence.
- Reopen it from current master as a fresh PR after reviewing the diff and reconciling its experiment/config/result artifacts. Preserve its claim boundary: a deterministic finite-grid challenge, not a proof over all parameter values or biological evidence.

**PR #80 — transactional API contract, implementation proposal**
- Branch: `ext/task-journal-transaction-api-contract`.
- Adds `spec/TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md`, defining broker-derived actor identity, closed operation allowlist, current-authority recheck before idempotent replay, `BEGIN IMMEDIATE` mutation protocol, atomic quotas/event/checkpoint/audit/idempotency, domain-separated hash-chain verification, and fail-closed recovery classification.
- Identifies a concrete schema-v1 gap: separate event and checkpoint tables do not establish an unambiguous total order. A shared journal sequence or migration is required before full-chain verification.
- Adds the contract to `run.ps1 verify` required-file manifest.
- This PR is design/acceptance clarification only; no runtime API or recovery capability is claimed.

**Next implementation sequence**
1. Review and add a shared journal sequence migration with crash-safe migration tests.
2. Add a transaction-aware broker authorization/audit primitive; do not call the existing audit API in a second transaction.
3. Implement task creation and broker-issued agent/session leases first, then checkpoint append with current lease revalidation.
4. Add full chain verifier and tamper/truncation tests before exposing journal reads.
5. Implement recovery as classification/reconciliation only; process liveness comes from Windows Job/process handles, never lease timestamps.
6. In parallel, re-open EXP-003 from master; keep scientific model challenges separate from agent-infrastructure acceptance.



### 18.19. Task Journal transaction contract and EXP-003 revalidation (2026-12-24)

**PR #81 — transactional task-journal API contract merged**
- Exact PR head: 52277eaad33c9b0c2a300bb8797275cf7dc226e2.
- Exact-head Windows CI run 51451499075: success.
- Merge commit: d600c339aa01aa9e8e5e795d2826053b28faf8a3.
- Contract defines broker-derived actor/session identity, closed operation allowlist, current-authority recheck before idempotent replay, one-transaction mutation protocol, quotas, event/checkpoint/audit/idempotency atomicity, hash-chain verification and fail-closed recovery classification.
- Identifies a required schema migration: current separate event/checkpoint tables do not establish an unambiguous total order. Full chain verification is blocked until a shared sequence is added.
- Contract only; no runtime mutation API or restart-recovery guarantee is implemented.

**PR #80 — EXP-003 revalidation, current-master branch**
- Earlier PR #78 was closed without merge. PR #80 also had a Windows CI failure unrelated to the scientific sweep: the code-intelligence repository-index smoke test rejected a C# relation emitted from the enlarged science test file, but the diagnostic did not identify which invariant failed.
- A follow-up change adds non-weakening diagnostics to CodeIndexStore.ValidateCSharpIndex, reporting evidence path, project root, byte range/file size, source/target symbol binding, relation kind and resolution state. Diagnostic only; validation conditions are unchanged.
- Rebased the EXP-003 work onto current master after PR #81, on branch ext/exp003-current-master-20261224. The branch contains the bound analyzer, registered protocol/config, exact grid-cardinality assertion, required-file manifest updates and the diagnostic improvement.
- Do not merge until Windows CI passes on the exact current head and the failing relation is understood or fixed without weakening code-index validation.

**EXP-003 scientific boundary**
- 26,244 deterministic combinations; positive sufficient predictions are compared with the exact simulator over 1,000 steps; predicted sustained cases are challenged for 100 additional steps.
- Negative bound results remain inconclusive; recovery outside the sufficient region is a conservative miss.
- This is not a proof over all parameter values, biological evidence, material-balance model or empirical calibration.

**Next work**
1. Diagnose and fix the C# relation mismatch surfaced by EXP-003 without excluding source files or relaxing ValidateCSharpIndex.
2. Obtain exact-head Windows CI and review the complete EXP-003 result categories and config digest.
3. Add a shared journal sequence migration and migration/reopen tests before implementing a full task-journal hash-chain verifier.
4. Add transaction-aware broker authority/audit orchestration; never split checkpoint mutation and audit into separate commits.
5. Keep practical agent-task recovery evaluation distinct from synthetic scientific model success.



### 18.22. PR #85 merged; EXP-003 diagnostic retry (2026-12-24)

- PR #85 migration design merged after exact-head Windows CI success. Merge commit: b8fd6db6ae6e5dcd42249014abc743edbdcfb31b.
- PR #84's exact-head Windows CI failed after passing the code-intelligence test suite and inventory smoke test. The failing operation was the subsequent full repository `code index` smoke test. Its failure surfaced only as a generic `run.ps1` wrapper exception because the wrapper discarded the child .NET output.
- New branch `ext/exp003-diagnostic-root-cause-v2` is based on the post-#85 master and reapplies EXP-003 plus the non-weakening relation diagnostics.
- Added a second diagnostic layer in `run.ps1`: capture child .NET stdout/stderr and include the exact diagnostics in the thrown error, while preserving successful command output for JSON consumers. This is diagnostic only; it does not change validation or index semantics.
- Next CI run must identify the actual failing invariant. Do not remove files from indexing, weaken relation validation, or accept a false-green run.


### 18.23. EXP-003 repository-index failure root cause (2026-12-24)

- Exact-head CI for PR #87 passed code-intelligence unit tests and inventory smoke test, then failed while indexing the complete repository.
- The diagnostic identified a single CALLS relation in tests/Marfagenez.Science.Core.Tests/Program.cs: Roslyn's JsonSerializer.Serialize display string expanded an anonymous type with many nested report members beyond the 1,024-character persisted metadata limit.
- This is oversized display-only metadata, not a missing source symbol or invalid source locator. The indexer now bounds display metadata to 1,024 characters (with ellipsis), preserving relation kind, source locator, resolution state and symbol IDs.
- Added a regression fixture with 80 long anonymous-type properties and asserts every extracted relation display stays within the storage contract.
- Reapplied EXP-003 on this branch and retained both diagnostic layers. The index validator remains strict; no files or relation checks are excluded or weakened.
- Require fresh Windows CI for the exact new head. Merge only after full CI passes and scientific output is inspected.


### 18.24. EXP-004 open-boundary material ledger (2026-12-24)

- Added integer-only material pools: raw, usable, structural, internal waste and cumulative exported waste.
- Registered intake, conversion and repair capacities/yields, explicit waste export, and fixed update order.
- Exact invariant: current pools plus cumulative export equal initial accounted stock plus cumulative intake. Overflow and non-zero residual fail closed.
- Added a 250-step test, closed-boundary control, zero-yield control, non-negative pool assertions, invalid-yield rejection and overflow test. The runner reads the registered JSON config and reports its digest, horizon and final pools.
- Added EXP-004 protocol/config and required-file manifest entries.
- Scope is material bookkeeping only, not biological evidence. Next work is to validate the model in Windows CI, then connect material constraints to process activation in a separately preregistered experiment.


### 18.25. Task-journal schema v2 migration implementation candidate (2026-12-24)

- Advance task-journal schema to v2 in the existing SQLite BEGIN IMMEDIATE initialization transaction. Fresh databases use the same v1-to-v2 migration path.
- Preserve v1 event/checkpoint history as a deterministic, explicitly unordered per-task set commitment; no historical cross-table interleaving is inferred from timestamps.
- Encode typed canonical legacy rows with strict UTF-8 byte decoding, tagged length-prefixed fields, big-endian integers, null/empty distinction and normalized UTC round-trip timestamps.
- Create per-task journal heads and a shared-order v2 entries table; anchor the initial head to the legacy baseline hash and start next_sequence at 1. V2 checkpoint entries reserve a per-agent checkpoint sequence alongside the shared sequence.
- Freeze v1 event/checkpoint inserts after migration while retaining legacy reads. V2 entries are append-only; journal heads cannot be deleted, their legacy baseline cannot be rewritten, and each head update advances exactly one shared sequence.
- Add independent baseline recomputation, idempotent reopen, exact legacy counts, v1 write-freeze, event tamper detection and malformed-timestamp transaction-rollback tests.
- This branch requires exact-head Windows CI. No v2 append writer, full ordered chain verifier, authenticated ACP actor/session binding or recovery orchestration is claimed.


### 18.26. Transactional v2 checkpoint append (2026-12-24)

- Added the task.checkpoint.append broker operation and strict wire/response codecs.
- Added an internal trusted actor-session context; agent ID and session-binding digest are not accepted from harness JSON.
- The broker rechecks task/run/attempt, agent role/state, lease epoch, active session digest and expiry, checkpoint identity and per-agent checkpoint sequence inside the same SQLite write transaction.
- The authorization-context predicate executes before both a new operation and idempotent replay, preventing a revoked/stale session from replaying a previously accepted mutation.
- The append inserts canonical checkpoint bytes into the v2 ordered journal, computes the domain-separated entry hash, advances the shared head with compare-and-swap, and commits through the existing transaction that also stores idempotency and audit records.
- Tests cover current-session append, one-entry persistence, exact idempotent replay and denial of stale-session replay.
- This is a broker-internal API primitive. ACP host/session construction and actual harness-to-broker routing remain integration work; process liveness and OS sandbox guarantees are not inferred.


### 18.27. V2 chain verification and restart recovery classification (2026-12-24)

- Added a full ordered-suffix verifier: it first recomputes the immutable legacy baseline, then checks contiguous shared sequence numbers, canonical payload digests, previous-hash links, domain-separated entry hashes and final head agreement.
- Added restart verification tests after closing/reopening the broker database.
- Added fail-closed recovery classification: corrupt journal -> Corrupt; terminal task -> VerifiedTerminal; active unexpired lease -> AwaitingHostProcessVerification; no active lease -> RecoveryRequired.
- The classifier deliberately does not infer process liveness from a lease. An active lease still requires the ACP host to verify the supervised process/session before resuming.
- The append writer is broker-internal and uses a trusted host-supplied actor context; ACP session creation/routing remains integration work.


### 18.12. Broker-backed host liveness monitoring (2026-12-24)

- The existing `BrokerBackedHarnessGroup` already binds trusted ACP process/session snapshots to Broker-issued actor-session leases and routes checkpoint append through the internal actor context. It remains in-process and does not expose a production named-pipe MCP gateway.
- Added an in-process monitor to `BrokerBackedHarnessGroup`: every 250 ms it checks the supervisor snapshot; if the Main process exits or the underlying supervisor is disposed, it fails closed, revokes actor leases and run authority, and tears down the process group. Disposal cancels and joins the monitor.
- Added a Windows ACP regression test that kills Main unexpectedly and polls the journal recovery classifier until it reports `RecoveryRequired`, proving the actor lease was revoked rather than left active until the one-hour run expiry.
- This is not a durable host heartbeat and cannot recover across host-process termination. Automatic resume remains prohibited until a replacement host proves process/session identity independently. Exact-head Windows CI is pending for this change.


### 18.13. Durable host-restart recovery quarantine (2026-12-24)

- Added `BrokerTaskRecovery.cs`: a trusted broker operation verifies the full task journal and legacy baseline, then under a write transaction checks the verified head, revokes active agent leases, transitions agents to LeaseExpired, moves the task to RecoveryRequired and appends a hash-chained recovery event.
- The operation is fail-closed and idempotent. It preserves all prior checkpoints and never resumes or reissues a lease. A stale host/actor cannot use the old session after quarantine.
- Broker tests create an active Main lease, append a checkpoint, simulate host restart quarantine, verify checkpoint/journal preservation, verify old lease invalidation and repeat idempotency.
- This is durable recovery classification/quarantine, not unattended automatic resume. Process/job/session liveness proof and a new authorized attempt remain separate.
- Exact-head Windows CI is pending.


### 18.14. Trusted gateway peer binding (2026-12-24)

- ACP session now exposes an internal descendant identity check to the trusted Host assembly: process PID must exist, creation time must match, and the process must be a member of that exact ACP Job Object.
- BrokerBackedHarnessGroup retains the expected package SID per agent and combines it with the trusted supervisor check. The package SID must be obtained by the named-pipe server from the connected process token; MCP arguments are not an identity source.
- Added ACP integration tests for an in-job same-AppContainer descendant, mismatched package SID and same-user process outside the job.
- This is the peer-authentication primitive only. A production named-pipe listener, bounded protocol framing, MCP gateway executable, task.describe/evidence.read/checkpoint handlers and lifecycle wiring remain open. Exact-head Windows CI is pending.


### 18.15. Production Host named-pipe endpoint primitive (2026-12-24)

- Added `BrokerNamedPipeEndpoint` in the trusted Host assembly. It creates a local-only, non-inheritable named pipe with a protected DACL for SYSTEM, current logon SID, ALL APPLICATION PACKAGES and the expected AppContainer package SID.
- The endpoint inspects the OS-reported client PID, process creation time and token; requires AppContainer status; reads the package SID from the token; and delegates exact ACP Job Object membership and expected-SID checks to `BrokerBackedHarnessGroup.VerifyGatewayPeerAsync`.
- Adds a bounded versioned nonce handshake, rejects unauthorized same-user clients, and transfers one authenticated connection to the trusted Host.
- Windows ACP integration test launches a descendant inside an AppContainer, first attempts a same-user non-AppContainer connection, then verifies that only the in-job AppContainer descendant completes the handshake.
- This is transport/peer authentication only. No MCP gateway executable, ACP `mcpServers` registration, task/evidence/checkpoint request routing, cancellation semantics or full endpoint lifecycle integration is claimed yet. Exact-head Windows CI is pending.


## 0.3.6. ACP MCP registration seam status (2026-12-24)

PR #111 (Support explicit MCP server registrations in ACP sessions) adds a bounded typed MCP server configuration to AcpLaunchSpec and propagates it consistently through ACP session/new, session/load, and session/resume. Default remains empty. Executable path, AppContainer executable roots, unique server names, argument bounds, and environment bounds are validated before launch. Windows mock tests inspect the exact payload and reject duplicate names.

**Current gate:** exact-head Windows CI pending for PR #111. This is a prerequisite seam only. There is still no gateway executable, authenticated pipe client, broker-side MCP request dispatcher, enabled tool handler, or real Goose MCP tool-call evidence. The Infrastructure DoD remains open; no production MCP server is registered by default.


### PR #112 ACP v1 schema conformance correction

The MCP registration serializer emits the ACP v1 stdio shape (`name`, `command`, `args`, `env: [{name,value}]`) rather than a dictionary-shaped environment object. The v2 `type: stdio` discriminator is intentionally not emitted because the pinned Goose integration is ACP v1. Environment names are rejected on case-insensitive duplicates. Exact-head Windows CI must validate this correction before merge.


## 0.3.10. Infrastructure continuation log — 2026-12-24

**ACP MCP v1 registration seam — PR #113 merged.**
- Exact PR head `9a3174c0d80d25e126017ffba1adf099585ddcc5` passed Windows contract CI run `51499895199`.
- Merge commit: `3bd67ada93a2c82b23cd4cc6fa68cb3c6e2e6480`.
- Post-merge `windows-contract` check on the merge commit completed successfully.
- The ACP adapter forwards bounded per-session MCP stdio server configuration through `session/new`, `session/load` and `session/resume`; the default remains empty.

**Broker MCP protocol core — implementation in progress on `ext/broker-mcp-jsonrpc-gateway-core`.**
- Added a transport-agnostic JSON-RPC server core with a closed three-tool surface, bounded/strict JSON parsing, duplicate-property rejection and allowlisted dispatch.
- Added Windows ACP protocol tests for initialization, tool discovery/calls, notifications, malformed/oversize requests and unknown-tool denial.
- Added the source file to the mandatory `run.ps1 verify` manifest and documented its security boundary.
- This core is not yet a gateway process, authenticated pipe client, broker RPC endpoint or production dispatcher. Do not enable ACP MCP registration from this stage.

**Six infrastructure workstreams — current gates:**
1. MCP gateway transport: ACP config seam merged; MCP JSON-RPC core under validation; process executable, named-pipe client/server RPC framing and two-phase activation remain open.
2. Broker handlers: task/evidence/checkpoint tool names are declared; production host dispatcher and actor-bound read handlers remain open. Checkpoint writer exists internally; no MCP request may call it until trusted actor binding is wired.
3. Goose registration: still disabled by default; real Goose tool-call conformance remains open.
4. ACP lifecycle: existing supervisor start/stop/session and job-tree behavior remains the base; gateway cancellation/disconnect/reconnect integration remains open.
5. Recovery/storage: task journal v2 and durable quarantine exist; gateway recovery binding and persistent artifact lifecycle integration remain open.
6. H4 acceptance: not complete. AppContainer/Job Object probes are partial; adversarial filesystem, process, handle, IPC and positive-control network tests must all pass before untrusted unattended execution.

No scientific experiment was started. Infrastructure test runs are permitted. The next step after Infrastructure Definition of Done remains mathematical formulation and formalization, before scientific experiments.


**Broker MCP transport primitives — added on the open PR #114 branch.**
- `BrokerMcpJsonRpcServer` implements the closed MCP method/tool surface and validates per-tool top-level argument shapes before dispatch.
- `BrokerNamedPipeRpcServer` implements bounded sequential newline framing, 30-second default dispatch timeout, cancellation and strict EOF/size handling for an already-authenticated duplex stream.
- Tests exercise framing, CRLF handling, partial EOF, oversize rejection and request timeout.
- These are deliberately separate primitives: neither is yet connected to the authenticated endpoint or broker authority. The PR's exact-head Windows CI is pending; no merge is authorized until it passes.


**Two-phase gateway bootstrap correction — added to PR #114.**
- Pre-lease identity verification now checks OS-observed package SID plus exact ACP Job descendant PID/start time, without granting tool authority.
- The accepted connection remains pending until the post-lease `VerifyGatewayPeerAsync` check succeeds; only then may a future RPC loop dispatch requests.
- The Windows fixture now blocks the mock ACP `session/new` response until the MCP child completes the nonce handshake, directly exercising the previously identified bootstrap ordering problem.
- Production endpoint/RPC orchestration remains open; this is a tested identity/activation seam, not a complete Gateway.


**Pre-lease verifier deadlock removed.** The supervisor previously held its lifecycle semaphore while waiting for ACP `session/new`, while descendant verification waited on the same semaphore. A concurrent pending-session map now publishes the started ACP session before `session/new`; the pre-lease verifier checks Job Object membership directly without waiting for session completion. The normal gated verifier remains mandatory after broker lease issuance. The mock fixture's session/new waits for the child handshake, so Windows CI exercises this ordering rather than only testing the happy path after startup.


**Standalone MCP Gateway executable — implementation slice on `ext/mcp-gateway-executable`.**
- Added a self-contained `win-x64` MCP stdio process, authenticated local named-pipe client, strict identity-free gateway RPC envelope, and transport tests.
- Added a mandatory Windows verifier that runs named-pipe round trips and publishes the executable; required-file manifest includes all new source/test/script files.
- The executable is not yet staged into the AppContainer workspace or registered with ACP; the Host-side dispatcher and pending-to-active pipe loop remain the next integration tasks. No real Goose tool call is claimed.


**Per-agent Gateway staging helper — implementation slice on `ext/mcp-gateway-stager`.**
- Added `BrokerMcpGatewayStager.StageAsync` to copy a trusted Windows Gateway publish directory into an AppContainer workspace, validate paths/reparse points/size limits, record SHA-256 digests, and return the explicit ACP v1 stdio registration with pipe/nonce environment only.
- Added tests for copied executable/dependencies, workspace containment, hashes, config values, overwrite refusal and incomplete package rejection.
- The helper is not yet called by `BrokerBackedHarnessGroup`; endpoint creation, staging/config injection, pending connection ownership and post-lease RPC dispatch remain the runtime integration work.


**Host-side MCP tool handlers and RPC dispatch — implementation slice on `ext/broker-tool-dispatcher-clean`.**
- Broker task context now retains the immutable run binding digest internally; it is never returned to the gateway.
- `evidence.read` is bound to the current actor lease/session digest inside the same SQLite transaction as authorization, read and audit.
- `task.checkpoint.append` builds the canonical checkpoint using Host-derived task/run/agent/role/lease/binding identity and uses the gateway request ID as the broker idempotency operation ID.
- Added per-agent RPC dispatcher with a pre-loop OS identity + live lease check and per-request authority rechecks. `task.describe` fails closed as unavailable until task description metadata is persisted.
- Tests cover actor-bound evidence read, checkpoint append/replay, and an AppContainer descendant completing a real pipe RPC only after lease activation.
- Production lifecycle wiring (endpoint creation, stager invocation, pending connection ownership, background RPC task cancellation/teardown) remains open.


**Immutable task description / `task.describe` — schema v3 slice.**
- `BrokerRunBinding` accepts optional objective, scope, acceptance criteria and non-goals. Run registration stores a bounded canonical JSON document and SHA-256 digest transactionally with the run binding.
- Task-journal schema v3 adds `broker_task_descriptions` with immutable update/delete triggers and a v2-to-v3 migration.
- Host task context verifies the canonical description digest and loads it with the authoritative task/run/attempt identity. `task.describe` executes through the broker authorization transaction with capability, response-size quota, idempotency, audit and actor-session recheck; absent metadata remains explicitly unavailable.
- Windows tests cover canonical storage/digest, invalid input rejection, immutability, v1→v3 migration and successful task.describe over the authenticated named-pipe dispatch path.


**Host-restart recovery entry point — conservative implementation slice on `ext/host-restart-recovery-entrypoint`.**
- Exposed `BrokerIdempotencyLedger.QuarantineTaskRunAfterHostRestartAsync` as the public trusted-host startup operation.
- It verifies the durable journal, preserves checkpoints, revokes active leases and commits `RecoveryRequired` plus recovery audit events. Corrupt/missing journals fail closed; repeat quarantine is idempotent.
- This does not resume a process, restore an ACP session, reconnect a Gateway, or reissue authority. Exact PID/creation-time, Job, AppContainer SID, ACP session and IPC proof plus an explicit lease-recovery protocol remain unimplemented.
- The previous Gateway integration slice is being validated separately; do not infer that this recovery API completes lifecycle recovery or H4.


**Artifact storage and H4 acceptance — current evidence boundary (2026-12-24).**
- Active broker evidence/artifact persistence remains the schema-v7 SQLite BLOB store. The handle-relative Windows primitive in `WindowsRelativeOpenProbe` remains experimental and is not wired into the active artifact store. A narrow Windows CI-tested read-open path now anchors child opens to a retained parent handle, checks the returned object type/reparse attributes, and rejects multi-link child files.
- The full handle-relative design and acceptance suite remains unimplemented: trusted root/volume/ACL provisioning, directory-chain identity, safe create/rename/publish, ADS and full namespace parsing, concurrent rename/TOCTOU attacks, crash consistency, pending-intake/orphan reconciliation, quotas and cross-run isolation. Do not treat the probe primitive as storage containment proof.
- The native ACP launcher now uses `CREATE_SUSPENDED`, `PROC_THREAD_ATTRIBUTE_JOB_LIST`, an explicit three-handle stdio inheritance list, exact Job membership verification, AppContainer package-SID verification and zero-capability verification before `ResumeThread`. This closes the earlier post-start Job assignment window for the ACP child. It remains lifecycle containment, not the complete hostile-descendant/filesystem/registry/network/process/credential H4 proof.
- N1 loopback probe on the current Windows CI runner returned `INCONCLUSIVE_TIMEOUT`; this is not a network-denial pass. N2 controlled outbound denial remains design-only.
- The full H4 matrix (hostile descendants, filesystem/registry, network, process access, inherited handles, credentials, UI, lifecycle/crash, resources and audit) has not passed. No H4-P or H4-A approval is claimed. Harness execution remains supervised and limited to disposable test data until the exact profile is independently accepted.

**Per-agent MCP Gateway runtime wiring (Windows integration slice).**
- `BrokerBackedHarnessGroup.CreateAsync` accepts a trusted Gateway publish directory or `MFZ_BROKER_MCP_GATEWAY_PACKAGE`; each Main/worker launch gets its own named-pipe endpoint and a staged copy inside its private AppContainer workspace.
- The endpoint is created before ACP `session/new`. The supervisor keeps the pending process-identity window open until the accepted Gateway child is revalidated against the broker-issued actor lease.
- Gateway `initialize` and `tools/list` are local and can complete during `session/new`; early `tools/call` frames remain buffered. Host starts the RPC dispatcher only after actor lease issuance, then per-call handlers recheck authority and actor session.
- Gateway disconnect triggers fail-closed group teardown; normal stop revokes authority before closing the pipe and terminating the Job Object process tree.
- Windows verification now publishes the actual self-contained Gateway executable before ACP tests. Integration test launches that executable as an AppContainer/Job child, verifies the closed tool list, queues `task.describe` before `session/new` completes, verifies it receives no pre-lease response, and verifies the Host response after lease activation.
- Evidence boundary: real Gateway binary + mock ACP lifecycle is covered, including a queued pre-lease tool call. Goose 1.44.0 initialized ACP and started the MCP child through ACP v1 `mcpServers` inside AppContainer/Job, but that child exited with code 1 before post-lease process/job verification. The pinned conformance binary is being upgraded to Goose 1.64.0 (official Windows x64 archive, SHA256-verified); this release includes an MCP legacy-stdio-handshake retry fix, but its effect on this failure is NOT-VERIFIED until exact-head Windows CI completes. Bounded private Gateway diagnostics and retained process handles now distinguish child exit, creation-time mismatch and Job membership failure. Real Goose Gateway lifetime/dispatch and Goose-originated `tools/call` remain NOT-VERIFIED.


### 18.11. AppContainer MCP pipe namespace and real Goose diagnostics (2026-12-24)

- PR #125 remains open; current head is validated by Windows CI run 51525259037 (in progress at this update). Do not merge until this exact head passes and post-merge CI is verified.
- The previous real Goose 1.64.0 smoke passed ACP initialize, but session/new returned without a Host-accepted Gateway pipe connection. The failure was at ActivateGatewayAsync's 30-second authenticated accept, not in MCP JSON-RPC unit tests (19 assertions passed) or ACP mock tests (117 assertions passed).
- Root-cause candidate confirmed against Microsoft IPC documentation: AppContainer/package clients require named pipes in the LOCAL namespace (Win32 path \\\\.\\pipe\\LOCAL\\...). The prior endpoint used the global pipe namespace (\\\\.\\pipe\\MfzBroker_...), which explains why DACL/package-SID configuration alone was insufficient. Host, Gateway, staging validation and tests now consistently use LOCAL; exact-head Windows real-Goose smoke is the proof still required.
- The ACP adapter now emits a bounded session_extension_results event from Goose's session/new response metadata; the real-Goose smoke reports those extension load results and the private Gateway diagnostic file if activation fails. This should distinguish a Goose extension startup failure from a Gateway pipe connection failure without logging credentials or full session metadata.
- Readiness is fail-closed and two-phase: transport peer authentication first; Host authority binding only after MCP initialize, notifications/initialized and the closed tools/list exchange. Exact package SID, retained process handle, process creation FILETIME and exact Job membership are still required.
- Evidence boundary remains unchanged until CI: no model-driven Goose-originated tools/call has been observed; N1 is INCONCLUSIVE_TIMEOUT, N2 is unproven, and H4 remains open.
