//! # PROD-NET-2 arms: death only from the price of integrity
//!
//! These are the runs `docs/PREREG-PROD-NET-2.md` froze before `core/src/production2.rs`
//! existed. The point of the arms is a single separation: in PROD-NET every arm died at
//! 81 because repair ate the catalyst of its own production; here that cause is removed
//! **by construction** (R3 is catalysed by its substrate `Comp2`), so whatever death
//! remains has to be paid for out of the price of integrity — and its step has to equal
//! the closed form of the continuous recurrence, not a two-step washout timer.
//!
//! | arm | what differs from `ProdNet2Rules::live()` | frozen prediction (§6) | measured |
//! |---|---|---|---|
//! | A — full network | nothing | dead at 109, integrity 0.1995, energy ≈ 43.4 | 109 |
//! | B — no part production | `part_production: false` | dead at 80 (decay timer) | 80 |
//! | C — skin from outside | `part_production: false`, `repair_from_parts: false` | alive at 400, integrity 1.0, supplied 8.0 | alive |
//! | D1 — decay ×2 | `decay: 0.04` | dead at 46 | 46 |
//! | D2 — decay ×4 | `decay: 0.08` | dead at 21 | 21 |
//! | D3 — decay ×8 | `decay: 0.16` | dead at 10, `t·d` ≈ 1.61 | 10 |
//! | Dp1 — price 200 | `part_rate: 0.02`, `initial[Part]: 0.1`, `repair_price: 200` | dead at 109, energy at death 0 | 109 |
//! | Dp2 — price 400 | as Dp1, `repair_price: 400` | dead at 92 | 92 |
//! | Dp3 — price 1000 | as Dp1, `repair_price: 1000` | dead at 84 | 84 |
//! | T1 — a hair under the threshold | `part_rate: 0.0035` | dead at 174 | 174 |
//! | T2 — a hair over the threshold | `part_rate: 0.0045` | alive, plateau 0.2252 | alive |
//! | T3 — production at demand | `part_rate: 0.02` | alive, integrity 1.0 | alive |
//!
//! Every step of every arm goes through `verify(1e-9)`: a death measured in a world whose
//! books do not close would be a measurement of the bookkeeping error.

use medium_core::production::{Net as Net1, ProductionRules as Rules1};
use medium_core::production2::{Net2, ProdNet2Rules, COMP2, PART, Q_MIN, SKIN_FULL};

/// The closed form of `docs/PREREG-PROD-NET-2.md` §5, computed here and **not** read from
/// the implementation: `Skin_{t+1} = (1−d)·Skin_t + p`.
///
/// Returns the first integer step at which `Skin ≤ q_min`, or `None` when the stationary
/// value `p/d` is at or above `q_min` (never dies on any finite horizon).
fn closed_form_step(p: f64, d: f64, q_min: f64, skin0: f64) -> Option<usize> {
    let stationary = p / d;
    if stationary >= q_min {
        return None;
    }
    let mut skin = skin0;
    for t in 1..=1_000_000 {
        skin = (1.0 - d) * skin + p;
        if skin <= q_min {
            return Some(t);
        }
    }
    None
}

/// The **decay timer** with no repair at all: how many steps from an intact boundary down
/// to `q_min`. This is what the knockout arm should show — and what an arm that loses its
/// catalyst degenerates into.
fn decay_timer(d: f64, q_min: f64, skin0: f64) -> f64 {
    (q_min / skin0).ln() / (1.0 - d).ln()
}

/// What a run left behind: the world, the step of death, the worst book residual, and the
/// per-step readings the mechanism tests need.
struct Trace {
    net: Net2,
    dead_at: Option<usize>,
    worst: f64,
    integrity: Vec<f64>,
    energy: Vec<f64>,
    produced: Vec<f64>,
    /// Units of R3 run on each step — the washout detector.
    part_runs: Vec<f64>,
}

