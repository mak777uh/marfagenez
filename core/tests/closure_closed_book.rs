//! `Q-62`: сеть с **нулевым дефектом книги** у каждого процесса — масса закрывается без вычетов.
//!
//! В цикле 1347 (`C-053`) измерено, что книга мира 1346 закрывается только после вычета двух
//! поимённых дефектов: `p_R: A + BD → [R]` теряет единицу `BD` (дефект `+1`), `p_BD: A → BD`
//! делает из одной `A` и вещество, и основу (дефект `−1`). Здесь — сеть, где дефект равен нулю
//! у каждого процесса, и потому тождество книги обязано держаться **без** вычетов:
//!
//! ```text
//! 0 p_food : FOOD → A                       1:1                          дефект 0
//! 1 p_T    : A → [T]              needs K    A уходит в основу T          дефект 0
//! 2 p_K    : A → [K]              needs T    A уходит в основу K          дефект 0
//! 3 p_R    : A + BD → [R]  loss 1 needs T,K  BD в отходы, A в основу R    дефект 2−0−1−1 = 0
//! 4 p_BD   : 2A → BD              needs R    2 A в вещество + основу BD   дефект 2−1−0−1 = 0
//! ```
//!
//! Предсказание заморожено в `docs/QUEUE.md` (Q-62, запись 1347) **до** прогона и здесь проверяется
//! как есть, вместе с возможным провалом.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, Rationing, World, C_BD, C_K, C_R, C_T, FOOD, MOL_A, MOL_BD};

const THETA: f64 = 0.5;
const DELTA: f64 = 0.10;
const CAP: f64 = 4.0;
const VMAX: f64 = 0.40;

fn con(producers: &[(usize, i64)]) -> Constraint {
    Constraint {
        id: "c",
        kind: "KIND",
        producers: producers.to_vec(),
        degrade: DELTA,
        maint: 0.0,
        requires: Vec::new(),
        theta: THETA,
    }
}

/// Сеть с нулевым дефектом книги: каждый вход уходит либо в вещество, либо в основу, либо в отходы.
fn closed_net() -> Net {
    Net {
        mols: 6,
        processes: vec![
            Process { id: "p_food".to_string(), inputs: vec![(FOOD, 1)], outputs: vec![(MOL_A, 1)],
                      needs: Vec::new(), loss: 0, vmax: 1.0, enabled: true },
            Process { id: "p_T".to_string(), inputs: vec![(MOL_A, 1)], outputs: Vec::new(),
                      needs: vec![C_K], loss: 0, vmax: VMAX, enabled: true },
            Process { id: "p_K".to_string(), inputs: vec![(MOL_A, 1)], outputs: Vec::new(),
                      needs: vec![C_T], loss: 0, vmax: VMAX, enabled: true },
            Process { id: "p_R".to_string(), inputs: vec![(MOL_A, 1), (MOL_BD, 1)], outputs: Vec::new(),
                      needs: vec![C_T, C_K], loss: 1, vmax: VMAX, enabled: true },
            Process { id: "p_BD".to_string(), inputs: vec![(MOL_A, 2)], outputs: vec![(MOL_BD, 1)],
                      needs: vec![C_R], loss: 0, vmax: VMAX, enabled: true },
        ],
        constraints: vec![
            con(&[(1, 1)]),
            con(&[(2, 1)]),
            con(&[(3, 1)]),
            con(&[(4, 1)]),
            con(&[]),
        ],
    }
}

fn closed_world(food_in: f64) -> World {
    let mut env = Env::default();
    env.food_in = food_in;
    env.energy_in = 0.15;
    env.theta = THETA;
    // основа оплачена тем веществом, которое процесс уже взял, поэтому отдельных списаний нет
    env.pay_base_from_food = false;
    env.rationing = Rationing::Shared;
    for c in env.cost.iter_mut() {
        *c = 0.05;
    }
    let mut w = World::new(closed_net(), env);
    w.cm = [2.0; 5];
    w.x[MOL_A] = 2.0;
    w.x[MOL_BD] = 1.0;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    w
}

fn run(w: &mut World, n: usize) -> usize {
    (0..n).filter(|_| w.step()).count()
}

#[test]
fn every_process_has_zero_mass_defect() {
    let w = closed_world(2.0);
    let defects: Vec<f64> = (0..5).map(|i| w.mass_defect(i)).collect();
    println!("Q-62: дефекты массы по процессам = {:?}", defects);
    for (i, d) in defects.iter().enumerate() {
        assert!(d.abs() < 1e-12, "процесс {} имеет дефект {:.6}, а сеть заявлена замкнутой", i, d);
    }
}

#[test]
fn book_closes_without_subtracting_any_defect() {
    for &food in &[2.0, 2.4] {
        let mut w = closed_world(food);
        let mut worst = 0.0_f64;
        for _ in 0..600 {
            let m0 = w.total_mass();
            w.step();
            let gap = ((w.total_mass() - m0) - w.env.food_in).abs();
            if gap > worst {
                worst = gap;
            }
        }
        println!(
            "Q-62 food_in {:.1}: макс. расхождение книги = {:.3e}, недоплата основы = {:.3e}, E = {:.6}",
            food, worst, w.base_starved, w.energy
        );
        assert!(worst < 1e-9, "при food_in {:.1} книга не сходится: {:.3e}", food, worst);
        assert!(w.base_starved == 0.0, "недоплата основы обязана быть нулевой: {:.3e}", w.base_starved);
    }
}

