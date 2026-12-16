//! Участие: задаёт ли стадо условия своего следующего шага (цикл 1317, `Q-03`/`Q-25`).
//!
//! `docs/prereg/PREREG-participation.md` заморожен до прогона. Проверяется не «много особей» и не
//! «они мешают друг другу», а точное утверждение: среда следующего шага — общий запас — держится
//! **составом стада**, а не средой, и у этого есть выведенная форма
//!
//! ```text
//! s* = inflow / (inflow + σ·P),   P = Σ p_i   (суммарная граница стада)
//! P_crit = inflow · (p_f/u_f − 1/σ)           (за этой границей стадо делает шаг особи убыточным)
//! ```
use medium_core::form::{Form, ShapeEconomy};
use medium_core::shape_world::{Pool, ShapeRules, ShapeWorld};
use medium_core::Rng;

const STOCK_MAX: f64 = 100.0;
const SIGMA: f64 = 1.0;
const MU: f64 = 0.1;
const KAPPA: f64 = 0.05;
const STEPS: usize = 400;

fn economy() -> ShapeEconomy {
    ShapeEconomy::new(SIGMA, MU, KAPPA).expect("economy")
}

fn herd_world(side: u32, n: usize, inflow: f64, pooled: bool) -> ShapeWorld {
    let mut rules = ShapeRules::new(economy(), 1e9).expect("rules");
    rules.mutation_rate = 0.0;
    rules.max_population = 512;
    rules.pool = if pooled {
        Pool::new(STOCK_MAX, inflow, STOCK_MAX)
    } else {
        None
    };
    let forms = vec![Form::square(side); n];
    let mut world = ShapeWorld::new(rules, forms);
    // Запас энергии высокий: проба меряет среду, а не смертность. Смерть здесь была бы вторым
    // вопросом, и она задана отдельно (`P3`, `P4` — через маржу).
    for f in world.forms.iter_mut() {
        f.energy = 1e6;
    }
    world
}

fn settle(side: u32, n: usize, inflow: f64) -> ShapeWorld {
    let mut world = herd_world(side, n, inflow, true);
    let mut rng = Rng::new(7);
    for _ in 0..STEPS {
        world.step(&mut rng);
    }
    world
}

fn predicted_fullness(side: u32, n: usize, inflow: f64) -> f64 {
    let p = Form::square(side).perimeter() as f64;
    inflow / (inflow + SIGMA * p * n as f64)
}

fn upkeep(side: u32) -> f64 {
    economy().upkeep(&Form::square(side))
}

#[test]
fn participation_probe() {
    // ---- P1: закон полноты. Стадо задаёт долю, которую себе оставляет.
    for n in [1usize, 3, 9] {
        let world = settle(2, n, 5.0);
        let measured = world.stock / STOCK_MAX;
        let predicted = predicted_fullness(2, n, 5.0);
        println!("PREREG1317 P1 N {n}: s* замер {measured:.9}, вывод {predicted:.9}");
        assert!(
            (measured - predicted).abs() <= 1e-6,
            "P1: N {n} замер {measured:.9} против вывода {predicted:.9}"
        );
    }

    // ---- P2: sham без общего запаса. Тот же индивид, то же число соседей — но связи нет.
    let alone = herd_world(2, 1, 5.0, false);
    let crowded = herd_world(2, 5, 5.0, false);
    let focal = Form::square(2);
    let inc_alone = alone.income_now(&focal);
    let inc_crowded = crowded.income_now(&focal);
    println!("PREREG1317 P2 sham: доход {inc_alone:.12} против {inc_crowded:.12}");
    assert_eq!(inc_alone.to_bits(), inc_crowded.to_bits(), "P2: sham изменил доход");
    assert!(alone.stock.is_infinite() && crowded.stock.is_infinite(), "P2: запас обязан быть неограничен");

    // В пуле та же разница обязана появиться — иначе весь эффект был бы счётом особей.
    let pooled_alone = settle(2, 1, 5.0).income_now(&focal);
    let pooled_crowded = settle(2, 9, 5.0).income_now(&focal);
    println!("PREREG1317 P2 пул: доход один {pooled_alone:.6}, в стаде {pooled_crowded:.6}");
    assert!(
        pooled_crowded < 0.5 * pooled_alone,
        "P2: стадо не изменило условие следующего шага: {pooled_alone:.6} -> {pooled_crowded:.6}"
    );

    // ---- P3: выведенный порог по составу стада.
    let p_f = Form::square(2).perimeter() as f64;
    let p_crit = 5.0 * (p_f / upkeep(2) - 1.0 / SIGMA);
    let n_crit = p_crit / p_f;
    let m9 = settle(2, 9, 5.0).margin_now(&focal);
    let m10 = settle(2, 10, 5.0).margin_now(&focal);
    println!("PREREG1317 P3: P_crit {p_crit:.6} => N_crit {n_crit:.6}; маржа N9 {m9:.9}, N10 {m10:.9}");
    assert!(m9 > 0.0, "P3: при N = 9 маржа уже отрицательна: {m9:.9}");
    assert!(m10 < 0.0, "P3: при N = 10 маржа ещё положительна: {m10:.9}");
    assert!((n_crit - 9.375).abs() < 1e-9, "P3: вывод N_crit разошёлся с 9.375: {n_crit:.9}");

    // ---- P4: held-out вне точки подбора — три конфигурации, каждая со своим переворотом.
    let held_out = [
        (2u32, 2.0f64, 3usize, 4usize),
        (3u32, 5.0f64, 3usize, 4usize),
        (3u32, 2.0f64, 1usize, 2usize),
    ];
    for (side, inflow, n_ok, n_bad) in held_out {
        let p_h = Form::square(side).perimeter() as f64;
        let crit = inflow * (p_h / upkeep(side) - 1.0 / SIGMA) / p_h;
        let m_ok = settle(side, n_ok, inflow).margin_now(&Form::square(side));
        let m_bad = settle(side, n_bad, inflow).margin_now(&Form::square(side));
        println!(
            "PREREG1317 P4 side {side} inflow {inflow}: N_crit вывод {crit:.6}, маржа N{n_ok} {m_ok:.9}, N{n_bad} {m_bad:.9}"
        );
        assert!((crit.floor() as usize) == n_ok, "P4: вывод N_crit {crit:.6} не попадает между {n_ok} и {n_bad}");
        assert!(m_ok > 0.0, "P4 side {side} inflow {inflow}: при N = {n_ok} маржа отрицательна: {m_ok:.9}");
        assert!(m_bad < 0.0, "P4 side {side} inflow {inflow}: при N = {n_bad} маржа положительна: {m_bad:.9}");
    }
}
