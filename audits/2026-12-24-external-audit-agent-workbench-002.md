# EXT-AUDIT-AGENT-WORKBENCH-002 — внешний аудит №3: Agent Workbench marfagenez

**Дата:** 2026-12-24. **Аудитор:** внешний Claude (по брифу `EXT-AUDIT-BRIEF-AGENT-WORKBENCH-002`, коммит `71d0200f5`).
**Проверенные снимки:** master `5d8b306e4` (CI `windows-contract` = success, 2026-12-24T05:23:42Z); ветка `plan/agent-first-20261224` `6131bbf6c`; бриф `71d0200f5`.
**Метод:** GitHub API (дерево 8471 запись master / 8475 plan, contents, check-runs, annotations), точные подсчёты строк/таблиц, чтение контрактов и кода. Ничего не устанавливал, не исполнял, не менял; `marfagenez1/` не исполнялся.
**Статус:** read-only аудит. Не канон, не план, не заявление о реализованном. Маркеры: **[П]** проверено, **[Ч]** частично, **[Н]** не проверено/UNKNOWN, **[Р]** рекомендация.

---

## 1. Проверка фактов брифа (§2, §4)

| # | Утверждение брифа | Вердикт | Доказательство / уточнение |
|---|---|---|---|
| 1 | master `5d8b306e`, CI зелёный | **[П]** | commit «Harden handle-relative artifact open probe… (#124)»; check-run `windows-contract`=success |
| 2 | PR #125 красный, `WaitNamedPipeWin32:2` | **[Ч]** | PR open, head `140c44032`, `windows-contract`=failure (07:07:38Z), mergeable_state=unstable. **Текст ошибки из логов не подтверждён**: аннотация только «Process completed with exit code 1». Конкретная строка `WaitNamedPipeWin32:2` — со слов главного, остаётся [Н] до чтения лога |
| 3 | PR #126 зелёный, только Audit B | **[П]** | open, head `763b33a98`, `windows-contract`=success |
| 4 | PR #120 open, заменён #125 | **[Ч]** | open подтверждён; «заменён» — содержательно не проверял |
| 5 | Audit A сохранён дословно, 559 строк | **[П]** | 559 строк, 58 104 байта UTF-8. В disposition указано «55 859 байт» — расхождение учёта (вероятно символы vs байты), несущественно, но зафиксировано |
| 6 | Audit B 1170 строк | **[П]** | 1170 строк, 106 363 байта; disposition «107 533» = ровно +1170 → учёт с CRLF. Файлы на месте |
| 7 | Disposition: 131 пункт = 66 A + 65 B, вердикт+обоснование каждому | **[П]** | Таблицы §2/§3: ровно 66 и 65 строк с ID `A-*`/`B-*`, в каждой вердикт и обоснование; файл 301 строка. **Но:** словарь вердиктов открытый (≥30 русских формулировок: «принять как…», «отложить/отклонить сейчас»…), а не замкнутый enum accept/modify/reject/defer/verify — для ledger это needs-normalization |
| 8 | Нет `mzf`, Mailbox, WorkItem, Cabinet, Goal, Bootstrap | **[П]** | Поиск по всему активному дереву — 0 совпадений вне `marfagenez1/` |
| 9 | Нет `math/`/lakefile в активном master | **[П]** | lakefile только `marfagenez1/cslib-probe/`, `marfagenez1/laws/` |
| 10 | Science.Core: 3 модели; «протоколы и результаты EXP-001…004» | **[Ч]** | Модели и тесты есть. Протоколы: md×4, json×3 (001/003/004; **EXP-002 без machine-readable json**). **Результаты: в `science/results/` только `EXP-001-baseline-run-51276485034.json`** — формулировка брифа о результатах 001…004 неточна |
| 11 | Транзакционные API журнала / full recovery не реализованы | **[П]** | `TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md` §2 дословно: schema v1, rules, constraints есть; публичных mutation API, full verifier, restart recovery, quota, atomic binding — нет |
| 12 | Goose проверен ограниченно (initialize) | **[П]** | `NATIVE-HARNESS-CONFORMANCE.md`: pinned Goose 1.44.0, SHA-256 pin, CI run `51472395094`; `session/new` explicitly not claimed. **Важно:** probe исполняет Goose **в AppContainer** → заморозка security требует trusted-варианта probe, иначе теряется единственный real-harness conformance |
| 13 | Локально: .NET 10.0.405, Py 3.14.11, Lean 4.33.1, PS 7.7.1, doctor проходит | **[Н]** | `environment-manifest.json` всё ещё `declared_not_yet_observed_on_user_machine`, Lean pin «pending P0». Локальное наблюдение **не записано в артефакт** — нарушение собственного принципа «пины — закон» (мягкое, исправляется одним host-manifest) |
| 14 | Архив read-only, snapshot `6cacb8f7d` | **[П]+** | Не только декларация: `run.ps1` гейтит `HEAD:marfagenez1` tree SHA == manifest + чистоту working tree; CI шаг «Verify Windows-only boundary and immutable archive». **Инцидент уже был и обработан:** `recovered-historical-intake/2026-12-24/README.md` — пост-снапшотные добавления вынесены byte-for-byte в карантин保全. Гейт сработал как задумано |
| 15 | CI — hosted Windows Server, не Win11 | **[П]** | manifest: windows-latest = Server 2025 (10.0.26100) |
| 16 | Карта репозитория §4 | **[Ч]** | Пропущены существующие каталоги: **`recovered-historical-intake/2026-12-24/`** (литература `LAWS-FROM-LITERATURE.md` + json + `bundle_integrity_v2.py` + ACCEPTANCE) и **`providers/`** (профиль codebase-memory-mcp v0.13.0). Первый прямо релевантен вопросам о литературном графе и переносе опыта |

**Итог проверки:** бриф честен по существу; найдены 4 уточнения (результаты EXP, словарь вердиктов, security-зависимость Goose-probe, незаписанные локальные пины) и 2 пропуска в карте. Ни одно не меняет направление.

---

## 2. Оценка рамки под задачу владельца

**Вердикт: рамка верна.** Native harnesses + внешний тонкий Workbench + математика в центре + очередь целей + audit ledger — правильная инверсия (состояние первично, агент эфемерен). Разногласие с аудитами A/B по H4-as-gate **принимаю как обоснованное**: владелец явно снял требование, а научная целостность обеспечивается integrity-механизмами, не изоляцией процессов. Но «доверенная среда» ≠ «без модели отказов»: агенты всё равно умирают, забывают, дублируют действия и пишут одновременно. Ниже — где рамка недооценена:

1. **Identity-дыра в плане.** Журнальный контракт сейчас security-центричен: actor выводится из authenticated ACP binding, identity из JSON не принимается. Если security-слой заморожен, **нужна явная trusted-ревизия контракта**: откуда берётся `agent_id/cabinet_id` (env/invite), что считается claimed identity, и как журнал это фиксирует. План `6131bbf6c` это подразумевает (Q6.2), но не называет как обязательную ревизию контракта — добавить.
2. **Заморозка security не должна убить conformance.** Goose-probe зависит от AppContainer (см. п.12). Заморозка = отдельный optional CI-профиль + trusted-вариант probe, не удаление.
3. **Main-администратор без ревью — единая точка отказа научной целостности.** Полная автономия приемлема только внутри integrity-rails (см. F7): иначе один ошибочный коммит Main меняет гейты, которые должны ловить его ошибки.
4. **Целостность уже частично реализована и проверена инцидентом** (архивный гейт + карантин). Плану не хватает **распространения этого паттерна** на новые CAS/journal: write-once + hash + гейт в `run.ps1 verify` + backup/restore drill + внешний якорь хэша.
5. **Литературный граф не с нуля:** в master уже есть карантинный intake с integrity-проверками. Первый шаг лит-агента — ревью и миграция этого bundle, а не краулинг с чистого листа.
6. **Риск «второй тяжёлой системы»** реален: audit ledger + goal queue + workbench + math graph одновременно. Минимальные схемы (§7) и порядок «сначала ledger+queue на SQLite, потом всё остальное» — правильный P0.

---

## 3. Вердикты по 10 пунктам предлагаемого направления (§3 брифа)

| Пункт | Вердикт | Поправка / механизм |
|---|---|---|
| 1. Не переписывать; reuse broker/journal/CAS/CI; security не тащить | **ОСТАВИТЬ + поправка** | Обязательная trusted-ревизия journal-контракта (identity без auth); trusted-вариант Goose-probe; security-код → optional CI-профиль, не удаление; ADR о заморозке #125/#120 |
| 2. Целостность вместо security | **ОСТАВИТЬ + усилить** | Добавить: single-writer процесс, hash-chain событий, backup+restore drill, публикация head-хэша журнала во внешний якорь (Git-тег). Паттерн уже доказан на архиве — распространить |
| 3. Тонкий Workbench `mzf` CLI+MCP stdio+SQLite+CAS | **ОСТАВИТЬ** | Один C#-проект, один exe в двух режимах; official MCP C# SDK (пин версии; v1.0 GA март 2026 , 2.x поддерживает net10 ) |
| 4. Bootstrap в одно действие | **ОСТАВИТЬ** | Детерминированный bundle + byte-replay 10/10 как гейт; для harness без авто-tool — launcher вставляет вывод `mzf boot` в первую реплику |
| 5. Durable mailbox + WorkItem DAG | **ОСТАВИТЬ + упростить** | Не DAG-фреймворк: плоская таблица + deps-рёбра + проверка циклов; FSM ≤7 состояний; CAS через `BEGIN IMMEDIATE` + `UPDATE…WHERE revision=?`; reviewer≠author |
| 6. Очередь целей (P0) | **ОСТАВИТЬ** | Детерминированный `next`: ready ∧ deps done → (priority, aging, created_at); aging против starvation; reorder = поле + decision record |
| 7. Audit ledger (P0) | **ОСТАВИТЬ + механизм** | Замкнутый enum disposition + free-text rationale; блоки = markdown-AST с sha256; покрытие проверяется **кодом** (set difference), не LLM-самоотчётом; текущие 131 строку мигрировать с нормализацией словаря |
| 8. MathObject v0 + Lean-пилот | **ОСТАВИТЬ + поправка** | Схема нейтральна (kind/domain/units, без биологии); пилот EXP-003 + **нейтральный контроль EXP-004 (conservation)**; первый пилот по возможности на core Lean+Batteries **без mathlib** (снимает Windows-cache риск, см. F6) |
| 9. Math-пилот параллельно, не ждать DoD/H4 | **ОСТАВИТЬ** | Явный критерий «минимальный workbench готов» = G1.1–G1.4 + один реальный harness; пилот стартует после него, не после полного DoD |
| 10. Лаборатория и лит-граф поверх Workbench | **ОСТАВИТЬ** | Лаборатория v0 = детерминированный runner (протокол JSON → worker → manifest → CAS); LLM — только опциональная диагностика; лит-агент начинает с карантина intake |

---

## 4. Ответы на вопросы владельца (§5)

**5.1. Мини-лаба vs основная.** Оба варианта — **одна кодовая база runner'а**, две lanes (mini/big) с priority class и budget cap. Дублирующий контур не создаётся: mini — та же лаборатория с другим классом бюджета. Совместимость при эволюции = `protocol_version` + env-manifest в каждом run; старые runs ре-исполняются в старом pinned env, несовместимость → UNKNOWN/VOID, не тихий пересчёт. Цена ~1–2 агент-дня поверх runner'а. [Р]

**5.2. Приоритет малых.** Формализация: после завершения текущего big-run лаборатория берёт mini-queue первой; **прерывание big по умолчанию нет** (исключение — big с checkpointable паузами между батчами, пауза только на границе батча). Против starvation: aging `effective_priority = base + λ·wait` + дневной cap mini-бюджета. Несколько математиков → fair-share квота mini-lane на математика. Метрика: p95 latency mini-задачи и число starved big. [Р]

**5.3. Нужен ли экспериментатор-агент.** По умолчанию **нет**: runner = детерминированный код (протокол → CAS → manifest). Дешёвый LLM — опционально для diagnosis/report ошибок запуска; классификация ошибок (env/protocol/infra) сначала детерминированная. Fix протокола — только через review и новую версию протокола. Дизайн — Main/математик, исполнение — код; граница проходит по «кто меняет протокол». [Р]

**5.4. Лит-граф без мусора.** Критерий полезности = **decision-delta**: связь обязана менять предпосылку, предсказание, контрпример или очередь; узел без привязки к открытому вопросу/claim/MathObject → карантин, не граф. Ревью: math-impacting рёбра — математик, queue-impacting — Main; библиографические метаданные — прямая запись с выборочным ревью. Три графа не сливаются: typed refs в одной БД. Метрики: adoption (ссылки из math/lab за 30 дней), review precision. [Р]

**5.5. Видимость лит-агента.** Pull-модель без daemon: `workspace.delta(cursor)` при каждом bootstrap/tool-вызове + append-only события. Push не нужен до измеренной latency-нужды. Права: библиография — напрямую; рёбра, меняющие math-предпосылки — propose → математику; меняющие очередь — propose → Main. [Р]

**5.6. Мат-граф с нуля из старых EXP.** Импорт-конвейер: каждый старый объект → новый MathObject со статусом `imported_unverified` + provenance (старый id/commit/locator); обязательные вычисления пересчитываются; статусы **не повышаются импортом**. Старые EXP-001…004 — данные для witness/контрпримеров, не истины. Чужие публикации — через OpenAlex/Crossref с immutable snapshot в CAS; старый `kg/claims.jsonl` и `recovered-historical-intake/` — первые кандидаты миграции (после ревью карантина). [Р]

**5.7. Карта кода в один запрос.** Формат: **map-digest ~500 токенов** (модули, entrypoints, ключевые рёбра) + freshness (HEAD + dirty-hash) + явные UNKNOWN-зоны; детали — JIT по ссылкам. Гейт «open exact source before claim»: derived-карта не доказательство. Существующего Roslyn-индекса достаточно для старта (C#-ядро); остальное — по мере появления кода. [Р]

**5.8. Main как админ кода.** Автономия внутри rails: каждое изменение контура = WorkItem + acceptance-тесты + CI green + append-only decision record + путь отката (git revert). **Изменения самих гейтов/политик — только с независимым review (reviewer≠author: второй harness или внешний аудит).** Push владельцем сохраняется. Кто проверяет Main: тесты + CI + периодический внешний аудит + planted-defect recall на гейтах. [Р]

**5.9. Общая цель.** Операционализация v0: `U = Σ verified MathObjects (вес = широта применимости) + воспроизведённые runs + принятые артефакты полезной работы − cost`. «Полезная работа» — выбрать **один** измеримый benchmark первым (варианты в §10). Анти-Goodhart: sealed holdout, planted defects, независимый review; прогресс = ΔU, не число действий. Точное определение «цифрового живого существа» остаётся открытым — и это честно зафиксировано в science/README как гипотеза, не закон. [Р]

**5.10. Переключение ролей.** Тот же процесс/сессия Main + инструмент `role.assume(profile)`: system prefix не меняется, контекст и кэш сохраняются; роль/задача приходят tool-ответом и повторяются в checkpoint (страховка от забывания). Отдельная сессия — только если роль требует другого harness/модели. [Р]

---

## 5. Ответы на вопросы главного (§6, все 45)

| № | Ответ | Статус |
|---|---|---|
| 1 | MCP stdio + CLI достаточно для v0. Несколько harness = несколько stdio-процессов над одной SQLite (WAL, single-writer через `BEGIN IMMEDIATE`+busy_timeout). Daemon/HTTP — только после измеренной нужды в push | [Р] |
| 2 | Invite-файл в workspace (`invite.json`: cabinet_id, role, db path) + env `MZF_CABINET`/`MZF_HOME`; создаёт Main командой `cabinet.create`; привязка — env MCP-подключения. Identity — данные журнала, не security | [Р] |
| 3 | Launcher-обёртка вставляет вывод `mzf boot` в первую реплику; AGENTS.md ≤20 строк «вызови workspace.bootstrap». Измерять cold-start на каждом harness, не предполагать | [Р] |
| 4 | Таблицы (текущее состояние, revision) + append-only events (аудит) + генерируемые проекции. Полный event sourcing отложить: граница сложности — «events не пересобираются при каждом старте» | [Р] |
| 5 | CAS + журнал достаточно против двойного владения при single-writer. File-claims — advisory + UNIQUE constraint. Жёсткие блокировки не нужны; lease expiry — UX-сигнал, не correctness | [Р] |
| 6 | Heartbeat = timestamp checkpoint'а; timeout → `stale`, не `dead` (контракт уже запрещает infer death). Эскалация: reminder → reassign через CAS → Main встаёт в роль. «Умер vs думает» без heartbeat неразличимо — поэтому heartbeat обязателен | [Р] |
| 7 | Bundle v0: role, mission, current WorkItem (acceptance/deps/status), next step, unread inbox, 5–10 refs, cursor, constraints; ≤~1500 токенов. Метрика: 10 frozen-вопросов + токены/время до первого полезного действия | [Р] |
| 8 | Да: один стабильный system prefix, роль — tool-ответом. Выигрыш: cache + ротация агентов. Потеря: роль не «в голове» — компенсировать role-card в первом ответе и в checkpoint; качество мерить bake-off | [Р] |
| 9 | Пассивный журнал usage там, где harness отдаёт; UNKNOWN где не отдаёт. Свой proxy не строить (инфраструктура + ToS-риски) до измеренной нужды | [Р] |
| 10 | Все 5 предложенных годятся без нового instrumentation (журнал Workbench). Tokens — только если harness отдаёт, иначе proxy-метрика tool-calls. См. §8 | [Р] |
| 11 | Один кабинет на агента с переключаемым role-profile. Видимость = фильтры API (данные), не security. Отдельные кабинеты на роль — до измеренной путаницы не нужны | [Р] |
| 12 | Тот же процесс + role-profile tool (контекст/кэш целы). Отдельная сессия — только под другой harness/модель | [Р] |
| 13 | Блоки = абзацы/пункты списков/строки таблиц с sha256; атомарные пункты внутри блока — опционально. Покрытия «каждый содержательный блок ≥1 disposition» достаточно; до предложений — избыточно. Navigation/duplicate маркируются с причиной | [Р] |
| 14 | Детерминированный markdown-AST сегментатор → block_id; LLM только предлагает атомизацию; полнота = set difference, проверяется кодом. Без LLM-самоотчёта | [Р] |
| 15 | `needs_verification` → WorkItem type=verify с owner+deadline; закрывает исполнитель + reviewer≠author. Аудит не закрывается с открытыми verify по содержательным блокам (или явный defer + goal) | [Р] |
| 16 | Плоская goals + deps-рёбра (цикл-чек) + WorkItems ссылкой на goal; иерархия — проекция. Reorder = priority + decision record. Выданные claims не отзываются автоматически; срочное — явный revoke+handoff | [Р] |
| 17 | `accept` → авто-создание goal-кандидата (proposed) с UNIQUE(audit_id, block_id); Main подтверждает/сливает. Дедуп: source-ref UNIQUE + similarity-review | [Р] |
| 18 | Decision log (context/decision/rationale/links) + owner-instruction log + cursor; boot Main читает последние N решений + открытые goals. Достаточно | [Р] |
| 19 | Git: код, политика, схемы, гейты, протоколы, предрегистрации, raw-аудиты, генерируемые проекции. БД/CAS: всё состояние (задачи, сообщения, решения, артефакты). Никаких commit-per-event | [Р] |
| 20 | Да: Main работает через ту же FSM (self-assigned WorkItems) — иначе восстановление и аудит теряют полноту; цена мала | [Р] |
| 21 | EXP-003 `CycleRecoveryBound` — да как пилот: целочисленная ceil-арифметика, prereg, witness из grid, асимметрия «positive guarantees / negative inconclusive» ложится на UNKNOWN-дисциплину. Привязку к биологии снимает нейтральная схема + второй объект EXP-004 conservation. См. F6 | [Р] |
| 22 | Formal-обязательные: canonical_form, symbols/types/units, assumptions, lean_ref (file+decl+toolchain hash), axiom audit, non-vacuity witness. Метаданные: maturity/review/applicability/mapping. Оси formal/computed/empirical/conjecture/counterexample не схлопывать | [Р] |
| 23 | Импорт = `imported_unverified` + provenance; пересчёт обязательных вычислений; статусы не повышаются; старые EXP — witness/контрпримеры | [Р] |
| 24 | Одна SQLite, разные таблицы + typed refs (math_id/evidence_id/code_ref). Физическое разделение — до масштаба не нужно; семантика разделена схемой | [Р] |
| 25 | Полезность = decision-delta + adoption за 30 дней + review precision; решает математик/Main; orphan → карантин | [Р] |
| 26 | Структурированный шаблон результата (claims/limitations/next/links) + детерминированные проверки (hash/replay) обязательны; LLM-impact — только предложение со ссылкой на артефакт; locator-gate ловит галлюцинации | [Р] |
| 27 | Оба через один runner: mini-lane + budget cap + aging; совместимость = protocol_version + env manifest | [Р] |
| 28 | Автоматический runner по умолчанию; дешёвый LLM — diagnosis/report опционально; дизайн Main/математик, исполнение код | [Р] |
| 29 | Verified MathObjects, воспроизведённые runs, принятые результаты, cost per verified claim, полезная работа; leading: provenance completeness, cold-start success, review yield | [Р] |
| 30 | Планка: 1 Lean-checked MathObject + 2 реальных harness (bootstrap→задача→сообщение→артефакт) + cold-start replay + **этот аудит закрыт через ledger со 100% покрытием** (dogfooding P0) | [Р] |
| 31 | Да: mini-experiment = повтор подмножества witness-grid EXP-003 через mini-lane (CPU, секунды) — проверяет связку математик→лаборатория без GPU | [Р] |
| 32 | Manifest: commit+dirty, env/tool versions (python/.net/lean/driver), seeds, protocol hash, input hashes, raw outputs, exit, hardware. Re-run = pin env; несовместимость → UNKNOWN/VOID | [Р] |
| 33 | Переиспользовать: claims-опыт (source→generate), kg-данные как imported_unverified, **recovered-historical-intake (уже в master, карантин — нужно ревью+миграционное решение)**, методы предрегистрации, MATH-CONTOUR-доки. Не тащить: .coord/, WSL-сборки, старый runtime | [Р] |
| 34 | .NET 10/C# оставить (Roslyn, reuse broker/journal, typed contracts, Windows); Python — workers; TS не нужен. Минимум риска | [Р] |
| 35 | Digest ~500 токенов + freshness + UNKNOWN; детали JIT; open-exact-source-before-claim | [Р] |
| 36 | Roslyn достаточно для старта; обязательные расширения: map-digest + freshness-gate; SCIP/CPython AST/Lean-LSP — по мере кода; impact/trace отложить | [Р] |
| 37 | Машинно-проверяемые: schema drift spec↔code, forbidden deps (arch-tests), gates-as-code в verify, freshness генерируемых docs, полнота pin-manifest, planted-defect recall, archive tree-hash (уже есть — распространить паттерн) | [Р] |
| 38 | #125/#120 заморозить (не доводить); код — optional hardened-профиль + отдельный workflow по требованию; trusted-вариант Goose-probe обязателен; ADR фиксирует; не удалять — будущее недоверенных harness | [Р] |
| 39 | Rails: WorkItem+тесты+CI+decision+revert; изменения гейтов/политик — reviewer≠author; owner-push gate сохраняется | [Р] |
| 40 | Достаточно: write-once CAS, run manifest, append-only+hash-chain, frozen protocol hashes, single-writer. Добавить: backup/restore drill + внешний якорь head-хэша (Git-тег). Tamper-evident, не tamper-proof — честно | [Р] |
| 41 | git worktree на claim — да (NTFS ok); jj — пилот позже (op-log как страховка); file-claims таблица; merge через Main; reviewer≠author | [Р] |
| 42 | Минимальный реестр ролей сразу как данные (main/math/lab/literature/reviewer); новые роли — записью, не кодом | [Р] |
| 43 | Один C#-проект `Marfagenez.Workbench` + reuse библиотек; один exe `mzf` (CLI/MCP режимы); plugin-архитектура — не сейчас | [Р] |
| 44 | 7 тестов до реальных harness: bootstrap byte-replay 10/10; CAS-race (ровно один winner); mailbox dedup+offline delivery; artifact immutability (overwrite/hash-mismatch fail); cold-start replay; audit coverage gate; recovery failpoints staging→rename→commit | [Р] |
| 45 | Аудиты = регулярные checkpoints (каждый вертикальный срез + по запросу владельца); принимает Main (владелец наделил), владелец — вето указаниями; ledger обязателен; этот аудит — первый тест ledger | [Р] |

---

## 6. Глубокие разборы ключевых решений (формат: A/B существующие + C из первых принципов)

### F1. Identity и bootstrap (Q6.2–3)
- **A) Env-переменная + MCP-параметр** (практика MCP-серверов): дёшево (~0.5 дня), риск — harness не пробрасывает env; MVP: один harness читает `MZF_CABINET`; метрика: cold-start success; гейт: bootstrap-smoke.
- **B) Invite-команда от Main** (паттерн agent-directory из Audit B): Main создаёт кабинет, выдаёт invite-файл в workspace; ~1 день; риск — рассинхрон invite/сессии; метрика: 0 orphan-сессий.
- **C) «Кабинет = каталог-приглашение»**: workspace-каталог сам есть invite (`invite.json` + `mzf boot` launcher); соединение без секретов, identity — claimed запись в журнале. ~1 день; риск — подмена identity доверенным агентом (принят владельцем); метрика: 10/10 cold-start без ввода владельцем; гейт: `verify-workbench-bootstrap`.
- **Вердикт: B+C** (invite-файл + env как транспорт). Цена ~1–1.5 агент-дня.

