# MARFAGENEZ — handoff: Continuous Formalization review fixes

**Дата:** 2026-11-30  
**Репозиторий:** https://github.com/mak777uh/marfagenez  
**Ветка исправлений:** `audit/continuous-formalization-fixes-2026-11-30`  
**Базовая ветка:** `work/continuous-formalization-p3-p6-2026-11-30`  
**Base SHA:** `278482f72f38acc35513fd1ef737fe49fbb7a39a`  
**Назначение:** передать main точечные исправления Continuous Formalization P3–P6 для независимой интеграции в полную локальную копию. Этот handoff не является разрешением на merge в `master`.

---

## 0. Итог

В отдельной ветке исправлены три ранее обнаруженных дефекта и усилена семантика backlog:

1. P6 больше не считает `unreviewed` KG↔Lean link подтверждённой связью. Такие связи превращаются в отдельные задачи `pending_lean_link_review`; P4 и до review по-прежнему не могут ими пользоваться.
2. P6 проверяет enum opportunity status и не возвращает `formalized` / `closed` opportunities в активный backlog.
3. P4 требует явный список `parameter_ranges` для каждой формулы; пустой список запрещён и в runtime, и в Draft 2020-12 схемах. Когда диапазон неприменим, автор должен явно записать объяснение, например `not applicable: ...`.
4. P5 теперь использует именно formula-level `parameter_ranges`, которые записывает P4, а также продолжает учитывать необязательный `variables[].range`.
5. Дефолтный P6 backlog path теперь адресуется и pinned base commit, и точным `backlog_sha256`. Точный replay получает тот же путь; другой idle snapshot не конфликтует с уже сохранённым immutable artifact.

**Основная архитектура не менялась:** один Control Plane, одноразовые инструменты, immutable runtime artifacts, main-owned review; нет нового event broker, daemon, автопубликации задач или автоматической записи научных статусов.

## 1. Git и границы изменений

Изменения сделаны в отдельной ветке, созданной от точного P3–P6 HEAD `278482f72f38acc35513fd1ef737fe49fbb7a`. Ветка содержит последовательные коммиты исправлений и этот handoff; точное число коммитов и HEAD main должен брать из актуального Git compare/ref, а не из текста документа.

Изменены:

- `lab/math_backlog.py`
- `lab/formula_literature_queries.py`
- `lab/formula_context_builder.py`
- `lab/schemas/v1/formula-context-input.schema.json`
- `lab/schemas/v1/formula-context.schema.json`
- `lab/tests/test_continuous_formalization_p3_p6.py`
- `lab/CONTINUOUS-FORMALIZATION-P3-P6-OPERATIONS.md`
- этот файл handoff.

**Не изменялись:** `master`, `laws/`, canonical KG, `literature/`, protected checks/run.sh, профили validators, конфигурация CI, локальная копия main. PR/merge в master не выполнялся.

Сравнение исправлений с базовой P3–P6 веткой проверено GitHub compare: `ahead_by=7`, `behind_by=0`, merge-base совпадает с base SHA. Перед интеграцией всё равно повторно получить актуальные refs: удалённая ветка могла измениться после создания этого документа.

## 2. Подробности исправлений

### 2.1. P6: review status для KG↔Lean links

Раньше P6 формировал множество linked formula IDs по любому элементу manifest. Это скрывало работу на review для связей, у которых `review_status=unreviewed`.

Теперь accepted status — только:

- `steward_reviewed`
- `main_accepted`

Любая явная связь с другим статусом создаёт `pending_lean_link_review` по паре `formula_id + declaration`. Если связей нет вообще, для точной graph statement остаётся прежняя задача `explicit_lean_link_review`. P4 продолжает принимать declaration только при steward-reviewed/main-accepted link.

Связи не выводятся по совпадению имён или текстов; `same_as` не введён.

### 2.2. P6: terminal opportunities

P6 принимает только известные статусы:

`hypothesis`, `data_pending`, `ready_for_formalization`, `formalized`, `closed`.

Неизвестный статус — ошибка контракта. `formalized` и `closed` пропускаются, чтобы не возвращать завершённую работу в backlog. Для остальных статусов сохраняется review-required приоритизация.

### 2.3. P4/P5: parameter ranges

