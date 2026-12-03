# Аудит выполнения плана 02.12.2026 (T1–T11)

**Дата:** 03.12.2026. **Ветка:** `insurance/F-016`. **План:** `docs/audit/2026-12-02-PLAN.md`.
**Правило этого файла:** на каждый пункт — команда и её фактический вывод, а не «сделано».
Где проверка в обе стороны не проводилась — так и написано.

---

## Волна 1

### T1. `run_preflight`: проверки после `return 0`

| что требовалось | чем подтверждено |
|---|---|
| баннер считает исполненное, а не строки файла | `run.sh:599` инкремент `PREFLIGHT_RUN`, `run.sh:703` печатает `PREFLIGHT_GREEN: $PREFLIGHT_RUN проверок`; прогон: `PREFLIGHT_GREEN: 51 проверок` |
| невозможно зелёное при красной проверке | planted defect: в конец `run_preflight` вставлена `preflight_check planted_defect false` → `PREFLIGHT_FAIL planted_defect (rc=1)`, `PREFLIGHT_RED: провалились: planted_defect`, rc=1; файл возвращён, прогон снова `PREFLIGHT_GREEN: 51 проверок`, rc=0 |
| мёртвые проверки не остаются молча | `inbox_gate` перенесён в секцию `inbox` (там требует `--agent`), `policy_check` вызывается из `tools/` и отдаёт rc=2 `POLICY_CHECK_BROKEN` вместо сравнения с пустой строкой; `docs/PROBLEMS.md` P-024, P-025 |

### T2. Один счётчик и правда в документах

* Единый счётчик: `python3 checks/theorem_count.py --check` → `Всего (Medium+Legacy): 777 теорем в 123 файлах (на диске 126)`; PortProbe считается отдельно и в живое число не входит.
* Подключён в гейт: `grep -c theorem_count run.sh` → 1.
* Правда о коже: `README.md:48` — «**сделано, но вне `Life`**: граница как состояние есть в `core/src/skin.rs`…», то есть README больше не выдаёт кожу за часть `Life`.
* Числа в прозе держат владельцы: `checks/doc_numbers.py` и `tools/live_numbers.py` (оба rc=0 на HEAD).

### T3. SafePressure честно

* Модуль: `laws/Medium/SafePressure.lean`, восемь объявлений, импортирован в агрегаторе (`laws/Medium.lean:88`).
* Сборка: `lake build Medium` → rc=0 (модуль входит в агрегат, значит собирается). Число `jobs`
  из этой строки удалено 03.12: оно плавает между прогонами (`18450` в записи, `18233` при
  перепроверке, `18217` в более старых логах) и как доказательство не годится — доказательство
  здесь `rc=0` и `✓ Medium`, а не счётчик заданий сборки (P-071).
* Двусторонняя проверка: в `blend_ge_two_sqrt` множитель `2 * Real.sqrt (γ * c)` заменён на
  `3 * Real.sqrt (γ * c)` → `✗ Medium/SafePressure (rc=1)`; файл возвращён, дерево чисто,
  модуль снова собирается в агрегате.
* Честность: связь с формулой не выдумана — `P-035`: доказано свойство давления, а не заявленная формула; это записано в реестре проблем.

### T4. `checks/lean_copies_match.py`

* Прибор: копии Lean-модулей сверяются с исходниками; исключения — только явным списком `PROBES`, каждая запись обязана указывать на существующий файл.
* `python3 checks/lean_copies_match.py --selftest` → `SELFTEST: 9 ok, 0 bad`.

### T5. Красные проверки, которые не входят в гейт

* Недостижимых Lean-модулей: `python3 checks/reach.py --strict` → `NOT reached: 0`, `OK: … left out by a named decision (9)`.
* «Инструмент без вызова»: `python3 checks/accepted_tools_wired.py --selftest` → `selftest: OK` (подложенный вызов, заменённый комментарием, краснеет).
* Норма записана: `PROTOCOL.md` §12.3; проблемы P-031…P-033.

### T8. CW1 — статическая сеть

* Код: `core/src/closure.rs` (`self_sustaining()`, `breaks()`, `verdict()`, SCC двудольного графа), тесты `core/tests/closure_structure.rs`.
* Чистое дерево: `cargo test --test closure_structure` → 8 passed, 0 failed.
* Planted defect: `verdict()` заменён на наивный критерий «у каждого есть производитель» → rc=101, тесты цепочки и индекса вне диапазона не проходят; после возврата снова 8/8.
* В гейте: секция `test` гоняет `cargo test --tests`, то есть эти тесты входят в общий прогон.
* Отчёт: `research/closure-world/CW1-STRUCTURE.md`; паспорт обновлён (`docs/models/closure-world.md`).

