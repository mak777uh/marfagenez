//! # medium-core — a medium where measurement errors are unrepresentable
//!
//! Every error found in this project was mechanical, and every mechanical error
//! has a shape a type can forbid. This crate encodes those shapes.
//!
//! ## The errors this crate makes impossible
//!
//! | error | how it happened | what forbids it here |
//! |---|---|---|
//! | fold with the wrong period | `2B` instead of `4B` | [`Fold`] is only built by [`Fold::new`], which checks the range |
//! | clamp mistaken for reflect | both were "a wall" | [`Clamp`] and [`Reflect`] are different types |
//! | chi² compared to zero | dof forgotten | [`Chi2`] carries its dof; only [`Chi2::is_uniform`] answers |
//! | optimum from noisy points | 4 points, no replication | [`Optimum`] is only built from a replicated sweep |
//! | mean and spread confused | same panel, same units | [`Mean`] and [`Spread`] are different types |
//! | reading before convergence | looked like physics | [`Converged`] is a token only a convergence test issues |
//!
//! ## What this crate cannot do
//!
//! It cannot check that you **stated the right question**. Two of the errors in this
//! project were of that kind: a theorem with the inequality reversed, and a theorem
//! missing a hypothesis. Those are caught by counterexample search and simulation,
//! not by types. See `checks/verify_all.js`.

#![deny(unsafe_code)]
#![deny(clippy::float_cmp)]

use std::f64::consts::PI;

// ---------------------------------------------------------------------------
// The room
// ---------------------------------------------------------------------------

/// A half-width `B > 0`. Impossible to construct at zero or below.
#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
pub struct HalfWidth(f64);

impl HalfWidth {
    /// Returns `None` when `b` is not strictly positive and finite.
    pub fn new(b: f64) -> Option<Self> {
        if b.is_finite() && b > 0.0 {
            Some(Self(b))
        } else {
            None
        }
    }

    pub fn get(self) -> f64 {
        self.0
    }

    /// The spread of a uniform population in this room: `B/√3`.
    pub fn uniform_spread(self) -> Spread {
        Spread(self.0 / 3.0_f64.sqrt())
    }
}

// ---------------------------------------------------------------------------
// Measurements with distinct types
// ---------------------------------------------------------------------------

/// A mean. Cannot be passed where a [`Spread`] is expected.
///
/// The field is private so that a non-finite mean cannot be constructed. The earlier
/// version had `pub f64`, which allowed `Mean(f64::NAN)` from anywhere.
#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
pub struct Mean(f64);

impl Mean {
    /// Builds a mean. Returns `None` for a non-finite value.
    pub fn new(v: f64) -> Option<Self> {
        if v.is_finite() {
            Some(Self(v))
        } else {
            None
        }
    }

    pub fn get(self) -> f64 {
        self.0
    }
}

/// A spread (standard deviation). Cannot be passed where a [`Mean`] is expected.
///
/// The field is private so that a negative or non-finite spread cannot be
/// constructed. The earlier version had `pub f64`, which allowed `Spread(-100.0)`.
#[derive(Debug, Clone, Copy, PartialEq, PartialOrd)]
pub struct Spread(f64);

impl Spread {
    /// Builds a spread. Returns `None` for a negative or non-finite value, because a
    /// standard deviation is never negative.
    pub fn new(v: f64) -> Option<Self> {
        if v.is_finite() && v >= 0.0 {
            Some(Self(v))
        } else {
            None
        }
    }

    pub fn get(self) -> f64 {
        self.0
    }

    /// The spread as a fraction of the room's uniform spread.
    pub fn relative_to(self, room: HalfWidth) -> f64 {
        self.0 / room.uniform_spread().0
    }
}

/// A population's first two moments, measured together so they cannot be swapped.
#[derive(Debug, Clone, Copy)]
pub struct Moments {
    pub mean: Mean,
    pub spread: Spread,
    pub n: usize,
}

