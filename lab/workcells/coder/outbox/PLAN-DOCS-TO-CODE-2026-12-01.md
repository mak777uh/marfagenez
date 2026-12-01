# ПЛАН: ДВА ДОКУМЕНТА → РЕАЛЬНЫЙ КОД marfagenez

**Кто:** agent_id=coder, instance_id=worker-wsl-1 (read-only анализ).
**Дата:** 2026-12-01. **База измерений:** origin/master @ 1af6d3f6 (2157 коммитов, первый 2026-11-10);
ветка создана от 006fabbc (master ушёл вперёд уже после замеров).
**Границы аудита:** в ходе анализа код не менялся; protected/canon/control.db//root/live watcher не трогал; секреты не печатаю.
Отдельный пакет внедрения (новые файлы `tools/`, `checks/`) — это поставка main, а не правка аудита.
**Артефакт:** `lab/workcells/coder/outbox/PLAN-DOCS-TO-CODE-2026-12-01.md` (канал outbox).
**Пакет внедрения (код + патч + чек-лист):** `lab/workcells/coder/outbox/IMPLEMENTATION-PACK-2026-12-01.md`,
ветка `coder/impl-pack-2026-12-01` (она содержит и этот план).

---

## 0. Главный вывод (одним абзацем)

Оба документа описывают **не этот репозиторий**. 20 ключевых терминов документов
(morphogenesis, manuscript, scripts/lab.py, lab/queue.json, lab/state.json, lab/registry.json,
ci_canary_pond.py, run_tests.py, nightly.yml, ATTENTION.md, lab/reviews, lab/notices.md,
pytest.ini, requirements.txt, pyproject.toml, agents/, protocol/, docs/roles/ и др.) дают
**0 совпадений** в текущем дереве; 7 ключевых путей отсутствуют **во всей истории**
(0 blob-объектов на 2157 коммитах); PDF сам признаёт: «исходный код репозитория
mak777uh/marfagenez не был предоставлен для прямого анализа» (стр. 6).
Поэтому «план изменений» — это **перенос целей документов на реальную архитектуру**,
а не внедрение выдуманных файлов. Хорошая новость: 7 компонентов целевой архитектуры
документов уже существуют в другой форме (main, workcells, control.db, checks, kg/literature,
tools/core/laws). Реальных пробелов — шесть; они вынесены ниже как ПРЕДЛОЖЕНИЯ 9–14 (плюс уже открытые P-1/P-7).

---

## 1. Доказательства несовпадения (команды и числа)

    git ls-tree -r --name-only HEAD | grep -c '^morphogenesis/'        -> 0
    git ls-tree -r --name-only HEAD | grep -c '^lab/queue.json$'       -> 0
    git ls-tree -r --name-only HEAD | grep -c '^scripts/lab.py$'       -> 0
    git rev-list --all --objects | grep -cE '(queue|state|registry)\.json$|lab\.py$' -> 0
    git log --all -S'item-claim' --oneline                             -> только мой коммит плана
    git rev-list --all --count                                         -> 2157

| термин документа | в HEAD | в истории |
|---|---:|---:|
| morphogenesis/, manuscript/, library/ | 0 | 0 |
| scripts/lab.py, ci_canary_pond.py, run_tests.py | 0 | 0 |
| lab/queue.json, lab/state.json, lab/registry.json | 0 | 0 |
| nightly.yml, ATTENTION.md, lab/reviews, lab/notices.md | 0 | 0 |
| pytest.ini, requirements.txt, pyproject.toml | 0 | 0 |
| agents/, protocol/, docs/roles/ | 0 | 0 |

**Реальное дерево (файлов):** .coord 1601, literature 1129, docs 718, results 587,
checks 270 (258 top-level .py), scratch 237, core 191, tools 155 (126 .py), papers 85,
laws 78, lab 66, .dsh-switchman 41, kg 35, pipelines 16, probes 11, viz 9, .github 1.
**Реальные роли (lab/policy/rights.json):** coder, main, exper, lit — 4, не «Оператор/Учёный/Money/Владелец».
**Реальный AGENTS.md:** 179 строк, 6 проверяемых правил эксперимента; слов «Оператор/Учёный/Money/Владелец/reviewer» — **0**.
**Тесты:** python3 -m unittest discover -s lab/tests -t . -> Ran 124 tests, OK (skipped=1), rc=0; pytest проектом запрещён (WORKER-INSTRUCTIONS, ловушка 6).

---

## 2. Инвентаризация Документа 1 (deep-research-report (1).md)

Статусы: ЕСТЬ — механизм существует; ЧАСТИЧНО — есть аналог/подмножество; НЕТ — отсутствует;
НЕВЕРНО — документ утверждает обратное коду; Н/П — к репозиторию неприменимо.

### 2.1. Описание репозитория (раздел «Аудит репозитория»)

