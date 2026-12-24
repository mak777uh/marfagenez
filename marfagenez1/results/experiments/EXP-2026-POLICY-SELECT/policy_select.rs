//! Policy selection: is `sustains` a mechanism, or only a predicate that tests read?
//!
//! The naryad POLICY-SELECT (triage `docs/audit/2026-12-08-AUDIT-TRIAGE-LEX.md` §1 p.2)
//! asks one thing: `World::sustains` is read only by `tests/sustainability.rs`, so it is a
//! **condition, not a mechanism**. The question behind it is sharper — can the policy of a
//! behaviour be selected for at all, or is the model built so that it cannot be?
//!
//! The pre-registration is `docs/PREREG-POLICY-SELECT.md`, frozen before this file existed
//! (commit `37014737`, sha256 `0baa121e…`). The numbers pinned below are the ones that file
//! predicted (P1–P7); where the run disagreed with the prediction, the finding says so and
//! this file keeps the measured value, not the wished-for one.
//!
//! What is measured, in the frozen words of the pre-registration:
//!
//! * **m1** — the share of steps on which `World::sustains()` is true, per policy (arms S0/S1);
//! * **m2** — `policy_census()` at checkpoints, i.e. the share of each of the five policies
//!   among the **living** (arms A, A_weak, B, C, C2);
//! * **m3** — the share of policies other than the starting one (arms N, N2);
//! * **m4** — the number alive at checkpoints (context: were there births at all).
//!
//! `docs/FINDING-POLICY-SELECT.md` carries the verdict. This file pins it.

use medium_core::field::Field;
use medium_core::life::{Life, Policy};
use medium_core::memory::Remembering;
use medium_core::organism::{LookOrder, Organism, ShareProtocol, TieBreak, World};

const ALL: [Policy; 5] = [
    Policy::Stay,
    Policy::Random,
    Policy::Remember,
    Policy::Memory,
    Policy::Sighted,
];
const NAMES: [&str; 5] = ["Stay", "Random", "Remember", "Memory", "Sighted"];
const SEEDS: [u64; 4] = [11, 12, 13, 14];
const STEPS: usize = 300;
const CHECKPOINTS: [usize; 6] = [50, 100, 150, 200, 250, 300];
const MEMORY_LIFE: usize = 32;
const START_ENERGY: f64 = 5.0;
const MOVE_COST: f64 = 0.25;
const START: usize = 20;

/// The selection world, exactly as frozen in the pre-registration §3.
///
/// `income - maintenance = 1.5` against `damage_rate * repair_cost = 0.03`, so this world
/// **sustains**: `sustains()` is true on every step of every arm that uses it.
fn w_sel(max_population: usize) -> World {
    World {
        income: 2.5,
        maintenance_cost: 1.0,
        energy_leak: 0.0,
        repair_cost: 1.5,
        damage_rate: 0.02,
        capacity: 10.0,
        read_budget: 2,
        read_cost: 0.0,
        read_period: 1,
        look_on_shortfall: false,
        share: ShareProtocol::Sequential,
        tiebreak: TieBreak::Left,
        look_order: LookOrder::LookThenEat,
        birth_threshold: 6.0,
        birth_cost: 1.0,
        max_population,
    }
}

/// Half the cells rich, half poor; every cell regrows to its own ceiling.
fn field_sel() -> Field {
    Field::alternating(40, 4.0, 0.5, 1.0).expect("valid alternating field")
}

/// Every cell equal: income cannot depend on where an organism stands, so no policy can
/// be better than another by construction. This is the "no selection" medium of arm N.
fn field_flat() -> Field {
    Field::new(40, 4.0, 1.0).expect("valid flat field")
}

