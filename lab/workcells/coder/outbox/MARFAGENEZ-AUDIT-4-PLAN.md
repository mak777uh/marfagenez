# MARFAGENEZ — АУДИТ №4: ВСЕ ПУНКТЫ, СТАТУС, ГОТОВЫЙ КОД

**База:** `origin/master df7a9d81` (2026-12-01).
**Источники:** аудит A (научный), аудит B (репозиторий), `docs/audit/2026-12-01-consolidated-audit.md`, `docs/audit/2026-12-01-VALIDATION.md`.

## 0. Статус на df7a9d81

| проверка | результат |
|---|---|
| `doc_numbers` | ✅ 79 проверок, 372 находки |
| `protocol_checks` | ✅ 6 судящих проверок названы (патч B-12) |
| `unittest` | ✅ 168 тестов, OK (skipped=1) (патч B-10) |
| `check_derived` | ✅ реестр v2 (патч B-03) |
| `questions_count` | ✅ 26 (патч B-04) |
| `strict_support` | ✅ 12,5% (патч B-08) |
| `bypass_flags` | ✅ (патч B-02) |
| `gate_wiring` | ⚠️ 16 находок — измерение (патч B-01) |
| `log_check` | ❌ журнал отстал (зона main) |

## 1. Все пункты аудита A

| # | пункт | статус |
|---|---|---|
| A-1.1 | 7 изолированных миров | P2: Compartment в core |
| A-2.1 | persistence/homeostasis/self-maintenance/closure | P2: 4 независимых теста |
| A-2.2 | поток ≠ запас | P2: два поля |
| A-2.3 | производство ограничений | P2: интервенционное замыкание |
| A-2.4 | термодинамика | P2: балансы массы и свободной энергии |
| A-2.5 | RAF/автопоэзис | `🌐` внешняя литература |
| A-3.1 | KG 88,8% провенанс | ✅ патч B-09 |
| A-3.2 | 325 = 312 + 13 | ✅ METRICS |
| A-3.3 | 24 формулы без evidence | ✅ B-08 |
| A-3.4 | граф противоречий | ✅ B-09 |
| A-3.5 | 3 gap-узла | P2: реестр research_questions |
| A-3.6 | combinatorial discovery | P2 |
| A-4.2 | 317 ≠ 317 законов | ✅ B-05/B-06 |
| A-4.3 | формулы ↔ механизмы | ✅ 19 связей |
| A-4.4 | 24 формулы не интегрированы | P1: submit |
| A-4.5 | 5 стадий формулы | P2 |
| A-4.6 | Lean viability | P2 |
| A-4.7 | formulas-lean-v1 NOT TRUSTED | P2: trusted runner |
| A-5.1 | main — узкое место | P1: три контура |
| A-5.2 | инженерная > научной валидации | P1: научный preflight |

## 2. Все пункты аудита B

| # | пункт | статус |
|---|---|---|
| B-P0-1 | doc_numbers rc=1 | ✅ df7a9d81 |
| B-P0-2 | таблица Lean 61/311 | ✅ B-05/B-06 |
| B-P0-3 | fail-open SKIP ×8 | ✅ B-01 |
| B-P0-4 | bypass-флаги | ✅ B-02 |
| B-P0-5 | S3 не сдан | P1: submit |
| B-P0-6 | строгая опора без определения | ✅ B-08 |
| B-P1-7 | Lean-связи не в KG | ✅ 19 связей |
| B-P1-8 | промоция атомов 7% | P2 |
| B-P1-9 | мосты связности | P2 |
| B-P1-10 | eval-раунд | P2 |
| B-P1-11 | cross-repo мост pond | `🌐` |
| B-P1-12 | BH-FDR, ICC, birth_mode | P2 |
| B-P2-13 | closure-world CW0–CW2 | P2 |
| B-P2-14 | эндогенный регулятор | P2 |
| B-P2-15 | C1 автокаталитический член | P2 |
| B-P2-16 | импорт слепых зон | P2: вариант B-18 |
| B-P2-17 | публикация Zenodo | `🌐` |
| B-P2-18 | herness как runner | `🌐` |
| B-P2-19 | f64-разрыв | P2: вариант B-16 |
| B-P2-20 | dsh-stuck-guard | P2: вариант B-17 |

## 3. Готовый код: patches6/ (12 патчей)

B-01 gate_wiring, B-02 bypass_flags, B-03 derived_registry v2, B-04 questions_count, B-05 lean-таблица, B-06 README 62/290, B-08 strict_support, B-09 contradiction_graph, B-10 lab_metrics fail-soft, B-11 audit-plan, B-12 PROTOCOL, B-13 preflight 4 инструмента.

**Проверено:** 12/12 apply-ok на df7a9d81; после применения unittest 168 OK, doc_numbers/protocol_checks/check_derived/questions_count/strict_support/bypass_flags → rc=0; preflight красный только по log_check.

## 4. Варианты (не в пакете)

B-14 INDEX 344→144 + README 513; B-15 policy_check graph; B-16 f64 interval; B-17 stuck guard; B-18 blind spots; B-19 metrics contours; B-20 decision consent; B-21 metrics v10.

## 5. Порядок

P0: патчи 10–13 → log_check у main → METRICS реген. P1: submit S3, три контура, научный preflight. P2: Compartment, KLD/t_break/σ, KG orphan-cure, литература, Lean. P3: IntegratedWorld. P4: MAS, sandbox.
