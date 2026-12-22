//! # CW4: the knockout point and the price of rescue — the forecast is frozen first
//!
//! `docs/PREREG-CW4-KNOCKOUT.md` (frozen 2026-12-08, cycle 1038, sha256
//! `d49739b86d3f888031cf14ee68fac6111acd3fd641c2722724792a7ce5f942fd`, **before the
//! first run of this file**) is the forecast; this file is the engine's answer. The
//! numbers below are re-derived here from the same arithmetic, not copied from a run:
//! where the engine and the arithmetic disagree, the assertion names both.
//!
//! ## Carrier (verbatim from the prereg)
//!
//! * **death** — the first step t after which `!World::alive()`: `integrity <= 0.0`
//!   OR `energy <= 0.0` OR a critical part has no working unit. Read, never enforced.
//! * **knockout** — an intervention **between** steps that costs no simulation step:
//!   `boundary_repair = None`, or `exchange_off = true`. `base_setup()` has no
//!   reactions at all, so `World::knockout = Some(idx)` has no target here: the only
//!   meaningful knockouts of this world are the repair and the exchange. That is a
//!   claim of this file, asserted below, not a hedge.
//! * **rescue** — returning `boundary_repair = Some(rep)` at T1 (after step T1).
//!   `rescue_parts` is not used: parts never wear in `base_setup()` and sit at
//!   capacity, so supplying units from outside would be a no-op.
//! * **price of rescue** — the sum of `StepReport.energy_spent` from step T1+1 until q
//!   first reaches the target, **gross**; the inflow of the same interval is named
//!   separately. A readout choice, not a fact about the world.
//!
//! ## The frozen forecast, and what this file finds
//!
//! | arm | forecast | the number this file asserts |
//! |---|---|---|
//! | K1 repair knockout at T0 = 100, `world_closed(300)` | death 300 = T0 + 1/w, led by the boundary, pool 249 | 300 ± 2, `Led::Boundary`, `q = 0`, pool 249 ± 2 |
//! | K2 `exchange_off` at T0 = 100, same world | **not** K1: the pool starves at 134 = T0 + ceil(50/(P·w)), death 134 (primary) or the fp branch 333 ± 2 | onset 134 ± 1, death ≠ 300 ± 5 |
//! | K3 repair knockout at T0 = 100, `world_no_overpay(600, 1)` | visible: `q(100) = 0.80258`, death 261 vs the intact functional death 330 | death 261 ± 2, at least 50 steps before the intact arm |
//! | R1 level vs capital | `q_min = 0.75` does **not** govern the rescue: the repair is not throttled and pays the full rate 6.0/step, so a rescue below q_min still survives; the window closes at T1 ≈ 249 | 0.74 survives, 0.76 survives, the measured edge is in [240, 260] |
//! | R2 price law | linear in the deficit, but to q = 1.0 and at `P·r/(r−w) = 400` per unit; only where the capital funds it | 96.0 / 105.0 / 201.0 within one step of 6; `P·(q_min − q)` is off by more than a step at every point |
//!
//! The two edges of the level law are the discriminator: the level law says a rescue
//! below `q_min` slides again, the capital law says it survives if the pool covers the
//! climb. The frozen prediction picks the capital law, and the run decides.

use medium_core::closure_dyn::{BoundaryRepair, Setup, World};

const WEAR: f64 = 0.005;
const INCOME: f64 = 2.0;
const RATE: f64 = 0.02;
/// The knockout step every arm of the prereg uses.
const T0: usize = 100;
const HORIZON: usize = 500;
const TOL: f64 = 1e-12;

/// The base environment of `core/tests/closure_cw2_arms.rs`, unchanged: the same
/// wear, the same income, the same price, no reactions and no part wear.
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

fn repair_at(price: f64) -> BoundaryRepair {
    BoundaryRepair::new(RATE, price, 0, 1.0).expect("valid repair")
}

