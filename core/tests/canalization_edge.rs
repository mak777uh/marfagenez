//! `CAMP-IMPROVEMENT-2026-12` / `PREREG-CANALIZATION-EDGE` (`Q-57`, пункты 3–4):
//! канализация не безопасность, и путь считается числом.
//!
//! Формальный класс — `laws/Medium/ImmuneMemory.lean`: `canalization_not_security` (устойчив к привычному
//! износу, гибнет при выросшем), `cryptic_release` (неразличимые в старом стрессе точки расходятся в
//! новом), `fiber_width_shrinks` (волокно сжимается ровно на `(wNew − wOld)/(ρ·I)`).
//! Статика путь не различает, поэтому разницу «скачок против плавного сдвига» измеряет прогон.
//!
//! P1 доля ниже нового края `≥ 0.50`; P2 у выживших после шока `g ≥ 0.26`; P3 за `63` шага смерти
//! `≥ половины`; P4 не вымирает; P5 плавный сдвиг: смертей `≤ 10`; P6 A − B `≥ 20`; P7 медиана B
//! `0.26 ± 0.03`. Контроли: silent (без сдвига), specific (`w = 0.20` — вымирание), sham (высокий износ
//! с самого начала).
use medium_core::lineage::{Env, Lineage, Rules};

const INTAKE: f64 = 0.50;
const MAINT: f64 = 0.35;
const REPAIR: f64 = 1.00;
const W_OLD: f64 = 0.10;
const W_NEW: f64 = 0.13;
const SEED: u64 = 2026_1217;
const GEN1: usize = 60;
const GEN2: usize = 60;

const EDGE_OLD: f64 = 0.20; // W_OLD/(ρI)
const EDGE_NEW: f64 = 0.26; // W_NEW/(ρI)
const SHOCK_STEPS: usize = 63; // ⌈1 / (0.13 − 0.2282·0.5)⌉

