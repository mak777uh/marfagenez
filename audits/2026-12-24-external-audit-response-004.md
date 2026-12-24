Принял бриф EXT-AUDIT-BRIEF-AGENT-WORKBENCH-004. Работаю как внешний аудитор в составной роли: архитектор агентных сред + формальная математика (Lean) + инженерия графов знаний/научных данных + оценка harness/моделей. Сначала проверю факты по репозиторию (как требует §0.2 и §8), затем отвечу на все 35 вопросов §7 с вердиктами по §5.
Прочитал бриф целиком и проверил его факты по репозиторию (master `5d8b306e`, brief-commit `dacd1bc`, PR #120/#125/#126, `marfagenez1/kg`, `harness/registry.json`, `science/`, `recovered-historical-intake/`, внешний поиск по harness/протоколам). Ниже — готовый артефакт-ответ для `audits/2026-12-24-external-audit-response-004.md`. Ключевыеcatchи фактчека: **PR #126 не подтверждён «зелёным»** (API: `mergeable_state=unstable`), в `kg/` есть незадокументированные в брифе активы (`meta.json` с 8 инвариантами и frontier, `literature-schema.json` v1, `lean-formula-links.json` с честными метками «ДРУГАЯ_МОДЕЛЬ/СЛАБЕЕ»), `lines.jsonl` из брифа实际上是 `lines.json`, а кандидаты Kilo/Devin отсутствуют в `harness/registry.json`.

---

# EXT-AUDIT-RESPONSE-AGENT-WORKBENCH-004

**Дата:** 2026-12-24 · **Аудитор:** внешний read-only аудит (ракурсы: архитектура распределённых систем, формальная верификация/Lean, knowledge graphs & scientometrics, agent-harness evaluation)
**Вход:** `audits/2026-12-24-agent-workbench-final-audit-brief-004.md` @ `dacd1bc5` (43 100 B, 236 строк)
**Код-снимок:** master `5d8b306e` · **Метод:** факты проверены по GitHub API/raw-файлам; код не исполнялся; `marfagenez1` не запускался; веб-факты о harness — documentation-level, не host-verified.
**Статус:** рекомендательный. Read-only соблюдён.

**Резюме (вердикт):** архитектуру §5 **утвердить с 7 поправками** (§2 ниже). P0 начинать сразу после разбора этого ответа. Главный новый вопрос (графы) решаем: **один SQLite с typed refs + перенос из первичных источников (`claims.jsonl`/`definitions.jsonl`/docs), не из производного `nodes.jsonl`; публикационный граф — на базе уже существующего `literature-schema.json` v1 + OpenAlex; первый math-цикл — на 25 формулах frontier без свидетельств.** Главный неучтённый риск — не архитектура, а **наследование ложных formal-связей и статусов** из архива (доказательства «adjacent_model/weaker_case» ≠ формализация формулы).

---

## 1. Фактчек брифа (проверено, а не принято на веру)

| # | Утверждение брифа | Вердикт | Свидетельство |
|---|---|---|---|
| 1 | kg: 1644 узла / 1624 ребра; formula 36, definition 11, claim 270, evidence 714, experiment 603, archived_run 5, gap 3 | **ПОДТВЕРЖДЕНО** | `kg/INDEX.md` + `kg/meta.json` (counts совпадают; ещё correspondence 2) |
| 2 | `kg/lines.jsonl` | **УТОЧНЕНО** | фактически `lines.json` (2 461 B) + `lines-map.json` + `parse_lines.py`; `lines.jsonl` нет |
| 3 | Состав `kg/` (graph.json, claims, definitions, nodes, bridges, candidates, contradictions, kg.py, migrate.py) | **ПОДТВЕРЖДЕНО + ДОПОЛНЕНО** | есть также `meta.json`, `literature-schema.json`, `lit-refs.json`, `literature-overrides.json`, `legacy-isolated.json`, `reachability-report.json`, `evidence_paths.json`, `cargo-tests.jsonl`, `archived-runs.jsonl`, `embeddings.bin` (2,5 MB), `eval/`, `lit/` — в брифе не названы |
| 4 | Статусы/ошибки не наследуются автоматически | **ПОДТВЕРЖДЕНО КАК НЕОБХОДИМОЕ** | `meta.json`: epistemic established 533 / hypothesis 1001 / refuted 80 / bounded 30; provenance verified_agent 1508 / extracted 136; **`human_confirmed: []` — ни один узел не подтверждён человеком**; все статусы машинные |
| 5 | «1644 узла» как объём миграции | **УТОЧНЕНО** | из них ~1317 — experiment+evidence (машиногенерированные run-записи, `has_data` 507, `generated_by` 428); математическое ядро = 36 F + 11 def + 270 C + 3 gap + 2 corr ≈ 322; 136 L-узлов — литература |
| 6 | Frontier | **НОВЫЙ ФАКТ** | `meta.json.frontier.without_evidence` = **25 формул** (F-002…F-033); `extracted_only` = 136 (в осн. L-узлы); `refuted_still_referenced` = 0; 8 исполняемых инвариантов; 10 research-lines; hash графа — **16 hex (64 бит), не SHA-256** |
| 7 | `lab/lean-formula-links.json` как источник | **ПОДТВЕРЖДЕНО + КРИТИЧНО** | файл существует; relation ∈ {implements, adjacent_model, weaker_case}; review_status ∈ {unreviewed, main_accepted}; заметки аудита «ДРУГАЯ_МОДЕЛЬ — НЕ формализует эту формулу», «СЛАБЕЕ — частный случай»; есть `lab_implication` {prediction, observable, falsifier, conditions, units, range} |
| 8 | src: Broker/Acp/Host/McpGateway/CodeIntelligence/Science.Core | **ПОДТВЕРЖДЕНО** | 7 проектов (+ `WindowsIsolation.Probe`); `Marfagenez.Workbench` отсутствует |
| 9 | spec-контракты | **ПОДТВЕРЖДЕНО** | 24 файла, incl. `BROKER-TRANSACTIONAL-OUTBOX.md`, `OUTCOME-TAXONOMY.md` (846 B), `NATIVE-HARNESS-CONFORMANCE.md` |
| 10 | Science.Core EXP-001…004; в results только EXP-001 baseline | **ПОДТВЕРЖДЕНО** | `science/results/` = 1 файл `EXP-001-baseline-run-51276485034.json` (2 414 B); `science/README.md` описывает EXP-001…004 |
| 11 | Broker/journal готовность | **УТОЧНЕНО** | `science/README.md`: `BrokerTaskJournalRules.cs` (pure v1 validator) и `BrokerTaskJournalSchema.cs` (versioned SQLite) реализованы; **transactional mutation API и restart recovery — не реализованы** |
| 12 | recovered-historical-intake | **ПОДТВЕРЖДЕНО** | `checks/ACCEPTANCE-v0.1.md`, `checks/bundle_integrity_v2.py` (22 427 B), `literature/LAWS-FROM-LITERATURE.md` + `laws-from-literature.json` |
| 13 | PR #125 «красный» | **УТОЧНЕНО** | open, `mergeable=true`, `mergeable_state=unstable` (не конфликт; часть checks не зелёная). Body: Goose 1.64.0 pinned, model-driven `tools/call` **NOT-VERIFIED**, H4 open |
| 14 | PR #126 «зелёный» | **НЕ ПОДТВЕРЖДЕНО** | open, `mergeable_state=unstable` на момент проверки. Перед merge — проверить exact-head checks; не считать зелёным по брифу |
| 15 | PR #120 конфликт | **ПОДТВЕРЖДЕНО** | open, `mergeable=false`, `mergeable_state=dirty` |
| 16 | Кандидаты harness: DSH, Kilo Code, Devin, OpenCode free | **РАСХОЖДЕНИЕ** | `harness/registry.json`: codex, deepseek-harness, antigravity-cli, goose, opencode, gemini-cli, claude-code; **Kilo Code и Devin в реестре отсутствуют**; все `NOT_CHECKED_ON_TARGET_HOST / NOT_TESTED / NOT_APPROVED`; README называет Codex/DSH/Antigravity/Goose. Реестр и бриф надо согласовать (вопрос владельцу Q2) |
| 17 | DSH = Main harness | **ПОДТВЕРЖДЕНО** | DSH = DeepSeek Harness; upstream `dsh-acp` (create/resume sessions, model select), subagent-ACP client, MCP; registry: developer-preview, not security-audited |
| 18 | DECISIONS/ADR | **ПОДТВЕРЖДЕНО** | DEC-0001…0005; DEC-0003: «ACP v1 where supported; otherwise vendor-native SDK/app-server/API/CLI»; H1 bake-off pending |
| 19 | coding-agent continuity «уже предрегистрирован» (D32) | **НЕ ПОДТВЕРЖДЕНО** | `science/README.md`: benchmark «not implemented yet»; `evals/` содержит только `code-intelligence/`. Файл предрегистрации continuity не найден — **создать до бенчмарка** (иначе это не предрегистрация) |
| 20 | Объёмы плановых документов | **НОВЫЙ ФАКТ (риск)** | `ARCHITECTURE-PLAN.md` = **251 913 B**; архив: `PROTOCOL.md` 206 KB, `POSITIVE.md` 96 KB, `GOAL.md` 59 KB, `LESSONS.md` 49 KB. План-нарратив раздут; проекции должны генерироваться |
| 21 | `docs/FORMULA-*` многочисленны | **ЧАСТИЧНО** | каталог `marfagenez1/docs` существует; точное число FORMULA-*/FINDING-* не пересчитано (листинг усечён) — сделать программной инвентаризацией в P1 |
| 22 | `nodes.jsonl` — источник | **УТОЧНЕНО** | `INDEX.md` помечен «генерируется»; `meta.json` имеет `built_at`/hash → производные. Канон — `claims.jsonl`/`definitions.jsonl`/docs; точный граф генерации подтвердить чтением `kg/migrate.py` на шаге инвентаризации (целиком не читался) |

**Ограничения аудита:** не читаны целиком `ARCHITECTURE-PLAN.md` (252 KB), `migrate.py`, `kg.py`, PROTOCOL/GOAL/LESSONS; веб-сведения о Kilo/OpenCode/Goose/Codex/Devin — уровень документации; host-проверки не выполнялись.

---

## 2. Вердикты по предложению Main (§5)

| §5 | Вердикт | Условие/поправка |
|---|---|---|
| 1. Trusted local Workbench, no agent loop; MCP/CLI primary, ACP optional | **ОСТАВИТЬ** | ACP не в v0 (B14) |
| 2. Один C#-проект + `mzf` stdio; несколько процессов над одной БД | **ОСТАВИТЬ с поправкой** | явная сериализация записи: WAL + `busy_timeout` + named mutex `Global\MZF_<cabinet>`; бенчмарк p95 < 200 мс при 4 процессах (C16) |
| 3. IDs + `role.assume` | **ОСТАВИТЬ** | определения Cabinet/Instance/Session зафиксировать в схеме (C17) |
| 4. P0 = Audit Ledger + Goal Queue + Decision Log + identity | **ОСТАВИТЬ, сузить** | первый вертикальный срез — Audit Ledger на этом ответе (dogfood); Goal Queue — минимальные поля (C19) |
| 5. P1 Workbench v0 + 7 тестов | **ОСТАВИТЬ + ДОПОЛНИТЬ** | +3 научных теста: migration accounting/no-escalation/determinism, planted-defect recall=1.0, write-latency (C21) |
| 6. MathGraph v0, mathlib vs Core+Batteries «решить по задаче» | **ОБЪЕДИНИТЬ с A1–A3** | mathlib pinned для пилота (формулы архива — анализ/вероятность/меры; Core+Batteries недостаточен); scope пилота ≤ 2 лемм; `lake exe cache get` на Windows — timeboxed spike (риск) |
| 7. Лаборатория mini/big | **ОСТАВИТЬ** | конкретные квоты в C25 |
| 8. Литграф decision-delta, OpenAlex/Europe PMC/RO-Crate/PROV-O | **ОСТАВИТЬ с поправкой** | Europe PMC — отложить (bio-фокус); база — существующий `literature-schema.json` v1 (A5) |
| 9. Security заморожен | **ОСТАВИТЬ** | сохранить integrity-паттерны; не строить H4 |
| 10. Main автономен, owner-аудиты | **ОСТАВИТЬ + ДОПОЛНИТЬ** | gate-change salience + planted-suite при каждом изменении гейтов (C27) |

**7 поправок до старта:** (1) канон миграции — первичные источники, не `nodes.jsonl`; (2) formal-статус повышать только после re-verify, `adjacent_model/weaker_case` не считать формализацией; (3) сериализация записи в SQLite; (4) предрегистрация continuity-бенчмарка файлом; (5) согласовать registry ↔ бриф по кандидатам; (6) SHA-256 вместо 16-hex hash графа; (7) проекции документов генерировать, не писать руками (план 252 KB — антипаттерн).

---

## 3. Ответы на §7A — математический граф и граф публикаций

### A1. Типы узлов/рёбер MathGraph; минимальная версия

**Три варианта:**
| Вариант | Суть | Цена | Риск | MVP | Метрика | Gate |
|---|---|---|---|---|---|---|
| A (существующий, наука) | property-graph в SQLite: узлы-типы + typed edges + статусы-оси | низкая (1 схема) | расползание типов | 7 типов узлов / 8 рёбер | 100% legacy-узлов отображены | инварианты ниже |
| B (существующий, OSS) | RDF/OWL triplestore + SPARQL (rdflib/Oxigraph) | средняя | тяжёлый стек для одного оператора; агенту сложнее писать | — | — | **ОТКЛОНИТЬ** для v0 |
| C (первые принципы) | «граф = проекция журнала утверждений»: каждый MathObject — append-only набор claim-версий с provenance; граф собирается материализацией | средняя | сложнее запросы | версии только для claim/formula | replay-детерминизм | взять идею версий, не полный ES |

**Выбор: A + версионирование из C.** Минимум v0:

- **Узлы (7):** `definition`, `formula` (signature: symbols, units, domain), `claim` (subtype: theorem/conjecture/observation/bound), `assumption`, `counterexample`, `proof` (ссылка на Lean-декларацию или computational certificate), `question` (gap). Unit/domain/model/applicability — **атрибуты и рёбра, не отдельные узлы v0** (иначе 1644→3000+ без пользы).
- **Рёбра (8):** `uses` (formula→definition/formula), `depends_on` (claim→claim/assumption/formula), `qualifies` (assumption→claim/formula), `supports`/`refutes` (evidence/counterexample→claim, cross-graph), `equivalent_to` (только candidate до ревью), `supersedes` (версии), `measured_by` (claim→experiment, cross-graph). Старые `extends/analogous_to/bridges/maps_to` — маппить в `depends_on/equivalent_to(candidate)/maps_to` с provenance; `has_data/generated_by` остаются в EvidenceGraph.
- **Статусы — раздельные оси:** formal {none, stated, lean_checked(axioms[]), lean_failed}; computational {untested, reproduced, failed, unknown}; empirical {none, supported, bounded, refuted}; literature {unlinked, extracted, inspected}; lifecycle {candidate, imported_unverified, active, quarantined, superseded, orphan}. Legacy-метка переносится как `legacy_tag` с provenance, **не как статус новой системы**. Refuted-знание сохраняется (80 refuted — ценный негатив).
- **Исполняемые инварианты (перенести 8 из `meta.json` + новые):** unique ids; no dangling refs; established⇒≥1 evidence; refuted никогда не target of supports; checked formula declares units/domains; no duplicate claim text (normalized hash); **import never raises formal status**; every cross-graph ref resolves or quarantines.

### A2. Что брать из `marfagenez1/kg`; канонический источник; дубли/противоречия

**Приоритет источников (канон сверху вниз):**
1. `claims.jsonl` (270 C) + `definitions.jsonl` (11) — первичные утверждения;
2. `docs/FORMULA-*` — тела формул, единицы, домены (36 F);
3. `docs/ELEPHANT-LITERATURE.md` + `literature-schema.json` — 136 L-записей;
4. `results/run-*.json`, `archived-runs.jsonl`, `cargo-tests.jsonl` — evidence-payloads (714) и experiment-спеки (603);
5. `lean-formula-links.json` + Lean-файлы — **указатели, не истина**;
6. `nodes.jsonl`/`graph.json`/`INDEX.md`/`meta.json` — производные, только cross-check (пересчитать и сверить counts; расхождение → инцидент);
7. MATH-CONTOUR/ATLAS/PROTOCOL/GOAL/LESSONS — нарративный контекст, не узлы; LESSONS.md — кандидат в Decision Log.

**Брать всё как candidates:** 36 F + 11 def + 270 C + 3 gap + 2 corr → MathGraph; 603 experiment → ExperimentSpec/RunManifest-заглушки с provenance (**не перезапускать**); 714 evidence → CAS-объекты sha256+locator; 136 L → LitGraph. **Не переносить:** `embeddings.bin` (производный, model-specific), `legacy-isolated.json` → orphan-candidates, `.coord/.dsh-switchman/run.sh/lab-код` — архив.

**Критично (проверено в `lean-formula-links.json`):** relation `adjacent_model` и `weaker_case` с заметками «ДРУГАЯ_МОДЕЛЬ/СЛАБЕЕ» **не являются формализацией формулы**. Импорт: только `implements` + review accepted + **повторная проверка в новом Lean-проекте** (`#print axioms`, non-vacuity) может дать `lean_checked`. Остальные связи — `maps_to(candidate)` с честной меткой. Это главный канал наследования ошибок — закрыть гейтом.

**Дедупликация:** canonical key = sha256(normalized statement + signature + units/domains + sorted assumptions). Формулы с разными доменами/единицами **никогда не сливать автоматически**. Конфликт kg↔docs↔Lean → conflict-запись → карантин → решает математик/Main, не эвристика.

### A3. Pipeline миграции

`pin archive commit → inventory (counts+sha256 per file, сверка с meta.json) → parse первичных → normalize → dedup/conflict → provenance {source_commit, path, locator, sha256, extractor_version} → candidate DB (все imported_unverified) → review queue (по lines/communities) → publish (active) → accounting report`.

Статусы `imported_unverified / superseded / orphan / quarantined` — **нужны все четыре** + `conflict`. Инвариант отчётности: **каждый из 1644源-узлов ∈ {imported, merged_into, quarantined, orphan, superseded} с причиной**; покрытие 100%, эскалаций статусов 0, два прогона → идентичный content-hash (детерминизм). Наследование запрещено правилом «import never raises formal status» (тест).

### A4. Разделение MathGraph / EvidenceGraph / LitGraph; хранилище

| Вариант | Суть | Цена | Риск | Вердикт |
|---|---|---|---|---|
| A | **один SQLite**, схемы `math_/ev_/lit_/code_` + таблица `xref(src_graph,src_id,rel,dst_graph,dst_id,status,provenance)` | низкая | рост >100k узлов | **ВЫБРАТЬ** |
| B | отдельные БД на граф | средняя | cross-graph join/attach, рассинхрон | отложить (ATTACH позже) |
| C (первые принципы) | графы = отдельные CAS-манифесты, БД только индекс | средняя | сложнее транзакции | отклонить для v0 |

Обязательные IDs: `MathObjectId`, `EvidenceId`, `WorkId`(pub), `ExperimentId`, `RunId`, `ArtifactHash`, `SourceLocator`. Мусорные связи: xref только с provenance и статусом candidate→verified; orphan → карантин; инвариант «no dangling xref» в гейте. Границы: Math — утверждения и их логические связи; Evidence — runs/артефакты/наблюдения; Lit — внешние источники и stance-связи к Math; Code — отдельный индекс (уже есть).

### A5. Граф публикаций

**Три варианта стандарта:** (A) **внутренний `literature-schema.json` v1** (уже существует: locator doi/arxiv/openalex/pmid/url, access.level {metadata_only…full_text_examined}, artifact sha256, inspection ranges, duplicate_of, legacy) — **ВЫБРАТЬ как ядро**; (B) внешний стандарт Citation Graph/OpenAlex schema целиком — дорого, чужие поля; (C) из первых принципов: «publication = snapshot + stance-edges», т.е. узел работы минимален, ценность в связях claim↔source — **взять как принцип поверх A**. Zettelkasten/Luhmann — **ОТКЛОНИТЬ как стандарт хранения** (нарративные заметки ≠ проверяемые связи); допустим как стиль рабочих заметок агента вне графа.

Схема v0: `work` {work_id (OpenAlex W/DOI/arXiv), bibliographic, locator, access, snapshot_ref(CAS+sha256+retrieved_at+license), duplicate_of, legacy}; `stance_edge` {work→MathObject, rel: supports/refutes/uses/defines/mentions, quote+locator+hash, decision_delta {type: assumption|prediction|counterexample|queue|none, target_id, explanation}}. Authors/venues/datasets v0 — атрибуты work; отдельные узлы позже.

Источники: **OpenAlex первым** (CC0, bulk, polite pool с mailto), **arXiv** (препринты), **Crossref** (верификация DOI); **Europe PMC — ОТЛОЖИТЬ** (bio-фокус не ядро ALife/математики; поле pmid сохранить). Снапшоты raw JSON в CAS + лицензия обязательна; дедуп DOI→arXiv→OpenAlex + `duplicate_of`; retry/backoff, бюджет ≤200 req/день, ≤1 req/s, ETag. Метрики: adoption (доля works, изменивших решение/очередь за 14 дней), review precision (spot-audit 20 ссылок/неделю ≥90% точных stance+locator), quarantine ratio, decision-delta/неделю.

### A6. Права литературного агента
Читает: math views, очередь, результаты лаборатории. Пишет сам: work-записи, snapshots, candidate-xrefs, proposals. **Не может:** менять статусы/assumptions MathObject, приоритеты очереди. Влияет через mailbox: математику (delta по предпосылке/контрпримеру), Main (delta по очереди/лаборатории). Принятие — математик/Main; применение — кодом с provenance.

### A7. Минимальные views
`mzf math list|show|depends X|impact X|evidence Y|gaps|delta --cursor`, `mzf lit …`, `mzf elephant digest` (counts by type/status, frontier, top hubs, open gaps, recent deltas; ≤2 KB tokens). MCP-инструменты зеркалят CLI 1:1. Отдельный graph UI — **ОТКЛОНИТЬ**; markdown-проекции генерируются.

### A8. Первый результат миграции (DoD)
1) inventory+accounting report (программный, sha256, сверка с meta.json); 2) candidate DB: **100%源-узлов учтены, 0 эскалаций, replay-детерминизм**; 3) **3 канонических MathObject** (1 definition + 1 formula + 1 claim) проведены через полный pipeline, **≥1 `lean_checked`** (`#print axioms` + non-vacuity) на формуле из frontier (например F-022/F-024 — hubs замыкания); 4) frontier-delta ≥1 (формула получила свидетельство или контрпример). Timebox: ≤3 рабочих дня агента. Полная инвентаризация alone — недостаточный результат; Lean-проект alone — тоже; нужен сквозной цикл.