### F2. Модель состояния (Q6.4–5)
- **A) Таблицы + event log + проекции** (индустриальный мейнстрим, текущий путь broker): ~2–3 дня; риск drift таблицы↔события; MVP: WorkItem FSM + CAS; метрика: 0 double-claim на race-тесте; гейт: recovery-suite.
- **B) Полный event sourcing** (LangGraph/Temporal-стиль): дорого (~5+ дней), вторая тяжёлая система — **отклонить сейчас**.
- **C) «Журнал = закон, таблицы = кэш»**: events authoritative, таблицы — пересобираемые проекции; инварианты доказуемы позже в Lean/Quint. Отложить как v1-эволюцию, не v0.
- **Вердикт: A сейчас, C как направление.** Гейт: failpoints на каждом переходе staging→flush→hash→rename→commit (kill → классифицировано, 0 потерь/дублей).

### F3. Лаборатория: runner vs агент + mini-lane (Q5.1–3)
- **A) Детерминированный runner** (текущий паттерн EXP: protocol json → model → report с config SHA-256): ~2 дня; риск — хрупкость на новых ошибках; метрика: replay exact; гейт: manifest completeness.
- **B) Дешёвый LLM-экспериментатор** (OpenHands/Goose-стиль): гибче на ошибках, но галлюцинации в результатах — **отклонить как исполнителя**, оставить как diagnosis-опцию.
- **C) «Эксперимент = чистая функция CAS→CAS»**: lab = мемоизированный evaluator; mini/big — классы бюджета одного движка; совместимость = protocol_version + env pin. Это и есть механизм против «устаревающей мини-лабы».
- **Вердикт: A+C, B только diagnosis.** Цена ~2–3 агент-дня. Метрики: p95 mini-latency, starved big=0, replay exact.

