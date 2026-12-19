//! `AUDIT-ORG-EVO` T0: настоящее динамическое замыкание — сеть, где каждый процесс зависит от продукта
//! другого, при конечном притоке вещества, конечной энергии и оплаченной основе ограничений.
//!
//! Аудит 17.12.2026 показал, что прежний свидетель (`closure_flow`) живёт в мире без входов, потребностей
//! и цены, и по **собственному** предикату модели не жив (`cᶠ_T = 0.3953 < θ = 0.5`). Это измерено в
//! `core/tests/closure_alive.rs`. Здесь строится то, что просил аудит:
//!
//! ```text
//! 0 p_food : FOOD → A            без потребностей — объявленный внешний источник вещества
//! 1 p_T    : A → [T]   needs K   цикл T ↔ K
//! 2 p_K    : A → [K]   needs T
//! 3 p_R    : A + BD → [R]  needs T, K   ремонт требует границы как материала
//! 4 p_BD   : A → BD    needs R          граница производится только отремонтированной машинерией
//! C: cᶠ_C = cᶠ_BD · cᶠ_T  (компартмент = граница × транспорт)
//! ```
//!
//! Все процессы `1…4` имеют потребности, то есть ни один не работает «сам по себе»; живое состояние —
//! это `alive_now()` (все `cᶠ ≥ θ` **и** поток не нулевой), а не положительный поток. Износ `δ = 0.10`,
//! ёмкость `K_cap = 4.0`, `θ = 0.5`, приток пищи `2.0`, энергия `0.15` за шаг при цене `0.05` за оборот,
//! `pay_base_from_food = true` (основа оплачивается веществом, `Q-43`).
//!
//! Плечи: P1 живой стационар (`cᶠ` все `1.000`, `cᵐ = 1.538`, `x_BD = 1.000`, энергия ограничена);
//! P2 каждый процесс 1…4 имеет потребность; P3 абляция каждого из `1…4` роняет мир; P4 без пищи — смерть;
//! P5 без энергии — смерть.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{
    C_BD, C_K, C_R, C_T, Env, World, FOOD, MOL_A, MOL_BD,
};

const THETA: f64 = 0.5;
const DELTA: f64 = 0.10;
const CAP: f64 = 4.0;
const VMAX: f64 = 0.40;
const FOOD_IN: f64 = 2.0;
const ENERGY_IN: f64 = 0.15;
const COST: f64 = 0.05;
const HORIZON: usize = 600;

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

