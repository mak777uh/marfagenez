//! EXP-2026-4108 — F-032 "RepairCapacity": capacity collapse vs upkeep affordability.
//!
//! Standalone main-owned driver for task EXP-2026-4108 (design:
//! `DESIGN-F032-COMPARTMENT-EXP-2026-4108.md`). It isolates the *upkeep* semantics of
//! F-032 (`cR*C* <= E`) without reusing `core/src/compartment.rs`, whose `repair_cost`
//! pays boundary repair `done` — a different quantity. The boundary is frozen:
//! `q=1, q_decay=0, repair_scale=0`, so no boundary payment participates.
//!
//! Model (F-032, `docs/FORMULA-REPAIR-CAPACITY.md`):
//! ```text
//! dC/dt  = (C0 - C)/tau - gamma*d*C
//! C*     = C0/(1 + tau*gamma*d)        closed form — never used for integration
//! gamma* = (C0 - Cmin)/(tau*d*Cmin)   collapse floor
//! cR*C*  <= E                         stationary affordability (upkeep of ability)
//! ```
//!
//! PREDICTION, before the code (C0=1 RU, tau=10 s, d=0.1, Cmin=0.5 RU, E=1 energy/s):
//!   (a) H       = (gamma 0.5, cR 1) -> Alive    (C*=2/3, upkeep 2/3 <= 1)
//!   (b) S       = (gamma 0.5, cR 2) -> Starved   (C*=2/3, upkeep 4/3  > 1)
//!   (c) C       = (gamma 2,   cR 2) -> Collapse (C*=1/3 < Cmin)
//!   (d) C-cheap = (gamma 2,   cR 1) -> Collapse: a cheaper upkeep cannot rescue a
//!       capacity already below the floor (F-032: gamma* = 1 is the collapse boundary).
//!
//! Integration: fixed-step RK4, independent of `stationary_capacity` (the closed form
//! appears only in diagnostics and gates). Deterministic: no RNG anywhere, seeds=[].
//! Outcomes: `Collapse` (finite crossing of Cmin), `Starved` (converged above the
//! floor, upkeep exceeds income), `Alive` (converged, upkeep affordable),
//! `BoundaryAsymptotic` (C(horizon) within 1e-12 of Cmin, no finite crossing).
//!
//! Output: full CSV trace to stdout (one row per 0.1 s plus the exact crossing and
//! the final point; enough to recompute C* and t_cross independently), run summary
//! and gate verdicts to stderr. Exit code is always 0; the analysis layer decides.

use std::io::Write;

const C0: f64 = 1.0;
const TAU: f64 = 10.0;
const D0: f64 = 0.1;
const CMIN: f64 = 0.5;
const E0: f64 = 1.0;
const HORIZON: f64 = 200.0;
const DT: f64 = 0.01;

#[derive(Clone, Copy)]
struct Cell {
    id: &'static str,
    gamma: f64,
    c_r: f64,
    d: f64,
    c_min: f64,
    e: f64,
    dt: f64,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Outcome {
    Collapse,
    Starved,
    Alive,
    BoundaryAsymptotic,
}

impl Outcome {
    fn name(self) -> &'static str {
        match self {
            Self::Collapse => "Collapse",
            Self::Starved => "Starved",
            Self::Alive => "Alive",
            Self::BoundaryAsymptotic => "BoundaryAsymptotic",
        }
    }
}

struct Point {
    t: f64,
    c: f64,
    record: &'static str,
}

struct Run {
    cell: Cell,
    outcome: Outcome,
    reason: String,
    t_cross: Option<f64>,
    c_end: f64,
    star: f64,
    points: Vec<Point>,
}

fn deriv(c: f64, gamma: f64, d: f64) -> f64 {
    (C0 - c) / TAU - gamma * d * c
}

/// Closed-form stationary capacity `C* = C0/(1 + tau*gamma*d)` (F-032).
fn closed_star(gamma: f64, d: f64) -> f64 {
    C0 / (1.0 + TAU * gamma * d)
}

