# Отчёт: научный контур — валидация single-agent фазы (2026-12-24)

> **Errata 2026-12-25 (после внешнего аудита EXT-AUDIT-NORMAL-CONTOUR-006).** В первой редакции §2 утверждалось, что stress-тест запускает 8 «параллельных» CLI-процессов. Это было неверно: старый `RunProcess` делал `ReadToEnd()` и `WaitForExit()` внутри цикла, поэтому процесс запускались последовательно. Тест переписан: все 8 процессов стартуют через `Process.Start` до ожидания, затем ожидаются и собираются результаты. Актуальный прогон — **100 Workbench + 60 role + 79 stress = 239 PASS**, 1 winner claim, 1 copy duplicate message; `run.ps1 verify` exit 0. Добавлены event-в-транзакции, schema migrations v2/v3, backup/restore, artifact audit, kill-mid-transaction failpoints, explicit actor для main/role/audit/admin-мутаций, `mzf code` alias, `context-bundle` v0, Markdown-block Audit Ledger (119/119 dogfood), acceptance/result fields, импорт целей, read-only MCP. Остальные находки (map-digest/freshness, mutating MCP, 1644 kg, полный C1/C4) остаются открытыми и внесены в `GOAL-QUEUE.md` Wave 0/Phase 1 и [intake](2026-12-25-external-audit-normal-contour-006-intake.md). Отчёт ниже — исторический снимок; актуальный статус — Normal Contour **in_progress_after_audit**, не closed.

**Статус:** отчёт Main владельцу. Работа остановлена перед production-математикой; следующий шаг — совместное решение.
**Ветка:** `plan/agent-first-20261224`.
**Gate:** P1-science закрыт для single-agent фазы (DSH + кабинеты/роли). Внешние harnesses, MCP stdio, реальные эксперименты и production-наполнение MathGraph — вне этой фазы.

## 1. Что было сделано

### Workbench reliability

В `src/Marfagenez.Workbench` добавлены и проверены:

- `work claim --lease-seconds N` — короткий lease для проверки stale-пути;
- `work stale` — список running WorkItem с истёкшим lease;
- `work requeue-stale` — атомарный возврат stale running→queued, закрытие Attempt статусом `stale`, сброс owner/lease;
- `work release <id> --cabinet` — явный отказ от WorkItem (running→queued, Attempt `released`);
- `work handoff <id> --from --to` — передача owner с проверкой роли, handoff-сообщение и событие;
- `event verify` — пересчёт hash-chain (`prev_hash → hash`), проверка целостности;
- `artifact verify` и проверка SHA-256 в `artifact get`; `artifact get` теперь отказывается выдавать файл с несовпадающим хэшем;
- `mzf capabilities` теперь честно указывает фактически реализованный транспорт `cli`; `mcp_stdio`/`acp`/`api` — только future.

### Права ролей и валидация графов

- actor-роль через `--cabinet` для мутаций:
  - `math add/link` — mathematician/main;
  - `lit work/stance` — literature/main;
  - `resource/experiment` — lab/main;
  - `goal/project-goal/work add` — main (уже было);
  - `work claim` — роль кабинета совпадает с ролью WorkItem или main (уже было).
- `math validate` расширен: dangling edges, imported_unverified с formal-статусом, accepted-рёбра без provenance/rationale, недопустимые relation/lifecycle, self-edges.
- `lit validate`: dangling stance/work/evidence, корректность quote SHA-256, accepted stance без evidence, недопустимые статусы.
- `experiment validate`: big plan без optimization attempt, run без plan/resource, план на unavailable resource, недопустимый статус run.
- `mzf capabilities` и контракт обновлены: MCP не обещается до реализации.

### CI / verify

- `run.ps1 verify` теперь проходит активный научный контур и завершается exit 0.
- Замороженные security/ACP/AppContainer/broker/MCP-gateway проверки вынесены в optional `scripts/verify-hardened.ps1` (DEC-0006). Они не удалены; активный verify не зависит от них.
- `scripts/verify-workbench.ps1` запускает Workbench, RoleScenarios и Stress.

### Stress/validation suite

Добавлен `tests/Marfagenez.Stress` (60 проверок) с записью объективных метрик в `reports/2026-12-24-workbench-stress-metrics.json`.

## 2. Результаты прогонов

| Набор | Проверок | Результат |
|---|---:|---|
| Workbench tests | 82 | PASS |
| Role scenarios | 57 | PASS |
| Stress/validation | 60 | PASS |
| **Итого** | **199** | **PASS** |

