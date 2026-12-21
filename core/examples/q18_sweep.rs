//! Q-18 stage-1 EXPLORATORY sweep — PREREG-Q18-machinery-carrier
//! (frozen at commit `812dd49b`, cycle 1445, docs/prereg/PREREG-Q18-machinery-carrier.md §2).
//!
//! Vehicle: a cargo **example** (Path B, reviewer turn 10 B1). Examples are built
//! but NOT executed by the gates (`cargo build --release --bins --examples`), so the
//! live `#[test]` count stays 889 and the sweep runs only via a deliberate:
//!
//!   cargo run --release --example q18_sweep > results/q18_stage1_sweep.log
//!
//! NO claims. Exploratory only: the band criterion is PRINTED, not asserted;
//! a negative outcome is recorded once as a design result (frozen stop rule §2).
//! Stage 2 confirmatory opens only if a band with binding_k is found.
//!
//! Grid (36 deterministic runs, prereg §2 operative line 53):
//!   cap_build {0.10, 0.20, 0.40} x cap_wear {0.25, 0.50}
//!   x cap_rebuild_parts {0.5, 1.5} x decay {0.01, 0.02, 0.04}; horizon 3000 steps.
//! (Erratum, recorded not edited: frozen prereg line 51 says "part_rate" where the
//! operative line 53 replaces part_rate with decay; this harness follows line 53.)
//!
//! Conventions stated explicitly (reviewer turn 10 C9/B2/C2):
//! - Per-step binding log uses POST-STEP state: after `net.step()` returns, cap =
//!   `net.repair_capability`, room = (caps[FOOD] - held[FOOD]).max(0), env =
//!   `net.env_food` — the same state the next step's uptake would see.
//! - Step index printed is `NetStep.step` (the world's own 1-based counter,
//!   "step index after the step", production.rs:1294-1295), not a loop index.
//! - Books: the frozen prereg §2 initialization tops the boundary up AFTER
//!   `Net::new_research` (template production.rs:7150-7151), which injects mass
//!   outside the ledger (start_mass is fixed inside new()). The operative books
//!   check is therefore: energy residual closes to 1e-9 outright, and the mass
//!   residual equals EXACTLY the named t0 top-up injection (captured as book0_mass)
//!   to 1e-9 at end of every run and on death — no other leak is tolerated.
//!   `verify(1e-9)` itself is matched: the only tolerated violation is
//!   `Violation::Mass` with residual == book0_mass.

use medium_core::closure_dyn::Violation;
use medium_core::production::{Net, ProductionRules, FOOD, PART, SKIN, SKIN_FULL};

const HORIZON: usize = 3000;
const WINDOW: usize = 300;
const EPS_NODE: f64 = 0.05;
const DELTA_BAND: f64 = 0.05;
const TOL: f64 = 1e-9;
const N_NODES: usize = 4;

// Frozen constants (prereg §2). `sane()` is private, so the harness asserts the
// frozen field values explicitly before every `new_research` (reviewer turn 10 C5).
const UPTAKE_MAX: f64 = 2.0;
const CAPS_FOOD: f64 = 1.0;
const MAINTENANCE: f64 = 0.6;

