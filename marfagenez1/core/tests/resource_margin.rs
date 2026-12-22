// Q-191: deterministic two-snapshot runtime bridge for MATH-PILOT-01.
//
// Scope boundary: this is one synthetic Shared/allocated() flow witness per arm.
// It does NOT confirm historical n58-n62, L4, a population, reproduction, or evolution.
// The essential set E and per-process ratios are test-declared analytic overlays,
// not runtime-derived quantities. env.theta is a separate runtime parameter.
//
// Only Shared/allocated() is witnessed. Greedy rates() uses per-process substrate
// and differs. lambda_cap applies to constraint producers, whereas the pilot
// resource overlay R_i is inputs-only; infinite caps make lambda_cap neutral here.

use medium_core::constraint_closure::{Net, Process};
use medium_core::constraint_dynamics::{Env, Rationing, World, C_C, FOOD, MOL_A, MOL_BD, WASTE};
use medium_core::genome::Genome;
use std::collections::HashMap;

const EPS: f64 = 1.0e-9;
const RHO: f64 = 0.33;
const NEW_RHO: f64 = 0.9;
const ENV_THETA: f64 = 0.5;
const LABELS: [&str; 9] = [
    "A_demand",
    "G_demand",
    "Gn_demand",
    "Gf_demand",
    "A_supply",
    "Gf_supply",
    "A_expensive",
    "Gf_expensive",
    "Gf_tau",
];

#[derive(Clone, Copy)]
struct Expected {
    label: &'static str,
    arm: &'static str,
    food: f64,
    d: &'static [f64],
    lambda0: [f64; 2],
    v0: &'static [f64],
    x1: [f64; 6],
    cm1: [f64; 5],
    lambda1: [f64; 2],
    v1: &'static [f64],
    rd: [f64; 2],
    rtau: [f64; 2],
    m0: [f64; 2],
    m1: [f64; 2],
    tau1_new: [f64; 2],
    m1_new: [f64; 2],
    tau_change: bool,
}

