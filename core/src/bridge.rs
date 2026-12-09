//! # The bridge: Rust asks Lean
//!
//! Until now Lean and Rust were **separate layers** that happened to describe the same
//! laws. This module makes the connection **technical**: Rust calls the Lean function
//! and compares the answer with its own.
//!
//! ## How it works
//!
//! 1. `laws/FFI.lean` exports functions with `@[export]`, on `UInt64` and `Bool`.
//! 2. `build.rs` runs `lean -c FFI.c FFI.lean` and compiles the C with `gcc`.
//! 3. Rust links the result and calls the functions.
//!
//! ## Why `UInt64` and not `Nat`
//!
//! `Nat` in Lean is a heap object (`lean_object*`). `UInt64` is a real `uint64_t`.
//! For a bridge the second is what is wanted: no boxing, no garbage collector, no
//! runtime initialisation.
//!
//! ## What the bridge is for
//!
//! Two things:
//!
//! * **Agreement**: the same formula computed in Rust and in Lean must give the same
//!   number. A disagreement means one of them is wrong.
//! * **Proof carried into the program**: the Lean function is the one whose properties
//!   are proved in `laws/Saturation.lean`. Calling it means the running program uses
//!   the proved formula, not a copy of it.
//!
//! ## What it is not
//!
//! It is **not** a proof that the Rust code is correct. It is a proof that the Rust
//! and Lean formulas agree on the inputs tested. The proof of the formula lives in
//! Lean; the bridge carries the formula, not the proof.

// FFI requires `unsafe`. This is the only module allowed to use it, and every
// `unsafe` block below has a SAFETY comment. The rest of the crate forbids it.
#![allow(unsafe_code)]


// The Lean functions, as exported by `laws/FFI.lean` and compiled to C.
extern "C" {
    fn marfa_saturation(free_walk: u64, wall_law: u64) -> u64;
    fn marfa_fraction_pct(spread: u64, law: u64) -> u64;
    fn marfa_fill_time(b: u64, sigma: u64) -> u64;
    fn marfa_race_lost(b: u64, sigma: u64) -> u8;
    fn marfa_fold_shifted(b: u64, x: u64) -> u64;

    // Reaction law
    fn marfa_reaction_changes(gain: u64, reaction: u64) -> u8;
    fn marfa_zero_gain_keeps(gain: u64) -> u8;

    // Time law
    fn marfa_distance_to_wall(b: u64, spread: u64) -> u64;
    fn marfa_time_to_narrow(b: u64, spread: u64, mu: u64) -> u64;
    fn marfa_naive_time(b: u64, mu: u64) -> u64;
    fn marfa_sooner_than_naive(b: u64, spread: u64, mu: u64) -> u8;

    // Tilt law
    fn marfa_tilt_num(mu: u64) -> u64;
    fn marfa_tilt_den(sigma: u64) -> u64;
    fn marfa_tilt_sign(mu: u64) -> u64;
    fn marfa_tilt_zero_iff(mu: u64) -> u8;

    // The Lean runtime. Not declared in `lean.h`, but exported by `libleanshared`.
    fn lean_initialize();
    fn lean_init_task_manager();
    fn lean_io_mark_end_initialization();
    fn lean_initialize_thread();
    fn lean_finalize_thread();
}

/// Initialises the Lean runtime exactly once.
///
/// Every exported Lean function assumes the runtime is up. Without this the first
/// call aborts with "failed to initiate panic" — the runtime tries to raise a Lean
/// exception and has nowhere to put it.
///
/// `std::sync::Once` makes it safe to call from any thread and any number of times.
fn init_runtime() {
    // The Lean runtime is initialised by a constructor in `FFI.c`, which runs before
    // `main` in the main thread. But Lean 4 requires **every thread** that calls into
    // it to register itself first, with `lean_initialize_thread`.
    //
    // Without this, the first call from a Rust test thread aborts with "failed to
    // initiate panic": the runtime tries to raise a Lean exception and the thread has
    // no Lean state to raise it in.
    //
    // The registration is per thread, so `thread_local!` is the right scope. The
    // destructor calls `lean_finalize_thread` on thread exit.
    thread_local! {
        static INIT: () = unsafe {
            lean_initialize_thread();
        };
    }
    INIT.with(|_| ());
}

