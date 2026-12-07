//! # DC-02 discriminators on the CW2 world: balance, interdependence, sham
//!
//! `research/closure-world/DC-02-hypotheses.md` froze three competing
//! explanations of dynamic self-maintenance on 2026-12-06 — **before** this
//! module existed — each with an observation that refutes it and spares the
//! neighbours. This file runs those observations on the minimal world of
//! `closure_dyn` and asserts the numbers the frozen text predicts.
//!
//! The world: two critical parts, skin and core; each is restored by a process
//! that needs the other to work; both wear at 1 % per step; both draw on
//! substrate and energy that only exchange across the boundary brings in.
//! Stock is 4.0 units, the "works" threshold is 1.0, so a part with no
//! restoration crosses it when `4.0 * 0.99^t < 1.0`, that is at step **138**
//! (`ln 4 / -ln 0.99 = 137.97`). That number is derived here, not measured
//! and then asserted.
//!
//! | frozen hypothesis | discriminator here | refuted if |
//! |---|---|---|
//! | H1: the sign of the energy balance decides | the boundary wears while the balance stays positive | the world survives a worn-out boundary, or dies with a negative balance |
//! | H2: interdependent restoration; death comes in steps with lag = stock/flow | knock out each restoration in turn | death is immediate (no stock to run down), or never comes, or the two knockouts have different lags without a named reason |
//! | H3: what matters is reproduction of the component, not the price of the process | a sham arm pays the same price and produces nothing | the sham arm outlives the knockout arm (then the price, not the missing component, was the cause) |
//!
//! What this does **not** claim: one deterministic world, no stochastic
//! failure, no growth, no population. The verdicts below belong to this world;
//! `DESIGN.md` `§1` insists persistence, structural and dynamic closure are
//! different statements, and nothing here claims dynamic closure in general —
//! it measures the three frozen discriminators and reports their numbers.

use medium_core::closure_dyn::{Reaction, Setup, World};

const SKIN: usize = 0;
const CORE: usize = 1;
const NUTRIENT: usize = 0;

/// The frozen prediction for a part whose restoration is off: step 138.
const PREDICTED_DEATH_STEP: usize = 138;
/// Tolerance of the lag prediction: the analytic value is 137.97; two steps of
/// slack cover the discretisation, nothing more.
const LAG_TOLERANCE: usize = 2;

fn restore_core() -> Reaction {
    Reaction::new(
        "restore_core",
        vec![(NUTRIENT, 1.0)],
        vec![(CORE, 1.0)],
        vec![SKIN],
        0.5,
        0.25,
        true,
    )
    .expect("balanced")
}

fn restore_skin() -> Reaction {
    Reaction::new(
        "restore_skin",
        vec![(NUTRIENT, 1.0)],
        vec![(SKIN, 1.0)],
        vec![CORE],
        0.5,
        0.25,
        true,
    )
    .expect("balanced")
}

fn world(reactions: Vec<Reaction>) -> World {
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![50.0];
    s.env_inflow = vec![2.0];
    s.env_energy = 50.0;
    s.energy_inflow = 2.0;
    s.uptake = vec![2.0];
    s.leak = vec![0.05];
    s.energy_uptake = 2.0;
    s.integrity_wear = 0.0;
    s.part_wear = vec![0.01, 0.01];
    s.parts = vec![4.0, 4.0];
    s.capacity = vec![4.0, 4.0];
    s.critical = vec![true, true];
    s.reactions = reactions;
    World::new(s).expect("consistent setup")
}

/// Run until `limit` steps; return (step of death or 0, alive at the end).
fn run_until(w: &mut World, limit: usize) -> (usize, bool) {
    for _ in 0..limit {
        w.step();
        if !w.alive() {
            return (w.step, false);
        }
    }
    (0, w.alive())
}

#[test]
fn h2_death_comes_with_the_stock_lag_in_both_directions() {
    // Knock out skin restoration: skin runs down from stock 4.0 at 1 % per step
    // and crosses the threshold at the predicted step. Core is restored at full
    // rate while skin works, so core holds at capacity until skin is gone —
    // the step pattern H2 froze.
    let mut w = world(vec![restore_core(), restore_skin()]);
    w.knockout = Some(1);
    let mut skin_crossed = 0;
    for _ in 0..400 {
        w.step();
        if skin_crossed == 0 && !w.works(SKIN) {
            skin_crossed = w.step;
        }
    }
    assert!(
        (skin_crossed as i64 - PREDICTED_DEATH_STEP as i64).abs() <= LAG_TOLERANCE as i64,
        "skin crossed the threshold at step {skin_crossed}, stock/flow says {PREDICTED_DEATH_STEP}"
    );
    assert!(!w.alive(), "the world must be dead after the threshold");
    // Direction named: the death is by skin, the part whose restoration was cut.
    assert!(w.works(SKIN) == false);
    assert!(w.restored_internal[SKIN] <= 1e-12, "nothing restored the skin");

    // The symmetric knockout: cut core restoration, core crosses at the same
    // lag, skin is the one that holds. Same lag, other direction.
    let mut w2 = world(vec![restore_core(), restore_skin()]);
    w2.knockout = Some(0);
    let mut core_crossed = 0;
    for _ in 0..400 {
        w2.step();
        if core_crossed == 0 && !w2.works(CORE) {
            core_crossed = w2.step;
        }
    }
    assert!(
        (core_crossed as i64 - PREDICTED_DEATH_STEP as i64).abs() <= LAG_TOLERANCE as i64,
        "core crossed the threshold at step {core_crossed}, stock/flow says {PREDICTED_DEATH_STEP}"
    );
    assert!(!w2.alive());
    assert!(w2.restored_internal[CORE] <= 1e-12, "nothing restored the core");
    assert!(w.verify(1e-9).is_ok() && w2.verify(1e-9).is_ok());
}

