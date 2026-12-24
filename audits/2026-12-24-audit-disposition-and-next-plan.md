# Разбор двух внешних аудитов и предлагаемый план работ — 2026-12-24

**Статус:** предложение главного агента (DSH) для владельца и следующих аудиторов. Не канонический план; существующие документы и код не менялись.

**Разбираемые аудиты:**

- **Audit A — `EXT-AUDIT-AGENT-FIRST-001`**: [2026-12-24-agent-first-marfagenez-environment-audit.md](2026-12-24-agent-first-marfagenez-environment-audit.md), 55 859 байт, 559 строк, внешний главный агент Claude.
- **Audit B — `EXT-AUDIT-AGENT-WORKBENCH-001`**: [2026-12-24-agent-first-operating-environment-audit.md](2026-12-24-agent-first-operating-environment-audit.md), 107 533 байта, 1 170 строк. Полный текст получен из PR #126 (`ext/agent-first-workbench-audit-20261224`, head `763b33a9`), а не только из присланного резюме.

Оба текста сохранены дословно в `audits/` до разбора. Правки в них не вносились.

**Правило разбора.** Сначала оба аудита прочитаны целиком. Затем каждый содержательный тезис, рекомендация, вопрос или предупреждение получили строку в таблице ниже. Для каждой строки указано: принять / принять с поправкой / отклонить / отложить / проверить. Отказ или изменение всегда обоснованы. Пункты, которые являются только ссылками, подписями или дублируют другие пункты, отмечены как «навигация/дубль» и не считаются самостоятельными предложениями. Строки сгруппированы по смыслу, но не по удобству: пропущенных разделов нет.

**Важная рамка, которой не было у аудиторов.** После их написания владелец уточнил: научный контур — доверенная локальная среда для уже работающих harnesses (DSH, Devin, Goose, Codex и др.). Изоляция от злонамеренного кода, H4, AppContainer, Job Object, package SID, per-agent named pipe, security leases и защита от подмены процесса **не входят в задачи научного контура**. Нужна научная целостность: неизменяемые результаты, провенанс, воспроизводимость, полный разбор аудитов. Поэтому часть выводов аудитов, требующая security-инфраструктуры, принимается как факт о текущем репозитории, но **отклоняется как приоритет/гейт**. Это главное расхождение синтеза с обоими текстами.

---

## 1. Итоговый синтез

1. **Не переписывать всё с нуля.** Сохранить принцип native harnesses (агент остаётся в своём harness), .NET 10 как хост-платформу, SQLite как локальное состояние, content-addressed immutable artifacts, разделение кодовой/научной/математической карт, честные статусы UNKNOWN/FAIL/VOID. Переиспользовать проверенные примитивы, но не тащить security-обвязку в научный путь.
2. **Главный дефицит — Agent Workbench.** Нет единой рабочей поверхности, через которую агент за одно действие узнаёт: кто он, где его кабинет, какая задача, что уже сделано, что дальше, какие коллеги и сообщения, какие артефакты и математические объекты доступны. Ни `run.ps1`, ни существующие MCP-примитивы этого не дают.
3. **Кабинет — долговечное состояние, агент — сменный процесс.** Терминал — это native harness агента. Со стороны Marfagenez нужен не свой эмулятор терминала и не свой agent loop, а тонкий CLI `mzf` + MCP-сервер над общей базой. Вход в кабинет — один вызов/bootstrap, дальше агент запрашивает только нужное.
4. **Очередь целей — одна, у главного агента.** Научные и ненаучные цели, аудит-пункты, исправления и эксперименты живут в одной очереди. Главный имеет полное право добавлять, переставлять, объединять, дробить и назначать их без согласования с владельцем. Рабочие видят только назначенные им WorkItems и разрешённый контекст.
5. **Правила — код, состояние — база, документы — проекции.** Меняем политику/алгоритм — меняем код и тесты. Меняем задачу, статус, сообщение, решение — пишем типизированные записи в SQLite, а не коммит в Markdown. Не превращать каждое событие в commit и не синхронизировать вручную прозу с кодом.
6. **Аудиты — постоянный процесс, а не разовый чат.** Каждый внешний текст сохраняется дословно с метаданными. Разбор ведётся по абзацам/пунктам с обязательным покрытием: у каждого содержательного фрагмента есть решение и обоснование. Аудит нельзя закрыть, пока есть непокрытые блоки. Результат разбора — записи в журнале решений и новые/изменённые пункты очереди целей.
7. **Математика — центр.** `MathObject` (определение, величина, предположение, теорема, модель, контрпример, границы применимости) — первый класс данных. Литература и эксперименты привязываются к математическим объектам и вопросам, а не живут отдельной библиотекой. Lean/сертифицированная проверка — основной формальный инструмент, но не единственный вид знания.
8. **Первый вертикальный срез — тонкий Workbench + реальный harness + небольшой математический пилот.** Не ждать полного Infrastructure DoD/H4/брокера. После минимального ядра (bootstrap, задача, сообщение, артефакт) можно параллельно запускать первый Lean-пилот. Проверять работу на DSH как Main и хотя бы одном втором harness.
9. **Кэш — оптимизация, не память.** Долговременное состояние только в БД/CAS. Стабильный системный префикс, стабильные имена/схемы инструментов, волатильное состояние — в tool-ответах в конце контекста. Реальные cache-hit/cached tokens измерять там, где harness/провайдер их отдаёт; не обещать их.
10. **Кодовая карта нужна, но не первая.** Сначала должен появиться код, который стоит картографировать. Существующий Roslyn-индекс сохранить; расширять через Roslyn/CPython AST/SCIP/LSP/Tree-sitter постепенно. Не строить сейчас полный межъязыковой impact/trace-движок.

### Что я меняю относительно своего предыдущего ответа

- Подтверждаю: кабинеты, один локальный CLI+MCP, отказ от AppContainer/H4/security-брокера в научном контуре, математика в центре, стабильный префикс.
- Добавляю то, что было недосказано: **durable mailbox, WorkItem DAG с владением/handoff, ContextBundle manifest, cold-start проверки, MathObject/три раздельных графа, кодовая карта как first-class инструмент, цель — не просто «кабинеты», а Agent Workbench**.
- Уточняю формулировку «меняется координация — меняется код»: в коде живёт **политика и переходы**, а не ежедневное состояние. Состояние, решения, сообщения и вопросы — данные в БД; иначе получим commit-шум, ломку кэша и смешение политики с историей.
- Признаю: часть существующего кода (Roslyn Code Intelligence, SQLite/CAS, task journal/evidence, MCP JSON-RPC ядро) можно переиспользовать, а не выбрасывать. Но безопасностный слой выносится из активного научного контура.
- Добавляю полноценный контур приёма аудитов и очередь целей как отдельные первые артефакты.

---

## 2. Покрытие Audit A — `EXT-AUDIT-AGENT-FIRST-001`