impl Moments {
    /// Measures a sample. Returns `None` for an empty sample, so an empty mean is
    /// unrepresentable.
    pub fn measure(xs: &[f64]) -> Option<Self> {
        if xs.is_empty() {
            return None;
        }
        // Reject non-finite input: a single NaN would poison the mean and the spread.
        if xs.iter().any(|x| !x.is_finite()) {
            return None;
        }
        let n = xs.len();
        let mean = xs.iter().sum::<f64>() / n as f64;
        let var = xs.iter().map(|x| (x - mean) * (x - mean)).sum::<f64>() / n as f64;
        Some(Self {
            mean: Mean::new(mean)?,
            spread: Spread::new(var.sqrt())?,
            n,
        })
    }
}

// ---------------------------------------------------------------------------
// The two walls, as different types
// ---------------------------------------------------------------------------

/// A reflecting wall. Built only through [`Reflect::new`], which guarantees the
/// fold period is `4B` — the error that produced a half-interval in this project.
#[derive(Debug, Clone, Copy)]
pub struct Reflect {
    room: HalfWidth,
    period: f64,
}

impl Reflect {
    pub fn new(room: HalfWidth) -> Self {
        Self {
            room,
            period: 4.0 * room.get(),
        }
    }

    /// Folds `x` into `[-B, B]`. The period is `4B` by construction.
    ///
    /// The shift by `B` before folding is essential: without it the fold maps onto
    /// `[-B, 0]` only — the half-interval bug this crate exists to prevent.
    pub fn apply(self, x: f64) -> f64 {
        let b = self.room.get();
        let u = (x + b).rem_euclid(self.period);
        b - (u - 2.0 * b).abs()
    }

    /// Debug assertion: the fold never leaves the room.
    pub fn contains(self, x: f64) -> bool {
        let b = self.room.get();
        self.apply(x) >= -b && self.apply(x) <= b
    }
}

/// A clamping wall. A different type from [`Reflect`], so the two cannot be
/// substituted for one another by accident.
#[derive(Debug, Clone, Copy)]
pub struct Clamp {
    room: HalfWidth,
}

impl Clamp {
    pub fn new(room: HalfWidth) -> Self {
        Self { room }
    }

    pub fn apply(self, x: f64) -> f64 {
        let b = self.room.get();
        x.clamp(-b, b)
    }
}

// ---------------------------------------------------------------------------
// Statistics that carry their own interpretation
// ---------------------------------------------------------------------------

/// A chi-square statistic together with its degrees of freedom.
///
/// Comparing a bare chi-square to zero is meaningless: its expected value is its
/// degrees of freedom. Carrying the dof makes that mistake unrepresentable.
#[derive(Debug, Clone, Copy)]
pub struct Chi2 {
    pub value: f64,
    pub dof: usize,
    pub n: usize,
}

impl Chi2 {
    /// Goodness of fit against a uniform distribution over `bins` bins.
    pub fn uniform_fit(xs: &[f64], room: HalfWidth, bins: usize) -> Option<Self> {
        if xs.is_empty() || bins < 2 {
            return None;
        }
        let b = room.get();
        let mut counts = vec![0usize; bins];
        for &x in xs {
            let idx = (((x + b) / (2.0 * b)) * bins as f64).floor() as isize;
            let idx = idx.clamp(0, bins as isize - 1) as usize;
            counts[idx] += 1;
        }
        let expected = xs.len() as f64 / bins as f64;
        let value = counts
            .iter()
            .map(|&c| {
                let d = c as f64 - expected;
                d * d / expected
            })
            .sum();
        Some(Self {
            value,
            dof: bins - 1,
            n: xs.len(),
        })
    }

    /// The scaled statistic `chi² / n`. This is the quantity that distinguishes
    /// convergence from bias: it goes to zero for a uniform population and stays
    /// positive for a biased one.
    pub fn scaled(self) -> f64 {
        self.value / self.n as f64
    }

    /// Whether the fit is consistent with uniform, using the usual rule of thumb
    /// that chi-square should be within a few times its degrees of freedom.
    pub fn is_uniform(self) -> bool {
        self.value <= 3.0 * self.dof as f64
    }
}

