//! # CW2 arms: the open chain and the repair that does not overpay
//!
//! PREREG-CW2-ARMS.md (frozen 2026-12-07, before any run of these arms)
//! predicts what the two missing arms of the closure-world line do:
//!
//! * **Arm C, the open chain** (DESIGN §6, `restores = false`): the repair
//!   keeps its kinetics and its price but does not restore the boundary.
//!   Prediction: the world dies of a worn boundary at step 200±2 — the same
//!   death, at the same step, as the unpaid baseline — while paying ~200
//!   energy for zero bought steps, and it dies where the closed twin lives
//!   past the horizon.
//! * **The no-overpay world** (`initial_energy = S`, pays from the flow):
//!   the stock keeps the pool non-empty at step end, so the viability rule no
//!   longer reads step-end zero as death. The cliff dissolves into a gradual
//!   death whose step count is frozen arithmetic: per step the wear is
//!   `w = 0.005`, the repair restores at most `k·q` with `k = 2/price` (the
//!   whole flow, paid, never overpaid into the pool), so
//!   `q_{t+1} = (1+k)·q_t − w` and the deficit `δ_t = ((1+k)^t − 1)·(w−k)/k`
//!   crosses 1 at
//!
//!   ```text
//!   t = ln(1 + k/(w−k)) / ln(1+k)
//!   price 500 → 403;  price 600 → 330;  price 800 → 278
//!   ```
//!
//!   Measured against the engine, the frozen curve holds while the integrity
//!   is above the wear's own scale; below it the wear clamps at zero, the
//!   repair keeps feeding an epsilon, and the world zombifies — formally
//!   alive, exchange stopped, pool = S — until fp underflow ends it. The
//!   functional death (integrity < 1e-9) lands on the frozen step +3. The
//!   pool stays exactly `S` throughout — the stock buys the cancellation of
//!   the cliff, not steps: the death step is independent of `S`. The
//!   contrast arm (paying from the stored pool, which *does* overpay into
//!   the pool) drains it linearly and dies at `t = S`.
//!
//! The numbers below are derived here from the frozen arithmetic, not
//! measured and then asserted; the tolerances cover the discretisation.

use medium_core::closure_dyn::{BoundaryRepair, Setup, World};

const WEAR: f64 = 0.005;
const INCOME: f64 = 2.0;
const HORIZON: usize = 500;
const RATE: f64 = 0.02;

fn base_setup() -> Setup {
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
    s
}

