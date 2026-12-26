# Literature transfer follow-up and whole-contour analysis — 2026-12-27

## 1. Что формализовано из литературных переносов

### A. Отражённая нагрузка Линдли — `LineageReflected.lean`
- `reflectedLoadNext load inflow repair = if 0 <= load + inflow - repair then load + inflow - repair else 0` (эквивалент `max 0 (...)`).
- `iterateReflectedLoad` — конечная итерация; `runReflectedInflows` — отражённая нагрузка по явному списку притоков.
- **Принята `lemma_reflected_load_preserved`** (`Medium.COT.reflected_load_nonincreasing_all`): если `load ≥ 0` и `repair ≥ inflow`, то `iterateReflectedLoad n load inflow repair ≤ load` для любого конечного `n`.
- **Принята `lemma_average_drift_not_pathwise_sufficient`**: конкретный контрпример `inflows=[0,3]`, `repair=2`, `load0=0`: суммарный приток `3 < 2·2=4`, но отражённая нагрузка становится `1`, потому что неиспользованный ремонт на первом шаге теряется при отражении. Значит **средний дрейф сам по себе не гарантирует pathwise-ограниченность**; для стохастической положительной возвратности нужна отдельная вероятностная теорема (i.i.d. притоки, отражение, дрейф/моменты), а не только детерминированное среднее.
- Исходный стохастический `hyp_lindley_lineage_load_stability` (`E[inflow] < repair`) остаётся **hypothesis**, не теоремой.

### B. COT-оператор замыкания и сравнение с RAF — `ClosureOperator.lean`
- `closureN N n C` — `n` раундов `step N` из `C`.
- **Принята `lemma_cot_closure_operator_extensive`** (`Medium.COT.closureN_extensive`): исходные молекулы сохраняются на каждом конечном раунде.
- Конкретные факты о `chainNet`: одного раунда недостаточно для замкнутости, двух раундов достаточно; замкнутое множество содержит `e` (`chain_closure_one_step_not_closed`, `chain_closure_two_steps_closed`).
- Сравнение с RAF: RAF — это **свойство множества реакций** (reflexively autocatalytic + food-generated), тогда как `closureN` — **молекулярное COT-замыкание**. Общая идея неподвижной точки/замыкания переносится как эвристика, но **эквивалентность не доказана и не заявляется**; минимальность/наименьшая неподвижная точка и RAF-уровень реакций — следующие математические долги.

## 2. Анализ всей работы после 150+ циклов и серии математико-литературных раундов

### Что реально работает
- **Компактность:** WIP 0, stale 0, blocked 7 реальных пробелов; новые утверждения принимаются только с real Lean proof + формальным review + заметкой/связями; новые источники — только с правами/полным текстом/verified passage и stance.
- **Честность границ:** `literature_axis=unknown` у новых формальных результатов; integer-flux DEF-11 ≠ real LP/Theorem 1; C-007 не смешан с контрпримером mass-maintaining; metadata-only PMC не засчитаны.
- **Иммунитет:** автоматический manifest-guard перечня теорем, axiom guard, тесты и verify; backup/restore/replay; контрпримеры и counterexample admission; аудит-скрипт и scheduled-аудиты Main.
- **Научное ядро:** статика организации/замыкания → поток и mass-maintaining → сборка организации и непустой свидетель → maintenance шаг/горизонт → бухгалтерия линии → динамика повреждений/ошибок → отражённая нагрузка Линдли → COT-оператор замыкания.

### Где копится риск
1. **Слишком много маленьких арифметических лемм.** Последние раунды добавили несколько корректных, но простых следствий. Дальше нужен качественный скачок: реальная вероятностная модель (i.i.d. притоки, марковская цепь), наименьшая неподвижная точка/RAF-уровень реакций или real/rational LP, а не ещё десять линейных `omega`-лемм.
2. **F-013 и вероятностный слой не связаны с L2-динамикой.** У нас есть F-013 как anchor и Lindley-гипотеза, но нет единой стохастической модели линии (состояние: load/errors/размер; переходы; поглощение/выживание). Это главный следующий математический объект до экспериментов.
3. **Границы DEF-11 integer-flux:** реальный LP/Theorem 1 отложен; при этом литературный COT arXiv — preprint/авторская версия; желательно позже сверить с опубликованной версией, но без фальшивых прав.
4. **Эмпирическая ось пуста** — это честно и по решению владельца отложено до готовности математики; малые прогоны разрешены для уточнения, но большие миры и новые lab-запросы не запускались.
5. **MAVI/чужие ветки:** параллельный агент периодически пытается вернуть файлы в master; приходится чистить после merge. Нужна организационная договорённость, иначе грязь будет возвращаться.
6. **Операционный шум:** периодический аудит/скрипты и state теперь есть, но метрика «impact per block» ещё не стала автоматической; шаблон аудита улучшен (impact ledger, transfer review, materiality filter).

### Улучшения контура, внесённые сейчас
- `spec/KNOWLEDGE-LOOP.md`: **Diminishing-returns gate** — запрещено принимать арифметические следствия ради счётчика; новое принятое утверждение должно вводить новый объект/динамику, закрывать named obligation/counterexample или связывать verified источник с проверяемой моделью/гейтом.
- `reports/audits/TEMPLATE-main-audit.md`: добавлен раздел **Literature transfer review** (verified sources by L-level, transfer directions, disanalogies, unproved hypotheses, metadata-only not counted).
- Literature transfer protocol уже действует: каждый verified источник → структура → отображение → disanalogy → гипотеза/нет переноса.

## 3. Что предлагаю следующим шагом

1. **Главный математический шаг:** построить одну явную **стохастическую/рациональную модель линии** (finite-state Markov chain или i.i.d. reflected Lindley process with rational probabilities), связать repair/copy-error/lineage size и F-013; доказать/опровергнуть условие выживания или найти контрпример. Пока не начинать большие эксперименты.
2. **Закрыть RAF-сравнение:** определить оператор на множествах реакций (RA/F) и проверить, выводится ли наш `closureN` как специальный случай или нет; попытаться доказать наименьшую неподвижную точку для конечного списка (возможно, через `List`/`Prop`).
3. **Закрыть real LP/Theorem 1 или явно заморозить** как отдельную дорогую ветвь: решить, нужен ли Mathlib или достаточно rational/core-модели; не тратить циклы на половинчатые Int-эрзацы.
4. **Литература:** искать обзоры по Markov chains with reflection/stability (почему mean drift < 0 даёт positive recurrence) и по RAF fixed points / finite Markov chain absorption; каждый — через transfer protocol.
5. **Организационно:** попросить владельца/другого агента не пушить чужие research-файлы в наш master; иначе автоматическая чистка после merge остаётся временной.

## 4. Состояние

- Health `ok`, events **1380**, assertions **30 total / 22 accepted**, proofs **21**, stale proofs **0**, notes **22**, links **67**, WIP **0**, stale_blocked **0**, blocked **7**, evidence **7 works / 7 verified passages / 7 verified stances**, `formulas_without_knowledge_note=0`.
- Backup: `C:\MarfagenezData\backups\20261227-post-literature-followup`, DB SHA-256 `ae9c06cccf96c2c3a17cca934cb278d79b0ce401df10aa02c42cce2faf3cb86e`.
- `run.ps1 verify`: exit 0, 328 Workbench checks, 60 role checks, 85 stress checks, Lean knowledge manifest guard PASS.
- Чужие исследовательские файлы в текущем дереве отсутствуют; master commit указан в финальном ответе.