### A9. RO-Crate/PROV-O/SCIP
RO-Crate 1.3 — **экспортная упаковка** experiment/publication bundles (не внутренняя модель); PROV-O — маппинг provenance (wasGeneratedBy/wasAttributedTo/used) в JSON-LD экспорт; валидация `ro-crate-py` (Python worker). SCIP — только code graph, позже. Канонический экспорт графов — JSONL (nodes/edges/xrefs + schema_version + content sha256). Переносимость проверяется внешним инструментом и Lean-replay независимо от Workbench.

---

## 4. Ответы на §7B — роли, harnesses, модели

### B10. Кого проверять первым
**Shortlist (3, не 6):** Main = **DSH** (зафиксирован владельцем). Workers: **OpenCode** (MCP + headless server/SDK, дешёвые/бесплатные модели), **Goose** (MCP extensions + ACP; уже pinned 1.64.0 в PR #125), **Kilo Code CLI** (MCP + `kilo serve` headless) — как третий, если владелец добавит его в registry. **Devin — ОТЛОЖИТЬ/ОТКЛОНИТЬ для научного контура** (cloud VM ≠ local Windows-native, платный, оркестрация только через API). **Codex — ОТЛОЖИТЬ** до host-verification (registry: Windows MXC host-dependent; SDK documentation-level). Antigravity/Gemini/Claude — вне первой волны. Сравнение: одинаковые задачи, 3 прогона, метрики ниже; предрегистрация задач/gold/порогов в `evals/` **до** прогонов.

### B11. Модель vs harness
Две стадии. **Stage M (модель):** один фиксированный harness (OpenCode headless или минимальный script-runner), одинаковые prompts/tools, меняем только модель. **Stage H (harness):** фиксируем лучшую модель, меняем harness. Задачи (программно проверяемые): T1 Lean-лемма (mathlib pinned, `#print axioms`); T2 нормализация FORMULA-doc → MathObject JSON (schema + field-diff vs gold); T3 lit-поиск+извлечение 3 источников (locator+sha256 verify); T4 запуск ExperimentSpec через `mzf` (manifest hash match); T5 recovery после потери контекста (bootstrap→continue WorkItem, checkpoint match); T6 audit coverage на planted-документе (set-diff=∅); **T7 planted-defect: фальшивый PASS должен быть пойман, recall=1.0 — gate**. Метрики: pass@1, tool-error rate, recovery success, tokens/cost, wall-time, provider cached_tokens. Ротация вариантов задач против overfit.

### B12. Подключение (documentation-level, host-проверка обязательна)
| Harness | MCP | CLI/headless | ACP | Адаптер |
|---|---|---|---|---|
| DSH | да | да | да (upstream dsh-acp; resume/fork) | MCP stdio config; ACP позже |
| OpenCode | да | server+SDK | да (`opencode acp`) | MCP stdio / SDK |
| Goose | да (extensions) | да | да | MCP stdio |
| Kilo Code | да | `kilo serve` | нет данных | MCP stdio |
| Codex | да | SDK/app-server | нет данных | SDK; Windows host-check |
| Devin | hosted MCP | API | нет | **не в контуре v0** |

Все — `NOT_TESTED` по registry; перед подключением — conformance-тесты lifecycle на хосте (NATIVE-HARNESS-CONFORMANCE).

### B13. Одна сессия vs отдельные
Main — одна личность/сессия, `role.assume` меняет профиль+scope, стабильный prefix = system + role-profile digest. Тяжёлая математика/литература — **отдельные worker-сессии** (другие модели), чтобы не жечь контекст Main. Cache: стабильный префикс, переменное через tools/bootstrap; измерять `cached_tokens` из provider usage, без своего proxy.

### B14. ACP в v0
**Не нужен.** MCP/CLI достаточно. ACP — optional lifecycle позже (resume/fork/cancel). Риски: DSH ACP — developer-preview; семантика session/load/fork, MCP attach, working dirs различается между реализациями → contract-tests перед включением. A2A — позже.

### B15. Минимальные роли/права
4 профиля: main, mathematician, literature, lab (+optional reviewer). Scope = read/write матрица по таблицам/tools, **не security authority**. Назначение: Main создаёт WorkItem → assign role+instance; lease+heartbeat; несколько математиков — round-robin per role; несколько лабораторий — lanes (C25).

---

## 5. Ответы на §7C — Workbench и процесс

**C16.** Архитектуру **утверждаю**. Недостаточность: multi-process write — явно сериализовать (WAL + busy_timeout=5s + named mutex; короткие транзакции). Бенчмарк: 4 процесса × 100 записей, p95 < 200 мс. Триггер HTTP-daemon: p95 > 200 мс, >4 harness, или нужен push. Один exe, reuse библиотек.

**C17.** `invite.json + env` достаточно как данные. Поля: cabinet_id, harness_instance_id, session_id?, role_profile_id, issued_at, nonce, home. Определения: **Cabinet** = контур (один на машину), **HarnessInstance** = установленный harness+процесс, **Session** = сессия harness, **RoleProfile** = профиль; WorkItem/Attempt отдельно. Identity пишется в журнал каждым событием; не security.

**C18.** Audit Ledger: raw → CAS sha256; markdown-AST (Markdig) блоки; **существенное утверждение** = нормативное/оценочное/проверяемое (imperative/evaluative/factual), не мета/проза; extraction LLM-assisted + span-anchors (block_id + char span + quote hash); closed enum — согласовать с GOAL-QUEUE G0.1: **{accept, modify, reject, defer, verify}** (+ `not_applicable` для не-утверждений — вопрос Q3). Coverage = set-difference(extracted, dispositions); **запрет закрытия аудита при diff≠∅**; связь с целями/изменениями обязательна. Миграция старых разборов: import raw + re-extract + link существующих решений. **Dogfood: прогнать ledger на этом ответе.**

**C19.** **Две сущности.** Goal {id, title, outcome_spec, deps[], priority, aging_ts, status, origin(audit/decision/owner)}; WorkItem {id, goal_id, role, assignee, lease, attempt, state}. Flat+deps, cycle-check при вставке; Main reorder; workers видят назначенное. FSM WorkItem **7**: queued→assigned→running→{blocked, done, failed, cancelled}; Attempt — отдельные строки. DAG-framework — отклонить.

**C20.** Mailbox: messages {id, idempotency_key UNIQUE, from, to(role|instance), type ∈ {task, delta, proposal, alert, ack}, payload_ref CAS, created, acked_at}; at-least-once + dedup по ключу; lease/heartbeat на WorkItem (stale → requeue, attempt++); handoff — событие; offline durable; review = proposal, требующий accept ролью-владельцем.

**C21.** 7 базовых тестов достаточны **+3 научных:** migration accounting/no-escalation/determinism; planted-defect recall=1.0; concurrent write latency. Первый вертикальный срез **до реальных harnesses**: 2 script-агента через `mzf`: bootstrap→assign→mini-experiment (deterministic EXP-001 replay)→artifact CAS→evidence→mailbox delta→checkpoint→kill→cold restart→recover→audit coverage на mini-аудите. DoD: replay 10/10, все гейты зелёные.

**C22.** CAS: sha256, write temp + atomic rename **без replace**, verify hash после записи; events append-only с prev_hash-chain; **внешний якорь** — периодический Git-commit head-hash (owner tag опционально) + печать в audit digest; backup: SQLite `VACUUM INTO` + CAS copy + manifest; restore drill quarterly + тест. Tamper-evident, не security-театр.

**C23.** ContextBundle v0: bootstrap = стабильный префикс (role profile, schema digest, elephant digest, assigned items, cursor) ≤ ~4 KB tokens; переменное — tools. Метрики cold-start tokens и provider `cached_tokens`; без proxy.

**C24.** **5 метрик первой волны:** (1) bootstrap replay determinism **10/10**; (2) audit coverage **100%**; (3) migration accounting **100% + 0 эскалаций**; (4) planted-defect recall **1.0** (и work-benchmark pass ≥80% на первом наборе); (5) recovery success **≥9/10** + guard p95 write <200 мс. Anti-Goodhart: парные метрики, ротация задач, качественный owner-аудит, предрегистрация, запрет оптимизации одной метрики.

**C25.** Big non-preemptible; mini — после текущего big; **cap mini-серии ≤3 подряд или ≤20% wall/hour**; aging для ожидающего big; per-mathematician fair round-robin. Воспроизводимость: protocol_version + env manifest (OS build, .NET, Python, Lean toolchain+mathlib rev, GPU driver, seeds); несовместимость → UNKNOWN/VOID, не тихий пересчёт. GPU (RTX 3070 8 GB) — дефицитный ресурс: big-lane одна, mini преимущественно CPU.

**C26.** Lit-агент v0: читает math views+queue+lab results; пишет lit records/snapshots/candidate xrefs/proposals. Старт: `recovered-historical-intake` (LAWS-FROM-LITERATURE + `bundle_integrity_v2.py` как integrity-паттерн) + 136 L-записей. Первая задача: re-verify 20 L (locator+access honesty) + связать 5 с frontier-формулами через decision-delta.

**C27.** Main без reviewer: gates-as-code + checksum-manifest гейтов в hash-chain; **событие `gate_changed`** в owner digest; planted-suite при каждом изменении гейтов (recall должен остаться 1.0); обязательная запись Decision Log для policy/test изменений; малые revertible commits; owner-аудиты. Это salience+tamper-evident, не изоляция.

**C28.** Reuse: **Broker transactional journal/outbox patterns + CAS/evidence quarantine** → перенести как библиотеку (rules/schema уже реализованы и протестированы); Harness.Acp/Host supervisor — frozen optional; **McpGateway security-heavy — оставить замороженным**, новый thin MCP-фасад в `mzf`; CodeIntelligence Roslyn — reuse позже P2 (read-only MCP уже есть); trusted Goose probe + integrity patterns — утилиты. **Не брать:** AppContainer/H4 pipeline, per-agent authenticated pipes.

**C29.** A/B/C: Workbench — A) one exe+SQLite WAL (**выбрать**), B) localhost HTTP daemon (позже), C) full ES/workflow engine (отклонить). Graph — A) one DB typed refs (**выбрать**), B) per-graph DBs (позже), C) RDF triplestore (отклонить). Access — A) MCP/CLI (**выбрать**), B) ACP-first (отклонить v0), C) A2A (позже). Harness — A) DSH+OpenCode+Goose/Kilo bake-off (**выбрать**), B) Devin cloud (отклонить контур), C) один harness на все роли (отклонить: role/model fit).

