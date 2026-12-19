//! Плечи и контроли CCN-001 (`docs/plans/PREREG-CCN-001.md`, §3–§4) на динамике
//! `core/src/constraint_dynamics.rs`.
//!
//! Сеть — та же, что в статическом слое `core/src/constraint_closure.rs` (базовая сеть prereg §1).
//! Числа не подгоняются: старт `T = K = R = 0.5` при `θ = 0.5` — это ровно prereg §1.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T, FOOD, MOL_B};

fn p(
    id: &str,
    inputs: &[(usize, i64)],
    outputs: &[(usize, i64)],
    needs: &[usize],
    loss: i64,
    vmax: f64,
) -> Process {
    Process {
        id: id.to_string(),
        inputs: inputs.to_vec(),
        outputs: outputs.to_vec(),
        needs: needs.to_vec(),
        loss,
        vmax,
        enabled: true,
    }
}

fn c(
    id: &'static str,
    kind: &'static str,
    producers: &[(usize, i64)],
    requires: &[usize],
    degrade: f64,
) -> Constraint {
    Constraint {
        id,
        kind,
        producers: producers.to_vec(),
        degrade,
        maint: 0.010,
        requires: requires.to_vec(),
        theta: 0.5,
    }
}

/// Базовая сеть prereg §1 (вещества: FOOD 0, A 1, B 2, P 3, BD 4, WASTE 5;
/// ограничения: T 0, K 1, R 2, BD 3, C 4).
fn base_net() -> Net {
    Net {
        mols: 6,
        processes: vec![
            p("p1", &[(0, 1)], &[(1, 1)], &[0], 0, 1.00), // FOOD -> A, нужен T
            p("p2", &[(1, 1)], &[(2, 1)], &[1], 0, 0.60), // A -> B, нужен K
            p("p3", &[(1, 1)], &[(3, 1)], &[1], 0, 0.40), // A -> P, нужен K
            p("p4", &[(3, 1)], &[(4, 1)], &[2], 0, 0.50), // P -> BD, нужен R
            p("p5", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30), // B -> T, нужен BD
            p("p6", &[(2, 1)], &[(0, 0)], &[3], 1, 0.30), // B -> R, нужен BD
            p("p7", &[(2, 1)], &[(0, 0)], &[3], 1, 0.25), // B -> K, нужен BD
            p("p8", &[(5, 1)], &[], &[0], 1, 1.00),       // WASTE -> сток, нужен T
        ],
        constraints: vec![
            c("T", "TRANSPORT", &[(4, 1)], &[3], 0.030),
            c("K", "CATALYSIS", &[(6, 1)], &[3], 0.030),
            c("R", "REPAIR", &[(5, 1)], &[3], 0.030),
            c("BD", "BOUNDARY", &[(3, 1)], &[2], 0.020),
            Constraint {
                id: "C",
                kind: "COMPARTMENT",
                producers: vec![(3, 1)],
                degrade: 0.0,
                maint: 0.0,
                requires: vec![3, 0],
                theta: 0.5,
            },
        ],
    }
}

/// Мир с заданной стартовой основой `T`, `K`, `R` (prereg §1: `0.5`).
fn world(start_bases: f64) -> World {
    let mut w = World::new(base_net(), Env::default());
    w.cm[C_T] = start_bases;
    w.cm[C_K] = start_bases;
    w.cm[C_R] = start_bases;
    w
}

fn run(mut w: World, horizon: usize, mut hook: impl FnMut(&mut World)) -> World {
    for _ in 0..horizon {
        hook(&mut w);
        w.step();
    }
    w
}

fn report(name: &str, w: &World) {
    println!(
        "{name}: жив до {:?}, t_loss T {:?} K {:?} R {:?} BD {:?}, энергия {:.3}, cf {:.3?}",
        w.alive_until(),
        w.t_loss(C_T),
        w.t_loss(C_K),
        w.t_loss(C_R),
        w.t_loss(C_BD),
        w.energy,
        w.cf()
    );
}

