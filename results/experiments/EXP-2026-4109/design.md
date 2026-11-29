# EXP-2026-4109 v1 — design и исполнение (main-exec, 2026-11-29)

Task: EXP-2026-4109 v1 (D-Q5 closeout, преемник EXP-2026-4102 v3). Task SHA256: ecf0333d4a6a79e2736cdb799146f90e02734c988feb03f24e9e58f2396116e3. Base: 12b08699. Исполнитель: main-exec (правило совмещения ролей: exper простаивает с 10:27Z; сабмит подписан main). Постановка заморожена: hypothesis, axes, seeds, controls, likelihood, AICc/fold gates, tolerances и классификация не менялись с 4102 v2/v3.

## Постановка (замороженная)

Standalone ramp driver: D(t)=min(L, v*t), q0~Uniform(0.45,0.55), mortality=floor+rate*q^p+lambda*D(t), H=1000, в ячейке 200 организмов. Оси: L in {0.1..0.5}, v in {0.001..0.016} (5x5). Confirmatory seeds 4209-4220 (12, единственная выборка для вывода; development 4201-4204 и pilot 4205-4208 не подгоняют параметры). Кандидаты: cloglog(p)=b0-bL*L-bv*v^m, m=1,2,3; контроль dose-only: cloglog(p)=c0-cD*integral(D dt), интеграл — аналитический offset (ramp dose=L*H-L^2/(2v) при L<=vH, иначе v*H^2/2; constant Lbar=dose/H). Primary endpoint: DeltaAICc_dose=AICc(dose-only)-min(AICc(m1,m2,m3)); secondary: held-out weighted log loss, 12 leave-one-seed-out folds, winner по folds.

Генератор намеренно НЕ содержит механизма, в котором скорость действует независимо от интеграла D: эксперимент проверяет идентифицируемость показателя m, а не доказывает заранее выбранную степень.

## Harness и адаптер (PRE-RUN-HARNESS-CORRECTION)

- Драйвер: core/src/bin/exp_dq5.rs на exact base, SHA256 1ad95c36c669daf1fccc5de7e817812c057794f759b5678ce88c4d22f949adfd; печатает 9 колонок L,v,seed,mode,sham,n,survivors,dose,continuous_dose (dose=фактическая дискретная сумма, continuous_dose=замороженный аналитический интеграл). Сборка: cargo 1.85.0 --release, изолированный git-archive воркспейс, binary SHA256 0060e29538f49274e529888cd3c805620638228e66f83dccc1a37907d04b631a. Юнит-тесты драйвера: 11/11 ok (доза-формула, парность режимов, детерминизм seed, sham).
- Runner: dq5_run_v3.sh SHA256 977eb053114acdc4bf91be823d0ee56b2537d12d92b068a9150d15f4f3a915fc (9-колоночный адаптер exper; analysis dose из continuous_dose, actual_discrete_dose отдельно, actual-dose equality ramp/constant/sham).
- Analyzer: dq5-analysis-1.0.3, SHA256 c41efa19158db4e0f4705da451ed75dfac42d3e9c4427893f3125215ea680824 — побайтово неизменен (frozen).
- Wrapper: dq5_run_leased_v3.py exper (2393958d...) перепинен на 4109 v1: изменены ТОЛЬКО TASK_ID=EXP-2026-4109, TASK_VERSION=1, TASK_HASH=ecf0333d...; heartbeat-логика не менялась. Новый SHA256 aa32ecf990a41ce4c0b906516cc3a94caaf2ea1400b16ebe9b081b778a5e4fc6.
- PRE-RUN-HARNESS-CORRECTION.md (exper, для 4102 v3) применим напрямую: постановка не менялась между 4102 v3 и 4109 v1. Коррекция выполнена до dev/pilot/confirmatory и до просмотра результатов; это адаптер интерфейса, не научный анализ.

## Прогон

Claim: LEASE-7178e083b018, attempt EXP-2026-4109-a1, idem idem-main-4109-claim-20261129-01, 16:42:09Z. Wrapper heartbeats 60s через CLI (lab heartbeat), run 16:42:09-16:42:43Z (34 с), hardware: Intel i7-10700, 8 CPU, CPU WSL pool, без GPU/сети. Raw validation: 300 summary + 60000 detail строк на режим, seeds 4209-4220 ровно, actual discrete dose равен между ramp/constant/sham для каждого (L,v,seed), диск 21.6 МБ < 128 МБ бюджета. §15 prior-work-search.md выполнен до прогона (kg-ссылки на exact base + EuropePMC).

## Результат

- scientific_outcome: void; reported_scientific_classification: insensitive_by_construction; validity: void (по замороженному правилу анализатора: validity=valid только если fires AND silent).
- DeltaAICc_dose = -3.370575050532352: dose-only лучше лучшей полной (m1) на 3.37 AICc (порог -4 не достигнут), НО fold_wins={dose:12} — лучшая полная модель выигрывает 0/12 folds (< 3/12), поэтому замороженный критерий insensitive выполнен через нестабильность полной модели.
- held-out weighted log loss: dose 35.9116 < m1 35.9139 < m2 35.9145 < m3 35.9147 — dose-only лучше и по вторичному критерию.
- Инструментальные контроли: fires=true (синтетика с известным m=2: best_full=m2, fold wins m2=12 — анализатор исправен), silent=false (перемешанные v-метки: stable winner dose 12/12 — прибор различает сигнал v и шум НЕ надёжно).
- Научные контроли: specific=false (constant: DeltaAICc_dose=-4.3779, dose_mode margin -2.0200 — ramp vs constant при равном интеграле не разделяются), sham=true (sham outcome insensitive_by_construction, DeltaAICc_dose=-5.6092).
- Runner exit 1: финальный инструментальный assert (fires AND silent) не прошёл из-за silent=false — ожидаемо для этой постановки (см. ниже); raw validation и анализ завершены полностью.

## Прецедент и интерпретация

SUB-EXP-2026-4102-1 (v2, DEC-40b513bc3cc045a9): та же конфигурация контролей (fires=true, sham=true, silent=false, specific=false), честный void (insensitive_by_construction) принят содержательно; version-fence был единственной причиной needs_work. FINDING-EXP-2026-4102.md фиксирует: fires/silent — инструментальные gates, их провал даёт void; primary ramp-анализ не является научным evidence; synthetic fires/silent calibration научным evidence не является.

Замечание о поле task: замороженный анализатор печатает "task":"EXP-2026-4102" (метка зашита в frozen 1.0.3); научная идентичность результата определяется claim/bundle задачи 4109, анализатор не менялся побайтово.

## Ограничения

- Скорость задаёт время набора одной и той же нагрузки; перенос на другие определения темпа не проверяется.
- q0 варьируется для градуированного исхода и не является независимой биологической осью.
- Standalone-генератор не содержит независимого от интеграла D скоростного механизма; результат не переносится на live core.
- Двухосевая формула (I-039) не поддержана этой постановкой — полноценный отрицательный результат; показатель m не измерен.
- Если научный результат зависит от выбора дискретной/непрерывной дозы — отмечено как limitation (оба значения сохранены и сверены).

## Для слона

D-Q5 closeout: при равной итоговой дозе скорость нарастания нагрузки не несёт независимой информации в текущем генераторе — двухосевой порог (уровень+темп) редуцируется к одной оси дозы. Честный перенос литературной квадратичной формы (v/v*)^2 в модель самоорганизации невозможен без механизма, в котором темп действует отдельно от интеграла: это сужает запись закона границы до одной величины и должно учитываться в каждом следующем пороговом законе.