| ID | Тезис / предложение аудита | Решение | Обоснование и место в плане |
|---|---|---|---|
| A-M1 | Прочитаны README, AGENTS, KERNEL, DECISIONS, ADR, ARCHITECTURE-PLAN (~252 KB), spec (~250 KB), audits (~173 KB), science README и листинги кода; сеть проверялась, локальная машина — нет. | Принять как границы доказательств | Снимок master `5d8b306e`; локальные замеры не входили в аудит. Мы локально проверили SDK 10.0.405, Python 3.14.11, Lean 4.33.1, PS 7.7.1; остальное остаётся непроверенным. |
| A-S1.1 | Направление верное, ADR-0002 harness-first — правильная инверсия; не строить свой terminal/agent loop. | Принять | Совпадает с первыми принципами и обоими аудитами. `mzf` — не свой loop/PTY, а CLI/MCP-фасад состояния. |
| A-S1.2 | Болезнь второй итерации переехала на мета-уровень: ~0.7 МБ нормативной прозы ≈ 180k токенов; «координация кодом» пока частична. | Принять | Проверяется размерами репозитория. Отсюда — минимальный boot, исполняемые правила, запрет на разрастание инструкций. |
| A-S1.3 | Инверсия приоритетов: день потрачен на мета-инфраструктуру (Code Intelligence, isolation probes, registry), а активной математики нет: нет `math/`/lakefile, Lean только в фикстуре, T1–T7 не импортированы. | Принять | Факт по master. Математика должна быть центром плана; инфраструктура — только минимально необходимая. |
| A-S1.4 | Коротчайший путь — Lean-теорема достаточного условия EXP-003 и non-vacuity/контрпримеры necessity; ideal first Lean vertical. | Принять с поправкой | Хороший кандидат-пилот, потому что уже описан, но **не единственная цель** и не должен привязывать весь MathObject к биологической игрушке. Домен первого пилота выбирает владелец/главный. |
| A-S1.5 | Брокер сильнее, чем кажется; срезы v1–v7 реализованы; публичные транзакционные API журнала, полный verifier и restart recovery не завершены; live MCP не подключён. | Принять факт, сузить использование | Сохраняем проверенные части журнала/состояния/артефактов. Security-обёртки (capabilities/revocation/fencing/outbox) не нужны для доверенных harnesses; idempotency/audit оставляем только там, где нужна целостность. |
| A-S1.6 | Экономика кэша не реализована как механизм: нет prefix-layout, byte-identical replay-гейта, телеметрии cache-hit, тарифного пина. | Принять | Добавляем стабильный префикс, детерминированный ContextBundle и измерения в метрики; тарифы не хардкодим. |
| A-S1.7 | Code Intelligence: оставить Roslyn-ядро, не строить свой call graph для Python/Lean; использовать SCIP/ast-grep/LSP/doc-gen4; полный impact/trace отложить. | Принять с поправкой по срокам | Сохраняем и позднее расширяем; сейчас не приоритет. Абсолютный запрет на собственные адаптеры не догма — решаем по измеренной пользе. |
| A-S1.8 | Windows-native sandbox harness ≠ security boundary; H4 обязан физически тестировать deny. | Принять факт, отклонить как гейт научного контура | Для недоверенного кода это верно. У нас доверенные локальные harnesses; H4 переносится в необязательный hardened-профиль. |
| A-S1.9 | Ось E (самоулучшение) — уникальная ниша; DGM/Lean/planted defects/owner gate; проектировать сейчас, включать позже. | Отложить | Интересно как долгосрочное исследование, но не решает текущий дефицит рабочей среды. Не тратить на это инженерные силы сейчас. |
| A-S1.10 | Ничего не переписывать с нуля; платформа (.NET 10/SQLite+CAS/uv/Lean/Windows) подтверждается; менять приоритеты, форму норм и достроить вертикали. | Принять с поправкой | Платформу и принципы сохраняем; из четырёх вертикалей H4/security не входит в активный научный план. |
| A-2.1 | «Кабинет» = role-card + task-journal + grants + mailbox в ядре; терминал = harness; не строить свой терминал. | Принять | Реализуем как долговременные записи + CLI/MCP; grants убираем, оставляем роль как профиль и права-как-область-видимости (UX). |
| A-2.2 | «Окошко» = `kernel.boot`: task + role + map-digest + mailbox за один вызов; handoff = typed outbox, не чат. | Принять | Называем `workspace.bootstrap`/`mzf status`; часть ответа — ссылки на детали, не весь граф. |
| A-2.3 | Boot ≤ ~1.5 KB + JIT через MCP; детерминированный ContextBundle; cold-start benchmark. | Принять как целевой ориентир | 1.5 KB — не догма, измеряемый бюджет. Добавляем метрики orientation tokens и 10× replay. |
| A-2.4 | Spec → executable: JSON Schema + FSM + gates-as-code; проза генерируемая проекция. | Принять | Минимальные схемы для задач/сообщений/артефактов и проверки переходов в `mzf`; без тотального кодогенератора сразу. |
| A-2.5 | Drift-gate schema↔code; append-only delta-playbooks (ACE) вместо переписывания инструкций. | Принять частично | Дрейф-тесты и версионирование политики — да; ACE — позже, если понадобится. |
| A-2.6 | Stable prefix + volatile suffix via tools; replay 10/10; cache-hit метрика. | Принять | Входит в Context Compiler v1 и метрики. |
| A-2.7 | Map-digest ~500 токенов в boot; Python/Lean через SCIP/doc-gen4, не свой парсер. | Принять на потом | Сделать после появления реального кода Workbench и базы для карты. |
| A-2.8 | Математика в активном дереве отсутствует; Lean-проект поднять. | Принять | Один из главных приоритетов после минимального Workbench-каркаса. |
| A-2.9 | Нужен kernel-scheduler над task board; «авто-агент» не нужен; эволюция позже. | Принять | Реализуем очередь целей и детерминированный выбор следующего допустимого действия; без автономного self-modification. |
| A-E1.1 | Сохранить Windows 11 x64, .NET 10 LTS, PS7, CPython 3.14, Lean, SQLite+CAS; альтернативы Rust/Python-first не выбирать. | Принять выбор платформы | Уже установлено и работает; переписывание на другом языке не даст достаточной выгоды. Python остаётся для научных workers, Lean — для формальной части. |
| A-E1.2 | Перепинить точные patch-версии, вести host-manifest, `doctor` + pin gate. | Принять | Локально уже зафиксированы 10.0.405, 3.14.11, Lean 4.33.1, PS 7.7.1; добавить в манифест/гейт. |
| A-E2.1 | Большая нормативная проза (~0.7 МБ) — главная болезнь; компилировать в исполняемые контракты. | Принять | Заменить ручные инструкции на `mzf` + короткую конституцию; архивные документы не разрастаются. |
| A-E2.2 | Вариант A: schema-first + FSM-as-data + gates-as-code. | Принять ядро | Для минимального набора сущностей; не строить универсальный компилятор спецификаций. |
| A-E2.3 | Вариант B: Quint/TLA+ model checking протокола брокера/outbox. | Отложить | Ценно для распределённого/недоверенного контура; сейчас лишняя стоимость и язык. Простые тесты состояния достаточны. |
| A-E2.4 | Вариант C: единый машинный источник → генерируемые проекции (boot, role-cards, docs, code-map). | Принять как цель | Начать с малого: описания ролей и bootstrap генерировать из БД/кода; не тащить весь документооборот. |
| A-E3.1 | Harness-first + ACP-адаптеры оставить; не строить свой loop. | Принять | ACP — один из адаптеров для запуска/управления, не единственный интерфейс координации. |
| A-E3.2 | Варианты Codex SDK/app-server/DSH plugin; MAF durable отложить; harness = сменный проектор/кабинет = grain. | Принять с оговоркой | Codex app-server — будущий адаптер. Orleans/grain — только метафора, не runtime-зависимость. |
| A-E3.3 | H1/H4 bake-off, pass^k, cost/provenance; H4 до unattended. | Отложить H4 и формальный bake-off | Для доверенного научного контура достаточно реального подключения одного-двух harnesses; H4 — optional hardened. |
| A-E4.1 | Брокер/журнал — ядро координации; нужны публичные транзакционные API, verifier, restart recovery, quota reservation. | Принять частично | Публичные операции состояния нужны; quota/fencing/security-lease — нет. Достаточно task ownership + транзакций SQLite. |
| A-E4.2 | Альтернативы Elsa/Durable Task/Temporal — позже; CHAM-метафора (журнал=среда, гейты=реакции) как концепция. | Принять как ориентир | Не внедрять workflow-движки сейчас. Метафора полезна для FSM, но не добавляет кода. |
| A-E4.3 | Добавить `kernel.boot` read-only MCP как «окошко» владельца. | Принять | Основной первый инструмент Workbench; называем `workspace.bootstrap` (MCP) / `mzf` (CLI). |
| A-E5.1 | Code Intelligence: Roslyn C# + MSBuildWorkspace для точных cross-project edges, SCIP для Python/TS, ast-grep для поиска/codemod; не делать полный граф сейчас. | Принять с поправкой | Существующий index сохранить; после MVP добавить нужные источники по одному. MSBuildWorkspace — кандидат, проверить на Win11. |
| A-E5.2 | Map-digest ~500 токенов, CAS-bound, freshness/UNKNOWN edges; Lean navigation через doc-gen4/LSP. | Принять на потом | Включить в Workbench после стабилизации ядра. |
| A-E6.1 | SQLite authoritative, CAS immutable bytes, JSONL — derived export, не dual-write. | Принять | База + CAS единственные источники; экспорт для чтения/аудита генерируется. |
| A-E6.2 | STRICT tables, WAL, backup API, sqldiff; DuckDB/LiteDB/RocksDB отклонить; failpoint recovery. | Принять выборочно | WAL/STRICT/бэкапы — да; session extension/DuckDB — позже по нужде; crash-тесты минимального состояния — да. |
| A-E7.1 | Контекст-компилятор и кэш-экономика отсутствуют. | Принять | Входит в план: bootstrap + ContextBundle v1 + метрики. |
| A-E7.2 | Механика кэша Anthropic/OpenAI/DeepSeek (снимок) — стабильный префикс, порядок tools/system, cache breakpoints/TTL. | Принять как ориентир | Не хардкодить цифры; собирать фактическую статистику провайдера/харнесса, когда доступна. |
| A-E7.3 | Закон layout: стабильный префикс (kernel-law/role/tool-schemas/map-digest/task), волатильное только через MCP tools. | Принять | Основа cache-friendly дизайна. Роль/задача по возможности отдавать tool-ответом, чтобы не менять system prefix. |
| A-E7.4 | Альтернативы: native caching, sleep-time compute (Letta), ContextBundle replay; метрики replay 10/10, cache-hit ≥0.8, cost/verified claim. | Принять частично | replay/стоимость — да; 0.8 не обещать до замеров; sleep-time — позже. |
| A-E8.1 | Память/claims: SQLite typed + recursive CTE + FTS5, CAS locators, статусы не повышать импортом; Zep/Graphiti/Neo4j/Mem0 runtime отклонить; ACE delta-playbooks. | Принять | Минимальный claims/evidence слой позже; никаких новых БД; ACE отложить. |
| A-E9.1 | Математического контура в активном дереве нет; нужен `math/` + Lean/mathlib; leanblueprint, Pantograph, lean4checker, Lean4Lean, grind, Loogle/LeanSearch/LeanFinder, doc-gen4. | Принять | Начать с pinned Lean/mathlib и одного-двух инструментов; остальное — по мере надобности. Не устанавливать всё сразу. |
| A-E9.2 | Первая задача: теорема достаточного условия EXP-003 + non-vacuity + контрпримеры necessity + запрет native_decide/sorry, replay. | Принять как кандидат-пилот | Не единственный вариант; утвердить математическую тему с владельцем. Требования к проверке (аксиомы, non-vacuity, replay) — правильные. |
| A-E9.3 | T1–T7 импортировать read-only с provenance, не повышая статусы; LeanGraph = code-map математики; тело = граф зависимостей/mappings. | Принять | После запуска MathObject-схемы и первого пилота. |
| A-E10.1 | Научные workers на CPython 3.14/uv; существующие Science.Core/EXP-001/003/004 сохранить; практический трек не реализован. | Принять | Workers детерминированные, артефакты в CAS; старые модели — пилотные данные. |
| A-E10.2 | Worker = чистая функция CAS→CAS, seeds/protocol hash, без скрытого состояния; cold-start benchmark; pixi/free-threaded позже. | Принять | Хороший контракт для experiment worker. Реализовать после минимального Workbench. |
| A-E11.1 | Eval/planted defects: Stryker.NET, Hypothesis state machine, CsCheck, Coyote/InterleaveX, Inspect AI, promptfoo, Terminal-Bench как ориентир. | Принять частично/позже | Нужны базовые тесты/фикстуры; mutation/stateful/concurrency инструменты — после MVP. Не тащить все фреймворки. |
| A-E11.2 | planted_defect_recall=1.0, denied_write_recall=1.0, pass^k ≥ порога; negative/benign контроли. | Принять с поправкой | Для актуальных ограничений (целостность артефактов, покрытие аудитов) — да; security-метрики H4 не в научном контуре. |
| A-E12.1 | Формальная верификация ядра: Quint/TLA+, Dafny→C#, Lean-инварианты, Cedar. | Отложить/отклонить сейчас | Огромная стоимость, не решает текущий bottleneck. Начать с обычных детерминированных тестов FSM; формальные методы — по реальной цене ошибок. |
| A-E13.1 | Windows-isolation: MXC/AppContainer/Job/ACL/WFP, H4 физические тесты deny/escape, positive controls. | Отложить в необязательный hardened-профиль | Владелец прямо сказал: безопасность в научном контуре не нужна. Сохранить старый код/эксперименты как справочные, не блокировать math. |
| A-E14.1 | Observability/UI: ILogger/ActivitySource, Aspire/Datasette/Spectre.Console — позже; jj/op-log как страховка; ast-grep/ArchUnit/import-linter как исполняемые нормы. | Принять частично | Минимальный append-only журнал событий и `mzf` статус — сейчас; все остальные инструменты — по потребности. GUI не строить. |
| A-4.1 | Аналоги JaCaMo/CArtAgO/Moise, stigmergy/CHAM, Orleans virtual actors, SWE-agent ACI, DGM/GEPA/ACE — доноры идей координационного субстрата. | Принять как концептуальный фон | Полезные метафоры (кабинет-как-долговечное состояние, среда-как-артефакты), не архитектурные зависимости и не доказательство новизны. |
| A-4.2 | «Proof-carrying self-modification», L1–L4 как инварианты, новая научная ниша на стыке DGM и Lean. | Отложить | Долгосрочное исследование; сейчас нет даже базового Workbench и первого math-объекта. Не включать в ближайшую очередь. |
| A-5.1 | План P0'→P6': re-pin; boot/ContextBundle; journal/recovery; Lean; H4 bake-off; CodeMap; E-pilot. | Принять с перестройкой | Берём P0'→P1' (частично), P2' (только task state/mailbox), P3' (Lean-пилот) в первую волну; P4' H4 — отклонить/отложить; P5' позже; P6' отложить. |
| A-5.2 | «Порядок критичен: P3' можно параллелить с P2', но не откладывать после P5'». | Принять | Согласуется с math-first: минимальный Workbench, затем math-пилот параллельно с развитием координации. |
| A-5.3 | Список «не делать»: свой терминал/GUI/agent loop, LangGraph/Temporal/MAF, vector/graph DB, LiteLLM, Linux/WSL, полный call-graph, persistent LLM daemon, CRDT, A2A/ANP, Mem0/Zep runtime, OTel, Mesa. | Принять | Соответствует принципу минимализма; зафиксировать как антискоуп ближайшей волны. |
| A-Q1 | Boot-поверхность: вариант A AGENTS.md+MCP resources + C ContextBundle compiler recommended. | Принять A (в виде короткой конституции+`mzf`) + C (позже) | B Agent Skills — vendor-specific, отложить; статический boot — только как минимальный указатель, не как носитель всей истины. |
| A-Q2 | Форма норм: A schema-first/FSM/gates + B Quint + C spec-compiler. | Принять A, отложить B, C как направление | Минимальные схемы и тесты; не строить компилятор спецификаций до появления реального дрейфа. |
| A-Q3 | Первая math-задача: A Lean EXP-003; B импорт T1–T7; C typed graph. | Принять A как кандидат, B позже, C как форму | Пилот выбрать с владельцем; T1–T7 — после схемы/кабинета; C — не самоцель. |
| A-Q4 | Mailbox/handoff: A typed outbox + claims; B A2A; C stigmergic board. | Принять A+C (упрощённо), B отложить | Внутренняя durable mailbox в SQLite + typed handoff/ownership; A2A — только внешний адаптер позже. |
| A-Q5 | Code-map: A Roslyn+SCIP+ast-grep+doc-gen4; C map-digest ~500 tokens; impact/trace позже. | Принять A+C после MVP | Сейчас только минимальная навигация по коду Workbench; полный охват языков отложить. |
| A-Q6 | Изоляция: A MXC, B AppContainer+identity+ACL+WFP, C capability broker+physical tests. | Отклонить для научного контура; оставить как optional hardened backlog | Прямое следствие уточнения владельца. Не тратить инженерные ресурсы и не блокировать math. |
| A-Q7 | Ось E: A DGM archive; B OpenEvolve/ShinkaEvolve micro-pilot; C proof-carrying self-modification. | Отложить B и C; A как архив идей | До первого math-результата и стабильного Workbench преждевременно. |
| A-Q8 | Страховка рабочих копий: A git worktrees; B jj op-log; C CAS-snapshot каждого edit. | Принять A; B опционально позже; C отклонить сейчас | Отдельные worktree/ветки на задачу, изменения фиксируются коммитами/патчами. |
| A-S8 | Самопроверка: пины и тарифы — снимок; CI runner ≠ Win11; MXC не панацея; Coyote maintenance; не выдумывать звёзды; новизна не доказана. | Принять как методологические ограничения | Учитываем: локальные замеры и тарифы перепроверять; не использовать popularity как критерий; не обещать novelty. |
| A-S9 | Итоговая формула: не переписывать, компилировать нормы, достроить окошко и журнал, поднять математику, сузить code-map, проверить изоляцию, заложить proof-carrying evolution. | Принять с изъятиями | Первые три пункта — да; code-map после MVP; H4 и self-modification — вне активной очереди. |

