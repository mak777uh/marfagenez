# Разбор второго раунда внешних аудитов — 2026-12-24

**Статус:** рабочий документ главного агента. Не канонический план. Дополняет [разбор первого раунда](2026-12-24-audit-disposition-and-next-plan.md).

## 1. Что пришло во втором раунде

Владелец прислал два текста.

1. **Off-target аудит** — [2026-12-24-off-target-audit-agent-workbench-next.md](2026-12-24-off-target-audit-agent-workbench-next.md), 223 строки, 44 550 байт. Он полностью посвящён другому проекту: `MindOfqc/agent-workbench`, Next.js 15 / Vercel AI SDK / Cloudflare D1. К нашему репозиторию `mak777uh/marfagenez` он отношения не имеет.
2. **Релевантный аудит** — [2026-12-24-external-audit-agent-workbench-002.md](2026-12-24-external-audit-agent-workbench-002.md), 255 строк, 50 156 байт, ID `EXT-AUDIT-AGENT-WORKBENCH-002`. Это внешний Claude-аудит по нашему брифу `71d0200f5`.

Оба текста сохранены дословно. Ниже — построчный разбор по правилу «ни один содержательный пункт не выброшен без обоснования».

## 2. Итог

- **Off-target аудит отклонён целиком для Marfagenez.** Его факты, CVE, SSRF, SQLite/D1, лицензии и рекомендации относятся к чужому репозиторию. Это не значит, что они ложны *для того* проекта; для нашего плана они не имеют силы. Если аудит предназначался `MindOfqc/agent-workbench`, его надо отправить туда. В наш ledger он входит как `out_of_scope` с причиной.
- **Релевантный аудит подтверждает новую рамку** (доверенные native harnesses, тонкий Workbench, математика в центре, без H4-гейта) и даёт ценные уточнения. Большинство его ответов принимается. Главные новые вещи:
  - **Identity-модель без security.** Нельзя просто «заморозить security»: журнал сейчас выводит actor из ACP-binding. Нужна явная trusted-ревизия контракта: кабинет/agent_id из invite/env, identity — данные журнала, не auth.
  - **Audit ledger должен иметь замкнутый enum вердиктов** и машинную проверку покрытия (set difference по блокам), а не свободный текст и не LLM-самоотчёт. 131 строку первого раунда надо нормализовать.
  - **Host manifest.** Локальные версии (.NET 10.0.405, Python 3.14.11, Lean 4.33.1, PS 7.7.1) пока не записаны в артефакт; это нарушение собственного принципа pinning.
  - **Не потерять Goose-probe при заморозке security.** Нужен trusted-вариант probe; security-профиль — optional.
  - **Первый MathObject:** EXP-003 + нейтральный контроль EXP-004, первый пилот — Core Lean + Batteries без mathlib, чтобы снять риск Windows-cache; `#print axioms`, non-vacuity, replay.
  - **Лаборатория:** один runner, две lanes (mini/big) с приоритетом/aging/budget cap; big не прерывать без checkpoint; LLM — только диагностика, не исполнитель.
  - **Литературный граф:** критерий полезности — decision-delta (меняет ли предпосылку/предсказание/контрпример/очередь); orphan → карантин; первый шаг — ревью `recovered-historical-intake/2026-12-24/`, а не краулинг с нуля.
  - **Main-администратор:** автономия сохраняется, но изменения гейтов/политик — с независимым review (reviewer≠author); decision record + revert; owner push gate.
  - **Workbench v0:** один C#-проект/один `mzf` exe; приглашение+env; плоские goals+deps; FSM ≤7; single-writer SQLite; write-once CAS; hash-chain event log; backup/restore drill + внешний якорь head-хэша; 7 базовых тестов до реальных harnesses.
  - **Карта репозитория была неполной:** пропущены `recovered-historical-intake/2026-12-24/` и `providers/`. Добавить в план/бриф.
  - **Фактическая поправка:** в `science/results/` только EXP-001 baseline; протоколы EXP-001…004 есть, но результаты — нет. Наш бриф это сформулировал неточно.
- **Новых принципиальных возражений против плана нет.** Основные изменения — добавить перечисленные механизмы в P0/P1 и зафиксировать решения по пяти вопросам из §10 аудита.

## 3. Покрытие off-target аудита (`MindOfqc/agent-workbench`)

