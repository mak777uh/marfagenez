//! # PROD-NET-2: the same network, with the catalyst that decides everything left alone
//!
//! `production.rs` built the smallest network that makes what the boundary is made of,
//! and it died the same way in every arm: at step 81. The cause was measured, not
//! guessed — the part reaction R3 was catalysed by its own product, repair ate the whole
//! part stock every step, and after `produced_part = 0.0040` (two steps of R3) the
//! catalyst was gone for good. What killed that world was the washout of a catalyst, and
//! the price of integrity never got the chance to be the cause. See
//! `docs/FINDING-PROD-NET.md` for the numbers and `docs/PREREG-PROD-NET-2.md` for the
//! freeze that this module was written against.
//!
//! This module changes exactly one thing: **R3 is catalysed by its own substrate
//! `Comp2`, not by its own product `Part`**. Repair still spends a produced part as
//! matter and still pays energy for it, so integrity is still paid for twice; but eating
//! the part pool can no longer switch production off. Washout is impossible by
//! construction, not by lucky parameters.
//!
//! Two consequences make the arithmetic exact rather than approximate:
//!
//! * repair is restored to `p = min(part_rate, repair_rate, deficit, energy/price)`, so
//!   `Skin_{t+1} = (1-d)*Skin_t + p` holds step for step;
//! * the death step is a closed form (`p/d` stationary value, threshold `p* = d*q_min`),
//!   and the same threshold appears on two independent axes: production rate and the
//!   price of one unit of boundary.
//!
//! ## The order of a step (frozen before the code, `docs/PREREG-PROD-NET-2.md` §3)
//!
//! inflow → uptake → R1, R2, R3 → wear → **upkeep → repair** → counters.
//!
//! Upkeep before repair is the one order change against `production.rs`, named in the
//! prereg before any code existed: with repair first, an energy-limited repair takes
//! every available unit and the maintenance is silently left unpaid (energy pinned at
//! zero, books still closed). Paid first, existence is always paid, and the energy left
//! for integrity is exactly `inflow - maintenance - reaction costs` — which is what
//! makes the price threshold a formula (`e* = 100` for these constants).
//!
//! ## What this module does not claim
//!
//! Not life, not dynamic closure (that is a comparison between arms, made by the
//! caller), not `MassMaintaining` (`Definition 6` is a linear program; the Lean file
//! declares it and does not solve it). [`Net2::organization`] **mirrors** the Lean COT
//! predicates at support level; that the mirror agrees with Lean is plan item 2
//! (`net_diff`), not this file. One deterministic world, no noise: "same setup, same
//! trajectory" is a property.

#![forbid(unsafe_code)]

use crate::closure_dyn::{Amount, Violation};
use crate::production::{CotRxn, Organization, Reaction};

/// Environment food, mass 1 per unit.
pub const FOOD: usize = 0;
/// First assembled component, mass 2 per unit.
pub const COMP1: usize = 1;
/// Second assembled component, mass 4 per unit.
pub const COMP2: usize = 2;
/// The repair part, mass 4 per unit.
pub const PART: usize = 3;
/// The boundary's own matter, mass 4 per unit.
pub const SKIN: usize = 4;

/// Number of molecular kinds in the alphabet.
pub const SPECIES: usize = 5;

/// Mass of one unit of each kind. The reactor refuses any reaction that changes it.
pub const MASS: [f64; SPECIES] = [1.0, 2.0, 4.0, 4.0, 4.0];

/// Names, for reports. A number in a report without a name is a riddle.
pub const NAMES: [&str; SPECIES] = ["food", "comp1", "comp2", "part", "skin"];

/// Skin units that make a fully intact boundary.
pub const SKIN_FULL: f64 = 1.0;

/// Below this the boundary has fallen apart.
pub const Q_MIN: f64 = 0.2;

/// A "is there any of it" threshold for catalysis. Below one part in a trillion, a
/// catalyst is absent, not nearly present.
const EPS: f64 = 1e-12;

/// A relative shrink applied to every computed rate so that `take` never has to refuse a
/// request by one rounding step. Effect on any printed number: none.
const RATE_GUARD: f64 = 1e-12;