---

## 3. Покрытие Audit B — `EXT-AUDIT-AGENT-WORKBENCH-001`

| ID | Тезис / предложение аудита | Решение | Обоснование и место в плане |
|---|---|---|---|
| B-0.1 | Не начинать с нуля; сохранить ядро третьей итерации; agent native loop, external control plane, code/science/math разделение, честные статусы. | Принять | Совпадает с синтезом. Сохраняем не все security-детали, а проверенные принципы и примитивы. |
| B-0.2 | Главный дефицит — машинно-исполняемое рабочее пространство агента (Agent Workbench), а не ещё один framework/менеджер. | Принять | Это главный архитектурный вывод обоих аудитов. Реализуем тонкий Workbench. |
| B-0.3 | Новый или перезапущенный агент не помнит разговоры; bootstrap + сохранённый курсор. | Принять | `mzf`/`workspace.bootstrap` + event cursor. |
| B-0.4 | Научная литература и эксперименты обслуживают MathObjects; math связывает среды. | Принять | Зафиксировать как принцип модели данных и очереди. |
| B-1.1 | Аудит read-only по master; не доказаны локальная Win11, полноценный Goose, MCP gateway, recovery. | Принять | Мы теперь частично закрыли локальное наблюдение среды, но не интеграцию. Не повышать статусы. |
| B-1.2 | CI run 51516834097 — hosted `windows-latest`, не Win11-сертификат. | Принять | Локальные проверки — отдельные свидетельства; CI — только сигнал. |
| B-2.1 | Таблица активной архитектуры: PowerShell/run.ps1, C# .NET 10 Host, ACP adapter, AppContainer/Job, SQLite, CAS, Code Intelligence, Science core, Lean как цель. | Принять как фактическое описание | Совпадает с репозиторием; для нового научного контура AppContainer/Job/security-часть исключаем из активного пути. |
| B-2.2 | Native harnesses — верное решение; не переписывать agent loop/model/compaction/tools/plugins. | Принять | Главный инвариант. |
| B-2.3 | Supervisor уже реализует Main + 4 worker-роли, ACP session, PID/start time, AppContainer per process, stop/cascade. | Принять факт | Использовать как возможный capability adapter, но не как обязательную топологию. Владелец говорит о произвольном числе subagents. |
| B-2.4 | Supervisor — лишь процессово-сессионная группа; нет очереди, mailbox, ownership, handoff, review, recovery. | Принять | Именно это достраивает Workbench; security-часть не нужна. |
| B-2.5 | Broker имеет authority, actor binding, lease, idempotency, audit, outbox, journal, wire JSON, artifact quarantine; SQLite single-writer/WAL. | Принять как существующие примитивы | Переиспользовать модель данных/журнал/аудит; убрать security-лексику из пользовательской логики. Всё, что нужно для доверенной локальной системы, — транзакции, уникальность, история. |
| B-2.6 | MCP gateway components exist, production wiring incomplete; tools only task.describe/evidence.read/task.checkpoint.append; no resources/prompts/tasks extension. | Принять | Значит, Workbench API нужно явно проектировать. Реализацию ведём не через per-agent gateway, а через один локальный MCP-сервер. |
| B-2.7 | Goose 1.44.0 доказан только до ACP initialize; session/new, prompt, inference, MCP tool call, cancel/resume, recovery не доказаны. | Принять | Позже подтвердить на реальном harness; сейчас не блокировать математику полной security-интеграцией. |
| B-2.8 | Code Intelligence: Roslyn C# + SQLite + read-only MCP; шесть групп запросов; ограничения MSBuild/UNKNOWN/freshness; нет Python/Lean/impact. | Принять | Сохранить как узкий инструмент; расширение — после MVP. |
| B-2.9 | Математического workbench нет: нет пути MathObject→...→Lean proof/result; литература/эксперименты не связаны. | Принять | Первый math-вертикаль и MathObject-схема — приоритет после минимального ядра. |
| B-2.10 | H4 не закрыт: AppContainer/Job/ACL/probes частичны; network inconclusive; handle-relative reads не полный CAS; memory/resource limits не проверены. | Принять факт, отклонить как блокер научного контура | У нас нет untrusted workload; безопасность научного контура — целостность артефактов, а не H4. |
| B-2.11 | `run.ps1` — operator/engineering CLI, не role-scoped рабочий терминал; нет единого agent/workspace/task CLI. | Принять | Создаём `mzf` как agent-facing CLI/MCP. |
| B-3.1 | Нет набора операций входа/ориентации/работы/сообщений/поиска/математики/checkpoint. | Принять | Все перечисленные операции — требования к Workbench API v1/v2. |
| B-3.2 | Статический текст не гарантирует прочтение/актуальность/правильную роль; состояние может. Нужно различать policy-code, state records, data in CAS, view/ContextBundle, text as projection. | Принять | Ключевой принцип. Политика в коде/схемах; состояние в SQLite; артефакты в CAS; brief — сгенерированная проекция. |
| B-3.3 | Не коммитить каждое изменение рабочего состояния в код; это смешивает policy/data, создаёт commit/CI-шум и ломает prefix-стабильность. | Принять | Важная поправка к моему прошлому ответу. Коммит — для политики/кода; статусы/сообщения/задачи — в БД; научные артефакты — в CAS/при необходимости экспорт. |
| B-4.1 | Агент — сменный процесс; durable: Task, WorkItem, ownership, dependencies, decisions, artifacts, mailbox, checkpoints/cursor, ContextBundle, refs, budgets/capabilities, results/review. Native session — ускоритель, не истина. | Принять | Список становится минимальной моделью данных Workbench. Термины security-прав (capabilities) заменить на область видимости/роль. |
| B-4.2 | `workspace.bootstrap` за один вызов возвращает agent/role/task/mission/assignment/state/colleagues/inbox/contextRefs/capabilities/budget/cursor; всё task-scoped, версионировано, с ссылками, cold-start. | Принять концепцию; упростить | Реализуем версию 0 с главными полями; capabilities/бюджет — информационно, а не security. Точный JSON — предмет контракта. |
| B-4.3 | API-таблица `workspace.bootstrap/delta`, `work.*`, `agent.directory/inbox.*/message.*`, `artifact.stage/seal`, `evidence.read`, `code.*`, `math.*`, `task.checkpoint.append`; не реализовывать всё сразу. | Принять как каталог операций | v1: bootstrap, task list/get/claim/complete, message send/inbox/ack, artifact put/get, evidence add/read, checkpoint append, workspace delta. Остальное позже. |
| B-4.4 | Почта должна быть broker/medium-mediated, не p2p; сохранять offline, idempotency, delivery/ack, после cold start. | Принять | Реализуем на SQLite в одном локальном процессе/библиотеке. Слово «broker» здесь = общий API/сервис, не security-граница. |
| B-4.5 | Типы сообщений: question, information_request, artifact_ready, review_request, review_result, handoff, blocked, decision_proposal, decision_accepted; сообщение ≠ результат; handoff атомарен; доставка подтверждается. | Принять | Типизированные message records + ссылки на артефакты. Handoff меняет owner/claim и создаёт сообщение в одной транзакции. |
| B-4.6 | WorkItem DAG: objective/scope/inputs/outputs/acceptance/deps/owner/status; CAS ownership; два агента не владеют одновременно; reviewer независим; worker не может сам принять; небольшая FSM + SQLite. | Принять | Реализуем простую FSM (draft/ready/claimed/in_progress/awaiting_review/accepted/blocked/rejected/cancelled) с compare-and-set. |
| B-4.7 | Workspaces: собственные AppContainer/Job/lease, ограниченный доступ; file claims/worktrees; main интегрирует; роль ≠ полномочие. | Принять частично | Отдельные рабочие каталоги/worktrees и filed claims — да; AppContainer/Job/security-lease — нет. Роль = профиль/область видимости, не authority. |
| B-4.8 | Таблица видимости Main/Planner/Implementer/Researcher/Reviewer; 5 процессов не вечная константа; role registry + назначение по capability/WorkItem. | Принять | Сделать роли профилями с областью видимости; произвольное число работников ограничивать лишь реальными ресурсами/бюджетом. |
| B-5.1 | Три слоя памяти: invariants/policy (стабильны), durable operational state (истина), learned procedures/playbooks (с тестами/provenance). | Принять | Отображаем на код-политику, SQLite, библиотеку рецептов. Playbook не становится правилом без проверки. |
| B-5.2 | Context Compiler строит минимальный task-scoped ContextBundle с версией/digest/cursor/manifest; детерминизм; stale cursor detection; не весь transcript. | Принять | v1 — `mzf` brief; v2 — полноценный компилятор после MVP. Детерминизм и manifest включены в критерии. |
| B-5.3 | Checkpoint — не пересказ: этап, done/todo, следующий шаг, вопросы, решения, refs, тесты, ресурсы, claims, cursor; prose только дополнение. | Принять | Схема `task/checkpoint` в v1. Валидатор проверяет структурные поля. |
| B-5.4 | Исследования памяти (MemoryAgentBench, EvoMemBench, LongMemEval/V2): длинный контекст — сильный baseline, память не универсальна; retrieval не замена истине; собственный cold-start benchmark. | Принять | Не внедрять «модную память»; сначала точное состояние+ссылки; измерять на своих задачах. |
| B-6.1 | Durable memory ≠ prompt cache; cache не almacen истины и не гарантирует hit между harness/provider. | Принять | Хранить знания только в БД/CAS; кэш — только оптимизация. |
| B-6.2 | Меры для кэша: стабильный prefix, volatile в конце, canonical serialization, не перегружать prefix, измерять cached/uncached/cache write/cost/latency, не хранить логику в кэше, оценивать полный cost vector. | Принять | Входит в дизайн `mzf` и ContextBundle; метрики добавить в журнал. |
| B-7.1 | ACP — один из адаптеров для process/session lifecycle, не единственный и не durable mailbox. Codex App Server может быть богаче. | Принять | Наш основной agent-facing интерфейс — MCP/CLI; ACP оставить для тех harness, которые он покрывает. |
| B-7.2 | MCP — рабочий интерфейс агента; tool surface task-scoped; текущая идея gateway, где host связывает соединение с агентом, правильная; закончить live wiring. | Принять концепцию, изменить реализацию | Используем локальный MCP-сервер `mzf` без per-agent pipe/ACL; связывание identity — через параметр подключения/сессию, не через security handshake. |
| B-7.3 | A2A — внешний ориентир (Message≠Artifact), не внутренняя база истины; внутренняя durable почта — в собственном журнале. | Принять | A2A отложить; типы artifact/message использовать. |
| B-7.4 | MCP Tasks extension (draft) — только для долгих операций, не доменная модель. | Принять | Не использовать сейчас. |
| B-7.5 | Композиция: ACP/AppServer/API — lifecycle harness; MCP — инструменты; internal mailbox — координация; A2A — внешний мост. | Принять | С оговоркой: lifecycle harness не обязателен для всех; harnesses могут подключаться независимо. |
| B-8.1 | Native harness/agent runtime проекты (DSH, OpenHands, Goose, Codex App Server, LangGraph, MAF) — не заменять на один framework; учиться у plugin/event моделей. | Принять | Не тащить их runtime в ядро; заимствовать идеи событий/tool registry. |
| B-8.2 | Durable workflow (Temporal, MAF Durable, Restate, LangGraph) не внедрять; сравнивать позже при bottleneck. Magentic-One ledger идея, но машинный durable. | Принять | Своя маленькая FSM+SQLite. |
| B-8.3 | Code Intelligence: Tree-sitter, SCIP, Codebase Memory, CodeGraph-Rust — источники/компараторы; не писать все парсеры с нуля. | Принять | Сохранить существующий Roslyn-индекс; после MVP точечно добавлять AST/SCIP/компараторы. |
| B-8.4 | Межагентная топология (ACTS, DecArena, Magentic-One): не всем общаться со всеми; routing по роли/зависимостям; parallel only if pays off. | Принять | Сначала Main+1–2 worker; метрики coordination overhead/parallel benefit. |
| B-9.1 | Сохранить: Windows/.NET, native harnesses, SQLite/CAS, broker primitives, разделение карт, UNKNOWN, pinning, separate statuses. | Принять кроме security-части broker | Broker security (capabilities, leases, revoke, idempotency/outbox) сохранить как optional/архив; в Workbench — только нужные для целостности части. |
| B-9.2 | Изменить приоритет: не новая security-проба, а сквозная вертикаль рабочего места на mock + одном реальном harness; write/execute сначала read-only до H4. | Принять первую половину, отклонить H4-гейт | Реальную вертикаль делаем; но trusted local scientific harnesses не ждём H4. |
| B-9.3 | Роли — machine-readable registry и capabilities; 5 процессов — стартовый cap, не вечная истина. | Принять | Сделать profiles; ограничение по ресурсам/бюджету, не по числу 4. |
| B-9.4 | Разделить persistence процесса и агента: процессы можно перезапускать; native resume — оптимизация. | Принять | Обязательный cold-start без истории чата. |
| B-9.5 | Не делать сейчас: свой loop, AutoGen/LangGraph/Temporal/MAF, vector DB, GUI, commit каждого контекста, отдавать весь проект агенту. | Принять | Антискоуп ближайшей волны. |
| B-10.1 | MathObject с полями kind/canonical_form/symbols/assumptions/derivation/lean_ref/computation_refs/evidence_refs/applicability/mapping_hypotheses/counterexamples/maturity/review; статусы не схлопывать. | Принять | Схема v0 после Workbench core; все поля статусов раздельны. |
| B-10.2 | Путь Source→snapshot→evidence→Claim→MathObject→proof/model→prediction→experiment→result→review; no silent auto-promotion; no summary instead of locator. | Принять | Становится процессом/типами данных для math+literature+experiment. |
| B-10.3 | Три раздельных графа: code, scientific evidence, mathematical; typed references, не сливать. | Принять | Зафиксировано в дизайне. |
| B-10.4 | Первый math specialist: 10 шагов от источников до предсказания и передачи экспериментатору; инфраструктурные synthetic fixtures разрешены до DoD. | Принять | Стартовать с сокращённого цикла: MathObject → Lean/assumptions → review; полный 10-шаговый — после MVP. |
| B-11.1 | Phase 0: контракты workspace/message, JSON schemas, role registry, ContextBundle manifest, FSM, delivery/ack; не менять kernel в ходе задачи. | Принять сокращённо | Сделать черновики схем и минимальные контракты; не писать десятки страниц. |
| B-11.2 | Phase 1: доделать staging+named-pipe+gateway+ACP MCP registration; реальный session/new→prompt→tool call→events→cancel; read-only tools; write/execute до H4. | Отклонить в этой форме; принять цель «реальный harness» | Per-agent gateway/H4 не нужны. Вместо этого: один локальный MCP-сервер `mzf`, подключить DSH + второй harness, проверить реальный bootstrap/task/message/artifact. |
| B-11.3 | Phase 2: durable mailbox, WorkItems, claim/release/handoff, review, retry/ack, привязка к lease, offline tests. | Принять, кроме lease | Почта/задачи/claim/handoff/review/идемпотентность = ядро Workbench. |
| B-11.4 | Phase 3: Context Compiler, delta cursor, manifest, сравнение с long-context/RAG, 10× replay, cold-start на новой session/harness. | Принять после MVP | Качественная цель; 10× replay и cold-start — обязательные тесты. |
| B-11.5 | Phase 4: Code Intel через broker, freshness/dirty digest, search/def/callers/callees/trace/impact, Tree-sitter + adapters, сравнить CodeGraph-Rust/Codebase Memory. | Принять позже | После Workbench core и первого math-пилота. |
| B-11.6 | Phase 5: MathObject/Claim/etc schemas, Lean pinned, declarations↔MathObjects, units, counterexamples, neutral synthetic E2E. | Принять | Math-пилот и MathObject v0 — приоритет ранней волны. |
| B-11.7 | Phase 6: H4 и operational recovery (ACL/AppContainer/LPAC/network/handles/Job/pipe/crash). | Отложить/исключить из научного плана | Безопасность не требуется владельцу в этом контуре. |
| B-11.8 | Phase 7: сквозной Infrastructure DoD на Windows runner; только после него substantive mathematics/experiments. | Отклонить как gate; принять как более поздний интеграционный тест | Не ждать полного DoD. Минимальный Workbench → математика параллельно. Полный аудит-интеграция позже. |
| B-12.1 | Метрики: cold-start orientation, state reconstruction, handoff correctness, lost/duplicate/claim conflict, code map precision/recall, stale detection, math provenance, context size, cache economics, coordination overhead, review yield, recovery. | Принять выборочно | Первая волна: orientation success, state reconstruction, lost/duplicated messages, math provenance, context tokens/cache if available, coordination overhead. Остальные — по мере появления подсистем. |
| B-12.2 | Сравнивать multi-agent с single-agent на одинаковой задаче/модели/бюджете; агенты оправданы только измеримым выигрышем. | Принять | Ввести baseline и не запускать толпу ради толпы. |
| B-13.1 | 12 принципов (agent disposable, identity≠memory, task state executable, messages durable, artifacts separate, context compiled, authority external, unknown stays unknown, graphs separate, cache optimization, parallelism pays, harnesses replaceable). | Принять | Это и есть краткая конституция Workbench. «Authority external» переосмыслить без security: ownership/роль как данные, не prompt. |
| B-13.2 | Уникальность синтеза не доказана; не утверждать, что такого не было у других. | Принять | Честно: это наша сборка известных идей, а не заявление о новизне. |
| B-14.1 | Не переделывать платформу; последовательность: gateway → bootstrap → mailbox → DAG → ContextCompiler → CodeIntel → MathObject → H4. | Принять с изменением порядка | Убираем gateway/H4 как обязательные; начинаем с тонкого Workbench + математического пилота, затем mailbox/queue/context/code-map. |

