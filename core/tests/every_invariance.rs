//! The recorder is a camera, not a hand (rule 9).
//!
//! `Trace::compute_hash` is a fingerprint of the **export**, not of the
//! dynamics: `record(life, steps, 1)` and `record(life, steps, 7)` are one
//! dynamics and two exports, and the two fingerprints differ (B4,
//! PLAN-AUDIT-MERGE-2026-11-30). That separation is only honest when both
//! halves hold at once:
//!
//! * the dynamics does not depend on the stride — the final state, the field
//!   and the whole trajectory are the same at any `every`, with the camera
//!   off included (the recorder never draws from the RNG);
//! * the fingerprint does — two exports of one dynamics are not one arm.
//!
//! The first half is rule 9: `Life` does not know it is being watched. The
//! second half is why `Trace::export_every` is recorded next to the hash.

use medium_core::field::Field;
use medium_core::life::{Life, Policy};
use medium_core::organism::{LookOrder, TieBreak, World};
use medium_core::trace::record;

fn setup(policy: Policy, seed: u64) -> Life {
    let world = World {
        income: 1.0,
        maintenance_cost: 0.6,
        energy_leak: 0.0,
        repair_cost: 1.5,
        damage_rate: 0.01,
        capacity: 10.0,
        read_budget: 0,
        tiebreak: TieBreak::Left,
        share: Default::default(),
        look_order: LookOrder::LookThenEat,
        birth_threshold: f64::INFINITY,
        birth_cost: 0.0,
        max_population: 0,
        read_cost: 0.0,
        read_period: 1,
        look_on_shortfall: false,
    };
    let field = Field::alternating(40, 2.0, 0.2, 0.8).unwrap();
    Life::spawn(world, field, 40, 5.0, 0.1, policy, seed, 300).unwrap()
}

fn field_levels(life: &Life) -> Vec<f64> {
    (0..life.field().cells()).map(|i| life.field().level(i)).collect()
}

#[test]
fn the_final_state_does_not_depend_on_the_export_stride() {
    let steps = 120;
    let mut dense = setup(Policy::Stay, 7);
    let _ = record(&mut dense, steps, 1);
    let mut sparse = setup(Policy::Stay, 7);
    let _ = record(&mut sparse, steps, 7);
    let mut camera_off = setup(Policy::Stay, 7);
    for _ in 0..steps {
        if camera_off.advance().is_none() {
            break;
        }
    }
    assert_eq!(dense.step(), sparse.step());
    assert_eq!(dense.step(), camera_off.step());
    assert_eq!(dense.samples(), sparse.samples());
    assert_eq!(dense.samples(), camera_off.samples());
    assert_eq!(field_levels(&dense), field_levels(&sparse));
    assert_eq!(field_levels(&dense), field_levels(&camera_off));
}

#[test]
fn a_rerun_at_the_same_stride_gives_the_same_fingerprint() {
    let mut a = setup(Policy::Random, 42);
    let mut b = setup(Policy::Random, 42);
    assert_eq!(record(&mut a, 100, 1).hash, record(&mut b, 100, 1).hash);
}

#[test]
fn the_stride_changes_the_fingerprint_not_the_dynamics() {
    let mut dense = setup(Policy::Random, 42);
    let dense_hash = record(&mut dense, 100, 1).hash;
    let mut sparse = setup(Policy::Random, 42);
    let sparse_hash = record(&mut sparse, 100, 7).hash;
    assert_ne!(dense_hash, sparse_hash);
    assert_eq!(dense.samples(), sparse.samples());
    assert_eq!(field_levels(&dense), field_levels(&sparse));
}

#[test]
fn the_trace_records_its_export_stride() {
    let mut life = setup(Policy::Stay, 7);
    let trace = record(&mut life, 120, 7);
    assert_eq!(trace.export_every, 7);
    assert!(trace.to_json().contains("export_every"));
}