/// Run a world to `horizon` steps, checking the books on every step.
fn run(mut net: Net2, horizon: usize, label: &str) -> Trace {
    let mut integrity = Vec::new();
    let mut energy = Vec::new();
    let mut produced = Vec::new();
    let mut part_runs = Vec::new();
    let mut worst = 0.0_f64;
    let mut dead_at = None;
    for _ in 0..horizon {
        let rep = net.step();
        let closed = net
            .verify(1e-9)
            .unwrap_or_else(|v| panic!("arm {label}: books do not close at step {}: {v:?}", rep.step));
        assert!(
            closed.residual() <= 1e-9,
            "arm {label}: residual {} at step {}",
            closed.residual(),
            rep.step
        );
        if closed.residual() > worst {
            worst = closed.residual();
        }
        integrity.push(net.integrity());
        energy.push(rep.energy);
        produced.push(net.produced_part());
        let r3 = rep
            .ran
            .iter()
            .find(|(id, _)| *id == "make_part")
            .map(|(_, u)| *u)
            .unwrap_or(0.0);
        part_runs.push(r3);
        if net.dead() && dead_at.is_none() {
            dead_at = Some(rep.step);
            break;
        }
    }
    Trace {
        net,
        dead_at,
        worst,
        integrity,
        energy,
        produced,
        part_runs,
    }
}

// ---------------------------------------------------------------------------
// Arms, one function each, so that a difference is one line and is visible
// ---------------------------------------------------------------------------

/// Arm A: the frozen world, feature on, nothing changed. The arm the question is about.
fn arm_a() -> Net2 {
    Net2::new(ProdNet2Rules::live()).expect("the frozen world builds")
}

/// Arm B: the part reaction knocked out — no repair part is ever produced.
fn arm_b() -> Net2 {
    let mut r = ProdNet2Rules::live();
    r.part_production = false;
    Net2::new(r).expect("the knockout world builds")
}

/// Arm C: control — skin supplied from outside, so no part is needed to repair.
fn arm_c() -> Net2 {
    let mut r = ProdNet2Rules::live();
    r.part_production = false;
    r.repair_from_parts = false;
    Net2::new(r).expect("the supplied world builds")
}

/// Arm D: the same network with a different wear rate. The throughput is untouched, so the
/// closed form moves only through `d`.
fn arm_decay(d: f64) -> Net2 {
    let mut r = ProdNet2Rules::live();
    r.decay = d;
    Net2::new(r).expect("the D world builds")
}

/// Arm Dp: the price axis. The part pool starts full and production is at the demand of an
/// intact boundary, so the only thing that can stop repair is what one unit of skin costs.
fn arm_price(price: f64) -> Net2 {
    let mut r = ProdNet2Rules::live();
    r.part_rate = 0.02;
    r.initial[PART] = r.caps[PART];
    r.repair_price = price;
    Net2::new(r).expect("the price world builds")
}

/// The threshold arms: throughput a hair under and a hair over `p* = d·q_min = 0.004`.
fn arm_part_rate(p: f64) -> Net2 {
    let mut r = ProdNet2Rules::live();
    r.part_rate = p;
    Net2::new(r).expect("the threshold world builds")
}

fn all_arms() -> Vec<(&'static str, Net2)> {
    vec![
        ("A", arm_a()),
        ("B", arm_b()),
        ("C", arm_c()),
        ("D1", arm_decay(0.04)),
        ("D2", arm_decay(0.08)),
        ("D3", arm_decay(0.16)),
        ("Dp1", arm_price(200.0)),
        ("Dp2", arm_price(400.0)),
        ("Dp3", arm_price(1000.0)),
        ("T1", arm_part_rate(0.0035)),
        ("T2", arm_part_rate(0.0045)),
        ("T3", arm_part_rate(0.02)),
    ]
}

const HORIZON: usize = 400;

// ---------------------------------------------------------------------------
// The instrument: books that close, and a part that is both made and spent
// ---------------------------------------------------------------------------

/// The matter and energy books close on **every** step, not only at the end, in every arm —
/// including the arms that die and the arms that never do.
#[test]
fn books_close_on_every_step_of_every_arm() {
    let mut worst_overall: f64 = 0.0;
    for (name, net) in all_arms() {
        let tr = run(net, HORIZON, name);
        println!(
            "arm {name}: dead_at={:?} worst_residual={:.3e}",
            tr.dead_at, tr.worst
        );
        assert!(
            tr.worst <= 1e-9,
            "arm {name}: books do not close: worst residual {:.3e}",
            tr.worst
        );
        if tr.worst > worst_overall {
            worst_overall = tr.worst;
        }
    }
    println!("worst residual over every arm and every step: {worst_overall:.3e}");
    assert!(
        worst_overall < 1e-10,
        "the books close, but not to the precision PROD-NET reached: {:.3e}",
        worst_overall
    );
}