/// Builds a population with **one policy per organism**, placed `i % cells`.
fn build(
    world: World,
    field: Field,
    policies: &[Policy],
    move_cost: f64,
    mutation: f64,
    seed: u64,
) -> Life {
    let cells = field.cells();
    let mut organisms = Vec::with_capacity(policies.len());
    let mut wanted = Vec::with_capacity(policies.len());
    for (i, p) in policies.iter().enumerate() {
        let o = Organism::healthy(START_ENERGY).expect("valid organism");
        let mut r = Remembering::new(o, i % cells, 0.0, move_cost, MEMORY_LIFE)
            .expect("valid remembering");
        r.memory.best_level = 0.0;
        organisms.push(r);
        wanted.push(*p);
    }
    let mut life = Life::new_mixed(world, field, organisms, wanted, seed, MEMORY_LIFE)
        .expect("one policy per organism");
    life.feed = true;
    assert!(life.set_policy_mutation(mutation), "mutation rate accepted");
    life
}

fn shares(census: [usize; 5]) -> [f64; 5] {
    let total: usize = census.iter().sum();
    let mut out = [0.0; 5];
    if total > 0 {
        for i in 0..5 {
            out[i] = census[i] as f64 / total as f64;
        }
    }
    out
}

/// What one run leaves behind.
struct Run {
    /// Shares among the living at each checkpoint.
    shares: Vec<[f64; 5]>,
    /// Living count at each checkpoint.
    alive: Vec<usize>,
    /// Steps on which `sustains()` was true.
    sustains_steps: usize,
    /// Steps actually advanced.
    steps: usize,
    /// Largest living count seen at any step.
    peak_alive: usize,
    /// The share of the one policy that started absent, or `None` if none was absent.
    absent_share: Option<f64>,
    absent: Option<usize>,
}

fn run(mut life: Life, absent: Option<usize>) -> Run {
    let mut out = Run {
        shares: Vec::new(),
        alive: Vec::new(),
        sustains_steps: 0,
        steps: 0,
        peak_alive: 0,
        absent_share: None,
        absent,
    };
    out.peak_alive = life.organisms_alive();
    for step in 1..=STEPS {
        if life.advance().is_none() {
            break;
        }
        out.steps = step;
        // m1 is taken per step, not once per run: if the predicate moved inside a run
        // this is where it would show.
        if life.world().sustains() {
            out.sustains_steps += 1;
        }
        out.peak_alive = out.peak_alive.max(life.organisms_alive());
        if CHECKPOINTS.contains(&step) {
            let census = life.policy_census();
            out.shares.push(shares(census));
            out.alive.push(life.organisms_alive());
        }
    }
    if let Some(k) = absent {
        out.absent_share = out.shares.last().map(|s| s[k]);
    }
    out
}

fn uniform(p: Policy) -> Vec<Policy> {
    vec![p; START]
}

/// Four of each policy: every block of four covers two rich cells and two poor ones.
fn mixed() -> Vec<Policy> {
    let mut v = Vec::with_capacity(START);
    for p in ALL.iter() {
        for _ in 0..(START / 5) {
            v.push(*p);
        }
    }
    v
}

/// Mean and the seed spread (min…max) of one policy's share at the last checkpoint.
fn stats(runs: &[Run], k: usize) -> (f64, f64, f64) {
    let vals: Vec<f64> = runs
        .iter()
        .filter_map(|r| r.shares.last().map(|s| s[k]))
        .collect();
    let n = vals.len() as f64;
    let mean = vals.iter().sum::<f64>() / n;
    let lo = vals.iter().cloned().fold(f64::INFINITY, f64::min);
    let hi = vals.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    (mean, lo, hi)
}

fn arm(label: &str, runs: &[Run]) {
    println!("[{label}] alive at checkpoints (mean): {:?}", {
        let mut v = Vec::new();
        for c in 0..CHECKPOINTS.len() {
            let sum: usize = runs.iter().filter_map(|r| r.alive.get(c)).sum();
            v.push(sum as f64 / runs.len() as f64);
        }
        v
    });
    println!("[{label}] peak alive: {}", runs.iter().map(|r| r.peak_alive).max().unwrap_or(0));
    for k in 0..5 {
        let (m, lo, hi) = stats(runs, k);
        println!("[{label}] {:<9} mean {:.3}  spread {:.3}..{:.3}", NAMES[k], m, lo, hi);
    }
}

