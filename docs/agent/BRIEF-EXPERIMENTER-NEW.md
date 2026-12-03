# BRIEF — стартовый пакет новому агенту-экспериментатору

**Кому:** агенту, который открывает репозиторий впервые и не знает о проекте ничего.
**Что это:** маршрут «от нуля до первой сдачи», а не описание проекта вообще. Все пути,
команды и выводы проверены на `insurance/F-016`, HEAD `179cd0e4` (03.12.2026).
**Чего здесь нет:** пересказа ролей — полные карточки лежат по ссылкам в §2.

---

## §1. Кто ты и что тебе можно

| что | значение | источник |
|---|---|---|
| роль | `exper`, департамент `experiments` | `lab/policy/rights.json` |
| публиковать задачи | **нет** (`publish_tasks: false`) — публикует main | там же |
| git | `may_push_branches: []`, `may_amend/may_rebase: false` — **ни пуша, ни коммита** | там же |
| lease | да, с `lease_id` + `epoch` | там же |
| автономность | `self_service: true`, `set_up_tasks: true`, `run_fully: true`, `validation_required: false` — в рамках кампании владельца | там же, `docs/DECISION-exper-experiment-autonomy.md` |
| вне зоны | канон, мастер, интеграции, protected-зоны: валидация и Decision остаются у main | там же, поле `experiments.excludes` |
| субагенты | разрешены и ожидаются автоматически, без спроса | `docs/COMMON-OBLIGATIONS.md` |

Рабочая копия одна: `/root/marfagenez` (с Windows: `wsl.exe -d Ubuntu --user root -e bash -lc "<команда>"`).
Второй worktree `/root/wt/lit` — территория литературы, не твоя. Свой `--agent` бери `exper-2`,
`--instance` свой: id `exper` уже занят живым lease (см. §3).

## §2. Первые полчаса: семь файлов в этом порядке

1. `AGENTS.md` — контракт эксперимента, §1–§6 (арифметика до прогона, три теста контроля,
   хэш динамики, пять исходов, запись результата, «что это не доказывает»).
2. `lab/CHARTER.md` — устав: что считается знанием.
3. `lab/workcells/experiments/ROLE.md` — твой контур: вход задачи, выход-бандл, правила,
   четыре контроля, pre-run gate, formula-aware дизайн.
4. `lab/workcells/experiments/DESIGNER.md` — как проектировать дизайн и сетку.
5. `docs/AGENT-ONBOARDING.md` — CLI, lease, submit, чем проверять работу, реестр проблем.
6. `docs/DECISION-exper-experiment-autonomy.md` + `lab/policy/experiment-campaigns.json` —
   что именно разрешено и в каких рамках (срок, бюджет, объём).
7. `docs/PROBLEMS.md` — известные красные; начинай с **P-054** (§5).

По мере надобности: `docs/REPO-MAP.md` (где что лежит), `docs/TOOLS-REGISTRY.md`
(что за инструмент и чем проверяется), `docs/performance/BASELINE.md` (сколько стоит прогон),
`docs/audit/2026-12-02-PLAN.md` (чем лаба занималась в декабре).

## §3. Состояние на сейчас (проверено командами)

    $ python3 lab/cli/main.py status
    {"audit_chain_ok": true, "leases_active": 1,
     "tasks": {"cancelled": 46, "claimed": 1, "integrated": 183,
               "ready": 5, "rejected": 1, "submitted": 1}}

- Готовых задач 5, и **ни одна не в experiments**: `CODE-2026-0008`, `CODE-2026-0009`
  (code), `S7-targeted-literature-20261130T2230-main-03/-04`, `KG-2026-0102` (knowledge).
- Значит `claim --department experiments` вернёт `{"claimed": null, "reason": "нет готовых задач"}`
  — это ожидаемый ответ, а не поломка. Твоя работа начинается с дизайна и с main, не с очереди.
- Живой lease: `LEASE-b3b186513f35`, задача `S3-formulas-v3-r1`, агент `exper`. Не трогай
  ни lease, ни задачу и не бери `--agent exper`.

## §4. Маршрут прогона: пять шагов и что каждый печатает

Шаг 1–2 — дизайн и его проверка до всякого прогона (R001–R016):

    $ python3 lab/validators/experiment_spec_check.py docs/designs/EXP-DQ12-F1.json
      PASS            R009: 6 KG refs, missing=[]
      PASS            R010: selection=used, artifact_sha_match=True
      PASS            R011: resolutions=[0.002, 0.001], tolerance=0.01
      PASS            R012: separation=0.1, threshold=0.05
      BLOCKED         R013: driver_sha256 is null; reproducibility cannot be checked
      PASS            R014, R015
      NOT_APPLICABLE  R016: confirmatory design

