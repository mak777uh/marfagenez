//! EXP-CWPSTAR: where the closure price threshold clamps — `P* = I/w`.
//!
//! The law under test is L1 of `docs/PAPER-v2-closure-price.md`: the boundary is
//! held iff the price of the step's wear fits in the flow, `w*P < I`, that is
//! `P < P* = I/w`; above it the world pays the boundary out of the pool and dies.
//!
//! The instrument is the deterministic CW2 world of `core/src/closure_dyn.rs`
//! (`base_setup()` of `core/tests/closure_cw2_arms.rs`: repair rate 0.02,
//! substrate 1.0 per unit of integrity, no part wear, no reactions), with three
//! knobs: income `I` (`energy_uptake`, refilled into the environment at the same
//! rate so the income is a flow and not a stock), wear `w` (`integrity_wear`) and
//! the initial energy stock `S`.
//!
//! Two readings of the same law:
//!
//! * **stock 0** — the cliff: at `P >= P*` the pool is empty at the end of step 1
//!   and the world dies there with the boundary still intact; below `P*` it lives.
//! * **stock S > 0** — the curve: above `P*` the pool drains at `P*w - I` per step
//!   and the world dies at `t(P) = S/(P*w - I)`; at `P = P*` the drift is zero and
//!   the world lives with the stock untouched; below `P*` the stock grows.
//!
//! The threshold is located a third way, not by a grid: bisection on the price at
//! which the stock-0 arm first dies on step 1. All three readings are frozen in
//! `docs/PREREG-CLAIM-PSTAR.md` before this file is run.
//!
//! Output: `run-pstar.json` (the record), `trace-arms.csv` (per-step trace) in the
//! directory given by `--out`.

use medium_core::closure_dyn::{BoundaryRepair, Setup, World};
use std::fmt::Write as _;

const REPAIR_RATE: f64 = 0.02;
const SUBSTRATE_PER_UNIT: f64 = 1.0;
const HORIZON: usize = 1200;
/// Survivors are traced for this many steps; the record says so.
const TRACE_STEPS: usize = 300;

struct Arm {
    world: &'static str,
    income: f64,
    wear: f64,
    stock: f64,
    price: f64,
    /// `true` for the rows frozen in `PREREG-CLAIM-PSTAR.md §3`.
    preregistered: bool,
}

impl Arm {
    fn pstar(&self) -> f64 {
        self.income / self.wear
    }

    /// The frozen curve, `None` when the law says the stock only grows (or holds).
    ///
    /// Two frozen readings, not one formula: with a stock the world dies at
    /// `S/(P·w − I)`; with an empty pool (§3 rows `S = 0`) nothing is carried, so
    /// `P·w − I >= 0` empties the pool inside the first step and the world dies
    /// there. The empty-pool row is not a limit of the curve — it is the case the
    /// curve cannot express.
    fn predicted_death(&self) -> Option<f64> {
        let drain = self.price * self.wear - self.income;
        if self.stock == 0.0 {
            return if drain >= 0.0 { Some(1.0) } else { None };
        }
        if drain <= 0.0 {
            None
        } else {
            Some(self.stock / drain)
        }
    }
}

fn setup(income: f64, wear: f64, stock: f64, price: f64) -> Setup {
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![200.0];
    s.env_inflow = vec![2.0];
    s.env_energy = 200.0;
    // The income is a flow: the environment is refilled at the same rate the
    // boundary takes from it, so `I` does not decay over the horizon.
    s.energy_inflow = income;
    s.uptake = vec![2.0];
    s.leak = vec![0.02];
    s.energy_uptake = income;
    s.integrity_wear = wear;
    s.part_wear = vec![0.0, 0.0];
    s.parts = vec![4.0, 4.0];
    s.capacity = vec![4.0, 4.0];
    s.critical = vec![true, true];
    s.initial_energy = stock;
    s.boundary_repair = BoundaryRepair::new(REPAIR_RATE, price, 0, SUBSTRATE_PER_UNIT);
    s
}

struct Outcome {
    death: usize,
    q_death: f64,
    pool_death: f64,
    alive: bool,
    q_end: f64,
    pool_end: f64,
    steps: usize,
    ledger: f64,
    trace: Vec<(usize, f64, f64)>,
}

