//! # The price of the boundary: the threshold is where the frozen formula said,
//! and the death above it is instant, not gradual
//!
//! The strategic review (cycle 985) named the main unknown: **can the system
//! reproduce its own constraint** — the boundary every other process depends
//! on. This file freezes the arithmetic first, then measures.
//!
//! ## The frozen arithmetic
//!
//! Boundary wear is `0.005` per step. What crosses the boundary per step is
//! `2.0 · q` of energy. Full repair of the wear costs `0.005 · price`. So the
//! repair fits into the flow exactly while
//!
//! ```text
//! 0.005 · price < 2.0   iff   price < 400
//! ```
//!
//! Predicted **before any run**, and measured below:
//!
//! * `price < 400` — the repair covers the wear and leaves energy over: the
//!   boundary stays intact indefinitely;
//! * `price >= 400` — the repair takes **the whole flow**: the pool ends the
//!   step at exactly zero, and the viability rule (`energy > 0`) kills the
//!   world **at once** — even with the boundary fully restored in that step.
//!
//! ## What the measurement added to the prediction
//!
//! The naive reading of the formula expects a *gradual* death above the
//! threshold (deficit per step, death after `1 / deficit` steps: 600 at price
//! 800). Measured: death is a **cliff** — one step, boundary intact, pool
//! empty. The step the review predicted exists, and it is sharper than the
//! formula's gradual side. Where exactly "empty pool with income still
//! flowing" means death is a *named open choice* of the viability rule, not a
//! hidden assumption: a world that tolerates an empty-at-step-end pool would
//! show the gradual side instead. The threshold's **location** (400) does not
//! depend on that choice.
//!
//! What this does not claim: no stochastic world, no growth, no population;
//! one constraint, one price, one threshold.

use medium_core::closure_dyn::{BoundaryRepair, Setup, World};

const NUTRIENT: usize = 0;
const WEAR: f64 = 0.005;
const INCOME: f64 = 2.0;
const HORIZON: usize = 500;

fn world(price: f64, from_flow: bool) -> World {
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
    if price > 0.0 {
        let mut rep = BoundaryRepair::new(0.02, price, NUTRIENT, 1.0).expect("valid");
        rep.pays_from_flow = from_flow;
        s.boundary_repair = Some(rep);
    }
    World::new(s).expect("consistent setup")
}

fn run(w: &mut World, steps: usize) -> (usize, bool) {
    for _ in 0..steps {
        w.step();
        if !w.alive() {
            return (w.step, false);
        }
    }
    (0, w.alive())
}

#[test]
fn below_the_threshold_the_boundary_holds_indefinitely() {
    // price 300: full repair costs 1.5 of the 2.0 income — the remainder
    // accumulates, the boundary stays at 1.0, the world lives past the horizon.
    let mut w = world(300.0, true);
    let (d, alive) = run(&mut w, HORIZON);
    assert!(alive, "price 300 must hold, died at {d}");
    assert!(w.integrity.get() >= 0.999, "integrity fell to {}", w.integrity.get());
    // The remainder is 0.5 per step (2.0 income − 1.5 price of full repair),
    // so after 500 steps the pool holds about 250.
    assert!(w.energy.get() >= 240.0,
        "the unspent remainder must accumulate, it is {}", w.energy.get());
    assert!(w.verify(1e-9).is_ok());

    // price 350: full repair costs 1.75 — still under the income. Alive.
    let mut w = world(350.0, true);
    let (d, alive) = run(&mut w, HORIZON);
    assert!(alive, "price 350 must hold, died at {d}");
    assert!(w.integrity.get() >= 0.999);
}

