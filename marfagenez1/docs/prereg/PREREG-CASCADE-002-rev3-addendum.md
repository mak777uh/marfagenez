# PREREG-CASCADE-002 rev3 — ADDENDUM: confirmatory-конфигурация (зафиксирована ДО confirmatory данных)

**Статус:** addendum ЗАМОРОЖЕН ДО любых confirmatory прогонов (цикл 1420). Основание: FINDING-2243 (n74 sweep по замороженным sizing-правилам rev3 §1): арм M (mixer) не прошёл sizing ни при одном charge_scale; арм Maint (fully-clean) прошёл sizing во всех 3 миксах. Правило выбора из rev3 §1 («проходящий арм с максимальной медианой births») однозначно указывает **арм Maint**. Настоящий addendum фиксирует конфигурацию и операционализацию критериев ДО получения confirmatory данных; тест n75 реализован в том же фризе ДО прогона.

## 1. Confirmatory-конфигурация (заморожена)

- **Арм Maint, fully-clean:** maint_kinds-геометрия клетки A с mu_proc=0, mu_edge=0, **mu_needs=0**, mu_grow=0.02, cooldown=LIVE_PAUSE, admissible=true (точно как арм Maint в n74).
- **Mixes (порядок rev1 §1):** A-pure [A×6], A+Gn [A×3,Gn×3], A+Gf [A×3,Gf×3].
- **K=5, SEED+13700+0..4** (блок свободен, проверен grep при фризе rev3). Горизонт 12000 шагов.
- Метрики на seed: births; valve-декомпозиция; G1_total/G1_created/R0_num/M1b/depth **по тегу линии** (инструмент n63/n64); defect (assert <1e-9, maint-книга); aliveA/aliveAll.
- Тест: `n75_rev3_confirmatory` (реализован в этом фризе ДО прогона; compile check 0 ошибок).

## 2. Операционализация критериев (заморожена ДО данных; формулы rev3 §2 не менялись)

- **Gate мощности (rev3 §1–2):** seed с births<59 — void-by-power, исключается из пулов ДО интерпретации; цель ≥299.
- **PB1-rev3 (прибор):** defect < 1e-9 во всех прогонах (assert в тесте) — иначе void-by-instrument.
- **PB2-rev3 PASS ⟺ все три условия:**
  1. pooled темп G1 на рождение > 0 в пулах A-pure И A+Gf ( «темп G1 на рождение > 0» );
  2. **T1 (дизъюнкт «R0_created>0 в фоне Gf»):** pooled R0_num по ВСЕМ тегам в mix A+Gf > 0;
  3. **T2 (дизъюнкт «темп G1 в Gf > темп в A»):** Fisher exact one-sided p < 0.05 на 2×2 [G1-события, births−G1] для **тега Gf в mix A+Gf против тега A в mix A-pure** (мэппинг «Gf против A» rev3 §2 на maint-геометрию: организмы Gf-фона против организмов A в чистом фоне); pools — только seed-ы, прошедшие gate мощности.
  - PB2 PASS ⟺ (1) И (T1 ИЛИ T2).
- **FB-rev3 ⟺ NOT PB2 при достаточной мощности** (все seed-ы прошли gate) → clean-path гипотеза опровергнута в fully-clean maint экономике.
- **Secondary (rev3 §2, «Fisher на пуле R0_num/G1_total, Gf против A»):** Fisher exact one-sided на 2×2 [R0_num, G1_total−R0_num] для пула тега Gf (mix A+Gf) против пула тега A (mix A-pure) — ВЫЧИСЛЯЕТСЯ И ЗАПИСЫВАЕТСЯ в FINDING при любых значениях (при G1_total=0 на одной из сторон записывается как undefined); вторичен, на вердикт PB2 не влияет (вердикт — по T1/T2 выше).
- Mix A+Gn прогоняется в confirmatory как часть arms Maint; его счётчики записываются как secondary (вопрос herd-context — клетка A, на паузе по решению владельца; в PB2/FB не входит).

## 3. Seed-ы и границы

- Confirmatory: SEED+13700+0..4 (K=5). Не трогать: +12000/+12500, +13000/+13100, +13300…+13600 (использованы/зарезервированы), +13500 (rev2, неиспользованный резерв).
- Прогон n75 — СЛЕДУЮЩИМ коммитом после этого фриза (паттерн 1418) → FINDING-2244 с вычисленными T1/T2/secondary Fisher.

## 4. NOT-CLAIMED

- Addendum фиксирует конфигурацию и операционализацию ДО confirmatory данных; мэппинг «Gf против A» на maint-геометрию определён здесь явно и не может меняться после данных.
- open_evolution остаётся уровнем 2.
