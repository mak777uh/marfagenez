# EXP-2026-4102 v3 — предпрогонная коррекция harness

Дата: 2026-11-29. Task SHA256: `8085b377d4925871a12e44a2052c6ed1e0cff4fdb206580ae8fe48d5729bac9e`. Exact base: `4efd39d6aac8e80ca0692f5d1e6c4ceb4ec18b66`.

## Обнаруженный интерфейсный дефект

На exact-base main-owned `core/src/bin/exp_dq5.rs` (SHA256 `1ad95c36c669daf1fccc5de7e817812c057794f759b5678ce88c4d22f949adfd`) summary CSV содержит девять колонок:

```text
L,v,seed,mode,sham,n,survivors,dose,continuous_dose
```

Здесь `dose` — фактическая дискретная сумма воздействий `sum(min(L,v*t), t=1..H)`, а `continuous_dose` — непрерывный аналитический интеграл из замороженной постановки. Main-integrated runner `b6fccfc0...` ожидает восемь колонок и падает на header assert; analyzer `c41efa19...` ожидает в поле `dose` именно аналитический интеграл. Leased-wrapper `4e0a16de...` ошибочно принимает только task version 2/hash `9710036e...`.

## Принятая операционная коррекция до любых результатов

Научные hypothesis, axes, seeds, controls, likelihood, AICc, fold-winner gates, tolerances и правило классификации не меняются.

- `dq5_run_v3.sh` принимает девять колонок base driver. В analysis summary поле `dose` заполняется из `continuous_dose`, поэтому frozen analyzer 1.0.3 остаётся побайтово неизменным (`c41efa19158db4e0f4705da451ed75dfac42d3e9c4427893f3125215ea680824`).
- Фактическая дискретная доза сохраняется в отдельной колонке `actual_discrete_dose`, а исходный nine-column stream остаётся в `*-combined.csv`.
- Runner проверяет равенство actual discrete dose между ramp, constant и sham для каждого `(L,v,seed)`; конкретный контроль поэтому сохраняет реально поданную сумму, а не только аналитический ориентир.
- `dq5_run_leased_v3.py` изменяет только task version/hash fence на v3 (`8085b377...`) и соответствующий label. Heartbeat/termination logic не меняется.
- Коррекция выполнена до dev/pilot/confirmatory и до просмотра каких-либо результатов v3. Она не является результатом научного анализа и не меняет preregistration.

## Хеши адаптера

```text
dq5_run_v3.sh       977eb053114acdc4bf91be823d0ee56b2537d12d92b068a9150d15f4f3a915fc
dq5_run_leased_v3.py 2393958d02a38237da966899af25158adaeb2299e2420fff5078442e4d32e5d9
dq5_analyze.py      c41efa19158db4e0f4705da451ed75dfac42d3e9c4427893f3125215ea680824
```

Syntax checks: `bash -n dq5_run_v3.sh` exit 0; Python compile для wrapper/analyzer exit 0; frozen analyzer self-test: `best_full=m2`, fold wins `m2=12`.

## Граница применимости

Это адаптер интерфейса, а не доказательство эквивалентности дискретной и непрерывной доз. Оба значения сохраняются и проверяются отдельно. Если scientific result зависит от выбора между ними, это должно быть отмечено как limitation; переопределять preregistered analytical offset post hoc запрещено.
