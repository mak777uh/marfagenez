//! # CW2 checks: do the books close, does wear bite, does restoration cost?
//!
//! These are the implementation checks of `research/closure-world/DESIGN.md` `§11`,
//! written before any scientific arm is run, and they are about the instrument,
//! not about life:
//!
//! 1. the matter and energy ledger closes on every step, not only at the end;
//! 2. a process does not exist unless its mass balances, so matter cannot be made;
//! 3. with the processes off, nothing appears — the parts can only wear down;
//! 4. a finite reserve is exhausted, and the exhaustion is arithmetic;
//! 5. a knocked-out process stops restoring its part, and the loss is causal:
//!    the other part loses its catalyst and the world dies of a named cause;
//! 6. with exchange off, the inside runs down — the boundary is necessary;
//! 7. matter put in from outside is counted as external, never as restoration;
//! 8. reading the world does not move it;
//! 9. the same setup gives the same trajectory, and a different arm does not;
//! 10. no pool goes negative or non-finite, even under absurd parameters;
//! 11. the capacity cap binds: restoration cannot turn into growth;
//! 12. restoration is rate-limited, so recovery has a pace rather than a wish;
//! 13. integrity gates uptake, and a boundary at zero passes nothing.
//!
//! The world used below is the smallest one with a real cycle: skin is restored by
//! a process that needs the core, and the core by a process that needs the skin.
//! Each is critical, each wears out, and each is rebuilt only from substrate that
//! crossed the boundary. That is the object a dynamic-closure comparison is about;
//! no closure is claimed by these tests.

use medium_core::closure_dyn::{Fraction, Reaction, Setup, Violation, World};

const SKIN: usize = 0;
const CORE: usize = 1;
const NUTRIENT: usize = 0;

/// Two processes that make each other possible, both drawing on exchanged material.
fn cycle() -> Vec<Reaction> {
    vec![
        Reaction::new(
            "restore_core",
            vec![(NUTRIENT, 1.0)],
            vec![(CORE, 1.0)],
            vec![SKIN],
            0.5,
            0.25,
            true,
        )
        .expect("balanced"),
        Reaction::new(
            "restore_skin",
            vec![(NUTRIENT, 1.0)],
            vec![(SKIN, 1.0)],
            vec![CORE],
            0.5,
            0.25,
            true,
        )
        .expect("balanced"),
    ]
}

/// An arm that can persist: substrate and energy replenished from outside, parts
/// wearing at a rate the two restoring processes can match.
fn live_arm() -> Setup {
    let mut s = Setup::empty(1, 2);
    s.env_substrate = vec![20.0];
    s.env_inflow = vec![1.0];
    s.env_energy = 20.0;
    s.energy_inflow = 1.0;
    s.uptake = vec![1.0];
    // Leakage is the second flow of a permeable boundary (`DESIGN.md` `§3.1`):
    // without it the held pool is a reservoir that only grows.
    s.leak = vec![0.05];
    s.energy_uptake = 1.0;
    s.integrity_wear = 0.0;
    // 4 units each, 1 % wear per step = 0.04 units per step per part, and each
    // process restores at most 0.25 -- so the intact arm has margin, and the
    // knocked-out arm does not.
    s.part_wear = vec![0.01, 0.01];
    s.parts = vec![4.0, 4.0];
    s.capacity = vec![4.0, 4.0];
    s.critical = vec![true, true];
    s.reactions = cycle();
    s
}

fn world(s: Setup) -> World {
    World::new(s).expect("consistent setup")
}

fn run(w: &mut World, steps: usize) {
    for _ in 0..steps {
        w.step();
    }
}

#[test]
fn ledger_closes_on_every_step() {
    // 1. The books close. Not "closed at the end": every step, or a leak could be
    //    hidden by a later opposite leak.
    let mut w = world(live_arm());
    let mut worst: f64 = 0.0;
    let mut restored = 0.0;
    for _ in 0..300 {
        w.step();
        let closed = w.verify(1e-9).expect("ledger must close on every step");
        if closed.residual() > worst {
            worst = closed.residual();
        }
        restored = w.restored_internal.iter().sum();
    }
    assert!(worst <= 1e-9, "worst residual {worst:e} above tolerance");
    // A closed ledger over a world that did nothing is vacuous, so the world has
    // to have restored something and still be alive.
    assert!(restored > 0.0, "nothing was restored in 300 steps");
    assert!(w.alive(), "the intact arm must persist");
    assert!(w.waste.get() > 0.0, "wear must show up as matter leaving");
}