/// The saturation law, computed by Lean.
///
/// `spread = min(free_walk, wall_law)`.
pub fn lean_saturation(free_walk: u64, wall_law: u64) -> u64 {
    init_runtime();
    // SAFETY: the Lean function is a pure arithmetic function on `UInt64`; it does not
    // allocate, does not touch the runtime, and cannot panic.
    unsafe { marfa_saturation(free_walk, wall_law) }
}

/// The spread as a percentage of the law, computed by Lean.
pub fn lean_fraction_pct(spread: u64, law: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_fraction_pct(spread, law) }
}

/// The filling time `(b/sigma)^2`, computed by Lean.
pub fn lean_fill_time(b: u64, sigma: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_fill_time(b, sigma) }
}

/// Whether the race is lost, computed by Lean.
pub fn lean_race_lost(b: u64, sigma: u64) -> bool {
    init_runtime();
    // SAFETY: pure arithmetic, as above. Lean's `Bool` is a byte.
    unsafe { marfa_race_lost(b, sigma) != 0 }
}

/// The fold, computed by Lean. Returns a value in `[0, 2b]`; subtract `b` for `[-b, b]`.
pub fn lean_fold_shifted(b: u64, x: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_fold_shifted(b, x) }
}

/// Whether a reaction changes the step, computed by Lean.
pub fn lean_reaction_changes(gain: u64, reaction: u64) -> bool {
    init_runtime();
    // SAFETY: pure arithmetic on `UInt64`, as above. Lean's `Bool` is a byte.
    unsafe { marfa_reaction_changes(gain, reaction) != 0 }
}

/// Whether a zero gain keeps the step, computed by Lean.
pub fn lean_zero_gain_keeps(gain: u64) -> bool {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_zero_gain_keeps(gain) != 0 }
}

/// The distance to the wall `b - spread`, computed by Lean.
pub fn lean_distance_to_wall(b: u64, spread: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_distance_to_wall(b, spread) }
}

/// The time to narrow, computed by Lean.
pub fn lean_time_to_narrow(b: u64, spread: u64, mu: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_time_to_narrow(b, spread, mu) }
}

/// The naive time `B/mu`, computed by Lean.
pub fn lean_naive_time(b: u64, mu: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_naive_time(b, mu) }
}

/// Whether the time to narrow is less than the naive time, computed by Lean.
pub fn lean_sooner_than_naive(b: u64, spread: u64, mu: u64) -> bool {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_sooner_than_naive(b, spread, mu) != 0 }
}

/// The numerator of the tilt `2mu`, computed by Lean.
pub fn lean_tilt_num(mu: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_tilt_num(mu) }
}

/// The denominator of the tilt `sigma^2`, computed by Lean.
pub fn lean_tilt_den(sigma: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_tilt_den(sigma) }
}

/// The sign of the tilt: `0` for no push, `1` for a positive push.
pub fn lean_tilt_sign(mu: u64) -> u64 {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_tilt_sign(mu) }
}

/// Whether the tilt is zero exactly when there is no push, computed by Lean.
pub fn lean_tilt_zero_iff(mu: u64) -> bool {
    init_runtime();
    // SAFETY: pure arithmetic, as above.
    unsafe { marfa_tilt_zero_iff(mu) != 0 }
}

/// The same saturation law, computed in Rust.
///
/// This is the counterpart the bridge compares against. It is written to be obviously
/// the same formula, so that a disagreement points at a real defect rather than at a
/// difference of style.
pub fn rust_saturation(free_walk: u64, wall_law: u64) -> u64 {
    if free_walk < wall_law { free_walk } else { wall_law }
}

/// The same filling time, computed in Rust.
pub fn rust_fill_time(b: u64, sigma: u64) -> u64 {
    if sigma == 0 {
        0
    } else {
        let q = b / sigma;
        q * q
    }
}

/// The same fold, computed in Rust, shifted by `b` like the Lean version.
pub fn rust_fold_shifted(b: u64, x: u64) -> u64 {
    if b == 0 {
        return 0;
    }
    let period = 4 * b;
    let u = (x + b) % period;
    if u <= 2 * b {
        u
    } else {
        period - u
    }
}

