// core/src/budget_port.rs — Criterion-benchable модуль из tools/mutation/budget_port.rs
// (M-TOOL-11, PLAN-MASTER §9). Алгоритм байт-в-байт тот же, что и в дифференциальном
// приборе: xorshift64* + Бокс—Мюллер, отражённое броуновское в [-B, B].
// Отличие только в видимости (pub) и отсутствии main.
use std::f64::consts::PI;

pub const T: f64 = 12.0;
pub const MU: f64 = 0.05;
pub const SIGMA: f64 = 0.4;
pub const NN: usize = 20000;
pub const STEPS: usize = 25000;

pub struct Xs(pub u64);
impl Xs {
    pub fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }
    pub fn norm(&mut self) -> f64 {
        // Бокс—Мюллер, полярная форма
        loop {
            let u1 = ((self.next() >> 11) as f64) / (1u64 << 53) as f64;
            let u2 = ((self.next() >> 11) as f64) / (1u64 << 53) as f64;
            let v1 = 2.0 * u1 - 1.0;
            let v2 = 2.0 * u2 - 1.0;
            let s = v1 * v1 + v2 * v2;
            if s > 0.0 && s < 1.0 {
                let f = (-2.0 * s.ln() / s).sqrt();
                return v1 * f;
            }
        }
    }
}

pub fn reflect(x: f64, b: f64) -> f64 {
    let period = 4.0 * b;
    let u = x.rem_euclid(period);
    b - (u - 2.0 * b).abs()
}

pub fn trait_spread(b: f64, mu: f64, rng: &mut Xs) -> f64 {
    if b <= 0.0 {
        return 0.0;
    }
    let mut pop = vec![0.0f64; NN];
    for p in pop.iter_mut() {
        *p = 0.5 * rng.norm();
    }
    for _ in 0..STEPS {
        for p in pop.iter_mut() {
            *p = reflect(*p + mu + SIGMA * rng.norm(), b);
        }
    }
    let mean = pop.iter().sum::<f64>() / NN as f64;
    let var = pop.iter().map(|x| (x - mean) * (x - mean)).sum::<f64>() / NN as f64;
    var.sqrt()
}

pub fn total(spreads: &[f64]) -> f64 {
    (spreads.iter().map(|s| s * s).sum::<f64>() / spreads.len() as f64).sqrt()
}