### F4. Литературный граф: полезность (Q5.4–5)
- **A) Zettelkasten/citation graph** (Луман, классика): риск — объём ради объёма; брать как форму узлов, не как критерий.
- **B) OpenAlex/Crossref-краулинг**: данные бесплатны, но OpenAlex перешёл на freemium — бесплатный дневной бюджет с ключом ($1/день) , polite-pool упразднён в декабре 2026 , лимиты кредитов/день  → бюджет-aware краулер с CAS-кэшем обязателен. Crossref — без ключа [Н: перепроверить лимиты].
- **C) «Литература = поставщик различающих свидетельств»**: каждый источник обязан ответить «какую предпосылку/предсказание/очередь он меняет»; orphan → карантин; impact = decision-delta + adoption.
- **Вердикт: C как критерий, B как поставщик, A как форма.** Первый шаг — ревью карантинного intake (уже в master). Цена ~2 дня. Метрика: adoption за 30 дней, review precision; гейт: no-orphan gate.

### F5. Карта кода (Q5.7, Q6.35–36)
- **A) Roslyn-индекс (есть) + map-digest + freshness**: ~1–2 дня; риск synthetic-compilation UNKNOWN edges — честно маркировать; метрика: planted-mutation recall=1.0 (fixtures уже есть).
- **B) SCIP-импортёры / aider repo-map / tree-sitter**: доноры для Python/Lean позже; не сейчас.
- **C) «Карта = проекция с явной областью незнания»**: каждый ответ несёт coverage/freshness; open-exact-source-before-claim как гейт против слепого доверия derived-карте.
- **Вердикт: A+C.** Гейт: `verify-code-intelligence-*` + freshness smoke.

