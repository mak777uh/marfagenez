// tools/mutation/budget_port.rs — независимый Rust-порт trait_spread из
// checks/budget_model.py (M-TOOL-05, дифференциальный тест).
// Алгоритм тот же: отражённое броуновское движение в [-B, B] с дрейфом mu,
// шумом SIGMA, N частиц, STEPS шагов. RNG: xorshift64* + Бокс—Мюллер
// (нормаль), поток НЕ совпадает с numpy PCG64 — сравнение статистическое.
use std::f64::consts::PI;

const T: f64 = 12.0;
const MU: f64 = 0.05;
const SIGMA: f64 = 0.4;
const NN: usize = 20000;
const STEPS: usize = 25000;

struct Xs(u64);
impl Xs {
    fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }
    fn norm(&mut self) -> f64 {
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

fn reflect(x: f64, b: f64) -> f64 {
    let period = 4.0 * b;
    let u = x.rem_euclid(period);
    b - (u - 2.0 * b).abs()
}

fn trait_spread(b: f64, mu: f64, rng: &mut Xs) -> f64 {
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

fn total(spreads: &[f64]) -> f64 {
    (spreads.iter().map(|s| s * s).sum::<f64>() / spreads.len() as f64).sqrt()
}

fn main() {
    let mut rng = Xs(5001);
    for (name, alloc) in [
        ("equal 3,3,3,3", [3.0, 3.0, 3.0, 3.0]),
        ("skewed 6,3,2,1", [6.0, 3.0, 2.0, 1.0]),
        ("very skewed 9,1,1,1", [9.0, 1.0, 1.0, 1.0]),
        ("one only 12,0,0,0", [12.0, 0.0, 0.0, 0.0]),
    ] {
        let spreads: Vec<f64> = alloc
            .iter()
            .map(|&b| trait_spread(b, MU, &mut rng))
            .collect();
        let tot = total(&spreads);
        let cells: String = spreads.iter().map(|s| format!("{:5.2}", s)).collect::<Vec<_>>().join(" ");
        println!(" {:20}  {}   {:8.3}", name, cells, tot);
    }
}