/// The world's settings. Every rate is per step; masses are per unit.
///
/// [`ProdNet2Rules::base`] has `enabled: false`: the feature is off unless a caller turns
/// it on, and a disabled [`Net2::step`] moves nothing (`state_hash` unmoved).
#[derive(Debug, Clone, PartialEq)]
pub struct ProdNet2Rules {
    /// Is the network running at all? `false` for every caller that did not ask.
    pub enabled: bool,
    /// Food entering the environment per step.
    pub food_inflow: f64,
    /// Food that can cross the boundary per step at most.
    pub uptake_max: f64,
    /// Energy entering the inside per step — the "stomach".
    pub energy_inflow: f64,
    /// Energy paid to exist, before anything is spent on integrity.
    pub maintenance: f64,
    /// Share of boundary matter lost each step.
    pub decay: f64,
    /// Below this share the boundary has fallen apart.
    pub q_min: f64,
    /// Most boundary restored per step.
    pub repair_rate: f64,
    /// **The price of integrity**: energy paid per one unit of boundary restored.
    ///
    /// The axis PROD-NET never got to test, because the world died of a washed-out
    /// catalyst first. `e* = (energy_inflow - maintenance)/(decay*q_min)` is the price at
    /// which the price alone kills.
    pub repair_price: f64,
    /// Throughput of the part reaction R3 — the network's bottleneck.
    pub part_rate: f64,
    /// Pool caps, one per kind. Growth is a different question, so it is forbidden.
    pub caps: [f64; SPECIES],
    /// What the inside holds at birth.
    pub initial: [f64; SPECIES],
    /// Food in the environment at birth.
    pub env_food: f64,
    /// Energy inside at birth.
    pub initial_energy: f64,
    /// Does R3 run? `false` is the knockout arm (PREREG-PROD-NET-2 arm B).
    pub part_production: bool,
    /// Does repair spend a part? `false` is the "skin supplied from outside" control
    /// (arm C): the boundary is replenished, so the decay constant alone cannot kill.
    pub repair_from_parts: bool,
    /// Boundary units supplied from outside per step. Counted as inflow; only used when
    /// `repair_from_parts` is `false`.
    pub skin_supply: f64,
}

impl ProdNet2Rules {
    /// The frozen world of `docs/PREREG-PROD-NET-2.md` §2, **off**.
    pub fn base() -> Self {
        Self {
            enabled: false,
            food_inflow: 2.0,
            uptake_max: 2.0,
            energy_inflow: 1.0,
            maintenance: 0.6,
            decay: 0.02,
            q_min: Q_MIN,
            repair_rate: 0.05,
            repair_price: 0.5,
            part_rate: 0.002,
            caps: [1.0, 0.1, 0.1, 0.1, SKIN_FULL],
            initial: [0.0, 0.05, 0.01, 0.0, SKIN_FULL],
            env_food: 2.0,
            initial_energy: 0.0,
            part_production: true,
            repair_from_parts: true,
            skin_supply: 0.05,
        }
    }

    /// The same frozen world, turned on.
    pub fn live() -> Self {
        Self {
            enabled: true,
            ..Self::base()
        }
    }

    /// The network's processes, in execution order: R1, R2, and R3 if it is intact.
    ///
    /// **The one change against `production.rs` is here**, in R3's `needs`: the part
    /// reaction is catalysed by its own substrate `Comp2`, not by its own product
    /// `Part`. That is what makes the washout impossible: repair can drain the part
    /// pool to zero every step and R3 still runs.
    fn reactions(&self) -> Option<Vec<Reaction>> {
        let mut v = Vec::new();
        v.push(Reaction::new(
            "assemble_comp1",
            vec![(FOOD, 2.0)],
            vec![(COMP1, 1.0)],
            vec![COMP1],
            0.05,
            0.02,
        )?);
        v.push(Reaction::new(
            "assemble_comp2",
            vec![(COMP1, 1.0), (FOOD, 2.0)],
            vec![(COMP2, 1.0)],
            vec![COMP1],
            0.05,
            0.02,
        )?);
        if self.part_production {
            v.push(Reaction::new(
                "make_part",
                vec![(COMP2, 1.0)],
                vec![(PART, 1.0)],
                vec![COMP2],
                0.10,
                self.part_rate,
            )?);
        }
        Some(v)
    }