#[test]
fn mass_cannot_be_created_by_construction() {
    // 2. A process whose product weighs more than its input is not buildable.
    let from_nothing = Reaction::new(
        "free_lunch",
        vec![(NUTRIENT, 1.0)],
        vec![(CORE, 2.0)],
        vec![],
        0.0,
        1.0,
        false,
    );
    assert!(from_nothing.is_none(), "one mass of input gave two of product");

    let no_product = Reaction::new("idle", vec![(NUTRIENT, 1.0)], vec![], vec![], 0.0, 1.0, false);
    assert!(no_product.is_none(), "a process that produces nothing is not a process");

    let negative_cost = Reaction::new(
        "paid_by_nobody",
        vec![(NUTRIENT, 1.0)],
        vec![(CORE, 1.0)],
        vec![],
        -1.0,
        1.0,
        false,
    );
    assert!(negative_cost.is_none(), "negative energy cost would be free energy");
}

#[test]
fn processes_off_creates_nothing() {
    // 3. With no processes the parts can only wear down; nothing appears.
    let mut s = live_arm();
    s.reactions = Vec::new();
    let mut w = world(s);
    let before = w.working_units();
    let mut produced = 0.0;
    for _ in 0..100 {
        let r = w.step();
        produced += r.produced.iter().sum::<f64>();
        assert!(w.verify(1e-9).is_ok(), "ledger broke with no processes");
    }
    assert!(produced == 0.0, "no process ran, yet {produced} units appeared");
    assert!(w.working_units() < before, "wear must show up as loss");
    assert!(w.waste.get() > 0.0, "the worn matter must be written to waste");
}

#[test]
fn finite_reserve_is_exhausted_exactly() {
    // 4. Energy enters only from a finite pool, so the total taken is the pool.
    let mut s = live_arm();
    s.env_energy = 3.0;
    s.energy_inflow = 0.0;
    s.energy_uptake = 1.0;
    let mut w = world(s);
    let mut taken = 0.0;
    for _ in 0..10 {
        taken += w.step().energy_taken;
    }
    assert!((taken - 3.0).abs() <= 1e-12, "took {taken} from a pool of 3.0");
    assert!(w.env_energy.get() <= 1e-12, "pool must be empty, not negative");
    assert!(w.verify(1e-9).is_ok());
}

#[test]
fn knockout_stops_restoration_and_is_fatal() {
    // 5. Knock out skin restoration. Skin can only fall, the core loses its
    //    catalyst, and the world dies of a named cause.
    let mut w = world(live_arm());
    run(&mut w, 5);
    let skin_before = w.parts[SKIN].get();
    let skin_process = 1;
    w.knockout = Some(skin_process);
    let mut skin_peak = skin_before;
    for _ in 0..400 {
        w.step();
        let now = w.parts[SKIN].get();
        assert!(
            now <= skin_peak + 1e-12,
            "knocked-out process still restored skin: {now} > {skin_peak}"
        );
        skin_peak = now;
    }
    assert!(!w.alive(), "without skin restoration the world must die");
    assert!(w.works(SKIN) == false, "the skin is gone, and that is the cause");
    assert!(w.verify(1e-9).is_ok());
}

#[test]
fn exchange_off_starves_the_inside() {
    // 6. The arm that makes "the boundary matters" a measurement, not a claim.
    let s = live_arm();
    let mut on = world(s.clone());
    let mut off = world(s);
    off.exchange_off = true;
    run(&mut on, 300);
    run(&mut off, 300);
    assert!(on.alive(), "the intact arm must persist, or the comparison is empty");
    assert!(!off.alive(), "with no exchange the inside must run down");
    assert!(off.restored_internal.iter().sum::<f64>() < on.restored_internal.iter().sum::<f64>());
    assert_ne!(on.state_hash(), off.state_hash(), "two arms must not be one");
}