### F6. Первый MathObject (Q6.21)
- **A) EXP-003 `CycleRecoveryBound`**: prereg, детерминизм, целочисленный ceil-bound (`steps = ceil(gap/netRepair)`), witness из grid, контрпримеры necessity. Доказуемо базовой арифметикой Int/Nat.
- **B) Более фундаментальный объект (например, conservation из EXP-004)**: нейтральнее, ещё проще (инвариант ledger'а).
- **C) «Пилот без mathlib»**: core Lean + Batteries, `#print axioms`, запрет sorry/native_decide, lean4checker replay. Снимает главный Windows-риск: mathlib cache на Windows исторически ломался , качает с lakecache.blob.core.windows.net ; полный build mathlib на Win11 — часы [Н: мерить].
- **Вердикт: A как пилот + B как нейтральный контроль схемы + C как способ.** Цена ~2–4 агент-дня (без mathlib). Метрика: time_to_first_checked_theorem; гейт: pinned replay + axiom audit + non-vacuity. Если theorem упрётся в mathlib — отдельный PoC cache на Win11 до расширения.

### F7. Автономия Main-администратора (Q5.8, Q6.39)
- **A) Полная автономия + тесты/CI** (текущий owner-grant): быстро, но гейты может сломать сам Main.
- **B) Обязательный независимый review всех изменений** (классический PR-review): дорого для single-operator, узкое место.
- **C) «Самоизменение через ту же FSM»**: изменения контура = WorkItems с acceptance-тестами; **изменения самих гейтов/политик — reviewer≠author** (второй harness или внешний аудит); decision record + revert; owner-push gate сохраняется; planted-defect recall на гейтах как регрессия.
- **Вердикт: C.** Цена ~0.5 дня политики + тесты. Метрика: 0 gate-changes без review; гейт: policy-change gate в CI.

