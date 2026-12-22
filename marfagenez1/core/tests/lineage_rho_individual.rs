//! Полоса живости — это порог **особи**, а не популяции (`PREREG-LINEAGE-RHO-2`).
//!
//! Первый прогон (`lineage_rho_band`, `PREREG-LINEAGE-RHO`) опроверг моё же чтение: при `ρ = 0.50`
//! (`w > ρ(I − m)`, полоса пуста) популяция не вымерла — она держалась на рождениях (N = 2000, `ḡ = 0.1637`).
//! Причина названа: особь с `d = 0` успевает родить прежде, чем накопит урон до `1`, поэтому популяция живёт
//! «конвейером» даже там, где **ни один** признак не живёт неограниченно.
//!
//! Этот прибор разделяет два уровня, которые первый прогон смешал:
//!
//! * `individual_band` — одна особь, рождение запрещено (`birth_threshold = 1e9`): выживает ⟺ `g` в полосе
//!   `w/(ρI) ≤ g ≤ 1 − m/I`; при пустой полосе не выживает **ни один** `g`;
//! * `population_conveyor` — рождения разрешены: при пустой полосе популяция всё равно держится, и это
//!   измеряется числом, а не описывается словами.
use medium_core::lineage::{Env, Lineage, Rules};

const GEN_STEPS: usize = 20;

fn env(rho: f64) -> Env {
    Env { intake: 0.5, wear: 0.10, maint: 0.35, repair_rate: rho, wear_shock: 0.0 }
}

/// Правила без рождения: `birth_threshold` заведомо недостижим.
fn no_birth_rules() -> Rules {
    Rules { birth_threshold: 1e9, birth_cost: 0.40, max_population: 2000, mutation: 0.0 }
}

fn birth_rules() -> Rules {
    Rules { birth_threshold: 1.20, birth_cost: 0.40, max_population: 2000, mutation: 0.020 }
}

fn run_one(rho: f64, g: f64, gens: usize) -> bool {
    let mut l = Lineage::new(env(rho), no_birth_rules(), 7, 1, g, 0.0);
    for _ in 0..gens {
        for _ in 0..GEN_STEPS {
            l.step();
        }
    }
    l.population() > 0
}

#[test]
fn individual_band() {
    let (i_in, m, w) = (0.5_f64, 0.35_f64, 0.10_f64);
    let gens = 100;

    // Непустые полосы: середина полосы обязана жить, точка ниже нижнего края — умирать.
    for rho in [0.68_f64, 0.70, 1.00] {
        let lower = w / (rho * i_in);
        let upper = 1.0 - m / i_in;
        let mid = 0.5 * (lower + upper);
        let alive = run_one(rho, mid, gens);
        let below = run_one(rho, lower - 0.05, gens);
        println!(
            "PREREG-LINEAGE-RHO-2 ρ {rho:.2}: полоса [{lower:.6}, {upper:.6}], середина {mid:.6} жив {alive}, \
             ниже края {:.2} жив {below}",
            lower - 0.05
        );
        assert!(alive, "ρ {rho:.2}: середина полосы обязана жить");
        assert!(!below, "ρ {rho:.2}: ниже нижнего края особь обязана умереть");
    }

    // Пустые полосы: не выживает НИ ОДИН признак — это и есть содержание теоремы.
    for rho in [0.50_f64, 0.66] {
        let lower = w / (rho * i_in);
        let upper = 1.0 - m / i_in;
        let mut survivors = Vec::new();
        for k in 1..=19 {
            let g = k as f64 / 20.0;
            if run_one(rho, g, gens) {
                survivors.push(g);
            }
        }
        println!(
            "PREREG-LINEAGE-RHO-2 ρ {rho:.2}: полоса [{lower:.6}, {upper:.6}] пуста; выжившие признаки {survivors:?}"
        );
        assert!(
            survivors.is_empty(),
            "ρ {rho:.2}: при пустой полосе выжили признаки {survivors:?} — значит края не те"
        );
    }
}

#[test]
fn population_conveyor() {
    // Рождения разрешены: при пустой полосе популяция держится на обороте особей.
    let (i_in, m, w) = (0.5_f64, 0.35_f64, 0.10_f64);
    let rho = 0.50_f64;
    let lower = w / (rho * i_in);
    let upper = 1.0 - m / i_in;
    let mut l = Lineage::new(env(rho), birth_rules(), 7, 200, 0.15, 0.150);
    for _ in 0..60 {
        for _ in 0..GEN_STEPS {
            l.step();
        }
    }
    println!(
        "PREREG-LINEAGE-RHO-2 конвейер ρ {rho:.2}: полоса [{lower:.6}, {upper:.6}] пуста, N {}, ḡ {:.6}, \
         смертей {}, рождений {}",
        l.population(),
        l.mean_g(),
        l.deaths,
        l.births
    );
    assert!(
        l.population() > 0,
        "конвейер: при пустой полосе популяция всё-таки вымерла — тогда прежнее предсказание было верным"
    );
    assert!(
        l.mean_g() < lower,
        "конвейер: ḡ {:.6} обязан быть ниже нижнего края {lower:.6} — иначе это не конвейер",
        l.mean_g()
    );
}