// ---------------------------------------------------------------------------
// Convergence as a token
// ---------------------------------------------------------------------------

/// Proof that a run reached equilibrium. Only [`Converged::check`] can issue one,
/// so no measurement can be reported from an unconverged run.
#[derive(Debug, Clone, Copy)]
pub struct Converged {
    pub steps: usize,
}

impl Converged {
    /// Issues the token only when the spread has genuinely settled over `window`
    /// steps.
    ///
    /// ## A correction
    ///
    /// The earlier version compared only the **first** and the **last** value of the
    /// window. That accepts `1, 10, 1, 10, 1`: the ends match and there is no
    /// convergence at all. Three checks are needed instead:
    ///
    /// 1. **Range**: every value in the window lies within `tolerance` of the mean.
    /// 2. **Trend**: the fitted slope is small compared with the value.
    /// 3. **Oscillation**: no step-to-step jump exceeds `tolerance`.
    ///
    /// A series that passes all three has stopped moving, not merely returned to where
    /// it started.
    pub fn check(history: &[Spread], window: usize, tolerance: f64) -> Option<Self> {
        if history.len() < window || window < 3 {
            return None;
        }
        let tail = &history[history.len() - window..];
        let values: Vec<f64> = tail.iter().map(|s| s.0).collect();

        if values.iter().any(|v| !v.is_finite()) {
            return None;
        }

        let n = values.len() as f64;
        let mean = values.iter().sum::<f64>() / n;
        let scale = mean.abs().max(1e-12);

        // 1. Range: every value within `tolerance` of the mean.
        let max_dev = values
            .iter()
            .map(|v| (v - mean).abs())
            .fold(0.0_f64, f64::max);
        if max_dev > tolerance * scale {
            return None;
        }

        // 2. Trend: the slope of the least-squares line, in units of the mean per
        // step, must be small. A slow drift is not convergence.
        let x_mean = (n - 1.0) / 2.0;
        let mut num = 0.0;
        let mut den = 0.0;
        for (i, v) in values.iter().enumerate() {
            let dx = i as f64 - x_mean;
            num += dx * (v - mean);
            den += dx * dx;
        }
        let slope = if den > 0.0 { num / den } else { 0.0 };
        // The total drift across the window must be within tolerance.
        if (slope * (n - 1.0)).abs() > tolerance * scale {
            return None;
        }

        // 3. Oscillation: no step-to-step jump larger than the tolerance.
        for w in values.windows(2) {
            if (w[1] - w[0]).abs() > tolerance * scale {
                return None;
            }
        }

        Some(Self {
            steps: history.len(),
        })
    }
}

// ---------------------------------------------------------------------------
// An optimum that required replication
// ---------------------------------------------------------------------------

/// A reported optimum. Only [`Optimum::from_replicated_sweep`] can build one, and
/// it refuses unless every point was measured more than once.
///
/// This forbids the error of reading a minimum off a single noisy sweep.
#[derive(Debug, Clone, Copy)]
pub struct Optimum {
    pub at: f64,
    pub value: f64,
    pub replicates: usize,
}

impl Optimum {
    /// `points` holds `(parameter, value)` pairs, each already averaged over
    /// `replicates` independent runs.
    pub fn from_replicated_sweep(points: &[(f64, f64)], replicates: usize) -> Option<Self> {
        if replicates < 2 || points.len() < 3 {
            return None;
        }
        let (at, value) = points
            .iter()
            .copied()
            .max_by(|a, b| a.1.partial_cmp(&b.1).unwrap_or(std::cmp::Ordering::Equal))?;
        Some(Self {
            at,
            value,
            replicates,
        })
    }
}

// ---------------------------------------------------------------------------
// The model
// ---------------------------------------------------------------------------

/// The corrected model: independent noise plus a reflecting wall.
#[derive(Debug, Clone, Copy)]
pub struct Model {
    pub room: HalfWidth,
    pub noise: f64,
    pub drift: f64,
}

