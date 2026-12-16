//! Калибровка `CCN-005`, второй проход (цикл 1321): где есть и смерть, и рождение.
//!
//! Первый проход дал ноль смертей: среда была слишком щедрой (`I 0.30, m 0.05`), популяция упиралась в
//! потолок `400` и рождений не было вовсе — то есть отбирать было нечего. Вывод, который нужен калибровке:
//! живая полоса по признаку `g` задаётся двумя неравенствами:
//! `g ≥ w/(ρ·I)` (иначе распад) и `g ≤ 1 − m/I` (иначе голод), и в этой полосе рост тем медленнее, чем
//! больше `g`. Значит отбор тянет `g` к нижнему краю, а стохастический износ требует запаса над краем —
//! оттуда внутренний оптимум, а не угол.
use medium_core::lineage::{Env, Lineage, Rules};

const GEN: usize = 20;
const ASSAY_HORIZON: usize = 400;

#[test]
fn calibration_lineage2() {
    println!("CALIB5b: калибровка, клеймов не даёт");
    for &(intake, wear, maint) in &[
        (0.50_f64, 0.100_f64, 0.350_f64),
        (0.50, 0.100, 0.300),
        (0.60, 0.120, 0.400),
    ] {
        let env = Env { intake, wear, maint, repair_rate: 1.0, wear_shock: 0.020 };
        let rules = Rules { mutation: 0.020, max_population: 2000, ..Rules::default() };
        let mut l = Lineage::new(env, rules, 7, 200, 0.15, 0.150);
        let mut rows = Vec::new();
        for block in 0..4 {
            for _ in 0..10 {
                for _ in 0..GEN {
                    l.step();
                }
            }
            rows.push((
                (block + 1) * 10,
                l.assay_median(ASSAY_HORIZON),
                l.mean_g(),
                l.sd_g(),
                l.population(),
                l.deaths,
                l.births,
            ));
        }
        let band_lo = wear / intake;
        let band_hi = 1.0 - maint / intake;
        println!(
            "CALIB5b I={intake:.2} w={wear:.3} m={maint:.3}: полоса g ∈ [{band_lo:.3}, {band_hi:.3}]"
        );
        for (g, assay, mg, sd, pop, deaths, births) in rows {
            println!(
                "   поколение {g:3}: assay {assay:3}, ḡ {mg:.4}, sd {sd:.4}, N {pop:4}, смертей {deaths:5}, рождений {births:5}"
            );
        }
    }
    // контроль 1: мутации нет
    let env = Env { intake: 0.50, wear: 0.100, maint: 0.350, repair_rate: 1.0, wear_shock: 0.020 };
    let rules = Rules { mutation: 0.0, max_population: 2000, ..Rules::default() };
    let mut l = Lineage::new(env, rules, 7, 200, 0.15, 0.150);
    let a0 = l.assay_median(ASSAY_HORIZON);
    for _ in 0..40 {
        for _ in 0..GEN {
            l.step();
        }
    }
    println!(
        "CALIB5b контроль mutation=0: assay {a0} → {}, ḡ {:.4}, sd {:.4}, N {}, смертей {}",
        l.assay_median(ASSAY_HORIZON),
        l.mean_g(),
        l.sd_g(),
        l.population(),
        l.deaths
    );
    // контроль 2: отбора нет (никто не умирает)
    let rules = Rules { mutation: 0.020, max_population: 2000, ..Rules::default() };
    let mut l = Lineage::new(env, rules, 7, 200, 0.15, 0.150);
    l.immortal = true;
    let a0 = l.assay_median(ASSAY_HORIZON);
    for _ in 0..40 {
        for _ in 0..GEN {
            l.step();
        }
    }
    println!(
        "CALIB5b контроль дрейфа: assay {a0} → {}, ḡ {:.4}, sd {:.4}, N {}",
        l.assay_median(ASSAY_HORIZON),
        l.mean_g(),
        l.sd_g(),
        l.population()
    );
}
