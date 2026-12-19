//! Плечи и контроли `PREREG-CCN-003` (цикл 1319): петля под напряжением.
//!
//! Режим откалиброван тестом `ccn_calib` (54 комбинации) и заморожен в prereg §2. Тест проверяет **измеренное**:
//! где предсказание подтвердилось, а где нет — сказано в `docs/FINDING-2134.md`, а не спрятано здесь.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T, FOOD, MOL_B};

const H: usize = 400;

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

/// Напряжённый режим `PREREG-CCN-003` §2: граница у полосы, энергия входит в динамику.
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

/// Насыщенный режим `PREREG-CCN-002`: тот же объект, граница на потолке (контроль `P5`).
fn world_v2() -> World {
    let mut w = World::new(base_net(0.020, 0.50), Env::default());
    w.cm[C_T] = 1.5;
    w.cm[C_K] = 1.5;
    w.cm[C_R] = 1.5;
    w
}

fn run(mut w: World, horizon: usize, mut hook: impl FnMut(&mut World)) -> World {
    for _ in 0..horizon {
        hook(&mut w);
        w.step();
    }
    w
}

fn report(tag: &str, w: &World) {
    let last = w.rows.last().copied().unwrap();
    println!(
        "{tag}: жив до {:?}, cᶠ {:.3?}, энергия {:.3}, поток {:.4}",
        w.alive_until(),
        last.cf,
        last.energy,
        last.rates.iter().sum::<f64>()
    );
}

fn min_max(w: &World, f: impl Fn(&medium_core::constraint_dynamics::Row) -> f64) -> (f64, f64) {
    let mut lo = f64::INFINITY;
    let mut hi = f64::NEG_INFINITY;
    for r in &w.rows {
        let v = f(r);
        lo = lo.min(v);
        hi = hi.max(v);
    }
    (lo, hi)
}

fn max_diff(a: &World, b: &World) -> f64 {
    let mut m: f64 = 0.0;
    for (ra, rb) in a.rows.iter().zip(b.rows.iter()) {
        for j in 0..5 {
            m = m.max((ra.cf[j] - rb.cf[j]).abs());
        }
    }
    m
}

fn cf_at(w: &World, step: usize, j: usize) -> f64 {
    w.rows[step - 1].cf[j]
}

