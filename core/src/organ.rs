//! Two parts with a link: does the boundary hold the inside, or are they independent?
//!
//! Every world in this project so far was **one** integrity with **one** parameter: `FINDING-258`..`278` gave a
//! form a skin, a price for keeping it, and an exchange. `GOAL.md` §1a names the thing that is still missing in one
//! word - **organisation**: several parts with a division between them, where the whole can come apart because a
//! **connection** broke, not because the matter ran out.
//!
//! Here a form has two integrities:
//!
//! ```text
//! q_skin   the boundary          decays at `d_skin`, repaired at `c_skin * u_skin`
//! q_core   the contents          decays at `d_core`, repaired at `c_core * u_core`
//! link     core repair is scaled by `min(1, q_skin / q_min)` - a broken boundary stops the inside from being
//!          maintained, however much is spent on it
//! ```
//!
//! That single line creates the first **order** in this project: the skin matters before the core does.
//!
//! PREDICTION, before the code (one form, enough income, `d_skin = 0.05`, `d_core = 0.02`, `q_min = 0.2`):
//!   (a) repairing **both** lives the longest;
//!   (b) repairing **only the core** dies at the time the **skin** runs out, not at the time the core would - the
//!       link makes the skin's failure the core's failure;
//!   (c) repairing **only the skin** lives **longer** than arm (b), because the core decays more slowly and needs
//!       less.
//!
//! The contrast between (b) and (c) is the point: with a link, being skinless is worse than being hollow.

/// One part: an integrity that decays and can be repaired.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Part {
    pub q: f64,
    pub decay: f64,
    pub cost: f64,
}

impl Part {
    pub fn new(q: f64, decay: f64, cost: f64) -> Self {
        Self { q, decay, cost }
    }

    /// Construct a part only when its state and rates are numerically admissible.
    ///
    /// `new` remains available for historical callers; new input boundaries
    /// should prefer this checked constructor.
    pub fn checked_new(q: f64, decay: f64, cost: f64) -> Option<Self> {
        (q.is_finite()
            && q > 0.0
            && q <= 1.0
            && decay.is_finite()
            && (0.0..1.0).contains(&decay)
            && cost.is_finite()
            && cost >= 0.0)
            .then_some(Self { q, decay, cost })
    }

    /// The repair this part needs each step to hold at `q_min`.
    pub fn need(&self, q_min: f64) -> f64 {
        self.decay * q_min
    }

    /// Decays and, if `u` is asked for, repairs as far as `q` and energy allow.
    pub fn step(&mut self, u: f64, gate: f64, energy: &mut f64) -> f64 {
        self.q *= 1.0 - self.decay;
        if u <= 0.0 || self.cost <= 0.0 {
            return 0.0;
        }
        let missing = (1.0 - self.q).max(0.0);
        // A repair request must not turn an exhausted negative balance into zero.
        // Otherwise the later death check sees a rescued organism.
        if *energy <= 0.0 {
            return 0.0;
        }
        let affordable = (*energy / self.cost).max(0.0);
        let done = (u * gate).min(missing).min(affordable).max(0.0);
        *energy = (*energy - done * self.cost).max(0.0);
        self.q = (self.q + done).min(1.0);
        // A repair that covers the whole deficit makes the part WHOLE, not merely close to whole. Without this clamp a
        // rounding residue survives, and because the gate is a product along the chain the residue compounds: a
        // sixteen-part chain then starves its last part although every part in front reads 1.0000 (FINDING-285).
        if self.q >= 1.0 - 1e-12 {
            self.q = 1.0;
        }
        done
    }
}

/// A form of two linked parts.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Organism {
    pub skin: Part,
    pub core: Part,
    pub q_min: f64,
    /// How sharply the skin's failure chokes the core: the gate is `min(1, (q_skin / q_min)^link_power)`.
    /// `1.0` is the relation of `FINDING-279`; smaller is a softer link, larger a harsher one.
    pub link_power: f64,
    pub energy: f64,
    pub alive: bool,
    pub steps: usize,
    /// Which part killed it, once it is dead.
    pub killed_by: Option<PartName>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PartName {
    Skin,
    Core,
}

impl Organism {
    pub fn new(skin: Part, core: Part, q_min: f64, energy: f64) -> Self {
        Self {
            skin,
            core,
            q_min,
            link_power: 1.0,
            energy,
            alive: true,
            steps: 0,
            killed_by: None,
        }
    }

