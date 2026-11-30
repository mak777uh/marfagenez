# Handoff: Continuous Formalization

**Дата:** 2026-11-30  
**Рабочая ветка:** `work/continuous-formalization-2026-11-30`  
**База ветки при создании:** `aabd3df0a84fb5315596a093ae084b53bec182c1`  
**Текущая вершина:** `bdd3ce0b67db9ad8113d0534f89f2b6c76e8510e`; при интеграции сверить фактический `git rev-parse HEAD`. Merge commit `c84bb886355a3221c1fcab30dfcd53c8839b60ac` включил master `c44f703a784f638e992738d0d382ce8eac7c8eb4`, а `bdd3ce0b67db9ad8113d0534f89f2b6c76e8510e` — следующий master `5574f699385d445b06c854b7ebc2e9d0fa0c2f21`.

## Что уже закоммичено

| Commit | Назначение |
|---|---|
| `571d27bad62b4ded37265cbb2d59cfef4c69627c` | SQLite v7 event cursors, integration.finish event payload, one-shot CLI |
| `630b94fd2c1a19fb020f55313be5298409765482` | `formula-opportunity/v1`, `formula-context/v1`, optional `task/v1.spec.formula_context` |
| `2c4ff8703fbb1a5c8d5e3df4bbc2cbaad55c5895` | объединённый план, charter/main/workcell policies, Lean profile design-only |
| `b907b6ccf63b2d4e4e8f5801df519df4744e77ea` | тесты replay-at-least-once и совместимости formula_context |
| `5f8674922a6d8ef917f96538985dfdc8a525f53b` | минимальный schema diff без unrelated reformatting |
| `136e47548764f216c53dd35038f74017a760e3d0` | handoff для интегрирующего агента |
| `b42f09fdec9ed32ef499625899eabb1aa1aa2630` | require rationale for formula-context selection; update tests |
| `b6bb0c9dc18de0e94aff411f203b147f2cb4bb6d` | one-shot KG opportunity detector |
| `242efb044a232c8b941009c561e236e275b6193e` | detector regression tests |
| `a6d52cc86977a705d358c9d10dc64fe0fa8e0b9f` | deterministic graph hash in replay tests |
| `7e7710a141703806e9ab27ccbc6029c073f346de` | payload validator, init-on-start, dry-run safety |
| `57c290ebf1bdbc9ef33fb6aa66465b4d2a730e28` | test generated opportunity payload shape |
| `3fd86bcc4314f306d6c7bbf95485bcec4cc744f5` | document P1 consumer in main/workcells/charter |
| `d014efd791d5444c96152f7771e20bd55a9deab7` | prioritize Gap candidates, receipt SHA-256s, dry-run preview |
| `d46ae09ab1b8f1493a3cc8b6097c92a26a3cdb48` | require exact statement + AST/symbols before readiness; positive readiness fixture |
| `f47ff13200d059968e80f406dc498ef4eaa6c334` | require explicit formal_statement for claim/Gap and reject symlink output directories |
| `609baa862c28993908c1e445944460128a2cbb9d` | refresh P1 readiness and integration handoff |
| `c84bb886355a3221c1fcab30dfcd53c8839b60ac` | merge latest master into work branch; preserve latest master rules and P1 sections |
| `3c6d8c7169cbc293520d9ca83a4031b302478075` | record first master reconciliation and branch head |
| `c3a389376c6d2f8ebfa78c00f2f6ae5918b20870` | refresh handoff after first reconciliation |
| `bdd3ce0b67db9ad8113d0534f89f2b6c76e8510e` | merge latest master manual_review cancellation + GAP16-03 into work branch |
| `c84bb886355a3221c1fcab30dfcd53c8839b60ac` | merge latest master into work branch; preserve latest master rules and P1 sections |

## Актуальная база интеграции

