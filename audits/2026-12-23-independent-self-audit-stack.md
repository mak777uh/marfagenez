# Независимый self-audit software stack — Marfagenez

**ID:** SELF-AUDIT-EXT-AUDIT-SOFTWARE-001  
**Дата проверки:** 2026-12-23  
**Проверенная версия:** 797bc159d9afa190f0f9b28cd9882c7c82ed02e3  
**Бриф:** audits/2026-12-23-first-principles-software-selection-audit.md  
**Режим:** read-only; без установок, платных API, изменения кода и тестирования на машине владельца.

---

## 0. Итоговый вердикт

# ACCEPT CORE / REVISE COMPOSITION / HOLD ADOPTION UNTIL PoC

Я не нашёл оснований отказываться от главной платформенной гипотезы: **Windows 11 x64 + .NET 10 LTS kernel + CPython workers + Lean 4/mathlib + SQLite/CAS** — рациональный набор для заданного масштаба и текущего ограничения Windows-only.

Но можно заметно упростить систему и улучшить её надёжность, не заменяя ядро:

1. Не строить собственный model gateway как отдельный сервер. Использовать **Microsoft.Extensions.AI / IChatClient** как библиотечную границу между kernel и провайдерами и написать лишь небольшую policy маршрутизации, лимитов, retry/fallback, учёта стоимости и provenance.
2. Убрать двойную авторитетность SQLite + JSONL. SQLite должен быть единственным транзакционным источником состояния и событий; JSONL — экспортируемое представление. CAS остаётся хранилищем неизменяемого содержимого.
3. Использовать структурированные источники научных публикаций прежде, чем PDF. Для PDF — pypdfium2 для лёгкого первого прохода, Docling для сложных layout и Marker 2.2.1 как конкурент в реальном Windows bake-off, а не как заранее выбранный победитель.
4. Рассмотреть **Windows AppContainer** для недоверенных document parsers. Это более содержательная граница изоляции, чем самодельный набор firewall-правил. Job Objects оставить для process lifecycle и ресурсов, не считать их sandbox.
5. Не делать Serilog, OpenTelemetry collector, MAF, vector DB, graph DB, отдельный workflow engine, локальный inference server и GPU stack обязательными компонентами P0.
6. Не считать CPU/GPU, PDF extraction или количество агентов критерием прогресса. Первый end-to-end результат должен пройти через научный объект, Lean, эксперимент, практическую задачу и независимую оценку.

**Главное:** лучший вариант не «более модный стек». Это та же базовая архитектура, но с меньшим количеством самописных инфраструктурных абстракций, одной моделью истины и более сильной Windows security boundary.

### Уровни уверенности

- **Высокая:** утверждение подтверждено официальной документацией или текущим upstream состоянием.
- **Средняя:** источник подтверждает поддержку/возможность, но интеграция с нашим набором ещё не проверена.
- **Низкая / UNKNOWN:** нужен тест на целевой Windows 11 машине или сравнительный benchmark.
- Зелёная CI-проверка репозитория не считается локальным Windows 11 PoC.

---

## 1. Реконструкция реальной задачи

### 1.1. Что система должна уметь

Из текущего корня и архивного GOAL.md восстанавливается не «агентский фреймворк», а исследовательская организация с пятью раздельными линиями:

| Линия | Что требуется получить | Что не является доказательством |
|---|---|---|
| S — научная | Механизм, различающее предсказание, фальсификатор, область применимости | Красивое объяснение, число экспериментов |
| M — математика | Определения, единицы, области, зависимости, доказательства, контрпримеры и связь с эмпирикой | Сам факт компиляции теоремы |
| P-harness | Реально проверенные результаты, произведённые самой исследовательской системой | Число агентов, задач или токенов |
| P-world | Полезность организации внутри модели через независимый внешний адаптер | Внутренний reward, поданный миру ответ или утечка эталона |
| E — эволюция системы | Durable diff, cold-start competence, held-out transfer, полная стоимость, отсутствие регрессий, независимая оценка и rollback | Изменение кода само по себе |

Порядок научного фронтира тоже важен: L1 измерено, L2 измерено, L3 закрыто отрицательно для изученного механизма, L4 начато, но каскад на свежих seed'ах пока не подтверждён. Новая система обязана импортировать эти состояния, не повышая их автоматически.

Перед новым исследованием должны быть импортированы T1–T7 с provenance и проверкой в новом Lean toolchain. Три исторически смешанные величины должны остаться разными:
- **q_template** — частота событий с новым шаблоном;
- **R_trace = gen2/gen1** — bounded duplication trace при своих предпосылках;
- **rho(M)** — спектральный радиус next-generation matrix.

Это разные определения и разные объекты; нельзя механически объединять их в одно R0.

### 1.2. Реальные workloads, которые управляют архитектурой

Из W1–W11 и текущего плана получаются следующие обязательные проверки:

- durable task и восстановление после остановки;
- provenance сырого источника → извлечённого фрагмента → claim → formula → run → result;
- Lean proof + assumptions + non-vacuity witness;
- воспроизводимый эксперимент с seed, protocol/code/config hashes;
- byte-identical ContextBundle replay после холодного старта;
- instruction/data firewall и ограничение capabilities;
- практическая задача P-harness с внешним критерием корректности;
- P-world: отделённый внешний адаптер, без утечки цели, reward или ответа в мир;
- независимая оценка и sealed holdout;
- изменение самой системы с durable diff и regression/rollback;
- деградация при малом диске/RAM/VRAM, отмена и возобновление работы.

