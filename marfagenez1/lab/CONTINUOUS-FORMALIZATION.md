# Continuous Formalization — объединённый план реализации

**Дата:** 2026-11-30  
**Цель:** связать KG, формулы Lean, эксперименты и литературный поиск в один воспроизводимый цикл, используя существующий `lab/` и SQLite Control Plane.  
**Ограничение:** изменения этой серии находятся в отдельной ветке; `master` не изменяется и ничего не сливается.

## Архитектурное решение

Не строить новый агентный runtime, очередь или бесконечный watcher. Источником истины остаются KG/литературная карта, версии task/submission и hash-chained `lab/state/control.db`. Событийный сигнал возникает только после main-owned `Integration.finish`, когда bundle уже прошёл intake, trusted validation, Decision и интеграцию.

```text
accepted integration
  -> audit event (same SQLite transaction)
  -> durable consumer cursor (at-least-once)
  -> formula opportunity candidate
  -> main publishes MATH task
  -> formulas workcell / Lean steward
  -> formula-context snapshot
  -> experiment and formula-guided literature search
  -> next accepted integration
```

Event payload не исполняет команды и не создаёт задачу напрямую. Consumer обязан делать обработку идемпотентной по `seq + event_hash`; ack — только после завершения действия. Ретроспективный replay — явный.

## Научная модель статусов

Не использовать один Claim State Machine вместо независимых осей:

| Ось | Смысл | Примеры |
|---|---|---|
| opportunity | готовность рабочего процесса | hypothesis, data_pending, ready_for_formalization, formalized, closed |
| knowledge | научное состояние | hypothesis, supported, contested, refuted, bounded, superseded |
| formal | состояние Lean-артефакта/проверки | not_started, staged, compiles, proof_closed, axioms_reviewed, statement_reviewed, verified_in_model, blocked, technical_failure |
| empirical | поддержка данными | not_evaluated, supported, contested, refuted, bounded, inconclusive |

- `lake build` зелёный означает только компиляцию; отдельными проверками ловятся `sorry`, `admit`, `sorryAx`, недопустимые axioms, обходы kernel и statement drift.
- Ошибка Lean, timeout, отсутствующая зависимость или сломанный environment — техническая/формальная проблема, не scientific refutation.
- Научное `refuted` требует корректного контрпримера/эмпирического свидетельства при совпадающих объекте и условиях.
- Неизвестный эмпирический порог моделируется параметром и явными условиями. Эксперимент оценивает параметр и область применимости, но не превращается в доказательство Lean.

## Этапы внедрения

### P0 — безопасный event spine (частично реализован этой веткой)
- использовать audit log как transactional outbox; consumer cursor хранить в SQLite;
- event `integration.finish` содержит task/version/department/bundle hash и paths;
- чтение без ack, строгий ordered ack по seq/hash, at-least-once delivery;
- one-shot CLI, без daemon/poll loop;
- тесты migration, replay, idempotent ack, wrong-hash и ordering.
**Acceptance:** event существует только при успешно завершённой Integration; re-init не повторяет миграцию; потеря consumer после чтения приводит к replay, а не потере события.

### P1 — detector mathematical opportunities (пилот реализован в ветке)