#[test]
fn at_the_threshold_the_whole_flow_pays_and_the_world_dies_whole() {
    // price 400: the repair costs exactly the whole income. The boundary is
    // fully restored in that very step — and the pool ends at exactly zero,
    // which the viability rule reads as death. The world dies intact.
    let mut w = world(400.0, true);
    let (d, alive) = run(&mut w, 10);
    assert!(!alive, "price 400 spends the whole flow: death, not survival");
    assert_eq!(d, 1, "the death is immediate, not gradual");
    assert!(w.integrity.get() >= 0.999, "integrity was {}", w.integrity.get());
    assert!(w.energy.get() <= 1e-12, "pool at {}", w.energy.get());
    assert!(w.verify(1e-9).is_ok(), "even this death must close the books");
}

#[test]
fn above_the_threshold_death_is_instant_not_gradual() {
    // The naive gradual reading predicted death at 600 (price 800) and 467
    // (price 700). Measured: the repair takes the whole flow, the pool ends at
    // zero, the world dies at step 1 — the cliff, not the slope.
    for price in [600.0, 700.0, 800.0] {
        let mut w = world(price, true);
        let (d, alive) = run(&mut w, 10);
        assert!(!alive, "price {price} must not survive");
        assert_eq!(d, 1, "price {price}: death must be immediate");
        assert!(w.verify(1e-9).is_ok());
    }
}

#[test]
fn storage_does_not_move_the_threshold_here() {
    // The same world paying from the stored pool instead of the flow. The
    // repair rate exceeds what one step needs, so it always spends up to the
    // full price of the wear — and drains the pool to zero the same way. The
    // threshold stays at 400; what storage would change (buying time from a
    // reserve) needs a repair that does not overpay, which is a different
    // world and is recorded as such, not assumed.
    let mut w = world(350.0, false);
    let (d, alive) = run(&mut w, HORIZON);
    assert!(alive, "price 350 from the pool must hold, died at {d}");

    let mut w = world(400.0, false);
    let (d, alive) = run(&mut w, 10);
    assert!(!alive, "price 400 from the pool must die at once");
    assert_eq!(d, 1);
    assert!(w.verify(1e-9).is_ok());
}

#[test]
fn without_repair_the_boundary_is_lost_at_step_200() {
    // The baseline arm: no boundary repair at all. Wear 0.005 per step takes
    // integrity from 1.0 to 0.0 in exactly 200 steps; the world dies with a
    // positive balance because nothing inside ever paid for the constraint.
    let mut w = world(0.0, true);
    let mut income = 0.0;
    let mut spend = 0.0;
    let (d, alive) = loop {
        let r = w.step();
        income += r.energy_taken + INCOME;
        spend += r.energy_spent;
        if !w.alive() {
            break (w.step, false);
        }
        if w.step > 1000 {
            break (0, true);
        }
    };
    assert!(!alive, "a boundary nobody repairs must be lost");
    assert!((d as i64 - 200).abs() <= 2, "died at {d}, wear arithmetic says 200");
    assert!(income > spend, "the balance was positive: {income} vs {spend}");
    assert!(w.verify(1e-9).is_ok());
}

#[test]
fn repair_pays_from_the_flow_not_from_nothing() {
    // No income at all: the pool of 4.0 buys 0.01 of integrity once, then the
    // repair stops and the boundary falls at the wear rate as if unp repaired.
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![200.0];
    s.env_inflow = vec![0.0];
    s.env_energy = 4.0;
    s.energy_inflow = 0.0;
    s.uptake = vec![2.0];
    s.energy_uptake = 2.0;
    s.integrity_wear = WEAR;
    s.part_wear = vec![0.0, 0.0];
    s.parts = vec![4.0, 4.0];
    s.capacity = vec![4.0, 4.0];
    s.critical = vec![true, true];
    s.boundary_repair = BoundaryRepair::new(0.02, 400.0, NUTRIENT, 1.0);
    let mut w = World::new(s).expect("consistent setup");
    for _ in 0..205 {
        w.step();
        assert!(w.verify(1e-9).is_ok());
    }
    assert!(w.env_energy.get() <= 1e-12, "the pool must be spent, not invented");
    assert!(w.integrity.get() <= 0.03, "integrity is {}", w.integrity.get());
    assert!(!w.alive(), "a paid repair without income must not hold forever");
}