| ID | Пункт | Решение | Обоснование |
|---|---|---|---|
| O-1 | Executive summary: проект — Next.js/Vercel AI SDK web app, SQLite/D1, Cloudflare Workers | Отклонить как не относящееся | Это `MindOfqc/agent-workbench`; наш репозиторий — Windows .NET 10 control plane `mak777uh/marfagenez`. Другой стек, другой код. |
| O-2 | Research questions/scope/timeline | Отклонить | Scope другого репозитория. Наш бриф — `EXT-AUDIT-BRIEF-AGENT-WORKBENCH-002`. |
| O-3 | Инвентаризация MindOfqc: src, GitHub Actions, README, MIT, 6 коммитов, demo workers.dev | Отклонить | Не наш репозиторий; для Marfagenez это не доказательство. |
| O-4 | Архитектура Next.js: ChatApp, Sidebar, `/api/chat`, `/api/messages`, инструменты calc/fetch/note, libSQL, D1 | Отклонить | Не соответствует Marfagenez. У нас нет этого приложения. |
| O-5 | Security: CVE-2024-4068/4067 в Tailwind/braces/micromatch | Отклонить для нас | Наш стек не содержит этого Next.js-приложения/Tailwind; перед adoption проверять наш `dotnet`/NuGet/PyPI/Lean pin отдельно. |
| O-6 | SSRF через `fetch_webpage`, CSRF, HttpOnly/SameSite, CSP, secrets | Отклонить для нас | Инструмента `fetch_webpage` и этого auth-слоя в Marfagenez нет; это findings чужого кода. |
| O-7 | Data privacy/GDPR/data residency, D1 | Отклонить для нас | У нас локальная Windows/SQLite/CAS; D1/Cloudflare не используются. |
| O-8 | Операционные риски: масштабируемость D1, мониторинг, CI/CD, бэкапы | Отклонить как выводы | Не про наш runtime. Общий принцип бэкапов мы уже приняли отдельно (audit3), но не по этому аудиту. |
| O-9 | Лицензии/экспортный контроль/SBOM | Отклонить как выводы | Наш repo MIT/лицензии надо проверять отдельно; этот текст проверял другой repo. |
| O-10 | Воспроизводимые проверки (`npm install`, `npm audit`, `next build`, Snyk) | Отклонить | Неприменимо к .NET/PowerShell/Lean; наши проверки — `run.ps1 verify`, `dotnet`, `pwsh`. |
| O-11 | 8 рекомендаций и план действий (~54 ч, ответственные, риски) | Отклонить целиком | Все основаны на чужом repo; нельзя включать в нашу очередь как будто это наши задачи. |
| O-12 | Mermaid-диаграммы, Gantt, pie, сроки | Не считать доказательством | Иллюстрации к чужому аудиту; не источник фактов. |
| O-13 | Строка «Сеть в песочнице доступна — проверяю факты…» | Игнорировать как мета-текст | Не утверждение о Marfagenez; вероятно, служебный фрагмент. |

## 4. Покрытие `EXT-AUDIT-AGENT-WORKBENCH-002`

### 4.1. §1 — проверка фактов брифа (16 строк)