---

## 4. Где аудиты расходятся и что выбираем

| Вопрос | Audit A (Claude) | Audit B (GPT) | Решение главного |
|---|---|---|---|
| Объём переписывания | Не переписывать; сохранить .NET/брокер/security-вертикали | Не переписывать; сохранить ядро, добавить Workbench | Не переписывать код; изменить продуктовый фокус. Heavy security-слой не считать частью научного продукта. |
| Безопасность/H4 | H4 как обязательный этап P4, физические тесты | Phase 6 H4 до DoD; write/execute до H4 закрыты | **Отклонить как gate научного контура.** Доверенные локальные harnesses. Целостность результатов — write-once CAS, provenance, frozen protocol. H4 — optional future for untrusted. |
| Первый приоритет | Boot/ContextBundle, потом Lean-теорема EXP-003 | Gateway + реальный harness, потом mailbox/DAG/Context | Тонкий Workbench v0 + подключение DSH/второго harness + math-пилот. Без per-agent Gateway/ACL. |
| Математика | Поднять приоритет, Lean EXP-003 | MathObject/workbench после инфраструктурных фаз; Infrastructure DoD до математики | **Math-first:** после минимального Workbench (bootstrap/task/message/artifact) сразу первый Lean/MathObject-пилот, параллельно с развитием Workbench. Не ждать DoD. |
| Масштаб оркестрации | MAF/Temporal/Quint позже; 5 процессов стартовый cap | Dynamic roles, 5 не догма; не внедрять frameworks | Роли-профили, произвольное число работников в пределах бюджета; простая FSM+SQLite, без workflow-движков. |
| Кодовая карта | Roslyn + SCIP + ast-grep + map digest | Tree-sitter/SCIP/CodeGraph-Rust/Codebase Memory + native adapters | Начать с существующего Roslyn-ядра; расширять позже по измеренной потребности. Не блокирует MVP. |
| Аудиты/очереди | Не рассматривает как отдельную систему | Не рассматривает | Добавляем как обязательный первый класс: raw audit → coverage ledger → dispositions → goal queue. Это не было включено владельцем в тексты аудитов; фиксируем явно. |

