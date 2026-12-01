# MARFAGENEZ — АУДИТ №3: ПЛАН ВСЕХ ПУНКТОВ + ГОТОВЫЙ КОД

**База:** `origin/master ee96cead` (2026-12-01, T-P2-6 translation notes).
**Источники:** аудит A (научный), аудит B (репозиторий), `docs/audit/2026-12-01-consolidated-audit.md`, `docs/audit/2026-12-01-VALIDATION.md`.
**Режим:** read-only по дереву; правки — в ветке coder; к master ничего не применено.

## 0. Уже сделано на master (не переделывать)

| пункт | факт |
|---|---|
| K-1 мост `CODE-2026-0001` | ✅ integrated |
| K-2 `sorry_code.py` | ✅ в гейте |
| K-3 департамент `code` | ⚠️ влит, остаток X-05 |
| K-4 `rights.json` | ✅ есть, остаток `autonomy.json` |
| K-5 `trust_level` | ✅ v9 + `trust_check.py` |
| K-6 `lab_metrics` | ✅ влит |
| T-P1-2 реестр формула↔теорема | ✅ 19 связей / 12 формул |
| T-P1-4 профиль graph steward + M-03 | ✅ `ROLE-graph-steward.md` + `strict_front.py` |
| T-P2-1 две независимые сборки | ✅ `trusted_reproducibility.py`, selftest 5/5 |
| T-P2-5 научные метрики | ✅ |
| T-P2-6 translation notes | ✅ 12 величин, 14 сопоставлений |
| INV-13 v2 автономия экспериментов | ✅ |

## 1. Что осталось (измерено на ee96cead)

| # | дефект | измерение |
|---|---|---|
| 1 | гейт красный | `bash run.sh preflight` → красный по `log_check` (8 коммитов) |
| 2 | doc_numbers | 5 расхождений: 73→79 проверок, 371→372 находки |
| 3 | protocol_checks | 6 проверок не названы в PROTOCOL |
| 4 | fail-open SKIP | 8 lane: удаление чекера → зелёный |
| 5 | судящие не в all | `gate_start` 5, новых 8 нет |
| 6 | bypass-флаги | 2 флага, следа нет |
| 7 | реестр производных | v2 на 3 артефакта, `TAB` |
| 8 | строгая опора | `strict_front` есть, но `TAB` |
| 9 | граф альтернатив | 0 рёбер contradicts |
| 10 | README/INDEX | 297–301 вместо 513; 344 вместо 144 |
| 11 | METRICS | pin 829c76b7 вместо 85f00597 |
| 12 | журнал | 8 коммитов не названы |
| 13 | тест | 1 ошибка: lab_metrics без БД |

## 2. Готовый код: 12 патчей (patches5/)

| патч | файлы | что |
|---|---|---|
| B-01 | `checks/gate_wiring.py` | fail-open SKIP и неподключённые судящие → FAIL |
| B-02 | `checks/bypass_flags.py`, `docs/agent/GATE-BYPASS.md` | обход гейта обязан быть заявлен |
| B-03 | `tools/derived_registry.json`, `tools/check_derived.py` | реестр v2 + мета-чек |
| B-04 | `tools/questions_count.py`, `docs/QUESTIONS.md` | 14 → 26 |
| B-05 | `checks/doc_numbers.py` | таблица Lean под проверкой |
| B-06 | `README.md` | 62/290 |
| B-07 | `docs/BRIEF-for-models.md`, `docs/LAWS.md`, `NOT-CLAIMED.md` | 79 проверок, 372 находки |
| B-08 | `tools/strict_support.py`, `docs/agent/STRICT-SUPPORT.md` | 12,5% (18/144) |
| B-09 | `tools/contradiction_graph.py` | граф альтернатив |
| B-10 | `tools/lab_metrics.py` | fail-soft без БД |
| B-11 | `docs/audit/2026-12-01-PLAN.md` | K-3 остаток, K-4/5/6 |
| B-12 | `PROTOCOL.md` | 6 судящих проверок |

## 3. Проверено

- 12/12 патчей применяются к `85f00597` без конфликтов;
- после применения: `preflight` зелёный по log_check, doc_numbers, protocol_checks, ci_workflow;
- `unittest` → OK (skipped=1), 131 тест;
- `check_derived`, `questions_count`, `strict_support` → rc=0;
- `gate_wiring` → 16 находок (измерение);
- `bypass_flags` → rc=0.

## 4. Чего не проверяет этот репо

pond / herness / morphogenesis, C-39 Kim et al., `control.db`, мосты, `/root`, состояние машины — `🌐`.

## 5. Порядок

**P0:** патчи B-01…B-12 → `run.sh all` у main → METRICS реген → записи журнала.
**P1:** реестр правил, метрики v10, роли, очередь из БД.
**P2:** Compartment, KLD/t_break/σ, KG orphan-cure, литература, Lean.
**P3:** IntegratedWorld, интервенционное замыкание, scoreboard.
**P4:** MAS-бенчмарк, sandbox, trusted runner.