fn simulate(cell: Cell) -> Run {
    let star = closed_star(cell.gamma, cell.d);
    let n = (HORIZON / cell.dt).round() as i64;
    let stride = ((0.1 / cell.dt).round() as i64).max(1);
    let mut c = C0;
    let mut points = vec![Point { t: 0.0, c, record: "trace" }];
    let mut t_cross = None;
    for i in 1..=n {
        let h = cell.dt;
        let k1 = deriv(c, cell.gamma, cell.d);
        let k2 = deriv(c + 0.5 * h * k1, cell.gamma, cell.d);
        let k3 = deriv(c + 0.5 * h * k2, cell.gamma, cell.d);
        let k4 = deriv(c + h * k3, cell.gamma, cell.d);
        let c_new = c + h / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4);
        let t_new = i as f64 * h;
        if t_cross.is_none() && c_new < cell.c_min {
            // exact linear interpolation of the Cmin crossing inside the step
            let frac = (c - cell.c_min) / (c - c_new);
            let tc = t_new - h + frac * h;
            t_cross = Some(tc);
            points.push(Point { t: tc, c: cell.c_min, record: "cross" });
        }
        c = c_new;
        let last = i == n;
        if last || i % stride == 0 {
            points.push(Point {
                t: t_new,
                c,
                record: if last { "final" } else { "trace" },
            });
        }
    }
    let c_end = c;
    let balance = cell.e - cell.c_r * c_end;
    let (outcome, reason) = if let Some(tc) = t_cross {
        (
            Outcome::Collapse,
            format!("crossed Cmin at t={tc:.4}s; capacity collapse (F-032 floor)"),
        )
    } else if (c_end - cell.c_min).abs() <= 1e-12 {
        (
            Outcome::BoundaryAsymptotic,
            format!(
                "C({HORIZON:.0}) within 1e-12 of Cmin; asymptotic boundary; no finite crossing"
            ),
        )
    } else if balance < -1e-9 {
        (
            Outcome::Starved,
            format!(
                "converged above floor; upkeep cR*C*={:.6e} exceeds income E={:.6e}",
                cell.c_r * c_end,
                cell.e
            ),
        )
    } else {
        (
            Outcome::Alive,
            format!(
                "converged; upkeep cR*C*={:.6e} affordable (balance {:+.6e})",
                cell.c_r * c_end,
                balance
            ),
        )
    };
    Run {
        cell,
        outcome,
        reason,
        t_cross,
        c_end,
        star,
        points,
    }
}

fn base(gamma: f64, c_r: f64) -> Cell {
    Cell {
        id: "",
        gamma,
        c_r,
        d: D0,
        c_min: CMIN,
        e: E0,
        dt: DT,
    }
}

fn cells() -> Vec<Cell> {
    let mut v = vec![
        Cell { id: "H", ..base(0.5, 1.0) },
        Cell { id: "S", ..base(0.5, 2.0) },
        Cell { id: "C", ..base(2.0, 2.0) },
        // isolation: cheap collapse stays collapse
        Cell { id: "C-cheap", ..base(2.0, 1.0) },
        // collapse-floor boundary diagnostics (cR=1)
        Cell { id: "bd-g0.99", ..base(0.99, 1.0) },
        Cell { id: "bd-g1.00", ..base(1.00, 1.0) },
        Cell { id: "bd-g1.01", ..base(1.01, 1.0) },
        // stationary affordability diagnostics (gamma=0.5, C*=2/3)
        Cell { id: "st-cR1.49", ..base(0.5, 1.49) },
        Cell { id: "st-cR1.50", ..base(0.5, 1.50) },
        Cell { id: "st-cR1.51", ..base(0.5, 1.51) },
        // controls
        Cell { id: "ctl-fires-collapse", d: 0.0, ..base(2.0, 1.0) },
        Cell { id: "ctl-fires-starved", ..base(0.5, 0.0) },
        Cell { id: "ctl-silent-capacity", ..base(0.5, 1.0) },
        Cell { id: "ctl-silent-starved", ..base(0.5, 1.0) },
        Cell { id: "ctl-specific-collapse", ..base(2.0, 0.0) },
        Cell {
            id: "ctl-specific-starved",
            c_min: 0.0,
            ..base(0.5, 2.0)
        },
    ];
    // convergence diagnostics: primary cells at dt in {0.02, 0.005, 0.0025}
    for (gid, g, cr) in [("H", 0.5, 1.0), ("S", 0.5, 2.0), ("C", 2.0, 2.0)] {
        for dt in [0.02, 0.005, 0.0025] {
            let id: &'static str = match (gid, dt) {
                ("H", 0.02) => "conv-H-dt0.02",
                ("H", 0.005) => "conv-H-dt0.005",
                ("H", 0.0025) => "conv-H-dt0.0025",
                ("S", 0.02) => "conv-S-dt0.02",
                ("S", 0.005) => "conv-S-dt0.005",
                ("S", 0.0025) => "conv-S-dt0.0025",
                ("C", 0.02) => "conv-C-dt0.02",
                ("C", 0.005) => "conv-C-dt0.005",
                ("C", 0.0025) => "conv-C-dt0.0025",
                _ => unreachable!(),
            };
            v.push(Cell {
                id,
                dt,
                ..base(g, cr)
            });
        }
    }
    v
}

