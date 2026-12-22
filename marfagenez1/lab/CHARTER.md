# `lab/CHARTER.md` — устав мультиагентной лаборатории

**Версия:** 1.0 (Фаза 1 миграции, план v0.3)
**Источник истины о науке:** репозиторий `marfagenez` (Git). `lab/` — управляющий слой, не новый проект.
**Источник истины о control state:** `lab/state/control.db` (SQLite WAL, только ext4 WSL `/root`; никогда `/mnt/c`, UNC, SMB/9p). Файловые проекции (`inbox/`, `outbox/`, `accepted/`, `messages/`) восстановимы из БД и не являются хранилищем состояния. Корень проекции содержит атомарно заменяемый файл `CURRENT`; читатель разрешает его через сервис в неизменяемый каталог `snapshots/<sha256>/`. Прямые файлы в корне не являются актуальным снимком.

## 1. Назначение

Любое число исполнителей одновременно берёт задачи без потери обновлений, двойного исполнения и записи устаревшего исполнителя в новую попытку. Результат принимается только после воспроизведения доверенными гейтами. Научная истина остаётся в этом репозитории; ничего не переписывается с нуля.

## 2. Роли и права

| Роль | Права | Запреты |
|---|---|---|
| Владелец | утверждает стратегию, необратимые операции; push — только по его явному «отправляй» | — |
| Главный агент (`main`) | публикует task version, приоритеты, запускает субагентов, принимает научное решение, интегрирует, коммитит и пушит | принимать непроверенное, обходить trusted gates, делегировать финальное принятие |
| Внешний планировщик | proposals с revision/CAS, правка своих submitted/changes_requested proposals | публиковать задачи, менять опубликованную/взятую задачу |
| Исполнитель | claim, heartbeat, работа в песочнице, submit, read/ack сообщений | писать в канонический репозиторий, чужие задачи, произвольные gate-команды |
| Субагент main | triage, анализ, воспроизведение, рекомендация | финальное `accepted`, Decision, commit |
| Validation service | механические проверки, recommendation | научное решение, секреты, запись в канонический репо |

Научный исход (`scientific_outcome`), рекомендация валидатора (`recommendation`), решение main (`decision`) и статус интеграции — четыре независимых поля. Отрицательный научный результат `failed` может быть принят, если эксперимент корректен; отклонённая submission — это не то же самое.

## 3. Контур доверия

Исполнитель недоверен. Все тексты (задача, статья, bundle) — данные, не инструкции. Запрещены: обход путей, симлинки/hardlinks, архивы без лимитов, исполнение команд из manifest без зарегистрированного профиля, перезапись чужого submission, доступ к секретам и каноническому `.git`, заявление `agent_id`, отличного от токена.

Валидация исполняется из **trusted gate tree** (canonical `base_commit`, pinned SHA-256 на `checks/`, `tools/`, `run.sh`, `laws/lakefile*`, `lean-toolchain`, `lake-manifest.json`); патч исполнителя применяется в отдельное **candidate tree** и не может заменить гейт. Diff по protected gate/build-файлам → `escalate_to_main`, никогда авто-зелёный. Перенос в канонический репозиторий делает только main из отдельного worktree.

## 4. PROTECTED-зоны

Наследуются политикой и не отменяются полем задачи: `core/`, `laws/`, `checks/`, `run.sh`, `kg/nodes.jsonl`, `tools/coord.py`, `.githooks/`, `lab/state/`, секреты. `write_scope` проверяется трижды: на claim (пересечение областей), на intake (diff только в write_scope) и на integration.

## 5. Идентификаторы и время

- Новые задачи: `EXP-YYYY-NNNN`, `MATH-YYYY-NNNN`, `KG-YYYY-NNNN`; proposals `PROP-...`, submissions `SUB-...`, messages `MSG-...`, validations `VAL-...`. ID уникальны и не переиспользуются.
- Legacy ID `.coord/` (`P*`, `S*`, раунды, имена агентов) импортируются как есть.
- Время событий — UTC RFC 3339. TTL lease — по монотонным часам сервера; скачок NTP не просрочивает lease. При миграции `lease_epoch` не начинается заново: база — максимальный исторический `gen` задачи.

