# prior-work search — EXP-2026-4113 (DQ7T)

- D-Q7r-PIPE (EXP-2026-4112, ACCEPTED): governed reproduction серии D-Q7r, run_dq7r_ck.py — FFT-итерация D-Q7, чекпойнт/resume. Движок DQ7T — clone той же схемы (identical physics, new frozen coefficients).
- D-Q7L (EXP-2026-4114, in progress): та же серия классов; DQ7T решает иную теоретическую ветвь (t-coefficient / wall variant, design EXP-DQ7T-F1).
- D-Q7s/V/R — закрытые ветви ε_res-замыкания на gb={0.2,0.4,0.8}; DQ7T независима, не трогает ε_res.
- Prereg predictions_dq7t.json заморожен до прогона; controls.json заморожен; независимое review approved (round 2 после исправления вердикт-логики).
- Прогоны /root/exper-work/dq7T/: gb=0.2 и gb=0.4 h=7.8125e-6 (точки сетки 5×3 по design), tol=1e-6.