fn expected(label: &str) -> Expected {
    match label {
        "A_demand" => Expected {
            label: "A_demand",
            arm: "A",
            food: 1.0,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4],
            lambda0: [1.0, 0.35714285714285715],
            v0: &[
                1.0,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
            ],
            x1: [0.0, 1.0, 0.5, 0.5, 1.1428571428571428, 0.14285714285714285],
            cm1: [
                1.2857142857142858,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
            ],
            lambda1: [0.0, 0.35714285714285715],
            v1: &[
                0.0,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
            ],
            rd: [1.0, 2.8],
            rtau: [0.33, 0.33],
            m0: [0.67, 0.076],
            m1: [-0.33, 0.076],
            tau1_new: [0.33, 0.33],
            m1_new: [-0.33, 0.076],
            tau_change: false,
        },
        "G_demand" => Expected {
            label: "G_demand",
            arm: "G",
            food: 1.0,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4, 0.6],
            lambda0: [1.0, 0.29411764705882354],
            v0: &[
                1.0,
                0.11764705882352941,
                0.11764705882352941,
                0.11764705882352941,
                0.11764705882352941,
                0.11764705882352941,
                0.17647058823529413,
            ],
            x1: [0.0, 1.0, 0.5, 0.5, 1.1176470588235294, 0.11764705882352941],
            cm1: [
                1.411764705882353,
                1.1176470588235294,
                1.1176470588235294,
                1.1176470588235294,
                1.1176470588235294,
            ],
            lambda1: [0.0, 0.29411764705882354],
            v1: &[
                0.0,
                0.11764705882352941,
                0.11764705882352941,
                0.11764705882352941,
                0.11764705882352941,
                0.11764705882352941,
                0.17647058823529413,
            ],
            rd: [1.0, 3.4],
            rtau: [0.33, 0.33],
            m0: [0.67, -0.122],
            m1: [-0.33, -0.122],
            tau1_new: [0.33, 0.33],
            m1_new: [-0.33, -0.122],
            tau_change: false,
        },
        "Gn_demand" => Expected {
            label: "Gn_demand",
            arm: "Gn",
            food: 1.0,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4, 0.4],
            lambda0: [1.0, 0.3125],
            v0: &[1.0, 0.125, 0.125, 0.125, 0.125, 0.125, 0.125],
            x1: [0.0, 1.0, 0.5, 0.5, 1.125, 0.125],
            cm1: [1.375, 1.125, 1.125, 1.125, 1.125],
            lambda1: [0.0, 0.3125],
            v1: &[0.0, 0.125, 0.125, 0.125, 0.125, 0.125, 0.125],
            rd: [1.0, 3.2],
            rtau: [0.33, 0.33],
            m0: [0.67, -0.056],
            m1: [-0.33, -0.056],
            tau1_new: [0.33, 0.33],
            m1_new: [-0.33, -0.056],
            tau_change: false,
        },
        "Gf_demand" => Expected {
            label: "Gf_demand",
            arm: "Gf",
            food: 1.0,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4, 1.0],
            lambda0: [0.5, 0.35714285714285715],
            v0: &[
                0.5,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.5,
            ],
            x1: [0.0, 1.0, 0.5, 0.5, 1.1428571428571428, 0.14285714285714285],
            cm1: [
                1.2857142857142858,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
            ],
            lambda1: [0.0, 0.35714285714285715],
            v1: &[
                0.0,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.0,
            ],
            rd: [2.0, 2.8],
            rtau: [0.33, 0.33],
            m0: [0.34, 0.076],
            m1: [-0.66, 0.076],
            tau1_new: [0.33, 0.33],
            m1_new: [-0.66, 0.076],
            tau_change: false,
        },
        "A_supply" => Expected {
            label: "A_supply",
            arm: "A",
            food: 3.0,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4],
            lambda0: [1.0, 0.35714285714285715],
            v0: &[
                1.0,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
            ],
            x1: [2.0, 1.0, 0.5, 0.5, 1.1428571428571428, 0.14285714285714285],
            cm1: [
                1.2857142857142858,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
            ],
            lambda1: [1.0, 0.35714285714285715],
            v1: &[
                1.0,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
            ],
            rd: [1.0, 2.8],
            rtau: [0.33, 0.33],
            m0: [2.67, 0.076],
            m1: [1.67, 0.076],
            tau1_new: [0.33, 0.33],
            m1_new: [1.67, 0.076],
            tau_change: false,
        },
        "Gf_supply" => Expected {
            label: "Gf_supply",
            arm: "Gf",
            food: 3.0,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4, 1.0],
            lambda0: [1.0, 0.35714285714285715],
            v0: &[
                1.0,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                1.0,
            ],
            x1: [1.0, 2.0, 0.5, 0.5, 1.1428571428571428, 0.14285714285714285],
            cm1: [
                1.2857142857142858,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
            ],
            lambda1: [0.5, 0.7142857142857143],
            v1: &[
                0.5,
                0.2857142857142857,
                0.2857142857142857,
                0.2857142857142857,
                0.2857142857142857,
                0.2857142857142857,
                0.5,
            ],
            rd: [2.0, 2.8],
            rtau: [0.33, 0.33],
            m0: [2.34, 0.076],
            m1: [0.34, 1.076],
            tau1_new: [0.33, 0.33],
            m1_new: [0.34, 1.076],
            tau_change: false,
        },
        "A_expensive" => Expected {
            label: "A_expensive",
            arm: "A",
            food: 0.4,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4],
            lambda0: [0.4, 0.35714285714285715],
            v0: &[
                0.4,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
            ],
            x1: [0.0, 0.4, 0.5, 0.5, 1.1428571428571428, 0.14285714285714285],
            cm1: [
                1.2857142857142858,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
            ],
            lambda1: [0.0, 0.14285714285714285],
            v1: &[
                0.0,
                0.05714285714285714,
                0.05714285714285714,
                0.05714285714285714,
                0.05714285714285714,
                0.05714285714285714,
            ],
            rd: [1.0, 2.8],
            rtau: [0.33, 0.33],
            m0: [0.07, 0.076],
            m1: [-0.33, -0.524],
            tau1_new: [0.33, 0.33],
            m1_new: [-0.33, -0.524],
            tau_change: false,
        },
        "Gf_expensive" => Expected {
            label: "Gf_expensive",
            arm: "Gf",
            food: 0.4,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4, 1.0],
            lambda0: [0.2, 0.35714285714285715],
            v0: &[
                0.2,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.2,
            ],
            x1: [0.0, 0.4, 0.5, 0.5, 1.1428571428571428, 0.14285714285714285],
            cm1: [
                1.2857142857142858,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
            ],
            lambda1: [0.0, 0.14285714285714285],
            v1: &[
                0.0,
                0.05714285714285714,
                0.05714285714285714,
                0.05714285714285714,
                0.05714285714285714,
                0.05714285714285714,
                0.0,
            ],
            rd: [2.0, 2.8],
            rtau: [0.33, 0.33],
            m0: [-0.26, 0.076],
            m1: [-0.66, -0.524],
            tau1_new: [0.33, 0.33],
            m1_new: [-0.66, -0.524],
            tau_change: false,
        },
        "Gf_tau" => Expected {
            label: "Gf_tau",
            arm: "Gf",
            food: 2.8,
            d: &[1.0, 0.4, 0.4, 0.4, 0.4, 0.4, 1.0],
            lambda0: [1.0, 0.35714285714285715],
            v0: &[
                1.0,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                0.14285714285714285,
                1.0,
            ],
            x1: [0.8, 2.0, 0.5, 0.5, 1.1428571428571428, 0.14285714285714285],
            cm1: [
                1.2857142857142858,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
                1.1428571428571428,
            ],
            lambda1: [0.4, 0.7142857142857143],
            v1: &[
                0.4,
                0.2857142857142857,
                0.2857142857142857,
                0.2857142857142857,
                0.2857142857142857,
                0.2857142857142857,
                0.4,
            ],
            rd: [2.0, 2.8],
            rtau: [0.33, 0.33],
            m0: [2.14, 0.076],
            m1: [0.14, 1.076],
            tau1_new: [0.9, 0.33],
            m1_new: [-1.0, 1.076],
            tau_change: true,
        },
        _ => panic!("unknown Q-191 arm {label}"),
    }
}