/// The frozen configuration, field by field (prereg §2 lines 47-53).
/// Deviations from the FINDING-2121 template are named there
/// (chain_scale 1.0 vs 16; horizon 3000 vs 1000; cap_rebuild_parts > 0;
/// decay grid; part_rate fixed 0.02).
fn frozen_rules(cap_build: f64, cap_wear: f64, cap_rebuild_parts: f64, decay: f64) -> ProductionRules {
    let mut rules = ProductionRules {
        food_inflow: 2.0,
        uptake_max: UPTAKE_MAX,
        cap_energy_per_unit: 0.0,
        energy_inflow: 1.0,
        ..ProductionRules::research()
    };
    rules.decay = decay;
    rules.repair_rate = 0.05;
    rules.repair_energy_per_unit = 0.5;
    rules.chain_scale = 1.0; // named deviation: template FINDING-2121 uses 16
    rules.part_rate = 0.02; // fixed template value (A3)
    rules.repair_tract = true;
    rules.cap_build = cap_build;
    rules.cap_wear = cap_wear;
    rules.cap_rebuild_parts = cap_rebuild_parts;
    rules.repair_nodes = N_NODES;
    rules.machinery_gates_chain = false;
    rules.caps = [1.0, 0.4, 0.4, 0.4, 2.0];
    rules.initial = [0.0, 0.20, 0.05, 0.10, SKIN_FULL];
    rules.units_at_birth = 1;
    rules.divide_above = None;
    rules.uptake_integrity = 0.0;
    // research() defaults kept (prereg A7 list): maintenance 0.6, q_min 0.2,
    // env_food 2.0, initial_energy 0.0, divide_keep 0.5, plasticity false,
    // self_influence false, memory_rate None, slow_start None, repair_drop_at None,
    // divide_per_cell false, creation_energy_per_unit None, skin_supply 0.0,
    // strict_energy/strict_creation/pay_creation true, part_production true,
    // repair_from_parts true.

    // C5: assert every frozen constant this harness relies on (sane() is private).
    assert!(rules.enabled, "frozen config: enabled");
    assert!(rules.uptake_max == UPTAKE_MAX, "frozen config: uptake_max");
    assert!(rules.caps[FOOD] == CAPS_FOOD, "frozen config: caps[FOOD]");
    assert!(rules.maintenance == MAINTENANCE, "frozen config: maintenance");
    assert!(rules.food_inflow == 2.0, "frozen config: food_inflow");
    assert!(rules.energy_inflow == 1.0, "frozen config: energy_inflow");
    assert!(rules.env_food == 2.0, "frozen config: env_food");
    assert!(rules.decay == decay, "frozen config: decay grid value");
    assert!(rules.q_min == 0.2, "frozen config: q_min");
    assert!(rules.repair_rate == 0.05, "frozen config: repair_rate");
    assert!(rules.repair_energy_per_unit == 0.5, "frozen config: repair_energy_per_unit");
    assert!(rules.part_rate == 0.02, "frozen config: part_rate fixed");
    assert!(rules.chain_scale == 1.0, "frozen config: chain_scale deviation");
    assert!(rules.cap_energy_per_unit == 0.0, "frozen config: cap_energy_per_unit");
    assert!(rules.uptake_integrity == 0.0, "frozen config: uptake_integrity");
    assert!(rules.repair_tract, "frozen config: repair_tract");
    assert!(rules.repair_nodes == N_NODES, "frozen config: repair_nodes");
    assert!(rules.cap_build == cap_build, "frozen config: cap_build grid value");
    assert!(rules.cap_wear == cap_wear, "frozen config: cap_wear grid value");
    assert!(
        rules.cap_rebuild_parts == cap_rebuild_parts && rules.cap_rebuild_parts > 0.0,
        "frozen config: cap_rebuild_parts grid value (parts-limited mandatory)"
    );
    assert!(!rules.machinery_gates_chain, "frozen config: machinery_gates_chain");
    assert!(rules.caps == [1.0, 0.4, 0.4, 0.4, 2.0], "frozen config: caps");
    assert!(
        rules.initial == [0.0, 0.20, 0.05, 0.10, SKIN_FULL],
        "frozen config: initial"
    );
    assert!(rules.units_at_birth == 1, "frozen config: units_at_birth");
    assert!(rules.divide_above.is_none(), "frozen config: divide_above None");
    assert!(rules.part_production, "frozen config: part_production");
    assert!(rules.repair_from_parts, "frozen config: repair_from_parts");
    assert!(rules.skin_supply == 0.0, "frozen config: skin_supply");
    assert!(rules.strict_energy, "frozen config: strict_energy");
    assert!(rules.strict_creation, "frozen config: strict_creation");
    assert!(rules.pay_creation, "frozen config: pay_creation");
    assert!(!rules.plasticity, "frozen config: plasticity off (A7)");
    assert!(!rules.self_influence, "frozen config: self_influence off (A7)");
    assert!(rules.memory_rate.is_none(), "frozen config: memory_rate None (A7)");
    assert!(rules.slow_start.is_none(), "frozen config: slow_start None (A7)");
    assert!(rules.repair_drop_at.is_none(), "frozen config: repair_drop_at None (A7)");
    assert!(!rules.divide_per_cell, "frozen config: divide_per_cell off (A7)");
    assert!(
        rules.creation_energy_per_unit.is_none(),
        "frozen config: creation_energy_per_unit None (A7)"
    );
    rules
}

