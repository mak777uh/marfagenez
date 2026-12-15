//! W-series: the division carrier against the frozen prereg.
//!
//! `docs/PREREG-CW5-DIVISION.md` (frozen before the carrier code, commit
//! `ca001a22`) freezes the division rule — by mass, damage inherited, the
//! boundary price carried over — and eight falsifiable predictions.
//! `docs/REVISION-CW5-W1-METRIC.md` (part of the freeze) fixes the death
//! metric: an organism dies when its integrity drops under 1e-9 — the frozen
//! "functional death" of the CW2 documentation (406 for price 500), not the
//! formal `alive()` death, which the fp zombie tail drags to 537. The
//! thresholds here are the prereg's and the revision's, not the run's.
//!
//! The discriminating prediction W1 is the point of the carrier: when damage
//! is inherited, division does not buy the lineage a single step — the whole
//! line dies on the same steps as a world that never divides (the boundary
//! clock is carried, not reset). A child born healthy restarts the clock, and
//! the line outlives the parent's clock by the length of the division ladder.
//! If the two arms do not differ, the inheritance is invisible and the carrier
//! has failed, not succeeded.

use medium_core::closure_division::{divide, should_divide, DivisionRule, Refusal};
use medium_core::closure_dyn::{BoundaryRepair, Setup, World};

const WEAR: f64 = 0.005;
const INCOME: f64 = 2.0;
const RATE: f64 = 0.02;
const PRICE: f64 = 500.0;
const STOCK: f64 = 1.0;
const TRIGGER: f64 = 80.0;
const HORIZON: usize = 800;

/// The frozen W-world: the base setup of cw2_vitality with the no-overpay
/// boundary repair at price 500 — above the price threshold, where the boundary
/// wears and the price is real (PREREG-CW5-DIVISION §2).
fn w_setup() -> Setup {
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![200.0];
    s.env_inflow = vec![2.0];
    s.env_energy = 200.0;
    s.energy_inflow = 2.0;
    s.uptake = vec![2.0];
    s.leak = vec![0.02];
    s.energy_uptake = INCOME;
    s.integrity_wear = WEAR;
    s.part_wear = vec![0.0, 0.0];
    s.parts = vec![4.0, 4.0];
    s.capacity = vec![4.0, 4.0];
    s.critical = vec![true, true];
    s.initial_energy = STOCK;
    let mut rep = BoundaryRepair::new(RATE, PRICE, 0, 1.0).expect("valid repair");
    rep.pays_from_flow = true;
    s.boundary_repair = Some(rep);
    s
}

fn w_world() -> World {
    World::new(w_setup()).expect("consistent setup")
}

/// One organism of the lineage: its world, its birth step, and the step its
/// integrity dropped under 1e-9 (the frozen functional death).
#[derive(Debug)]
struct Org {
    w: World,
    born: usize,
    q9: usize,
}

/// One lineage run: a population of independent worlds; every step each living
/// world steps, a world past the trigger mass divides (the parent is consumed —
/// mitosis), a world nobody lives in leaves. Deterministic: no seed, no noise.
#[derive(Debug)]
struct Lineage {
    /// max over organisms of the first `q < 1e-9` step — the line's death by
    /// the frozen functional metric (REVISION-CW5-W1-METRIC).
    functional_extinction: usize,
    /// The step at which the population became empty (the fp zombie tail is
    /// over); 0 = somebody still (formally) alive at the horizon.
    extinction: usize,
    /// Number of division events.
    divisions: usize,
    /// The step of the first division.
    first_division: usize,
    /// (birth step, integrity at birth) for every organism, root first.
    births: Vec<(usize, f64)>,
    /// (birth step, first q<1e-9 step) for every organism that died of wear.
    deaths: Vec<(usize, usize)>,
}