#[derive(Clone, Copy)]
struct ResourceView {
    a: f64,
    d: f64,
    tau: f64,
    m: f64,
    lambda: f64,
}

#[derive(Clone, Copy)]
struct Overlay {
    resources: [ResourceView; 2],
    rates: [f64; 8],
    essential: bool,
}

#[derive(Clone, Copy)]
struct ArmOutcome {
    x1: [f64; 6],
    m0: [f64; 2],
    m1: [f64; 2],
    m1_new: [f64; 2],
    essential0: bool,
    essential1: bool,
    essential1_new: bool,
}

struct Book {
    x: [f64; 6],
    cm: [f64; 5],
    base_made: f64,
    process_loss: f64,
}

fn assert_close(actual: f64, expected: f64, context: &str) {
    assert!(
        (actual - expected).abs() <= EPS,
        "{context}: actual={actual:.17}, expected={expected:.17}"
    );
}

fn assert_slice(actual: &[f64], expected: &[f64], context: &str) {
    assert_eq!(actual.len(), expected.len(), "{context}: length");
    for (i, (&a, &e)) in actual.iter().zip(expected.iter()).enumerate() {
        assert_close(a, e, &format!("{context}[{i}]"));
    }
}

fn padded(values: &[f64]) -> [f64; 8] {
    assert!(values.len() <= 8);
    let mut out = [0.0; 8];
    out[..values.len()].copy_from_slice(values);
    out
}