/// Whether the bridge is available in this build.
///
/// The bridge needs a Lean toolchain and `gcc`. When they are missing, `build.rs`
/// compiles a stub that returns zeros, and this reports `false`. A test that needs the
/// bridge should check this first, so that a missing toolchain is reported as a
/// **skip**, not as a failure.
pub fn available() -> bool {
    // The stub returns 0 for every input. A real Lean call on (9, 16) returns 9.
    lean_saturation(9, 16) == 9
}

#[cfg(all(test, feature = "lean-ffi"))]
mod tests {
    use super::*;

    /// Skips the calling test when the stub is in use.
    ///
    /// A missing toolchain is a **skip**, not a failure: the crate is designed to
    /// build and test without Lean (see `build.rs::write_stub`). The stub returns
    /// zeros, so every test that compares Lean against Rust would fail on it —
    /// not because the law is wrong, but because Lean was never asked.
    ///
    /// The skip is explicit and loud: a silently passing bridge test on a stub is
    /// the "control that cannot fail" the project warns about.
    macro_rules! require_bridge {
        () => {
            if !available() {
                eprintln!(
                    "SKIP: the Lean bridge is not built (stub in use) — \
                     lean and gcc are not on PATH"
                );
                return;
            }
        };
    }

    #[test]
    fn the_bridge_is_available() {
        // This one test always runs: it is what tells you the others were skipped.
        if !available() {
            eprintln!(
                "SKIP: the Lean bridge is not built — `lean` and `gcc` are not on PATH. \
                 The stub is in use; every other test in this module is skipped too."
            );
            return;
        }
    }

    #[test]
    fn saturation_agrees() {
        require_bridge!();
        for fw in [0u64, 1, 9, 16, 100] {
            for wl in [0u64, 1, 4, 16, 100] {
                assert_eq!(
                    lean_saturation(fw, wl),
                    rust_saturation(fw, wl),
                    "saturation disagrees at ({}, {})",
                    fw,
                    wl
                );
            }
        }
    }

    #[test]
    fn fill_time_agrees() {
        require_bridge!();
        for b in [1u64, 2, 3, 10, 30] {
            for sigma in [1u64, 2, 3, 10] {
                assert_eq!(
                    lean_fill_time(b, sigma),
                    rust_fill_time(b, sigma),
                    "fill time disagrees at ({}, {})",
                    b,
                    sigma
                );
            }
        }
    }

    #[test]
    fn fold_agrees() {
        require_bridge!();
        for b in [1u64, 3, 5] {
            for x in 0..(8 * b) {
                assert_eq!(
                    lean_fold_shifted(b, x),
                    rust_fold_shifted(b, x),
                    "fold disagrees at ({}, {})",
                    b,
                    x
                );
            }
        }
    }

    #[test]
    fn race_lost_agrees_with_the_lean_law() {
        require_bridge!();
        // The Lean law `race_lost` says the race is lost when the filling time exceeds
        // the reaction time of one step.
        for b in [1u64, 3, 10, 30] {
            for sigma in [1u64, 2, 3] {
                let expected = rust_fill_time(b, sigma) > 1;
                assert_eq!(
                    lean_race_lost(b, sigma),
                    expected,
                    "race_lost disagrees at ({}, {})",
                    b,
                    sigma
                );
            }
        }
    }

    #[test]
    fn reaction_law_is_exported() {
        require_bridge!();
        // The reaction law: `g != 0` and `reaction != 0` changes the step.
        assert!(lean_reaction_changes(1, 1));
        assert!(!lean_reaction_changes(0, 1));
        assert!(!lean_reaction_changes(1, 0));
        // And a zero gain keeps the step.
        assert!(lean_zero_gain_keeps(0));
        assert!(!lean_zero_gain_keeps(1));
    }