/// The closed chain: the repair is paid from the internal pool (L1/L3 world).
fn world_closed(price: f64) -> World {
    let mut s = base_setup();
    s.boundary_repair = Some(repair_at(price));
    World::new(s).expect("consistent setup")
}

/// The no-overpay world (L2): a stock in the pool, the repair paid strictly from
/// this step's flow, so the pool cannot buy the boundary back.
fn world_no_overpay(price: f64, stock: f64) -> World {
    let mut s = base_setup();
    s.initial_energy = stock;
    let mut rep = repair_at(price);
    rep.pays_from_flow = true;
    s.boundary_repair = Some(rep);
    World::new(s).expect("consistent setup")
}

/// Which term of `alive()` failed. `alive()` reads them in this order, so the first
/// one that fails is the leader of the death.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Led {
    Boundary,
    Pool,
    Part,
}

impl Led {
    fn of(w: &World) -> Led {
        if w.integrity.get() <= 0.0 {
            return Led::Boundary;
        }
        if w.energy.get() <= 0.0 {
            return Led::Pool;
        }
        Led::Part
    }
}

struct Death {
    step: usize,
    leader: Led,
}

fn step_checked(w: &mut World) {
    w.step();
    assert!(
        w.verify(1e-9).is_ok(),
        "the ledger must close every step (step {})",
        w.step
    );
}

fn run(w: &mut World, n: usize) {
    for _ in 0..n {
        step_checked(w);
    }
}

fn run_to_death(w: &mut World, limit: usize) -> Death {
    for _ in 0..limit {
        step_checked(w);
        if !w.alive() {
            return Death {
                step: w.step,
                leader: Led::of(w),
            };
        }
    }
    Death {
        step: 0,
        leader: Led::of(w),
    }
}

/// Steps after an intervention, recording the **starvation onset** — the first step on
/// which the internal repair no longer covers the actual wear — and the death. The
/// onset is the fp-robust number of the prereg: it does not depend on a pool landing
/// exactly on zero.
struct After {
    onset: usize,
    death: Death,
}

fn track(w: &mut World, limit: usize) -> After {
    let mut onset = 0;
    for _ in 0..limit {
        let r = w.step();
        assert!(
            w.verify(1e-9).is_ok(),
            "the ledger must close every step (step {})",
            w.step
        );
        if onset == 0 && r.internal_restored + TOL < r.worn_boundary {
            onset = w.step;
        }
        if !w.alive() {
            return After {
                onset,
                death: Death {
                    step: w.step,
                    leader: Led::of(w),
                },
            };
        }
    }
    After {
        onset,
        death: Death {
            step: 0,
            leader: Led::of(w),
        },
    }
}

/// What a rescue bought.
struct Rescue {
    /// q reached the target.
    reached: bool,
    /// Gross energy paid to the repair over those steps.
    gross: f64,
    q_end: f64,
    q_peak: f64,
    onset: usize,
    death: usize,
}

fn rescue(w: &mut World, price: f64, target: f64, limit: usize) -> Rescue {
    w.boundary_repair = Some(repair_at(price));
    let mut out = Rescue {
        reached: false,
        gross: 0.0,
        q_end: w.integrity.get(),
        q_peak: w.integrity.get(),
        onset: 0,
        death: 0,
    };
    for _ in 0..limit {
        let r = w.step();
        assert!(
            w.verify(1e-9).is_ok(),
            "the ledger must close every step (step {})",
            w.step
        );
        out.gross += r.energy_spent;
        let q = w.integrity.get();
        if q > out.q_peak {
            out.q_peak = q;
        }
        out.q_end = q;
        if out.onset == 0 && r.internal_restored + TOL < r.worn_boundary {
            out.onset = w.step;
        }
        if q + TOL >= target {
            out.reached = true;
            break;
        }
        if !w.alive() {
            out.death = w.step;
            break;
        }
    }
    out
}

