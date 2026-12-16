//! `CCN-005` (`Q-44`): эволюция как рост — сдвигается ли приспособленность от поколения к поколению.
//!
//! Вывод, на котором стоят плечи (`docs/plans/PREREG-CCN-005.md` §2): при `I` (приток), `w` (износ),
//! `m` (поддержание) и `ρ` (эффективность починки) живая полоса по наследуемому признаку `g` (доля притока
//! в починку) задаётся двумя неравенствами — `g ≥ w/(ρI)` (иначе распад) и `g ≤ 1 − m/I` (иначе голод).
//! Внутри полосы рост тем медленнее, чем больше `g`, поэтому отбор тянет `g` к нижнему краю, а
//! стохастический износ требует запаса над краем: оптимум внутренний, но **неподвижный**, пока среда
//! неподвижна. Отсюда два предсказания, которые и различают «улучшение» и «эволюцию»:
//! в неподвижной среде улучшение **насыщается**, а в движущейся — либо следит за краем, либо вымирает,
//! если край уходит быстрее, чем популяция успевает.
//!
//! Испытание (`Lineage::assay_steps`) — вне динамики: одинаковый жёсткий режим для всех, обратно в мир не
//! возвращается, поэтому это не экзогенная функция приспособленности (`GOAL.md` §3.2).
use medium_core::lineage::{Env, Lineage, Rules};

const GEN_STEPS: usize = 20;
const ASSAY: usize = 400;

fn base_env() -> Env {
    Env { intake: 0.50, wear: 0.100, maint: 0.350, repair_rate: 1.0, wear_shock: 0.020 }
}

fn base_rules() -> Rules {
    Rules { birth_threshold: 1.20, birth_cost: 0.40, max_population: 2000, mutation: 0.020 }
}

fn run_gens(l: &mut Lineage, gens: usize) {
    for _ in 0..gens {
        for _ in 0..GEN_STEPS {
            l.step();
        }
    }
}

#[test]
fn evolution_arms() {
    // ---- A: неподвижная среда — улучшение есть, но насыщается
    let mut a = Lineage::new(base_env(), base_rules(), 7, 200, 0.15, 0.150);
    let assay_start = a.assay_median(ASSAY);
    let g_start = a.mean_g();
    run_gens(&mut a, 20);
    let assay_20 = a.assay_median(ASSAY);
    let g_20 = a.mean_g();
    run_gens(&mut a, 20);
    let assay_40 = a.assay_median(ASSAY);
    let g_40 = a.mean_g();
    run_gens(&mut a, 20);
    let assay_60 = a.assay_median(ASSAY);
    let g_60 = a.mean_g();
    println!(
        "CCN1321 A (неподвижная среда): assay {assay_start} → {assay_20} → {assay_40} → {assay_60}; \
ḡ {g_start:.4} → {g_20:.4} → {g_40:.4} → {g_60:.4}; N {}, смертей {}, рождений {}",
        a.population(),
        a.deaths,
        a.births
    );
    // P1: отбор поднял приспособленность (иначе эволюции нет вовсе)
    assert!(assay_60 > assay_start, "P1: приспособленность не выросла за 60 поколений");
    // P2: улучшение насыщается — второй отрезок даёт не больше первого
    let gain1 = assay_40 as i64 - assay_20 as i64;
    let gain2 = assay_60 as i64 - assay_40 as i64;
    println!("CCN1321 A: прирост на отрезках 20→40 и 40→60: {gain1} и {gain2}");
    assert!(gain2 <= gain1, "P2: прирост не насыщается — среда неподвижна, это надо объяснить");

    // ---- B: отбор есть, мутации нет — улучшение всё равно есть (одноразовый отбор из запаса вариации)
    let mut b = Lineage::new(base_env(), Rules { mutation: 0.0, ..base_rules() }, 7, 200, 0.15, 0.150);
    let b_start = b.assay_median(ASSAY);
    let gb_start = b.mean_g();
    run_gens(&mut b, 60);
    println!(
        "CCN1321 B (mutation = 0): assay {b_start} → {}, ḡ {gb_start:.4} → {:.4}, sd {:.4}",
        b.assay_median(ASSAY),
        b.mean_g(),
        b.sd_g()
    );
    assert!(
        b.assay_median(ASSAY) >= b_start,
        "B: без мутации отбор обязан хотя бы не ухудшать приспособленность"
    );

    // ---- C: мутации столько же, отбора нет (никто не умирает) — роста быть не должно
    let mut c = Lineage::new(base_env(), base_rules(), 7, 200, 0.15, 0.150);
    c.immortal = true;
    let c_start = c.assay_median(ASSAY);
    let gc_start = c.mean_g();
    run_gens(&mut c, 60);
    let c_end = c.assay_median(ASSAY);
    println!(
        "CCN1321 C (дрейф без отбора): assay {c_start} → {c_end}, ḡ {gc_start:.4} → {:.4}, sd {:.4}",
        c.mean_g(),
        c.sd_g()
    );
    assert!(
        c_end <= a.assay_median(ASSAY),
        "C: дрейф без отбора не должен обгонять отбор (конец C {c_end} против A {})",
        a.assay_median(ASSAY)
    );

    // ---- D: медленно движущаяся среда — популяция должна следить за краем
    let mut d = Lineage::new(base_env(), base_rules(), 7, 200, 0.15, 0.150);
    let d_start = d.assay_median(ASSAY);
    let wear0 = d.env.wear;
    let mut track = Vec::new();
    for _ in 0..60 {
        run_gens(&mut d, 1);
        // Сдвиг на 0.00073 за поколение: полоса остаётся непустой (верхний предел w = I(1 − m/I) = 0.15).
        d.env.wear += 0.00073;
        track.push((d.env.wear, d.mean_g(), d.population()));
    }
    let (w_end, g_end, n_end) = *track.last().unwrap();
    println!(
        "CCN1321 D (медленный сдвиг среды): assay {d_start} → {}; w {wear0:.3} → {w_end:.3}; ḡ → {g_end:.4}; N {n_end}; \
край полосы поднялся до {:.3}",
        d.assay_median(ASSAY),
        w_end / d.env.intake
    );
    assert!(n_end > 0, "D: популяция не должна вымирать при медленном сдвиге");
    assert!(
        g_end > g_60,
        "D: признак обязан идти за краем (ḡ {g_end:.4} против {g_60:.4} в неподвижной среде)"
    );

    // ---- E: быстрый сдвиг — край уходит быстрее, чем популяция успевает: предсказано вымирание
    let mut e = Lineage::new(base_env(), base_rules(), 7, 200, 0.15, 0.150);
    let mut extinct_at = None;
    for gen in 0..60 {
        run_gens(&mut e, 1);
        e.env.wear += 0.005;
        if e.population() == 0 && extinct_at.is_none() {
            extinct_at = Some(gen + 1);
        }
    }
    println!(
        "CCN1321 E (быстрый сдвиг среды): вымирание на поколении {extinct_at:?}, N {}, ḡ {:.4}",
        e.population(),
        e.mean_g()
    );
    assert!(
        extinct_at.is_some(),
        "E: при сдвиге края быстрее слежения популяция обязана вымереть, а она жива (N {})",
        e.population()
    );
}