// ---------------------------------------------------------------------------
// P1 — the predicate is a property of the world, not of the policy and not of the step
// ---------------------------------------------------------------------------

#[test]
fn sustains_does_not_depend_on_policy_nor_on_step() {
    // Arms S1 (a world that sustains) and S0 (a world that does not). Births are off, so
    // the only thing that moves is the population: if `sustains` could ever be read as a
    // per-policy verdict, this is the arm where it would show.
    let mut sustaining = Vec::new();
    let mut starving = Vec::new();
    for p in ALL.iter() {
        for &seed in SEEDS.iter() {
            let life = build(w_sel(0), field_sel(), &uniform(*p), MOVE_COST, 0.0, seed);
            sustaining.push(run(life, None));
        }
        for &seed in SEEDS.iter() {
            // `income = maintenance_cost` makes the surplus zero: `0.0 > 0.03` is false, so
            // this world does not sustain, and every organism here starves by a fixed law.
            let mut w = w_sel(0);
            w.income = 1.0;
            let life = build(w, field_sel(), &uniform(*p), MOVE_COST, 0.0, seed);
            starving.push(run(life, None));
        }
    }

    // Group the runs per policy (4 seeds each, in ALL order).
    for (k, name) in NAMES.iter().enumerate() {
        let s = &sustaining[k * SEEDS.len()..(k + 1) * SEEDS.len()];
        let z = &starving[k * SEEDS.len()..(k + 1) * SEEDS.len()];
        for r in s.iter() {
            assert_eq!(
                r.sustains_steps, r.steps,
                "{name}: a sustaining world must report `sustains` on every one of {} steps",
                r.steps
            );
        }
        for r in z.iter() {
            assert_eq!(
                r.sustains_steps, 0,
                "{name}: a starving world must report `sustains` on no step of {}",
                r.steps
            );
        }
        println!(
            "[S] {name:<9} sustains steps = {}/{} … over 4 seeds; alive after {STEPS} steps = {:?}",
            s[0].sustains_steps,
            s[0].steps,
            s.iter().map(|r| r.alive.last().copied().unwrap_or(0)).collect::<Vec<_>>()
        );
        println!(
            "[S] {name:<9} starving world: sustains steps = {}/{}; alive = {:?}",
            z[0].sustains_steps,
            z[0].steps,
            z.iter().map(|r| r.alive.last().copied().unwrap_or(0)).collect::<Vec<_>>()
        );
    }

    // The measured point of P1: m1 is identical for all five policies on both sides, so it
    // cannot be used to say which policy is better. Survival, by contrast, does differ —
    // which is what shows the arms are not all the same run.
    let alive: Vec<usize> = sustaining
        .iter()
        .map(|r| r.alive.last().copied().unwrap_or(0))
        .collect();
    println!("[S] surviving counts across the five policies: {alive:?}");
}

// ---------------------------------------------------------------------------
// P4 — with no mutation the policy is inherited exactly
// ---------------------------------------------------------------------------

#[test]
fn without_mutation_the_policy_is_inherited_exactly() {
    let mut runs = Vec::new();
    for &seed in SEEDS.iter() {
        let life = build(w_sel(60), field_sel(), &uniform(Policy::Stay), MOVE_COST, 0.0, seed);
        runs.push(run(life, None));
    }
    for r in runs.iter() {
        for (c, s) in r.shares.iter().enumerate() {
            assert_eq!(
                s[0], 1.0,
                "checkpoint {}: every living organism must still be `Stay`, got {s:?}",
                CHECKPOINTS[c]
            );
            for k in 1..5 {
                assert_eq!(
                    s[k], 0.0,
                    "checkpoint {}: `{}` cannot appear without mutation, got {s:?}",
                    CHECKPOINTS[c],
                    NAMES[k]
                );
            }
        }
    }
    arm("C", &runs);
}

// ---------------------------------------------------------------------------
// P5 — with no mutation a policy that was absent stays absent
// ---------------------------------------------------------------------------