fn on_for(n: usize) -> [bool; 8] {
    assert!(n <= 8);
    let mut on = [false; 8];
    for item in on.iter_mut().take(n) {
        *item = true;
    }
    on
}

fn genome(arm: &str) -> Genome {
    let mut g = Genome::founder();
    assert_close(
        g.degrade,
        0.10,
        "founder default degrade before neutralization",
    );
    match arm {
        "A" => {}
        "G" | "Gn" => {
            let mult = if arm == "G" { 1.5 } else { 1.0 };
            let mut dup = g.procs[1].clone();
            dup.id = "p_g1".to_string();
            dup.vmax *= mult;
            if arm == "G" {
                let mut needs = Vec::new();
                for (i, n) in dup.needs.iter().enumerate() {
                    if i % 2 == 0 {
                        needs.push(*n);
                    }
                }
                dup.needs = needs;
            }
            let new_idx = g.procs.len();
            for j in 0..g.producers.len() {
                let mirror: Vec<(usize, i64)> = g.producers[j]
                    .iter()
                    .filter(|(pi, _)| *pi == 1)
                    .map(|(_, q)| (new_idx, *q))
                    .collect();
                g.producers[j].extend(mirror);
            }
            g.procs.push(dup);
        }
        "Gf" => {
            let mut dup = g.procs[0].clone();
            dup.id = "p_gf".to_string();
            g.procs.push(dup);
        }
        _ => panic!("unknown genome arm {arm}"),
    }
    // C1/C3: wear is neutralized in the description BEFORE to_net().
    g.degrade = 0.0;
    g
}

fn make_world(e: &Expected) -> World {
    let g = genome(e.arm);
    let n = g.procs.len();
    assert_eq!(n, e.d.len(), "{}: process count", e.label);
    let net = g.to_net();
    assert_eq!(net.mols, 6);
    assert_eq!(net.processes.len(), n);
    assert_eq!(net.constraints.len(), 5);
    for c in &net.constraints {
        assert_close(c.degrade, 0.0, "constraint degrade after to_net");
        assert_close(c.maint, 0.0, "constraint maintenance");
        assert_close(
            c.theta,
            ENV_THETA,
            "description theta is not analytic theta_i",
        );
    }

    let mut env = Env::default();
    env.food_in = 0.0;
    env.energy_in = 0.0;
    env.cost = [0.0; 8];
    env.theta = ENV_THETA;
    env.pay_base_from_food = false;
    env.rationing = Rationing::Shared;
    env.catalysis_gain = 0.0;
    env.catalysis_leak = 0.0;
    env.catalysis_cost = false;
    env.catalysis_in_demand = false;
    env.rate_scale = [1.0; 8];
    env.demand_scale = [1.0; 8];

    let mut w = World::new(net, env);
    w.x = [e.food, 1.0, 0.5, 0.5, 1.0, 0.0];
    w.cm = [1.0; 5];
    w.energy = 100.0;
    w.step = 0;
    w.rows.clear();
    w.on = on_for(n);
    w.forced_zero = [false; 5];
    w.external_base = [0.0; 5];
    w.external_mol = [0.0; 6];
    w.cap = [f64::INFINITY; 5];
    w.energy_deficit = 0.0;
    w.base_starved = 0.0;
    w.base_made = 0.0;
    w.base_paid = 0.0;
    w
}

