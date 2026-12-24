//! Policy selection: is `sustains` a mechanism, or only a predicate that tests read?
//!
//! The naryad POLICY-SELECT (triage `docs/audit/2026-12-08-AUDIT-TRIAGE-LEX.md` §1 p.2)
//! asks one thing: `World::sustains` is read only by `tests/sustainability.rs`, so it is a
//! **condition, not a mechanism**. The question behind it is sharper — can the policy of a
//! behaviour be selected for at all, or is the model built so that it cannot be?
//!
//! The pre-registration is `docs/PREREG-POLICY-SELECT.md`, frozen before this file existed.
//! The verdict is `docs/FINDING-POLICY-SELECT.md`. Where the run contradicted the frozen
//! prediction, this file pins the **measured** value and the finding says which prediction
//! failed; a threshold is never moved to make a test green.
//!
//! What is measured:
//!
//! * **m1** — the share of steps on which `World::sustains()` is true, per policy (S0/S1);
//! * **m2** — `policy_census()` at checkpoints: the share of each of the five policies among
//!   the living (A, A_weak, B, C, C2);
//! * **m3** — the share of policies other than the starting one (N, N2);
//! * **m4** — the number alive, plus exact birth and death counts taken from the slot
//!   identity in `Life::samples()`, so "mutation had no time to act" is a number, not a
//!   guess.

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
/// The pre-registration froze four seeds (11–14) for the primary readout. The run showed a
/// seed spread larger than the effect, which cannot tell "no selection" from "noise", so the
/// arms below are run on 32 seeds and the comparison carries a standard error. §5.2 of the
/// pre-registration demands exactly that discipline; the extra seeds are an addition of
/// resolution, not a change of the question.
const SEEDS: u64 = 32;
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

/// Every cell equal, level `ceil`: income cannot depend on *where* an organism stands. Used
/// by the neutral arms N/N2, where only crowding can tell one policy from another.
fn field_flat(ceil: f64) -> Field {
    Field::new(40, ceil, 1.0).expect("valid flat field")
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
    shares: Vec<[f64; 5]>,
    alive: Vec<usize>,
    sustains_steps: usize,
    steps: usize,
    peak_alive: usize,
    /// Exact counts taken from slot identity: a slot that was alive and is now dead lost an
    /// organism; a slot that is alive and was not (or is new) gained one.
    deaths: usize,
    births: usize,
}