fn run(arm: &Arm, horizon: usize) -> Outcome {
    let mut w = World::new(setup(arm.income, arm.wear, arm.stock, arm.price)).expect("consistent setup");
    let mut out = Outcome {
        death: 0,
        q_death: f64::NAN,
        pool_death: f64::NAN,
        alive: true,
        q_end: w.integrity.get(),
        pool_end: w.energy.get(),
        steps: 0,
        ledger: 0.0,
        trace: Vec::new(),
    };
    for _ in 0..horizon {
        w.step();
        out.steps = w.step;
        let closed = w.verify(1e-9).expect("the ledger must close every step");
        out.ledger = out.ledger.max(closed.residual());
        out.q_end = w.integrity.get();
        out.pool_end = w.energy.get();
        if out.trace.len() < TRACE_STEPS {
            out.trace.push((w.step, out.q_end, out.pool_end));
        }
        if !w.alive() {
            out.alive = false;
            out.death = w.step;
            out.q_death = w.integrity.get();
            out.pool_death = w.energy.get();
            break;
        }
    }
    out
}

/// Smallest price at which the stock-0 arm dies on the first step, by bisection.
fn bisect_threshold(income: f64, wear: f64) -> f64 {
    let mut lo = 0.5 * income / wear;
    let mut hi = 2.0 * income / wear;
    for _ in 0..200 {
        let mid = 0.5 * (lo + hi);
        let arm = Arm { world: "bisect", income, wear, stock: 0.0, price: mid, preregistered: true };
        let out = run(&arm, 2);
        let dies_at_one = !out.alive && out.death == 1;
        if dies_at_one {
            hi = mid;
        } else {
            lo = mid;
        }
    }
    0.5 * (lo + hi)
}

/// Post-hoc diagnostic, not preregistered: over a fixed sweep of 25 prices in
/// `[P*, 1.06·P*]` the empty-pool arm is asked when it dies. The count of arms
/// that survive step 1 and die on step 2 is the measure of how well posed the
/// "dies on the first step" predicate is: the pool lands either on exact zero or
/// on one ULP above it, and the two answers alternate.
fn flicker(income: f64, wear: f64) -> (usize, usize, usize) {
    let pstar = income / wear;
    let mut at_one = 0;
    let mut at_two = 0;
    let mut swept = 0;
    for k in 0..25 {
        let price = pstar * (1.0 + 0.0025 * k as f64);
        let arm = Arm { world: "flicker", income, wear, stock: 0.0, price, preregistered: false };
        let out = run(&arm, 4);
        swept += 1;
        if !out.alive && out.death == 1 {
            at_one += 1;
        } else if !out.alive && out.death == 2 {
            at_two += 1;
        }
    }
    (swept, at_one, at_two)
}

fn json_num(x: f64) -> String {
    if x.is_nan() {
        "null".to_string()
    } else {
        format!("{x}")
    }
}