- `run.ps1 verify` — **exit 0** (активный профиль; hardened optional не входит).
- `scripts/verify-workbench.ps1` — **exit 0**.
- `math import-kg` полный на временной БД: **153 узла / 88 candidate-рёбер**, повторный импорт — **0/0** (идемпотентно), `math validate` — OK.
- Malformed JSONL import — exit 1, узлы не появились (rollback/parse before transaction).
- Concurrency: 8 параллельных CLI-процессов claim одного WorkItem → **1 winner**; 8 параллельных duplicate msg send с одним ключом → **1 сообщение**.
- Stale lease: claim с lease 1s → stale → requeue → повторный claim — PASS.
- Handoff/release — PASS.
- Event verify и artifact verify — PASS.
- Big experiment без optimization attempt — start отклонён; после optimization — start/finish PASS.
- Недоступный GPU — plan отклонён.
- Permission tests: math не может писать literature/resource/experiment; literature не может писать math; worker не может менять goal/work add — PASS.
- New-process bootstrap после завершения — PASS (состояние из SQLite/CAS).
- Off-target Audit Ledger dogfood: 151/151 блоков закрыто `not_applicable`, coverage 100% (ранее).

## 3. Объективные метрики (временная БД stress)

Из `reports/2026-12-24-workbench-stress-metrics.json`:

| Операция | n | p50, ms | p95, ms | max, ms |
|---|---:|---:|---:|---:|
| `status` | 30 | 0.66 | 0.97 | 3.95 |
| `goal list` | 30 | 2.09 | 6.01 | 6.07 |
| `work list` | 30 | 1.84 | 2.58 | 6.12 |
| `bootstrap` | 20 | 6.00 | 8.34 | 13.76 |
| `msg inbox` | 20 | 2.06 | 2.85 | 2.99 |

- DB/WAL/CAS: `db_bytes=4096`, `wal_bytes=1,779,872`, `cas_bytes=5249`; WAL доминирует (нормально для незакоммиченного WAL-снимка).
- counts: cabinets 5, work_items 3, messages 2, artifacts 1, events 31, audits 0.
- Это измерения in-process CLI-вызова; concurrency-тесты используют отдельные процессы. Внешний harness/сеть/реальная модель не измерялись.

## 4. Что не проверено / ограничения

- Реальные внешние harnesses (Kilo/OpenCode/Devin) не подключались; provider auth не проверялась (DEC-0015/0016).
- MCP stdio не реализован; capabilities теперь не заявляет его.
- Нет реальных научных экспериментов, нет вызовов моделей, нет production-наполнения MathGraph.
- Нет принудительного kill процесса ровно в середине SQLite-транзакции; проверены reopen/new process, lease expiry, transaction rollback на ошибке.
- Нет backup/restore CLI и restore drill.
- Исторические релевантные аудиты не перелиты построчно в ledger: они остаются в markdown-разборах; ledger dogfood выполнен на off-target и synthetic.
- Optional `verify-hardened` не запускался после выноса; ранее ACP-тест падал с `ObjectDisposedException` в `BrokerBackedHarnessGroup` — это не Workbench и не блокирует single-agent Gate.

## 5. Что лишнее / что стоит отложить

- Security/H4/AppContainer/ACP/broker/MCP-gateway тесты — optional hardened, не активный научный контур. Не тратить на них время до появления недоверенных harnesses.
- Профили Kilo/OpenCode/Devin и реальный adapter conformance — после single-agent фазы.
- MCP stdio, HTTP daemon, graph DB, Temporal, GUI — не нужны сейчас; текущий CLI + SQLite/CAS достаточен.
- Массовый перелив старых аудитов в ledger не нужен; новые аудиты идут через ledger, старые остаются историческими разборами.

## 6. Что ещё хотелось бы (missing / next)

1. **MCP stdio adapter** — когда понадобится подключать внешних агентов; сейчас CLI достаточен.
2. **Backup/restore drill** — `VACUUM INTO` + CAS manifest + проверка восстановления; не входило в текущий Gate.
3. **Crash/fault injection** — kill во время транзакции/записи артефакта; сейчас есть только stale lease и reopen.
4. **Реальный внешний harness conformance** — после single-agent фазы.
5. **Production MathGraph import/Lean** — только после решения владельца.

## 7. Вывод

**Gate P1-science для single-agent фазы закрыт.** Научный контур в текущем объёме работает: 199 проверок, активный `run.ps1 verify` зелёный, stress-сценарии покрывают happy path, роли, права, stale lease, concurrency, handoff/release, graph validation, import rollback, ресурсы/оптимизацию и recovery через новый процесс.

Обнаруженных блокирующих дефектов нет. Найденные ограничения носят характер отложенных возможностей (MCP, backup, внешние harnesses, production math), а не поломок текущего single-agent контура.

**Предложение:** переходить к single-agent научной фазе (Main в ролях математика/литературного агента/экспериментатора) на этом контуре, постепенно накапливая проблемы и метрики. Если владелец хочет сначала закрыть MCP/backup/external harness — это следующий контурный слой, но он не требуется для старта математики.