Шаг 3 — Pre-run Gate (G001–G010). **Код возврата здесь ничего не значит: BLOCKED тоже даёт
rc=0.** Читай вердикт, а не код выхода:

    $ python3 tools/experiment_prerun.py docs/designs/EXP-DQ12-F1.json
      verdict: BLOCKED
      BLOCKED   G001: schema_errors=0, semantic_verdict=BLOCKED
      BLOCKED   G002: budget_ref CAMP-UNSET-2026-12 not found in campaigns
      BLOCKED   G003: no independent design review artifact
      BLOCKED   G004: confirmatory design has no prereg
      PASS      G005: duplicate_design_id=False
      PASS      G006: goal_link=208, decision_delta_complete=True
      BLOCKED   G007: driver_exists=False, sha_match=False
      PASS      G008: resolutions=[0.002, 0.001], tolerance=0.01
      NOT_APPLICABLE G009: no trusted runner (максимум mechanically_checked)
      BLOCKED   G010: no review to establish reviewer independence

Это живой пример: так выглядит дизайн, у которого нет ни драйвера, ни ревью, ни prereg.
Пять красных — это и есть твой список работ, а не приговор.

Шаг 4 — арифметика до прогона: эффект ниже MDE при доступных плечах даёт
`insensitive by construction`, прогон не начинается.

    $ python3 checks/mde.py --sigma 0.5 --effect 0.3
    44            # столько плеч на крыло нужно, чтобы увидеть такой эффект

Шаг 5 — цена. Не «примерно два часа», а строка леджера:

    $ python3 tools/perf_ledger.py --top 10
    $ python3 tools/perf_ledger.py --last 5

## §5. Блокер, который встретит тебя первым: P-054

`tools/experiment_prerun.py` пропускает дизайн, только если его `id` есть в `design_ids`
кампании. В `lab/policy/experiment-campaigns.json` обе кампании (`CAMP-DQ7-2026-12`,
`CAMP-FORMALIZE-2026-12`) описывают область через `scope.families`/`scope.kinds`, а поля
`design_ids` не содержат вовсе. Следствие: **любой дизайн получает `in_scope=False`**, даже
при всех прочих зелёных условиях. Рядом P-055: сам файл кампаний не сверяется со своей
схемой ни одной проверкой гейта, поэтому 11 расхождений живут незамеченными.

Правило простое: **это решение владельца политики, не твоё.** Руками `design_ids` не
дописывай — обход отменяет стоячее разрешение кампании. Что делать: довести дизайн до
состояния «всё зелёное, кроме области», приложить ревью и прислать main запрос с точной
формулировкой. main спрашивает владельца.

## §6. Контракт результата (полностью — в `ROLE.md`; здесь то, за что отклоняют)

- Спецификация эксперимента — пять полей: `mode`, `hypothesis`, `controls` (`fires`,
  `silent`, `specific`), `falsification`, `analysis_plan`. Четвёртый контроль `sham` можно
  объявить `not_applicable` с причиной от 30 символов, **но нельзя молча опустить** (R004).
- Задача — `lab/schemas/v1/task.schema.json`: 18 обязательных полей, конверт закрыт
  (`additionalProperties: false`); ID по образцу `EXP-2026-0001`.
- Исход — один из пяти (`checks/result.py:VERDICTS`): `passed`, `failed`, `void`,
  `insensitive by construction`, `not applicable`.
- `limitations` («что это не доказывает») — обязательное поле, не вежливость (§6 AGENTS.md).
- Научный провал — валидная сдача. Перезапускать до красивого результата запрещено.
- Сдача: `python3 lab/cli/main.py submit <bundle.json> --idem-key exp2-<task>-<n>`,
  конверт — `lab/schemas/v1/submission.schema.json`. Живой lease держи
  `heartbeat --lease <id> --epoch <n> --agent exper-2`; вернуть —
  `release --lease <id> --epoch <n> --agent exper-2 --reason "<почему>"`.
- Результат = полные сырые данные, агрегаты, seed/toolchain/окружение, хэши входов
  (`inputs`) и динамики. Не только красивые прогоны.

## §7. Чем проверять себя

    bash run.sh preflight   # дешёвые проверки; баннер считает ИСПОЛНЕННОЕ
    bash run.sh test        # Rust: все #[test]
    bash run.sh lean        # Lean: только изменённые модули
    bash run.sh reach       # каждый .lean достижим либо назван в исключениях
    bash run.sh readme      # авто-блок README свежий

**Оговорка P-051, без неё первый красный поймёшь неверно:** в чистом
`git worktree add ... HEAD` preflight краснеет на четырёх проверках, которым нужно
состояние вне git (собранный `core/target/release/fnv_modes`, `lab/control.db`, артефакты
прогонов). Сначала `bash run.sh build`, потом ищи баг.

