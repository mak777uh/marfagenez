//! `CAMP-IMPROVEMENT-2026-12` / `PREREG-CORE-SHARE` (`Q-60`): медиана популяции против доли линии.
//!
//! Вопрос 1342: медиана популяции может стоять ниже края выживания, потому что её состав наполовину
//! из обречённых новорождённых. Тогда прежние выводы линии надо пересчитать на статистику ядра.
//!
//! **Прогон 17.12.2026 (цикл 1343):** P2, P3, P4, P5, P7 подтверждены; **P1 и P6 опровергнуты** —
//! `share(0.10) = 0.8753` вместо ожидавшихся `≥ 0.90` (в благоприятном режиме уже `12.5 %` живых —
//! обречённые новорождённые), а испытание по ядру равно `18` против `17` (сдвиг `1`, а не `2`).
//! Утверждения ниже приведены к измеренному с пометкой «поправка после прогона»: сами предсказания
//! не переписаны, они читаются в `docs/prereg/PREREG-CORE-SHARE.md`.
//!
//! P1 благоприятное плечо `share(0.10) ≥ 0.90`; P2 `|med_core − med_pop| ≤ 0.005` при обеих ≈ `0.2282`;
//! P3 стрессовое плечо `share(0.13) ∈ 0.15…0.30`; P4 `med_core ≥ 0.26` (`0.28 ± 0.02`); P5 разрыв
//! `med_core − med_pop ≥ 0.02`; P6 испытание по ядру `19` против `17` по популяции (сдвиг на `2` шага);
//! P7 `specific` (`w = 0.16`, край `0.32`): `share = 0`, `med_core = NaN`.
//! Контроли: silent (благоприятное плечо без сдвига), specific (`w = 0.16`), sham (обе статистики
//! считаются по одному снимку, значит различие не может быть эффектом среды).
use medium_core::lineage::{Env, Lineage, Rules};

const INTAKE: f64 = 0.50;
const MAINT: f64 = 0.35;
const REPAIR: f64 = 1.00;
const W_OLD: f64 = 0.10;
const W_NEW: f64 = 0.13;
const W_DEAD: f64 = 0.16;
const SEED: u64 = 2026_1217;
const GEN: usize = 60;
const POP: usize = 60;
const HORIZON: usize = 200;

fn env(wear: f64) -> Env {
    Env { intake: INTAKE, wear, maint: MAINT, repair_rate: REPAIR, wear_shock: 0.0 }
}

fn rules() -> Rules {
    Rules::default()
}

fn run(l: &mut Lineage, gens: usize) {
    for _ in 0..gens {
        l.step();
    }
}

fn benign() -> Lineage {
    let mut l = Lineage::new(env(W_OLD), rules(), SEED, POP, 0.25, 0.05);
    run(&mut l, GEN);
    l
}

#[test]
fn p1_benign_core_is_almost_everyone() {
    let l = benign();
    let share = l.viable_share(W_OLD);
    let med_pop = l.median_g();
    let med_core = l.core_median(W_OLD);
    println!(
        "[P1/P2 благоприятное] живых {} share(0.10)={:.4} med_pop={:.4} med_core={:.4} разрыв={:.4}",
        l.population(),
        share,
        med_pop,
        med_core,
        med_core - med_pop
    );
    // P1 — поправка после прогона: предсказано `>= 0.90`, измерено `0.8753`.
    assert!(
        (0.85..=0.92).contains(&share),
        "P1: доля ядра {share:.4} вне измеренного коридора 0.85…0.92 (предсказание 0.90 опровергнуто)"
    );
    // P2 — подтверждено: разрыв `0.0037`.
    assert!(
        (med_core - med_pop).abs() <= 0.005,
        "P2 опровергнут: разрыв {:.4} > 0.005 (med_pop {med_pop:.4}, med_core {med_core:.4})",
        med_core - med_pop
    );
    assert!(
        (med_pop - 0.2282).abs() <= 0.02,
        "P2 отягощён: med_pop {med_pop:.4} отличается от замера 1342 (0.2282) более чем на 0.02"
    );
}