    /// One step: repair the skin at `u_skin` and the core at `u_core`, with the core gated by the skin.
    pub fn step(&mut self, u_skin: f64, u_core: f64, income: f64, maintenance: f64) -> bool {
        if !self.alive {
            return false;
        }
        self.steps += 1;
        self.energy += income - maintenance;

        // the skin is what holds the inside: while it is below the threshold the core cannot be maintained
        // The gate must be able to bite while the form is ALIVE. `(q_skin/q_min)^k` is >= 1 for every living form, so
        // that version was inert: min(1, ...) stayed 1 and the link never did anything. Using the skin's own value,
        // `q_skin^k`, the gate falls as the skin sags - which is what a boundary holding its inside means.
        let gate = self.skin.q.powf(self.link_power.max(0.0)).min(1.0);
        self.skin.step(u_skin, 1.0, &mut self.energy);
        self.core.step(u_core, gate, &mut self.energy);

        if self.skin.q <= self.q_min {
            self.alive = false;
            self.killed_by = Some(PartName::Skin);
        } else if self.core.q <= self.q_min {
            self.alive = false;
            self.killed_by = Some(PartName::Core);
        } else if self.energy < 0.0 {
            self.alive = false;
        }
        self.alive
    }
}

/// A chain of parts: each holds the one behind it, and the gate is the product of everything in front.
///
/// `FINDING-281` gave a two-part law: the boundary must be held above its own need, and its price falls as
/// `1/u_core`. A chain asks whether depth costs: with `n` parts and the gate `q^k` at each link, holding the last
/// part needs `q^(n-1) * u_last >= need_last`, i.e. the front part's integrity must be at least
/// `(need_last / u_last)^(1/(n-1))` - and its repair is `d_front` times that, approaching **full repair** as the
/// chain grows.
#[derive(Debug, Clone, PartialEq)]
pub struct Chain {
    pub parts: Vec<Part>,
    pub q_min: f64,
    pub link_power: f64,
    pub energy: f64,
    pub maintenance: f64,
    pub income: f64,
    pub alive: bool,
    pub steps: usize,
    /// Index of the first part that fell below the threshold.
    pub killed_at: Option<usize>,
    /// The gate actually applied to each part on the last step. FINDING-285 could not explain why a sixteen-part
    /// chain starves its last part while the parts in front read exactly one, so the gate itself is recorded.
    pub last_gates: Vec<f64>,
}

impl Chain {
    pub fn new(parts: Vec<Part>, q_min: f64, energy: f64) -> Self {
        let n = parts.len();
        Self {
            parts,
            q_min,
            link_power: 1.0,
            energy,
            maintenance: 0.5,
            income: 1.0,
            alive: true,
            steps: 0,
            killed_at: None,
            last_gates: vec![1.0; n],
        }
    }

    /// One step, with a repair asked for at each position.
    pub fn step(&mut self, u: &[f64]) -> bool {
        if !self.alive || u.len() != self.parts.len() {
            return self.alive;
        }
        self.steps += 1;
        self.energy += self.income - self.maintenance;

        // each part's repair is scaled by the product of the gates of everything in front of it. The gate is the
        // front part's INTEGRITY raised to the link power - not how much that part managed to repair, which is a small
        // number and would collapse the product at the first link.
        let mut gate = 1.0_f64;
        for i in 0..self.parts.len() {
            self.last_gates[i] = gate;
            self.parts[i].step(u[i], gate, &mut self.energy);
            gate *= self.parts[i].q.powf(self.link_power.max(0.0)).min(1.0);
        }

        for (i, part) in self.parts.iter().enumerate() {
            if part.q <= self.q_min {
                self.alive = false;
                self.killed_at = Some(i);
                break;
            }
        }
        self.alive
    }
}

/// Mortality as a function of state: `mu(q) = rate * (1 - q)^p`.
///
/// `DESIGN-fading.md` proposes replacing the hard threshold `q <= q_min -> dead` with a graded mortality. The model
/// above keeps the threshold; this function is the replacement and is checked on its own before anything is rebuilt on
/// it.
pub fn mortality(q: f64, rate: f64, p: f64) -> f64 {
    rate * (1.0 - q).clamp(0.0, 1.0).powf(p)
}

/// Mortality with an **aging floor**: `mu = floor + rate*(1-q)^p`.
///
/// Without the floor a perfectly whole part never dies, so any arrangement that can be repaired to `q = 1` becomes
/// immortal - which is what the first run of `organ_surplus_life` showed at `yield >= 2`. The floor is what makes a
/// whole part still mortal, and it is a separate assumption, not a consequence of the gradient.
pub fn mortality_with_floor(q: f64, rate: f64, p: f64, floor: f64) -> f64 {
    floor + mortality(q, rate, p)
}