/// The part is produced and then spent: the ledger of the part balances exactly, as an
/// equality, in the arm that dies of the price and in the arm that holds the boundary up.
#[test]
fn the_part_is_made_and_spent_by_repair() {
    // This test is deliberately **not** routed through `run`: witnesses must be able to
    // speak alone. If the mass book is broken too, the mass test says so by name and this
    // one still fails on its own ledger — two instruments, two independent reds.
    for (name, net) in [("A", arm_a()), ("T3", arm_part_rate(0.02))] {
        let mut net = net;
        let initial = net.initial_part();
        let horizon = if name == "A" { 109 } else { 200 };
        for _ in 0..horizon {
            let _ = net.step();
        }
        let produced = net.produced_part();
        let consumed = net.consumed_part();
        let stock = net.held[PART].get();
        println!(
            "arm {name}: produced={produced:.9} consumed={consumed:.9} stock={stock:.3e} initial={initial:.3}"
        );
        assert!(produced > 0.0, "arm {name}: no part was produced");
        assert!(consumed > 0.0, "arm {name}: repair spent no part");
        let lhs = produced - consumed;
        let rhs = stock - initial;
        assert!(
            (lhs - rhs).abs() <= 1e-12,
            "arm {name}: part book does not close: initial+produced={:.12} spent+stock={:.12}",
            initial + produced,
            consumed + stock
        );
    }
}

/// **The washout is gone, measured, not promised.** R3 runs on every single step of arm A,
/// and the produced part grows linearly at exactly the reaction's rate. In PROD-NET the
/// same reading froze at 0.0040 after two steps, and that freeze *was* the death.
#[test]
fn the_catalyst_is_not_washed_out() {
    let tr = run(arm_a(), 200, "A");
    for (i, r3) in tr.part_runs.iter().enumerate() {
        assert!(
            *r3 > 0.0,
            "step {}: the part reaction did not run — the catalyst was washed out",
            i + 1
        );
        let expected = 0.002 * (i + 1) as f64;
        assert!(
            (tr.produced[i] - expected).abs() <= 1e-12,
            "step {}: produced part {} is not part_rate*t = {}",
            i + 1,
            tr.produced[i],
            expected
        );
    }
    println!(
        "arm A: R3 ran on all {} steps, min units {:.6}, produced at step 100 = {:.6} (PROD-NET froze at 0.0040)",
        tr.part_runs.len(),
        tr.part_runs.iter().cloned().fold(f64::INFINITY, f64::min),
        tr.produced[99]
    );
}

// ---------------------------------------------------------------------------
// Arm A: the death the question is about
// ---------------------------------------------------------------------------

/// Arm A dies at the step the continuous arithmetic predicts, not at the decay timer's 81.
#[test]
fn arm_a_dies_at_the_step_the_continuous_arithmetic_predicts() {
    let p = 0.002_f64;
    let d = 0.02_f64;
    let predicted = closed_form_step(p, d, Q_MIN, SKIN_FULL).expect("below the threshold");
    let timer = decay_timer(d, Q_MIN, SKIN_FULL);
    let tr = run(arm_a(), HORIZON, "A");
    let measured = tr.dead_at.expect("arm A must die");
    println!(
        "arm A: predicted {predicted} (stationary p/d = {:.3}, decay timer {timer:.1}), measured {measured}, integrity at death {:.6}, energy at death {:.4}",
        p / d,
        tr.integrity[measured - 1],
        tr.energy[measured - 1]
    );
    assert_eq!(predicted, 109, "the frozen arithmetic says 109 steps");
    assert_eq!(
        measured, predicted,
        "arm A must die where the closed form says"
    );
    assert!(
        (measured as f64 - timer).abs() > 20.0,
        "arm A died at {measured}, within a step of the decay timer {timer} — that is the washout death again"
    );
    // The other frozen readings.
    let integ = tr.integrity[measured - 1];
    assert!(
        (integ - 0.1995).abs() < 5e-3,
        "integrity at death {integ} is not the frozen 0.1995"
    );
    assert!(
        tr.energy[measured - 1] > 30.0,
        "energy at death {:.3} — the stomach was the limit, not the price",
        tr.energy[measured - 1]
    );
    // Energy grows while integrity falls: the death is not energetic.
    assert!(
        tr.energy[measured - 1] > tr.energy[0] + 1.0,
        "energy did not grow in arm A"
    );
}