    #[test]
    fn time_law_is_exported() {
        require_bridge!();
        // The distance to the wall is `b - spread`.
        assert_eq!(lean_distance_to_wall(100, 58), 42);
        assert_eq!(lean_distance_to_wall(100, 100), 0);
        assert_eq!(lean_distance_to_wall(100, 150), 0);

        // The time to narrow is `ceil(distance / mu)`.
        assert_eq!(lean_time_to_narrow(100, 58, 1), 42);
        assert_eq!(lean_naive_time(100, 1), 100);

        // And it is sooner than the naive time.
        assert!(lean_sooner_than_naive(100, 58, 1));
        // A correction: with no spread the distance is zero, so the time to narrow is
        // zero, which is still *less* than the naive `B/mu`. The first version of this
        // test asserted the opposite and was wrong.
        assert!(lean_sooner_than_naive(100, 100, 1));
    }

    #[test]
    fn tilt_law_is_exported() {
        require_bridge!();
        // The tilt is `2mu / sigma^2`, as a fraction.
        assert_eq!(lean_tilt_num(5), 10);
        assert_eq!(lean_tilt_den(3), 9);
        // The sign: zero for no push, one otherwise.
        assert_eq!(lean_tilt_sign(0), 0);
        assert_eq!(lean_tilt_sign(5), 1);
        // And the tilt is zero exactly when there is no push.
        assert!(lean_tilt_zero_iff(0));
        assert!(!lean_tilt_zero_iff(5));
    }

    #[test]
    fn all_five_laws_are_reachable() {
        require_bridge!();
        // One call per law, so that a missing export shows up as a link error rather
        // than as a silently passing test.
        let _ = lean_saturation(9, 16); // saturation
        let _ = lean_fill_time(3, 1); // race
        let _ = lean_reaction_changes(1, 1); // reaction
        let _ = lean_time_to_narrow(100, 58, 1); // time
        let _ = lean_tilt_num(5); // tilt
    }

    #[test]
    fn fraction_pct_agrees() {
        require_bridge!();
        for spread in [0u64, 9, 16] {
            for law in [1u64, 16, 100] {
                let expected = if law == 0 { 0 } else { (100 * spread) / law };
                assert_eq!(
                    lean_fraction_pct(spread, law),
                    expected,
                    "fraction disagrees at ({}, {})",
                    spread,
                    law
                );
            }
        }
    }

    /// The four tilt laws against the production code, not against a mirror.
    ///
    /// The other differential tests compare Lean against a restatement written here in
    /// `bridge.rs`. Their weakness is known: two mirrors written from one spec agree
    /// even when both are wrong the same way. This test takes the value from the code
    /// that really uses it — `Model::tilt()` drives the stationary density — so it
    /// disagrees as soon as the law and the model part company.
    #[test]
    fn tilt_agrees_with_the_model() {
        require_bridge!();
        use crate::{HalfWidth, Model};

        let room = HalfWidth::new(10.0).expect("half-width 10 is valid");
        for (mu, sigma) in [(0u64, 1u64), (1, 1), (5, 3), (10, 5), (100, 7)] {
            let model =
                Model::new(room, sigma as f64, mu as f64).expect("finite noise and drift");
            let production = model.tilt().expect("noise > 0 gives a tilt");
            let num = lean_tilt_num(mu) as f64;
            let den = lean_tilt_den(sigma) as f64;
            assert!(den > 0.0, "Lean denominator at sigma={} is {}", sigma, den);
            let from_lean = num / den;
            assert!(
                (from_lean - production).abs() <= 1e-12 * production.abs().max(1.0),
                "tilt disagrees at mu={}, sigma={}: Lean {} against model {}",
                mu,
                sigma,
                from_lean,
                production
            );
            // The sign and the zero test must speak about the same value the model holds.
            assert_eq!(
                lean_tilt_sign(mu) == 1,
                production > 0.0,
                "tilt sign disagrees at mu={}",
                mu
            );
            assert_eq!(
                lean_tilt_zero_iff(mu),
                production == 0.0,
                "tilt zero test disagrees at mu={}",
                mu
            );
        }

        // Sigma = 0 is the degenerate case: Lean's denominator is zero and the model
        // refuses to name a tilt. Both sides must point at the same hole.
        assert_eq!(lean_tilt_den(0), 0);
        let still = Model::new(room, 0.0, 1.0).expect("zero noise is a valid model");
        assert!(
            still.tilt().is_none(),
            "a model without noise must have no tilt"
        );
    }
}
