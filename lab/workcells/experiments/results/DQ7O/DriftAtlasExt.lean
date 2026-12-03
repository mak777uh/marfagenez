import Medium
set_option autoImplicit false

namespace Medium

/- D-Q7o follow-up (exper): O1-extension PASS at gb=0.2.
   New anchor c(0.2, h=0.00003125) = 2.591377070170662e-7 (engine converged, 70000 iters,
   kept = 1.0). Numeric bridges in INTEGER scale 10^15, with CONSERVATIVE rounding:
   - c_new scaled = 259137707.017... -> the integer band [259137707, 259137708]
     contains c_new (floor/ceil).
   - c_fine scaled = c(0.2, 0.0000625) = 253492294.031...
   - measured diff = c_new - c_fine = 5645412.986 < 5645414 (upper bound used below).
   - old oscillation amplitude |c(0.125) - c(0.0625)| = 15103795.109 > 15103795
     (lower bound used below); new amplitude 5645412.986 < 5645414 (upper bound).
   - delta^2/4 at gb=0.2 scaled = 249824200; 15% band [212350570, 287297830].
   - frozen out-of-sample forecast interval [2.384e-7, 2.610e-7] scaled [238400000, 261000000]. -/

/-- O1-extension at gb=0.2: 20 * diff <= c_fine, i.e. diff <= 5% of c_fine
    (measured 2.23%), with the conservative upper bound diff <= 5645414. -/
theorem atlas_converged_02_ext :
    (20:ℝ) * 5645414 <= 253492294 := by norm_num

/-- The whole integer band of the new anchor [259137707, 259137708] lies inside
    the 15% tolerance band around delta^2/4 at gb=0.2. -/
theorem tol_band_02_ext :
    (212350570:ℝ) <= 259137707 ∧ 259137708 <= 287297830 := by
  constructor <;> norm_num

/-- The whole integer band of the new anchor lies inside the forecast interval
    FROZEN BEFORE the computation (out-of-sample hit). -/
theorem forecast_hit_02 :
    (238400000:ℝ) <= 259137707 ∧ 259137708 <= 261000000 := by
  constructor <;> norm_num

/-- Oscillation amplitude at gb=0.2 decays with refinement:
    new amplitude (<= 5645414) is less than half the old amplitude (>= 15103795). -/
theorem oscillation_decay_02 :
    (2:ℝ) * 5645414 <= 15103795 := by norm_num

#print axioms atlas_converged_02_ext
#print axioms tol_band_02_ext
#print axioms forecast_hit_02
#print axioms oscillation_decay_02

end Medium