| ID | Пункт | Решение | Комментарий |
|---|---|---|---|
| R1-1 | master `5d8b306e`, CI зелёный | Принять | Подтверждено; наш локальный master тот же. |
| R1-2 | PR #125 красный, `WaitNamedPipeWin32:2` не подтверждён логом аудитора | Принять уточнение | Мы читали полный лог CI (`51532613867`) и локально воспроизвели `WaitNamedPipeWin32:2`; для аудитора это осталось [Н], для нас — проверено. В `GOAL-QUEUE` уже предлагаем заморозить. |
| R1-3 | PR #126 зелёный, только Audit B | Принять | Подтверждено. |
| R1-4 | PR #120 open, «заменён» содержательно не проверял | Принять уточнение | Статус open/конфликт подтверждён; замену подтверждаем по diff/истории. Не активная ветка. |
| R1-5 | Audit A 559 строк; байты в disposition расходятся | Принять уточнение | Расхождение из-за CRLF/UTF-8/учёта; строки и содержание верны. Несущественно, но зафиксировать. |
| R1-6 | Audit B 1170 строк; байты с CRLF | Принять уточнение | 107 533 в disposition = 106 363 + 1170 CRLF; дословность верна. |
| R1-7 | 131 строка disposition (66 A + 65 B); словарь вердиктов открытый | **Принять с исправлением** | Нужно нормализовать к замкнутому enum (`accept|modify|reject|defer|verify|navigation`) и мигрировать 131 строку; это задача P0. |
| R1-8 | Нет mzf/Mailbox/WorkItem/Cabinet/Goal/Bootstrap | Принять | Подтверждено; Workbench — главный дефицит. |
| R1-9 | Нет math/ или lakefile в master | Принять | Lean только в архивных/фикстурных местах; math-контур отсутствует. |
| R1-10 | «протоколы и результаты EXP-001…004» | **Принять исправление** | В `science/results/` только EXP-001 baseline; EXP-002 без machine-readable json; EXP-003/004 — протоколы/конфиги. Наш бриф был неточен. |
| R1-11 | Транзакционные API журнала/full recovery не реализованы | Принять | Подтверждено контрактом §2. |
| R1-12 | Goose проверен ограниченно (initialize); probe в AppContainer | Принять | Нужен trusted-вариант probe; security-вариант — optional профиль. |
| R1-13 | Локальные пины (.NET/Py/Lean/PS) не записаны в артефакт | **Принять** | Добавить `host-manifest`/обновить environment manifest; это нарушение pinning-принципа. |
| R1-14 | Архив read-only; гейт сработал, intake в карантине | Принять | Подтверждено; паттерн integrity-gate надо распространить на новые CAS/journal. |
| R1-15 | CI = hosted Windows Server, не Win11 | Принять | Не считать CI доказательством Win11-поведения. |
| R1-16 | Карта репозитория пропустила recovered-historical-intake и providers | **Принять** | Добавить в карту и план; `recovered-historical-intake/2026-12-24/` — первый объект для литературного агента. |

### 4.2. §2 — оценка рамки (6 пунктов)

| ID | Пункт | Решение | Обоснование |
|---|---|---|---|
| R2-1 | Рамка верна; H4-as-gate снят обоснованно | Принять | Совпадает с владельцем и нашим синтезом. |
| R2-2 | «Доверенная среда» ≠ «без модели отказов» (смерть, забывание, дубли, гонки) | Принять | Integrity/координация всё равно нужны; мы их уже включаем (CAS, events, claim). |
| R2-3 | Identity-дыра: journal actor выводится из authenticated ACP; нужна trusted-ревизия identity | **Принять как P0** | Иначе нельзя переиспользовать журнал без security. Agent_id/cabinet_id из invite/env; identity — данные журнала; фиксировать в контракте. |
| R2-4 | Заморозка security не должна убить conformance: trusted Goose probe, optional CI | Принять | Сохранить оба профиля; не удалять код/тесты, а вынести в optional. |
| R2-5 | Main-администратор без ревью — единая точка отказа; автономия внутри rails | Принять с поправкой | Main сохраняет полноту власти, но изменения гейтов/политик требуют reviewer≠author (второй harness/внешний аудит) и decision record. |
| R2-6 | Целостность уже частично реализована (архивный гейт); распространить на CAS/journal | Принять | Добавить backup/restore drill и внешний якорь head-хэша (Git-тег) в P1/P2. |
| R2-7 | Литературный граф не с нуля: есть карантинный intake | Принять | Первый шаг лит-агента — ревью/миграция intake. |
| R2-8 | Риск «второй тяжёлой системы» реален; минимальные схемы и P0 сначала | Принять | Держать минимальные схемы; не строить DAG-фреймворк/полный ES. |

### 4.3. §3 — вердикты по 10 пунктам направления