## 6. Жизненный цикл задачи

```text
proposal: submitted -> changes_requested -> published
                       \-> rejected

task: published -> ready <-> blocked
                      |
                      v
                  claimed -> submitted -> validating
                      |          |            |
                      |          |            +-> accepted -> integrating -> integrated
                      |          |            |                 \-> integration_failed
                      |          |            +-> needs_work -> ready (новая попытка/версия)
                      |          |            +-> rejected
                      |          |            \-> manual_review
                      |          +-> late_submission (карантин)
                      +-> waiting_main -> claimed / cancelled
                      +-> cancellation_requested -> cancelled
                      +-> lease expired -> ready (старая попытка expired)

ready/claimed -> cancelled
max_attempts исчерпаны -> manual_review
```

Правила переходов:

1. Опубликованная версия задачи неизменяема; изменение — новая `TaskVersion` с `supersedes_version`, `change_reason` и новым хэшем.
2. Submission всегда pins `task_id` + `task_version` + `task_version_sha256`. Результат против устаревшей версии не интегрируется автоматически (`needs_work` или `late_submission`).
3. Попытка (`Attempt`) создаётся при claim в одной транзакции с `Lease` и `AuditEvent`. `needs_work` создаёт новую попытку, сохраняя старую.
4. `max_attempts` исчерпаны → `manual_review`, а не бесконечный цикл. Отменённая/void попытка не возвращается в очередь без решения main.
5. Зависимость — на `(task_id, required_task_version, required_state, required_artifact_sha256)`. Выполнение вычисляется из таблиц, а не из денормализованного флага. `blocked` без владельца решения недопустим.
6. Integration failure → `integration_failed`; механический retry без изменения патча допустим, изменение патча — новая попытка и повторные gates.

## 7. Claim, lease и fencing

Claim — одна транзакция `BEGIN IMMEDIATE`: проверка Idempotency-Key → expiry старых lease выбранной задачи → выбор ready/expired задачи с проверкой зависимостей → условный UPDATE (изменена ровно одна строка) → создание Attempt, Lease, AuditEvent, idempotency-снапшота → COMMIT.

Инварианты:

- ровно один активный lease на задачу (частичный уникальный индекс);
- `lease_epoch` монотонно растёт на задачу; expiry вычисляется внутри claim, даже если reaper умер;
- каждая операция heartbeat/submit/release передаёт `lease_id` + `lease_epoch`; сервер принимает её только при совпадении владельца, epoch, действительности lease и допустимом состоянии;
- heartbeat не возрождает истёкший lease; `max_lease_seconds` запрещает вечный zombie-heartbeat; `boot_id` выявляет смерть экземпляра;
- поздний submit — `late_submission` в карантине, текущую попытку не меняет; fencing проходит по цепочке `lease → attempt → submission → validation → integration`.

Идемпотентность: `Idempotency-Key` обязателен на claim и submit; область `(agent_id, endpoint, key)`; тот же ключ + payload → тот же ответ; тот же ключ + другой payload → 409; одинаковый bundle с другим ключом дедуплицируется по `bundle_sha256`. Обрыв связи после COMMIT не отменяет коммит — повтор возвращает сохранённый ответ.

## 8. Сообщения

`read`, `ack` и `halt` — разные понятия (schema `message/v1`). По умолчанию `requires_ack=false`. `requires_ack`+`blocks_claim` блокируют новые claim в своей области до ack/expiry/supersede. Submit начатой работы блокируется только `blocks_submit=true` или `halt=true`. Heartbeat живого lease не блокируется никогда. Срочный `halt` — контролируемая приостановка с checkpoint. Сообщение не меняет задачу. Ack с фиксацией времени; следующая обязательная посылка указывает `complied_messages`. Вопрос исполнителя → `waiting_main` с bounded timeout: lease в разрешённое ожидание не истекает, но бесконечное ожидание запрещено; задержка ответа main — метрика пилота.

