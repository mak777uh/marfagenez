# T7 — инвентаризация Verus ↔ `core` (первый шаг, цикл 1132)

**Зачем.** §3 T7 плана требует для каждого закона Verus либо двойник в `core` с parity-тестом, либо
пометку «закон об абстрактной модели». Начинать с двойников «по удобству» нельзя, поэтому первый шаг —
машинный список: что есть и что уже подтверждено.

**Источник.** `verus/integer_laws.rs` — единственный файл Verus в дереве: 16 `spec fn`, 16 `rust_*` функций, 14 доказательств.

**Как считалось.** Двойник — это **определение** функции с тем же именем в `core/src` (регулярка по `fn <имя>(`), а не любое упоминание слова: первая версия этого поиска ловила слова вроде `sign` и давала ложные «16 из 16», что и было отброшено.

| функция | определение-двойник в `core` | только упоминание | тест упоминает |
|---|---|---|---|
| `rust_saturation` | `core/src/bridge.rs` | `core/src/cycle.rs` | `core/tests/optimal_width.rs`, `core/tests/policy_select.rs` |
| `rust_fraction_pct` | — | — | — |
| `rust_fold_shifted` | `core/src/bridge.rs` | — | — |
| `rust_fill_time` | `core/src/bridge.rs` | — | — |
| `rust_reaction_time` | — | — | — |
| `rust_race_lost` | — | `core/src/bridge.rs` | — |
| `rust_reaction_changes` | — | — | — |
| `rust_zero_gain_keeps` | — | — | — |
| `rust_distance_to_wall` | — | — | `core/tests/common_reaction_wall.rs` |
| `rust_time_to_narrow` | — | — | `core/tests/time_to_narrow.rs` |
| `rust_naive_time` | — | — | — |
| `rust_sooner_than_naive` | — | — | — |
| `rust_tilt_num` | — | — | — |
| `rust_tilt_den` | — | — | — |
| `rust_tilt_sign` | — | — | — |
| `rust_tilt_zero_iff` | — | — | — |

**Счёт по 16 функциям.** Определение-двойник в `core/src`: **3**. Только упоминание: **1**. Ничего: **12**. Тест, упоминающий функцию: **3**.

**Чего этот шаг не даёт.** Совпадение имени определения — ещё не parity: нужен seeded differential test (одно и то же целое на входе в Verus-функцию и в `core`, побитовое сравнение). Таблица — карта, а не приёмка.

**Следующий шаг (правило остановки).** Завести `lab/verus-core-parity.json`: на каждую функцию вердикт `twin` (адрес двойника и теста) или `abstract` (причина). Чек `checks/verus_core_parity.py` обязан краснеть, если в Verus появилась функция без записи. Пока записи нет — двойников не пишу.
