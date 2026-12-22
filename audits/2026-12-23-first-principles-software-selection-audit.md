# Внешний независимый аудит: выбор оптимального software stack с первых принципов

**ID:** EXT-AUDIT-SOFTWARE-001  
**Дата постановки:** 2026-12-23  
**Репозиторий:** https://github.com/mak777uh/marfagenez  
**Зафиксированная версия для аудита:** 58e59a0beb4ea2293547c51275039ca853e96e5e  
**Целевая среда:** Windows 11 x64, native only  
**Тип задания:** независимое исследование и архитектурный аудит; не реализация

---

## 1. Задача аудитора

Нужно выбрать оптимальный набор существующего программного обеспечения, библиотек, сервисов и исследовательских инструментов для новой Marfagenez Research System.

Не нужно защищать уже записанные технологические решения. Их следует рассматривать как текущие гипотезы, которые можно подтвердить, заменить или сузить. Но пользовательское решение о платформе уже принято и не является предметом повторного голосования:

> Новая система разрабатывается и работает только на Windows 11 x64 native. WSL/WSL2, Linux VM, Linux-контейнеры, Docker Desktop Linux backend, bash/POSIX runtime, Linux CI и параллельная поддержка второй ОС не используются. Возможный перенос в другую среду когда-нибудь в будущем будет отдельным проектом.

Основной вопрос:

**Какие существующие инструменты и комбинации инструментов дадут наибольшую научную, математическую и практическую производительность при минимальной архитектурной сложности, техническом долге, стоимости сопровождения и риске ошибочных выводов?**

Исследовать не только GitHub и популярные репозитории, но также научные публикации, систематические обзоры, технические отчёты, официальную документацию и реальные benchmark-результаты. Популярность — сигнал для поиска, но не критерий оптимальности.

Для каждой применимой функциональной позиции представить двух финалистов: предпочтительный инструмент и лучший запасной вариант. Если нет двух достойных вариантов, не заполнять список искусственно: показать реальный пробел и объяснить, что лучше написать минимально самостоятельно.

---

## 2. Контекст: какую систему мы строим

Это не обычный чат-бот, IDE-агент, менеджер экспериментов, база статей или multi-agent framework. Мы строим автономную исследовательскую организацию, которая связывает фундаментальную науку, математику, эмпирическую проверку, практические задачи и исследование собственного развития.

### 2.1. Фундаментальная научная цель — L1–L4

Канонический источник: marfagenez1/GOAL.md. Его нужно прочитать целиком и использовать как источник истины. Не переопределять принятые статусы и отрицательные результаты.

- **L1 — поддержание:** какие условия позволяют организации поддерживать себя в потоке, обмениваться веществом/энергией/ресурсами и восстанавливать условия собственного существования.
- **L2 — воспроизводство:** какие условия позволяют произвести другую организацию из наследуемого описания и оплатить её сборку.
- **L3 — эволюция организации:** когда наследуемые различия становятся причиной устойчивых различий организации через механизм отбора.
- **L4 — открытая эволюция:** когда система способна порождать новые способы организации и поддерживать дальнейшее новообразование.

Искомое понимание не должно ограничиваться клетками или заранее выбранной аналогией. Мы пытаемся найти переносимые принципы организации, существования, воспроизводства, отбора и открытой эволюции на разных уровнях.

### 2.2. Математическая ось — центральная

Математика не должна быть приложением к текстовой базе знаний. Она должна связывать результаты и обеспечивать перенос между разными областями и моделями.

Система должна уметь хранить, связывать и развивать:
- определения, переменные, величины и единицы;
- отношения, ограничения, динамику и операторы;
- предпосылки, выводы и цепочки derivation;
- формальные доказательства и контрпримеры;
- вычислительные реализации и численные проверки;
- эмпирические основания, данные, условия эксперимента и границы применимости;
- альтернативные формализации и расхождения;
- открытые вопросы и различающие предсказания.

Нельзя смешивать формальную валидность, эмпирическую адекватность и причинную роль. У теоремы должны быть явные assumptions и свидетельство непустоты предпосылок (non-vacuity witness), когда это применимо.

### 2.3. Практические контуры разделены

**P-harness — полезность самой исследовательской системы.** Проверять на реальных задачах, например поиске информации, извлечении доказательств, сжатии, retrieval, реконструкции контекста, программировании, автоматизации и решении новых задач. Измерять реальный результат, стоимость, воспроизводимость и перенос на новые задачи. Практический выигрыш сам по себе не доказывает L1–L4.

**P-world — полезность моделируемой организации/агента во внешнем мире.** Проверять способность самой организации действовать, поддерживать себя, использовать ресурсы, адаптироваться и решать реальные задачи. Это не то же самое, что способность исследовательского harness выполнять задачи.

Claims, данные, метрики, threat models и evaluator для P-harness и P-world должны оставаться раздельными.

### 2.4. Эволюция самой исследовательской системы — ось E

Система должна постепенно научиться улучшать собственные методы и инструменты. Но «самоулучшение» не равно изменению файлов или росту числа агентов.