| № | пункт документа | статус | доказательство в коде | решение |
|---|---|---|---|---|
| 1 | структура lab/, morphogenesis/experiments/, scripts/, library/, reports/, articles/, manuscript/, tests/ | НЕТ | все пути = 0 в HEAD и в истории | не создавать; память = results/ 587, docs/ 718, literature 1129, .coord 1601 |
| 2 | AGENTS.md — контракт 4 ролей + reviewer | НЕВЕРНО | AGENTS.md 179 строк = §1–§6 эксперимент; роли = rights.json (coder/main/exper/lit); run.sh agents требует ровно §1–§6 | не переписывать (сломает гейт), роли уже в rights.json |
| 3 | оркестрация в scripts/lab.py | НЕТ | lab/service/control.py 1620 строк + v2_ops.py 1677 + lab/cli/main.py + tools/coord.py 52 КБ | сохранить control-plane |
| 4 | lab/queue.json + item-claim | НЕТ | таблицы tasks/task_versions/leases/attempts в control.db; CAS + fencing (410 Gone) | сохранить control.db, не заменять файловой очередью |
| 5 | статус running = один GPU, очередь замирает | НЕТ | GPU-очереди в репо нет; конкурентность = leases с expires/max_expires | не переносить; аренды уже ограничены |
| 6 | state.json + registry.json + lab.py state | НЕТ | единый источник = control.db; производные = docs/agent/METRICS.md (59 строк, сгенерирован) | сохранить; ручные JSON не вводить |
| 7 | 8-стадийный program.loop, нет авто-остановки | ЧАСТИЧНО | жизненный цикл задач ready→claimed→submitted→validated→integrated/rejected; стоп = решение main/владельца | лимиты уже в схеме; остановка = manual_review |
| 8 | run_tests.py = pytest + smoke | НЕТ | unittest 124 OK; pytest не устанавливать (ловушка 6) | сохранить unittest |
| 9 | CI: ci_canary_pond.py, make_artifact_table, safe_commit, library_inbox, verify.py, nightly.yml | ЧАСТИЧНО | .github/workflows/gate.yml (97 строк) → bash run.sh all; run.sh 1155 строк, 13 секций + recall-lane; 270 чеков | сохранить; nightly не нужен, есть preflight+gate |
| 10 | CI на CPU, GPU нет | Н/П | в репо нет CI-прогонов GPU; эксперименты локальные | не имитировать |
| 11 | сложный протокол → расхождение доков и кода; ручной verify.py | ЧАСТИЧНО | 96 silent-except в 47 файлах; 85 broad except; 182 из 258 чеков вне гейта (76 подключены, 137 standalone) | P-1/P-7 уже вынесены; не дублирую |
| 12 | один агент на GPU = узкое место | НЕТ | GPU нет; аналог — единственный control.db/main | сознательная централизация (см. §4) |
| 13 | requires_owner → ATTENTION.md | НЕТ | Blocked 412 + обязательные сообщения без ack = 0 + docs/QUESTIONS.md | сохранить |
| 14 | ответственность ролей не разграничена технически | ЧАСТИЧНО | rights.json 308 строк + policy_check rc=0 + write_scope/forbidden_roots; но 96 silent-except | P-13 (role closure) + P-1 |
| 15 | нет песочницы, нет сетевых взаимодействий | ЧАСТИЧНО | eval/exec/os.system = 0; сетевых файлов 16; Docker нет; bwrap-sandbox только для Lean; subprocess = 174 файла | P-9 (sandbox) |
| 16 | наблюдаемость хорошая, аудит ручной | ЕСТЬ | git 2157 коммитов; results 587; METRICS 59; audit_chain_ok=True; AGENT_LOG 12619 строк | P-12 (append-only), P-8 закрыт (AGENT_STATE 144) |
| 17 | вывод: нет критика, нет обучения, не мультиагентная LLM-система | НЕВЕРНО | 270 чеков + гейт 13 секций + recall-экзамен + LESSONS.md 794 строки + P-1…P-14 + 7 агентов в METRICS | не «перестраивать с нуля» |

### 2.2. Обзор методов (раздел «Обзор методов»)

| № | пункт | статус | что в коде | решение |
|---|---|---|---|---|
| 18 | OPRO/APE/EvoPrompt/MIPRO/DSPy (+13% на 5/6) | Н/П | внешние LLM-агенты (OpenCode), в репо нет ни промптов, ни dspy; pyproject/requirements = 0 | не внедрять DSPy (pip запрещён, stdlib-only) |
| 19 | Reflexion / Multi-Reflexion / Self-Refine | ЧАСТИЧНО | GATE-RECALL (оплаченные уроки → экзамен), LESSONS.md 794, finding_lint 371/0 | развивать как уже есть; авто-перезапись промптов не делать |
| 20 | дебаты, Voting/Consensus (+13.2%/+2.8%) | НЕТ | детерминированный гейт; голосования моделей нет | не внедрять: нет нескольких моделей, дорого, нет метрики |
| 21 | Planner–Executor (MetaGPT/ChatDev) | ЕСТЬ | main (планировщик) + coder/exper/lit (executors) + workcells 4 + схема задач | сохранить |
| 22 | Tool-use / ACI (SWE-agent), LangGraph/AutoGen | ЧАСТИЧНО | tools 155, core Rust 189, laws Lean 78, run.sh; ACI-аналог = CLI+checks | не внедрять LangGraph |
| 23 | память/обучение (Voyager, AlphaEvolve) | ЧАСТИЧНО | kg 35 (JSONL), literature 1129, results 587, .coord 1601; библиотеки навыков нет | P-10 (журнал изменений) вместо «обучения» |
| 24 | curriculum/decomposition/CoMAS | НЕТ | декомпозиция вручную: main → CODE-2026-NNNN | оставить ручной контроль |
| 25 | маркетинг не доказан; автономия без критика деградирует | ЕСТЬ (позиция) | гейт + права + откат git; ни одна автономия без гейта | сохранить как принцип |

### 2.3. Целевая архитектура и миграция