**Главное следствие:** система должна быть хороша как научный журнал, воспроизводимый вычислительный контур и permission broker. Ей не нужна платформа распределённой обработки, кластерный workflow engine или универсальная multi-agent оркестрация.

### 1.3. Ограничения, которые не обсуждаются в этом аудите

Windows 11 x64 native only — принятое владельцем решение. Я не рекомендую пересматривать его в рамках выбора инструментов. Архив marfagenez1/ остаётся неизменяемым и неисполняемым. Авторитетные DB/CAS — только на локальном NTFS, не в OneDrive/сетевом каталоге. Реальная конфигурация машины и свободное место пока не измерены.

---

## 2. Главная архитектурная оптимизация

### 2.1. Минимальный composed stack

    Owner / PowerShell CLI
              |
              v
    .NET 10 Kernel — единственная точка записи и policy enforcement
      | task FSM + lease/fencing
      | SQLite transaction boundary
      | context compiler + route/policy
      | capabilities + process broker
      | model selection / cost / provenance
      |
      +---- SQLite (state, events, claims, indexes)
      |
      +---- CAS on local NTFS (immutable raw/derived artifacts)
      |
      +---- .NET/Python/Lean short-lived workers
      |       | Python: CPython 3.14 GIL + uv lock
      |       | Lean: pinned Lean + mathlib
      |       | PDF: restricted parser worker
      |
      +---- provider adapters via Microsoft.Extensions.AI
      |       | remote provider adapter
      |       | optional local llama-server / Ollama adapter
      |
      +---- generated reports, JSONL exports, diagrams
              (all rebuildable; not authoritative)

**Не создавать на старте:** отдельные базы и серверы для event log, vector search, graph storage, model routing, experiment tracking, telemetry, agent orchestration и UI.

### 2.2. Единственный источник истины

В текущем плане есть SQLite + CAS + JSONL ledgers. Это правильные типы хранилищ, но нужно точно определить единственную авторитетность.

Рекомендую:
- SQLite: task state, lease, event sequence, claims, formulas metadata, run metadata, provenance edges, artifact references, resource accounting;
- CAS: immutable bytes, keyed by SHA-256; сохраняет оригиналы и производные артефакты;
- JSONL: детерминированный export/snapshot ledger, а не ещё одна транзакционная запись параллельно SQLite;
- Markdown/HTML/графы: generated views;
- внешние scientific formats (CSV, Parquet, Arrow, Lean source) — raw/derived artifacts в CAS, не альтернативные базы истины.

Это убирает опасность dual-write: успешная транзакция в SQLite при неуспешной JSONL-записи или наоборот. Если по причинам удобства JSONL оставляют как отдельный append-only log, то нужно явно назначить только один источник истины и считать второй восстанавливаемой проекцией.

### 2.3. SQLite + CAS — не одна транзакция

У базы и файловой системы нет общей ACID-транзакции. Нужен небольшой протокол публикации:

1. Записать blob в staging-файл на том же NTFS томе.
2. Выполнить FlushFileBuffers, рассчитать SHA-256 и длину, проверить тип/metadata.
3. Атомарно опубликовать immutable blob через rename в CAS.
4. В одной SQLite transaction записать artifact reference, event и переход task state.
5. Только после проверки ссылок объявлять шаг завершённым.
6. На recovery найти незавершённые публикации, orphan blobs и missing references; не терять evidence и не делать double-commit.

Сценарии тестирования: аварийное завершение до rename, после rename, до DB commit, после DB commit, заполнение диска, restart kernel, reboot, backup/restore. Process-kill test не доказывает устойчивость к power loss. Настоящий power-loss test следует маркировать отдельно, если невозможно выполнить физически.

Не использовать rsync как обязательный путь копирования: это не требуется и добавляет POSIX-предположения. Использовать SQLite Backup API + Windows-native copy/robocopy или .NET copy с SHA-256 verification.

---

## 3. Решения по 17 функциональным позициям

