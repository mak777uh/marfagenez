//! `AUDIT-ORG-EVO` P0: свидетель `closure_flow` жив ли по **собственному** предикату проекта.
//!
//! Внешний аудит 17.12.2026 заметил то, что видно только при сверке двух файлов: тест `closure_flow`
//! меряет стационар уравнения `cᵐ* = P·K/(δK + P)` в мире, где моторный процесс не имеет ни входов,
//! ни потребностей, ни цены, а энергия насыщена. Это законная проверка формулы, но `cᶠ* = 0.3953`
//! **ниже** порога `θ = 0.5`, то есть мир не проходит `alive_now()` — предикат самой модели.
//!
//! Здесь это измеряется отдельным тестом, чтобы утверждение «динамическое замыкание продемонстрировано»
//! нельзя было прочитать из `C-044`: число `alive_now()` печатается и проверяется.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T};

const DELTA: f64 = 0.30;
const CAP: f64 = 1.20;
const VMAX: f64 = 0.50;
const THETA: f64 = 0.50;
const HORIZON: usize = 400;

fn p0(vmax: f64) -> Process {
    Process {
        id: "p_prod".to_string(),
        inputs: Vec::new(),
        outputs: Vec::new(),
        needs: Vec::new(),
        loss: 0,
        vmax,
        enabled: true,
    }
}

fn con(id: &'static str, kind: &'static str, producers: &[(usize, i64)], degrade: f64) -> Constraint {
    Constraint {
        id,
        kind,
        producers: producers.to_vec(),
        degrade,
        maint: 0.0,
        requires: Vec::new(),
        theta: THETA,
    }
}

fn world_with(vmax: f64) -> World {
    let net = Net {
        mols: 6,
        processes: vec![p0(vmax)],
        constraints: vec![
            con("T", "TRANSPORT", &[(0, 1)], DELTA),
            con("K", "CATALYSIS", &[], 0.0),
            con("R", "REPAIR", &[], 0.0),
            con("BD", "BOUNDARY", &[], 0.0),
            con("C", "COMPARTMENT", &[], 0.0),
        ],
    };
    let mut env = Env::default();
    env.food_in = 0.0;
    env.energy_in = 20.0;
    for c in env.cost.iter_mut() {
        *c = 0.0;
    }
    env.theta = THETA;
    let mut w = World::new(net, env);
    w.cap[C_T] = CAP;
    for j in [C_K, C_R, C_BD] {
        w.cap[j] = f64::INFINITY;
    }
    w
}

#[test]
fn existing_witness_is_not_alive_by_its_own_predicate() {
    let mut w = world_with(VMAX);
    for _ in 0..HORIZON {
        w.step();
    }
    let cf = w.cf();
    let alive = w.alive_now();
    println!(
        "[P0 аудит] cᶠ по ограничениям T/K/R/BD/C: {:.7} {:.7} {:.7} {:.7} {:.7} | порог θ = {} | alive_now = {}",
        cf[C_T], cf[C_K], cf[C_R], cf[C_BD], cf[4], THETA, alive
    );
    // Измерено: T = 0.3953488 (стационар формулы), K и R — 0 (нет производителей),
    // C = cᶠ_BD·cᶠ_T = 0. Мир не жив по предикату модели.
    assert!(
        (cf[C_T] - 0.3953488).abs() < 1e-6,
        "cᶠ_T должен совпадать со стационаром формулы: {:.7}",
        cf[C_T]
    );
    assert!(!alive, "аудит ошибся: свидетель проходит alive_now() при cᶠ_T = {:.7}", cf[C_T]);
    assert!(cf[C_T] < THETA, "порог не должен быть превзойдён");
    // И второе: процесс не имеет ни входов, ни потребностей, ни цены — то есть петля не петля.
    let p = &w.net.processes[0];
    assert!(p.inputs.is_empty() && p.needs.is_empty() && p.outputs.is_empty());
    assert_eq!(w.env.cost[0], 0.0);
}