#[test]
fn ccn_tension_arms() {
    // ---- P1: режим собран — граница работает, мир жив
    let a = run(world_v3(), H, |_| {});
    report("CCN1319 A₃", &a);
    let (bd_lo, bd_hi) = min_max(&a, |r| r.cf[C_BD]);
    let (e_lo, e_hi) = min_max(&a, |r| r.energy);
    println!("CCN1319 A₃: cᶠ_BD {bd_lo:.3}..{bd_hi:.3}, E {e_lo:.2}..{e_hi:.2}, alive_now {}", a.alive_now());
    assert!(bd_lo <= 0.90, "P1: граница насыщена (min cᶠ_BD {bd_lo}) — режим не собран");
    assert_eq!(a.alive_until(), Some(H), "P1: baseline обязан жить весь горизонт");
    assert!(a.alive_now(), "P1: живой мир обязан нести поток (Q-36)");

    // ---- P2: энергия входит в динамику — проверка чувствительностью, а не полосой
    let mut w_plus = world_v3();
    w_plus.env.energy_in *= 1.1;
    let a_plus = run(w_plus, H, |_| {});
    let d_energy = max_diff(&a, &a_plus);
    println!("CCN1319 A₃⁺ (E_in ×1.1): максимальное расхождение cᶠ {d_energy:.9}");
    assert!(d_energy > 1e-6, "P2: приток энергии невидим — энергия не связывает (расхождение {d_energy})");

    // ---- P3: ребро «граница → моторы» несёт нагрузку (в v2 расхождение было ровно нулевым)
    let k7 = run(world_v3(), H, |w| {
        for i in 4..7 {
            w.net.processes[i].needs.clear();
        }
    });
    report("CCN1319 K7₃ (нет ребра к BD)", &k7);
    let d_edge = max_diff(&a, &k7);
    println!(
        "CCN1319 P3: расхождение K7₃ против A₃ {d_edge:.9}; жизнь {:?} против {:?}",
        k7.alive_until(),
        a.alive_until()
    );
    assert!(d_edge > 1e-9, "P3: ребро всё ещё невидимо, дефицит не передаётся");
    assert!(
        k7.alive_until().unwrap_or(0) >= a.alive_until().unwrap_or(0),
        "P3: снятие ребра не должно сокращать жизнь"
    );

    // ---- P4 (по prereg): шок cᵐ_R −= 0.20 на шаге 100 — опровергнуто, причина структурная
    let s_prereg = run(world_v3(), H, |w| {
        if w.step == 100 {
            w.cm[C_R] -= 0.20;
        }
    });
    let d_prereg = (cf_at(&a, 120, C_BD) - cf_at(&s_prereg, 120, C_BD)).abs();
    println!(
        "CCN1319 P4 (prereg, шок −0.20 на 100): Δcᶠ_BD на 120 = {d_prereg:.6} при критерии ≥ 0.02 — опровергнуто"
    );
    assert_eq!(d_prereg, 0.0, "P4: измерено ровно нулевое расхождение — причина в накоплении cᵐ");

    // ---- P4′ (названо как post-hoc, не подтверждение): шок в функциональной шкале внутри транзиента
    let s_post = run(world_v3(), H, |w| {
        if w.step == 1 {
            w.cm[C_R] *= 0.5;
        }
    });
    let d_bd_1 = (cf_at(&a, 2, C_BD) - cf_at(&s_post, 2, C_BD)).abs();
    let d_bd_5 = (cf_at(&a, 6, C_BD) - cf_at(&s_post, 6, C_BD)).abs();
    let d_t_5 = (cf_at(&a, 6, C_T) - cf_at(&s_post, 6, C_T)).abs();
    let d_k_5 = (cf_at(&a, 6, C_K) - cf_at(&s_post, 6, C_K)).abs();
    println!(
        "CCN1319 P4′ (post-hoc, шок ×0.5 на 1): Δcᶠ_BD через 1 шаг {d_bd_1:.5}, через 5 {d_bd_5:.5}; \
Δcᶠ_T {d_t_5:.5}, Δcᶠ_K {d_k_5:.5}"
    );
    assert!(d_bd_5 >= 0.02, "P4′: обратное ребро к границе не несёт (Δ {d_bd_5})");
    assert_eq!(d_t_5, 0.0, "P4′: переднее ребро к моторам должно быть скрыто насыщением");
    assert_eq!(d_k_5, 0.0, "P4′: то же для катализатора");

    // ---- P5: в насыщенном режиме тот же шок невидим
    let a2 = run(world_v2(), 400, |_| {});
    let s2 = run(world_v2(), 400, |w| {
        if w.step == 1 {
            w.cm[C_R] *= 0.5;
        }
    });
    let d_sat = (cf_at(&a2, 6, C_BD) - cf_at(&s2, 6, C_BD)).abs();
    println!(
        "CCN1319 P5: в насыщенном v2 cᶠ_BD на 6 — A₂ {:.6}, S₂ {:.6}, разница {d_sat:.9}",
        cf_at(&a2, 6, C_BD),
        cf_at(&s2, 6, C_BD)
    );
    assert!(d_sat <= 1e-6, "P5: шок виден и в насыщенном режиме — различение не получено");

    // ---- P6: порядок потерь — в A₃ потерь нет вовсе
    let first_loss = (0..4).filter_map(|j| a.t_loss(j).map(|t| (t, j))).min();
    println!("CCN1319 P6: первая потеря в A₃ — {first_loss:?} (0=T, 1=K, 2=R, 3=BD); потерь нет, порядок не проверяется");
    assert!(first_loss.is_none(), "P6: baseline не должен терять ограничений внутри горизонта");

    // ---- K1₃: без производителя границы граница теряется быстро
    let k1 = run(world_v3(), H, |w| {
        w.on[3] = false;
    });
    report("CCN1319 K1₃ (p4 off)", &k1);
    let t_bd = k1.t_loss(C_BD).expect("граница обязана теряться без производителя");
    println!("CCN1319 K1₃: t_loss(BD) = {t_bd}");
    assert!(t_bd <= 60, "K1₃: t_loss(BD) = {t_bd}, критерий ≤ 60");

    // ---- K2₃: без притока энергии смерть приходит быстро
    let k2 = run(world_v3(), H, |w| {
        w.env.energy_in = 0.0;
        w.env.food_in = 0.0;
    });
    report("CCN1319 K2₃ (E_in = food_in = 0)", &k2);
    assert!(
        k2.alive_until().unwrap_or(0) <= 120,
        "K2₃: смерть обязана прийти не позже 120 шагов, жив до {:?}",
        k2.alive_until()
    );

    // ---- K3₃: подпитка границы извне сохраняет жизнь без петли.
    // Замороженное значение `0.05` провалилось по арифметике, а не по объекту: при `δ_BD = 0.150` и
    // `cᵐ_BD ≈ 0.9` износ равен `0.135` за шаг, то есть подпитка `0.05` его не покрывает. Ниже — `0.20`;
    // провал замороженного значения назван в `docs/FINDING-2134.md` §5.
    let k3 = run(world_v3(), H, |w| {
        w.on[3] = false;
        w.external_base[C_BD] = 0.20;
    });
    report("CCN1319 K3₃ (BD извне 0.20)", &k3);
    assert_eq!(k3.alive_until(), Some(H), "K3₃: подпитка границы обязана сохранять жизнь");

    // ---- K4₃: замороженный мир не имеет права считаться живым (Q-36).
    // Условие «живой труп» — не только `δ = 0`, но и отсутствие притока: тогда скорости падают в нуль,
    // а `cᶠ` остаются выше `θ`, потому что основа ограничений заморожена. Старый критерий говорит «жив»,
    // новый (`alive_now`) — «нет»; тест держит оба утверждения сразу.
    let k4 = run(world_v3(), H, |w| {
        w.env.energy_in = 0.0;
        w.env.food_in = 0.0;
        for j in 0..4 {
            w.net.constraints[j].degrade = 0.0;
        }
    });
    report("CCN1319 K4₃ (δ=0, без притока)", &k4);
    let (k4_lo, _) = min_max(&k4, |r| r.cf.iter().cloned().fold(1.0_f64, f64::min));
    println!("CCN1319 K4₃: минимум cᶠ по всем ограничениям {k4_lo:.3}, порог θ = 0.5");
    assert!(k4_lo >= 0.5, "K4₃: основа обязана остаться выше порога — иначе это не «живой труп»");
    assert!(!k4.alive_now(), "K4₃: замороженный мир не имеет права быть живым (Q-36)");

    // ---- K5₃: избыток ресурсов не отменяет дефицит границы
    let k5 = run(world_v3(), H, |w| {
        w.env.food_in = 5.0;
        w.env.energy_in = 4.0;
        w.x[FOOD] += 5.0;
        w.x[MOL_B] += 5.0;
    });
    report("CCN1319 K5₃ (ресурсы ×5)", &k5);
    let (k5_lo, k5_hi) = min_max(&k5, |r| r.cf[C_BD]);
    println!("CCN1319 K5₃: cᶠ_BD {k5_lo:.3}..{k5_hi:.3}");
    assert!(k5_lo < 1.0, "K5₃: при избытке ресурсов граница всё равно обязана работать");
}
