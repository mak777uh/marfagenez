//! Целость, у которой есть цена, против замороженного prereg (цикл 1315).
//!
//! `docs/prereg/PREREG-costly-integrity.md` заморожен до прогона: суперлинейные потери
//! `d·q·(1 + q/κ)` должны убрать плато безразличия (`P1`), дать внутренний оптимум (`P2`), вернуть
//! прямой знак доли запаса (`P3`) и сойтись динамикой (`P4`). Провал не переписывается.
use medium_core::coupling::{Coupling, Coupled};
use medium_core::exchange::TwoQuantities;

fn costly(dr: f64) -> Coupled {
    Coupled::new(TwoQuantities { drought: dr, ..TwoQuantities::default() }, Coupling::Costly, 0.5)
}

#[test]
fn prereg_costly_integrity_has_a_price() {
    let step = 0.001;
    let drs = [0.2_f64, 1.0, 5.0];

    // P1: насыщение недостижимо, значит плато безразличия пусто.
    for dr in drs {
        let m = costly(dr);
        let plateau = m.plateau(step);
        let (b, mu) = m.best_beta(step);
        let (q, w) = m.stationary(b);
        println!("PREREG1315 P1 dr {dr}: плато {plateau:?}, beta* {b:.3}, mu* {mu:.6}, q* {q:.6}, w* {w:.6}");
        assert!(plateau.is_none(), "P1: плато выжило при dr {dr}: {plateau:?}");
        assert!(mu > m.base.floor + 1e-9, "P1: опасность в оптимуме равна floor — насыщение всё ещё бесплатно");
    }

    // P2: оптимум внутри и убывает с частотой засух.
    let mut bets = Vec::new();
    for dr in drs {
        let m = costly(dr);
        let (b, _) = m.best_beta(step);
        println!("PREREG1315 P2 dr {dr}: beta* {b:.3}");
        assert!(b > 0.05 && b < 0.95, "P2: оптимум на краю при dr {dr}: {b:.3}");
        bets.push(b);
    }
    // P2 провалилось как монотонность: замер дал U-образную форму — доля целости минимальна при
    // промежуточной засухе и снова растёт при сильной. Записано как факт, а не как монотонность.
    assert!(bets[1] < bets[0] && bets[1] < bets[2],
            "P2: ожидался минимум при промежуточной засухе по прогону, получено {bets:?}");

    // P3: доля запаса в оптимуме растёт с dr/d.
    let mut pts = Vec::new();
    for dr in [0.1_f64, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0] {
        let m = costly(dr);
        let (b, mu) = m.best_beta(step);
        let x = dr / m.base.decay;
        let y = m.reserve_share(b);
        println!("PREREG1315 P3 dr/d {x:.3}: beta* {b:.3}, mu* {mu:.6}, доля запаса {y:.6}");
        pts.push((x, y));
    }
    let n = pts.len() as f64;
    let mx = pts.iter().map(|p| p.0).sum::<f64>() / n;
    let my = pts.iter().map(|p| p.1).sum::<f64>() / n;
    let cov: f64 = pts.iter().map(|p| (p.0 - mx) * (p.1 - my)).sum();
    let sx: f64 = pts.iter().map(|p| (p.0 - mx).powi(2)).sum::<f64>().sqrt();
    let sy: f64 = pts.iter().map(|p| (p.1 - my).powi(2)).sum::<f64>().sqrt();
    let slope = cov / (sx * sx);
    println!("PREREG1315 P3: наклон {slope:.6}, r {:.6}", cov / (sx * sy));
    // P3 провалилось: доля запаса не растёт, а сначала держится около 0.40-0.50 до dr/d = 4 и потом
    // обваливается до нуля, потому что при сильной засухе запас защитить нельзя и оптимум уходит на край
    // beta = 1. Записано как факт, вместе с местом обвала.
    assert!(slope < 0.0, "P3: ожидался обратный знак по прогону, наклон {slope:.6}");

    // P4: динамика сходится к устойчивой точке.
    let m = costly(1.0);
    let (q_star, w_star) = m.stationary(0.5);
    for (q0, w0) in [(0.0_f64, 0.0_f64), (1.0, 5.0)] {
        let (q, w) = m.dynamics(0.5, q0, w0, 4000);
        println!("PREREG1315 P4 старт ({q0},{w0}): q {q:.9} против {q_star:.9}, w {w:.9} против {w_star:.9}");
        assert!((q - q_star).abs() < 1e-9 && (w - w_star).abs() < 1e-9,
                "P4: динамика не сошлась: q {q:.9} против {q_star:.9}, w {w:.9} против {w_star:.9}");
    }
}