    fn sane(&self) -> bool {
        let mut ok = true;
        for x in [
            self.food_inflow,
            self.uptake_max,
            self.energy_inflow,
            self.maintenance,
            self.decay,
            self.repair_rate,
            self.repair_price,
            self.part_rate,
            self.env_food,
            self.initial_energy,
            self.skin_supply,
        ] {
            ok &= x.is_finite() && x >= 0.0;
        }
        ok &= self.q_min.is_finite() && self.q_min > 0.0 && self.q_min < SKIN_FULL;
        ok &= self.decay > 0.0 && self.decay < 1.0;
        // A knockout builds no part reaction, but a rate of zero is not a rate.
        ok &= !self.part_production || self.part_rate > 0.0;
        for k in 0..SPECIES {
            ok &= self.caps[k].is_finite() && self.caps[k] >= 0.0;
            ok &= self.initial[k].is_finite() && self.initial[k] >= 0.0;
            ok &= self.initial[k] <= self.caps[k] + 1e-12;
        }
        ok
    }
}

/// What one step did. A summary, not a judgement.
#[derive(Debug, Clone, PartialEq)]
pub struct Net2Step {
    /// Step index after the step.
    pub step: usize,
    /// `false` when the feature is off and nothing moved.
    pub applied: bool,
    /// Food taken across the boundary this step.
    pub taken: f64,
    /// Reaction units run, per process id order of [`Net2::processes`].
    pub ran: Vec<(&'static str, f64)>,
    /// Boundary matter worn off this step.
    pub worn: f64,
    /// Boundary matter restored this step — by parts, or by the outside supplier.
    pub restored: f64,
    /// Boundary matter supplied from outside this step.
    pub supplied: f64,
    /// Energy spent this step, all purposes.
    pub energy_spent: f64,
    /// Integrity at the end of the step.
    pub integrity: f64,
    /// Part stock at the end of the step.
    pub parts: f64,
    /// Energy inside at the end of the step.
    pub energy: f64,
}

/// A token that the books closed. Only [`Net2::verify`] issues it.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct BooksClosed2 {
    residual: f64,
}

impl BooksClosed2 {
    /// The largest residual that was accepted, so a report prints a number instead of
    /// the word "closed".
    pub fn residual(self) -> f64 {
        self.residual
    }
}

/// The world: an environment, a boundary made of produced matter, and the network.
#[derive(Debug, Clone, PartialEq)]
pub struct Net2 {
    rules: ProdNet2Rules,
    processes: Vec<Reaction>,
    /// Food in the environment.
    pub env_food: Amount,
    /// Held matter, one pool per kind. `held[SKIN]` *is* the boundary.
    pub held: [Amount; SPECIES],
    /// Matter that left the organisation. Counted, never hidden.
    pub waste: Amount,
    /// Energy inside.
    pub energy: Amount,
    /// Energy spent over the run, all purposes.
    pub spent_energy: f64,
    /// Steps taken.
    pub step: usize,
    /// Part units produced over the run.
    pub produced_part: f64,
    /// Part units spent by repair over the run.
    pub repair_consumed_part: f64,
    /// Boundary units supplied from outside over the run.
    pub supplied_skin: f64,
    /// Boundary units restored over the run (by parts only).
    pub restored_total: f64,
    /// Boundary units worn over the run.
    pub worn_total: f64,
    /// Lowest energy seen, birth included.
    pub energy_min: f64,
    start_mass: f64,
    inflow_mass: f64,
    start_energy: f64,
    inflow_energy: f64,
}