---

## 5. Предлагаемая очередь целей главного агента (draft)

Одна очередь, научные и ненаучные цели вместе. Приоритеты — не догма; главный может менять их без согласования. В скобках — источник.

### P0 — инфраструктура разбора, без которой мы снова потеряем решения

- **G0.1 Приём аудитов как система.** Схема: `Audit` (id/source/model/date/raw_hash/status), `AuditBlock` (raw paragraph reference), `AuditDisposition` (block_id, verdict, rationale, evidence_ref, target_goal_id). `mzf audit ingest <file>`, `mzf audit status`, `mzf audit dispose ...`, `mzf audit close` — запрет закрытия при непокрытых блоках. (Владелец; не входило в аудиты.)
- **G0.2 Очередь целей `goal queue`.** Типы (science/infra/audit/bug/math/experiment), priority, dependencies, status, owner, source audit ids, rationale. `mzf goal add/reorder/merge/split`, `mzf queue show`, `mzf next`. Главный имеет полное право менять; работники получают только назначенные/доступные им элементы. (Владелец.)
- **G0.3 Журнал решений и состояния.** Решения/причины/приоритеты — append-only records, не пересказ чата. Owner-сообщения превращаются в `decision`/goal records. (Аудит B: decisions durable; наш вывод из требований владельца.)

