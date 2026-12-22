//! Отпечаток полного начального состояния в trace (P-205, порт из
//! `archive/agent-trace-config-identity-2026-11-28`).
//!
//! Контракт: `Trace::config_sha256` адресует ПОЛНОЕ начальное состояние прогона
//! (world + field + life: rng-состояния, популяция, claims). Два прогона с одним
//! отпечатком возобновляемы бит-в-бит; отпечаток различает то, что различает
//! динамику, — включая то, чего не видит исторический FNV-хеш кадров.

use medium_core::field::Field;
use medium_core::life::{Life, Policy};
use medium_core::memory::Remembering;
use medium_core::organism::{Organism, ShareProtocol, World};
use medium_core::trace::record;

fn life_with(seed: u64, energy_leak: f64) -> Life {
    let world = World {
        energy_leak,
        ..World::default()
    };
    let field = Field::new(256, 10.0, 0.2).expect("valid field");
    Life::spawn_even(world, field, 64, 10.0, 0.1, Policy::Memory, seed, 300)
        .expect("valid population")
}

#[test]
fn the_config_fingerprint_is_deterministic_for_the_same_start() {
    let mut a = life_with(7, 0.0);
    let mut b = life_with(7, 0.0);
    let ta = record(&mut a, 50, 1);
    let tb = record(&mut b, 50, 1);
    assert_eq!(ta.config_sha256, tb.config_sha256, "одинаковый старт — один отпечаток");
    assert_eq!(ta.hash, tb.hash, "одинаковый старт — одинаковая динамика");
    assert!(!ta.config_sha256.is_empty());
    assert!(ta.configuration.contains("\"marfagenez.run-config.v1\""));
}

#[test]
fn the_config_fingerprint_distinguishes_seeds_and_states() {
    let mut a = life_with(7, 0.0);
    let mut b = life_with(8, 0.0);
    let ta = record(&mut a, 10, 1);
    let tb = record(&mut b, 10, 1);
    assert_ne!(ta.config_sha256, tb.config_sha256, "другой seed — другой отпечаток");

    // energy_leak — каузальный вход World (Q-041): отпечаток обязан его видеть,
    // даже если первые кадры совпадают.
    let mut c = life_with(7, 0.05);
    let tc = record(&mut c, 10, 1);
    assert_ne!(ta.config_sha256, tc.config_sha256, "другой energy_leak — другой отпечаток");
}

#[test]
fn the_trace_records_sampling_metadata_and_policy_map() {
    let mut a = life_with(7, 0.0);
    let t = record(&mut a, 20, 10);
    assert_eq!(t.requested_steps, 20);
    assert_eq!(t.sample_every_requested, 10);
    assert_eq!(t.sample_every, 10);
    assert_eq!(t.frames_written, t.frames.len());
    assert_eq!(t.start_step, 0);
    assert_eq!(t.executed_steps, 20);
    assert!(t.policy_by_slot.iter().all(|p| *p == "memory"));
    assert_eq!(t.policy, "memory");

    // Смешанная популяция: policy обязан стать "mixed", карта — показать состав.
    let world = World::default();
    let field = Field::new(64, 10.0, 0.2).unwrap();
    let organism = Organism::new(10.0, 0.0).unwrap();
    let one = Remembering::new(organism, 0, 0.0, 0.0, 300).unwrap();
    let mut m = Life::new_mixed(world, field, vec![one], vec![Policy::Stay], 7, 300)
        .expect("valid mixed population");
    let tm = record(&mut m, 5, 1);
    assert_eq!(tm.policy, "stay");
    assert_eq!(tm.policy_by_slot, vec!["stay"]);
}

#[test]
fn the_share_protocol_is_in_the_config_fingerprint() {
    let mut a = life_with(7, 0.0);
    let ta = record(&mut a, 10, 1);
    let world = World {
        share: ShareProtocol::Proportional,
        ..World::default()
    };
    let field = Field::new(256, 10.0, 0.2).unwrap();
    let mut b = Life::spawn_even(world, field, 64, 10.0, 0.1, Policy::Memory, 7, 300)
        .unwrap();
    let tb = record(&mut b, 10, 1);
    assert_ne!(ta.config_sha256, tb.config_sha256, "протокол деления — часть начального состояния");
}