| # | Область | Основной выбор | Альтернатива / когда нужна | Решение |
|---:|---|---|---|---|
| 1 | Control plane | C#/.NET 10 LTS, собственный небольшой kernel | Python-first orchestration не даёт преимуществ в Windows process/security boundary | **Оставить** |
| 2 | Durable workflow | Явная конечная state machine + SQLite single writer | Elsa 3 при сложных timer/event workflows и human approvals | **Своё, но минимальное** |
| 3 | Agent runtime | Один loop, task contract, typed handoff, сменяемые worker processes | Microsoft Agent Framework (MAF) при реальной потребности в устойчивом multi-agent orchestration | **Отложить framework** |
| 4 | Model access | Microsoft.Extensions.AI / IChatClient + маленькая policy/router в kernel | Provider-specific SDK/HTTP adapter, если нет зрелого IChatClient adapter | **Изменить** |
| 5 | Context/retrieval | Свой deterministic Context Compiler + SQLite FTS5/BM25 + structured tables | sqlite-vec только после измеренного failure retrieval | **Оставить, упростить** |
| 6 | Source of truth | SQLite + immutable CAS + derived JSONL views | DuckDB для аналитических проекций/Parquet, не для task state | **Оставить, исключить dual-write** |
| 7 | Python environment | uv, отдельные lockfiles по worker profiles, CPython 3.14 GIL | pixi при реальной потребности в conda/system-native ecosystem | **Оставить, разделить профили** |
| 8 | Simulation/runner | Модельно-специфичный runner на NumPy/SciPy; seeds и protocol hashes | Mesa для конкретных ABM; Optuna для bounded parameter sweep | **Не принимать Mesa как основу** |
| 9 | Experiment tracking | Собственная минимальная provenance схема из плана | MLflow для отдельного ML training/experiment export, когда понадобится | **Своё, без SaaS tracker** |
| 10 | Literature | Crossref + OpenAlex + Semantic Scholar discovery; PMC/Europe PMC/arXiv structured full text | Zotero — human-curated bibliography, не runtime | **Федеративный pipeline** |
| 11 | PDF | pypdfium2 для текстового слоя; Docling для сложных layout; Marker как challenger | Tesseract/RapidOCR — OCR компоненты; не источник истины | **Изменить порядок и выбрать PoC** |
| 12 | Knowledge graph | Типизированные relations в SQLite; recursive CTE; NetworkX для алгоритмов | RDF/SHACL (pyoxigraph/pyshacl), если появятся реальные ontology constraints | **Не ставить graph DB** |
| 13 | Formal math | Lean 4 + mathlib; extractor деклараций/импортов/assumptions | Z3/cvc5/SymPy как complementary tools; Rocq не миграция | **Оставить** |
| 14 | Evaluation | Frozen fixtures, Hypothesis/property tests, planted defects, независимый sealed holdout | Microsoft.Extensions.AI.Evaluation и Inspect AI как дополнительные инструменты после Windows smoke | **Оставить своё ядро eval** |
| 15 | Security | AppContainer PoC для untrusted parsers + ACL + Job Objects + kernel broker | Separate worker identity + restrictive ACL/firewall как fallback | **Усилить Windows isolation** |
| 16 | Observability | Microsoft.Extensions.Logging/ILogger + ActivitySource; SQLite events — provenance | Serilog/OTel exporters позже по измеренной потребности | **Упростить** |
| 17 | Operator UI | PowerShell CLI + generated Markdown/HTML reports | Spectre.Console TUI/Datasette read-only позже | **Не строить UI сейчас** |

### 3.1. Дополнительные выводы

**Microsoft.Extensions.AI.** В .NET есть официальный provider-neutral abstraction IChatClient и IEmbeddingGenerator. Это более подходящая внутренняя граница для .NET kernel, чем делать OpenAI-compatible HTTP единственным протоколом. Но этот пакет не должен быть разрешителем capabilities и не должен владеть task state. Поверх него остаётся небольшая policy: разрешённый provider/model, endpoint, timeout, retry, fallback, token/cost metadata, raw-response provenance, секреты и redaction.

**Python profiles.** Не пытаться одной средой удовлетворить NumPy/SciPy, PyTorch/CUDA, PDF/OCR и потенциальные native dependencies. Держать отдельные lockfiles для core science, PDF/parser и optional GPU. Это уменьшает resolver conflicts и делает heavyweight профили lazy. Для Python 3.14 использовать GIL build как baseline, пока не доказано преимущество free-threaded варианта на конкретном workload.

**Structured sources before PDF.** Для научных статей PDF — не первичный формат, если существует исходный TeX/XML/HTML. Формула из arXiv TeX надёжнее формулы, распознанной OCR. PMC/Europe PMC и publisher/repository XML следует пытаться получить раньше, чем запускать layout model.

**Windows AppContainer.** Для parser, открывающего недоверенные документы, AppContainer даёт отдельную модель Package SID/capability SID и ограничение доступа к файлам/сети. Это сильнее, чем надеяться только на текстовый instruction firewall или назначать Job Object. Однако Python native wheels, subprocess и модели должны быть проверены под реальным AppContainer. Это отдельный PoC, а не предположение о готовой безопасности.

---

## 4. Версии и зрелость: ориентиры на дату аудита

Это не гарантия совместимости всего набора; это актуальные ориентиры, которые нужно зафиксировать повторно в pin-record непосредственно перед adoption.

### Runtime и Python

- **.NET 10** — LTS, поддержка до ноября 2028; оставить. Точный patch SDK/runtime фиксировать на P0, не записывать абстрактное «.NET 10».
- **PowerShell 7.6 LTS** — закрепить точный patch. Запись «PowerShell 7.x» слишком широкая для воспроизводимой среды.
- **CPython 3.14.11** — текущий patch 3.14. Python 3.15.3 также уже выпущен, но для выбранных scientific/PDF/GPU зависимостей консервативный baseline 3.14 выглядит безопаснее. Пересмотр на 3.15 — отдельный compatibility test, не автоматический upgrade.
- **uv** — зрелый Windows x64 Tier 1 пакетный manager. Требовать uv.lock и +gil baseline для профиля 3.14. Проверить, что PATH не подставляет случайно free-threaded interpreter.
- **PyTorch 2.16.0** — текущая Stable линия; release matrix указывает Python >=3.11 и stable CUDA 13.2, тогда как CUDA 13.4/13.5 отмечены как experimental. Наличие версий в matrix не доказывает наличие нужного Windows x64 wheel для каждого сочетания. Сначала wheel smoke, затем NVIDIA driver decision.

### GPU