| ID | Пункт | Решение | Уточнение |
|---|---|---|---|
| R3-1 | Reuse broker/journal/CAS/CI; security не тащить | Принять с поправкой | Trusted-ревизия journal identity; trusted Goose probe; security → optional CI; ADR о заморозке #125/#120. |
| R3-2 | Integrity вместо security | Принять + усилить | Single-writer, hash-chain events, backup/restore drill, внешний якорь; tamper-evident, не tamper-proof. |
| R3-3 | Тонкий Workbench `mzf` CLI+MCP stdio+SQLite+CAS | Принять | Один C#-проект, один exe; official MCP C# SDK (пин версии); net10. |
| R3-4 | Bootstrap в одно действие | Принять | Deterministic bundle, byte-replay 10/10; для harness без авто-tool — launcher вставляет `mzf boot` в первую реплику. |
| R3-5 | Durable mailbox + WorkItem DAG | Принять + упростить | Не DAG-фреймворк: плоская таблица + deps-рёбра + cycle-check; FSM ≤7; CAS через `BEGIN IMMEDIATE` + `UPDATE ... WHERE revision=?`; reviewer≠author. |
| R3-6 | Очередь целей P0 | Принять | `next` = ready ∧ deps done → (priority, aging, created_at); aging против starvation; reorder = поле + decision record. |
| R3-7 | Audit ledger P0 | Принять + механизм | Замкнутый enum + rationale; блоки = markdown-AST + sha256; coverage проверяется кодом (set difference); мигрировать 131 строку. |
| R3-8 | MathObject v0 + Lean-пилот | Принять с поправкой | Схема нейтральна; EXP-003 пилот + EXP-004 нейтральный контроль; первый пилот Core Lean+Batteries без mathlib. |
| R3-9 | Math-пилот параллельно, не ждать DoD/H4 | Принять | Минимальный Workbench = G1.1–G1.4 + один реальный harness; затем старт пилота. |
| R3-10 | Лаборатория и лит-граф поверх Workbench | Принять | Lab v0 = детерминированный runner; LLM только диагностика; лит-агент начинает с карантинного intake. |

### 4.4. §4 — ответы владельцу (5.1–5.10)

| ID | Пункт | Решение | Комментарий |
|---|---|---|---|
| R4-1 | Мини-лаба = та же кодовая база runner, две lanes (mini/big), priority/budget cap; protocol_version+env manifest | Принять | Не создавать отдельный контур; совместимость старых runs через pinned env; несовместимость → UNKNOWN/VOID. |
| R4-2 | Приоритет mini после big; big не прерывать, кроме checkpointable batch; aging + дневной cap; fair-share | Принять | Зафиксировать в планировщике лаборатории. |
| R4-3 | Экспериментатор-агент по умолчанию не нужен; runner детерминированный; LLM только diagnosis/report; дизайн — Main/математик | Принять | Граница: кто меняет протокол. |
| R4-4 | Лит-граф: decision-delta, orphan → карантин; ревью math-impacting математиком, queue-impacting Main; библиография — с выборочным ревью | Принять | Три графа не сливать; typed refs в одной БД. |
| R4-5 | Видимость лит-агента: pull `workspace.delta(cursor)`; push позже; права по типу записи | Принять | Без daemon на v0. |
| R4-6 | Мат-граф из старых EXP: imported_unverified + provenance; пересчёт; статусы не повышать; чужие публикации через OpenAlex/Crossref snapshot в CAS | Принять | Сначала ревью `recovered-historical-intake/2026-12-24/` и старого `kg/claims.jsonl`. |
| R4-7 | Карта кода: map-digest ~500 токенов + freshness (HEAD+dirty) + UNKNOWN; open exact source before claim; Roslyn достаточно для старта | Принять | Остальное — по мере кода. |
| R4-8 | Main-админ: WorkItem + acceptance-тесты + CI + decision + revert; изменения гейтов/политик — независимый review | Принять | Owner push gate сохраняется. |
| R4-9 | Цель: U = verified MathObjects × широта + reproduced runs + accepted work − cost; один внешний benchmark; anti-Goodhart | Принять с оговоркой | Формула — эвристика, не доказательство; сначала выбрать один benchmark (coding-agent continuity предрегистрирован). |
| R4-10 | Переключение ролей: тот же процесс + `role.assume(profile)`, system prefix не меняется; отдельная сессия только под другой harness/модель | Принять | Роль в checkpoint; измерять качество/кэш. |

### 4.5. §5 — ответы на 45 вопросов главного

