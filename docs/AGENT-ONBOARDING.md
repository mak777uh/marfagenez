# Agent onboarding — current control plane

**Status:** active. **Source of truth:** `lab/CHARTER.md`, `lab/MAIN.md`, `lab/schemas/v1/`.
The old `.coord/` workflow is archived. Do not use its mutation commands.


**Первый раз в проекте?** Начни с одного из двух стартовых пакетов:

* [`docs/agent/BRIEF-LAB-AGENT.md`](agent/BRIEF-LAB-AGENT.md) — **исполнитель лаборатории**:
  кто в этом проекте кто, как брать задачу через control plane, что считается браком,
  состояние очереди и чисел на дату выдачи, три класса дефектов, на которых уже ловили.
* [`docs/agent/BRIEF-EXPERIMENTER-NEW.md`](agent/BRIEF-EXPERIMENTER-NEW.md) — **экспериментатор**:
  права роли, семь файлов для чтения, живые выводы приборов и блокер P-054.

Ниже — общая часть для всех ролей.

## First steps

1. Inspect the current queue and use the exact department declared by the task:

   ```bash
   python3 lab/cli/main.py --help
   python3 lab/cli/main.py status
   ```

2. Claim only an unclaimed task in that department:

   ```bash
   python3 lab/cli/main.py claim --agent <agent-id> --department <experiments|formulas|knowledge|code>
   ```

   Preserve the returned `lease_id`, `lease_epoch`, task version, and task-version hash. Never guess missing fencing values.

3. From the current environment checkout, create a detached task worktree at the exact `base_commit` returned by the claim:

   ```bash
   git worktree add --detach <workspace-path> <base_commit>
   ```

   Keep the current environment checkout available: older task worktrees may not contain the new entry CLI, role profiles or context compiler. Do not copy the runtime into the task worktree or move its HEAD away from the task's immutable base.

4. Compile the task-specific agent context **from the current environment checkout**, pointing it at the task worktree:

   ```bash
   python3 lab/cli/main.py enter --task <task-id> --agent <agent-id> --workspace-root <workspace-path> --format text
   ```

   `--workspace-root` may be absolute or relative to the current shell directory. Omit it only when intentionally working in the environment checkout itself at the exact task base. JSON is the default output; omit `--format text` when a machine-readable package is needed. The global `--db <path>` option, when required, goes before `enter`: `python3 lab/cli/main.py --db <path> enter ...`. The old `tools/agent_enter.py` path remains only as a compatibility alias to this same CLI command and also accepts `--workspace-root`.

   The coordinator enters the same environment without claiming a worker task. Use text format here too, so the shared North Star, current canonical GOAL projection and coordinator role contract are visible in the terminal:
   ```bash
   python3 lab/cli/main.py enter --agent main --format text
   ```
   Worker and coordinator text entry render the same current mathematical North Star and pinned GOAL frame, followed by the complete assigned role contract. The JSON form carries the same fields for machine-readable harness integration.
   This returns a read-only snapshot of the existing Control Plane queue, tasks requiring main, active leases, and actionable main-directed messages. Task summaries are marked `verified` only after recomputing the TaskVersion digest and validating its schema. Active leases include a boot/monotonic-expiry health classification; it is diagnostic, not authorization. It does not create a second board or authorize decisions.

## Verification Plane

Use the unified verification interface from the current environment checkout:

```bash
# Explain the current dependency-aware check plan (read-only)
python3 lab/cli/main.py verify plan --base origin/master --tier targeted

# Explain how one changed file propagates through scientific/code artifacts
python3 lab/cli/main.py verify explain --path kg/nodes.jsonl

# Execute only a READY selective plan and save an immutable local receipt
python3 lab/cli/main.py verify run --base origin/master --tier targeted

# Include expensive language-specific checks when the affected graph requires them
python3 lab/cli/main.py verify plan --base origin/master --tier integration

# From the current environment checkout, plan against a worker's detached task worktree
python3 lab/cli/main.py verify plan --base <task-base-commit> --workspace-root <worker-worktree> --tier targeted

Worker worktrees may be inspected and planned, but the selective runner will refuse to execute registered commands there. Candidate code is not allowed to replace or execute its own trusted checker; execution must use the canonical trusted checkout or the trusted validation service.

# Inspect the inherited full-gate inventory without executing its commands
python3 lab/cli/main.py verify inventory
python3 lab/cli/main.py verify inventory --all --json

# Inspect local receipts
python3 lab/cli/main.py verify receipts
```