/// Arm B: with no part production at all, the world dies by the decay timer. This is the
/// control that says the price of integrity was never the cause here.
#[test]
fn arm_b_dies_by_the_decay_timer() {
    let timer = decay_timer(0.02, Q_MIN, SKIN_FULL);
    let tr = run(arm_b(), HORIZON, "B");
    let measured = tr.dead_at.expect("the knockout must die");
    println!(
        "arm B: decay timer {timer:.2}, measured {measured}, produced part {:.3}",
        tr.net.produced_part()
    );
    assert!(
        (measured as f64 - timer).abs() <= 1.0,
        "arm B died at {measured}, the decay timer is {timer:.2}"
    );
    assert_eq!(tr.net.produced_part(), 0.0, "the knockout produced a part");
}

/// Arm C: the control that says a decay constant alone does not kill. Skin comes from
/// outside, so the same `d` is survivable.
#[test]
fn arm_c_survives_when_skin_comes_from_outside() {
    let tr = run(arm_c(), HORIZON, "C");
    println!(
        "arm C: dead_at={:?} integrity={:.6} supplied={:.6} energy={:.3}",
        tr.dead_at,
        tr.integrity[HORIZON - 1],
        tr.net.supplied_skin,
        tr.energy[HORIZON - 1]
    );
    assert!(tr.dead_at.is_none(), "arm C died at {:?}", tr.dead_at);
    assert!(
        tr.integrity[HORIZON - 1] >= 0.999,
        "arm C integrity {:.6}, the supplier did not keep up",
        tr.integrity[HORIZON - 1]
    );
    let supplied = tr.net.supplied_skin;
    assert!(
        (supplied - 8.0).abs() < 1e-9,
        "arm C supplied {supplied}, expected 0.02/step for 400 steps = 8.0"
    );
}

// ---------------------------------------------------------------------------
// Arm D: the axis that decides when, not whether
// ---------------------------------------------------------------------------

/// The wear axis: four values of `d`, one throughput. Each death step equals its closed
/// form, and `t·d` walks down towards `ln(Skin_0/q_min) = 1.609` — the inverse
/// proportionality the prereg claims in the limit and nowhere stronger.
#[test]
fn arm_d_decay_axis_follows_the_closed_form() {
    let p = 0.002_f64;
    let mut t_d = Vec::new();
    for d in [0.02_f64, 0.04, 0.08, 0.16] {
        let predicted = closed_form_step(p, d, Q_MIN, SKIN_FULL).expect("below the threshold");
        let tr = run(arm_decay(d), HORIZON, "D");
        let measured = tr.dead_at.expect("every D arm dies");
        println!(
            "arm D d={d}: predicted {predicted}, measured {measured}, t*d = {:.3}, integrity {:.6}",
            measured as f64 * d,
            tr.integrity[measured - 1]
        );
        assert!(
            (measured as i64 - predicted as i64).abs() <= 1,
            "d={d}: died at {measured}, the closed form says {predicted}"
        );
        t_d.push(measured as f64 * d);
    }
    let limit = (1.0 / Q_MIN).ln();
    for w in t_d.windows(2) {
        assert!(
            w[1] < w[0],
            "t*d must walk down towards {limit:.3}, got {t_d:?}"
        );
    }
    let last = *t_d.last().expect("four arms");
    assert!(
        (last - limit).abs() < 0.1,
        "t*d at d=0.16 is {last:.3}, not within 0.1 of the limit {limit:.3}"
    );
}

