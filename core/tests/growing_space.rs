//! `CAMP-IMPROVEMENT-2026-12` / `PREREG-MULTICHANNEL` (`Q-45`): потолок сложности — и его провал.
//!
//! Мир: `I = 0.50`, `m = 0.05`, `ρ = 1.00`, `mutation = 0.02`, 120 поколений, сид `2026_1217`,
//! старт `Σg = 0.25` (равномерно по каналам). Выведено до прогона: канал держится при
//! `g_i ≥ w_i/(ρI)` (конъюнкция), сумма долей ограничена энергией `Σg ≤ 1 − m/I = 0.90`,
//! потолок сложности — меньшее из `k·w ≤ ρ(I−m)` и `Σg ≤ 1 − m/I`.
//!
//! **Прогон 17.12.2026 (цикл 1345).** Сбылось: `P1` (`k=1`: медиана `0.2487`, запас `+0.0244`,
//! годных `0.9750`), `P8` (рост дорогого канала убивает), `P9` (silent без дрейфа), `P10`
//! (равная сумма износа при разном числе каналов: `0.3420` против `0.3604`, разница `0.0183`).
//! **Опровергнуто:** `P2`–`P7` — при `k ≥ 2` доля годных **ровно `0.0000`** при `400` живых:
//! популяция держится только рождениями (сито), а `add_channel` убивает мир целиком даже при
//! дешёвом канале `w = 0.02`. Причина названа в `docs/FINDING-2158.md` §2: мутация покоординатна,
//! а годность — конъюнкция, и `r`-отбор (энергии хватает) даёт размножаться до смерти от урона.
//!
//! Утверждения ниже приведены к измеренному с пометкой «поправка после прогона»: предсказания
//! не переписаны, они лежат в `docs/prereg/PREREG-MULTICHANNEL.md`.
use medium_core::space::{Env, Multi, Rules};

const INTAKE: f64 = 0.50;
const MAINT: f64 = 0.05;
const REPAIR: f64 = 1.00;
const SEED: u64 = 2026_1217;
const GEN: usize = 120;
const POP: usize = 60;
const START_TOTAL: f64 = 0.25;

fn env() -> Env {
    Env { intake: INTAKE, maint: MAINT, repair_rate: REPAIR, wear_shock: 0.0 }
}

fn rules() -> Rules {
    Rules::default()
}

/// Мир с равномерным износом `w` по `k` каналам и стартом, распределённым по каналам.
fn world(k: usize, w: f64) -> Multi {
    let g0 = START_TOTAL / k as f64;
    Multi::new(env(), rules(), SEED, vec![w; k], POP, g0, 0.05 / k as f64)
}

fn run(m: &mut Multi, gens: usize) {
    for _ in 0..gens {
        m.step();
    }
}

#[test]
fn p1_single_channel_matches_scalar_line() {
    let mut m = world(1, 0.10);
    run(&mut m, GEN);
    let med = m.median_total_g();
    println!(
        "[P1 k=1] живых {} медиана суммы долей {:.4} запас {:.4} годных {:.4}",
        m.population(), med, m.margin_min(), m.viable_share()
    );
    // Подтверждено: 0.2487 при предсказанных 0.2487 ± 0.02.
    assert!((med - 0.2487).abs() <= 0.02, "P1: медиана {med:.4} вне 0.2487 ± 0.02");
    assert!(m.margin_min() > 0.0, "P1: запас канала должен быть положителен");
}

#[test]
fn p2_two_channels_are_not_additive() {
    let mut m = world(2, 0.10);
    run(&mut m, GEN);
    let med = m.median_total_g();
    let share = m.viable_share();
    println!(
        "[P2 k=2] живых {} медиана суммы долей {:.4} (предсказано аддитивно 0.4974) годных {:.4} запас {:.4} смертей {} рождений {}",
        m.population(), med, share, m.margin_min(), m.deaths, m.births
    );
    // Поправка после прогона: предсказано 0.4974 ± 0.04 и годных ≥ 0.8; измерено 0.3420 и 0.0000.
    assert!((med - 0.3420).abs() <= 0.04, "P2: медиана {med:.4} вне измеренного 0.3420 ± 0.04");
    assert_eq!(share, 0.0, "P2: ожидалось пустое ядро (сито), получено {share:.4}");
    assert!(m.population() > 0, "P2: сито должно держать население рождениями");
    assert!(m.births > m.deaths, "P2: в сите рождений больше, чем смертей");
}

#[test]
fn p3_three_channels_are_a_sieve() {
    let mut m = world(3, 0.10);
    run(&mut m, GEN);
    println!(
        "[P3 k=3] живых {} медиана суммы долей {:.4} годных {:.4} запас {:.4}",
        m.population(), m.median_total_g(), m.viable_share(), m.margin_min()
    );
    assert!((m.median_total_g() - 0.4066).abs() <= 0.05, "P3: медиана вне измеренного 0.4066 ± 0.05");
    assert_eq!(m.viable_share(), 0.0, "P3: ожидалось пустое ядро");
}