impl Net2 {
    /// Build a world. `None` for a setup that is inconsistent as numbers, or whose
    /// network cannot be built without creating matter.
    pub fn new(rules: ProdNet2Rules) -> Option<Self> {
        if !rules.sane() {
            return None;
        }
        let processes = rules.reactions()?;
        let mut held = [Amount::zero(); SPECIES];
        for k in 0..SPECIES {
            held[k] = Amount::new(rules.initial[k])?;
        }
        let mut w = Self {
            processes,
            env_food: Amount::new(rules.env_food)?,
            held,
            waste: Amount::zero(),
            energy: Amount::new(rules.initial_energy)?,
            spent_energy: 0.0,
            step: 0,
            produced_part: 0.0,
            repair_consumed_part: 0.0,
            supplied_skin: 0.0,
            restored_total: 0.0,
            worn_total: 0.0,
            energy_min: f64::INFINITY,
            rules,
            start_mass: 0.0,
            inflow_mass: 0.0,
            start_energy: 0.0,
            inflow_energy: 0.0,
        };
        w.start_mass = w.mass_now();
        w.start_energy = w.energy_now();
        w.energy_min = w.energy.get();
        Some(w)
    }

    /// Is the feature on in this world?
    pub fn enabled(&self) -> bool {
        self.rules.enabled
    }

    /// The settings this world runs under.
    pub fn rules(&self) -> &ProdNet2Rules {
        &self.rules
    }

    /// The built network, in execution order.
    pub fn processes(&self) -> &[Reaction] {
        &self.processes
    }

    /// Boundary integrity: the boundary is the accumulated produced matter, so this is a
    /// *reading* of `held[SKIN]`, not a second state variable.
    pub fn integrity(&self) -> f64 {
        let q = self.held[SKIN].get() / SKIN_FULL;
        if q > 1.0 {
            1.0
        } else {
            q
        }
    }

    /// Has the boundary fallen apart?
    pub fn dead(&self) -> bool {
        self.integrity() <= self.rules.q_min
    }

    /// Is the boundary still there? A threshold statement, not "life".
    pub fn alive(&self) -> bool {
        !self.dead()
    }

    /// Total matter in the world: environment, held, waste.
    pub fn mass_now(&self) -> f64 {
        let mut m = self.env_food.get() * MASS[FOOD];
        for k in 0..SPECIES {
            m += self.held[k].get() * MASS[k];
        }
        m += self.waste.get();
        m
    }

    /// Total energy in the world, including what was spent.
    pub fn energy_now(&self) -> f64 {
        self.energy.get() + self.spent_energy
    }

    /// Matter that appeared or vanished outside explicit inflow.
    pub fn mass_residual(&self) -> f64 {
        self.mass_now() - (self.start_mass + self.inflow_mass)
    }

    /// Energy that appeared or vanished outside explicit inflow.
    pub fn energy_residual(&self) -> f64 {
        self.energy_now() - (self.start_energy + self.inflow_energy)
    }

    /// Part units produced over the run — the reading that showed PROD-NET's washout.
    pub fn produced_part(&self) -> f64 {
        self.produced_part
    }

    /// Part units spent by repair over the run.
    pub fn consumed_part(&self) -> f64 {
        self.repair_consumed_part
    }

    /// Part units the world was born with.
    pub fn initial_part(&self) -> f64 {
        self.rules.initial[PART]
    }

    /// Do the books close to `tol`? The only way to obtain [`BooksClosed2`].
    pub fn verify(&self, tol: f64) -> Result<BooksClosed2, Violation> {
        if !self.env_food.get().is_finite() {
            return Err(Violation::NotFinite { field: "env_food" });
        }
        for k in 0..SPECIES {
            if !self.held[k].get().is_finite() {
                return Err(Violation::NotFinite { field: NAMES[k] });
            }
        }
        if !self.waste.get().is_finite() {
            return Err(Violation::NotFinite { field: "waste" });
        }
        if !self.energy.get().is_finite() || !self.spent_energy.is_finite() {
            return Err(Violation::NotFinite { field: "energy" });
        }
        let mass = self.mass_residual();
        if mass.abs() > tol {
            return Err(Violation::Mass { residual: mass });
        }
        let energy = self.energy_residual();
        if energy.abs() > tol {
            return Err(Violation::Energy { residual: energy });
        }
        Ok(BooksClosed2 {
            residual: mass.abs().max(energy.abs()),
        })
    }