Не обновлять драйвер «на всякий случай». CUDA 13.x minor-version compatibility начинается с R580, но новые CUDA 13.5 features требуют R620. В PyTorch 2.16 CUDA 13.5 пока experimental. Для первой GPU проверки использовать точную официальную stable комбинацию PyTorch/CUDA, если она доступна под Windows x64/Python 3.14. Фактический драйвер/VRAM и свободную память фиксировать через nvidia-smi на целевой машине. Любой benchmark обязан отличать VRAM от system RAM; sysmem fallback не должен маскировать OOM как успешный запуск.

### PDF ingestion

Текущая реальность изменилась по сравнению с первоначальным аудитом:
- **Docling** — активная MIT project line, Windows x86_64 заявлен официально, Python 3.14 поддерживается с Docling 2.59.0; latest checked release v2.159.1.
- **Marker 2.2.1** перешёл на Indra ONNX для fast path; PyTorch и Streamlit больше не обязательные зависимости. Но default Indra weights лицензированы отдельно от кода, а официальный тестовый список платформ/версий не подтверждает Windows CPython 3.14.
- **pypdfium2** — хороший лёгкий способ извлечения текста/геометрии страниц, но не полноценное структурное понимание сложной статьи.
- **PyMuPDF** имеет AGPL/commercial dual licensing — не делать его незаметной обязательной зависимостью.

Поэтому выбираю не один PDF parser, а маршрутизацию:
1. Сначала искать TeX/XML/HTML/PMC BioC/JATS.
2. Затем pypdfium2 на born-digital PDF для текста и локаторов.
3. Docling для сложных layout, таблиц и сканов.
4. Marker 2.2.1 fast — challenger в bake-off, только после smoke на Windows/Python 3.14 и отдельного принятия лицензии весов.
5. OCR/LLM extraction всегда производные evidence artifacts; сохранять исходный файл, page number, bbox/locator, engine/model/version и hash.

Vendor numbers для Marker/Docling нельзя превращать в наши acceptance criteria. Сравнение проводится на собственном 20–30-страничном фиксированном корпусе.

### Literature discovery

OpenAlex полезен, но не бесплатен без ограничений: API допускает базовые запросы без ключа; бесплатный ключ повышает ежедневный бюджет и требуется для cursor pagination после первой страницы. Это хороший слой discovery, но не единственная база литературы и не источник full text.

Рекомендуемая последовательность:
- DOI/metadata: Crossref;
- citation graph/discovery: OpenAlex + Semantic Scholar;
- machine-readable full text: PMC/Europe PMC BioC/JATS, arXiv TeX/source, repository/publisher XML/HTML;
- PDF fallback: parser pipeline.
- локальная cache + source hash + request budget + 429/backoff; не делать полнотекстовый сбор зависимым от одного API.

### Inference

Локальная модель на RTX 3070 Laptop 8GB — факультативный ускоритель и дополнительный provider, не обязательная часть kernel. llama.cpp активно выпускает Windows CUDA binaries, но релизные артефакты нужно проверять отдельно: известен случай, когда несколько Windows CUDA release ZIP содержали идентичные старые binaries при зелёной CI. Поэтому при каждом pin: verify SHA256, версия совпадает с release commit, model load, schema output, VRAM and OOM behavior. Ollama native Windows — запасной вариант. Не поднимать постоянный сервис без измеренной потребности; запускать model server как дочерний процесс kernel, ограничивать Job Object и завершать после задачи/idle lease.

---

## 5. Model gateway и agents

### 5.1. Модельный интерфейс

Я не рекомендую:
- LiteLLM proxy в kernel path;
- универсальный OpenAI-compatible protocol как единственную внутреннюю модель;
- отдельный gateway service;
- provider SDK, раздающий инструменты/секреты напрямую агенту.

LiteLLM пережил два supply-chain инцидента в 2026 году: мартовский incident затронул опубликованные версии 1.82.7/1.82.8, а инцидент 21 октября — скомпрометированный 1.107.0. Это не значит, что все версии опасны или что проект не исправлял проблему; но необходимость в этом proxy не оправдывает ещё одну крупную supply-chain поверхность.

Предпочтительно:
- Microsoft.Extensions.AI IChatClient в kernel;
- provider-specific adapters для облачных API и локальных runtimes;
- небольшой собственный router/policy layer;
- никакого model tool execution без отдельного capability grant от kernel;
- все model/provider/version, request hash, response hash, token usage, cost, timeout/retry и error записываются в Run metadata;
- секреты находятся только в kernel identity, никогда в env inherited workers.

У OpenAI-compatible API совместимость не всегда полная. llama.cpp реализует полезные OpenAI-style routes, но сам upstream не обещает соответствие всей спецификации. Adapter contract должен иметь capability flags и provider conformance tests.

### 5.2. Agent framework

На P0/P1 достаточно одного coordinator loop и короткоживущих workers. Worker не является отдельным долговечным агентом с собственным источником истины.

Microsoft Agent Framework — кандидат на более позднюю фазу: GA 1.0, .NET/Python, MIT и поддержка workflow patterns. Но он не должен становиться source-of-truth для task/events/permissions. Подключать только если тест с 3–4 устойчивыми subagents покажет, что собственная смена перспектив + durable handoff становится bottleneck. В противном случае он лишь добавит вторую модель orchestration.

---

## 6. Windows security: что действительно стоит построить

### 6.1. Не смешивать механизмы

