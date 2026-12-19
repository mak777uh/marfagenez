//! Калибровка режима для `PREREG-CCN-003` (цикл 1319), второй проход.
//!
//! **Это калибровка, а не прогон:** гипотез не проверяет, клеймов не даёт.
//!
//! Первый проход показал две вещи, которые нельзя было увидеть на глаз:
//!
//! 1. `cᶠ = (cᵐ − θ)/(1 − θ)`, а живость требует `cᶠ ≥ θ`, значит живой мир требует `cᵐ ≥ θ + θ(1−θ) = 0.75`.
//!    Старт `cᵐ_BD = 0.55` поэтому **мёртв на первом шаге** — та же ошибка, что в prereg v1 (`cᶠ(t=0) = 0`);
//!    число `0.55` в первом черновике было выбрано как «чуть выше θ» и оказалось ниже живой полосы.
//! 2. При `cost×1.0` энергия уходит в сотни: `ene = min(1, E/10)` насыщается, и энергия перестаёт связывать.
//!    Связывающей она бывает только около `E ~ 6…9`, то есть при `cost×2.0` и `E_in ≤ 1.0`.
//!
//! Отсюда сетка: старт границы внутри живой полосы (`0.80…1.05`), `E_in` из `{0.6, 0.8, 1.0}`, `δ_BD` и
//! `vmax(p4)` — так, чтобы граница **работала** (не насыщена), но не падала ниже полосы.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T};

fn p(id: &str, inputs: &[(usize, i64)], outputs: &[(usize, i64)], needs: &[usize], loss: i64, vmax: f64) -> Process {
    Process { id: id.to_string(), inputs: inputs.to_vec(), outputs: outputs.to_vec(), needs: needs.to_vec(), loss, vmax, enabled: true }
}

fn c(id: &'static str, kind: &'static str, producers: &[(usize, i64)], requires: &[usize], degrade: f64) -> Constraint {
    Constraint { id, kind, producers: producers.to_vec(), degrade, maint: 0.010, requires: requires.to_vec(), theta: 0.5 }
}

fn base_net() -> Net {
    Net {
        mols: 6,
        processes: vec![
            p("p1", &[(0, 1)], &[(1, 1)], &[0], 0, 1.00),
            p("p2", &[(1, 1)], &[(2, 1)], &[1], 0, 0.60),
            p("p3", &[(1, 1)], &[(3, 1)], &[1], 0, 0.40),
            p("p4", &[(3, 1)], &[(4, 1)], &[2], 0, 0.50),
            p("p5", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30),
            p("p6", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30),
            p("p7", &[(2, 1)], &[(0, 0)], &[3], 1, 0.25),
            p("p8", &[(5, 1)], &[], &[0], 1, 1.00),
        ],
        constraints: vec![
            c("T", "TRANSPORT", &[(4, 1)], &[3], 0.030),
            c("K", "CATALYSIS", &[(6, 1)], &[3], 0.030),
            c("R", "REPAIR", &[(5, 1)], &[3], 0.030),
            c("BD", "BOUNDARY", &[(3, 1)], &[2], 0.020),
            Constraint { id: "C", kind: "COMPARTMENT", producers: vec![(3, 1)], degrade: 0.0, maint: 0.0, requires: vec![3, 0], theta: 0.5 },
        ],
    }
}

fn run_case(e_in: f64, deg_bd: f64, vmax_p4: f64, bd0: f64, horizon: usize) -> String {
    let mut net = base_net();
    net.processes[3].vmax = vmax_p4;
    net.constraints[3].degrade = deg_bd;
    let mut env = Env::default();
    env.energy_in = e_in;
    for k in env.cost.iter_mut() {
        *k *= 2.0;
    }
    let mut w = World::new(net, env);
    w.cm[C_T] = 1.5;
    w.cm[C_K] = 1.5;
    w.cm[C_R] = 1.5;
    w.cm[C_BD] = bd0;
    for _ in 0..horizon {
        w.step();
    }
    let t_loss_bd = w.t_loss(C_BD);
    let min_bd = w.rows.iter().map(|r| r.cf[C_BD]).fold(1.0_f64, f64::min);
    let max_bd = w.rows.iter().map(|r| r.cf[C_BD]).fold(0.0_f64, f64::max);
    let min_e = w.rows.iter().map(|r| r.energy).fold(f64::INFINITY, f64::min);
    let max_e = w.rows.iter().map(|r| r.energy).fold(0.0_f64, f64::max);
    let alive = w.alive_until();
    let flux_ok = w.alive_now();
    format!(
        "CALIB2 E_in={e_in:.2} δ_BD={deg_bd:.2} vmax_p4={vmax_p4:.2} bd0={bd0:.2} | жив до {alive:?} | \
t_loss(BD) {t_loss_bd:?} | cᶠ_BD {min_bd:.3}..{max_bd:.3} | E {min_e:.2}..{max_e:.2} | в конце жив+поток {flux_ok}"
    )
}

#[test]
fn calibration_sweep_v2() {
    println!("CALIB2: калибровка режима CCN-003, клеймов не даёт");
    for &e_in in &[0.6_f64, 0.8, 1.0] {
        for &dbd in &[0.060_f64, 0.100, 0.150] {
            for &v4 in &[0.25_f64, 0.35] {
                for &bd0 in &[0.80_f64, 0.90, 1.05] {
                    println!("{}", run_case(e_in, dbd, v4, bd0, 400));
                }
            }
        }
    }
}