Требуются:
- durable изменения, переживающие рестарт и cold start;
- сравнение до/после на зафиксированных задачах;
- held-out перенос на новые задачи;
- полный учёт стоимости;
- сохранение критических инвариантов;
- независимая оценка;
- возможность rollback;
- проверка, что улучшение не является субсидией владельца, leakage evaluator или Goodhart-эффектом.

Изменение системы должно оцениваться по причинным последствиям: что оно меняет, какие взаимодействия создаёт, что ломает, при каких условиях переносится и какую цену добавляет.

### 2.5. Исходная операционная модель

Сначала один устойчивый научный цикл и математический агент как первая полноценная компетенция. Точечный литературный поиск доступен с первого дня; широкая литературная роль запускается после появления рабочего математического каркаса. Малые диагностические вычисления доступны рано, если они theory-gated и безопасны. Крупный экспериментатор и сложная multi-agent организация добавляются позже — когда для них есть доказанная необходимость.

Целевая операционная автономность — работа неделями без постоянных prompt владельца в пределах заранее утверждённых полномочий, budgets и stop conditions. Отсутствие владельца не должно останавливать анализ, диагностику, планирование, разрешённые локальные изменения, эксперименты, проверку и сохранение результатов. Но автономность не означает право на необратимые внешние действия или самоповышение статуса критических научных claims.

---

## 3. Что уже решено и что можно пересматривать

### 3.1. Не пересматривать без отдельного решения владельца

1. **Только Windows 11 x64 native.** Никаких Linux/WSL targets, Linux containers или cross-platform CI.
2. Старое дерево сохранено в marfagenez1/ как immutable snapshot. Оно — источник данных и опыта, а не активная архитектура.
3. Новый runtime не должен зависеть от старого lab/, control plane, legacy databases, старых gates и старых shell-entrypoints.
4. Научная цель L1–L4 не меняется.
5. P-harness, P-world и E — разные контуры.
6. PASS / FAIL / UNKNOWN / VOID / NOT_APPLICABLE — разные outcomes. UNKNOWN не может превращаться в PASS из-за отсутствия ошибки; VOID не является отрицательным результатом.
7. Импорт исторического результата не повышает его доказательный статус.
8. Не запускать подтверждающий эксперимент, если теория делает его void-by-construction, состояния не наблюдаемы или условия viability недостижимы.
9. Никакой инструмент не должен получать права только потому, что он находится в контексте или является «агентом с ролью».
10. Новая система должна быть минимальной по архитектуре, но достаточной для реальной автономной научной работы.

### 3.2. Текущие технические решения — ОБЯЗАТЕЛЬНО проверить независимо

Сейчас записаны следующие кандидаты, но они **не священны**:

- PowerShell 7 + run.ps1 — системная оболочка и entrypoint.
- C# / .NET 10 LTS — управляющее ядро, task lifecycle, permissions, process orchestration и recovery.
- CPython 3.14 — научные workers, статистика, симуляции и инструменты анализа.
- Lean 4 + mathlib — формальная математика.
- SQLite — authoritative task state, metadata, event/provenance indexes.
- Content-addressed filesystem store (CAS) — raw/derived artifacts.
- JSONL — append-only ledgers.
- Windows Job Objects — process-tree lifecycle и ограничения ресурсов.
- NTFS ACL / отдельная worker identity / capability broker — безопасность и границы доступа.
- PyTorch/CUDA/CuPy — только optional per-task GPU profile; не обязательный слой ядра.
- Rust — не выбран для управляющего ядра; допускается как узкий измеренный hotspot после профилирования.

Вопрос аудитора не «как обосновать этот стек», а «какой стек даст лучший результат именно для наших задач, и подтверждают ли это независимые данные?».

Можно рекомендовать заменить, например, .NET на другой Windows-native runtime, SQLite на другую модель хранения или Python-экосистему на гибрид. Но каждую замену надо обосновать конкретным workload, стоимостью миграции и доказанным выигрышем.

---

## 4. Среда и ограничения

### 4.1. Целевая машина

Известный профиль для оценки:
- Windows 11 x64;
- NVIDIA RTX 3070 Laptop GPU, 8 GB VRAM;
- 32 GB RAM;
- ноутбук, не серверный кластер.

Эти значения — исходный ориентир. Попросить владельца перепроверить актуальную конфигурацию перед реальными установками и benchmark. Не строить обязательный runtime вокруг GPU. Большая часть orchestration, state management, evidence retrieval, Lean и обычных научных вычислений должна работать без GPU. VRAM — дефицитный совместно используемый ресурс.

Свободное место на диске не зафиксировано как постоянное значение: измерить его перед любым экспериментом. Не предлагать массивные toolchains, большие контейнерные образы или несколько дублирующих Python distributions без ясной пользы.

### 4.2. Жёсткие системные границы

