# Внешний аудит 010 — эффективность и импакт научного контура

**Дата:** 2026-12-27 · **Объект:** `mak777uh/marfagenez@master`, HEAD `484fdb0` (на момент аудита) · **Статус:** периодическая внешняя обратная связь по rev5 (не гейт, не разрешение; Main триажит сам).

> Сохранённая в репозитории структурированная запись внешнего аудита, переданного Main в чате 2026-12-27. Локальная БД и журналы циклов аудитором не читались; суждения о графе — по закоммиченным отчётам. Оценки цены — порядковые.

## Метод и охват

Прочитаны: README, `GOAL-QUEUE.md`, `spec/SCIENTIFIC-CONTOUR-CONTINUATION-QUEUE.md` (rev5), `audits/2026-12-26-queue-audit-triage.md`, отчёты `2026-12-26-{self-audit, def11-formulas-report, knowledge-loop-pilot, compact-30, compact-90-30, compact-120-30, first-scientific-core-analysis}.md`, `research/visual-screen-language/` (README, ретроспектива 002–035, план, раунды 036–037 с предрегистрациями), `pilots/README.md`, лента коммитов.

## 1. Что сделано за прогон

### Контур A — MathGraph/COT (~150 ролевых циклов)

- Cycle-1: staging-канарейка → main-launch → DoD закрыт (`g-sci-graph-dod: done`), Q-060 15/15, backup→restore→rebuild→digest parity.
- DEF-11 (`Organization = Closed ∧ SelfMaintaining`) + 4 формульных закона (support-invariance, closed-antitone-reactions, closed-union-networks, non-monotonicity-in-carrier): Lean-артефакты, точные axioms, approved formalization, accepted depends_on.
- Компактные блоки: +3 новые теоремы (`mass_maintaining_implies_selfmaintaining`, `closed_and_mass_maintaining_organization`, `cycle_organization_nonvacuous`), +1 verified Lean counterexample (кандидат), +4 rights-verified источника с passage+stance (COT arXiv, quasispecies, yeast rejuvenation, Pirt maintenance). Итог: 18 assertions / 13 accepted, 13 proofs, 21 note, 48 links, 5 works/5 passages/5 stances, blocked 13→7, events 1052, schema v22.
- Замкнута первая петля знания `f018 → note → lab run r-d21e70ac → math_feedback → revision`.
- Аудиты 007/008/009 и триаж ревью очереди → rev5: аудиты неблокирующая обратная связь, core-first DEF-11/L-042, DAG исправлен.

### Контур B — MAVI / visual-screen-language (37 раундов)

- Ретроспектива 002–035 + план P0–P7.
- Сильное: геометрия из низкоуровневого растра (026: 16/16 точных центров без object ID), coarse-to-fine ROI (016–018: −50…54% символов), pointer-канал 8/8, temporal deltas −83.9%.
- Узкое место: мелкий антиалиасный TTF в едином растре — 034: 0/24 транскрипций; 035: 0/72; 036: 0/96 (screening 6/36 сцен, 4/6 арм).
- 037 (component tiles): первый положительный сигнал 10/14 committed точных (71.4%), coverage 58.3%, recall 41.7%, state 22/24; но 1 false click (T30), 1 missed positive, армы последовательно без per-arm freeze → атрибуция невозможна.

## 2. Что работает хорошо (оставить)

1. Раздельные оси доказательности и честность статусов; `literature_axis=unknown` у Lean-теоремы, L2→L3 NO-GO, F-018 «arithmetic only, not biology».
2. Компактификация циклов: coalescing задач, WIP-cap 3, board, stale-blocker reconciliation; блоки дают ~1 теорему + 1–2 verified источника и сжатие blocked-списка.
3. Иммунная система контура A: self-audit 8 дефектов, negative controls в Lean, restore+replay parity, no SQL deletion.
4. Триаж аудитов с вердиктами и отказом от scope creep (live providers, parallel code edits, novelty-as-gate).
5. Ретроспектива MAVI: честный evidence ledger, pivot от алфавитов к топологии.

## 3. Находки

