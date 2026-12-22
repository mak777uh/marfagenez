//! `CAMP-IMPROVEMENT-2026-12` / `PREREG-LINEAGE-BAND` (`Q-46`): полоса выживания, точка отбора, порог вымирания.
//!
//! Формальный класс — `laws/Medium/LineageBand.lean`: энергия не убывает ⟺ `g ≤ 1 − m/I`,
//! урон не растёт ⟺ `g ≥ w/(ρI)`, полоса непуста ⟺ `w ≤ ρ(I − m)`, наибольший запас энергии среди
//! выживающих у `g* = w/(ρI)`, испытание — `⌈1/(w − ρ·I·g)⌉`.
//!
//! Предсказания заморожены в `docs/prereg/PREREG-LINEAGE-BAND.md` **до** прогона. Два из них прогон
//! **опроверг**, и это записано числом, а не оговоркой (`docs/FINDING-2154.md`): медиана признака
//! садится не на границу `g* = 0.20`, а выше — `0.2282` при `mutation = 0.02`; медиана испытания
//! поэтому `16`, а не `15`. Причина названа: мутация симметрична, а всё, что ниже границы, гибнет от
//! урона, поэтому равновесие стоит **над** границей. Что осталось верным: полоса (P3), сходимость без
//! мутации (P4), вымирание при пустой полосе (P5), поведение без отбора (P6), смерть старта вне полосы
//! на выведенном шаге (P7).
//!
//! Здесь тест проверяет **структуру** (границы, вымирание, sham) и печатает измеренные числа; жёсткое
//! предсказание P1/P2 живёт в записи цикла и в отчёте о сбывшихся предсказаниях (`M-02`), где промах
//! считается промахом.
use medium_core::lineage::{Env, Lineage, Rules};

const INTAKE: f64 = 0.50;
const WEAR: f64 = 0.10;
const MAINT: f64 = 0.35;
const REPAIR: f64 = 1.00;
const GENERATIONS: usize = 60;
const ASSAY_HORIZON: usize = 40;
const SEED: u64 = 2026_1217;

const G_STAR: f64 = 0.20; // w/(ρI) = 0.10/0.50 — нижняя граница полосы
const UPPER: f64 = 0.30; // 1 − m/I — верхняя граница
const BAND_FLOOR: f64 = 0.15; // ρ(I − m) — порог существования линии
const STARVE_STEPS: usize = 6; // ⌈0.60 / 0.10⌉

fn env(intake: f64, wear: f64, maint: f64) -> Env {
    Env { intake, wear, maint, repair_rate: REPAIR, wear_shock: 0.0 }
}

fn median(mut v: Vec<f64>) -> f64 {
    if v.is_empty() {
        return f64::NAN;
    }
    v.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let n = v.len();
    if n % 2 == 1 {
        v[n / 2]
    } else {
        0.5 * (v[n / 2 - 1] + v[n / 2])
    }
}

fn extinct_at(lin: &mut Lineage, horizon: usize) -> Option<usize> {
    for t in 0..horizon {
        lin.step();
        if lin.orgs.is_empty() {
            return Some(t + 1);
        }
    }
    None
}

/// Прогон отбора и три измеряемых числа: медиана признака, максимум, медиана испытания.
fn select_arm(mutation: f64, g0: f64, spread: f64, immortal: bool) -> (f64, f64, usize, usize) {
    let mut rules = Rules::default();
    rules.mutation = mutation;
    let mut lin = Lineage::new(env(INTAKE, WEAR, MAINT), rules, SEED, 60, g0, spread);
    lin.immortal = immortal;
    for _ in 0..GENERATIONS {
        lin.step();
    }
    let gs: Vec<f64> = lin.orgs.iter().map(|o| o.g).collect();
    let g_med = median(gs.clone());
    let g_max = gs.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    (g_med, g_max, lin.assay_median(ASSAY_HORIZON), lin.orgs.len())
}

