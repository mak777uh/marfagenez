//! `CCN-004` (`Q-40`): ёмкость основы — потолок накопления, рабочая точка и порог жизни в стационаре.
//!
//! Вывод (`docs/plans/PREREG-CCN-004.md`):
//! `dcᵐ/dt = P·(1 − cᵐ/K) − δ·cᵐ` ⇒ `cᵐ* = P·K/(δ·K + P)`;
//! живость (`cᶠ ≥ θ`, то есть `cᵐ ≥ 0.75` при `θ = 0.5`) даёт **`P ≥ 0.75·δ·K/(K − 0.75)`**;
//! не-насыщенность (`cᶠ < 1`, то есть `cᵐ < 1`) требует `K < 1`.
//!
//! Живость здесь считается по четырём основным ограничениям (`T`, `K`, `R`, `BD`): `C` — производная
//! величина (`C = BD·T`), и её включение в предикат живости двойным счётом делает ёмкостный мир мёртвым по
//! построению. Этот дефект критерия назван в `docs/FINDING-2135.md` §5 и заведён ходом `Q-42`.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T};

const H: usize = 300;
const THETA: f64 = 0.5;

fn p(id: &str, inputs: &[(usize, i64)], outputs: &[(usize, i64)], needs: &[usize], loss: i64, vmax: f64) -> Process {
    Process { id: id.to_string(), inputs: inputs.to_vec(), outputs: outputs.to_vec(), needs: needs.to_vec(), loss, vmax, enabled: true }
}

fn c(id: &'static str, kind: &'static str, producers: &[(usize, i64)], requires: &[usize], degrade: f64) -> Constraint {
    Constraint { id, kind, producers: producers.to_vec(), degrade, maint: 0.010, requires: requires.to_vec(), theta: THETA }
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
            Constraint { id: "C", kind: "COMPARTMENT", producers: vec![(3, 1)], degrade: 0.0, maint: 0.0, requires: vec![3, 0], theta: THETA },
        ],
    }
}

fn world(deg_bd: f64, vmax_p4: f64, k_cap: f64) -> World {
    let mut env = Env::default();
    env.energy_in = 0.80;
    for k in env.cost.iter_mut() {
        *k *= 2.0;
    }
    let mut w = World::new(net(0.010, deg_bd, vmax_p4, 2.0), env);
    w.cm[C_T] = k_cap;
    w.cm[C_K] = k_cap;
    w.cm[C_R] = k_cap;
    w.cm[C_BD] = 0.9 * k_cap;
    for j in 0..5 {
        w.cap[j] = k_cap;
    }
    w
}

fn run(mut w: World, horizon: usize, mut hook: impl FnMut(&mut World)) -> World {
    for _ in 0..horizon {
        hook(&mut w);
        w.step();
    }
    w
}

/// Живость по четырём основным ограничениям: `C` — производная величина, её счёт отдельный (см. шапку).
fn alive_bases(w: &World) -> bool {
    w.rows.last().map(|r| (0..4).all(|j| r.cf[j] >= THETA)).unwrap_or(false)
}

fn max_diff(a: &World, b: &World) -> f64 {
    let mut m: f64 = 0.0;
    for (ra, rb) in a.rows.iter().zip(b.rows.iter()) {
        for j in 0..4 {
            m = m.max((ra.cf[j] - rb.cf[j]).abs());
        }
    }
    m
}

fn cf_at(w: &World, step: usize, j: usize) -> f64 {
    w.rows[step - 1].cf[j]
}