P4 раньше разрешал пустой `parameter_ranges`, хотя этот блок должен фиксировать область параметров и применимость. Теперь список должен содержать хотя бы одну непустую запись. Текст `not applicable: ...` допустим как явное, объяснённое отсутствие численного диапазона; пустое значение — нет.

Обе схемы синхронизированы с runtime:

- `formula-context-input/v1`
- `formula-context/v1`

В обеих `formulas[].parameter_ranges.minItems=1`.

P5 теперь создаёт отдельный query-plan item `parameter-range-and-operational-definition` для каждой записи formula-level `parameter_ranges`, а не полагается только на optional `variables[].range`. Это важно, потому что P4 сериализует диапазоны в formula-level поле. Query generation по-прежнему не ищет в интернете и не утверждает, что литература найдена.

### 2.4. P6: immutable backlog naming

Раньше дефолтный путь зависел только от base commit. Повторный запуск на том же графовом snapshot, но с новым point-in-time idle snapshot мог конфликтовать с предыдущим immutable artifact.

Добавлен `default_backlog_path(repo, base_commit, backlog_sha256)`:

`lab/state/math-backlog/backlog-<base12>-<backlog_hash12>.json`

Функция проверяет формат SHA-256. При одинаковом контенте путь одинаковый; изменившийся backlog/snapshot получает новый путь. Явный `--output` сохраняет прежнее поведение.

## 3. Регрессионные тесты

В `lab/tests/test_continuous_formalization_p3_p6.py` добавлено пять тестов:

- `test_formula_context_requires_an_explicit_parameter_range_or_not_applicable_note`
- `test_literature_plan_uses_formula_level_parameter_ranges`
- `test_unreviewed_lean_link_is_a_backlog_item_not_an_accepted_link`
- `test_closed_and_formalized_opportunities_do_not_reenter_backlog`
- `test_default_backlog_path_is_bound_to_exact_snapshot_hash`

Тестовый файл содержит 14 test methods после добавлений (historical: счёт scratch-среза внешнего агента).

**Важно:** код и test files добавлены в ветку, но их выполнение на полном repository checkout здесь не подтверждено. Считать тесты зелёными нельзя до запуска команд раздела 5.

## 4. Проверенные факты и оставшиеся ограничения

Что проверено по GitHub:

- branch/ref и commit history;
- compare исправлений с base P3–P6 branch;
- перечень изменённых файлов;
- JSON parsing обеих изменённых схем;
- наличие `minItems=1`, required fields и двух conditional `allOf` в input/output formula schema;
- наличие добавленных тестовых методов и целевых ветвей кода.

Что **не подтверждено**:

- запуск Python unit tests на полном checkout;
- полноценная Draft 2020-12 schema validation;
- `python3 -m compileall -q lab` на полном checkout;
- `bash run.sh all`;
- smoke-тесты на реальной локальной SQLite DB и реальном KG snapshot;
- GitHub Actions checks для исправительного HEAD.

В этой рабочей среде `git ls-remote`/clone GitHub не сработал из-за DNS; изменения внесены GitHub API в отдельную ветку. Поэтому никакого local PASS не заявляется.

### P2 остаётся заблокированным

Эта ветка **не закрывает** P2 trust gaps. Lean candidate runner должен остаться:

- unregistered;
- вне списка trusted validators;
- без записи `validation/v1`;
- без автоматического запуска в agent loop.

До регистрации нужны независимо закреплённые sandbox image, Lean binary tree и Mathlib `.olean` cache digests, hard aggregate disk quota, authenticated validation service, positive/negative end-to-end fixtures и независимый red-team. `lake build`/compile не означает semantic acceptance.

### P3–P6 остаются review-gated prototypes

- P3 — static source inventory; он не является elaborated Lean environment. Explicit link manifest остаётся пустым до реального steward review.
- P4 — builder есть, но mandatory publisher enforcement для новых task пока не включён.
- P5 — генерирует запросы; retrieval, DOI/quote/locator verification и literature ingest остаются в обычном evidence workflow.
- P6 — одноразовый triage и read-only idle snapshot; snapshot не является mutex. Main перепроверяет занятость перед фактическим началом работы.

## 5. Обязательная проверка в полной локальной копии main

Сначала получить актуальные refs, не переписывая историю:

```bash
git fetch origin --prune
git status --short --branch
git branch --show-current
git rev-parse HEAD
git rev-parse origin/master
git rev-parse origin/work/continuous-formalization-p3-p6-2026-11-30
git rev-parse origin/audit/continuous-formalization-fixes-2026-11-30
```