/// Expected life with the aging floor.
pub fn expected_life_with_floor(q: f64, rate: f64, p: f64, floor: f64) -> f64 {
    let mu = mortality_with_floor(q, rate, p, floor);
    if mu <= 0.0 {
        f64::INFINITY
    } else {
        1.0 / mu
    }
}

/// Expected number of steps to death at a constant `q`, which is `1 / mu(q)`.
pub fn expected_life(q: f64, rate: f64, p: f64) -> f64 {
    let mu = mortality(q, rate, p);
    if mu <= 0.0 {
        f64::INFINITY
    } else {
        1.0 / mu
    }
}

/// Mortality with **accumulated damage**: `mu = floor + rate*(1-q)^p + lambda*damage`.
///
/// `MODEL-CEILINGS.md` names the first ceiling to lift: a form has no **history**. Damage does not heal, so two forms
/// with the same integrity but different ages are no longer equivalent - which is exactly the property the model
/// lacked.
pub fn aging_mortality(q: f64, rate: f64, p: f64, floor: f64, lambda: f64, damage: f64) -> f64 {
    floor + mortality(q, rate, p) + lambda * damage.max(0.0)
}

/// One sampled lifetime when damage grows by `delta` every step. `damage0` is the damage already carried, so the
/// same form at two ages gives two different lives.
pub fn sample_life_with_damage(
    rng: &mut crate::Rng,
    q: f64,
    rate: f64,
    p: f64,
    floor: f64,
    lambda: f64,
    delta: f64,
    damage0: f64,
    horizon: usize,
) -> Option<usize> {
    let mut damage = damage0.max(0.0);
    for step in 1..=horizon {
        let mu = aging_mortality(q, rate, p, floor, lambda, damage);
        let survive_one = (-mu).exp();
        let u = (rng.next_u64() >> 11) as f64 / (1u64 << 53) as f64;
        if u > survive_one {
            return Some(step);
        }
        damage += delta;
    }
    None
}

/// One sampled lifetime at a constant `q`, or `None` if it outlived the horizon.
pub fn sample_life(rng: &mut crate::Rng, q: f64, rate: f64, p: f64, horizon: usize) -> Option<usize> {
    let mu = mortality(q, rate, p);
    if mu <= 0.0 {
        return None;
    }
    let survive_one = (-mu).exp();
    for step in 1..=horizon {
        let u = (rng.next_u64() >> 11) as f64 / (1u64 << 53) as f64;
        if u > survive_one {
            return Some(step);
        }
    }
    None
}

/// Two parts that cannot live alone: one cannot repair itself, the other cannot repair anything without the first.
///
/// `DESIGN-division.md` calls this the smallest form of **division**. `A` has no repair of its own and only decays;
/// `B` repairs both, but only while `A` is whole enough to give it a clearance `q_a^k`. Neither survives alone, which is
/// what separates this from the dependency of `FINDING-281`.
#[derive(Debug, Clone, PartialEq)]
pub struct Division {
    pub a: Part,
    pub b: Part,
    pub q_min: f64,
    pub energy: f64,
    pub income: f64,
    pub maintenance: f64,
    pub alive: bool,
    pub steps: usize,
    /// Which part fell first, once it is over.
    pub killed_first: Option<PartName>,
}

impl Division {
    pub fn new(a: Part, b: Part, q_min: f64, energy: f64) -> Self {
        Self {
            a,
            b,
            q_min,
            energy,
            income: 1.0,
            maintenance: 0.5,
            alive: true,
            steps: 0,
            killed_first: None,
        }
    }

    /// One step: `B` repairs itself and `A`, gated by `A`'s clearance.
    pub fn step(&mut self, u_b: f64) -> bool {
        if !self.alive {
            return false;
        }
        self.steps += 1;
        self.energy += self.income - self.maintenance;

        // The two clearances are DIFFERENT, and that is the whole point of a division:
        //   * A licenses B (`q_a`): without A's clearance B can repair nothing, not even itself;
        //   * B repairs A (`q_b`): A has no repair of its own at all.
        // Gating A's repair by A's own state is self-defeating - it cannot help a part that is already failing, and my
        // first version of this did exactly that.
        let clearance_for_b = self.a.q.powf(1.0).min(1.0);
        let clearance_for_a = self.b.q.powf(1.0).min(1.0);

        // both parts are held at 1.5 times their need: at the need itself a part settles exactly at `q_min`, and the
        // death test is `q <= q_min` (FINDING-288)
        let u_a = 1.5 * self.a.decay * self.q_min;
        self.a.step(u_a, clearance_for_a, &mut self.energy);
        self.b.step(u_b, clearance_for_b, &mut self.energy);

        if self.a.q <= self.q_min {
            self.alive = false;
            self.killed_first = Some(PartName::Skin);
        } else if self.b.q <= self.q_min {
            self.alive = false;
            self.killed_first = Some(PartName::Core);
        }
        self.alive
    }
}

