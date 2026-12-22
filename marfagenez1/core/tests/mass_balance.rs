//! `CAMP-CLOSURE-FLOW-2026-12` / `PREREG-MASS-BALANCE` (`Q-43`): учёт массы при производстве основы.
//!
//! Цикл 1339 измерил замыкание в динамике (`FINDING-2152`) и назвал остаток: основа ограничений растёт
//! **не оплаченная** веществом, а износ уходит в ничто. В стационаре создание и уничтожение равны, поэтому
//! агрегат `Σx + Σcᵐ` «выглядит» сохранным — дефект виден в транзиенте и в грубом учёте.
//!
//! Здесь проверяются предсказания `docs/prereg/PREREG-MASS-BALANCE.md`, записанные **до** прогона:
//! P1 разница прироста массы на первом шаге `0.1416667`; P2 при оплате прирост массы **ровно** внешний
//! подвод (`< 1e-12`); P3/при оплате стационар `0.6976744` — тот же, что без неё; P4 голод
//! `food_in = 0.10` даёт `0.3333333` (мёртв по `θ = 0.5`); P5 порог жизни `food_in ≥ δ·θ = 0.15`;
//! P6 расход вещества на создание основы: `0` без оплаты против `0.2093023` с оплатой.
//!
//! Опция `Env.pay_base_from_food` по умолчанию `false`: опубликованные прогоны не меняются.
use medium_core::constraint_closure::{Constraint, Net, Process};
use medium_core::constraint_dynamics::{Env, World, C_BD, C_K, C_R, C_T, FOOD, WASTE};

const DELTA: f64 = 0.30;
const CAP: f64 = 1.20;
const VMAX: f64 = 0.50;
const THETA: f64 = 0.50;
const HORIZON: usize = 400;
const TAIL: usize = 40;

/// P1: `P·(1 − c₀/K) − δ·c₀ = 0.5·0.5833333 − 0.15`
const P1_DIFF: f64 = 0.1416667;
/// P3: `P·K/(δK+P) = 0.6/0.86`
const P3_CSTAR: f64 = 0.6976744;
/// P4: `food_in/δ = 0.10/0.30`
const P4_CSTAR: f64 = 0.3333333;
/// P6: `P·(1 − cᵐ*/K)`
const P6_PAID: f64 = 0.2093023;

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

/// Мир `PREREG-CLOSURE-FLOW`: одна основа `T` с износом `δ` и ёмкостью `K`, производимая процессом `vmax`.
///
/// Энергия ставится в `20` (а не в стартовые `5`), чтобы `energy/10 ≥ 1` **с первого шага**: иначе первый
/// такт идёт с `ene = 0.5`, а числа prereg предсказаны для насыщенной энергии.
fn world(food_in: f64, pay_base: bool, degrade: f64, energy: f64) -> World {
    let net = Net {
        mols: 6,
        processes: vec![p0(VMAX)],
        constraints: vec![
            con("T", "TRANSPORT", &[(0, 1)], degrade),
            con("K", "CATALYSIS", &[], 0.0),
            con("R", "REPAIR", &[], 0.0),
            con("BD", "BOUNDARY", &[], 0.0),
            con("C", "COMPARTMENT", &[], 0.0),
        ],
    };
    let mut env = Env::default();
    env.food_in = food_in;
    env.energy_in = 20.0;
    env.theta = THETA;
    env.pay_base_from_food = pay_base;
    for c in env.cost.iter_mut() {
        *c = 0.0;
    }
    let mut w = World::new(net, env);
    w.energy = energy;
    w.cap[C_T] = CAP;
    for j in [C_K, C_R, C_BD] {
        w.cap[j] = f64::INFINITY;
    }
    w
}

/// Масса, которую обязан считать учёт: вещества плюс материальная основа ограничений `T, K, R, BD`.
///
/// `cᵐ_C` не входит: в `step` он приравнивается к `x[MOL_BD]` и считался бы дважды.
fn mass(w: &World) -> f64 {
    let x: f64 = w.x.iter().sum();
    let cm: f64 = w.cm[..4].iter().sum();
    x + cm
}

fn mean(xs: &[f64]) -> f64 {
    if xs.is_empty() {
        return 0.0;
    }
    xs.iter().sum::<f64>() / xs.len() as f64
}

/// Прогон мира; возвращает (масса в конце, средний `cᵐ_T` по хвосту, расход вещества на основу в хвосте).
fn run(w: &mut World) -> (f64, f64, f64) {
    let mut food_spent: Vec<f64> = Vec::new();
    for _ in 0..HORIZON {
        let food_before = w.x[FOOD];
        w.step();
        // сколько вещества ушло на основу: подвод минус то, что осталось в запасе
        food_spent.push(w.env.food_in - (w.x[FOOD] - food_before));
    }
    let tail = food_spent.len() - TAIL;
    (mass(w), mean(&w.cm[..1]), mean(&food_spent[tail..]))
}

