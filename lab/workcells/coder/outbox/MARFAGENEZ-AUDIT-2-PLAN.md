# MARFAGENEZ — АУДИТ №2: ПЛАН ВСЕХ ПУНКТОВ + ГОТОВЫЕ ИЗМЕНЕНИЯ

**База измерений:** `origin/master 2215b0ba` → `e7503dee` (2026-12-01).
**Источники:** `docs/audit/2026-12-01-consolidated-audit.md` (K-1…K-6), `docs/audit/2026-12-01-VALIDATION.md`, аудит владельца «Научный аудит» (A), аудит «mak777uh» (B).
**Режим:** read-only по дереву, все правки — в ветке coder, ничего не применено к master.

---

## 0. Что уже сделано на master (не переделывать)

| пункт | факт |
|---|---|
| K-1 мост `CODE-2026-0001` | ✅ integrated `161f0768` |
| K-2 `sorry_code.py` | ✅ в гейте |
| K-3 департамент `code` | ⚠️ влит, но `CODE-* `не публиковался (X-05) |
| K-4 `rights.json` | ✅ есть, `autonomy.json` нет |
| K-5 `trust_level` | ✅ миграция v9, `trust_check.py` |
| K-6 `lab_metrics` | ✅ влит |
| T-P1-2 реестр формула↔теорема | ✅ 19 связей / 12 формул |
| T-P1-4 профиль graph steward | ✅ `lab/workcells/graph/ROLE.md` + M-03 |

---

## 1. Матрица: оба аудита → вердикт → изменение → приёмка

### 1.1. Аудит A (научный)

| # | пункт | вердикт | изменение | приёмка |
|---|---|---|---|---|
| A-1.1 | 7 изолированных миров, интеграции нет | ✅ | план: Compartment в core, `IntegratedWorld` | фазовая диаграфема, три контроля |
| A-2.1 | persistence ≠ homeostasis ≠ self-maintenance ≠ closure | ✅ | 4 независимых теста, не один показатель | 4 отдельных вердикта |
| A-2.2 | поток ≠ запас | ✅ | `Energy flow ≠ Material flow` в модели | два независимых поля |
| A-2.3 | производство ограничений (Boundary→Internal→Boundary) | ✅ | интервенционное замыкание | нокаут реакции → ΔV |
| A-2.4 | термодинамика: свободная энергия, диссипация | ✅ | минимальные балансы массы и свободной энергии | баланс сходится |
| A-2.5 | RAF / автопоэзис (Hordijk & Steel 2015) | 🌐 | внешняя литература, DOI hard-gate | full_text_examined |
| A-3.1 | KG: 88,8% рёбер — провенанс | ✅ | `tools/contradiction_graph.py` (патч B-09) | граф альтернатив строится |
| A-3.2 | 325 established = 312 прогонов + 13 утверждений | ✅ | различать в отчётах | METRICS показывает оба |
| A-3.3 | 24 формулы без evidence | ✅ | 5 стадий формулы | `strict_support` + статусы |
| A-3.4 | нет графа противоречий | ✅ | патч B-09 | `contradicts` ловится |
| A-3.5 | 3 gap-узла на все вопросы | ✅ | реестр `research_questions` | вопрос — объект |
| A-3.6 | combinatorial discovery | ✅ | Knowledge ищет пересечения | новая гипотеза, не 100 узлов |
| A-4.2 | 317 теорем ≠ 317 законов | ✅ | таблица README (патч B-06) | `doc_numbers` rc=0 |
| A-4.3 | формулы слабо связаны с механизмами | ✅ | 19 связей (уже на master) | доля растёт |
| A-4.4 | 24 формулы не интегрированы | ✅ | submit через лабу | `lean-formula-links` полон |
| A-4.5 | 5 стадий: statement→proof→executable→prediction→validation | ✅ | статусы раздельно | не смешивать |
| A-4.6 | Lean: conservation, positivity, closure, viability | ✅ | формализация viability-области | Lean-теоремы |
| A-4.7 | `formulas-lean-v1` NOT TRUSTED | ✅ | не выдавать validation до red-team | только диагностика |
| A-5.1 | main — узкое место | ✅ | три контура + независимый критик | METRICS по контурам |
| A-5.2 | инженерная валидация опережает научную | ✅ | научный preflight | дизайн без `held_out` → changes_requested |

### 1.2. Аудит B (репозиторий)

