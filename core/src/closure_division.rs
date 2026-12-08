//! # CW5: division by mass, with the damage inherited
//!
//! `closure_dyn.rs` answers whether an organisation sustains itself behind a
//! boundary it pays for. This module is the `CW5` step of
//! `research/closure-world/DESIGN.md` §10 — **division and inheritance** — in the
//! minimal form frozen in `docs/PREREG-CW5-DIVISION.md` (read that first: the
//! rule, the trigger mass, the viability criterion and the W1–W8 predictions are
//! frozen there, before any run).
//!
//! ## The niche this carrier exists for
//!
//! The literature search `G-006` (`docs/LITERATURE-GAPS.md`) found no model where
//! the price of a boundary is evaluated **under inherited damage** — the triple
//! intersection of damage inheritance, division, and a boundary price. The carrier
//! puts all three in one world: a world divides by mass, the child inherits the
//! parent's worn boundary bit-for-bit, and keeps paying the same per-unit boundary
//! price out of a halved flow.
//!
//! ## What division does, and what it refuses to do
//!
//! | rule | what it means | what forbids the opposite |
//! |---|---|---|
//! | organisation halves by mass | `parts`, `capacity`, `held`, `energy` are exactly halved; the pair holds exactly the parent's matter | [`Amount`] cannot hold a negative; halving a non-negative finite amount is exact in IEEE-754, so nothing is written off |
//! | damage is inherited | the child's `integrity` is the parent's `integrity`, bit-for-bit; the parts' fill fraction `parts/capacity` is preserved | a child born at `q = 1.0` would be the *reset control* — [`DivisionRule::inherits_damage`] names that arm, and W1 requires the two arms to differ |
//! | the boundary price carries over | `boundary_repair` is copied; the child pays the same price per 1.0 of integrity from a halved flow | halving the price would make division a discount, and the W1 discriminator would measure nothing |
//! | the bath is shared, not divided | each child receives a full copy of `env`, `env_energy`, `waste` and the full replenishment rates | halving the bath would make division a write-off of the environment; each world's ledger still closes (`start_mass` is the child's own state) |
//! | a dying organisation cannot divide | at least one non-viable child refuses the whole division, by name | division as a rescue would let a worn-out line buy generations for free |
//!
//! ## Division is off by default
//!
//! Nothing in [`crate::closure_dyn::World::step`] calls this module. The operator
//! only exists for a caller that asks for it by name; every world that never calls
//! [`divide`] moves bit-for-bit as before. That is what the K5 projection of the
//! prereg pins: the 26 numbers of `checks/cw2_arithmetic_replica.py` and the 20
//! golden `state_hash` values of `core/tests/cw2_vitality.rs` must not move.
//!
//! ## What this module does not claim
//!
//! No population dynamics with interaction, no selection, no competition for the
//! bath (each child gets its own full copy — the double counting is declared in
//! the prereg, §1.5). No claim that a lineage is alive, or closed. Viability is a
//! threshold read, not a judgement. The one-shot price of division (a new boundary
//! must be synthesized) is *not* in the model; the price the carrier studies is
//! the flow price the boundary already charges every step.

#![forbid(unsafe_code)]

use crate::closure_dyn::{Amount, Fraction, Setup, World};

/// Why a division did not happen. Named, so a report can say what stood in the way.
#[derive(Debug, Clone, PartialEq)]
pub enum Refusal {
    /// The trigger mass has not been reached: `mass < threshold`.
    UnderMass {
        /// The internal mass that was measured.
        mass: f64,
        /// The frozen trigger mass `M*`.
        threshold: f64,
    },
    /// The parent is not alive. Division of a corpse is refused: mitosis is a
    /// step in a life, not a way to book a death.
    ParentDead,
    /// At least one child would not be viable: a critical part would hold fewer
    /// than one working unit. The division names the part and the units it would
    /// have. The parent is left untouched.
    ChildNotViable {
        /// The part kind that falls below one working unit.
        part: usize,
        /// The units the child would have held.
        units: f64,
    },
    /// The parent's state cannot be turned into a child setup at all (a pool
    /// that is not a finite non-negative number, a part above its capacity).
    /// Unreachable for any world `World::new` built, but the operator fails
    /// closed rather than guessing.
    InconsistentSetup,
}