### F8. Операционализация цели (Q5.9, Q6.29–30)
- **A) Верифицированные MathObjects + reproduced runs** (научный трек science/README).
- **B) Полезная работа как внешний benchmark** (практический трек science/README: coding-agent continuity under injected failures — уже предрегистрирован, не реализован).
- **C) «Цель = функция полезности над графом»**: U = verified claims × широта применимости + полезная работа − cost; анти-Goodhart: sealed holdout + planted defects + независимый review; прогресс = ΔU.
- **Вердикт: A+C сейчас, B как первый work-benchmark** (он уже предрегистрирован — не изобретать новый до его реализации). Первый вертикальный DoD — Q6.30 выше.

---

## 7. Минимальная архитектура Workbench v0 (механизмы)

**Один проект `Marfagenez.Workbench`, один exe `mzf` (режимы CLI / MCP stdio).** Данные вне Git: `%MARFAGENEZ_HOME%/{workbench.db, cas/, workspaces/, invites/}` на локальном NTFS. SQLite WAL, single-writer, `BEGIN IMMEDIATE`, busy_timeout.

**Схемы (минимум):**
- `cabinet(id, role_profile, workspace_path, created_at)`; `role_profile` — данные.
- `work_item(id, goal_id, mission, acceptance, deps_json, status, owner, revision, created_at)`; FSM: `proposed → ready → claimed → in_progress → review → accepted | rejected | cancelled` (+`stale` как флаг, не состояние). Claim: `UPDATE work_item SET owner=?, revision=revision+1 WHERE id=? AND owner IS NULL AND revision=?`.
- `message(id, type, thread, sender, recipient, payload_ref, ack_at, delivered_at)`; UNIQUE(id) → dedup; offline = recipient читает при следующем вызове.
- `artifact(sha256, size, kind, created_at)` write-once; публикация staging→fsync→rename→DB-commit; overwrite attempt → FAIL.
- `event(seq, prev_hash, hash, type, payload, ts)` append-only hash-chain.
- `goal(id, type, priority, status, deps, owner, source, rationale)`; `next` = детерминированный выбор.
- `audit(id, raw_sha, meta)`; `audit_block(id, audit_id, heading_path, text_sha, kind)`; `disposition(block_id, verdict CHECK IN (accept,modify,reject,defer,verify,navigation), rationale, goal_id)`; **coverage gate = содержательные блоки без disposition → аудит не закрывается** (set difference, кодом).
- `decision(id, context, decision, rationale, links, ts)`; `run_manifest` по §5.Q32.

