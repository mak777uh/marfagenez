//! # CW2: finite flows and energy across a boundary, with restoration
//!
//! `closure.rs` answers a **structural** question about a static network. This
//! module is the next step of `research/closure-world/DESIGN.md`: `CW2` — finite
//! substrate pools, energy, uptake and leakage across a boundary, a deterministic
//! step order — together with the part of `CW3` the causal tests need: parts wear
//! out and are restored **from inside**, at a cost, by processes that need the
//! other parts to work.
//!
//! ## The world
//!
//! Two sides. The **environment** holds finite pools. The **organisation** holds
//! the same material behind a boundary. Matter crosses only through named flows:
//! `uptake`, `leak`, and explicit `inflow` into the environment. Energy crosses the
//! same way and is spent on restoration; what is spent is still counted, so the
//! books close.
//!
//! Inside, each process turns held substrate into units of one part, up to the
//! part's capacity, and needs other parts to be working. Wear takes units out of
//! the parts and puts the matter into waste — a worn unit is matter that left the
//! organisation, not a hidden pool. Restoration is therefore never free and never
//! instant: it costs substrate, it costs energy, and it runs at most `max_units`
//! per step.
//!
//! ## There is no growth here, on purpose
//!
//! Every part has a **capacity** in the setup, and a process cannot push a part
//! above it. `DESIGN.md` `§10` puts growth, division and inheritance in `CW5`,
//! after the causal tests: with growth switched on, a system can look
//! self-maintaining while it is only getting bigger. The cap is a property of the
//! world being modelled (this organisation has this many units of skin), not a
//! knob tuned until a plot looked right — and the tests check that the cap binds.
//!
//! ## The step order, fixed here and nowhere else
//!
//! 1. external inflow into the environment, counted in the ledger at entry;
//! 2. exchange: uptake and leakage, both scaled by boundary integrity;
//! 3. processes, in index order;
//! 4. wear: parts to waste, boundary integrity down;
//! 5. boundary repair, paid from the internal flow — only if the world has one
//!    ([`BoundaryRepair`]); a world without it wears its constraint away, which
//!    is the H1-refuting baseline of `DC-02`;
//! 6. viability is *read*, never enforced — dying is the caller's observation.
//!
//! ## The errors this module makes unrepresentable
//!
//! | error | how it would look | what forbids it here |
//! |---|---|---|
//! | negative pool | restoration "borrows" substrate | [`Amount`] cannot hold a negative; `take` returns only what is there |
//! | mass from nothing | a process whose product weighs more than its input | [`Reaction::new`] returns `None` unless substrate mass equals part mass |
//! | mass into nothing | a cost paid from a pool nobody counted | substrate spent on restoration goes to [`World::waste`]; [`World::verify`] sees it |
//! | energy from nothing | restoration paid by a pool that was never filled | the energy ledger: `env + internal + spent = initial + inflow` |
//! | infinite reservoir | uptake that never depletes | uptake is `min(pool, rate)` on an [`Amount`] |
//! | growth mistaken for maintenance | parts quietly multiplying | parts are capped by [`Setup::capacity`], and a test shows the cap binds |
//! | rescue counted as repair | "it recovered" though the part came from outside | [`World::supplied_external`] is separate, and rescue never touches [`World::restored_internal`] |
//! | an observer that steers | diagnostics changing the trajectory | [`World::snapshot`] takes `&self`; the hash is computed, not stored |
//! | closure claimed from structure | "self-sustaining" read off a graph | nothing here reports closure: it reports flows, wear and restoration counts |
//!
//! ## What this module does not claim
//!
//! No death rule here is called "life". [`World::alive`] is a threshold statement
//! (`DESIGN.md` `§1`, *persistence*), and the module says so: it is not structural
//! closure and not dynamic closure. Dynamic closure is a comparison **between
//! arms** — the same world with exchange on and off, with a process knocked out
//! and intact — and that comparison belongs to the caller. Wear is a rate, not a
//! draw, so there is no seed and "same setup, same trajectory" is a property
//! rather than a hope; stochastic failure is a later arm.

#![forbid(unsafe_code)]

/// A quantity that cannot be negative and cannot be NaN or infinite.
///
/// Built only by [`Amount::new`], so a pool that went negative is not a state
/// this module can hold: `take` returns what is there and leaves zero.
#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
pub struct Amount(f64);

impl Amount {
    /// `None` for a negative, NaN or infinite value.
    pub fn new(x: f64) -> Option<Self> {
        if x.is_finite() && x >= 0.0 {
            Some(Self(x))
        } else {
            None
        }
    }

    /// Zero.
    pub fn zero() -> Self {
        Self(0.0)
    }

    /// The value.
    pub fn get(self) -> f64 {
        self.0
    }

    /// Add, ignoring a non-finite operand: a silent NaN would poison the ledger.
    pub fn add(&mut self, x: f64) {
        if x.is_finite() && x > 0.0 {
            self.0 += x;
        }
    }

    /// Take up to `want`; returns what was actually available.
    ///
    /// The only way material leaves a pool, and it cannot overdraw.
    pub fn take(&mut self, want: f64) -> f64 {
        if !want.is_finite() || want <= 0.0 {
            return 0.0;
        }
        let got = if want < self.0 { want } else { self.0 };
        self.0 -= got;
        got
    }
}

/// A number in `[0, 1]` — boundary integrity, and the shares derived from it.
#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
pub struct Fraction(f64);

impl Fraction {
    /// `None` outside `[0, 1]` and for NaN.
    pub fn new(x: f64) -> Option<Self> {
        if x.is_finite() && (0.0..=1.0).contains(&x) {
            Some(Self(x))
        } else {
            None
        }
    }

    /// Fully intact.
    pub fn full() -> Self {
        Self(1.0)
    }

    /// The value.
    pub fn get(self) -> f64 {
        self.0
    }