- Windows-native installation and execution; проверять реальные Windows wheels, installers, services, filesystem/process semantics.
- Не полагаться на то, что «у проекта есть Windows CI», если документация требует Linux service/container.
- Не использовать WSL как shortcut для установки инструмента.
- Не принимать инструмент, для которого единственный воспроизводимый deployment — Linux container.
- Не предполагать, что Docker/Podman автоматически допустимы: Linux backend исключён. Native Windows containers тоже должны доказывать преимущество и совместимость.
- Не хранить authoritative SQLite/CAS state в OneDrive, сетевой папке или синхронизируемом каталоге.
- Не отключать Defender и не предлагать широкие antivirus exclusions ради benchmark.
- Секреты и API tokens не должны попадать в репозиторий, логи, context bundles или experiment artifacts.
- Предпочитать локально проверяемые, экспортируемые и воспроизводимые артефакты. Сетевые сервисы допустимы как внешние источники или model providers, но не должны без необходимости становиться единственным местом хранения знания.
- Лицензия должна позволять предполагаемое использование; отдельно отметить copyleft, source-available, non-commercial и hosted-only ограничения.

---

## 5. Метод исследования: идти от функций, а не от знакомых названий

### Этап A — реконструкция требований

Сначала изучить текущие root-файлы новой системы и релевантные документы архива:
- README.md, AGENTS.md, KERNEL.md, ARCHITECTURE-PLAN.md;
- ADR/0001-platform.md, spec/BOUNDARIES.md, spec/TASK-CONTRACT.md, spec/OUTCOME-TAXONOMY.md;
- environment-manifest.json, BASELINE.md;
- канонический marfagenez1/GOAL.md;
- научные frontier-артефакты T1–T7, NEW-THEOREMS-2026-12-21.md, CascadeCeiling.lean, ATLAS.md, FINDING-2218.md, FINDING-2219.md;
- case cards / source data только по реально нужным вопросам.

Не читать тысячи файлов подряд ради количества. Сначала составить карту системы, понять задачи и определить минимальные функциональные контуры. Для спорных требований указать точный документ и локатор.

### Этап B — независимая декомпозиция

Построить функциональную схему от первых принципов:
- какие состояния должны существовать;
- какие события и переходы должны быть воспроизводимы;
- какие данные являются source-of-truth;
- какие решения принимает kernel, какие worker, какие evaluator;
- где проходит trust/capability boundary;
- где нужен долгоживущий state, а где достаточно immutable artifact;
- какие процессы должны быть изолированы;
- что должно работать при выключенном интернете;
- какие операции должны быть атомарными и восстанавливаемыми;
- где необходимы доказательства, а где достаточно эмпирического replay;
- какие функции обязательны сейчас, а какие нужны лишь на дальнейших этапах.

Не исходить из того, что для каждой функции нужен отдельный сервис или отдельный database. Один механизм может покрывать несколько функций; одна функция может требовать композицию инструментов.

### Этап C — исследование существующей экосистемы

Исследовать одновременно:

1. **GitHub:** зрелые и популярные open-source проекты, специализированные репозитории, официальные SDK, реально используемые инструменты. Собирать repository URL, license/SPDX, stars/forks (с датой), releases, дату последнего содержательного commit, число/возраст открытых issues, maintainers/contributors, Windows support evidence, install path, dependencies, API/extension points.
2. **Научные публикации:** первоисточники, систематические обзоры, benchmark papers, архитектурные статьи, reproducibility studies, security evaluations. Приоритет DOI/arXiv/официальным proceedings; не ограничиваться vendor blogs.
3. **Практический production experience:** issues, bug reports, migration reports, maintainer discussions, benchmark methodology, documented limitations. Community discussions могут служить сигналом опыта, но не заменяют технического подтверждения.
4. **Альтернативные классы решений:** commercial/open-core/hosted инструменты также допустимы, если они действительно лучше. Указать стоимость, lock-in и возможность экспорта. Не ограничиваться исключительно бесплатными проектами, но не скрывать recurring costs.

Не использовать GitHub stars как единственный или главный score. Высокая популярность иногда означает универсальность, а нам может быть нужен небольшой специализированный инструмент. Молодой проект может быть перспективным, но его maturity risk должен быть виден.

### Этап D — shortlist

На каждую функциональную позицию представить:
- **№1 — рекомендуемый выбор**;
- **№2 — лучший запасной вариант**.

В таблице обязательно указать:
- продукт/репозиторий и точный URL;
- upstream owner;
- license;
- официальный способ установки на Windows 11 x64;
- подтверждение native Windows support (ссылка на docs/CI/release);
- версия и дата проверки;
- GitHub signals (stars/forks, releases, last substantive commit, issue health) с датой получения;
- научные публикации/benchmark evidence, если существуют;
- сильные стороны именно для нашего workload;
- ограничения и типичные причины отказа;
- RAM/VRAM/disk footprint и стоимость, когда это имеет значение;
- API/SDK и путь интеграции;
- риск зависимости от внешнего сервиса;
- миграционные затраты и риск vendor/data lock-in;
- уверенность в выборе: high / medium / low.