The planner follows the artifact dependency graph (for example Rust model → experiment outputs → evidence claims and Lean declarations → reviewed formula links → claims). It runs only registered checks for the impacted closure. Unmapped executable/scientific-data paths are BLOCKED; gate, check, workflow and toolchain changes require the canonical full gate; methodological and policy changes may require human review.

A selective PASS is not scientific acceptance and does not replace `bash run.sh all`, independent review, or trusted validation of an untrusted submission. The first rollout runs beside the existing gate; the registry and planner must be compared against full-gate outcomes before any CI cutover.

5. **Continue only after `READY`.** The entry tool checks the claimed task and immutable TaskVersion hash/schema, exactly one active lease for the agent, lease version/epoch/boot/expiry, dependency-row consistency, resolved Git `base_commit` (including schema-permitted short SHA references), worktree change scope, registered rights principal, and KG node-index freshness. Current rules, rights, role cards and validator/runtime engine are read from the current environment checkout; the immutable TaskVersion is checked against the `task.schema.json` and `common.schema.json` pair at its own `base_commit`, while task files, Atlas/Queue and KG are pinned to that task base. Both revisions appear in the package. Initial entry should use a clean worktree. On re-entry, changes are allowed only when every changed path is inside the task's `write_scope` and outside protected paths and pinned context sources; those changes are reported in the package. Expected output files are pinned to their original blob at `base_commit`, with a separate working-tree hash. It returns:
   - the task contract and the complete assigned role card (new specialist duties cannot be filtered out by keywords);
   - a compact operating frame projected from the existing scientific goal (including the L1–L4 target and “слон”), evidence/WSL protocol, autonomy rules, lab charter, and common obligations (each source is SHA-256 pinned);
   - explicitly referenced KG nodes plus their one-hop neighbourhood, preserving `epistemic` and `provenance`;
   - existing input files pinned as sources, expected output paths listed separately (a new output file need not exist yet; traversal and symlink components are rejected);
   - source hashes, dependency pins, and conditions requiring context refresh.

   A missing required rule section, a new/unclassified heading in a canonical operating document, stale KG index with explicit KG references, unknown explicit node ID, expired lease, or any mismatch is `BLOCKED`, not a warning. Resolve it through the canonical source or Control Plane; do not bypass the check or substitute another database, task version, or graph snapshot.

6. Open only additional pinned sources needed for the next operation. Re-enter after meaningful in-scope edits and before continuing after a task/version, lease, Git base, rights, role, pinned-source, dependency, or KG change. A change to a pinned rule/policy/schema/role source, a protected path, or any path outside `write_scope` blocks entry. Re-entry is explicit; it refreshes the agent's context package but does not yet revoke an already-running external process or tool session.


**Role selection.** The full role card is loaded, not keyword-filtered. For `department=knowledge`, `spec.mode` selects the existing graph-steward work profile for `verify_value`, `resolve_gap`, `propose_edge`, `verify_locator`, and `audit_contradiction`; `expand_source` remains on the regular knowledge profile. Graph steward is a task profile, not a new rights principal.

**Trust boundary.** `agent_enter.py` is read-only. It does not claim tasks, authenticate the calling process, grant capabilities, authorize network/file/process operations, or accept/integrate results. Every operation must still pass through the existing Control Plane, runtime policy, and trusted validator path. The identity string is matched to recorded task/lease/rights data, not cryptographically authenticated. The bootstrap never promotes an extracted or hypothesis KG node into an established claim.

## Перед claim: чем проверять свою работу

Гейт — не «добро пожаловать в конце», а инструмент роли. Минимальный набор:

```bash
bash run.sh preflight   # дешёвые проверки; баннер считает ИСПОЛНЕННОЕ, не строки файла
bash run.sh test        # Rust: все #[test]; шаг быстрый, ловит поломку контрактов
bash run.sh lean        # Lean: только изменённые модули (lake build по одному)
bash run.sh reach       # каждый .lean достижим из точки входа либо назван в исключениях
bash run.sh readme      # авто-блок README свежий (сравнивается содержание, не штамп)
```

**Оговорка, без которой первый же красный будет понят неверно (P-051).**
`preflight` в чистом `git worktree add … HEAD` краснеет на четырёх проверках, которым
нужно состояние вне git: собранный `core/target/release/fnv_modes`, `lab/control.db`,
артефакты прогонов. Прежде чем искать баг, собери бинарники (`bash run.sh build`) —
иначе «красно у меня» означает «нет состояния», а не «код сломан».

**Двусторонняя проверка.** Новый прибор предъявляется двумя прогонами: чистое дерево
зелёное, подложенный дефект красный. Прибор, который никогда не краснел
(`lake env lean` из корня репозитория отвечал «unknown module prefix» на каждом модуле —
P-044), не проверяет ничего. Если подложить дефект нечем — пиши «проверка в одну сторону».

**Цена.** `run_timed` пишет длительности в `lab/perf-ledger.jsonl`; «это долго» без
строки леджера (`python3 tools/perf_ledger.py --top 10`) — не аргумент.
Отчёт `docs/performance/BASELINE.md` генерируется, руками не правится.

## Lease and submission

Heartbeat must use the exact returned lease identity:

```bash
python3 lab/cli/main.py heartbeat --lease <lease-id> --epoch <epoch> --agent <agent-id>
```

A voluntary return uses the same fencing fields:

```bash
python3 lab/cli/main.py release --lease <lease-id> --epoch <epoch> --agent <agent-id> --reason "<reason>"
```

Upload bundle files through the Control Plane's content-addressed ArtifactStore before submitting. Do not copy artifact bytes directly into `lab/state/` or invent a storage API. The supported one-shot CLI lifecycle is:

```bash
# 1. Open a session owned by this exact agent.
python3 lab/cli/main.py upload-open --agent <agent-id>

# 2. Upload each file. Use a distinct --path inside the immutable task write_scope.
#    --max-bytes is mandatory and bounds memory used by this CLI command.
python3 lab/cli/main.py upload-put --upload <upload-id> --agent <agent-id> \
  --file <local-file> --path <relative-bundle-path> \
  --media-type application/json --max-bytes <per-file-limit-bytes>

# 3. Copy the returned "artifact" object from each upload-put response
#    into one JSON array file (artifacts.json), without changing its values.
#    Then close the session after all files have uploaded successfully.
python3 lab/cli/main.py upload-close --upload <upload-id> --agent <agent-id>

# 4. Calculate the canonical bundle digest over that exact descriptor array.
python3 lab/cli/main.py bundle-hash --task <task-id> --artifacts artifacts.json

# 5. Put the same descriptor array and returned bundle_sha256 into submission.json.
python3 lab/cli/main.py submit submission.json --idem-key <unique-key>
```

For an opt-in research-cycle task, upload `research-cycle/receipt.json` as `application/json` and upload every evidence/query/snapshot artifact referenced by the receipt. The exact receipt path must already be present in the immutable task `write_scope`. Keep the artifact descriptors byte-for-byte identical between the upload responses, `artifacts.json`, and `submission.json`; `bundle-hash` rejects malformed descriptors, duplicate paths and unsafe paths. The submission must also carry the exact task/version/hash, attempt, lease/epoch, agent/instance and base-commit values returned by the Control Plane/worker context, plus all other required `submission/v1` fields. Never guess fencing values or make up scientific outcomes.

The upload session should be closed before submit. Closing stops additional uploads but does not delete the content-addressed blobs already recorded for that owner. Upload failure means do not submit a partial descriptor list as a complete bundle; report the failure to main and retry through a new upload session.