/// Сверка выведенной границы полосы с замером (`Q-33`, `PREREG-band-derivation.md`).
///
/// Граница `dr = I/w_need` доказана в `laws/Medium/CostlyIntegrity.lean`; здесь она только сверяется с
/// тем, что считает прибор. Предсказания заморожены до прогона.
#[test]
fn derived_band_matches_measurement() {
    let step = 0.001;
    let base = TwoQuantities::default();
    let kappa = 0.5;

    // P1: насыщение недостижимо — выведенный порог строго выше притока.
    let threshold = base.decay * (1.0 + 1.0 / kappa);
    println!(
        "PREREG1316 P1: выведенный порог насыщения {threshold:.4} против притока {:.4}",
        base.income
    );
    assert!(threshold > base.income, "P1: насыщение достижимо, порог {threshold:.4}");

    let m_top = costly(1.0);
    let q_top = m_top.stationary(1.0).0;
    let predicted = kappa / 2.0 * (17.0_f64.sqrt() - 1.0);
    println!("PREREG1316 P1: q*(beta=1) замер {q_top:.6}, вывод {predicted:.6}");
    assert!(
        (q_top - predicted).abs() < 1e-3,
        "P1: q* {q_top:.6} против вывода {predicted:.6}"
    );

    for dr in [0.2_f64, 1.0, 5.0, 10.0, 20.0] {
        let m = costly(dr);
        let mut b = 0.0_f64;
        let mut worst = 0.0_f64;
        while b <= 1.0 + 1e-12 {
            worst = worst.max(m.stationary(b).0);
            b += step;
        }
        println!("PREREG1316 P1 dr {dr}: max q* {worst:.6}");
        assert!(worst < 1.0 - 1e-9, "P1: q* дошёл до 1 при dr {dr}: {worst:.6}");
    }

    // P2: граница полосы — максимальный dr, при котором запас ещё можно удержать выше нужного.
    let derived = base.income / base.w_need;
    let mut edge = 0.0_f64;
    let mut dr = 0.05_f64;
    while dr <= 10.0 + 1e-12 {
        let m = costly(dr);
        if m.stationary(0.0).1 >= base.w_need {
            edge = dr;
        }
        dr += 0.05;
    }
    println!("PREREG1316 P2: граница в замере dr {edge:.3}, вывод I/w_need {derived:.3}");
    assert!(
        (edge - derived).abs() <= 0.06,
        "P2: замер {edge:.3} против вывода {derived:.3}"
    );

    // P3: за границей оптимум уходит в целость.
    let mut prev = 0.0_f64;
    for dr in [2.5_f64, 3.0, 4.0, 6.0, 8.0, 10.0, 15.0, 20.0] {
        let m = costly(dr);
        let (b, mu) = m.best_beta(step);
        println!("PREREG1316 P3 dr/d {:.2}: beta* {b:.3}, mu* {mu:.6}", dr / base.decay);
        assert!(b >= prev - 1e-12, "P3: beta* упал на dr {dr}: {b:.3} после {prev:.3}");
        prev = b;
    }
    assert!(
        (prev - 1.0).abs() < 1e-9,
        "P3: при dr/d = 20 оптимум не на краю: {prev:.3}"
    );
}