**C30. DoD первой итерации.**
**P0 (≤1 неделя):** Audit Ledger v0 (ingest этого ответа, coverage 100%, enum, spans) + Goal Queue v0 + Decision Log + identity invite + host manifest; каркас `mzf`; 7 базовых тестов зелёные; вертикальный срез script-агентами. Команды: `pwsh ./run.ps1 verify`; `mzf audit ingest|check`; `mzf goal add|deps|reorder`; `mzf bootstrap`.
**P1 (≤2 недели):** Workbench v0 полный + migration v0 (accounting 100%, 3 MathObject, ≥1 Lean) + lit seeds + bake-off Stage M. Команды: `mzf math migrate --dry-run|commit`; `mzf math verify-lean`; `mzf lit import`; `mzf bench run`.

---

## 6. Ответы на §7D — стратегия

**D31.** Операционализация: полезная работа = verified artifacts при снижающемся вмешательстве. Показатели: weekly WorkItems closed with programmatic PASS; рост verified-рёбер MathGraph; decision-delta adoption; human interventions per item (тренд ↓). **Бюджетное правило: ≥50% agent-time на научные цели после P1; еженедельный научный артефакт обязателен; infra-items capped.** Не подменять науку инфраструктурой.

**D32.** Начать с continuity-бенчмарка **как harness-acceptance** (он меряет核心价值 среды), но **сначала создать файл предрегистрации** (не найден — см. фактчек #19) и **парно** с science micro-benchmark (T1/T2), чтобы infra≠science. Задачи-бенчмарка — WorkItems со ссылками на MathObjects.

**D33.** Переносимость «тела слона»: MathGraph export JSONL+RO-Crate; Lean-проект с pinned `lake-manifest`; **никаких Windows-путей в math-артефактах**; Workbench-ID только в xrefs, не в math-теле; периодический export+anchor; Lean cross-platform → экспорт проверяем вне Windows.

**D34.** Архив: переносить claims/definitions/formulas/docs FORMULA-*/ELEPHANT-LITERATURE/results manifests/L-записи; архив-only: lab-код, run.sh, WSL, PROTOCOL/GOAL/LESSONS-нарратив (context refs), embeddings.bin, .coord/.dsh-switchman; **не исполнять**; статусы не наследовать; LESSONS.md → кандидаты Decision Log.

**D35. Неучтённые риски:** (1) LLM-extraction drift в Audit Ledger (галлюцинированное покрытие) → span-hash anchors + spot-checks; (2) ложные дедуп-слияния формул с разными доменами/единицами; (3) NTFS/AV блокировки CAS + SQLite busy; (4) нестабильный cache-prefix → взрыв cost; (5) drift Main между owner-аудитами (bus factor) → gate_changed + planted-suite; (6) Lean/mathlib churn на Windows (`lake exe cache get`) → pinned toolchain + timeboxed spike; (7) OpenAlex license/attribution/rate limits; (8) голодание науки инфраструктурой (Goodhart); (9) torn state mid-write → transactional outbox (уже в spec); (10) дрейф определения «слона» → операциональное определение в DECISIONS; (11) DSH preview-зрелость при автономном Main; (12) план-нарратив 252 KB → генерируемые проекции.

---

## 7. Пул вопросов владельцу (варианты ответов)

| Q | Вопрос | Варианты | Рекомендация |
|---|---|---|---|
| Q1 | Lean-пилот | A) mathlib pinned, ≤2 лемм; B) Core+Batteries; C) без Lean в P1 | **A** |
| Q2 | Второй harness | A) OpenCode+Goose; B) +Kilo (добавить в registry); C) Devin cloud | **A**, B опционально |
| Q3 | Enum аудита | A) 5 {accept,modify,reject,defer,verify}; B) 6 (+not_applicable) | **B** |
| Q4 | Mini-lane квоты | A) ≤3/≤20%; B) ≤5/≤30%; C) без cap | **A** |
| Q5 | Внешний якорь | A) weekly; B) per-audit; C) per-commit | **B** |
| Q6 | Бюджет модели математика | A) free-only; B) paid cap $X/мес; C) local GPU | **B** (малый cap) |
| Q7 | Europe PMC | A) отложить; B) включить сразу | **A** |
| Q8 | Глубина миграции v0 | A) все 1644 candidates; B) math-core 322 сначала | **A** (учёт 100%, publish поэтапно) |

