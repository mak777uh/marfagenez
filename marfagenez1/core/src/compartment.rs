//! A compartment: energy, a paid boundary, and a repair that is itself a state.
//!
//! `GOAL.md` §1a and the notes behind `I-018`/`I-019` name the hole this module fills: in every
//! world so far repair was a **rate** the organism simply had. Repair capacity that can itself
//! be worn down by the load it repairs is what turns "two ways to die" from a slogan into a
//! mechanism:
//!
//! ```text
//! capacity    c' = (C0 - c)/tau - gamma * D * c     relaxed toward C0, suppressed by the damage load
//! boundary    q' = (1 - q_decay) * q + done         actual repair is capped AND paid for
//! death       c <= c_min                            collapse: the repair system itself failed
//!            q <= q_min, energy-bound               starvation: the border could not be paid for
//!            q <= q_min, capacity-bound              fell apart: repair too weak by construction
//! ```
//!
//! PREDICTION, before the code (`C0=1, Cmin=0.2, tau=20, D=1`, `I-018`/`I-019` numbers):
//!   (a) the stationary capacity is `C* = C0/(1 + tau*gamma*D)` exactly;
//!   (b) the collapse floor is crossed at `gamma* = (C0 - Cmin)/(tau*D*Cmin) = 0.2`: below it the
//!       compartment lives for every repair price, above it no price saves it;
//!   (c) at `gamma = 0` a boundary-repair price `p_q` cheaper than `surplus/(decay*q_min) = 25`
//!       holds under the stated stationary assumptions; `p_q = 30` costs `1.5/step` at the floor
//!       and starves. This is NOT a capacity-upkeep price `c_R`.
//!       The compartment distinguishes capacity collapse from energy starvation.
//!
//! Cost semantics: `repair_cost` prices one unit of restored boundary integrity (`done`). It is
//! NOT a price for keeping repair capacity `c` available. The optional capacity-upkeep model
//! `c_R * C*` in `laws/Medium/TwoDeaths.lean` is distinct and is not charged here.
//!
//! Nothing here touches `Life`, `organ` or `skin`: it is a small world of its own, measured on
//! its own, and every number measured before keeps its bits.

/// How the compartment is built. All rates are per step.
#[derive(Debug, Clone, Copy)]
pub struct CompartmentRules {
    /// Capacity the repair system relaxes toward when unloaded.
    pub c0: f64,
    /// Relaxation time of capacity.
    pub tau: f64,
    /// Suppression of capacity by the damage load (`I-018`).
    pub gamma: f64,
    /// Standing damage load (kept constant here; `Life` couples it to state).
    pub damage_load: f64,
    /// Below this the repair system has collapsed.
    pub c_min: f64,
    /// Fraction of boundary integrity lost each step.
    pub q_decay: f64,
    /// Below this the boundary has fallen apart.
    pub q_min: f64,
    /// Energy per unit of boundary integrity restored (`done`); not capacity upkeep.
    pub repair_cost: f64,
    /// Max repair per step per unit of capacity.
    pub repair_scale: f64,
    /// Energy taken in each step.
    pub income: f64,
    /// Energy paid to exist, before any repair.
    pub maintenance: f64,
}

/// One explicit-Euler capacity step, before the non-negative clamp.
#[inline]
fn capacity_step_raw(c: f64, r: &CompartmentRules) -> f64 { c + (r.c0-c)/r.tau - r.gamma*r.damage_load*c }

/// Boundary decay followed by the amount of integrity restored in this step.
#[inline]
fn boundary_step_raw(q: f64, q_decay: f64, done: f64) -> f64 { (1.0-q_decay)*q + done }

/// Energy charge for restored boundary integrity only.
#[inline]
fn boundary_repair_energy_cost(repair_cost: f64, done: f64) -> f64 { repair_cost*done }