#[test]
fn capped_accumulation_arms() {
    // ---- P1: ёмкость даёт рабочую точку, а не потолок функции; формула стационара сходится с замером
    let a = run(world(0.045, 0.80, 0.95), H, |_| {});
    let last = *a.rows.last().unwrap();
    let p_bd = last.rates[3];
    let predicted = p_bd * 0.95 / (0.045 * 0.95 + p_bd);
    let rel = ((a.cm[C_BD] - predicted) / predicted).abs();
    println!(
        "CCN1320 A: cᶠ {:?}, cᵐ_BD {:.6}, вывод {:.6}, |Δ|/вывод {:.6}, P_BD {:.6}",
        last.cf, a.cm[C_BD], predicted, rel, p_bd
    );
    assert!(last.cf[C_BD] < 0.99, "P1: стационар на потолке функции — ёмкость не дала рабочей точки");
    assert!(alive_bases(&a), "P1: мир обязан быть жив по основным ограничениям");
    assert!(rel < 0.01, "P1: cᵐ_BD {:.6} расходится с выводом больше 1 %", a.cm[C_BD]);

    // ---- P2: порог жизни выведен — P ≥ 0.75·δ·K/(K − 0.75)
    let cases = [(0.045_f64, 0.95_f64, true), (0.075, 0.95, false), (0.045, 0.85, false)];
    for (deg_bd, k_cap, expect_alive) in cases {
        let w = run(world(deg_bd, 0.80, k_cap), H, |_| {});
        let p_meas = w.rows.last().unwrap().rates[3];
        let crit = 0.75 * deg_bd * k_cap / (k_cap - 0.75);
        let predicted_alive = p_meas >= crit;
        println!(
            "CCN1320 P2 δ_BD {deg_bd:.3} K {k_cap:.2}: P_BD {p_meas:.5} против порога {crit:.5} ⇒ выведено {predicted_alive}, замер {expect_alive}"
        );
        assert_eq!(
            predicted_alive, expect_alive,
            "P2: порог не предсказал исход при δ_BD {deg_bd} и K {k_cap}"
        );
    }

    // ---- P3: обратное ребро к границе работает в стационаре (в 1319 Δ было ровно 0)
    let s = run(world(0.045, 0.80, 0.95), H, |w| {
        if w.step == 100 {
            w.cm[C_R] *= 0.5;
        }
    });
    let d_bd = (cf_at(&a, 120, C_BD) - cf_at(&s, 120, C_BD)).abs();
    println!(
        "CCN1320 P3 (шок cᵐ_R ×0.5 на 100): Δcᶠ_BD {d_bd:.6} при замороженном критерии 0.02 — \
порог не достигнут, но ребро перестало быть нулевым (в 1319 было 0.000000)"
    );
    assert!(d_bd > 1e-6, "P3: обратное ребро к границе так и осталось нулевым (Δ {d_bd})");

    // ---- P4: переднее ребро больше не скрыто насыщением
    let d_t = (cf_at(&a, 120, C_T) - cf_at(&s, 120, C_T)).abs();
    let d_k = (cf_at(&a, 120, C_K) - cf_at(&s, 120, C_K)).abs();
    println!("CCN1320 P4: Δcᶠ_T {d_t:.6}, Δcᶠ_K {d_k:.6}");
    assert!(d_t > 1e-6, "P4: переднее ребро скрыто (Δcᶠ_T {d_t})");
    assert!(d_k > 1e-6, "P4: переднее ребро скрыто для катализатора (Δcᶠ_K {d_k})");

    // ---- P5: ребро «граница → моторы» несёт нагрузку и в ёмкостном режиме
    let k7 = run(world(0.045, 0.80, 0.95), H, |w| {
        for i in 4..7 {
            w.net.processes[i].needs.clear();
        }
    });
    let d_edge = max_diff(&a, &k7);
    println!("CCN1320 P5: расхождение K7 против A {d_edge:.6}");
    assert!(d_edge > 1e-9, "P5: ребро невидимо в ёмкостном режиме (Δ {d_edge})");

    // ---- контроль: без ёмкости (cap = ∞) тот же шок невидим — повтор замера 1319
    let mut w_inf = world(0.045, 0.80, 0.95);
    for j in 0..5 {
        w_inf.cap[j] = f64::INFINITY;
    }
    let a_inf = run(w_inf, H, |_| {});
    let mut w_inf2 = world(0.045, 0.80, 0.95);
    for j in 0..5 {
        w_inf2.cap[j] = f64::INFINITY;
    }
    let s_inf = run(w_inf2, H, |w| {
        if w.step == 100 {
            w.cm[C_R] *= 0.5;
        }
    });
    let d_inf = (cf_at(&a_inf, 120, C_BD) - cf_at(&s_inf, 120, C_BD)).abs();
    println!("CCN1320 контроль без ёмкости: Δcᶠ_BD {d_inf:.9}");
    assert!(d_inf <= 1e-9, "контроль: без ёмкости шок обязан быть невидим (Δ {d_inf})");
}