- **Job Object:** ограничение process tree, CPU/memory/time и cleanup.
- **ACL / separate identity:** доступ к файлам и объектам Windows.
- **AppContainer / LPAC:** более ограниченный security token и доступ к ресурсам/сети через capabilities и DACL.
- **Kernel capability broker:** решение, какое действие вообще разрешено задаче.
- **Instruction firewall:** логическая защита от трактовки недоверенного текста как инструкции.

Ни один механизм не заменяет остальные.

### 6.2. Рекомендуемая последовательность

**P0/P1:** точные executable+arguments, no shell interpolation, очищенный allow-listed environment, stdout/stderr limits, timeout/cancellation, Job Object lifecycle. Задать явную файловую write allowlist.

**Security PoC:** создать AppContainer для document parser. Выдать read только на один входной artifact и write только в task scratch; не давать network capability. Проверить, что parser:
- не читает пользовательские secrets;
- не пишет в репозиторий и archive;
- не создаёт неограниченные дочерние процессы;
- не устанавливает сетевые соединения;
- не может изменить kernel/policy/holdout;
- возвращает результат через разрешённый IPC/artifact path.

**Если AppContainer ломает критические зависимости:** fallback — отдельная локальная worker identity + NTFS ACL + более строгая сеть через Windows Firewall/WFP. Это не следует принимать без проверки. Windows edition владельца и возможность создания нужной sandbox модели пока UNKNOWN.

**Важный нюанс запуска:** если процесс сначала стартует, а Job Object назначается потом, между этими действиями он может успеть создать child. Для сильного process-tree контроля проверять запуск suspended → assign Job Object → resume. Microsoft документирует CREATE_SUSPENDED для некоторых строгих job/security сценариев. Точный launcher нужно реализовать и протестировать на Win11.

---

## 7. Evaluation и наблюдаемость

### 7.1. Независимая оценка

Ядро evaluator не нужно отдавать LLM framework. Основой остаются:
- замороженный тестовый набор и hash;
- planted defect / security mutation;
- Hypothesis/property-based tests для state transitions и научных invariants;
- независимый proposer/evaluator/integrator;
- owner-run sealed holdout;
- positive controls и benign false-positive controls;
- regression suite и rollback;
- полные cost vectors: wall time, CPU/GPU, RAM/VRAM, storage, network/API cost и owner time.

Microsoft.Extensions.AI.Evaluation может добавить LLM/text quality evaluators. Inspect AI может помочь для LLM evals, если его Windows execution будет доказан. Promptfoo можно использовать как generator/red-team harness для тестов prompt injection/RAG poisoning. Ни один из них сам по себе не даёт независимую научную оценку и не заменяет закрытый holdout.

Нужно явно добавить отдельные acceptance workloads:
- **W4:** replay одного полного научного эксперимента из pinned protocol/code/config/data на cold start.
- **W7:** реальная P-harness задача с независимым критерием correctness и полной ценой; не оценивать только сгенерированный текст.
- **W10:** контролируемое улучшение системы: durable diff → replay → cold-start → held-out transfer → regressions → independent evaluation → rollback.
- **P-world:** отдельный эксперимент на утечку цели/reward/эталона через adapter/resource stream/context. Успех P-harness не закрывает P-world.

### 7.2. Logs не равны provenance

Для P0 достаточно Microsoft.Extensions.Logging ILogger + structured console/file output, ActivitySource для timing traces и SQLite task events для authoritative provenance. Встроенный .NET logging уже поддерживает structured logging и common providers. Serilog можно добавить, если понадобится конкретный sink/enrichment/filtering, которого не хватает. OTel exporters/collector — только при наличии потребности в визуализации и распределённой телеметрии.

Не хранить scientific truth в текстовом log file. Лог отвечает «что происходило»; provenance ledger отвечает «какой артефакт, версия, предпосылка и run породили этот claim».

---

## 8. Качественная оценка и adoption decisions

Исходный weighting из аудиторского ТЗ разумен: workload fit 20, correctness/durability 15, Windows fit 15, security 12, integration 10, maintenance 10, hardware 8, license/cost 5, burden 5. Но точные баллы нельзя честно выставить до целевых PoC: нет измерений на пользовательской Windows 11 машине, не снят baseline, а vendor benchmarks нельзя переносить на RTX 3070 Laptop/локальный NTFS.

Поэтому применяю качественные оценки:

| Слой | Fit | Windows evidence | Риск до PoC | Adopt |
|---|---|---|---|---|
| .NET 10 kernel | Высокий | Высокий | Средний: lifecycle/durability не испытаны | P0 |
| SQLite + CAS | Высокий | Высокий на уровне API | Высокий: cross-resource recovery | P0, но gate PoC |
| Python 3.14 + uv | Высокий | Высокий для uv/CPython | Средний: package wheel matrix | P0 core profile |
| Lean + mathlib | Критически высокий | Lean Tier 1 Windows | Средний: cache/disk/toolchain integration | P0 pin, P7 scientific vertical |
| MEAI + custom policy | Высокий | Высокий для .NET libraries | Средний: provider adapters conformance | P1 |
| FTS5 | Высокий | Высокий: bundled SQLite support | Низкий: smoke test | P1 |
| Docling | Средне-высокий | Официальный Windows x64 | Средний: local corpus fidelity/RAM | P3 |
| Marker 2.2.1 | Потенциально высокий | Недостаточно для Indra Windows stack | Высокий: tested platforms + weights license | Challenger PoC only |
| AppContainer | Высокий security value | Native Windows feature | Высокий: library compatibility | Security PoC |
| MAF | Потенциально высокий later | .NET/Python ecosystem | Средний: workflow/data model duplication | P9 only |
| sqlite-vec | Не нужен сейчас | Windows loadable extension claimed | Средний/высокий: pre-v1, retrieval gap не показан | Later only |
| Serilog/OTel | Не нужен для correctness | Высокий | Низкий, но complexity added | Later only |
| local inference | Potentially useful | Windows binaries/providers exist | Высокий: 8GB VRAM + current driver | Optional |