После первоначального создания ветки master продвинулся на пять коммитов:
- `76aca2bdccd41797a16afba2a63cab6198d85916` — lit-165 / GAP16;
- `08e05ba3974d0e0d6ed95b80b6360d7cff67a49f` — lit-166 / GAP16b;
- `c44f703a784f638e992738d0d382ce8eac7c8eb4` — правила самопостановки исполнителей и выбора оборудования в `lab/MAIN.md`;
- `b8577b81dbed90852a0849aef1b8dc863bf690b9` — разрешена прямая отмена `manual_review`, добавлен enforcement test;
- `5574f699385d445b06c854b7ebc2e9d0fa0c2f21` — lit-167 / GAP16-03.

Актуальный master включён **в рабочую ветку** двумя merge-коммитами: `c84bb886355a3221c1fcab30dfcd53c8839b60ac` и `bdd3ce0b67db9ad8113d0534f89f2b6c76e8510e`. Master не изменялся. Пересечения:
- `lab/MAIN.md`: сохранены новые правила master и разделы Continuous Formalization §16–17;
- `lab/cli/main.py`: сохранено новое описание немедленной отмены `manual_review` вместе с командами events-*;
- `lab/service/v2_ops.py`: сохранено новое поведение отмены `manual_review` вместе с event cursor methods.
Новый `lab/tests/test_enforcement.py` и KG/literature изменения master сохранены в дереве.

Последняя проверка compare: branch ahead 22 / behind 0, 16 путей изменены относительно актуального master `5574f699...`. Это не означает прохождение тестов или merge в master. Перед интеграцией всё равно проверить свежий master; не использовать исходный `aabd3df...` как актуальную точку интеграции.

## Фактическая область изменений

- `lab/service/v2_ops.py`, `lab/cli/main.py`, `lab/tests/test_v2_ops.py`, `lab/formula_opportunity_detector.py`, `lab/tests/test_formula_opportunity_detector.py`;
- `lab/schemas/v1/task.schema.json`, новые `formula-opportunity.schema.json` и `formula-context.schema.json`;
- `lab/CHARTER.md`, `lab/MAIN.md`, три workcell ROLE.md;
- `lab/CONTINUOUS-FORMALIZATION.md`;
- lab/validators/profiles/FORMULAS-LEAN-V1-DESIGN.md (prototype contract, не зарегистрированный profile);
- lab/validators/lean_candidate_runner.py, lab/validators/__init__.py, lab/tests/test_lean_candidate_runner.py;
- lab/schemas/v1/lean-validation-request.schema.json, lab/schemas/v1/lean-runner-result.schema.json.

## Границы готовности — не считать сделанным

1. P0 event spine реализован на уровне transactional audit event + durable cursor + one-shot CLI; полноценный trusted sandbox/validator runner остаётся отдельным незакрытым контуром.
2. P1 detector реализован как one-shot consumer: сравнение pinned KG diff, opportunities для formula/claim↔formula/open Gap, runtime candidate artifacts + receipts, at-least-once ack after durable output. Он ещё не публикует MATH tasks и не меняет KG.
3. P2: экспериментальный lab/validators/lean_candidate_runner.py и request/result schemas добавлены в отдельную P2-ветку, unit fixtures написаны, но не запускались. Prototype не зарегистрирован и не доверенный; не добавлять его в task validators, не выдавать через него validation/v1, пока не закрыты trust gaps (sandbox image, Lean/cache digests, disk quota, red-team, end-to-end).
4. P3 Lean index не реализован.
5. P4 schema и роль formula-context есть; генератор immutable snapshots, расчёт predictions/discrimination и обязательная проверка новых задач на уровне publisher/validator ещё не реализованы. Поле task schema намеренно optional для legacy compatibility.
6. P5 formula-guided literature search не реализован.
7. P6 idle-time scheduler/backlog selector не реализован. Правило main прописано, но его автоматическое исполнение не включено.
8. Никакие автоматические научные статусы или Lean verdicts в KG не меняются.

## Важные инварианты

