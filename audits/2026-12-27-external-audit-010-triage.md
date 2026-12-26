# Триаж внешнего аудита 010 — эффективность и импакт

**Дата:** 2026-12-27 · **Аудируемый объект:** `master` (на момент аудита HEAD 484fdb0; локальная проверка Main — см. ниже) · **Режим:** периодическая внешняя обратная связь (не гейт). Main триажит сам.

**Сохранённый артефакт:** `audits/2026-12-27-external-audit-010-efficiency-and-impact.md`.

## Краткий вердикт Main

Аудит в целом точный и полезный. Главный вывод принимается: **узкое место сместилось с формального L1 на эмпирический L1 и на валидность/интеграцию MAVI**; контур A здоров, но `empirical_axis=not_tested`; контур B живёт вне control plane и имеет атрибуционные дефекты. При этом один пункт требует поправки: рекомендация S4 связывает `mass_maintaining_not_closed` с C-007, но C-007 — отдельный count-law; для admission данного контрпримера нужна отдельная опровергнутая конъектура `MassMaintaining → Closed`. Main исправил это и сразу закрыл долг.

## Диспозиции по находкам

| Находка | Вердикт Main | Действие |
|---|---|---|
| F-01 MAVI вне control plane | **accept** | Направление принято: раунды MAVI должны идти через `mzf experiment run` + knowledge loop начиная с 038; передать MAVI-владельцу/владельцу как приоритетную цель; Main не переписывает research-код без отдельного решения. |
| F-02 fresh-context репликация | **accept, priority** | P0.5 до 038; требует решения владельца Q1 (канал/endpoint) и бюджета. |
| F-03 benchmark kernel | **accept** | `scripts/mavi/` kernel + planted-leak controls — правильный ответ; включить в MAVI-backlog S1. |
| F-04 reserved/incomplete, per-arm freeze | **accept** | Остатки 036/037 → контрольные армы 038; двухстадийная preregistration; никаких новых алфавитных раундов. |
| F-05 токены/латентность | **accept** | Токен-учёт до 038; локальный tokenizer/HF + политика «compression claims только в токенах»; нужен доступ к окружению. |
| F-06 параллельные capability/system lane | **accept** | Разделить бюджет text-only capability (038 + не более 1–2) и system-lane с tagged-OCR/ablation (039). |
| F-07 эмпирический L1 пуст, Python-worker не активирован | **accept** | Это ключевой научный bottleneck. S5 flux-interrupt in-silico — первый приоритет следующего научного блока; требует Q2/Q6 и установки/пина CPython 3.14. Main не заявляет empirical_axis без реального run/negative control. |
| F-08 counterexample admission | **accept with correction; DONE** | Создана явная ложная конъектура `conjecture_mass_maintaining_implies_closed`, `math edge e-refutes-mass-maintaining-closed` (refutes) принят, `counterexample_mass_maintaining_not_closed` допущен. C-007 не смешивался с этим контрпримером. |
| F-09 schema churn / impact ledger / audit materiality | **accept** | Политика: schema freeze v22; impact ledger обязателен в каждом compact-summary/audit; materiality-фильтр и time-boxed batch-триаж; не добавлять schema-возможности без blocked gap. |
| F-10 MAVI ↔ L1–L4 | **accept, owner decision** | Ждёт Q5; без goal-link не объявлять «geometry solved»; geometry stress — фоновый lane. |

## Диспозиции по шагам

- **S4 — DONE Main (2026-12-27).** Закрыт процедурный тупик: verified Lean proof + accepted edge refutes → counterexample admitted. Цепь `claim → refutation → correction` теперь замкнута без фальсификации C-007.
- **S1/S2/S3 — accept, delegated to MAVI/lane with owner decisions Q1/Q3/Q5.** Не выполнялись Main в этом триаже; не выдаём за сделанные.
- **S5 — accept, scientific priority #1 для следующего блока.** Требует Q2/Q6, установки CPython 3.14/пина, детерминированного flux-interrupt протокола и negative controls; только затем empirical_axis.
- **S6 — defer до решения владельца Q4 (denominator/selection).** C-007 не мигрирован; не смешивать с S4.
- **S7 — accept, process now.** Введены: impact ledger в шаблоне аудита, materiality-фильтр, freeze v22; периодический Main-аудит уже автоматизирован (`scripts/main-periodic-audit.ps1`, 09:00/21:00 MSK + каждые 30 новых циклов).

