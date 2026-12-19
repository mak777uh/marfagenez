//! `CAMP-CLOSURE-FLOW-2026-12` (`PREREG-CLOSURE-FLOW`): держится ли свидетель `LivingDescription` в динамике.
//!
//! Формальный свидетель (`laws/Medium/LivingDescription.lean`) утверждает статику: сеть является
//! организацией, и её материал описания производится и расходуется ею же. Здесь проверяется, что эта
//! конструкция **держится в динамике**: стационар основы совпадает с выведенным
//! `cᵐ* = P·K/(δK + P)` (`ClosureFixedPoint.step_fixed`), поток не нулевой, а снятие ребра
//! производителя действительно ломает равновесие.
//!
//! Мир минимальный: один моторный процесс с `vmax = 0.5`, без входов (значит `substrate = 1`), энергия
//! насыщена (`energy/10 ≥ 1`), потребности пусты (значит `f = 1`). Тогда производство основы
//! `P = 1·v = 0.5` **по построению**, а не подобрано: именно это и позволяет сравнить замер с формулой,
//! не подгоняя параметры. Износ `δ = 0.30`, ёмкость `K = 1.20`, `θ = 0.5` — как записано в prereg до
//! прогона.
//!
//! Предсказания (§2 prereg, заморожены 17.12 до прогона):
//! P1 `cᵐ* = 0.6976744`; P2 `cᶠ* = 0.3953488`; P3 поток `Σv > 0`; P4 снятие ребра производителя роняет
//! `cᵐ` и поток не менее чем в 2 раза за 50 шагов; P5 дрейф массы `< 1e-6` в стационаре.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T};

const DELTA: f64 = 0.30;
const CAP: f64 = 1.20;
const VMAX: f64 = 0.50;
const THETA: f64 = 0.50;
const HORIZON: usize = 400;
const TAIL: usize = 40;

const P1: f64 = 0.6976744; // P·K/(δK+P) = 0.6/0.86
const P2: f64 = 0.3953488; // (cᵐ*−θ)/(1−θ)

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

/// Мир: одна основа `T` с износом `δ` и ёмкостью `K`, производимая процессом с `vmax = P`.
fn world_with(vmax: f64, degrade: f64, cap: f64, producer_present: bool) -> World {
    let producers: &[(usize, i64)] = if producer_present { &[(0, 1)] } else { &[] };
    let net = Net {
        mols: 6,
        processes: vec![p0(vmax)],
        constraints: vec![
            con("T", "TRANSPORT", producers, degrade),
            con("K", "CATALYSIS", &[], 0.0),
            con("R", "REPAIR", &[], 0.0),
            con("BD", "BOUNDARY", &[], 0.0),
            con("C", "COMPARTMENT", &[], 0.0),
        ],
    };
    let mut env = Env::default();
    env.food_in = 0.0;
    env.energy_in = 20.0; // энергия насыщена: ene = clamp(energy/10) = 1
    for c in env.cost.iter_mut() {
        *c = 0.0;
    }
    env.theta = THETA;
    let mut w = World::new(net, env);
    w.cap[C_T] = cap;
    for j in [C_K, C_R, C_BD] {
        w.cap[j] = f64::INFINITY;
    }
    w
}

fn mean(xs: &[f64]) -> f64 {
    if xs.is_empty() {
        return 0.0;
    }
    xs.iter().sum::<f64>() / xs.len() as f64
}