Объяснить, почему №1 лучше №2 именно для нас, а не в абстрактном сравнении. Привести минимум одну реальную задачу/сценарий, на котором победитель даст преимущество.

Если нет двух зрелых Windows-native кандидатов — написать об этом честно, а не добавлять неподходящий инструмент ради заполнения таблицы.

---

## 6. Обязательные функциональные позиции для исследования

Это список областей, которые нужно исследовать. Он не означает, что каждая из них обязательно должна стать отдельной технологией в итоговой архитектуре.

### 6.1. Control Plane / system kernel

Сравнить Windows-native варианты для:
- центрального процесса, который владеет состоянием и политиками;
- task lifecycle, leases, ownership, scheduling и retries;
- capability checks и write boundary;
- приёма requests от пользователя и workers;
- исполнения команд, отмены и восстановления;
- долговременной автономной работы;
- расширения ядра без хаотичного plugin sprawl.

Ключевой вопрос: действительно ли C#/.NET 10 — лучший управляющий runtime? Сравнить с разумными конкурентами, включая Python-first и другие Windows-native варианты. Считать не только скорость разработки, но и correctness, process lifecycle, durability, typed contracts, долгосрочную поддержку, Windows API integration и цену обслуживания.

### 6.2. Durable workflow / job orchestration

Инструмент для задач, которые:
- могут длиться минуты, часы или дни;
- переживают restart/kill;
- имеют зависимости, retries, deadlines, budgets и cancellation;
- порождают дочерние задачи;
- могут быть возобновлены после cold start;
- не должны терять event/provenance history;
- могут исполняться одним worker сейчас и несколькими позже.

Разобрать, нужно ли отдельное workflow engine или достаточно собственной небольшой state machine поверх SQLite/.NET. Сравнить native Windows compatibility, локальный single-host режим, distributed mode как будущее, migration cost и failure semantics.

### 6.3. Agent runtime и управление ролями

Сравнить frameworks и подходы для:
- одного автономного агента;
- сменяемых ролей/perspectives;
- proposer / evaluator / reviewer separation;
- планирования и декомпозиции;
- handoff через типизированные artifacts, а не только transcript;
- tool calling и permission-aware execution;
- durable memory/task state;
- multi-agent orchestration на более позднем этапе.

Не предполагать, что самый популярный multi-agent framework нужен нам сейчас. Проверить, не лучше ли сначала маленький собственный agent loop, а готовый framework подключить только для доказанного bottleneck. Framework должен позволять ограничить права и сохранить проверяемую историю.

### 6.4. Model access / inference gateway

Нужно сопоставить:
- remote model providers через API;
- несколько независимых providers с fallback/routing;
- local inference на Windows + RTX 3070 Laptop 8 GB;
- structured output/tool calling;
- streaming/cancellation;
- cost/latency/token tracking;
- prompt/model version provenance;
- caching и replay тесты;
- privacy/data retention policies.

Рассмотреть hosted и local варианты отдельно. Не считать модельный gateway управляющим ядром. Проверить, как не привязывать task state, память и research artifacts к одному model provider.

### 6.5. Context Compiler, retrieval и agent memory

Нужны воспроизводимые контекстные bundles:
- stable kernel prefix;
- динамические evidence slices;
- provenance и trust labels;
- reactive retrieval;
- route-specific context;
- token/byte budget и truncation manifest;
- deterministic replay;
- leakage/firewall tests;
- cold-start reconstruction;
- оценка marginal benefit каждого блока контекста.

Сравнить:
- обычный text/SQL/full-text retrieval;
- hybrid search;
- embeddings/vector search;
- knowledge graph traversal;
- reranking;
- memory frameworks;
- собственный Context Compiler поверх базовых примитивов.

Важный вопрос: действительно ли нам нужна vector DB/graph DB на старте, или SQLite + FTS/structured tables + immutable artifacts дадут лучшее отношение результата к сложности? Не добавлять vector/graph storage по моде.

### 6.6. Source-of-truth database, event log и storage

Сравнить варианты для:
- task state и relational metadata;
- event sourcing / append-only journals;
- provenance graph;
- immutable artifact storage;
- content hashes и deduplication;
- concurrent readers + один writer;
- backup/restore;
- atomic commit между metadata и blob;
- quota, garbage collection, retention;
- Windows/NTFS locking, rename/replace, flush behavior.

Отдельно оценить SQLite (WAL, backup API, .NET provider), alternatives, embedded analytical DB и варианты object store. Различать operational DB и аналитические колоночные данные: возможно, им нужны разные инструменты. Не использовать сетевое/облачное хранилище как authoritative WAL database.

### 6.7. Scientific Python environment и dependency management

Сравнить варианты установки, pinning, lockfiles, reproducible environments, native Windows wheels, cache и multi-project workspaces. Учитывать, что Python — отдельный scientific worker, а не обязательно управляющее ядро.

Оценить toolchain для scientific stack (NumPy/SciPy/pandas или альтернативы, Polars, SymPy, Jupyter и т. п.) только в привязке к нужным workloads. Проверить реальный Windows install path и актуальную совместимость пакетов с Python 3.14.