fn net() -> Net {
    Net {
        mols: 6,
        processes: vec![
            Process {
                id: "p_food".to_string(),
                inputs: vec![(FOOD, 1)],
                outputs: vec![(MOL_A, 1)],
                needs: Vec::new(),
                loss: 0,
                vmax: 1.0,
                enabled: true,
            },
            Process {
                id: "p_T".to_string(),
                inputs: vec![(MOL_A, 1)],
                outputs: Vec::new(),
                needs: vec![C_K],
                loss: 0,
                vmax: VMAX,
                enabled: true,
            },
            Process {
                id: "p_K".to_string(),
                inputs: vec![(MOL_A, 1)],
                outputs: Vec::new(),
                needs: vec![C_T],
                loss: 0,
                vmax: VMAX,
                enabled: true,
            },
            Process {
                id: "p_R".to_string(),
                inputs: vec![(MOL_A, 1), (MOL_BD, 1)],
                outputs: Vec::new(),
                needs: vec![C_T, C_K],
                loss: 0,
                vmax: VMAX,
                enabled: true,
            },
            Process {
                id: "p_BD".to_string(),
                inputs: vec![(MOL_A, 1)],
                outputs: vec![(MOL_BD, 1)],
                needs: vec![C_R],
                loss: 0,
                vmax: VMAX,
                enabled: true,
            },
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

fn world(food_in: f64, energy_in: f64) -> World {
    let mut env = Env::default();
    env.food_in = food_in;
    env.energy_in = energy_in;
    env.theta = THETA;
    env.pay_base_from_food = true;
    for c in env.cost.iter_mut() {
        *c = COST;
    }
    let mut w = World::new(net(), env);
    w.cm = [2.0; 5];
    w.x[MOL_A] = 2.0;
    w.x[MOL_BD] = 1.0;
    for j in 0..5 {
        w.cap[j] = CAP;
    }
    w
}

fn run(w: &mut World, n: usize) -> bool {
    let mut alive = false;
    for _ in 0..n {
        alive = w.step();
    }
    alive
}

#[test]
fn p1_interlocked_network_is_alive() {
    let mut w = world(FOOD_IN, ENERGY_IN);
    let mut flicker = 0;
    for _ in 0..HORIZON {
        w.step();
        if !w.alive_now() {
            flicker += 1;
        }
    }
    let cf = w.cf();
    println!(
        "[P1 замыкание] жив {} миганий {}/{} cf T/K/R/BD/C {:.3}/{:.3}/{:.3}/{:.3}/{:.3} cm_T {:.3} xA {:.3} xBD {:.3} E {:.2}",
        w.alive_now(), flicker, HORIZON,
        cf[C_T], cf[C_K], cf[C_R], cf[C_BD], cf[4],
        w.cm[C_T], w.x[MOL_A], w.x[MOL_BD], w.energy
    );
    assert!(w.alive_now(), "P1: сеть не жива по собственному предикату");
    assert_eq!(flicker, 0, "P1: мир терял живость на {flicker} шагах");
    for (name, v) in [("T", cf[C_T]), ("K", cf[C_K]), ("R", cf[C_R]), ("BD", cf[C_BD]), ("C", cf[4])] {
        assert!(v >= THETA, "P1: cᶠ_{name} = {v:.3} ниже θ");
    }
    assert!(w.energy < 100.0, "P1: энергия не ограничена ({:.1})", w.energy);
    assert!((w.x[MOL_BD] - 1.0).abs() < 0.05, "P1: граница не в стационаре: {:.3}", w.x[MOL_BD]);
}

#[test]
fn p2_every_process_depends_on_another() {
    let w = world(FOOD_IN, ENERGY_IN);
    for i in 1..5 {
        let p = &w.net.processes[i];
        assert!(!p.needs.is_empty(), "P2: процесс {i} работает без потребностей");
        assert!(!p.inputs.is_empty(), "P2: процесс {i} не потребляет вещество");
    }
    // Внешний источник объявлен и назван: он один и потребляет FOOD.
    assert!(w.net.processes[0].needs.is_empty());
    assert_eq!(w.net.processes[0].inputs, vec![(FOOD, 1)]);
}

#[test]
fn p3_each_ablation_kills_or_loses_a_constraint() {
    // Плечи: снять один процесс и посмотреть, что останется.
    for off in 1..5 {
        let mut w = world(FOOD_IN, ENERGY_IN);
        run(&mut w, 100);
        assert!(w.alive_now(), "P3: до абляции мира {off} он должен быть жив");
        w.on[off] = false;
        let alive = run(&mut w, 300);
        let cf = w.cf();
        println!(
            "[P3 абляция {off}] жив {alive} cf T/K/R/BD/C {:.3}/{:.3}/{:.3}/{:.3}/{:.3}",
            cf[C_T], cf[C_K], cf[C_R], cf[C_BD], cf[4]
        );
        assert!(!alive, "P3: абляция процесса {off} не сломала мир");
        // Точный рисунок потерь: снятие R уносит BD, снятие T или K уносит всё.
        match off {
            1 | 2 => assert_eq!(cf[C_T], 0.0, "P3: без T-производителя транспорт должен умереть"),
            3 => assert_eq!(cf[C_BD], 0.0, "P3: без ремонта граница должна умереть"),
            4 => assert_eq!(cf[C_BD], 0.0, "P3: без производителя границы её нет"),
            _ => {}
        }
    }
}

#[test]
fn p4_no_food_dies() {
    let mut w = world(0.0, ENERGY_IN);
    let alive = run(&mut w, 300);
    println!("[P4 без пищи] жив {alive} cf T/K/R/BD/C {:?}", w.cf());
    assert!(!alive, "P4: мир прожил без притока вещества");
}

#[test]
fn p5_no_energy_dies() {
    let mut w = world(FOOD_IN, 0.0);
    let alive = run(&mut w, 300);
    println!("[P5 без энергии] жив {alive} E {:.3}", w.energy);
    assert!(!alive, "P5: мир прожил без притока энергии");
    assert!(w.energy < 2.0, "P5: энергия должна кончиться, а не расти");
}