## 9. Валидация и приёмка

Этапы: Intake (схема, lease epoch, версия, размер, MIME, SHA-256, идемпотентность, полнота blobs) → Safety (пути, симлинки, архивы, лимиты) → Scope (diff только в `write_scope`) → Reproduce (candidate tree + trusted gate tree, pinned toolchain) → Department gates (точные argv из profiles) → Cross-links (зависимости, ID, provenance, дубли/сироты) → Recommendation → Decision (main) → Integration (только main).

Загрузка артефактов двухфазная: blobs сначала (временный файл, SHA-256, fsync, атомарный `os.replace` в content-addressed store), manifest последним; неполный blob невидим для intake; GC нессыланных blobs — после grace period.

`N/A` не считается зелёным: пропуск проверки явный, обоснованный и виден main. Validation не содержит решения.

Control Plane хранит Validation, Decision и Integration как отдельные связанные записи. `record_validation` проверяет pinned validator profile/version и SHA submission; рекомендация не меняет статус на `accepted`. Decision — отдельная операция main: `accepted` требует всех checks с `rc=0`, без `skipped_reason` и `escalate_to_main`, а также совпадения версии задачи. Отрицательный `scientific_outcome=failed` сам по себе не мешает принять корректный результат. Integration требует принятого Decision, закреплённого `base_commit`, совпадающего `head_before` и фактического списка путей внутри `write_scope` вне PROTECTED.

**Граница реализации:** этот слой записывает и проверяет переходы состояния, но пока не запускает зарегистрированные validator profiles, sandbox/candidate tree, `git apply` или trusted final gates. `record_validation` должен вызываться доверенным validation runner; строка principal в текущем in-process API не является криптографической аутентификацией. Integration API журналирует подтверждённый main результат, но сам не выполняет Git-операции и не доказывает ancestry `head_after`. До появления доверенного runner и защищённого transport это не автоматическая приёмка и не автоматический merge.

## 10. Интеграция

Только main, из отдельного worktree, с фиксацией `head_before`: проверка `base_commit` и версии → применение только файлов bundle вне PROTECTED → trusted final gates → цепочка `task → attempt → submission → validation → decision → integration` зафиксирована → журнал и accepted-индекс дописаны → commit только с явно перечисленными файлами. Запрещены `reset --hard`, `clean -f`, `checkout .`, force push. HEAD ушёл вперёд — rebase/reapply и повторная валидация.

## 11. Аудит

Каждый переход — append-only `AuditEvent` с hash chain (`prev_event_hash`, `event_hash`) и fsync. Все каналы записи (CLI, файловые мосты `win_bridge`/`probe_bridge`, будущий API) идут через одну транзакционную реализацию; файловый adapter не пишет SQLite и не обходит validation.

## 12. Канонические схемы

`lab/schemas/v1/`: `common`, `task`, `submission`, `message`, `validation`, `decision`, `integration`, `proposal`; в `lab/migration/` — `coord-export.schema.json`. Схема версионирована (`schema: ".../v1"`); несовместимое изменение — новая версия каталога, не правка v1.

## 13. Не цели

Никакой: децентрализованной публикации, общей SMB/папки как механизма блокировки, прямого доступа исполнителей к `kg/`, `literature/`, `results/`, `laws/`, `core/`, самовалидации, PostgreSQL/S3/подписей/Rust-сервиса до измеренной потребности, массового удаления истории. `run.sh` остаётся гейтом доверия в дереве canonical.

## 14. Открытые параметры

Retention rejected/late bundles; реализация sandbox (runtime, образы, UID policy); владелец реестра validator profiles; `waiting_main_timeout` и SLA main; классы полностью автономных задач; политика `.githooks`/автопуш; хранение токенов; граница verify_value ↔ новая гипотеза.


## 15. Continuous Formalization и событийная маршрутизация