- **F-01 (структурная): два контура — два уровня строгости; MAVI не подключён к control plane.** Контур A имеет event chain/CAS/run manifests/acceptance/rights/negative controls; Контур B — 37 markdown-отчётов с ручным SHA/скорингом, MAVI-объектов нет в main-БД. Механизм интеграции уже существует (`mzf experiment run` + knowledge loop). *Действие:* каждый раунд MAVI = experiment plan → experiment run → CAS-артефакты (сцены, ключ, предсказания, скоринг) → observation-assertion/note + tested_by run → acceptance; начать с 038. **Вердикт: объединить.**
- **F-02: MAVI-валидность ограничена одним контекстом/моделью; репликация стоит поздно.** Все 37 раундов — same-context self-tests; P6 (fresh contexts/cross-model) после 038–040. *Действие:* P0.5 fresh-context репликация 026+037 до 038; минимум новая сессия на арм, полноценно text-only endpoint; маркировать уровень независимости. **Вердикт: поднять приоритет.**
- **F-03: повторяющийся класс дефектов генератора/протокола, нет общего benchmark-ядра.** 017 inclusive endpoints, 023 leakage missing target, 032 active-count leakage, 036 truncated boxes, 037 subset leak/per-arm freeze. *Действие:* pinned `scripts/mavi/` kernel: generator half-open boxes + property tests, leak-lint with planted leaks recall=1.0, commit/score SHA-256 + per-arm freeze + token accounting; preflight = kernel PASS. **Вердикт: объединить инструментацию.**
- **F-04: предрегистрация шире исполнения; долг reserved/incomplete.** 036: 36 сцен ×6 арм → 6×4; 037: 36 сгенерировано → 6 scored, per-arm freeze нет. *Действие:* двухстадийная предрегистрация screening→confirmation; остатки 036/037 — контрольные армы 038 с per-arm freeze; action-gate статистика: 0/6 → 95% верхняя ~50%, для ≤1% нужно ≥300 non-clickable сцен. **Вердикт: объединить leftovers в 038, отклонить новые алфавитные раунды.**
- **F-05: стоимость в символах, не токенах; латентность/round-trips не измеряются.** Braille4: 1224 vs 4589 символов =3.75×; гипотеза: Braille-символы могут стоить 2–3 токена, преимущество сжимается/инвертируется. *Действие:* `scripts/mavi/tokens.py` перетокенизировать 034–037, пересчитать cost-claims, с 038 equal-budget только в токенах, мерить round-trips/latency. **Вердикт: сделать сейчас.**
- **F-06: текстовое узкое место не должно сериализовать системный трек.** 034–036 три раунда против стены, 037 первый сигнал; P4 hybrid ablation отложен. *Действие:* capability-lane граница чтения text-only (038 + максимум 1–2 раунда), system-lane 039 параллельно с tagged-OCR fallback, метрика Δtask-success; отложить новые пиксельные алфавиты. **Вердикт: оставить pivot, объединить 038/039 параллельно.**
- **F-07: контур A — формальный L1 почти замкнут, empirical_axis всюду not_tested; триггер Python-worker сработал, но не активирован.** CPython 3.14 не установлен; handoffs без исполнителя. *Действие:* установить+запинить CPython 3.14; детерминированный flux-interrupt симулятор (cycleNet+maintenance), on→persistence / off→dissolution; handoffs → in-silico lab или контракт исполнителя. **Вердикт: формальный трек как фон; объединить lab-handoffs с in-silico worker; real LP/Theorem 1 отложить.**
- **F-08: контрпример не может быть принят — процедурный тупик.** verified proof + approved formalization, admission требует accepted refutes-ребра к опровергнутой конъектуре; ред. рекомендация мигрировать C-007 как candidate-conjecture, принять refutes, admit counterexample. **Вердикт: сделать первым среди граф-задач.** *Примечание Main: C-007 — отдельный count-law; для данного контрпримера нужна конъектура MassMaintaining→Closed.*
- **F-09: процессные издержки: schema churn, аудит-триаж, нет метрики импакта на блок.** v20→v21→v22 за день, 8 self-audit fixes, 9 аудитов + 3 триажа. *Действие:* schema freeze v22 на ~100 циклов/неделю (изменения пакетом в migration-окно); impact ledger в каждом compact-summary (cycles, Δaccepted, Δproofs, Δverified sources, Δblocked-closed, events, schema changes, time/tokens, closed evidence loops/30); materiality-фильтр аудитов, time-boxed батч-триаж. **Вердикт: оставить компактификацию; объединить аудит-обработку в один триаж; отложить новые schema-возможности.**
- **F-10: MAVI не привязан к лестнице L1–L4; «геометрия решена» преждевременно.** Нет goal-узла/связи с L-уровнями; 16/16 synthetic 96×72 не покрывает overlap/z-order/real screens. *Действие:* решение владельца Q5: MAVI как instrument-lane с интеграционной вехой perception→action→verification→knowledge либо отдельная программа; geometry-stress — фоновый lane. **Вердикт: оставить оба; объединить через goal-link; отложить claim «geometry solved».**

## 4. Критический путь

```
[формальный L1: почти замкнут] → [эмпирический L1 in-silico: ПУСТО] → [L2 persistence inequality] → L3/L4
                                           ▲
[MAVI: восприятие] —интеграция→ [агент действует в среде и верифицирует] → evidence в граф
```

Застревания: empirical_axis пуст/CPython не установлен; 4 handoff/5 in_progress lab без исполнителя; контрпример verified, но не admitted; MAVI не атрибутирован/не реплицирован; real LP/Theorem 1 — отдельная дорогая цель; Q1–Q6 требуют решения владельца.

## 5. Топ-7 импактных шагов (сводка)

