# REALDATA-001 — независимое дизайн-ревью и NO-GO перед данными

**Дата:** 2026-12-20

**Цикл:** 1429

**Статус:** FINAL — текущий дизайн **PARKED / DESIGN-BLOCKED**; diagnostic и confirmatory не допущены

power-contract: exempt — это дизайн-ревью, а не confirmatory-протокол; здесь нет исхода прогона стада

## 1. Решение

Не запускать REALDATA-001 ни на diagnostic `SEED+13000+0..2`, ни на confirmatory `SEED+13100+0..4` в текущем дизайне. Текущая ревизия Q-143 ставится на паузу **до получения данных**. Это методологический NO-GO, а не отрицательный научный результат: он не доказывает, что S2F, обучение стада или открытая эволюция невозможны.

На момент решения `HEAD == origin/master == 38c312f871fed880be57f6edf0cfbf964e8cf6c0`. В `results/realdata/` находятся только исходный CPU CSV, его metadata и recorder; S2F `.log` файлов — **0**, активных S2F-процессов — **0**. Следовательно, блоки `+13000` и `+13100` остаются неиспользованными. Черновые rev2-инструменты вне репозитория не являются допущенным экспериментальным кодом и не внесены в коммит.

Техническая готовность репозитория не равна научной готовности дизайна: quick gate1428 на указанном HEAD завершился с кодом 0, `PREFLIGHT_GREEN: 291` и финальным `ВСЁ ЗЕЛЁНОЕ` (`/tmp/gate1428.log`).

## 2. Почему rev1/rev2 не допущены

До единого herd-прогона были подтверждены противоречия rev1:

- `min_events=299` против 89 фактических held-out переходов `i=210..298`; fit — `i=0..208`, граница `i=209` исключена;
- не определены агрегация весов `K=3 → K=5` и блочный вывод;
- формулировка IAAFT конфликтует с детерминированным Fisher–Yates;
- формулировка variance конфликтует с реализованным Simpson diversity;
- `window=g` конфликтует с фиксированным `G_SMOOTH=10` и centered look-ahead;
- документированный `N_MAX=24` конфликтует с фактическим `N_MAX_ENERGY=96`.

Сужение scratch-rev2 устранило часть инженерных неопределённостей: физическое разделение фаз, pooled bundle, training-only warm-up L3, precondition «L3 strongest», явный double-XOR seed для shuffle, fail-closed валидацию и глобальную политику book defect. Изолированная Rust-сборка завершилась за 3 мин 41 с с 0 ошибок и теми же 33 пре-существующими warnings; Python selftest’ы и независимые CLI-проверки прошли. Это инженерные проверки черновика, **не научное доказательство и не основание запустить прогон**.

## 3. Статистическое доказательство NO-GO

### 3.1. Основной контур, 1000 trials на сценарий

Stylized loss-level stress-модель main с common random numbers для обоих lag вернула `accepted_lag=null`. Отчёт: `/tmp/stress1000.json`, sha256 `926a106c5863424de59f517ecc04a5cc8e81656f69874439d419202e6a421f0e`.

- lag 10: `ar05_shuffle_subset` primary = 0.050, Wilson upper = 0.06531 > замороженного предела 0.06;
- lag 4: `ar09_tie` DM = primary = 0.065, Wilson upper = 0.08201 > 0.06;
- `regime_l3_lag`: precondition = primary = full = 0, как и требуется, хотя сырой DM против отстающего L3 fires примерно в 0.99 случаев. Precondition поэтому полезен и должен сохраниться в будущем дизайне;
- canary TOST pass = 0/1000 во всех сценариях; sham pass примерно 0.14–0.18; full-gate fire = 0 везде;
- `arms_false_credible` = 0.071–0.099: conjunction «advantage > 2% AND DM p<0.05» требует отдельного false-forbid budget;
- full alternative power не вычислена, поскольку ни один lag не прошёл size acceptance.

### 3.2. Независимый контур power-sim, 10000 trials на сценарий

Независимый subagent `power-sim` реализовал отдельный scratch-контур `rev2work/stress_model.py` (sha256 `e921dbc57ed9a8fa81beb1225eca478e035200e6e5db39003a76eb6dbc746a34`) и выполнил 10000 trials на сценарий с теми же замороженными правилами lag10 → lag4 на common random numbers. Отчёт `rev2work/full10000.json`, sha256 фактических байтов `34897108922103c9cbf2ad73b89938e2208c1d44fbbae7ea009e25f03a4e91eb`.

Main независимо проверил код, запустил его selftest (**9/9 case groups green**) и отдельным скриптом пересчитал все **64** rate/Wilson-ячейки и механику fallback из сохранённого JSON; расхождений нет.

| Сценарий | DM lag10 | Primary lag10 | DM lag4 | Primary lag4 | Precondition |
|---|---:|---:|---:|---:|---:|
| `ar05_tie` | 0.0485 | 0.0426 | 0.0404 | 0.0385 | 1.0 |
| `ar09_tie` | 0.0515 | 0.0513 | **0.0816** | **0.0811** | 1.0 |
| `regime_l3_lag` | 0.9824 | 0.0000 | 0.9945 | 0.0000 | 0.0 |
| `ar05_shuffle_subset` | 0.0698 | **0.0581** | 0.0592 | 0.0548 | 1.0 |