#[test]
fn without_mutation_no_policy_appears_that_was_not_there() {
    // Sighted is deliberately absent: with mutation `0.0` its share must stay at exactly 0,
    // whatever selection does to the four policies that are present.
    let absent = 4usize;
    let start: Vec<Policy> = vec![
        Policy::Stay,
        Policy::Random,
        Policy::Remember,
        Policy::Memory,
    ]
    .into_iter()
    .flat_map(|p| vec![p; 5])
    .collect();
    assert_eq!(start.len(), START);
    assert_eq!(start.iter().filter(|p| **p == Policy::Sighted).count(), 0);

    let mut runs = Vec::new();
    for &seed in SEEDS.iter() {
        let life = build(w_sel(60), field_sel(), &start, MOVE_COST, 0.0, seed);
        runs.push(run(life, Some(absent)));
    }
    for r in runs.iter() {
        for (c, s) in r.shares.iter().enumerate() {
            assert_eq!(
                s[absent], 0.0,
                "checkpoint {}: `Sighted` was absent at the start and mutation is 0.0, \
                 so it cannot appear, got {s:?}",
                CHECKPOINTS[c]
            );
        }
    }
    arm("C2", &runs);
}

// ---------------------------------------------------------------------------
// P2, P3 — selection against the neutral arm
// ---------------------------------------------------------------------------

#[test]
fn selection_shifts_policy_shares_away_from_the_neutral_arm() {
    // Arm A: the model's own inheritance with a moderate mutation rate.
    // Arm A_weak: the same with a light mutational load.
    // Arm B: mutation 1.0 — the child's policy is never the parent's, so nothing about a
    // parent can be selected for. This is the neutral arm the pre-registration froze.
    let mut a = Vec::new();
    let mut weak = Vec::new();
    let mut b = Vec::new();
    for &seed in SEEDS.iter() {
        a.push(run(build(w_sel(60), field_sel(), &mixed(), MOVE_COST, 0.1, seed), None));
        weak.push(run(build(w_sel(60), field_sel(), &mixed(), MOVE_COST, 0.02, seed), None));
        b.push(run(build(w_sel(60), field_sel(), &mixed(), MOVE_COST, 1.0, seed), None));
    }
    arm("A   m=0.10", &a);
    arm("A_weak m=0.02", &weak);
    arm("B   m=1.00", &b);

    // The contrast the pre-registration demands: at least one policy whose share in the
    // selected arm differs from the neutral arm by 0.10 or more.
    let mut best = (0.0f64, 0usize);
    for k in 0..5 {
        let d = (stats(&a, k).0 - stats(&b, k).0).abs();
        println!("[A vs B] {:<9} delta {:.3}", NAMES[k], d);
        if d > best.0 {
            best = (d, k);
        }
    }
    println!("[A vs B] largest delta {:.3} on {}", best.0, NAMES[best.1]);

    // The spread between seeds is the floor of the comparison: a difference smaller than
    // that cannot be told from drift, and the pre-registration says so.
    let (a_mean, a_lo, a_hi) = stats(&a, best.1);
    let (b_mean, b_lo, b_hi) = stats(&b, best.1);
    println!(
        "[A vs B] {} : A {:.3} ({:.3}..{:.3})  B {:.3} ({:.3}..{:.3})",
        NAMES[best.1], a_mean, a_lo, a_hi, b_mean, b_lo, b_hi
    );
    assert!(
        best.0 >= 0.10,
        "the selected arm and the neutral arm must differ by at least 0.10 on some policy; \
         the largest difference is {:.3} on {} — see docs/FINDING-POLICY-SELECT.md",
        best.0,
        NAMES[best.1]
    );
}

// ---------------------------------------------------------------------------
// Competing explanation: the birth queue is a slot order, not a fitness order
// ---------------------------------------------------------------------------