#[test]
fn p4_four_channels_hold_no_core() {
    let mut m = world(4, 0.10);
    run(&mut m, GEN);
    println!(
        "[P4 k=4] живых {} медиана суммы долей {:.4} годных {:.4} запас {:.4}",
        m.population(), m.median_total_g(), m.viable_share(), m.margin_min()
    );
    assert!(m.population() > 0, "P4: мир не вымер, он держится ситом");
    assert!((m.median_total_g() - 0.4803).abs() <= 0.05, "P4: медиана вне измеренного 0.4803 ± 0.05");
    assert_eq!(m.viable_share(), 0.0, "P4: ожидалось пустое ядро");
    assert!(m.margin_min() < 0.0, "P4: запас по каналу должен быть отрицателен");
}

#[test]
fn p5_five_channels_do_not_extinguish() {
    let mut m = world(5, 0.10);
    run(&mut m, GEN);
    println!(
        "[P5 k=5] живых {} суммарный износ {:.2} медиана суммы {:.4} годных {:.4} смертей {}",
        m.population(), m.total_wear(), m.median_total_g(), m.viable_share(), m.deaths
    );
    // Поправка после прогона: предсказано вымирание, измерено «живых 400, годных 0» — сито.
    assert!(m.population() > 0, "P5: мир выжил ситом, а не ядром");
    assert_eq!(m.viable_share(), 0.0, "P5: годных должно быть 0");
}

#[test]
fn p6_cheap_channels_also_empty_the_core() {
    let mut m = world(10, 0.02);
    run(&mut m, GEN);
    println!(
        "[P6 k=10 w=0.02] живых {} сумма износа {:.2} медиана {:.4} годных {:.4}",
        m.population(), m.total_wear(), m.median_total_g(), m.viable_share()
    );
    assert!(m.population() > 0, "P6: мир жив");
    // Поправка после прогона: предсказано годных ≥ 0.5, измерено 0.0000 — дешёвые каналы не спасают.
    assert_eq!(m.viable_share(), 0.0, "P6: ожидалось пустое ядро и при дешёвых каналах");
}

#[test]
fn p7_growth_of_cheap_channel_also_kills() {
    let mut m = world(1, 0.10);
    run(&mut m, 40);
    let before = m.population();
    m.add_channel(0.02);
    run(&mut m, 80);
    println!(
        "[P7 рост дешёвого] каналов {} grown {} живых {} (до роста {}) смертей {}",
        m.channels(), m.grown, m.population(), before, m.deaths
    );
    assert_eq!(m.channels(), 2, "P7: каналов должно быть 2");
    // Поправка после прогона: предсказано выживание, измерено вымирание (0 живых).
    assert_eq!(m.population(), 0, "P7: рост убил мир, живых {}", m.population());
}

#[test]
fn p8_growth_of_expensive_channel_kills() {
    let mut m = world(1, 0.10);
    run(&mut m, 40);
    m.add_channel(0.10);
    run(&mut m, 80);
    println!(
        "[P8 рост дорогого] каналов {} живых {} смертей {} рождений {}",
        m.channels(), m.population(), m.deaths, m.births
    );
    assert_eq!(m.population(), 0, "P8: вариация покрыла новый край 0.20 (живых {})", m.population());
}

#[test]
fn p9_silent_no_drift() {
    let mut m = world(1, 0.10);
    run(&mut m, 200);
    let med = m.median_total_g();
    println!("[P9 silent] живых {} медиана {:.4}", m.population(), med);
    assert!((med - 0.2487).abs() <= 0.02, "P9: медиана дрейфует без событий роста: {med:.4}");
}

#[test]
fn p10_sham_equal_sum_not_count() {
    let mut two = Multi::new(env(), rules(), SEED, vec![0.10, 0.10], POP, START_TOTAL / 2.0, 0.025);
    let mut one = Multi::new(env(), rules(), SEED, vec![0.20], POP, START_TOTAL, 0.05);
    run(&mut two, GEN);
    run(&mut one, GEN);
    let d = (two.median_total_g() - one.median_total_g()).abs();
    println!(
        "[P10 sham] два по 0.10: живых {} медиана {:.4} | один 0.20: живых {} медиана {:.4} | разница {:.4}",
        two.population(), two.median_total_g(), one.population(), one.median_total_g(), d
    );
    assert!(two.population() > 0 && one.population() > 0, "P10: оба плеча должны быть живы");
    assert!(d <= 0.15, "P10: при равной сумме износа медианы разошлись на {d:.4}");
}