    /// A pure reading of the state. Borrows, so it cannot move the world.
    pub fn snapshot(&self) -> String {
        format!(
            "step={} env_food={:.12} held={:?} waste={:.12} energy={:.12} spent={:.12}",
            self.step,
            self.env_food.get(),
            self.held
                .iter()
                .map(|a| a.get())
                .collect::<Vec<_>>(),
            self.waste.get(),
            self.energy.get(),
            self.spent_energy
        )
    }

    /// FNV-1a over the bit patterns of everything that can move.
    ///
    /// A disabled world hashes the same before and after a step — that is how the
    /// "feature off moves nothing" gate is measured rather than promised.
    pub fn state_hash(&self) -> u64 {
        const OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
        const PRIME: u64 = 0x0000_0100_0000_01b3;
        let mut h = OFFSET;
        let mut mix = |x: u64| {
            h ^= x;
            h = h.wrapping_mul(PRIME);
        };
        mix(self.step as u64);
        mix(self.env_food.get().to_bits());
        for a in &self.held {
            mix(a.get().to_bits());
        }
        mix(self.waste.get().to_bits());
        mix(self.energy.get().to_bits());
        mix(self.spent_energy.to_bits());
        mix(self.supplied_skin.to_bits());
        mix(self.repair_consumed_part.to_bits());
        mix(self.produced_part.to_bits());
        h
    }

    /// How many reaction units this process can run right now: its own rate, its
    /// substrate, the room left in its product's pool, and what the energy can pay for.
    /// Zero when a catalyst is absent.
    fn units_possible(&self, r: &Reaction) -> f64 {
        for &k in &r.needs {
            if self.held[k].get() <= EPS {
                return 0.0;
            }
        }
        let mut u = r.max_units;
        for &(k, coeff) in &r.consumes {
            let have = self.held[k].get() / coeff;
            if have < u {
                u = have;
            }
        }
        for &(k, coeff) in &r.produces {
            let room = (self.rules.caps[k] - self.held[k].get()).max(0.0) / coeff;
            if room < u {
                u = room;
            }
        }
        if r.energy_cost > 0.0 {
            let afford = self.energy.get() / r.energy_cost;
            if afford < u {
                u = afford;
            }
        }
        if !u.is_finite() || u <= EPS {
            return 0.0;
        }
        u * (1.0 - RATE_GUARD)
    }

    /// Run one process. Returns the reaction units actually run.
    fn run(&mut self, idx: usize, rep: &mut Net2Step) -> f64 {
        let r = self.processes[idx].clone();
        let mut units = self.units_possible(&r);
        if units <= 0.0 {
            rep.ran.push((r.id, 0.0));
            return 0.0;
        }
        for &(k, coeff) in &r.consumes {
            let have = self.held[k].get();
            if coeff * units > have {
                units = have / coeff;
            }
        }
        if units <= 0.0 {
            rep.ran.push((r.id, 0.0));
            return 0.0;
        }
        let mut paid = 0.0;
        if r.energy_cost > 0.0 {
            paid = self.energy.take(r.energy_cost * units);
            self.spent_energy += paid;
            units = paid / r.energy_cost;
        }
        for &(k, coeff) in &r.consumes {
            self.held[k].take(coeff * units);
        }
        for &(k, coeff) in &r.produces {
            self.held[k].add(coeff * units);
        }
        if r.produces.iter().any(|&(k, _)| k == PART) {
            self.produced_part += units;
        }
        rep.energy_spent += paid;
        rep.ran.push((r.id, units));
        units
    }