### Build small ourselves

Оправдано:
- task FSM / leases / fencing;
- task capability broker;
- Context Compiler и handoff schema;
- formula/claim/provenance schema;
- CAS publication/recovery protocol;
- Lean declaration/import/assumption extractor;
- frozen evaluator contracts.

Не оправдано пока:
- собственный model gateway server;
- свой vector engine;
- своя graph database;
- отдельный metrics/monitoring stack;
- полный agent framework;
- универсальный PDF OCR engine;
- distributed workflow/queue service;
- desktop UI.

---

## 9. PoC-план с highest impact-per-effort

Никаких установок/платных сервисов в рамках этого read-only аудита не делалось. Следующие тесты выполняются на целевой Windows 11 машине только после фиксации baseline и pin manifest.

### PoC-0 — host preflight и точные pins

Снять: Windows edition/build, PowerShell exact patch, .NET SDK/runtime exact patch, CPython 3.14.11 GIL, Lean/mathlib toolchain, SQLite provider/version/compile options, NTFS volume, free disk, RAM, CPU, GPU/driver/VRAM, locale, long-path settings. Проверить все install artifacts/hash. Ничего не устанавливать автоматически «про запас».

**Gate:** любой факт, не наблюдавшийся на машине, остаётся UNKNOWN.

### PoC-1 — SQLite + CAS recovery

Собрать только disposable .NET vertical. Inject failpoint на каждом переходе: staging write, flush, hash, rename, SQLite commit, task completion. Kill worker/kernel, restart, затем reboot. Проверять hash, missing refs, orphan blobs, double commit, idempotency, task state and restore.

**Acceptance:** 0 missing referenced blobs; 0 duplicate commits; every interrupted task classified and recoverable/quarantined; audit log reconstructable; consistent backup restore. Power-loss durability не заявлять без отдельного физического теста.

### PoC-2 — Lean vertical

Установить точный elan/Lean/mathlib pin; native Windows toolchain; cache fetch; build one theorem, one non-vacuity witness; REPL round-trip; extract declaration names, types/signatures, imports, axioms/assumptions. Импортировать T1–T7 как read-only source material; статус не повышать.

**Acceptance:** exact hash/provenance and repeatable build. Если cache/compile fails — остановить научную автоматизацию до решения, не предлагать Linux workaround.

### PoC-3 — Context Compiler replay

Один frozen task bundle, один manifest; холодный запуск ×10; одинаковые byte budgets, source set, ordering, tie-break. Сверить exact hash, source exclusions/reasons, route version, kernel digest, token count and byte length.

**Acceptance:** 10/10 byte-identical output; никаких потерянных locators и скрытых truncations.

### PoC-4 — model adapter contract

Проверить минимум два provider adapters на одинаковой frozen prompt/JSON schema: одна удалённая модель и один optional local runtime. Сравнить structured output validity, retries/timeouts/cancellation, token/cost accounting, provider metadata, streaming, response hashes. Не тестировать модели по субъективному впечатлению, если задача допускает проверяемый output.

**Acceptance:** provider switch не меняет task/ContextBundle/source-of-truth и не выдаёт worker новые capabilities.

### PoC-5 — security boundary

AppContainer parser: read-only input, write-only task scratch, no network capability, Job Object KILL_ON_JOB_CLOSE, process-tree test. Попытки читать secret paths, write archive, create child/shell, network connect, overwrite evaluator/holdout.

**Acceptance:** каждый denied action physically denied by OS and audited; positive control proves test can detect an allowed path. Test run under actual Windows edition.

### PoC-6 — evidence ingestion bake-off

Одинаковый 20–30 page corpus:
- born-digital two-column article;
- equations and references;
- tables;
- scan;
- RU/EN text;
- malformed or skewed page;
- embedded planted instruction;
- known gold text/table/page/bbox locators.

Compare native source TeX/XML where available, pypdfium2, Docling, Marker 2.2.1 fast. Record versions, wheels, models/weights/license, SHA, installability, CPU/RAM/VRAM/disk, latency/page, text accuracy, table structure, equation fidelity, page/bbox locator precision and recall, canary recall, benign FP. Vendor score is only metadata.

**Acceptance:** zero missing source/page references; fixed target thresholds registered before run; no parser output may become a confirmed claim without verification.

### PoC-7 — W4/W7/W10 and P-world

- **W4:** replay one full scientific experiment from pinned protocol/code/config/data on a cold start.
- **W7:** solve one practical external task with independent acceptance and complete cost accounting; do not score by generated text alone.
- **W10:** propose one nontrivial code/system improvement, save durable diff, run frozen tests and held-out task, cold-start, independent evaluation, rollback check.
- **P-world:** design a separate world/adapter test where target task/reward/gold answer cannot enter world inputs. Use leakage canaries, sham regulator, conditional-dependence tests and causal controls.