/// The division rule frozen in `docs/PREREG-CW5-DIVISION.md` §1.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct DivisionRule {
    /// `M*`: the internal mass (`parts + held`) at which division triggers.
    pub min_internal_mass: f64,
    /// Does the child inherit the parent's boundary integrity?
    ///
    /// `true` is the carrier arm: the worn boundary is inherited bit-for-bit.
    /// `false` is the **reset control** — "the child is born healthy" — the
    /// discriminating twin W1 is about, never the default. Building a control by
    /// flipping a named field keeps the two arms one line apart, which is what
    /// makes the comparison honest: everything else is the same code path.
    pub inherits_damage: bool,
}

impl DivisionRule {
    /// The carrier rule: division by mass with the damage inherited. `None` for a
    /// trigger mass that is not a finite positive number.
    pub fn new(min_internal_mass: f64) -> Option<Self> {
        if !min_internal_mass.is_finite() || min_internal_mass <= 0.0 {
            return None;
        }
        Some(Self {
            min_internal_mass,
            inherits_damage: true,
        })
    }

    /// The reset control: the same division, but the child is born healthy.
    /// Exists to make W1 falsifiable; a lineage run on this rule alone claims
    /// nothing about the carrier.
    pub fn reset_control(min_internal_mass: f64) -> Option<Self> {
        let mut r = Self::new(min_internal_mass)?;
        r.inherits_damage = false;
        Some(r)
    }
}

/// The internal mass the trigger reads: working part units plus held substrate.
///
/// The bath is deliberately excluded: the environment is shared (prereg §1.5), so
/// its mass cannot say when *this organisation* has enough to divide.
pub fn internal_mass(w: &World) -> f64 {
    let parts: f64 = w.parts.iter().map(|a| a.get()).sum();
    let held: f64 = w.held.iter().map(|a| a.get()).sum();
    parts + held
}

/// Should this world divide now, by the frozen rule?
///
/// A dead world never divides, whatever its mass: the trigger is a conjunction,
/// and the refusal paths of [`divide`] name which conjunct failed.
pub fn should_divide(w: &World, rule: &DivisionRule) -> bool {
    w.alive() && internal_mass(w) >= rule.min_internal_mass
}