    /// Reduce by a non-negative rate, never below zero.
    pub fn wear(&mut self, rate: f64) {
        if rate.is_finite() && rate > 0.0 {
            let left = self.0 - rate;
            self.0 = if left > 0.0 { left } else { 0.0 };
        }
    }

    /// Raise by a non-negative amount, never above one.
    ///
    /// This is restoration of a *constraint*: the boundary does not grow past
    /// intact, and the amount restored is what was paid for, not what is wanted.
    pub fn restore(&mut self, delta: f64) {
        if delta.is_finite() && delta > 0.0 {
            let up = self.0 + delta;
            self.0 = if up < 1.0 { up } else { 1.0 };
        }
    }
}

/// One unit of a part weighs this much. Part mass is what makes the substrate
/// ledger closable: substrate leaves one pool and appears in `parts`.
pub const PART_MASS: f64 = 1.0;

/// A process: held substrate in, part units out, energy spent, working parts needed.
///
/// Construction is the mass test. A process whose products weigh more than its
/// inputs cannot be built, which is `DESIGN.md` `§3` invariant 1 enforced by the
/// type rather than by a runtime assertion someone may delete.
#[derive(Debug, Clone, PartialEq)]
pub struct Reaction {
    /// Stable name, used in reports.
    pub id: String,
    /// `(substrate kind, units per reaction unit)`.
    pub consumes: Vec<(usize, f64)>,
    /// `(part kind, units produced per reaction unit)`.
    pub produces: Vec<(usize, f64)>,
    /// Parts that must have at least one working unit for the process to run.
    /// Catalytic: needed, not consumed.
    pub needs_working: Vec<usize>,
    /// Energy spent per reaction unit.
    pub energy_cost: f64,
    /// Upper bound on reaction units per step — the restoration rate.
    pub max_units: f64,
    /// Does the process draw on material that only exchange can bring in? Such a
    /// process stops when exchange is off, which is what makes the arms differ
    /// for a named reason rather than by accident.
    pub requires_exchange: bool,
    /// True only for [`Reaction::sink`]: a process that pays and produces
    /// nothing. It exists so a sham arm can cost exactly what the real arm
    /// costs; `new` refuses to build one, and a sink never appears as a
    /// producer of anything.
    pub is_sink: bool,
}

impl Reaction {
    /// Build a process, or `None` when it would create mass.
    ///
    /// Mass balance is per reaction unit: the mass of substrate consumed must
    /// equal the mass of parts produced. Energy is accounted separately by the
    /// ledger, so it is not part of this test.
    pub fn new(
        id: impl Into<String>,
        consumes: Vec<(usize, f64)>,
        produces: Vec<(usize, f64)>,
        needs_working: Vec<usize>,
        energy_cost: f64,
        max_units: f64,
        requires_exchange: bool,
    ) -> Option<Self> {
        if !energy_cost.is_finite() || energy_cost < 0.0 {
            return None;
        }
        if !max_units.is_finite() || max_units <= 0.0 {
            return None;
        }
        if produces.is_empty() {
            return None;
        }
        let mut input_mass = 0.0;
        for &(_, coeff) in &consumes {
            if !coeff.is_finite() || coeff <= 0.0 {
                return None;
            }
            input_mass += coeff;
        }
        let mut output_mass = 0.0;
        for &(_, coeff) in &produces {
            if !coeff.is_finite() || coeff <= 0.0 {
                return None;
            }
            output_mass += coeff * PART_MASS;
        }
        // Exact equality is not the test -- 1e-12 relative is. A process off by a
        // rounding step is fine; one off by a factor is not.
        if (input_mass - output_mass).abs() > 1e-12 * output_mass.max(1.0) {
            return None;
        }
        Some(Self {
            id: id.into(),
            consumes,
            produces,
            needs_working,
            energy_cost,
            max_units,
            requires_exchange,
            is_sink: false,
        })
    }

    /// A sham arm: pays the same substrate and energy as a real process and
    /// produces nothing, by construction.
    ///
    /// This is the control `DESIGN.md` `§6` demands and `DC-02` (H3) freezes:
    /// the sham arm must differ from the active one in exactly one thing — the
    /// component is reproduced or not — while the price is paid either way. The
    /// substrate a sink consumes goes to waste, where the ledger sees it; a sink
    /// is never a producer and must not be used as one.
    pub fn sink(
        id: impl Into<String>,
        consumes: Vec<(usize, f64)>,
        energy_cost: f64,
        max_units: f64,
        requires_exchange: bool,
    ) -> Option<Self> {
        if !energy_cost.is_finite() || energy_cost < 0.0 {
            return None;
        }
        if !max_units.is_finite() || max_units <= 0.0 {
            return None;
        }
        if consumes.is_empty() {
            return None;
        }
        for &(_, coeff) in &consumes {
            if !coeff.is_finite() || coeff <= 0.0 {
                return None;
            }
        }
        Some(Self {
            id: id.into(),
            consumes,
            produces: Vec::new(),
            needs_working: Vec::new(),
            energy_cost,
            max_units,
            requires_exchange,
            is_sink: true,
        })
    }
}