fn run_lineage(rule: &DivisionRule) -> Lineage {
    let mut pop: Vec<Org> = vec![Org {
        w: w_world(),
        born: 0,
        q9: 0,
    }];
    let mut births: Vec<(usize, f64)> = vec![(0, pop[0].w.integrity.get())];
    let mut deaths: Vec<(usize, usize)> = Vec::new();
    let mut functional_extinction = 0usize;
    let mut extinction = 0usize;
    let mut divisions = 0usize;
    let mut first_division = 0usize;
    for t in 0..HORIZON {
        let mut next: Vec<Org> = Vec::new();
        for mut org in std::mem::take(&mut pop) {
            let report = org.w.step();
            if org.q9 == 0 && report.integrity < 1e-9 {
                org.q9 = t + 1;
                deaths.push((org.born, org.q9));
                if org.q9 > functional_extinction {
                    functional_extinction = org.q9;
                }
            }
            if !org.w.alive() {
                extinction = t + 1;
                continue;
            }
            if should_divide(&org.w, rule) {
                if let Ok((a, b)) = divide(&org.w, rule) {
                    divisions += 1;
                    if first_division == 0 {
                        first_division = t + 1;
                    }
                    for child in [a, b] {
                        births.push((t + 1, child.integrity.get()));
                        next.push(Org {
                            w: child,
                            born: t + 1,
                            q9: 0,
                        });
                    }
                    continue;
                }
                // Refused: a named refusal, the world goes on living.
            }
            next.push(org);
        }
        pop = next;
        assert!(pop.len() <= 4096, "lineage exploded: {} worlds", pop.len());
        if pop.is_empty() {
            break;
        }
    }
    Lineage {
        functional_extinction,
        extinction,
        divisions,
        first_division,
        births,
        deaths,
    }
}

/// The reference world: the same frozen setup, division never called. Its
/// death steps are the clocks the arms are measured against.
/// Returns (first q<1e-9 step, formal alive-death step).
fn reference_deaths() -> (usize, usize) {
    let mut w = w_world();
    let mut q9 = 0usize;
    for _ in 0..2000 {
        let q = w.integrity.get();
        if q9 == 0 && q < 1e-9 {
            q9 = w.step;
        }
        w.step();
        if !w.alive() {
            return (q9, w.step);
        }
    }
    panic!("the reference world outlived the 2000-step horizon");
}

/// The frozen death curve: an organism born at integrity `q0` in the
/// above-threshold no-overpay world lives
/// `t(q0) = ln(q*/(q*−q0)) / ln(1+k)`, `q* = w/k` (PREREG-CW5-DIVISION W3;
/// the arithmetic of PREREG-CW2-ARMS continued from `q0`), and the wear-clamp
/// tail adds the frozen +3 to the `q < 1e-9` death (406 = 403 + 3).
fn frozen_life(q0: f64) -> f64 {
    let k = INCOME / PRICE;
    let q_star = WEAR / k;
    (q_star / (q_star - q0)).ln() / (1.0 + k).ln()
}