**Acceptance:** these are separate result cards and separate claims. Success in one track must not update another.

### Stop conditions

- No authoritative data root on local NTFS or insufficient disk: do not run durable production workload.
- CAS/SQLite recovery loses/misattributes evidence: stop all layers above storage.
- Lean import compiles but assumptions/witness are absent: no theorem claim upgrade.
- Context replay differs without an explained source/version delta: no cold-start competence claim.
- AppContainer parser cannot be restricted: do not process hostile documents under ordinary user token.
- Document extraction has incomplete page/locator provenance: its output cannot be evidence.
- Model server sysmem fallback hides VRAM OOM: benchmark is VOID.
- System improvement fails held-out/regression/rollback: E result is FAIL or UNKNOWN as per preregistration, never success based on merge.

---

## 10. Что отвергаю или откладываю

| Кандидат/идея | Почему не сейчас |
|---|---|
| LiteLLM proxy | Ненужный сервисный слой; 2026 supply-chain incidents увеличивают цену adoption; provider adapter проще |
| Temporal/Prefect/Ray/Kafka/Kubernetes | Не соответствуют single-machine task volume и Windows-only operational simplicity |
| отдельный event database + JSONL + SQLite writes | Дублируют source-of-truth; создают dual-write recovery problem |
| Neo4j/Kùzu/Milvus/Qdrant и graph/vector stack | Нет доказанного query/recall bottleneck; typed SQLite relations пока достаточны |
| LangGraph/CrewAI и agent framework на P0 | Вводят чужую persistence/tool/policy модель до измеренной потребности |
| Microsoft Agent Framework прямо в kernel | Полезный P9 кандидат, но не источник истины и не permission system |
| Serilog как mandatory | ILogger уже достаточен; подключать по конкретной необходимости sink/enrichment |
| обязательный OpenTelemetry collector | Слишком много operational components; ActivitySource достаточно для in-process tracing |
| Marker как единственный PDF parser | Новый Indra path полезен, но Windows-tested matrix и веса лицензии не закрыты |
| PyMuPDF как default | AGPL/commercial licensing complicates adoption |
| persistent local LLM daemon | Не нужен для научного kernel; VRAM ограничена и локальная производительность не измерена |
| Mesa как общий мир-симулятор | Универсальный ABM framework не должен навязывать структуру моделей; конкретная модель — в своей математике и runner |
| full GUI/desktop app | До durable backend не помогает главной задаче |
| all-in-one Python env | Тяжёлые PDF/GPU зависимости destabilize science core |
| Linux/WSL bridge or rsync | Прямо против принятой платформенной границы |

---

## 11. Основные неопределённости

1. Реальная Windows edition/build, свободное место на диске, RAM/VRAM, текущий NVIDIA driver.
2. Точные .NET/PowerShell servicing patches на P0.
3. Windows x64 CPython 3.14 wheels для каждой конкретной зависимости (не путать поддержку Python в целом с наличием нужного wheel).
4. Lean/mathlib cache size, download time and local path constraints.
5. AppContainer compatibility with chosen Python/Lean/PDF native dependencies and subprocess.
6. CUDA wheel / driver compatibility, particularly stable vs experimental CUDA versions.
7. Docling vs Marker quality on user's actual corpus and local hardware.
8. License acceptance for each model weight, not just package source code.
9. Exact retrieval corpus size and actual FTS failure rate.
10. Реальная причина, если понадобится persistent multi-agent workflow вместо сменяемых workers.
11. Actual practical task distribution for P-harness and independent external evaluator availability.
12. Whether archive evidence contains every raw run and preregistration required to independently reproduce T1–T7/C-142. GOAL.md is a status summary, not a substitute for raw evidence.

---

## 12. Итоговая рекомендуемая последовательность

| Этап | Результат | Не добавлять |
|---|---|---|
| P0 | Host manifest, exact pins, gate, PowerShell CLI, archive guard | PDF models, GPU, agent framework |
| P1 | .NET kernel + SQLite/CAS durable proof, worker contract | Workflow service |
| P1.5 | One Python worker, one Lean worker, two-provider model adapter | Multi-agent framework |
| P2 | Context Compiler replay, frozen eval corpus, sealed holdout | Vector DB |
| P3 | Security/AppContainer PoC, one evidence-ingestion bake-off | Broad monitoring |
| P4–P6 | Science/math core and complete provenance vertical | Large ontology or graph DB |
| P7 | Import T1–T7, distinguish q_template/R_trace/rho(M), exact C-142/143/144 reanalysis | New experiment before theory-void and denominator review |
| P8 | Hardened data diode, capabilities, worker identities | WFP policy matrix before actual need |
| P9 | 3–4 persistent subagents only if handoff/workload proves need; MAF bake-off | Permanent agents as a default |
| P10–P11 | Falsification-first, epistemic debt, E evaluation and rollback | Automatic self-modification without sealed eval |

**Time-to-first-scientific-result должен измеряться от принятой формулировки задачи до независимо проверенного обновления понимания, а не до появления kernel, UI или числа theorem files.**

---

## 13. Источники и проверяемые опорные утверждения

