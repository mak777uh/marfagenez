//! Порог вторжения с множителем `σ` (`Q-54`, `PREREG-INVASION-SIGMA`).
//!
//! Теорема `laws/Medium/Invasion.lean` (`invasion_iff`) утверждает: при полноте
//! `s* = inflow/(inflow + herd)`, `herd = σ·P`, маржа `σ·p·s* − u` положительна тогда и только тогда, когда
//!
//! ```text
//! herd < σ · inflow · (p/u − 1/σ)
//! ```
//!
//! Внешний разбор записал то же без множителя `σ`. При `σ = 1` чтения совпадают (там и лежит прежний замер
//! `N_crit = 9.375`), поэтому прогон берёт `σ = 0.5`: правильная граница `N_crit = 8.75`, формула без `σ`
//! дала бы `17.5`. Это и есть различающий прогон, назначенный до запуска.
use medium_core::form::{Form, ShapeEconomy};
use medium_core::shape_world::{Pool, ShapeRules, ShapeWorld};
use medium_core::Rng;

const STOCK_MAX: f64 = 100.0;
const SIGMA: f64 = 0.5;
const MU: f64 = 0.1;
const KAPPA: f64 = 0.05;
const STEPS: usize = 400;

fn economy() -> ShapeEconomy {
    ShapeEconomy::new(SIGMA, MU, KAPPA).expect("economy")
}

fn herd_world(side: u32, n: usize, inflow: f64) -> ShapeWorld {
    let mut rules = ShapeRules::new(economy(), 1e9).expect("rules");
    rules.mutation_rate = 0.0;
    rules.max_population = 512;
    rules.pool = Some(Pool::new(STOCK_MAX, inflow, STOCK_MAX).expect("pool"));
    let forms = vec![Form::square(side); n];
    let mut world = ShapeWorld::new(rules, forms);
    // Энергия высокая: проба меряет среду, а не смертность.
    for f in world.forms.iter_mut() {
        f.energy = 1e6;
    }
    world
}

fn settle(side: u32, n: usize, inflow: f64) -> ShapeWorld {
    let mut world = herd_world(side, n, inflow);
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
fn invasion_sigma_boundary() {
    let side = 2u32;
    let inflow = 5.0f64;
    let focal = Form::square(side);
    let p_f = focal.perimeter() as f64;
    let u = upkeep(side);

    // ---- P1: закон полноты при σ = 0.5.
    for n in [1usize, 4, 9] {
        let world = settle(side, n, inflow);
        let measured = world.stock / STOCK_MAX;
        let predicted = predicted_fullness(side, n, inflow);
        println!("PREREG-INVASION-SIGMA P1 N {n}: s* замер {measured:.9}, вывод {predicted:.9}");
        assert!(
            (measured - predicted).abs() <= 1e-6,
            "P1: N {n} замер {measured:.9} против вывода {predicted:.9}"
        );
    }

    // ---- P2: граница с множителем σ. herd = σ·p·n, поэтому N_crit = herd_crit/(σ·p).
    let herd_crit = SIGMA * inflow * (p_f / u - 1.0 / SIGMA);
    let n_crit = herd_crit / (SIGMA * p_f);
    let m8 = settle(side, 8, inflow).margin_now(&focal);
    let m9 = settle(side, 9, inflow).margin_now(&focal);
    println!(
        "PREREG-INVASION-SIGMA P2: p {p_f}, u {u:.6}; herd_crit {herd_crit:.6} => N_crit {n_crit:.6}; \
         маржа N8 {m8:.9}, N9 {m9:.9}"
    );
    assert!(
        (n_crit - 8.75).abs() < 1e-9,
        "P2: выведенный N_crit разошёлся с 8.75: {n_crit:.9}"
    );
    assert!(m8 > 0.0, "P2: при N = 8 маржа уже не положительна: {m8:.9}");
    assert!(m9 < 0.0, "P2: при N = 9 маржа ещё не отрицательна: {m9:.9}");

    // ---- P3: формула без σ (пакет) предсказала бы N_crit = 17.5; замер обязан её опровергнуть.
    let n_crit_pack = inflow * (p_f / u - 1.0 / SIGMA) / (SIGMA * p_f);
    let m17 = settle(side, 17, inflow).margin_now(&focal);
    println!(
        "PREREG-INVASION-SIGMA P3: формула без σ дала бы N_crit {n_crit_pack:.6}; маржа N17 {m17:.9}"
    );
    assert!(
        (n_crit_pack - 17.5).abs() < 1e-9,
        "P3: формула без σ дала не 17.5: {n_crit_pack:.9}"
    );
    assert!(
        m17 < 0.0,
        "P3: при N = 17 маржа положительна — формула без σ не опровергнута, теорема под вопросом: {m17:.9}"
    );
}