### P1 — минимальный Agent Workbench (научный контур)

- **G1.1 Кабинеты.** `mzf` CLI + MCP-сервер (stdio) + SQLite. Кабинет: id, роль-профиль, harness/model (информационно), workspace, inbox, cursor, active work. `mzf` выводит актуальный brief из состояния; `workspace.bootstrap` через MCP возвращает тот же структурированный объект.
- **G1.2 WorkItems и claims.** `work.list/get/create/claim/release/complete`, простая FSM, compare-and-set, зависимости; role-visible selection. Отдельный рабочий worktree/каталог на claim. Reviewer не может быть автором проверяемого артефакта.
- **G1.3 Durable mailbox.** `message.send`, `inbox`, `ack`, reply/review/handoff; offline-получатель; delivered/acked; dedupe по message id. Handoff атомарно меняет owner и создаёт message. Сообщение ссылается на артефакт, а не заменяет его.
- **G1.4 Артефакты и evidence.** `artifact.put/get` (write-once SHA-256), `evidence.add/read` (source locator, excerpt/hash), минимум полей для воспроизводимости. Научные результаты не перезаписываются; новая версия ссылается на предыдущую.
- **G1.5 Checkpoints/events.** `checkpoint.append` со структурными полями, `event cursor`/`workspace.delta`. Перезапуск агента и новая harness-сессия продолжают с того же состояния. Cold-start smoke test.
- **G1.6 Подключение harnesses.** DSH (Main) и один второй harness (Devin/Goose/Codex — что окажется удобнее локально) читают/пишут через `mzf`/MCP. Никаких AppContainer/Job/ACL/per-agent gateway.

