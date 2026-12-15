//! Две независимые величины против замороженного prereg (цикл 1312).
//!
//! `docs/prereg/PREREG-two-quantities.md` заморожен до прогона и держит четыре предсказания: оптимум
//! доли `beta` внутри и сдвигается с частотой засух (`P1`), доля запаса в оптимуме растёт с отношением
//! опасностей линейно (`P2`), положение оптимума не плато (`P3`), динамика сходится к аналитике (`P4`).
//!
//! **Провал назван, а не обойдён.** В замороженном режиме `P1` дал не точку, а **плато безразличия**:
//! при `dr = 0.2` и `dr = 1` обе опасности можно обнулить одновременно, и целый отрезок долей даёт одну
//! и ту же опасность `floor`. Отсюда `P2` в этом режиме не проверяем: на плато оптимальная доля не
//! определена. Плато измерено и выведено формулой, а закон смеси проверен отдельной пробой в режиме,
//! где плато невозможно по построению (`d = 2I` — целость не упирается в потолок, `w_need = 1`).
use medium_core::exchange::{Form, TwoQuantities};

fn with_drought(dr: f64) -> TwoQuantities {
    TwoQuantities { drought: dr, ..TwoQuantities::default() }
}

/// Ширина плато: все доли, при которых суммарная опасность равна минимуму `floor`.
fn plateau(rules: &TwoQuantities) -> (f64, f64) {
    let floor = rules.floor;
    let mut lo = f64::NAN;
    let mut hi = f64::NAN;
    let mut b = 0.0_f64;
    while b <= 1.0 + 1e-12 {
        if (rules.mean_hazard(b) - floor).abs() < 1e-12 {
            if lo.is_nan() {
                lo = b;
            }
            hi = b;
        }
        b += 0.001;
    }
    (lo, hi)
}

/// Пирсон по двум рядам: `(r, наклон)`.
fn pearson(pts: &[(f64, f64)]) -> (f64, f64) {
    let n = pts.len() as f64;
    let mx = pts.iter().map(|p| p.0).sum::<f64>() / n;
    let my = pts.iter().map(|p| p.1).sum::<f64>() / n;
    let cov: f64 = pts.iter().map(|p| (p.0 - mx) * (p.1 - my)).sum();
    let sx: f64 = pts.iter().map(|p| (p.0 - mx).powi(2)).sum::<f64>().sqrt();
    let sy: f64 = pts.iter().map(|p| (p.1 - my).powi(2)).sum::<f64>().sqrt();
    (cov / (sx * sy), cov / (sx * sx))
}