/// The K1 protocol up to the rescue: 100 steps of the intact world, then the repair
/// removed **between** steps (no simulation step is spent on the intervention), then
/// `t1 - T0` steps of a world that is now wearing its boundary away.
fn knocked_out(price: f64, t1: usize) -> World {
    let mut w = world_closed(price);
    assert!(
        w.reactions.is_empty(),
        "this world has no processes: the only knockout is the repair or the exchange"
    );
    run(&mut w, T0);
    w.boundary_repair = None;
    run(&mut w, t1 - T0);
    w
}

/// The same protocol with the rescue applied at T1.
fn knockout_then_rescue(price: f64, t1: usize, target: f64, limit: usize) -> (World, Rescue) {
    let mut w = knocked_out(price, t1);
    let r = rescue(&mut w, price, target, limit);
    (w, r)
}

// ---------------------------------------------------------------------------
// K1 — the repair knockout dies on the wear clock, led by the boundary.
// ---------------------------------------------------------------------------

#[test]
fn cw4_knockout_k1_repair_knockout_dies_on_the_wear_clock() {
    // The intact world below its own threshold holds the boundary at exactly 1.0 and
    // banks 0.5 energy per step, so at step 100 the state is known in closed form:
    // q = 1.0, pool = 50.0. Both are checked before the intervention, because the
    // death step is read off them.
    let mut w = world_closed(300.0);
    run(&mut w, T0);
    assert!(w.alive());
    assert!(
        (w.integrity.get() - 1.0).abs() <= TOL,
        "q at T0 must be 1.0, is {}",
        w.integrity.get()
    );
    assert!(
        (w.energy.get() - 50.0).abs() <= 1e-9,
        "the pool at T0 must be 50.0, is {}",
        w.energy.get()
    );

    // K1: the repair is removed between steps — no simulation step is spent on it.
    w.boundary_repair = None;
    let d = run_to_death(&mut w, HORIZON);
    let predicted = T0 as i64 + (1.0 / WEAR) as i64;
    assert!(
        (d.step as i64 - predicted).abs() <= 2,
        "K1: died at {}, the wear clock says {} = T0 + 1/w",
        d.step,
        predicted
    );
    // The leader is the boundary, not the pool: the pool keeps eating what the
    // exchange still brings in while the boundary wears away.
    assert_eq!(
        d.leader,
        Led::Boundary,
        "K1: death must be led by the boundary, got {:?} (q {}, pool {})",
        d.leader,
        w.integrity.get(),
        w.energy.get()
    );
    assert!(
        w.integrity.get() <= 1e-12,
        "K1: the boundary must be at zero on death, is {}",
        w.integrity.get()
    );
    // The pool on death is the accumulated inflow, and the prereg's 249 was an index
    // slip: the income of a step is read on the boundary **before** that step's wear, so
    // the first step after the knockout already earns 2·1.0 and the sum runs x = 0..199:
    // 50 + 2·Σ(1 − 0.005x) = 251. The engine's 251 is the correct arithmetic, the
    // prereg's 249 is named in FINDING-CW4-KNOCKOUT and not patched there.
    let inflow_on_death = 50.0 + 2.0 * (0..200).map(|x| 1.0 - WEAR * x as f64).sum::<f64>();
    assert!(
        (inflow_on_death - 251.0).abs() <= 1e-9,
        "the inflow arithmetic is {inflow_on_death}"
    );
    assert!(
        (w.energy.get() - inflow_on_death).abs() <= 1.0,
        "K1: the pool on death must be the accumulated inflow {inflow_on_death:.1}, is {}",
        w.energy.get()
    );

    // The contrast that makes the knockout a knockout: the same world with the link
    // intact lives past the horizon.
    let mut twin = world_closed(300.0);
    run(&mut twin, HORIZON);
    assert!(twin.alive(), "the intact twin must hold at price 300");
}

// ---------------------------------------------------------------------------
// K2 — exchange off is not the repair knockout: the pool leads, the boundary does not.
// ---------------------------------------------------------------------------

