//! `fnv_modes` — печатает оба режима FNV-1a, чтобы чекер паритета мог их
//! сверить с независимой Python-реализацией.
//!
//! ## Зачем
//!
//! `docs/P0-BLOCKERS.md` P0-1: в crate было два хеша под именем «FNV-1a» с
//! одинаковыми константами и разным режимом слияния. Теперь режимы названы
//! (`HASH_FNV_MODE`), но имя само по себе ничего не доказывает. Этот бинарник
//! печатает оба режима на одном наборе чисел, а `checks/fnv_parity.py`
//! сверяет их с реализацией по спецификации FNV-1a.
//!
//! ## Вывод
//!
//! По строке на режим: `<режим> <биты в hex>`.

use medium_core::trace::{FN0_1A_OFFSET, FN0_1A_PRIME};

/// Тот же набор, что в `checks/fnv_parity.py` и в блокере P0-1.
const NUMBERS: [f64; 6] = [0.1, 1.0, 0.5, -0.25, 2.4, 1.6];

/// WORD-режим: каждый u64 вливается целиком. Так считает `Trace::compute_hash`.
fn fnv_word(values: &[u64]) -> u64 {
    let mut h = FN0_1A_OFFSET;
    for &v in values {
        h ^= v;
        h = h.wrapping_mul(FN0_1A_PRIME);
    }
    h
}

/// BYTE-режим: каждый u64 распадается на 8 байт little-endian.
/// Так считает `hash_u64` в `exp_b_unit.rs`.
fn fnv_byte(values: &[u64]) -> u64 {
    let mut h = FN0_1A_OFFSET;
    for &v in values {
        for b in v.to_le_bytes() {
            h ^= u64::from(b);
            h = h.wrapping_mul(FN0_1A_PRIME);
        }
    }
    h
}

fn main() {
    let bits: Vec<u64> = NUMBERS.iter().map(|v| v.to_bits()).collect();
    println!("word {:016x}", fnv_word(&bits));
    println!("byte {:016x}", fnv_byte(&bits));
}