/// W1 — the discriminator (revised metric: REVISION-CW5-W1-METRIC). With
/// damage inherited, division buys the lineage nothing: the line dies on the
/// same steps as a world that never divides — the functional clock (q < 1e-9,
/// frozen at 406 for price 500) and the formal fp clock (frozen at 537) both.
/// A child born healthy restarts the clock: the reset line outlives the
/// reference by the division ladder. A gap under 40 steps means the
/// inheritance is invisible — the carrier failed.
#[test]
fn w1_inherited_damage_buys_the_line_nothing_reset_buys_steps() {
    let (q9_ref, fp_ref) = reference_deaths();
    // The anchors of the frozen curve must hold in this build too.
    assert!(
        q9_ref.abs_diff(406) <= 10,
        "W1: the frozen functional death 406 moved: {}",
        q9_ref
    );
    assert!(
        fp_ref > q9_ref + 50,
        "W1: the zombie tail must be long (frozen 537), got {} vs {}",
        fp_ref,
        q9_ref
    );

    let inherited = run_lineage(&DivisionRule::new(TRIGGER).expect("valid rule"));
    let reset = run_lineage(&DivisionRule::reset_control(TRIGGER).expect("valid rule"));
    let (q0_step, q0) = inherited.births[1];
    // Приёмка «прогноз/получено» — в выводе теста, не только в отчёте.
    eprintln!(
        "W1 прогноз/получено: часы границы — прогноз 406/537 (замороженные 406 q<1e-9, 537 fp), получено q<1e-9={}, fp={}; сброс повреждения — прогноз ≥{}+40=446, получено {}; d1 — прогноз [50,120], получено {} (q0={:.6}, t(q0)+3={:.1}, собственная жизнь ребёнка {})",
        inherited.functional_extinction,
        inherited.extinction,
        q9_ref,
        reset.functional_extinction,
        q0_step,
        q0,
        frozen_life(q0) + 3.0,
        inherited.deaths.iter().find(|(born, _)| *born == q0_step).map(|&(_, q9)| q9 - q0_step).unwrap_or(0)
    );

    // The boundary clock is carried, not reset: bit-for-bit the same steps.
    assert_eq!(
        inherited.functional_extinction, q9_ref,
        "W1: division moved the functional clock: lineage {} vs reference {}",
        inherited.functional_extinction, q9_ref
    );
    assert_eq!(
        inherited.extinction, fp_ref,
        "W1: division moved the formal clock: lineage {} vs reference {}",
        inherited.extinction, fp_ref
    );
    // The reset arm buys steps: its line outlives the parent's clock.
    assert!(
        reset.functional_extinction >= q9_ref + 40,
        "W1: the reset line must outlive the reference by 40+ steps: {} vs {}",
        reset.functional_extinction,
        q9_ref
    );
    assert!(
        reset.extinction > fp_ref,
        "W1: the reset line must outlive the parent's formal clock"
    );
}

/// W2 — the rule does not act before the first division: the first division
/// step is bit-identical across the arms and lands in the frozen window
/// [50, 120].
#[test]
fn w2_first_division_is_bit_identical_across_arms() {
    let inherited = run_lineage(&DivisionRule::new(TRIGGER).expect("valid rule"));
    let reset = run_lineage(&DivisionRule::reset_control(TRIGGER).expect("valid rule"));
    assert!(inherited.first_division > 0, "W2: the inherited arm never divided");
    assert_eq!(
        inherited.first_division, reset.first_division,
        "W2: the arms diverge before the first division"
    );
    assert!(
        (50..=120).contains(&inherited.first_division),
        "W2: first division {} outside the frozen window",
        inherited.first_division
    );
}

/// W3 — the death of a child born at integrity q0 lands on the frozen curve
/// t(q0) + 3 (the same clamp tail as the frozen 406 = 403 + 3) within ±3
/// steps of its own life.
#[test]
fn w3_child_death_lands_on_frozen_curve() {
    let inherited = run_lineage(&DivisionRule::new(TRIGGER).expect("valid rule"));
    // Generation 1: born at the first division, dies of wear (the inherited
    // arm divides once — W6 — so its children are the last organisms).
    let (birth_step, q0) = inherited.births[1];
    assert!(q0 < 1.0, "W3: the child must inherit a worn boundary, got {}", q0);
    let child_death = inherited
        .deaths
        .iter()
        .find(|(born, _)| *born == birth_step)
        .map(|&(_, q9)| q9)
        .expect("W3: the generation-1 child never died");
    let own_life = child_death - birth_step;
    let want = frozen_life(q0) + 3.0;
    assert!(
        (own_life as f64 - want).abs() <= 3.0,
        "W3: child born at q0={:.6} lived {} steps, frozen curve says {:.1}",
        q0,
        own_life,
        want
    );
    // The anchor of the frozen curve: a fresh boundary lives 403±1.
    let anchor = frozen_life(1.0);
    assert!(
        (anchor - 403.0).abs() <= 1.0,
        "W3: the anchor moved: t(1) = {}",
        anchor
    );
}