| № | пункт | статус | что в коде | решение |
|---|---|---|---|---|
| 26 | 7 компонентов: Planner, Decomposer, Executor, Critic, Memory, Bus, Toolset | ЕСТЬ | см. матрицу §3 | не строить заново |
| 27 | цикл Input→Planning→Execution→Quality Gate→Update→Iteration | ЕСТЬ | 238 задач: 184 integrated, 5 ready, 1 claimed; decisions/validations в control.db | сохранить |
| 28 | роли как system-prompts, docs/roles/ | ЧАСТИЧНО | права + WORKER-INSTRUCTIONS 214 + workcell/ROLE.md 11186 байт | не плодить docs/roles |
| 29 | JSON-сообщение from/to/role/task_id/content + verdict | ЕСТЬ | таблицы messages, message_receipts, ack, decisions, proposals | сохранить; это и есть Bus |
| 30 | state.json атомарно + память (vector DB) | ЕСТЬ (иначе) | транзакции SQLite control.db + kg/literature | не вводить state.json |
| 31 | декомпозиция с retrieval похожих примеров | ЧАСТИЧНО | kg + literature; автопоиск примеров в планировании нет | P-10 (запись решений) |
| 32 | инструменты + sandbox (Docker/Python) | ЧАСТИЧНО | tools/core/laws есть; bwrap-sandbox только для Lean | P-9 |
| 33 | quality gates + A/B + voting | ЧАСТИЧНО | гейт + recall-экзамен; A/B структурных изменений нет | P-10, P-11 |
| 34 | метрики/трассировка + бюджеты итераций/токенов | ЧАСТИЧНО | METRICS.md 59; attempts/ttl/max_attempts есть; токенов нет | — |
| 35 | разделение прав: Executor код, Critic результаты, Planner задача | ЕСТЬ | rights.json: write_scope/forbidden_roots; policy_check rc=0 | сохранить |
| 36 | self-improvement: датасет, авто-тюнинг промптов, rollback | ЧАСТИЧНО | P-1…P-14 + git revert; авто-тюнинга нет (осознанно) | P-10; RSI не делать |
| 37 | структура agents/, protocol/, state/, memory/, tests/, docs/roles/ | НЕТ | 0 путей | не создавать |
| 38 | псевдокод while-budget | ЧАСТИЧНО | state-machine + max_attempts/ttl | — |
| 39 | примеры system-prompts ролей | ЧАСТИЧНО | инструкции/права, не промпты | сохранить |
| 40 | миграция: сохранить память/CI, заменить lab.py очередь на bus, переписать AGENTS.md | ЧАСТИЧНО | bus уже в control.db; AGENTS.md переписывать нельзя (run.sh agents) | принять bus, отклонить переписывание |
| 41 | 5 этапов и критерии готовности + реверсивность | ЧАСТИЧНО | гейт + ветки/worktrees + revert есть; критериев «до/после» нет | §5 (этапы) |
| 42 | сравнение: сохранить журналы/артефакты/верификацию, заменить очередь/claims/AGENTS.md | ЧАСТИЧНО | сохранить всё; заменять нечего | §6 (non-goals) |
| 43 | заключение: формализовать общение, критика, бюджеты | ЕСТЬ (частично) | Bus + Critic есть; бюджеты — P-13 | принять |

---

## 3. Матрица «7 компонентов документа → реальный код»

| компонент документа | реальный аналог | доказательство | статус |
|---|---|---|---|
| Planner | main: lab/MAIN.md 268 строк, rights.main (merge/accept/delegation), docs/CODER-QUEUE.md 172 | main публикует задачи, принимает ветки | ЕСТЬ |
| Decomposer | main → CODE-2026-NNNN; схема задач task_versions + dependencies | 238 задач, 184 integrated | ЕСТЬ (вручную) |
| Executor | coder/exper/lit + workcells 4: coder, experiments, formulas, knowledge | rights.json; 7 агентов active в METRICS | ЕСТЬ |
| Critic/Evaluator | 270 чеков, run.sh 13 секций, gate.yml, recall-экзамен, finding_lint/statement_lint | statement_lint rc=0 (322 теоремы), finding_lint 371/0, recall 7/8 записан | ЕСТЬ |
| Memory | kg 35, literature 1129, results 587, docs 718, .coord 1601 | файлы в git | ЕСТЬ |
| Conversation Bus | control.db: messages, message_receipts, ack, Blocked 412; workcells inbox/outbox | send_message/ack; unacked=0 | ЕСТЬ |
| Toolset | tools 155 (126 .py), core Rust 189, laws Lean 78, run.sh | gate.yml запускает cargo/lean/checks | ЕСТЬ |

**Вывод:** тезис документов «в системе нет критика/памяти/центрального агента/шины»
для этого репозитория **фактически неверен**. Верно другое: компоненты есть, но
они детерминированные, а не LLM-оркестрованные; LLM-агенты (main/coder/…) работают
снаружи репозитория и общаются через control.db/файлы.

---

## 4. Что уже закрыто и НЕ должно быть предложено заново

| тема | сейчас | доказательство |
|---|---|---|
| eval-gated | run.sh 13 секций + gate.yml → bash run.sh all | 124 unittest OK; policy/map rc=0 |
| critic | 270 чеков; 76 в гейте; 137 standalone | tools/checks_coverage.py |
| paid lessons | GATE-RECALL 77 строк; recall 7/8 записан; finding_lint 371/0 | recall_exam --selftest rc=0 |
| roles/rights | rights.json 4 роли; policy_check rc=0 | 308 строк |
| memory | kg/literature/results/.coord | 1129/587/1601 |
| metrics | docs/agent/METRICS.md 59 строк из control.db | 238 задач, audit_chain_ok=True |
| audit trail | git 2157 коммитов + audit_events + audit_chain_ok | METRICS |
| context size | AGENT_STATE 144 строки (правило ≤250) | P-8 частично: AGENT_LOG 12619 и log_check rc=1 остаются |
| budgets | task.schema.json требует ttl/heartbeat/max_attempts/max_lease; control.py 1095 → manual_review | task.schema.json 194–215 |
| sandbox (Lean) | bwrap --unshare-net/pid/ipc + RLIMIT, без fallback | lab/validators/lean_candidate_runner.py 486–544 |
| formal | laws 78, sorry_code, lean-гейт | policy/map/recall rc=0 |
| CODE-0010 | statement_lint влит main (1af6d3f6) | 322 теоремы, секция statementlint |

---