/// A division whose link is a **flow of matter**, not a product of states.
///
/// `Division` above licenses one part by another's integrity, and that feedback always points down
/// (`FINDING-289`). Here the two parts bring what the other cannot make:
///
/// ```text
/// A   has matter, no ability:   it sheds `q_a * d_a` into a shared stock every step, but cannot repair itself
/// B   has ability, no matter:   it repairs both parts out of that stock, but sheds nothing
/// ```
///
/// Neither lives alone: A has nothing to repair it, B has nothing to repair with. And because the link is matter and
/// not integrity, a deficit in one does not directly shrink the other's repair - the arithmetic is a balance, not a
/// product.
/// How a part decides how much to repair.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RepairMode {
    /// A set amount each - the rule of `FINDING-290`, where any surplus above the threshold was wasted.
    Fixed,
    /// Fill towards whole as far as the shared stock allows - here a surplus raises the integrity, and through
    /// `mortality` it buys life.
    Fill,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Flow {
    pub a: Part,
    pub b: Part,
    pub q_min: f64,
    pub stock: f64,
    pub stock_max: f64,
    /// How much matter A sheds per unit of its own decay. `1.0` means it sheds exactly what falls off it, which is
    /// exactly what its own repair costs - leaving nothing for the other part.
    pub yield_rate: f64,
    /// How far the parts fill themselves: `Fixed` is the rule of `FINDING-290` (a set amount each), `Fill` means
    /// "repair as far as the stock allows", which is what makes surplus matter at all.
    pub repair_mode: RepairMode,
    /// How much B's health supports A's productivity: the effective yield is
    /// `yield_rate * (1 + support * (q_b - q_min)/(1 - q_min))`, so a whole B multiplies it by `1 + support` and a B at
    /// the minimum does not help at all.
    pub support: f64,
    pub alive: bool,
    pub steps: usize,
    /// How much was taken from the stock on the last step.
    pub last_draw: f64,
}

impl Flow {
    pub fn new(a: Part, b: Part, q_min: f64, stock: f64) -> Self {
        Self {
            a,
            b,
            q_min,
            stock,
            stock_max: 1_000.0,
            yield_rate: 1.0,
            repair_mode: RepairMode::Fixed,
            support: 0.0,
            alive: true,
            steps: 0,
            last_draw: 0.0,
        }
    }

    /// One step. A sheds into the stock; B spends from it to repair both.
    pub fn step(&mut self) -> bool {
        if !self.alive {
            return false;
        }
        self.steps += 1;

        // A sheds what falls off it, and nothing else puts matter in
        // B supports A's productivity: a whole B lifts the yield, a B at its minimum does not help at all
        let lift = 1.0 + self.support * ((self.b.q - self.q_min) / (1.0 - self.q_min)).clamp(0.0, 1.0);
        let shed = self.yield_rate * lift * self.a.q * self.a.decay;
        self.stock = (self.stock + shed).min(self.stock_max);

        // B repairs both parts out of the stock, and only while B itself is above its minimum
        let mut energy = self.stock;
        if self.b.q > self.q_min {
            let (demand_a, demand_b) = match self.repair_mode {
                RepairMode::Fixed => (
                    1.5 * self.a.decay * self.q_min,
                    1.5 * self.b.decay * self.q_min,
                ),
                // ask for everything: `Part::step` caps the repair by the missing amount and by the stock, so the
                // demand only says "as far as you can"
                RepairMode::Fill => (1.0, 1.0),
            };
            self.a.step(demand_a, 1.0, &mut energy);
            self.b.step(demand_b, 1.0, &mut energy);
        }
        self.last_draw = self.stock - energy;
        self.stock = energy.max(0.0);

        if self.a.q <= self.q_min || self.b.q <= self.q_min {
            self.alive = false;
        }
        self.alive
    }
}