/// W4 — the pair holds exactly the parent's organisation: per-kind sums of
/// parts, held and energy equal the parent's pools; both children's ledgers
/// close. Division writes nothing off.
#[test]
fn w4_pair_holds_the_parent_organisation() {
    let mut w = w_world();
    for _ in 0..100 {
        w.step();
    }
    assert!(should_divide(&w, &DivisionRule::new(TRIGGER).expect("valid rule")));
    let (a, b) = divide(&w, &DivisionRule::new(TRIGGER).expect("valid rule")).expect("viable");
    for k in 0..w.parts.len() {
        let pair = a.parts[k].get() + b.parts[k].get();
        assert!(
            (pair - w.parts[k].get()).abs() <= 1e-12,
            "W4: parts[{}] pair {} != parent {}",
            k,
            pair,
            w.parts[k].get()
        );
    }
    for k in 0..w.held.len() {
        let pair = a.held[k].get() + b.held[k].get();
        assert!(
            (pair - w.held[k].get()).abs() <= 1e-12,
            "W4: held[{}] pair {} != parent {}",
            k,
            pair,
            w.held[k].get()
        );
    }
    let pair = a.energy.get() + b.energy.get();
    assert!(
        (pair - w.energy.get()).abs() <= 1e-12,
        "W4: energy pair {} != parent {}",
        pair,
        w.energy.get()
    );
    a.verify(1e-9).expect("W4: child a ledger does not close");
    b.verify(1e-9).expect("W4: child b ledger does not close");
}

/// W5 — inheritance in fractions is bit-exact: the child's integrity equals the
/// parent's; the fill fraction parts/capacity is preserved; the reset control
/// starts the child at exactly 1.0.
#[test]
fn w5_damage_fractions_are_inherited_bit_exact() {
    let mut w = w_world();
    for _ in 0..100 {
        w.step();
    }
    let rule = DivisionRule::new(TRIGGER).expect("valid rule");
    let (a, _) = divide(&w, &rule).expect("viable");
    assert_eq!(
        a.integrity.get(),
        w.integrity.get(),
        "W5: the child's boundary was not inherited bit-for-bit"
    );
    for k in 0..w.parts.len() {
        let parent_fill = w.parts[k].get() / w.capacity[k];
        let child_fill = a.parts[k].get() / a.capacity[k];
        assert_eq!(
            child_fill, parent_fill,
            "W5: the fill fraction of part {} moved", k
        );
    }
    let rule_reset = DivisionRule::reset_control(TRIGGER).expect("valid rule");
    let (c, _) = divide(&w, &rule_reset).expect("viable");
    assert_eq!(
        c.integrity.get(),
        1.0,
        "W5: the reset control must start the child at exactly 1.0"
    );
}

/// W6 — capacity bounds the lineage: at most 3 generations of divisions in
/// either arm, and both lines end within the horizon by the frozen functional
/// metric. Division does not make the line immortal.
#[test]
fn w6_capacity_bounds_generations_and_both_lines_end() {
    let inherited = run_lineage(&DivisionRule::new(TRIGGER).expect("valid rule"));
    let reset = run_lineage(&DivisionRule::reset_control(TRIGGER).expect("valid rule"));
    assert!(inherited.divisions <= 7, "W6: too many division events: {}", inherited.divisions);
    assert!(reset.divisions <= 7, "W6: too many division events: {}", reset.divisions);
    let gens = |d: usize| if d == 0 { 0 } else { (d as f64).log2().ceil() as usize + 1 };
    assert!(gens(inherited.divisions) <= 3, "W6: inherited generations > 3");
    assert!(gens(reset.divisions) <= 3, "W6: reset generations > 3");
    assert!(
        inherited.functional_extinction > 0 && inherited.functional_extinction <= HORIZON,
        "W6: the inherited line must end within the horizon, at {}",
        inherited.functional_extinction
    );
    assert!(
        reset.functional_extinction > 0 && reset.functional_extinction <= HORIZON,
        "W6: the reset line must end within the horizon, at {}",
        reset.functional_extinction
    );
}