fn assert_neutral(w: &World, e: &Expected) {
    let n = e.d.len();
    assert_eq!(w.net.processes.len(), n, "{}: processes", e.label);
    assert_eq!(w.net.constraints.len(), 5);
    assert_eq!(w.env.food_in, 0.0);
    assert_eq!(w.env.energy_in, 0.0);
    assert_eq!(w.env.cost, [0.0; 8]);
    assert_eq!(w.env.theta, ENV_THETA);
    assert!(
        (ENV_THETA - RHO).abs() > 0.1,
        "env.theta must stay distinct from analytic rho"
    );
    assert!(!w.env.pay_base_from_food);
    assert_eq!(w.env.rationing, Rationing::Shared);
    assert_eq!(w.env.catalysis_gain, 0.0);
    assert_eq!(w.env.catalysis_leak, 0.0);
    assert!(!w.env.catalysis_cost);
    assert!(!w.env.catalysis_in_demand);
    assert_eq!(w.env.rate_scale, [1.0; 8]);
    assert_eq!(w.env.demand_scale, [1.0; 8]);
    assert_eq!(w.on, on_for(n), "{}: full on vector", e.label);
    assert_eq!(w.forced_zero, [false; 5]);
    assert_eq!(w.external_base, [0.0; 5]);
    assert_eq!(w.external_mol, [0.0; 6]);
    assert!(w
        .cap
        .iter()
        .all(|v| v.is_infinite() && v.is_sign_positive()));
    assert_close(w.energy, 100.0, "neutral energy");
    assert_slice(&w.cf(), &[1.0; 5], "neutral cf");
    for c in &w.net.constraints {
        assert_close(c.degrade, 0.0, "neutral degrade");
        assert_close(c.maint, 0.0, "neutral maint");
    }
}

fn overlay(
    net: &Net,
    on: &[bool; 8],
    x: &[f64; 6],
    d: &[f64; 8],
    v: &[f64; 8],
    ratios: &[f64],
) -> Overlay {
    let n = net.processes.len();
    assert_eq!(ratios.len(), n);
    let mut demand = [0.0_f64; 6];
    let mut tau = [0.0_f64; 6];
    for i in 0..n {
        if !on[i] {
            continue;
        }
        for &(m, q) in &net.processes[i].inputs {
            if q > 0 {
                demand[m] += q as f64 * d[i];
                tau[m] = tau[m].max(ratios[i]);
            }
        }
    }
    let mut lambda = [1.0_f64; 6];
    for m in 0..6 {
        if demand[m] > 0.0 {
            lambda[m] = (x[m].max(0.0) / demand[m]).clamp(0.0, 1.0);
        }
    }
    let mut rates = [0.0; 8];
    let mut essential = true;
    for i in 0..n {
        if on[i] {
            let mut lam = 1.0_f64;
            for &(m, q) in &net.processes[i].inputs {
                if q > 0 {
                    lam = lam.min(lambda[m]);
                }
            }
            rates[i] = d[i] * lam;
        }
        let theta_i = ratios[i] * d[i];
        if v[i] + EPS < theta_i {
            essential = false;
        }
    }
    let mut resources = [ResourceView {
        a: 0.0,
        d: 0.0,
        tau: 0.0,
        m: 0.0,
        lambda: 1.0,
    }; 2];
    for (r, m) in [FOOD, MOL_A].into_iter().enumerate() {
        resources[r] = ResourceView {
            a: x[m],
            d: demand[m],
            tau: tau[m],
            m: x[m] - tau[m] * demand[m],
            lambda: lambda[m],
        };
    }
    Overlay {
        resources,
        rates,
        essential,
    }
}