### P1-Parallel — первый математический пилот

- **G2.1 MathObject v0 + Lean project.** Выбрать с владельцем один объект/теорему (кандидат — `CycleRecoveryBound`, но не автоматически). Зафиксировать Lean/mathlib, assumptions/domain/units, proof или контрпример, non-vacuity, `#print axioms`, replay; отчёт и артефакт в CAS.
- **G2.2 Научная карта.** Минимальные типы: Claim, Evidence/Source, Run, Review. Связать с MathObject; не строить большой граф заранее.
- **G2.3 Три раздельные карты** (code/evidence/math) как разные таблицы/пространства ссылок; не смешивать.

### P2 — после работающего MVP

- **G3.1 ContextBundle v1 / cache-friendly brief.** Детерминированная сериализация, manifest включённого/исключённого, digest, stale cursor, 10× replay; стабильный префикс, tool-схемы; измерение токенов/кэша, где доступно.
- **G3.2 Code map для Workbench.** Подключить существующий Roslyn index к `mzf code ...`; freshness/dirty-tree digest; map-digest в brief; позже Python/Lean/SCIP/Tree-sitter.
- **G3.3 Роли-профили и масштабирование.** registry ролей и областей видимости, возможность >4 работников; реальные замеры пользы параллелизма против single-agent baseline.
- **G3.4 Literature/experiment workers.** Привязать литературу к MathObject/claims (source locator), эксперимент — к протоколу/прогону/артефактам; workers на CPython/uv, детерминированные run manifests.
- **G3.5 Углубить аудит-процесс.** Автопроверка покрытия блоков, отчёты по каждому аудиту, связь disposition→goal→change→review.

### P3 — отложено / не делать в научном контуре

- H4/AppContainer/Job/named-pipe/MCP per-agent gateway/security leases — только optional hardened архив; не развивать сейчас.
- MAF/Temporal/LangGraph/Restate, vector DB, собственный GUI, Django/веб-панель — не сейчас.
- DGM/OpenEvolve/proof-carrying self-modification, формальная верификация ядра Quint/Dafny — после первого рабочего научного цикла.
- Полный межъязыковой call graph/impact/trace, все eval-фреймворки — после MVP.

---

## 6. Что обязательно сказать следующим аудиторам