**Команды `mzf`:** `boot`, `delta --cursor`, `goal list/add/reorder/merge/split/assign/next`, `task claim/release/handoff/checkpoint`, `msg send/inbox/ack`, `artifact put/get`, `evidence add/read`, `audit ingest/segment/dispose/coverage/close`, `decision log`, `role assume`, `code map` (позже).

**Git-политика:** код/политика/схемы/гейты/протоколы/предрегистрации/raw-аудиты → Git; состояние → БД/CAS; docs — генерируемые проекции. Worktree на claim; merge через Main.

**Первый вертикальный срез (DoD):** invite → bootstrap (byte-replay 10/10) → Main назначает WorkItem второму harness → handoff+сообщение → артефакт в CAS → kill сессии → cold-start того же кабинета без истории чата → Lean-checked MathObject (EXP-003, без mathlib) → этот аудит проведён через ledger со 100% покрытием.

---

## 8. Метрики первой волны (без нового instrumentation)

| Метрика | Как собирать | Порог v0 |
|---|---|---|
| Cold-start success | 10 frozen-вопросов новому агенту после kill; ответы сверяются с sealed truth | 10/10 |
| Lost/duplicate messages | журнал: sent vs delivered+ack; UNIQUE-нарушения | 0 / 0 |
| Tokens to first useful action | usage из harness где отдаёт; иначе tool-calls proxy [Н где не отдаёт] | тренд ↓ |
| Math provenance completeness | % обязательных полей MathObject заполнены | 100% у accepted |
| Coordination overhead | messages+tool-calls+tokens на принятый результат vs single-agent baseline на той же задаче | multi оправдан только при выигрыше |