| # | пункт | вердикт | изменение | приёмка |
|---|---|---|---|---|
| B-P0-1 | `doc_numbers` rc=1 (5 расхождений) | ✅ | патч B-07 | rc=0 |
| B-P0-2 | таблица Lean в README врёт (61/311) | ✅ | патчи B-05, B-06 | таблица 62/290 |
| B-P0-3 | fail-open SKIP в 8 lane | ✅ | патч B-01 | удаление чекера → FAIL |
| B-P0-4 | bypass-флаги не записываются | ✅ | патч B-02 | `GATE-BYPASS.md` |
| B-P0-5 | S3 не сдан через лабу | ✅ | план: submit | артефакты в дереве |
| B-P0-6 | метрика строгой опоры без определения | ✅ | патч B-08 | 18/144 = 12,5% |
| B-P1-7 | Lean-связи не в KG | ✅ | 19 связей уже есть | `proves` рёбра |
| B-P1-8 | промоция атомов 7% | ✅ | план | kg_ref 17%→40% |
| B-P1-9 | мосты связности | ✅ | план | 4 компоненты → 1 |
| B-P1-10 | eval-раунд на реальном агенте | ✅ | план | `runs-<дата>.json` |
| B-P1-11 | cross-repo мост pond | 🌐 | внешний репозиторий | 5–10 claims с DOI |
| B-P1-12 | BH-FDR, ICC, birth_mode | ✅ | план | контракт в `PORTFOLIO-RULES` |
| B-P2-13 | closure-world CW0–CW2 | ✅ | план P2 | предрегистрация до кода |
| B-P2-14 | эндогенный регулятор | ✅ | план P2 | perfect adaptation |
| B-P2-15 | C1 автокаталитический член | ✅ | план P2 | Barenholz/Molenaar |
| B-P2-16 | импорт слепых зон | ✅ | план P2 | 6 отсутствующих узлов |
| B-P2-17 | публикация Zenodo | 🌐 | решение владельца | DOI |
| B-P2-18 | herness как runner | 🌐 | внешний репозиторий | disposable copy |
| B-P2-19 | f64-разрыв | ✅ | план: интервальная арифметика | граница ошибки |
| B-P2-20 | dsh-stuck-guard → exper | ✅ | план | 18 попыток не повторяются |

---

## 2. Готовые изменения (12 патчей, проверены)

| патч | что | файлы |
|---|---|---|
| B-01 | `checks/gate_wiring.py` — fail-open SKIP и неподключённые судящие чекеры | `checks/gate_wiring.py` |
| B-02 | `checks/bypass_flags.py` + реестр обходов | `checks/bypass_flags.py`, `docs/agent/GATE-BYPASS.md` |
| B-03 | реестр производных v2 + мета-чек | `tools/derived_registry.json`, `tools/check_derived.py` |
| B-04 | счёт открытых вопросов | `tools/questions_count.py`, `docs/QUESTIONS.md` |
| B-05 | таблица Lean в `doc_numbers` | `checks/doc_numbers.py` |
| B-06 | истинные 62/290 в README | `README.md` |
| B-07 | числа 79 проверок / 372 находки | `docs/BRIEF-for-models.md`, `docs/LAWS.md`, `NOT-CLAIMED.md` |
| B-08 | строгая опора 12,5% + генератор | `tools/strict_support.py`, `docs/agent/STRICT-SUPPORT.md` |
| B-09 | граф научных альтернатив | `tools/contradiction_graph.py` |

**Проверка (чистый worktree, все 9 патчей по порядку, один коммит):**

- `bash run.sh preflight` → `PREFLIGHT_GREEN: 19 проверок` (log_check, doc_numbers, protocol_checks — зелёные);
- `python3 -m unittest discover -s lab/tests -t .` → `OK (skipped=1)`;
- `tools/check_derived.py`, `tools/questions_count.py`, `tools/strict_support.py` → rc=0;
- `checks/gate_wiring.py` → 16 находок (8 fail-open + 8 неподключённых) — это измерение, а не поломка;
- `checks/bypass_flags.py` → rc=0.

---

## 3. Что нельзя проверить по этому репо

- pond / herness / morphogenesis — другие репозитории (`🌐`);
- C-39 Kim et al. — UNVERIFIED, DOI нет;
- `control.db`, мосты, `/root` — вне публичного дерева;
- состояние машины (C:, MTU, WSL-дампы).

## 4. Порядок

**P0:** патчи 01–09 (этот пакет) → `run.sh all` у main → METRICS реген.
**P1:** реестр правил, метрики v10, роли, очередь из БД.
**P2:** Compartment, KLD/t_break/σ, KG orphan-cure, литература, Lean.
**P3:** IntegratedWorld, интервенционное замыкание, scoreboard.
**P4:** MAS-бенчмарк, sandbox, trusted runner.

**Критерий:** не «зелёный гейт», а «прибор не льстит себе»: каждый чекер имеет planted-defect пробу, каждая сводка — генерат.