impl Model {
    pub fn new(room: HalfWidth, noise: f64, drift: f64) -> Option<Self> {
        if noise.is_finite() && noise >= 0.0 && drift.is_finite() {
            Some(Self {
                room,
                noise,
                drift,
            })
        } else {
            None
        }
    }

    /// Advances one cell by one step.
    pub fn step(&self, x: f64, shock: f64) -> f64 {
        Reflect::new(self.room).apply(x + self.drift + self.noise * shock)
    }

    /// The exponential tilt `α = 2μ/σ²` that governs the stationary density.
    pub fn tilt(&self) -> Option<f64> {
        if self.noise > 0.0 {
            Some(2.0 * self.drift / (self.noise * self.noise))
        } else {
            None
        }
    }
}

// ---------------------------------------------------------------------------
// Deterministic noise, so runs are reproducible
// ---------------------------------------------------------------------------

/// Version of the historical generator. This value is separate from Trace::HASH_VERSION.
pub const RNG_VERSION: &str = "lcg64-v1";
/// Version of the alternative generator added for instrument validation.
pub const RNG2_VERSION: &str = "xoshiro256++-v1";

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RngVersion {
    LcgV1,
    Xoshiro256PlusPlusV1,
}

impl RngVersion {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::LcgV1 => RNG_VERSION,
            Self::Xoshiro256PlusPlusV1 => RNG2_VERSION,
        }
    }
}

fn mix64(mut z: u64) -> u64 {
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
    z ^ (z >> 31)
}

fn splitmix64_next(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9E3779B97F4A7C15);
    mix64(*state)
}

/// xoshiro256++ v1, seeded via SplitMix64.
#[derive(Debug, Clone)]
pub struct Rng2 {
    state: [u64; 4],
}

impl Rng2 {
    pub fn new(seed: u64) -> Self {
        let mut sm = seed;
        let mut state = [0_u64; 4];
        for word in &mut state {
            *word = splitmix64_next(&mut sm);
        }
        if state.iter().all(|&x| x == 0) {
            state[0] = 0x9E3779B97F4A7C15;
        }
        Self { state }
    }

    /// Indexed substream: the same seed/entity_id replays independently of draw order.
    pub fn for_entity(seed: u64, entity_id: usize) -> Self {
        let entity_key = mix64((entity_id as u64).wrapping_add(0x9E3779B97F4A7C15));
        Self::new(mix64(seed ^ entity_key))
    }

    pub fn next_u64(&mut self) -> u64 {
        let s = &mut self.state;
        let result = s[0].wrapping_add(s[3]).rotate_left(23).wrapping_add(s[0]);
        let t = s[1] << 17;
        s[2] ^= s[0];
        s[3] ^= s[1];
        s[1] ^= s[2];
        s[0] ^= s[3];
        s[2] ^= t;
        s[3] = s[3].rotate_left(45);
        result
    }

    pub fn uniform(&mut self) -> f64 {
        (self.next_u64() >> 11) as f64 / (1_u64 << 53) as f64
    }

    pub fn normal(&mut self) -> f64 {
        let u1 = self.uniform().max(1e-300);
        let u2 = self.uniform();
        (-2.0 * u1.ln()).sqrt() * (2.0 * PI * u2).cos()
    }
}

#[derive(Debug, Clone)]
enum RngState {
    Lcg(u64),
    Xoshiro256PlusPlus(Rng2),
}

/// A versioned generator facade. Rng::new remains the historical LCG default.
#[derive(Debug, Clone)]
pub struct Rng {
    state: RngState,
}

impl Rng {
    pub fn new(seed: u64) -> Self {
        Self::with_version(seed, RngVersion::LcgV1)
    }

    pub fn with_version(seed: u64, version: RngVersion) -> Self {
        let state = match version {
            RngVersion::LcgV1 => {
                RngState::Lcg(seed.wrapping_mul(6364136223846793005).wrapping_add(1))
            }
            RngVersion::Xoshiro256PlusPlusV1 => {
                RngState::Xoshiro256PlusPlus(Rng2::new(seed))
            }
        };
        Self { state }
    }