/// W7 — the bath is shared, not divided: each child receives a full copy of the
/// environment pools and the full replenishment rates. The declared double
/// counting of the pair is the representation's, not a write-off.
#[test]
fn w7_bath_is_copied_whole() {
    let mut w = w_world();
    for _ in 0..100 {
        w.step();
    }
    let (a, b) = divide(&w, &DivisionRule::new(TRIGGER).expect("valid rule")).expect("viable");
    for c in [&a, &b] {
        for k in 0..w.env.len() {
            assert_eq!(c.env[k].get(), w.env[k].get(), "W7: env[{}] was divided", k);
        }
        assert_eq!(c.env_energy.get(), w.env_energy.get(), "W7: env_energy was divided");
        assert_eq!(c.waste.get(), w.waste.get(), "W7: waste was divided");
        assert_eq!(c.env_inflow, w.env_inflow, "W7: the replenishment was divided");
        assert_eq!(c.energy_inflow, w.energy_inflow, "W7: the energy inflow was divided");
    }
}

/// W8 — the damage of the line grows with the generation while divisions
/// happen: birth integrity strictly decreases across generations in the
/// inherited arm; the reset arm is flat at 1.0.
#[test]
fn w8_birth_integrity_monotone_across_generations() {
    let inherited = run_lineage(&DivisionRule::new(TRIGGER).expect("valid rule"));
    // Births of one division are one generation: equal integrity is required
    // there. Across generations the birth integrity must strictly decrease.
    let mut prev_q = 1.0f64;
    let mut prev_step = 0usize;
    let mut saw_lower = false;
    for &(step, q) in inherited.births.iter().skip(1) {
        if step > prev_step {
            assert!(
                q < prev_q,
                "W8: birth integrity must strictly decrease across generations, {} after {}",
                q,
                prev_q
            );
            saw_lower = true;
            prev_q = q;
            prev_step = step;
        } else {
            assert_eq!(q, prev_q, "W8: same-generation births must be identical");
        }
    }
    assert!(saw_lower, "W8: the inherited arm never divided");
    let reset = run_lineage(&DivisionRule::reset_control(TRIGGER).expect("valid rule"));
    for &(_, q) in reset.births.iter() {
        assert_eq!(q, 1.0, "W8: the reset arm must birth every organism healthy");
    }
}

/// The two children of one division are bit-identical, and a refused division
/// moves nothing — the observer's check (hash before, hash after).
#[test]
fn children_identical_and_refusal_moves_nothing() {
    let mut w = w_world();
    for _ in 0..100 {
        w.step();
    }
    let rule = DivisionRule::new(TRIGGER).expect("valid rule");
    let (a, b) = divide(&w, &rule).expect("viable");
    assert_eq!(a.state_hash(), b.state_hash(), "the children of one division differ");

    // A world whose critical parts are below two units cannot divide: the child
    // would hold less than one working unit. The refusal names the part, and
    // the parent's hash does not move.
    let mut s = w_setup();
    s.parts = vec![1.5, 1.5];
    s.capacity = vec![1.5, 1.5];
    let mut small = World::new(s).expect("consistent setup");
    loop {
        small.step();
        if should_divide(&small, &rule) {
            break;
        }
        assert!(small.alive(), "the small world died before the trigger");
    }
    let before = small.state_hash();
    match divide(&small, &rule) {
        Err(Refusal::ChildNotViable { part, units }) => {
            assert_eq!(part, 0, "the refusal must name the part");
            assert!(units < 1.0, "the refusal must name sub-unit units, got {}", units);
        }
        other => panic!("expected ChildNotViable, got {:?}", other),
    }
    assert_eq!(small.state_hash(), before, "a refused division moved the world");
}