fn verify_snapshot(
    w: &World,
    e: &Expected,
    snapshot: &str,
    x_expected: &[f64; 6],
    d_expected: &[f64],
    v_expected: &[f64],
    lambda_expected: [f64; 2],
    rd: [f64; 2],
    rtau: [f64; 2],
    m_expected: [f64; 2],
    ratios: &[f64],
) -> Overlay {
    assert_neutral(w, e);
    assert_slice(
        &w.x,
        x_expected,
        &format!("{} {} full x", e.label, snapshot),
    );
    assert_eq!(d_expected.len(), e.d.len());
    assert_eq!(v_expected.len(), e.d.len());
    assert_eq!(ratios.len(), e.d.len());
    let d_expected8 = padded(d_expected);
    let v_expected8 = padded(v_expected);
    let d_actual = w.demands();
    let v_actual = w.allocated();
    assert_slice(
        &d_actual,
        &d_expected8,
        &format!("{} {} demands", e.label, snapshot),
    );
    assert_slice(
        &v_actual,
        &v_expected8,
        &format!("{} {} allocated", e.label, snapshot),
    );

    let expected = overlay(
        &w.net,
        &on_for(e.d.len()),
        x_expected,
        &d_expected8,
        &v_expected8,
        ratios,
    );
    let actual = overlay(&w.net, &w.on, &w.x, &d_actual, &v_actual, ratios);
    assert_slice(
        &expected.rates,
        &v_expected8,
        &format!("{} {} frozen rate formula", e.label, snapshot),
    );
    assert_slice(
        &actual.rates,
        &v_actual,
        &format!("{} {} actual rate formula", e.label, snapshot),
    );
    assert_slice(
        &actual.rates,
        &expected.rates,
        &format!("{} {} expected/actual rates", e.label, snapshot),
    );
    assert_eq!(
        actual.essential, expected.essential,
        "{} {} essential witness",
        e.label, snapshot
    );

    for (r, m) in [FOOD, MOL_A].into_iter().enumerate() {
        for view in [&expected.resources[r], &actual.resources[r]] {
            assert_close(view.a, x_expected[m], "resource A");
            assert_close(view.d, rd[r], "resource D");
            assert_close(view.tau, rtau[r], "resource tau");
            assert_close(view.m, m_expected[r], "resource M");
            assert_close(view.lambda, lambda_expected[r], "resource lambda");
        }
        let name = if m == FOOD { "FOOD" } else { "MOL_A" };
        println!(
            "Q191 {} {} {} A_exp={:.12} A_act={:.12} D={:.12} tau={:.12} M_exp={:.12} M_act={:.12} lambda_exp={:.12} lambda_act={:.12}",
            e.label, snapshot, name,
            expected.resources[r].a, actual.resources[r].a,
            actual.resources[r].d, actual.resources[r].tau,
            expected.resources[r].m, actual.resources[r].m,
            expected.resources[r].lambda, actual.resources[r].lambda,
        );
    }
    println!(
        "Q191 {} {} rates_exp={:?} rates_act={:?} essential_exp={} essential_act={}",
        e.label, snapshot, expected.rates, actual.rates, expected.essential, actual.essential
    );
    actual
}

fn independent_book(w: &World, v: &[f64; 8]) -> Book {
    assert!(!w.env.pay_base_from_food);
    assert!(w.cap.iter().all(|x| x.is_infinite()));
    let n = w.net.processes.len();
    let mut gross_input = [0.0; 6];
    let mut delta = [0.0; 6];
    let mut process_loss = 0.0;
    for i in 0..n {
        if !w.on[i] || v[i] <= 0.0 {
            continue;
        }
        let p = &w.net.processes[i];
        for &(m, q) in &p.inputs {
            gross_input[m] += q as f64 * v[i];
            delta[m] -= q as f64 * v[i];
        }
        for &(m, q) in &p.outputs {
            if q > 0 {
                delta[m] += q as f64 * v[i];
            }
        }
        if p.loss > 0 {
            process_loss += p.loss as f64 * v[i];
            delta[WASTE] += p.loss as f64 * v[i];
        }
    }
    // Shared allocation must make every clamp inactive; outputs cannot fund inputs.
    for m in 0..6 {
        assert!(
            gross_input[m] <= w.x[m] + EPS,
            "input clamp active for molecule {m}"
        );
    }
    delta[FOOD] += w.env.food_in;
    for m in 0..6 {
        delta[m] += w.external_mol[m];
    }

    let mut cm = w.cm;
    let mut base_made = 0.0;
    for j in 0..4 {
        let c = &w.net.constraints[j];
        let mut made = 0.0;
        for &(i, q) in &c.producers {
            if w.on[i] {
                made += q as f64 * v[i];
            }
        }
        base_made += made;
        delta[WASTE] += c.degrade * w.cm[j];
        cm[j] = w.cm[j] + made - c.degrade * w.cm[j] + w.external_base[j];
        assert!(cm[j] >= -EPS);
    }
    let mut x = w.x;
    for m in 0..6 {
        x[m] += delta[m];
        assert!(x[m] >= -EPS, "negative independent stock {m}");
    }
    cm[C_C] = x[MOL_BD];
    Book {
        x,
        cm,
        base_made,
        process_loss,
    }
}