### Runtime / .NET / Python
- [.NET support policy](https://dotnet.microsoft.com/en-us/platform/support/policy)
- [PowerShell release history](https://github.com/PowerShell/PowerShell/releases)
- [Python 3.14.11 release](https://www.python.org/downloads/release/python-31411/)
- [Python free-threaded builds](https://docs.python.org/3.14/howto/free-threading-python.html)
- [uv Python versions and +gil selection](https://docs.astral.sh/uv/concepts/python-versions/)
- [uv Windows x64 support](https://docs.astral.sh/uv/reference/platforms/)
- [Microsoft.Extensions.AI overview](https://learn.microsoft.com/dotnet/ai/microsoft-extensions-ai)
- [IChatClient API](https://learn.microsoft.com/dotnet/api/microsoft.extensions.ai.ichatclient)

### SQLite / storage / observability
- [SQLite WAL](https://www.sqlite.org/wal.html)
- [Microsoft.Data.Sqlite bundles: FTS5, JSON1, R*Tree](https://learn.microsoft.com/dotnet/standard/data/sqlite/custom-versions)
- [ILogger and .NET logging/tracing](https://learn.microsoft.com/dotnet/core/diagnostics/logging-tracing)
- [ActivitySource instrumentation](https://learn.microsoft.com/dotnet/core/diagnostics/distributed-tracing-instrumentation-walkthroughs)

### Security / execution
- [AppContainer isolation model](https://learn.microsoft.com/windows/win32/secauthz/appcontainer-isolation)
- [How to launch an AppContainer](https://learn.microsoft.com/windows/win32/secauthz/implementing-an-appcontainer)
- [Job Objects](https://learn.microsoft.com/windows/win32/procthread/job-objects)
- [AssignProcessToJobObject and suspended process considerations](https://learn.microsoft.com/windows/win32/api/jobapi2/nf-jobapi2-assignprocesstojobobject)
- [Microsoft Execution Containers overview](https://learn.microsoft.com/windows/apps/develop/mxc/)

### Documents / model serving
- [Docling Windows installation](https://docling-project.github.io/docling/getting_started/installation/)
- [Docling Python 3.14 FAQ](https://docling-project.github.io/docling/faq/)
- [Marker 2.2.1 release](https://github.com/datalab-to/marker/releases/tag/v2.2.1)
- [Marker 2.2 changelog](https://github.com/datalab-to/marker/blob/master/CHANGELOG.md)
- [Indra OCR code and model-weight licensing](https://github.com/datalab-to/indra)
- [pypdfium2](https://github.com/pypdfium2-team/pypdfium2)
- [PyTorch install matrix](https://docs.pytorch.org/get-started/locally/)
- [PyTorch release compatibility matrix](https://github.com/pytorch/pytorch/blob/main/RELEASE.md)
- [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases)
- [Ollama Windows](https://docs.ollama.com/windows)

### Literature / evaluation / frameworks
- [OpenAlex authentication and cursor pagination](https://help.openalex.org/api/authentication/)
- [OpenAlex pricing and free daily budget](https://help.openalex.org/access/pricing/)
- [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)
- [PMC OAI / BioC APIs](https://www.ncbi.nlm.nih.gov/research/bionlp/APIs/)
- [arXiv API](https://info.arxiv.org/help/api/index.html)
- [Microsoft Agent Framework](https://github.com/microsoft/agent-framework)
- [Microsoft.Extensions.AI.Evaluation](https://learn.microsoft.com/dotnet/ai/conceptual/evaluation-libraries)
- [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai)
- [LiteLLM October 2026 incident disclosure](https://docs.litellm.ai/blog/security-incident-oct-21-2026)

### Проверенные GitHub-сигналы на 2026-12-23

Stars/forks — грубый adoption signal, не критерий технической пригодности. Снимок API:
- uv: ~93.7k stars, Apache-2.0, Windows x64 Tier 1, активно обновляется;
- pixi: ~8.1k, BSD-3-Clause, Windows support;
- Docling: ~72.3k, MIT, активно обновляется, latest checked v2.159.1;
- Marker: ~41.3k, код Apache-2.0, но веса имеют отдельные license terms; latest checked v2.2.1;
- llama.cpp: ~140.3k, MIT, latest checked release b13638 with Windows CUDA assets;
- Microsoft Agent Framework: ~457, MIT, активно обновляется, но comparatively young;
- sqlite-vec: ~8.3k, Apache-2.0, pre-v1; latest observed repository push in May 2026;
- Inspect AI: ~3.6k, MIT, active; Windows execution not established in this audit.

GitHub activity does not replace release/security review, Windows smoke or workload performance testing.

---

## 14. Ограничения этого аудита

- Я прочитал действующий root plan, kernel, platform ADR, task/outcome specs, risk/baseline files, external audit brief и архивный GOAL.md.
- Я проверил первичные upstream docs, release notes, package/API guidance and repository metadata on 2026-12-23.
- Я не устанавливал инструменты, не подключал сервисы, не менял repo code or environment.
- Я не запускал тесты на пользовательской Windows 11 машине, не измерял диск/VRAM/CPU, не проверял local Python wheels и AppContainer runtime.
- Поэтому аппаратные, performance, local-native compatibility and recovery acceptance remain UNKNOWN до PoC.

**Финальная рекомендация:** не переписывать принятый план целиком. Внести точечную revision в состав P0/P1/P3: .NET 10 + MEAI, SQLite transaction authority + CAS publication protocol, uv worker profiles, AppContainer security PoC, structured-source-first evidence pipeline, optional local inference. Сначала получить доказательства по этим вертикалям, затем принимать exact pins и install decisions.