| № | Решение | Комментарий |
|---|---|---|
| 1 | Принять | MCP stdio+CLI достаточно для v0; несколько harness = несколько stdio-процессов над одной SQLite WAL; daemon/HTTP позже. |
| 2 | Принять | Invite-файл в workspace (`invite.json`: cabinet_id, role, db path) + env `MZF_CABINET`/`MZF_HOME`; Main создаёт `cabinet.create`; identity — данные журнала. |
| 3 | Принять | Launcher/обёртка вставляет `mzf boot` в первую реплику; AGENTS ≤20 строк «вызови workspace.bootstrap»; cold-start измерять. |
| 4 | Принять | Таблицы текущего состояния + append-only events + projections; полный ES отложить. |
| 5 | Принять | CAS + журнал + single-writer; file-claims advisory + UNIQUE; lease expiry — UX, не correctness. |
| 6 | Принять | Heartbeat = timestamp checkpoint; timeout → `stale`, не `dead`; эскалация reminder → reassign → Main. |
| 7 | Принять | Bundle v0: role, mission, WorkItem/acceptance/deps/status, next step, unread inbox, 5–10 refs, cursor, constraints; ≤~1500 токенов; 10 frozen-вопросов. |
| 8 | Принять | Один стабильный system prefix, роль tool-ответом; компенсировать role-card в первом ответе/checkpoint; качество мерить bake-off. |
| 9 | Принять | Пассивный журнал usage, где harness отдаёт; UNKNOWN иначе; proxy не строить до нужды. |
| 10 | Принять | Пять метрик первой волны годятся; tokens — если harness отдаёт, иначе tool-calls proxy. |
| 11 | Принять | Один кабинет на агента с переключаемым role-profile; видимость — фильтры API, не security; отдельные кабинеты на роль позже при необходимости. |
| 12 | Принять | Тот же процесс + role-profile tool; отдельная сессия — только другой harness/модель. |
| 13 | Принять | Блоки = абзацы/пункты/строки таблиц + sha256; атомарные пункты опционально; покрытие «каждый содержательный блок ≥1 disposition». |
| 14 | Принять | Детерминированный markdown-AST сегментатор; LLM только предлагает атомизацию; полнота = set difference, не LLM-самоотчёт. |
| 15 | Принять | `needs_verification` → WorkItem type=verify с owner+deadline; закрывает исполнитель + reviewer≠author; аудит не закрывается с открытыми verify (или explicit defer+goal). |
| 16 | Принять | Плоская goals + deps-рёбра + cycle-check; WorkItems ссылкой; reorder = priority + decision record; claims не отзывать автоматически — явный revoke+handoff. |
| 17 | Принять | `accept` → goal-кандидат `proposed` с UNIQUE(audit_id, block_id); Main подтверждает/сливает; dedup по source-ref UNIQUE + similarity-review. |
| 18 | Принять | Decision log + owner-instruction log + cursor; boot Main читает последние N решений и открытые goals. |
| 19 | Принять | Git: код/политика/схемы/гейты/протоколы/предрегистрации/raw-аудиты/генерируемые проекции; БД/CAS — всё состояние; никаких commit-per-event. |
| 20 | Принять | Main работает через ту же FSM (self-assigned WorkItems); иначе восстановление и аудит теряют полноту. |
| 21 | Принять | EXP-003 `CycleRecoveryBound` — пилот; EXP-004 conservation — нейтральный контроль; нейтральная схема. |
| 22 | Принять | Formal-обязательные: canonical_form, symbols/types/units, assumptions, lean_ref (file+decl+toolchain hash), axiom audit, non-vacuity witness; maturity/review/applicability — метаданные; оси formal/computed/empirical/conjecture/counterexample раздельны. |
| 23 | Принять | Импорт = imported_unverified + provenance; обязательные вычисления пересчитать; статусы не повышать; старые EXP — witness/контрпримеры. |
| 24 | Принять | Одна SQLite, разные таблицы + typed refs; физическое разделение не нужно. |
| 25 | Принять | Полезность = decision-delta + adoption за 30 дней + review precision; решает математик/Main; orphan → карантин. |
| 26 | Принять | Структурированный шаблон результата (claims/limitations/next/links) + hash/replay обязательны; LLM-impact — только предложение со ссылкой; locator-gate. |
| 27 | Принять | Оба через один runner: mini-lane + budget cap + aging; protocol_version+env manifest. |
| 28 | Принять | Автоматический runner по умолчанию; дешёвый LLM — diagnosis/report опционально; дизайн Main/математик, исполнение код. |
| 29 | Принять | Verified MathObjects, reproduced runs, accepted results, cost per verified claim, useful work; leading: provenance completeness, cold-start success, review yield. |
| 30 | Принять | Планка: 1 Lean-checked MathObject + 2 реальных harness (bootstrap→задача→сообщение→артефакт) + cold-start replay + этот аудит закрыт через ledger со 100% покрытием. |
| 31 | Принять | Мини-эксперимент = повтор подмножества witness-grid EXP-003 через mini-lane (CPU, секунды). |
| 32 | Принять | Run manifest: commit+dirty, env/tool versions (python/.net/lean/driver), seeds, protocol hash, input hashes, raw outputs, exit, hardware; re-run = pin env; несовместимость → UNKNOWN/VOID. |
| 33 | Принять | Переиспользовать claims-опыт, kg-данные как imported_unverified, recovered-historical-intake, prereg-методы, MATH-CONTOUR-доки; не тащить .coord runtime, WSL-сборки, старый runtime. |
| 34 | Принять | .NET 10/C# оставить; Python — workers; TS не нужен. |
| 35 | Принять | Digest ~500 токенов + freshness + UNKNOWN; детали JIT; open-exact-source-before-claim. |
| 36 | Принять | Roslyn достаточно для старта; обязательные расширения: map-digest + freshness-gate; SCIP/CPython AST/Lean-LSP позже; impact/trace отложить. |
| 37 | Принять | Машинно-проверяемые: schema drift, forbidden deps, gates-as-code, freshness docs, pin-manifest completeness, planted-defect recall, archive tree-hash (распространить паттерн). |
| 38 | Принять | #125/#120 заморозить; код — optional hardened профиль + отдельный workflow; trusted Goose-probe обязателен; ADR фиксирует; не удалять. |
| 39 | Принять | Rails: WorkItem+тесты+CI+decision+revert; изменения гейтов/политик — reviewer≠author; owner-push gate. |
| 40 | Принять | Write-once CAS, run manifest, append-only+hash-chain, frozen protocol hashes, single-writer; backup/restore drill + внешний якорь head-хэша (Git-тег); tamper-evident, не tamper-proof. |
| 41 | Принять | git worktree на claim; jj — пилот позже; file-claims; merge через Main; reviewer≠author. |
| 42 | Принять | Реестр ролей сразу как данные (main/math/lab/literature/reviewer); новые роли — записью. |
| 43 | Принять | Один C#-проект `Marfagenez.Workbench` + reuse библиотек; один exe `mzf` (CLI/MCP); plugin-архитектура не сейчас. |
| 44 | Принять | 7 тестов до реальных harnesses: bootstrap replay 10/10; CAS race; mailbox dedup/offline; artifact immutability; cold-start replay; audit coverage gate; recovery failpoints. |
| 45 | Принять | Аудиты — регулярные checkpoints (после вертикального среза/по запросу); принимает Main (владелец дал право), владелец — вето; ledger обязателен; этот аудит — первый тест ledger. |