fn assert_processes_unchanged(before: &[Process], after: &[Process]) {
    assert_eq!(before.len(), after.len());
    for (a, b) in before.iter().zip(after.iter()) {
        assert_eq!(a.id, b.id);
        assert_eq!(a.inputs, b.inputs);
        assert_eq!(a.outputs, b.outputs);
        assert_eq!(a.needs, b.needs);
        assert_eq!(a.loss, b.loss);
        assert_close(a.vmax, b.vmax, "process vmax changed");
        assert_eq!(a.enabled, b.enabled);
    }
}

fn run_arm(label: &str) -> ArmOutcome {
    let e = expected(label);
    let mut w = make_world(&e);
    let n = e.d.len();
    let x0 = [e.food, 1.0, 0.5, 0.5, 1.0, 0.0];
    let ratios0 = vec![RHO; n];
    println!(
        "Q191 BEGIN {} arm={} stock_regime=x{:?}",
        e.label, e.arm, x0
    );
    let out0 = verify_snapshot(
        &w, &e, "t0", &x0, e.d, e.v0, e.lambda0, e.rd, e.rtau, e.m0, &ratios0,
    );

    // Greedy rates() is deliberately not the witness and must differ in this scarce arm.
    if label == "A_demand" {
        let greedy = w.rates();
        assert!(greedy
            .iter()
            .zip(e.v0.iter())
            .any(|(a, b)| (a - b).abs() > EPS));
        println!("Q191 A_demand greedy_rates_not_used={:?}", greedy);
    }

    let d0 = w.demands();
    assert_slice(&d0, &padded(e.d), "pre-step demands");
    let v0 = w.allocated();
    assert_slice(&v0, &padded(e.v0), "pre-step allocated");
    let book = independent_book(&w, &v0);
    assert_slice(&book.x, &e.x1, "independent book x1 vs frozen");
    assert_slice(&book.cm, &e.cm1, "independent book cm1 vs frozen");
    let before_x = w.x;
    let before_processes = w.net.processes.clone();
    let before_on = w.on;
    let before_rows = w.rows.len();
    let p_r = w.net.processes.iter().position(|p| p.id == "p_R").unwrap();
    assert!(w.net.processes[p_r].loss > 0);
    assert_close(
        book.process_loss,
        v0[p_r] * w.net.processes[p_r].loss as f64,
        "p_R is the only process loss",
    );

    // The return value and Row.alive are intentionally not used as evidence.
    let _ = w.step();
    assert_eq!(w.step, 1);
    assert_eq!(w.rows.len(), before_rows + 1);
    assert_eq!(w.rows[0].step, 1);
    assert_slice(&w.rows[0].rates, &v0, "row rates are allocated t0 rates");
    assert_close(w.rows[0].energy, 100.0, "row energy");
    assert_slice(&w.rows[0].cf, &[1.0; 5], "row cf");
    assert_processes_unchanged(&before_processes, &w.net.processes);
    assert_eq!(w.on, before_on, "step changed on vector");
    assert_slice(&w.x, &book.x, "step x vs independent exact book");
    assert_slice(&w.cm, &book.cm, "step cm vs independent exact book");
    assert_slice(&w.x, &e.x1, "step x vs frozen x1");
    assert_slice(&w.cm, &e.cm1, "step cm vs frozen cm1");
    assert_close(
        w.x[WASTE] - before_x[WASTE],
        book.process_loss,
        "WASTE includes p_R loss and zero degrade",
    );
    assert_close(w.base_made, book.base_made, "base_made book");
    assert_close(w.base_paid, 0.0, "base_paid neutral");
    assert_close(w.base_starved, 0.0, "base_starved neutral");
    assert_close(w.energy_deficit, 0.0, "energy_deficit neutral");
    assert_close(w.energy, 100.0, "energy unchanged");

    let mut ratios1 = vec![RHO; n];
    let out1 = verify_snapshot(
        &w, &e, "t1", &e.x1, e.d, e.v1, e.lambda1, e.rd, e.rtau, e.m1, &ratios1,
    );
    let mut out1_new = out1;
    if e.tau_change {
        ratios1[n - 1] = NEW_RHO;
        out1_new = verify_snapshot(
            &w,
            &e,
            "t1-new-tau",
            &e.x1,
            e.d,
            e.v1,
            e.lambda1,
            e.rd,
            e.tau1_new,
            e.m1_new,
            &ratios1,
        );
        assert!(out1.essential, "old-tau Gf arm must pass at t1");
        assert!(!out1_new.essential, "new-tau Gf arm must fail at t1");
        assert_close(out1.resources[0].m, 0.14, "old-tau FOOD margin");
        assert_close(out1_new.resources[0].m, -1.0, "new-tau FOOD margin");
    } else {
        ratios1.fill(RHO);
    }

    let expected0 = !matches!(label, "G_demand" | "Gn_demand" | "Gf_expensive");
    assert_eq!(out0.essential, expected0, "{} t0 contrast", label);
    let expected1 = matches!(label, "A_supply" | "Gf_supply" | "Gf_tau");
    assert_eq!(out1.essential, expected1, "{} t1 contrast", label);

    let outcome = ArmOutcome {
        x1: w.x,
        m0: [out0.resources[0].m, out0.resources[1].m],
        m1: [out1.resources[0].m, out1.resources[1].m],
        m1_new: [out1_new.resources[0].m, out1_new.resources[1].m],
        essential0: out0.essential,
        essential1: out1.essential,
        essential1_new: out1_new.essential,
    };
    println!(
        "Q191 END {} essential0={} essential1={} essential1_new={}",
        label, outcome.essential0, outcome.essential1, outcome.essential1_new
    );
    outcome
}