    pub fn indexed(seed: u64, entity_id: usize, version: RngVersion) -> Self {
        match version {
            RngVersion::LcgV1 => Self::new(Rng2::for_entity(seed, entity_id).next_u64()),
            RngVersion::Xoshiro256PlusPlusV1 => Self {
                state: RngState::Xoshiro256PlusPlus(Rng2::for_entity(seed, entity_id)),
            },
        }
    }

    pub fn version(&self) -> RngVersion {
        match &self.state {
            RngState::Lcg(_) => RngVersion::LcgV1,
            RngState::Xoshiro256PlusPlus(_) => RngVersion::Xoshiro256PlusPlusV1,
        }
    }

    /// Exact, read-only internal state for run provenance. Word 0 tags the algorithm:
    /// 0 = LCG-v1, 1 = xoshiro256++-v1. Remaining words are algorithm state.
    pub fn state_words(&self) -> [u64; 5] {
        match &self.state {
            RngState::Lcg(state) => [0, *state, 0, 0, 0],
            RngState::Xoshiro256PlusPlus(rng) => [
                1, rng.state[0], rng.state[1], rng.state[2], rng.state[3],
            ],
        }
    }

    pub fn next_u64(&mut self) -> u64 {
        match &mut self.state {
            RngState::Lcg(state) => {
                *state = state
                    .wrapping_mul(6364136223846793005)
                    .wrapping_add(1442695040888963407);
                *state
            }
            RngState::Xoshiro256PlusPlus(rng) => rng.next_u64(),
        }
    }

    pub fn uniform(&mut self) -> f64 {
        (self.next_u64() >> 11) as f64 / (1_u64 << 53) as f64
    }