/// Repair of the boundary: how much integrity per step, paid in what.
///
/// The boundary is a *constraint* (`DC-02` H3): restoring it is what lets every
/// other process keep running, so its price belongs in the books like any other
/// price. Units are explicit: `rate` is integrity per step; `energy_per_unit`
/// and `substrate_per_unit` are paid **per 1.0 of integrity**, so a step that
/// restores `Δq` costs `Δq · energy_per_unit` energy and `Δq · substrate_per_unit`
/// substrate.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct BoundaryRepair {
    /// Integrity restored per step at most. Zero means "no repair at all".
    pub rate: f64,
    /// Energy per 1.0 of integrity — the price the discriminating threshold is
    /// about.
    pub energy_per_unit: f64,
    /// Held substrate kind spent on repair.
    pub substrate_kind: usize,
    /// Held substrate units per 1.0 of integrity.
    pub substrate_per_unit: f64,
    /// Is the repair paid from **this step's flow** rather than from the stored
    /// pool? The two worlds answer the threshold question differently, and that
    /// difference is a result, not a nuisance: with a stored pool any price
    /// eventually becomes affordable and the threshold disappears, so a world
    /// that claims a price threshold must say where its surplus goes.
    pub pays_from_flow: bool,
    /// Does the payment actually restore the boundary? `false` is the **open
    /// chain** arm (DESIGN §6, PREREG-CW2-ARMS): the repair keeps its kinetics
    /// and its price — the deficit, the rate, the flow bound, the substrate to
    /// waste, the energy to `spent` — but the integrity is not restored. The
    /// arm names what the price alone does not buy: the closing link.
    pub restores: bool,
    /// Is the repair paid by an **external payer** out of the environment
    /// store? `true` is the external-maintenance arm (DESIGN §6 arm A,
    /// PREREG-CW2-ARMS): the kinetics and the price are unchanged, but the
    /// payment comes from the environment store — the internal pool and the
    /// internal flow never pay. The dq budget is then bounded only by the
    /// rate, the deficit and the held substrate; the external payer is
    /// assumed unbounded.
    pub pays_externally: bool,
}

impl BoundaryRepair {
    /// A repair setting; `None` for a negative or non-finite value.
    pub fn new(
        rate: f64,
        energy_per_unit: f64,
        substrate_kind: usize,
        substrate_per_unit: f64,
    ) -> Option<Self> {
        let ok = |x: f64| x.is_finite() && x >= 0.0;
        if !ok(rate) || !ok(energy_per_unit) || !ok(substrate_per_unit) {
            return None;
        }
        Some(Self {
            rate,
            energy_per_unit,
            substrate_kind,
            substrate_per_unit,
            pays_from_flow: false,
            restores: true,
            pays_externally: false,
        })
    }
}

/// Capacity dynamics of the repair system itself (`I-018`,
/// `laws/Medium/RepairCapacity.lean`): the repair the world "just has" gets a
/// carrier that is itself a state, relaxed toward `c0` and suppressed by the
/// damage load it repairs. `None` in [`Setup`] keeps the old world bit-for-bit.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct CapacityRules {
    /// Capacity the repair system relaxes toward when unloaded.
    pub c0: f64,
    /// Relaxation time of capacity.
    pub tau: f64,
    /// Suppression of capacity by the damage load `D = 1 - q` (I-018). The
    /// carrier is DECLARED here, not derived: the boundary's damage is what
    /// suppresses the repair, and only `gamma = 0` (no suppression) is checked
    /// against the old behaviour; why exactly `D` is a separate question.
    pub gamma: f64,
    /// Repair per step per unit of capacity.
    pub repair_scale: f64,
    /// The boundary floor the repair must be able to hold.
    pub q_min: f64,
}

impl CapacityRules {
    /// A valid set: positive `tau` and `repair_scale`, finite non-negative
    /// `c0` and `gamma`, positive `q_min`.
    pub fn valid(&self) -> bool {
        self.tau.is_finite() && self.tau > 0.0
            && self.repair_scale.is_finite() && self.repair_scale > 0.0
            && self.c0.is_finite() && self.c0 >= 0.0
            && self.gamma.is_finite() && self.gamma >= 0.0
            && self.q_min.is_finite() && self.q_min > 0.0
    }

    /// The derived collapse floor of `repair_capacity_floor_iff`
    /// (`laws/Medium/CompartmentDiscrete.lean`): the capacity below which the
    /// repair system can no longer hold the boundary at `q_min`. `decay` is
    /// the boundary loss per step of THIS world (`Setup::integrity_wear`).
    ///
    /// P-121: the floor of the aging instruments was a bare literal `0.0002`
    /// (`exp_dq4/5/6`, `exp_wear_*`, `organ*`). The literal stays in those
    /// exp instruments; the CW architecture takes the floor as a VALUE. With
    /// the default parameters the formula evaluates to that literal
    /// bit-for-bit — see `cw2_repair_floor::derived_floor_is_the_literal`.
    pub fn repair_floor(&self, decay: f64) -> f64 {
        repair_capacity_floor(decay, self.q_min, self.repair_scale)
    }
}

/// The derived repair-capacity floor (`repair_capacity_floor_iff`,
/// `laws/Medium/CompartmentDiscrete.lean`): the capacity below which the
/// repair system can no longer hold the boundary at `q_min`.
pub fn repair_capacity_floor(decay: f64, q_min: f64, repair_scale: f64) -> f64 {
    decay * q_min / repair_scale
}

/// Everything the world needs before the first step.
///
/// Split from [`World`] so two arms cannot differ in the setup by accident: both
/// take the same `Setup`, and only the intervention fields of `World` differ.
#[derive(Debug, Clone, PartialEq)]
pub struct Setup {
    /// Environment substrate pools, one per substrate kind.
    pub env_substrate: Vec<f64>,
    /// Explicit replenishment per step, same length. The only external source of matter.
    pub env_inflow: Vec<f64>,
    /// Environment energy pool.
    pub env_energy: f64,
    /// Explicit energy replenishment per step.
    pub energy_inflow: f64,
    /// Substrate uptake per step per kind, before the integrity factor.
    pub uptake: Vec<f64>,
    /// Leakage share of held substrate per step, back to the environment.
    pub leak: Vec<f64>,
    /// Energy taken per step, before the integrity factor.
    pub energy_uptake: f64,
    /// Boundary integrity lost per step.
    pub integrity_wear: f64,
    /// Part units lost per step per kind, as a share of the working units.
    pub part_wear: Vec<f64>,
    /// Initial working part units per kind.
    pub parts: Vec<f64>,
    /// Most working units this part can hold. Growth is `CW5`, so this binds.
    pub capacity: Vec<f64>,
    /// Which parts the organisation cannot do without.
    pub critical: Vec<bool>,
    /// Processes, in execution order.
    pub reactions: Vec<Reaction>,
    /// Boundary repair, if this world repairs its own constraint. `None` is the
    /// world whose boundary only wears — the H1-refuting baseline.
    pub boundary_repair: Option<BoundaryRepair>,
    /// Initial stock of the internal energy pool. Zero everywhere the world
    /// starts from nothing; a positive stock is how the no-overpay world of
    /// PREREG-CW2-ARMS separates "pool empty at step end" from "pool was
    /// empty to begin with" — the choice the boundary finding named open.
    pub initial_energy: f64,
    /// Capacity dynamics of the repair system itself, if this world carries
    /// one (`None` is every world built before S3-COUPLING: the repair rate is
    /// then the bare constant it always was, bit-for-bit).
    pub capacity_rules: Option<CapacityRules>,
}

