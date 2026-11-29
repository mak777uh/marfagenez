# EXP-2026-4108 — F-032: раздельный тест коллапса способности и её upkeep

Статус: scientific revision 2; task v2 опубликована main (`task_version_sha256=477beb67240ce92acf0b376099909cc37acd770b9317380cf4c11ed239abc89f`, `base_commit=1d99f8b033e4fb72477375c2209115267b96f812`). Prior-work bundle завершён; proposed KG cells `F-032/C-009` ожидают main/knowledge интеграции. Дата: 2026-11-29.
Proposal: `PROP-EXPER-F032-COMPARTMENT-20261129-01` (publication revision 2, payload revision 1); correction: `PROP-EXPER-4108-V2-STATIONARY-20261129-01` (scientific revision 2, published).
Driver: `core/src/bin/exp_f032_capacity.rs`, commit `b52014beb9d118f452734647c817b93deccf9fac` (861cg), SHA256 `1e1d26b9f560dc6f640639b7bfeaff1c39f22c42aca9cfedf8abf210f10b5639`; validator `experiments-v1 1.0.0` зарегистрирован (861cj), profile SHA256 `c834fa00de3066a376d5decd32787c117260c32f9931a89c406c32d7cfc4a96a`. Main сообщает 5/5 prerequisite gates PASS; это не exper confirmatory.

## Зачем этот прогон

`F-032` выводит две границы для детерминированной модели ремонтной способности:

```text
dC/dt = (C0 - C)/tau - gamma*d*C
C* = C0/(1 + tau*gamma*d)
gamma* = (C0 - Cmin)/(tau*d*Cmin)
cR*C* <= E  iff  cR <= E*(1 + tau*gamma*d)/C0
```

Текущий `core/src/compartment.rs` уже проверяет близкие по духу `I-018/I-019`, но его
`repair_cost` оплачивает фактически выполненный ремонт границы `done`, а
`affordable_repair` использует `surplus/(q_decay*q)`. Это не цена upkeep способности
`cR*C` из F-032. Поэтому существующая фазовая диаграмма не может быть выдана за
проверку F-032 без нового адаптера. Предлагаемый прогон не дублирует её: он
изолирует ровно семантику `cR*C` и оставляет границу `q` замороженной.

## Гипотеза

Если реализация следует F-032, то при `C0=1 RU`, `tau=10 s`, `d=0.1`,
`Cmin=0.5 RU`, `E=1 energy/s`:

- `gamma=0.5/s`, `cR=1 energy/(s*RU)` даёт гомеостаз;
- `gamma=0.5/s`, `cR=2 energy/(s*RU)` даёт голод из-за upkeep способности;
- `gamma=2/s`, `cR=2 energy/(s*RU)` даёт коллапс способности, хотя upkeep доступен.

Дополнительно дешёвый коллапс `gamma=2/s`, `cR=1` должен оставаться коллапсом:
снижение цены не спасает способность ниже пола.

## Предпрогонный поиск по lab/MAIN.md §15

Завершён до exper claim/confirmatory; полный лог: `EXP-2026-4108-prior-work/PRIOR-WORK.md`, machine-readable queries: `EXP-2026-4108-prior-work/search-log.json`, raw evidence + SHA256: `EXP-2026-4108-prior-work/raw/`.