fn main() {
    let mut out_dir = String::from(".");
    let mut commit = String::from("unknown");
    let mut prereg_sha = String::from("unknown");
    let argv: Vec<String> = std::env::args().collect();
    let mut i = 1;
    while i < argv.len() {
        match argv[i].as_str() {
            "--out" => {
                out_dir = argv[i + 1].clone();
                i += 2;
            }
            "--commit" => {
                commit = argv[i + 1].clone();
                i += 2;
            }
            "--prereg-sha" => {
                prereg_sha = argv[i + 1].clone();
                i += 2;
            }
            other => {
                eprintln!("unknown argument {other}");
                std::process::exit(2);
            }
        }
    }

    // The frozen arm list, one row per row of PREREG-CLAIM-PSTAR.md §3. The
    // calibration world is the CW2 base world; the other two sizes are held out.
    let worlds: [(&'static str, f64, f64); 3] =
        [("calibration", 2.0, 0.005), ("held-out-w004", 2.0, 0.004), ("held-out-I3", 3.0, 0.005)];
    let mut arms: Vec<Arm> = Vec::new();
    // Frozen rows, world by world: (income, wear, stock, price, frozen?).
    let frozen: [(&'static str, f64, f64, f64, f64); 18] = [
        ("calibration", 2.0, 0.005, 40.0, 360.0),
        ("calibration", 2.0, 0.005, 40.0, 400.0),
        ("calibration", 2.0, 0.005, 40.0, 440.0),
        ("calibration", 2.0, 0.005, 40.0, 480.0),
        ("calibration", 2.0, 0.005, 40.0, 520.0),
        ("calibration", 2.0, 0.005, 40.0, 600.0),
        ("calibration", 2.0, 0.005, 40.0, 800.0),
        ("calibration-stock0", 2.0, 0.005, 0.0, 400.0),
        ("calibration-stock0", 2.0, 0.005, 0.0, 440.0),
        ("calibration-stock0", 2.0, 0.005, 0.0, 600.0),
        ("held-out-w004", 2.0, 0.004, 40.0, 450.0),
        ("held-out-w004", 2.0, 0.004, 40.0, 500.0),
        ("held-out-w004", 2.0, 0.004, 40.0, 550.0),
        ("held-out-w004", 2.0, 0.004, 40.0, 600.0),
        ("held-out-I3", 3.0, 0.005, 40.0, 540.0),
        ("held-out-I3", 3.0, 0.005, 40.0, 600.0),
        ("held-out-I3", 3.0, 0.005, 40.0, 660.0),
        ("held-out-I3", 3.0, 0.005, 40.0, 750.0),
    ];
    for (world, income, wear, stock, price) in frozen {
        arms.push(Arm { world, income, wear, stock, price, preregistered: true });
    }
    // Two points beyond the frozen rows, run for the curve only: they are not
    // preregistered and the FINDING says so.
    for (world, income, wear, price) in
        [("held-out-w004@extra", 2.0, 0.004, 750.0), ("held-out-I3@extra", 3.0, 0.005, 900.0)]
    {
        arms.push(Arm { world, income, wear, stock: 40.0, price, preregistered: false });
    }

    let mut trace = String::from("arm,world,price,step,q,pool\n");
    let mut rows = String::new();
    let mut deaths_ok = 0;
    let mut arms_total = 0;
    let mut frozen_total = 0;
    let mut frozen_ok = 0;
    let mut extra_total = 0;
    let mut control_drift = 0.0_f64;
    let mut q_min_seen = f64::NAN;
    let mut ledger_max = 0.0_f64;
    for (n, arm) in arms.iter().enumerate() {
        let out = run(arm, HORIZON);
        arms_total += 1;
        let predicted = arm.predicted_death();
        let agreement = match predicted {
            None => out.alive,
            Some(p) => !out.alive && (out.death as f64 - p).abs() <= 2.0,
        };
        if agreement {
            deaths_ok += 1;
        }
        if arm.preregistered {
            frozen_total += 1;
            if agreement {
                frozen_ok += 1;
            }
        } else {
            extra_total += 1;
        }
        // The frozen control: at `P = P*` the stock does not move.
        if (arm.price - arm.pstar()).abs() <= 1e-9 && arm.stock > 0.0 {
            control_drift = control_drift.max((out.pool_end - arm.stock).abs());
        }
        if arm.stock > 0.0 && !out.alive {
            q_min_seen = if q_min_seen.is_nan() { out.q_death } else { q_min_seen.min(out.q_death) };
        }
        ledger_max = ledger_max.max(out.ledger);
        for (step, q, pool) in &out.trace {
            let _ = writeln!(trace, "{n},{},{},{step},{q:.12},{pool:.12}", arm.world, arm.price);
        }
        let comma = if rows.is_empty() { "" } else { ",\n" };
        let predicted_text = match predicted {
            Some(p) => format!("{p}"),
            None => "null".to_string(),
        };
        let _ = write!(
            rows,
            "{comma}  {{\"arm\": {n}, \"preregistered\": {}, \"world\": \"{}\", \"income\": {}, \"wear\": {}, \
             \"stock\": {}, \"price\": {}, \"P_star\": {}, \"price_over_P_star\": {:.6}, \
             \"death_step\": {}, \"q_at_death\": {}, \"pool_at_death\": {}, \
             \"alive_at_horizon\": {}, \"q_at_horizon\": {}, \"pool_at_horizon\": {}, \
             \"steps_run\": {}, \"predicted_death\": {}, \"agrees\": {}, \
             \"ledger_residual_max\": {:.3e}}}\n",
            arm.preregistered,
            arm.world,
            arm.income,
            arm.wear,
            arm.stock,
            arm.price,
            arm.pstar(),
            arm.price / arm.pstar(),
            if out.alive { 0 } else { out.death },
            json_num(out.q_death),
            json_num(out.pool_death),
            out.alive,
            out.q_end,
            out.pool_end,
            out.steps,
            predicted_text,
            agreement,
            out.ledger,
        );
    }

    let mut bisects = String::new();
    let mut bisect_max_rel = 0.0_f64;
    for (name, income, wear) in worlds {
        let found = bisect_threshold(income, wear);
        let pstar = income / wear;
        let rel = (found - pstar).abs() / pstar;
        bisect_max_rel = bisect_max_rel.max(rel);
        let comma = if bisects.is_empty() { "" } else { ",\n" };
        let _ = write!(
            bisects,
            "{comma}  {{\"world\": \"{}\", \"income\": {}, \"wear\": {}, \"P_star\": {}, \
             \"bisected_threshold\": {}, \"rel_error\": {:.3e}}}",
            name,
            income,
            wear,
            pstar,
            found,
            (found - pstar).abs() / pstar,
        );
    }

    let mut post_hoc = String::new();
    for (name, income, wear) in worlds {
        let (swept, at_one, at_two) = flicker(income, wear);
        let comma = if post_hoc.is_empty() { "" } else { ",\n" };
        let _ = write!(
            post_hoc,
            "{comma}  {{\"world\": \"{}\", \"prices_swept\": {swept}, \"died_at_step_1\": {at_one}, \
             \"died_at_step_2\": {at_two}}}",
            name,
        );
    }

    // The verdict is a function of the measured numbers and the frozen
    // conditions of PREREG-CLAIM-PSTAR.md §4, never of a later adjustment.
    let mut failures: Vec<String> = Vec::new();
    if frozen_ok != frozen_total {
        failures.push(format!("frozen arms agreed {frozen_ok} of {frozen_total}"));
    }
    if control_drift > 1e-6 {
        failures.push(format!("zero-drift control moved by {control_drift:.3e}"));
    }
    if !(q_min_seen >= 0.999) {
        failures.push(format!("q at death {q_min_seen} below 0.999 in a stock-carrying arm"));
    }
    if ledger_max > 1e-9 {
        failures.push(format!("ledger residual {ledger_max:.3e} above 1e-9"));
    }
    if bisect_max_rel > 1e-9 {
        failures.push(format!(
            "step-1 bisection rel error {bisect_max_rel:.3e} above 1e-9 (the predicate is not monotone at the threshold)"
        ));
    }
    let kind = if failures.is_empty() { "passed" } else { "void" };
    let failures_json = failures
        .iter()
        .map(|f| format!("\"{}\"", f.replace('\\', "\\\\").replace('"', "\\\"")))
        .collect::<Vec<_>>()
        .join(", ");
    let q_min_json = json_num(q_min_seen);

    let record = format!(
        "{{\n  \"schema\": \"marfagenez.experiment-result.v3\",\n  \"experiment_id\": \"EXP-CWPSTAR\",\n  \
         \"model_commit\": \"{commit}\",\n  \"prereg\": {{\"path\": \"docs/PREREG-CLAIM-PSTAR.md\", \
         \"sha256\": \"{prereg_sha}\"}},\n  \
         \"measured\": {{\"model\": \"ClosureWorld CW2 (core/src/closure_dyn.rs)\", \
         \"not_model\": \"organism/cell models of results/EXP-2xx; not the Rust compartment ledger\", \
         \"quantity\": \"death step as a function of the repair price P\", \
         \"quantity_kind\": \"threshold of closure price P* = I/w\"}},\n  \
         \"what_varies\": {{\"varied\": [\"price\", \"income I\", \"wear w\", \"initial stock S\"], \
         \"fixed\": [\"repair rate 0.02/step\", \"substrate per unit 1.0\", \"uptake 2.0 substrate\", \
         \"leak 0.02\", \"parts 4/4 no part wear\", \"no reactions\", \"horizon {HORIZON}\"]}},\n  \
         \"instrument\": {{\"path\": \"core/src/bin/exp_pstar_cliff.rs\", \
         \"binary\": \"core/target/release/exp_pstar_cliff\", \
         \"command\": \"exp_pstar_cliff --out results/experiments/EXP-CWPSTAR --commit <sha> --prereg-sha <sha>\"}},\n  \
         \"arms_total\": {arms_total},\n  \"arms_preregistered\": {frozen_total},\n  \"arms_preregistered_agreeing\": {frozen_ok},\n  \"arms_extra\": {extra_total},\n  \"arms_agreeing_with_frozen_curve\": {deaths_ok},\n  \"created_at\": \"2026-12-08\",\n  \"seed\": null,\n  \"rng_version\": \"none (deterministic world)\",\n  \"command\": \"exp_pstar_cliff --out results/experiments/EXP-CWPSTAR --commit {commit} --prereg-sha {prereg_sha}\",\n  \"verdict\": {{\"kind\": \"{kind}\", \"rows_as_predicted\": {frozen_ok}, \"rows_total\": {frozen_total}, \n         \"control_drift_max\": {control_drift:.3e}, \"q_at_death_min\": {q_min_json}, \n         \"ledger_residual_max\": {ledger_max:.3e}, \"bisection_rel_error_max\": {bisect_max_rel:.3e}, \n         \"failures\": [{failures_json}]}},\n  \
         \"bisections\": [\n{bisects}  ],\n  \"post_hoc\": {{\"label\": \"после прогона, НЕ предсказано пре-регом: почему бисекция не сошлась\", \n         \"flicker_empty_pool\": [\n{post_hoc}  ]}},\n  \"arms\": [\n{rows}  ]\n}}\n"
    );

    std::fs::create_dir_all(&out_dir).expect("out dir");
    std::fs::write(format!("{out_dir}/run-pstar.json"), record).expect("record");
    std::fs::write(format!("{out_dir}/trace-arms.csv"), trace).expect("trace");
    println!("arms: {arms_total}, agreeing with the frozen curve: {deaths_ok}");
    println!("record: {out_dir}/run-pstar.json");
}