    /// One step, in the order frozen by `docs/PREREG-PROD-NET-2.md` §3:
    /// inflow → uptake → processes → wear → upkeep → repair.
    pub fn step(&mut self) -> Net2Step {
        let mut rep = Net2Step {
            step: self.step,
            applied: false,
            taken: 0.0,
            ran: Vec::new(),
            worn: 0.0,
            restored: 0.0,
            supplied: 0.0,
            energy_spent: 0.0,
            integrity: self.integrity(),
            parts: self.held[PART].get(),
            energy: self.energy.get(),
        };
        if !self.rules.enabled {
            // Off by default means off: not "runs cheaply", but moves nothing.
            return rep;
        }
        rep.applied = true;

        // 1. Inflow: food into the environment, energy into the inside.
        self.env_food.add(self.rules.food_inflow);
        self.inflow_mass += self.rules.food_inflow * MASS[FOOD];
        self.energy.add(self.rules.energy_inflow);
        self.inflow_energy += self.rules.energy_inflow;

        // 2. Uptake across the boundary, bounded by the pool's room.
        let room = (self.rules.caps[FOOD] - self.held[FOOD].get()).max(0.0);
        let want = self.rules.uptake_max.min(room).min(self.env_food.get());
        let taken = self.env_food.take(want);
        self.held[FOOD].add(taken);
        rep.taken = taken;

        // 3. The network, in order.
        for idx in 0..self.processes.len() {
            self.run(idx, &mut rep);
        }

        // 4. Wear: boundary matter leaves for waste. Counted, not excused.
        let want = self.held[SKIN].get() * self.rules.decay;
        let worn = self.held[SKIN].take(want);
        self.waste.add(worn * MASS[SKIN]);
        self.worn_total += worn;
        rep.worn = worn;

        // 5. Upkeep: energy paid to exist, **before** integrity is paid for. With repair
        // first, an energy-limited repair would eat everything and leave the maintenance
        // silently unpaid; here existence is always paid while inflow exceeds it.
        let paid = self.energy.take(self.rules.maintenance);
        self.spent_energy += paid;
        rep.energy_spent += paid;

        // 6. Repair: a produced part becomes boundary at a price, or an outside supplier
        // fills the deficit.
        let deficit = (SKIN_FULL - self.held[SKIN].get()).max(0.0);
        if self.rules.repair_from_parts {
            let mut units = self.rules.repair_rate.min(deficit).min(self.held[PART].get());
            if self.rules.repair_price > 0.0 {
                units = units.min(self.energy.get() / self.rules.repair_price);
            }
            if units > EPS {
                let got = self.held[PART].take(units);
                self.held[SKIN].add(got);
                self.repair_consumed_part += got;
                let paid = self.energy.take(self.rules.repair_price * got);
                self.spent_energy += paid;
                self.restored_total += got;
                rep.restored = got;
                rep.energy_spent += paid;
            }
        } else {
            let units = self.rules.skin_supply.min(deficit);
            if units > EPS {
                self.held[SKIN].add(units);
                self.inflow_mass += units * MASS[SKIN];
                self.supplied_skin += units;
                self.restored_total += units;
                rep.restored = units;
                rep.supplied = units;
            }
        }

        self.step += 1;
        rep.step = self.step;
        rep.integrity = self.integrity();
        rep.parts = self.held[PART].get();
        rep.energy = self.energy.get();
        if self.energy.get() < self.energy_min {
            self.energy_min = self.energy.get();
        }
        rep
    }

    /// The network as COT sees it: reactions over a set of molecule kinds, with the
    /// environment's inflow as a reaction with no inputs (Dittrich's convention) and
    /// wear as a reaction with no outputs.
    pub fn net_view(&self) -> Vec<CotRxn> {
        let mut v = vec![CotRxn {
            id: "food_inflow",
            inputs: Vec::new(),
            outputs: vec![FOOD],
            catalysts: Vec::new(),
        }];
        for r in &self.processes {
            let mut inputs = Vec::new();
            for &(k, coeff) in &r.consumes {
                for _ in 0..(coeff as usize).max(1) {
                    inputs.push(k);
                }
            }
            let mut outputs = Vec::new();
            for &(k, coeff) in &r.produces {
                for _ in 0..(coeff as usize).max(1) {
                    outputs.push(k);
                }
            }
            v.push(CotRxn {
                id: r.id,
                inputs,
                outputs,
                catalysts: r.needs.clone(),
            });
        }
        if self.rules.repair_from_parts {
            v.push(CotRxn {
                id: "repair",
                inputs: vec![PART],
                outputs: vec![SKIN],
                catalysts: vec![SKIN],
            });
        } else {
            v.push(CotRxn {
                id: "skin_supply",
                inputs: Vec::new(),
                outputs: vec![SKIN],
                catalysts: Vec::new(),
            });
        }
        v.push(CotRxn {
            id: "wear",
            inputs: vec![SKIN],
            outputs: Vec::new(),
            catalysts: Vec::new(),
        });
        v
    }