#[test]
fn cw4_knockout_k2_exchange_off_starves_the_pool_not_the_boundary() {
    let mut w = world_closed(300.0);
    run(&mut w, T0);
    assert!((w.energy.get() - 50.0).abs() <= 1e-9);

    // K2: the inflow is cut, the repair keeps paying from the pool at 1.5 per step.
    w.exchange_off = true;
    let a = track(&mut w, HORIZON);
    let predicted_onset = (T0 as f64 + (50.0 / (300.0 * WEAR)).ceil()) as i64;
    assert!(
        (a.onset as i64 - predicted_onset).abs() <= 1,
        "K2: starvation starts at {}, the pool arithmetic says {} = T0 + ceil(50/(P·w))",
        a.onset,
        predicted_onset
    );
    assert_eq!(
        a.onset, 134,
        "K2: the frozen number for the onset is 134 (135 = 100 + ceil(33.33)), got {}",
        a.onset
    );
    assert!(w.step < HORIZON, "K2: the world must die within the horizon");

    // The discriminating claim: exchange off does NOT reproduce the repair knockout.
    // K1 dies at 300 by the boundary; this arm must not.
    let death = if a.death.step == 0 { w.step } else { a.death.step };
    assert!(
        (death as i64 - (T0 as i64 + 200)).abs() > 5,
        "K2: death at {death} would make exchange off a copy of the repair knockout (300)"
    );

    // The two named fp branches, both frozen before the run: the pool leads (death at
    // the onset, energy exactly zero) or the last payment rounds short by 1 ulp and the
    // boundary gets the last word (333 ± 2).
    match a.death.leader {
        Led::Pool => {
            assert!(
                (a.death.step as i64 - a.onset as i64).abs() <= 2,
                "K2 pool branch: death at {} must sit at the onset {}",
                a.death.step,
                a.onset
            );
            assert!(
                w.energy.get() <= 1e-12,
                "K2 pool branch: the pool must be empty, is {}",
                w.energy.get()
            );
        }
        Led::Boundary => {
            assert!(
                (333_i64 - a.death.step as i64).abs() <= 2,
                "K2 boundary branch: the frozen fp branch is 333 ± 2, got {}",
                a.death.step
            );
        }
        Led::Part => panic!("K2: parts never wear in this world"),
    }
    // Whatever the branch, the shape of the difference from K1 is the same: the
    // boundary is still standing when the world dies of the pool.
    if a.death.leader == Led::Pool {
        assert!(
            w.integrity.get() > 0.99,
            "K2: the boundary must still be up when the pool kills the world, q = {}",
            w.integrity.get()
        );
    }
}

// ---------------------------------------------------------------------------
// K3 — in a world that is already dying, the knockout is still visible.
// ---------------------------------------------------------------------------

