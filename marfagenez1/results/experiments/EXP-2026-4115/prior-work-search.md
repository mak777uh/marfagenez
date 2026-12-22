# prior-work search — EXP-2026-4115 (DQ7X)

- Постановка: независимая проверка c_eig — величины, к которой сходится
  Айтен-оценка c_R в серии D-Q7 (h→0 экстраполяция FFT-движка).
  Аналитика: c_eig = p²·(mu²/4D + D(π/L)²), D=var_eff/2, моменты GH-320
  из D-Q7P recon_2166.json (exact). Medium.bm_principality (Lean).
- Исключено по постановке задачи: та же FFT-схема с другим h — это не
  независимый метод (запрещено parameters.not_method).
- Выбран метод: Chebyshev–Lobatto коллокация (Trefethen cheb) собственной
  задачи D·φ'' + mu·φ' + λ·φ = 0, φ(A)=φ(B)=0 на [ln0.4, ln6],
  N=64 (sham N=128). Глобальная спектральная дискретизация, не итерация.
- Артефакты: lab/workcells/experiments/results/DQ7X/{cheb_dq7x.py,
  predictions_dq7x.json (prereg v2 sha af5f2f46…, frozen pre-run),
  controls.json (sha 768733cd…, frozen pre-run), verdicts_dq7x.py}.
- Смежные: D-Q7p (recon), D-Q7q/r/s (серия c(h), SUB-EXP-2026-4110-2
  accepted), D-Q7-PIPE 4112/4114 (идут), DQ7U 4116 (порядок Ричардсона).
- Review: 3 раунда independent subagent; раунды 1-2 CHANGES-REQUESTED,
  дефекты закрыты (reality-гейт im_over_re, outcome mapping, sha-пины,
  completeness-gate, specific tol 1e-6, p²-оговорка).
