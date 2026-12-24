# Независимый аудит: агентная рабочая среда Marfagenez с первых принципов

**ID:** EXT-AUDIT-AGENT-WORKBENCH-001  
**Дата:** 2026-12-24  
**Репозиторий:** https://github.com/mak777uh/marfagenez  
**Зафиксированная версия:** `5d8b306e4a270069129009051b80b32e2fd48327`  
**Ветка:** `master`  
**Объект аудита:** новая активная система в корне репозитория; `marfagenez1/` рассматривается только как неизменяемый архив предыдущей итерации.  
**Ограничение платформы:** Windows 11 x64 native; WSL/Linux не предлагаются как обходной путь.  
**Тип работы:** read-only source audit + внешнее исследование; код и канонические планы в этой работе не менялись.

---

## 0. Итоговое решение

**Не начинать четвёртую реализацию с нуля. Сохранить ядро третьей итерации, но изменить центр тяжести следующего этапа.**

В текущей архитектуре уже правильно решены несколько трудных вещей:

1. Marfagenez не пытается переписать внутренний цикл каждого агента. Агент остаётся внутри родного harness — со своими моделью, инструментами, плагинами, сессией, компактацией контекста и внутренними субагентами.
2. Marfagenez постепенно забирает наружу то, что не должно зависеть от памяти модели: идентичность задачи, полномочия, бюджеты, рабочие пространства, журнал, артефакты, происхождение данных, проверку и восстановление.
3. Кодовая карта отделяется от научного графа, а научное свидетельство — от математического доказательства. Это принципиально правильное разделение.
4. Реализуются реальные механизмы отказа по умолчанию, привязки процессов к task/run и проверки границ Windows, вместо того чтобы считать prompt или роль агента мерой безопасности.
5. Система уже различает «реализовано», «протестировано на mock», «проверено на настоящем harness», «доказано на Windows runner» и «неизвестно». Это сохраняет научную честность.

Но в текущем виде репозиторий пока ближе к **фундаменту внешнего control plane**, чем к готовой агентной рабочей среде. Главная недостающая часть — не ещё один слой инструкций и не ещё один менеджер агентов. Это **машинно-исполняемое рабочее пространство каждого агента**: состояние его работы, права, входящие сообщения, связи с коллегами, актуальная карта кода, связанные математические объекты, проверенные источники и способ восстановить всё это после потери сессии.

Моя основная рекомендация:

> Строить не «чат с несколькими агентами» и не «терминал с длинным README», а Agent Workbench — устойчивую рабочую среду, в которой harness является заменяемым вычислительным процессом, а задача, память, координация, артефакты и проверяемые знания принадлежат ядру.

Внутренний цикл мышления агента остаётся нативным. Внешний цикл организации — назначение работы, владение, доставка сообщений, состояние, бюджеты, проверка и восстановление — становится детерминированным кодом.

### Самое важное

Твою исходную идею я бы уточнил так:

- Человек общается только с Main.
- Main видит всю организацию и отвечает за синтез, планирование и связь с человеком.
- Другие агенты не должны обращаться к человеку как к оператору. Они работают в своих изолированных рабочих пространствах и общаются с Main/коллегами через брокер.
- У каждого агента есть не «папка с инструкциями», а **роль-ориентированная проекция общей машины состояния**.
- Новый или перезапущенный агент не обязан помнить разговоры. Он выполняет bootstrap, получает актуальное состояние и продолжает работу с сохранённого курсора.
- Любое важное сообщение, решение, передача задачи и результат имеет структурный тип и запись в журнале.
- Текстовая память и резюме могут ускорять ориентацию, но не становятся источником истины.
- Научная литература и эксперименты обслуживают математические объекты; математические объекты связывают разные среды и задачи.

---

## 1. Метод и границы доказательств

Аудит проведён по активному дереву на commit `5d8b306e4a270069129009051b80b32e2fd48327`, включая:

- корневые `README.md`, `AGENTS.md`, `KERNEL.md`, `BASELINE.md`, `ARCHITECTURE-PLAN.md`;
- ADR по платформе, native harnesses и Code Intelligence;
- task/harness/broker/MCP contracts;
- реализацию ACP adapter, supervisor, Broker, task journal, MCP gateway и Code Intelligence;
- тестовые проекты и Windows workflow;
- существующие независимые аудиты в `audits/`;
- официальные документы протоколов и runtime-проектов, GitHub-репозитории, исследовательские статьи и preprints.

**Что проверено фактически:** текущие исходники, дерево master, состояния и ограничения, явно зафиксированные в коде/контрактах, а также GitHub Actions для точной версии репозитория.

**Чего этот аудит не доказывает:**

- Я не запускал код на твоём локальном Windows 11: текущий `BASELINE.md` сам обозначает H0 и реальную конфигурацию целевой машины как незафиксированные.
- Успешный `windows-latest` runner не доказывает одинаковое поведение на твоём компьютере.
- Mock ACP/MCP peer не доказывает совместимость с настоящим harness.
- Goose 1.44.0 прошёл реальный ACP `initialize`, но это не доказывает полноценную сессию, inference, tool call, cancellation или recovery.
- Наличие контракта, теста отдельного примитива или класса не означает, что весь production-путь уже соединён.