/// The closed twin: the world of the boundary-threshold finding, unchanged.
fn world_closed(price: f64) -> World {
    let mut s = base_setup();
    s.boundary_repair = Some(BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid"));
    World::new(s).expect("consistent setup")
}

/// Arm C: the same world with one critical link removed — the repair pays,
/// the boundary is not restored.
fn world_open_chain(price: f64) -> World {
    let mut s = base_setup();
    let mut rep = BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid");
    rep.pays_from_flow = true;
    rep.restores = false;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}

/// The no-overpay world: a stock in the pool, the repair paid from the flow
/// only. Above the threshold this pays the whole flow for a partial restore
/// and leaves the stock untouched.
fn world_no_overpay(price: f64, stock: f64) -> World {
    let mut s = base_setup();
    s.initial_energy = stock;
    let mut rep = BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid");
    rep.pays_from_flow = true;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}

/// The overpay contrast: the repair draws on the stored pool, draining it by
/// `rate·price − income` per step while it fully repairs.
fn world_overpay_storage(price: f64, stock: f64) -> World {
    let mut s = base_setup();
    s.initial_energy = stock;
    let mut rep = BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid");
    rep.pays_from_flow = false;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}

/// The unpaid baseline: no repair at all — the arm the threshold finding froze.
fn world_baseline() -> World {
    let mut s = base_setup();
    s.boundary_repair = None;
    World::new(s).expect("consistent setup")
}

struct Track {
    death: usize,
    alive: bool,
    spent: f64,
    min_energy: f64,
}

fn run_track(w: &mut World, limit: usize) -> Track {
    let mut t = Track { death: 0, alive: true, spent: 0.0, min_energy: f64::INFINITY };
    for _ in 0..limit {
        let r = w.step();
        t.spent += r.energy_spent;
        t.min_energy = t.min_energy.min(w.energy.get());
        assert!(w.verify(1e-9).is_ok(), "ledger must close every step");
        if !w.alive() {
            t.death = w.step;
            t.alive = false;
            break;
        }
    }
    t
}

/// The frozen death step of the no-overpay world above the threshold.
fn frozen_gradual(price: f64) -> f64 {
    let k = INCOME / price;
    (1.0 + k / (WEAR - k)).ln() / (1.0 + k).ln()
}

#[test]
fn arm_c_dies_where_the_closed_twin_lives() {
    // The open chain at the price where the closed chain holds: it dies of the
    // worn boundary at the wear arithmetic's step, not of energy (the pool
    // never fell below 0.5), and the payment was real.
    let mut w = world_open_chain(300.0);
    let t = run_track(&mut w, 400);
    assert!(!t.alive, "the open chain must die");
    assert!(
        (t.death as i64 - 200).abs() <= 2,
        "the wear schedule is untouched by a payment that restores nothing: \
         died at {}, wear arithmetic says 200",
        t.death
    );
    assert!(
        t.min_energy >= 0.5 - 1e-9,
        "the pool held at {} — death was not by energy",
        t.min_energy
    );
    assert!(
        (150.0..=260.0).contains(&t.spent),
        "the arm paid real energy: spent {}",
        t.spent
    );
    assert!(w.integrity.get() <= 1e-12, "death is by the boundary");

    // The closed twin: same kinetics, same price, the link intact — alive past
    // the horizon with the boundary intact and the surplus accumulated.
    let mut twin = world_closed(300.0);
    let t = run_track(&mut twin, HORIZON);
    assert!(t.alive && t.death == 0, "the closed twin must hold, died at {}", t.death);
    assert!(twin.integrity.get() >= 0.999);
    assert!(twin.energy.get() >= 240.0);
}

#[test]
fn arm_c_pays_and_buys_zero_steps_over_the_baseline() {
    // The baseline pays nothing and dies of the same wear. If the open chain's
    // death differs by more than the discretisation, the payment bought
    // something — that would falsify the frozen prediction.
    let mut base = world_baseline();
    let mut b = run_track(&mut base, 400);
    assert!(!b.alive, "the baseline must die of the worn boundary");
    assert!((b.death as i64 - 200).abs() <= 2, "baseline died at {}", b.death);
    assert!(b.spent <= 1e-12, "the baseline pays nothing: {}", b.spent);

    let mut w = world_open_chain(300.0);
    let c = run_track(&mut w, 400);
    assert!(
        (c.death as i64 - b.death as i64).abs() <= 2,
        "open chain died at {}, baseline at {}: the payment must buy no steps",
        c.death,
        b.death
    );
    assert!(c.spent >= 150.0, "the open chain paid {:.1}", c.spent);
}

#[test]
fn no_overpay_the_cliff_dissolves_into_the_frozen_gradual_curve() {
    // Above the threshold the old world died at step 1 with the boundary
    // intact. With a stock in the pool the same world shows the gradual side:
    // the integrity follows the frozen recursion exactly while it is above the
    // wear's own scale, the boundary functionally dies (integrity < 1e-9) at
    // the frozen step (+3 steps of the wear-clamp tail), and then the world
    // zombifies — formally alive, exchange stopped, pool = S — until the
    // floating-point underflow ends it. The tail length is an fp artifact and
    // is asserted only to exist, never pinned as physics.
    for (price, tol) in [(500.0, 10.0), (600.0, 8.0), (800.0, 8.0)] {
        let frozen = frozen_gradual(price);
        let k = INCOME / price;
        let mut w = world_no_overpay(price, 1.0);
        let mut q200 = 0.0;
        let mut functional = 0;
        let mut death = 0;
        for _ in 0..2000 {
            w.step();
            assert!(w.verify(1e-9).is_ok(), "ledger must close every step");
            let q = w.integrity.get();
            if w.step == 200 {
                q200 = q;
            }
            if functional == 0 && q < 1e-9 {
                functional = w.step;
            }
            if !w.alive() {
                death = w.step;
                break;
            }
        }
        // The frozen curve, read off the world at step 200 (above the tail for
        // every price here).
        let f200 = 1.0 - (((1.0 + k).powi(200) - 1.0) * (WEAR - k) / k);
        assert!(
            (q200 - f200).abs() <= 1e-9,
            "price {price}: q(200) = {q200}, frozen arithmetic says {f200}"
        );
        // The functional death sits on the frozen step (+ the clamp tail).
        assert!(functional > 100, "the cliff (step 1) must be gone");
        assert!(
            (functional as f64 - frozen).abs() <= tol,
            "price {price}: functional death at {}, frozen arithmetic says {:.1}",
            functional,
            frozen
        );
        // The zombie tail exists and is long; it is fp underflow, not physics.
        assert!(
            death > functional + 50,
            "price {price}: death {} must lag the functional death {}",
            death,
            functional
        );
        // The stock is not consumed by a repair that pays from the flow.
        assert!(
            (w.energy.get() - 1.0).abs() <= 1e-9,
            "price {price}: pool {}",
            w.energy.get()
        );
        assert!(w.integrity.get() <= 1e-12, "death is by the boundary");
    }
}

#[test]
fn no_overpay_the_death_step_is_independent_of_the_stock() {
    // The stock buys the cancellation of the cliff, not time: the repair never
    // overpays into the pool, so its size cannot matter — neither on the
    // frozen curve nor in the fp tail. S=1 and S=40 must die at the same step.
    for price in [500.0, 600.0, 800.0] {
        let mut w1 = world_no_overpay(price, 1.0);
        let mut w40 = world_no_overpay(price, 40.0);
        let mut d1 = 0;
        let mut d40 = 0;
        for _ in 0..2000 {
            w1.step();
            w40.step();
            if d1 == 0 && !w1.alive() {
                d1 = w1.step;
            }
            if d40 == 0 && !w40.alive() {
                d40 = w40.step;
            }
            if d1 > 0 && d40 > 0 {
                break;
            }
        }
        assert!(
            (d1 as i64 - d40 as i64).abs() <= 2,
            "price {price}: S=1 died at {}, S=40 at {}",
            d1,
            d40
        );
    }
}

#[test]
fn no_overpay_below_the_threshold_the_world_still_holds() {
    // The stock does not move the threshold from below either: price 300 is
    // fully repairable, the boundary holds, the surplus accumulates over the
    // stock at 0.5 per step — same as the world without a stock.
    let mut w = world_no_overpay(300.0, 1.0);
    let t = run_track(&mut w, HORIZON);
    assert!(t.alive && t.death == 0, "price 300 must hold, died at {}", t.death);
    assert!(w.integrity.get() >= 0.999);
    assert!((w.energy.get() - (1.0 + 0.5 * HORIZON as f64)).abs() <= 10.0,
        "pool is {}", w.energy.get());
}

#[test]
fn overpay_storage_the_stock_buys_steps_linearly() {
    // The contrast the prereg froze: a repair drawing on the stored pool pays
    // the full price of the wear every step (3.0) against an income of 2.0 —
    // the pool drains at 1.0 per step and the world dies when it hits zero.
    // Time is bought in proportion to the stock, and the boundary itself never
    // eroded.
    for (stock, expect) in [(40.0, 40), (20.0, 20)] {
        let mut w = world_overpay_storage(600.0, stock);
        let mut min_q = f64::INFINITY;
        let mut death = 0;
        for _ in 0..HORIZON {
            let r = w.step();
            assert!(w.verify(1e-9).is_ok());
            min_q = min_q.min(w.integrity.get());
            if !w.alive() {
                death = w.step;
                break;
            }
            assert!(r.energy_spent <= 3.0 + 1e-9);
        }
        assert!(!w.alive(), "stock {stock} must be drained");
        assert!(
            (death as f64 - expect as f64).abs() <= 1.0,
            "stock {stock}: died at {death}, storage arithmetic says {expect}"
        );
        assert!(min_q >= 0.999, "the boundary never eroded: {min_q}");
        assert!(w.energy.get() <= 1e-9, "the pool was drained, not preserved: {}", w.energy.get());
    }
}

/// Arm A, the external-maintenance positive control (DESIGN §6 arm A,
/// PREREG-CW2-ARMS addendum): the boundary is maintained by an **external
/// payer** — the kinetics and the price are unchanged, but the payment comes
/// from the environment store, and the internal pool and flow never pay.
fn world_external_payer(price: f64) -> World {
    let mut s = base_setup();
    let mut rep = BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid");
    rep.pays_externally = true;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}


#[test]
fn arm_a_subsidy_holds_but_degrades_to_the_inflow_fixed_point() {
    // Arm A (PREREG-CW2-ARMS addendum), price 300, measured honestly. The
    // environment buffer (200) covers the full price for a while; when it
    // runs dry the repair lives on the uptake leftovers and the world settles
    // toward the equilibrium q_eq = 1 - price/400 = 0.25, never dying.
    // Survival matches
    // the closed twin (also alive at the horizon); the boundary quality does
    // not (twin holds q = 1.0): the measurement system can tell external
    // sustenance from internal closure by the boundary level alone.
    let mut w = world_external_payer(300.0);
    for _ in 0..HORIZON {
        w.step();
        assert!(w.verify(1e-9).is_ok(), "ledger must close every step");
        if !w.alive() {
            break;
        }
    }
    assert!(w.alive(), "an external payer at price 300 must hold, died at {}", w.step);
    // The transient, not yet the equilibrium: below the threshold the subsidy
    // holds an equilibrium q_eq = 1 - price/400 = 0.25 (from
    // wear = (inflow - uptake)/price), approached with factor 1 - 2/price;
    // at the horizon the frozen transient sits at 0.3145.
    assert!(
        (0.310..=0.320).contains(&w.integrity.get()),
        "q at the horizon is {}, the frozen transient of q_eq = 0.25 says [0.310, 0.320]",
        w.integrity.get()
    );
    assert!(w.energy.get() > 0.0, "the world keeps eating: pool {}", w.energy.get());

    let mut twin = world_closed(300.0);
    for _ in 0..HORIZON {
        twin.step();
    }
    assert!(twin.alive());
    assert!(twin.integrity.get() >= 0.999, "the twin holds the boundary at 1.0");
    assert!(
        twin.integrity.get() - w.integrity.get() > 0.6,
        "the twin (q = 1.0) and the subsidised world (transient 0.3145) must differ: \
         external sustenance is visible in the boundary level"
    );
}

#[test]
fn arm_a_above_threshold_the_threshold_vanishes_entirely() {
    // The frozen P-A2 predicted death in [230, 320] when the external source
    // ran dry. Measured: no death at all. Once the buffer is exhausted the
    // wear clamps at zero and the fresh inflow pays for a minimal boundary
    // every step: the fixed point q* = inflow/(price + inflow) = 2/602. The
    // closed twin at the same price dies the cliff at step 1 -- the external
    // payer does not move the threshold, it removes it.
    let mut twin = world_closed(600.0);
    let t = run_track(&mut twin, 10);
    assert!(!t.alive && t.death == 1, "the closed twin must die the cliff at step 1");

    let mut w = world_external_payer(600.0);
    for _ in 0..HORIZON {
        w.step();
        assert!(w.verify(1e-9).is_ok());
        assert!(w.alive(), "the subsidised world must not die: died at {}", w.step);
    }
    let qstar = INCOME / (600.0 + INCOME);
    assert!(
        (w.integrity.get() - qstar).abs() <= 1e-9,
        "q at the horizon is {}, the inflow fixed point is {}",
        w.integrity.get(),
        qstar
    );
    assert!(w.env_energy.get() <= 1e-9, "the payer spends the whole fresh inflow");
}