#[test]
fn ccn_arms_and_controls() {
    const H: usize = 2000;

    // ---------- Старт, замороженный prereg §1 (основа T = K = R = 0.5 при θ = 0.5)
    let frozen = world(0.5);
    let cf0 = frozen.cf();
    println!("CCN1318 старт prereg v1: cf при t=0 {:?}", cf0);
    assert_eq!(cf0[C_T], 0.0, "старт prereg: функция T не может быть нулевой");
    let frozen = run(frozen, 100, |_| {});
    report("CCN1318 A(v1)", &frozen);
    let froze_needed = frozen.rows.iter().take(100).any(|r| !r.alive);
    assert!(froze_needed, "v1: baseline обязан быть мёртв на первых 100 шагах");

    // ---------- Тот же мир, но старт выше порога (CCN-002): основа 0.8
    let a = run(world(0.8), H, |_| {});
    report("CCN1318 A", &a);
    assert_eq!(a.alive_until(), Some(H), "A: baseline обязан жить весь горизонт");

    let b = run(world(0.8), H, |w| {
        w.on[6] = false; // p7 выключен с шага 0
    });
    report("CCN1318 B (p7 off)", &b);

    let c_arm = run(world(0.8), H, |w| {
        w.on[3] = false; // p4 выключен с шага 0
    });
    report("CCN1318 C (p4 off)", &c_arm);

    let d = run(world(0.8), H, |w| {
        if w.step < 300 {
            w.on[6] = false;
        } else {
            w.on[6] = true;
            if w.step == 300 {
                w.cm[C_K] += 1.0;
            }
        }
    });
    report("CCN1318 D (возврат K на 300)", &d);

    let e = run(world(0.8), H, |w| {
        w.on[6] = false;
        if w.step == 300 {
            w.x[FOOD] += 0.6;
            w.x[MOL_B] += 0.6;
            w.energy += 2.0;
        }
    });
    report("CCN1318 E (sham на 300)", &e);

    let f = run(world(0.8), H, |w| {
        w.forced_zero[C_T] = true; // функция, не материал
    });
    report("CCN1318 F (cᶠ_T = 0)", &f);

    // ---------- Контроли §4
    let k1 = run(world(0.8), 600, |w| {
        w.env.food_in = 0.0;
        w.env.energy_in = 0.0;
    });
    report("CCN1318 K1 (закрытая система)", &k1);

    let k2 = run(world(0.8), H, |w| {
        w.on[3] = false;
    });
    report("CCN1318 K2 (как C)", &k2);

    let k3 = run(world(0.8), H, |w| {
        w.on[6] = false;
        w.external_base[C_K] = 0.05;
    });
    report("CCN1318 K3 (K извне)", &k3);

    let k4 = run(world(0.8), H, |w| {
        w.on[3] = false;
        w.external_base[C_BD] = 0.05;
    });
    report("CCN1318 K4 (BD извне)", &k4);

    let k5 = run(world(0.8), H, |w| {
        w.on[3] = false;
        for j in 0..4 {
            w.net.constraints[j].degrade = 0.0;
        }
    });
    report("CCN1318 K5 (δ=0, p4 off)", &k5);

    let k6 = run(world(0.8), H, |w| {
        w.on[6] = false;
        w.env.food_in = 5.0;
        w.env.energy_in = 10.0;
    });
    report("CCN1318 K6 (ресурсы ×5, p7 off)", &k6);

    let k7 = run(world(0.8), H, |w| {
        w.net.processes[4].needs.clear(); // p5 больше не требует BD
    });
    report("CCN1318 K7 (разорванный граф)", &k7);
}