/// The stationary capacity of `I-018`: `C0 / (1 + tau*gamma*D)`.
pub fn stationary_capacity(c0: f64, tau: f64, gamma: f64, damage: f64) -> f64 {
    let denom = 1.0 + tau * gamma * damage;
    if denom <= 0.0 {
        return c0;
    }
    c0 / denom
}

/// The collapse threshold of `I-018`: `gamma* = (C0 - Cmin)/(tau*D*Cmin)`.
pub fn collapse_gamma(c0: f64, c_min: f64, tau: f64, damage: f64) -> f64 {
    if tau <= 0.0 || damage <= 0.0 || c_min <= 0.0 {
        return f64::INFINITY;
    }
    (c0 - c_min) / (tau * damage * c_min)
}

/// Affordable price per unit of restored boundary integrity `p_q`: with surplus `s`
/// per step and boundary integrity `q`, the required flow is `q_decay*q`.
/// The binding price is `s / (q_decay*q)`. This is not a capacity-upkeep price.
pub fn affordable_repair(surplus: f64, q_decay: f64, q: f64) -> f64 {
    if q_decay <= 0.0 || q <= 0.0 {
        return f64::INFINITY;
    }
    surplus / (q_decay * q)
}

/// How the compartment died: capacity collapse, energy-limited repair, or insufficient capacity.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DeathMode {
    /// Repair capacity collapsed under its own load (`I-018`).
    Collapse,
    /// The boundary could not be paid for: energy was the binding constraint.
    Starved,
    /// The boundary fell apart with capacity to spare: repair too weak by construction.
    FellApart,
}

/// A compartment: one boundary, one budget, one repair system that can be worn down.
#[derive(Debug, Clone)]
pub struct Compartment {
    pub energy: f64,
    pub q: f64,
    pub c: f64,
    pub steps: usize,
    /// How often the repair cap (capacity) was the binding constraint.
    pub cap_bound: usize,
    /// How often affordability (energy) was the binding constraint.
    pub energy_bound: usize,
    pub death: Option<DeathMode>,
}

impl Compartment {
    pub fn born(rules: &CompartmentRules, energy0: f64) -> Self {
        Self {
            energy: energy0,
            q: 1.0,
            c: rules.c0,
            steps: 0,
            cap_bound: 0,
            energy_bound: 0,
            death: None,
        }
    }

    pub fn alive(&self) -> bool {
        self.death.is_none()
    }

    /// One step. Deaths are attributed by mechanism, not by convenience: capacity collapse,
    /// unaffordable repair, or repair too weak by construction.
    pub fn step(&mut self, r: &CompartmentRules) {
        if !self.alive() {
            return;
        }
        // repair capacity: relaxed toward C0, suppressed by the damage load
        self.c = capacity_step_raw(self.c, r);
        if self.c < 0.0 {
            self.c = 0.0;
        }
        // the budget
        self.energy += r.income - r.maintenance;
        // the boundary decays by itself
        let decayed_q = boundary_step_raw(self.q, r.q_decay, 0.0);
        // repair: what is missing, what capacity allows, what energy pays for
        let missing = (1.0 - decayed_q).max(0.0);
        let cap = r.repair_scale * self.c;
        let affordable = if r.repair_cost > 0.0 {
            (self.energy / r.repair_cost).max(0.0)
        } else {
            f64::INFINITY
        };
        if missing > 0.0 {
            if cap < missing && cap <= affordable {
                self.cap_bound += 1;
            }
            if affordable < missing && affordable < cap {
                self.energy_bound += 1;
            }
        }
        let done = missing.min(cap).min(affordable).max(0.0);
        // Only completed boundary repair is charged. There is no c_R * C upkeep term.
        self.energy -= boundary_repair_energy_cost(r.repair_cost, done);
        if self.energy < 0.0 {
            self.energy = 0.0;
        }
        self.q = boundary_step_raw(self.q, r.q_decay, done).min(1.0);
        if self.q >= 1.0 - 1e-12 {
            self.q = 1.0;
        }
        self.steps += 1;
        // deaths, in order of mechanism
        if self.c <= r.c_min {
            self.death = Some(DeathMode::Collapse);
        } else if self.q <= r.q_min {
            if self.energy_bound > self.cap_bound {
                self.death = Some(DeathMode::Starved);
            } else {
                self.death = Some(DeathMode::FellApart);
            }
        }
    }