#[test]
fn q191_two_snapshot_resource_margin_witness() {
    let mut outcomes = HashMap::new();
    for label in LABELS {
        outcomes.insert(label, run_arm(label));
    }
    let get = |label: &str| outcomes.get(label).copied().unwrap();

    let a_demand = get("A_demand");
    let g_demand = get("G_demand");
    let gn_demand = get("Gn_demand");
    assert!(a_demand.m0[1] > 0.0);
    assert!(g_demand.m0[1] < 0.0 && gn_demand.m0[1] < 0.0);

    let a_supply = get("A_supply");
    let gf_supply = get("Gf_supply");
    assert!(gf_supply.x1[MOL_A] > a_supply.x1[MOL_A] + 0.5);
    assert!(gf_supply.essential1 && a_supply.essential1);

    let a_expensive = get("A_expensive");
    let gf_expensive = get("Gf_expensive");
    assert!(a_expensive.m0[0] > 0.0);
    assert!(gf_expensive.m0[0] < 0.0 && !gf_expensive.essential0);

    let gf_tau = get("Gf_tau");
    assert!(gf_tau.essential1 && !gf_tau.essential1_new);
    assert_close(gf_tau.m1[0], 0.14, "frozen old-tau contrast");
    assert_close(gf_tau.m1_new[0], -1.0, "frozen new-tau contrast");
    println!(
        "Q191 CONTRASTS demand_M_A A={:.12} G={:.12} Gn={:.12}; supply_x1_A A={:.12} Gf={:.12}; expensive_M_FOOD A={:.12} Gf={:.12}; tau_old={:.12} tau_new={:.12}",
        a_demand.m0[1], g_demand.m0[1], gn_demand.m0[1],
        a_supply.x1[MOL_A], gf_supply.x1[MOL_A],
        a_expensive.m0[0], gf_expensive.m0[0], gf_tau.m1[0], gf_tau.m1_new[0],
    );
}