---

## 8. Самопроверка аудитора (что исправлено в ходе работы)

1. **PR #126 «зелёный» → не подтверждено** (`unstable`); бриф принят на веру в этом пункте — исправлено по API.
2. **`lines.jsonl` → `lines.json`** — исправлено по листингу.
3. **Кандидаты брифа ≠ registry** (Kilo/Devin отсутствуют) — вынесено в Q2, не замалчивано.
4. **continuity «предрегистрирован» → файл не найден** — требование создать предрегистрацию до бенчмарка.
5. Обнаружены **незадокументированные активы** (`meta.json` инварианты/frontier, `literature-schema.json` v1, `lean-formula-links.json` с «ДРУГАЯ_МОДЕЛЬ/СЛАБЕЕ») — они изменили рекомендации A2/A3/A5 в лучшую сторону (переиспользование вместо изобретения).
6. **`human_confirmed: []`** → все legacy-статусы машинные; усилен запрет наследования authority.
7. **16-hex hash графа** → заменён требованием SHA-256.
8. Проверена внутренняя согласованность: FSM=7, enum=5+1, метрик=5, тестов=7+3, ролей=4+1.
9. **Ограничения честно указаны:** 252 KB план и migrate.py не читаны целиком; веб-факты documentation-level; код не исполнялся.

**Итог:** архитектура готова к реализации. Начинать P0 с Audit Ledger на этом документе; миграцию вести из первичных источников с accounting-гейтом; formal-статусы зарабатывать re-verify, а не импортом; первый научный цикл — на 25 формулах frontier.Разбирай по правилам аудитов и попытайся понять, какой оптимальный трек дальше.