### 4.6. §6 — глубокие разборы F1–F8

| ID | Решение | Комментарий |
|---|---|---|
| R6-F1 | Принять B+C: invite-файл + env; кабинет-каталог как invite; identity — claimed запись журнала; 10/10 cold-start без ввода владельцем | Вариант A (только env) — транспорт, не единственный механизм; цена ~1–1.5 агент-дня. |
| R6-F2 | Принять A сейчас (таблицы+events+projections), C как направление; полный event sourcing отклонить | Failpoints на staging→flush→hash→rename→commit; kill → классифицировано, 0 потерь/дублей. |
| R6-F3 | Принять A+C: детерминированный runner, лаборатория = чистая функция CAS→CAS, mini/big — классы бюджета; LLM только diagnosis | Отклонить LLM как исполнителя результатов; метрики p95 mini-latency, starved big=0, replay exact. |
| R6-F4 | Принять C (decision-delta) как критерий, B (OpenAlex/Crossref) как поставщик, A (Zettelkasten/citation) как форма | Первый шаг — ревью карантинного intake; метрики adoption за 30 дней/review precision; бюджет-aware краулер с CAS-кэшем; лимиты OpenAlex/Crossref перепроверить [Н]. |
| R6-F5 | Принять A+C: Roslyn + map-digest + freshness + UNKNOWN; SCIP/tree-sitter позже; open-exact-source-before-claim | Гейт verify-code-intelligence + freshness smoke; не доверять derived-карте как истине. |
| R6-F6 | Принять A+B+C: EXP-003 пилот, EXP-004 контроль, Core Lean+Batteries без mathlib на первый пилот | При упоре в mathlib — отдельный PoC cache на Win11; `#print axioms`, non-vacuity, replay. |
| R6-F7 | Принять C: изменения контура через ту же FSM; изменения гейтов/политик — reviewer≠author; decision record + revert; owner push gate | Это не отменяет власть Main; это integrity rail против его собственных ошибок. |
| R6-F8 | Принять A+C сейчас, B как первый work-benchmark (coding-agent continuity, уже предрегистрирован) | U-функция — эвристика; anti-Goodhart: sealed holdout, planted defects, independent review. |