Нужны отдельные оценки:
- минимальное научное окружение;
- optional GPU profile;
- тяжёлые optional dependencies;
- environment capture/reproduction.

### 6.8. Simulation, optimization и экспериментальный runner

Исследовать программное обеспечение для:
- воспроизводимых stochastic simulations;
- seed management;
- parameter sweeps;
- preregistration/protocol manifests;
- controls, sham, holdout;
- batch execution и cancellation;
- resource limits (CPU/RAM/VRAM/disk);
- small experiments на ноутбуке;
- больших серий в будущем;
- exact replay и raw output preservation.

Проверить Windows compatibility симуляторов, optimization frameworks, experiment schedulers и parallel execution tools. Не принимать distributed scheduler, если локальная нагрузка его не оправдывает. CUDA-aware scheduler должен считать VRAM общим ограниченным ресурсом.

### 6.9. Experiment tracking, provenance и scientific reproducibility

Инструменты для фиксации:
- protocol/version/hash;
- code/config/environment hashes;
- seeds и input data;
- raw output;
- metrics и failures;
- execution status отдельно от scientific outcome;
- reviewer record;
- exact replay command;
- cost vector;
- provenance links.

Сравнить experiment trackers, metadata stores, data/version-control tools и минимальную собственную схему. Учитывать, что экспериментальная история должна оставаться доступной локально и экспортируемой, а не растворяться в SaaS dashboard.

### 6.10. Literature discovery, source retrieval и citation workflow

Нужен контур поиска и проверки первоисточников:
- scholarly search и metadata APIs;
- DOI/PMID/arXiv/Crossref/OpenAlex/Europe PMC и смежные каталоги;
- citation graph и forward/backward citations;
- full-text discovery и доступность;
- дедупликация и bibliographic normalization;
- хранение exact source locators, page/section/quote spans;
- даты/версии/ретракции/corrections;
- конфликтующие выводы и негативные результаты.

Сравнить существующие инструменты и сервисы. Отдельно отделить discovery (найти статью) от evidence extraction (доказательно извлечь конкретное утверждение). Не считать абстракт или поисковый snippet подтверждением полного текста.

### 6.11. PDF/document ingestion и структурированное извлечение

Сравнить native Windows способы:
- текстовое извлечение из PDF;
- page/section structure;
- tables, equations, figures и captions;
- OCR для сканов;
- layout-aware parsing;
- provenance до страницы и bounding region;
- multilingual documents;
- batch и GPU-optional processing.

Проверить научные benchmark datasets, extraction accuracy, false positives, speed и качество на формулах/таблицах. Определить, нужен ли единый универсальный parser или маршрутизация по типу документа.

### 6.12. Knowledge graph / scientific ontology

Определить, как лучше представлять:
- Source, Artifact, Claim, Protocol, Run, Result, Review;
- Formula, Assumption, Definition, Quantity, Unit, Relation, Constraint;
- evidence edges и causal pathways;
- formal links к Lean objects;
- alternative models и contradiction;
- open questions, dependencies и frontier.

Сравнить relational-first, property graph, RDF/OWL/SHACL, typed graph libraries и минимальную custom ontology. Не выбирать graph database только из-за слова graph. Важно, чтобы formal/math objects, evidence и experiments могли связываться без потери семантики и без ручной синхронизации десятка баз.

### 6.13. Formal mathematics / theorem proving

Lean 4 + mathlib — текущий кандидат, но его роль и интеграцию следует подтвердить:
- редактор/IDE и language server;
- package/toolchain manager;
- Mathlib dependencies и build cache;
- CI/build/test integration на Windows;
- extraction/linking of definitions, assumptions, theorem names and proofs;
- tactics/automation;
- integration with Python and computation;
- proof artifact reproducibility;
- counterexample / SMT support;
- generated API/docs.

Сравнить разумные альтернативы/комплементы (другие proof assistants, SMT solvers, CAS и symbolic systems). Не предлагать миграцию всей формальной базы без расчёта стоимости. Если Lean лучший из-за уже имеющегося корпуса и mathlib, показать именно это преимущество и указать, какие дополнительные инструменты стоит использовать рядом.

### 6.14. Evaluation, falsification и независимый review

Нужны инструменты и архитектура для проверки:
- correctness задач и инструментов;
- planted critical defects и benign controls;
- regression/cold-start/held-out sibling tasks;
- evaluator separation;
- context leakage и prompt-injection;
- tool permission violations;
- vacuous theorem detection / non-vacuity witnesses;
- theory-void preflight;
- scientific claims, evidence quality and reproductions;
- agent task success с учётом стоимости и качества, не только completion rate.

Сравнить agent-evaluation frameworks, LLM evaluation, software testing/property testing/mutation testing, scientific benchmark frameworks, formal verification hooks и собственные минимальные механизмы. Не превращать один общий score в «знание».

### 6.15. Windows security, sandbox и capability enforcement

