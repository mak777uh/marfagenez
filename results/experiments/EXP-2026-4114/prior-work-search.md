# prior-work search — EXP-2026-4114 (DQ7L-PIPE)

- D-Q7r-PIPE (EXP-2026-4112, ACCEPTED): governed reproduction серии D-Q7r, драйвер run_dq7r_ck.py — тот же FFT-движок, чекпойнт/resume. Якорь c3(L,gb=0.4,h=1.5625e-5)=2.5714251695270667e-07.
- D-Q7s (EXP-2026-4110, accepted): gb=0.2 третья сетка; ε_res-замыкание подтверждено на gb={0.2,0.4,0.8}.
- D-Q7L — родственная серия: c_eig(L) и c_bulk_no_wall_term заморожены в prereg predictions_dq7L_pipe.json до прогонов; wall-term селективность проверяется O5 (sham wall-off).
- diag-ран /root/exper-work/dq7L-diag/ (run_dq7L_diag_pad2): та же физика h=6.25e-5 lscale=2.0 с N=524288 — прошёл it=126000, где governed N=262144 дважды умер; c=2.4806153720254287e-07. Использован как дискриминатор N-зависимого FFT-артефакта, подстановка в governed-серию — только по решению main.
- Точки серии gb=0.4: lscale=0.5 (L/2) 3/3 COMPLETE @32k; lscale=1.0 silent @94k; lscale=2.0 (2L): h=3.125e-5 COMPLETE @148k c=2.4872424887308363e-07, h=1.5625e-5 в работе, h=6.25e-5 дважды mass-vanished @126k.