#[test]
fn frozen_prediction_of_q62() {
    // Заморожено в очереди (запись 1347) ДО прогона: «живёт не меньше 600 шагов ТОЛЬКО при притоке 2.4;
    // при прежнем 2.0 гибнет не позже 200-го шага». Проверяем оба плеча как есть.
    let mut at24 = closed_world(2.4);
    let alive24 = run(&mut at24, 600);
    let mut at20 = closed_world(2.0);
    let mut first_loss: Option<usize> = None;
    for step in 1..=600 {
        let alive = at20.step();
        if !alive && first_loss.is_none() {
            first_loss = Some(step);
        }
    }
    let alive20 = (0..0).count();
    let _ = alive20;
    println!(
        "Q-62 предсказание: при 2.4 жил {}/600, cf = {:?}; при 2.0 первый провал = {:?}, cf = {:?}",
        alive24, at24.cf(), first_loss, at20.cf()
    );
    println!(
        "Q-62: скорость при 2.4 = {:?}; при 2.0 = {:?}",
        at24.allocated(), at20.allocated()
    );
    assert!(alive24 == 600, "плечо 2.4 обязано жить весь горизонт: {}/600", alive24);
    // Предсказание проверяется, а не подгоняется: вердикт печатается числом.
    let predicted = matches!(first_loss, Some(s) if s <= 200);
    println!("Q-62 ВЕРДИКТ предсказания (гибель при 2.0 не позже 200-го шага): {}", predicted);
    // Измеренная причина провала предсказания: скорости обоих плеч совпадают, потому что предел
    // ставит `p_food.vmax = 1.0`, а не приток. Это утверждение проверяется, а не постулируется.
    assert_eq!(
        at24.allocated(), at20.allocated(),
        "при 2.4 и при 2.0 скорости обязаны совпасть, если предел ставит насос, а не приток"
    );
    assert!(
        at24.x[FOOD] > 1.0 && at20.x[FOOD] > 1.0,
        "пища обязана копиться в обоих плечах: {:.3} и {:.3}",
        at24.x[FOOD], at20.x[FOOD]
    );
}

#[test]
fn inflow_above_the_pump_is_not_the_limit() {
    // Почему приток выше одного может ничего не менять: `p_food` упирается в свой `vmax = 1.0`,
    // и дележ подстраивает остальные процессы под него. Это названо числом, а не словами.
    for &food in &[1.0, 2.0, 5.0, 20.0] {
        let mut w = closed_world(food);
        let alive = run(&mut w, 300);
        let v = w.allocated();
        println!(
            "Q-62 food_in {:.1}: жил {}/300, v = [{:.6}, {:.6}, {:.6}, {:.6}, {:.6}], cm_T = {:.6}, x_FOOD = {:.6}",
            food, alive, v[0], v[1], v[2], v[3], v[4], w.cm[C_T], w.x[FOOD]
        );
    }
}

#[test]
fn control_the_1346_network_loses_mass_while_this_one_does_not() {
    // Контроль: та же машинка на сети 1346 (где дефекты есть) — книга обязана не сойтись,
    // и ровно на дефект, а не «примерно».
    let mut env = Env::default();
    env.food_in = 2.0;
    env.energy_in = 0.15;
    env.theta = THETA;
    env.pay_base_from_food = false;
    env.rationing = Rationing::Shared;
    for c in env.cost.iter_mut() {
        *c = 0.05;
    }
    let mut old = Net {
        mols: 6,
        processes: closed_net().processes,
        constraints: closed_net().constraints,
    };
    // возвращаем дефект 1346: p_R не объявляет потерю, p_BD берёт одну A
    old.processes[3].loss = 0;
    old.processes[4].inputs = vec![(MOL_A, 1)];
    let mut w = World::new(old, env);
    w.cm = [2.0; 5];
    w.x[MOL_A] = 2.0;
    w.x[MOL_BD] = 1.0;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    // Дефекты +1 и −1 при равных v гасят друг друга, поэтому первое плечо меряет честно:
    // при `v_R = v_BD` книга СХОДИТСЯ даже на сети с дефектами — и это тоже результат.
    let mut net_gap = 0.0_f64;
    for _ in 0..300 {
        let m0 = w.total_mass();
        w.step();
        net_gap += (w.total_mass() - m0) - w.env.food_in;
    }
    println!(
        "Q-62 контроль А (сеть 1346, дефекты гасятся при v_R = v_BD): расхождение за 300 шагов = {:.6}, дефекты = {:?}",
        net_gap,
        (0..5).map(|i| w.mass_defect(i)).collect::<Vec<f64>>()
    );

    // Второе плечо: оставляем ТОЛЬКО дефект p_R (`loss = 0`, у p_BD вход 2 A — дефект 0).
    // Теперь книга обязана не сойтись, и расхождение равно −Σ дефект·v.
    let mut env2 = w.env;
    env2.rationing = Rationing::Shared;
    let mut only_r = Net {
        mols: 6,
        processes: closed_net().processes,
        constraints: closed_net().constraints,
    };
    only_r.processes[3].loss = 0;
    let mut w2 = World::new(only_r, env2);
    w2.cm = [2.0; 5];
    w2.x[MOL_A] = 2.0;
    w2.x[MOL_BD] = 1.0;
    for j in 0..5 {
        w2.cap[j] = CAP;
    }
    let mut gap_r = 0.0_f64;
    for _ in 0..300 {
        let m0 = w2.total_mass();
        w2.step();
        gap_r += (w2.total_mass() - m0) - w2.env.food_in;
    }
    println!(
        "Q-62 контроль Б (только дефект p_R +1): расхождение за 300 шагов = {:.6}, дефекты = {:?}",
        gap_r,
        (0..5).map(|i| w2.mass_defect(i)).collect::<Vec<f64>>()
    );
    assert!(gap_r.abs() > 10.0, "контроль обязан ловить расхождение, а он дал {:.6}", gap_r);
    let _ = C_BD;
    let _ = C_R;
    let _ = C_K;
}