impl Setup {
    /// A setup with every pool empty and nothing wearing.
    ///
    /// Used by the tests to build an arm by changing one thing at a time.
    pub fn empty(substrate_kinds: usize, part_kinds: usize) -> Self {
        Self {
            env_substrate: vec![0.0; substrate_kinds],
            env_inflow: vec![0.0; substrate_kinds],
            env_energy: 0.0,
            energy_inflow: 0.0,
            uptake: vec![0.0; substrate_kinds],
            leak: vec![0.0; substrate_kinds],
            energy_uptake: 0.0,
            integrity_wear: 0.0,
            part_wear: vec![0.0; part_kinds],
            parts: vec![0.0; part_kinds],
            capacity: vec![0.0; part_kinds],
            critical: vec![false; part_kinds],
            reactions: Vec::new(),
            boundary_repair: None,
            initial_energy: 0.0,
            capacity_rules: None,
        }
    }
}

/// Why the books do not close.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Violation {
    /// Matter does not close: `env + held + waste + parts` moved on its own.
    Mass { residual: f64 },
    /// Energy does not close: `env + internal + spent` moved on its own.
    Energy { residual: f64 },
    /// A pool holds a value that is not a finite non-negative number.
    NotFinite { field: &'static str },
}

/// A token that the books closed to the requested tolerance.
///
/// Only [`World::verify`] issues it and it has no public constructor, so a report
/// saying "conservation holds" can only be written by a run that checked it.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Closed {
    residual: f64,
}

impl Closed {
    /// The residual that was accepted. A report can print this number instead of
    /// saying "closed" with nothing behind it.
    pub fn residual(self) -> f64 {
        self.residual
    }
}

/// What one step did. A summary, not a judgement.
#[derive(Debug, Clone, PartialEq)]
pub struct StepReport {
    /// Step index after the step.
    pub step: usize,
    /// Substrate taken from the environment, per kind.
    pub taken: Vec<f64>,
    /// Substrate leaked back, per kind.
    pub leaked: Vec<f64>,
    /// Energy taken.
    pub energy_taken: f64,
    /// Energy spent on restoration.
    pub energy_spent: f64,
    /// Part units produced, per kind.
    pub produced: Vec<f64>,
    /// Part units worn out, per kind.
    pub worn: Vec<f64>,
    /// Integrity at the end of the step.
    pub integrity: f64,
    /// Boundary integrity restored THIS step by the internal-budget repair
    /// (the integrity repair itself). Excluded: external supply
    /// ([`World::supplied_external`]) and the external payer's payment
    /// (`pays_externally`) — neither is the world's own repair
    /// (PREREG-CW2-VITALITY, the carrier line).
    pub internal_restored: f64,
    /// Boundary integrity actually lost this step, clamped by what was there
    /// (`min(integrity_wear, integrity before wear)`) — wear never goes below zero.
    pub worn_boundary: f64,
    /// The second vitality verdict (PREREG-CW2-VITALITY): [`World::alive`]
    /// AND the internal repair covered the actual wear this step.
    pub functional: bool,
    /// Capacity of the repair system after this step (S3-COUPLING; 0.0 when
    /// the world carries no `CapacityRules`). A readout, not a death: the
    /// collapse verdict is `repair_capacity <= capacity_floor`, read, not
    /// enforced (the S1b lesson: changing death breaks old expectations).
    /// Not in `state_hash` (Q-048 projection) — the identity of a world with
    /// active capacity is NOT covered by the hash (a recorded limitation).
    pub repair_capacity: f64,
    /// The derived collapse floor `decay*q_min/repair_scale` for this world's
    /// parameters (0.0 when the world carries no `CapacityRules`).
    pub capacity_floor: f64,
}

/// The world: an environment, a boundary, and the inside.
#[derive(Debug, Clone, PartialEq)]
pub struct World {
    /// Environment substrate pools.
    pub env: Vec<Amount>,
    /// Explicit replenishment of the environment per step, per kind.
    pub env_inflow: Vec<f64>,
    /// Environment energy pool.
    pub env_energy: Amount,
    /// Explicit replenishment of environment energy per step.
    pub energy_inflow: f64,
    /// Held substrate, behind the boundary.
    pub held: Vec<Amount>,
    /// Internal energy.
    pub energy: Amount,
    /// Waste: matter that left the organisation. Counted in the mass ledger.
    pub waste: Amount,
    /// Boundary integrity.
    pub integrity: Fraction,
    /// Working part units.
    pub parts: Vec<Amount>,
    /// The most working units each part can hold.
    pub capacity: Vec<f64>,
    /// Substrate taken per step per kind, before the integrity factor.
    pub uptake: Vec<f64>,
    /// Leak share of held substrate per step.
    pub leak: Vec<f64>,
    /// Energy taken per step, before the integrity factor.
    pub energy_uptake: f64,
    /// Integrity lost per step.
    pub integrity_wear: f64,
    /// Part units lost per step, as a share of working units.
    pub part_wear: Vec<f64>,
    /// Which parts are critical.
    pub critical: Vec<bool>,
    /// Processes in execution order.
    pub reactions: Vec<Reaction>,
    /// Boundary repair, if this world repairs its own constraint.
    pub boundary_repair: Option<BoundaryRepair>,
    /// Capacity dynamics of the repair system itself, if this world carries
    /// one. `None` is every world built before S3-COUPLING: the repair rate is
    /// then the bare constant it always was, bit-for-bit.
    pub capacity_rules: Option<CapacityRules>,
    /// Current capacity of the repair system (`I-018` state). Only meaningful
    /// with `capacity_rules: Some`. NOT in `state_hash` (PREREG-CW2-REPAIRFLOOR,
    /// projection Q-048: hashes of existing runs must not move) — the identity
    /// of a world with active capacity is therefore NOT covered by the hash;
    /// that is a recorded limitation, not a claim.
    pub repair_capacity: f64,
    /// Knockout: one process index that does not run. `None` is the intact arm.
    pub knockout: Option<usize>,
    /// Exchange off: uptake, energy uptake and leakage through the boundary stop.
    pub exchange_off: bool,
    /// Part units restored from inside, per kind. Lifetime total.
    pub restored_internal: Vec<f64>,
    /// Part units supplied from outside, per kind. Lifetime total.
    pub supplied_external: Vec<f64>,
    /// Steps taken.
    pub step: usize,
    start_mass: f64,
    inflow_mass: f64,
    start_energy: f64,
    inflow_energy: f64,
    spent_energy: f64,
}