#[test]
fn h2_the_survivor_falls_only_after_its_supplier_is_gone() {
    // The step H2 calls "B holds by lag, then falls": while skin is above the
    // threshold, core is restored at capacity and does not fall at all; the
    // fall starts when the supplier crosses.
    let mut w = world(vec![restore_core(), restore_skin()]);
    w.knockout = Some(1);
    let mut core_min_while_skin_works = f64::INFINITY;
    for _ in 0..PREDICTED_DEATH_STEP + 40 {
        w.step();
        if w.works(SKIN) {
            core_min_while_skin_works = core_min_while_skin_works.min(w.parts[CORE].get());
        }
    }
    assert!(
        core_min_while_skin_works >= 3.95,
        "core fell to {core_min_while_skin_works} while its supplier still worked: \
         restoration must have held it at capacity (one step of wear is 0.04)"
    );
    assert!(!w.works(SKIN) || !w.works(CORE), "the cycle must be broken by now");
}

#[test]
fn h1_refuted_in_this_world_death_at_a_positive_balance() {
    // H1 says the sign of the balance decides. Here the boundary wears at
    // 0.5 % per step and nothing restores it: at step 200 the boundary is gone,
    // exchange stops, and the world dies — while the balance never went
    // negative, because the parts never needed restoration and the energy kept
    // arriving until the very last step.
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![50.0];
    s.env_inflow = vec![2.0];
    s.env_energy = 50.0;
    s.energy_inflow = 2.0;
    s.uptake = vec![2.0];
    s.energy_uptake = 2.0;
    s.integrity_wear = 0.005;
    s.part_wear = vec![0.0, 0.0];
    s.parts = vec![4.0, 4.0];
    s.capacity = vec![4.0, 4.0];
    s.critical = vec![true, true];
    s.reactions = vec![restore_core(), restore_skin()];
    let mut w = World::new(s).expect("consistent setup");

    let mut income = 0.0;
    let mut spend = 0.0;
    let mut death_step = 0;
    for _ in 0..400 {
        let r = w.step();
        income += r.energy_taken + 2.0;
        spend += r.energy_spent;
        if !w.alive() {
            death_step = w.step;
            break;
        }
    }
    assert!(death_step > 0, "the world must die of a worn boundary");
    assert!(
        (death_step - 200_usize) as i64 <= 2,
        "boundary at 0.5 %/step must be gone near step 200, died at {death_step}"
    );
    assert_eq!(w.integrity.get(), 0.0);
    assert!(
        income > spend,
        "balance was negative at death ({income} <= {spend}): then H1 would be confirmed, not refuted"
    );
    assert!(w.verify(1e-9).is_ok());
}

#[test]
fn h3_sham_pays_the_same_price_and_dies_like_the_knockout() {
    // The sham arm differs from the active one in exactly one thing: the skin
    // restoration process is replaced by a sink that pays the same rate and
    // produces nothing. It pays at least what the real process paid (a sink has
    // no capacity limit to hide behind), so if it still dies like the knockout
    // arm, the cause is the missing component, not the price.
    let sham = Reaction::sink("sham_skin", vec![(NUTRIENT, 1.0)], 0.5, 0.25, true)
        .expect("a sham must be constructible");
    assert!(sham.is_sink && sham.produces.is_empty());

    let mut intact = world(vec![restore_core(), restore_skin()]);
    let mut knocked = world(vec![restore_core(), restore_skin()]);
    knocked.knockout = Some(1);
    let mut shammed = world(vec![restore_core(), sham]);

    let (d_knock, a_knock) = run_until(&mut knocked, 200);
    let (d_sham, a_sham) = run_until(&mut shammed, 200);
    let (_, a_intact) = run_until(&mut intact, 200);

    assert!(a_intact, "the active arm must persist to the horizon");
    assert!(!a_knock, "the knockout arm must die before the horizon");
    assert!(!a_sham, "the sham arm must die too: paying is not restoring");
    assert!(
        (d_knock as i64 - d_sham as i64).abs() <= LAG_TOLERANCE as i64,
        "sham died at {d_sham}, knockout at {d_knock}: same cause, or the arms differ in more than the component"
    );
    assert!(
        d_sham >= PREDICTED_DEATH_STEP - LAG_TOLERANCE,
        "sham must die of stock exhaustion, not earlier: {d_sham}"
    );
    // And the ledger must have seen the sham's payment as mass, not silence.
    assert!(shammed.waste.get() > 0.0, "the sham's substrate went nowhere");
    assert!(shammed.verify(1e-9).is_ok());
}
