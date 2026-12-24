# Внешний аудит нормального научного контура — intake и решения Main

**ID:** EXT-AUDIT-NORMAL-CONTOUR-006
**Дата получения:** 2026-12-25
**Источник:** внешний независимый аудит, передан владельцем; полный текст — в сообщении владельца/чате, здесь зафиксирован структурированный intake и решения Main.
**Снимок:** `91c603d635d9a963bc38685148ec3727b0fdfcb0` (master `dc914389` = снимок + docs-коммит).
**Статус:** **принят**; предыдущий вывод «Gate P1-science закрыт» признан **преждевременным**. Normal Contour — цель, но перед фичами обязателен Wave 0 целостности.

> Аудит не исполнялся на локальной Windows 11; находки статические. Часть выводов требует воспроизведения локально. Тем не менее критические дефекты подтверждаются исходным кодом и должны быть исправлены до расширения функциональности.

## 1. Критические находки (приняты)

| ID | Уровень | Находка | Решение Main |
|---|---|---|---|
| F-01 | H | Governance-мутации не пишут событий (`goal`, `audit`, `decision`, `project-goal`, `msg ack`, `heartbeat`); события часто вне транзакции; конкурентный `LogEvent` может развилить hash-chain | **Исправлять первой волной**: событие в той же SQLite-транзакции, `BEGIN IMMEDIATE`, покрытие всех мутаций, tamper/concurrency тесты |
| F-02 | H | «8 параллельных процессов» в stress фактически последовательны (`RunProcess` ждёт выхода) | **Переписать тест на реальный параллельный запуск**; пересобрать отчёт и не заявлять непроверенное |
| F-03 | H | `artifact put`: нет fsync, возможна гонка temp/rename, orphan CAS; path traversal в `artifact get/verify` | Валидировать 64 hex SHA; `FileStream` + `Flush(true)` + атомарный rename; единый manifest/торрант-тест |
| F-04 | H | WorkItem FSM не охраняется; `done` на queued проходит; owner не проверяется; нет mission/acceptance/deps; lease не очищается | Охранять переходы, проверять владельца, очищать owner/lease; acceptance/result; полный FSM в C4 |
| F-05 | H | Статусные оси MathObject — свободный текст; нет guarded transition; validate не проверяет enum | Валидировать enum при записи; `math validate` проверяет все оси; отдельные evidence-переходы |
| F-06 | M | `SqliteCacheMode.Shared`; `LogEvent` вне транзакции; deferred transactions | `Cache=Private`, `busy_timeout=10000`, `BEGIN IMMEDIATE`, event внутри транзакции |
| F-07 | M | ACL opt-in: без `--cabinet` все права; `decision`, `impact`, `work done/handoff/heartbeat` не проверяют actor | Ввести явный actor/system; owner-проверки; роль-проверки мутаций; system actor писать в события |
| F-08 | M | `import-kg`: 153 из 1644 узлов; молча теряет 30 рёбер; GUID рёбер; магический commit | 100% accounting ledger; deterministic IDs; quarantine/accounting; не смешивать experiment/evidence с math_node |
| F-09 | M | Audit Ledger режет по строкам, включая code fences; disposition перезаписывается; нет связи с goal/decision | Markdown-AST блоки, span anchors, append-only revisions, ссылки на goal/decision |
| F-10 | M | Лаборатория: start не перепроверяет availability; finish принимает любой status; нет реального runner/env/manifest | Реальный runner, строгий status enum, rerun, manifest, failure classes |
| F-11 | M | Bootstrap без бюджета; schema без миграций; `capabilities` создаёт БД | ContextBundle ≤2000 токенов; миграции; capabilities должен работать read-only/без создания БД |
| F-12 | M | WAL доминирует; raw-copy backup потеряет данные; нет checkpoint | Backup через `VACUUM INTO` + CAS manifest; restore drill; WAL checkpoint |
| F-13 | L | Goal deps не валидируются (циклы, cancelled); FIFO; нет decision record | Валидировать DAG, статусы, supersede; goal reorder → decision/event |
| F-14 | L | Handoff не создаёт новый Attempt; sender не валидируется; msg error 19 too broad | Сегменты исполнения/новый Attempt; явный actor; yz. |
| F-15 | L | Тесты перекошены в happy-path; нет tamper/overwrite/kill/replay; magic 153/88 | Реальные негативы и fault injection; counts из данных, не магические |
| F-16 | L | `Program.cs` монолит | **План: разделить на доменные partial-файлы при первом касании** |

## 2. Что уже исправлено в этом срезе (WIP, 2026-12-25)