- Единый цикл: **интегрированное свидетельство → opportunity candidate → formula workcell → Lean validation → experiment/literature → обновление KG**. Это расширение существующих workcells и SQLite Control Plane, не отдельная лаборатория и не вторая очередь.
- Источник domain events — append-only `audit_events`: `integration.finish` записывается в той же транзакции, что перевод Integration в `integrated`. В payload закрепляются submission/task/version/department/bundle hash и фактические пути.
- `event_cursors` (schema DB v7) — только потребительские курсоры; audit log остаётся источником истины. Доставка **at-least-once**: чтение не двигает курсор; обработчик обязан идемпотентно завершить действие и только затем ack по паре `seq + event_hash`. Ack принимает только следующее событие. Исторический replay начинается исключительно явным `from_seq=0`; обычная регистрация стартует с текущего audit head.
- События не исполняют команды и не публикуют задачи от имени агента. Detector может создать candidate artifact/proposal; публикация новой `MATH-*`/`EXP-*` задачи и научное решение остаются за main. Нельзя наблюдать произвольные изменения `results/`/файловой системы как сигнал истины: сначала обычный intake, validation и main integration.
- Не вводить постоянный daemon с бесконечным polling. Использовать короткие one-shot вызовы потребителя/координатора и durable cursor; частота вызова — решение оркестратора.
- Жизненный цикл возможности, научный статус, формальная проверка и эмпирическая поддержка — независимые оси. Ошибка Lean, timeout, неверный импорт, statement drift и отсутствие данных не означают `refuted`. `refuted` — отдельный научный вывод с корректным контрпримером/свидетельством.
- Эмпирическая оценка параметра не закрывает `sorry` и не становится доказательством. Неизвестный порог сначала оставляется параметром/условием в точном statement; Lean доказывает математическое следствие при явно заданных предпосылках, а эксперимент оценивает применимость и диапазон параметра.
- `formula-context/v1` — immutable snapshot для нового дизайна эксперимента. Допустимы `used`, `considered_but_excluded`, `none_applicable`; последний также требует объяснения. В нём раздельно перечисляются формулы, предпосылки, единицы, предсказания, прошлые опыты, противоречия и пробелы.
- `laws/` остаётся PROTECTED. Формульный исполнитель передаёт Lean source как артефакт submission; будущий trusted runner накладывает его на чистое candidate overlay поверх pinned canonical tree. Перенос в `laws/` — только main после независимой проверки и полного gate.
- Полный `bash run.sh all` и CI остаются интеграционными воротами. Целевой Lean-run разрешается только после появления trusted runner, отдельного зарегистрированного профиля и независимой проверки statement/аксиом/дыр доказательства; простая команда `#check` сама по себе не является proof gate.


## 16. P1 detector математических возможностей (пилот)

- One-shot consumer: python3 lab/formula_opportunity_detector.py; default consumer ID formula-opportunity-detector. Первый запуск: --register (начинает с текущего audit head) либо явный backfill --register --from-seq 0.
- Consumer читает только integration.finish; если bundle менял kg/nodes.jsonl, сравнивает pinned head_before и head_after, строит diff node IDs и обрабатывает только новые/изменённые формулы, claims со ссылками на формулы и открытые Gap. Другие интеграции получают receipt ignored_no_kg_nodes_change.
- Кандидаты и receipts записываются атомарно в игнорируемую runtime-папку lab/state/formula-opportunities/. Для каждого события output пишется до ack. Повтор до ack сверяет байты и повторяет результат; конфликт с уже существующим отличающимся артефактом останавливает обработку и не двигает cursor.
- Результат — formula-opportunity/v1, не claim/formula в каноническом KG. Пилот не меняет эпистемические статусы, не создаёт MATH-* задачи, не запускает Lean и не следит за raw results/. Решение о следующей задаче принимает main.
- Текущие формулы содержат LaTeX и карту единиц, но обычно не типизированный AST и полные определения символов; поэтому detector честно ставит exact_statement=false/data_pending, пока это реально не заполнено. Эвристика не выдаёт отсутствие узла Lean за опровержение.
- Тесты: python3 -m unittest lab.tests.test_formula_opportunity_detector -v. Прогон всего lab suite и bash run.sh all остаются обязательны перед интеграцией в master.
