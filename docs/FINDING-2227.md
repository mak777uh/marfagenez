# FINDING-2227 — Q-135 (Track 2) exploratory n55: VOID-BY-INSTRUMENT (treatment отсутствовал — Gts ≡ Gt ≡ S точно; канал cf[C_T] в миксере НАСЫЩАЕТСЯ в верхней моде для выживших); попутно разгадана механика ранней смерти G/Gt в maint (ASSEMBLY_LIMIT=200 + THETA=0.5: смерть несобравшихся); rev2 переносит price-side вопрос в maint на метрики сборки

**Дата:** 2026-12-20. Цикл: `1412→1413`. Prereg: `docs/prereg/PREREG-SELFPAY-002-rev1.md` (фриз `3896fb97` ДО реализации; реализация фриз `aa9be260` ДО n55). Реакция: `docs/prereg/PREREG-SELFPAY-002-rev2.md` (заморожен ДО n56).

**Слону:** exploratory n55 (миксер, price-side гейт on[p_g2] = cf[C_T] > 0.5, плечи A-control/Gt/Gts/S, 20 прогонов × 1500, SEED+11000+k) дал **Gts ≡ Gt ≡ S ТОЧНО** (final share 0.0273, org-steps frac 0.1100, gate_open frac 1.000 во всех трёх плечах) — treatment отсутствовал, сравнение ничего не проверило. Разбор по коду вскрыл две механики. (1) **Насыщение канала в миксере:** cf[j] = clamp((cm[j]−0.5)/0.5) (`constraint_dynamics.rs:220-229`), on[] ставится один раз в `World::new` из p.enabled и нативно не пересчитывается (`:185`; step только читает on[]), cm[C_T] стартует с 0.5 и в дефолтном миксере быстро накапливается к cap=8.0 → cf[C_T] saturates at 1.0 примерно за шаг; гейт закрывается лишь ~на 1 шаг при рождении (cm=0.5 → cf=0) и больше никогда — для выживших канал насыщен в верхней моде (те же нули p5=0.000 из probe n52 — это ранняя жизнь и умирающие, не устойчивое истощение). (2) **Разгадка ранней смерти в maint (из n50d):** THETA=0.5 — порог сборки (все cf ≥ 0.5, `shared_lineage.rs:19`), ASSEMBLY_LIMIT=200 (`:25`) — несобравшиеся умирают на 201-м шаге; это ТОЧНО совпадает с наблюдением n50d (G вымирает между шагами 200–300). В maint cf[C_T] med 0.454 < 0.5 (probe n52) — сборка заблокирована, founders умирают несобравшимися; A-founders собираются штатно. Гипотеза rev2 (объявлена ДО n56): p_g2 дренирует субстрат в фазе, когда его оборот дорог (cf[C_T] < φ), и это блокирует сборку; price-side гейт «спать, пока cf[C_T] < φ=0.4» (φ от p25 probe n52 maint = 0.408) может убрать дренаж в заблокированной фазе и спасти сборку. Для слона: третий void подряд в программе N2 говорит не о гипотезе, а о режимах прибора — в миксере каталитические каналы насыщены, в maint новизна не проходит сборку; rev2 ставит вопрос там, где канал живой и метрика попадает в окно жизни.

**Предикат:** `cd core && cargo test --release --test shared_lineage n55 -- --nocapture` → `N55 Gt: mean final share 0.0273 ... gate_open frac 0.000`; `N55 Gts: mean final share 0.0273 ... gate_closed med 0.000 ... gate_open frac 1.000`; `N55 S: mean final share 0.0273 ... gate_open frac 1.000`; `N55 SUMMARY: A-control share(A) 1.0000 | Gt share 0.0273 fix 0/20 | Gts share 0.0273 fix 0/20 | S share 0.0273`; `test result: ok. 1 passed`. Код: `sed -n '220,229p' core/src/constraint_dynamics.rs` (cf = clamp((cm−θ)/(1−θ))); `sed -n '183,186p' core/src/constraint_dynamics.rs` (on[i] = p.enabled один раз); `grep -n "const THETA\|const ASSEMBLY_LIMIT" core/tests/shared_lineage.rs` → 19: THETA=0.5, 25: ASSEMBLY_LIMIT=200; `sed -n '940,946p' core/tests/shared_lineage.rs` (смерть несобравшихся при age > ASSEMBLY_LIMIT).

## Результаты n55 (20 прогонов × 1500, миксер, SEED+11000+k)

| Плечо | final share | fixations | gate_closed | gate_open frac | org-steps frac |
|---|---|---|---|---|---|
| A-control [A×6] | 1.0000 (A) | 20/20 | 0.000 | 0.000 | 1.0000 |
| Gt (always-on) | 0.0273 | 0/20 | 0.000 | 0.000 | 0.1100 |
| Gts (φ=0.5, own cf) | 0.0273 | 0/20 | 0.000 | 1.000 | 0.1100 |
| S (sham, cf соседа) | 0.0273 | 0/20 | 0.000 | 1.000 | 0.1100 |

Книги: per-seed |defect+residual| < 1e-6 (assert, 80/80) — целы. База: Gt vs A = 0.0273 — disadvantage реплицирован (instrument sanity пройден), но treatment не дифференцировался.

## Честно
- n55 — **void-by-instrument, не научный null и не фальсификатор**: treatment отсутствовал (гейт закрылся ~на 1 шаг при рождении и никогда больше; gate_open 1.000 на сэмплах). Falsifier «M1 ≤ 0.25» к n55 НЕ применим.
- Насыщение канала в миксере — свойство режима (basis accumulates к cap без давления истощения для выживших), а не дефект конструкции Kind::Gt: в maint тот же канал непрерывно варьирует (med 0.454).
- Разгадка ASSEMBLY_LIMIT/THETA объясняет раннюю смерть из n50d ретроспективно и меняет постановку вопроса: в maint новизна умирает на СБОРКЕ, до любой конкуренции; метрики конечной доли там бессмысленны, нужны метрики сборки в раннем окне.
- Счёт void в программе N2: n50 (demand, maint), n55 (price, миксер). Demand-side форма опровергнута отдельно и дважды (FINDING-2225, n53+n54) — это валидный результат, не void.

## Следующая проверка
rev2 (заморожен ДО n56): maint, φ=0.4 (p25 probe n52 maint = 0.408), метрики раннего окна (max живых/собранных Gt, org-steps, births Gt из birth_log), плечи Gt/Gts/S, 5 seed’ов SEED+11500+k × 12000; гипотеза спасения сборки объявлена ДО прогона; фальсификатор: нет улучшения сборки/rождения → price-side форма тоже закрывается. Прогон n56 → FINDING-2228.