## 5. Реальные пробелы → ПРЕДЛОЖЕНИЯ 9–14

### ПРЕДЛОЖЕНИЕ 9 — песочница для мутационного экзамена (P0)
**проблема:** recall-экзамен мутирует файлы в рабочем дереве; уже оставил мутацию
core/src/organ.rs (организм «не умирает»), задокументировано в GATE-RECALL.
**измерение:** docs/agent/GATE-RECALL.md, раздел «Дефект 2026-12-01»: строка
'energy <= f64::NEG_INFINITY' найдена в рабочем дереве. Песочница в репо есть, но
только для Lean-кандидатов: lab/validators/lean_candidate_runner.py:486 bwrap
--unshare-user/ipc/pid/net/uts, RLIMIT на 536–544, без fallback; docker-бинаря нет.
В экзамене уже есть restore (git checkout/backup, стр. 62/171) и маркер (1 упоминание),
но нет одноразового worktree и bwrap — прерывание оставляет мутацию.
**влияние:** ложный научный результат («смерти нет») выглядит как находка; экзамен
может испортить дерево при прерывании.
**предложение:** main: (1) запускать recall-экзамен в одноразовом git worktree
(/tmp/recall-$$), (2) при старте git checkout -- все таргеты, (3) маркер
/var/tmp/recall_exam_in_progress, (4) удалять worktree в trap EXIT.
**риск:** правка существующего чека (main); время экзамена растёт на создание worktree.
**проверка:** bash run.sh recall && git status --porcelain -> пусто; подложенная
мутация <=→< по-прежнему rc=1; повторный запуск после kill -9 не оставляет изменений.

### ПРЕДЛОЖЕНИЕ 10 — журнал «до/после» для структурных изменений (P1)
**проблема:** предложения P-1…P-8 принимаются текстом; нет записи baseline/кандидат/
holdout/решение/откат, то есть нет Eval-Gated Learning из документов.
**измерение:** control.db: таблицы decisions/validations есть; METRICS: validations=13,
все manual; в docs/ нет файла CHANGE-EVAL; P-1…P-8 не имеют полей «до/после».
**влияние:** нельзя отличить улучшение от вкусового решения; регресс обнаруживается поздно.
**предложение:** для каждого принимаемого P-* фиксировать строку: id, база (commit),
изменение, команда замера, число до, число после, откат (git revert <sha>).
**риск:** бюрократия; малые правки замедляются.
**проверка:** для каждого integrated-предложения есть строка с командой и двумя числами;
python3 tools/lab_metrics.py --check rc=0 (файл не устарел).

### ПРЕДЛОЖЕНИЕ 11 — GATE-RECALL отстал от кода; пересчитать recall (P1)
**проблема:** GATE-RECALL утверждает «statement_lint заблокирован, реестр 0, recall 7/8»,
а на 1af6d3f6 statement_lint влит и работает без реестра.
**измерение:** python3 checks/statement_lint.py -> rc=0, 322 теоремы;
lab/lean-formula-links.json -> links=8, formulas=3; git show 1af6d3f6 --stat -> statement_lint;
GATE-RECALL 77 строк, текст «реестр пуст (0 записей)».
**влияние:** гейт и документация расходятся; решение о 8/8 принимается по устаревшему тексту.
**предложение:** main: прогнать bash run.sh recall (после P-9) и перезаписать числа
через python3 checks/gate_recall_exam.py --write; убрать ложную строку про блокер.
**риск:** полный экзамен долгий; без P-9 мутирует дерево.
**проверка:** GATE-RECALL содержит «recall = 8/8» только если экзамен реально поймал 8/8;
повторный прогон даёт те же числа; git status чист.

### ПРЕДЛОЖЕНИЕ 12 — проверка неизменяемости журнала (P2, новый файл)
**проблема:** AGENT_LOG.md 12619 строк / 1.7 МБ, но ничто не проверяет, что прошлые
строки не переписаны; log_check проверяет только свежесть.
**измерение:** wc -l docs/agent/AGENT_LOG.md -> 12619; python3 checks/log_check.py
--no-test-count -> rc=1 = журнал отстал на 2 коммита (f6784aa3, dff9051c; штатное
отставание, не баг); проверки префикса/неизменности нет.
**влияние:** «immutable audit trail» из документов не гарантирован.
**предложение:** новый чек checks/audit_append_only.py (не трогая существующие):
для AGENT_LOG.md каждый коммит добавляет строки только в конец; правка/удаление
прошлой строки -> rc=1. Ограничить последними N коммитами для скорости.
**риск:** ложные срабатывания при легитимной реорганизации; нужен allowlist.
**проверка:** подложная правка прошлой строки -> rc=1; чистый HEAD -> rc=0;
время < 5 с (замер /usr/bin/time).

### ПРЕДЛОЖЕНИЕ 13 — инвариант прав при добавлении роли (P3, новый инструмент)
**проблема:** документы требуют Capability Monotonicity при изменении топологии;
роли фиксированы (4), процедуры «новая роль не получает больше прав родителя» нет.
**измерение:** rights.json: 4 роли, 308 строк; tools/policy_check.py rc=0; проверки
вложенности прав (closure) нет: grep -c 'closure|subset' tools/policy_check.py -> 0.
**влияние:** при добавлении роли можно выдать лишние write_scope/forbidden-обход.
**предложение:** новый tools/policy_closure.py: права каждой роли ⊆ объединения прав
родителей; новые forbidden_roots запрещены; запуск в preflight.
**риск:** ложные срабатывания на законных расширениях; нужен явный allowlist.
**проверка:** для текущих 4 ролей rc=0; тестовая роль с лишним write_scope -> rc=1.

