# Разбор непоглощённых веток (BRANCH-TRIAGE, P-002) — 08.12.2026

READ-ONLY разбор: ничего не влито и не удалено. Метод: для каждой ветки —
собственный дифф (merge-base…ветка), судьба каждого затронутого файла в текущем
master (не менялся / изменён мастером / удалён), затем проверка перекрытия по
содержимому: характерные добавленные строки диффа ветки ищутся дословно в
origin/master (`git grep --fixed-strings origin/master`). Числа ниже — вывод
этого скана (коммиты/строки git), не проза отсчёта.

## Тяжёлые ветки конца ноября (решение — за владельцем)

| ветка | комм. вперёд | мастер ушёл | строк (+/−) | что делает | судьба файлов в master | перекрытие | рекомендация |
|---|---|---|---|---|---|---|---|
| `agent/life-hot-loop-allocation-2026-11-28` | 27 | 1720 | 2054/258 (27 файлов) | perf: убрать лишние аллокации из горячего цикла `Life::step`; плюс переносы трейс-фиксов и лаб-стека (merge-каскад) | ядро (`life.rs`, `trace.rs`, `organism.rs`, `lib.rs`) изменено мастером (05.12 — Q-041 переработал Life); нетронуты только `bench_life.rs`, `field.rs`, `PERFORMANCE.md` | 1 из 8 проб | не вливать целиком. Ядро (аллокации) проверить точечно: если оптимизации нет в текущем `life.rs` — ручной порт одного perf-коммита; иначе архив |
| `agent/trace-config-provenance-2026-11-28` | 24 | 1720 | 1760/218 (25 файлов) | round-trip версионированного манифеста конфигурации трейса, policy roster; несёт лаб-стек каскадом | все ключевые файлы изменены мастером | 2 из 8 проб; ядро вошло другим маршрутом: `188dd76e` (861au «trace round-trip»), `3cee998c` (B4: manifests carry toolchain provenance) | суперседед → архив |
| `agent/experiment-result-identity-2026-11-28` | 19 | 1720 | 1349/202 (12 файлов) | identity результатов: атомарная запись JSON с переводом строки, MIME-валидатор, миграции upload-provenance, границы upload | лаб-контур переписан в декабре (P-084/P-096/P-097/P-199, цикл 886) | 3 из 8 проб (ownership `Gone`, regex experiment_id — в master; bounds — нет) | по существу суперседед → архив; при разборе долга сверить bounds-валидацию |
| `audit/audit-merge-2026-11-30` | 17 | 1306 | 849/120 (23 файла) | kg-reachability: вывод изолированных узлов; fail-closed запись Lean-конструктора; доки | все изменённые файлы изменены мастером | 8 из 8 проб — полностью в master | суперседед → архив |
| `agent/lab-queue-expiry-2026-11-28` | 15 | 1720 | 1089/136 (9 файлов) | expiry очереди задач: тесты отмены/lease, MIME-валидатор, миграционные аудиты | lab-стек ушёл далеко (lease TTL, идемпотентный cancel) | 2 из 8 проб | перекрыто → архив |
| `agent/lab-projections-crash-safe-2026-11-28` | 10 | 1720 | 934/127 (9 файлов) | атомарная публикация проекций (directory exchange) с восстановлением после сбоя; миграция upload-provenance с legacy-сиротами | проекции в master есть (`v2_ops.py`), но crash-safe публикация и legacy-миграция не подтверждены | 1 из 8 проб | архив с оговоркой: владельцу сверить, реализована ли crash-safe публикация иначе |
| `agent/trace-config-identity-2026-11-28` | 9 | 1710 | 615/25 (5 файлов) | полный отпечаток начального состояния (`state_words`), канонический run-config, sha256-хелперы, трейс-метаданные | `field.rs` и `sha256.rs` в master НЕ ТРОНУТЫ (для них влитие дёшево); `life.rs`/`trace.rs`/`lib.rs` ушли | 1 из 8 проб | потенциально уникальная функциональность → кандидат на ручной порт, решает владелец |
| `agent/lab-intake-safety-2026-11-28` | 8 | 1720 | 870/91 (9 файлов) | безопасный intake: scope blob-переиспользования, отказ hardlink-файлов store, bounded uploads | `v2_ops.py` активно переписан мастером | 4 из 8 проб | в основном перекрыто → архив; сверить hardlink-защиту store |
| `agent/trace-hotloop-port-2026-11-28` | 6 | 1698 | 494/46 (6 файлов) | пофайловый port(trace/perf) той же perf-работы: `field.rs`, `life.rs`, `organism.rs`, `trace.rs`, `lib.rs`, `step_invariants.rs` | `field.rs` не тронут мастером, остальное ушли | 1 из 8 проб | дубль ядра ветки life-hot-loop → судьба общая с ней |
| `agent/red-line-fixes-2026-11-28` | 0 | 1697 | — (нет собственного диффа) | 861an: red-line фиксы лаба (fixture v2, lease ceiling, v4 backfill, dependency sha, CLI snapshot) | tip — предок master | полностью поглощена | удалить безопасно (решение владельца) |