#[test]
fn mass_balance_arms() {
    let energy = 20.0;

    // ── P1: разница прироста массы на первом шаге (выкл. минус вкл.) ───────────────────────────────
    let mut off = world(0.25, false, DELTA, energy);
    let mut on = world(0.25, true, DELTA, energy);
    let m0_off = mass(&off);
    let m0_on = mass(&on);
    off.step();
    on.step();
    let d_off = mass(&off) - m0_off;
    let d_on = mass(&on) - m0_on;
    let diff = d_off - d_on;
    println!(
        "P1 первый шаг: выкл. ΔM {:.7} вкл. ΔM {:.7} разница {:.7} вывод {:.7}",
        d_off, d_on, diff, P1_DIFF
    );
    assert!(
        (diff - P1_DIFF).abs() < 1e-6,
        "P1: разница прироста массы {:.7} против выведенной {:.7}",
        diff,
        P1_DIFF
    );

    // ── P2: при оплате прирост массы за шаг ровно внешний подвод ──────────────────────────────────
    let mut w_on = world(0.25, true, DELTA, energy);
    let mut worst: f64 = 0.0;
    for _ in 0..HORIZON {
        let before = mass(&w_on);
        w_on.step();
        let d = (mass(&w_on) - before) - w_on.env.food_in;
        if d.abs() > worst {
            worst = d.abs();
        }
    }
    println!("P2 худшее |ΔM − food_in| = {:.3e}", worst);
    assert!(worst < 1e-12, "P2: учёт не замыкается, худшее отклонение {:.3e}", worst);

    // ── P3 и P6: стационар тот же, что без оплаты; расход вещества появляется только с оплатой ────
    let mut w_off = world(0.25, false, DELTA, energy);
    let (_, cm_off, spent_off) = run(&mut w_off);
    let mut w_pay = world(0.25, true, DELTA, energy);
    let (_, cm_pay, spent_pay) = run(&mut w_pay);
    println!(
        "P3 стационар выкл. {:.7} вкл. {:.7} вывод {:.7} | P6 расход вещества выкл. {:.7} вкл. {:.7} вывод {:.7}",
        cm_off, cm_pay, P3_CSTAR, spent_off, spent_pay, P6_PAID
    );
    assert!(
        (cm_pay - P3_CSTAR).abs() < 1e-3,
        "P3: с оплатой стационар сместился: {:.7} против {:.7}",
        cm_pay,
        P3_CSTAR
    );
    assert!(
        (cm_off - P3_CSTAR).abs() < 1e-3,
        "P3: без оплаты стационар {:.7} против {:.7}",
        cm_off,
        P3_CSTAR
    );
    assert!(spent_off.abs() < 1e-9, "P6: без оплаты вещество тратится: {:.7}", spent_off);
    assert!(
        (spent_pay - P6_PAID).abs() < 1e-3,
        "P6: расход вещества на основу {:.7} против выведенного {:.7}",
        spent_pay,
        P6_PAID
    );

    // ── P4: голод — стационар food_in/δ ниже порога, мир мёртв по θ ───────────────────────────────
    let mut hungry = world(0.10, true, DELTA, energy);
    let (_, cm_hungry, spent_hungry) = run(&mut hungry);
    let cf_hungry = hungry.cf()[C_T];
    println!(
        "P4 голод food_in 0.10: cᵐ* {:.7} вывод {:.7}, cᶠ {:.7}, расход {:.7}",
        cm_hungry, P4_CSTAR, cf_hungry, spent_hungry
    );
    assert!(
        (cm_hungry - P4_CSTAR).abs() < 1e-3,
        "P4: голодный стационар {:.7} против выведенного {:.7}",
        cm_hungry,
        P4_CSTAR
    );
    assert!(cm_hungry < THETA, "P4: голодный мир не должен быть выше порога: {:.7}", cm_hungry);

    // ── P5: порог жизни по пище: food_in = δ·θ = 0.15 садится ровно на порог ──────────────────────
    let mut edge = world(DELTA * THETA, true, DELTA, energy);
    let (_, cm_edge, _) = run(&mut edge);
    println!("P5 порог food_in {:.2}: cᵐ* {:.7} против θ {:.7}", DELTA * THETA, cm_edge, THETA);
    assert!(
        (cm_edge - THETA).abs() < 1e-3,
        "P5: на пороге пищи стационар должен равняться θ: {:.7}",
        cm_edge
    );

    // ── controls ──────────────────────────────────────────────────────────────────────────────────
    // silent: нет пищи — основа не растёт, поток нулевой
    let mut silent = world(0.0, true, DELTA, energy);
    let (_, cm_silent, spent_silent) = run(&mut silent);
    println!("silent (food_in=0): cᵐ* {:.7}, расход вещества {:.7}", cm_silent, spent_silent);
    assert!(cm_silent < 1e-9, "silent: без пищи основа не растёт: {:.7}", cm_silent);

    // specific: износ нулевой — оплата не нужна, стационар садится на ёмкость (как в PREREG-CLOSURE-FLOW)
    let mut specific = world(0.25, true, 0.0, energy);
    let (_, cm_specific, _) = run(&mut specific);
    println!("specific (δ=0, оплата вкл.): cᵐ* {:.7} против ёмкости {:.7}", cm_specific, CAP);
    assert!(
        (cm_specific - CAP).abs() < 1e-3,
        "specific: δ=0 обязан садиться на ёмкость: {:.7}",
        cm_specific
    );

    // sham: то же время, оплата выключена — все различия относятся к оплате, а не к горизонту
    let mut sham = world(0.25, false, DELTA, energy);
    let (m_sham_0, _, _) = run(&mut sham);
    let mut sham2 = world(0.25, false, DELTA, energy);
    let m_start = mass(&sham2);
    let mut worst_off: f64 = 0.0;
    for _ in 0..HORIZON {
        let before = mass(&sham2);
        sham2.step();
        let d = (mass(&sham2) - before) - sham2.env.food_in;
        if d.abs() > worst_off {
            worst_off = d.abs();
        }
    }
    println!(
        "sham (оплата выкл.): масса {:.7} → {:.7}, худшее |ΔM − food_in| {:.3e}",
        m_start, m_sham_0, worst_off
    );
    assert!(
        worst_off > 1e-6,
        "sham: без оплаты учёт обязан НЕ замыкаться, иначе P1/P6 ничего не различают: {:.3e}",
        worst_off
    );
}