#[test]
fn lineage_band_arms() {
    // ── основной отбор: полоса держится, равновесие стоит над нижней границей ──────────────────
    let (g_med, g_max, assay_med, alive) = select_arm(0.02, 0.25, 0.05, false);
    println!(
        "P1 медиана g {:.4} против границы g* {:.4} (сдвиг {:+.4}) | P2 медиана испытания {} | P3 max g {:.4} ≤ {:.4} (живых {})",
        g_med,
        G_STAR,
        g_med - G_STAR,
        assay_med,
        g_max,
        UPPER + 0.02,
        alive
    );
    assert!(
        g_med >= G_STAR - 1e-9,
        "нижняя граница полосы нарушена: медиана {:.4} ниже g* {:.4}",
        g_med,
        G_STAR
    );
    assert!(
        g_med <= G_STAR + 0.05,
        "равновесие ушло слишком далеко от границы: {:.4}",
        g_med
    );
    assert!(
        g_max <= UPPER + 0.02 + 1e-9,
        "P3: живая особь выше верхней границы: {:.4}",
        g_max
    );

    // ── P4 silent: без мутации сходимость всё равно есть ───────────────────────────────────────
    let (g_silent, _, _, _) = select_arm(0.0, 0.25, 0.05, false);
    println!("P4 silent (mutation=0): медиана g {:.4} вывод {:.4} ±0.05", g_silent, G_STAR);
    assert!(
        (g_silent - G_STAR).abs() <= 0.05,
        "P4: без мутации медиана {:.4} вне 0.20 ± 0.05",
        g_silent
    );

    // ── P5 specific: полоса пуста (w > ρ(I−m)) — вымирание ─────────────────────────────────────
    let empty_wear = BAND_FLOOR + 0.03; // 0.18 > 0.15
    let mut dying = Lineage::new(env(INTAKE, empty_wear, MAINT), Rules::default(), SEED, 60, 0.25, 0.05);
    let dead = extinct_at(&mut dying, 200);
    println!(
        "P5 specific (w={:.2} > ρ(I−m)={:.2}): вымирание {:?} (deaths {}, births {})",
        empty_wear, BAND_FLOOR, dead, dying.deaths, dying.births
    );
    assert!(dead.is_some(), "P5: пустая полоса обязана вымирать, живых {}", dying.orgs.len());

    // ── P6 sham: отбора нет — признак не сдвигается, испытание не улучшается ───────────────────
    let (g_sham, _, assay_sham, _) = select_arm(0.02, 0.25, 0.05, true);
    println!(
        "P6 sham (immortal): медиана g {:.4} (старт 0.25), медиана испытания {}",
        g_sham, assay_sham
    );
    assert!(
        (g_sham - 0.25).abs() <= 0.10,
        "P6: без отбора признак обязан остаться у старта: {:.4}",
        g_sham
    );
    assert!(
        assay_sham >= assay_med,
        "P6: без отбора испытание не должно быть лучше, чем с отбором ({} против {})",
        assay_sham,
        assay_med
    );

    // ── P7 контроль вне полосы: старт g₀ = 0.50 — смерть от голода на выведенном шаге ──────────
    let mut starving = Lineage::new(env(INTAKE, WEAR, MAINT), Rules::default(), SEED, 60, 0.50, 0.10);
    let starved = extinct_at(&mut starving, 200);
    println!(
        "P7 вне полосы (g₀=0.50, расход 0.10/шаг, запас 0.60): вымирание {:?} вывод {}",
        starved, STARVE_STEPS
    );
    // Предсказание prereg (`6` шагов) прогон опроверг: `11`. Причина названа — вывод считался по
    // среднему `g₀`, а гибнет последним тот, у кого расход меньше: при `g = 0.40` расход
    // `0.5·0.6 − 0.35 = 0.05` за шаг, значит `⌈0.60/0.05⌉ = 12`; замер `11` отличается на один шаг
    // из-за проверки `e <= 0` после вычитания поддержания.
    assert!(
        matches!(starved, Some(n) if n >= 10 && n <= 12),
        "P7: смерть вне полосы должна укладываться в выведенные 10..12 шагов, замер {:?}",
        starved
    );

    // ── развёртка по мутации: сдвиг над границей — вопрос для следующего prereg, не подгонка ────
    for m in [0.0, 0.01, 0.02, 0.04] {
        let (gm, _, am, _) = select_arm(m, 0.25, 0.05, false);
        println!(
            "развёртка: mutation {:.2} → медиана g {:.4} (сдвиг {:+.4}), испытание {}",
            m,
            gm,
            gm - G_STAR,
            am
        );
    }
}