- Не делать научный `refuted` из ошибки компилятора, timeout или сбоя среды.
- `compiles` не равно `proof_closed`; `verified_in_model` не равно empirical support.
- Не закрывать `sorry` подстановкой экспериментальной оценки или аксиомой. Неизвестный порог — параметр/предпосылка; доказательство — условное.
- `laws/` остаётся PROTECTED. Source передаётся через submission artifact и проверяется в candidate overlay; перенос — только main после независимого review.
- Event consumer сначала идемпотентно обрабатывает событие по `seq + event_hash`, затем ack. Чтение само cursor не двигает.
- Нельзя включать непрерывный polling daemon до измерения необходимости. CLI сейчас one-shot.
- Полный `bash run.sh all` остаётся финальным интеграционным gate.

## Проверки и ограничения этой серии

- JSON всех трёх schemas разобран повторно через JSON parser; это проверка синтаксиса JSON, не полноценная проверка JSON Schema implementation.
- Добавлены tests для migration v7, integration event, replay-before-ack, wrong-hash/duplicate ack и formula_context legacy/new/invalid selection.
- **Тесты не запускались:** Git clone в этой среде завершился DNS/network failure. Новые detector tests закоммичены, но не исполнены. JSON-файлы schemas синтаксически разобраны, но полноценный JSON Schema validator и Python unittest не запускались. Не заявлять, что unit suite или `run.sh all` зелёные.
- CI checks/workflow runs для ветки не появились: существующий `.github/workflows/gate.yml` запускает push gate только на `master` и `audit/**`, а текущая ветка имеет префикс `work/`. Это не означает, что gate прошёл.
- На момент написания compare показывал ветку впереди master от указанной базы; перед интеграцией обязательно повторно получить актуальный master и сравнить ancestry/diff.

## Инструкция интегрирующему агенту

1. Не предполагать, что текущий master всё ещё равен базе ветки. Получить актуальный remote master и проверить его историю/diff.
2. Текущий work branch уже содержит актуальный master как второго родителя merge-коммита. Перед интеграцией всё равно получить свежий remote master и сравнить ancestry/diff. Особое внимание: `lab/MAIN.md` (в нём объединены два набора правил), `lab/service/v2_ops.py`, `lab/tests/test_v2_ops.py`, `lab/schemas/v1/task.schema.json`.
3. Интегрировать на свежей отдельной ветке/worktree без force push/reset/clean и без потери новых коммитов master.
4. Запустить `python3 -m unittest lab.tests.test_v2_ops -v`, затем соответствующие тесты Control Plane и полный `bash run.sh all`; устранить регрессии, повторить gates.
5. Проверить P1 detector: python3 -m unittest lab.tests.test_formula_opportunity_detector -v; затем запустить на отдельной копии DB с dry-run, после review зарегистрировать consumer (default starts at current head; backfill only with --from-seq 0). Проверить candidate artifact hashes в event receipts, outputs under ignored lab/state/formula-opportunities/ and replay/no-ack behaviour. Ready допускается только для formula record с явным math.statement + typed structure + symbols, units и assumptions; Gap/claim link требует data.formal_statement. P2 runner prototype находится в отдельной ветке work/continuous-formalization-p2-2026-11-30. До регистрации профиля закрыть перечисленные trust gaps, выполнить unit tests и end-to-end в pinned image, затем провести независимый red-team review; не включать fake profile ради зелёного статуса.
6. Не создавать PR/merge автоматически от имени этой серии. Решение о включении в master остаётся у главного агента/владельца.

## Запуск P1 detector (main only)

Первый запуск: python3 lab/formula_opportunity_detector.py --register. Он начинает с текущего audit head. Обычный проход: python3 lab/formula_opportunity_detector.py --limit 20. Backfill исторических интеграций — только осознанно: --register --from-seq 0. Dry-run: python3 lab/formula_opportunity_detector.py --dry-run; он не регистрирует consumer, не пишет outputs и не подтверждает события.