/// Build one frozen world: new_research + the frozen boundary top-up (§2 B1,
/// template production.rs:7150-7151) + initial node caps [1.0; 4].
fn build(cap_build: f64, cap_wear: f64, cap_rebuild_parts: f64, decay: f64) -> Net {
    let rules = frozen_rules(cap_build, cap_wear, cap_rebuild_parts, decay);
    let mut net = match Net::new_research(rules) {
        Ok(n) => n,
        Err(_) => panic!("frozen config refused by new_research (NotSane or DeadAtStart)"),
    };
    // Boundary top-up to full, exactly as the frozen prereg §2 prescribes:
    // integrity(0) = 1.0, S = capacity() = units * caps[SKIN] = 2.0.
    let add = net.capacity() - net.held[SKIN].get();
    net.held[SKIN].add(add);
    net.repair_nodes_cap = vec![1.0; N_NODES]; // prereg §2 initial
    net.repair_capability = 1.0;
    net
}

/// Fail-closed books check (reviewer turn 10 (e), FINDING-2114 precedent).
///
/// The frozen top-up injects `book0_mass` outside the ledger at t0 (named in the
/// prereg §2 initialization decision); everything else must close to 1e-9.
/// Checked at end of every run AND on death.
fn check_books(net: &Net, book0_mass: f64, tag: &str, when: &str) {
    assert!(
        net.energy_residual().abs() < TOL,
        "Q18 {tag} {when}: energy books do not close: {:e}",
        net.energy_residual()
    );
    assert!(
        (net.mass_residual() - book0_mass).abs() < TOL,
        "Q18 {tag} {when}: mass leaked beyond the named t0 top-up injection: \
         residual {:e} vs book0 {:e}",
        net.mass_residual(),
        book0_mass
    );
    match net.verify(TOL) {
        Ok(_) => {}
        Err(Violation::Mass { residual }) => assert!(
            (residual - book0_mass).abs() < TOL,
            "Q18 {tag} {when}: verify Mass violation beyond the named top-up: {:e} vs {:e}",
            residual,
            book0_mass
        ),
        Err(Violation::Energy { residual }) => {
            panic!("Q18 {tag} {when}: verify Energy violation: {:e}", residual)
        }
        Err(Violation::NotFinite { field }) => {
            panic!("Q18 {tag} {when}: verify NotFinite field {field}")
        }
    }
}

struct WinRow {
    nodes: [f64; N_NODES],
    cap: f64,
    bind1: bool,
    bind05: bool,
}

/// Full per-run record (prereg §2 printout). main() reads the band-relevant
/// fields; the rest are printed in the Q18 SUM line at the point of construction.
#[allow(dead_code)]
struct RunOut {
    death: Option<usize>,
    alive_end: bool,
    end_cap: f64,
    win_cap_mean: f64,
    win_node_min: [f64; N_NODES],
    win_node_max: [f64; N_NODES],
    zero_nodes: usize,
    bind1_endpoint: bool,
    bind1_window: usize,
    bind05_endpoint: bool,
    bind05_window: usize,
    win_len: usize,
    skin_end: f64,
    integrity_end: f64,
    parts_end: f64,
    divides: usize,
    book0_mass: f64,
}