**Проверка в обе стороны:** новый прибор предъявляется двумя прогонами — чистое дерево
зелёное, подложенный дефект красный. Прибор, который никогда не краснел, не проверяет
ничего. Нечем подложить дефект — так и напиши: «проверка в одну сторону».

## §8. Чего нельзя

- Коммитить, пушить, амендить, ребейзить (права `exper`: см. §1). В канон пишешь только main.
- Править чужую зону: `core/`, `laws/`, `kg/`, `checks/`, `run.sh`, `lab/state/control.db`,
  `literature/map/`, `docs/FORMULA-*`, `lab/MAIN.md`, `lab/CHARTER.md`, `.coord/`.
- Выдумывать ID, SHA, пути, связи формул и теорем (`lab/lean-formula-links.json`),
  `formula_context` — только с реальным артефактом и хэшем.
- Писать числа в прозе руками: владельцы — `tools/live_numbers.py --write` (маркеры
  `<!-- live:X -->`) и `checks/doc_numbers.py --write`.
- Обходить кампанию, гейт или гипотезу руками; менять гипотезу под результат.
- Считать «не формализуется» (`not_formalizable`) недоделкой: это принятый результат.

## §9. Известные красные: не твои, но наткнёшься

| номер | что | что это значит для тебя |
|---|---|---|
| P-054 | Pre-run Gate неудовлетворим: нет `design_ids` в кампаниях | прогон заблокирован, нужен ответ владельца (§5) |
| P-058 | `run.sh lab` красный и в основном дереве: два ERROR `test_v2_ops`, `expected exactly one matching spec branch, got 0` | не «зеленить» фикстуру, это поймало дефект схемы |
| P-051 | зелёный preflight не воспроизводится из коммита (четыре проверки) | см. §7, сначала сборка |
| P-057 | индекс Lean не собирается: 10 дублей имён Medium/Legacy | `lean_graph`, `kg_bridge`, `research_queue` красные |
| P-045 | диск WSL раздут (vhdx 72 ГБ при 38 занятых) | перед массовыми артефактами смотри свободное место |

Полные записи — `docs/PROBLEMS.md`. Закрытые не удаляются: это знание.

## §10. Как сообщать

Проблему — в `docs/PROBLEMS.md` **в том же цикле**, где нашёл, и сразу main:

    ### P-NNN. Короткое имя
    - **Где:** файл/место
    - **Что:** симптом и причина
    - **Цена:** сколько стоило (попыток / часов / ГБ)
    - **Статус:** fixed <sha> / open / wontfix (причина)
    - **Проверка:** команда, которая это ловит
    - **Открыл:** кто, когда

Находка без команды и вывода — не находка. Молчание о найденной проблеме — нарушение роли.
Сообщение main: `python3 lab/cli/main.py message-send <msg.json>`
(конверт — `lab/schemas/v1/message.schema.json`), прочитать своё —
`message-read --message <id> --agent exper-2`.

Плюс обязанность из прав: **суточный аудит своего контура**, первый — сразу (не ждать завтра):
что проверил, что зелёное (числами), что красное (с командой), что расходится, топ-3
предложения с измерением. Аудит без чисел не принимается.

## §11. Кто есть кто

| кто | зона |
|---|---|
| `main` | координатор: публикует задачи, валидирует, интегрирует, пушит; к нему все находки |
| `coder` (`worker-wsl-1`) | департамент `code`, Rust-движок `core/` |
| `exper` | департамент `experiments`; сейчас держит `S3-formulas-v3-r1` |
| `lit` | литература, отдельный worktree `/root/wt/lit` |
| Lean-роли | `docs/agent/LEAN-PROVER.md`, `LEAN-AUDITOR.md`, `LEAN-SCOUT.md`, `LEAN-INTEGRATOR.md` |

## §12. Твой первый цикл — по шагам

1. Прочитать §2, пункты 1–5 (в этом порядке, не по диагонали).
2. `python3 lab/cli/main.py status` — сверить с §3 (числа меняются, форма ответа та же).
3. Взять образец: `docs/designs/EXP-DQ12-F1.json` и его пару
   `docs/designs/EXP-DQ12-F1-formula-context.json`; понять, чем дизайн отличается от
   контекста формул.
4. Прогнать три команды §4 на этом образце и записать, что красное и почему.
5. Прислать main отчёт: что понял, что красное (с командами), что предлагаешь первым; плюс
   первый суточный аудит своего контура (§10).

Дальше цикл один и тот же: дизайн, `experiment_spec_check`, `experiment_prerun`, затем
(после ответа владельца по P-054) прогон, бандл, `submit`, Decision main.