impl World {
    /// Build a world from a setup. Returns `None` for an inconsistent setup:
    /// lengths that do not match, a negative or NaN pool, more initial parts than
    /// capacity, or a process index out of range.
    pub fn new(s: Setup) -> Option<Self> {
        let n_sub = s.env_substrate.len();
        if s.env_inflow.len() != n_sub || s.uptake.len() != n_sub || s.leak.len() != n_sub {
            return None;
        }
        let n_part = s.parts.len();
        if s.part_wear.len() != n_part || s.capacity.len() != n_part || s.critical.len() != n_part {
            return None;
        }
        for k in 0..n_part {
            if !s.capacity[k].is_finite() || s.capacity[k] < 0.0 {
                return None;
            }
            if s.parts[k] > s.capacity[k] + 1e-12 {
                return None;
            }
        }
        if let Some(cap) = s.capacity_rules {
            if !cap.valid() {
                return None;
            }
        }
        let mut env = Vec::with_capacity(n_sub);
        for &x in &s.env_substrate {
            env.push(Amount::new(x)?);
        }
        let mut parts = Vec::with_capacity(n_part);
        for &x in &s.parts {
            parts.push(Amount::new(x)?);
        }
        for r in &s.reactions {
            for &(k, _) in &r.consumes {
                if k >= n_sub {
                    return None;
                }
            }
            for &(k, _) in &r.produces {
                if k >= n_part {
                    return None;
                }
            }
            for &k in &r.needs_working {
                if k >= n_part {
                    return None;
                }
            }
        }
        let held = vec![Amount::zero(); n_sub];
        let mut w = Self {
            env,
            env_inflow: s.env_inflow,
            env_energy: Amount::new(s.env_energy)?,
            energy_inflow: s.energy_inflow,
            held,
            energy: Amount::new(s.initial_energy)?,
            waste: Amount::zero(),
            integrity: Fraction::full(),
            parts,
            capacity: s.capacity,
            uptake: s.uptake,
            leak: s.leak,
            energy_uptake: s.energy_uptake,
            integrity_wear: s.integrity_wear,
            part_wear: s.part_wear,
            critical: s.critical,
            reactions: s.reactions,
            boundary_repair: s.boundary_repair,
            capacity_rules: s.capacity_rules,
            repair_capacity: s.capacity_rules.map_or(0.0, |r| r.c0),
            knockout: None,
            exchange_off: false,
            restored_internal: vec![0.0; n_part],
            supplied_external: vec![0.0; n_part],
            step: 0,
            start_mass: 0.0,
            inflow_mass: 0.0,
            start_energy: 0.0,
            inflow_energy: 0.0,
            spent_energy: 0.0,
        };
        w.start_mass = w.mass_now();
        w.start_energy = w.energy_now();
        Some(w)
    }

    /// CW5 division support: a world whose organisation already holds substrate
    /// and whose bath already holds waste (`closure_division::divide` builds
    /// each child this way: half of the parent's stock behind the boundary, a
    /// full copy of the parent's waste pool in the shared bath). The ledgers
    /// open on the actual state, so the books close from the first step.
    /// `World::new` cannot express this because the frozen setup starts every
    /// organisation with empty hands — held substrate is runtime state.
    pub fn new_with_organisation(s: Setup, held: Vec<f64>, waste: f64) -> Option<Self> {
        let mut w = Self::new(s)?;
        if held.len() != w.held.len() {
            return None;
        }
        for k in 0..held.len() {
            w.held[k] = Amount::new(held[k])?;
        }
        w.waste = Amount::new(waste)?;
        w.start_mass = w.mass_now();
        w.start_energy = w.energy_now();
        Some(w)
    }

    /// Total matter in the world: environment, held, waste, and parts.
    pub fn mass_now(&self) -> f64 {
        let mut m = 0.0;
        for a in &self.env {
            m += a.get();
        }
        for a in &self.held {
            m += a.get();
        }
        m += self.waste.get();
        for a in &self.parts {
            m += a.get() * PART_MASS;
        }
        m
    }

    /// Total energy in the world, including what was spent.
    pub fn energy_now(&self) -> f64 {
        self.env_energy.get() + self.energy.get() + self.spent_energy
    }

    /// Matter that appeared or vanished outside explicit inflow. Zero is the only
    /// acceptable answer; the number is returned so a test can print it.
    pub fn mass_residual(&self) -> f64 {
        self.mass_now() - (self.start_mass + self.inflow_mass)
    }

    /// Energy that appeared or vanished outside explicit inflow.
    pub fn energy_residual(&self) -> f64 {
        self.energy_now() - (self.start_energy + self.inflow_energy)
    }