На момент аудита HEAD master — `5d8b306e4a270069129009051b80b32e2fd48327`. Для него найден GitHub Actions run [51516834097 — Windows native contract](https://github.com/mak777uh/marfagenez/actions/runs/51516834097), завершившийся успешно. Workflow запускает `pwsh ./run.ps1 verify` на `windows-latest`. Это хороший exact-head CI сигнал, но не сертификат целевой Windows 11 машины.

Также прочитаны предшествующие аудиты новой итерации: [software selection](2026-12-23-first-principles-software-selection-audit.md), [harness ecosystem](2026-12-23-harness-ecosystem-research.md), [harness-first correction](2026-12-23-harness-first-architecture-correction.md), [independent stack self-audit](2026-12-23-independent-self-audit-stack.md), [Code Intelligence donor audit](2026-12-23-code-intelligence-donor-audit.md) и [Code Intelligence provider audit](2026-12-23-code-intelligence-provider-audit.md). Этот документ не дублирует полный выбор software stack, а проверяет, насколько уже выбранная архитектура превращается в ту agent-first рабочую среду, которую требует исходная задача.

---

## 2. Что система уже делает

### 2.1. Активная архитектура

Новая система находится в корне репозитория. Старая реализация перенесена в `marfagenez1/` и объявлена read-only архивом. Это полезно: старые результаты, отрицательные выводы и ошибки можно использовать как источники, не смешивая старые исполняемые контуры с новыми.

Текущая основа:

| Слой | Реализация | Роль |
|---|---|---|
| Entry point / operator CLI | PowerShell 7, `run.ps1` | Проверка, диагностика, команды Code Intelligence |
| Kernel / host | C# / .NET 10 | Внешнее управление задачами, процессами, бюджетами и полномочиями |
| Harness transport | ACP v1 adapter | Связь с нативными агентными сессиями там, где ACP подходит |
| Process containment | Windows AppContainer + Job Objects | Разделение процесса, lifecycle и часть resource boundary |
| Authority / task state | SQLite | Run, leases, права, журнал, idempotency, audit |
| Artifact substrate | CAS / quarantine / evidence stores | Хеширование, provenance, отделение staged от validated |
| Code Intelligence | Собственный C#/.NET engine + SQLite | Перестраиваемый индекс кода |
| Science core | .NET science project | Отдельная область научных моделей и проверок |
| Formal math | Lean 4 + mathlib — целевая часть плана | Пока не завершённый end-to-end workbench |

Основные исходники: [ARCHITECTURE-PLAN.md](../ARCHITECTURE-PLAN.md), [AGENTS.md](../AGENTS.md), [KERNEL.md](../KERNEL.md), [run.ps1](../run.ps1), [HarnessGroupSupervisor.cs](../src/Marfagenez.Harness.Host/HarnessGroupSupervisor.cs), [BrokerBackedHarnessGroup.cs](../src/Marfagenez.Harness.Host/BrokerBackedHarnessGroup.cs).

### 2.2. Native harnesses — верное архитектурное решение

ADR-0002 закрепляет: Marfagenez не должна переписывать agent loop, model integration, memory, compaction, plugins, tools и subagent scheduler чужого harness.

Это особенно важно, потому что среды отличаются по жизненному циклу сессий, модели разрешений, инструментам, истории, подпроцессам и возможностям Windows sandbox. Попытка свести всё к одной «универсальной модели агента» лишила бы нас сильных сторон каждого runtime.

Задача Marfagenez — внешний слой:
- создать задачу и закрепить контракт;
- подобрать допустимый harness/profile;
- создать workspace;
- выдать узкие capability grants;
- отследить session/process lifecycle;
- принимать структурные checkpoints и артефакты;
- проверять результат независимо;
- сохранять provenance;
- восстановить внешнее состояние после отказа.

Внутреннее мышление и tool loop остаются у harness.

Это не просто компромисс, а хорошая граница ответственности. Сохранять.

### 2.3. Supervisor и группа агентов

В `HarnessGroupSupervisor` уже реализованы:
- один Main;
- до четырёх worker-процессов;
- роли Planner, Implementer, Reviewer и Researcher;
- привязка worker к Main;
- native ACP session creation;
- prompt routing и чтение событий;
- snapshot с PID, временем создания процесса и native session ID;
- проверка PID + process start time;
- отдельный AppContainer context на процесс;
- остановка worker отдельно и cascade-stop при остановке/падении Main.

`BrokerBackedHarnessGroup` связывает supervisor с task/run authority и broker-issued actor-session lease. Идентификатор агента и lease не должны приниматься из JSON, присланного самим harness.

Это хорошая первая вертикаль. Но пока это **процессно-сессионная группа**, а не завершённая организация совместной работы. Наличие четырёх процессов ещё не даёт:
- очереди работ;
- устойчивого inbox/outbox;
- передачи владения задачей;
- независимых рабочих областей;
- file-claim conflict resolution;
- проверяемого handoff;
- восстановления группы после падения Host.

Контракт supervisor сам перечисляет эти ограничения: [HARNESS-SUPERVISOR-CONTRACT.md](../spec/HARNESS-SUPERVISOR-CONTRACT.md).

### 2.4. Broker и task journal

Уже присутствуют важные механизмы:
- task/run authority;
- actor session binding;
- lease epoch;
- revocation;
- проверка process identity;
- idempotency key и replay protection;
- request audit и lifecycle audit;
- quota reservation;
- transactional outbox storage;
- task journal и checkpoint validation;
- строгая проверка wire JSON;
- artifact quarantine / evidence snapshot components.

Особенно правильно, что внешний побочный эффект не объявляется exactly-once только потому, что SQLite записал idempotency row. Для операций вне SQLite требуется outbox, downstream idempotency и reconciliation.

Сохранить SQLite как один локальный authority boundary на локальном NTFS разумно для текущего масштаба. WAL позволяет читателям работать параллельно с writer, но SQLite остаётся single-writer по факту сериализации записей, а WAL не предназначен для общей базы на сетевой файловой системе. Это соответствует текущей архитектурной границе. Источник: [SQLite WAL](https://sqlite.org/wal.html).

### 2.5. MCP gateway: компоненты существуют, production-подключение ещё не завершено

Сейчас есть:
- MCP JSON-RPC core;
- per-agent named-pipe endpoint;
- инспекция PID и AppContainer package SID средствами Windows;
- challenge/nonce handshake;
- named-pipe framing;
- Gateway executable;
- stager для размещения Gateway в рабочем пространстве;
- host-side dispatcher;
- проверки текущего lease и identity.

Но ключевое ограничение всё ещё важно: **наличие всех этих компонентов не означает, что настоящий native harness уже получает работающий Marfagenez MCP server**. В текущем контракте gateway прямо указано, что `BrokerBackedHarnessGroup` ещё не выполняет весь production lifecycle автоматической подготовки endpoint, staging, ACP `mcpServers` registration и перехода pending connection в active dispatcher. Для настоящего Goose tool-call conformance ещё нет принятого результата. Пустой `mcpServers` по умолчанию сохраняется.

MCP tool surface сейчас очень мала:
- `task.describe`;
- `evidence.read`;
- `task.checkpoint.append`.

Эти три инструмента — хорошее начало, но они пока не образуют рабочее место агента.

Дополнительная деталь реализации: текущий `BrokerMcpJsonRpcServer` обслуживает `initialize`, `ping`, `tools/list` и `tools/call`. MCP `resources/list/read`, prompts и Tasks extension в этом сервере не реализованы. Значит, первый bootstrap можно сделать отдельным инструментом `workspace.bootstrap`; не следует считать, что готовый resource server уже существует.

Источники: [BROKER-MCP-GATEWAY-CONTRACT.md](../spec/BROKER-MCP-GATEWAY-CONTRACT.md), [BrokerMcpJsonRpcServer.cs](../src/Marfagenez.Harness.Host/BrokerMcpJsonRpcServer.cs), [BrokerGatewayRpcDispatcher.cs](../src/Marfagenez.Harness.Host/BrokerGatewayRpcDispatcher.cs).

### 2.6. Настоящий harness: ограниченность подтверждения

В плане зафиксирован Goose 1.44.0 на Windows x64, pinned binary hash, запуск в zero-capability AppContainer и успешный ACP `initialize`.

Это реальное достижение, но доказано только:
- бинарник запускается;
- handshake ACP v1 проходит;
- harness сообщает собственную идентичность и версию.

Не доказаны полноценные:
- `session/new`;
- prompt / inference;
- streamed updates;
- реальный вызов MCP tools;
- cancellation;
- load/resume;
- restart/recovery;
- unattended execution.

Следовательно, текущая система ещё не доказала самый важный пользовательский сценарий: «новый агент входит в свой кабинет, получает актуальную информацию, делает работу, связывается с соседями и продолжает после рестарта».

### 2.7. Code Intelligence: правильная идея, пока узкое покрытие

Собственный Code Intelligence Engine — хорошее решение при условии, что он владеет стабильной моделью данных и API, но не пытается самостоятельно написать все компиляторы и парсеры.

Текущий MCP server предлагает шесть групп запросов:
- `code.status`;
- `code.coverage`;
- `code.files`;
- `code.symbols`;
- `code.calls`;
- `code.references`.

Текущая фактическая реализация узкая: C# Roslyn indexing, локальный SQLite index, read-only MCP. Она не является полной межъязыковой картой проекта.

В документах зафиксированы следующие ограничения:
- не все project/MSBuild configuration semantics вычисляются;
- cross-project links могут оставаться UNKNOWN;
- динамические и неоднозначные вызовы не должны угадываться;
- freshness возвращается как `NOT_RECHECKED`;
- отсутствуют завершённые impact/trace workflows;
- нет полноценных Python, PowerShell и Lean semantic adapters;
- code MCP не встроен в производственный MCP profile нативного Main harness;
- индексирование остаётся отдельной operator/kernel операцией.

Это правильная осторожность по доказательности, но как рабочий интерфейс главного агента карта пока неполна.

Исходник: [CodeIndexMcpServer.cs](../src/Marfagenez.CodeIntelligence/CodeIndexMcpServer.cs). Публичные контракты: [CODE-INTELLIGENCE-CONTRACT.md](../spec/CODE-INTELLIGENCE-CONTRACT.md), [OWNED-CODE-INTELLIGENCE.md](../spec/OWNED-CODE-INTELLIGENCE.md).

### 2.8. Математический слой

В новой системе уже есть science core и инфраструктурный план, но полноценный математический workbench пока остаётся пунктом DoD, а не работающей вертикалью.

Не хватает завершённого пути:
`MathObject → assumptions/domain/units → derivation → Lean proof or counterexample → empirical links → applicability/mapping`.

Не должно быть так, что агенту приходится искать математический смысл по десяткам несвязанных Markdown/Lean файлов, а соответствие между уравнением, кодом, экспериментом и доказательством существует только в голове агента.

Научная цель L1–L4 сохраняется из legacy как исходный датированный источник. Новая система должна строить вокруг неё новую версионируемую математическую модель, не повышая статусы старых выводов.

### 2.9. Проверка состояния master

Текущий master SHA: `5d8b306e4a270069129009051b80b32e2fd48327`. Для него найден успешный run [51516834097](https://github.com/mak777uh/marfagenez/actions/runs/51516834097). Workflow вызывает `run.ps1 verify`.

Важно: `windows-latest` — это hosted Windows runner. Это не локальная приёмка на пользовательской Windows 11. Сам репозиторий корректно запрещает превращать отсутствие локального теста в PASS.
### 2.10. Windows boundary и H4

H4 нельзя считать закрытым. В системе уже есть AppContainer, Job Objects, ACL, peer identity и handle-relative storage probes, но это отдельные механизмы с разной доказательной силой:

- Job Object ограничивает process tree и ресурсы, но сам по себе не является sandbox.
- AppContainer задаёт restricted token/capabilities, но его реальная изоляция зависит от ACL, разрешённых объектов и сетевой политики.
- Named-pipe peer check подтверждает PID, process start time, package SID и членство в конкретном Job Object для тестируемого пути; он не доказывает все варианты pipe squatting, cross-run replay и hostile same-user поведения.
- В текущем ACP launch path остаётся важный вопрос о моменте назначения Job Object: если процесс сначала запускается, а затем присоединяется к Job, до назначения существует окно. Для unattended/untrusted режима нужен проверенный launch path вида create suspended → assign Job/limits → resume (или эквивалент с тем же доказательством).
- Network-denial probes в плане ещё не дают полноценного доказательства: inconclusive timeout без positive control не равен доказанному запрету соединения.
- Последний master commit усилил защиту handle-relative reads от reparse points и hardlinks; это не закрывает автоматически ADS, все TOCTOU/rename варианты и crash-safe filesystem publication.
- Для memory pressure есть отдельный runtime тестовый пробел; CPU/time/disk/I/O aggregate quotas также нельзя объявлять принятыми без тестов.

Поэтому write/execute capabilities и unattended execution должны оставаться закрытыми до H4 acceptance. Текущий CI runner и mock peer не заменяют adversarial tests на применимой Windows конфигурации.

### 2.11. Agent-facing terminal ещё не является законченным продуктом

`run.ps1` сейчас предоставляет `verify`, `doctor` и `code` entrypoints. Это полезный engineering/operator CLI, но это не role-scoped рабочий терминал агентов. В активном контуре пока нет единого `agent/workspace/task` command surface, из которого Main и workers могли бы получить bootstrap, inbox, board, ownership и handoff. Поэтому наличие Code Intelligence CLI/MCP нельзя приравнивать к наличию рабочего места команды.

---

## 3. Самый большой архитектурный разрыв

Исходная задача не сводится к «запустить четыре harness». Она состоит из двух независимых систем:

1. **Native agent runtime:** каждый агент исполняется в своём harness.
2. **Agent organization runtime:** система знает, кто что делает, кто чем владеет, что изменилось, кому надо передать результат, какие данные достоверны и как восстановить работу.

Первый контур уже начал появляться. Второй пока представлен отдельными primitives и спецификациями, но ещё не работает как цельная агентная среда.

### 3.1. Что отсутствует на рабочей поверхности

Сейчас нет завершённого единого набора операций, через который агент мог бы:

- войти в своё рабочее пространство;
- получить краткую актуальную постановку;
- узнать свою роль и разрешённые действия;
- увидеть назначенную работу, критерии приёмки и зависимости;
- узнать, какие агенты сейчас доступны;
- прочитать входящие сообщения;
- написать другому агенту или передать ему работу;
- закрепить/освободить файл или область работы;
- найти нужный символ, функцию, вызов, зависимость или влияние изменения;
- открыть математический объект и его предпосылки;
- увидеть, какие источники и результаты уже проверены;
- сохранить checkpoint;
- после рестарта восстановить рабочее положение без истории чата.

То есть **пока нет самой той «комнаты с терминалом», которую ты описывал**. Есть важные строительные части комнаты, но нет законченного рабочего протокола и bootstrap-пути.

### 3.2. Почему это важнее ещё одной инструкции

Статический текстовый файл не может гарантировать, что агент:
- прочитал последнюю версию;
- прочитал весь файл;
- понял, что поменялось;
- не продолжил старую задачу после смены назначения;
- не перепутал роль и полномочие;
- не использовал устаревшую карту кода;
- не потерял важное сообщение после сброса сессии.

Машинная модель состояния может это проверять:
- revision / sequence;
- lease / owner;
- exact source snapshot;
- role-scoped capabilities;
- message delivery state;
- explicit acceptance;
- current context bundle digest;
- stale/unknown status.

Поэтому переход от длинных инструкций к коду правильный, но его нужно довести до конца: **инструкции должны превратиться не в бесконечно меняемые source files, а в версионируемые policy + task records + typed events + generated context**.

Важно различать:
- алгоритм и неизменяемую политику — код;
- изменяемое состояние работы — типизированные записи/события в БД;
- большие данные — CAS;
- view для конкретного агента — ContextBundle / bootstrap;
- текстовое описание — только читаемая проекция структурного состояния.

Не надо коммитить изменение source code на каждый новый рабочий координат или вопрос. Это смешает политику с данными, создаст лишние commit/CI, затруднит provenance и ухудшит стабильность prompt prefix.

---

## 4. Предлагаемая архитектура: Agent Workbench

Я бы выделил отдельный внутренний слой с условным названием **Marfagenez Agent Workbench**. Это не новый framework и не новый внешний стандарт. Это собственный task-scoped API над существующими Broker, task journal, CAS и harness adapters.

### 4.1. Принцип: агент — сменяемый исполнитель, рабочее состояние — долговечное

Система не должна рассчитывать, что конкретная модель или процесс:
- будет жить долго;
- сохранит весь контекст;
- правильно вспомнит старое решение;
- продолжит с того же провайдера;
- будет запущен под тем же harness;
- не потеряет сессию при рестарте.

Долговечными должны быть:
- Task и WorkItem;
- ownership и lease;
- dependency graph;
- accepted decisions;
- artifact/evidence references;
- message mailbox;
- checkpoints и event cursor;
- ContextBundle manifest;
- math/code object references;
- budgets и capability grants;
- результаты и независимая оценка.

Native session — это ускоритель непрерывности, а не source of truth.

### 4.2. Bootstrap: одно действие для нового агента

Первый шаг любого нового/перезапущенного агента — `workspace.bootstrap`.

Брокер формирует ответ из текущего авторитетного состояния, а не из заранее написанного огромного документа.

Предлагаемая структура ответа:

```json
{
  "schemaVersion": 1,
  "agent": {
    "agentId": "opaque-id",
    "roleProfile": "math-researcher",
    "taskId": "opaque-task",
    "leaseEpoch": 7
  },
  "mission": {
    "objective": "current task objective",
    "scope": [],
    "nonGoals": [],
    "acceptance": []
  },
  "assignment": {
    "workItemId": "opaque-work-item",
    "state": "in_progress",
    "dependencies": [],
    "ownedFileClaims": []
  },
  "state": {
    "revision": 42,
    "changedSinceCursor": [],
    "nextRequiredAction": "structured action id",
    "openQuestions": []
  },
  "colleagues": [],
  "inbox": [],
  "contextRefs": {
    "codeSnapshot": "snapshot-id",
    "mathObjects": [],
    "evidenceSources": [],
    "artifacts": []
  },
  "capabilities": [],
  "budget": {},
  "resumeCursor": "opaque-cursor"
}
```

Это пример концепции, не нормативная схема.

Bootstrap должен быть:
- ограничен назначенной задачей и правами агента;
- стабилен и версионирован;
- кратким по умолчанию;
- снабжён точными ссылками на расширяемые детали;
- связанным с sequence/revision;
- проверяемым на cold start;
- независимым от предшествующего текста чата.

После bootstrap агент запрашивает только нужные ему объекты. Main видит всю организацию; worker получает свою часть доски, своих коллег и разрешённые ссылки.

### 4.3. Рабочие операции вместо свободного «общения обо всём»

Минимальный API (названия предварительные):

| Операция | Назначение |
|---|---|
| `workspace.bootstrap` | Получить текущее рабочее положение агента |
| `workspace.delta` | Получить изменения после sequence/cursor |
| `task.describe` | Прочитать неизменяемую постановку |
| `work.list` | Найти доступные и собственные WorkItems |
| `work.claim` | Атомарно получить работу с lease |
| `work.update` | Изменить структурный статус/прогресс |
| `work.handoff` | Передать ownership другому агенту/роли |
| `work.review.request` | Отправить артефакт на независимую проверку |
| `agent.directory` | Узнать доступных коллег и их capabilities |
| `agent.inbox.read` | Прочитать адресованные сообщения |
| `agent.message.send` | Отправить типизированное сообщение |
| `agent.message.ack` | Подтвердить получение/обработку |
| `artifact.stage` / `artifact.seal` | Передать артефакт в quarantine и опубликовать после проверки |
| `evidence.read` | Прочитать allowlisted evidence snapshot |
| `code.*` | Поиск и навигация по точной карте кода |
| `math.*` | Поиск и навигация по математическим объектам |
| `task.checkpoint.append` | Записать воспроизводимый checkpoint |

Не нужно реализовывать всё сразу. Но схема операций должна быть согласована до того, как будут появляться случайные MCP tools.

### 4.4. Межагентная почта — обязательный primitive

Это самый заметный пробел относительно твоей исходной идеи.

Я рекомендую **не делать прямые peer-to-peer каналы между процессами**. Агент отправляет сообщение брокеру, а брокер маршрутизирует его по agent ID, роли, capability или work item. Тогда система может:
- сохранять сообщения, когда получатель выключен;
- проверить право отправителя;
- проверить право получателя;
- назначить idempotency key;
- записать доставку и подтверждение;
- не потерять сообщение при перезапуске;
- не дать сообщению автоматически изменить policy;
- восстановить очередь после cold start.

Минимальная схема сообщения:

```json
{
  "messageId": "opaque-id",
  "taskId": "opaque-task",
  "fromAgentId": "agent-a",
  "to": { "agentId": "agent-b" },
  "kind": "review_request",
  "correlationId": "opaque-id",
  "replyTo": "opaque-id",
  "workItemId": "opaque-id",
  "artifactRefs": ["artifact-id"],
  "payloadSchema": "review-request/v1",
  "payload": {},
  "deliveryState": "pending",
  "createdAtUtc": "timestamp",
  "expiresAtUtc": null
}
```

Типы сообщений для начала:
- `question`;
- `information_request`;
- `artifact_ready`;
- `review_request`;
- `review_result`;
- `handoff`;
- `blocked`;
- `decision_proposal`;
- `decision_accepted`.

Ключевое разделение:

**Сообщение — не результат работы.** Результат должен быть отдельным артефактом с хешем, происхождением, ссылками и статусом проверки. Сообщение уведомляет о результате и передаёт ссылку на него.

**Сообщение о передаче работы — не сама передача.** `work.handoff` должен одной транзакцией проверить право отправителя, обновить владельца/lease, записать event и создать сообщение получателю. Нельзя допускать ситуацию, когда два агента считают себя владельцами одного WorkItem.

Для критичных сообщений доставка должна быть durable и подтверждаемой. Streaming events удобны для текущего состояния, но не должны быть единственным источником истины.

### 4.5. WorkItem/DAG — код должен двигать работу

Сейчас в checkpoint уже есть списки `CompletedItems`, `NextActions`, `OpenQuestions`, `FileClaims`, `AcceptanceCriteria`. Это хорошая заготовка, но списки строк не должны оставаться главным механизмом планирования.

Нужен типизированный граф работы:

- WorkItem имеет objective, scope, inputs, outputs, acceptance, required capabilities, budget, dependencies, owner и status.
- Ownership выдаётся через compare-and-swap lease.
- Два агента не могут одновременно заявить один WorkItem.
- Dependency graph определяет, что можно выполнять параллельно.
- Reviewer не является владельцем проверяемого implementation artifact.
- Handoff создаёт новый lease epoch и фиксирует предыдущего владельца.
- Результат не принимается только потому, что worker выставил `completed`.

Пример состояний:

`Draft → Ready → Claimed → InProgress → AwaitingReview → Accepted`

Дополнительные выходы: `Blocked`, `Rejected`, `Cancelled`, `Expired`, `RecoveryRequired`.

Это не нужно превращать в огромный workflow framework. Небольшая deterministic state machine + SQLite transaction boundary — достаточное начало.

### 4.6. Рабочие пространства и конфликты

Каждый агент должен иметь:
- собственную AppContainer и Job Object boundary;
- ограниченный task workspace;
- собственный lease/identity;
- доступ только к заявленным artifact/source IDs;
- явные file claims или отдельный worktree;
- возможность сохранить patch/artifact для интегратора.

Не следует по умолчанию давать всем worker один изменяемый каталог и надеяться, что роли не пересекутся. Для кода предпочтительнее отдельные worktree/patch outputs или строго подтверждённые file claims. Для науки — immutable artifacts + CAS. Main интегрирует изменения после тестов и review.

Роль — описание компетенции и перспективы. Роль **не является полномочием**. Полномочие выдаётся конкретной task/run capability policy.

### 4.7. Кто видит что

| Актор | Видит | Не получает автоматически |
|---|---|---|
| Main | Общий task graph, статусы агентов, открытые вопросы, handoffs, результаты и глобальные зависимости | Секреты evaluator/holdout, неограниченный доступ к любым файлам |
| Planner | Постановку, зависимости, бюджеты, доступные компетенции, состояние работ | Права менять policy или принимать собственный результат |
| Implementer | Назначенный WorkItem, необходимые исходники, code graph и разрешённую workspace область | Чужие lease, evaluator assets, всю базу без фильтра |
| Researcher | Источники, библиографию, evidence locator, связанные MathObjects | Право повышать claim status только на основании найденного текста |
| Reviewer | Проверяемый artifact, acceptance criteria, нужные источники/тесты | Право редактировать sealed inputs или подменять implementation evidence |

Пять процессов можно оставить как исходный лимит и default policy. Но `Main + один экземпляр каждой из четырёх ролей` не стоит превращать в вечную архитектурную истину. Лучше описать роли в machine-readable registry и назначать их по требуемым capabilities и WorkItem. Масштабировать число процессов нужно только после измерения полезности параллелизма.

---

## 5. Память и контекст: не «добавить память», а сделать её восстанавливаемой

### 5.1. Три разных слоя

Я бы разделил долговременную память на три части:

**A. Invariants / policy**
- короткая, версионируемая и стабильная;
- правила доверия, безопасности, доказательности и допустимых переходов;
- не содержит ежедневного статуса проекта и длинной истории;
- меняется редко, через явную версию.

**B. Durable operational state**
- задачи, WorkItems, owners, dependencies, leases;
- решения, checkpoints, вопросы, сообщения;
- source/artifact/evidence IDs;
- бюджеты, capabilities, state transitions;
- hash/revision и время изменения.

Это источник истины.

**C. Learned procedures / playbooks**
- проверенные способы выполнить повторяющуюся работу;
- типичные ошибки и способы их диагностировать;
- условия, при которых процедура применима;
- версия, provenance и benchmark результата.

Процедура не становится правилом просто потому, что однажды помогла. Она должна иметь тест и границы применимости.

### 5.2. Context Compiler

Контекст для нового агента должен **компилироваться под его назначение**.

Входы Context Compiler:
- immutable kernel/policy version;
- текущий task/work item;
- зависимости и последние релевантные изменения;
- принятые decisions;
- активные ownership/file claims;
- связанные code symbols/edges;
- нужные MathObjects и предпосылки;
- evidence refs с локаторами;
- входящие сообщения и незакрытые вопросы;
- бюджет, capabilities и stop conditions.

Выход:
- краткий bootstrap;
- ContextBundle с точной версией и digest;
- ссылки на расширяемые данные;
- cursor для последующего delta;
- manifest того, что включено и исключено, включая причины усечения.

Не включать весь chat transcript и все документы проекта. Не передавать агенту весь граф ради поиска одного символа.

**Детерминизм:** одинаковое состояние + одинаковая версия compiler + одинаковый budget должны давать один и тот же ContextBundle (вплоть до canonical bytes, если это достижимо). Для десяти повторов одного frozen state — 10/10 одинаковых digest.

**Обновление:** агент запрашивает `workspace.delta(sinceCursor)`, а не перечитывает весь мир. Если cursor устарел или соответствующая версия удалена/невалидна — система сообщает об этом, а не молча делает вид, что всё актуально.

### 5.3. Checkpoint не должен быть пересказом диалога

Checkpoint должен фиксировать:
- текущий этап;
- выполненные WorkItems;
- незавершённые WorkItems;
- следующий разрешённый шаг;
- открытые вопросы;
- принятые решения и их IDs;
- artifact/evidence/math/code refs;
- тесты и их исход;
- ресурсы и стоимость;
- текущие file claims;
- state cursor.

Текстовое резюме можно сохранить для удобства чтения, но валидатор должен опираться на структурные поля. Агент не должен иметь возможности незаметно переписать историю фактов или присвоить своему checkpoint статус независимой проверки.

### 5.4. Что говорят исследования памяти

Нельзя считать, что одна новая RAG/vector memory решит забывание.

- **MemoryAgentBench (2025)** разделяет четыре умения: accurate retrieval, test-time learning, long-range understanding и selective forgetting. Системы памяти часто не справляются со всеми одновременно. [Paper](https://arxiv.org/abs/2507.05257)
- **EvoMemBench (2026)** сравнивает 15 методов памяти с сильными long-context baselines по двум осям: внутри/между эпизодами и knowledge-/execution-oriented memory. Вывод: долгий контекст остаётся сильным baseline, а одна форма памяти не выигрывает на всех задачах; retrieval чаще полезен для знаний, procedural memory — для повторяющихся действий. [Paper](https://arxiv.org/abs/2605.18421)
- **LongMemEval (2024)** выделяет межсессионное извлечение, temporal reasoning, обновление знаний и abstention; авторы показывают существенное падение качества при межсессионном вспоминании. [Paper](https://arxiv.org/abs/2410.10813)
- **LongMemEval-V2 (2026)** смещает фокус на опыт в специализированной среде: состояние, изменения, workflow knowledge, environment gotchas и осознание предпосылок. [Paper](https://arxiv.org/abs/2605.12493)

Практический вывод для Marfagenez:

1. Сначала хранить точное состояние и ссылки.
2. Затем детерминированно собирать минимальный контекст.
3. Retrieval использовать для поиска релевантных объектов, а не как замену источнику истины.
4. Проверять способность нового агента продолжать задачу после полной потери истории.
5. Сравнить ContextBundle с простым длинным контекстом, с обычным RAG и с процедурной памятью на одних и тех же frozen tasks.

---

## 6. Prompt caching и экономика контекста

Ты правильно заметил, что кэширование меняет экономику. Но здесь нужно жёстко разделить **durable memory** и **prompt cache**.

- Durable memory отвечает, что система знает и что было сделано.
- Prompt cache позволяет провайдеру повторно использовать вычисление одинакового префикса.
- Кэш не является надёжным хранилищем знаний, не заменяет ContextBundle и не гарантирует, что новый harness/session/provider попадёт в тот же cache entry.

OpenAI описывает prompt caching как повторное использование общего неизменного prefix; для поддерживаемых моделей это может снижать стоимость cached input и latency, но cache hit не гарантируется. Anthropic также привязывает reuse к совпадающему префиксу и cache breakpoint/TTL. Источники: [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching), [Anthropic prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).

### Что делать

1. **Стабильный prefix.** Не менять базовые policy, порядок основных tool definitions, идентификаторы протокола и постоянные схемы при каждом запуске.
2. **Переменная часть в конце.** Task-specific ContextBundle, свежие данные, временные отметки и delta должны идти после устойчивой части.
3. **Стабильная сериализация.** Canonical JSON, порядок полей/списков, идентичные названия инструментов и схемы.
4. **Не заполнять prefix огромным текстом.** Слишком большой «универсальный контекст» всё равно дорог, даже когда cache иногда попадает.
5. **Собирать реальные метрики.** cached input tokens, uncached input tokens, cache write, output tokens, стоимость, model/provider, cache hit rate, latency, context digest.
6. **Изолировать кэш от логики.** Никакая задача, право или факт не должны существовать только внутри prompt cache.
7. **Сравнивать по полному cost vector.** Не только цена токенов: число tool calls, повторные задачи, wall time, compute, storage, стоимость review и доля принятых результатов.

Главная оптимизация — не «засунуть всё в кэш», а добиться, чтобы агенту каждый раз требовалось меньше нерелевантных токенов для правильного действия.

---

## 7. Межагентные протоколы и существующие архитектуры

Ни один протокол не закрывает всю задачу. Их нужно использовать на разных границах.

| Технология | Для чего создана | Что взять | Чего не поручать ей |
|---|---|---|---|
| ACP | Клиент ↔ native coding agent, process/session lifecycle | Запуск harness, prompt, event stream, cancel/resume где поддерживается | Межагентную durable почту и source of truth задач |
| MCP | Агент ↔ инструменты/ресурсы | Узкий task-scoped интерфейс Workbench | Самостоятельную организацию команды и durable ownership |
| A2A | Взаимодействие независимых/непрозрачных агентов | Task/Message/Artifact модель и external interoperability | Внутреннюю транзакционную гарантию критичных сообщений |
| MCP Tasks extension | Долгие асинхронные tool calls | Durable handle для отдельных длительных операций | Замену внутреннего task/work graph |

### 7.1. ACP — оставить как один из adapters

ACP предназначен для подключения клиента к агентной программе, которая обычно запускается как subprocess. В v1 есть initialize, session/new, prompt и опциональные session/load/resume/close, а также cancel notification. Это хороший путь для Goose и других совместимых harnesses. [ACP v1 overview](https://agentclientprotocol.com/protocol/v1/overview).

Но не следует считать ACP единственным API всех harnesses. Codex App Server предоставляет собственный более богатый API для thread start/resume/fork, истории, событий, approval и управления сессиями. Это может быть лучшим adapter path для Codex, чем искусственно ограничивать его ACP. [Codex App Server](https://learn.chatgpt.com/docs/app-server).

### 7.2. MCP — рабочий интерфейс агента

MCP подходит для `workspace.bootstrap`, code/math/evidence tools, mailbox operations, task claims и artifact actions. Важно, чтобы tool surface был task-scoped и capability-gated.

Текущий MCP gateway уже имеет правильную идею: агент не присылает сам себе task ID, agent ID или permission grant; доверенный host связывает конкретное соединение с агентом и run. Нужно закончить live wiring и расширять API осознанно.

MCP Tasks extension описывает асинхронные длительные вызовы с durable task handle, `tasks/get`, `tasks/update`, `tasks/cancel`. На странице спецификации 2026-07-28 расширение помечено как Draft; использовать его только как потенциальное улучшение отдельных долгих вызовов, но не переносить в него всю доменную модель Marfagenez. [MCP Tasks overview](https://tasks.extensions.modelcontextprotocol.io/), [specification](https://tasks.extensions.modelcontextprotocol.io/specification/2026-07-28/tasks).

### 7.3. A2A — хороший внешний ориентир, но не внутренняя база истины

A2A — открытый протокол для взаимодействия независимых agentic applications. В нём есть Agent Card, Task, Message, Artifact, Context и streaming. Особенно полезно разделение: Message — коммуникационный ход, Artifact — результат. [A2A specification](https://a2a-protocol.org/latest/specification/), [A2A GitHub](https://github.com/a2aproject/A2A).

Но сам стандарт предупреждает: не все сообщения обязаны сохраняться в Task history; после отключения клиента streaming не гарантирует доставку всех промежуточных update; критичные результаты нужно выдавать как Artifacts. Поэтому внутреннюю почту Marfagenez нужно хранить в собственном durable broker journal, а A2A при необходимости использовать как внешний adapter для связи с чужими системами.

### 7.4. MCP, ACP и A2A не конкурируют друг с другом

Правильная композиция:

- ACP/App Server/API: Marfagenez управляет native harness.
- MCP: harness получает ограниченные инструменты и данные Marfagenez.
- Internal durable mailbox/work graph: агенты координируются друг с другом через ядро.
- A2A: опциональный мост к сторонним агентным системам.

Не строить внутреннюю координацию на скрытых prompt conventions или на том, что один агент запоминает, кому он обещал ответить.

---

## 8. Сравнение крупных проектов и научных альтернатив

Звёзды GitHub ниже — ориентировочный снимок публичного GitHub API на 2026-12-24, а не рейтинг качества. Звёзды помогают найти крупные экосистемы, но не доказывают пригодность для Windows-native и вашей модели безопасности.

### 8.1. Native harnesses и agent runtimes

| Проект | GitHub stars на дату аудита | Лицензия/статус | Что полезно для Marfagenez | Решение |
|---|---:|---|---|---|
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | ~299.7k | MIT; активен, developer-preview риски | Cordis: всё построено как plugins; typed events; effects с обратимой регистрацией; composable profiles | Оставить кандидатом harness. Не переносить его внутренний runtime в kernel |
| [OpenHands](https://github.com/OpenHands/OpenHands) | ~96.3k | MIT; активен | SDK и immutable typed event stream; event log одновременно служит историей и точкой интеграции | Брать event-model идеи, не заменять native harness strategy |
| [Goose](https://github.com/aaif-goose/goose) | ~58.2k | Apache-2.0; активен | MCP extensions, ACP server, sessions, локальная расширяемость | Продолжить conformance, но не считать initialize полной интеграцией |
| [Codex App Server](https://learn.chatgpt.com/docs/app-server) | — | Официальный интерфейс Codex | Thread lifecycle, pagination, resume/fork, structured events, approvals | Сильный кандидат на отдельный adapter |
| [LangGraph](https://github.com/langchain-ai/langgraph) | ~46.7k | MIT; активен | Durable checkpoints, thread state, long-term stores, human-in-loop | Benchmark comparator; не ставить как второй orchestration runtime без необходимости |
| [Microsoft Agent Framework](https://github.com/microsoft/agent-framework) | ~485 | MIT; активен | .NET/Python workflows, typed routing, checkpointing, Durable Task integration | Проверить как альтернативный workflow layer, но не заменять им native harness loop |

DeepSeek Harness особенно интересен как пример plugin-oriented runtime: model adapter, tool registry, session log и сам agent loop сделаны заменяемыми plugin-компонентами. Но это архитектура **внутри** одного harness, а не готовая внешняя научная организация. У него также есть собственные preview/security ограничения, которые не снимаются его популярностью. [DeepSeek architecture](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/architecture.md).

OpenHands полезен тем, что typed immutable events образуют append-only history и интеграционную точку для вспомогательных сервисов. Это хорошая идея для внешнего task event stream. [OpenHands event architecture](https://github.com/OpenHands/docs/blob/main/sdk/arch/events.mdx).

Goose документирует ровно близкий к твоему замыслу паттерн: приложение владеет интерфейсом и workflow, Goose предоставляет agent/model/tools/saved conversations, а ACP соединяет клиент с агентом. Это ещё один аргумент за то, чтобы Marfagenez был хозяином внешней организации, не переписывая внутренний runtime. [Build an app over ACP](https://goose-docs.ai/docs/oi-kit/acp/).

### 8.2. Multi-agent orchestration и durable execution

| Проект | Что даёт | Риск/ограничение для текущей архитектуры |
|---|---|---|
| [Magentic-One](https://www.microsoft.com/en-us/research/publication/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks/) | Orchestrator + Task Ledger + Progress Ledger, re-plan при застревании | Ledger в исследовательской системе должен быть машинным и durable, не только natural-language plan |
| [LangGraph](https://docs.langchain.com/oss/python/langgraph/persistence) | Checkpointer для thread state, store для cross-thread memory, replay/debug | Ещё один graph runtime может дублировать task journal и native harness |
| [Temporal](https://docs.temporal.io/durable-execution) | Replayable durable workflows, журнал завершённых шагов, recovery после worker/process/network failures; существует [официальный .NET SDK](https://docs.temporal.io/develop/dotnet) | Требуется отдельный Temporal Service и operational model; проверить реальную ценность на локальном single-machine workload |
| [Microsoft Agent Framework Durable Task](https://learn.microsoft.com/en-us/agent-framework/hosting/durable-extension) | Durable workflows для C# и Python; checkpoint и восстановление после рестарта; GA объявлена в ноябре 2026 | Агентный framework может начать владеть внутренними сессиями/оркестрацией вместо нативных harnesses; не принимать до same-task bake-off |
| [Restate](https://docs.restate.dev/) | Durable execution, object-like state, reliable calls/messages между services/agents | Сильный концептуальный comparator; текущий публичный quickstart ориентирован на TS/Java/Python/Go, не очевидная замена .NET kernel |

Особенно полезен урок Magentic-One: отдельный Task Ledger хранит общую постановку и план, а Progress Ledger — текущее состояние шагов и признаки зацикливания/застревания. Это близко к необходимой организации. Но в Marfagenez план и progress нужно хранить как WorkItems/events, а не полагаться на подсказку в естественном языке. [Magentic-One technical report](https://www.microsoft.com/en-us/research/publication/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks/).

AutoGen, несмотря на более чем 62k stars на момент снимка, в официальном репозитории отмечен как archived и больше не поддерживается Microsoft; README рекомендует Microsoft Agent Framework для новых проектов. Это хороший пример, почему stars не должны управлять выбором технологии. [AutoGen repository](https://github.com/microsoft/autogen).

**Моя рекомендация:** не внедрять второй большой orchestration framework прямо сейчас. Сначала довести собственную узкую task state machine, mailbox и workbench. Temporal .NET и Microsoft Durable Task — кандидаты для benchmark, если после измерения окажется, что своя durable execution инфраструктура становится bottleneck. Не создавать параллельный source of truth.

### 8.3. Code Intelligence

| Проект | Снимок stars | Сильная сторона | Предлагаемое применение |
|---|---:|---|---|
| [Tree-sitter](https://github.com/tree-sitter/tree-sitter) | ~27.8k | Incremental parsing, syntax trees, устойчивость при неполном/ошибочном тексте | Syntax substrate для нескольких языков; не принимать syntax edges за compiler semantics |
| [SCIP](https://github.com/scip-code/scip) | — | Формат semantic code index и cross-language interchange | Импорт/экспорт compiler-backed definitions/references |
| [Codebase Memory MCP](https://github.com/DeusData/codebase-memory-mcp) | ~50.3k | Code/docs/infrastructure graph, change-aware navigation, MCP | Feature reference и независимый benchmark |
| [CodeGraph-Rust](https://github.com/sunerpy/codegraph-rust) | ~31 | Tree-sitter + SQLite/FTS5 + graph + calls/impact/path + MCP | Небольшой native comparator на одинаковом corpus |
| [CodeGraph](https://github.com/crowbett/codegraph) | — | `callers`, `callees`, `impact`, `path`, confidence tiers | Проверить точность call graph/impact как отдельную альтернативу |

Tree-sitter специально разработан для incremental parsing и может обновлять дерево после изменения части файла. Это полезно для быстрой навигации и dirty-tree awareness, но Tree-sitter сам по себе не знает всей семантики Roslyn/MSBuild или Python runtime. [Tree-sitter docs](https://tree-sitter.github.io/tree-sitter/).

SCIP полезен как interchange format, потому что позволяет объединять индексаторы разной точности — от compiler-backed до syntax-directed; это не магический общий компилятор. [SCIP schema](https://github.com/scip-code/scip/blob/main/scip.proto).

**Решение:** оставить собственную Marfagenez-owned нормализованную модель, API, snapshot/freshness/provenance и authorization. Не писать все parser/resolver с нуля. Использовать:
- Roslyn для C#;
- CPython AST для Python;
- PowerShell AST для PowerShell;
- Lean compiler/LSP environment для Lean declarations/imports/assumptions;
- Tree-sitter для быстрого структурного fallback;
- SCIP как interchange там, где есть качественный compiler index.

Сравнивать CodeGraph-Rust и Codebase Memory на одном и том же frozen репозитории/fixture, с собственными gold edges и precision/recall. Не переносить в production целое приложение до проверки каждого файла, лицензии грамматики, runtime dependencies и Windows build.

### 8.4. Межагентная топология — исследовательский сигнал

Появились очень свежие работы о том, что выбор того, кто с кем говорит, сам по себе является задачей оптимизации.

- **ACTS (2026 preprint)** изучает role-aware, адаптивную коммуникационную топологию. Авторы сообщают улучшение качества и сокращение token overhead на своих наборах; результаты пока следует считать исследовательским сигналом, а не универсальным законом. [Paper](https://arxiv.org/abs/2610.25851)
- **DecArena (2026 preprint)** изучает децентрализованное сотрудничество, где агенты знают только локальное окружение и должны находить удалённые ресурсы/коллег. Авторы показывают, что современные агенты часто плохо находят такие ресурсы без явных механизмов harness. [Paper](https://arxiv.org/abs/2611.15521)
- **Magentic-One (2024)** демонстрирует небольшой orchestrator-led team и task/progress ledger, но также описывает ошибки и ограничения, не утверждая, что multi-agent автоматически лучше single-agent. [Paper](https://www.microsoft.com/en-us/research/publication/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks/).

Отсюда следует: не нужно всем агентам постоянно общаться со всеми. Kernel должен маршрутизировать сообщения по роли/capability/work dependency. Main получает глобальную картину; worker получает только локальный контекст и нужных соседей. Параллельный запуск имеет смысл, только если dependency graph действительно разрешает независимую работу, а качество/скорость превосходят стоимость контекста, handoff и review.

---

## 9. Что я бы изменил в текущей архитектуре

### 9.1. Сохранить

1. Windows 11 x64 native как единственную целевую платформу — это принятое ограничение.
2. .NET 10 как внешний control plane, не agent runtime.
3. Native harnesses и thin adapters.
4. SQLite как локальный authority boundary и CAS для immutable bytes.
5. Broker, capability grants, leases, idempotency, audit и fail-closed semantics.
6. Отдельные кодовую карту и scientific knowledge graph.
7. Принцип UNKNOWN вместо ложного PASS.
8. Пиннинг harness executable/profile/config/model/provider/tool versions.
9. Отделение native session memory от общей памяти системы.
10. Отдельные статусы для формальной валидности, вычислительного результата и эмпирического подтверждения.

### 9.2. Изменить приоритет

Сейчас много усилий направлено на сложную Windows security-инфраструктуру, но главная ценность среды для агента ещё не доступна как единый tool surface.

Я бы на ближайшем этапе делал не ещё одну самостоятельную security-пробу, а **сквозную вертикаль рабочего места на mock harness + одном настоящем harness в строго ограниченном профиле**. Это не означает включить unattended/untrusted execution до H4. Внешний tool surface можно подключать поэтапно: сначала read-only и безопасные диагностические операции, а write/execute capabilities остаются закрытыми до нужных gate.

Критерий первой вертикали: новый пустой Main запускается, проходит ACP/App Server session lifecycle, вызывает bootstrap, видит назначенную задачу, читает allowlisted evidence/code map, записывает checkpoint, а после остановки/перезапуска восстанавливает то же состояние из журнала. Затем один worker получает typed handoff и отправляет ответ в durable inbox. Это проверяет именно твою исходную идею.

### 9.3. Пересмотреть фиксированные роли

Вместо того чтобы зашивать единственную роль каждого типа в архитектуру, сделать:
- role profiles в registry;
- capabilities, необходимые для роли;
- work-item requirements;
- назначение harness по измеренной совместимости;
- динамический пул исполнителей в пределах task policy.

Пять агентов можно оставить начальным operational cap. Но роль должна быть профилем работы, а не вечной идентичностью агента. Один и тот же harness/runtime может работать в роли математического формализатора в одной задаче и reviewer в другой — при другой capability grant.

### 9.4. Отделить process persistence от agent persistence

Необязательно держать одни и те же четыре процесса живыми неделями. Долговечными должны быть роли, WorkItems, сообщения, artifacts и state. Процесс/сессия могут быть перезапущены.

Если native harness умеет resume/load — используем это как оптимизацию. Если не умеет — создаём новую session и восстанавливаем её через bootstrap + ContextBundle. Система должна проходить cold start даже при полностью потерянной native session history.

### 9.5. Не делать в ближайшее время

- Не переписывать native harnesses и не создавать свой model/agent loop.
- Не внедрять AutoGen как новый центр системы.
- Не переносить весь Marfagenez на LangGraph.
- Не внедрять Temporal, Restate или MAF Durable Task без same-task benchmark и отдельного решения о дополнительном runtime/service.
- Не добавлять vector database только потому, что это популярно.
- Не строить большую человеческую GUI-панель: пользователь работает с Main; агентам нужен API/workbench. Для оператора достаточно CLI и машинной observability.
- Не превращать каждый новый контекст/вопрос в source-code commit. Состояние работы — записи и события, политика — версионируемый код.
- Не передавать агентам весь проект целиком, если можно выдать точный graph slice и artifact locators.

---

## 10. Математическая ось и научный контур

Я согласен с твоей логикой: эксперименты и литература должны обслуживать математическую модель, а не превращаться в отдельную бесконечную текстовую библиотеку.

Для этого нужен первый класс данных — **MathObject**.

### 10.1. Предлагаемая сущность MathObject

Минимальные поля:

| Поле | Смысл |
|---|---|
| `math_object_id` | Неизменяемая идентичность объекта |
| `kind` | Definition, quantity, relation, equation, operator, theorem, model, conjecture, counterexample |
| `canonical_form` | Нормализованное математическое выражение/представление |
| `symbols` | Символы, типы, размерности, единицы и домены |
| `assumptions` | Явные предпосылки и ограничения |
| `derivation_refs` | Происхождение и последовательность вывода |
| `lean_ref` | Файл/declaration/toolchain hash, если есть formal proof |
| `computation_refs` | Код, численный solver, protocol, environment и output |
| `evidence_refs` | Источники, данные, page/line/table locators |
| `applicability` | Среда, масштаб, граничные условия и область применимости |
| `mapping_hypotheses` | Отображение в другие среды и competing mappings |
| `counterexamples` | Контрпримеры и условия опровержения |
| `maturity` | Идея / formalized / computed / empirically supported / proved under assumptions / independently transferred |
| `review` | Независимая проверка и замечания |

Статусы нельзя схлопывать. Например:
- Lean proof подтверждает theorem при заданных assumptions;
- вычислительный результат подтверждает конкретный calculation;
- эмпирический источник поддерживает связь при описанных условиях;
- ни один из этих статусов автоматически не подтверждает универсальный перенос.

### 10.2. Как связать источники с математикой

Путь должен быть явным:

`Source → immutable source snapshot → extracted evidence → Claim → MathObject → derivation/proof/model → discriminating prediction → experiment → result → independent review`.

Каждый переход имеет provenance и статус. Никакой LLM summary не заменяет исходный page/line/table locator. Никакой результат парсера не превращает цитату в подтверждённый claim автоматически.

### 10.3. Разделить три карты

1. **Code graph:** где находится код, какие символы/файлы связаны, что затронет изменение.
2. **Scientific evidence graph:** какие источники, claims, observations и protocols поддерживают/оспаривают утверждение.
3. **Mathematical graph:** какие определения, предпосылки, теоремы, формулы, выводы и mappings связаны.

Они должны соединяться typed references, но не сливаться в одну графовую таблицу без семантики. Code graph не знает научной истинности; citation graph не знает математического доказательства; Lean dependency graph не знает эмпирической адекватности.

### 10.4. Математический агент как первый полноценный specialist

Когда инфраструктурная DoD закрыта, первый scientific vertical разумно делать не «большую команду исследователей», а полноценный цикл одного математического объекта:

1. Найти относящиеся к вопросу источники.
2. Извлечь факты с точными локаторами и единицами.
3. Разобрать противоречия и competing claims.
4. Определить переменные, domain, assumptions и размерности.
5. Сформулировать MathObject.
6. Проверить внутреннюю непротиворечивость и non-vacuity, где применимо.
7. Формализовать в Lean и/или вычислительной модели.
8. Получить независимый mathematical review.
9. Вывести различающие предсказания.
10. Только после этого передать задачу экспериментатору.

Это совпадает с твоим infrastructure-first решением: до общего Infrastructure DoD не запускать новые содержательные эксперименты. Инфраструктурные synthetic fixtures, parser benchmarks, crash tests и security probes остаются допустимыми.

---

## 11. План реализации с максимальным impact/effort

Это не предложение переписать всё. Это последовательность вертикальных доказательств. Каждый этап должен оставлять систему запускаемой и сохранять уже принятую доказательность.

### Phase 0 — зафиксировать контракт рабочего места

Создать и согласовать:
- `spec/AGENT-WORKSPACE-CONTRACT.md`;
- `spec/AGENT-MESSAGE-CONTRACT.md`;
- versioned JSON schemas;
- role/capability registry;
- bootstrap/context bundle manifest;
- state transition model;
- message delivery/ack/replay semantics.

Не менять kernel в ходе каждой задачи. Policy version и task data разделены.

**Acceptance:** контракт покрывает Main, worker, cold start, сообщение, handoff, claim conflict, revocation и artifact reference.

### Phase 1 — завершить один настоящий Agent Workbench vertical slice

1. Довести staging + named-pipe endpoint + pending/active lifecycle до полностью автоматического пути в supervisor.
2. Зарегистрировать gateway в ACP `mcpServers` для одного проверенного harness.
3. Выполнить реальный session/new → prompt → MCP tools/call → event stream → cancellation → clean stop.
4. Начать с `workspace.bootstrap`, `task.describe`, `evidence.read`, `task.checkpoint.append`.
5. Держать write/execute и unattended capabilities закрытыми до соответствующих H4 gates.
6. Зафиксировать точный executable hash, provider/profile config, runner image и event visibility.

**Acceptance:** не mock-only. Один настоящий harness умеет получить рабочее положение через MCP и сохранить checkpoint.

### Phase 2 — durable team communication и task ownership

1. Добавить mailbox и delivery ledger.
2. Ввести типизированные message envelopes.
3. Сделать agent directory/role profiles.
4. Добавить claim/release/handoff для WorkItems и FileClaims.
5. Добавить review request/result и artifact refs.
6. Реализовать retry/ack/replay без дублей.
7. Привязать сообщение/WorkItem к trusted agent session lease.
8. Добавить тесты offline recipient, duplicate request, concurrent claim и revoke.

**Acceptance:** Main отправляет запрос worker; worker получает его после рестарта; передаёт артефакт и ownership; Main проверяет result; история доступна без чата.

### Phase 3 — Context Compiler / cold-start recovery

1. Построить deterministic ContextBundle builder.
2. Использовать task state + graph slices + message inbox + evidence locators.
3. Сделать delta cursor и invalidation.
4. Записывать ContextBundle manifest/digest и truncation/exclusion reasons.
5. Сравнить long-context, static instructions, RAG и generated context.
6. Провести 10× deterministic replay одной frozen задачи.
7. Провести cold-start test на новой session и новом harness.

**Acceptance:** новая модель/harness/session продолжает задачу без transcript; правильность ориентации и качество не хуже baseline, а стоимость ниже или обоснованно лучше.

### Phase 4 — Code Intelligence как нативный инструмент Main

1. Интегрировать Code MCP через Broker, а не обходным отдельным соединением.
2. Добавить snapshot freshness check и dirty-tree digest.
3. Добавить `code.search`, `code.definition`, `code.callers`, `code.callees`, `code.trace`, `code.impact`.
4. Ввести Tree-sitter syntax index и отдельные semantic adapters.
5. Добавить C#, Python, PowerShell, Lean coverage постепенно.
6. Сравнить codegraph-rust и Codebase Memory на одинаковых gold fixtures.
7. Отдельно проверять precision/recall и ложные «нет зависимости» на неизвестном покрытии.

**Acceptance:** Main может увидеть изменённый символ, зависимости и вероятный impact без повторного чтения всего репозитория; каждый ответ содержит snapshot/freshness/coverage.

### Phase 5 — Mathematical Workbench readiness

1. Добавить MathObject/Claim/Assumption/Derivation/Proof/Review schemas.
2. Зафиксировать Lean toolchain и воспроизводимый Windows build.
3. Связать Lean declarations и imports с MathObjects.
4. Добавить dimensional/unit metadata.
5. Связать source/evidence/protocol/result IDs.
6. Поддержать counterexample и non-vacuity artifacts.
7. Создать neutral synthetic end-to-end fixture.

**Acceptance:** synthetic MathObject проходит путь от определения до Lean check, независимого review и durable artifact без использования незавершённой научной гипотезы.

### Phase 6 — H4 и operational recovery

Продолжать H4 по полному threat model: ACL, AppContainer/LPAC, network positive controls, handle-relative opens, reparse/hardlink/ADS/TOCTOU, Job Object descendants/breakaway/resource pressure, pipe peer authentication, cancellation, crash recovery и disk/corruption cases.

Сохранять текущее правило: timeout не является доказательством запрета сети; process tree control не является security boundary; Job Object не является sandbox; хеш-связанный журнал tamper-evident, но не tamper-proof против полного переписывания базы.

**Acceptance:** ни один unattended/untrusted harness не запускается до полного применимого H4 acceptance и независимой проверки.

### Phase 7 — сквозной Infrastructure DoD

На чистом Windows worker:
- pinned manifests;
- один настоящий native harness;
- Main + workers;
- bootstrap;
- typed mailbox/handoff;
- code and math navigation;
- ContextBundle;
- artifacts/evidence;
- independent review;
- process kill/restart;
- restoration без истории чата;
- security gates;
- full audit trail.

Только после этого — substantive mathematics и затем новые scientific/compute experiments.

---

## 12. Обязательные экспериментальные метрики для самой инфраструктуры

Измерять нужно не «сколько агентов запущено» и не «сколько файлов написано». Нужны показатели полезности организации.

| Метрика | Как измерять | Что показывает |
|---|---|---|
| Cold-start orientation | Новый session отвечает на frozen questions о задаче, состоянии, следующем действии и ограничениях | Восстанавливаемость контекста |
| State reconstruction accuracy | Сравнить восстановленный state с sealed task truth после kill/restart | Надёжность durable state |
| Handoff correctness | Доставка, ack, owner transition, artifact refs, duplicate replay | Работает ли межагентная координация |
| Lost-message rate | Число сообщений, не найденных после disconnect/restart | Надёжность inbox/outbox |
| Duplicate-work rate | Повторное выполнение одного WorkItem без причины | Эффективность ownership |
| Claim conflict rate | Конкурирующие записи и failed CAS transitions | Контроль совместной работы |
| Code-map precision/recall | Сравнить найденные edges с compiler/gold fixtures | Насколько карта полезна |
| Stale-index detection | Изменить source after indexing и проверить response status | Не использует ли агент старые данные |
| Math provenance completeness | Доля формул/claims с assumptions, source locators, proof/computation refs | Полнота математического контура |
| Context size per accepted artifact | Токены/байты, затраченные на один принятый результат | Экономика контекста |
| Cache economics | Cached/uncached input, hit rate, cache write, cost, latency | Эффект prompt caching |
| Coordination overhead | Messages + tool calls + tokens на один принятый результат | Не становится ли team дороже/хуже одного агента |
| Review yield | Найденные review defects и доля ложных замечаний | Польза независимой проверки |
| Recovery time/correctness | Время и точность восстановления после разных failpoints | Долговечность внешнего state |

Каждую multi-agent задачу нужно сравнивать с single-agent baseline на одинаковой задаче, модели, бюджете и критерии приёмки. Добавление агента оправдано только тогда, когда дополнительный результат превышает стоимость координации и review.

---

## 13. Как выйти за пределы уже готовых человеческих решений

Я не стал бы утверждать, что до Marfagenez никто не строил multi-agent research systems или agent workbenches. Это было бы неверно: существуют ACP, MCP, A2A, Magentic-One, LangGraph, OpenHands, task ledgers, durable execution, code intelligence, formal proof systems и исследования agent memory.

Но я не нашёл стандартного готового проекта, который одновременно и в одном согласованном контуре решает именно эту комбинацию:

1. человек говорит только с одним Main;
2. Main и workers остаются внутри своих независимых native harnesses;
3. каждый агент получает собственный role-scoped workspace;
4. durable task ownership, messages, handoff и provenance принадлежат внешнему ядру;
5. контекст компилируется из актуального состояния, а не передаётся как растущий набор инструкций;
6. code map, mathematical graph и evidence graph связаны, но семантически разделены;
7. научная система ориентирована на переносимые mathematical objects;
8. всё это изначально ограничено Windows-native process/security model;
9. вся работа восстанавливается после потери конкретной модели, сессии или процесса.

Это не доказательство уникальности во всём мире. Это оценка изученного набора источников. Новизна здесь вероятнее всего не в одном протоколе, а в **синтезе этих границ и в том, что состояние организации полностью вынесено из памяти агентов в проверяемую машину**.

### 13.1. Принципы, выведенные из задачи, а не из названий продуктов

1. **Agent process is disposable.** Процесс может исчезнуть; работа должна сохраниться.
2. **Identity is not memory.** Агент ID и role profile не требуют сохранения старого чата.
3. **Task state is executable.** План и владение — typed state transitions, а не только текстовые инструкции.
4. **Messages are durable records.** Важное сообщение сохраняется, подтверждается и может быть получено после reconnect.
5. **Artifacts are separate from messages.** Результат — immutable artifact с provenance.
6. **Context is a compiled view.** Агент получает ровно нужную часть состояния.
7. **Authority is external.** Роль и prompt не дают права на действие.
8. **Unknown remains unknown.** Недостающая карта не равна отсутствию зависимости.
9. **Graphs have different meanings.** Code, scientific evidence and mathematics не смешиваются.
10. **Cache is an optimization, not memory.** Cache hit не является гарантией восстановления.
11. **Parallelism must pay for itself.** Несколько агентов оправданы измеримым выигрышем, а не красивой схемой.
12. **Native harnesses remain replaceable.** Внутренние runtime APIs не должны становиться общей долговременной зависимостью системы.

Из этого и складывается архитектура, которую можно переносить на любые harnesses и модели: не потому, что все агенты одинаковы, а потому что внешний task/workspace protocol одинаково описывает задачу, authority, коммуникацию, артефакты и проверку.

---

## 14. Конечная рекомендация

**Не переделывать платформу. Переделать приоритет и закончить недостающий слой.**

Самая важная следующая разработка — не новая база, не новый agent framework и не большая панель. Это последовательность:

1. завершённый production MCP gateway для одного настоящего harness;
2. `workspace.bootstrap` — мгновенная ориентация нового агента;
3. durable mailbox + typed message + handoff;
4. WorkItem DAG + leases/file claims;
5. Context Compiler + cold-start replay;
6. Code Intelligence в том же brokered workspace;
7. MathObject workbench и Lean vertical;
8. закрытие H4 и общего Infrastructure DoD.

Только после этого начинать содержательную математическую работу, а затем экспериментальную.

**Главный критерий готовности:** новый Main или worker должен стартовать с пустой собственной памятью и, не спрашивая человека, получить из системы точное рабочее положение, понять, что ему разрешено, связаться с нужным коллегой, выполнить назначенную часть, передать проверяемый результат и после полного рестарта продолжить без потери истины.

Это и будет настоящая агентная среда, которую ты описываешь. Всё остальное — её инфраструктурные детали.

---

## Источники и ориентиры

### Текущий репозиторий

- [Audited master commit](https://github.com/mak777uh/marfagenez/commit/5d8b306e4a270069129009051b80b32e2fd48327)
- [Architecture plan](../ARCHITECTURE-PLAN.md)
- [Native harness ADR](../ADR/0002-native-agent-harnesses.md)
- [Owned Code Intelligence ADR](../ADR/0004-owned-code-intelligence.md)
- [Harness registry](../harness/registry.json)
- [Broker MCP Gateway contract](../spec/BROKER-MCP-GATEWAY-CONTRACT.md)
- [Harness supervisor contract](../spec/HARNESS-SUPERVISOR-CONTRACT.md)
- [Task contract](../spec/TASK-CONTRACT.md)
- [Code Intelligence contract](../spec/CODE-INTELLIGENCE-CONTRACT.md)
- [Baseline](../BASELINE.md)
- [Windows CI run](https://github.com/mak777uh/marfagenez/actions/runs/51516834097)

### Protocols and agent runtimes

- [ACP v1 overview](https://agentclientprotocol.com/protocol/v1/overview)
- [Codex App Server](https://learn.chatgpt.com/docs/app-server)
- [MCP Tasks overview](https://tasks.extensions.modelcontextprotocol.io/)
- [MCP Tasks specification](https://tasks.extensions.modelcontextprotocol.io/specification/2026-07-28/tasks)
- [A2A specification](https://a2a-protocol.org/latest/specification/)
- [A2A GitHub](https://github.com/a2aproject/A2A)
- [DeepSeek Harness architecture](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/architecture.md)
- [Goose — app over ACP](https://goose-docs.ai/docs/oi-kit/acp/)
- [OpenHands typed event architecture](https://github.com/OpenHands/docs/blob/main/sdk/arch/events.mdx)
- [Magentic-One paper](https://www.microsoft.com/en-us/research/publication/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks/)

### Workflows, durability and memory

- [Temporal Durable Execution](https://docs.temporal.io/durable-execution)
- [Temporal .NET SDK](https://docs.temporal.io/develop/dotnet)
- [Microsoft Agent Framework Durable Extension](https://learn.microsoft.com/en-us/agent-framework/hosting/durable-extension)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [Restate documentation](https://docs.restate.dev/)
- [MemoryAgentBench (2025)](https://arxiv.org/abs/2507.05257)
- [LongMemEval (2024)](https://arxiv.org/abs/2410.10813)
- [LongMemEval-V2 (2026)](https://arxiv.org/abs/2605.12493)
- [EvoMemBench (2026)](https://arxiv.org/abs/2605.18421)
- [ACTS: Role-aware communication topology (2026 preprint)](https://arxiv.org/abs/2610.25851)
- [DecArena: Decentralized multi-agent collaboration (2026 preprint)](https://arxiv.org/abs/2611.15521)

### Code Intelligence

- [Tree-sitter](https://tree-sitter.github.io/tree-sitter/)
- [SCIP format](https://github.com/scip-code/scip)
- [Codebase Memory MCP](https://github.com/DeusData/codebase-memory-mcp)
- [CodeGraph-Rust](https://github.com/sunerpy/codegraph-rust)
- [CodeGraph](https://github.com/crowbett/codegraph)

### Context caching and storage

- [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- [Anthropic prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [SQLite Write-Ahead Logging](https://sqlite.org/wal.html)

---

**Аудит read-only:** этот документ не меняет политику, существующие статусы доказательств, scientific backlog, security gates или канонический Architecture Plan. Все предложения в нём требуют отдельных спецификаций и acceptance tests до реализации.