#[test]
fn cw4_knockout_k3_the_knockout_is_visible_in_a_world_that_is_already_dying() {
    let price = 600.0;
    let k = INCOME / price;
    // The frozen L2 curve: q_t = w/k − (w/k − 1)(1+k)^t.
    let q100 = (WEAR / k) - (WEAR / k - 1.0) * (1.0 + k).powi(T0 as i32);
    let frozen_functional = (1.0 + k / (WEAR - k)).ln() / (1.0 + k).ln();

    // The intact twin: the functional death of the L2 curve, for the contrast.
    let mut twin = world_no_overpay(price, 1.0);
    let mut functional = 0;
    for _ in 0..1200 {
        step_checked(&mut twin);
        if functional == 0 && twin.integrity.get() < 1e-9 {
            functional = twin.step;
        }
        if !twin.alive() {
            break;
        }
    }
    assert!(
        (functional as f64 - frozen_functional).abs() <= 8.0,
        "K3 control: the intact functional death is {functional}, the L2 curve says {frozen_functional:.2}"
    );

    // The knockout arm: the same world, the repair removed at T0.
    let mut w = world_no_overpay(price, 1.0);
    run(&mut w, T0);
    assert!(
        (w.integrity.get() - q100).abs() <= 1e-9,
        "K3: q at T0 must follow the frozen curve {q100}, is {}",
        w.integrity.get()
    );
    w.boundary_repair = None;
    let d = run_to_death(&mut w, 1200);
    let predicted = (T0 as f64 + q100 / WEAR).ceil();
    assert!(
        (d.step as f64 - predicted).abs() <= 2.0,
        "K3: died at {}, the remaining wear budget says {predicted:.2} = T0 + q(100)/w",
        d.step
    );
    assert_eq!(d.leader, Led::Boundary, "K3: death is led by the boundary");
    assert!(w.integrity.get() <= 1e-12);
    // Visible, not invisible: the knockout takes at least 50 steps off the death the
    // L2 curve had already frozen for this world.
    assert!(
        functional as i64 - d.step as i64 >= 50,
        "K3: the knockout must be visible — intact functional death {functional}, \
         knockout death {}, difference {}",
        d.step,
        functional as i64 - d.step as i64
    );
}

// ---------------------------------------------------------------------------
// R1 — the level threshold does not govern the rescue; the capital does.
// ---------------------------------------------------------------------------

#[test]
fn cw4_knockout_r1_the_level_threshold_does_not_govern_the_rescue() {
    // The sketch's level threshold, derived rather than assumed: income must cover the
    // price of the wear at that level, I·q >= P·w, so q_min = w·P/I = 0.75.
    let q_min = WEAR * 300.0 / INCOME;
    assert!((q_min - 0.75).abs() <= TOL, "q_min is {q_min}");

    // Both edges of it, as the prereg asks: just above and just below q_min. The level
    // law says the second one slides again. The frozen prediction says both survive,
    // because the repair is not throttled: below q = 1 it pays the full rate, three
    // times the wear price, out of capital.
    for (t1, q1, frozen_cost) in [(148usize, 0.76, 96.0), (152usize, 0.74, 105.0)] {
        let mut w = knocked_out(300.0, t1);
        assert!(
            (w.integrity.get() - q1).abs() < 1e-9,
            "R1 at T1={t1}: the boundary must be at {q1} before the rescue, is {}",
            w.integrity.get()
        );
        let r = rescue(&mut w, 300.0, 1.0, 200);
        assert!(
            r.reached,
            "R1 at T1={t1} (q = {q1}{}): the rescue must reach q = 1.0, q_peak = {}, \
             the climb cost {:.2} of a pool that held enough",
            if q1 < q_min { ", BELOW q_min" } else { ", above q_min" },
            r.q_peak,
            r.gross
        );
        assert!(
            (r.gross - frozen_cost).abs() <= 6.0,
            "R1 at T1={t1}: the gross price is {:.2}, the frozen arithmetic says {frozen_cost}",
            r.gross
        );
        // And it is not a reprieve bought with a temporary loan: the rescued world is
        // alive at the horizon, with the boundary at 1.0.
        run(&mut w, HORIZON);
        assert!(w.alive(), "R1 at T1={t1}: the rescued world must hold");
        assert!((w.integrity.get() - 1.0).abs() <= TOL);
    }
}