1. Exact-base scientific graph/literature: `kg/nodes.jsonl`, `literature/map/atoms.jsonl`, `literature/map/insights.jsonl`, `docs/INSIGHTS.md`, `docs/FORMULA-REPAIR-CAPACITY.md`, `Q-021`. Все шесть атомов `B9/B8/B6/B7/B10/B11` присутствуют и verified; ранний `ATOM_ABSENT` был ошибкой чтения поля `id` вместо `atom` и исправлен повторной exact-base проверкой. Точных KG-узлов `I-018/I-019/F-032/Q-021` нет; `B6/B7` используются как `lit_ref` в `L-036/L-092`.
2. EuropePMC: broad scoping, focused 20/20, top-100 aging и disposable-soma, targeted 1 и 3 записи, exact DOI queries; для `B6/B11` — Crossref/OpenAlex fallback после publisher 403. Сохранены запросы, hit counts, sorting, limits, title/DOI/PMCID, access level и inclusion/exclusion.
3. Прямой репликации интегрального F-032 v2 не найдено. `B7` подтверждает growth-costly repair allocation, `B10/B11` — эмпирические allocation costs, `B9/B8/B6` — кинетику/state-dependent deficits/repair-count degradation; ни один не объединяет `C`, `gamma*d*C`, `cR*C`, `cR*C*<=E`, конечный `Cmin` и frozen controls.
4. Решение до прогона: **дизайн не меняется; продолжать с обоснованной узкой новизной**. Это детерминированная проверка интегрального условия, не новый биологический механизм и не репликация полного transient `I-019`.
5. В `graph-cells-draft.json` подготовлены proposed nodes `F-032` и `C-009`; интеграция только через main/knowledge, без прямой правки `kg/`.

## Целевая реализация и публикационные prerequisites

Main-owned standalone driver `core/src/bin/exp_f032_capacity.rs`; научное ядро
`core/` исполнителю не открывается. Driver должен:

1. интегрировать `C` независимым фиксированным шагом RK4, не вызывая
   `stationary_capacity` для симуляции;
2. на каждом шаге оценивать upkeep `cR*C` и баланс `E-cR*C`; запас энергии и
   его динамика не вводятся, потому что F-032 формулирует именно стационарное
   условие доступности, а не модель резервуара;
3. держать `q=1`, `q_decay=0`, `repair_scale=0`, поэтому существующая оплата
   boundary repair не участвует;
4. различать `Collapse` (конечное пересечение `Cmin`), `Starved` (на горизонте
   `C` сошёлся к `C*` выше пола, но `cR*C*>E`) и `Alive` (сошёлся, upkeep доступен);
5. печатать CSV с конфигурацией, шагом, временем, `C`, `C*`, upkeep, балансом,
   исходом и причиной; полный по всем клеткам trace (запись каждые `0.1 s` плюс
   crossing/final при внутреннем RK4 `dt=0.01 s`) позволяет независимо пересчитать
   `C*` и `t_cross`.

Main-owned driver уже реализован и закоммичен (`b52014be`, 861cg); main сообщает
локальную проверку 5/5 gates PASS. Validator profile `experiments-v1 1.0.0`
зарегистрирован в `861cj` и присутствует на task base с SHA256
`c834fa00de3066a376d5decd32787c117260c32f9931a89c406c32d7cfc4a96a`.
Task v2 опубликована main с base `1d99f8b033e4fb72477375c2209115267b96f812`
и hash `477beb67240ce92acf0b376099909cc37acd770b9317380cf4c11ed239abc89f`.
Опубликованный v1 (`da8b2815…`) содержал старый payload с `S(0)=1`; publication
revision 2 исходного proposal не изменила payload. Confirmatory по v1 не запускается.
Оставшийся prerequisite — интеграция proposed KG cells `F-032/C-009` через main/knowledge.

## Параметры

- `C(0)=C0=1 RU`; `tau=10 s`; `d=0.1`; `Cmin=0.5 RU`; `E=1 energy/s`;
- `dt=0.01 s`, горизонт `200 s` (20 000 шагов);
- primary cells: `H=(0.5,1)`, `S=(0.5,2)`, `C=(2,2)`;
- isolation cell: `C-cheap=(2,1)`;
- boundary diagnostics: `gamma={0.99,1.00,1.01}` при `cR=1`;
- stationary affordability diagnostics: `gamma=0.5`, `cR={1.49,1.50,1.51}`;
  на горизонте при `C*=2/3` баланс при `1.50` равен нулю (`Alive`), при `1.51`
  отрицателен (`Starved`). Это проверка стационарного условия, не динамики запаса;