    /// Run for `n` steps or until death.
    pub fn run(&mut self, r: &CompartmentRules, n: usize) {
        for _ in 0..n {
            if !self.alive() {
                return;
            }
            self.step(r);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rules(gamma: f64, repair_cost: f64) -> CompartmentRules {
        CompartmentRules {
            c0: 1.0,
            tau: 20.0,
            gamma,
            damage_load: 1.0,
            c_min: 0.2,
            q_decay: 0.05,
            q_min: 0.2,
            repair_cost,
            repair_scale: 1.0,
            income: 0.3,
            maintenance: 0.05,
        }
    }

    /// (a) the stationary capacity is the closed form of I-018.
    #[test]
    fn stationary_capacity_matches_theory() {
        let r = rules(0.05, 1.0);
        let mut w = Compartment::born(&r, 1.0);
        // capacity alone: freeze the boundary and the budget noise
        w.q = 1.0;
        for _ in 0..400 {
            let c = w.c;
            w.c += (r.c0 - c) / r.tau - r.gamma * r.damage_load * c;
        }
        let theory = stationary_capacity(r.c0, r.tau, r.gamma, r.damage_load);
        assert!(
            (w.c - theory).abs() < 1e-9,
            "capacity {} vs theory {}",
            w.c,
            theory
        );
    }

    /// (b) below the collapse threshold every price lives; above it none does.
    #[test]
    fn collapse_threshold_is_sharp() {
        let g_star = collapse_gamma(1.0, 0.2, 20.0, 1.0);
        assert!((g_star - 0.2).abs() < 1e-12, "gamma* = {}", g_star);
        let r = rules(0.15, 8.0);
        let mut w = Compartment::born(&r, 1.0);
        w.run(&r, 4000);
        assert!(w.alive(), "gamma=0.15 must live, died {:?}", w.death);
        let r = rules(0.3, 0.25);
        let mut w = Compartment::born(&r, 1.0);
        w.run(&r, 4000);
        assert_eq!(w.death, Some(DeathMode::Collapse), "gamma=0.3 must collapse");
    }

    /// (c) at gamma = 0 a cheap repair holds and a dear one starves: two ways to die, one grid.
    #[test]
    fn two_ways_to_die() {
        let r = rules(0.0, 1.0);
        let mut w = Compartment::born(&r, 1.0);
        w.run(&r, 4000);
        assert!(w.alive(), "gamma=0, cR=1 must live, died {:?}", w.death);
        let r = rules(0.0, 30.0);
        let mut w = Compartment::born(&r, 1.0);
        w.run(&r, 4000);
        assert_eq!(w.death, Some(DeathMode::Starved), "gamma=0, p_q=30 must starve");
    }

    /// repair too weak by construction: the border falls with capacity and budget to spare.
    #[test]
    fn fell_apart_when_repair_scale_is_zero() {
        let mut r = rules(0.0, 1.0);
        r.repair_scale = 0.0;
        let mut w = Compartment::born(&r, 1.0);
        w.run(&r, 4000);
        assert_eq!(w.death, Some(DeathMode::FellApart));
    }

    /// the affordable price of I-019 matches the starvation edge: a repair is unaffordable
    /// exactly when even q_min cannot be held, i.e. cR > surplus/(decay * q_min) = 25 here.
    #[test]
    fn affordable_repair_bounds_the_starvation_edge() {
        // surplus 0.25, decay 0.05, q_min 0.2: binding price at the floor is 25.0
        let p = affordable_repair(0.25, 0.05, 0.2);
        assert!((p - 25.0).abs() < 1e-9, "p={}", p);
        let r = rules(0.0, 20.0);
        let mut w = Compartment::born(&r, 1.0);
        w.run(&r, 8000);
        assert!(w.alive(), "p_q=20 must live (q* = 0.25), died {:?}", w.death);
        let r = rules(0.0, 30.0);
        let mut w = Compartment::born(&r, 1.0);
        w.run(&r, 8000);
        assert_eq!(w.death, Some(DeathMode::Starved), "cR=30 must starve, died {:?}", w.death);
    }
    #[test]
    fn discrete_step_helpers_match_the_lean_contract() {
        let r = rules(0.05, 1.0);
        let c = 0.7;
        let expected_c = c + (r.c0 - c) / r.tau - r.gamma * r.damage_load * c;
        assert!((capacity_step_raw(c, &r) - expected_c).abs() < 1e-15);

        let q = 0.6;
        let done = 0.01;
        let expected_q = (1.0 - r.q_decay) * q + done;
        assert!((boundary_step_raw(q, r.q_decay, done) - expected_q).abs() < 1e-15);
    }

    #[test]
    fn repair_cost_charges_restored_boundary_not_capacity_upkeep() {
        let mut r = rules(0.0, 5.0);
        r.income = 0.0;
        r.maintenance = 0.0;
        r.q_decay = 0.0;
        let mut w = Compartment::born(&r, 10.0);
        w.q = 0.8;
        w.c = 1.0;
        w.step(&r);

        // 0.2 integrity is restored at 5 energy per integrity = 1 energy.
        assert!((w.q - 1.0).abs() < 1e-12);
        assert!((w.energy - 9.0).abs() < 1e-12);
        assert!((boundary_repair_energy_cost(5.0, 0.2) - 1.0).abs() < 1e-15);
    }


    /// PREREG-cw-heldout: три предсказания вне сетки подбора для линии отсека.
    ///
    /// Все прежние числа `C-014` получены на одной сетке (`C0=1, tau=20, D=1, Cmin=0.2`).
    /// Здесь формула заморожена и проверена на точках, которых в подборе не было, включая
    /// точку, где она обязана перестать быть достаточной.
    #[test]
    fn prereg_compartment_law_holds_out_of_sample() {
        fn held_out(c0: f64, tau: f64, gamma: f64, d: f64, c_min: f64) -> CompartmentRules {
            CompartmentRules {
                c0,
                tau,
                gamma,
                damage_load: d,
                c_min,
                q_decay: 0.02,
                q_min: 0.05,
                repair_cost: 1.0,
                repair_scale: 4.0,
                income: 5.0,
                maintenance: 1.0,
            }
        }

        // ---------- P1: стационарная способность совпадает с формулой точно ----------
        let p1 = [
            (1.5, 7.0, 0.03, 0.8, 0.2, 1.284246575342466_f64),
            (0.9, 30.0, 0.02, 1.3, 0.15, 0.5056179775280899_f64),
            (2.0, 3.0, 0.05, 2.0, 0.3, 1.5384615384615383_f64),
        ];
        for (i, (c0, tau, gamma, d, c_min, predicted)) in p1.iter().enumerate() {
            let r = held_out(*c0, *tau, *gamma, *d, *c_min);
            let mut w = Compartment::born(&r, 10.0);
            w.run(&r, 2000);
            let formula = stationary_capacity(*c0, *tau, *gamma, *d);
            println!(
                "P1[{}]: замер {:.12}, формула {:.12}, разница {:e}, жив {}, шагов {}",
                i,
                w.c,
                formula,
                (w.c - formula).abs(),
                w.alive(),
                w.steps
            );
            assert!(w.alive(), "P1[{}]: отсек погиб вне порога", i);
            assert!(
                (formula - predicted).abs() < 1e-9,
                "P1[{}]: формула {:.12} не равна предсказанной {:.12}",
                i,
                formula,
                predicted
            );
            assert!(
                (w.c - predicted).abs() < 1e-9,
                "P1[{}]: замер {:.12} расходится с предсказанием {:.12}",
                i,
                w.c,
                predicted
            );
        }

        // ---------- P2: порог подавления с точностью до тысячной ----------
        let gamma_star = collapse_gamma(1.2, 0.2, 12.0, 1.0);
        println!("P2: gamma* = {:.12}", gamma_star);
        assert!((gamma_star - 0.4166666666666667).abs() < 1e-12);

        let r_low = held_out(1.2, 12.0, gamma_star * (1.0 - 1e-3), 1.0, 0.2);
        let mut low = Compartment::born(&r_low, 10.0);
        low.run(&r_low, 2000);
        println!(
            "P2 ниже порога: жив {}, способность {:.12}, шагов {}",
            low.alive(),
            low.c,
            low.steps
        );
        assert!(low.alive(), "P2: ниже порога отсек обязан жить");
        assert!(
            (low.c - 0.20016680567139283).abs() < 1e-6,
            "P2: способность {:.12} не равна предсказанной 0.2001668",
            low.c
        );

        let gamma_high = gamma_star * (1.0 + 1e-3);
        let r_high = held_out(1.2, 12.0, gamma_high, 1.0, 0.2);
        let mut high = Compartment::born(&r_high, 10.0);
        high.run(&r_high, 2000);
        let high_formula = stationary_capacity(1.2, 12.0, gamma_high, 1.0);
        println!(
            "P2 выше порога: смерть {:?} на шаге {}, способность {:.12}, формула {:.12}",
            high.death, high.steps, high.c, high_formula
        );
        assert!(
            high_formula < 0.2,
            "P2: выше порога формула обязана дать меньше полу, дала {:.12}",
            high_formula
        );
        assert_eq!(high.death, Some(DeathMode::Collapse), "P2: режим смерти");
        assert!(
            (5..=100).contains(&high.steps),
            "P2: шаг смерти {} вне окна [5, 100]",
            high.steps
        );

        // ---------- P3: стационарный порог не достаточен ----------
        let r_fast = held_out(1.0, 2.0, 0.85, 1.0, 0.2);
        let mut fast = Compartment::born(&r_fast, 10.0);
        fast.run(&r_fast, 2000);
        let fast_formula = stationary_capacity(1.0, 2.0, 0.85, 1.0);
        println!(
            "P3 gamma=0.85 (0.425·gamma*): формула {:.12} обещает жизнь, замер — смерть {:?} на шаге {}",
            fast_formula, fast.death, fast.steps
        );
        assert!(
            fast_formula > 0.2,
            "P3: стационарная формула обязана обещать жизнь, дала {:.12}",
            fast_formula
        );
        assert_eq!(
            fast.death,
            Some(DeathMode::Collapse),
            "P3: при gamma=0.85 отсек обязан умереть от коллапса, а не выжить"
        );
        assert_eq!(fast.steps, 1, "P3: коллапс обязан прийти на первом шаге");

        let r_slow = held_out(1.0, 2.0, 0.79, 1.0, 0.2);
        let mut slow = Compartment::born(&r_slow, 10.0);
        slow.run(&r_slow, 2000);
        println!(
            "P3 gamma=0.79: жив {}, способность {:.12}, шагов {}",
            slow.alive(),
            slow.c,
            slow.steps
        );
        assert!(slow.alive(), "P3: при gamma=0.79 отсек обязан жить");
        assert!(
            (slow.c - 0.38759689922480617).abs() < 1e-6,
            "P3: способность {:.12} не равна предсказанной 0.3875969",
            slow.c
        );

        // Второй порог назван формулой, а не подогнан: gamma >= (1 - Cmin/C0)/D.
        let immediate: f64 = (1.0 - 0.2 / 1.0) / 1.0;
        println!(
            "P3: порог немедленного коллапса gamma*D >= 1 - Cmin/C0 = {:.6}; проверено 0.85 и 0.79",
            immediate
        );
        assert!((immediate - 0.8).abs() < 1e-12);
    }
}