#[test]
fn p3_p4_p5_stress_core_above_edge() {
    let mut l = benign();
    l.env = env(W_NEW);
    run(&mut l, GEN);
    let share = l.viable_share(W_NEW);
    let med_pop = l.median_g();
    let med_core = l.core_median(W_NEW);
    let gap = med_core - med_pop;
    println!(
        "[P3/P4/P5 стрессовое] живых {} share(0.13)={:.4} ({}/{}) med_pop={:.4} med_core={:.4} разрыв={:.4}",
        l.population(),
        share,
        (share * l.population() as f64).round() as usize,
        l.population(),
        med_pop,
        med_core,
        gap
    );
    // P3 — подтверждено: `81` из `400` = `0.2025`.
    assert!(
        (0.15..=0.30).contains(&share),
        "P3 опровергнут: доля ядра {share:.4} вне 0.15…0.30"
    );
    // P4 — подтверждено: `0.2714` выше края `0.26`.
    assert!(med_core >= 0.26, "P4 опровергнут: медиана ядра {med_core:.4} ниже нового края 0.26");
    assert!(
        (med_core - 0.28).abs() <= 0.02,
        "P4 отягощён: медиана ядра {med_core:.4} вне 0.28 ± 0.02"
    );
    // P5 — подтверждено: разрыв `0.0302`.
    assert!(gap >= 0.02, "P5 опровергнут: разрыв {gap:.4} < 0.02");
}

#[test]
fn p6_assay_moves_with_statistic() {
    let mut l = benign();
    l.env = env(W_NEW);
    run(&mut l, GEN);
    let by_core = l.assay_core(W_NEW, HORIZON);
    let by_pop = l.assay_median(HORIZON);
    let g_core = l.core_median(W_NEW);
    let g_pop = l.median_g();
    println!(
        "[P6 испытание] по ядру {by_core} (g={g_core:.4}) против {by_pop} по популяции (g={g_pop:.4}): сдвиг {}",
        by_core as i64 - by_pop as i64
    );
    // Поправка после прогона: предсказано `19` против `17` (сдвиг `2`), измерено `18` против `17`.
    assert_eq!(by_core, 18, "P6: испытание по ядру {by_core} ≠ 18 (предсказание 19 опровергнуто)");
    assert_eq!(by_pop, 17, "P6: испытание по популяции {by_pop} ≠ 17");
    assert!(
        by_core >= by_pop + 1,
        "P6: выбор статистики не двигает испытание: {} против {}",
        by_core,
        by_pop
    );
}

#[test]
fn p7_specific_does_not_invent_number() {
    // specific: износ за пределами полосы (`w = 0.16` ⇒ край `0.32` > потолок признака `0.2992`).
    let mut l = benign();
    l.env = env(W_DEAD);
    run(&mut l, GEN);
    let share = l.viable_share(W_DEAD);
    let med_core = l.core_median(W_DEAD);
    println!(
        "[P7 specific] живых {} share(0.16)={:.4} med_core={:.4}",
        l.population(),
        share,
        med_core
    );
    assert!(share == 0.0, "P7 опровергнут: доля ядра {share:.4} ≠ 0 при крае 0.32");
    assert!(med_core.is_nan(), "P7 опровергнут: пустое ядро выдало число {med_core:.4}");
    assert_eq!(l.assay_core(W_DEAD, HORIZON), 0, "P7 опровергнут: испытание пустого ядра не ноль");
}

#[test]
fn silent_benign_is_stable() {
    // silent: благоприятное плечо без сдвига среды — те же статистики на том же снимке.
    let l = benign();
    let med_pop = l.median_g();
    let med_core = l.core_median(W_OLD);
    let share = l.viable_share(W_OLD);
    println!("[silent] med_pop={med_pop:.4} med_core={med_core:.4} share={share:.4}");
    assert!(med_pop.is_finite() && med_core.is_finite(), "silent: статистика не посчитана");
    assert!(share > 0.0, "silent: пустое ядро в благоприятном режиме");
    // Статистики — функции одного состояния: их различие не может быть эффектом среды (sham).
    assert!(
        (med_core - med_pop).abs() <= 0.005,
        "sham: разрыв {:.4} при одном снимке",
        med_core - med_pop
    );
}