## Где это помогает модели марфагенеза

Сделан первый безопасный мост между принятыми результатами графа и будущей формализацией: новые научные данные могут быть доставлены детерминированному потребителю с provenance, а формульные возможности и контекст эксперимента теперь имеют явные контракты. Это пока не открывает новые теоремы автоматически, но подготавливает основу, чтобы формулы направляли следующий эксперимент и поиск контрпримеров без смешения доказательства с эмпирической поддержкой.


## P2 — Lean runner prototype (2026-11-30)

Рабочая ветка: work/continuous-formalization-p2-2026-11-30, основана на P1 branch HEAD f471ea7b488d54e8f134a329843d7a4bec713df3. Первый runner commit: 48d74aadacb3665f3a9767c200b2f4c3eec41e7c; последующие commits уточняют source policy, добавляют unit tests и схемы. Перед интеграцией брать фактический HEAD ветки через Git, не использовать этот промежуточный SHA как окончательную вершину.

### Файлы
- lab/validators/lean_candidate_runner.py — prototype runner; строго fail-closed; только Linux + Bubblewrap, без fallback.
- lab/tests/test_lean_candidate_runner.py — input/path/diff/axiom/output fixtures.
- lab/schemas/v1/lean-validation-request.schema.json и lean-runner-result.schema.json — схемы обмена, не Control Plane validation.
- lab/validators/profiles/FORMULAS-LEAN-V1-DESIGN.md — обновлённый контракт и список блокирующих gaps.

### Что runner проверяет
- внешнюю SHA-256 привязку request bytes, точные ключи/поля и statement hash;
- чистый trusted checkout на pinned base SHA, byte identity runner script, candidate ancestry и candidate tree SHA;
- diff исключительно из обычных не-executable Lean blobs в laws/Medium / laws/Legacy, и наличие изменения source-файла проверяемого module;
- прямые proof holes, user axioms, unsafe declarations и kernel bypass option в изменённых исходниках;
- candidate overlay строится из base Git archive, затем накладываются только candidate Lean files;
- Lean toolchain / Mathlib package Git revisions и clean package checkout preflight, mandatory Bubblewrap user/IPC/PID/network/UTS namespaces, cleared inherited environment, 1 GiB scratch tmpfs и resource limits;
- target должен быть theorem declaration; type identity через example : (pinned statement) := @declaration; axioms транзитивного closure через Lean.collectAxioms.

### Статус и обязательные ограничения
- Runner не registered, не вызывает Control Plane и не пишет validation/v1. mechanical_passed означает только успех prototype checks, не научное доказательство/приёмку.
- Требуются внешние доверенные digests Lean binary tree, prebuilt .olean cache и sandbox image; сейчас runner знает Lean version и Git revisions пакетов, но этого недостаточно для trust root.
- Нет строгой aggregate disk quota на candidate build dir. Это не red-team verified security sandbox.
- Bubblewrap command требует явного user namespace и очищает environment до запуска Lean; семантика обязательных namespace сверена с man page Bubblewrap. Но Bubblewrap command, Lean helper и сам runner не были исполнены в этой среде. Добавлено 22 unit test methods; они не запускались. CI на work/** текущим workflow не инициируется. Никаких PASS/green claims.
- На актуальном master не включались профили и не менялись workflow. P2 branch основана на P1 branch; original P1 branch не переписывалась.

### Команды проверки после получения ветки
```bash
python3 -m unittest lab.tests.test_lean_candidate_runner -v
python3 -m unittest discover -s lab/tests -t .
bash run.sh all
```
Полный P2 acceptance требует отдельно end-to-end fixture-проекта с одной положительной теоремой и намеренными negative cases: statement drift, sorry/admit, user axiom, unsafe declaration, debug.skipKernelTC, изменённый trusted file, symlink/hardlink, path traversal, missing/corrupted .olean, отсутствующий bwrap/user namespace, timeout и filesystem exhaustion.
