# PREREG-CASCADE-002 rev3 — ремонт МОЩНОСТИ клетки B (economy of births), книги не трогаются

**Статус:** rev3 ЗАМОРОЖЕН ДО любых прогонов (цикл 1420). Основание: FINDING-2242 (n73 diagnostic: PB1-rev2 PASS — clean-path книги чисты в динамике миксера; void-by-power 6/6 — births=6/12000 шагов, pool-клапан binding). rev2 confirmatory (SEED+13500+k) НЕ запускался: rev2 разрешает его только без правок формул после диагностики; блок +13500 остаётся зарезервированным неиспользованным. rev3 — новый prereg по паттерну переоткрытия лаборатории: ниже явно записано, ЧТО изменилось и ПОЧЕМУ.

## 0. Что изменилось относительно rev2 §3 и почему

- **Не изменилось (книги):** ставки порчи остаются НУЛЕВЫМИ во всех армах (mu_proc=mu_edge=0; в mixer-арме и mu_needs=0). Clean-path валидирован на двух уровнях (n72 genome-level, n73 herd-level, PB1 PASS) — книги не трогаются.
- **Изменилось (только экономика рождении, таргет — мощность):** void-by-power n73 показал, что binding constraint — клапан пула МАССЫ (142 728 отклонений против 234 cooldown; charge рождения 0.92 против inflow 8.0/шаг при метаболизме 12 организмов). Удлинение горизонта при той же экономике бесполезно. Поэтому rev3 меняет ТОЛЬКО параметры экономики рождении:
  - **Арм M (mixer):** `charge_scale` ∈ {0.25, 0.1} — существующий knob прибора (прецедент: probe shared_lineage.rs:3266, `Some("pool") => h.charge_scale = 0.25`); цена копирования 0.92 → 0.23 / 0.092. Ставки порчи остаются нулевыми, admissible=true, mu_grow=0.02.
  - **Арм Maint (fully-clean maint):** геометрия клетки A (maint_kinds, где мощность есть: birthsA 68–718 в n70) с ПОЛНЫМ обнулением ставок включая **mu_needs=0** (в n69/n70/n71 клетке A mu_needs=0.02 ещё был активен) + mu_grow=0.02, cooldown=LIVE_PAUSE — изолирует чистые операторы роста в экономике с мощностью.

## 1. Диагностический sweep (прогон n74, exploratory — честно помечен)

- **Арм M:** mixer, фоны «A»=[A×6] и «Gf»=[Gf×3,A×3]; charge_scale=0.25 → SEED+13600+0..2; charge_scale=0.1 → SEED+13600+10..12 (K=3 на пару фон×charge_scale; блоки свободны, проверены grep при фризе). Горизонт 12000 шагов.
- **Арм Maint:** mixes A-pure [A×6] / A+Gn [A×3,Gn×3] / A+Gf [A×3,Gf×3] (порядок prereg rev1 §1); SEED+13600+20..22 (K=3). Горизонт 12000 шагов.
- Метрики на seed (как n73/n70): births; valve-декомпозиция (birth_cap/cooldown/pool/food/energy); G1_total/R0_num/M1b/depth по тегу линии (инструмент n63/n64); defect_max; |residual+defect| (mixer) / defect<1e-9 assert (maint); aliveA/aliveAll.
- **Правило sizing (заморожено ДО sweep):** арм «проходит sizing» ⟺ медиана births/seed ≥ 59 (rule-of-three для per-birth rate 0.05) И пул G1_total ≥ 1 по всем seed-ам арма. Seed с births<59 — void-by-power для этого seed, ДО интерпретации.
- **Правило выбора confirmatory (заморожено):** confirmatory-конфигурация = проходящий sizing арм с максимальной медианой births; при равенстве — mixer-арм (непрерывность с rev2 клеткой B). Конфигурация фиксируется rev3-addendum ДО любых confirmatory прогонов (SEED+13700+k, K=5, только без правок формул после addendum).
- **Если НИ ОДИН арм не проходит sizing:** программа clean-path клетки B закрывается как power-infeasible в этом классе моделей — честный отрицательный результат, записывается в FINDING, фронт клетки B закрывается (владелец информируется).

## 2. Критерии confirmatory (перенесены из rev2 §3 без изменений формулы)

- PB1-rev3 (прибор): defect_max < 1e-9 во всех клетках И книга режима сходится per seed (|residual+defect|<1e-6 mixer; defect<1e-9 maint) — иначе void-by-instrument.
- PB2-rev3: темп G1 на рождение > 0 И (R0_created>0 в фоне Gf ИЛИ темп G1 в Gf > темп в A); confirmatory-критерий: Fisher exact one-sided p<0.05 на пуле (R0_num/G1_total, Gf против A) + per-seed POS отчёт (порог ≥3/5 отменён в rev2 как статистически пустой, E1).
- FB-rev3: темп G1 ≈ 0 везде ИЛИ Fisher p ≥ 0.05 при достаточной мощности → clean-path гипотеза опровергнута в этой экономике.
- Мощность: births<59 на seed → void-by-power для seed, ДО интерпретации; цель ≥299 для исключения per-birth rate ≥0.01.

## 3. Seed-ы

- n74 sweep: SEED+13600+0..2 (M, cs=0.25), +13600+10..12 (M, cs=0.1), +13600+20..22 (Maint).
- rev3 confirmatory: SEED+13700+k (K=5) — только после rev3-addendum с зафиксированной конфигурацией.
- Не трогать: +12000/+12500 (SELFPAY-002), +13000/+13100 (REALDATA-001), +13300 (n72), +13400 (n73), +13500 (rev2, зарезервирован неиспользованным), все ранее использованные.

## 4. NOT-CLAIMED

- Sweep n74 — diagnostic/exploratory; sizing-правила заморожены выше ДО прогона; confirmatory-конфигурация фиксируется отдельным addendum ДО confirmatory прогонов.
- rev3 не переоткрывает rev1 клетку A (пауза по решению владельца) и не переписывает n69–n73.
- open_evolution остаётся уровнем 2.