fn run(tag: &str, cap_build: f64, cap_wear: f64, cap_rebuild_parts: f64, decay: f64) -> RunOut {
    let mut net = build(cap_build, cap_wear, cap_rebuild_parts, decay);
    assert!(
        net.repair_nodes_cap.len() == N_NODES,
        "Q18 {tag}: expected {N_NODES} machinery nodes"
    );
    // Books baseline immediately after the frozen top-up (the named injection).
    let book0_mass = net.mass_residual();
    let book0_energy = net.energy_residual();
    assert!(
        book0_energy.abs() < TOL,
        "Q18 {tag} t0: energy books open unclean: {:e}",
        book0_energy
    );
    // alive() at t=0 (prereg printout), post-top-up run-start state.
    println!(
        "Q18 RUN {tag} t0: alive={} integrity={:.6} skin={:.6} cap={:.6} nodes={:?} \
         book0_mass={:.6e} book0_energy={:.6e}",
        net.alive(),
        net.integrity(),
        net.held[SKIN].get(),
        net.repair_capability,
        net.repair_nodes_cap,
        book0_mass,
        book0_energy
    );

    let mut death: Option<usize> = None;
    let mut win: Vec<WinRow> = Vec::new();
    for _ in 0..HORIZON {
        let st = net.step();
        // B3 + C9: per-step binding log for the frozen k-set {1.0, 0.5}, POST-STEP
        // state (cap/room/env after the step — what the next uptake would see).
        // C2: step index is the world's own counter (NetStep.step, 1-based).
        let cap = net.repair_capability;
        let room = (CAPS_FOOD - net.held[FOOD].get()).max(0.0);
        let env = net.env_food.get();
        let a1 = UPTAKE_MAX * cap.powf(1.0);
        let a05 = UPTAKE_MAX * cap.powf(0.5);
        let bind1 = a1 <= room.min(env);
        let bind05 = a05 <= room.min(env);
        println!(
            "Q18 STEP {tag} step={} cap={:.6} room={:.6} env={:.6} \
             A1={:.6} bind1={} A05={:.6} bind05={}",
            st.step, cap, room, env, a1, bind1, a05, bind05
        );
        if !st.applied || net.dead() {
            death = Some(st.step);
            // (e): books on death, fail-closed.
            check_books(&net, book0_mass, tag, "death");
            println!(
                "Q18 DEATH {tag} step={} integrity={:.6} skin={:.6} cap={:.6} nodes={:?}",
                st.step,
                net.integrity(),
                net.held[SKIN].get(),
                net.repair_capability,
                net.repair_nodes_cap
            );
            break;
        }
        let nodes: [f64; N_NODES] = [
            net.repair_nodes_cap[0],
            net.repair_nodes_cap[1],
            net.repair_nodes_cap[2],
            net.repair_nodes_cap[3],
        ];
        win.push(WinRow { nodes, cap, bind1, bind05 });
        if win.len() > WINDOW {
            win.remove(0);
        }
    }

    // Capability-mean identity (:1132-1133) — the harness's reading must hold exactly.
    let n = net.repair_nodes_cap.len() as f64;
    let mean = net.repair_nodes_cap.iter().sum::<f64>() / n;
    assert!(
        (mean - net.repair_capability).abs() < 1e-12,
        "Q18 {tag}: repair_capability != mean(nodes): {} vs {}",
        net.repair_capability,
        mean
    );
    // (e): books at end of every run, fail-closed.
    check_books(&net, book0_mass, tag, "end");

    let alive_end = net.alive();
    let skin_end = net.held[SKIN].get();
    let integrity_end = net.integrity();
    let parts_end = net.held[PART].get();
    let divides = net.divides;

    // C1: guard the empty window (death at the first step must not abort the grid).
    if win.is_empty() {
        println!(
            "Q18 SUM {tag}: death={:?} alive_end={} window EMPTY (death before any \
             logged step) — window stats skipped; not band-eligible",
            death, alive_end
        );
        return RunOut {
            death,
            alive_end,
            end_cap: net.repair_capability,
            win_cap_mean: f64::NAN,
            win_node_min: [f64::NAN; N_NODES],
            win_node_max: [f64::NAN; N_NODES],
            zero_nodes: N_NODES,
            bind1_endpoint: false,
            bind1_window: 0,
            bind05_endpoint: false,
            bind05_window: 0,
            win_len: 0,
            skin_end,
            integrity_end,
            parts_end,
            divides,
            book0_mass,
        };
    }

    let w = &win[win.len().saturating_sub(WINDOW)..];
    let wlen = w.len();
    let mut win_node_min = [1.0f64; N_NODES];
    let mut win_node_max = [0.0f64; N_NODES];
    let mut cap_sum = 0.0;
    let mut bind1_window = 0usize;
    let mut bind05_window = 0usize;
    for row in w.iter() {
        cap_sum += row.cap;
        if row.bind1 {
            bind1_window += 1;
        }
        if row.bind05 {
            bind05_window += 1;
        }
        for i in 0..N_NODES {
            if row.nodes[i] < win_node_min[i] {
                win_node_min[i] = row.nodes[i];
            }
            if row.nodes[i] > win_node_max[i] {
                win_node_max[i] = row.nodes[i];
            }
        }
    }
    let zero_nodes = win_node_min.iter().filter(|&&x| x <= EPS_NODE).count();
    let last = &w[w.len() - 1];
    let bind1_endpoint = last.bind1;
    let bind05_endpoint = last.bind05;
    let end_cap = last.cap;

    // C5: end-of-run per-node recomputation of the machinery step (:1109-1130),
    // mirroring the SEQUENTIAL per-node parts spend (:1116 take inside the loop)
    // with a local parts counter — later nodes see what earlier nodes left.
    let surplus = (net.energy.get() - MAINTENANCE).max(0.0).min(1.0);
    let mut local_parts = net.held[PART].get();
    for i in 0..N_NODES {
        let r = net.repair_nodes_cap[i];
        let wanted = cap_build * (1.0 - r) * surplus * r; // :1111
        let affordable = local_parts / cap_rebuild_parts; // :1112-1119
        let grow = affordable.min(wanted);
        let spent = (grow * cap_rebuild_parts).min(local_parts); // :1116 take
        local_parts -= spent;
        println!(
            "Q18 NODE {tag} i={} r={:.6} wanted={:.6} affordable={:.6} grow={:.6} \
             spent={:.6} local_parts_after={:.6}",
            i, r, wanted, affordable, grow, spent, local_parts
        );
    }
    println!(
        "Q18 SUM {tag}: death={:?} alive_end={} end_cap={:.6} win_cap_mean={:.6} \
         win_len={} win_node_min={:?} win_node_max={:?} zero_nodes={} \
         bind1_end={} bind1_win={}/{} bind05_end={} bind05_win={}/{} \
         skin={:.6} integ={:.6} parts={:.6} divides={} book0_mass={:.6e}",
        death,
        alive_end,
        end_cap,
        cap_sum / wlen as f64,
        wlen,
        win_node_min,
        win_node_max,
        zero_nodes,
        bind1_endpoint,
        bind1_window,
        wlen,
        bind05_endpoint,
        bind05_window,
        wlen,
        skin_end,
        integrity_end,
        parts_end,
        divides,
        book0_mass
    );

    RunOut {
        death,
        alive_end,
        end_cap,
        win_cap_mean: cap_sum / wlen as f64,
        win_node_min,
        win_node_max,
        zero_nodes,
        bind1_endpoint,
        bind1_window,
        bind05_endpoint,
        bind05_window,
        win_len: wlen,
        skin_end,
        integrity_end,
        parts_end,
        divides,
        book0_mass,
    }
}

