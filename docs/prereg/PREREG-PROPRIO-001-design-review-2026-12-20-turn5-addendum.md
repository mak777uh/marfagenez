# PREREG-PROPRIO-001 — Q-132 independent design review, turn-5 addendum

**Дата:** 2026-12-20
**Цикл:** 1434
**HEAD reviewed:** `2481e14f814d616d74765c60af5243755954f7e3`
**Статус:** **GO только для будущего черновика prereg. NO-GO для freeze, seed reservation, запуска и научных claims.** Q-132 остаётся в статусе «дизайн»; `open_evolution` остаётся level 2.

power-contract: exempt — независимый design review, не confirmatory protocol; нет исхода прогона, MDE для freeze, seed-блока и запуска

Это append-only addendum к `PREREG-PROPRIO-001-design-review-2026-12-20.md`; исходный NO-FREEZE review не переписан. `proprio-reviewer` turn 5 признал правоту четырёх кодовых возражений main и исправил свои ошибки turn 4. Repo/model/seed/thresholds этим document не изменялись; прогонов не было.

## 1. Actuator scope: chosen variant (a)

`rate_zero: Vec<usize>` — поле `Herd` (`core/tests/shared_lineage.rs:429-430`), и `Herd::step` (`:708-713`) применяет его ко всем организмам. Per-organism `j*_i` текущим instrument не реализуется.

Для будущего draft выбрана **population-global lesion на seed + cross-seed age-indexed yoked replay донорских cm-трасс**, записанных в frozen diagnostic phase. Это существующий global plant instrument; новый per-org actuator map не вводится. Age-indexed replay имеет кодовый прецедент (`replay_traj[o.age.min(last)]`, `:748`; `supply_replay`, `:748-752`).

Обязательные hazards: `A_min` (age-0 cm-трассы идентичны), исключение same-`j*` donor-пар, MI-проверка per fire-age stratum, per-stratum permutation null, версионирование трасс и empirical T5(iii) sign-check для open-loop replay. Variant (b) с per-org actuator map — только fallback после полного planted scope/restore/rng test plan.

## 2. Ties: lowest-index запрещён

Exact ties создаются кодом: `Org::new` ставит `w.cm=[0.0;5]` (`:223`), cap/clamp (`:629-631`) и floor (`:628`) создают точные равные значения; FINDING-2209 содержит реальный multi-zero. Поэтому primary endpoint требует:

- unique-max eligibility с frozen gap `δ>0` из diagnostic phase;
- **NO-FIRE/VOID без дебета и с логом** при tie/near-tie (`gap<δ`) или multi-lesion (below-θ set size>1);
- полный запрет lowest-index tie-break в confirmatory;
- multi-lesion fires только как отдельный offline `World::Clone` counterfactual class, никогда primary endpoint.

`A_min` обязателен и по tie-правилу: при age 0 все дефициты равны.

## 3. Donor exchangeability: randomization недостаточна

Frozen scheme для variant (a): детерминированная опубликованная pairing map `seed → donor-seed`, стратифицированная по own `j*`, исключающая same-`j*` пары; age-indexed replay и `A_min`. До confirmatory заморажаются empirical T5 void-условия и tolerances из diagnostic:

1. **Marginals:** target-распределения Sh vs S внутри own-`j*` страта против permutation null самой pairing map; выход за frozen tolerance → VOID.
2. **MI:** MI(replayed signal; own cm) per fire-age stratum против того же permutation null; превышение tolerance → VOID (ловит pool correlation и shared initial state).
3. **Sign:** selection в Sh не должен реверсироваться vs B (урок C-145/FINDING-2237); reversal → VOID.

Post-hoc repair после viewing confirmatory data запрещён.

## 4. Debit/restore — NEW instrument, не существующая опора

`d_old`/`degrade_old`/restore-with-assert вокруг `o.world.step()` не найдены. До любого прогона должны быть реализованы и зелёны planted tests:

- **P1 scope:** fire меняет только `o_i.world.net.constraints[j].degrade`;
- **P2 normal restore:** после step `degrade == d_old` бит-в-байт;
- **P3 death `continue`:** restore/ledger-pair до death path, fires==restores;
- **P4 birth:** child genome/runtime net не наследуют временный debit, родитель восстановлен;
- **P5 rng-neutrality/default-off:** B байт-в-байт с pre-instrument history, fire path не делает rng-бросков;
- **P6 mass book:** Shared fire сохраняет per-org cm+WASTE total и Herd residual в tolerance;
- **P7 debit book:** `Herd.spent += ε` и `o.world.energy -= ε`, книги сходятся.

## 5. Сохранённые prior conditions и вердикт

Остаются обязательными: Shared pin, runtime-net-only temporary debit, прямой+indirect energy accounting, реальный parameter/event ledger вместо несуществующего dynamics hash, изоляция `growth_disp/mu_grow/selfpay_signal_cf`, diagnostic-sized power/MDE/min_events/seed_rule и отдельное разрешение на прогон.

Reviewer независимо подтвердил arithmetic: 7/8=0.03515625, 8/8=0.00390625, 6/8=0.14453125; exact zero-event upper at n=59 = 0.049507609888227 (3/59 = 0.05084745762711865). Это sizing orientation, не замороженный критерий.

**NO-GO остаётся для:** lowest-index confirmatory targeting; identification primary lesion из state readout; sham «из рандомизации» без frozen empirical T5 void checks; per-org actuator map без planted tests; естественного multi-lesion окна как primary claim; любого freeze/seed/run сейчас.
