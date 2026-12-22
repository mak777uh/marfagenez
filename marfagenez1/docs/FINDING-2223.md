# FINDING-2223 — Q-133 (N2) probes n48/n49: каталитический канал гейта самооплаты на конструкции Kind::G вакуумен ПО КОНСТРУКЦИИ (p_g1 наследует пустые needs от p_seed); живые каналы в maint-режиме — e_surplus и world.energy; disadvantage новизны реплицирован в maint

**Дата:** 2026-12-20. Цикл: `1412→1413` (продолжение по таймеру после `1d5417f8`). Prereg: `docs/prereg/PREREG-SELFPAY-001.md` (skel, 1411); redesign — `docs/prereg/PREREG-SELFPAY-001-rev1.md` (заморожен ДО реализации гейта).

**Слону:** два read-only probe показали, что скелетная форма гейта самооплаты («Π cᶠ по собственным needs выросшего процесса ≥ φ») на конструкции `Kind::G` **не тестируема**: p_g1 — дупликат `p_seed`, у которого в founder-геноме `needs: Vec::new()` (`core/src/genome.rs:147`), поэтому произведение по пустому множеству тождественно равно 1.000 в ОБОИХ режимах (миксер n48: 6324 орг-шага; maint n49: 3000 орг-шагов, min=p5=p25=med=p75=p95=max=1.000). Probe-first дисциплина поймала вакуумность ДО confirmatory-прогона — это работа прибора, а не научный null. Живые каналы в режиме maint_setup: e_surplus(G) p25=8.028/med=13.491/p95=20.908, world.energy(G) p25=8.528/med=13.991 (в миксере e_surplus вырожден: ≡0.000 на 6324 шагах, жив только world.energy med=10.160). Disadvantage новизны реплицирован и в maint: G-организмы дали 3000 орг-шагов против 771776 у A (при 3 founders×12000 шагов×5 seed потолок для G — 180000, то есть ~1.7%), births total 3679 (в миксере — 45): демография в maint активна, и именно там материализовалась цена n47 (M6 births ≈0.09×). structured_energy_demand(G) ≈ 0.197 const (в миксере 0.180 против A 0.150 — структурная премия +20%, механизм C-140 виден напрямую). Для слона: «свобода без оплаты — bondage» пока подтверждается количественно; самооплату надо операционализировать на ЖИВЫХ каналах (rev1: runtime-гейт экспрессии по e_surplus>θ), а каталитический вариант (C-112) требует другой конструкции — процесса с непустыми needs.

**Предикат:** `cd core && cargo test --release --test shared_lineage n48 -- --nocapture` → `N48 cf_product(p_g1 needs): n 6324 min 1.000 p5 1.000 p25 1.000 med 1.000 p75 1.000 p95 1.000 max 1.000`; `N48 e_surplus(G): n 6324 min 0.000 max 0.000`; `N48 world.energy(G): n 6324 min 0.500 p25 6.614 med 10.160 p95 20.708 max 25.892`; `N48 structured_energy_demand(G): med 0.180` против `N48 structured_energy_demand(A): med 0.150`; `N48 p_g1 present: genome 6324/6324 = 1.000, runtime 6324/6324 = 1.000; births total 45`; `test n48_selfpay_gate_probe ... ok`. `cd core && cargo test --release --test shared_lineage n49 -- --nocapture` → `N49 cf_product(p_g1 needs): n 3000 min 1.000 p25 1.000 med 1.000 max 1.000`; `N49 e_surplus(G): n 3000 min 0.191 p25 8.028 med 13.491 p75 18.142 p95 20.908 max 22.147`; `N49 world.energy(G): n 3000 min 0.691 p25 8.528 med 13.991 p95 21.408 max 22.647`; `N49 structured_energy_demand(G): n 3000 min 0.100 p25 0.184 med 0.197 max 0.197`; `N49 p_g1 present: genome 3000/3000 = 1.000, runtime 3000/3000 = 1.000; births total 3679`; `test n49_selfpay_gate_probe_maint ... ok`. Root cause: `sed -n '147,200p' core/src/genome.rs` → у `p_seed` `needs: Vec::new()`; конструкция Kind::G (`core/tests/shared_lineage.rs:106-133`) дуплицирует procs[1] с подвыборкой needs i%2==0 → needs p_g1 пусты.

## Результаты (read-only probe, ничего в динамике не меняет)

| Величина | n48 миксер (SEED+9000+k, 5 seed×1500 шагов) | n49 maint_setup (SEED+9500+k, 5 seed×12000 шагов) |
|---|---|---|
| cf_product(p_g1 needs) | ≡1.000 (n=6324) | ≡1.000 (n=3000) — вакуум по конструкции |
| e_surplus(G) | ≡0.000 (вырожден) | p25 8.028 / med 13.491 / p95 20.908 (жив) |
| world.energy(G) | p25 6.614 / med 10.160 / p95 20.708 | p25 8.528 / med 13.991 / p95 21.408 (жив в обоих) |
| structured_energy_demand(G) | 0.180 const | 0.197 const (p25 0.184) |
| structured_energy_demand(A) | 0.150 const | med 0.221, разброс 0.070–0.379 (популяция A эволюционирует) |
| p_g1 present (genome/runtime) | 1.000 / 1.000 | 1.000 / 1.000 |
| орг-шаги G | 6324 (A не считался) | 3000 против 771776 у A |
| births total | 45 | 3679 |

## Честно
- Вакуумность скелетной формы — НЕ опровержение гипотезы N2 и НЕ научный null: это дефект операционализации на данной конструкции, пойманный probe до траты confirmatory. Гипотеза N2 остаётся открытой; rev1 переносит гейт на живой канал.
- База C-141 (G vs A = 0.000 в миксере) НЕ переписывается и не «объясняется» задним числом: в миксере каталитический канал насыщен (cf≡1), поэтому disadvantage там чисто структурный (sed +20%, цена копии); в maint disadvantage реплицируется при живых каналах.
- s6c (PREREG-NOVELTY-002) не опережен; числа C1–C5 не тронуты.
- Распределение e_surplus снято на G-организмах, которые в maint быстро вымирают; θ=8.0 в rev1 заморожен от этого распределения с объявленным условием void-by-instrument (если в exploratory гейт закрыт >95% шагов — rev2 переосмысливает θ ДО confirmatory, не после).
- Пробные seed’ы: n48 SEED+9000+k, n49 SEED+9500+k; confirmatory rev1 обязан идти на свежих SEED+10000+k.

## Следующая проверка
Реализация runtime-гейта экспрессии p_g1 (`world.on[idx]`) по собственному e_surplus>θ=8.0 в режиме maint_setup (rev1, плечи GA/GsA/SA/GsG) → exploratory на SEED+9600+k → confirmatory на свежих SEED+10000+k. Каталитический вариант (Track 2) — отдельный шаг: конструкция с непустыми needs у выросшего процесса.
