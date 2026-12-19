//! Калибровка `CCN-004` (цикл 1320): где ёмкостный стационар **жив** и **не насыщен**.
//!
//! Вывод: `cᵐ* = P·K/(δK + P)`, живость требует `cᵐ* ≥ 0.75` при `θ = 0.5`, и `cᶠ < 1` требует `cᵐ* < 1.0`.
//! Значит ёмкость обязана быть в полосе `0.75 ≤ K ≤ 1.0`, а производство — выше `3δ·K/(K − 0.75)`.
//! При `K = 1` это ровно `P ≥ 3δ`. Первый заход дал смерть везде: `v(p5) ≈ 0.07` при пороге `0.09`.
//! Калибровка ищет точку, где мир жив, стационар ниже потолка, и где сетка по `vmax(p4)` **пересекает**
//! порог — иначе закон `P ≥ 3δ` нечем проверить.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T};

fn p(id: &str, inputs: &[(usize, i64)], outputs: &[(usize, i64)], needs: &[usize], loss: i64, vmax: f64) -> Process {
    Process { id: id.to_string(), inputs: inputs.to_vec(), outputs: outputs.to_vec(), needs: needs.to_vec(), loss, vmax, enabled: true }
}

fn c(id: &'static str, kind: &'static str, producers: &[(usize, i64)], requires: &[usize], degrade: f64) -> Constraint {
    Constraint { id, kind, producers: producers.to_vec(), degrade, maint: 0.010, requires: requires.to_vec(), theta: 0.5 }
}

fn net(deg_other: f64, deg_bd: f64, vmax_p4: f64, boost: f64) -> Net {
    Net {
        mols: 6,
        processes: vec![
            p("p1", &[(0, 1)], &[(1, 1)], &[0], 0, 1.00),
            p("p2", &[(1, 1)], &[(2, 1)], &[1], 0, 0.60),
            p("p3", &[(1, 1)], &[(3, 1)], &[1], 0, 0.40),
            p("p4", &[(3, 1)], &[(4, 1)], &[2], 0, vmax_p4),
            p("p5", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30 * boost),
            p("p6", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30 * boost),
            p("p7", &[(2, 1)], &[(0, 0)], &[3], 1, 0.25 * boost),
            p("p8", &[(5, 1)], &[], &[0], 1, 1.00),
        ],
        constraints: vec![
            c("T", "TRANSPORT", &[(4, 1)], &[3], deg_other),
            c("K", "CATALYSIS", &[(6, 1)], &[3], deg_other),
            c("R", "REPAIR", &[(5, 1)], &[3], deg_other),
            c("BD", "BOUNDARY", &[(3, 1)], &[2], deg_bd),
            Constraint { id: "C", kind: "COMPARTMENT", producers: vec![(3, 1)], degrade: 0.0, maint: 0.0, requires: vec![3, 0], theta: 0.5 },
        ],
    }
}

fn run_case(deg_other: f64, deg_bd: f64, vmax_p4: f64, boost: f64, k_cap: f64, horizon: usize) -> String {
    let mut env = Env::default();
    env.energy_in = 0.80;
    for k in env.cost.iter_mut() {
        *k *= 2.0;
    }
    let mut w = World::new(net(deg_other, deg_bd, vmax_p4, boost), env);
    w.cm[C_T] = k_cap;
    w.cm[C_K] = k_cap;
    w.cm[C_R] = k_cap;
    w.cm[C_BD] = k_cap * 0.9;
    for j in 0..5 {
        w.cap[j] = k_cap;
    }
    for _ in 0..horizon {
        w.step();
    }
    let last = w.rows.last().unwrap();
    let p_bd = last.rates[3];
    let p_t = last.rates[4];
    let pred_bd = p_bd * k_cap / (deg_bd * k_cap + p_bd);
    let crit_bd = 3.0 * deg_bd * k_cap / (k_cap - 0.75);
    format!(
        "CALIB4 δ_o={deg_other:.3} δ_BD={deg_bd:.3} vmax_p4={vmax_p4:.2} boost={boost:.1} K={k_cap:.2} | \
жив до {:?} | cᶠ {:.3?} | P_BD {p_bd:.4} (порог {crit_bd:.4}), cᵐ_BD {:.4} против вывода {pred_bd:.4} | P_T {p_t:.4}",
        w.alive_until(),
        last.cf,
        w.cm[C_BD],
    )
}

#[test]
fn calibration_capped() {
    println!("CALIB4: калибровка ёмкостного режима, клеймов не даёт");
    for &d_other in &[0.010_f64, 0.020] {
        for &dbd in &[0.045_f64, 0.075] {
            for &v4 in &[0.50_f64, 0.80, 1.20] {
                for &k in &[0.85_f64, 0.95] {
                    println!("{}", run_case(d_other, dbd, v4, 2.0, k, 300));
                }
            }
        }
    }
}
