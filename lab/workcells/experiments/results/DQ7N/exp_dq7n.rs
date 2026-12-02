// exp_dq7n.rs — D-Q7n: спектральная скорость гибели H(p) — валидация DP в малошумной зоне p=0.02-0.075.
// Наследование exp_dq7m.rs: run_f и вся механика БЕЗ ИЗМЕНЕНИЙ (стены, RNG mix64, исходы
// 0=дожил/1=m<0.2/2=m>3.0, деление c>=2.0, T_REF=20). Единственное отличие — таблица ячеек:
// 12 предрегистрированных ячеек D-Q7n (все gb=0.4, d=0.001, n=5000, id от 3400, cap — параметр ячейки).
use std::env;
struct Rng(u64);
impl Rng {
    fn mix64(mut z: u64) -> u64 {
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    fn new(seed: u64) -> Rng { Rng(Self::mix64(seed).wrapping_mul(0x9E3779B97F4A7C15).wrapping_add(0xD1B54A32D192ED03)) }
    fn next(&mut self) -> u64 {
        let mut z = self.0;
        self.0 = z.wrapping_add(0x9E3779B97F4A7C15);
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    fn gauss(&mut self, sd: f64) -> f64 {
        let mut a = (self.next() >> 11) as f64 / (1u64 << 53) as f64;
        let b = (self.next() >> 11) as f64 / (1u64 << 53) as f64;
        if a <= 0.0 { a = 1e-16; }
        (-2.0 * a.ln()).sqrt() * (2.0 * std::f64::consts::PI * b).cos() * sd
    }
}
const M_MIN: f64 = 0.2;
const M_MAX: f64 = 3.0;
const LAM_B: f64 = 0.02;
const D_M: f64 = 0.02;
const C_DIV: f64 = 2.0;
const T_REF: u32 = 20;

fn run_f(gb: f64, mpar: f64, chi: f64, f_ref: f64, seed: u64, cap: u32) -> (u32, u32, u8) {
    let mut rng = Rng::new(seed);
    let g_i = chi * gb;
    let mut c = 1.0f64; let mut m_org = 0.5f64;
    let mut gens = 0u32; let mut last_div: i64 = -999;
    for t in 0..cap {
        c *= 1.0 + (gb - LAM_B) + (mpar * gb) * rng.gauss(1.0);
        let f = f_ref;
        let grow = g_i * f;
        m_org *= 1.0 + grow - D_M + (mpar * gb) * rng.gauss(1.0);
        let m = m_org / c;
        if m < M_MIN { return (t + 1, gens, 1); }
        if m > M_MAX { return (t + 1, gens, 2); }
        if c >= C_DIV && (t as i64 - last_div) >= T_REF as i64 {
            c /= 2.0; m_org /= 2.0; gens += 1; last_div = t as i64;
        }
    }
    (cap, gens, 0)
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let s_lo: u64 = args[1].parse().unwrap();
    let s_hi: u64 = args[2].parse().unwrap();
    // (p, gb, m, cap, n) — 12 предрегистрированных ячеек D-Q7n (порядок = id 3400-3411), p = mpar*gb
    let cells: [(f64, f64, f64, u32, u64); 12] = [
        (0.020, 0.4, 0.0500,  800, 5000),
        (0.020, 0.4, 0.0500, 1600, 5000),
        (0.028, 0.4, 0.0700,  800, 5000),
        (0.028, 0.4, 0.0700, 1600, 5000),
        (0.030, 0.4, 0.0750, 1600, 5000),
        (0.040, 0.4, 0.1000,  400, 5000),
        (0.040, 0.4, 0.1000,  800, 5000),
        (0.040, 0.4, 0.1000, 1600, 5000),
        (0.055, 0.4, 0.1375,  800, 5000),
        (0.055, 0.4, 0.1375, 1600, 5000),
        (0.075, 0.4, 0.1875,  800, 5000),
        (0.075, 0.4, 0.1875, 1600, 5000),
    ];
    let dv: f64 = 0.0010;
    println!("cell,gb,m,p,chi,seed,t,gens,outcome,f_ref,delta,cap");
    let mut next_id: u64 = 3400;
    for (ci, &(p, gb, m, cap, n)) in cells.iter().enumerate() {
        let f_ref: f64 = (1.0 + 0.001 / gb) / 1.05;
        let chi = (1.0 + dv / gb) / f_ref;
        let id = next_id; next_id += 1;
        let s_hi_c = std::cmp::min(s_hi, n + 10);
        for s in s_lo..=s_hi_c {
            let sd = id * 100000 + s;
            let (t, gens, out) = run_f(gb, m, chi, f_ref, sd, cap);
            println!("{},{},{},{},{:.9},{},{},{},{},{:.6},{:.6},{}", ci + 1, gb, m, p, chi, sd, t, gens, out, f_ref, dv, cap);
        }
        eprintln!("cell={} (p={},gb={},m={},cap={}) id={} rows={}", ci + 1, p, gb, m, cap, id, s_hi_c - s_lo + 1);
    }
}