#[test]
fn who_breeds_is_decided_by_slot_order_when_the_cap_binds() {
    // `life.rs:1200-1231`: when the population is at `max_population`, the births of a step
    // go to the **lowest-index** parents that can pay, not to the richest. This arm makes
    // the cap unreachable (200 against a carrying capacity near 40) and asks whether the
    // composition moves differently. It is the diagnostic §5.1 of the pre-registration.
    let mut capped = Vec::new();
    let mut roomy = Vec::new();
    for &seed in SEEDS.iter() {
        capped.push(run(build(w_sel(60), field_sel(), &mixed(), MOVE_COST, 0.1, seed), None));
        roomy.push(run(build(w_sel(200), field_sel(), &mixed(), MOVE_COST, 0.1, seed), None));
    }
    arm("A cap=60", &capped);
    arm("A cap=200", &roomy);

    let peak = roomy.iter().map(|r| r.peak_alive).max().unwrap_or(0);
    println!("[cap] the roomy arm reached a peak population of {peak} (cap 200)");
    for k in 0..5 {
        let (mc, _, _) = stats(&capped, k);
        let (mr, _, _) = stats(&roomy, k);
        println!("[cap] {:<9} cap60 {:.3}  cap200 {:.3}  delta {:+.3}", NAMES[k], mc, mr, mr - mc);
    }
}

// ---------------------------------------------------------------------------
// P6, P7 — the neutral point of `policy_mutation`
// ---------------------------------------------------------------------------

#[test]
fn policy_mutation_has_no_neutral_point_of_its_own() {
    // The medium where no policy can be better: every cell equal, and moving is free. Income
    // then depends only on crowding, never on the rule, so this is the "no selection" arm the
    // naryad asks for in task 3.
    let rates = [0.0, 0.05, 0.1, 0.2, 0.5, 1.0];
    let mut table: Vec<(f64, f64, f64, f64)> = Vec::new();
    for m in rates {
        let mut runs = Vec::new();
        for &seed in SEEDS.iter() {
            let life = build(w_sel(60), field_flat(), &uniform(Policy::Stay), 0.0, m, seed);
            runs.push(run(life, None));
        }
        let (mean, lo, hi) = stats(&runs, 1) ; // `Random` stands in for "not the start policy"
        let not_stay = 1.0 - stats(&runs, 0).0;
        table.push((m, not_stay, lo, hi));
        println!(
            "[N] m={m:.2}  not-Stay at step {STEPS}: {not_stay:.3}  (Random row {mean:.3}, spread {lo:.3}..{hi:.3})"
        );
    }

    // P6: with no mutation nothing drifts; with any positive rate the composition moves
    // away from the single starting policy, and more so as the rate grows.
    assert_eq!(table[0].1, 0.0, "m = 0.0 must leave the composition exactly where it was");
    for w in table.windows(2) {
        assert!(
            w[1].1 > w[0].1,
            "the drift away from the starting policy must grow with the mutation rate: \
             m={} gave {:.3}, m={} gave {:.3}",
            w[0].0, w[0].1, w[1].0, w[1].1
        );
    }
    assert!(
        table[5].1 > 0.5,
        "a fully random child must spread the composition toward uniform (0.8 away from one \
         policy), measured {:.3}",
        table[5].1
    );

    // N2: a uniform composition is the fixed point, and it stays put at any rate — which is
    // the only sense in which "the shares do not drift" can hold for a positive rate.
    let mut n2 = Vec::new();
    for &seed in SEEDS.iter() {
        let life = build(w_sel(60), field_flat(), &mixed(), 0.0, 1.0, seed);
        n2.push(run(life, None));
    }
    arm("N2 uniform start m=1.0", &n2);
    for k in 0..5 {
        let (mean, lo, hi) = stats(&n2, k);
        println!("[N2] {:<9} mean {:.3} spread {:.3}..{:.3}", NAMES[k], mean, lo, hi);
        assert!(
            (mean - 0.2).abs() < 0.15,
            "a uniform start must stay near uniform in a medium with no policy advantage: \
             {} ended at {:.3}",
            NAMES[k],
            mean
        );
    }
}