Upload bundle files through the Control Plane's content-addressed ArtifactStore before submitting. Do not copy artifact bytes directly into `lab/state/` or invent a storage API. The supported one-shot CLI lifecycle is:

```bash
# 1. Open a session owned by this exact agent.
python3 lab/cli/main.py upload-open --agent <agent-id>

# 2. Upload each file. Use a distinct --path inside the immutable task write_scope.
#    --max-bytes is mandatory and bounds memory used by this CLI command.
python3 lab/cli/main.py upload-put --upload <upload-id> --agent <agent-id> \
  --file <local-file> --path <relative-bundle-path> \
  --media-type application/json --max-bytes <per-file-limit-bytes>

# 3. Copy the returned "artifact" object from each upload-put response
#    into one JSON array file (artifacts.json), without changing its values.
#    Then close the session after all files have uploaded successfully.
python3 lab/cli/main.py upload-close --upload <upload-id> --agent <agent-id>

# 4. Calculate the canonical bundle digest over that exact descriptor array.
python3 lab/cli/main.py bundle-hash --task <task-id> --artifacts artifacts.json

# 5. Put the same descriptor array and returned bundle_sha256 into submission.json.
python3 lab/cli/main.py submit submission.json --idem-key <unique-key>
```

For an opt-in research-cycle task, upload `research-cycle/receipt.json` as `application/json` and upload every evidence/query/snapshot artifact referenced by the receipt. The exact receipt path must already be present in the immutable task `write_scope`. Keep the artifact descriptors byte-for-byte identical between the upload responses, `artifacts.json`, and `submission.json`; `bundle-hash` rejects empty manifests, malformed descriptors, duplicate paths and unsafe paths. The submission must also carry the exact task/version/hash, attempt, lease/epoch, agent/instance and base-commit values returned by the Control Plane/worker context, plus all other required `submission/v1` fields. Never guess fencing values or make up scientific outcomes.

The upload session should be closed before submit. Closing stops additional uploads but does not delete content-addressed blobs already recorded for that owner. Upload failure means do not submit a partial descriptor list as a complete bundle; report the failure to main and retry through a new upload session.

Submit only the bundle described by the task contract and use a unique idempotency key:

```bash
python3 lab/cli/main.py submit <submission.json> --idem-key <unique-key>
```

Use `python3 lab/cli/main.py <command> --help` where available. Do not invent endpoints, state transitions, or validator commands. `status` is a queue summary; it is not an inbox listing.

## Hard boundaries

- `lab/state/control.db` is the canonical control state. Do not read/write `.coord/` as live state.
- `tools/coord.py` is read-only diagnostics only; its mutation commands intentionally fail closed.
- Executors do not independently commit/push/merge or modify another agent's claimed task. They submit work through the canonical Control Plane; this worker boundary does not authorize leaving accepted work unpublished.
- **Standing owner authorization (2026-12-22):** the main integrator is expected and authorized to commit and publish accepted, verified implementation/documentation changes to the default branch `master` automatically. Do not ask the owner for a separate approval for every routine change. Work branches and pull requests are staging/verification mechanisms, not the final delivery location.
- The main integrator must preserve authored history and journal receipts, run the required verification for the affected scope, push/merge only after those checks pass, and verify that the published commit is reachable from `origin/master`. Never force-push or bypass a failing/unfinished required gate. If branch protection or CI prevents publication, retain the named branch/PR, state the exact blocker, and complete publication automatically once it is cleared.
- Do not edit task versions, schemas, trusted checks, raw data, or sealed result bundles unless the task explicitly grants that scope and `main` approves the integration route.
- Do not run external actions, enable network access, or access secrets unless the owner explicitly authorizes that exact action.
- A scientific failure can be a valid submission. Never rerun until a desired outcome appears.
- `accepted`, `integrated`, and `pushed` are separate states. Mark `pushed` only after verifying the commit on `origin/master`; the standing owner authorization above removes per-change permission prompts but does not remove verification or integrity gates.

## Where to report blockers

Use the task's documented submission or message channel. If the CLI does not expose a required read/communication operation, report that limitation to `main`; do not fall back to `.coord/` writes.