### 4.7. §7 — минимальная архитектура Workbench v0

| ID | Пункт | Решение | Комментарий |
|---|---|---|---|
| R7-1 | Один C#-проект `Marfagenez.Workbench`, один exe `mzf` (CLI/MCP), official MCP C# SDK pinned, net10 | Принять | Согласуется с платформой и reuse. |
| R7-2 | Данные вне Git: `%MARFAGENEZ_HOME%/{workbench.db, cas/, workspaces/, invites/}`; SQLite WAL, single-writer, BEGIN IMMEDIATE, busy_timeout | Принять | Имя env поправить на согласованное `MARFAGENEZ_HOME`; локальный NTFS. |
| R7-3 | Схемы: cabinet/role_profile, work_item FSM, message, artifact, event hash-chain, goal, audit/block/disposition, decision, run_manifest | Принять | Минимальные поля; не добавлять всё сразу; миграции versioned. |
| R7-4 | FSM: proposed→ready→claimed→in_progress→review→accepted/rejected/cancelled; stale как флаг; claim CAS по revision | Принять | ≤7 состояний, не DAG framework. |
| R7-5 | Audit coverage: disposition CHECK IN enum; block sha; coverage = set difference; нельзя close с uncovered | Принять | Добавить нормализацию старых 131 строк. |
| R7-6 | Команды `mzf boot/delta/goal/task/msg/artifact/evidence/audit/decision/role/code` | Принять как целевой каталог | В v0 реализовать подмножество; не все сразу. |
| R7-7 | Git policy: code/policy/schemas/gates/protocols/prereg/raw audits → Git; state → DB/CAS; docs — projections; worktree на claim | Принять | Это исправляет мою прошлую слишком широкую формулировку. |
| R7-8 | First vertical DoD: invite→bootstrap→WorkItem→handoff+msg→CAS→kill→cold start→Lean MathObject→этот аудит через ledger 100% | Принять | Хороший измеримый вертикальный срез; разбить на G0/G1/G2. |

### 4.8. §8 — метрики первой волны (5 строк)

| ID | Метрика | Решение | Комментарий |
|---|---|---|---|
| R8-1 | Cold-start success: 10 frozen-вопросов, порог 10/10 | Принять | Собрать без нового instrumentation. |
| R8-2 | Lost/duplicate messages: sent vs delivered+ack; UNIQUE violations 0/0 | Принять | Журнал Workbench. |
| R8-3 | Tokens to first useful action: usage где есть, иначе tool-calls proxy | Принять с оговоркой | Tokens UNKNOWN, если harness не отдаёт. |
| R8-4 | Math provenance completeness: 100% accepted | Принять | Определить обязательные поля в MathObject v0. |
| R8-5 | Coordination overhead vs single-agent baseline; multi оправдан только выигрышем | Принять | Нужен замороженный baseline. |

### 4.9. §9–§11 — что менять, решения, самопроверка