/// PREREG-cw5-heldout (цикл 1307): правило деления вне замороженной точки.
///
/// Предсказания выведены из замороженной рекуррентности `q' = (1+k)q - w`,
/// `k = income/PRICE`, `w = WEAR`, `q* = w/k`, смерть при `q < 1e-9`:
/// `t = ln(q*/(q*-1))/ln(1+k)` при `q* > 1`, иначе жизнь на горизонте.
#[test]
fn prereg_w1_holds_out_of_sample() {
    fn world_with(wear: f64, price: f64) -> World {
        let mut s = w_setup();
        s.integrity_wear = wear;
        let mut rep = BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid repair");
        rep.pays_from_flow = true;
        s.boundary_repair = Some(rep);
        World::new(s).expect("consistent setup")
    }
    fn death_step(wear: f64, price: f64) -> Option<usize> {
        let mut w = world_with(wear, price);
        for step in 0..HORIZON {
            w.step();
            if w.integrity.get() < 1e-9 {
                return Some(step + 1);
            }
        }
        None
    }
    let predicted = |k: f64, w: f64| -> Option<f64> {
        let qs = w / k;
        if qs <= 1.0 { None } else { Some((qs / (qs - 1.0)).ln() / (1.0 + k).ln()) }
    };

    // P1: PRICE = 1000 -> k = 0.002, q* = 2.5, смерть на 256 +- 3.
    let p1 = predicted(0.002, 0.005).expect("P1 предсказуема");
    let d1 = death_step(0.005, 1000.0).expect("P1: опорный мир обязан погибнуть");
    println!("PREREG1307 P1: предсказано {:.1}, замерено {}", p1, d1);
    assert!((d1 as f64 - 256.0).abs() <= 3.0, "P1: замер {}, предсказано 256", d1);
    assert!((d1 as f64 - p1).abs() <= 3.0, "P1: замер {} против формулы {:.1}", d1, p1);

    // P2: WEAR = 0.010 -> q* = 2.5, смерть на 128 +- 3.
    let p2 = predicted(0.004, 0.010).expect("P2 предсказуема");
    let d2 = death_step(0.010, 500.0).expect("P2: опорный мир обязан погибнуть");
    println!("PREREG1307 P2: предсказано {:.1}, замерено {}", p2, d2);
    assert!((d2 as f64 - 128.0).abs() <= 3.0, "P2: замер {}, предсказано 128", d2);

    // P3: PRICE = 250 -> q* = 0.625 < 1: модель не гибнет на горизонте.
    assert!(predicted(0.008, 0.005).is_none(), "P3: формула обязана не давать смерти");
    let d3 = death_step(0.005, 250.0);
    println!("PREREG1307 P3 (ниже порога цены): смерть {:?}", d3);
    assert!(d3.is_none(), "P3: ниже порога цены мир обязан выжить на горизонте");

    // P4: наследование по-прежнему невидимо — ребёнок продолжает часы родителя.
    let mut parent = world_with(0.005, 1000.0);
    for _ in 0..40 { parent.step(); }
    let q0 = parent.integrity.get();
    let mut inherits = DivisionRule::new(1.0).expect("valid rule");
    inherits.inherits_damage = true;
    let (mut a, _b) = divide(&parent, &inherits).expect("деление разрешено");
    assert!((a.integrity.get() - q0).abs() < 1e-15, "P4: ребёнок обязан унаследовать целость бит-в-бит");
    let mut child_death = None;
    for step in 0..HORIZON {
        a.step();
        if a.integrity.get() < 1e-9 { child_death = Some(step + 1); break; }
    }
    let kind = 0.002_f64;
    let qs = 0.005 / kind;
    let want = (qs / (qs - q0)).ln() / (1.0 + kind).ln();
    let got = child_death.expect("P4: ребёнок обязан погибнуть") as f64;
    println!("PREREG1307 P4: q0 = {:.6}, предсказано {:.1}, замерено {}", q0, want, got);
    assert!((got - want).abs() <= 3.0, "P4: ребёнок прожил {} против {:.1} — наследование видно", got, want);
}
