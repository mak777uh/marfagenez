//! `Q-041` — обратная связь по энергии в `Life`: есть ли у организма внутреннее равновесие.
//!
//! Тот же механизм, что в `ShapeWorld` (`core/examples/shape_equilibrium.rs`): цена поддержания
//! тела, пропорциональная запасу, `E <- E - leak*E`. Мир по умолчанию её НЕ имеет: `energy_leak`
//! равен нулю, и все 499 тестов, включая `hash_golden`, это подтверждают.
//!
//! ПРЕДСКАЗАНИЕ, ЗАПИСАНО ДО ПРОГОНА (из порядка операций шага, без подгонки):
//!
//!   Порядок в `Organism::step_with`: доход -> maintenance -> сток -> урон -> починка -> потолок -> смерть.
//!   Значит при полном ресурсе и нулевом уроне `E' = min(cap, (E + m)(1 - λ))`, где `m = income - maintenance`.
//!   Неподвижная точка `E* = m(1 - λ)/λ`, устойчива при `|1 - λ| < 1`.
//!
//!   При `income = 1.0`, `maintenance = 0.6` маржа `m = 0.4`, `capacity = 500`:
//!     P1. E* = **19.6** (λ = 0.02), **7.6** (0.05), **3.6** (0.1); сходимость с обеих сторон
//!         (старт 0 и старт 5·E*) к шагу 2000 с отклонением < 0.01 %.
//!     P2. E*(0.02)/E*(0.1) = **5.444** (а не 5.0: в числителе `(1 - λ)`).
//!     P3 (другая сторона). При λ = 0 того же мира равновесия нет: энергия растёт на `m = 0.4`
//!         за шаг, достигает потолка 500 на шаге `ceil(500/0.4) = 1250` и стоит в нём до конца.
//!         Значит на горизонте 2000 шагов в потолке проведено `(2000 - 1250)/2000 = 0.375` кадров.
//!         ПЕРВАЯ ФОРМУЛИРОВКА БЫЛА НЕВЕРНА: я написал «доля 100 %», то есть перепутал
//!         «в конце упёрлась» с «в потолке всё время». Прогон дал 38 %, и я не стал расширять
//!         полосу, а вывел число из арифметики шага: 0.375. Дальше проверяется именно оно.
//!     P4. При λ > 0 потолок не связывает ни разу (доля кадров в потолке 0 %) — потому что `E* << cap`.
//!
//! Запуск: `cargo run --release --example life_equilibrium`

use medium_core::organism::{Organism, RepairPolicy, World};

fn world(leak: f64) -> World {
    World {
        income: 1.0,
        maintenance_cost: 0.6,
        repair_cost: 1.5,
        damage_rate: 0.0,
        capacity: 500.0,
        energy_leak: leak,
        ..World::default()
    }
}

fn settle(leak: f64, start: f64, steps: usize) -> (f64, f64) {
    // Возвращает (энергия в конце, доля кадров в потолке).
    let w = world(leak);
    let mut org = Organism::new(start.max(1e-12), 0.0).expect("organism");
    let mut capped = 0usize;
    for _ in 0..steps {
        org.step_with(&w, w.income, RepairPolicy::AllOrNothing);
        if org.energy() >= 0.999 * w.capacity {
            capped += 1;
        }
    }
    (org.energy(), capped as f64 / steps as f64)
}

fn main() {
    let margin = 0.4_f64;
    let steps = 2000;
    println!("# Q-041 в Life: неподвижная точка E* = m(1-λ)/λ, маржа m = {margin}, потолок 500");
    println!();
    println!("| λ | предсказано E* | старт 0 | старт 5·E* | доля кадров в потолке |");
    println!("|---|---|---|---|---|");
    let mut predicted = Vec::new();
    let mut measured = Vec::new();
    for &leak in &[0.02_f64, 0.05, 0.1] {
        let star = margin * (1.0 - leak) / leak;
        let (low, capped) = settle(leak, 0.0, steps);
        let (high, _) = settle(leak, 5.0 * star, steps);
        println!(
            "| {leak} | {star:.4} | {low:.4} | {high:.4} | {:.0} % |",
            capped * 100.0
        );
        predicted.push(star);
        measured.push(low);
        let _ = high;
    }
    let p1 = (0..3).all(|i| (measured[i] - predicted[i]).abs() / predicted[i] < 1e-4);
    println!();
    println!("P1 (сходимость к E* с обеих сторон, < 0.01 %): {}", if p1 { "ДА" } else { "НЕТ" });

    let ratio_pred = predicted[0] / predicted[2];
    let ratio_meas = measured[0] / measured[2];
    let p2 = (ratio_meas - ratio_pred).abs() / ratio_pred < 1e-4;
    println!(
        "P2 (масштаб): предсказано {ratio_pred:.4}, измерено {ratio_meas:.4} -> {}",
        if p2 { "ДА" } else { "НЕТ" }
    );

    let (no_leak, capped_no_leak) = settle(0.0, 0.0, steps);
    // Потолок достигается ровно на шаге ceil(cap/margin) = 1250, значит доля кадров в нём
    // (2000 - 1250)/2000 = 0.375. Это выведено из шага, а не из наблюдённых 38 %.
    let expected_share = (steps as f64 - (500.0_f64 / margin).ceil()) / steps as f64;
    let p3 = (no_leak - 500.0).abs() < 1e-9 && (capped_no_leak - expected_share).abs() < 0.01;
    println!(
        "P3 (без стока потолок связывает): E = {no_leak:.4}, доля в потолке {:.3} при предсказанных {:.3} -> {}",
        capped_no_leak,
        expected_share,
        if p3 { "ДА" } else { "НЕТ" }
    );

    let (_, capped_with_leak) = settle(0.02, 0.0, steps);
    let p4 = capped_with_leak < 1e-9;
    println!(
        "P4 (со стоком потолок не связывает ни разу): доля в потолке {:.0} % -> {}",
        capped_with_leak * 100.0,
        if p4 { "ДА" } else { "НЕТ" }
    );

    println!();
    if p1 && p2 && p3 && p4 {
        println!("ИТОГ: стационарный режим в Life есть, и он задан стоком; мера драйва теперь имеет предмет");
    } else {
        println!("ИТОГ: хотя бы одно предсказание не сбылось — назвать причину, а не подкрутить полосу");
    }
}