- convergence diagnostics: `dt={0.02,0.01,0.005,0.0025}` только для primary cells;
- случайности нет: `seeds=[]`, `no_unseeded_random=true`. Повторы по `dt` являются
  численными репликами, не биологическими seeds.

## Контроли

- `fires` для коллапса: `d=0` в `C-cheap`; `C*` становится 1, upkeep при `cR=1`
  равен доходу, объект выживает.
- `fires` для голода: `cR=0` в `S`; коллапса нет, upkeep исчезает, объект выживает.
- `silent` для коллапса: `gamma=0.5`, `cR=1`; гомеостаз.
- `silent` для голода: `gamma=0.5`, `cR=1`; гомеостаз.
- `specific` для коллапса: `gamma=2`, `cR=0`; коллапс сохраняется без энергетического
  дефицита.
- `specific` для голода: `gamma=0.5`, `cR=2`, `Cmin=0`; голод сохраняется при
  отключённом смертном полу.

## Анализ и gates

Первичный scientific outcome `passed`, только если одновременно:

1. `H=Alive`, `S=Starved`, `C=Collapse`, `C-cheap=Collapse`;
2. измеренное по trace `C*` совпадает с закрытой формой с абсолютной ошибкой
   `<=1e-9` во всех primary/isolation cells;
3. для `gamma=1.01` пересечение пола конечно и совпадает с
   `t_cross=(1/a)*ln((C(0)-C*)/(Cmin-C*))` с допуском `0.02 s`;
4. все четыре пары `fires/silent` дают гомеостаз, оба `specific` сохраняют
   соответствующий механизм смерти;
5. результаты primary cells сходятся при уменьшении `dt`: разница исхода и
   `C*` не превышает `1e-7`.

`gamma=1.00` reports `BoundaryAsymptotic`: `C(200)-Cmin<=1e-12`; это отдельный
диагностический класс, не доказательство конечного времени смерти. Стационарная
граница `cR=1.50` при `gamma=0.5` даёт нулевой баланс на `C*=2/3`; она проверяет
условие F-032 и не моделирует переходный процесс с конечным запасом энергии.

## Фальсификация и классификация

- `failed`: корректный прогон, но primary outcome или независимо посчитанный `C*`
  систематически расходится с F-032 либо контроль воспроизводит не тот механизм.
- `void`: driver/validator неисправен, неправильная семантика `repair_cost`, неполный
  CSV, несуммируемые результаты или провален instrument gate.
- `not_applicable`/`N/A` не считается подтверждением.
- Отрицательный результат не перезапускается до положительного.

## Ограничения

Это детерминированная проверка алгебры и численной реализации, не биологический
эксперимент. Она не измеряет `mu(t)`, наклон `ln h` или эмпирическую экспоненту.
`I-018`, `I-019`, `F-032` и `Q-021` отсутствуют как точные узлы в
`kg/nodes.jsonl` на task base; формула и инсайты подтверждены в документах и
`literature/map/insights.jsonl`. Proposed KG cells `F-032/C-009` переданы
main/knowledge; прямая правка `kg/` исполнителем запрещена. Связь также идёт через
`Q-021`, `F-024`, `docs/INSIGHTS.md` и `laws/Medium/RepairCapacity.lean`.
Существующий `Compartment` остаётся моделью оплаты boundary repair и не переопределяется.
F-032 не задаёт динамику запаса энергии; поэтому прогон проверяет стационарную
доступность и не переносит её автоматически на transient от `C0`.

## Что это даёт для «слона»

Позволяет отличить «способность разрушается» от «способность держится, но её
содержание не по карману» на независимом численном контуре, не смешивая два разных
смысла `repair_cost`. Результат показывает, какой механизм действительно даёт
каждый режим смерти.