#[test]
fn ccn_arms_v2() {
    const H: usize = 2000;
    // PREREG-CCN-002 §1: старт основы 1.5 (cᶠ = 1 при θ = 0.5), возврат на шаге 20 внутри 23-шагового окна.
    let a = run(world(1.5), H, |_| {});
    report("CCN1318v2 A", &a);
    assert!(a.alive_now(), "A: живой мир обязан нести поток");
    let min_bd = a.rows.iter().map(|r| r.cf[C_BD]).fold(1.0_f64, f64::min);
    let min_t = a.rows.iter().map(|r| r.cf[C_T]).fold(1.0_f64, f64::min);
    let min_e = a.rows.iter().map(|r| r.energy).fold(f64::INFINITY, f64::min);
    println!("CCN1318v2 A: минимумы за горизонт — cf(BD) {min_bd:.4}, cf(T) {min_t:.4}, энергия {min_e:.4}");
    assert_eq!(a.alive_until(), Some(H), "A(v2): baseline обязан жить весь горизонт");

    let b = run(world(1.5), H, |w| {
        w.on[6] = false;
    });
    report("CCN1318v2 B (p7 off)", &b);
    let t_k = b.t_loss(C_K).expect("K обязан потеряться без производителя");
    assert!(t_k <= 400, "B: t_loss(K) = {t_k}, критерий ≤ 400");
    // Затухание: с момента, когда функция K упала в нуль, p2/p3 обязаны стоять до конца горизонта.
    let zero_at = b
        .rows
        .iter()
        .position(|r| r.cf[C_K] <= 0.0)
        .expect("K обязан упасть в нуль, а не только ниже θ");
    // Первая строка с нулём несёт скорости шага, на котором нуль наступил: считаем со следующей.
    let stood = b.rows[zero_at + 1..]
        .iter()
        .filter(|r| r.rates[1] == 0.0 && r.rates[2] == 0.0)
        .count();
    let tail = b.rows.len() - zero_at - 1;
    println!(
        "CCN1318v2 B: t_loss(K) {t_k}, функция K в нуле с шага {}, стоят {stood}/{tail}",
        b.rows[zero_at].step
    );
    assert_eq!(stood, tail, "B: после нуля K процессы p2/p3 обязаны стоять до конца");

    let c_arm = run(world(1.5), H, |w| {
        w.on[3] = false;
    });
    report("CCN1318v2 C (p4 off)", &c_arm);
    let t_bd = c_arm.t_loss(C_BD).expect("BD обязан потеряться без производства");
    assert!(t_bd <= 600, "C: t_loss(BD) = {t_bd}, критерий ≤ 600");

    let d = run(world(1.5), H, |w| {
        if w.step < 20 {
            w.on[6] = false;
        } else {
            w.on[6] = true;
            if w.step == 20 {
                w.cm[C_K] += 1.0;
            }
        }
    });
    report("CCN1318v2 D (возврат K на 20)", &d);
    let after = d.rows.iter().skip(20).all(|r| r.cf.iter().all(|c| *c >= 0.5));
    println!("CCN1318v2 D: после шага 20 все cᶠ ≥ 0.5: {after}");
    assert!(after, "D: возврат механизма и основы обязан восстановить функцию");

    let e = run(world(1.5), H, |w| {
        w.on[6] = false;
        if w.step == 20 {
            w.x[FOOD] += 0.6;
            w.x[MOL_B] += 0.6;
            w.energy += 2.0;
        }
    });
    report("CCN1318v2 E (sham на 20)", &e);
    let alive_d = d.alive_until().unwrap_or(0);
    let alive_e = e.alive_until().unwrap_or(0);
    println!("CCN1318v2 H5: жизнь D {alive_d} против sham {alive_e}");
    assert!(
        alive_d.saturating_sub(alive_e) >= 300,
        "H5: sham не отличим от возврата — {alive_d} против {alive_e}"
    );

    let f = run(world(1.5), H, |w| {
        w.forced_zero[C_T] = true;
    });
    report("CCN1318v2 F (cᶠ_T = 0)", &f);
    for j in 0..4 {
        let t = f.t_loss(j).expect("при нулевом транспорте ограничение обязано упасть");
        assert!(t <= 800, "F: t_loss({j}) = {t}, критерий ≤ 800");
    }

    let k1 = run(world(1.5), 600, |w| {
        w.env.food_in = 0.0;
        w.env.energy_in = 0.0;
    });
    report("CCN1318v2 K1 (закрытая система)", &k1);
    assert!(
        k1.alive_until().unwrap_or(0) <= 300,
        "K1: смерть обязана прийти не позже 300 шагов, жив до {:?}",
        k1.alive_until()
    );

    let k3 = run(world(1.5), H, |w| {
        w.on[6] = false;
        w.external_base[C_K] = 0.05;
    });
    report("CCN1318v2 K3 (K извне)", &k3);
    assert_eq!(k3.alive_until(), Some(H), "K3: подпитка катализатора обязана сохранять жизнь");

    let k4 = run(world(1.5), H, |w| {
        w.on[3] = false;
        w.external_base[C_BD] = 0.05;
    });
    report("CCN1318v2 K4 (BD извне)", &k4);
    assert_eq!(k4.alive_until(), Some(H), "K4: подпитка границы обязана сохранять жизнь");

    let k5 = run(world(1.5), H, |w| {
        w.on[3] = false;
        for j in 0..4 {
            w.net.constraints[j].degrade = 0.0;
        }
    });
    report("CCN1318v2 K5 (δ=0, p4 off)", &k5);
    assert_eq!(k5.alive_until(), Some(H), "K5: без износа границы выключение p4 не должно убивать");
    // FINDING-2133 §5: критерий живости обязан требовать потока, иначе δ = 0 даёт «живой труп».
    assert!(
        !k5.alive_now(),
        "K5: мир с нулевыми скоростями всех процессов не имеет права считаться живым"
    );

    let k6 = run(world(1.5), H, |w| {
        w.on[6] = false;
        w.env.food_in = 5.0;
        w.env.energy_in = 10.0;
    });
    report("CCN1318v2 K6 (ресурсы ×5, p7 off)", &k6);
    let t6 = k6.t_loss(C_K).expect("K обязан потеряться и при избытке");
    assert!(t6 <= 800, "K6: t_loss(K) = {t6}, критерий ≤ 800");

    // K7: разорвать все рёбра зависимости от BD (p5, p6, p7) — проверка, держит ли связь «граница → моторы».
    let k7 = run(world(1.5), H, |w| {
        for i in 4..7 {
            w.net.processes[i].needs.clear();
        }
    });
    report("CCN1318v2 K7 (разорванный граф)", &k7);
    let same = k7.alive_until() == a.alive_until()
        && k7.rows.last().map(|r| r.cf) == a.rows.last().map(|r| r.cf);
    println!("CCN1318v2 K7: исход совпал с A: {same}");
}
