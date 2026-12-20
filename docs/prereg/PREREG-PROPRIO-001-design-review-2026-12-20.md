# PREREG-PROPRIO-001 — независимый design review Q-132: NO-FREEZE

**Дата:** 2026-12-20
**Цикл:** 1431
**Статус:** FINAL DESIGN REVIEW — исходная формулировка **NO-GO**, prereg **НЕ заморожен**, эксперимент **НЕ разрешён и не запускался**
**Queue:** Q-132 остаётся в дизайне; Q-134 остаётся parked по WIP

power-contract: exempt — это независимый разбор designs, а не confirmatory-протокол; здесь нет исхода прогона, MDE для заморозки и выделенного seed-блока

## 1. Решение

Не писать freeze `PREREG-PROPRIO-001` и не запускать Q-132 в исходной форме «Sensed платно читает own cf/q против blind». Три последовательных read-only reviews независимого агента `proprio-reviewer` и отдельная проверка main по коду показали, что текущий estimand неидентифицируем, а предложенный `argmin(cf)` вырожден именно в окне доборочной смерти.

Это **не отрицательный биологический результат**. Здесь не измерено, полезна ли проприоцепция; измерена непригодность текущего прибора для этого вопроса. Seed-блок не резервировался и не расходуется, Rust/model/readout/thresholds этим документом не менялись.

## 2. Установленные факты о текущем приборе

| Факт | Точное место | Следствие для Q-132 |
|---|---|---|
| `cf()` бесплатно вызывается нативной физикой: `needs_factor`, `demands`, `energy_demand`, `alive_now`; сборка тоже читает `cf` | `core/src/constraint_dynamics.rs:220,246,388,400,440-451`; `core/tests/shared_lineage.rs:1023-1026` | «Blind к cf» нельзя получить выключением одного канала: cf уже является физикой во всех плечах |
| Q-131 уже использует free own cf при рождении и детерминированный argmin cf-дефицита для дупликации | `core/tests/shared_lineage.rs:1124,1143-1148`; `core/src/genome.rs:583,599-616`; `docs/FINDING-2222.md` | Механическое cf-направленное действие при рождении уже измерено confirmatory; повторять его под видом нового self-read нельзя |
| Q-135 уже snapshot’ает own `world.cf()` для runtime-gate | `core/tests/shared_lineage.rs:958-967` | Платное чтение, подключенное к старому actuator, либо ничего не меняет, либо добавляет только стоимость |
| `r_repair` — majority repair между копиями при размножении, не соматический targeted repair | `core/src/genome.rs:763,833` | В исходном Q-132 отсутствует референт «починить разорванное звено внутри жизни» |
| Отдельного `q()`-канала в `constraint_dynamics.rs`/`genome.rs` нет; q в описании — multiplicities рёбер | `core/src/genome.rs:233,242` | Формулировка `cf/q` неоперациональна и должна быть исправлена |
| `cf[j]=clamp((cm[j]−θ)/(1−θ),0,1)`; при `θ=0.5` все `cm≤0.5` дают ровно ноль, а сборка `cf≥0.5` эквивалентна `cm≥0.75` | `core/src/constraint_dynamics.rs:220-229`; `core/tests/shared_lineage.rs:19,47` | `argmin(cf)` теряет величину дефицита ниже θ и вырождается в tie-break по индексу |
| В автопсии доборочных смертей below-θ наборы `[1,2,3,4]` или `[0,1,2,3,4]`; `cf=[1,0,0,0,0]` | `docs/FINDING-2209.md` | Множественные нули — норма в целевом окне, а не редкий edge case; существующих данных достаточно для NO-FREEZE без нового прогона |

Независимый review был выполнен на `38c312f8`; main повторно сверил цитированные пути на текущем `ae625c22`. Коммиты `c5d7e57` и `ae625c22` не меняли перечисленные model paths.

## 3. Почему исходный estimand неидентифицируем

1. **Невозможный control.** Буквально cf-slepая линия потребовала бы изменить нативную динамику во всех плечах. Это смена модели, а не treatment contrast.
2. **Дегенеративный treatment.** Без нового actuator Sensed совпадает с существующими free cf-couplings бит-в-байт; с тем же actuator добавляется только дебет ε и ухудшение выживания.
3. **Отсутствующий actuator ремонта.** Внутри жизни `cm` меняется только `producers − degrade + external_base`; направленного соматического ремонта в коде нет.
4. **Cost confound.** Дебет ε меняет `avail`, `ene`, maintenance deficit и выживание независимо от информации. Нужны cost-matched sham и net-of-total-energy endpoint.
5. **Решающее: clamp-degeneracy.** При нескольких разорванных звеньях `argmin(cf)` выбирает наименьший индекс среди равных нулей. Рандомизация planted target это не лечит: каталитический цикл распространяет поражение downstream и снова создаёт multi-zero set. S−Sh тогда измеряет совпадение индексных tie-break’ов, а не ценность самочувствия — **void-by-instrument**.

## 4. Что условно прошло review — только концепция actuator

Временное адресное уменьшение `net.constraints[j].degrade` на один `World::step` действительно отсутствует в текущем runtime и отлично от `external_base` и `repair_majority`. В режиме `Rationing::Shared` износ одинаково входит в `cm` и `WASTE` (`constraint_dynamics.rs:627-628`), поэтому уменьшение `d` перераспределяет массу между ними без создания массы.