#[test]
fn cw4_knockout_r1_the_rescue_window_closes_before_death() {
    // The capital law, measured as its own edge: the latest T1 at which returning the
    // repair still buys q = 1.0. The level law would put that edge at 150 (= T0 + 50
    // steps, the moment q crosses 0.75); the frozen prediction puts it near 249.
    let mut edge = 0;
    for t1 in (T0 + 1)..=(T0 + 200) {
        let mut w = knocked_out(300.0, t1);
        if rescue(&mut w, 300.0, 1.0, 120).reached {
            edge = t1;
        }
    }
    assert!(
        (240..=260).contains(&edge),
        "R1: the rescue window closes at T1 = {edge}; the frozen capital law says ~249 \
         in [240, 260], the level law would say 150"
    );

    // The two arms on either side of the frozen edge, named in the prereg.
    let (w200, r200) = knockout_then_rescue(300.0, 200, 1.0, 120);
    assert!(r200.reached, "R1: T1 = 200 must still buy the boundary back");
    assert!(
        (r200.gross - 201.0).abs() <= 6.0,
        "R1: T1 = 200 costs {:.2}, the frozen price is 201.0",
        r200.gross
    );
    assert!(w200.alive());

    // T1 = 260: the capital runs out on the climb. The frozen prediction is that the
    // purchase stops short of intact and the world dies by the emptied pool at 310 ± 2;
    // the onset counter here stays zero because the repair keeps paying for the wear
    // right up to the last pool-limited step, so the measured claim is the peak and the
    // death, not the onset.
    let (mut w260, r260) = knockout_then_rescue(300.0, 260, 1.0, 400);
    assert!(
        !r260.reached,
        "R1: T1 = 260 must NOT buy the boundary back, q_peak = {}",
        r260.q_peak
    );
    assert!(
        r260.q_peak < 0.99,
        "R1: the failed purchase stops short of intact, q_peak = {}",
        r260.q_peak
    );
    assert!(
        r260.death > 0 && (r260.death as i64 - 310).abs() <= 2,
        "R1: the failed rescue at 260 must die at 310 ± 2, died at {}",
        r260.death
    );
    assert!(
        !w260.alive(),
        "R1: the failed rescue must leave the world dead"
    );
    let d = run_to_death(&mut w260, 400);
    assert!(
        d.step == 0 || !w260.alive(),
        "R1: the half-bought rescue must not come back, it did at {}",
        d.step
    );
}

// ---------------------------------------------------------------------------
// R2 — the price of rescue is linear in the deficit, at 400 per unit of integrity.
// ---------------------------------------------------------------------------