fn main() {
    println!(
        "Q18 stage-1 EXPLORATORY sweep — PREREG-Q18-machinery-carrier (frozen 812dd49b). \
         36 deterministic runs, horizon {HORIZON}, window {WINDOW}, EPS_NODE {EPS_NODE}, \
         DELTA_BAND {DELTA_BAND}. No claims; band criterion printed, not asserted."
    );
    // Band criterion (prereg §2, exploratory — printed, not asserted):
    // among runs alive at HORIZON with zero_nodes==0 and per-node window min > EPS_NODE:
    // >=3 distinct window-mean capability values with pairwise separation >= DELTA_BAND,
    // AND exists a point with binding_k=true for k=1.0 in the frozen window
    // (endpoint AND >=50% of the WINDOW steps; transient dip mid-run does not count).
    let mut band_points: Vec<(String, f64, bool)> = Vec::new();
    for cb in [0.10f64, 0.20, 0.40] {
        for cw in [0.25f64, 0.50] {
            for crp in [0.5f64, 1.5] {
                for dec in [0.01f64, 0.02, 0.04] {
                    let tag = format!("cb={cb} cw={cw} crp={crp} dec={dec}");
                    let o = run(&tag, cb, cw, crp, dec);
                    let alive_full = o.death.is_none() && o.alive_end;
                    let min_node = o
                        .win_node_min
                        .iter()
                        .cloned()
                        .fold(1.0f64, f64::min);
                    // A1 frozen window: endpoint AND >=50% of the stationarity window.
                    let binding_frozen_window = o.bind1_endpoint
                        && o.win_len > 0
                        && o.bind1_window * 2 >= o.win_len;
                    if alive_full && o.zero_nodes == 0 && min_node > EPS_NODE {
                        band_points.push((tag, o.win_cap_mean, binding_frozen_window));
                    }
                }
            }
        }
    }
    // Distinct values with pairwise separation >= DELTA_BAND (greedy on the sorted
    // line is the optimal max pairwise-separated subset — reviewer turn 10 (c)).
    let mut vals: Vec<f64> = band_points.iter().map(|p| p.1).collect();
    vals.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let mut distinct: Vec<f64> = Vec::new();
    for v in vals {
        if distinct.last().map_or(true, |&d| (v - d).abs() >= DELTA_BAND) {
            distinct.push(v);
        }
    }
    let any_binding = band_points.iter().any(|p| p.2);
    let band_met = distinct.len() >= 3 && any_binding;
    println!(
        "Q18 BAND CRITERION (exploratory): eligible_points={} distinct_cap_values={} {:?} \
         any_binding_k1_frozen_window={} => BAND {}",
        band_points.len(),
        distinct.len(),
        distinct,
        any_binding,
        if band_met { "MET" } else { "NOT MET" }
    );
    if !band_met {
        // Frozen stop rule §2, verbatim wording: record once, no claim, stage 2 stays closed.
        println!(
            "Q18 NEGATIVE DESIGN RESULT (record once, no claim, stage 2 stays closed): \
             полоса не найдена в этой замороженной сетке и конфигурации"
        );
    }
}