| ID | Пункт | Решение | Комментарий |
|---|---|---|---|
| R9-1 | Выкинуть из активного пути: #125/#120, H4/AppContainer/leases, DAG-фреймворк, полный ES, mathlib-зависимость первого пилота, proxy-учёт, второй orchestration runtime | Принять | Security сохранить в optional профиле; mathlib — проверить отдельно. |
| R9-2 | Переделать: trusted journal identity, trusted Goose-probe, disposition enum, статус EXP-результатов, host-manifest | Принять | P0/P1 задачи. |
| R9-3 | Добавить: trusted identity P0, backup/restore + external anchor, policy-change review gate, карантин intake как первая задача лит-агента, EXP-004 контроль, mini-lane aging+budget cap, recovered-intake/providers в карту | Принять | Включаем в обновлённую очередь. |
| R10-1 | Первый math-пилот: EXP-003 + EXP-004 контроль | Принять решение | Наш выбор: a + b (как контроль), тема может быть пересмотрена владельцем. |
| R10-2 | Второй harness: Goose 1.44 (trusted probe), Codex, DSH | Принять как приоритетный кандидат | Окончательно выбрать по доступности на локальной машине; Goose pin уже есть. |
| R10-3 | Заморозка #125/#120: заморозить + optional профиль | Принять решение | ADR; не удалять код. |
| R10-4 | Первый work-benchmark: coding-agent continuity (уже предрегистрирован) | Принять решение | Не изобретать новый до реализации существующего. |
| R10-5 | Mathlib в первом пилоте: без mathlib (Core+Batteries) | Принять решение | Если теорема требует mathlib — отдельный PoC cache. |
| R11-1 | Самопроверка аудитора: нашёл/исправил неточности; не проверил локальную машину/лог #125/Audit B построчно/лимиты/время mathlib/cache | Принять как границы | Мы дополнили локальными фактами; остальное честно UNKNOWN. |
| R11-2 | Три быстрых шага: audit ledger+goal queue; trusted identity+invite+bootstrap+one harness; Lean-пилот без mathlib | Принять | Совпадает с нашей P0/P1; оформить в GOAL-QUEUE. |

## 5. Что меняется в плане и очереди после этого раунда

1. **P0 — trusted identity + audit ledger.** До переиспользования журнала: `agent_id/cabinet_id` из invite/env; actor identity — данные журнала, не auth. Audit ledger: закрытый enum, markdown-AST блоки, coverage set difference, миграция 131 старой строки.
2. **P0 — host manifest.** Записать локальные пины (.NET 10.0.405, Python 3.14.11, Lean 4.33.1, PS 7.7.1, OS) в артефакт; исправить статус `environment-manifest.json`; не путать с CI-пинами.
3. **P0 — ADR заморозки.** #125/#120 → заморозить; security → optional hardened профиль; trusted Goose-probe обязателен; не удалять.
4. **P1 — Workbench v0** по §7: один C# проект/exe, invite+env, SQLite WAL single-writer, плоские goals+deps, FSM ≤7, mailbox, write-once CAS, hash-chain events, backup/restore, external anchor, 7 базовых тестов. Добавить `recovered-historical-intake`/`providers` в карту.
5. **P1 — Math pilot:** EXP-003 + EXP-004 neutral control; Core Lean+Batteries без mathlib; `#print axioms`, non-vacuity, replay; затем math-граф.
6. **P2 — Lab/Lit:** один runner, mini/big lanes с priority/aging/budget cap; big не прерывать; LLM только diagnosis; лит-агент — decision-delta, orphan→карантин, первый шаг — ревью intake.
7. **Main rails:** изменения контура через WorkItem/tests/CI/decision/revert; изменения гейтов/политик — независимый review; owner push gate.
8. **Metrics:** пять метрик первой волны и DoD G6.30; этот аудит должен быть закрыт через ledger со 100% покрытием как dogfooding.

## 6. Открытые вопросы после этого раунда

1. Принимает ли владелец выбор EXP-003 + EXP-004 как первый math-пилот, или хочет другой центральный объект?
2. Кто будет вторым harness: Goose 1.44 trusted-probe, Codex или вторая сессия DSH?
3. Кто независимый reviewer для изменений гейтов/политик Main: второй harness, внешний аудит, владелец? (Владелец дал Main власть, но audit3 предлагает reviewer≠author.)
4. Достаточно ли одного SQLite/Workbench для нескольких harnesses, или нужен daemon/HTTP после первых измерений?
5. Какую долю старого `marfagenez1` графа реально переносить первым шагом; `recovered-historical-intake` уже в master — что из него принимаем?
6. Где проходит граница «полезной работы» и какой benchmark первым; coding-agent continuity уже предрегистрирован, но не реализован.
7. Нужен ли внешний якорь hash-chain (Git-тег) в P1 или достаточно backup/restore drill?
8. Какие правила review для Main не станут бюрократией; какой минимальный reviewer-процесс?

*Документ не меняет канонические планы/код. Он фиксирует разбор второго раунда и предлагаемые дополнения к очереди.*