| # | Шаг | Метрика успеха |
|---|---|---|
| S1 | Benchmark kernel MAVI `scripts/mavi/{scenes,encode,commit,score,leaklint,tokens}.py`; 038 через `mzf experiment run` | planted-leak recall=1.0; 0 ручных SHA; per-arm freeze |
| S2 | Fresh-context репликация 026+037 (P0.5) | Δexact-centres/recall vs same-context; уровень независимости |
| S3 | Token-accounting 034–037, проверить Braille4-гипотезу | tokens/arm; equal-budget 038 в токенах |
| S4 | Замкнуть самокоррекцию: candidate conjecture → accepted refutes → admit counterexample | counterexample admitted; цепь claim→refutation |
| S5 | Эмпирический L1: CPython pin + `scripts/lab/l1_flux_interrupt.py` (on→persistence, off→dissolution) | persistence/dissolution≤T; negative controls; empirical_axis только с run |
| S6 | Миграция 20 claims | 20/20 provenance; 0 унаследованных статусов |
| S7 | Процессный бюджет: schema freeze v22 + impact ledger + materiality-фильтр | closed evidence loops/30; schema changes=0 |

## 6. Точечные правки очереди (предложение)

1. `g-instr-mavi-bench` (S1+S3).
2. MAVI-план: P0.5=S2; leftovers 036/037 → контрольные армы 038; P4 параллельно с 038.
3. `g-sci-l1-empirical` (S5) deps g-sci-graph-dod done.
4. `g-sci-mathgraph-migrate`: первым подшагом S4; denominator freeze — решение владельца.
5. Lab-handoffs: решение Q6; aging-метрика, no new handoff при >N незакрытых.
6. `g-sci-p1-hardening`: schema-freeze политика + impact-ledger; manifest Python wording.
7. Проверить lint «prose-gate ↔ DB-DAG» T-01.

## 7. Вопросы владельцу

- **Q1 MAVI-репликация:** A свежая DSH-сессия на арм; B text-only API endpoint; C «слепой шлюз» с хэшированными транскриптами. Рекомендация B+C, A как минимальный первый шаг.
- **Q2 Субстрат эмпирического L1:** A CPython-воркер+toy-reactor; B Lean `#eval`; C flux-interrupt как единица in-silico свидетельства. Рекомендация A+C.
- **Q3 Учёт стоимости:** A локальный HF tokenizers; B usage endpoint API; C оба + task-success/token/sec. Рекомендация A сейчас, B при S2, C как политика.
- **Q4 Denominator 20-claim:** A 20 valid + отдельный negative control; B 20 включая control; C стратифицированные 20 + planted defects. Рекомендация A, заморозить manifest.
- **Q5 MAVI↔L1–L4:** A instrument-lane с интеграционной вехой perception→action→verification→knowledge; B отдельная capability-программа; C единица прогресса — замкнутая петля. Рекомендация A+C.
- **Q6 Исполнитель lab:** A owner-run manual lab; B in-silico Python lab; C contract-first lab API. Рекомендация B+C, A для ключевых проверок.

## 8. Интеграция в preflight/gate

- `run.ps1 verify`: lint prose-gate↔DB-DAG (T-01); schema-freeze guard (≠v22 вне migration-окна → FAIL); Lean manifest guard распространить на OrganizationWitness.
- Preflight MAVI: pinned generator SHA → leak-lint planted recall=1.0 → key commitment → per-arm prediction freeze → reveal → score → token/latency report → experiment run; без шага раунд VOID.
- Action-gate: 0 false clicks на confirmation non-clickable n≥300; любой false click на pilot = FAIL.
- Impact ledger обязателен в каждом compact-summary; 2 блока подряд падения loops/30 — сигнал на lane-review (не гейт).

## 9. Самопроверка аудита

Перепроверено: 137 компонент, mean 22.8; 10/14=71.4%, 14/24=58.3%, 10/24=41.7%, 22/24=91.7%; 4589/1224=3.75; ошибка центра √(0.5²+0.5²)=0.71 px; правило трёх: 0/6→~50%, 0/100→~3%, 0/300→~1%. Хронология 60 базовых + 3 компактных блока по 30 = ~150; события 909→988→1052, accepted 10→11→12→13. Первоначальная гипотеза о низкой продуктивности компактных блоков не подтвердилась по замкнутым evidence-loops. Ограничения: локальная БД/журналы не читались; MAVI-объекты отсутствуют в графе — вывод из отчётов; цены API — порядковые оценки.

**Итоговый вердикт:** контур A здоров и честен; узкое место сместилось с формального на эмпирическое. Контур B производит многообещающую науку с самой слабой валидностью и живёт вне control plane. Самые импактные шаги: S1+S2 (MAVI проверяемым и реплицированным), S4 (замкнуть самокоррекцию), S5 (первое эмпирическое свидетельство L1). Аудит — обратная связь по rev5: триаж и решения за Main и владельцем; аудитор ничего не пушил.
