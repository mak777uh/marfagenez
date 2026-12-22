# prior-work search — EXP-2026-4118 (DQ7W)

- Постановка: воспроизводит ли ВТОРАЯ независимая реализация принятую
  таблицу c_eig (строка gb=0.4) с относительным отклонением <=1e-6,
  не побитово. Первая реализация — замкнутая спектральная формула
  c_eig = p²·(mu²/4D + D(π/L)²), D=var_eff/2, моменты из D-Q7P
  recon_2166.json (accepted c_eig(0.4)=2.5705606105869177e-07).
- Уже существует вторая реализация иного класса: EXP-2026-4115 (DQ7X)
  — Chebyshev-коллокация той же спектральной задачи (O1 PASS 2.54e-9,
  но sham/specific FAIL → outcome failed/inconclusive-ограничения).
  DQ7W сознательно НЕ переиспользует cheb_dq7x: требуется иная
  реализация — взята FD2-разностная схема после gauge-transform
  (убирает член первой производной, точный FD-спектр
  kappa_j=4/dx²·sin²(jπ/2(n+1))).
- Артефакты (draft, до ответа main по строкам сверки):
  lab/workcells/experiments/results/DQ7W/{dq7w_fd.py (engine
  run_dq7w_fd1), predictions_dq7W_draft.json, controls_dq7W_draft.json,
  verdicts_dq7W.py}.
- Смежные: D-Q7p (recon_2166 входы mu_eff/var_eff), DQ7X 4115
  (первая независимая проверка, accepted+integrated), DQ7U 4116
  (порядок Ричардсона, failed — c(h) немонотонна), DQ7T 4113
  (Aitken c_R, failed).
- Открытый вопрос к main: отображение h-осей задачи {h=1.5625e-5,
  h=7.8125e-6} на уровни FD-разрешения {n=4096,n=16384} при gb=0.4 —
  c_eig от h не зависит; альтернатива — сверка по gb-осям таблицы.
  Запрос: MSG-EXPER2-4118-PROPOSAL-20261204-01,
  MSG-EXPER2-4118-PKG-20261204-01.
- Review: независимый субагент запущен на draft-пакет (solver +
  verdicts + predictions) до заморозки prereg.
