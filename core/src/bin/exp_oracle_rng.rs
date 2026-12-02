//! `exp_oracle_rng` — печатает последовательности LCG для независимого оракула.
//!
//! ## Зачем
//!
//! `checks/oracle_rng.py` реализует тот же LCG в Python по ОПИСАНИЮ генератора
//! (константы MMIX: `a = 6364136223846793005`, `c = 1442695040888963407`).
//! Этот бинарник печатает выход Rust-генератора, чтобы сверить оба.
//!
//! ## Почему ДВА генератора, а не один
//!
//! `uniform()` внутри вызывает `next_u64()`. Если брать оба из одного
//! генератора, последовательности перемешаются: `uniform` съедает значения,
//! которые потом ожидает `next_u64`, и сверка покажет расхождение там, где
//! ошибки нет. Поэтому два независимых генератора с одним seed.
//!
//! ## Почему только `next_u64` и `uniform`
//!
//! `normal()` идёт через `ln` и `cos` из libm, и их последний ulp зависит от
//! платформы. Побитная сверка там была бы ложной.
//!
//! ## Вывод
//!
//! `<step> <next_u64 hex> <uniform bits hex>` — по строке на значение.

use medium_core::{Rng, RngVersion};

const SEED: u64 = 42;
const COUNT: usize = 64;

fn main() {
    let mut g_u64 = Rng::with_version(SEED, RngVersion::LcgV1);
    let mut g_uniform = Rng::with_version(SEED, RngVersion::LcgV1);

    println!("# rng seed={SEED} count={COUNT} version=LcgV1");
    for step in 0..COUNT {
        let u = g_u64.next_u64();
        let f = g_uniform.uniform();
        println!("{} {:016x} {:016x}", step, u, f.to_bits());
    }
}