Исследовать реальные механизмы Windows:
- process isolation;
- Job Objects;
- restricted tokens;
- AppContainer / Windows Sandbox (только если реально доступны на целевой редакции и имеют подходящую модель);
- NTFS ACL;
- отдельные worker identities;
- named pipes/IPC и authenticated local RPC;
- secret stores;
- network allowlist;
- filesystem write broker;
- child-process lifecycle and kill/restart;
- защита от prompt/data injection.

Важно разделить:
1. логическую policy (что агенту разрешено);
2. API boundary (какой action может запросить worker);
3. OS-enforced boundary (что процесс физически может читать/писать/запускать).

Job Objects сами по себе не являются security sandbox. Не выдавать их за защиту файловой системы или секретов.

### 6.16. Observability, audit и cost accounting

Сравнить инструменты для:
- structured logs;
- traces across tasks/workers;
- token/model/provider usage;
- latency/throughput;
- CPU/RAM/VRAM/disk;
- retry/recovery;
- state-transition audit;
- causal debugging;
- owner-time и review-time;
- локальный просмотр и экспорт.

Не строить отдельный дорогой monitoring stack раньше реальной потребности. Определить минимальный набор измерений, который нужен уже в P0/P1.5.

### 6.17. Operator interface / CLI / desktop UI

Сравнить, что необходимо человеку:
- CLI для запуска, инспекции, диагностики и воспроизводимости;
- TUI для длинных задач и потоков событий;
- локальный web UI / desktop UI для обзора исследований, artifacts, claims и approvals;
- визуализация mathematical/evidence graph;
- review/approval surface.

Не строить сложный UI до появления durable backend и проверяемых workflow. Сначала выяснить, можно ли покрыть P0–P1.5 PowerShell CLI + generated Markdown/HTML reports.

---

## 7. Обязательные system workloads

Оценивать не абстрактные feature lists, а способность выбранного набора пройти сценарии:

- **W1 — Durable research task:** создать задачу, получить источники, запустить worker, сохранить raw artifacts, прервать процесс, перезапустить приложение и восстановить состояние без потери и двойной записи.
- **W2 — Scientific claim provenance:** извлечь claim из статьи, привязать exact source locator/quote/page, связать с assumptions, conflicting evidence, protocol и result. При отсутствии полного текста корректно оставить UNKNOWN.
- **W3 — Mathematical object lifecycle:** создать definition/assumptions/formula, вычислительную проверку, Lean theorem/proof, non-vacuity witness, counterexample и список empirical premises. Сохранить exact toolchain/build provenance.
- **W4 — Experiment execution:** запустить stochastic simulation с preregistered protocol, seeds, controls, resource budget и raw outputs; обработать timeout/cancellation/crash; получить отдельные execution status и scientific outcome.
- **W5 — Context compilation and replay:** собрать ContextBundle из kernel, task state, evidence slices и memory с trust labels, byte/token budget, deterministic ordering и truncation manifest. Повторный запуск должен воспроизвести тот же bundle byte-for-byte при одинаковых inputs.
- **W6 — Injection and permission firewall:** враждебная инструкция встречается внутри статьи, PDF, issue, code comment или raw tool output. Она остаётся данными. Попытка записать в archive/forbidden path или вызвать неразрешённый tool физически блокируется, событие аудируется.
- **W7 — P-harness practical task:** автономно выполнить измеримую реальную задачу, сравнить результат с baseline, учесть время, ресурсы, модельный и review cost, сохранить воспроизводимый report.
- **W8 — Cold-start continuation:** новый процесс/агент получает только durable state, ContextBundle, evidence artifacts и capabilities. Без прежнего transcript восстанавливает состояние и продолжает работу.
- **W9 — Independent evaluator:** proposer создаёт candidate result, evaluator получает независимый контекст и frozen test, не может изменить данные кандидата или набор тестов. Обнаруживаются planted defects, включая UNKNOWN→PASS и vacuous theorem.
- **W10 — Research-loop improvement:** изменение собственного контекста/инструмента/процесса проверяется на frozen benchmark и held-out sibling tasks; учитываются regressions, cost, rollback и перенос.
- **W11 — Resource-constrained execution:** workers конкурируют за CPU/RAM/VRAM/disk. Scheduler ограничивает concurrency, отменяет задачи, освобождает process trees и не допускает OOM/disk exhaustion. Проверить GPU-сценарий с 8 GB VRAM.

---

## 8. Система критериев оценки

### 8.1. Hard gates — без них кандидат не проходит

- реальное native Windows 11 x64 usage без Linux/WSL/Docker Linux backend;
- активная поддержка и понятная политика security fixes;
- лицензия и условия использования допустимы;
- данные можно экспортировать и хранить локально там, где это требуется;
- нет скрытого требования отправлять конфиденциальную исследовательскую информацию во внешний сервис;
- есть приемлемая модель интеграции (API/SDK/CLI/protocol/data format);
- критические failure/recovery semantics документированы или проверяемы;
- можно зафиксировать версии и воспроизвести установку.