---

## 9. Что выкинуть / переделать / добавить в план `6131bbf6c`

**Выкинуть (из активного пути):** доведение #125/#120; H4/AppContainer/leases как гейт; DAG-фреймворк очереди; полный event sourcing; mathlib-зависимость первого пилота; proxy-учёт кэша; второй orchestration runtime.
**Переделать:** journal-контракт → trusted-ревизия identity; Goose-probe → trusted-вариант (security-вариант в optional профиль); disposition-словарь → замкнутый enum + миграция 131 строки; «результаты EXP-001…004» → честный статус (в master только EXP-001 run); host-manifest → записать локальные пины артефактом.
**Добавить:** trusted-ревизию контракта как явный P0-пункт; backup/restore drill + внешний якорь хэша журнала; policy-change gate (reviewer≠author для изменений гейтов); миграцию карантинного intake как первую задачу лит-агента; EXP-004 conservation как нейтральный контроль схемы MathObject; mini-lane aging+budget cap; `recovered-historical-intake/` и `providers/` в карту репозитория.

---

## 10. Решения, требуемые от Main/владельца (пул с вариантами)

1. **Первый math-пилот:** (a) EXP-003 bound [рекомендую], (b) EXP-004 conservation, (c) оба параллельно. По умолчанию: a + b как контроль.
2. **Второй harness:** (a) Goose 1.44.0 (единственный с real-binary smoke; нужен trusted-probe), (b) Codex app-server, (c) DSH-вторая-сессия. По умолчанию: a (пин уже есть).
3. **Заморозка #125/#120:** (a) заморозить + optional профиль [рекомендую], (b) довести #125 до зелёного, (c) удалить security-код.
4. **Первый work-benchmark:** (a) уже предрегистрированный coding-agent continuity [рекомендую], (b) сжатие с byte-identical roundtrip, (c) OCR на holdout.
5. **Mathlib в первом пилоте:** (a) без mathlib (core+Batteries) [рекомендую], (b) с mathlib + PoC cache на Win11, (c) отложить Lean до инфраструктуры.