### ПРЕДЛОЖЕНИЕ 14 — решение по 32 веткам (P2, governance)
**проблема:** 32 remote-ветки; agent/* и audit/* от 2026-11-27/28/30 не влиты;
работа агентов может потеряться.
**измерение:** git branch -r | wc -l -> 32; ahead of master: agent/life-hot-loop 27,
agent/trace-config-provenance 24, agent/experiment-result-identity 19, audit/audit-merge 17;
авторство: mak777uh 1833, Gaduka Tatarstana 278, coder 33.
**влияние:** дубли работы, неясный источник правды, риск потери патчей.
**предложение:** main: по каждой ветке решение merge/archive/reject с причиной;
устаревшие (>7 дней) — в архив с тегом.
**риск:** конфликтующие ветки; потеря промежуточных идей.
**проверка:** для каждой из 32 веток есть запись решения; git branch -r | wc -l
уменьшается до согласованного числа; master зелёный (124 OK, gate rc=0).

**Уже вынесено, не дублирую:** P-1/P-7 — 96 silent-except в 47 файлах (в прошлом замере 87;
сейчас 96), 85 broad except; P-8 частично (AGENT_STATE 144; AGENT_LOG 12619 и log_check rc=1 остаются). Лимиты задач уже закрыты:
task.schema.json требует ttl_seconds/heartbeat_seconds/max_attempts/max_lease_seconds
(стр. 194–215), control.py 1095–1108 отправляет исчерпавшую попытки задачу в manual_review.

---

## 6. Единый план (один, по этапам)

**Этап 0 — этот артефакт (сделано).** Матрица doc→code, 0 совпадений, решения.
Файл: lab/workcells/coder/outbox/PLAN-DOCS-TO-CODE-2026-12-01.md.

**Этап 1 (P0, main) — P-9:** песочница recall-экзамена. Без неё нельзя честно
запускать экзамен и нельзя принимать P-11.

**Этап 2 (P1, main) — P-11 + P-10:** пересчитать recall после P-9; ввести журнал
«до/после» для структурных изменений. Критерий: recall 8/8 только по факту;
у каждого принятого P-* есть строка с командой и числами.

**Этап 3 (P1, coder) — P-12:** новый checks/audit_append_only.py; тест на подложную
правку; включение в preflight решает main (новый файл, существующие не трогаю).

**Этап 4 (P2, coder) — P-13:** новый tools/policy_closure.py; текущие 4 роли rc=0;
тестовая роль с лишним правом rc=1. Включение в preflight — main.

**Этап 5 (P2, main) — P-14:** разобрать 32 ветки; решение по каждой.

**Этап 6 (P3, main) — P-1/P-7:** 96 silent-except → fail-closed или явная аннотация;
цель — не «0 любой ценой», а 0 немых проглатываний. Зависит от бюджета времени.

**Этап 7 (P3, все) — НЕ делать:** RSI/Meta-Architect/Meta-Coder, DSPy/LangGraph/Docker,
переписывание AGENTS.md, замена control.db, новые каталоги agents/protocol/docs/roles.
Причины — §7.

**Порядок жёсткий:** 1 → 2 → 3 → 4 → 5 → 6 → 7. Этапы 3 и 5 не зависят от 1–2 и могут
идти параллельно (разные файлы).

---

## 7. Non-goals (и почему)

| что предлагают документы | почему НЕ делать в этом репо |
|---|---|
| переписать AGENTS.md в roles-as-prompts | run.sh agents требует ровно §1–§6; переписывание ломает гейт; роли уже в rights.json |
| заменить queue.json/claims на message bus | control.db уже даёт messages/receipts/ack/leases/CAS/audit; замена — регресс |
| DSPy + LangGraph + Docker | нет pyproject/requirements; pip/apt запрещены; stdlib-only; Docker не установлен; 174 файла subprocess без изоляции |
| pytest / run_tests.py | проект на unittest (124 OK); pytest ставить запрещено |
| RSI, Meta-Architect, Meta-Coder | документы сами называют это последним и самым рискованным; нет holdout и бюджета |
| динамическая топология агентов | 4 роли фиксированы ради безопасности; добавлять — только через P-14 |
| «значительная перестройка с нуля» | 7 компонентов уже есть; перестройка уничтожит 2157 коммитов проверенной памяти |

---

## 8. Соответствие 6 принципам безопасности PDF

| принцип | механизм сейчас | статус | действие |
|---|---|---|---|
| Eval-Gated Learning | run.sh 13 секций, gate.yml, recall-экзамен | ЕСТЬ (holdout слабый) | P-10, P-11 |
| Immutable Audit Trails | git + audit_events + audit_chain_ok=True | ЧАСТИЧНО (AGENT_LOG не проверяется) | P-12 |
| Sandboxing + automated security | bwrap только для Lean-кандидатов (unshare-net/pid/ipc, RLIMIT); для recall/общих тулов нет; eval/exec = 0 | ЧАСТИЧНО | P-9 |
| Formal Invariants | laws 78 + sorry_code + rights/policy | ЧАСТИЧНО | P-13 |
| Bounded Loops / budgets | попытки/время: max_attempts/ttl/max_lease, manual_review | ЕСТЬ; токенов нет | — |
| Capability Monotonicity | write_scope/forbidden_roots; closure нет | ЧАСТИЧНО | P-13 |

---

## 9. Метрики «сейчас → цель»

| метрика | сейчас (1af6d3f6) | цель | команда проверки |
|---|---|---|---|
| unittest | 124 OK, skipped=1 | 124 OK | python3 -m unittest discover -s lab/tests -t . |
| recall | 7/8 записан; statement_lint rc=0 (322) | 8/8 подтверждён | bash run.sh recall (после P-9) |
| GATE-RECALL vs код | расходится (блокер снят) | совпадает | сверка текста с прогоном |
| sandbox после экзамена | мутация возможна | git status пуст | bash run.sh recall && git status --porcelain |
| audit append-only | не проверяется | чек rc=0 | python3 checks/audit_append_only.py |
| бюджеты | max_attempts/ttl/max_lease в схеме; manual_review | сохранить | task.schema.json 194–215 + контроль в control.py 1095 |
| silent-except | 96 / 47 файлов | аннотированы/устранены | сканер (P-1/P-7) |
| ветки | 32 | решение по каждой | git branch -r |
| METRICS | 59 строк, --check | свежий | python3 tools/lab_metrics.py --check |
| policy/map | rc=0 | rc=0 | tools/policy_check.py; checks/map_coverage_fresh.py |
| AGENT_STATE | 144 (≤250) | ≤250 | wc -l |

---

## 10. Риски и откат

- **P-9/P-11:** экзамен долгий и мутирующий; откат — worktree удаляется, master не трогается.
- **P-10:** бюрократия; откат — убрать обязательность для мелких правок.
- **P-12:** ложные срабатывания; allowlist + лимит N коммитов.
- **P-13:** ложные срабатывания; allowlist.
- **P-14:** потеря работы при архивации; сначала тег/архив, потом удаление.
- **Общий откат:** изменения только в ветках coder/**; main мержит и может git revert.

---

## 11. Что не проверено (честно)

1. **recall 8/8 не измерен:** полный экзамен не запускал (он мутирует файлы; P-9 не сделан).
2. **control.db недоступен кодеру:** числа задач/валидаций взяты из сгенерированного
   METRICS.md (HEAD fdbe85fc), не из живой базы.
3. **Токены/стоимость LLM не измеряются:** LLM-вызовы вне репозитория; метрика отсутствует.
4. **Ветки agent/*/audit/*** не проверял по существу (только git diff --stat/имена);
   их научная ценность не оценена.
5. **Внешние числа документов** (13%, 39–70%, 17x/4.4x, 0.703→0.778) не проверял:
   это цитаты из литературы, не факты репозитория.
6. **log_check:** без флага --no-test-count запускает cargo test и идёт >90 с;
   с флагом rc=1 (backlog 2 коммита) — это pre-existing, не моя правка.
7. **Sandbox:** bwrap-песочница существует только для Lean-кандидатов; для recall
   и общих тулов её нет. Утверждение «песочницы нет вообще» было бы неверным.

---

## 12. Приложение: ключевые команды

    git rev-parse --short HEAD                                  # 1af6d3f6
    git rev-list --all --count                                  # 2157
    git ls-tree -r --name-only HEAD | grep -c '^morphogenesis/' # 0
    git rev-list --all --objects | grep -c 'queue\.json$'       # 0
    python3 -m unittest discover -s lab/tests -t .              # 124 OK
    python3 checks/statement_lint.py                            # rc=0, 322 теоремы
    python3 checks/finding_lint.py                              # 371 FINDING, 0 ложных
    python3 checks/log_check.py --no-test-count                 # rc=1 (backlog)
    python3 tools/policy_check.py                               # rc=0
    python3 checks/map_coverage_fresh.py                        # rc=0
    wc -l docs/agent/AGENT_STATE.md docs/agent/AGENT_LOG.md     # 144 / 12619
    wc -l docs/agent/METRICS.md docs/agent/GATE-RECALL.md       # 59 / 77

---

## 13. Полнота разбора: что первая версия сжала (прямой ответ)

Прочитано **всё**: Док-1 — 190 строк целиком; Док-2 — 30 страниц, 58 886 знаков
(pypdf; сверка pdfminer 59 279 знаков). Но первая версия артефакта **сжимала перечень**:
14 названных методов, 9 числовых результатов и 13 имён файлов в неё не попали.
Ниже они восстановлены дословно. Ни один пункт не отброшен как «не важный»:
у каждого есть статус (ЕСТЬ / ЧАСТИЧНО / НЕТ / НЕВЕРНО / Н/П) и причина.

| что было сжато | было в v1 | где теперь |
|---|---|---|
| G-Designer, GTD, ATM, MANTA, EvoAgentX, AFlow | 0 упоминаний | §14.2, §15 (стр. 3, 6, 12) |
| TextGrad, GEPA, EvoPrompt, APE, MIPRO | 1–3 частично (DSPy/OPRO/Reflexion) | §14.2, §15 (стр. 2) |
| Agentic Context Engineering (ACE), SAGE, Meta-Agent | 0 | §14.2, §15 (стр. 8, 4) |
| Meta-Architect, Meta-Optimizer, Meta-Coder | 1 (только в non-goals) | §15 (стр. 26) |
| Reactor, Architect, Coding Agent, State Bridge | 0 | §15 (стр. 11–13, 19–22) |
| Shadow-Before-Live, State-Routing Completeness | 0 (было только Capability Monotonicity) | §14.2, §15 (стр. 3) |
| Two-Speed Evolution, Darwin Gödel Machine | 0 | §15 (стр. 6, 10) |
| числа 18 282→122, 66.7→57.1, 17x/4.4, 39–70, 3.3→61.7, 0.703→0.778, 55→32, +13.4, 91/80, 82.7, +13.2/+2.8, 3–7, 12.5/87.7, 3.3x, 48/56, ≤8, 8 дней, 7 улучшений | не было | §16 |
| claims_lint.py, verify.py, make_artifact_table.py, safe_commit.py, library_inbox, ci_canary_pond.py, nightly.yml, queue-debug, lab_health, health.md, ATTENTION.md, notices.md, journal.jsonl | не было | §14.1 |

Итоговая арифметика полноты: **43 пункта Док-1** (§2) + **26 пунктов Док-2** (§15)
+ **7 компонентов** (§3) + **все имена и числа** (§14, §16) = ни одного потерянного пункта;
различие только в том, что часть пунктов получает статус «Н/П — внешняя литература», а не «НЕТ в коде».

## 14. Документ 1: полный перечень, включая имена файлов, методов и чисел

### 14.1. Все файлы и команды, названные документом

| имя в документе | в HEAD | в истории | реальный аналог | решение |
|---|---:|---:|---|---|
| morphogenesis/experiments/ | 0 | 0 | results/ 587, scratch/ 237 | не создавать |
| manuscript/, library/, reports/, articles/ | 0 | 0 | papers/ 85, literature/ 1129, docs/ 718 | не создавать |
| tests/ + pytest + run_tests.py | 0 | 0 | lab/tests, 124 unittest OK | pytest не ставить (запрещён) |
| lab/state.json, lab/registry.json | 0 | 0 | control.db (tasks/leases/attempts/decisions) | JSON-состояние не вводить |
| lab/queue.json + item-claim + queue-locks | 0 | 0 | tasks/leases/CAS/fencing (410 Gone) | не заменять на файловую очередь |
| scripts/lab.py | 0 | 0 | lab/service/control.py 1620, v2_ops.py 1677, lab/cli/main.py | сохранить |
| scripts/verify.py | 0 | 0 | run.sh 13 секций, gate.yml, 270 чеков | сохранить гейт |
| scripts/make_artifact_table.py, safe_commit.py, library_inbox | 0 | 0 | METRICS.md (генерируется), git-ветки coder/** | не воспроизводить |
| scripts/ci_canary_pond.py, nightly.yml | 0 | 0 | gate.yml → bash run.sh all; preflight | nightly не нужен |
| lab/ATTENTION.md, requires_owner, notices.md | 0 | 0 | Blocked 412, обязательные сообщения (unacked=0), docs/QUESTIONS.md | сохранить 412 |
| lab/reviews/ | 0 | 0 | decisions + validations (13 записей, manual) | закрывается П-10 |
| lab/README.md, lab/STATUS.md, lab/health.md, lab_health | 0 | 0 | AGENT_STATE 144, METRICS 59, GATE-RECALL 77 | сохранить |
| runs/<run_id>.json | 0 | 0 | results/ 587, .coord 1601 | сохранить |
| morphogenesis/logs/journal.jsonl | 0 | 0 | git 2157 коммитов + audit_events (audit_chain_ok=True) | сохранить |
| claims_lint.py, queue-debug | 0 | 0 | политика прав policy_check rc=0; ручной разбор main | не создавать |
| RabbitMQ / очередь сообщений | 0 | 0 | control.db: messages, message_receipts, ack | уже есть (Bus) |
| Docker / sandbox | 0 (бинаря нет) | 0 | bwrap только для Lean-кандидатов | П-9 |
| vector DB / RAG / embeddings | 0 | 0 | kg 35 JSONL + literature 1129 + grep | не внедрять (см. §7) |
| Jupyter, AutoGen, LangGraph, CrewAI, CAMEL/AgentVerse | 0 | 0 | CLI+checks+workcells | Н/П, не внедрять |

### 14.2. Все методы и фреймворки, названные в Док-1 (с числами документа)

| метод / фреймворк | что документ утверждает (числа) | статус в репо | решение |
|---|---|---|---|
| OPRO (Yang et al.) | LLM как оптимизатор промптов | аналога нет; промпты вне репо | Н/П |
| APE (Zhou et al.) | автоматический поиск промптов, одноэтапный | аналога нет | Н/П |
| EvoPrompt | эволюция популяции промптов | аналога нет | Н/П |
| DSPy / MIPRO | мета-программа; **+13% на 5 из 6 задач** | dspy не установлен, pip запрещён | не внедрять |
| Reflexion | вербальная рефлексия в памяти; **91% HumanEval 5-shot** (GPT-4 80%) | GATE-RECALL + LESSONS.md 794 — функциональный аналог | развивать как есть |
| Multi-Agent Reflexion (2026) | несколько «личностей» критикуют; **HumanEval до 82.7%** | одна модель, дебатов нет | не внедрять |
| Self-Refine | цикл критика→перегенерация; **~20% среднего прироста** | цикл attempt→verdict→manual_review | частично есть |
| Multi-Agent Debate (Li 2023) | дебаты агентов | нет | не внедрять |
| Voting or Consensus? (ACL2025) | voting **+13.2%** reasoning, consensus **+2.8%** factual, AAD/CI **+3–7%** | детерминированный гейт, голосований нет | не внедрять (нет метрики) |
| MetaGPT | assembly line + человеческие SOP | workcells 4 + CODE-2026-NNNN | частично (роли/этапы) |
| ChatDev | агенты по фазам разработки | coder/exper/lit + гейт | частично |
| SWE-agent / ACI | интерфейс агент–компьютер; **pass@1 12.5% SWE-bench, 87.7% HumanEvalFix** | tools/coord.py 52 КБ + lab/cli/main.py — ACI-аналог | сохранить |
| LangGraph | граф с циклами и условными рёбрами | control.db state-machine (ready→…→integrated) | не внедрять |
| AutoGen | оркестрация LLM/людей/инструментов | workcells + messages | не внедрять |
| Voyager | библиотека навыков; **в 3.3 раза больше предметов** | LESSONS.md, GATE-RECALL | частично |
| AlphaEvolve | эволюция кода; **4×4 за 48 умножений, первое улучшение за 56 лет** | нет | Н/П (нет инфраструктуры) |
| CoMAS (2025) | совместная эволюция популяции агентов | нет | не внедрять |
| «More Agents Is All You Need» | выигрыш ансамбля = статический трюк | нет | не внедрять |
| AgentVerse / CAMEL | control loop Input→Planning→Execution→Gate→Update→Iteration | жизненный цикл задач control.db | ЕСТЬ (иначе) |
| CrewAI (Док-2) | роли «исследователь/аналитик/критик» | coder/exper/lit + checks | ЕСТЬ (4 роли) |
| «маркетинг не доказан» | автономия без критика деградирует | гейт + права + revert | ЕСТЬ (принцип) |

### 14.3. Все проектные требования Док-1 и их судьба

| требование документа | реальный код | статус | решение |
|---|---|---|---|
| 7 компонентов: Planner, Decomposer, Executor, Critic, Memory, Bus, Toolset | §3 | ЕСТЬ | не строить заново |
| Control loop: Input → Planning → Execution → Quality Gate → Update → Iteration | ready→claimed→submitted→validated→integrated/rejected | ЕСТЬ | сохранить |
| Роли как system-prompts (4 текста: Planner/Executor/Critic + Decomposer) | rights.json 4 роли + WORKER-INSTRUCTIONS 214 + ROLE.md 11 186 Б | ЧАСТИЧНО | промпты не хранить в репо |
| Сообщение JSON: from, to, role, task_id, content, verdict | messages + message_receipts + ack | ЕСТЬ | сохранить |
| state.json: active_tasks/in_progress/results, атомарно | tasks/leases/attempts, SQLite-транзакции | ЕСТЬ (иначе) | JSON не вводить |
| Memory: vector DB, резюме каждой итерации | kg 35 + literature 1129 + results 587 + .coord 1601 | ЕСТЬ (иначе) | векторную БД не вводить |
| Декомпозиция с retrieval похожих примеров | main → CODE-NNNN вручную; kg есть | ЧАСТИЧНО | П-10 (журнал решений) |
| Инструменты: LLM, Jupyter, git, поиск статей, библиотеки morphogenesis | tools 155, core Rust 191, laws 78, run.sh | ЧАСТИЧНО | Jupyter/поиск не добавлять |
| Sandbox (docker/Python) отдельно от LLM-интерпретации | bwrap только для Lean-кандидатов | ЧАСТИЧНО | П-9 |
| Quality Gate + A/B по каждой подзадаче + voting/consensus | гейт + recall; A/B структур нет | ЧАСТИЧНО | П-10 |
| Метрики: время, запросы к LLM, токены, доля тестов | время/тесты есть; токенов нет | ЧАСТИЧНО | вне scope (LLM снаружи) |
| Бюджет итераций/времени как safety rail | ttl/heartbeat/max_attempts/max_lease + manual_review | ЕСТЬ | сохранить |
| Права: Executor — код, Critic — результаты, Planner — задача | rights.json write_scope/forbidden_roots, policy_check rc=0 | ЕСТЬ | сохранить |
| Self-improvement: датасет «проблема–решение», авто-тюнинг промптов, rollback | LESSONS.md + git revert; авто-тюнинга нет | ЧАСТИЧНО | П-10; RSI не делать |
| Каталоги agents/, protocol/, state/, tools/, memory/, tests/, evaluations/, docs/roles/ | 0 путей | НЕТ | не создавать |
| Псевдокод while not done and budget_not_exceeded | state-machine + max_attempts | ЕСТЬ (иначе) | сохранить |
| Миграция: сохранить журналы/CI, заменить queue.json на bus, переписать AGENTS.md | bus уже в control.db; AGENTS.md машиночитаем (§1–§6) | ЧАСТИЧНО | bus принять, переписывание отклонить |
| 5 этапов миграции + критерии готовности + реверсивность | гейт, ветки, worktree, revert | ЧАСТИЧНО | §6 (этапы) |
| Сравнение: сохранить журналы/артефакты/верификацию, заменить очередь/claims/AGENTS.md | сохранять всё; заменять нечего | ЧАСТИЧНО | §7 (non-goals) |
| Заключение: формализовать общение, критика, бюджеты | Bus + Critic + бюджеты есть | ЕСТЬ | принять |

## 15. Документ 2: постраничный разбор всех 30 страниц

| стр. | всё, что на странице (термины и числа) | статус в репо | решение |
|---|---|---|---|
| 1 | сдвиг от статических систем к самоэволюции; 3 оси: локус (модель/контекст/архитектура), время (intra-test-time / inter-test-time / online-offline), механизм (награда/имитация/популяция); переход prompting → programming | оси не реализованы как таксономия; аналог: task lifecycle | Н/П (теория) |
| 2 | EvoPrompt (**≤8 итераций**); GEPA (Genetic-Pareto, рефлексия); OPRO (**3 агента**: target/optimizer/evaluator; **+8% GSM8K, +50% BBH**); TextGrad (**51%→55% GPQA, +20% относительного на LeetCode-Hard**) | всё внешняя литература; промптов в репо нет | Н/П |
| 3 | предел промпт-методов (статический workflow); G-Designer (вариационный графовый автоэнкодер, протоколы под задачу); GTD (Guided Topology Diffusion, прокси-модель с многокритериальной наградой); ATM (Autonomous Topology Mutation) + инварианты Capability Monotonicity, State-Routing Completeness, Shadow-Before-Live; **3.3%→61.7%**; MANTA (двухпоясная библиотека навыков) | 4 роли фиксированы; ATM/GTD/G-Designer нет; Capability Monotonicity нет | НЕТ → П-13 (closure), остальное non-goal |
| 4 | MANTA: планировщик топологии, аудитор трассировки, отражатель навыков; частые фиксы — сериализация параллельных групп и добавление критика; RSI (вложенные циклы); **8 дней, 7 улучшений, 0.703→0.778, reward hacking 55%→32%**; Meta-Agent (2 фазы, граф зависимостей, проверки на каждом шаге; ошибки локальные/родительские/структурные; **MATH +13.4 п.п.**) | критик уже есть (270 чеков); мета-агента нет; RSI нет | RSI — non-goal; критик сохранить |