    /// Check both ledgers, and that no pool is non-finite.
    pub fn verify(&self, tol: f64) -> Result<Closed, Violation> {
        if let Some(field) = self.first_non_finite() {
            return Err(Violation::NotFinite { field });
        }
        let m = self.mass_residual();
        if !m.is_finite() || m.abs() > tol {
            return Err(Violation::Mass { residual: m });
        }
        let e = self.energy_residual();
        if !e.is_finite() || e.abs() > tol {
            return Err(Violation::Energy { residual: e });
        }
        Ok(Closed { residual: m.abs().max(e.abs()) })
    }

    fn first_non_finite(&self) -> Option<&'static str> {
        let bad = |x: f64| !(x.is_finite() && x >= 0.0);
        if !self.env_energy.get().is_finite() {
            return Some("env_energy");
        }
        if bad(self.energy.get()) || bad(self.waste.get()) || bad(self.integrity.get()) {
            return Some("energy_or_waste");
        }
        for a in &self.env {
            if bad(a.get()) {
                return Some("env");
            }
        }
        for a in &self.held {
            if bad(a.get()) {
                return Some("held");
            }
        }
        for a in &self.parts {
            if bad(a.get()) {
                return Some("parts");
            }
        }
        None
    }

    /// A working unit of this part exists.
    pub fn works(&self, part: usize) -> bool {
        part < self.parts.len() && self.parts[part].get() >= 1.0
    }

    /// Persistence, not closure: the boundary is intact, there is energy, and
    /// every critical part has a working unit. `DESIGN.md` `§1` insists these are
    /// different statements, so this one says only what it says.
    pub fn alive(&self) -> bool {
        if self.integrity.get() <= 0.0 || self.energy.get() <= 0.0 {
            return false;
        }
        for (i, &c) in self.critical.iter().enumerate() {
            if c && !self.works(i) {
                return false;
            }
        }
        true
    }

    /// Total working part units — the number a recovery fraction is measured on.
    pub fn working_units(&self) -> f64 {
        self.parts.iter().map(|a| a.get()).sum()
    }

    /// Room left before the part reaches its capacity.
    pub fn room(&self, part: usize) -> f64 {
        if part >= self.parts.len() {
            return 0.0;
        }
        let left = self.capacity[part] - self.parts[part].get();
        if left > 0.0 {
            left
        } else {
            0.0
        }
    }

    /// Put part units in from outside. Recorded as external, never as restoration.
    ///
    /// The matter is booked as an explicit inflow at entry, exactly like the
    /// environment's replenishment: a rescue is a flow through the model's outer
    /// boundary, not a gift from the ledger. Without this the books would show a
    /// twelve-unit hole the moment a rescue happened, and that hole is the honest
    /// way to see that the part came from outside.
    pub fn rescue_parts(&mut self, part: usize, units: f64) {
        if part >= self.parts.len() || !units.is_finite() || units <= 0.0 {
            return;
        }
        let room = self.room(part);
        let give = if units < room { units } else { room };
        if give > 0.0 {
            self.parts[part].add(give);
            self.supplied_external[part] += give;
            self.inflow_mass += give * PART_MASS;
        }
    }

    /// Доля восстановленной массы, пришедшая **извне**, а не изнутри (`G002` п.7).
    ///
    /// `None` — делить нечего: ни внутреннего ремонта, ни внешней подпитки. Это разные вещи, и
    /// 0.0 здесь была бы ложью, неотличимой от «всё восстановлено изнутри»; поэтому возвращается
    /// `Option`, а отчёт обязан печатать `null`, а не ноль.
    pub fn external_rescue_fraction(&self) -> Option<f64> {
        let internal: f64 = self.restored_internal.iter().sum();
        let external: f64 = self.supplied_external.iter().sum();
        let total = internal + external;
        if !(total > 0.0) || !total.is_finite() {
            return None;
        }
        Some((external / total).clamp(0.0, 1.0))
    }

    /// То же по каждому виду частей: `None` там, где по этому виду не восстановлено ничего.
    pub fn external_rescue_fraction_per_part(&self) -> Vec<Option<f64>> {
        self.restored_internal
            .iter()
            .zip(self.supplied_external.iter())
            .map(|(inside, outside)| {
                let total = inside + outside;
                if !(total > 0.0) || !total.is_finite() {
                    None
                } else {
                    Some((outside / total).clamp(0.0, 1.0))
                }
            })
            .collect()
    }

    /// One step, in the order of `DESIGN.md` `§4`.
    pub fn step(&mut self) -> StepReport {
        let n_sub = self.env.len();
        let n_part = self.parts.len();
        let mut report = StepReport {
            step: self.step,
            taken: vec![0.0; n_sub],
            leaked: vec![0.0; n_sub],
            energy_taken: 0.0,
            energy_spent: 0.0,
            produced: vec![0.0; n_part],
            worn: vec![0.0; n_part],
            integrity: self.integrity.get(),
            internal_restored: 0.0,
            worn_boundary: 0.0,
            functional: false,
            repair_capacity: 0.0,
            capacity_floor: 0.0,
        };

        // 1. External inflow. The only place matter or energy enters the world
        //    from outside, and it is counted in the ledger on entry.
        for (k, &rate) in self.env_inflow.clone().iter().enumerate() {
            if rate > 0.0 {
                self.env[k].add(rate);
                self.inflow_mass += rate;
            }
        }
        if self.energy_inflow > 0.0 {
            self.env_energy.add(self.energy_inflow);
            self.inflow_energy += self.energy_inflow;
        }

        // 2. Exchange across the boundary, scaled by how intact it is.
        if !self.exchange_off {
            let q = self.integrity.get();
            for k in 0..n_sub {
                let want = self.uptake[k] * q;
                let got = self.env[k].take(want);
                self.held[k].add(got);
                report.taken[k] = got;
            }
            let want = self.energy_uptake * q;
            let got = self.env_energy.take(want);
            self.energy.add(got);
            report.energy_taken = got;
            for k in 0..n_sub {
                let share = self.leak[k];
                if share <= 0.0 {
                    continue;
                }
                let back = self.held[k].get() * share;
                let back = self.held[k].take(back);
                self.env[k].add(back);
                report.leaked[k] = back;
            }
        }
        // What crossed the boundary this step. With `pays_from_flow` this is
        // the whole repair budget; the stored pool cannot buy the boundary
        // back, which is the difference between the two worlds of the
        // threshold experiment.
        let mut flow_left = report.energy_taken;

        // 3. Processes, in order. A knocked-out process does not run; one that
        //    needs exchange does not run when exchange is off.
        for (idx, r) in self.reactions.clone().iter().enumerate() {
            if self.knockout == Some(idx) {
                continue;
            }
            if r.requires_exchange && self.exchange_off {
                continue;
            }
            let mut units = r.max_units;
            for &need in &r.needs_working {
                if !self.works(need) {
                    units = 0.0;
                }
            }
            for &(k, coeff) in &r.consumes {
                let avail = self.held[k].get() / coeff;
                if avail < units {
                    units = avail;
                }
            }
            for &(k, coeff) in &r.produces {
                let avail = self.room(k) / coeff;
                if avail < units {
                    units = avail;
                }
            }
            if r.energy_cost > 0.0 {
                let avail = self.energy.get() / r.energy_cost;
                if avail < units {
                    units = avail;
                }
            }
            if !units.is_finite() || units <= 0.0 {
                continue;
            }
            let mut consumed_mass = 0.0;
            for &(k, coeff) in &r.consumes {
                self.held[k].take(coeff * units);
                consumed_mass += coeff * units;
            }
            // A producer turns substrate into parts (mass moves, the ledger sees
            // it on both sides). A sink pays and produces nothing: its substrate
            // goes to waste, where the ledger also sees it. Dropping it silently
            // was exactly the leak the ledger caught once.
            if r.is_sink {
                self.waste.add(consumed_mass);
            }
            for &(k, coeff) in &r.produces {
                self.parts[k].add(coeff * units);
                self.restored_internal[k] += coeff * units;
                report.produced[k] += coeff * units;
            }
            if r.energy_cost > 0.0 {
                let paid = self.energy.take(r.energy_cost * units);
                self.spent_energy += paid;
                report.energy_spent += paid;
            }
        }

        // 4. Wear. Parts and the boundary degrade whether or not anything was
        //    restored, and worn matter is written to waste, not dropped.
        //    The actual boundary wear is clamped by what was there: wear never
        //    takes integrity below zero (PREREG-CW2-VITALITY, the carrier).
        report.worn_boundary = self.integrity_wear.min(self.integrity.get());
        self.integrity.wear(self.integrity_wear);
        for k in 0..n_part {
            let rate = self.part_wear[k];
            if rate <= 0.0 {
                continue;
            }
            let lost = self.parts[k].get() * rate;
            let lost = self.parts[k].take(lost);
            self.waste.add(lost);
            report.worn[k] = lost;
        }

        // 4b. The capacity of the repair system itself (`I-018`,
        //     PREREG-CW2-REPAIRFLOOR): relaxed toward `c0`, suppressed by the
        //     damage load `D = 1 - q` — the carrier is DECLARED (the boundary's
        //     damage is what suppresses the repair; only `gamma = 0` is checked
        //     against the old behaviour, why exactly `D` is a separate
        //     question). The capacity update runs after wear (step 4) and
        //     before the repair (step 5), so the repair of THIS step sees the
        //     capacity that reacted to THIS step's wear. The capacity update
        //     is not a payment: no energy or matter moves (there is no c_R * C
        //     upkeep term, `compartment.rs`), and the repair payment below
        //     keeps its price and its book. `None` skips this step entirely:
        //     the world is bit-for-bit the pre-coupling world (PREREG-CW2-
        //     REPAIRFLOOR, projection K5). `repair_capacity` is not in
        //     `state_hash` (Q-048 projection): hashes of existing runs must
        //     not move — the identity of a world with active capacity is NOT
        //     covered by the hash, a recorded limitation.
        if let Some(cap) = self.capacity_rules {
            let d = 1.0 - self.integrity.get();
            let c = self.repair_capacity
                + (cap.c0 - self.repair_capacity) / cap.tau
                - cap.gamma * d * self.repair_capacity;
            self.repair_capacity = if c.is_finite() && c > 0.0 { c } else { 0.0 };
            report.repair_capacity = self.repair_capacity;
            report.capacity_floor = cap.repair_floor(self.integrity_wear);
        }

        // 5. Boundary repair, paid from the internal flow. Restoration is
        //    limited by the rate, by what is left of the boundary, by energy
        //    and by held substrate; the payment is booked, never free.
        //    `pays_from_flow` limits the energy budget to what crossed the
        //    boundary this step; the stored pool then cannot buy the boundary
        //    back after a dry spell — the two worlds differ exactly there.
        if let Some(rep) = self.boundary_repair {
            if rep.rate > 0.0 && self.integrity.get() < 1.0 {
                // The capacity caps the repair rate (S3-COUPLING): the rate is
                // no longer the bare constant it always was — its carrier is a
                // state that the damage load wears down. With `capacity_rules:
                // None` the cap does not exist and the rate is the bare
                // constant it always was, bit-for-bit (PREREG-CW2-REPAIRFLOOR,
                // projection K5).
                let mut rate = rep.rate;
                if let Some(cap) = self.capacity_rules {
                    let cap_rate = cap.repair_scale * self.repair_capacity;
                    if cap_rate < rate {
                        rate = cap_rate;
                    }
                }
                let mut dq = rate.min(1.0 - self.integrity.get());
                if rep.pays_externally {
                    // The external payer draws on the environment store: dq is
                    // pre-bounded by what it can actually pay for, exactly as
                    // the pool-paid arm is bounded by the pool. Without this
                    // bound the restore would exceed what was paid and the
                    // price contract would break (PREREG-CW2-ARMS, arm A).
                    if rep.energy_per_unit > 0.0 {
                        let afford = self.env_energy.get() / rep.energy_per_unit;
                        if afford < dq {
                            dq = afford;
                        }
                    }
                } else if rep.pays_from_flow {
                    if rep.energy_per_unit > 0.0 && flow_left / rep.energy_per_unit < dq {
                        dq = flow_left / rep.energy_per_unit;
                    }
                } else if rep.energy_per_unit > 0.0 {
                    let afford = self.energy.get() / rep.energy_per_unit;
                    if afford < dq {
                        dq = afford;
                    }
                }
                if rep.substrate_per_unit > 0.0 {
                    let afford = self.held[rep.substrate_kind].get() / rep.substrate_per_unit;
                    if afford < dq {
                        dq = afford;
                    }
                }
                if dq.is_finite() && dq > 0.0 {
                    // Substrate goes to waste (matter leaves the internal flow),
                    // energy to `spent` — both sides of the ledger see it.
                    if rep.substrate_per_unit > 0.0 {
                        let used = self.held[rep.substrate_kind].take(rep.substrate_per_unit * dq);
                        self.waste.add(used);
                    }
                    if rep.energy_per_unit > 0.0 {
                        let cost = rep.energy_per_unit * dq;
                        let paid = if rep.pays_externally {
                            // The external payer draws on the environment
                            // store; the internal pool and flow never pay
                            // (PREREG-CW2-ARMS, arm A). The books close on
                            // the environment side: env -= paid, spent += paid.
                            self.env_energy.take(cost)
                        } else {
                            // The flow landed in the pool first, so the payment
                            // leaves the pool; `flow_left` only bounds what this
                            // step's flow can pay. Paying twice was the bug the
                            // ledger would have caught.
                            let paid = self.energy.take(cost);
                            if rep.pays_from_flow {
                                // Audit 1411 (FINDING-2220): this debit is DEAD — there is a
                                // single `rep` per step (`if let Some(rep)`), flow_left is
                                // re-declared next step (line ~956), and nothing reads it after
                                // this point (rustc unused_assignments agrees). The real bound is
                                // the pre-clamp of dq by flow_left above (~line 1096); any
                                // overflow is caught post-hoc by the ledger. Kept as documentation
                                // of intent; behavior unchanged.
                                flow_left -= paid;
                            }
                            paid
                        };
                        self.spent_energy += paid;
                        report.energy_spent += paid;
                    }
                    // The open-chain arm pays but does not restore
                    // (PREREG-CW2-ARMS): the closing link, not the price,
                    // is what the payment alone does not buy.
                    if rep.restores {
                        self.integrity.restore(dq);
                    }
                    // The carrier of the second vitality verdict: only the
                    // internal-budget integrity repair counts — what was actually
                    // RESTORED, not what was paid (the open chain pays and
                    // restores nothing; PREREG-CW2-VITALITY). The external
                    // payer's payment is excluded: living on someone else's
                    // payment is not self-repair.
                    if rep.restores && !rep.pays_externally {
                        report.internal_restored = dq;
                    }
                }
            }
        }

        // 6. Viability is read, not enforced: dying is the caller's observation.
        report.integrity = self.integrity.get();
        self.step += 1;
        report.step = self.step;
        // The second vitality verdict (PREREG-CW2-VITALITY), read on the
        // post-step state: alive AND the internal repair covered the actual
        // wear. `alive()` itself is unchanged.
        report.functional = self.alive() && report.internal_restored >= report.worn_boundary;
        report
    }

    /// The second vitality verdict (PREREG-CW2-VITALITY): alive AND the last
    /// step's internal repair covered the actual boundary wear. A world that is
    /// alive but functionally dead is the zombie state
    /// (`FINDING-CW2-ARMS`); a world alive on an external payer's money is
    /// alive but not functionally so. This is a READOUT choice, not a fact
    /// about the world (NOT-CLAIMED).
    pub fn functionally_alive(&self, report: &StepReport) -> bool {
        self.alive() && report.internal_restored >= report.worn_boundary
    }

    /// A pure reading of the state. Borrows, so it cannot move the world.
    pub fn snapshot(&self) -> String {
        format!(
            "step={} env={:?} held={:?} energy={:.12} waste={:.12} q={:.12} parts={:?}",
            self.step,
            self.env.iter().map(|a| a.get()).collect::<Vec<_>>(),
            self.held.iter().map(|a| a.get()).collect::<Vec<_>>(),
            self.energy.get(),
            self.waste.get(),
            self.integrity.get(),
            self.parts.iter().map(|a| a.get()).collect::<Vec<_>>(),
        )
    }

    /// FNV-1a over the bit patterns of everything that can move.
    ///
    /// Two arms with the same hash are one arm. The observer is not in the hash,
    /// which is what makes "diagnostics do not steer" testable: hash, observe,
    /// hash again.
    pub fn state_hash(&self) -> u64 {
        const OFFSET: u64 = 0xcbf2_9ce4_8422_2325;
        const PRIME: u64 = 0x0000_0100_0000_01b3;
        let mut h = OFFSET;
        let mut mix = |x: u64| {
            h ^= x;
            h = h.wrapping_mul(PRIME);
        };
        mix(self.step as u64);
        for a in &self.env {
            mix(a.get().to_bits());
        }
        for a in &self.held {
            mix(a.get().to_bits());
        }
        mix(self.env_energy.get().to_bits());
        mix(self.energy.get().to_bits());
        mix(self.waste.get().to_bits());
        mix(self.integrity.get().to_bits());
        for a in &self.parts {
            mix(a.get().to_bits());
        }
        mix(self.supplied_external.iter().fold(0.0_f64, |s, x| s + x).to_bits());
        mix(self.restored_internal.iter().fold(0.0_f64, |s, x| s + x).to_bits());
        h
    }
}