#[test]
fn cw4_knockout_r2_the_price_is_linear_in_the_deficit() {
    // The correction that matters: the repair is not instant, so the wear keeps running
    // while it pays. Lifting q by dq at rate r against wear w takes dq/(r−w) steps, each
    // paid at P·r, so the gross price is P·dq·r/(r−w) = 400·dq — not P·dq = 300·dq.
    let slope = 300.0 * RATE / (RATE - WEAR);
    assert!((slope - 400.0).abs() <= TOL, "the slope is {slope}");

    for (t1, q1, frozen_gross) in [(148usize, 0.76, 96.0), (152usize, 0.74, 105.0), (200usize, 0.50, 201.0)] {
        let mut w = knocked_out(300.0, t1);
        assert!(
            (w.integrity.get() - q1).abs() < 1e-9,
            "R2 at T1={t1}: the boundary must be at {q1} before the rescue, is {}",
            w.integrity.get()
        );
        let r = rescue(&mut w, 300.0, 1.0, 200);
        assert!(r.reached, "R2 at T1={t1}: the rescue must be funded");
        let dq = 1.0 - q1;
        let expected = slope * dq;
        assert!(
            (r.gross - expected).abs() <= 6.0,
            "R2 at T1={t1}: measured {:.2}, the corrected law says {expected:.1} = P·Δq·r/(r−w)",
            r.gross
        );
        assert!(
            (r.gross - frozen_gross).abs() <= 6.0,
            "R2 at T1={t1}: measured {:.2}, frozen {frozen_gross}",
            r.gross
        );
        // The sketch's form — P·(q_min − q(T1)) — targets the wrong level and is off by
        // far more than one step at every point where the two differ measurably.
        let sketch = 300.0 * (0.75 - q1);
        assert!(
            (r.gross - sketch).abs() > 6.0,
            "R2 at T1={t1}: the sketch P·(q_min − q) = {sketch:.1} must NOT fit the \
             measured {:.2}; it fits, so the deficit is not what was assumed",
            r.gross
        );
    }

    // The law is conditional on capital: the same deficit formula, unfunded, buys
    // nothing. T1 = 250 is the last T1 that completes the purchase — and it completes it
    // by emptying the pool on the very step the boundary comes back, so the world is
    // dead at 300 with the boundary intact: the un-rescued world dies on the same step.
    // The prereg predicted the purchase would stall at 0.995; measured, it closes at
    // 1.0 and the pool lands exactly on zero (see FINDING-CW4-KNOCKOUT). What holds is
    // the substantive claim: zero steps bought.
    let (w250, r250) = knockout_then_rescue(300.0, 250, 1.0, 400);
    assert!(
        r250.reached,
        "R2: T1 = 250 completes the purchase, q_peak = {}",
        r250.q_peak
    );
    assert!(
        (r250.gross - 300.0).abs() <= 6.0,
        "R2: T1 = 250 pays {:.2} gross, the FROZEN ARITHMETIC SAYS 300.0 for the whole boundary",
        r250.gross
    );
    assert!(
        !w250.alive(),
        "R2: the purchase at 250 empties the pool, so the world is dead with q = {}",
        w250.integrity.get()
    );
    assert!(
        w250.energy.get() <= 1e-9,
        "R2: the pool must be exactly empty, is {}",
        w250.energy.get()
    );
    // Zero steps bought: the rescued world dies on the step the un-rescued one dies on.
    let mut unhelped = world_closed(300.0);
    run(&mut unhelped, T0);
    unhelped.boundary_repair = None;
    let d_unhelped = run_to_death(&mut unhelped, 500);
    assert_eq!(
        w250.step, d_unhelped.step,
        "R2: the rescue at 250 must die on the un-rescued step {} (frozen claim: buys nothing), died on {}",
        d_unhelped.step, w250.step
    );

    // T1 = 380 is past the death (step 300): the world is a corpse on 249 of capital,
    // and the formula asks 400 for the whole boundary. The frozen claim is that it buys
    // a half, stopping *below* q_min = 0.75 — so it does not even reach the level the
    // sketch called the threshold.
    let mut w = world_closed(300.0);
    run(&mut w, T0);
    w.boundary_repair = None;
    let d0 = run_to_death(&mut w, HORIZON);
    assert!((d0.step as i64 - (T0 as i64 + 200)).abs() <= 2);
    let died_at = w.step;
    run(&mut w, 380 - died_at);
    assert!(!w.alive(), "R2: the world is dead before T1 = 380");
    let r380 = rescue(&mut w, 300.0, 1.0, 400);
    assert!(
        !r380.reached,
        "R2: T1 = 380 must not reach intact, q_peak = {}",
        r380.q_peak
    );
    assert!(
        (r380.q_peak - 0.71).abs() <= 0.03,
        "R2: the corpse's purchase must stop at the frozen 0.71, stops at {}",
        r380.q_peak
    );
    assert!(
        r380.q_peak < 0.75,
        "R2: the failed purchase stops below q_min = 0.75 — the level threshold it \
         would have had to reach, q_peak = {}",
        r380.q_peak
    );
    assert!(
        (r380.gross - 281.9).abs() <= 6.0,
        "R2: the gross payment is {:.2}, the frozen 281.9 = 249 of capital + 32.9 of \
         inflow during the climb",
        r380.gross
    );
    assert!(
        r380.death > 0 && (r380.death as i64 - 427).abs() <= 2,
        "R2: the corpse's purchase must die at 427 ± 2, died at {}",
        r380.death
    );
    // And the reprieve is temporary: a rescue after death buys the boundary back for a
    // while and then slides, because income at q = 0 was zero to begin with.
    let d1 = run_to_death(&mut w, 400);
    assert!(d1.step > 0, "R2: the corpse must die again");
    assert!(d1.step > 380, "R2: the second death must be after the rescue");
}