1. В проекте **нет** готовой системы приёма внешних аудитов: сейчас это ручной разбор; нет покрытия «каждый блок аудита → решение с обоснованием → goal», нет статусов аудита, нет запрета закрыть аудит с пропусками.
2. В проекте **нет** единой очереди целей главного агента; существующие планы/списки — статическая проза, а не управляемая машина целей с приоритетами, зависимостями, назначением, аудит-ссылками и автоматическим выбором следующего шага.
3. Нужна помощь следующих аудиторов: **спроектировать максимально полезную систему (а) разбора внешних аудитов и (б) очереди целей**, а также оценить, где она должна храниться/исполняться в Workbench (SQLite-схема, CLI/MCP-команды, гейты, формат coverage ledger, связь с задачами/решениями), не усложняя без нужды.
4. Проверить, не противоречит ли наша новая рамка «доверенные harnesses, без H4» научной целостности и воспроизводимости; если да — предложить минимальные integrity-меры без security-театра.
5. Оценить предложенную очередь P0–P3 и первый math-пилот; предложить, что поднять/опустить/объединить.

---

## 7. Открытые вопросы (для владельца и следующих аудиторов)

### Для владельца / Main

1. Какой первый математический объект/теорема? Брать ли `CycleRecoveryBound`/EXP-003 как пилот или начать с другого, более центрального для «слона»?
2. Кто/что является первым вторым harness для MVP: Devin Desktop, Goose, Codex CLI или DSH-воркер? Работает ли Devin на этой же машине и имеет ли доступ к локальному MCP/CLI?
3. Нужно ли уметь главному самому запускать новые harness-сессии (через ACP/Codex app-server/CLI), или работники подключаются уже запущенными пользователем/главным через `mzf`?
4. Как главный понимает, что ему можно выдавать работнику роль (например, Reviewer)? Роль-профиль + trust by user? Нужно ли формальное подтверждение владельца для новых ролей или только для доступа к его личным данным?
5. Где хранить рабочие данные Workbench: в отдельном каталоге вне Git (например `%LOCALAPPDATA%\Marfagenez`) или в репозитории? Как делать экспорт артефактов для аудиторов/GitHub?
6. Нужна ли авторизация/подпись сообщений между harnesses, или достаточно локального доверия и журнала авторства?
7. Каков стартовый лимит работников/бюджета и кто его задаёт: владелец, главный, конфиг? Нужно ли автоматически измерять стоимость и останавливать лишнее?
8. Допустимы ли «экспериментальные» сообщения/задачи вне формальной очереди или всё должно проходить через `mzf` (иначе учёт потеряется)?

### Архитектурные / для следующих аудиторов

9. Достаточно ли **одного локального MCP-сервера + CLI** (stdio) как универсальной рабочей поверхности, или нужен долгоживущий локальный HTTP/daemon для push-уведомлений и нескольких harness сразу?
10. Как harness узнаёт свой кабинет/agent_id без ввода пользователя: env-переменная, URL/имя канала, заранее выданный `mzf attach <invite>`? Кто создаёт и связывает учётку с MCP-соединением?
11. Как реализовать «одно действие bootstrap» в реальных harnesses, у которых нет автоматического вызова специального tool при старте? Нужен ли wrapper/launcher или достаточно короткой фразы в задании?
12. Нужно ли иметь отдельный процесс-демон для уведомлений (inbox), или polling `/inbox` из harness достаточен на первом этапе? Какие требования к латентности?
13. Как кодировать состояние WorkItem и сообщений: отдельные SQLite-таблицы и event log + проекции, или event-sourcing целиком? Где граница сложности, чтобы не получить вторую «Бухер».
14. Как гарантировать, что два harness одновременно не возьмут один WorkItem без security-lease: compare-and-set в одной SQLite-транзакции? Достаточно ли «мягкого» claim с истечением/подтверждением?
15. Что делать, если работник «забыл» отправить ack/сообщение: автоматический retry, переназначение, эскалация Main? Как отличить «умер» от «долго думает» в доверенном контуре?
16. Какой минимальный ContextBundle v0 нужен, чтобы новый агент реально начал работу с первого шага? Какие поля обязательны, какие — ссылки? Как измерить «ориентацию» (тест с frozen вопросами)?
17. Можно ли сделать **один и тот же короткий system prompt** для всех ролей/задач, а роль/задачу отдавать только tool-ответом? Как это скажется на качестве и на кэше?
18. Как измерять cache hit/cost, если harnesses (DSH/Devin/Goose) по-разному раскрывают usage провайдера? Нужен ли собственный прокси-учёт или достаточно пассивного журнала?
19. Какие 3–5 метрик первой волны реально собрать без нового instrumentation? (предлагаю: cold-start success, lost/duplicate messages, tokens to first useful action, provenance completeness MathObject, coordination overhead vs single-agent).
20. Нужен ли **Audit coverage** на уровне абзацев или каждого предложения? Как автоматически определить неделимые пункты, не заставляя агента раздувать таблицу? Достаточно ли требования: каждый абзац исходника имеет ≥1 disposition, а связанные предложения группируются?
21. Какой статус присваивать спорным утверждениям аудита без доказательства: `needs_verification` с владельцем/экспериментом? Кто и когда закрывает такие вопросы?
22. Должна ли очередь целей быть одной плоской таблицей с priority/dependencies или иерархическим DAG (goal → subgoal → work item)? Как Main переставляет приоритеты и как это отражается на уже выданных claim?
23. Как аудит-пункты автоматически создают/меняют цели: `AuditDisposition → Goal` через CLI-команду Main или автоматически по verdict=accept? Кто предотвращает дубли?
24. Что считать «policy» и что «state» в Workbench: например, переход WorkItem в Accepted — policy/код или state-запись? (Очевидно state; нужна проверка, что код не коммитится при каждом изменении.)
25. Нужно ли хранить решения владельца отдельно от решений Main (decision record с автором/временем/областью)? Как затем восстанавливать контекст после сжатия сессии Main?
26. Как быть с задачами, которые Main выполняет сам, без worker: создавать ли для них WorkItem/кабинет и проходить тот же state machine? (Предлагаю да — для единообразия и восстановления.)
27. Какая роль Code Intelligence в MVP: только навигация по коду Workbench или ещё и обязательная проверка изменений? Как не сделать карту источником ложной уверенности?
28. Нужно ли ограничить область первого math-пилота одним объектом/теоремой и не строить общую MathObject-схему до его завершения? Как избежать overfitting схемы под один пример?
29. Стоит ли вообще сохранять старые security-компоненты в основном репозитории/CI или перенести в `experimental/` с отдельным workflow, чтобы они не тормозили научный контур?
30. Какой критерий готовности первой волны считает владелец достаточным, чтобы перейти к содержательной математике: один работающий `mzf`-кабинет + один MathObject в Lean + сообщение между двумя harnesses — или что-то ещё?

---

## 8. Что я предлагаю сделать немедленно после согласования

1. Утвердить новую рамку (доверенные harnesses; H4 — не гейт; один общий Workbench).
2. Закрыть/заморозить PR #125 и #120 как security-ветку, не тратить на них CI.
3. Реализовать G0.1–G0.2 (audit ledger + goal queue) как часть `mzf` MVP.
4. Реализовать G1.1–G1.6 минимальный Workbench; подключить DSH и второй harness.
5. Запустить один math-пилот (G2.1): выбрать объект, Lean/mathlib, артефакт, независимый review.
6. После работающего среза — собрать фактические метрики и отдать следующий аудит уже на реальную систему, а не на прозу.

*Этот документ не меняет канонические планы, код и не закрывает ни один существующий аудит. Он фиксирует разбор двух полученных аудитов и предложение главного агента.*