fn main() {
    let runs: Vec<Run> = cells().into_iter().map(simulate).collect();
    let get = |id: &str| runs.iter().find(|r| r.cell.id == id).expect("unknown cell");

    // ---- CSV trace to stdout ----
    let mut out = std::io::stdout().lock();
    writeln!(
        out,
        "cell,gamma,cR,d,Cmin,E,dt,record,t,C,C_star,upkeep,balance,outcome,reason"
    )
    .unwrap();
    for r in &runs {
        let c = &r.cell;
        for p in &r.points {
            let upkeep = c.c_r * p.c;
            let balance = c.e - upkeep;
            writeln!(
                out,
                "{},{:.6},{:.6},{:.6},{:.6},{:.6},{},{},{:.6},{:.12e},{:.12e},{:.12e},{:+.12e},{},{}",
                c.id,
                c.gamma,
                c.c_r,
                c.d,
                c.c_min,
                c.e,
                c.dt,
                p.record,
                p.t,
                p.c,
                r.star,
                upkeep,
                balance,
                r.outcome.name(),
                r.reason
            )
            .unwrap();
        }
    }
    drop(out);

    // ---- run summary to stderr ----
    let mut err = std::io::stderr().lock();
    for r in &runs {
        let tc = match r.t_cross {
            Some(t) => format!("{t:.6}"),
            None => "NA".to_string(),
        };
        writeln!(
            err,
            "# RUN id={} gamma={} cR={} d={} Cmin={} dt={} outcome={} t_cross={} c_end={:.12e} C_star={:.12e} abs_err={:.3e}",
            r.cell.id,
            r.cell.gamma,
            r.cell.c_r,
            r.cell.d,
            r.cell.c_min,
            r.cell.dt,
            r.outcome.name(),
            tc,
            r.c_end,
            r.star,
            (r.c_end - r.star).abs()
        )
        .unwrap();
    }

    // ---- gates (design §Analysis) ----
    let mut passed = true;
    fn gate<W: Write>(err: &mut W, passed: &mut bool, n: u8, ok: bool, what: &str) {
        *passed &= ok;
        writeln!(
            err,
            "# GATE {n} {what} -> {}",
            if ok { "PASS" } else { "FAIL" }
        )
        .unwrap();
    }

    // GATE 1: primary cells land as predicted
    let g1 = get("H").outcome == Outcome::Alive
        && get("S").outcome == Outcome::Starved
        && get("C").outcome == Outcome::Collapse
        && get("C-cheap").outcome == Outcome::Collapse;
    gate(&mut err, &mut passed, 1, g1, "H=Alive S=Starved C=Collapse C-cheap=Collapse");

    // GATE 2: measured C* matches the closed form within 1e-9 (primary + isolation)
    let g2 = ["H", "S", "C", "C-cheap"]
        .iter()
        .all(|id| (get(id).c_end - get(id).star).abs() <= 1e-9);
    gate(&mut err, &mut passed, 2, g2, "abs_err(C*)<=1e-9 in primary/isolation");

    // GATE 3: gamma=1.01 crosses the floor at the closed-form t_cross (+/- 0.02 s)
    let bd = get("bd-g1.01");
    let b = 1.0 / TAU + bd.cell.gamma * bd.cell.d;
    let t_form =
        ((C0 - bd.star) / (bd.cell.c_min - bd.star)).abs().ln() / b;
    let g3 = bd.outcome == Outcome::Collapse
        && (bd.t_cross.unwrap() - t_form).abs() <= 0.02;
    writeln!(err, "#   bd-g1.01 t_cross_measured={:.6} t_cross_formula={:.6}", bd.t_cross.unwrap(), t_form).unwrap();
    gate(&mut err, &mut passed, 3, g3, "bd-g1.01 Collapse, t_cross matches formula (+/-0.02s)");

    // GATE 4: controls fire/silent/specific exactly as designed
    let g4 = get("ctl-fires-collapse").outcome == Outcome::Alive
        && get("ctl-fires-starved").outcome == Outcome::Alive
        && get("ctl-silent-capacity").outcome == Outcome::Alive
        && get("ctl-silent-starved").outcome == Outcome::Alive
        && get("ctl-specific-collapse").outcome == Outcome::Collapse
        && get("ctl-specific-starved").outcome == Outcome::Starved;
    gate(&mut err, &mut passed, 4, g4, "controls: fires/silent Alive, specific collapse/starved preserved");

    // GATE 5: primary outcomes converge under dt refinement (C* within 1e-7)
    let mut g5 = true;
    for id in ["H", "S", "C"] {
        let base_end = get(id).c_end;
        let base_out = get(id).outcome;
        for dt in [0.02, 0.005, 0.0025] {
            let tag = format!("conv-{id}-dt{dt}");
            let r = get(&tag);
            g5 &= r.outcome == base_out;
            g5 &= (r.c_end - base_end).abs() <= 1e-7;
        }
    }
    gate(&mut err, &mut passed, 5, g5, "dt-convergence: same outcomes, |C* diff|<=1e-7");

    // boundary diagnostics expectations (reported, not gated)
    writeln!(
        err,
        "#   bd-g0.99={} bd-g1.00={} st-cR1.49={} st-cR1.50={} st-cR1.51={}",
        get("bd-g0.99").outcome.name(),
        get("bd-g1.00").outcome.name(),
        get("st-cR1.49").outcome.name(),
        get("st-cR1.50").outcome.name(),
        get("st-cR1.51").outcome.name(),
    )
    .unwrap();

    writeln!(
        err,
        "# OUTCOME {}",
        if passed { "passed" } else { "failed" }
    )
    .unwrap();
    drop(err);
}