#[test]
fn prereg_two_quantities_law_of_mixture() {
    // P1: в замороженном режиме оптимум — плато, а не точка. Провал предсказания записан как факт.
    let mut plateaus = Vec::new();
    for dr in [0.2_f64, 1.0, 5.0] {
        let rules = with_drought(dr);
        let (b, mu) = rules.best_beta(0.001);
        let (lo, hi) = plateau(&rules);
        println!("PREREG1312 P1 dr {dr}: beta* {b:.3}, mu* {mu:.6}, плато [{lo:.3}, {hi:.3}]");
        plateaus.push((dr, lo, hi));
    }
    // Выведенное условие плато: q = 1 требует beta >= d/I; голода нет при beta <= 1 - w_need·dr/I.
    let base = TwoQuantities::default();
    for (dr, lo, hi) in &plateaus {
        // q* = beta·I/d = 1 при beta = d/I.
        let b_lo = base.decay / base.income;
        let b_hi = 1.0 - base.w_need * dr / base.income;
        if b_hi >= b_lo {
            println!("PREREG1312 P1 dr {dr}: формула плато [{b_lo:.3}, {b_hi:.3}]");
            assert!((lo - b_lo).abs() < 0.002 && (hi - b_hi).abs() < 0.002,
                    "плато dr {dr}: измерено [{lo:.3}, {hi:.3}], выведено [{b_lo:.3}, {b_hi:.3}]");
        } else {
            println!("PREREG1312 P1 dr {dr}: плато невозможно (формула пуста), измерено [{lo:.3}, {hi:.3}]");
            assert!(lo.is_nan(), "dr {dr}: плато не должно существовать, а измерено [{lo:.3}, {hi:.3}]");
        }
    }

    // P2: на плато доля запаса не определена — предсказание не проверяемо в этом режиме.
    println!("PREREG1312 P2: в замороженном режиме не проверяем — плато оставляет beta* неопределённой");

    // P3: сетка не двигает место оптимума (в режиме без плато это проверяемо).
    let wide = TwoQuantities { decay: 2.0, w_need: 1.0, ..with_drought(5.0) };
    let coarse = wide.best_beta(0.01).0;
    let fine = wide.best_beta(0.001).0;
    println!("PREREG1312 P3 dr 5, d 2I: сетка 0.01 {coarse:.3}, 0.001 {fine:.3}");
    assert!((coarse - fine).abs() < 0.01, "P3: плато при dr 5: {coarse:.3} против {fine:.3}");

    // Проба после провала: в режиме без плато (d = 2I, w_need = 1) где вообще есть внутренний
    // оптимум. Предсказание записано до замера: оптимум внутри лишь на части диапазона, а доля
    // запаса при этом растёт с dr/d.
    let mut pts = Vec::new();
    let mut interior = Vec::new();
    let mut edges = Vec::new();
    let mut prev = f64::INFINITY;
    for dr in [0.1_f64, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0] {
        let rules = TwoQuantities { decay: 2.0, w_need: 1.0, ..with_drought(dr) };
        let (b, mu) = rules.best_beta(0.001);
        let x = dr / rules.decay;
        let y = rules.reserve_share(b);
        let is_interior = b > 0.0 && b < 1.0;
        println!("PREREG1312 проба dr/d {x:.3}: beta* {b:.3}, mu* {mu:.6}, доля запаса {y:.6}, внутри {is_interior}");
        if is_interior {
            assert!(b <= prev + 1e-9, "проба dr {dr}: внутри полосы beta* обязан не расти ({b:.3} после {prev:.3})");
            prev = b;
            interior.push(x);
            pts.push((x, y));
        } else {
            edges.push((x, b));
        }
    }
    println!("PREREG1312 проба: внутренний оптимум только при dr/d {:?}", interior);
    println!("PREREG1312 проба: на краю {:?} — оптимум перескакивает с одного края на другой", edges);
    assert!(!interior.is_empty(), "проба: внутреннего оптимума нет нигде");
    assert!(interior.len() < 7, "проба: оптимум обязан выходить на край при сильной засухе");
    let (r, slope) = pearson(&pts);
    println!("PREREG1312 проба: r {r:.6}, наклон {slope:.6} на {} точках", pts.len());
    assert!(slope > 0.0, "проба: доля запаса обязана расти с dr/d, наклон {slope:.6}");

    // P4: динамика сходится к аналитике из двух разных стартов.
    let rules = with_drought(1.0);
    let (q_star, w_star) = rules.stationary(0.5);
    for (q0, w0) in [(0.0_f64, 0.0_f64), (1.0, 5.0)] {
        let mut f = Form::new(q0, w0);
        for _ in 0..4000 {
            f.step(0.5, &rules);
        }
        println!("PREREG1312 P4 старт ({q0},{w0}): q {:.9} против {q_star:.9}, w {:.9} против {w_star:.9}",
                 f.q, f.w);
        assert!((f.q - q_star).abs() < 1e-6 && (f.w - w_star).abs() < 1e-6,
                "P4: динамика не сошлась к аналитике: q {:.9} против {q_star:.9}, w {:.9} против {w_star:.9}",
                f.q, f.w);
    }
    let sim = Form::new(q_star, w_star).cumulative_hazard(0.5, &rules, 2000);
    let analytic = rules.mean_hazard(0.5) * 2000.0;
    println!("PREREG1312 P4 сумма опасностей за 2000 шагов: {sim:.9} против {analytic:.9}");
    assert!((sim - analytic).abs() < 1e-6 * analytic.max(1.0), "P4: сумма опасностей расходится");
}