## Q1–Q6 — ответ владельца 2026-12-27 и решение Main

Владелец ответил простым языком (после того как вопросы из внешнего аудита оказались перегружены техническим жаргоном):

- **Q1/Q3/Q5 (MAVI/репликация/токены/связь с L-лестницей):** владелец не знает, что такое MAVI, и не хочет решать эти технические вопросы. Это **отдельная research-ветка** `research/visual-screen-language/` другого исследовательского агента в том же репозитории, не текущая математическая задача Main. **Main не трогает MAVI и не задаёт по ней вопросы владельцу; ветка остаётся вне текущего приоритета.**
- **Q2 (эксперименты):** владелец: «пока что нам нужно математику доделать». **Новых экспериментальных/lab-шагов и новых lab-запросов не начинать**, пока математическое ядро не доведено; `empirical_axis` не активировать.
- **Q3/Q4/Q6 (технические / кто выполняет):** владелец: технические вопросы — решать Main; Main может сам вставать в роль и выполнять, если это нужно, но **не делать впустую**. **Technical choices Q3/Q4/Q6 принимает Main; 20-claim миграцию не смешивать с S4.**
- **Приоритет:** владелец напоминает, что **предыдущие опыты ещё не исследованы до конца**, и не хочет повторять уже сделанное. **Сначала разобрать/сверить уже имеющиеся математические и архивные результаты и доделать математику**, затем решать, какие эксперименты нужны; никаких новых экспериментов «вперёд» без этого.

**Решение Main по триажу 010:** Q1–Q6 не выносятся владельцу как обязательные вопросы. Действующий приоритет — **математическое ядро L1/L2**: довести maintenance-условие и L2-условие до явных формальных утверждений/доказательств/контрпримеров; пересмотреть уже имеющиеся опыты/архив перед любыми новыми экспериментами. MAVI-рекомендации аудита оставляем как заметки на будущее (не текущий план).

### Исходные формулировки вопросов (для истории)

Вопросы сохранены в полном артефакте аудита; Main фиксирует рекомендации аудитора, но не выбирает за владельца:
- Q1 канал fresh-context репликации (DSH session / API / blind gateway);
- Q2 субстрат эмпирического L1 (CPython toy reactor vs Lean eval vs flux-interrupt unit);
- Q3 token/latency accounting (локальный tokenizer vs API usage);
- Q4 denominator 20-claim migration (20 valid + negative control и т.д.);
- Q5 MAVI ↔ L1–L4 связь (instrument-lane/goal-link или отдельная программа);
- Q6 исполнитель внешнего lab (owner-run vs in-silico worker vs contract-first).

## Что Main сделал сейчас

1. Сохранён артефакт аудита 010 и этот триаж.
2. S4: создана конъектура `conjecture_mass_maintaining_implies_closed`, принято ребро `e-refutes-mass-maintaining-closed` (`refutes`), контрпример `counterexample_mass_maintaining_not_closed` допущен; provenance — `p-counterexample-mass-maintaining-not-closed-v2`. В БД записано decision.
3. Внесены процессные правила S7/F-09 в шаблон аудита/контракт: impact ledger, schema freeze v22, materiality-фильтр.
4. Остальные направления (MAVI kernel/репликация/tokens, in-silico L1, миграция 20 claims, Q1–Q6) зафиксированы как принятые к исполнению/делегированию, но **не имитируются**.

## Что не сделано / ограничения

- Q1–Q6 — решения владельца; без них нельзя корректно выбирать endpoint/бюджет/субстрат/денominator/MAVI-статус.
- CPython 3.14/окружение и in-silico flux-interrupt не запускались в этом триаже; empirical_axis остаётся `not_tested`.
- MAVI-код/раунды 038+ не менялись Main; S1/S2/S3 не выполнены.
- C-007 не мигрирован; 20-claim миграция ждёт Q4.