Это **не одобрение эксперимента**. Концепция допустима только после всех исправлений ниже; в Greedy режим переносить conservation-argument нельзя без отдельного доказательства.

## 5. Обязательные условия перед любым будущим prereg

Все условия обязательны; выполненных прогонов для их «проверки post hoc» не требуется и не разрешено этим документом.

1. **Сигнал и claim.** Платно читать own `cm[0..3]` и использовать непрерывный assembly deficit `max(0, 0.75−cm[j])`, target = `argmax deficit`, ties — lowest index. Derived `C_C` исключить. Claim переименовать в **most-depleted targeting**, а не «определение primary broken link»: наиболее истощённый компонент может быть downstream.
2. **Sham.** Donor-cm yoked replay: тот же schedule, ε, read count, argmax и actuator, но signal — current cm донора. Заранее заморозить donor mapping после `shuffle()`, правила для смерти донора/новорождённых и cost-matched fallback. Проверить T5: marginals Sh≈S, MI(signal; own cm)≈shuffle-null, знак selection не реверсируется. Lagged own history и action-replay — только вторичные controls, не primary sham.
3. **Plant.** Для каждого seed рандомизировать `j*` из frozen list; lesion через `rate_zero` на **всех present producers** этого ограничения с producer-count eligibility. Для Bottle `C_K` нельзя zeroing только `p_K`: есть также `p_T` (`FINDING-2210`). Fire — только в frozen early window, пока below-θ set == `{j*}`. Не использовать `forced_zero` как plant: он обнуляет функцию независимо от `cm` и может сделать degrade-actuator инертным.
4. **Независимая ground truth.** Primary accuracy control — offline counterfactual single-constraint rescue на `World::Clone` из logged fire-time snapshots: limiting link = `argmax_j` измеренного rescue benefit на frozen horizon. Это определено динамикой, а не тем readout, который использует политика. Более простой known-`j*` accuracy допустим только внутри eligibility window; clone-counterfactual остаётся frozen secondary.
5. **Режим и масса.** Pin `Rationing::Shared` и `pay_base_from_food`; записать conservation argument с `:627-628` и `World::total_mass` `:565-573`. Cap saturation и каждый fire логировать с `cm/cap`.
6. **Порядок и наследственность.** Дебет/snapshot — в одной frozen точке post-sharing, pre-`world.step`; fire list фиксируется до шагa, newborns на birth step не fire. `degrade` меняется только в runtime `world.net`, оборачивает ровно один step и восстанавливается **unconditionally + assert до любых death `continue` и birth block**. Запрещено менять `genome.degrade`: он наследуется через `to_net`.
7. **Полная цена.** В net endpoint входят не только Σε, но и indirect maintenance-energy delta через более высокий `cm`, а также эффект дебета на `avail`/`ene`. Benefits mediated native `cf→demand→share` объявляются механизмом, а не бесплатным побочным эффектом.
8. **Честный instrument hash.** В `shared_lineage.rs` нет dynamics hash; ссылку на несуществующий «trace hash» удалить. Нужны parameter/event ledger, book asserts и byte-for-byte default-off B либо новый hash-инструмент с planted-defect test.
9. **Изоляция от отвеченных вопросов.** `growth_disp=false`, `mu_grow=0`, `selfpay_signal_cf=false` во всех плечах. Endpoint не в births/novelty currency: иначе повторяется Q-131/FINDING-2222. Incremental вопрос — within-lifetime somatic protection net стоимости, а не birth-time duplication.
10. **Power и разрешение.** Только после пунктов 1–9 можно готовить freeze с diagnostic-sizing, численным MDE, `min_events`, `seed_rule`, fresh grep-verified block и отдельным разрешением на прогон. Ориентир reviews для будущего дизайна — paired K=8 (≥7/8 positive paired differences даёт one-sided p=0.035), но это **не замороженный критерий здесь**. Rule-of-three `births≥59` применим только если births действительно выбран endpoint; текущий первичный endpoint должен быть assembly-window survival/recovery net энергии.

## 6. NOT-CLAIMED

- Не доказано отсутствие проприоцепции, acceptance envelope или пользы самочувствия.
- Не доказано, что most-depleted targeting спасёт линию или окупит ε.
- Не сделан вывод о primary lesion из одного state readout; для этого нужен counterfactual instrument.
- Не меняется `open_evolution` level 2 и не делается клейм L3/L4.
- Не переоткрывается REALDATA-001 и не расходуются `+13000/+13100` или любой другой seed-блок.

## 7. Evidence log

- `proprio-reviewer`, turn 1: non-identifiability исходного Sensed/blind, Q-131/Q-135/native cf и cost confound.
- `proprio-reviewer`, turn 2: условная механика degrade-actuator, Shared-only conservation, ordering/restore, donor sham и power requirements.
- `proprio-reviewer`, turn 3: решающая clamp-degeneracy, отсутствие `q()`, cm-deficit rename, rate_zero plant и clone-counterfactual control; итог **NO-FREEZE**.
- Main: повторная сверка кода на `ae625c22`, проверка `cf` clamp и autopsy `FINDING-2209`; репозиторий и эксперименты этим review не изменялись.
