# TOOLS-TABLE — полная таблица инструментов

Справочник для агента: какой чекер/инструмент что делает. README — витрина для
человека (docs/README-PRINCIPLES.md), поэтому таблица живёт здесь.

Таблица ниже генерируется `tools/readme_regen.py` раз в сутки; руками её не
править — дрейф ловит `--check`, подложенное описание краснеет.

<!-- TOOLS-TABLE:auto:start -->

_Этот блок генерируется `tools/readme_regen.py` раз в сутки. Обновлён 2026-12-21, коммит `605268c1`._

| инструмент | что делает |
|---|---|
| `tools/adder_noise.py` | `F-028`: adder, sizer, timer — проверка числа `CV²_s = ln 4 − 1 ≈ 0,386`. |
| `tools/adjudication_bench.py` | Заготовка теста: хватает ли слабой модели интеллекта для адъюдикации вопросов `probe`. |
| `tools/agent_canary.py` | agent_canary.py -- канарейка целостности хода (P-201). |
| `tools/agent_roundup.py` | Леджер передач сабагентам и таблица «про всех агентов» (T1.2 PLAN-MAIN-LOOP). |
| `tools/apply_patch.py` | apply_patch.py -- единственная разрешённая замена текста в кодовых файлах. |
| `tools/ask_owner.py` | Build a questionnaire for the owner: HTML, autosave, download, and a free-text field on every question. |
| `tools/atlas_build.py` | tools/atlas_build.py — собирает docs/ATLAS.md из данных репозитория. |
| `tools/birth_death_median.py` | `F-013`: `ρ ≈ 2^(−1/m)` — какая медиана имеется в виду? |
| `tools/budget.py` | OpenAlex budget: read it from the API, keep a ledger, decide whether a request is worth spending. |
| `tools/build_embeddings.py` | Build the local embedding index of the knowledge graph. |
| `tools/cell_denominator_audit.py` | Список для чтения: ячейки, где в одном утверждении несколько разных знаменателей. |
| `tools/change_eval.py` | tools/change_eval.py - P-10: журнал «до/после» для структурных изменений. |
| `tools/chao_threshold.py` | Критерий Chao `Πλ ≤ 1/6`: только размерность и пределы. |
| `tools/check_c6.py` | Что следует из измеренного интервала критической скорости (глиома C6). |
| `tools/check_derived.py` | tools/check_derived.py — мета-чек реестра производных артефактов (X-07, `4.5). |
| `tools/check_osmotic.py` | Подстановка измеренных чисел в двухосевую формулу. |
| `tools/checks_coverage.py` | tools/checks_coverage.py - CODE-2026-0005. which checks/*.py are called in run.sh? |
| `tools/ci_status.py` | ci_status.py — что говорит hosted-гейт на GitHub, без `gh` и без токена. |
| `tools/claim_inventory.py` | What the graph actually claims, versus what we intend to claim. |
| `tools/closure_condition.py` | `F-022`: замыкание как свойство графа — проверка условия и контрпример. |
| `tools/coder_sync.py` | tools/coder_sync.py — автоучёт работ кодера: ВСЁ, что он сделал, видно сразу. |
| `tools/collapse.py` | Сводка порогов по темпам из разных областей и попытка безразмерной оси. |
| `tools/contour_time.py` | tools/contour_time.py — доля времени main по трём контурам (T-P1-7). |
| `tools/contradiction_graph.py` | tools/contradiction_graph.py — граф научных альтернатив (аудит A `3.4). |
| `tools/controls_extract.py` | tools/controls_extract.py — извлечь контроли из FINDING в проверяемый файл. |
| `tools/coord.py` | Координация нескольких исследовательских агентов в ОБЩЕМ каталоге. |
| `tools/coord_hint.py` | tools/coord_hint.py — ЧТО искать и КАК, с комментарием результата. |
| `tools/core_budget.py` | Замкнуть бюджет: сделать ремонт платным и посмотреть, от чего система умирает. |
| `tools/core_lineage.py` | Линия поколений: что передаётся и когда линия вымирает. |
| `tools/core_model.py` | Ядро: одна система, где ремонт — переменная, а не параметр. |
| `tools/core_population.py` | Популяция из двух стратегий оплаты ремонта: фиксированная против включающейся по грузу. |
| `tools/core_tradeoff.py` | Компромисс: платить за ремонт сейчас или экономить и передавать износ. |
| `tools/core_variable.py` | Колеблющийся ресурс: поддерживает ли изменчивость среды обе стратегии ремонта. |
| `tools/cost_table.py` | Сводная таблица цен: собирает из карты все ячейки, где есть величина с единицами. |
| `tools/cuticle_cost.py` | Проверка ребра `B7-09-0001 --refines--> B7-03-0002`: одна ли это величина? |
| `tools/cycle_close.py` | tools/cycle_close.py — закрыть цикл одной командой, вместо церемонии из четырёх шагов. |
| `tools/dcap_bounds.py` | Границы `D_cap` по опубликованным измерениям: одна экспонента не покрывает все данные. |
| `tools/dcritical.py` | Точка невозврата: два порога вместо одного. |
| `tools/dcritical2.py` | Точка невозврата, версия 2: ремонт ограничен доступным грузом. |
| `tools/decision_digest.py` | tools/decision_digest.py — что ждёт решения main, одним экраном (T-P0-7). |
| `tools/deepen_boundary.py` | Пересчёт цен границы к одной форме: P/A = J * dmu — и проверка, что из этого следует. |
| `tools/design_reprioritize.py` | tools/design_reprioritize.py — очередь дизайнов можно ПЕРЕПИСАТЬ по Lean-контексту. |
| `tools/dimensionless.py` | Пороги безразмерных чисел: совпадают они или зависят от геометрии? |
| `tools/dimensionless_regimes.py` | Таблица «безразмерное число → режим» по итогам сшивки двух карт. |
| `tools/dip.py` | Дип-ресерчер: очередь задач и приём отчётов. |
| `tools/disk_guard.py` | tools/disk_guard.py — не давать диску кончиться. |
| `tools/dissolution.py` | Фаза 2.4: «растворение» — второй тип порога, не по накопленному и не по темпу. |
| `tools/doctor.py` | Is this machine able to do the literature work at all? One command, honest answers. |
| `tools/doi_cache_update.py` | DOI cache updater for the literature DOI hard-gate (B5, PLAN-AUDIT-MERGE-2026-11-30). |
| `tools/duality_invariants.py` | `F-023`: двойственная задача и смысл цены — что именно сохраняется. |
| `tools/easter_egg.py` | tools/easter_egg.py — секретная запись-загадка, спрятанная в дереве. |
| `tools/edge_order_audit.py` | Аудит рёбер `refines`: уточнять можно величину того же порядка. |
| `tools/eigen_threshold.py` | Порог ошибок Эйгена: единицы, пределы и численная согласованность двух записей. |
| `tools/elephant_map_build.py` | tools/elephant_map_build.py — карта слона повторяется сама: блок срезов собирается из находок. |
| `tools/elephant_table.py` | tools/elephant_table.py — M-114: генерируемая таблица частей слона. |
| `tools/empirical_scan.py` | tools/empirical_scan.py — цепочка «passed-эксперимент → Lean-теорема». |
| `tools/epmc.py` | Europe PMC: поиск по полному тексту и аннотациям — канал, которого у нас не было. |
| `tools/evidence_integrate.py` | tools/evidence_integrate.py — turn a trustworthy result into *proposed* evidence. |
| `tools/executor_idle.py` | tools/executor_idle.py — механическая проверка простоя исполнителей (правило §18). |
| `tools/executor_ready.py` | tools/executor_ready.py — может ли исполнитель ФИЗИЧЕСКИ взять задачу? |
| `tools/exp_families.py` | Семьи экспериментов: сжать сотни прогонов в семейства, не теряя исходные записи. |
| `tools/experiment_metrics.py` | tools/experiment_metrics.py — honest metrics for the experimenter contour. |
| `tools/experiment_opportunity.py` | tools/experiment_opportunity.py — Experiment Opportunity Engine. |
| `tools/experiment_passport.py` | tools/experiment_passport.py — build an Experiment Passport from a bundle. |
| `tools/experiment_prerun.py` | tools/experiment_prerun.py — pre-run gate for experiment designs. |
| `tools/exponent_order.py` | `F-018`: показатель = 1/(порядок ведущего члена) — проверка на числах. |
| `tools/family_verdicts.py` | Разбор семейств с расходящимися вердиктами: что это на самом деле. |
| `tools/fit_check.py` | Можно ли различить форму члена скорости на имеющихся данных? |
| `tools/fit_wozny.py` | Сравнение форм зависимости выживаемости от мощности дозы. |
| `tools/fix_prose_numbers.py` | tools/fix_prose_numbers.py — прозаические числа Lean: проверка (по умолчанию) и привод к дереву. |
| `tools/fold_delay.py` | `F-029` (нормальные формы): показатель размытия перехода `ε^(2/3)`. |
| `tools/fold_width.py` | `F-029`: операционально определить «ширину размытия» перехода и измерить её показатель по `ε`. |
| `tools/formula_audit.py` | Аудит наших собственных формул: размерность, пределы, что различает варианты. |
| `tools/formula_records.py` | Полнота записей формул в карте знаний: единицы, проверка прогоном, литературная опора. |
| `tools/front_quota.py` | Квота ready-доски по T-P1-4: чем публиковать knowledge-задачи. |
| `tools/gate_coverage.py` | GC-1: агрегатор покрытия гейта — кто в гейте, кто легаси, кто сирота. |
| `tools/gate_sections.py` | Дрейф секций гейта: do_* функции run.sh против списков all/gate_wait_all (AUD-T5). |
| `tools/gen_status.py` | Генератор docs/STATUS.md — единый живой статус проекта (B1). |
| `tools/gen_witness_lean.py` | tools/gen_witness_lean.py — печатает `laws/Medium/WitnessFlux.lean` из живого замера. |
| `tools/goal_queue.py` | tools/goal_queue.py — очередь ходов по импакту цели, пересматриваемая каждый цикл. |
| `tools/goal_vector.py` | Compute distance to the goal from evidence; ratchet forbids silent regression. |
| `tools/gompertz_check.py` | F-020: Гомпертц, Макегам и пределы. Что проверяемо из записи. |
| `tools/grain_bet_hedging.py` | `F-026`: зерно среды задаёт тип bet-hedging — проверка различимости. |
| `tools/guard_lit.py` | Запретить широкий `git add` в общем чекауте /root/marfagenez. |
| `tools/hazard_life.py` | `F-001`: кумулятивная опасность и жизнь — проверка на числах. |
| `tools/identifiability.py` | Различимость параметров: если они входят только произведением, по данным различима лишь комбинация. |
| `tools/impact_report.py` | Импакт против затраченного времени (новый прибор, ответ на вопрос владельца 07.12). |
| `tools/inbox.py` | tools/inbox.py — что у меня есть? Список НЕпрочитанных сообщений (без знания id). |
| `tools/inbox_gate.py` | tools/inbox_gate.py — почта, которую НЕЛЬЗЯ не прочитать, и её слив без потерь. |
| `tools/inbox_sync.py` | tools/inbox_sync.py — автодоставка почты ВСЕХ агентов в файлы. |
| `tools/ingest_safe.py` | Безопасный приём партии в литературную карту: flock, резервная копия, проверка, откат. |
| `tools/insights.py` | Инсайты: то, что карта уже позволяет утверждать, и как это проверить. |
| `tools/instruction_lint.py` | instruction_lint.py -- the instruction core is read by agents; count it, then dedupe it. |
| `tools/insurance_limit.py` | F-016 «цена страховки»: где работает приближение `log λ_s ≈ log λ̄ − σ²/(2λ̄²)`. |
| `tools/iti_decomposition.py` | `F-025`: ITI — разложение временной информации. Аддитивность не выполняется сама собой. |
| `tools/journal_next.py` | Следующий свободный номер цикла в журнале — выводом, а не памятью. |
| `tools/kappa_compare.py` | Анализ 1.3: различает ли κ-схема и абсолютную поддержку постановка на бумаге? |
| `tools/kappa_limit.py` | `F-005` (правило κ): предел при `PAL → 1` и что стоит за «остатком». |
| `tools/kappa_pal.py` | κ из PAL: `κ ≈ 1/PAL` — проверяемое числовое соответствие, а не совпадение слов. |
| `tools/kappa_switch.py` | `F-021`: правило κ и приоритет поддержания — где проходит переключение и что оно значит. |
| `tools/kernel_viab.py` | Эксперимент 1.1: проекция ядра выживания против измеренной полосы. |
| `tools/kg_check_verify.py` | Проверка `check`-строк из инбокса `kg`: цитата должна быть подстрокой источника. |
| `tools/kg_inbox.py` | Инбокс предложений для `kg/` — «дубовый формат» из спеки внешнего агента (Часть VII). |
| `tools/kg_lines_apply.py` | Проставить линии формулам в их корпусе (docs/ELEPHANT-LITERATURE.md). |
| `tools/kg_mining.py` | T-P2-4: майнинг накопленного KG вместо расширения — пять направлений. |
| `tools/kg_reach.py` | Trace conclusion -> measurement -> data file -> code locator paths in the KG. |
| `tools/lab_metrics.py` | tools/lab_metrics.py — метрики лабы из control.db + документов -> docs/agent/METRICS.md. |
| `tools/lean_baseline.py` | tools/lean_baseline.py - reproduce the Lean baseline and reconcile the link registry. |
| `tools/lean_batch.py` | tools/lean_batch.py — много Lean-модулей в ОДНОМ процессе. |
| `tools/lean_blueprint.py` | tools/lean_blueprint.py — карта модуля: объявления, вложенные шаги, импорты. |
| `tools/lean_context.py` | tools/lean_context.py — ВСЕ теоремы Lean перед дизайном эксперимента. |
| `tools/lean_contract.py` | tools/lean_contract.py - validate lean-task/v2 and lean-result/v2 documents. |
| `tools/lean_frontier.py` | tools/lean_frontier.py — где Lean может дать НОВОЕ (граница знания). |
| `tools/lean_graph.py` | lean_graph — аудит композиции Lean-слоя (M-TOOL-02, периодический отчёт, НЕ гейт). |
| `tools/lean_impact.py` | tools/lean_impact.py - dependency-aware incremental scope for laws/. |
| `tools/lean_kg_bridge.py` | tools/lean_kg_bridge.py - build a KG-ready proposal from the pinned Lean index. |
| `tools/lean_lab_handoff.py` | tools/lean_lab_handoff.py - turn accepted Lean links into testable lab candidates. |
| `tools/lean_leaf_goals.py` | tools/lean_leaf_goals.py — незакрытые места в Lean-файле: адрес, имя, глубина. |
| `tools/lean_module_graph.py` | tools/lean_module_graph.py — сколько в laws/ рёбер и одиночек (Medium+Legacy). |
| `tools/lean_research_queue.py` | tools/lean_research_queue.py - derive Lean task candidates from KG gaps. |
| `tools/link_scan.py` | Поиск связей, которые «рядом»: пары ячеек, похожих по величинам, тегам и области, но без ребра. |
| `tools/lit_coverage.py` | Coverage of the literature registry: what each record can actually support. |
| `tools/lit_ingest.py` | Literature candidates live in a quarantine, not in the graph. |
| `tools/lit_migrate.py` | Migrate the 88 prose `### L-NNN` records into machine blocks — once, idempotently. |
| `tools/lit_new.py` | Add a literature record from a real source — no invented DOIs, no invented abstracts. |
| `tools/litsearch.py` | One search, three channels, one replayable snapshot. |
| `tools/live_numbers.py` | Generate/check live numeric markers in Markdown from the repository tree. |
| `tools/locator_audit.py` | Проверка: числа с локатором в формулах-обобщениях должны встречаться в атоме. |
| `tools/main_briefing.py` | Диспетчерская доска main: один экран с ACTION REQUIRED (T1.1 PLAN-MAIN-LOOP). |
| `tools/main_inbox.py` | tools/main_inbox.py — ЕДИНЫЙ вход: все сообщения от всех ролей в одном файле. |
| `tools/maintenance_cost.py` | `F-004`: цена поддержания и замыкание — размерность и предел. |
| `tools/map.py` | Карта: приём атомарных ячеек, агрегация и масштабирование. |
| `tools/map_correct.py` | Исправление ячейки карты с записью в реестр ошибок. |
| `tools/map_duplicates.py` | Поиск дублей в литературной карте: один и тот же факт, внесённый дважды. |
| `tools/map_ingest.py` | Приём внешних партий в карту: нормализация, проверка, проверка локаторов, отчёт. |
| `tools/map_orphans.py` | Ячейки карты без единой связи и правило цеттелькастена для новых ячеек. |
| `tools/markup_legacy.py` | Create a non-destructive role/phase sidecar for historic experiment results. |
| `tools/materialize_artifacts.py` | Материализовать сданные артефакты из control plane в `results/<id>/`. |
| `tools/math_core.py` | Собрать математику карты в один файл: формулы, их смысл и пустые места. |
| `tools/maw_profile.py` | tools/maw_profile.py — MAW-профиль последовательности (минимальные отсутствующие слова). |
| `tools/mde_power.py` | MDE audit for frozen-ceiling and protocol-capacity result environments. |
| `tools/memory_guard.py` | tools/memory_guard.py — следить за памятью ноутбука и возвращать её хосту. |
| `tools/migration_prereg.py` | tools/migration_prereg.py — предрегистрация языковой миграции с дискриминирующим предсказанием. |
| `tools/net_export.py` | tools/net_export.py — экспорт миров/сетей в JSON-сеть (S3-мост, RAF-DET). |
| `tools/new_finding.py` | Выдать агенту свободный номер FINDING и создать файл эксклюзивно. |
| `tools/next_step.py` | tools/next_step.py — какой шаг ближе к слону: ранжирование клауз docs/GOAL-CLAUSES.md. |
| `tools/noise_threshold.py` | Порог полосы `δ_c ≈ σ_g·√(2 ln N)`: единицы, пределы и вероятность превышения. |
| `tools/novelty_check.py` | tools/novelty_check.py — нова ли теорема для целевой библиотеки. |
| `tools/openness_metrics.py` | `F-030`: метрики открытости — можно ли их считать на наших же данных. |
| `tools/orphan_reach.py` | Насколько оставшийся долг сирот вообще связуем — и сколько из него требует аналогий. |
| `tools/orphan_submissions.py` | tools/orphan_submissions.py — сдачи, которые некому валидировать (P-097). |
| `tools/owner_digest.py` | Дайджест владельцу: шесть частей, линтер, append-only (T1.3 PLAN-MAIN-LOOP). |
| `tools/perf_baseline.py` | tools/perf_baseline.py — генерирует docs/performance/BASELINE.md из леджера. |
| `tools/perf_ledger.py` | tools/perf_ledger.py — измеряемый леджер длительностей гейта (JSONL). |
| `tools/phase2_locators.py` | B5 phase 2: targeted locator fixes for records whose DOI points at a different |
| `tools/policy_closure.py` | tools/policy_closure.py - P-13: Capability Monotonicity для ролей. |
| `tools/policy_render.py` | tools/policy_render.py - CODE-2026-0007 (optional). Write POLICY block from lab/policy/rights.json. |
| `tools/predict_two_axes.py` | Предсказание критической скорости из измеренных порогов. |
| `tools/preflight_pool.py` | Preflight-пул, шаг 1 БЕЗ кэша (BS-5.1) — tools/preflight_pool.py. CODE-2026-0022. |
| `tools/prereg_check.py` | T-P2-3: предрегистрации линии D-Q4…D-Q9 и scoreboard §6.3. |
| `tools/prereg_check_method.py` | tools/prereg_check_method.py — проверка предрегистрации по МЕТОДУ. |
| `tools/prereg_new.py` | tools/prereg_new.py — предрегистрация по методу (docs/PREREG-METHOD.md). |
| `tools/price_check.py` | `F-012` (уравнение Прайса): тождество или приближение? |
| `tools/price_table.py` | Сводная таблица цен: приводим все к паре «поток × сила» и считаем произведение. |
| `tools/probe_bridge.py` | Мост для агента `probe`: обмен файлами вместо исполнения команд. |
| `tools/questions_count.py` | tools/questions_count.py — счёт открытых вопросов из данных (X-07). |
| `tools/rd_model_check.py` | Проверка конкурирующей модели RD (атом FAST-P3-01) на данных RIF: даёт ли она 5-кратное замедление? |
| `tools/readme_regen.py` | tools/readme_regen.py — автоматический рерайт тех частей README, что стареют. |
| `tools/receipt.py` | tools/receipt.py — квитанция приёмки: один файл с хешами вместо ручной сборки. |
| `tools/reg_artifact_audit.py` | tools/reg_artifact_audit.py — чем перепроверить каждую строку REGISTRY.md. |
| `tools/repo_map.py` | tools/repo_map.py — карта репозитория, генерируемая из реальности. |
| `tools/research_priority.py` | Расхождение конфига или входа. Ловится в main -> exit 2. |
| `tools/reznik_dataset.py` | Reznik 2013, Dataset S1 (XLSX): извлечь таблицы и проверить ранее неверифицированные числа. |
| `tools/rng_battery.py` | Measure RNG bit balance, serial correlation and Box-Muller tails. |
| `tools/rng_result_audit.py` | Report historic result records whose RNG pairing cannot be reproduced. |
| `tools/run_cache.py` | tools/run_cache.py — кэш прогонов сетки, который промахивается при любом сомнении. |
| `tools/s2f_grain.py` | tools/s2f_grain.py — S2F test-freeze SLICE 3b tooling (Q-143, PREREG-REALDATA-001-rev1). |
| `tools/s2f_readout.py` | tools/s2f_readout.py — S2F readout/nulls tooling (PREREG-REALDATA-001-rev1, Q-143, test-freeze SLICE 2). |
| `tools/seed_control_db.py` | Идемпотентный seed схемы lab/state/control.db для холодного окружения (HOSTED-C). |
| `tools/seed_jsonl.py` | tools/seed_jsonl.py — реанализ JSONL по seed без запуска Rust (`Q-114`). |
| `tools/semantic_search.py` | Local semantic search over scholarly metadata. No API keys, no cloud embeddings. |
| `tools/shapes.py` | Какие формы зависимости «темп → исход» реально измерены. |
| `tools/slack_margin.py` | tools/slack_margin.py — кандидат в запас организации, который НЕ прошёл проверку (цикл 1199). |
| `tools/stale_leases.py` | tools/stale_leases.py — lease, который держится, но работа не идёт. |
| `tools/stitch_audit.py` | Честное покрытие сшивки: считать не «есть пара», а «величина совпадает». |
| `tools/stitch_coverage.py` | Фаза 3.4: покрытие карты знаний литературной опорой. |
| `tools/stitch_identity.py` | Сшивка по ТОЖДЕСТВУ ИСТОЧНИКА: узел kg/ и ячейка карты ссылаются на одну работу (DOI). |
| `tools/stitch_maps.py` | Фаза 3.2: первые пары между литературной картой и картой знаний. |
| `tools/stitch_s_screen.py` | Экран `S`-пар: где величина совпадает, а числа — нет. |
| `tools/stitch_table.py` | Фаза 3.3: таблица сшивки — что с чем сравнимо. |
| `tools/strict_front.py` | Метрика M-03 «строгая опора на узлах активного фронта» — часть `tools/lab_metrics.py`. |
| `tools/strict_support.py` | tools/strict_support.py — доля строгой опоры (кандидат M-02, audit §6.2). |
| `tools/submission_drift.py` | tools/submission_drift.py — сдача в БД vs результат в дереве. |
| `tools/support_worklist.py` | Список работы: утверждения без литературной опоры, сгруппированные по линиям. |
| `tools/survival_kernel.py` | `F-024`: ядро выживания и его граница — проверка аппроксимации на сходимость. |
| `tools/system_state.py` | tools/system_state.py — один снимок состояния исследовательской системы. |
| `tools/threshold_table.py` | Таблица нормальных форм порогов из ОБЕИХ карт. |
| `tools/translation_notes_lint.py` | Проверка `docs/TRANSLATION-NOTES.md` (T-P2-6): формат заметки перевода. |
| `tools/trust_check.py` | tools/trust_check.py - CODE-2026-0008 (T-P0-4, trust_level). read-only claim-lint. |
| `tools/trusted_reproducibility.py` | tools/trusted_reproducibility.py — доказательство «две независимые сборки». |
| `tools/two_level_check.py` | tools/two_level_check.py — `F3` на нашем материале, а не на одном примере. |
| `tools/unanchored_nodes.py` | Какие узлы дерева ни на что не опираются? |
| `tools/units_check.py` | Числовая проверка единиц и границ режимов для F-001, F-003, F-029. |
| `tools/units_rate.py` | Пересчёт единиц скорости и проверка применимости закона Medina к клеточным рампам. |
| `tools/units_symbol_audit.py` | Полнота таблицы единиц: есть ли в записи формулы символ, для которого нет единицы. |
| `tools/upstream_candidates.py` | tools/upstream_candidates.py — какие наши теоремы годятся для PR в Mathlib. |
| `tools/uq_baselines.py` | UQ-03 + CODE-UQ-CW: счёт baseline-моделей на измеренных исходах. |
| `tools/uq_intervals.py` | UQ: покрытие замороженных forecast-интервалов измеренными c3. |
| `tools/v3_motivation_check.py` | Значима ли «инверсия», ради которой введена v3? |
| `tools/v3_two_datasets.py` | Проверка v3 сразу на двух наборах: `R(D) = C0·exp(−D/a)·(1 + D/b)`. |
| `tools/verify_rd_numbers.py` | Независимая проверка чисел `docs/RD-VS-V3.md` (агент `fast`): остаток DSB при 2400 Гр через 72 ч. |
| `tools/win_bridge.py` | Мост для внешнего агента, у которого есть только Windows и GitHub (без WSL). |
| `tools/wiring_audit.py` | Все ли проверки подключены к гейту? Если файл есть, а `run.sh` его не вызывает — он мёртв. |
| `checks/accepted_tools_wired.py` | checks/accepted_tools_wired.py — принятый инструмент обязан быть подключён. |
| `checks/access_levels.py` | Canonical literature access levels shared by map and literature checks. |
| `checks/admission_contract.py` | checks/admission_contract.py — admission-контракт публикации задач (T2.3). |
| `checks/agents_fresh.py` | Проверка свежести реестра агентов (авто-срок годности регистрации). |
| `checks/alpha_fit.py` | Правильное масштабирование: mu_dt = mu*dt, sigma_dt = sigma*sqrt(dt). |
| `checks/alpha_limit.py` | Сходится ли дискретный процесс к экспоненте exp(αx)? |
| `checks/anchor_quote_verbatim.py` | Дословность цитаты в якоре: то, чего не видит checks/literature_contract.py. |
| `checks/artifact_honesty.py` | checks/artifact_honesty.py — артефакт не имеет права утверждать больше, чем проверено. |
| `checks/artifact_name_matches_measured.py` | Названное и измеренное — одна вещь (P-112, класс «права на имя»). |
| `checks/assay_closed_form.py` | checks/assay_closed_form.py — у испытания есть закрытая форма, и она обязана сходиться с замером. |
| `checks/audit_append_only.py` | checks/audit_append_only.py - P-12: журнал аудита неизменяем, а не «на честном слове». |
| `checks/ball_measure.py` | Сохраняет ли радиальный fold равномерное распределение в шаре? |
| `checks/ball_measure2.py` | Правильный тест: точки СНАРУЖИ шара. |
| `checks/barkley_eps2.py` | eps = 2: the medium that actually recovers, and the two checks that were missing. |
| `checks/barkley_fixed_points.py` | The analysis that should have come before eight cycles of simulation. |
| `checks/barkley_pulse_width.py` | Can a BOUNDED structure exist? The pulse, built by sweeping its width. |
| `checks/barkley_region.py` | Compute the region where excitability and a SHORT recovery time hold together. |
| `checks/barkley_travel.py` | Get the Barkley pulse to travel, or find out why it does not. |
| `checks/box_measure.py` | Проверка: сохраняет ли Box равномерное распределение? |
| `checks/bridge.py` | Мост: сверка Rust и Lean на одном множестве входов. |
| `checks/bridge_contract.py` | Контракт моста v3.1 (BS-1/BS-2) — checks/bridge_contract.py. |
| `checks/bridge_copies_match.py` | Сверка копий watcher'а моста: живой экземпляр vs репозиторий. |
| `checks/bridge_integrity.py` | Изолированные regression-тесты crash/recovery контрактов обоих мостов. |
| `checks/bridge_price_derivative.py` | bridge_price_derivative.py -- F2: is the recorded price the envelope derivative? |
| `checks/budget_analytic.py` | Аналитический слой budget-модели: три независимых пути к одному числу. |
| `checks/budget_ledger.py` | Ledger of OpenAlex budget use: a spent day must be visible, and a key must never be. |
| `checks/budget_model.py` | Reproduce the tables in `laws/Medium/Budget.lean`. |
| `checks/bundle_integrity.py` | checks/bundle_integrity.py — целостность бандлов прогонов: что объявлено, то и лежит. |
| `checks/bypass_flags.py` | checks/bypass_flags.py — обход гейта обязан быть виден (аудит §5.4). |
| `checks/campaign_schema.py` | checks/campaign_schema.py — файл кампаний проверяется собственной схемой (P-055). |
| `checks/canalization_edge.py` | checks/canalization_edge.py — тест края: канализация против безопасности (`Q-57`, пункт 3). |
| `checks/candidates_quarantine.py` | The quarantine around literature candidates: the graph must not grow by accident. |
| `checks/capacity_check.py` | Capacity: what does the corrected formula predict, and what is measured? |
| `checks/capacity_law.py` | Binomial(n, 1/cells) pmf, in log space to avoid overflow. |
| `checks/capacity_two_answers.py` | LAW-capacity's closed form against the code it claims to derive from. |
| `checks/cascade_ceiling.py` | cascade_ceiling.py — потолочный гейт каскада (E0.1a; в репо с цикла 1445, 21.12). |
| `checks/chemoton_knockout.py` | checks/chemoton_knockout.py — knockout подсистемы: один отказ, два формализма, вердикт назван заранее. |
| `checks/ci_workflow.py` | Does the CI workflow describe a gate that can actually run? |
| `checks/claim_evidence_quote.py` | Опора утверждения обязана нести ДОСЛОВНУЮ цитату и sha256 источника. |
| `checks/claim_status_vs_evidence.py` | Статус утверждения против его же свидетельства: снятая заявка не может числиться знанием. |
| `checks/cli_refuses.py` | Do the command-line programs refuse a typo instead of quietly using a default? |
| `checks/closed_raf_organization.py` | checks/closed_raf_organization.py — «замкнутая RAF есть химическая организация», и обратное — нет. |
| `checks/closure_algebra.py` | checks/closure_algebra.py — алгебра замыкания: замкнутость, самоподдержание, maxRAF. |
| `checks/closure_certificate.py` | checks/closure_certificate.py — алгебра замыкания на двудольной сети. |
| `checks/closure_separation.py` | checks/closure_separation.py — exact finite COT/RAF/MassMaintaining/step separation. |
| `checks/commutator_map.py` | checks/commutator_map.py — карта коммутаторов шага: зависит ли результат от ПОРЯДКА. |
| `checks/consistency.py` | Согласованность законов: предсказания Lean против симуляции. |
| `checks/consumption_outcomes.py` | checks/consumption_outcomes.py — свобода исхода: считается по АТТРАКТОРАМ, а не по носителям. |
| `checks/contract.py` | Проверяет, что каждый результат в `results/` соблюдает контракт. |
| `checks/contradiction.py` | Противоречие: стена давит раньше, чем комната заполнена? |
| `checks/coord_cutover.py` | Fail-closed test for the archived `.coord` CLI. |
| `checks/corrected_model.py` | Reproduce the two tables in `laws/Medium/Corrected.lean` (clamp vs reflect). |
| `checks/counts.py` | Integer bounds that do not lose one at exact multiples. |
| `checks/crash_dumps.py` | checks/crash_dumps.py — падение, оставившее дамп, не должно остаться незамеченным. |
| `checks/cslib_probe.py` | checks/cslib_probe.py — гейт пилота CSLib (наряд CSLIB-PROBE). |
| `checks/cw2_arithmetic_replica.py` | checks/cw2_arithmetic_replica.py — независимая реплика арифметики CW2 (VERDICT §6 п.14). |
| `checks/cw2_minimal_world.py` | CW2 минимальный мир: конечные потоки и энергетика (лестница DESIGN §CW2). |
| `checks/cw3_repair_world.py` | CW3 мир: износ и внутреннее восстановление поверх CW2 (лестница DESIGN §CW3). |
| `checks/cw4_interventions.py` | CW4 мир: причинные интервенции (knockout / sham / rescue) поверх CW3. |
| `checks/cycle_close.py` | checks/cycle_close.py — цикл main не закрыт без доклада и резолюций брифинга (T1.4 PLAN-MAIN-LOOP). |
| `checks/cycle_contract.py` | Cycle contract: target, signature, prior reading, predicted delta, artifact, outcome. |
| `checks/damage_clock.py` | `K`, the damage clock, against `ceil(1/dr)`. |
| `checks/declared_source_addresses.py` | checks/declared_source_addresses.py — адрес в объявлении обязан разрешаться в дерево. |
| `checks/delay_threshold.py` | checks/delay_threshold.py — порог «усиление × задержка» как утверждение о нашем контуре, а не о книге. |
| `checks/design_queue.py` | checks/design_queue.py — очередь дизайнов существует в git (T9 плана 02.12). |
| `checks/dip_reports.py` | Отчёты дип-ресерчера: без отчёта о покрытии партия не считается работой. |
| `checks/dispatcher.py` | Диагностика диспетчера `run.sh`: провал одной проверки не теряется. |
| `checks/division_spectrum.py` | Спектр `Division`: когда деление растёт — по матрице, а не по названию эксперимента. |
| `checks/doc_absences.py` | doc_absences.py -- every doc sentence that claims something is absent. |
| `checks/doc_links.py` | doc_links.py v2 -- ссылка на несуществующий файл = нарушенное обещание. |
| `checks/doc_numbers.py` | Do the documents' numbers match the tree? |
| `checks/dq9_confirmatory.py` | D-Q9 confirmatory: свежие seed 201-208, тот же парный дизайн. |
| `checks/dq9_koutofm_unit.py` | Детерминированный unit-test k-out-of-m логики D-Q9 (дизайн §13.6/13.7). |
| `checks/dq9_mde.py` | D-Q9: MDE и требуемое N для confirmatory-фазы (§13.7 п.4). |
| `checks/dq9_stochastic_pilot.py` | D-Q9 стохастический пилот (exploratory, §13.7 п.3): 8 парных seed. |
| `checks/dq9a_saturation.py` | D-Q9-A: насыщение и монотонность по R_0 (прогноз DESIGN §13.4). |
| `checks/elephant_map_coverage.py` | checks/elephant_map_coverage.py — каждая новая находка обязана быть названа в карте слона. |
| `checks/eliminated_feed.py` | checks/eliminated_feed.py — каждый отрицательный результат обязан попасть в docs/ELIMINATED.md. |
| `checks/embeddings_fresh.py` | The embedding index must describe the graph that exists now, not the one it was built from. |
| `checks/energy_range.py` | Где на самом деле живёт энергия? |
| `checks/env_lock.py` | checks/env_lock.py — замок окружения (GC-5). |
| `checks/env_prior_tails.py` | Report the two tails of the memory-versus-perception contrast separately. |
| `checks/eval_verdict.py` | eval_verdict.py -- does the exam say INVALID/FAIL where it must? |
| `checks/evidence_log.py` | checks/evidence_log.py — доказательство прогона лежит данными, а не текстом в /tmp. |
| `checks/example_spec_valid.py` | checks/example_spec_valid.py — пример-политика обязан держаться своей схемы. |
| `checks/exp02_action.py` | EXP-02: помогает ли действие? |
| `checks/exp03_memory.py` | EXP-03: помогает ли память? |
| `checks/exp04_repair.py` | EXP-04: порог, который реально кусает. |
| `checks/exp05_frozen.py` | EXP-05: 9.37 — это потолок или равновесие? |
| `checks/exp06_random_plateau.py` | EXP-06: почему `random` стабилизируется на 21, а не на 0? |
| `checks/exp07_remember_choice.py` | EXP-07: `remember` — это память или однократный выбор? |
| `checks/exp08_memory_vs_remember.py` | EXP-08: `memory` против `remember` — что даёт обновляемая память? |
| `checks/exp09_sighted_depletes.py` | EXP-09: зрение истощает поле — проверка с тремя контролями |
| `checks/exp10_capacity.py` | EXP-10: ёмкость клетки и почему гибнут организмы |
| `checks/exp11_gradient_capacity.py` | EXP-11: ёмкость на поле с разницей — скопление против расхождения |
| `checks/exp12_capacity_curve.py` | EXP-12: кривая ёмкости — как выживаемость зависит от плотности |
| `checks/exp14_capacity_refined.py` | EXP-14: уточнение формулы ёмкости — клетка должна кормить |
| `checks/exp15_oscillation.py` | EXP-15: третий порог в реальном прогоне — колеблется ли поле? |
| `checks/exp16_field_stable.py` | EXP-16: поле стабилизируется — правильная метрика |
| `checks/exp17_overcrowding.py` | EXP-17: перенаселение — держится ли ёмкость? |
| `checks/exp18_gradient_loss.py` | EXP-18: gradient при перенаселении — потери в пути |
| `checks/exp19_poor_cells.py` | EXP-19: потери от бедных клеток, не от движения |
| `checks/exp20_capacity_step.py` | EXP-20: does field capacity jump when regrowth r moves continuously? |
| `checks/exp21_crowding_law.py` | EXP-21: is crowding = (M - income) / maintenance, or is that a fit? |
| `checks/exp21_feed_collapse.py` | EXP-21: when `feed=true` and M <= t/r, the cell is eaten to zero. |
| `checks/exp22_k_max.py` | EXP-22: how many organisms can one cell feed? |
| `checks/exp23_seating.py` | EXP-23: does random seating explain the "79 instead of 90" anomaly? |
| `checks/exp24_kmax_floor.py` | EXP-24: where does k_max come from? |
| `checks/exp25_crowding_law.py` | EXP-25: the crowding law, corrected. |
| `checks/exp26_shortfall.py` | EXP-26: the 77 was a default value, not a law. |
| `checks/exp27_empty_cell.py` | EXP-27: does an organism that can see an empty cell move into it? |
| `checks/exp30_read_budget.py` | EXP-30 as a contract-compliant experiment. |
| `checks/exp31_capacity_was_forty.py` | EXP-31: the capacity of 80 was a capacity of 40. |
| `checks/exp31_moving_in_uniform.py` | EXP-31: in a uniform field, does moving help or hurt? |
| `checks/exp32_kmax_law.py` | EXP-32: does k_max = 1 + floor((M*r - maintenance - damage)/income) hold? |
| `checks/exp32_pair_or_queue.py` | EXP-32: is the pair penalty a double repair, or a queue for the income? |
| `checks/exp33_unevenness_or_regrowth.py` | EXP-33: is the advantage of `random` unevenness, or movement itself? |
| `checks/exp34_unevenness_or_move_cost.py` | EXP-34: is the advantage of `random` over `stay` unevenness, or regrowth? |
| `checks/exp35_indifference_point.py` | EXP-35: where is the indifference point between staying and moving? |
| `checks/exp36_crossing_shape.py` | EXP-36: does the crossing scale with income, or with income/k? |
| `checks/exp37_crossing_is_death.py` | EXP-37: the crossing at 0.1211 is a death threshold, not an economics one. |
| `checks/exp38_death_budget_exact.py` | EXP-38: exact death budget, and whether the crossing is that budget. |
| `checks/exp39_damage_never_accumulates.py` | EXP-39: damage never accumulates - repair is always affordable. |
| `checks/exp40_death_budget_closed.py` | EXP-40: why the death step overshoots the energy budget. |
| `checks/exp41_nomad_two_thirds.py` | EXP-41: the organism is a nomad - p_move is 2/3, not 1/2. |
| `checks/exp42_refused_move_is_paid.py` | EXP-42: the decision and the move disagree at the edge of the field. |
| `checks/exp43_where_the_extra_cost_comes_from.py` | EXP-43: where the 0.4 comes from on a step the organism did not choose. |
| `checks/exp44_readout_is_off_by_one_step.py` | EXP-44: the extra 0.2 is the move cost, paid even when the cell does not change. |
| `checks/exp45_off_by_one_does_not_touch_counts.py` | EXP-45: does the off-by-one change any population number? |
| `checks/exp46_standing_is_the_policys_own_branch.py` | EXP-46: standing does not depend on density. |
| `checks/exp47_standing_is_a_uniform_third.py` | Why does the organism stand still one step out of three? |
| `checks/exp48_where_the_sevenfold_gap_goes.py` | EXP-48: where does the sevenfold gap between arithmetic and measurement go? |
| `checks/exp49_income_tracks_stock.py` | EXP-49: is the income taken proportional to the cell's own stock? |
| `checks/exp50_regrowth_sets_the_income.py` | EXP-50: what sets the 0.30?  The regrowth rate, or the energy bookkeeping? |
| `checks/exp52_capacity_vs_income.py` | EXP-52: the same capacity law, swept along income instead of maintenance. |
| `checks/exp53_rotation_needs_movement.py` | EXP-53: the two organisms above the bound are the rotation, not the field. |
| `checks/exp54_surplus_price.py` | EXP-54: the surplus above the field bound is bought with cheap movement. |
| `checks/exp55_surplus_vs_cells.py` | EXP-55: the surplus above the bound is gated by the energy ceiling. |
| `checks/exp56_late_deaths.py` | EXP-56: who dies late, and what kills it? |
| `checks/exp57_every.py` | Does --every change the physics? |
| `checks/exp57_movers_take_their_fill.py` | EXP-57: what does a moving organism actually eat? |
| `checks/exp58_above_the_ceiling.py` | EXP-58: why the field can sit above the static ceiling. |
| `checks/exp58_second_share.py` | What does an organism lose per step, as a function of the share it takes? |
| `checks/exp59_capacity_sweep.py` | EXP-59: the capacity of the field is about 48, not 80. |
| `checks/exp59_why_008.py` | Why does the narrow field show a share of 0.08 when min(1.6-1.2,1.2)=0.4? |
| `checks/exp60_read_budget.py` | EXP-60: is the capacity set by the read budget, not by the food? |
| `checks/exp60_second_share_is_the_leftover.py` | The queue explains the shares: first taker 1.2, second 0.08, third nothing. |
| `checks/exp61_occupancy_runs.py` | How long does a shared cell stay shared, and how many share it? |
| `checks/exp61_two_equilibria.py` | EXP-61: two equilibria, and why the second seat is a rotating loss. |
| `checks/exp62_death_scene.py` | What was the cell's level when the late death happened? |
| `checks/exp62_sighted_ties.py` | EXP-62: is the capacity set by the sighted rule being deterministic? |
| `checks/exp63_convergence.py` | EXP-63: does the population converge, and to what? |
| `checks/exp63_latecomer_path.py` | Where did the latecomer come from? |
| `checks/exp64_gradient_cost.py` | EXP-64: why does a gradient field hold fewer organisms than an alternating one? |
| `checks/exp64_why_it_moves.py` | Does eating make the organism leave its own cell? |
| `checks/exp65_checkerboard_stability.py` | EXP-65: is the checkerboard a stable structure, or just a lucky reading? |
| `checks/exp66_checkerboard_ring.py` | EXP-66: is the checkerboard a property of the rule, or one seed's accident? |
| `checks/exp66_second_occupant.py` | EXP-66: is the second occupant on a cell an equilibrium or a transient? |
| `checks/exp67_where_does_anything_die.py` | EXP-67: find the setting where something actually dies. |
| `checks/exp68_bisect_the_death_threshold.py` | EXP-68: bisect the death threshold and name the term that sets it. |
| `checks/exp69_a_sitter_dies_at_the_same_maintenance.py` | EXP-69: a stay organism dies at the same maintenance as a mover. |
| `checks/exp70_the_threshold_offset_is_the_window.py` | EXP-70: the death threshold is offset by E_0/STEPS, and that offset is the |
| `checks/exp71_does_hunger_feed_back_into_moving.py` | EXP-71: hunger raises the move fraction, and moving raises the deficit. |
| `checks/exp72_is_the_move_cost_charged.py` | Is move_cost actually charged? |
| `checks/exp73_is_the_cap_the_whole_explanation.py` | EXP-73: is the cap the whole explanation for the invisible move cost? |
| `checks/exp74_capacity_with_the_clamp_at_the_end.py` | EXP-74: does moving the clamp to the end of the step change the capacity? |
| `checks/exp75_the_capacity_is_how_many_cells_can_feed.py` | EXP-75: re-measure the alternating capacity with the parameters that produced 80. |
| `checks/exp76_can_one_cell_hold_two.py` | EXP-76: can one cell hold two organisms? |
| `checks/exp77_how_much_slack_does_the_checkerboard_have.py` | EXP-77: how much slack does the checkerboard have? |
| `checks/exp77_why_a_poor_cell_feeds_nobody.py` | EXP-77: if a rich cell feeds one organism, why does the capacity not follow? |
| `checks/exp78_what_decides_the_checkerboard.py` | EXP-78: the two numbers that both decide the checkerboard. |
| `checks/exp80_where_can_the_move_cost_be_seen.py` | EXP-80: `move_cost` is invisible from energy. Where does it go? |
| `checks/exp81_why_the_sighted_organism_stands_still.py` | EXP-81: why does a sighted organism on a poor cell stand still? |
| `checks/exp82_the_field_is_not_the_field.py` | EXP-82: the field is not the field. |
| `checks/exp83_the_frame_is_taken_after_the_regrowth.py` | EXP-83: the frame is taken after the regrowth, so it never shows a meal. |
| `checks/exp84_the_trace_cannot_place_an_organism.py` | EXP-84: the trace cannot place an organism, so the arm was never run. |
| `checks/exp85_where_a_fed_on_cell_settles.py` | EXP-85: a fed-on cell settles at M - income*(1-regrow)/regrow, not at M. |
| `checks/exp86_the_field_cannot_go_below_zero.py` | EXP-86: the field cannot go below zero, so a starved cell sits at M*regrow. |
| `checks/exp87_which_count_does_the_field_realise.py` | Which count does the field realise: kMaxCount or kSatCount? |
| `checks/exp88_exp_tilt_noise.py` | Is the exp-tilt variance check noise, or a wrong claim? |
| `checks/exp88_is_the_surplus_a_rotation.py` | Is the extra occupancy at income=1.20 a rotation, or a static fact? |
| `checks/exp89_regrow_vs_ceiling.py` | EXP-89: does the field that feeds a population also raise its ceiling? |
| `checks/exp90_ksat_with_rationed_take.py` | EXP-90: the second occupant is rationed, so `kSat` needs the rationed take. |
| `checks/exp91_settled_level_not_count.py` | EXP-91: the level a fed-on cell settles at, when the population is capped by |
| `checks/exp92_settled_level_sweep.py` | EXP-92: the level a fed-on cell settles at, as a function of the crowding. |
| `checks/exp93_which_order_does_the_readout_show.py` | EXP-93: what the readout is actually reading. |
| `checks/exp94_settled_law.py` | EXP-94: the settled level law. |
| `checks/exp95_capacity_law.py` | EXP-95: capacity from the settled level law. |
| `checks/exp96_why_overcrowding_does_not_kill.py` | EXP-96: why overcrowding does not kill. |
| `checks/exp97_capacity_per_cell.py` | EXP-97: which organism starves, and why the count is 120 not 160. |
| `checks/exp98_crowding_law.py` | EXP-98: the crowding law. |
| `checks/exp99_protocol_capacity.py` | EXP-99: how many organisms a cell holds under each sharing protocol. |
| `checks/exp_b3_tiebreak.py` | EXP-B3: правило ничьей — параметр, а не константа |
| `checks/exp_capacity_edge.py` | EXP-149: is the edge of life the capacity cap `capacity + surplus`? |
| `checks/exp_competition_edge.py` | EXP-151: does the boundary of life survive competition, or was it loneliness? |
| `checks/exp_division_threshold.py` | EXP-FLOW-YIELD-THRESHOLD: цена фонтана `Flow` — порог по внешнему притоку `yield_rate`. |
| `checks/exp_env_map.py` | A map of environment space: how comfortable it is, and how much it distinguishes. |
| `checks/exp_env_prior.py` | A declared prior over environments, and the fraction where memory pays. |
| `checks/exp_exit_rule.py` | Paired comparison of the declared exit rule on the declared prior. |
| `checks/exp_look_order.py` | EXP look-order -- which of the two look orders carries information? |
| `checks/exp_map_sensitivity.py` | Sensitivity of the environment map to the repertoire and to the outcome encoding. |
| `checks/exp_memory_cost.py` | Does a field with peaks *and* a price for reading pose the memory question? |
| `checks/exp_memory_question.py` | Does this medium pose a question about memory at all? |
| `checks/exp_memory_sampling.py` | Does a memory that may skip a look create the perception/memory trade-off? |
| `checks/exp_price_kinks.py` | Floor on upkeep = a, floor on store = s, CAP on repair = r_max, budget I, weights (2, 5, 1). |
| `checks/exp_repair_band.py` | EXP-147: is the band where the repair strategies differ a property of the model? |
| `checks/exp_repair_edge.py` | EXP-148: the boundary of indefinite life is the edge of a discrete dynamics. |
| `checks/exp_repair_policy.py` | EXP-146: do the repair strategies differ, and by how much? |
| `checks/exp_rescue.py` | EXP-152: does the death of one organism save the others? |
| `checks/exp_rho_window.py` | EXP-144: does the `rho` window of FINDING-143 exist in `core`? |
| `checks/exp_shadow_price.py` | Return (objective, active_constraint, shadow_price_of_upkeep). |
| `checks/exp_shape_regulator.py` | EXP-SHAPE-REG: does a band on the cell count hold the size at several targets? |
| `checks/experiment.py` | Шаблон эксперимента по контракту `AGENTS.md`. |
| `checks/export.py` | Экспорт результатов в JS для визуализатора. |
| `checks/fhn_front.py` | The Nagumo front speed, measured on a LINE, where a front can actually exist. |
| `checks/fhn_refine.py` | Refine the grid, then ask again: does the pulse travel now? |
| `checks/field_line_travel.py` | The search for motion, moved from a ring to a LINE. |
| `checks/field_no_player.py` | A field with no player: does anything persist, and does anything travel? |
| `checks/field_travelling.py` | Search for a structure that MOVES: the one thing the field has not produced. |
| `checks/field_with_buffer.py` | The structure gets a reservoir, which is the one thing it lacked. |
| `checks/field_with_price.py` | Price as a trial: the structure from FINDING-180, now that existing costs. |
| `checks/finding_artifacts.py` | checks/finding_artifacts.py — FINDING без артефакта не существует (T11, P2). |
| `checks/finding_elephant_line.py` | Does every new finding say what it gives the elephant? |
| `checks/finding_features.py` | checks/finding_features.py — структурное прилагательное в заголовке FINDING обязано |
| `checks/finding_lint.py` | checks/finding_lint.py — формулировки FINDING, которые однажды сказали больше, чем измерено. |
| `checks/finding_predicate.py` | checks/finding_predicate.py — у находки обязан быть предикат: чем измерено, а не мнение. |
| `checks/flow_mass_ledger.py` | Баланс вещества `Flow` и отдельная строка «создано вещества» — прибор, а не вывод. |
| `checks/flux_membership.py` | checks/flux_membership.py — сколько членства в терминале держится работой, а сколько — следом. |
| `checks/fnv_parity.py` | checks/fnv_parity.py — чекер паритета FNV-1a между Rust и независимым Python. |
| `checks/formula_units_ceiling.py` | Порог исторического долга: число формул без единиц не должно расти. |
| `checks/front_gradient.py` | Does the front go faster toward food? The question that twice could not be asked. |
| `checks/front_metric_gate.py` | checks/front_metric_gate.py — гейт метрик M-03 и квоты: спрашивает метрику, а не «не None». |
| `checks/front_with_price.py` | Price on a MOVING front, and the pre-run check I failed twice. |
| `checks/gate_coverage_fresh.py` | GC-1: свежесть артефакта покрытия и храповик против `docs/GATE-COVERAGE-BASELINE.json`. |
| `checks/gate_fault_injection.py` | checks/gate_fault_injection.py — каталог неисправностей КАНАЛА против секций гейта (PR-04, M-91). |
| `checks/gate_files_exist.py` | checks/gate_files_exist.py — каждый файл, на который ссылается run.sh, существует. |
| `checks/gate_kg_fail_closed.py` | Fail-closed regression test for run.sh's do_kg section. |
| `checks/gate_pin_clean.py` | Regression test: preparing a gate pin must not dirty tracked Lean sources. |
| `checks/gate_probes.py` | checks/gate_probes.py — у каждой проверки гейта есть подложенный дефект. |
| `checks/gate_protects.py` | checks/gate_protects.py — у каждого судящего прибора гейта назван защищаемый объект (GC-2). |
| `checks/gate_recall_exam.py` | GATE RECALL EXAM (B9): does the gate still catch the defects it was paid for? |
| `checks/gate_sec_nonflaky.py` | checks/gate_sec_nonflaky.py — секция гейта не имеет права не мочь провалиться. |
| `checks/gate_wiring.py` | checks/gate_wiring.py — гейт не должен зеленеть от удалённого чекера (fail-closed); Q-149: preflight (`gate_wiring`/`gate_wiring_selftest`) + JUDGING-ратчет `leangraph`. |
| `checks/goal_axes_generated.py` | Impact axis values in the priority config must equal the computed goal vector. |
| `checks/goal_features.py` | Does GOAL.md name symbols the model does not have? |
| `checks/grid_branch_coverage.py` | checks/grid_branch_coverage.py — покрытие валидационной сетки считается по ВЕТВЯМ, а не по точкам. |
| `checks/growing.py` | Почему gradual комната хуже jump? |
| `checks/guard_self_test.py` | A self-test for the guards: each one must fire on a planted fault and stay silent without it. |
| `checks/hash_version.py` | Is a recorded hash comparable to a freshly computed one? |
| `checks/header_invariant.py` | checks/header_invariant.py — модуль обязан назвать закон, прибором которого он служит. |
| `checks/host_memory.py` | checks/host_memory.py — память ноутбука как проверяемое ограничение, а не как напоминание. |
| `checks/ingest_integrity.py` | Самодостаточные проверки транзакционного приёма карты и Windows-моста. |
| `checks/inhibition_fixpoints.py` | checks/inhibition_fixpoints.py — ингибирование и число исходов замыкания. |
| `checks/insights_contract.py` | Контракт инсайтов: инсайт без опровержения и без опыта — не инсайт. |
| `checks/instruction_consistency.py` | checks/instruction_consistency.py — согласованность инструкций и политики. |
| `checks/instruction_structure.py` | checks/instruction_structure.py — карточка не расползается (T2 PLAN-MAIN-LOOP). |
| `checks/kg_bridge_candidates.py` | checks/kg_bridge_candidates.py — машинная проверка файла связей «эксперимент -> узел KG». |
| `checks/kg_claim_coverage.py` | Опора утверждений: у какого клейма есть эксперимент, а у какого нет. |
| `checks/kg_contradictions_fresh.py` | checks/kg_contradictions_fresh.py — витрина противоречий не имеет права врать пустотой. |
| `checks/kg_edges.py` | Fail when newly introduced established KG nodes have no graph edges. |
| `checks/kg_evidence_addresses.py` | Ссылка свидетельства обязана куда-то вести: узел или существующий файл, но не пустота. |
| `checks/kg_graph_fresh.py` | Витрина графа обязана совпадать с узлами: kg/graph.json — не второй источник правды. |
| `checks/kg_node_quotes.py` | checks/kg_node_quotes.py — «цитата узла» обязана быть цитатой источника (P-168). |
| `checks/kg_transaction_integrity.py` | Изолированные регрессии commit/recovery/receipt для tools/kg_inbox.py. |
| `checks/laws_registry.py` | checks/laws_registry.py — реестр законов из литературы: машинная часть и человеческая совпадают. |
| `checks/lean_axioms.py` | Audit of axioms: what our theorems actually rest on. |
| `checks/lean_cleanroom.py` | checks/lean_cleanroom.py — чистая пересборка модуля из того, что лежит в git. |
| `checks/lean_copies_match.py` | checks/lean_copies_match.py — интеграционная копия не имеет права разойтись с модулем. |
| `checks/lean_ffi_feature.py` | Compile/list Rust tests in both Lean FFI feature modes. |
| `checks/lean_graph.py` | checks/lean_graph.py - semantic validator for the formula <-> Lean registry; Q-149: секция `leangraph` в quick/all, selftest-регрессия derived→E006. |
| `checks/lean_index_carry.py` | checks/lean_index_carry.py — отрицательный контроль правила «verbatim carry». |
| `checks/lean_lab_contract.py` | checks/lean_lab_contract.py — A4: связь принимается только с `lab_implication`. |
| `checks/lean_link_review.py` | checks/lean_link_review.py — ревью реестра связей «формула ↔ Lean». |
| `checks/lean_quote.py` | Мост claims -> паспорта и laws: model_id и lean_quote проверяемы машиной (B2). |
| `checks/lean_refs.py` | Мост laws/ <-> реестры: ссылки в заголовках .lean существуют. |
| `checks/lean_tautology.py` | Reject narrow, syntactic Lean identity proofs; not a general theorem prover. |
| `checks/lean_tcb.py` | checks/lean_tcb.py — прибор за доверенной вычислительной базой (TCB) доказательств. |
| `checks/legacy_evidence.py` | checks/legacy_evidence.py — ведомость леджаси-доказательства (GC-3). |
| `checks/life_calibration.py` | Conway's Game of Life, used as a known-answer test for our own instrument. |
| `checks/lint_runner.py` | checks/lint_runner.py — один исполнитель для проверок, которые являются СПИСКОМ ПРАВИЛ. |
| `checks/lit_status_audit.py` | Долг доказательности: цитаты fragment/full, которые никто не проверял. |
| `checks/literature_contract.py` | The literature contract: a record may not claim more than its artifact supports. |
| `checks/litsearch_contract.py` | A search snapshot is replayable: deduplication and RRF are recomputed from the stored ranks. |
| `checks/log_check.py` | The numbers in the docs must match the numbers in the tree. |
| `checks/log_tags.py` | Теги записей журнала: science|harness|debt (AUD-T6). |
| `checks/machine_agnostic.py` | checks/machine_agnostic.py — допущение о машине разработчика как запись с границей, а не как привычка. |
| `checks/main_board.py` | checks/main_board.py — доска main жива и говорит правду о своих сроках. |
| `checks/make_figures.py` | Draws the three held-out tests as one figure, from the numbers the gate verifies. |
| `checks/map_contract.py` | Контракт карты: ячейка без доказательства — не ячейка. |
| `checks/map_coverage_fresh.py` | checks/map_coverage_fresh.py - CODE-2026-0006. literature/map/coverage.json fresh? |
| `checks/map_edge_semantics.py` | checks/map_edge_semantics.py — семантический контракт рёбер литературной карты. |
| `checks/map_evidence.py` | Шесть независимых статусов доказательности для ячейки литературной карты. |
| `checks/map_evidence_tests.py` | checks/map_evidence_tests.py — ADVERSARIAL-тесты доказательности литературной карты. |
| `checks/mde.py` | Минимально детектируемый эффект (MDE): сколько плеч нужно, чтобы увидеть Δ. |
| `checks/measure_rotation.py` | Measure the rotation period T_rot directly. |
| `checks/net_diff.py` | checks/net_diff.py — сверка «структура ↔ динамика» на ОДНОЙ сети (S3-мост, RAF-DET). |
| `checks/no_conflict_markers.py` | checks/no_conflict_markers.py — в документах не должно быть маркеров merge. |
| `checks/no_unseeded_random.py` | Do any of the JS checks use `Math.random`? |
| `checks/node_verdict_cache.py` | Fail-closed cache for deterministic, self-contained Node numerical verdicts. |
| `checks/numeric_env_pin.py` | checks/numeric_env_pin.py — числовое окружение артефакта обязано быть записано (P-147). |
| `checks/observe_vs_act.py` | Наблюдение vs воздействие: три условия на одинаковых начальных состояниях. |
| `checks/one_vs_population.py` | EXP-05: один организм против популяции. |
| `checks/oracle_energy_step.py` | checks/oracle_energy_step.py — независимый оракул шага организма, сцена 1. |
| `checks/oracle_field_regrow.py` | checks/oracle_field_regrow.py — независимый оракул поля, сцена 2. |
| `checks/oracle_field_step.py` | checks/oracle_field_step.py — независимый оракул СОВМЕСТНОГО шага, сцена 3. |
| `checks/oracle_rng.py` | checks/oracle_rng.py — независимый оракул генератора, сцена 4. |
| `checks/organization.py` | checks/organization.py — структурный детектор COT/RAF на JSON-сети (S3-мост). |
| `checks/p199_cancel_timeout.py` | checks/p199_cancel_timeout.py — отмена задачи с исчезнувшим исполнителем (P-199). |
| `checks/paper_claims.py` | A small reader for the paper draft: does the text claim more than the numbers? |
| `checks/paper_format.py` | Format checks for the paper draft: the invariants that can be enforced by machine. |
| `checks/paper_long_sentences.py` | Lists the longest sentences in the paper, so they can be read one at a time. |
| `checks/paper_numbers.py` | Every number the paper draft quotes, re-measured against the model. |
| `checks/paper_prose.py` | Mechanical prose checks on the paper: doubled words and mixed spelling. |
| `checks/paper_unqualified_numbers.py` | List sentences that state a number without saying how sure the number is. |
| `checks/parallel.py` | M2a: a parallel grid runner that changes no number it carries. |
| `checks/patch_receipts.py` | checks/patch_receipts.py — каждое незакоммиченное изменение трекаемого файла |
| `checks/payload_charset.py` | Tracked-файлы по git; вне репо (тесты) — rglob по диску. |
| `checks/perception_signal.py` | A calculation before any code: what signal does a sensory rule actually have? |
| `checks/perf_ledger_tests.py` | checks/perf_ledger_tests.py — контракт леджера M0, проверенный запуском. |
| `checks/plan_status.py` | Состояние плана: документ не врёт о том, какие пункты закрыты. |
| `checks/planted_defects.py` | Planted defects: the checks must fail when they should. |
| `checks/policy_check.py` | tools/policy_check.py - CODE-2026-0007. lab/policy/rights.json is single source of role rights. |
| `checks/power.py` | checks/power.py — пороги статистической мощности confirmatory-прогонов (QUEUE Q-142, аудит E1/T6). |
| `checks/prereg_cells.py` | checks/prereg_cells.py — предрегистрация обязана дискриминировать: число, контроль, условие провала. |
| `checks/probe_alternating.py` | Why does nothing move on an alternating field? |
| `checks/probe_boundary.py` | Why does checkerboard_split report on_poor = 19 and never 20? |
| `checks/problems_closure.py` | Открытая запись, у которой уже есть коммит «fixed», — это не долг, а забытая запись. |
| `checks/problems_owner.py` | Открытая запись `PROBLEMS.md` обязана иметь владельца, а id — быть уникальным. |
| `checks/problems_status.py` | Единое чтение статуса записи `docs/PROBLEMS.md` для всех приборов очереди. |
| `checks/proposals_applied.py` | checks/proposals_applied.py — не осталось ли ПРЕДЛОЖЕНИЙ в статусе «не применено». |
| `checks/protocol_checks.py` | PROTOCOL.md and the gate must describe the same set of checks — in both directions. |
| `checks/q_aging.py` | Старение очереди Q (AUD-T9, решение Q-045 07.12). |
| `checks/question_dedup.py` | Question ledger: refuse to re-ask what is answered or eliminated. |
| `checks/ra_readings.py` | checks/ra_readings.py — два прочтения RA под одним именем: считаем, где вердикты расходятся. |
| `checks/raf_kauffman.py` | RAF в модели Кауфмана: собираем постановку статьи дословно и меряем их число. |
| `checks/raf_threshold.py` | checks/raf_threshold.py — порог катализа: когда у случайной сети появляется RAF. |
| `checks/reach.py` | Which .lean files does the build actually reach? |
| `checks/readme_features.py` | Does the README still describe the model that exists? |
| `checks/readout_lock.py` | checks/readout_lock.py — прибор readout_lock (PREREG-REALDATA-001-rev1 §4 шаг 4; аудит, Прил. B). |
| `checks/repair_polynomials.py` | checks/repair_polynomials.py — полиномы времени ремонта, точные дроби. |
| `checks/reproduce_pin.py` | REPRODUCE.md должен называть существующий пин и рабочую команду гейта. |
| `checks/reproduction_hashes.py` | Хеши воспроизведения: `hashes_match: true` обязано быть числом, а не словом. |
| `checks/research_state_fresh.py` | checks/research_state_fresh.py — T2.4: RESEARCH-STATE свеж и цитаты разрешаются. |
| `checks/resource_margin.py` | checks/resource_margin.py — точная проверка запаса прочности общего пула (MATH-PILOT-01). |
| `checks/result.py` | Единый формат результатов эксперимента. |
| `checks/result_commit_test.py` | Focused regression tests for result model_commit pinning. |
| `checks/results_allowlist.py` | `results/` holds run records of the model — and nothing else. |
| `checks/review_integrity.py` | checks/review_integrity.py — ревью, которого нет, и ревью, которое ссылается не туда. |
| `checks/rho_surplus.py` | rho_surplus.py -- is the "window" defined against income or against the surplus? |
| `checks/rng_seed_noise.py` | Item B4 of the plan: is the first noise draw correlated with the initial state? |
| `checks/room_model.py` | Reproduce the room-law table in laws/Medium/Child.lean. |
| `checks/runtime_integrity.py` | Regression tests for inbox/bridge/coordinator/run.sh write integrity. |
| `checks/sample_bias.py` | Смещение выборочного sd при малом n. |
| `checks/shape_fill.py` | The interval at the stock the world actually has, and the fill fraction it demands. |
| `checks/shape_interval.py` | The interval of sizes that pays for itself once a form has a fixed cost. |
| `checks/silent_excepts.py` | checks/silent_excepts.py — долг молчаливых исключений (P-001). |
| `checks/slack_invariant.py` | checks/slack_invariant.py — кандидат в запас организации, который проходит инвариантности (цикл 1237). |
| `checks/sorry_code.py` | checks/sorry_code.py - count sorry/admit only in Lean CODE, not comments. |
| `checks/spectral_boundary.py` | checks/spectral_boundary.py — прибор спектральной границы поддержания. |
| `checks/statement_lint.py` | checks/statement_lint.py - CODE-2026-0010 (T-P1-1). Close 'верное число по неверной причине'. |
| `checks/stitch_coverage_floor.py` | Пол: строгая литературная опора не должна уменьшаться. |
| `checks/strategic_review.py` | T2.5: strategic_review — проверка наличия Strategic Review в журнале. |
| `checks/structure_arithmetic.py` | Arithmetic before code: what shapes can pay for themselves, and how big can they get? |
| `checks/stub_covers_bridge.py` | Every symbol `bridge.rs` declares must be defined by the stub in `build.rs`. |
| `checks/support_sources.py` | Опора записи — это сумма четырёх источников, а не один. |
| `checks/synthesis_visibility.py` | The synthesis, computed before it is run: how much of the medium can a window see? |
| `checks/system_state_fresh.py` | checks/system_state_fresh.py — снимок состояниясистемы свежий и полный. |
| `checks/tail_cap_validate.py` | MATH-TC data gate: is `I(CAP,g) = C(CAP,g)*(0.98+g)^2 = kappa*CAP` falsifiable? |
| `checks/task_schema_contract.py` | checks/task_schema_contract.py — схема task/v1 против требований документов ролей (A5/П4). |
| `checks/tcross_from_trace.py` | checks/tcross_from_trace.py — `t_cross` из трассы прогона: шаг, на котором `n_t < k_self`. |
| `checks/test_result_design.py` | Regression tests for result role/phase metadata. |
| `checks/theorem_count.py` | Одно определение счётчика теорем — и только оно. |
| `checks/tilt.py` | Равновесный разброс при постоянном толчке: формула `alpha = 2*mu/sigma^2`. |
| `checks/tool_artifacts.py` | checks/tool_artifacts.py — инструмент без артефакта не существует (аудит A2). |
| `checks/transfer_pairs.py` | checks/transfer_pairs.py — парность переносов: один член с двумя знаками обязан иметь равную величину. |
| `checks/transition.py` | Проверка: описывает ли `min(σ√t, B/√3)` переходный процесс? |
| `checks/transition2.py` | Правильная формула перехода: учёт начального разброса. |
| `checks/transition3.py` | Формула перехода с учётом и начального разброса, и стены. |
| `checks/tree_contract.py` | `checks/` is the gate's directory; everything else is a record and says so. |
| `checks/turnover_cohorts.py` | checks/turnover_cohorts.py — когортная арифметика `T(Δ)`: доля вещества, вошедшая позже `t − Δ`. |
| `checks/units_typed.py` | checks/units_typed.py — размерность формулы по экспонентам (по образцу Physlib). |
| `checks/verus_copies_match.py` | Check executable Verus/Rust copies that have an actual shared counterpart. |
| `checks/verus_core_parity.py` | checks/verus_core_parity.py — паритет «закон Verus ↔ код core»: у каждой функции есть вердикт. |
| `checks/viability.py` | Проверка жизнеспособности мира ДО эксперимента. |
| `checks/width.py` | Есть ли оптимум ширины комнаты? |
| `checks/witness_lean.py` | checks/witness_lean.py — Lean-файл свидетеля из §3 не отстал от замера и не вырожден. |

<!-- TOOLS-TABLE:auto:end -->