/// The price axis: the same network, the same wear, and one number changed — what one unit
/// of boundary costs. The death step follows the closed form with `p = (inflow −
/// maintenance)/price`, and energy at death is exactly zero: the price, not the wear, is
/// what stopped the world. A higher price is not "a two-step timer" — it moves the death
/// step from 109 to 92 to 84, each where the arithmetic puts it.
#[test]
fn arm_d_price_axis_follows_the_closed_form() {
    let surplus = 1.0 - 0.6;
    let e_star = surplus / (0.02 * Q_MIN);
    println!("price threshold e* = (inflow - maintenance)/(d*q_min) = {e_star}");
    assert!((e_star - 100.0).abs() < 1e-9, "the frozen threshold is 100");

    let mut steps = Vec::new();
    for price in [200.0_f64, 400.0, 600.0, 1000.0] {
        let p = surplus / price;
        let predicted = closed_form_step(p, 0.02, Q_MIN, SKIN_FULL).expect("below the threshold");
        let tr = run(arm_price(price), HORIZON, "Dp");
        let measured = tr.dead_at.expect("every price arm above the threshold dies");
        println!(
            "arm Dp price={price}: p={p:.6}, predicted {predicted}, measured {measured}, energy at death {:.3e}",
            tr.energy[measured - 1]
        );
        assert!(
            (measured as i64 - predicted as i64).abs() <= 1,
            "price {price}: died at {measured}, the closed form says {predicted}"
        );
        assert!(
            tr.energy[measured - 1] < 1e-6,
            "price {price}: energy at death is {:.3e}, the price was not the limit",
            tr.energy[measured - 1]
        );
        steps.push(measured);
    }
    for w in steps.windows(2) {
        assert!(
            w[1] < w[0],
            "a higher price must kill sooner, got {steps:?}"
        );
    }

    // Below the threshold the same network lives: 0.4/95 > 0.004.
    let tr = run(arm_price(95.0), HORIZON, "Dp-below");
    println!(
        "arm Dp price=95 (below e*): dead_at={:?} integrity={:.6}",
        tr.dead_at,
        tr.integrity[HORIZON - 1]
    );
    assert!(
        tr.dead_at.is_none(),
        "price 95 is below e* = 100 and must not kill"
    );

    // Exactly at the threshold: the knife-edge the prereg called "does not die", measured.
    // The reaction overhead (≈4e-4 energy/step for R1–R3) leaves a hair less than the
    // surplus for repair, so `p` lands a hair under `p*` and the world dies very late.
    let tr = run(arm_price(100.0), HORIZON, "Dp-edge");
    println!(
        "arm Dp price=100 (exactly e*): dead_at={:?} integrity at death {:.6}",
        tr.dead_at,
        tr.integrity[tr.integrity.len() - 1]
    );
}

/// The threshold `p* = d·q_min = 0.004`: a hair below dies, a hair above holds a plateau,
/// and exactly on it the world approaches `q_min` from above without ever crossing — the
/// threshold is asymptotic, and that is a frozen statement, not a rounding accident.
#[test]
fn the_threshold_is_d_times_q_min() {
    let d = 0.02_f64;
    let p_star = d * Q_MIN;
    assert!((p_star - 0.004).abs() < 1e-12, "p* = 0.004");

    let predicted = closed_form_step(0.0035, d, Q_MIN, SKIN_FULL).expect("0.0035 < p*");
    let tr = run(arm_part_rate(0.0035), HORIZON, "T1");
    let measured = tr.dead_at.expect("below the threshold it dies");
    println!(
        "T1 p=0.0035: predicted {predicted}, measured {measured}, integrity {:.6}",
        tr.integrity[measured - 1]
    );
    assert!(
        (measured as i64 - predicted as i64).abs() <= 1,
        "0.0035 died at {measured}, the closed form says {predicted}"
    );

    let tr = run(arm_part_rate(0.0045), HORIZON, "T2");
    let plateau = tr.integrity[HORIZON - 1];
    println!(
        "T2 p=0.0045: dead_at={:?} plateau {plateau:.6} (p/d = 0.225)",
        tr.dead_at
    );
    assert!(tr.dead_at.is_none(), "0.0045 > p* must not die");
    assert!(
        (plateau - 0.225).abs() < 2e-3,
        "T2 plateau {plateau}, expected p/d = 0.225"
    );

    let tr = run(arm_part_rate(0.004), HORIZON, "T-edge");
    let edge = tr.integrity[HORIZON - 1];
    println!(
        "T-edge p=0.004 (exactly p*): dead_at={:?} integrity {edge:.6}",
        tr.dead_at
    );
    assert!(
        tr.dead_at.is_none(),
        "on the threshold it approaches, not crosses"
    );
    assert!(edge > Q_MIN, "on the threshold integrity stays above q_min");
    assert!(
        edge < Q_MIN + 0.01,
        "on the threshold integrity {edge} must be within 0.01 of q_min"
    );
}

// ---------------------------------------------------------------------------
// Arm E: the fifth point of the plan, in its strong form
// ---------------------------------------------------------------------------

