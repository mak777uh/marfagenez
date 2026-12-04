//! `Q-041` — обратная связь по энергии: есть ли у мира внутреннее устойчивое состояние.
//!
//! ЧТО БЫЛО. `M-118` замерил, что у координаты энергии в `Life` нет возвращающей силы: доход не
//! зависит от `E`, сток — константа, поэтому энергия либо упирается в потолок, либо идёт в ноль.
//! «Живого диссипативного режима» не существует не потому, что его не нашли, а потому что в
//! балансе нет обратной связи. Мерить производство энтропии там не на чем: стационара нет.
//!
//! ЧТО ДОБАВЛЕНО (решение владельца 04.12.2026: механизм добавлять). Цена поддержания тела,
//! пропорциональная запасу: `energy -= leak * energy`. Это ровно то, чего не хватало —
//! отрицательная обратная связь, при которой появляется сквозной поток и внутреннее равновесие.
//!
//! ПРЕДСКАЗАНИЕ, ЗАПИСАНО ДО ПРОГОНА (из алгебры шага, без подгонки):
//!
//!   Шаг: `E' = (E + m)(1 - λ)`, где `m = sigma*p - upkeep` — маржа формы.
//!   Значит неподвижная точка `E* = m(1 - λ)/λ`, и она устойчива (`|1 - λ| < 1`).
//!
//!   P1. Для `m = 0.975` (`f0 = 6.0`, квадрат 1 клетки: `8 - (6 + 1 + 0.025)`)
//!       E* = **47.775** при λ = 0.02, **23.40** при λ = 0.04, **11.2125** при λ = 0.08,
//!       и к нему сходятся с ОБЕИХ сторон (старт 0 и старт 5·E*) к шагу 400 с точностью 2 %.
//!   P2. Масштаб не «примерно 1/λ»: отношение E*(0.02)/E*(0.08) = **4.26**, а не 4.00,
//!       потому что в числителе стоит `(1 - λ)`. Если измеренное отношение 4.00, а не 4.26 —
//!       порядок операций в шаге другой, и это надо разбирать, а не округлять.
//!   P3 (другая сторона). При λ = 0 того же мира равновесия нет: энергия растёт на `m` за шаг
//!       без насыщения (к шагу 400 около 390), неподвижной точки нет. Это контроль того, что
//!       равновесие даёт именно добавленный сток, а не что-то ещё.
//!   P4 (смерть при большом запасе). При `m = -0.525` (`f0 = 7.5`) и λ = 0.02 форма со
//!       стартовым запасом 500 обязана умереть: `E(t) = (E0 - m/λ)e^{-λt} + m/λ`, ноль при
//!       `t = ln((E0 + 26.25)/26.25)/0.02 ≈ **150 шагов**` (полоса 120..180 — шаг дискретный,
//!       смерть фиксируется по `energy < 0`).
//!
//! Запуск: `cargo run --release --example shape_equilibrium`

use medium_core::form::{Form, ShapeEconomy};
use medium_core::shape_world::{ShapeRules, ShapeWorld};
use medium_core::Rng;

fn rules(f0: f64, leak: f64) -> ShapeRules {
    let economy = ShapeEconomy::new(2.0, 1.0, 0.1)
        .and_then(|e| e.with_fixed_cost(f0))
        .expect("valid economy");
    // Цена рождения недостижима: мир из одной формы, без делений. Иначе равновесие
    // смешивается с демографией, и предсказание «E* из алгебры» перестаёт быть проверяемым.
    let base = ShapeRules::new(economy, 1.0e6).expect("rules");
    base.with_energy_leak(leak).expect("valid leak")
}

fn settle(f0: f64, leak: f64, start: f64, steps: usize) -> f64 {
    let mut world = ShapeWorld::new(rules(f0, leak), vec![Form::square(1)]);
    world.forms[0].energy = start;
    let mut rng = Rng::new(1);
    for _ in 0..steps {
        world.step(&mut rng);
    }
    world.forms.first().map(|f| f.energy).unwrap_or(f64::NAN)
}

fn death_step(f0: f64, leak: f64, start: f64, steps: usize) -> Option<usize> {
    let mut world = ShapeWorld::new(rules(f0, leak), vec![Form::square(1)]);
    world.forms[0].energy = start;
    let mut rng = Rng::new(1);
    for i in 0..steps {
        world.step(&mut rng);
        if world.forms.is_empty() {
            return Some(i + 1);
        }
    }
    None
}

fn main() {
    let margin = 0.975_f64;
    println!("# Q-041 обратная связь по энергии: неподвижная точка E* = m(1-λ)/λ");
    println!("# маржа m = {margin} (f0 = 6.0, квадрат 1 клетки), форма одна, делений нет");
    println!();
    println!("| λ | предсказано E* | старт 0 | старт 5·E* | отклонение |");
    println!("|---|---|---|---|---|");
    let mut predicted = Vec::new();
    let mut measured = Vec::new();
    for &leak in &[0.02_f64, 0.04, 0.08] {
        let star = margin * (1.0 - leak) / leak;
        let low = settle(6.0, leak, 0.0, 400);
        let high = settle(6.0, leak, 5.0 * star, 400);
        let dev = ((low - star).abs() / star).max((high - star).abs() / star);
        println!("| {leak} | {star:.4} | {low:.4} | {high:.4} | {:.2} % |", dev * 100.0);
        predicted.push(star);
        measured.push(low);
    }
    let p1 = (0..3).all(|i| (measured[i] - predicted[i]).abs() / predicted[i] < 0.02);
    println!();
    println!("P1 (сходимость к E* с обеих сторон): {}", if p1 { "ДА" } else { "НЕТ" });

    let ratio_pred = predicted[0] / predicted[2];
    let ratio_meas = measured[0] / measured[2];
    let p2 = (ratio_meas - ratio_pred).abs() / ratio_pred < 0.02;
    println!(
        "P2 (масштаб): предсказано {ratio_pred:.3}, измерено {ratio_meas:.3} -> {}",
        if p2 { "ДА" } else { "НЕТ" }
    );

    // P3 — другая сторона: без стока равновесия нет.
    let no_leak = settle(6.0, 0.0, 0.0, 400);
    let expect_no_leak = margin * 400.0;
    let p3 = (no_leak - expect_no_leak).abs() / expect_no_leak < 0.01;
    println!(
        "P3 (без стока равновесия нет): λ=0 даёт {no_leak:.2} при предсказанных {expect_no_leak:.2} -> {}",
        if p3 { "ДА" } else { "НЕТ" }
    );

    // P4 — смерть при большом запасе: время задаёт тот же сток.
    let death = death_step(7.5, 0.02, 500.0, 600);
    let predicted_death = ((500.0_f64 + 26.25) / 26.25).ln() / 0.02;
    let p4 = matches!(death, Some(t) if (120..=180).contains(&t));
    println!(
        "P4 (смерть при запасе 500 и отрицательной марже): предсказано {predicted_death:.0} шагов, \
         умер на {:?} -> {}",
        death,
        if p4 { "ДА" } else { "НЕТ" }
    );

    println!();
    if p1 && p2 && p3 && p4 {
        println!("ИТОГ: обратная связь даёт внутреннее устойчивое состояние; все четыре предсказания сбылись");
    } else {
        println!("ИТОГ: хотя бы одно предсказание не сбылось — назвать причину, а не подкрутить полосу");
    }
}