---

## 11. Самопроверка аудитора

- **Исправлено по ходу:** (1) подозревал отсутствие гейта неизменяемости архива — **опровергнуто**: гейт есть в `run.ps1` и CI, инцидент с пост-снапшотными файлами уже обработан карантином; (2) уточнил «результаты EXP-001…004» — в master только EXP-001 run; (3) байтовые расхождения A/B объяснены учётом (символы/CRLF), дословность подтверждена строками; (4) словарь disposition — открытый, не enum; (5) текст ошибки PR #125 не подтверждён логом — понижен до [Н].
- **Не проверено [Н]:** локальная машина владельца и версии тулчейна; полный лог CI #125; Audit B прочитан через извлечение разделов + disposition, не построчно; лимиты Crossref/S2; время mathlib build на Win11; фактический cache-hit harness-провайдеров.
- **Ограничения соблюдены:** read-only, `marfagenez1/` не исполнялся, security не требовался как гейт (integrity-меры предложены вместо изоляции), prompt cache не считался памятью, master и план главного рассматривались как предмет проверки, не истина.

**Источники:** репозиторий на пинах `5d8b306e4`/`6131bbf6c`/`71d0200f5` (trees/contents/check-runs GitHub API); MCP C# SDK v1.0 GA , 2.x/net10 ; OpenAlex freemium , отмена polite-pool , лимиты ; mathlib cache Windows-риски , endpoint .

---

**Три самых импактных быстрых шага:** (1) audit ledger + goal queue на SQLite с детерминированным coverage-гейтом — и закрыть через них этот аудит (P0, ~2–3 агент-дня); (2) trusted-ревизия journal-контракта + invite/bootstrap + один реальный harness (~2 дня); (3) Lean-пилот EXP-003 без mathlib параллельно (~2–4 дня). Место, где работа застревает сейчас: identity-модель без security не названа явно, а без неё нельзя переиспользовать журнал — это и есть кратчайший путь к «слону»: состояние переживает агента.