Убедиться, что исправительная ветка является fast-forward continuation от указанного P3–P6 base и что local master не содержит неизвестных конфликтующих изменений. Просмотреть:

```bash
git diff --stat origin/work/continuous-formalization-p3-p6-2026-11-30..origin/audit/continuous-formalization-fixes-2026-11-30
git diff --check origin/work/continuous-formalization-p3-p6-2026-11-30..origin/audit/continuous-formalization-fixes-2026-11-30
git log --oneline --decorate origin/work/continuous-formalization-p3-p6-2026-11-30..origin/audit/continuous-formalization-fixes-2026-11-30
```

Интегрировать исправительную ветку в рабочую P3–P6 integration branch (не в master напрямую), сохраняя все локальные изменения main. При конфликте в `lab/math_backlog.py`, formula context builder/schema/tests не выбирать одну сторону целиком: вручную сохранить обе линии изменений и повторить проверки. Не использовать force push/reset/rebase на общих ветках.

Запустить targeted tests:

```bash
python3 -m unittest lab.tests.test_continuous_formalization_p3_p6 -v
python3 -m unittest lab.tests.test_main_idle_snapshot -v
python3 -m unittest lab.tests.test_lean_candidate_runner -v
python3 -m unittest lab.tests.test_v2_ops -v
python3 -m unittest lab.tests.test_formula_opportunity_detector -v
```

Проверить Draft 2020-12 schemas:

```bash
python3 - <<'PY'
import json
from pathlib import Path
from jsonschema import Draft202012Validator

paths = [
    Path("lab/schemas/v1/formula-context-input.schema.json"),
    Path("lab/schemas/v1/formula-context.schema.json"),
    Path("lab/schemas/v1/formula-literature-query-plan.schema.json"),
    Path("lab/schemas/v1/lean-formula-index.schema.json"),
    Path("lab/schemas/v1/math-refinement-backlog.schema.json"),
]
for path in paths:
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    print("SCHEMA_OK", path)
PY
```

Затем:

```bash
python3 -m unittest discover -s lab/tests -t .
python3 -m compileall -q lab
bash run.sh all
git diff --check
```

Если какая-либо команда падает — исправить первопричину и повторить весь соответствующий набор. Не записывать PASS при пропуске теста или unavailable dependency.

### Smoke tests после unit tests

На одноразовом checkout/fixture:

1. Собрать P3 индекс с `--dry-run` на полном 40-char pinned SHA; проверить, что source files, KG и manifest привязаны к одному commit.
2. Проверить, что пустой manifest не создаёт автоматические formula↔Lean links.
3. Передать synthetic opportunity со статусом `closed` и убедиться, что P6 не возвращает её в active backlog.
4. Передать manifest link со статусом `unreviewed`: P6 должен сформировать `pending_lean_link_review`; P4 не должен разрешить использовать эту декларацию.
5. Сгенерировать один и тот же backlog дважды с идентичным snapshot: path и bytes должны совпасть. Изменить snapshot: должен появиться новый path.
6. Проверить, что `--require-idle` требует реальный Control Plane snapshot, а не ручной boolean; при blocker backlog не сохраняется.
7. Не запускать `--register --from-seq 0` для production DB и не делать historical backfill без отдельного main approval.

После локальных проверок main фиксирует точный HEAD, полный gate result, schema/test counts и smoke evidence в собственном merge/handoff отчёте. Лишь после независимой проверки решать, когда переносить integration branch дальше.

## 6. Рекомендуемый порядок действий main

1. Fetch и проверить точные refs/ancestry; сохранить локальные изменения.
2. Интегрировать эту review-fixes ветку в P3–P6 work branch.
3. Выполнить targeted tests, Draft 2020-12 schema checks, full unittest discovery, compileall и полный `run.sh all`.
4. Провести smoke tests на fixture/isolated DB, не трогая production cursors/backfill.
5. Обновить единый Continuous Formalization handoff фактическими test/gate результатами.
6. Отдельно решать merge P0/P1/P3–P6 в общий проект; P2 не регистрировать без закрытия trust gates.

**Не принимать количество коммитов, число тестовых методов, успешный JSON parse или наличие файлов за критерий готовности. Acceptance — только воспроизводимые проверки на одном полном pinned checkout плюс независимый review.**