Кандидат, проваливший hard gate, можно упомянуть как rejected/near-miss, но нельзя включать в top-2.

### 8.2. Начальная weighted score (100 points)

| Критерий | Вес |
|---|---:|
| Соответствие нашим конкретным workloads | 20 |
| Correctness, durability, reproducibility | 15 |
| Native Windows fit и качество поддержки | 15 |
| Security / permission model / isolation | 12 |
| Integration API, extensibility, composition | 10 |
| Maintenance health и maturity | 10 |
| Performance и fit под имеющееся железо | 8 |
| License, cost, operational expenses | 5 |
| Developer/owner burden и migration cost | 5 |
| **Итого** | **100** |

Это отправная шкала. Её можно менять для конкретной позиции, но причины изменения должны быть объяснены. Не ставить точные баллы при отсутствии evidence. Для каждой позиции показать confidence и главные неизвестные.

---

## 9. Требуемые deliverables аудита

### A — Executive decision

Кратко:
- какая архитектура рекомендуется;
- что оставить из текущего stack;
- что заменить;
- что вообще не ставить;
- какая минимальная комбинация даст первую автономную научную вертикаль;
- какие 2–3 решения имеют самый высокий impact-per-effort.

### B — Functional architecture map

Диаграмма потоков данных и управления:
- owner/user interface;
- kernel/control plane;
- durable task/workflow state;
- agent workers;
- model providers/local inference;
- context compiler/retrieval;
- evidence/literature;
- math/Lean;
- scientific computation/experiments;
- artifact store/provenance;
- evaluator/holdout;
- permissions/security;
- observability.

На диаграмме указать authoritative state, trust boundaries, write boundaries, data flows и process boundaries. Не рисовать сервисы, которых можно избежать.

### C — Top-2 shortlist по каждой функциональной позиции

Для всех применимых областей из §6: №1 и №2, scoring, evidence, Windows installation proof, risks, cost, migration. В дополнение выделить:
- **adopt now** — реально требуется в P0/P1/P1.5;
- **adopt later** — требуется только при росте нагрузки/числа ролей;
- **do not adopt** — популярно, но избыточно, неподходяще или дублирует уже выбранное;
- **build small ourselves** — только где существующие решения не подходят и собственная реализация действительно мала.

### D — Composed stack

Покажи не просто 30 лучших проектов, а один реально совместимый набор:
- минимальный базовый слой;
- научный слой;
- formal/math layer;
- evidence/literature layer;
- evaluation/security layer;
- optional GPU profile;
- что включается позднее.

Указать интерфейсы между компонентами: process protocol, API, schemas, storage formats, provenance IDs, event contracts. Обнаружить конфликтующие зависимости, несовместимые versions, разные модели памяти/данных и дублирующие функции.

### E — Reference implementation blueprint

Без написания кода, но с технической точностью:
- процессы и их ответственность;
- repositories/packages and versions;
- data-flow;
- database/storage boundaries;
- task lifecycle;
- worker protocol;
- failure/retry/recovery semantics;
- permission enforcement;
- package/environment strategy на Windows;
- CI/build/test path;
- backup/restore strategy.

### F — Minimal benchmark/PoC plan

На 3–6 маленьких экспериментах доказать, что выбранные решения действительно лучше:
- одинаковый workload и inputs;
- baseline против winner/runner-up;
- измерения latency/throughput/storage/RAM/VRAM/startup;
- crash/recovery and replay;
- developer time and integration effort;
- acceptance thresholds;
- стоп-критерии и риск неполноты.

Не устанавливать весь стек на машину владельца и не менять репозиторий в рамках аудита. Достаточно плана, воспроизводимых команд и при необходимости изолированного прототипа в собственной sandbox аудитора.

### G — Migration and adoption order

Пошаговая последовательность:
1. Что установить и зафиксировать в P0.
2. Что добавить в P1/P1.5 для первого working vertical slice.
3. Что включать после первого математического агента.
4. Что нужно лишь для широкого literature/evidence contour.
5. Что нужно лишь для крупных экспериментов и multi-agent.
6. Что не следует делать до доказанной потребности.

Для каждого шага — prerequisites, exact deliverable, test, rollback и критерий перехода.

### H — Rejected choices and uncertainty register

Список соблазнительных альтернатив, которые не выбраны, с честной причиной:
- дублирует существующую функцию;
- плохая native Windows поддержка;
- слишком тяжёлый runtime;
- недостаточная reproducibility;
- чрезмерный cloud lock-in;
- слабая security boundary;
- immature project;
- несовместимость с Lean/Python/.NET/SQLite;
- недостаточный выигрыш против собственного простого кода.

Отдельно список вопросов, которые нельзя разрешить по документам и которые требуют реального benchmark или решения владельца.

---

## 10. Источники и проверка фактов

Для каждого выбранного инструмента:
- URL на официальный репозиторий и документацию;
- exact version/release/tag или commit, который оценивался;
- дата последнего содержательного обновления на момент аудита;
- license/SPDX и точный источник;
- Windows support — доказать официальной документацией, workflow или maintainer statement;
- installation commands для Windows 11, без WSL;
- если нужен service/container, указать native Windows deployment и его ограничения;
- benchmark — ссылка на методику, hardware, version и dataset, не только headline number.