#[test]
fn external_rescue_is_not_restoration() {
    // 7. Putting a part in from outside saves the world with no internal
    //    restoration at all. The two counters must stay apart.
    let mut s = live_arm();
    s.reactions = Vec::new();
    s.part_wear = vec![0.05, 0.05];
    let mut doomed = world(s.clone());
    run(&mut doomed, 100);
    assert!(!doomed.alive(), "with no processes and no rescue it must die");

    let mut rescued = world(s);
    for _ in 0..100 {
        rescued.step();
        if !rescued.works(SKIN) {
            rescued.rescue_parts(SKIN, 1.0);
        }
        if !rescued.works(CORE) {
            rescued.rescue_parts(CORE, 1.0);
        }
    }
    assert!(rescued.alive(), "rescue must be able to hold it above the thresholds");
    assert!(
        rescued.restored_internal.iter().sum::<f64>() == 0.0,
        "no process was configured, so nothing was restored from inside"
    );
    assert!(
        rescued.supplied_external.iter().sum::<f64>() > 0.0,
        "the rescue must be counted, or it is invisible"
    );
    assert!(rescued.verify(1e-9).is_ok(), "rescue must not break the ledger");
}

#[test]
fn observation_does_not_move_the_world() {
    // 8. Reading is not steering: hash, observe, hash again.
    let mut w = world(live_arm());
    run(&mut w, 37);
    let h0 = w.state_hash();
    let _text = w.snapshot();
    let _alive = w.alive();
    let _closed = w.verify(1e-9);
    let _units = w.working_units();
    let _mass = w.mass_now();
    let _room = w.room(SKIN);
    assert_eq!(w.state_hash(), h0, "a diagnostic changed the state");
    w.step();
    assert_ne!(w.state_hash(), h0, "a step must change the state");
}

#[test]
fn same_setup_same_trajectory() {
    // 9. There is no randomness here, so reproducibility is a property.
    let mut a = world(live_arm());
    let mut b = world(live_arm());
    run(&mut a, 250);
    run(&mut b, 250);
    assert_eq!(a.state_hash(), b.state_hash());
    assert!((a.energy.get() - b.energy.get()).abs() <= 0.0);
    assert!((a.waste.get() - b.waste.get()).abs() <= 0.0);
}

#[test]
fn absurd_parameters_never_produce_a_negative_pool() {
    // 10. A negative pool is the classic way a restoration model "finds" matter.
    let mut s = live_arm();
    s.env_substrate = vec![0.0];
    s.env_energy = 0.0;
    s.env_inflow = vec![0.0];
    s.energy_inflow = 0.0;
    s.uptake = vec![1000.0];
    s.energy_uptake = 1000.0;
    s.part_wear = vec![0.9, 0.9];
    s.integrity_wear = 0.2;
    let mut w = world(s);
    for _ in 0..200 {
        w.step();
        assert!(w.verify(1e-9).is_ok());
        assert!(w.energy.get() >= 0.0);
        assert!(w.env_energy.get() >= 0.0);
        assert!(w.held[NUTRIENT].get() >= 0.0);
        assert!(w.integrity.get() >= 0.0);
        assert!(w.parts.iter().all(|a| a.get() >= 0.0 && a.get() <= 4.0 + 1e-12));
    }
}

#[test]
fn capacity_cap_binds() {
    // 11. Surplus substrate must not become growth: that is `CW5`, not here.
    let mut s = live_arm();
    s.env_substrate = vec![1000.0];
    s.env_inflow = vec![1000.0];
    s.env_energy = 1000.0;
    s.energy_inflow = 1000.0;
    s.uptake = vec![100.0];
    s.energy_uptake = 100.0;
    s.part_wear = vec![0.01, 0.01];
    let mut w = world(s);
    run(&mut w, 100);
    for k in 0..2 {
        assert!(
            w.parts[k].get() <= w.capacity[k] + 1e-12,
            "part {k} grew past its capacity: {} > {}",
            w.parts[k].get(),
            w.capacity[k]
        );
    }
    assert!(w.verify(1e-9).is_ok());
    // A setup that already starts above capacity is refused, not clamped.
    let mut bad = live_arm();
    bad.parts = vec![9.0, 9.0];
    assert!(World::new(bad).is_none());
}

