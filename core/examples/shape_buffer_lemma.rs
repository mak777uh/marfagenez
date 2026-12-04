//! M-120 — буфер-лемма: закон среднего двух фаз есть свойство аккумулятора, а не среды.
//!
//! `FINDING-244` измерил границу клетки как `sigma*p*f̄ - (mu*n + kappa*n^2/p)`, где `f̄` —
//! **среднее двух фаз** чередования: `1 - d/S` и `1`. При `S = 100`, `d = 8` это 6.655.
//! Но почему среднее, а не худшая фаза? Механизм, названный в M-120: у формы есть
//! **неограниченный аккумулятор** `energy += income - upkeep`, и интегратор превращает
//! переменный доход в его среднее. Значит закон среднего — свойство буфера.
//!
//! ПРЕДСКАЗАНИЕ, ЗАПИСАНО ДО ПРОГОНА (из формулы, без подгонки):
//!
//!   без потолка (`energy_cap = None`) граница = `8*0.96 - 1.025` = **6.655**
//!       -> при `f0 = 6.60` мир жив, при `f0 = 6.70` мёртв.
//!   с потолком, который не даёт накопить разницу фаз, граница = `8*0.84 - 1.025` = **6.335**
//!       -> при `f0 = 6.40` мир жив, при `f0 = 6.60` мёртв.
//!
//! Дискриминирующая точка одна: `f0 = 6.60`. Под средним она жива, под худшей фазой мертва.
//! Если при связывающем потолке `f0 = 6.60` продолжает жить, механизм назван неверно (это
//! будет «верное число по неверной причине»), и лемму надо снимать, а не подкручивать.
//!
//! Запуск: `cargo run --release --example shape_buffer_lemma`

use medium_core::form::{Form, ShapeEconomy};
use medium_core::shape_world::{Pool, ShapeRules, ShapeWorld};
use medium_core::Rng;

const INFLOW: f64 = 300.0;
const STOCK: f64 = 100.0;
const STEPS: usize = 400;
const SEEDS: u64 = 16;

fn rules(f0: f64, cap: Option<f64>) -> ShapeRules {
    let economy = ShapeEconomy::new(2.0, 1.0, 0.1)
        .and_then(|e| e.with_fixed_cost(f0))
        .expect("valid economy");
    let base = ShapeRules::new(economy, 40.0).expect("rules");
    let mut r = base
        .with_energy_cap(cap)
        .expect("valid cap");
    r.max_population = 64;
    r.pool = Pool::new(STOCK, INFLOW, STOCK);
    r.p_grow = 0.27;
    r.birth_cost_per_cell = 4.0;
    r
}

fn survivors(f0: f64, cap: Option<f64>) -> usize {
    let mut alive = 0;
    for seed in 1..=SEEDS {
        let mut world = ShapeWorld::new(rules(f0, cap), vec![Form::square(1)]);
        let mut rng = Rng::new(seed);
        for _ in 0..STEPS {
            world.step(&mut rng);
        }
        if !world.forms.is_empty() {
            alive += 1;
        }
    }
    alive
}

fn main() {
    println!("# M-120 буфер-лемма: S = {STOCK}, шагов {STEPS}, сидов {SEEDS}");
    println!("# предсказание: без потолка граница 6.655, со связывающим потолком 6.335");
    println!("# дискриминирующая точка f0 = 6.60: под средним жива, под худшей фазой мертва");
    println!();
    println!("| f0 | без потолка | cap=20 | cap=0.9 | cap=0.5 | cap=0.2 |");
    println!("|---|---|---|---|---|---|");
    // Сетка поправлена ДО счёта по формуле, а не по результату: при f0 = 6.60 маржа худшей
    // фазы равна 5.695 - 6.60 = -0.905, поэтому потолок 1.0 ещё держит один шаг буфера и
    // ничего не связывает. Связывающий потолок обязан быть НИЖЕ 0.905.
    let caps = [None, Some(20.0), Some(0.9), Some(0.5), Some(0.2)];
    let mut grid = Vec::new();
    for f0 in [6.30, 6.35, 6.60, 6.70] {
        let row: Vec<usize> = caps
            .iter()
            .map(|cap| survivors(f0, *cap))
            .collect();
        println!(
            "| {f0:.2} | {}/16 | {}/16 | {}/16 | {}/16 | {}/16 |",
            row[0], row[1], row[2], row[3], row[4]
        );
        grid.push((f0, row));
    }
    println!();
    let at = |f0: f64| {
        grid.iter()
            .find(|(x, _)| (*x - f0).abs() < 1e-9)
            .map(|(_, r)| r.clone())
            .expect("f0 in grid")
    };
    let none_660 = at(6.60)[0];
    let none_670 = at(6.70)[0];
    let tight_635 = at(6.35)[4];
    let tight_660 = at(6.60)[4];
    println!("P1 (без потолка граница 6.655): f0=6.60 живых {none_660}/16, f0=6.70 живых {none_670}/16");
    println!("P2 (со связывающим потолком 0.2 граница 6.335): f0=6.35 живых {tight_635}/16, f0=6.60 живых {tight_660}/16");
    let p1 = none_660 == 16 && none_670 == 0;
    let p2 = tight_635 == 16 && tight_660 == 0;
    println!(
        "ВЕРДИКТ: {}",
        match (p1, p2) {
            (true, true) => "буфер-лемма подтверждена: закон среднего — свойство аккумулятора",
            (true, false) => "потолок не двигает границу: механизм назван неверно",
            (false, true) => "без потолка граница не 6.655: сначала перемерить базу",
            (false, false) => "ни то ни другое: мир надо пересобрать, а не подкрутить",
        }
    );
}
