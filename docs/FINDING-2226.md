# FINDING-2226 — Q-135 (Track 2) probe n52: каталитический канал cf[C_T] для Kind::Gt ЖИВОЙ в обоих режимах (миксер: бимодальный {0; 1.0}, p5=0.000/p25=1.000, n=7520; maint: med 0.454/p25 0.408, n=3000) — в отличие от вакуумного канала Kind::G (FINDING-2223); φ=0.5 заморожен в PREREG-SELFPAY-002-rev1 ДО реализации гейта

**Дата:** 2026-12-20. Цикл: `1412→1413`. Prereg: `docs/prereg/PREREG-SELFPAY-002.md` (skel, `c737cb54`); rev1 — `docs/prereg/PREREG-SELFPAY-002-rev1.md` (заморожен ДО реализации гейта и ДО exploratory n55).

**Слону:** конструкция Kind::Gt (p_g2 — дупликат p_K с НЕПУСТЫМИ needs [C_T] и producer-mirror c_K ← p_g2; founder-сеть имеет каталитический 3-цикл) даёт **живой каталитический канал**, в отличие от вакуумного ≡1 у Kind::G (FINDING-2223). В миксере cf[C_T] **бимодален**: p5=0.000, p25=1.000, med=1.000 (n=7520 орг-шагов, 5 seed’ов SEED+9900+k × 1500) — предусловие либо полностью катализировано, либо полностью истощено; в maint распределение непрерывное: p25=0.408/med=0.454/p95=0.505 (n=3000). Gt-организмы выживают не хуже G (миксер: 7520 орг-шагов против 6324 у G в probe n48; births 45 — столько же), структурная премия sed(Gt) med 0.174 против A 0.150 (у G было 0.180 против 0.150 — премия меньше). В maint Gt-founders, как и G, вымирают рано (3000 орг-шагов; births 6374 — взрыв A), поэтому exploratory Track 2 планируется в МИКСЕРЕ, где измерена база C-141. Для слона: price-side канал (C-112: цена оборота падает при катализированном предусловии) наконец измерим — φ=0.5 заморожен от этого probe ДО реализации гейта.

**Предикат:** `cd core && cargo test --release --test shared_lineage n52 -- --nocapture` → `N52 MIXER cf_product(p_g2 needs = cf[C_T]): n 7520 min 0.000 p5 0.000 p25 1.000 med 1.000 p75 1.000 p95 1.000 max 1.000`; `N52 MIXER world.energy(Gt): n 7520 min 0.500 p25 7.531 med 11.496 max 100.147`; `N52 MIXER structured_energy_demand(Gt): med 0.174` против `structured_energy_demand(A): med 0.150`; `N52 MIXER p_g2 present: genome 7520/7520 = 1.000, runtime 7520/7520 = 1.000; births total 45; Gt org-steps 7520`; `N52 MAINT cf_product(p_g2 needs = cf[C_T]): n 3000 min 0.000 p5 0.000 p25 0.408 med 0.454 p75 0.454 p95 0.505 max 1.000`; `N52 MAINT p_g2 present: genome 3000/3000 = 1.000, runtime 3000/3000 = 1.000; births total 6374; Gt org-steps 3000`; `test result: ok. 1 passed`. Конструкция: `Kind::Gt` в `core/tests/shared_lineage.rs` (enum + genome() + tag()), p_g2 = clone procs[3] (p_K), vmax ×1.5, needs полная копия [C_T], mirror рёбер с producer == 3.

## Результаты (read-only probe, 5 seed’ов SEED+9900+k)

| Величина | Миксер (×1500 шагов) | Maint (×12000 шагов) |
|---|---|---|
| cf[C_T] (= Πcf по needs p_g2) | бимодальный: p5 0.000 / p25 1.000 / med 1.000 (n=7520) | непрерывный: p25 0.408 / med 0.454 / p95 0.505 (n=3000) |
| e_surplus(Gt) | ≡0.000 (вырожден, как у G в n48) | p25 6.945 / med 11.365 |
| world.energy(Gt) | p25 7.531 / med 11.496 / max 100.147 | p25 7.445 / med 11.865 |
| sed(Gt) vs sed(A) | med 0.174 vs 0.150 | med 0.179 vs 0.209 (A эволюционирует) |
| p_g2 present (genome/runtime) | 1.000 / 1.000 | 1.000 / 1.000 |
| Gt org-steps / births | 7520 / 45 | 3000 / 6374 (births — все A) |

## Честно
- Probe read-only: гейт ещё НЕ реализован (p_g2 present 100% — always-on); измерены только распределения каналов.
- В миксере cf[C_T] бимодален {0; 1.0} — ЛЮБОЙ φ ∈ (0, 1] даёт там один и тот же гейт; φ=0.5 выбран и объявлен как разделитель мод (в maint при φ=0.5 гейт закрыт ~50–75% шагов: med 0.454 < 0.5). Альтернативные φ в миксере не различимы — это свойство режима, объявлено.
- Gt в maint вымирает рано (3000 орг-шагов, как G в n49) — Track 2 exploratory планируется в миксере (база C-141), maint оставлен как контекст демографической цены.
- sed-премия Gt (0.174 vs 0.150) меньше, чем у G (0.180 vs 0.150) — конструкция дешевле по demand, но не бесплатна; C-140 механизм сохраняется.
- Probe seed’ы SEED+9900+k; exploratory n55 обязан идти на свежих SEED+11000+k, confirmatory — SEED+12000+k.

## Следующая проверка
Реализация price-side гейта (обобщение harness: цель гейта — первый p_g*-процесс, сигнал — Πcf по его needs; флаг selfpay_signal_cf) + exploratory n55 по `PREREG-SELFPAY-002-rev1` (миксер, плечи A/Gt/Gts/S, метрика s6/C-141, 20 прогонов SEED+11000+k, φ=0.5) → FINDING-2227.