- `WorkSetStatus` теперь требует running-статус, проверяет owner/Main при `--cabinet`, очищает `owner_cabinet` и `lease_until`; переход из queued в done больше не проходит.
- `WorkHeartbeat` принимает `--cabinet`/`--lease-seconds`, проверяет owner/Main, пишет событие.
- `BeginWrite` (`BEGIN IMMEDIATE`) и `LogEvent(tx)` внедрены; ключевые мутации (claim, requeue, release, handoff, work status, heartbeat, audit ingest/dispose/close, goal add/reorder/status, decision add, project-goal, msg ack/send, artifact put, experiment start/finish, math import-kg) пишут событие в той же SQLite-транзакции.
- `WorkHandoff` закрывает Attempt `handed_off`, увеличивает `attempt_no` и создаёт новый Attempt для нового owner.
- `MessageSend` проверяет sender/recipient cabinet и пишет событие атомарно.
- SQLite: `Cache=Private`, `busy_timeout=10000`, `synchronous=FULL`; `capabilities` больше не открывает/создаёт БД.
- CAS: валидация 64-hex SHA в `artifact get/verify`, fsync+atomic rename, event в транзакции.
- Math: enum-валидация при `math add`/`math link`, self-edge запрещён, accepted edge требует rationale+provenance; `math validate` проверяет все оси/edge status.
- `lit validate` исправлен: `accepted` больше не противоречит списку статусов.
- Experiment: start перепроверяет availability и запрещает повторный запуск плана; finish валидирует enum и уже завершённый run.
- Goal: проверка существования deps/циклов; валидация статусов.
- Stress-тест переписан на реально параллельный запуск 8 процессов.
- 2026-12-25, продолжение Wave 0: все оставшиеся `LogEvent`-вызовы переведены в ту же SQLite-транзакцию; добавлены schema migrations (`user_version`, v2: acceptance/result columns), `mzf backup` (`VACUUM INTO` + CAS manifest + event head), `mzf restore --to` с проверкой integrity/FK/event chain/CAS, `mzf artifact audit` (missing/mismatch/orphan), local NTFS guard, explicit actor requirement для main/role-мутаций (`--cabinet` или `--system`/`MZF_ACTOR=system`), failpoints для kill-тестов, тонкий `mzf code` alias и `context-bundle` v0. Итог: **94 Workbench + 57 role + 70 stress = 221 PASS**; `run.ps1 verify` exit 0. Подробности — `reports/2026-12-25-wave0-validation.md`.

## 3. Принятые решения по порядку

1. **Wave 0 — блокирующий фундамент** (до C1/C6/C7): event integrity + actor/FSM + CAS safety + SQLite migration/backup + истинный parallel/kill stress + исправление ложных утверждений отчёта.
2. **C10.1 — очередь как данные** переносится вперёд: импорт C-пунктов в Workbench `goal`, экспорт Markdown, docs sync.
3. Далее по аудиту: **C3 → C1/C4 → C5 → C8 → C6 → C7 → C9**; MCP stdio (C2b) — после стабилизации домена/перед внешней фазой.
4. **Gate Normal Contour** не должен требовать все C1–C9 до первого научного цикла; нужны Wave 0 + Phase 1 (ContextBundle/CodeMap) и ранний вертикальный цикл после них. Это изменение плана будет внесено в `GOAL-QUEUE.md`; окончательная формулировка Gate — после решения владельца.
5. **Не делать сейчас**: multi-language Tree-sitter/SCIP, daemon/HTTP MCP, автоматические краулеры всех провайдеров, графовые БД/RDF/RO-Crate runtime, GUI, возврат H4/security-гейта.

## 4. Ответы владельца 2026-12-25 (DEC-0019)

- **Практическая ось:** первый benchmark — **coding-agent continuity/recovery**.
- **Графы:** MathGraph и научный (Publication/Evidence) граф создаём **с нуля, с первых принципов**; старые форматы не переносим и не считаем каноном. Сначала проектируем оптимальный формат, потом заполняем. `marfagenez1`/`recovered-historical-intake` — справочный источник.
- **Порядок:** после Wave 0/формата — агент-математик переносит математику из старого архива; затем ищет дополнительную математику в старых экспериментах; затем научный граф; Main анализирует результаты. Старые данные сейчас не трогаем; позже возможен отдельный агент-модель для переноса интересного.
- **Lean:** ставить/использовать стабильную Lean 4 + mathlib; уже установлены Lean 4.33.1, elan 4.5.0, Lake 5.0.0; выбрать совместимую стабильную версию.
- **Данные:** `MARFAGENEZ_HOME` по умолчанию — `C:\MarfagenezData`.
- **PR/архив:** PR #125/#120 заморозить/закрыть как архив; старые аудиты 001–003/off-target — архив.
- **Роли:** одна DSH-сессия Main; роли через кабинеты и `mzf` CLI/MCP; внешние процессы/субагенты позже.
- **Первое наполнение:** не `recovered-historical-intake` и не старый граф; только после проектирования нового формата.

## 5. Честная коррекция

- Отчёт `scientific-contour-validation-report.md` содержал overclaim: «8 параллельных процессов» и «Gate закрыт» без учёта перечисленных дефектов. В отчёт будет добавлена **Errata** с исправлением после пересборки тестов.
- `GOAL-QUEUE.md` и Gate criteria будут обновлены: Wave 0 + phased план; математика не начинается до Wave 0.
- До исправления и пересборки **не считать Normal Contour готовым**; статус — `in_progress_after_audit`.
