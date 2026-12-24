# Бриф для следующего внешнего аудита: агентная научная среда Marfagenez

**ID:** EXT-AUDIT-BRIEF-AGENT-WORKBENCH-002
**Дата:** 2026-12-24
**Автор брифа:** главный агент (DSH) по вводным владельца, с учётом двух предыдущих внешних аудитов и состояния репозитория.
**Статус:** входной документ для следующих двух внешних аудиторов. Не аудит, не канонический план, не заявление о реализованном.
**Код-снимок:** `master` = [`5d8b306e4a270069129009051b80b32e2fd48327`](https://github.com/mak777uh/marfagenez/commit/5d8b306e4a270069129009051b80b32e2fd48327). Материалы этого разбора лежат в ветке `plan/agent-first-20261224`, коммит [`6131bbf6c767b5ec263a13102fa0a683abbe685b`](https://github.com/mak777uh/marfagenez/commit/6131bbf6c767b5ec263a13102fa0a683abbe685b).
**Репозиторий:** <https://github.com/mak777uh/marfagenez>

> Аудиторам предлагается проверить не только «как устроен код», но и **соответствует ли новая рамка задачам владельца**: доверенная локальная среда для нескольких native harnesses, общая научная память, роли, математика в центре, автоматическое ведение очереди целей и полноценный разбор внешних аудитов.

---

## 0. Как читать этот бриф

1. Сначала прочитать этот файл целиком.
2. Затем открыть ссылки на текущий код и документы. Основные — в §4.
3. Сопоставить три слоя: **что владелец хочет** (§1–2), **что уже есть** (§3–4), **что предлагает главный** (§5).
4. Проверить факты по репозиторию; отделить проверенное от предположений и планов.
5. Ответить на вопросы §6–7 и предложить, что изменить в системе/плане.

Владелец не работает в самой среде: он общается только с главным агентом. Остальные harnesses — самостоятельные native-агенты (DSH, Devin, Goose, Codex и др.), которые должны подключаться к общему рабочему пространству и координироваться через него.

---

## 1. Как владелец видит систему (актуальные вводные от 2026-12-24)

### 1.1. Не «менеджер агентов», а рабочая среда

- У каждого агента свой harness и свой терминал. Marfagenez не заменяет внутренний agent loop, model, tools, plugins, compaction и память harness.
- Главный агент работает в своём harness (сейчас — DSH) и имеет рабочее место/терминал, через который видит **весь научный контур как код** и может ориентироваться в нём «одним запросом».
- Через тот же интерфейс главный координирует других агентов и роли: математика, литературного агента, лабораторию/экспериментатора, при необходимости — других.
- Терминал/кабинет — это не человеческий GUI. Это **машинно-удобная рабочая поверхность** для агентов: текущее состояние, роль, задачи, сообщения, ссылки на код/математику/источники, право/возможность менять контур.
- Владелец хочет, чтобы среда **сама кодом вела всех к цели**, а не полагалась на то, что агент прочитает и запомнит длинные инструкции. Агенты забывают контекст, меняются, ошибаются; среда должна это компенсировать.

### 1.2. Главный агент

- Ведёт всю очередь целей и распределяет работу; имеет полное право менять приоритеты, дробить/объединять/добавлять/отменять пункты **без согласования с владельцем** и несёт за это ответственность.
- Может встать на любую роль, если подходящего исполнителя нет; при наличии денег/ресурсов может назначать много subagents (произвольное число, не жёстко «четыре»).
- Помимо научного руководства, главный — **администратор контура**: может менять сам научный контур в коде. Обычные работники — нет.
- Главный работает в своём harness; под «подключиться к терминалу любой роли» понимается доступ к общей рабочей поверхности/роли, а не обязательно запуск отдельного процесса на каждую роль.

### 1.3. Цели

- Глобальная линия: исследование/эволюция цифровых живых существ и поиск полезной работы, которую они могут выполнять (в том числе до/в процессе эволюции). Точное операциональное определение цели — открытый вопрос.
- Математика — центральная часть («тело слона», переносимое на разные среды/миры). Литература и эксперименты **обслуживают математический контур**, а не являются независимой бесконечной библиотекой.
- После достройки минимального контура главный (в роли математика) собирает из накопленных экспериментов **новый математический граф с нуля**: формулы, определения, связи, предпосылки, применимость. Затем изучает старый научный граф (`marfagenez1`), чтобы извлекать недостающие части слона: публикации, датасеты, чужие результаты.
- Старые эксперименты и графы — источник опыта и данных, а не готовые истины; статусы не повышаются при переносе.

### 1.4. Роли и их взаимодействие (рабочая реконструкция)

**Математик**
- Работает с MathObject/математическим графом: определения, величины, единицы, предположения, теоремы, доказательства, модели, контрпримеры, границы применимости.
- Может ставить **быстрые мини-эксперименты**, проверяющие отдельный инсайт. Закрытый вопрос: собственная мини-лаборатория, заявки в основную лабораторию, или оба варианта.
- Если использует основную лабораторию, его короткие задачи должны иметь приоритет: после завершения текущего большого эксперимента лаборатория в первую очередь берёт малые задачи математика.
- Если лаборатория свободна/роли нет, математик может сам встать в лабораторную роль, но только для своих быстрых мини-экспериментов.
- Важно, чтобы математик не отставал от эволюции лаборатории: протоколы выбора железа (GPU/CPU), собственные движки, новые версии среды должны быть ему доступны или совместимы с его мини-опытами.

**Литературный агент / научный граф**
- Развивает литературный/научный граф знаний в духе Zettelkasten, citation graph или системы Луманна — конкретный стандарт не зафиксирован.
- Должен видеть математический граф, очередь/работу лаборатории, планы и открытые вопросы; желательно получать обновления автоматически при изменениях.
- Ищет в сети и в старом графе научные публикации, датасеты, чужие результаты, которые могут помочь/уточнить математические выводы.
- **Не генерирует связи ради объёма**. Критерий — полезность/impact для математики, лаборатории, главного. Что считать полезностью — открытый вопрос.
- Если находит полезное для математика — сообщает математику; если для лаборатории/экспериментов — сообщает главному, который решает, менять ли дизайн/очередь. Может ли агент сам менять граф сразу — вопрос модели прав/ревью.

**Лаборатория / экспериментатор**
- Проводит эксперименты; **не придумывает их дизайн**. Дизайн больших экспериментов — прерогатива главного (после изучения результатов, матграфа, старого графа), малые — математика.
- Может быть не агентом, а автоматической системой запуска: получить задание, выполнить, вернуть результаты заказчику. Нужно решить, где достаточно детерминированного кода, а где полезен дешёвый LLM-агент (обработка ошибок, отчёт).
- После получения результата лаборатория определяет, какой impact это даёт математике (передать знание со ссылками на артефакты/результаты) и литературному графу (что и как туда добавить).
- Эволюция лаборатории: протоколы, выбор железа и движки могут улучшаться; результаты старых/быстрых экспериментов должны оставаться воспроизводимыми и совместимыми с новым контуром.

### 1.5. Координация кодом, роли и очередь

- **Очередь целей главного одна** — научные, инфраструктурные, аудиторские, исправительные, экспериментальные пункты вместе.
- Главный имеет право менять порядок, объединять/дробить, назначать исполнителям; работник видит только доступную ему часть. Если исполнителей нет — главный выполняет сам, встав в роль.
- Правила/политика должны быть в коде и схемах; состояние — в БД/CAS. Не превращать каждое изменение состояния в commit. Длинные Markdown-инструкции — не источник истины; это проекции/архив.
- Внешние аудиты — постоянная функция. После каждого аудита: полный разбор без выброшенных пунктов, обоснованное принятие/отклонение, план изменений и обновление очереди (срочные исправления обычно наверх).
- В среде должны быть **язык/структура для аудитов и целей**: сейчас такой готовой подсистемы в проекте нет.

---

## 2. Что уже сделано и что известно о состоянии (на 2026-12-24)

### 2.1. Артефакты этого разбора (ветка `plan/agent-first-20261224`, коммит `6131bbf6c`)

- Дословно сохранён **Audit A** (`EXT-AUDIT-AGENT-FIRST-001`, внешний Claude): [2026-12-24-agent-first-marfagenez-environment-audit.md](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-agent-first-marfagenez-environment-audit.md) — 559 строк.
- Дословно сохранён **Audit B** (`EXT-AUDIT-AGENT-WORKBENCH-001`): [2026-12-24-agent-first-operating-environment-audit.md](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-agent-first-operating-environment-audit.md) — 1 170 строк; взят из [PR #126](https://github.com/mak777uh/marfagenez/pull/126).
- **Полный разбор обоих аудитов** (131 строка disposition: 66 по A, 65 по B; вердикт и обоснование по каждому пункту): [2026-12-24-audit-disposition-and-next-plan.md](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-audit-disposition-and-next-plan.md).
- **Черновик очереди целей главного:** [GOAL-QUEUE.md](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/GOAL-QUEUE.md).
- Этот бриф — отдельный вход для следующих аудиторов; он не заменяет разбор и не меняет канонические документы.

### 2.2. Текущий master-код (снимок `5d8b306e`)

Важно: **никаких изменений кода в рамках этого брифа нет**; ниже — фактическое состояние master.

- Windows 11 x64, PowerShell 7, .NET 10, CPython 3.14, Lean 4/mathlib, SQLite, CAS — выбранная платформа. Локально у владельца теперь установлены .NET SDK 10.0.405, Python 3.14.11; Lean 4.33.1 и PowerShell 7.7.1 уже были. `run.ps1 doctor` проходит. Это локальное наблюдение, а не замена CI.
- **Native harness principle** закреплён в [ADR-0002](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0002-native-agent-harnesses.md): агенты остаются в своих harnesses, Marfagenez — внешний control plane.
- Есть **ACP-адаптер и супервизор** процессов/сессий, Windows Job Objects/AppContainer, проверка PID/package SID/identity, ACP MCP-регистрация: см. [src/Marfagenez.Harness.Acp](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Acp), [src/Marfagenez.Harness.Host](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Host), контракты [HARNESS-SUPERVISOR-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/HARNESS-SUPERVISOR-CONTRACT.md), [ACP-ADAPTER-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/ACP-ADAPTER-CONTRACT.md).
- Есть **Broker / task journal / idempotency / evidence / artifact quarantine** как trusted-kernel библиотека: [src/Marfagenez.Harness.Broker](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Broker), [TASK-JOURNAL-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-JOURNAL-CONTRACT.md), [TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md), [spec/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/spec). Часть публичных транзакционных API/полного recovery — на уровне примитивов/тестов, не «готовая среда».
- **MCP Gateway** (per-agent) реализован в значительной степени: [BrokerBackedHarnessGroup.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerBackedHarnessGroup.cs), [BrokerNamedPipeEndpoint.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerNamedPipeEndpoint.cs), [BrokerMcpJsonRpcServer.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerMcpJsonRpcServer.cs), [BrokerGatewayRpcDispatcher.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerGatewayRpcDispatcher.cs), [BrokerMcpGatewayStager.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerMcpGatewayStager.cs), [Marfagenez.Harness.McpGateway/Program.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.McpGateway/Program.cs), [BrokerGatewayPipeClient.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.McpGateway/BrokerGatewayPipeClient.cs), [BROKER-MCP-GATEWAY-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/BROKER-MCP-GATEWAY-CONTRACT.md). **Это не обязательно то, на чём мы хотим строить научный контур** — новый владелец говорит, что security-изоляция/H4 для доверенных harnesses не нужна; считаем её optional hardened-архивом.
- **Code Intelligence** — собственный Roslyn C# индекс, CLI и read-only MCP: [src/Marfagenez.CodeIntelligence](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.CodeIntelligence), [CODE-INTELLIGENCE-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/CODE-INTELLIGENCE-CONTRACT.md), [OWNED-CODE-INTELLIGENCE.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/OWNED-CODE-INTELLIGENCE.md), [CodeIndexMcpServer.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.CodeIntelligence/CodeIndexMcpServer.cs). Покрытие в основном C#/Roslyn; freshness/UNKNOWN/cross-project ограничения честно отмечены в контрактах. Единого `mzf`-рабочего места и полноценной «карты всего кода в один запрос» как готового продукта **нет**.
- **Научное ядро / математика**: в master есть `src/Marfagenez.Science.Core` с детерминированными моделями `RegenerativeCycleModel`, `CycleRecoveryBound`, `MaterialBalanceModel` и тесты; [science/README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/science/README.md); протоколы и результаты `science/experiments/EXP-001…004`. Это ранние прототипы/модели, не завершённый математический workbench и не новый MathObject-граф. Папки `math/` и Lean-проекта в активном master пока нет; Lean — цель.
- **Старый архив** `marfagenez1/` — read-only исторический снимок. Смотреть: [README](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/README.md), [GOAL.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/GOAL.md), [архитектура v2](https://github.com/mak777uh/marfagenez/tree/5d8b306e/marfagenez1/architecture-v2), [V3-TRANSITION-PLAN.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/architecture-v2/V3-TRANSITION-PLAN.md), [.coord/README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/.coord/README.md), [docs/MATH-CONTOUR-001.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/MATH-CONTOUR-001.md), [docs/MATH-CONTOUR-ROLE-001.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/MATH-CONTOUR-ROLE-001.md), [docs/ATLAS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/ATLAS.md), [kg/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/marfagenez1/kg). Нельзя исполнять/менять архив; только читать и переносить с provenance.
- **Активные PR/ветки вокруг интеграции**: [PR #125](https://github.com/mak777uh/marfagenez/pull/125) (`ext/mcp-gateway-runtime-rebased2`) — последний CI на 2026-12-24 красный: `WaitNamedPipeWin32:2` на `LOCAL\MfzBroker_…` в `TestBrokerBackedHarnessGroupAsync`; локально воспроизведено. [PR #120](https://github.com/mak777uh/marfagenez/pull/120) — более старый, конфликтует и заменён #125. [PR #126](https://github.com/mak777uh/marfagenez/pull/126) — только добавляет Audit B, CI зелёный. **В новой рамке главный предлагает не доводить #125/#120, а заморозить security-ветку.**
- Проверки: [run.ps1](https://github.com/mak777uh/marfagenez/blob/5d8b306e/run.ps1), [scripts/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/scripts), [.github/workflows/windows-ci.yml](https://github.com/mak777uh/marfagenez/blob/5d8b306e/.github/workflows/windows-ci.yml), [BASELINE.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/BASELINE.md), [environment-manifest.json](https://github.com/mak777uh/marfagenez/blob/5d8b306e/environment-manifest.json). CI — hosted Windows Server, не локальная Windows 11.
- Root docs: [README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/README.md), [AGENTS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/AGENTS.md), [KERNEL.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/KERNEL.md), [DECISIONS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/DECISIONS.md), [ARCHITECTURE-PLAN.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ARCHITECTURE-PLAN.md), [RISK-REGISTER.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/RISK-REGISTER.md), [ADR/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/ADR), [harness/registry.json](https://github.com/mak777uh/marfagenez/blob/5d8b306e/harness/registry.json), [tests/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/tests).

### 2.3. Чего ещё нет (важно для аудита)

- **Нет工作实际но работающего Agent Workbench**: нет `mzf` CLI/MCP-сервера, кабин, bootstrap, единого API задач/сообщений/артефактов/checkpoint. `run.ps1` — operator CLI, не role-scoped рабочее место.
- **Нет полноценного подключения реального harness к рабочему месту**: Goose проверен ограниченно (ACP initialize; по последним известным данным — не полный реальный model-driven tool call); MCP gateway не production-wired для всех ролей; PR #125 красный. Mock-тесты — протокол, не conformance.
- **Нет MathObject/MathGraph и Lean-вертикали** в активном контуре; T1–T7 не импортированы; старые EXP — пилотные данные, не новый граф.
- **Нет системы приёма внешних аудитов** как ПО: этот разбор и предыдущий — ручные Markdown-документы. Нет ledger блоков/пунктов, проверки полного покрытия, обязательного решения по каждому пункту.
- **Нет единой очереди целей главного** как структуры: `GOAL-QUEUE.md` — лишь черновик-предложение; нет priority/deps/ownership/истории/автоматического выбора следующего действия, привязки к аудитам/решениям.
- **Нет Context Compiler/ContextBundle**: нет детерминированного manifest/digest, stale cursor, cold-start benchmark, телеметрии prompt cache.
- **Нет интегрированной универсальной карты кода в один запрос**; есть ограниченный Roslyn-индекс и read-only MCP. Полный межъязыковой граф/impact/trace не реализован.
- **Нет проверенной автоматической лаборатории/очереди мини-экспериментов математика**, нет связки литературного графа с математикой/лабораторией.

---

## 3. Предлагаемое направление (синтез главного после двух аудитов и слов владельца)

Полный разбор и disposition по 131 пункту — в [audits/2026-12-24-audit-disposition-and-next-plan.md](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-audit-disposition-and-next-plan.md). Кратко:

1. **Не переписывать всё с нуля.** Сохранить native harnesses, .NET 10 как хост-платформу, SQLite, CAS, разделение code/science/math графов, честные статусы. Переиспользовать полезные части broker/journal/artifact store/code intelligence, но **не тащить security-обвязку** (AppContainer/Job/ACL/named-pipe auth/leases/fencing/H4 как гейт) в доверенный научный контур.
2. **Целостность вместо security.** Write-once artifacts by SHA-256, run manifests (commit/dirty config, env/tool versions, seeds, inputs, raw outputs, exit), frozen protocols, immutable records, append-only events, provenance. Научные результаты не перезаписываются; исправление — новая версия со ссылкой.
3. **Один тонкий Workbench**: `mzf` CLI + MCP stdio server + SQLite + CAS. Кабинет = устойчивая запись (agent/cabinet ID, role profile, workspace, current work, inbox, cursor); harness/agent process = сменный исполнитель. Никакого собственного agent loop/GUI.
4. **Bootstrap в одно действие**: `workspace.bootstrap`/`mzf` возвращает компактный task-scoped brief (роль, mission, текущая задача, состояние, следующий шаг, коллеги, inbox, ссылки на артефакты/код/математику, cursor); детали — по ссылкам/JIT. Стабильный системный префикс, volatile-состояние — в tool-ответах; не хранить истину в prompt cache.
5. **Durable mailbox + WorkItem DAG**: типизированные сообщения (question, review_request, handoff, blocked, decision_proposal…), offline-получатель, ack/delivery/dedup; WorkItem с objective/acceptance/deps/status/owner; простая FSM + SQLite compare-and-set; handoff атомарный; reviewer не автор; worktree/отдельный каталог на claim. Роль — профиль/область видимости, не security authority.
6. **Очередь целей главного** (P0): единая структура целей/задач (science/infra/audit/math/experiment/bug) с priority, deps, status, owner, source, rationale, историей. Главный меняет порядок без согласования; работники видят только назначенное. После аудита Main обновляет очередь, срочные исправления — наверх. Пока нет — это первый объект реализации.
7. **Audit ledger** (P0): raw audit + blocks/claims + `disposition` (accept/modify/reject/defer/verify) с обоснованием и ссылкой на цель/изменение; нельзя закрыть аудит с непокрытыми блоками; связь с решениями и историей. Пока нет — текущий разбор ручной.
8. **Математика в центре**: `MathObject` v0 (kind, canonical_form, symbols/units/domain, assumptions, derivation_refs, lean_ref, computation_refs, evidence_refs, applicability, mapping_hypotheses, counterexamples, maturity, review), раздельные code/evidence/math графы. Первый math-пилот — MathObject + Lean (кандидат — `CycleRecoveryBound`/EXP-003, но выбор темы за владельцем/главным). Литература и эксперименты привязываются к MathObject/claim.
9. **Математический пилот параллельно с минимальным Workbench**, не ждать полного Infrastructure DoD/H4 (наше отличие от обоих audits; у них H4/security ещё был гейтом). Сначала минимальный набор: bootstrap, задача, сообщение, артефакт, checkpoint, затем Lean/MathObject-пилот.
10. **Лаборатория и литературный граф** — следующие сервисы/роли поверх Workbench. Лаборатория: запуск экспериментов, run manifest, результаты заказчику; возможность автоматизации без LLM. Математик: приоритетные быстрые эксперименты/мини-лаба. Литературный агент: научный граф, полезные связи, обзор math/queue, сообщения математику/главному.

### Разногласия с предыдущими аудиторами (для проверки)

- **Оба** считали H4/AppContainer/security-изоляцию гейтом научного контура. Мы **отклоняем** это как приоритет после уточнения владельца; оставляем только integrity. Аудиторам предлагается проверить, не ломает ли это научную целостность/воспроизводимость.
- **Audit A** настаивает на тяжёлой формальной верификации ядра (Quint/Dafny), self-modification/DGM, `EXP-003` как обязательной первой теореме. Мы откладываем это; считаем, что сначала нужен работающий Workbench и первый MathObject.
- **Audit B** предлагает сначала завершить production MCP gateway/ACP, затем mailbox/context/math. Мы меняем порядок: тонкий локальный MCP-сервер `mzf`, без per-agent gateway; первый math-пилот параллельно.
- **Оба** сохраняют часть security-лексики (broker leases, capabilities, H4). В нашей модели роль/ownership — данные и UX, а не security; открытые вопросы — достаточно ли compare-and-set и журнала для доверенной среды.

---

## 4. Карта репозитория для проверки (ссылки GitHub)

> Все ссылки на `master` — на снимок `5d8b306e`; ссылки на разбор/очередь — на `6131bbf6c`; ветка с этим брифом: `plan/agent-first-20261224`.

- **Корень репозитория:** <https://github.com/mak777uh/marfagenez/tree/5d8b306e>
- **Конституция/архитектура:** [README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/README.md), [AGENTS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/AGENTS.md), [KERNEL.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/KERNEL.md), [DECISIONS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/DECISIONS.md), [ARCHITECTURE-PLAN.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ARCHITECTURE-PLAN.md), [BASELINE.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/BASELINE.md), [RISK-REGISTER.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/RISK-REGISTER.md)
- **ADR:** [0001-platform.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0001-platform.md), [0002-native-agent-harnesses.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0002-native-agent-harnesses.md), [0003-code-intelligence-providers.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0003-code-intelligence-providers.md), [0004-owned-code-intelligence.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0004-owned-code-intelligence.md)
- **Контракты (spec/):** [TASK-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-CONTRACT.md), [HARNESS-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/HARNESS-CONTRACT.md), [HARNESS-SUPERVISOR-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/HARNESS-SUPERVISOR-CONTRACT.md), [ACP-ADAPTER-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/ACP-ADAPTER-CONTRACT.md), [TASK-SCOPED-HARNESS-BROKER.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-SCOPED-HARNESS-BROKER.md), [BROKER-MCP-GATEWAY-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/BROKER-MCP-GATEWAY-CONTRACT.md), [TASK-JOURNAL-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-JOURNAL-CONTRACT.md), [TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md), [CODE-INTELLIGENCE-CONTRACT.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/CODE-INTELLIGENCE-CONTRACT.md), [OWNED-CODE-INTELLIGENCE.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/OWNED-CODE-INTELLIGENCE.md), [полный список spec/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/spec)
- **Исходники:** [src/Marfagenez.Harness.Broker](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Broker), [src/Marfagenez.Harness.Acp](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Acp), [src/Marfagenez.Harness.Host](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Host), [src/Marfagenez.Harness.McpGateway](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.McpGateway), [src/Marfagenez.CodeIntelligence](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.CodeIntelligence), [src/Marfagenez.Science.Core](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Science.Core)
- **Ключевые файлы Host/брокера:** [BrokerBackedHarnessGroup.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerBackedHarnessGroup.cs), [HarnessGroupSupervisor.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/HarnessGroupSupervisor.cs), [BrokerNamedPipeEndpoint.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerNamedPipeEndpoint.cs), [BrokerMcpJsonRpcServer.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerMcpJsonRpcServer.cs), [BrokerGatewayRpcDispatcher.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerGatewayRpcDispatcher.cs), [BrokerMcpGatewayStager.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerMcpGatewayStager.cs), [BrokerGatewayPipeProtocol.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerGatewayPipeProtocol.cs)
- **Тесты:** [tests/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/tests), [Acp.Tests/Program.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/tests/Marfagenez.Harness.Acp.Tests/Program.cs), [Broker.Tests/Program.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/tests/Marfagenez.Harness.Broker.Tests/Program.cs), [McpGateway.Tests/Program.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/tests/Marfagenez.Harness.McpGateway.Tests/Program.cs)
- **Проверки:** [run.ps1](https://github.com/mak777uh/marfagenez/blob/5d8b306e/run.ps1), [verify-harness-acp.ps1](https://github.com/mak777uh/marfagenez/blob/5d8b306e/scripts/verify-harness-acp.ps1), [verify-harness-broker.ps1](https://github.com/mak777uh/marfagenez/blob/5d8b306e/scripts/verify-harness-broker.ps1), [verify-harness-mcp-gateway.ps1](https://github.com/mak777uh/marfagenez/blob/5d8b306e/scripts/verify-harness-mcp-gateway.ps1), [verify-native-goose-acp.ps1](https://github.com/mak777uh/marfagenez/blob/5d8b306e/scripts/verify-native-goose-acp.ps1), [scripts/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/scripts), [windows-ci.yml](https://github.com/mak777uh/marfagenez/blob/5d8b306e/.github/workflows/windows-ci.yml)
- **Science:** [science/README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/science/README.md), [experiments/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/science/experiments), [results/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/science/results), [Science.Core](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Science.Core)
- **Старый архив (read-only):** [marfagenez1/README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/README.md), [GOAL.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/GOAL.md), [architecture-v2/README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/architecture-v2/README.md), [V3-TRANSITION-PLAN.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/architecture-v2/V3-TRANSITION-PLAN.md), [.coord/README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/.coord/README.md), [docs/MATH-CONTOUR-001.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/MATH-CONTOUR-001.md), [docs/MATH-CONTOUR-ROLE-001.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/MATH-CONTOUR-ROLE-001.md), [docs/ATLAS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/ATLAS.md), [kg/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/marfagenez1/kg)
- **Аудиты и планы:** [Audit A](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-agent-first-marfagenez-environment-audit.md), [Audit B](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-agent-first-operating-environment-audit.md), [disposition+plan](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-audit-disposition-and-next-plan.md), [GOAL-QUEUE.md](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/GOAL-QUEUE.md)
- **PR/CI:** [PR #125](https://github.com/mak777uh/marfagenez/pull/125), [PR #126](https://github.com/mak777uh/marfagenez/pull/126), [PR #120](https://github.com/mak777uh/marfagenez/pull/120), [Windows contract run для master 5d8b306e](https://github.com/mak777uh/marfagenez/actions/runs/51516834097)

---

## 5. Вопросы владельца, которые нужно исследовать (не только мои)

1. **Мини-лаборатория математика vs основная лаборатория.** Как дать математику возможность быстро проверять инсайты, не создавая дублирующий/устаревающий лабораторный контур? Своя мини-лаба, приоритетные короткие заявки в основную, или оба? Как сохранить совместимость с эволюционирующими протоколами/железом/движками лаборатории?
2. **Приоритет малых экспериментов.** Они всегда первые в очереди после текущего большого эксперимента. Как формализовать приоритет/не вытеснять большие навсегда? Должен ли большой эксперимент прерываться? Что делать, если математик не один?
3. **Нужен ли экспериментатор-агент вообще?** Может ли лаборатория быть автоматическим раннером без LLM? Где нужен дешёвый агент, а где чистый детерминированный код? Кто diagnose/fix ошибок запуска?
4. **Литературный граф без мусора.** Как автоматически пополнять граф связей (Zettelkasten/citation/Luhmann), но добавлять только полезное? Какие критерии полезности/impact? Кто ревьюит связи? Как связывать формулы, источники, датасеты и эксперименты, не смешивая три графа?
5. **Видимость для литературного агента.** Как он получает актуальный математический граф, очередь экспериментов и изменения? Polling/delta-события? Может ли он писать напрямую или только предлагать/через Main?
6. **Математический граф с нуля из старых экспериментов.** Как переносить старые EXP-001…004 и старый `marfagenez1` граф? Что считать MathObject v0; как не унаследовать старые ошибки/статусы; как извлекать чужие публикации/датасеты?
7. **Карта всего кода в один запрос.** Что именно должен видеть главный: все файлы, архитектурный дайджест, граф вызовов, индексы? Как обеспечить freshness/UNKNOWN, не раздувая контекст? Достаточно ли существующего Roslyn Code Intelligence?
8. **Главный как администратор кода.** Где границы автономии главного при изменении научного контура? Нужны ли тесты/ревью/rollback, кто проверяет изменения главного?
9. **Общая цель.** Как операционализировать «эволюцию цифровых живых существ и полезную работу»? Как измерять прогресс, чтобы все роли двигали именно её, а не имитацию?
10. **Переключение ролей.** Как Main одновременно остаётся Main, меняет контур в коде и встаёт на роль математика/лаборатории без потери контекста и без изменения system prefix?

(Остальные общие вопросы — в §6.)

---

## 6. Вопросы главного агента к следующим аудиторам

### О среде, памяти, ролях и координации

1. Достаточно ли одного локального MCP-сервера + CLI (`mzf`) как универсальной рабочей поверхности, или нужен фоновый локальный daemon/HTTP для push-уведомлений и нескольких harness сразу?
2. Как harness узнаёт свой кабинет/agent_id без ввода владельцем: env-переменная, invite-команда, параметр MCP-подключения? Кто создаёт/связывает учётку с соединением?
3. Как добиться «одного действия bootstrap» в harnesses, которые не вызывают tool автоматически при старте? Достаточно ли короткой стартовой фразы/обёртки?
4. Какую модель состояния выбрать: реляционные таблицы + event log + проекции или полный event sourcing? Где граница сложности, чтобы не построить вторую тяжёлую систему?
5. Достаточно ли compare-and-set claim и журнала для исключения двойного владения WorkItem в доверенной среде? Где нужны мягкие vs жёсткие блокировки?
6. Что делать с «забывшим» ответить работником: retry, переназначение, эскалация Main? Как отличить «умер/завис» от «долго думает» без security-инфраструктуры?
7. Какой минимальный ContextBundle v0 нужен, чтобы новый агент реально начал работу? Как измерить «ориентацию» (frozen-вопросы, токены, время до полезного действия)?
8. Можно ли использовать один короткий стабильный system prompt для всех ролей/задач, отдавая роль/задачу только tool-ответом? Что это даст/потеряет для качества и prompt cache?
9. Как измерять cache-hit/стоимость, если harnesses (DSH/Devin/Goose) по-разному показывают usage провайдера? Нужен ли собственный proxy-учёт или пассивный журнал?
10. Какие 3–5 метрик первой волны можно реально собрать без нового instrumentation? Предлагаю: cold-start success, lost/duplicate messages, tokens to first useful action, math provenance completeness, coordination overhead vs single-agent.
11. Нужны ли отдельные кабинеты для каждой роли или один кабинет с переключаемой ролью? Как хранить ограничения видимости без security-модели?
12. Как реализовать «Main встаёт на роль»: тот же процесс/сессия с профилем-инструментом, или отдельная сессия harness с тем же кабинетом? Что лучше для контекста и кэша?

### Об очереди целей, аудитах, решениях

13. Какова модель Audit Ledger: блоки исходника, атомарные пункты, `disposition` (accept/modify/reject/defer/verify), обоснование, ссылка на цель? Достаточно ли покрытия «каждый абзац имеет ≥1 disposition» или нужно до каждого предложения?
14. Как автоматически выделять пункты аудита, не заставляя агента раздувать таблицу? Как проверять полноту без LLM-самоотчёта?
15. Какой статус давать спорным утверждениям аудита (`needs_verification`) и кто/когда их закрывает?
16. Очередь целей — одна плоская таблица с priority/dependencies или иерархический DAG (goal → subgoal → WorkItem)? Как Main переставляет приоритеты и что происходит с уже выданными claim?
17. Как AuditDisposition превращается в Goal/изменение: командой Main или автоматически при `accept`? Кто предотвращает дубли?
18. Как хранить решения Main и указания владельца, чтобы после сжатия контекста Main восстанавливал приоритеты/причины? Достаточно ли decision log + cursor?
19. Где граница policy/state: `Accepted` WorkItem — запись состояния в БД, а не commit? Какие изменения вообще должны попадать в Git?
20. Должен ли Main заводить WorkItem/кабинет для задач, которые делает сам, чтобы проходить ту же FSM и восстановление?

### О математике, науке, лаборатории

21. С какого MathObject/теоремы начать? Кандидат — `CycleRecoveryBound`/EXP-003; не привяжет ли это всю схему к одной биологической игрушке? Нужно ли выбрать более фундаментальный объект?
22. Какие поля MathObject v0 обязательны для формальной проверки, а какие — метаданные? Как отделить formal validity / computation / empirical support / conjecture / counterexample?
23. Как строить новый математический граф из старых экспериментов и старых публикаций? Что переносить, что пересчитывать, как не повышать статус?
24. Как связать литературный граф с MathObject и экспериментом, не сливая code/evidence/math? Нужны ли отдельные хранилища или одна БД с typed refs?
25. Как определить «полезность» связи/источника для литературного агента? Нужны ли метрики impact, novelty, applicability? Кто принимает решение о добавлении?
26. Как автоматически определять impact результата эксперимента на математику и литературный граф? Структурированный шаблон результата (claims/limitations/next steps/links) или LLM-суждение? Как избежать галлюцинаций?
27. Мини-эксперименты математика: очередь с наивысшим приоритетом, отдельная мини-лаба, или оба? Как гарантировать совместимость с эволюционирующей лабораторией?
28. Нужен ли агент-экспериментатор или лаборатория — автоматический runner? Если агент, какая минимальная модель/роль ему нужна? Где граница между дизайном (Main/математик) и исполнением (лаборатория)?
29. Как измерять прогресс всей системы (не только число действий)? Какие ведущие индикаторы: проверенные MathObject, полезные связи, воспроизведённые run, принятые научные результаты, cost per verified claim?
30. Что считать первым вертикальным результатом, после которого можно говорить, что среда работает: один Lean-checked MathObject + один кабинет + сообщение между двумя harnesses + cold-start? Или иная планка?
31. Стоит ли включать в первый math-пилот маленький быстрый эксперимент или сначала только Lean/литературу? Как проверить связку математика→лаборатория без больших ресурсов?
32. Как сохранять воспроизводимость при evolve лаборатории (новые GPU/CPU/движки)? Что должно быть в run manifest и как поддерживать re-run старых экспериментов?
33. Какие части старого `marfagenez1` (научный граф, методы, инструменты) реально стоит переиспользовать, а какие только как read-only архив? Где искать полезные данные, не таща старую архитектуру?

### О коде, администрировании, архитектуре

34. Какая минимальная language/stack для Workbench? Оставляем .NET 10/C# (Roslyn, существующий код) или тонкий Python/TS слой? Что минимизирует стоимость и риск?
35. Как главному видеть весь код «одним запросом»: какой формат/уровень детализации реально полезен? Digest + symbol graph + freshness? Как избежать слепого доверия к derived-карте?
36. Достаточно ли существующего Roslyn Code Intelligence для старта, или нужен другой code-map до MVP? Какие расширения обязательны, а какие отложить?
37. Как оценивать «научный контур как код»: какие архитектурные факты должны быть машинно проверяемыми (gates, generated docs, forbidden dependencies), чтобы агенты не теряли правила?
38. Как относиться к старым security-компонентам (AppContainer/Job/H4/gateway/broker leases)? Архив, optional профиль, удаление из CI? Что не сломает будущее, если однажды понадобится недоверенный harness?
39. Как ревьюить и откатывать изменения Main-администратора? Нужны ли обязательные независимые review/тесты для изменений контура, или Main имеет полную автономию?
40. Какие инварианты целостности достаточны без security: write-once CAS, run manifest, append-only event log, hashes, frozen protocol? Чего не хватает, чтобы результаты нельзя было случайно перезаписать/потерять?
41. Нужны ли `jj`/worktrees/отдельные рабочие копии на каждого агента? Как координировать общий код, если несколько агентов редактируют его одновременно?
42. Как быть с ролями, которых пока нет (например, «worker»/администратор/ресьюмер)? Делать реестр ролей сразу или добавлять по мере появления WorkItem?
43. Насколько дробить Workbench-код: один C# проект/сервис, несколько сборок или plugin-архитектура? Что выбрать для первого MVP, чтобы не переусложнить?
44. Какой минимальный набор тестов/проверок нужен до подключения реальных harnesses: bootstrap, FSM claims, mailbox idempotency, artifact immutability, cold-start replay?
45. Какова желаемая роль внешних аудитов в прогрессе: только критика? регулярные checkpoints? кто принимает их рекомендации — Main или владелец? (Владелец наделил Main правом решать.)

---

## 7. Что от вас требуется как от аудиторов

1. **Проверить факты** по ссылкам; не считать этот бриф или прошлые аудиты истиной.
2. **Оценить архитектуру под задачу владельца:** доверенная локальная среда для нескольких native harnesses; общая память/очередь/почта; роли; математика в центре; автоматическое ведение к цели; аудит-процесс; экономия контекста.
3. **Проверить, где мы лишнее усложняем** (брокер/security/формальные методы/полный граф) и где недооцениваем (роль Main-администратора, литературный граф, лаборатория, целостность).
4. **Предложить конкретную, минимально достаточную архитектуру Workbench + цель-очередь + аудит-разбор**, с механизмами, а не только принципами.
5. **Ответить на вопросы §5–6** (можно выбрать приоритетные, но желательно пройти по всем темам).
6. **Сформулировать, что вы бы выкинули/переделали/добавили** в плане `6131bbf6c` и почему.
7. **Явно отделить** проверенные факты, предположения, рекомендации и открытые вопросы.

### Ограничения

- Только read-only аудит репозитория и внешних источников; код/документы не менять.
- Не исполнять код из `marfagenez1/`.
- Не считать Security/H4 обязательным для научного контура: владелец явно снял это требование для доверенной локальной среды. Если вы считаете, что это создаёт научный риск (подмена результатов, потеря воспроизводимости), объясните и предложите минимальные **integrity**-меры, а не изоляцию процессов.
- Не путать `prompt cache` с памятью системы.
- Не считать `master` идеальным и не считать план главного истиной: и то, и другое — предмет проверки.

---

**Связанные материалы:** [разбор двух предыдущих аудитов](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-audit-disposition-and-next-plan.md) · [Audit A](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-agent-first-marfagenez-environment-audit.md) · [Audit B](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/audits/2026-12-24-agent-first-operating-environment-audit.md) · [черновик очереди целей](https://github.com/mak777uh/marfagenez/blob/6131bbf6c/GOAL-QUEUE.md)
