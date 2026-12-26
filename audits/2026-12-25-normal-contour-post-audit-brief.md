# Следующий аудит Normal Contour: вопросы после hardening

**Snapshot:** ветка [`plan/agent-first-20261224`](https://github.com/mak777uh/marfagenez/tree/plan/agent-first-20261224) / `master` после исправлений по предыдущим аудитам, G1-MVP, formalization, waiver authority, Graph V1 rebuild MVP, ContextBundle memory/catch-up и provider fixtures; базовый hardening commit — [`d943e7c8508bf02cafd6c74d3bcc6bd8a294107b`](https://github.com/mak777uh/marfagenez/commit/d943e7c8508bf02cafd6c74d3bcc6bd8a294107b), затем раунды 2–19. **Проверка на локальной Windows-машине:** `./run.ps1 verify` → exit 0, **195 Workbench + 60 role + 85 stress = 340 PASS**; реальный Lean 4.35.0 checker + approved FormalizationRecord + waiver authority на `def11` — PASS; `event rebuild --to` возвращает совпадающие Graph V1 таблицы; `cold-start eval — **6/6**`. Основной DB имеет **0 строк** во всех V1 MathGraph/SciGraph-таблицах. Актуальные фиксы и открытые остатки — в [ответе на аудит](2026-12-25-normal-contour-audit-response.md).

**Предыдущие материалы:** [подробный исходный бриф](2026-12-25-normal-contour-closeout-audit-brief.md), [ответ на findings](2026-12-25-normal-contour-audit-response.md), [closeout](../reports/2026-12-25-normal-contour-closeout.md). Этот файл — не повтор аудита, а список конкретных вопросов к следующей проверке после исправлений.

## 1. Что изменилось после предыдущего аудита

- В [`GraphV1.cs`](../src/Marfagenez.Workbench/GraphV1.cs) ужесточён Lean-proof acceptance: для `checked lean` нужны toolchain/source/command/axioms, Mathlib-rev+manifest или явный `--core-only`, non-vacuity; theorem acceptance принимает только проверяемые Lean-proof records, `sorryAx` запрещён, неизвестные axioms — только с waiver.
- В [`EventReplay.cs`](../src/Marfagenez.Workbench/EventReplay.cs) row-events теперь содержат `columns`; replay сравнивает по именам колонок, а `math_definition_v1` логируется по composite key `assertion_id|concept_id`.
- В [`ProviderAdapters.cs`](../src/Marfagenez.Workbench/ProviderAdapters.cs): malformed response/parse_error — ошибка до CAS; 4 MiB лимит для file и live; arXiv DOI namespace и error-feed; OpenAlex endpoint normalization.
- В [`SystemBrief.cs`](../src/Marfagenez.Workbench/SystemBrief.cs) исправлены устаревшие notes; Markdown печатает стабильный `last_backup_at` вместо меняющегося `backup_age_hours`.
- В [`Program.cs`](../src/Marfagenez.Workbench/Program.cs) `msg send` требует explicit actor и пишет actor-кабинет отправителя; в [`ObjectRegistry.cs`](../src/Marfagenez.Workbench/ObjectRegistry.cs) `link add --cabinet` проверяет существование cabinet.
- В [`ContextBundle.cs`](../src/Marfagenez.Workbench/ContextBundle.cs) `project_goal` теперь берётся только из выбранных секций; в [`evals/cold-start-recovery.ps1`](../evals/cold-start-recovery.ps1) бюджет поднят 1200→4000 (при 1200 project_goal честно omitted и eval был 5/6).
- [`scripts/import-graph-v1-pilot.ps1`](../scripts/import-graph-v1-pilot.ps1) требует явный `-Db`; legacy import без `--commit` пишет `unpinned`.

## 2. Вопросы, на которые нужен независимый ответ

### 2.1. ProofRecord и acceptance: достаточно ли новой строгости?

1. `IsStrictCheckedProof` проверяет `evidence_kind=lean`, `status=checked`, `proof_link=proves|proves_under_assumptions`, непустые toolchain/source/command, Mathlib manifest (если mathlib_rev задан), non-vacuity JSON, axioms из `{propext, Classical.choice, Quot.sound}`, а неизвестные axioms — при любом непустом `axiom_waiver_json`. **Достаточно ли это?** Особенно: (a) можно ли обойти через `--core-only` без mathlib_rev/manifest; (b) waiver не содержит actor/rationale/scope, только JSON-наличие; (c) `non_vacuity_json` не проверяется семантически, только non-null; (d) source_sha/command не привязаны к реально выполненному checker-артефакту. См. [`GraphV1.cs`](../src/Marfagenez.Workbench/GraphV1.cs) (`MathProofCommand`, `MathV1Accept`, `IsStrictCheckedProof`).
2. `math_acceptance_v1` всё ещё не привязана к ревизии объекта; accepted theorem с lemma `rev1` остаётся active после `revise`/нового failed proof? Проверить lifecycle/acceptance interaction, F-13 из прошлого аудита — это реальный разрыв или допустимый design? Где это в `MATHGRAPH-V1.md` и `Program.cs`.
3. `math assertion add --concept` создаёт definition link; `math_definition_v1` теперь composite-key replay. Есть ли реальный CLI-путь добавить второй concept к тому же assertion? Если нет — проверить хотя бы future SQL/PK behavior и replay.

### 2.2. Replay: что именно теперь доказано?

4. `event replay --check` всё ещё восстанавливает строки в памяти и сравнивает их с текущей БД; это не rebuild в новую SQLite БД с FK/миграциями. Считать ли `graph.v1.row` + column-name comparison достаточным для заявленного V1 replay, или нужно доказывать clean-DB recovery? Проверить [`EventReplay.cs`](../src/Marfagenez.Workbench/EventReplay.cs), `EventCommand` в [`Program.cs`](../src/Marfagenez.Workbench/Program.cs), `GraphQueries.cs`.
5. Проверить, действительно ли schema migration с уже существующими V1-данными проходит replay: (a) `graph.v1.row` с `columns` старой схемы; (b) добавление колонки с `NOT NULL DEFAULT` (не только null); (c) отсутствующие в replay колонки сейчас трактуются как null в `CanonicalReplayRow` — не маскирует ли это drift? (d) composite key/две definitions; (e) legacy fallback `__legacy_row` и `JsonSerializer.Deserialize<object?[]>` — не ломается ли сравнение типов. Конкретные тесты в этом раунде не добавлены — это главный непроверенный участок.
6. `LogV1Row` теперь хранит `columns`/values; `graph.v1.row` не является доменным событием, а row snapshot. Считать ли это допустимым **projection consistency log**, но не event sourcing? Не следует ли в названиях/CLI явно писать `projection-consistency`, а не `replay`?

### 2.3. Providers и права

7. После исправлений `sci provider fetch` отклоняет malformed JSON/HTML, требует непустой title, применяет 4 MiB к `--file`. Но **сырой ответ всё ещё пишется в CAS целиком** и содержит любые поля (abstract, references, etc.). Соответствует ли это DEC-0021? Нужна ли allowlist-фильтрация raw body или достаточно metadata-only endpoint? Проверить [`ProviderAdapters.cs`](../src/Marfagenez.Workbench/ProviderAdapters.cs) и `PUBLICATION-EVIDENCE-GRAPH-V1.md`.
8. Live-smoke был только Crossref для L-042 DOI. Проверить статически/локально arXiv, OpenAlex, DataCite: `DefaultOpenAlexEndpoint` (DOI/URL normalization), arXiv DOI namespace, error feed, title requirement; не сломали ли мы реальные валидные ответы. Есть ли тесты-фикстуры на все 4 провайдера?
9. L-042 passage по-прежнему не создан; `sci passage verify` только структурно/хеш, не сверяет цитату с первоисточником. Это явно deferred? Проверить, не названо ли это где-то уже проверенным.

### 2.4. SYSTEM-BRIEF / drift / default DB

10. `SYSTEM-BRIEF.md` теперь печатает `last_backup_at` rather than age; но `warnings`/`status` всё ещё зависят от времени (например, «last backup is N hours old») и от orphan CAS/stale. Может ли drift-check снова упасть через сутки/после backup? Нужно ли исключить все time-variant поля из generated markdown или считать это сигналом regenerate? Проверить [`SystemBrief.cs`](../src/Marfagenez.Workbench/SystemBrief.cs), [`SYSTEM-BRIEF.md`](../SYSTEM-BRIEF.md), [`scripts/verify-workbench.ps1`](../scripts/verify-workbench.ps1).
11. Основной DB имеет 1 orphan CAS file и не имеет backup_state — `SYSTEM-BRIEF` status `warn`. Это ожидаемая граница (health честно показывает), или перед объявлением «готово» нужно чистить/делать backup? Не запускать backup/изменения DB без разрешения владельца.

### 2.5. Actors, imports, legacy

12. `msg send` теперь ставит event actor = `--from`, но `--from` — просто строка в CLI; нет аутентификации отправителя. Считать ли это корректной атрибуцией или ложной? Проверить `MessageSend` в [`Program.cs`](../src/Marfagenez.Workbench/Program.cs).
13. `RequireExplicitActor` проверяет только наличие `--cabinet`/`--system`/env, а cabinet existence — только в `link add` (F-14 partial). В каких ещё командах можно передать несуществующий `--cabinet`? Нужен ли общий guard?
14. `math import-kg` без `--commit` пишет `unpinned`; `import-graph-v1-pilot.ps1` требует `-Db`. Но `math import-kg` всё ещё имеет default main DB? Проверить, нужен ли явный guard для всех заполняющих импортов, а не только пилота. Legacy v0 команды (`math add`, `lit ...`) остаются активными — считать ли это нормальным coexisting legacy или нужна явная `--legacy` маркировка?

### 2.6. Что осталось deferred / как честно классифицировать

15. F-07 auto-stale/retraction, F-12 stance lifecycle/target resolution, F-13 acceptance revision binding, F-15 CHECK constraints, F-16 legacy marking, F-19 two-phase backup, F-20 event-sourced registry, F-21 FK/locator validation, F-22 result_ref resolution, F-23 impact direction. Проверить, что ни один из этих пунктов не спрятан как «done» в актуальных доках; предложить, какие пометить `deferred`, `partial` или `out-of-scope`.
16. `run.ps1 verify` (319 PASS, включая pilot importer smoke) не запускает Lean-пилоты/сборку Mathlib; cold-start eval 6/6 — отдельный скрипт после правки бюджета 4000; scored coding-agent benchmark только preregistered. Достаточно ли этого для текущего closeout-заявления или нужны CI/Playwright/Lean jobs?

## 3. Как проверить

1. Прочитать [исходный подробный бриф](2026-12-25-normal-contour-closeout-audit-brief.md) и [ответ на findings](2026-12-25-normal-contour-audit-response.md), затем текущий diff/файлы из §1.
2. На Windows (или статически) проверить `./run.ps1 verify`, `./evals/cold-start-recovery.ps1`, `graph digest` на default DB; **не** запускать импорт в основной DB. Для PoC — temp DB.
3. Для F1 попробовать обходы: informal checked proof → theorem accept; unknown axiom with/without waiver; core-only without manifest; non-vacuity arbitrary `{}`; acceptance before proof; failed proof after accepted.
4. Для replay — старый row-event без `columns`, миграция с данными, несколько `math_definition_v1` строк, `NOT NULL DEFAULT`, missing columns.
5. Для providers — malformed JSON/HTML, too-large file, arXiv DOI/error feed, OpenAlex DOI/URL; не сохранять внешние full-text PDFs.

## 4. Формат ответа

По каждому вопросу:

```
Q<N>: confirmed | defect | unclear | deferred-correct
Evidence: file:line / command / fixture
Severity: blocker|high|medium|low|question
Reproduction (if defect): ...
Recommendation: ...
```

В конце — список обманутых ожиданий (если есть), список непроверенного, и вердикт: можно ли считать post-audit hardening достаточным для следующего шага без научного наполнения.











