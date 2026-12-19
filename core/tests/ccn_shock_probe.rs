//! Разведка транзиента: где шок в ремонте всё-таки доходит до границы (цикл 1319).
//!
//! Стационар в этом мире насыщен по всем ограничениям (`cᶠ = 1`), поэтому шок меньше накопленного излишка
//! невидим. Единственное окно, где граница работает, — транзиент первых шагов (`min cᶠ_BD = 0.591`).
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T};

fn p(id: &str, inputs: &[(usize, i64)], outputs: &[(usize, i64)], needs: &[usize], loss: i64, vmax: f64) -> Process {
    Process { id: id.to_string(), inputs: inputs.to_vec(), outputs: outputs.to_vec(), needs: needs.to_vec(), loss, vmax, enabled: true }
}

fn c(id: &'static str, kind: &'static str, producers: &[(usize, i64)], requires: &[usize], degrade: f64) -> Constraint {
    Constraint { id, kind, producers: producers.to_vec(), degrade, maint: 0.010, requires: requires.to_vec(), theta: 0.5 }
}

fn base_net(deg_bd: f64, vmax_p4: f64) -> Net {
    Net {
        mols: 6,
        processes: vec![
            p("p1", &[(0, 1)], &[(1, 1)], &[0], 0, 1.00),
            p("p2", &[(1, 1)], &[(2, 1)], &[1], 0, 0.60),
            p("p3", &[(1, 1)], &[(3, 1)], &[1], 0, 0.40),
            p("p4", &[(3, 1)], &[(4, 1)], &[2], 0, vmax_p4),
            p("p5", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30),
            p("p6", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30),
            p("p7", &[(2, 1)], &[(0, 0)], &[3], 1, 0.25),
            p("p8", &[(5, 1)], &[], &[0], 1, 1.00),
        ],
        constraints: vec![
            c("T", "TRANSPORT", &[(4, 1)], &[3], 0.030),
            c("K", "CATALYSIS", &[(6, 1)], &[3], 0.030),
            c("R", "REPAIR", &[(5, 1)], &[3], 0.030),
            c("BD", "BOUNDARY", &[(3, 1)], &[2], deg_bd),
            Constraint { id: "C", kind: "COMPARTMENT", producers: vec![(3, 1)], degrade: 0.0, maint: 0.0, requires: vec![3, 0], theta: 0.5 },
        ],
    }
}

fn world_v3() -> World {
    let mut env = Env::default();
    env.energy_in = 0.80;
    for k in env.cost.iter_mut() {
        *k *= 2.0;
    }
    let mut w = World::new(base_net(0.150, 0.35), env);
    w.cm[C_T] = 1.5;
    w.cm[C_K] = 1.5;
    w.cm[C_R] = 1.5;
    w.cm[C_BD] = 0.90;
    w
}

fn run(mut w: World, horizon: usize, mut hook: impl FnMut(&mut World)) -> World {
    for _ in 0..horizon {
        hook(&mut w);
        w.step();
    }
    w
}

#[test]
fn transient_window_probe() {
    let a = run(world_v3(), 30, |_| {});
    println!(
        "PROBE3: cᶠ_BD по шагам 1..10: {:.3} {:.3} {:.3} {:.3} {:.3} {:.3} {:.3} {:.3} {:.3} {:.3}",
        a.rows[0].cf[C_BD], a.rows[1].cf[C_BD], a.rows[2].cf[C_BD], a.rows[3].cf[C_BD], a.rows[4].cf[C_BD],
        a.rows[5].cf[C_BD], a.rows[6].cf[C_BD], a.rows[7].cf[C_BD], a.rows[8].cf[C_BD], a.rows[9].cf[C_BD]
    );
    for &at in &[1usize, 2, 3, 5] {
        for &scale in &[0.5_f64, 0.1] {
            let s = run(world_v3(), 30, |w| {
                if w.step == at {
                    w.cm[C_R] *= scale;
                }
            });
            let d_bd = (a.rows[at + 1].cf[C_BD] - s.rows[at + 1].cf[C_BD]).abs();
            let d_bd5 = (a.rows[at + 5].cf[C_BD] - s.rows[at + 5].cf[C_BD]).abs();
            let d_t = (a.rows[at + 5].cf[C_T] - s.rows[at + 5].cf[C_T]).abs();
            let d_k = (a.rows[at + 5].cf[C_K] - s.rows[at + 5].cf[C_K]).abs();
            println!(
                "PROBE3 шок ×{scale} на {at}: Δcᶠ_BD через 1 шаг {d_bd:.5}, через 5 {d_bd5:.5}; Δcᶠ_T {d_t:.5}, Δcᶠ_K {d_k:.5}"
            );
        }
    }
}