## Обязанность: вести реестр проблем

Нашёл проблему — **запиши её в `docs/PROBLEMS.md` в том же цикле**, где нашёл.
Не в отчёт, не в чат: в файл.

Формат:
```
### P-NNN. Короткое имя
- **Где:** файл/место
- **Что:** симптом и причина
- **Цена:** сколько стоило (попыток / часов / ГБ)
- **Статус:** fixed `<sha>` / open / wontfix (причина)
- **Проверка:** команда, которая это ловит
- **Открыл:** кто, когда
```

**Почему это обязанность.** 01.12 сутки ушли на проблемы, каждую из которых кто-то уже
заметил: `lake` вне PATH (18 попыток), дампы WSL (18,8 ГБ), MTU 8500 (`git push` молча
не отправлял). Знание, не записанное в файл, не существует — следующий агент ищет то же.

**Не удаляй закрытые записи.** Закрытая проблема — знание: что было и чем проверяется.

**Нет доступа к `/root`** (coder): пиши в свою копию `docs/PROBLEMS.md`, main перенесёт.

Добавлять новые можно всегда, без разрешения. Понижать чужой статус — только с обоснованием.

## Обязанность: числа в документах — только владельцами

Число тестов, теорем, проверок, находок в прозе руками не пишется. Владельцы:
`tools/live_numbers.py --write` (маркеры `<!-- live:X -->`) и `checks/doc_numbers.py --write`
(числа в тексте). Оба обязаны понимать ту же форму, что проверяет `checks/log_check.py`:
когда первый говорил «синхронизировано», а второй краснел на таблице «единица перед
числом», доверять было некому (P-049).

Историческое число помечай словами «на тот момент» — иначе `log_check` справедливо
прочитает его как заявку о текущем дереве.

## Обязанность: сверять инструмент с реестром

`docs/TOOLS-REGISTRY.md` — что есть, откуда взято, чем проверяется.
**Инструмент без строки в реестре считается несуществующим** — как инструмент без вызова (P-009).

Добавил инструмент: файл + строка в реестре + подключение (секция `run.sh` или хук watcher) + `--selftest`.
Нашёл внешний источник (как `Physlib`): запиши в §8 реестра, что взято и что НЕТ и почему.

## Субагенты: используй, если доступно

**Если у тебя в harness есть доступ к субагентам — используй их автоматически,
не спрашивая разрешения.**

Наблюдение 01.12: четыре субагента закрыли весь план P1 параллельно (реестр
связей формула↔теорема, graph steward, designer/analyst, научные метрики) за
один цикл. То же последовательно заняло бы день.

### Какие механизмы

| механизм | когда |
|---|---|
| `subagent` | задача с нуля, контекст не нужен (сбор данных, аудит по одному углу) |
| `subagent_fork` | задача, требующая контекста диалога (ревью, продолжение) |
| `workflow` | **массовая** работа: аудит по N файлам, миграция, верификация пачки |
| `send_message` | продолжить идущего субагента, а не создавать нового |

### Что отдавать

- параллельный аудит нескольких углов (среда / код / данные / политика);
- проверку чужой находки **независимо от автора** (INV-15: мутации не выбирает автор);
- сбор данных из многих источников;
- массовую сверку (каждый файл, каждая запись, каждая ветка);
- всё, что займёт много контекста, а результат нужен сжатым.

### Обязательные условия

1. **Полное ТЗ** — субагент не видит твой диалог (кроме `subagent_fork`).
2. **Критерии приёмки** — что считается сделанным и какая команда проверяет.
3. **Границы** — что НЕ трогать (канон, `control.db`, чужие ветки).
4. **Отчёт**: факты и числа, а не «всё хорошо». Если пусто — так и писать.

### Запрещено

- Отдавать субагенту приёмку своей же работы (INV-15).
- Отдавать то, что он не может проверить (нет доступа к данным).
- Игнорировать его отчёт: результат проверяется делом, как любой другой.

### Отметка в отчёте

Если объёмную работу делал субагент — скажи это. Не выдавай его работу за свою.