/// One division: the parent becomes two children, and is gone.
///
/// The parent is only read (`&World`): if the division is refused, the parent is
/// untouched — a caller can check `state_hash()` before and after to see that a
/// refused division did not move the world. The two children are bit-identical
/// copies of each other: the parent's organisation halved, the bath copied whole,
/// the boundary integrity inherited (or reset, in the control), the boundary
/// price carried over unchanged.
pub fn divide(parent: &World, rule: &DivisionRule) -> Result<(World, World), Refusal> {
    if !parent.alive() {
        return Err(Refusal::ParentDead);
    }
    let mass = internal_mass(parent);
    if mass < rule.min_internal_mass {
        return Err(Refusal::UnderMass {
            mass,
            threshold: rule.min_internal_mass,
        });
    }
    // Viability is checked before anything is built: a critical part of the
    // child that holds less than one working unit names the part. This is the
    // frozen criterion (prereg §1.6): division cannot rescue a worn-out line.
    for (k, critical) in parent.critical.iter().enumerate() {
        let units = parent.parts[k].get() / 2.0;
        if *critical && units < 1.0 {
            return Err(Refusal::ChildNotViable { part: k, units });
        }
    }
    let build_child = || -> Option<World> {
        let mut s = Setup::empty(parent.env.len(), parent.parts.len());
        // The bath: shared, copied whole (prereg §1.5). Each child's ledger
        // closes on its own state; the pair double-counts the bath by
        // construction, which the prereg declares.
        s.env_substrate = parent.env.iter().map(|a| a.get()).collect();
        s.env_inflow = parent.env_inflow.clone();
        s.env_energy = parent.env_energy.get();
        s.energy_inflow = parent.energy_inflow;
        // The organisation: exactly half, by mass. Nothing is written off.
        s.parts = parent.parts.iter().map(|a| a.get() / 2.0).collect();
        s.capacity = parent.capacity.iter().map(|&c| c / 2.0).collect();
        s.critical = parent.critical.clone();
        s.reactions = parent.reactions.clone();
        s.uptake = parent.uptake.clone();
        s.leak = parent.leak.clone();
        s.energy_uptake = parent.energy_uptake;
        s.integrity_wear = parent.integrity_wear;
        s.part_wear = parent.part_wear.clone();
        // The boundary price carries over unchanged: the child pays the same
        // price per 1.0 of integrity from a halved flow.
        s.boundary_repair = parent.boundary_repair;
        s.initial_energy = parent.energy.get() / 2.0;
        // Held substrate and waste are runtime state, not setup: the child
        // organisation must open its books holding half of the parent's stock,
        // with the parent's waste in its copy of the bath. The constructor
        // opens the ledgers on the actual state, so the books close from step
        // one and W4 (the pair holds the parent's organisation) can pass.
        World::new_with_organisation(
            s,
            parent.held.iter().map(|x| x.get() / 2.0).collect(),
            parent.waste.get(),
        )
    };
    let mut a = build_child().ok_or(Refusal::InconsistentSetup)?;
    let mut b = build_child().ok_or(Refusal::InconsistentSetup)?;
    // The boundary is not repaired by division: the child inherits the parent's
    // integrity bit-for-bit. The reset control — and only the control — starts
    // the child's boundary fresh; W1 exists because the two arms must differ.
    let q = if rule.inherits_damage {
        parent.integrity
    } else {
        Fraction::full()
    };
    a.integrity = q;
    b.integrity = q;
    Ok((a, b))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A fresh two-part world cannot divide: its internal mass is below any
    /// positive trigger, and the refusal names the numbers.
    #[test]
    fn under_mass_refusal_names_both_numbers() {
        let mut s = Setup::empty(1, 2);
        s.parts = vec![4.0, 4.0];
        s.capacity = vec![4.0, 4.0];
        s.initial_energy = 1.0; // a world with an empty pool is not alive: it
        // would refuse as ParentDead (the first conjunct), not as UnderMass.
        let w = World::new(s).expect("consistent setup");
        let rule = DivisionRule::new(80.0).expect("valid rule");
        match divide(&w, &rule) {
            Err(Refusal::UnderMass { mass, threshold }) => {
                assert_eq!(mass, 8.0);
                assert_eq!(threshold, 80.0);
            }
            other => panic!("expected UnderMass, got {:?}", other),
        }
    }

    /// A dead parent refuses to divide, by name, and the refusal moves nothing.
    #[test]
    fn corpse_refuses_and_observer_sees_no_change() {
        let mut s = Setup::empty(1, 2);
        s.parts = vec![4.0, 4.0];
        s.capacity = vec![4.0, 4.0];
        s.critical = vec![true, true];
        s.integrity_wear = 0.1; // dead in 10 steps, no repair in this world
        let mut w = World::new(s).expect("consistent setup");
        for _ in 0..12 {
            w.step();
        }
        assert!(!w.alive());
        let before = w.state_hash();
        let rule = DivisionRule::new(1.0).expect("valid rule");
        match divide(&w, &rule) {
            Err(Refusal::ParentDead) => {}
            other => panic!("expected ParentDead, got {:?}", other),
        }
        assert_eq!(w.state_hash(), before, "a refused division moved the world");
    }
}