#[test]
fn restoration_is_rate_limited() {
    // 12. A slow process against a fast wear: the loss has a pace, and the pace
    //     is the process's rate, not the supply's abundance.
    let mut s = Setup::empty(1, 1);
    s.env_substrate = vec![100.0];
    s.env_inflow = vec![10.0];
    s.env_energy = 100.0;
    s.energy_inflow = 10.0;
    s.uptake = vec![10.0];
    s.energy_uptake = 10.0;
    s.part_wear = vec![0.05];
    s.parts = vec![4.0];
    s.capacity = vec![4.0];
    s.critical = vec![true];
    s.reactions = vec![Reaction::new(
        "slow_restore",
        vec![(NUTRIENT, 1.0)],
        vec![(SKIN, 1.0)],
        vec![],
        0.1,
        0.01,
        true,
    )
    .expect("balanced")];
    let mut w = world(s);
    let mut prev = w.parts[SKIN].get();
    for _ in 0..100 {
        w.step();
        let gain = w.parts[SKIN].get() - prev;
        assert!(gain <= 0.01 + 1e-12, "restoration outran its rate: {gain}");
        prev = w.parts[SKIN].get();
    }
    assert!(!w.works(SKIN), "5 % wear against a 0.01 rate must win");
    assert!(w.verify(1e-9).is_ok());
}

#[test]
fn integrity_gates_uptake() {
    // 13. A damaged boundary takes less in, and takes nothing at zero.
    let mut s = live_arm();
    s.integrity_wear = 0.25;
    s.env_substrate = vec![1000.0];
    s.env_energy = 1000.0;
    s.env_inflow = vec![0.0];
    s.energy_inflow = 0.0;
    let mut w = world(s);
    let mut prev = f64::INFINITY;
    for _ in 0..6 {
        let taken = w.step().taken[NUTRIENT];
        assert!(taken <= prev + 1e-12, "uptake rose while the boundary wore out");
        prev = taken;
    }
    assert_eq!(w.integrity.get(), 0.0);
    let after = w.step().taken[NUTRIENT];
    assert!(after == 0.0, "a boundary at zero still passed {after} through");
    assert!(w.verify(1e-9).is_ok());
    // The type, not a runtime check, is what forbids a negative integrity.
    assert!(Fraction::new(-0.1).is_none());
    assert!(matches!(w.verify(1e-9), Ok(_) | Err(Violation::Mass { .. })));
}

#[test]
fn external_rescue_fraction_separates_supply_from_production() {
    // 7b (`G002` п.7). Доля внешнего в восстановленной массе. Ноль на пустом итоге был бы
    // неотличим от «всё восстановлено изнутри», поэтому пустой итог даёт None, а не 0.0.
    let mut w = world(live_arm());
    assert_eq!(
        w.external_rescue_fraction(),
        None,
        "до шагов делить нечего — это не измерено, а не ноль"
    );

    run(&mut w, 60);
    let internal: f64 = w.restored_internal.iter().sum();
    assert!(internal > 0.0, "живое плечо обязано чинить себя изнутри");
    assert_eq!(
        w.external_rescue_fraction(),
        Some(0.0),
        "без подпитки всё восстановленное — внутреннее"
    );
    assert_eq!(
        w.external_rescue_fraction_per_part()[SKIN],
        Some(0.0),
        "по коже внешнего не было"
    );

    w.rescue_parts(SKIN, 2.0);
    let f = w
        .external_rescue_fraction()
        .expect("после подпитки есть что делить");
    assert!(
        f > 0.0 && f < 1.0,
        "смесь внешнего и внутреннего обязана дать долю строго между 0 и 1, получено {f}"
    );
    let per = w.external_rescue_fraction_per_part();
    assert!(
        per[SKIN].map(|x| x > 0.0).unwrap_or(false),
        "внешнее по коже обязано быть видно в разрезе по видам"
    );
    assert!(
        per[CORE].map(|x| x == 0.0).unwrap_or(false),
        "ядро чинилось только изнутри — его доля внешнего ноль"
    );
}