- Контракт formula-opportunity/v1 и one-shot consumer lab/formula_opportunity_detector.py добавлены.
- Consumer читает transactional integration.finish, сравнивает pinned head_before/head_after только если изменён kg/nodes.jsonl, и анализирует diff новых/изменённых node IDs.
- Сейчас detector поднимает кандидатов по трём классам: новая/изменённая formula record; новый/изменённый claim с прямой ссылкой на formula; новый/изменённый открытый Gap с разрешаемыми endpoint/evidence references.
- JSON candidates и event receipts атомарно сохраняются в игнорируемом runtime-каталоге lab/state/formula-opportunities/{candidates,events}/. Receipt pin-ит SHA-256 каждого candidate artifact. Запись отказывает при symlink output directories и при конфликте с уже существующим артефактом. Ack делается только после сохранения всех outputs. Доставка at-least-once; повторная обработка требует byte-identical artifacts. Порядок детекции при лимите: open Gap → claim/formula links → formula records.
- При текущем KG, где нет Lean AST/symbol definition index, кандидат получает data_pending; это ожидаемый честный результат, не провал детектора. Ready допускается только когда formula record содержит явные math.statement, typed math.structure, math.symbols, units и assumptions; для Gap/claim-link нужен отдельный data.formal_statement. Он не меняет KG и не публикует MATH-задачу.
- Main CLI автоматически запускает one-shot consumer из `lab/cli/main.py integration-finish`: consumer регистрируется **до** `Integration.finish`, затем уже зафиксированное событие обрабатывается bounded batch drain (до 10 × 100 событий). Результат math post-processing возвращается вместе с integration receipt. При ошибке Integration остаётся integrated, событие не ack-ается, CLI возвращает ненулевой код и даёт retry-команду `python3 lab/formula_opportunity_detector.py`; cursor не теряет событие. Повторный запуск `integration-finish`/consumer безопасен.
- Ручной replay/операционный запуск остаётся доступен: `python3 lab/formula_opportunity_detector.py`; первоначальная регистрация consumer через `--register` (начинает с текущего audit head) или явный backfill `--register --from-seq 0`.
- **Q-189 integration:** when a committed `integration.finish` changes `kg/nodes.jsonl`, the same one-shot P1 consumer now runs `lab/math_graph_scout.py` logic on the exact event `head_after`. It pins the same KG/PILOT/literature-reading/checker source commit, writes the immutable crosswalk/evidence card under `lab/state/math-scout/`, then writes the event receipt, and only then acknowledges the event. If the scout or immutable write fails, no event ack is issued; replay is safe. Events with no changed KG node IDs skip the scout. Dry-run computes the preview without writing the scout artifact or acknowledging.
- The scout output remains candidate-only: no KG/literature mutation, Lean execution, task publication or daemon. Main still decides whether to open a MATH task; formula records without the exact machine schema remain `data_pending`.
**Acceptance:** pinned graph diff, deterministic ID, idempotent writes/replay, schema-critical payload validation, no cursor ack after write conflict; tests покрывают Gap/formula/claim candidates, irrelevant events и no-ack on conflict. Полные tests/gates должны быть исполнены интегрирующим агентом.

### P2 — Lean trusted runner (prototype есть; этап остаётся блокирующим)
- В отдельной ветке добавлен lab/validators/lean_candidate_runner.py: строгий request hash, pinned base/candidate commits, проверка ancestry и чистоты trusted checkout, ограничение candidate diff только Lean-файлами laws/Medium и laws/Legacy, проверка что source target module реально изменён кандидатом.
- Добавлены request/result schemas и unit fixtures для входа, лексического фильтра, путей, diff parser, аксиом и безопасной записи артефактов.
- Prototype собирает candidate overlay из git archive pinned base, применяет только разрешённые Lean blobs; запускает lake build и lake build Legacy через обязательный Bubblewrap без unsandboxed fallback; проверяет точный statement через Lean type checker и транзитивные axioms через Lean.collectAxioms.
- В source-policy проверяются sorry, admit, sorryAx, axiom, любой unsafe-токен и debug.skipKernelTC; комментарии и строковые литералы не сканируются как код. Целевая константа должна быть theorem declaration (Lean ConstantInfo.thmInfo), не произвольным def.
- Prototype не подключён к Control Plane, не выдаёт validation/v1, не регистрируется как profile и не запускается автоматически.
- Sandbox требует user/IPC/PID/network/UTS namespaces в обязательном режиме, очищает inherited environment и возвращает только allowlist; scratch /tmp tmpfs ограничен 1 GiB. Build dir всё ещё не имеет aggregate disk quota.
- Блокирующие trust gaps: не закреплён и не проверен digest sandbox image; не доказана целостность Lean binaries и prebuilt Mathlib .olean cache (Git revision пакета недостаточен); нет строгой общей disk quota для .lake/build; Bubblewrap mount/userns поведение и атаки на границы не прошли independent red-team; unit tests и end-to-end на закреплённом образе не исполнены.
- После закрытия trust gaps: pinned registered profile, trusted validation-service transport, negative fixtures, exact statement/type hash, axiom allowlist, provenance capture, independent Lean steward review; main отдельно принимает Decision. Полный run.sh all остаётся final integration gate.
**Acceptance:** только после проверяемого sandbox/cache/toolchain trust root, независимого red-team, отрицательных и положительных fixtures, воспроизводимого end-to-end CI и аутентифицированного validation service. До этого автоматический runner НЕ включать и профиль не регистрировать.

