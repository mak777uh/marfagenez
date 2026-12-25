# Wave 0 + нормальный контур — отчёт о срезе (2026-12-25)

**Статус:** `in_progress_after_audit`; Wave 0 в основном закрыт технически, но полный Normal Contour ещё не завершён: остаются C1/C4 semantic/token layers, расширенный lab runner и design-first графы (DEC-0019).
**Коммиты:** `54dbca14f` и последующие коммиты этого среза (см. GitHub `master`).
**Данные:** `C:\MarfagenezData\workbench.db` — миграция v3, 11 goals, 5 кабинетов; Lean 4.33.1 / elan 4.5.0 / Lake 5.0.0.

## Что сделано

- **Event integrity:** все `LogEvent`-вызовы в той же SQLite-транзакции; `BEGIN IMMEDIATE`; `event verify`.
- **Actor:** explicit actor для main/role/audit/admin-мутаций: `--cabinet` или `--system` / `MZF_ACTOR=system`; без actor — отказ. Тесты и скрипты используют system-actor.
- **WorkItem:** owner/FSM guards, cleared lease/owner, handoff Attempt segments; `work done|submit --result-ref` → `submitted`, `work accept` (Main/system) → `done` + `accepted_at`; `work show` показывает acceptance/result/accepted_at.
- **Migrations:** `PRAGMA user_version`; v2 — acceptance/result; v3 — `disposition_history`.
- **Backup/restore:** `mzf backup` (`VACUUM INTO` + CAS manifest + event head); `mzf restore --to` проверяет SHA БД, `integrity_check`, `foreign_key_check`, hash-chain, event head, CAS и artifact rows.
- **Artifact:** `artifact audit` (missing/mismatch/orphan), SHA validation, fsync/atomic CAS put, local NTFS/OneDrive guard.
- **Kill tests:** failpoints для claim и artifact; kill проверен.
- **Audit Ledger:** Markdown-block parser вместо строк; fenced code blocks пропускаются; `disposition_history` append-only; `audit history`; off-target dogfood — 119/119 blocks (было 151 строк).
- **C1/C4 basic:** `mzf code` alias к CodeIntelligence; `mzf map-digest --workspace` (inventory + git working-tree freshness heuristic, top-level/extensions/anchors); `mzf context-bundle --cabinet [--workspace]` v0 с code-map digest; `mzf goal export-md`.
- **Lab runner v0:** `mzf experiment run <plan-id> --command FILE [--args-json JSON_ARRAY] [--timeout-seconds N] [--working-dir DIR]` — реальный дочерний процесс, stdout/stderr в CAS + `artifact` rows, exit status/duration/output hashes в `run_manifest`, plan→running→success/failed, timeout kill process tree, validation/event logs. Deterministic `cmd.exe` smoke — PASS.
- **C2:** `mzf mcp` stdio — read-only tools + bound-cabinet mutating tools (work claim/heartbeat/finish, msg send/ack, artifact put, checkpoint add). `capabilities` transports = `cli,mcp_stdio`.
- **C10.1:** `scripts/import-normal-contour-queue.ps1` — 11 goals в БД; `goal export-md` — Markdown-проекция.
- **Docs:** статусные баннеры в README/KERNEL/BASELINE/RISK-REGISTER/ARCHITECTURE-PLAN/AGENTS; ARCHITECTURE-PLAN — исторический; `audits/ARCHIVE.md`; PR #125/#120 закрыты; `run.ps1 mzf` entrypoint.

## Проверки

- `scripts/verify-workbench.ps1`: **195 Workbench + 60 role + 85 stress = 340 PASS**; includes Graph V1 pilot importer smoke test, real Lean checker/formalization/waiver tests, Graph V1 event-rebuild test, ContextBundle memory/catch-up/section tests, and offline provider fixtures for Crossref/OpenAlex/arXiv/DataCite.
- `run.ps1 verify`: **exit 0**.
- Реальный параллельный claim: 8 процессов → 1 winner; duplicate message → 1 copy.
- Off-target dogfood через новый parser: **119 blocks / 119 covered**.
- Backup/restore, artifact audit, kill claim/artifact, MCP initialize/tools/goal_list/work_claim, map-digest — PASS.

## Что ещё открыто

1. **C1:** нет семантического ranking/symbol-level map, token budget; freshness — только git working-tree heuristic.
2. **C4:** ContextBundle без жёсткого token budget/cold-start measurement, нет `workspace.delta`/cursor command и отдельного acceptance-review состояния.
3. **Лаборатория:** runner v0 исполняет ad-hoc команду и сохраняет output; нет engine-specific протоколов (Lean/Python/Verus), environment/hash-pinning, replay/artifact provenance beyond stdout/stderr, cancellation API и resource enforcement.
4. **C6/C7:** форматы MathGraph и Scientific/Publication Graph с первых принципов ещё не спроектированы/не заморожены; наполнения нет (DEC-0019).
5. **C5:** исторические релевантные аудиты не перенесены в ledger (архив по решению); новые аудиты идут через новый parser.
6. **C8/C9:** runner v0 есть; нет полного resource scheduling/enforcement и impact benchmark; coding-agent continuity benchmark ещё не предрегистрирован в `evals/`.
7. **Docs/ops:** `run.ps1` всё ещё содержит старый обязательный список security-файлов; sync `GOAL-QUEUE.md` из БД автоматически не проверяется.
8. **MCP:** mutating tools ограничены bound-cabinet CLI child calls; современный `2026-07-28` handshake/server-discover не реализован (только `2025-11-25` initialize).
9. **Math:** не начата; ожидает совместного решения владельца по формату графов.

## Следующий фокус

- C1/C4 semantic map + token budget; C8 resource/environment runner; C9 prereg benchmark.
- Design-first MathGraph v1 / Scientific Graph v1 — до любого наполнения.
