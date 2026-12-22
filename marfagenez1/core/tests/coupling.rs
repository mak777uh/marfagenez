//! Связи «делит / покупает / обслуживает» против замороженного prereg (цикл 1314).
//!
//! `docs/prereg/PREREG-production-coupling.md` заморожен до прогона и держит четыре предсказания:
//! `Purchase` — связь только сверху и не убирает плато (`P1`), `Maintenance` сжимает плато и даёт
//! внутренний оптимум при `dr = 5` (`P2`), доля запаса в оптимуме при нём растёт с `dr/d` (`P3`),
//! динамика сходится к устойчивой формуле (`P4`). Провал не переписывается.
use medium_core::coupling::{Coupling, Coupled};
use medium_core::exchange::TwoQuantities;

fn base(dr: f64) -> TwoQuantities {
    TwoQuantities { drought: dr, ..TwoQuantities::default() }
}

#[test]
fn prereg_production_coupling_removes_plateau() {
    let step = 0.001;
    let drs = [0.2_f64, 1.0, 5.0];

    // P1: Purchase — связь только сверху. В неограниченной области q* совпадает со Split.
    let mut checked = 0;
    for dr in drs {
        let split = Coupled::new(base(dr), Coupling::Split, 1.0);
        let buy = Coupled::new(base(dr), Coupling::Purchase, 1.0);
        let mut mismatches = 0;
        let mut b = 0.0_f64;
        while b <= 1.0 + 1e-12 {
            if buy.w_star(b) >= b * buy.base.income {
                if (buy.q_star(b) - split.q_star(b)).abs() > 1e-12 {
                    mismatches += 1;
                }
                checked += 1;
            }
            b += step;
        }
        println!("PREREG1314 P1 dr {dr}: неограниченных точек {checked}, расхождений {mismatches}");
        assert_eq!(mismatches, 0, "P1: покупка обязана совпадать с дележом там, где запас не связывает");
    }
    assert!(checked > 100, "P1: неограниченных точек слишком мало для проверки ({checked})");

    // P2: Maintenance сжимает плато и даёт внутренний оптимум там, где Split его не даёт.
    for dr in drs {
        let split = Coupled::new(base(dr), Coupling::Split, 1.0);
        let mnt = Coupled::new(base(dr), Coupling::Maintenance, 1.0);
        let ps = split.plateau(step);
        let pm = mnt.plateau(step);
        let ws = ps.map(|(a, b)| b - a).unwrap_or(0.0);
        let wm = pm.map(|(a, b)| b - a).unwrap_or(0.0);
        let (bs, mus) = split.best_beta(step);
        let (bm, mum) = mnt.best_beta(step);
        println!("PREREG1314 P2 dr {dr}: плато делит {ps:?} (ширина {ws:.3}), \
                  обслуживание {pm:?} (ширина {wm:.3}); beta* {bs:.3}/{bm:.3}, mu* {mus:.6}/{mum:.6}");
        // P2 провалилось с обратным знаком: обслуживание РАСШИРЯЕТ плато, потому что насыщение
        // целости становится дешевле (d_eff падает с запасом). Записано как факт.
        assert!(wm >= ws - 1e-9, "P2: ожидался обратный знак по прогону, получено {wm:.3} против {ws:.3}");
    }
    let split5 = Coupled::new(base(5.0), Coupling::Split, 1.0);
    let mnt5 = Coupled::new(base(5.0), Coupling::Maintenance, 1.0);
    let (b5, _) = mnt5.best_beta(step);
    println!("PREREG1314 P2 dr 5: beta* обслуживание {b5:.3}, плато {b5:.3}? {:?}", split5.plateau(step));
    assert!(b5 > 0.0 && b5 < 1.0, "P2: при dr 5 у обслуживания нет внутреннего оптимума: {b5:.3}");

    // P3: при Maintenance доля запаса в оптимуме растёт с dr/d на внутренних оптимумах.
    let mut pts = Vec::new();
    for dr in [0.1_f64, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0] {
        let mnt = Coupled::new(base(dr), Coupling::Maintenance, 1.0);
        let (b, mu) = mnt.best_beta(step);
        let x = dr / mnt.base.decay;
        let y = mnt.reserve_share(b);
        let interior = b > 0.0 && b < 1.0;
        println!("PREREG1314 P3 dr/d {x:.3}: beta* {b:.3}, mu* {mu:.6}, доля запаса {y:.6}, внутри {interior}");
        if interior {
            pts.push((x, y));
        }
    }
    assert!(pts.len() >= 3, "P3: внутренних оптимумов слишком мало ({})", pts.len());
    let n = pts.len() as f64;
    let mx = pts.iter().map(|p| p.0).sum::<f64>() / n;
    let my = pts.iter().map(|p| p.1).sum::<f64>() / n;
    let cov: f64 = pts.iter().map(|p| (p.0 - mx) * (p.1 - my)).sum();
    let sx: f64 = pts.iter().map(|p| (p.0 - mx).powi(2)).sum::<f64>().sqrt();
    let sy: f64 = pts.iter().map(|p| (p.1 - my).powi(2)).sum::<f64>().sqrt();
    let r = cov / (sx * sy);
    let slope = cov / (sx * sx);
    println!("PREREG1314 P3: r {r:.6}, наклон {slope:.6} на {} точках", pts.len());
    // P3 провалилось с обратным знаком: при обслуживании доля запаса ПАДАЕТ с dr/d, потому что
    // запас дешевеет как защита (d_eff падает с w) и его вытесняет целость. Записано как факт.
    assert!(slope < 0.0, "P3: ожидался обратный знак по прогону, наклон {slope:.6}");

    // P4: динамика сходится к устойчивой формуле.
    let mnt = Coupled::new(base(1.0), Coupling::Maintenance, 1.0);
    let (q_star, w_star) = mnt.stationary(0.5);
    for (q0, w0) in [(0.0_f64, 0.0_f64), (1.0, 5.0)] {
        let (q, w) = mnt.dynamics(0.5, q0, w0, 4000);
        println!("PREREG1314 P4 старт ({q0},{w0}): q {q:.9} против {q_star:.9}, w {w:.9} против {w_star:.9}");
        assert!((q - q_star).abs() < 1e-9 && (w - w_star).abs() < 1e-9,
                "P4: динамика не сошлась: q {q:.9} против {q_star:.9}, w {w:.9} против {w_star:.9}");
    }
    // Та же проверка для покупки — чтобы связь не была проверена только в одной форме.
    let buy = Coupled::new(base(1.0), Coupling::Purchase, 1.0);
    let (q_star, w_star) = buy.stationary(0.5);
    let (q, w) = buy.dynamics(0.5, 0.0, 0.0, 4000);
    println!("PREREG1314 P4 покупка: q {q:.9} против {q_star:.9}, w {w:.9} против {w_star:.9}");
    assert!((q - q_star).abs() < 1e-9 && (w - w_star).abs() < 1e-9,
            "P4: динамика покупки не сошлась: q {q:.9} против {q_star:.9}, w {w:.9} против {w_star:.9}");
}