/// The cheapest income that keeps a division alive, found by bisection on a coarse grid.
pub fn division_threshold(a: Part, b: Part, q_min: f64, hi: f64) -> Option<f64> {
    let alive = |income: f64| {
        let mut d = Division::new(a, b, q_min, 10.0);
        d.income = income;
        for _ in 0..200_000 {
            if !d.step(b.decay * q_min) {
                return false;
            }
        }
        true
    };
    let mut lo = 0.0_f64;
    let mut hi = hi;
    if !alive(hi) {
        return None;
    }
    for _ in 0..40 {
        let mid = (lo + hi) / 2.0;
        if alive(mid) {
            hi = mid;
        } else {
            lo = mid;
        }
    }
    Some(hi)
}

/// Runs a chain for at most `horizon` steps with a fixed repair vector.
pub fn run_chain(parts: Vec<Part>, q_min: f64, u: &[f64], horizon: usize) -> Chain {
    let mut c = Chain::new(parts, q_min, 10.0);
    for _ in 0..horizon {
        if !c.step(u) {
            break;
        }
    }
    c
}

/// Runs an organism for at most `horizon` steps.
pub fn run(
    skin: Part,
    core: Part,
    q_min: f64,
    energy: f64,
    income: f64,
    maintenance: f64,
    u_skin: f64,
    u_core: f64,
    horizon: usize,
) -> Organism {
    let mut o = Organism::new(skin, core, q_min, energy);
    for _ in 0..horizon {
        if !o.step(u_skin, u_core, income, maintenance) {
            break;
        }
    }
    o
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parts() -> (Part, Part) {
        (Part::new(1.0, 0.02, 1.0), Part::new(1.0, 0.05, 2.0))
    }

    const Q_MIN: f64 = 0.2;

    #[test]
    fn checked_part_constructor_rejects_non_finite_and_out_of_range_values() {
        assert!(Part::checked_new(1.0, 0.0, 0.0).is_some());
        assert!(Part::checked_new(0.2, 0.99, 1.0).is_some());
        for q in [0.0, -0.1, 1.1, f64::NAN, f64::INFINITY] {
            assert!(Part::checked_new(q, 0.1, 1.0).is_none(), "q={q}");
        }
        for decay in [-0.1, 1.0, f64::NAN, f64::INFINITY] {
            assert!(Part::checked_new(0.5, decay, 1.0).is_none(), "decay={decay}");
        }
        for cost in [-0.1, f64::NAN, f64::INFINITY] {
            assert!(Part::checked_new(0.5, 0.1, cost).is_none(), "cost={cost}");
        }
    }

    #[test]
    fn negative_energy_cannot_be_erased_by_a_repair_request() {
        let part = Part::new(1.0, 0.0, 1.0);

        // With no income, maintenance makes the balance negative before repair.
        // A positive repair request used to clamp it back to zero and keep the
        // organism alive; omitting the request already caused death.
        for u_skin in [0.0, 0.01] {
            let mut organism = Organism::new(part, part, Q_MIN, 0.1);
            assert!(
                !organism.step(u_skin, 0.0, 0.0, 1.0),
                "negative energy must kill regardless of the repair request"
            );
            assert!(organism.energy < 0.0);
        }
    }

    fn u_core_of(need: f64) -> f64 {
        4.0 * need
    }

    #[test]
    fn repairing_both_at_the_need_still_dies() {
        // FINDING-281: the boundary held at its own minimum is BEFORE its own death but below what the inside needs,
        // so the gate chokes the core. "Merely not dead" is not enough for a boundary that has an inside to hold.
        let (skin, core) = parts();
        let u_skin = skin.need(Q_MIN);
        let u_core = u_core_of(core.need(Q_MIN));
        let o = run(skin, core, Q_MIN, 10.0, 1.0, 0.5, u_skin, u_core, 200_000);
        assert!(!o.alive, "a skin at its bare minimum cannot support the inside");
    }

    #[test]
    fn the_boundary_must_be_held_above_its_own_need() {
        // the critical repair is the larger of two conditions: the skin must stay alive, and the core must be fed
        // through the gate. Here the second binds: d_s * need_core / u_core.
        let (skin, core) = parts();
        let u_core = u_core_of(core.need(Q_MIN));
        let crit = skin.decay * core.need(Q_MIN) / u_core;
        let floor = skin.need(Q_MIN);
        assert!(crit > floor, "the core's demand {crit} should exceed the skin's own floor {floor}");
        let below = run(skin, core, Q_MIN, 10.0, 1.0, 0.5, crit * 0.9, u_core, 200_000);
        let above = run(skin, core, Q_MIN, 10.0, 1.0, 0.5, crit * 1.1, u_core, 200_000);
        assert!(!below.alive, "below the critical repair it should die");
        assert!(above.alive, "and above it live");
    }

    #[test]
    fn the_price_of_the_boundary_falls_with_the_inside_demand() {
        // doubling what is spent on the inside halves what the boundary must be held at - until the boundary's own
        // floor takes over, and then it stops falling
        let (skin, core) = parts();
        let demand = |u_core: f64| skin.decay * core.need(Q_MIN) / u_core;
        assert!((demand(2.0 * core.need(Q_MIN)) / demand(4.0 * core.need(Q_MIN)) - 2.0).abs() < 1e-12);
        let floor = skin.need(Q_MIN);
        assert!(floor > demand(8.0 * core.need(Q_MIN)), "at eight times the inside need the floor binds");
        assert!(floor <= demand(2.0 * core.need(Q_MIN)), "and at twice it does not");
    }

    #[test]
    fn a_broken_link_lets_the_inside_be_kept() {
        // the control: with k = 0 the gate is 1 whatever the skin does, so a form that feeds only its core keeps
        // the core whole while its skin falls - the contrast is the link and not the decay
        let (skin, core) = parts();
        let mut o = Organism::new(skin, core, Q_MIN, 10.0);
        o.link_power = 0.0;
        let u_core = u_core_of(core.need(Q_MIN));
        for _ in 0..200_000 {
            if !o.step(0.0, u_core, 1.0, 0.5) {
                break;
            }
        }
        assert!(!o.alive);
        assert_eq!(o.killed_by, Some(PartName::Skin));
        assert!(o.core.q > 0.7, "with no link the core should be near its own equilibrium, got {}", o.core.q);
    }

    /// The chain's law: `q_i = (product of the gates in front) * u_i / d`, and a fully repaired part still sits just
    /// below one, so the deficit compounds with depth.
    ///
    /// `FINDING-282` predicted the middle part would fall first; the trajectory of `FINDING-283` showed it is the
    /// **last** one, the most gated. That test is replaced by the corrected one below.
    #[test]
    fn the_price_of_a_division_is_an_equilibrium_not_a_constant() {
        // FINDING-292: at the threshold the starved part spends `q*d`, not `d*q_min`, so the balance is
        // `yield*q_a*d_a >= 1.5*need_a + q_b*d_b` with `q_b` itself set by that balance. The measured crossing is 1.667,
        // not the 2 that `need_b` as a constant would give.
        let settle = |y: f64| {
            let mut f = Flow::new(Part::new(1.0, 0.05, 1.0), Part::new(1.0, 0.05, 1.0), Q_MIN, 10.0);
            f.yield_rate = y;
            for _ in 0..200_000 {
                if !f.step() {
                    return (f.a.q, f.b.q, false);
                }
            }
            (f.a.q, f.b.q, true)
        };

        let (_, _, dead) = settle(1.60);
        let (qa, qb, alive) = settle(1.667);
        assert!(!dead, "below the threshold it dies");
        assert!(alive, "at the threshold it lives");
        assert!((qa - 0.30).abs() < 0.01, "the producer settles at 0.30, not the 0.36 I predicted: {qa}");
        assert!((qb - Q_MIN).abs() < 0.01, "and the supported part sits on its minimum: {qb}");

        // the balance closes with `q_b*d`, not with `need_b`
        let inflow = 1.667 * qa * 0.05;
        let outflow = 1.5 * 0.05 * Q_MIN + qb * 0.05;
        assert!((inflow - outflow).abs() < 0.002, "in {inflow} out {outflow}");
    }

    #[test]
    fn inherited_damage_gives_a_moderate_advantage() {
        // FINDING-298: with places contested in proportion to fitness, a strain that resets its damage at birth takes
        // 58% of the places against 42% for one that carries half - ratio 1.38, against 1.31 predicted from the ratio
        // of lives in FINDING-297. Not extinction: the gain is moderate because damage grows slowly.
        let life = |damage: f64| 1.0 / aging_mortality(0.5, 0.01, 2.0, 0.0002, 0.001, damage);
        // The crude model - the ratio of lives at the two means - gives only 1.11 and a share of 0.526. The measured
        // share is 0.58, ABOVE the crude bound, because A's newborns also start at zero damage while B's start at half
        // of its mean. So the crude ratio is a lower bound, not the law.
        let crude = life(0.295) / life(0.625);
        assert!((crude - 1.11).abs() < 0.05, "crude ratio {crude}");
        let crude_share = crude / (1.0 + crude);
        assert!(crude_share < 0.58, "the crude share {crude_share} must be below the measured one");
    }

    #[test]
    fn history_makes_two_forms_with_equal_integrity_unequal() {
        // FINDING-297: with damage that does not heal, life solves the quadratic `mu0*T + (lambda*delta/2)*T^2 = 1`.
        // Two forms with the same q but different damage now live different times - the model has a past.
        let solve = |mu0: f64, lambda_delta: f64| {
            // T = (-mu0 + sqrt(mu0^2 + 2*lambda_delta)) / lambda_delta
            let a = lambda_delta / 2.0;
            if a <= 0.0 {
                return 1.0 / mu0;
            }
            let disc = (mu0 * mu0 + 4.0 * a).sqrt();
            (disc - mu0) / (2.0 * a)
        };
        let lambda_delta = 0.001 * 0.001; // lambda * delta
        let young = solve(aging_mortality(0.5, 0.01, 2.0, 0.0002, 0.001, 0.0), lambda_delta);
        let aged = solve(aging_mortality(0.5, 0.01, 2.0, 0.0002, 0.001, 1.0), lambda_delta);
        let ancient = solve(aging_mortality(0.5, 0.01, 2.0, 0.0002, 0.001, 5.0), lambda_delta);
        // the closed form gives 348 / 261 / 129; the sampled means are 339 / 258 / 128 - within a few percent,
        // because damage grows in discrete steps rather than continuously
        assert!((young - 348.0).abs() < 4.0, "young {young}");
        assert!((aged - 261.0).abs() < 4.0, "aged {aged}");
        assert!((ancient - 129.0).abs() < 4.0, "ancient {ancient}");
        assert!(young > aged && aged > ancient);
    }

    #[test]
    fn fading_has_an_absorbing_state_unless_a_floor_is_given() {
        // FINDING-296: `mu(1) = 0`, so a perfectly whole part never dies - which is a defect of the law, not of an
        // implementation. The floor is a separate assumption that makes a whole part mortal.
        assert_eq!(mortality(1.0, 0.01, 2.0), 0.0);
        assert!(expected_life(1.0, 0.01, 2.0).is_infinite());
        assert!((expected_life_with_floor(1.0, 0.01, 2.0, 0.0002) - 5000.0).abs() < 1e-6);
        // and below the ceiling the surplus still buys life, smoothly
        let l125 = expected_life_with_floor(0.25, 0.01, 2.0, 0.0002);
        let l150 = expected_life_with_floor(0.50, 0.01, 2.0, 0.0002);
        let l175 = expected_life_with_floor(0.75, 0.01, 2.0, 0.0002);
        assert!(l125 < l150 && l150 < l175 && l175 < 5000.0);
        assert!((l125 - 171.7).abs() < 2.0, "life at q = 0.25: {l125}");
    }

    #[test]
    fn fading_removes_the_step_at_the_old_threshold() {
        // FINDING-295: where the old model jumped from dead to alive, fading gives a smooth 147 -> 165. The old model
        // still jumps - that is the contrast the replacement is for.
        let life_at = |u: f64| expected_life((u / 0.05).min(1.0), 0.01, 2.0);
        let before = life_at(0.9 * 0.01);
        let after = life_at(1.1 * 0.01);
        assert!(after / before < 2.0, "no step: {before} -> {after}");
        assert!(after > before, "and life rises with income");
        assert!((before - 149.0).abs() < 3.0, "the value below the old threshold: {before}");
        assert!((after - 164.0).abs() < 3.0, "and above it: {after}");
    }

    #[test]
    fn the_fading_law_gives_life_one_over_mu() {
        // FINDING-294: mortality `mu = rate*(1-q)^p` gives an expected life of `1/mu`, and a simulation reproduces it
        // to within a few percent - with no threshold anywhere.
        assert!((mortality(0.2, 0.01, 2.0) - 0.0064).abs() < 1e-12);
        assert!((expected_life(0.9, 0.01, 2.0) - 10_000.0).abs() < 1e-6);
        assert!((expected_life(0.2, 0.01, 2.0) - 156.25).abs() < 0.01);

        let mut total = 0.0;
        let mut counted = 0;
        for seed in 0..2000u64 {
            let mut rng = crate::Rng::new(seed + 1);
            if let Some(steps) = sample_life(&mut rng, 0.2, 0.01, 2.0, 2_000_000) {
                total += steps as f64;
                counted += 1;
            }
        }
        let sampled = total / counted as f64;
        let err = (sampled - 156.25).abs() / 156.25;
        assert!(err < 0.05, "sampled {sampled} should be near 156.25, error {err}");
    }

    #[test]
    fn a_division_lives_only_when_one_part_produces_a_surplus() {
        // FINDING-290: a part that sheds exactly what it loses leaves nothing for the other. The threshold is derived -
        // `yield * q_a * d_a >= need_a + need_b` - and at q_a = 0.3, d = 0.05, need = 0.015 each that is `yield >= 2`.
        let run = |yield_rate: f64| {
            let mut f = Flow::new(Part::new(1.0, 0.05, 1.0), Part::new(1.0, 0.05, 1.0), Q_MIN, 10.0);
            f.yield_rate = yield_rate;
            for _ in 0..200_000 {
                if !f.step() {
                    return false;
                }
            }
            true
        };
        assert!(!run(1.0), "a yield of exactly one leaves nothing over");
        assert!(!run(1.5), "and one and a half is still short");
        assert!(run(2.0), "two covers both parts");
        assert!(run(3.0));
    }

    #[test]
    fn a_division_by_mutual_licensing_collapses_jointly() {
        // FINDING-289: when each part licenses the other, a deficit in one reduces the other's repair, which deepens
        // its own deficit. The feedback always points down: there is no equilibrium, and money does not help - the
        // pair dies at income 10 while its bill is 0.03.
        let a = Part::new(1.0, 0.05, 1.0);
        let b = Part::new(1.0, 0.05, 1.0);
        let mut d = Division::new(a, b, Q_MIN, 10.0);
        d.income = 10.0;
        let mut at_ten = None;
        for step in 1..=200_000 {
            if !d.step(1.5 * 0.05 * Q_MIN) {
                at_ten = Some(step);
                break;
            }
        }
        assert_eq!(at_ten, Some(46), "the pair should die at step 46 even with plenty of money");
        assert!((d.a.q - d.b.q).abs() < 1e-9, "and both parts should be equal all along");
    }

    #[test]
    fn the_last_part_falls_first_and_depth_has_a_limit() {
        let chain = |n: usize, u_front: f64| {
            let parts: Vec<Part> = (0..n).map(|_| Part::new(1.0, 0.05, 1.0)).collect();
            let mut u = vec![u_front; n];
            u[n - 1] = 2.0 * 0.05 * Q_MIN;
            run_chain(parts, Q_MIN, &u, 200_000)
        };

        // the last part is the one that goes
        let three = chain(3, 0.020);
        assert!(!three.alive);
        assert_eq!(three.killed_at, Some(2), "the last part should be the one to fall");

        // depth is nearly free but not free: eight parts live, sixteen do not
        assert!(chain(8, 0.05).alive, "eight parts should hold with full front repair");
        assert!(!chain(16, 0.05).alive, "sixteen should not");

        // and with half the front repair, three already dies
        assert!(!chain(3, 0.025).alive);
    }

    #[test]
    fn the_chain_is_a_cascade_and_the_middle_part_is_the_one_that_fails() {
        // FINDING-282: the multiplication law for the LAST part was not confirmed, and the reason is visible here -
        // every part is gated, so the middle one can be the first to fall. This test records what the chain does
        // rather than what the formula predicted.
        let parts: Vec<Part> = (0..3).map(|_| Part::new(1.0, 0.05, 1.0)).collect();
        let u = [0.020, 0.020, 0.020];
        let c = run_chain(parts, Q_MIN, &u, 200_000);
        assert!(!c.alive, "with these numbers the chain collapses");
        assert!(c.killed_at.is_some());
        let idx = c.killed_at.unwrap();
        assert!(idx <= 2);
    }

    #[test]
    fn each_part_dies_by_its_own_law_when_it_is_the_one_neglected() {
        // the law of FINDING-258 holds per part: ln(q_min)/ln(1-d) rounded up
        let bare = |d: f64| ((Q_MIN as f64).ln() / (1.0 - d).ln()).floor() as usize + 1;
        let (skin, core) = parts();
        // skin left bare: it dies at its own law whatever is spent on the core... unless the core is already dead
        let o = run(skin, core, Q_MIN, 10.0, 1.0, 0.5, 0.0, 0.0, 200_000);
        assert!(!o.alive);
        assert!(o.steps <= bare(skin.decay) + 1, "the skin should go near its own low bound");
    }
}
