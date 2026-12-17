//! `Q-58` / `F-036` — арифметика потолка наследственности в f64 против ℝ-теоремы.
//!
//! `laws/Medium/HeredityCeiling.lean` доказывает: `maintainable μ r L ↔ L ≤ r/μ` (при `μ > 0`), без
//! починки удерживается только пустое описание, рост на символ возможен ровно при запасе `r − μ·L ≥ μ`,
//! самоописание даёт поток `(μ + κ)·L` и потолок `r/(μ + κ)` (строго ниже), потерянная доля `κ/(μ + κ)`
//! не зависит от `r`, а доля верных копий `exp(−μ·L)` держится выше `σ⁻¹` ровно при `μ·L < ln σ`.
//!
//! Здесь те же утверждения считаются в `f64` движка: это **не эксперимент**, а сверка арифметики —
//! если `f64` разойдётся с ℝ на этих точках, числа `F-036` нельзя переносить в движок.
//!
//! Числа модели: `μ = 0.02`, `κ = 0.005`, `r = 1.2`; потолок `60`, потолок самоописания `48`,
//! потерянная доля `1/5`, описание длины `50` удерживается без самоописания и не удерживается с ним.

const MU: f64 = 0.02;
const KAPPA: f64 = 0.005;
const R: f64 = 1.2;

fn err_flux(mu: f64, l: f64) -> f64 {
    mu * l
}

fn ceiling(mu: f64, r: f64) -> f64 {
    r / mu
}

fn maintainable(mu: f64, r: f64, l: f64) -> bool {
    err_flux(mu, l) <= r
}

fn self_flux(mu: f64, kappa: f64, l: f64) -> f64 {
    (mu + kappa) * l
}

fn self_ceiling(mu: f64, kappa: f64, r: f64) -> f64 {
    r / (mu + kappa)
}

fn self_maintainable(mu: f64, kappa: f64, r: f64, l: f64) -> bool {
    self_flux(mu, kappa, l) <= r
}

fn faithful(mu: f64, l: f64) -> f64 {
    (-(mu * l)).exp()
}

const EPS: f64 = 1e-9;

#[test]
fn ceilings_match_theorem() {
    let c = ceiling(MU, R);
    let sc = self_ceiling(MU, KAPPA, R);
    println!("[F-036] ceiling={c:.12} self_ceiling={sc:.12} доля потерь={:.12}", (c - sc) / c);
    assert!((c - 60.0).abs() < EPS, "потолок {c} ≠ 60");
    assert!((sc - 48.0).abs() < EPS, "потолок самоописания {sc} ≠ 48");
    assert!((((c - sc) / c) - 0.2).abs() < EPS, "потерянная доля ≠ 1/5");
    // потерянная доля κ/(μ+κ) не зависит от r: меняем r втрое — доля та же.
    let r2 = 3.6;
    let c2 = ceiling(MU, r2);
    let sc2 = self_ceiling(MU, KAPPA, r2);
    assert!((((c2 - sc2) / c2) - 0.2).abs() < EPS, "доля потерь сдвинулась вместе с r, а не осталась κ/(μ+κ)");
}

#[test]
fn self_description_shrinks_the_ceiling() {
    // длина 50: без самоописания удерживается (1.0 <= 1.2), с самоописанием нет (1.25 > 1.2)
    println!(
        "[F-036] L=50: поток={:.3} удержание={} | самоописание: поток={:.3} удержание={}",
        err_flux(MU, 50.0),
        maintainable(MU, R, 50.0),
        self_flux(MU, KAPPA, 50.0),
        self_maintainable(MU, KAPPA, R, 50.0)
    );
    assert!(maintainable(MU, R, 50.0), "длина 50 должна удерживаться без самоописания");
    assert!(!self_maintainable(MU, KAPPA, R, 50.0), "длина 50 не должна удерживаться с самоописанием");
    // ровно на потолке (60) удержание держится, на 61 — нет.
    assert!(maintainable(MU, R, 60.0), "потолок должен быть достижим (≤, а не <)");
    assert!(!maintainable(MU, R, 61.0), "за потолком удержания быть не должно");
    // потолок монотонен по починке и антитонен по ошибкам.
    assert!(ceiling(MU, 1.0) < ceiling(MU, 1.2), "потолок не вырос с починкой");
    assert!(ceiling(0.04, R) < ceiling(MU, R), "потолок не упал с ростом ошибок");
}

#[test]
fn growth_needs_slack() {
    // рост на один символ: r - μ·L >= μ  ⟺  μ·(L+1) <= r
    for l in [10.0, 30.0, 59.0] {
        let slack = R - MU * l;
        assert_eq!(maintainable(MU, R, l + 1.0), slack >= MU, "L={l}: запас и рост разошлись");
    }
    println!(
        "[F-036] запас при L=59: {:.6} против цены символа {:.6} — роста нет, при L=58 запас {:.6}",
        R - MU * 59.0,
        MU,
        R - MU * 58.0
    );
}

#[test]
fn no_repair_only_empty() {
    assert!(maintainable(MU, 0.0, 0.0), "пустое описание должно удерживаться без починки");
    assert!(!maintainable(MU, 0.0, 1e-6), "без починки непустое описание удерживаться не должно");
    // μ = 0: потолка нет
    assert!(maintainable(0.0, 0.0, 1e6), "при μ = 0 потолка быть не должно");
}

#[test]
fn quasispecies_anchor() {
    // σ⁻¹ < exp(−μ·L) ⟺ μ·L < ln σ
    for (mu_l, log_sigma) in [(0.5_f64, 2.0_f64.ln()), (0.8, 2.0_f64.ln()), (0.693, 2.0_f64.ln())] {
        let faithful_gt = 0.5 < faithful(mu_l, 1.0);
        let threshold_lt = mu_l < log_sigma;
        println!("[F-036] μ·L={mu_l:.4}: верных копий {:.6}, выше σ⁻¹: {faithful_gt}, ниже порога: {threshold_lt}",
                 faithful(mu_l, 1.0));
        assert_eq!(faithful_gt, threshold_lt, "якорь разошёлся при μ·L={mu_l}");
    }
}
