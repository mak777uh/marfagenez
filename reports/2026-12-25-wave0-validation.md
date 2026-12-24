# Wave 0 + нормальный контур — отчёт о срезе (2026-12-25)

**Статус:** `in_progress_after_audit`; Wave 0 не закрыт полностью, но большая часть исправлена и проверена.
**Коммит-база:** `8bd9bd4c4` + незакоммиченные изменения этого среза (см. git log).
**Данные:** `C:\MarfagenezData\workbench.db` (миграция v2 выполнена на копии старой БД), Lean 4.33.1 / elan 4.5.0 / Lake 5.0.0.

## Что сделано в этом срезе

- **Event integrity:** все оставшиеся `LogEvent`-вызовы переведены в ту же SQLite-транзакцию; `BEGIN IMMEDIATE` для транзакций; `event verify` проверяет цепочку.
- **Migrations:** `PRAGMA user_version` + `meta.schema_version`; v2 добавляет `work_item.acceptance_criteria`, `result_ref`, `accepted_at`. Проверено на старой копии БД: `user_version = 2`, колонки на месте.
- **Backup/restore:** `mzf backup <out-dir>` (`VACUUM INTO` + `manifest.json` + `cas/`), `mzf restore <backup> --to <target>` — проверка SHA БД, `PRAGMA integrity_check`, `foreign_key_check`, hash-chain, event head, CAS-файлов и artifact-строк. Проверено в Workbench тесте.
- **Artifact audit:** `mzf artifact audit` — missing/mismatch/orphan; возвращает ok=false только при missing/mismatch.
- **Kill-mid-transaction failpoints:** `work_claim_before_commit`, `artifact_after_temp_before_move`, `artifact_after_move_before_commit`; тесты подтверждают откат claim и отсутствие DB-строки при убийстве после CAS move, с обнаружением orphan.
- **Оставшиеся LogEvent-мутации:** math/lit/resource/experiment/impact/adapter/checkpoint/cabinet/work-add переведены на event в той же транзакции.
- **Docs:** добавлены статусные баннеры в README/KERNEL/BASELINE/RISK-REGISTER/ARCHITECTURE-PLAN/AGENTS; ARCHITECTURE-PLAN помечен как исторический/архивный; `environment-manifest.status` обновлён. `audits/ARCHIVE.md` — архив старых аудитов; PR #125/#120 закрыты.
- **Audit parser:** Markdown-блоки вместо строк; fenced code blocks пропускаются (на off-target dogfood: 119 логических блоков вместо 151 строк), append-only `disposition_history`, команда `audit history`; migration v3.
- **Acceptance/result:** `work add --acceptance`, `work done --result-ref`; поля видны в `work show` (колонки из migration v2).
- **Queue as data:** `scripts/import-normal-contour-queue.ps1` импортирует Wave0/C1–C10 в Workbench goal table; в `C:\MarfagenezData\workbench.db` теперь есть 11 goals; `goal next` → `g-wave0`.

## Проверки

- `scripts/verify-workbench.ps1`: **97 Workbench + 57 role + 73 stress = 227 PASS**.
- `run.ps1 verify`: **exit 0** после всех изменений, включая local NTFS guard.
- Реальный параллельный claim: 8 процессов → 1 winner; off-target dogfood через новый parser — 119 blocks / 119 covered.
- Duplicate message: 8 процессов → 1 копия.
- `backup`/`restore` — PASS; `artifact audit` — PASS; kill claim/artifact — PASS.
- Копия production-БД в `C:\MarfagenezData` мигрирована до v2; `mzf status` открывает её.

## Что ещё открыто (честно)

1. **Actor/ownership fail-closed:** при отсутствии `--cabinet` вызовы по-прежнему считаются system; явный `--system`/обязательный actor не введён. Role checks работают, но opt-in для части команд.
2. **Acceptance/result flow:** колонки добавлены, но команды `work accept`/обязательный acceptance predicate/result-ref ещё не реализованы; FSM состоит из queued/running/done/failed/cancelled.
3. **Kill during backup** и Schema migration failure scenarios не тестировались.
4. **Audit Ledger** остаётся line-based; старые релевантные аудиты не перенесены (осознанно, но W0.5/C5 открыт).
5. **Code map/MCP/ContextBundle** не встраивались; C1/C2/C4 остаются.
6. **MathGraph/Scientific Graph** — только DEC-0019 (design-first с нуля); формат не спроектирован/не заморожен.
7. **MCP stdio**; local NTFS guard добавлен и подключён в `Open`. Тонкий `mzf code` alias и `context-bundle` v0 добавлены; freshness/map-digest/token-budget ещё нет.
8. **Docs sync** частично: баннеры есть, но `run.ps1` ещё содержит обязательный список замороженных security-файлов и не имеет `mzf` entrypoint.
9. **`Init`/`status` schema version output** исправлен на `CurrentSchemaVersion` (2), но это не проверено новым тестом.

## Следующий фокус

- Явный actor/system, acceptance/result, local NTFS guard call.
- Audit ledger markdown-AST и 100% покрытие новых аудитов.
- C10.1 очередь в БД, ContextBundle, `mzf code`.
- Дизайн MathGraph v1 / Scientific Graph v1 с первых принципов (DEC-0019) — до любого наполнения.