### T9. Очередь дизайнов в git

* `git ls-files docs/designs | wc -l` → 7 из 7 файлов на диске (untracked нет: `git status --porcelain -- docs/designs` пуст).
* В git также 25 файлов `docs/agent/MSG-*.json` и 14 `docs/agent/LEAN-RESULT-*.json`.

## Волна 3

### T6. `C ∝ CAP`

* Модуль `laws/Medium/TailCapComposition.lean`, девять объявлений; собирается в агрегате.
* Вердикт `not_formalizable` по определению: «C ∝ CAP» — переобозначение (`cap_split_free`), фальсифицируема только независимость наклона `C/CAP` от горизонта; связь с формулой **не** добавлена. Отчёт: `docs/audit/2026-12-02-T6-tailcap-result.md`, проблема P-039.

### T7. Цепочка D-Q7

* Модуль `laws/Medium/Dq7Chain.lean`, шестнадцать объявлений, импортирован в агрегаторе.
* Сборка: `lake build Medium` зелёный; `tools/lean_changed.sh --base HEAD` → `✓ Medium`, `✓ Medium/Dq7Chain`.
* Planted defect: `2 * p ^ 2` → `3 * p ^ 2` в `sigmaStep_sq` → `✗ Medium/Dq7Chain (rc=1)`, `unsolved goals`; после возврата rc=0.
* Граф: `python3 tools/lean_module_graph.py` → узлов 126, внутренних рёбер 67, одиночек 60, компонент 67 (до T7: 125 / 59 / 65 / 72).
* Отчёт: `docs/audit/2026-12-02-T7-dq7chain-result.md`.

### T10. Долг лаборатории в реестр

* `python3 tools/reg_artifact_audit.py --check` → `легенда реестра совпадает с деревом: каждая строка отвечает, чем себя перепроверить`.
* Подключён как `preflight_check reg_artifact_audit` (`run.sh:689`); проблемы P-026…P-030.

### T11. FINDING без артефакта

* `python3 checks/finding_artifacts.py` → `FINDING_ARTIFACTS_WARN: 18 дефектов из 18 записанных в долге — унаследованный долг, не отказ (строгий режим: --strict)`.
* Граница измерена и равна константе (`DEBT_LIMIT = 18`); рост долга краснеет, `--strict` краснеет на любом дефекте. Проблема P-034.

---

## Регресс целиком

* `bash run.sh preflight` → `PREFLIGHT_GREEN: 51 проверок`, rc=0.
* `bash run.sh test` → `библиотек: 65, passed: 496, failed: 0`, rc=0, `ВСЁ ЗЕЛЁНОЕ`.
* `python3 checks/lean_axioms.py` → `теорем под #print axioms: 754`, `Аудит аксиом чист: только propext, Classical.choice, Quot.sound`.

## Где проверка в обе стороны НЕ проводилась

Названо прямо, чтобы аудит не читался как больше, чем он есть:

| пункт | что проверено | чего нет |
|---|---|---|
| T2 | `theorem_count --check`, `doc_numbers`, `live_numbers` на чистом дереве | подложить расхождение в документ и увидеть красное — не делалось |
| T9 | `git ls-files docs/designs` = `ls docs/designs` | удалить файл из индекса и увидеть красное — не делалось |
| T10 | `reg_artifact_audit --check` на живом реестре | подложить строку без артефакта — не делалось |
| T6 | сборка модуля и вердикт `not_formalizable` по определениям | planted defect не применим: вердикт — это разбор формулировки, а не предикат кода |

## Что осталось открытым (не входит в план, но названо)

| проблема | состояние |
|---|---|
| P-036 | Устав лаборатории отстал от `rights.json` (публикация задач) — территория владельца устава |
| P-038 | gap-узлы в `kg/` — территория lit |
| P-043 | `PROTOCOL.md:205` заявляет число проверок, которого нет в дереве |
| P-044 | **исправлено** этим циклом: `tools/lean_changed.sh` не мог позеленеть |
| P-045 | сжатие виртуального диска WSL: тридцать четыре гигабайта заняты впустую, нужен доступ владельца машины |
| чужие красные | `map_coverage` (`literature/map/coverage.json` отстал на один work), `gate_wiring` (предсуществующее) — территории lit и main соответственно |