    /// `Organization N C` over the whole alphabet: is this network closed and
    /// self-maintaining in the sense of `laws/Medium/Organization.lean`?
    ///
    /// The verdict is **the same as PROD-NET's** on purpose: the change that decides
    /// whether the world dies (which molecule catalyses R3) is invisible to these
    /// predicates, and that blindness is a measured result, not an oversight.
    pub fn organization(&self) -> Organization {
        let all: Vec<usize> = (0..SPECIES).collect();
        self.organization_of(&all)
    }

    /// `Organization N C` for a named carrier `C`. Multiplicities are ignored, exactly as
    /// in the Lean file.
    pub fn organization_of(&self, carrier: &[usize]) -> Organization {
        let net = self.net_view();
        let in_c = |m: usize| carrier.contains(&m);
        let enabled: Vec<&CotRxn> = net
            .iter()
            .filter(|r| {
                r.inputs.iter().all(|&m| in_c(m)) && r.catalysts.iter().all(|&m| in_c(m))
            })
            .collect();
        let closed = enabled.iter().all(|r| r.outputs.iter().all(|&m| in_c(m)));
        let self_maintaining = carrier.iter().all(|&m| {
            let used = enabled.iter().any(|r| r.inputs.contains(&m));
            let produced = enabled.iter().any(|r| r.outputs.contains(&m));
            !used || produced
        });
        Organization {
            closed,
            self_maintaining,
        }
    }
}

#[cfg(test)]
mod probes {
    use super::*;
    use crate::production::MASS as MASS_1;

    #[test]
    fn the_two_networks_agree_on_the_mass_ladder() {
        // The reactor refuses matter from nothing; the ladder is shared so a change in
        // one module cannot leave the other measuring a different world.
        assert_eq!(MASS, MASS_1, "mass ladder drifted between the two networks");
        assert_eq!(SKIN_FULL, crate::production::SKIN_FULL);
        assert_eq!(Q_MIN, crate::production::Q_MIN);
    }

    #[test]
    fn a_reaction_that_would_make_matter_cannot_be_built() {
        // 2 food (mass 2) → 1 comp2 (mass 4): matter from nothing.
        assert!(Reaction::new(
            "bad",
            vec![(FOOD, 2.0)],
            vec![(COMP2, 1.0)],
            Vec::new(),
            0.0,
            1.0
        )
        .is_none());
        // The part reaction balances: 4 = 4.
        assert!(Reaction::new(
            "make_part",
            vec![(COMP2, 1.0)],
            vec![(PART, 1.0)],
            vec![COMP2],
            0.10,
            0.002
        )
        .is_some());
    }

    #[test]
    fn the_feature_is_off_by_default_and_a_disabled_step_moves_nothing() {
        let rules = ProdNet2Rules::base();
        assert!(!rules.enabled, "the base rules must be disabled");
        let mut net = Net2::new(rules).expect("base world builds");
        let before = net.state_hash();
        let rep = net.step();
        assert!(!rep.applied);
        assert_eq!(net.state_hash(), before, "a disabled step moved the world");
    }

    #[test]
    fn the_part_reaction_is_catalysed_by_its_substrate_not_by_its_product() {
        // This one assertion is the whole difference between PROD-NET and PROD-NET-2.
        let net = Net2::new(ProdNet2Rules::live()).expect("the live world builds");
        let r3 = net
            .processes()
            .iter()
            .find(|r| r.id == "make_part")
            .expect("the part reaction is built");
        assert_eq!(r3.needs, vec![COMP2], "R3 must be catalysed by comp2");
        assert!(
            !r3.needs.contains(&PART),
            "R3 must not be catalysed by its own product, or repair washes it out"
        );
    }
}