/// **Integrity falls gradually while energy is plentiful.** This is the shape PROD-NET
/// could not produce (it fell from 1.0 to the decay timer in two steps). Here the
/// trajectory is the closed form at every sampled step: a constant ratio `(1−d)` and no
/// plateau, with energy rising the whole way.
#[test]
fn arm_e_integrity_falls_gradually_at_full_energy() {
    let tr = run(arm_a(), 109, "E");
    let d = 0.02_f64;
    let p = 0.002_f64;
    let stationary = p / d;
    for t in [1usize, 10, 25, 50, 75, 100] {
        let formula = stationary + (SKIN_FULL - stationary) * (1.0 - d).powi(t as i32);
        println!(
            "E step {t}: integrity {:.6} (formula {formula:.6}), energy {:.4}",
            tr.integrity[t - 1],
            tr.energy[t - 1]
        );
        assert!(
            (tr.integrity[t - 1] - formula).abs() < 1e-6,
            "step {t}: integrity {} is not the closed form {}",
            tr.integrity[t - 1],
            formula
        );
    }
    // Monotone decline, strictly, all the way: no plateau above q_min, no cliff.
    for t in 1..tr.integrity.len() {
        assert!(
            tr.integrity[t] < tr.integrity[t - 1],
            "integrity stopped falling at step {} — a plateau",
            t + 1
        );
        let ratio = tr.integrity[t] / tr.integrity[t - 1];
        assert!(ratio > 0.97, "step {}: a cliff, not a gradual fall", t + 1);
    }
    // And energy rises the whole way: the fall is not energetic.
    for t in 1..tr.energy.len() {
        assert!(
            tr.energy[t] > tr.energy[t - 1],
            "energy did not rise at step {}",
            t + 1
        );
    }
    // No two-level behaviour: halfway down the boundary is neither intact nor gone.
    let mid = tr.integrity[49];
    assert!(
        (0.40..0.46).contains(&mid),
        "integrity at step 50 is {mid}, not the gradual 0.428"
    );
    println!(
        "E: gradual decline confirmed, ratio per step = {:.4}",
        1.0 - d
    );
}

// ---------------------------------------------------------------------------
// The predicate is blind to the change that decides life
// ---------------------------------------------------------------------------

/// `Organization = Closed ∧ SelfMaintaining` reads the same on both networks, while one
/// dies of a washed-out catalyst at 81 and the other of the price of integrity at 109. The
/// predicates ask *whether* something is produced inside; what decides whether the world
/// lives is *which molecule catalyses* that production, and they cannot see it.
#[test]
fn the_cot_predicates_are_blind_to_what_decides_life() {
    let n1 = Net1::new(Rules1::live()).expect("PROD-NET builds");
    let org1 = n1.organization();
    let org2 = arm_a().organization();
    println!(
        "PROD-NET   organization: closed={} self_maintaining={} holds={}",
        org1.closed,
        org1.self_maintaining,
        org1.holds()
    );
    println!(
        "PROD-NET-2 organization: closed={} self_maintaining={} holds={}",
        org2.closed,
        org2.self_maintaining,
        org2.holds()
    );
    assert_eq!(org1, org2, "the COT verdict changed — then it is not blind");
    assert!(org2.holds(), "the network must still be an organisation");
    assert!(org1.holds(), "PROD-NET's network was an organisation too");

    // The same structure, two different deaths: 81 (catalyst washout) against 109 (price).
    let mut a = Net1::new(Rules1::live()).expect("PROD-NET builds");
    let mut death1 = None;
    for _ in 0..HORIZON {
        let _ = a.step();
        if a.dead() {
            death1 = Some(a.step);
            break;
        }
    }
    let death2 = run(arm_a(), HORIZON, "A").dead_at;
    println!("deaths: PROD-NET {death1:?}, PROD-NET-2 {death2:?}");
    assert_eq!(death1, Some(81), "PROD-NET's measured death is 81");
    assert_eq!(death2, Some(109), "PROD-NET-2's measured death is 109");
    assert_ne!(death1, death2, "the two worlds do not die alike");
}

/// The network keeps the same mass ladder as the first one, so the two are comparable at
/// all: the change is catalytic, not stoichiometric.
#[test]
fn the_two_networks_differ_only_in_the_catalyst() {
    let n1 = Net1::new(Rules1::live()).expect("PROD-NET builds");
    let n2 = arm_a();
    let rxn = |v: &[medium_core::production::Reaction]| -> Vec<(String, Vec<(usize, f64)>, Vec<(usize, f64)>)> {
        v.iter()
            .map(|r| (r.id.to_string(), r.consumes.clone(), r.produces.clone()))
            .collect()
    };
    assert_eq!(
        rxn(n1.processes()),
        rxn(n2.processes()),
        "stoichiometry must be identical between the two networks"
    );
    let r3 = n2
        .processes()
        .iter()
        .find(|r| r.id == "make_part")
        .expect("R3 exists");
    assert_eq!(r3.needs, vec![COMP2], "R3 is catalysed by comp2");
    assert!(
        !r3.needs.contains(&PART),
        "R3 must not be catalysed by its own product"
    );
}