Решающие нарушения пред-замороженного критерия:

- lag 10 fails только `ar05_shuffle_subset:primary`: rate 0.0581, Wilson upper **0.0620687 > 0.06**;
- lag 4 fails `ar09_tie:dm_only`: rate 0.0816, Wilson upper **0.0862168 > 0.06**, и `ar09_tie:primary`: rate 0.0811, Wilson upper **0.0857044 > 0.06**;
- итог обоих контуров одинаков: **`accepted_lag=null`**.

В независимом прогоне canary pass = 0 и full-gate fire = 0 во всех восьми scenario×lag cells. Это подтверждает структурную неинформативность текущих negative controls при n=89, но само по себе не используется как доказательство size реального стада.

### 3.3. Граница доказательств

Обе модели — **stylized loss-level Monte Carlo**, не реальный herd/readout pipeline. В независимом контуре signs используют unweighted MSE как задокументированное приближение fading score, а negative controls прочитаны в literal single-block форме. Поэтому числа не доказывают size/power на реальных данных. Они достаточны для другого вывода: замороженный кандидат **сам не прошёл собственный пред-зарегистрированный acceptance gate**, а полноценной power evidence нет. Ранее полученные optimistic iid/plain-DM component power 0.391 и null false positive 0.0336 не являются HAC full-certificate power и не могут оправдать confirmatory.

## 4. Почему парк, а не очередная подкрутка

1. При n=89 на одном CSV с regime change и herd noise 90% HAC CI шире ±2% relative margin; equivalence-style canary почти гарантированно voidit корректный прогон.
2. Ни lag10, ни lag4 не калиброваны на всех заранее замороженных сценариях; их отказы противоположны по механизму.
3. Full-gate power не продемонстрирована. Запуск one-shot confirmatory блока ради «посмотреть» расходует его на заранее void-дизайн, а правило no-reruns запрещает повторить после подгонки.
4. Хвост общего CSV уже был публичен и использовался в rev1-описании; pristine blind temporal generalization для него больше недоступна.
5. Запрещено пост-фактум расширять margins, ослаблять alpha, выбирать lag по power, выбрасывать неудобные сценарии или менять certificate после diagnostic outcomes.

## 5. Условия повторного открытия — все обязательны

1. **Новый prereg и estimand.** Явно назвать conditional-on-realized-CSV или unconditional/stream-level рамку. Для временного обобщения нужен поток, записанный после design lock, либо независимый публичный поток с documented provenance; уже просмотренный хвост нельзя назвать «невиденным».
2. **Calibrated primary test.** Size ≤ alpha с Wilson upper ≤ 0.06 на всех а-приори замороженных сценариях; acceptance MC не менее 10000 trials. Новый candidate test может выбираться только на synthetic MC до herd run; `ar05_shuffle_subset` и `ar09_tie` запрещено убирать post hoc.
3. **Full-gate size и false-forbid budget.** Отдельно учесть canary/sham/arms, включая observed false-credible conjunction; дегenerate cases остаются inconclusive, никогда pass.
4. **Демонстрированная мощность.** Full-gate power ≥ заранее замороженного порога (для confirmatory ориентир 0.8) при MDE=10% на замороженной stylized alternative. Если при n=89 это недостижимо — дизайн остаётся parked; это само по себе полезный отрицательный результат проектирования.
5. **Честная сила negative controls.** Либо controls с приемлемым false-void и продемонстрированной мощностью, либо явный forbid-only design с owner sign-off: клейм «нет credible artifact обнаружен», а не «канал доказан отсутствующим» и не положительный sham-kill.
6. **Независимая реализация и review.** Согласованные phase/sham/readout/artifact lock, независимый code review, compile и selftest’ы в обе стороны, зелёный quick gate на clean committed HEAD — только потом diagnostic.
7. **Seed discipline.** Текущие `+13000/+13100` не становятся автоматически годными для другого estimand. Любой accidental run фиксируется, блок retires и заменяется fresh block. Для temporal claims нужны новый пост-lock поток и свежие seeds.

## 6. Следующий импакт

Усилия перенаправляются с patch-цикла REALDATA на независимо проверяемый фронт **Q-132 (S3 proprioception / acceptance envelope)** как единственный активный научный фронт; **Q-134** остаётся parked по WIP. Для Q-132 до прогона нужны отдельный prereg, объявленный `read_cost`, Sensed vs blind, sham с перемешанным cf, plant-and-recover, MDE/min_events/seed_rule и stopping rule. Параллельно можно готовить приобретение genuinely independent stream для будущего S2F-дизайна, но не запускать текущий herd.

## 7. Что этот документ не доказывает

Здесь нет herd outcome, нет клейма P1/P3, нет доказательства отсутствия обучения и нет универсального статистического закона для реального стада. Сохранённый вывод относится к **неприемлемости текущего экспериментального дизайна по его собственным заранее замороженным критериям**. Scratch-отчёты и инструменты сохранены вне repo для будущего statistician-led redesign; они не являются preregistered evidence.