## Свежие ветки 04–05.12 (vibe/*, main, lit, audit) — коротко

Поглощены (0 своих коммитов, tip в master): `vibe/code-worker`,
`vibe/experiments-worker`, `vibe/experiments-worker-2`, `vibe/fix-p199`,
`vibe/knowledge-worker`, `vibe/merge-master`, `vibe/m2a-parallel`,
`vibe/p164-anchor-quote`, `vibe/p169-lit-records`, `vibe/ver-cwlin` —
безопасны к удалению по решению владельца.

Вошли в master другим маршрутом (файлы прибора уже в master):
`vibe/spectral-boundary` (`checks/spectral_boundary.py` есть),
`vibe/transfer-pairs` (`checks/transfer_pairs.py` есть),
`vibe/m1-analytic` (`checks/budget_analytic.py` есть),
`vibe/flow-ledger` (`checks/flow_mass_ledger.py`, `checks/division_spectrum.py`
есть). Удаление их веток — по решению владельца.

Не влиты с содержимым (кандидаты на разбор, владелец решает):

| ветка | вперёд | строк | что содержит | чем перекрыта |
|---|---|---|---|---|
| `vibe/m2c-cache` | 1 | 1721 | кэш прогонов сетки, промахивающийся при любом сомнении | не проверено |
| `vibe/mathtc-gate` | 1 | 1353 | data-гейт закона MATH-TC `I(CAP,g)` | не проверено (файла-прибора в master нет) |
| `vibe/exp-baseline` | 2 | 727 | M-118d: постоянный приток + абляция | не проверено |
| `vibe/lit-anchors` | 1 | 915 | аудит литературных якорей линии CW («0 из 5 подтверждены цитатой») | не проверено |
| `vibe/cleanroom` | 1 | 654 | `lean_cleanroom`: чистая пересборка Lean-модуля из git | не проверено |
| `vibe/p041-schema` | 1 | 557 | `discriminating_prediction`/`decision_delta` в required схемы | не проверено |
| `vibe/leaf-goals` | 1 | 577 | листовые головы: незакрытые места с адресом | не проверено |
| `vibe/problems-audit` | 1 | 403 | аудит 25 открытых записей PROBLEMS (4 fixed, 21 open) | частично устареет (записи закрываются) |
| `vibe/rev-subs` | 1 | 337 | ревью четырёх сдач D-Q7 (три возврата, один приём) | не проверено |
| `vibe/dq-drafts` | 1 | 355/43 | черновик непубликованной задачи не краснит design_queue | не проверено |
| `vibe/p150-index` | 2 | 254 | P-150 closed | не проверено |
| `vibe/role-cards` | 1 | 65/44 | P-032: карточки рабочих без правил main | не проверено |
| `main/roles` | 2 | 110/25 | ROLE.md четырёх ячеек по фактам дерева | не проверено |
| `lit/data-transplant-20261204` | 2 | 3130 | перенос данных карты | данные могли уйти; сверять по существу |
| `audit/snapshot-2026-12-04` | 2 | 28139 | снапшот живых чисел после сборки | НЕ для мержа по построению (снимок состояния) |

## Итог

Прямое влитие тяжёлых ноябрьских веток не рекомендуется ни для одной: master
ушёл на сотни–тысячи коммитов по каждому затронутому файлу. Полностью
суперседед: `audit-merge-2026-11-30`, `red-line-fixes` (поглощена),
`trace-config-provenance`, `lab-queue-expiry`, `lab-intake-safety`,
`experiment-result-identity` (с оговорками по bounds/hardlink). Требуют
точечного решения владельца: perf-ядро `life-hot-loop-allocation` /
`trace-hotloop-port` (проверить, есть ли оптимизация в текущем `life.rs`) и
`trace-config-identity` (отпечаток полного начального состояния); оговорка по
crash-safe проекциям в `lab-projections-crash-safe`. Из свежих — приборы
spectral/transfer/m1/flow уже в master; содержательные не-влитые: `m2c-cache`,
`mathtc-gate`, `exp-baseline`, `lit-anchors`, `cleanroom`, `leaf-goals`.
