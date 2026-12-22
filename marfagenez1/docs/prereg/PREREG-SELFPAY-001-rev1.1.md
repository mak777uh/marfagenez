# PREREG-SELFPAY-001-rev1.1 — операционализация реализации demand-side гейта (ДО exploratory n50)

**Статус:** дополнение к `docs/prereg/PREREG-SELFPAY-001-rev1.md` (zamorozhen до реализации). Цикл 1412→1413, main. Ничего в rev1 не меняет: θ=8.0, плечи, метрики M1–M4, пороги (M1 ≥ 0.4 / фальсификатор ≤ 0.25, M2 ratio-of-ratios ≥ 2, M3 sham в [0.5, 2.0]× GA), seed’ы (exploratory SEED+9600+k, confirmatory СВЕЖИЕ SEED+10000+k) — всё остаётся. Rev1.1 объявляет ТОЛЬКО то, как гейт встроен в harness, чтобы прогон был воспроизводимым.

## Реализация (вся в test-harness `core/tests/shared_lineage.rs`, core/src не тронут)
- `Org.selfpay_gated: bool` — метка gated-линии. Harness-конструкт, НЕ геном: потомок получает метку родителя (`child.selfpay_gated = o.selfpay_gated`); порог θ — herd-level. Клейм о наследуемости гейта НЕ делается.
- `Herd.selfpay_theta: Option<f64>` (None — гейт выключен, динамика байт-в-байт прежняя: блок гейта пропускается, rng не трогается, порядок организмов не меняется), `Herd.selfpay_sham: bool`, `Herd.birth_log: Vec<&'static str>` (тег породы каждого рождения — для M2).
- Точка встройки: в `Herd::step`, внутри цикла организмов, ПОСЛЕ `o.world.step()` (нативный on/off) и после списания расхода из e_surplus. Гейт перезаписывает `world.on[idx_p_g1]` (guard idx < 8) у организмов с `selfpay_gated` и p_g1 в геноме.
- Сигнал: снимок `esurplus_snap` в начале цикла организмов — e_surplus ПОСЛЕ начисления доли текущего шага, ДО списания расхода. Own-плечо: `esurplus_snap[oi]`. Sham-плечо: `esurplus_snap[(oi+1) % n]` — циклический сдвиг на 1 (паттерн Q-103/Q-122: маргинальное распределение сигналов сохранено, причинная связь «свой избыток → своя экспрессия» разорвана).
- **Одношаговый лаг (объявлен):** гейт, применённый на шаге t, влияет на demand/динамику шага t+1 (share считается в начале шага по on[] с конца предыдущего).
- Порядок организмов в цикле не меняется (`enumerate` по тому же `std::mem::take`); shuffle шага не тронут.

## Плечи (operationalization)
- Общий режим всех плечей — в точности конфиг probe n49: `maint_kinds` = new_cfg_energy(kinds, M_SYM, seed, 8.0, N_MAX_ENERGY, false, J_AFFORD) + copies=1, r_repair=0, admissible=true, mu_proc=0, mu_edge=0, mu_needs=0.02, birth_by_energy=true, structure_energy=true, normalise_energy=true, structure_maint=true, maint_base=[0.02;4] (structural: maint × (1+0.5·refs)), degrade=0.4; затем mu_grow=0.0, cooldown=LIVE_PAUSE=50; 12000 шагов.
- GA: founders [G,G,G,A,A,A], меток gated нет, θ=None. In-regime база (ожидается крах G по probe n49).
- GsA (ПЕРВИЧНОЕ): founders [G,G,G,A,A,A], все G-founders помечены gated, θ=Some(8.0), sham=false.
- SA (sham): founders [G,G,G,A,A,A], все G помечены gated, θ=Some(8.0), sham=true (сигнал — сосед по сдвигу на 1).
- GsG (изоляция механизма): founders [G,G,G,G,G,G], первые 3 помечены gated, θ=Some(8.0), sham=false; фокальная величина — share gated-G среди живых.

## Метрики (operationalization)
- M1: сэмпл каждые 10 шагов на шагах 11001–12000 (100 сэмплов); share = focal / все живые; M1 = среднее по сэмплам. Фокальная величина: kind==G (GA/GsA/SA) или kind==G && selfpay_gated (GsG).
- M2: births focal / births A из `birth_log` (теги "G"/"A"); ratio-of-ratios = (GsA) / (GA) по парам seed’ов.
- M3: M1(SA) / M1(GA), медианы.
- M4: |defect| < 1e-9 в КАЖДОМ прогоне (maint-инвариант, FINDING-2218 §3); residual печатается. При провале — прибор красный, научных заявлений нет.
- Диагностика void-by-instrument: доля сэмплов с закрытым гейтом (on[idx_p_g1]==false) у gated-организмов печатается per seed; если медиана > 0.95 — прогон void, rev2 переосмысливает θ ДО confirmatory (не после).

## Не меняется
θ=8.0 (p25 e_surplus(G) probe n49 = 8.028); пороги M1/M2/M3 и фальсификатор; exploratory SEED+9600+k (k=0..4), confirmatory СВЕЖИЕ SEED+10000+k; probe seed’ы SEED+9000+k / SEED+9500+k не переиспользуются; умолчания не подкручиваются (FINDING-143); s6c не опережается; база C-141 не переписывается; Track 2 (каталитический variant) остаётся отложенным.
