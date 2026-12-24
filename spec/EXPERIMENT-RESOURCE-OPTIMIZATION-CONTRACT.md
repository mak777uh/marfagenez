# EXPERIMENT RESOURCE & OPTIMIZATION CONTRACT v0

**Статус:** проект контракта для Gate P1-science; не разрешение запускать новые биологические эксперименты. Источник: DEC-0013, `GOAL-QUEUE.md` G5.3–G5.4/S9.

## 1. Принцип

Перед каждым экспериментом — большим и малым — экспериментатор/лаборатория выбирает **где, на чём и как** его выполнять на основании данных, а не по привычке. Выбор и обоснование фиксируются. Перед длительным большим экспериментом обязательно попытаться сократить ожидаемую длительность/стоимость и записать историю попыток/эффекта.

## 2. Сущности

### ExperimentSpec
`id`, `request_id`, `requester`, `protocol_version`, `workload`, `objective`, `inputs` (hashes), `seeds`, `success_criteria`, `budget`, `expected_complexity`, `created_at`.

### ResourceProfile
`id`, `hardware` (CPU/GPU model, cores, VRAM/RAM), `runtime` (OS/.NET/Python/Lean/driver), `availability`, `cost_rate`, `capabilities`, `notes`.

### ExperimentPlan
`id`, `experiment_id`, `chosen_resource_id`, `chosen_engine`, `expected_runtime`, `expected_cost`, `selection_rationale`, `optimizations[]`, `created_at`, `status` (`planned|approved|running|done|failed|cancelled`).

### OptimizationAttempt
`id`, `experiment_id`, `kind` (algorithm/parameters/batch/parallelism/resource/cache/other), `description`, `expected_saving`, `measured_saving`, `status`, `evidence_ref`.

### RunManifest
`id`, `experiment_id`, `plan_id`, `resource` (CPU/GPU/driver), `protocol_version`, `env_manifest`, `inputs_hashes`, `seeds`, `started_at`, `finished_at`, `actual_runtime`, `actual_cost`, `optimizations_used[]`, `outputs` (CAS hashes), `exit_status`, `limitations`.

## 3. Обязательный поток

1. Получить WorkItem/ExperimentSpec.
2. Оценить workload, доступность ресурсов и бюджет.
3. Построить минимум один план выбора ресурса (CPU/GPU/engine) с обоснованием.
4. Если эксперимент длительный/большой — попытаться сократить длительность/стоимость; записать варианты и ожидаемый эффект.
5. Зафиксировать `ExperimentPlan`; при необходимости согласовать с Main.
6. Запустить; записать `RunManifest`; результаты и evidence — в CAS.
7. Вернуть заказчику + impact-предложения для MathGraph/литературного графа.

## 4. Выбор ресурса

- CPU предпочтителен для малых/дешёвых/сериализуемых задач; GPU — для параллельных/матричных/обучающих workloads, если выигрыш оправдывает стоимость/задержку.
- Проверять доступность/занятость, память/VRAM, версию драйвера/рантайма, совместимость протокола.
- Не считать GPU всегда лучше; фиксировать ожидаемый speedup и фактический.
- Несколько GPU/машин — позже; v0 — один ресурс на run.
- Если ресурс недоступен/несовместим — `UNKNOWN`/`BLOCKED`, не тихий запуск на другом ресурсе.

## 5. Оптимизация

Перед big-run: уменьшить размер/батч, выбрать лучший алгоритм/движок, использовать кэш/повтор, распараллелить/изменить seeds? (только если протокол позволяет), проверить, нельзя ли заменить большой прогон дешёвой алгебраической/перечислительной проверкой. Записывать каждую попытку и её эффект; неудачные попытки тоже сохранять. История оптимизаций — вход для будущих аудитов и метрик.

## 6. Ограничения

- Gate P1-science: новые биологические/научные эксперименты не запускать до готовности контура и MathGraph/Publication схем.
- Лаборатория исполняет, но не придумывает дизайн больших экспериментов; дизайн — Main/математик.
- LLM — только диагностика/объяснение нестандартных ошибок; не источник истины.
- Результат не считается доказанным из-за PASS экспериментатора; независимые runner/Lean/проверки артефактов.

## 7. Метрики

- actual/expected runtime & cost;
- измеренное сокращение длительности/стоимости от оптимизаций;
- доля воспроизводимых runs (replay/equal hash);
- доля успешных/неуспешных по типам ошибок;
- resource utilization/queue wait;
- доля планов с явным обоснованием ресурса и историей оптимизаций.