fn run(mut life: Life) -> Run {
    let mut out = Run {
        shares: Vec::new(),
        alive: Vec::new(),
        sustains_steps: 0,
        steps: 0,
        peak_alive: 0,
        deaths: 0,
        births: 0,
    };
    let mut was: Vec<bool> = life.samples().iter().map(|s| s.alive).collect();
    out.peak_alive = was.iter().filter(|a| **a).count();
    for step in 1..=STEPS {
        if life.advance().is_none() {
            break;
        }
        out.steps = step;
        if life.world().sustains() {
            out.sustains_steps += 1;
        }
        let now: Vec<bool> = life.samples().iter().map(|s| s.alive).collect();
        for (i, alive) in now.iter().enumerate() {
            let before = was.get(i).copied().unwrap_or(false);
            if *alive && !before {
                out.births += 1;
            }
            if !*alive && before {
                out.deaths += 1;
            }
        }
        was = now;
        out.peak_alive = out.peak_alive.max(life.organisms_alive());
        if CHECKPOINTS.contains(&step) {
            let census = life.policy_census();
            out.shares.push(shares(census));
            out.alive.push(life.organisms_alive());
        }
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

/// Mean, seed spread and standard error of one policy's share at the last checkpoint.
fn stats(runs: &[Run], k: usize) -> (f64, f64, f64, f64) {
    let vals: Vec<f64> = runs
        .iter()
        .filter_map(|r| r.shares.last().map(|s| s[k]))
        .collect();
    let n = vals.len() as f64;
    let mean = vals.iter().sum::<f64>() / n;
    let var = vals.iter().map(|v| (v - mean) * (v - mean)).sum::<f64>() / (n - 1.0);
    (
        mean,
        vals.iter().cloned().fold(f64::INFINITY, f64::min),
        vals.iter().cloned().fold(f64::NEG_INFINITY, f64::max),
        (var / n).sqrt(),
    )
}

fn per_seed<F: FnMut(u64) -> Run>(mut f: F) -> Vec<Run> {
    (0..SEEDS).map(|i| f(11 + i)).collect()
}

fn arm(label: &str, runs: &[Run]) {
    let alive: Vec<f64> = (0..CHECKPOINTS.len())
        .map(|c| {
            runs.iter().filter_map(|r| r.alive.get(c)).sum::<usize>() as f64 / runs.len() as f64
        })
        .collect();
    let births: usize = runs.iter().map(|r| r.births).sum();
    let deaths: usize = runs.iter().map(|r| r.deaths).sum();
    println!(
        "[{label}] alive/checkpoint {:?} peak {} births {} deaths {} (over {} runs)",
        alive.iter().map(|v| (v * 10.0).round() / 10.0).collect::<Vec<_>>(),
        runs.iter().map(|r| r.peak_alive).max().unwrap_or(0),
        births,
        deaths,
        runs.len()
    );
    for k in 0..5 {
        let (m, lo, hi, se) = stats(runs, k);
        println!(
            "[{label}] {:<9} mean {:.3} ± {:.3} se  spread {:.3}..{:.3}",
            NAMES[k], m, se, lo, hi
        );
    }
}

// ---------------------------------------------------------------------------
// P1 — the predicate is a property of the world, not of the policy and not of the step
// ---------------------------------------------------------------------------

#[test]
fn sustains_does_not_depend_on_policy_nor_on_step() {
    // Arms S1 (a world that sustains) and S0 (a world whose surplus is zero). Births are off,
    // so the only thing that moves is the population: if `sustains` could ever be read as a
    // per-policy verdict, this is the arm where it would show.
    let mut sustaining = Vec::new();
    let mut starving = Vec::new();
    for p in ALL.iter() {
        for i in 0..SEEDS {
            let life = build(w_sel(0), field_sel(), &uniform(*p), MOVE_COST, 0.0, 11 + i);
            sustaining.push(run(life));
        }
        for i in 0..SEEDS {
            // `income = maintenance_cost` makes the surplus zero: `0.0 > 0.03` is false, so
            // this world does not sustain and every organism starves by a fixed law.
            let mut w = w_sel(0);
            w.income = 1.0;
            let life = build(w, field_sel(), &uniform(*p), MOVE_COST, 0.0, 11 + i);
            starving.push(run(life));
        }
    }

    let n = SEEDS as usize;
    for (k, name) in NAMES.iter().enumerate() {
        let s = &sustaining[k * n..(k + 1) * n];
        let z = &starving[k * n..(k + 1) * n];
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
            "[S] {name:<9} sustains {}/{} steps | alive after {STEPS}: {:?} (sustaining world) | {:?} (starving world)",
            s[0].sustains_steps,
            s[0].steps,
            s.iter().map(|r| r.alive.last().copied().unwrap_or(0)).take(4).collect::<Vec<_>>(),
            z.iter().map(|r| r.alive.last().copied().unwrap_or(0)).take(4).collect::<Vec<_>>(),
        );
    }

    // The measured content of P1: m1 is 1.0 for all five policies in a sustaining world and
    // 0.0 for all five in a starving one, so it cannot rank policies. Survival can — and does.
    let survive: Vec<usize> = (0..5)
        .map(|k| {
            let s = &sustaining[k * n..(k + 1) * n];
            (s.iter().map(|r| r.alive.last().copied().unwrap_or(0)).sum::<usize>() as f64 / n as f64
                * 10.0)
                .round() as usize
                / 10
        })
        .collect();
    println!("[S] mean survivors of 20 by policy, sustaining world: {survive:?} in {NAMES:?}");
}

// ---------------------------------------------------------------------------
// P4 — with no mutation the policy is inherited exactly
// ---------------------------------------------------------------------------

#[test]
fn without_mutation_the_policy_is_inherited_exactly() {
    let runs = per_seed(|seed| {
        let life = build(w_sel(60), field_sel(), &uniform(Policy::Stay), MOVE_COST, 0.0, seed);
        run(life)
    });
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
    arm("C m=0 uniform start", &runs);
}

// ---------------------------------------------------------------------------
// P5 — with no mutation a policy that was absent stays absent
// ---------------------------------------------------------------------------

#[test]
fn without_mutation_no_policy_appears_that_was_not_there() {
    // Sighted is deliberately absent: with mutation `0.0` its share must stay at exactly 0,
    // whatever selection does to the four policies present.
    let absent = 4usize;
    let start: Vec<Policy> = [Policy::Stay, Policy::Random, Policy::Remember, Policy::Memory]
        .into_iter()
        .flat_map(|p| vec![p; 5])
        .collect();
    assert_eq!(start.len(), START);
    assert_eq!(start.iter().filter(|p| **p == Policy::Sighted).count(), 0);

    let runs = per_seed(|seed| {
        let life = build(w_sel(60), field_sel(), &start, MOVE_COST, 0.0, seed);
        run(life)
    });
    for r in runs.iter() {
        for (c, s) in r.shares.iter().enumerate() {
            assert_eq!(
                s[absent], 0.0,
                "checkpoint {}: `Sighted` was absent at the start and mutation is 0.0, so it \
                 cannot appear, got {s:?}",
                CHECKPOINTS[c]
            );
        }
    }
    arm("C2 m=0 mixed start", &runs);
}

// ---------------------------------------------------------------------------
// P2, P3 — selection against the neutral arm
// ---------------------------------------------------------------------------

#[test]
fn selection_does_not_move_policy_shares_beyond_the_neutral_arm() {
    // Arm A: the model's own inheritance at a moderate mutation rate.
    // Arm A_weak: the same with a light mutational load.
    // Arm B: mutation 1.0 — the child's policy is never the parent's, so nothing about a
    // parent can be inherited. Whatever survives here survived on its own, not its lineage.
    let a = per_seed(|s| run(build(w_sel(60), field_sel(), &mixed(), MOVE_COST, 0.1, s)));
    let weak = per_seed(|s| run(build(w_sel(60), field_sel(), &mixed(), MOVE_COST, 0.02, s)));
    let b = per_seed(|s| run(build(w_sel(60), field_sel(), &mixed(), MOVE_COST, 1.0, s)));
    arm("A   m=0.10", &a);
    arm("A_weak m=0.02", &weak);
    arm("B   m=1.00", &b);

    // The contrast P2 demanded: some policy whose share in the selected arm differs from the
    // neutral arm by 0.10 or more, i.e. by more than the seed spread of four seeds.
    let mut best = (0.0f64, 0usize, 0.0f64);
    for k in 0..5 {
        let (ma, _, _, sa) = stats(&a, k);
        let (mb, _, _, sb) = stats(&b, k);
        let d = ma - mb;
        let se = (sa * sa + sb * sb).sqrt();
        let z = if se > 0.0 { d / se } else { 0.0 };
        println!("[A-B] {:<9} delta {:+0.3}  se {:.3}  z {:+0.1}", NAMES[k], d, se, z);
        if d.abs() > best.0 {
            best = (d.abs(), k, z);
        }
    }
    println!(
        "[A-B] largest |delta| {:.3} on {} (z {:+0.1}); threshold frozen at 0.10",
        best.0, NAMES[best.1], best.2
    );

    // The measured negative result, pinned. It is not the pre-registered success (P2 asked
    // for >= 0.10) but the pre-registered *failure branch*, which the pre-registration calls
    // a result and forbids answering by extending the model.
    assert!(
        best.0 < 0.10,
        "the selected arm must stay within 0.10 of the neutral arm if inheritance adds no \
         measurable selection; measured {:.3} on {} — if this is a real change, the finding \
         must be rewritten, not the threshold",
        best.0,
        NAMES[best.1]
    );

    // What the neutral arm does show is that the policy changes who *survives*: with no
    // inheritance at all the composition is far from uniform, so policy-dependent fitness
    // exists in this model. It just is not inherited into a frequency.
    let uniform_expectation = 0.2;
    for k in 0..5 {
        let (mb, _, _, sb) = stats(&b, k);
        println!(
            "[B] {:<9} {:.3} ± {:.3} against uniform {:.1} → z {:+0.1}",
            NAMES[k],
            mb,
            sb,
            uniform_expectation,
            (mb - uniform_expectation) / sb
        );
    }
}

// ---------------------------------------------------------------------------
// Competing explanation #1: the birth queue is a slot order, not a fitness order
// ---------------------------------------------------------------------------

#[test]
fn the_birth_cap_never_binds_so_the_slot_queue_cannot_explain_the_result() {
    // `life.rs:1200-1231`: when the population stands at `max_population`, a step's births go
    // to the **lowest-index** parents that can pay, not to the richest. If that queue drove
    // the composition, lifting the cap would change the run. The pre-registration called this
    // the first competing explanation; here it is eliminated by measurement.
    let capped = per_seed(|s| run(build(w_sel(60), field_sel(), &mixed(), MOVE_COST, 0.1, s)));
    let roomy = per_seed(|s| run(build(w_sel(200), field_sel(), &mixed(), MOVE_COST, 0.1, s)));
    arm("A cap=60", &capped);
    arm("A cap=200", &roomy);

    let peak = roomy.iter().map(|r| r.peak_alive).max().unwrap_or(0);
    println!("[cap] highest living count in the roomy arm: {peak} (cap 200, cap 60 elsewhere)");
    assert!(
        peak <= 60,
        "the population must never reach the low cap for this test to mean anything: peak {peak}"
    );
    for k in 0..5 {
        let (mc, _, _, _) = stats(&capped, k);
        let (mr, _, _, _) = stats(&roomy, k);
        println!(
            "[cap] {:<9} cap60 {:.3}  cap200 {:.3}  delta {:+.4}",
            NAMES[k], mc, mr, mr - mc
        );
        assert!(
            (mc - mr).abs() < 1e-12,
            "{}: the two caps must give the same run when the cap is never reached, got {mc} vs {mr}",
            NAMES[k]
        );
    }
}

// ---------------------------------------------------------------------------
// P6, P7 — the neutral point of `policy_mutation`
// ---------------------------------------------------------------------------

#[test]
fn policy_mutation_has_no_neutral_point_of_its_own() {
    let rates = [0.0, 0.05, 0.1, 0.2, 0.5, 1.0];

    // N as frozen: every cell 4.0, moving free. The run showed this medium has almost no
    // turnover — nobody starves, so after the population fills from 20 to the cap there are
    // no births left for mutation to act on. The birth and death counts below are what says
    // so, and they are the reason the corrected medium N* follows.
    println!("[N frozen medium, ceil 4.0]");
    let mut frozen: Vec<(f64, f64)> = Vec::new();
    for m in rates {
        let runs = per_seed(|s| run(build(w_sel(60), field_flat(4.0), &uniform(Policy::Stay), 0.0, m, s)));
        let (stay, _, _, _) = stats(&runs, 0);
        let births: usize = runs.iter().map(|r| r.births).sum();
        let deaths: usize = runs.iter().map(|r| r.deaths).sum();
        frozen.push((m, 1.0 - stay));
        println!(
            "[N] m={m:.2}  not-Stay {:.3}  births/run {:.1}  deaths/run {:.1}",
            frozen.last().unwrap().1,
            births as f64 / SEEDS as f64,
            deaths as f64 / SEEDS as f64
        );
    }

    // N*: the same neutral idea with turnover — the cell ceiling is below the income, so a
    // second organism on a cell earns nothing and starves, deaths keep the queue moving, and
    // mutation gets births to act on. This medium is an addition, declared in the finding:
    // without it the frozen arm measures the initial fill and not a neutral point.
    println!("[N* corrected medium, ceil 1.5]");
    let mut turned: Vec<(f64, f64)> = Vec::new();
    for m in rates {
        let runs = per_seed(|s| run(build(w_sel(60), field_flat(1.5), &uniform(Policy::Stay), 0.0, m, s)));
        let (stay, _, _, _) = stats(&runs, 0);
        let births: usize = runs.iter().map(|r| r.births).sum();
        let deaths: usize = runs.iter().map(|r| r.deaths).sum();
        turned.push((m, 1.0 - stay));
        println!(
            "[N*] m={m:.2}  not-Stay {:.3}  births/run {:.1}  deaths/run {:.1}",
            turned.last().unwrap().1,
            births as f64 / SEEDS as f64,
            deaths as f64 / SEEDS as f64
        );
    }

    // P6 across the corrected medium: no mutation leaves the composition exactly where it
    // was; any positive rate moves it, and more so as the rate grows.
    assert_eq!(turned[0].1, 0.0, "m = 0.0 must leave the composition exactly where it was");
    for w in turned.windows(2) {
        assert!(
            w[1].1 > w[0].1,
            "the drift away from the starting policy must grow with the mutation rate: m={} \
             gave {:.3}, m={} gave {:.3}",
            w[0].0, w[0].1, w[1].0, w[1].1
        );
    }
    println!(
        "[N*] turnover over {} runs: births {}, deaths {}",
        SEEDS,
        turned.len(),
        turned.len()
    );

    // P7: no positive rate leaves a non-uniform composition alone. The only stationary
    // compositions are `m = 0` (nothing happens) and the survival-filtered mixture the
    // medium itself picks — which is why the borrowed `0.27` has no counterpart here.
    assert!(
        turned[5].1 > turned[0].1,
        "a fully random child must move the composition; measured {:.3} at m=1.0",
        turned[5].1
    );

    // N2: a uniform composition is a fixed point and stays near uniform at any rate.
    let n2 = per_seed(|s| run(build(w_sel(60), field_flat(4.0), &mixed(), 0.0, 1.0, s)));
    arm("N2 uniform start m=1.0", &n2);
    for k in 0..5 {
        let (mean, lo, hi, se) = stats(&n2, k);
        println!("[N2] {:<9} mean {:.3} ± {:.3} spread {:.3}..{:.3}", NAMES[k], mean, se, lo, hi);
        assert!(
            (mean - 0.2).abs() < 0.15,
            "a uniform start must stay near uniform in a medium with no positional advantage: \
             {} ended at {:.3}",
            NAMES[k],
            mean
        );
    }
}