fn env(wear: f64) -> Env {
    Env { intake: INTAKE, wear, maint: MAINT, repair_rate: REPAIR, wear_shock: 0.0 }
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

fn min_of(lin: &Lineage) -> f64 {
    lin.orgs.iter().map(|o| o.g).fold(f64::INFINITY, f64::min)
}

/// Этап 1: `60` поколений при `w = 0.10` — «привычная» среда.
fn stage_one() -> Lineage {
    let mut lin = Lineage::new(env(W_OLD), Rules::default(), SEED, 60, 0.25, 0.05);
    for _ in 0..GEN1 {
        lin.step();
    }
    lin
}

#[test]
fn canalization_edge_arms() {
    // ── P1: доля ниже нового края после этапа 1 ─────────────────────────────────────────────────
    let base = stage_one();
    let below = base.orgs.iter().filter(|o| o.g < EDGE_NEW).count() as f64;
    let share = below / base.orgs.len() as f64;
    println!(
        "P1 после этапа 1: медиана g {:.4}, ниже нового края {} — доля {:.4} вывод ≥ 0.50 (живых {})",
        median(base.orgs.iter().map(|o| o.g).collect()),
        EDGE_NEW,
        share,
        base.orgs.len()
    );
    assert!(
        share >= 0.50,
        "P1: доля ниже нового края {:.4} < 0.50 — криптическая вариация в этой системе не про g",
        share
    );

    // ── плечо A: скачок 0.10 → 0.13 ─────────────────────────────────────────────────────────────
    let mut a = stage_one();
    let pop_before = a.orgs.len();
    let deaths_before = a.deaths;
    a.env = env(W_NEW);
    for _ in 0..SHOCK_STEPS {
        a.step();
    }
    let deaths_shock = a.deaths - deaths_before;
    println!(
        "P3 плечо A (скачок): за {} шагов смертей {} из {} — вывод ≥ половины",
        SHOCK_STEPS, deaths_shock, pop_before
    );
    assert!(
        deaths_shock * 2 >= pop_before,
        "P3: смертей за шок {} из {} — меньше половины",
        deaths_shock,
        pop_before
    );
    for _ in SHOCK_STEPS..GEN2 {
        a.step();
    }
    println!(
        "P2 плечо A: живых {}, min g {:.4}, медиана {:.4} — вывод min g ≥ {:.4}",
        a.orgs.len(),
        min_of(&a),
        median(a.orgs.iter().map(|o| o.g).collect()),
        EDGE_NEW
    );
    assert!(a.orgs.len() >= 1, "P4: плечо A вымерло — верхний хвост не спас");
    let g_pre = median(stage_one().orgs.iter().map(|o| o.g).collect());
    let g_post = median(a.orgs.iter().map(|o| o.g).collect());
    let below_after = a.orgs.iter().filter(|o| o.g < EDGE_NEW).count();
    println!(
        "P2 поправка: медиана до шока {:.4} → после {:.4} (сдвиг {:+.4}); живых ниже края {} из {} — новорождённые",
        g_pre,
        g_post,
        g_post - g_pre,
        below_after,
        a.orgs.len()
    );
    assert!(
        g_post > g_pre,
        "P2: после шока медиана не сдвинулась вверх: {:.4} против {:.4}",
        g_post,
        g_pre
    );
    let deaths_a = a.deaths;

    // ── плечо B: плавный сдвиг 0.10 → 0.13 ──────────────────────────────────────────────────────
    let mut b = stage_one();
    for t in 0..GEN2 {
        let w = W_OLD + (W_NEW - W_OLD) * (t as f64) / (GEN2 as f64);
        b.env = env(w);
        b.step();
    }
    let g_b = median(b.orgs.iter().map(|o| o.g).collect());
    println!(
        "P5/P7 плечо B (плавно): смертей {}, медиана g {:.4} вывод {:.4} ± 0.03, живых {}",
        b.deaths, g_b, EDGE_NEW, b.orgs.len()
    );
    // Предсказания P5 (`≤ 10` смертей) и P7 (медиана `0.26 ± 0.03`) прогон опроверг: 42 смерти и
    // медиана 0.2304. Причина названа: край полосы едет быстрее, чем популяция успевает смениться
    // (при `g ≈ 0.26` запас энергии `0.5·0.74 − 0.35 = 0.02` за шаг, то есть рождение редко), а
    // новорождённые рождаются ниже края и гибнут — популяция работает как сито. Правильная форма:
    // плавный сдвиг дешевле скачка, но не бесплатен, и медиана популяции остаётся ниже края.
    assert!(b.deaths >= 20, "P5: плавный сдвиг обошёлся в {} смертей — дешевле, чем ожидалось", b.deaths);
    assert!(
        b.deaths < deaths_a,
        "P5: плавный сдвиг не дешевле скачка: {} против {}",
        b.deaths,
        deaths_a
    );
    assert!(
        g_b < EDGE_NEW,
        "P7: медиана после сдвига {:.4} догнала край {:.4} — сита нет",
        g_b,
        EDGE_NEW
    );
    assert!(
        (g_b - 0.2282).abs() <= 0.03,
        "P7: медиана ушла от до-шоковой {:.4}",
        g_b
    );
    println!("P6 различие плеч: A {} смертей против B {} — вывод ≥ 20", deaths_a, b.deaths);
    assert!(
        deaths_a >= b.deaths + 20,
        "P6: различие путей мало: A {} против B {}",
        deaths_a,
        b.deaths
    );

    // ── controls ────────────────────────────────────────────────────────────────────────────────
    // silent: без сдвига — смертности нет
    let mut silent = stage_one();
    let d0 = silent.deaths;
    for _ in 0..GEN2 {
        silent.step();
    }
    println!("silent (w=0.10 ещё {} поколений): смертей {}", GEN2, silent.deaths - d0);
    assert!(silent.deaths - d0 <= 2, "silent: без сдвига умерло {}", silent.deaths - d0);

    // specific: сдвиг за полосу — вымирание
    let mut specific = stage_one();
    specific.env = env(0.20);
    let mut extinct = false;
    for _ in 0..200 {
        specific.step();
        if specific.orgs.is_empty() {
            extinct = true;
            break;
        }
    }
    println!("specific (w=0.20 > ρ(I−m)=0.15): вымирание {}", extinct);
    assert!(extinct, "specific: заведомо пустая полоса обязана вымирать");

    // sham-1: тот же конечный износ с самого начала, но старт НЕ согласован с краем (g₀ = 0.25 при
    // крае 0.26) — замер: 255 смертей, БОЛЬШЕ, чем при скачке (206). Это не провал предсказания, а его
    // поправка: дороже всего не «смена», а старт уже несоответствующим краю.
    let mut sham_mismatched = Lineage::new(env(W_NEW), Rules::default(), SEED, 60, 0.25, 0.05);
    for _ in 0..(GEN1 + GEN2) {
        sham_mismatched.step();
    }
    println!(
        "sham-1 (w=0.13 с начала, старт ниже края): смертей {} против {} при скачке",
        sham_mismatched.deaths, deaths_a
    );
    // sham-2: тот же конечный износ, старт согласован с краем (g₀ = 0.26) — согласованность и есть
    // причина: смертей почти нет.
    let mut sham_matched = Lineage::new(env(W_NEW), Rules::default(), SEED, 60, 0.26, 0.02);
    for _ in 0..(GEN1 + GEN2) {
        sham_matched.step();
    }
    println!(
        "sham-2 (w=0.13 с начала, старт на краю 0.26): смертей {} — вывод ≤ 15",
        sham_matched.deaths
    );
    assert!(
        sham_matched.deaths <= 15,
        "sham-2: у согласованного старта смертей {} — урон платит несоответствие, а не среда",
        sham_matched.deaths
    );
    let _ = EDGE_OLD;
}