### P3 — Lean index
Генерируемый индекс связывает KG `F-*` с Lean declaration: full name, module/file, source commit, statement hash, Lean/Mathlib versions, dependencies, axioms, target build verdict, assumptions и empirical links. `formalizes`/`proves_under_assumptions`/`implements`/`empirically_supported_by` — разные связи, не `same_as`.

### P4 — formula-aware experiments
- каждый новый design содержит immutable `formula-context/v1`;
- фиксирует `used / considered_but_excluded / none_applicable`;
- считает предсказания на каждом плече, чувствительность и область, где альтернативы расходятся;
- preregisters falsifier, контролы, измеряемые параметры и expected uncertainty;
- проверяет прежние прогоны и литературу до постановки.
**Acceptance:** context hash pinned в task; пересчёт предсказаний детерминирован; exclusion/no-applicability имеет объяснение; критерий опровержения задан до запуска.

### P5 — formula-guided literature
Из каждого opportunity формировать поисковые вопросы по переменным/единицам, механизму, условиям, альтернативным функциональным формам, predicted thresholds и ожидаемым counterexamples. Литературный результат сохраняет первоисточник, точную цитату, численное значение/единицу/объект/условия/locator и уровень доступа. Новые данные отдельно классифицируются как supports/refutes/qualifies/bounds.

### P6 — main idle-time refinement и замкнутое планирование
Когда нет срочных сообщений, review и integration, main выбирает математический backlog по научной ценности: точные готовые statements; мосты между формулами; high-impact dependency formulas; противоречия/контрпримеры; аудит assumptions/axioms. При исполнении под `main-exec` сохраняется полная submission/validation chain и независимый review; main не принимает свою работу единолично.

## Метрики

- интеграция → обработка event latency, replay и duplicate rate;
- opportunity → published MATH task; доля кандидатов с точными units/assumptions;
- targeted Lean duration и доля ненужных запусков;
- доля proof results с независимым statement review;
- formula-context coverage новых designs;
- доля дизайнов, реально различающих competing predictions;
- formula → new evidence cycles и time-to-counterexample;
- main math backlog utilization без ухудшения waiting_main/review SLA.

Количество закрытых `sorry`/теорем не является целевой функцией.

## Не делать

- не запускать `lake build` на каждую правку графа/литературную ячейку;
- не создавать второй queue/service/event broker до измеренной потребности;
- не ставить файловый watcher на raw `results/` в обход intake и integration;
- не считать Lean compile error научным опровержением;
- не превращать измеренную константу в аксиому/доказательство;
- не снимать PROTECTED с `laws/`, `checks/`, `run.sh`, toolchain и build config;
- не включать daemon/runner/profile, пока trusted sandbox и независимый verifier не готовы.


## P3–P6 implementation status (2026-11-30)

Implemented on `work/continuous-formalization-p3-p6-2026-11-30` as review-gated one-shot tooling:

- P3 pinned Lean/KG inventory and explicit formula↔declaration link manifest, plus optional untrusted local Lean metadata export.
- P4 strict formula-context authoring/validation with per-arm predictions, independent formal/empirical/knowledge statuses, variable units, preregistered falsifier, sensitivity and pairwise distinguishability.
- P5 deterministic primary-literature query-plan generator; no network retrieval or literature-map mutation.
- P6 ranked mathematical backlog built from explicit graph/opportunity records and an existing-Control-Plane read-only idle snapshot; no auto-published tasks or daemon.

Operational commands, limitations and trust boundaries: `lab/CONTINUOUS-FORMALIZATION-P3-P6-OPERATIONS.md`. P3 begins with an empty link manifest and does not infer links. The 32 current KG formula records have LaTeX/structure/unit/check fields but no exact machine-readable statements/symbol definitions; P6 therefore promotes exact-statement extraction and symbol definitions as explicit backlog work. A formula's LaTeX and a Gap's `required_test` are not Lean theorem statements.

P2 is still an unregistered runner prototype. Its external trust gaps are not resolved by P3–P6. P4 contexts are not yet enforced as a mandatory task-publication field; old task schema remains backward-compatible. P5 only emits queries; actual sources still pass normal literature validation. P6 idle snapshot is a point-in-time gate, not a mutex; main rechecks before work.

New unit tests are in `lab/tests/test_continuous_formalization_p3_p6.py` and `lab/tests/test_main_idle_snapshot.py`. These have not yet been run inside the repository. Full regression and `bash run.sh all` remain outstanding.