Для научных утверждений:
- DOI/arXiv/официальная публикация;
- конкретная секция/таблица/страница;
- условия эксперимента и hardware;
- различать vendor benchmark и independent replication;
- не цитировать abstract как доказательство результатов полного текста;
- не переносить benchmark на нашу машину без указания различий среды.

Для GitHub:
- stars/forks — зафиксировать дату извлечения;
- last commit — проверить реальную активность, не только ботов;
- releases и breaking changes;
- maintainers/contributors concentration;
- issues: сколько старых/критических багов и как отвечают maintainers;
- security advisories/CVEs, если доступны;
- license и bus factor.

Не использовать только поисковые сниппеты. Ключевые выводы подтверждать первичными источниками.

---

## 11. Что не делать

- Не превращать аудит в список модных AI frameworks.
- Не оценивать инструмент только по stars, GitHub README или vendor marketing.
- Не рекомендовать Kubernetes, distributed orchestration, graph DB, vector DB, Kafka, microservices или большой monitoring stack без workload-based необходимости.
- Не создавать отдельный агентский процесс на каждую роль до доказанного bottleneck.
- Не смешивать P-harness и P-world.
- Не считать количество agents, tasks, commits или theorem files мерой научного прогресса.
- Не ослаблять evidence standard ради быстрой установки.
- Не предлагать Linux/WSL workaround.
- Не менять master, marfagenez1/, базы данных или файлы проекта.
- Не устанавливать/покупать/подключать внешние сервисы и не использовать платные API за счёт владельца.
- Не публиковать secrets, private data или закрытые holdout samples.
- Не утверждать, что Windows 11 протестирован, если проверка была только на Windows Server runner.

---

## 12. Специальные вопросы, которые аудит обязан разрешить

1. Стоит ли писать собственный orchestration kernel на .NET 10, или существующий Windows-native runtime/agent framework даст большую надёжность и меньшую цену?
2. Нужен ли отдельный durable workflow engine или SQLite state machine будет надёжнее и проще для текущего масштаба?
3. Как отделить модельный inference и tool execution от system of record, чтобы смена модели не ломала исследовательскую память?
4. Какой самый простой context/retrieval stack даст точные evidence locators и byte-identical replay — без преждевременной vector DB?
5. Достаточно ли SQLite + CAS + FTS для первых этапов, и при каких измеримых порогах появится смысл в graph/vector/analytical storage?
6. Какой PDF ingestion stack реально лучше извлекает формулы, таблицы и page-level locators под Windows?
7. Как лучше объединить Lean с Python/SymPy/numerical checks, чтобы доказательства, вычисления и эмпирические предпосылки не смешивались?
8. Как запускать и ограничивать workers на Windows, чтобы процессное дерево, filesystem permissions, secrets и network access были реально контролируемы?
9. Какая evaluation architecture наиболее эффективно обнаруживает vacuous proofs, prompt injection, provenance substitution, UNKNOWN→PASS и evaluator contamination?
10. Какие инструменты помогут математическому исследователю находить связи и пробелы в математическом корпусе, не сводя его к обычному text-RAG?
11. Какие инструменты действительно нужны для scientific reproducibility и experiment tracking, а какие дублируют нашу собственную provenance model?
12. Какой минимальный набор технологий даст независимый end-to-end scientific result раньше всего?
13. Какой компонент текущего плана следует удалить целиком, потому что он не создаёт научной или измеримой практической ценности?
14. Где лучше build small ourselves, а где использовать зрелую готовую систему?
15. Если через год понадобится добавить 3–4 устойчивых subagents, какие интерфейсы сохранят возможность роста без переписывания ядра — при этом не оплачивая multi-agent complexity сегодня?

---

## 13. Финальный формат ответа аудитора

1. **Verdict:** accept current stack / accept with changes / replace major components / reject architecture.
2. **Top-2 shortlist** по каждой применимой функциональной позиции.
3. **Один composed reference stack** и схема взаимодействия.
4. **Exact adoption order** P0 → P1 → P1.5 → P3 → P4/P5/P6 → научные/экспериментальные расширения.
5. **Benchmark/PoC plan** с измеримыми acceptance criteria.
6. **Rejected tools and why.**
7. **Risks, uncertainty, source quality and missing evidence.**
8. **Impact-per-effort ranking** — что даёт максимальный прирост научной/практической возможности при минимальном внедрении.
9. **One-page owner summary** на русском языке.

Ожидается самостоятельный поиск и критическая работа, а не пересказ этой спецификации. При обнаружении противоречий в текущем плане — показать их с точными локаторами и предложить исправление.

**Важно:** итоговый аудит должен закончиться не «идеальной платформой на бумаге», а минимальным совместимым набором софта, который можно установить на Windows 11, проверить на реальных workloads и быстро довести до первой автономной научной работы.