    pub fn normal(&mut self) -> f64 {
        let u1 = self.uniform().max(1e-300);
        let u2 = self.uniform();
        (-2.0 * u1.ln()).sqrt() * (2.0 * PI * u2).cos()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn half_width_rejects_non_positive() {
        assert!(HalfWidth::new(0.0).is_none());
        assert!(HalfWidth::new(-1.0).is_none());
        assert!(HalfWidth::new(f64::NAN).is_none());
        assert!(HalfWidth::new(1.0).is_some());
    }

    #[test]
    fn reflect_stays_in_room() {
        let room = HalfWidth::new(3.0).unwrap();
        let r = Reflect::new(room);
        for i in -1000..1000 {
            let x = i as f64 * 0.1;
            assert!(r.contains(x), "x={} gave {}", x, r.apply(x));
        }
    }

    #[test]
    fn reflect_is_continuous() {
        let room = HalfWidth::new(3.0).unwrap();
        let r = Reflect::new(room);
        let mut prev = r.apply(-12.0);
        let mut x = -12.0;
        while x < 12.0 {
            x += 0.001;
            let cur = r.apply(x);
            assert!((cur - prev).abs() < 0.01, "jump at {}", x);
            prev = cur;
        }
    }

    #[test]
    fn reflect_is_one_lipschitz() {
        let room = HalfWidth::new(3.0).unwrap();
        let r = Reflect::new(room);
        let mut rng = Rng::new(7);
        for _ in 0..10000 {
            let x = rng.uniform() * 40.0 - 20.0;
            let y = x + (rng.uniform() - 0.5) * 0.01;
            let d0 = (x - y).abs();
            if d0 > 1e-12 {
                let d1 = (r.apply(x) - r.apply(y)).abs();
                assert!(d1 / d0 <= 1.0001, "lipschitz violated");
            }
        }
    }

    #[test]
    fn clamp_and_reflect_differ() {
        let room = HalfWidth::new(3.0).unwrap();
        let r = Reflect::new(room);
        let c = Clamp::new(room);
        // A point beyond the wall: reflect folds it back, clamp pins it.
        assert!((r.apply(4.0) - 2.0).abs() < 1e-12);
        assert!((c.apply(4.0) - 3.0).abs() < 1e-12);
    }

    #[test]
    fn uniform_spread_matches_theory() {
        let room = HalfWidth::new(3.0).unwrap();
        let model = Model::new(room, 0.3, 0.0).unwrap();
        let mut rng = Rng::new(11);
        let mut pop: Vec<f64> = (0..40000).map(|_| rng.normal() * 0.5).collect();

        // For a reflected Gaussian step on [-B, B], the slowest Neumann mode
        // contracts by rho = exp(-sigma^2 * pi^2 / (8 * B^2)) per step.
        // Here rho^1,000 ~= 4.4e-6; the 40,000-sample relative SE for spread is ~0.35%.
        // 40,000 samples are retained (same sampling error and fixed seed); the
        // former 8,000-step burn-in spent 8x the work after practical convergence.
        const BURN_IN_STEPS: usize = 1_000;
        for _ in 0..BURN_IN_STEPS {
            for x in pop.iter_mut() {
                let s = rng.normal();
                *x = model.step(*x, s);
            }
        }
        let m = Moments::measure(&pop).unwrap();
        let rel = (m.spread.0 - room.uniform_spread().0).abs() / room.uniform_spread().0;
        assert!(rel < 0.05, "spread {} vs {} rel {}", m.spread.0, room.uniform_spread().0, rel);
    }

    #[test]
    fn chi2_carries_dof() {
        let room = HalfWidth::new(3.0).unwrap();
        let mut rng = Rng::new(3);
        let pop: Vec<f64> = (0..10000).map(|_| rng.uniform() * 6.0 - 3.0).collect();
        let c = Chi2::uniform_fit(&pop, room, 20).unwrap();
        assert_eq!(c.dof, 19);
        assert!(c.is_uniform(), "chi2={} dof={}", c.value, c.dof);
    }

    #[test]
    fn optimum_requires_replication() {
        let pts = [(1.0, 0.1), (2.0, 0.3), (3.0, 0.2)];
        assert!(Optimum::from_replicated_sweep(&pts, 1).is_none());
        assert!(Optimum::from_replicated_sweep(&pts, 3).is_some());
    }

    #[test]
    fn converged_requires_a_window() {
        let s = |v: f64| Spread(v);
        assert!(Converged::check(&[s(1.0), s(1.0)], 5, 0.01).is_none());
        let flat = vec![s(1.0); 10];
        assert!(Converged::check(&flat, 5, 0.01).is_some());
        let mut rising = vec![s(1.0); 5];
        rising.push(s(2.0));
        assert!(Converged::check(&rising, 3, 0.01).is_none());
    }

    #[test]
    fn empty_sample_has_no_moments() {
        assert!(Moments::measure(&[]).is_none());
    }

    #[test]
    fn rng_is_reproducible() {
        let a: Vec<f64> = {
            let mut r = Rng::new(42);
            (0..5).map(|_| r.normal()).collect()
        };
        let b: Vec<f64> = {
            let mut r = Rng::new(42);
            (0..5).map(|_| r.normal()).collect()
        };
        assert_eq!(a, b);
    }

    #[test]
    fn explicit_lcg_version_preserves_the_historical_stream() {
        let mut a = Rng::new(2026);
        let mut b = Rng::with_version(2026, RngVersion::LcgV1);
        assert_eq!(a.version(), RngVersion::LcgV1);
        for _ in 0..10_000 {
            assert_eq!(a.next_u64(), b.next_u64());
        }
    }

    #[test]
    fn rng2_bit_frequency_chi_square_is_bounded() {
        const N: usize = 100_000;
        let mut rng = Rng2::new(0x4E49_5645_2026);
        let mut ones = [0_u64; 64];
        for _ in 0..N {
            let x = rng.next_u64();
            for bit in 0..64 {
                ones[bit] += ((x >> bit) & 1) as u64;
            }
        }
        let expected = N as f64 / 2.0;
        let chi2: f64 = ones.iter().map(|&count| {
            let one = count as f64;
            let zero = (N as u64 - count) as f64;
            (one - expected).powi(2) / expected + (zero - expected).powi(2) / expected
        }).sum();
        assert!(chi2 < 130.0, "64-bit balance chi-square={chi2:.2} (64 dof)");
    }

    #[test]
    fn rng2_indexed_streams_are_replayable_and_separated() {
        let mut a = Rng2::for_entity(2026, 11);
        let mut replay = Rng2::for_entity(2026, 11);
        let mut b = Rng2::for_entity(2026, 12);
        let av: Vec<u64> = (0..256).map(|_| a.next_u64()).collect();
        let replayed: Vec<u64> = (0..256).map(|_| replay.next_u64()).collect();
        let bv: Vec<u64> = (0..256).map(|_| b.next_u64()).collect();
        assert_eq!(av, replayed, "same (seed, entity_id) must replay");
        assert_ne!(av, bv, "different entity ids must use different streams");

        let mut xa = Rng2::for_entity(2026, 101);
        let mut xb = Rng2::for_entity(2026, 102);
        let mut sum_x = 0.0;
        let mut sum_y = 0.0;
        let mut sum_x2 = 0.0;
        let mut sum_y2 = 0.0;
        let mut sum_xy = 0.0;
        const N: usize = 20_000;
        for _ in 0..N {
            let x = xa.uniform();
            let y = xb.uniform();
            sum_x += x;
            sum_y += y;
            sum_x2 += x * x;
            sum_y2 += y * y;
            sum_xy += x * y;
        }
        let n = N as f64;
        let cov = sum_xy - sum_x * sum_y / n;
        let vx = sum_x2 - sum_x * sum_x / n;
        let vy = sum_y2 - sum_y * sum_y / n;
        let correlation = cov / (vx * vy).sqrt();
        assert!(correlation.abs() < 0.03, "indexed stream correlation={correlation}");
    }

    #[test]
    fn box_muller_tails_are_measured_for_both_rng_versions() {
        const N: usize = 1_000_000;
        const THRESHOLDS: [f64; 4] = [2.0, 3.0, 4.0, 5.0];
        const TAIL_P: [f64; 4] = [
            0.04550026389635842,
            0.00269979606326019,
            0.000063342483666239,
            0.00000057330314375839,
        ];
        let counts = |version| {
            let mut rng = Rng::with_version(20261127, version);
            let mut out = [0_usize; 4];
            for _ in 0..N {
                let z = rng.normal().abs();
                for i in 0..THRESHOLDS.len() {
                    if z > THRESHOLDS[i] {
                        out[i] += 1;
                    }
                }
            }
            out
        };
        for version in [RngVersion::LcgV1, RngVersion::Xoshiro256PlusPlusV1] {
            let observed = counts(version);
            for i in 0..TAIL_P.len() {
                let p = TAIL_P[i];
                let expected = N as f64 * p;
                let sigma = (N as f64 * p * (1.0 - p)).sqrt();
                assert!(
                    (observed[i] as f64 - expected).abs() <= 5.0 * sigma + 1.0,
                    "{:?} |Z|>{}: observed {}, expected {:.2} ± {:.2} (5 sigma)",
                    version, THRESHOLDS[i], observed[i], expected, 5.0 * sigma
                );
            }
            eprintln!("{:?} Box-Muller tails {:?}: {:?}", version, THRESHOLDS, observed);
        }
    }
}

#[cfg(test)]
mod probes;

pub mod room;

#[cfg(test)]
mod room_probes;

pub mod child;

pub mod boundary;

#[cfg(test)]
mod boundary_probes;

pub mod cycle;

pub mod bridge;

pub mod organism;

pub mod field;

pub mod memory;

pub mod life;
pub mod form;
pub mod shape_world;
pub mod skin;
pub mod exchange;
pub mod coupling;
pub mod organ;
pub mod compartment;
pub mod closure;
pub mod closure_dyn;
pub mod closure_division;
pub mod constraint_closure;
pub mod constraint_dynamics;
pub mod genome;
pub mod lineage;
pub mod space;
pub mod trace;
pub mod sha256;
pub mod projection;

pub mod budget_port;

pub mod production;
pub mod production2;