#[test]
fn closure_flow_arms() {
    // ── P1, P2, P3, P5: штатный мир ────────────────────────────────────────────────────────────────
    let mut w = world_with(VMAX, DELTA, CAP, true);
    let mut cm_trace: Vec<f64> = Vec::new();
    let mut v_trace: Vec<f64> = Vec::new();
    for _ in 0..HORIZON {
        w.step();
        cm_trace.push(w.cm[C_T]);
        v_trace.push(w.rows.last().map(|r| r.rates[0]).unwrap_or(0.0));
    }
    let cm_star = mean(&cm_trace[cm_trace.len() - TAIL..]);
    let cf_star = mean(
        &w.rows[w.rows.len() - TAIL..]
            .iter()
            .map(|r| r.cf[C_T])
            .collect::<Vec<_>>(),
    );
    let flow_star = mean(&v_trace[v_trace.len() - TAIL..]);
    let mut drift: f64 = 0.0;
    for i in (cm_trace.len() - TAIL + 1)..cm_trace.len() {
        let d = (cm_trace[i] - cm_trace[i - 1]).abs();
        if d > drift {
            drift = d;
        }
    }
    println!(
        "P1 cᵐ* замер {:.7} вывод {:.7} | P2 cᶠ* замер {:.7} вывод {:.7} | P3 поток Σv {:.7} | P5 дрейф {:.3e}",
        cm_star, P1, cf_star, P2, flow_star, drift
    );
    assert!((cm_star - P1).abs() < 1e-3, "P1: cᵐ* {:.7} против выведенного {:.7}", cm_star, P1);
    assert!((cf_star - P2).abs() < 1e-3, "P2: cᶠ* {:.7} против выведенного {:.7}", cf_star, P2);
    assert!(flow_star > 0.0, "P3: поток в стационаре не положителен: {:.7}", flow_star);
    assert!(drift < 1e-6, "P5: дрейф массы в стационаре {:.3e} ≥ 1e-6", drift);

    // ── P4: снятие ребра производителя ─────────────────────────────────────────────────────────────
    let mut w2 = world_with(VMAX, DELTA, CAP, true);
    for _ in 0..HORIZON {
        w2.step();
    }
    let cm_before = w2.cm[C_T];
    let flow_before = w2.rows.last().map(|r| r.rates[0]).unwrap_or(0.0);
    w2.on[0] = false; // ребро «производитель → основа» снято
    for _ in 0..50 {
        w2.step();
    }
    let cm_after = w2.cm[C_T];
    let flow_after = w2.rows.last().map(|r| r.rates[0]).unwrap_or(0.0);
    println!(
        "P4 до снятия cᵐ {:.7} поток {:.7}; через 50 шагов cᵐ {:.7} поток {:.7}",
        cm_before, flow_before, cm_after, flow_after
    );
    assert!(
        cm_after * 2.0 <= cm_before,
        "P4: cᵐ упала недостаточно: {:.7} → {:.7}",
        cm_before,
        cm_after
    );
    assert!(
        flow_after * 2.0 <= flow_before,
        "P4: поток упал недостаточно: {:.7} → {:.7}",
        flow_before,
        flow_after
    );

    // ── controls ──────────────────────────────────────────────────────────────────────────────────
    // silent: нет производства — стационар ноль, поток ноль (предсказание формы не выполняется)
    let mut ws = world_with(0.0, DELTA, CAP, true);
    for _ in 0..HORIZON {
        ws.step();
    }
    let cm_silent = ws.cm[C_T];
    println!("silent (P=0): cᵐ {:.7}, поток {:.7}", cm_silent, ws.rows.last().map(|r| r.rates[0]).unwrap_or(0.0));
    assert!(cm_silent < 1e-9, "silent: без производства основа не должна накапливаться: {:.7}", cm_silent);

    // specific: износ нулевой — стационар садится на ёмкость K (ClosureFixedPoint.cstar_eq_cap_of_no_decay)
    let mut wd = world_with(VMAX, 0.0, CAP, true);
    for _ in 0..HORIZON {
        wd.step();
    }
    println!("specific (δ=0): cᵐ {:.7} против ёмкости {:.7}", wd.cm[C_T], CAP);
    assert!(
        (wd.cm[C_T] - CAP).abs() < 1e-3,
        "specific: δ=0 обязан садиться на ёмкость: {:.7} против {:.7}",
        wd.cm[C_T],
        CAP
    );

    // sham: то же время, то же всё, но без ребра производителя — падение P4 относится к ребру
    let mut wh = world_with(VMAX, DELTA, CAP, false);
    for _ in 0..HORIZON {
        wh.step();
    }
    println!("sham (без ребра): cᵐ {:.7}", wh.cm[C_T]);
    assert!(wh.cm[C_T] < 1e-9, "sham: без ребра производителя основа не растёт: {:.7}", wh.cm[C_T]);
}
