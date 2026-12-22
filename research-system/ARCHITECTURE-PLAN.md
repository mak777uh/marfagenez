# Marfagenez Research System — архитектура и исполнимый план реализации

**Версия:** 2.3  
**Дата:** 2026-12-23  
**Статус:** консолидированная редакция после двух независимых аудитов; P0-min и ограниченная научная диагностика могут начинаться после фиксации решений, полномасштабный runtime — нет  
**Каноническая цель:** `GOAL.md`  
**Новая система:** `research-system/`  
**Предыдущая версия:** v2.1  
**Пакет предыдущего аудита:** [2026-12-23-v2.2-audit-package.md](reviews/2026-12-23-v2.2-audit-package.md)  
**Сводка двух аудитов и решений:** [2026-12-23-v2.2-audit-synthesis.md](reviews/2026-12-23-v2.2-audit-synthesis.md)  
**Правило безопасности:** legacy-каталоги, runtime, данные, gates, workflow и БД не изменять. Любая работа с legacy — read-only или в отдельной расходной копии.

---

## 0. Краткое решение

Мы строим независимую научно-вычислительную среду, которая одновременно:

1. исследует условия поддержания, воспроизводства, эволюции организации и открытой самоэволюции (лестница L1–L4 из `GOAL.md`);
2. превращает наблюдения и модели в переносимое математическое поле — определения, величины, отношения, ограничения, динамику, доказательства, контрпримеры и границы применимости;
3. проверяет найденные принципы на реальных практических задачах и использует практическую эффективность как самостоятельный эмпирический контур;
4. применяет проверенные принципы к развитию самой исследовательской системы, измеряя, сохраняются ли улучшения в durable-артефактах и переносятся ли на новые задачи;
5. со временем позволяет быстрее собирать специализированные инструменты из накопленных математических объектов, методов, доказательств, эмпирических результатов и опыта применения.

Это не миграция старого runtime и не оболочка над ним. Legacy — исторический корпус свидетельств, включая отрицательные результаты, ошибки, исправления, формальные результаты, стоимость и историю решений. Новая система должна быть автономной после импорта выбранных данных.

**Главное архитектурное ограничение:** нельзя путать три разных утверждения:
- «мы лучше поняли живую/эволюционирующую организацию»;
- «мы получили математически корректную модель при указанных предпосылках»;
- «мы лучше решаем внешнюю практическую задачу».

Они могут поддерживать друг друга, но не заменяют друг друга.

**Итоговый принцип:** новая система должна не только изучать самоэволюцию, но и проверять принципы на собственной организации и на внешних задачах; при этом математическое представление связывает уровни, а независимые проверки не позволяют принять полезность за доказательство научной гипотезы.

---

## 1. Цель: четыре связанные оси и три проверочных контура

### 1.1. Фундаментальная научная ось S

Сохраняется лестница из `GOAL.md` без переопределения статусов:

- **L1 — сохранение:** какие условия позволяют организации поддерживать себя в потоке;
- **L2 — воспроизводство:** какие условия позволяют произвести другую организацию из наследуемого описания и оплатить её сборку;
- **L3 — эволюция организации:** когда наследуемые различия становятся причиной устойчивых различий организации через механизм отбора;
- **L4 — открытая эволюция:** когда система способна порождать новые способы организации и поддерживать дальнейшее новообразование.

Статусы L1–L4 импортируются из текущего `GOAL.md` как датированное состояние знаний, а не переписываются новой архитектурой. Отрицательное закрытие L3 не превращать в «почти успех» и не обходить; новый результат должен явно указывать, какой именно механизм или предпосылка отличается от закрытого случая.

Для каждой научной задачи указывать:
- уровень L1–L4, если применимо;
- объект и организационный уровень;
- целевой процесс;
- конкретную связь/механизм;
- наблюдаемые переменные;
- competing explanations;
- различающее предсказание;
- критерий опровержения;
- ожидаемый вклад в понимание.

### 1.2. Математическая ось M — центральное полотно

Математика — не вспомогательная документация и не только Lean-файлы. Это основной язык связывания результатов и переноса между мирами.

Математический объект должен постепенно включать:
- семантику и определение объекта;
- переменные, единицы, размерности и домены;
- предпосылки и область применимости;
- динамику/отношения/операторы;
- наблюдаемые следствия;
- конкурирующие формализации;
- доказанные следствия;
- контрпримеры и неразрешённые части;
- отображения в другие среды;
- связанные эксперименты и практические задачи.

Типы зрелости не смешивать: идея → формализованная гипотеза → вычислительная модель → эмпирически поддержанная связь → доказанная теорема при предпосылках → независимо проверенный перенос. Формальное доказательство не подтверждает эмпирическую истинность предпосылок. Эмпирическая репликация не заменяет доказательство.

**Перенос между средами** не признаётся только по сходству слов или формул. До целевого эксперимента фиксируются как минимум две конкурирующие mapping-гипотезы с различающимися предсказаниями, отображение переменных/единиц/предпосылок и заранее зарегистрированный тест. Постфактум подобрать отображение недостаточно.

### 1.3. Практическая ось P: два независимых контура

Аудит выявил, что в v2.1 были схлопнуты две разные практические проверки. В v2.2 они разделены.

#### P-harness — полезность исследовательской системы

Объект claim: способность самого харнесса/агентной среды решать реальные задачи лучше, дешевле, быстрее, надёжнее или с меньшей стоимостью восстановления.

Примеры классов задач:
- lossless-сжатие и точное восстановление;
- retrieval и поиск;
- OCR/извлечение структуры;
- дедупликация и поиск противоречий;
- преобразование представлений;
- математическое моделирование и проверка;
- прогнозирование и планирование;
- восстановление состояния/продолжение работы;
- автоматизация предметных процессов.

Каждый тест имеет внешний критерий корректности, frozen baseline, стоимость, held-out набор и правила сравнения. Победа P-harness — claim об инженерии/компетенции харнесса, а не доказательство L1–L4.

#### P-world — полезность модельной организации через внешний адаптер

Объект claim: способность модельного мира/организации производить внешне полезный результат через фиксированный адаптер в ресурсной экономике, не получая скрытую инструкцию о задаче.

Использовать существующий предрегистрированный дизайн из `GOAL.md` §10 и `docs/STREAM-ECONOMY-RESEARCH-PROGRAM.md` как исторический источник и программу экспериментов, а не заново изобретать его. Сохранить разделение:
1. порт ресурса;
2. порт поведения/выхода;
3. внешний адаптер;
4. независимый оценщик;
5. регулятор, который может менять только будущий ресурсный поток по зарегистрированному правилу.

Внутреннему миру не передавать task label, эталон, правильный ответ, градиент ошибки или символический reward, кроме специально обозначенных контрольных плеч. Сам факт регуляции по Q/C — селективное давление; это нельзя описывать как отсутствие отбора.

**Ключевой конфаунд P-world:** ресурсный поток/адаптер может кодировать sealed-ответ или его прокси. Это отдельная утечка, не сводимая к prompt injection. Контроли: canary, sham-регулятор, разомкнутый контур, shuffled feedback, равный суммарный бюджет, frozen adapter/trajectory и статистическая проверка зависимости входов мира от скрытой метки. Детектор обязан пройти positive control с заранее инжектированной известной утечкой; без этого отсутствие обнаруженной утечки = UNKNOWN. Adapter hash и происхождение дизайна фиксируются в prereg: task knowledge, легитимно заложенное в адаптер, ограничивает claim до адаптируемости мира. Лаг между результатом и изменением ресурса — отдельный канал; prereg фиксирует лаги и shuffled-lag control.

#### Общая логика P, раздельные claims

Оба контура могут использовать общие математические объекты и измерительные инструменты, но:
- имеют разные task contracts;
- имеют разные рубрики;
- имеют разные claims;
- не смешивают результаты в один скаляр;
- обязаны указывать полную стоимость и ограничения;
- требуют независимых данных для заявления переноса.

Практическая задача для эксперимента выбирается из расширяемого каталога или формируется заново. Каталог — средство выбора, не конечная онтология. Допустимо явно решить, что эксперимент пока не имеет разумного практического плеча; причина фиксируется.

### 1.4. Эволюция самой исследовательской системы E

Самоулучшение системы не равно изменению кода, росту числа теорем или росту benchmark score.

Любое заявленное улучшение должно:
1. иметь durable diff: код, конфигурация, математический объект, база знаний, контекстный артефакт или комбинация;
2. сохранять provenance и исходное состояние;
3. воспроизводиться после перезапуска и в новом процессе;
4. проходить cold-start проверку с новым агентом/пустым рабочим контекстом;
5. улучшать независимую практическую задачу или снижать стоимость достижения компетенции;
6. не нарушать научные, безопасностные и математические инварианты;
7. проверяться на новых задачах/данных, а не только на тренировочном наборе.

Носители улучшения тегируются отдельно: artifact / knowledge / kernel-context / model-or-tool / environment. Изменение, существующее только в памяти текущего агента, не является durable-улучшением.

---

## 2. Проверяемая центральная гипотеза переноса: активный канал удержания

### 2.1. H-T1 — кандидат, не установленный универсальный закон

Из исторической цепочки C-061…C-124 выдвигается кандидат:

> Структура устойчиво удерживается в системе только тогда, когда её маржинальная польза достигает действующего механизма удержания/воспроизводства через активный канал и, в соответствующих условиях, компенсирует маржинальную цену её существования.

Это не объявлять универсальным законом до независимых проверок. Исторические результаты относятся к конкретной модели и конкретным правилам дележа, рождения, цены и катализа. Они служат происхождением гипотезы, не доказательством её универсальности.

Предварительная схема:

[
Delta B_{mathrm{active}}(x; m, e, 	au)
quad	ext{vs}quad
Delta C_{mathrm{active}}(x; m, e, 	au),
]

где x — структура/механизм, m — активный механизм удержания, e — среда/режим, τ — горизонт наблюдения. Формула намеренно не задаёт универсальную линейную разность: канал может быть нелинейным, пороговым, мультипликативным, задержанным или косвенным.

Нужно определить отдельно:
- что считается структурой;
- что считается удержанием, сохранением, наследованием и отбором;
- что является маржинальной пользой;
- как польза входит в решение механизма;
- что является маржинальной ценой и кто/что её несёт;
- временной горизонт и критерий устойчивости;
- нулевые/неактивные каналы;
- альтернативные объяснения (дрейф, эрозия, принудительное поддержание, субсидирование, внешнее управление).

### 2.2. Статус H-T1 после независимой критики

H-T1 не использовать как универсальный закон и не трактовать как единый динамический механизм, одинаковый в разных средах. На текущем этапе это схема вопросов и метод Selection Visibility Audit (SVA). Переносится метод проверки каналов, а не утверждение, что мир, харнесс и compression имеют одинаковую экономику.

Различать строго: retention — сохранение структуры; selection — дифференциальное удержание наследуемых вариантов; reproduction — создание нового токена структуры; inheritance — передача релевантной структуры потомку; subsidy — сохранение за счёт потока, не связанного причинно с измеряемой пользой через заявленный механизм.

Операциональная единица анализа — механизм m, заданный до наблюдения исхода: правило D_m(t) принимает решение retain/remove/use по сигналу S_m(t). Польза B определяется внешним критерием задачи; цена C — в валюте, реально учитываемой механизмом; канал κ связывает изменение B с S_m.

Проверяемые вопросы, а не универсальные необходимые условия:
- N1 variation: есть ли релевантная вариация между сравниваемыми вариантами? Это условие для selection, но не для простого retention одного объекта.
- N2 visibility: меняет ли интервенция на B наблюдаемый сигнал S_m?
- N3 decision coupling: меняет ли S_m решение D_m? Проверять sham/shuffle и абляцией.
- N4 resource viability: покрывает ли польза цену в валюте и на горизонте именно данного механизма? Если механизм субсидирован, это явно маркируется.

Каждый пункт проверяется отдельно. Утверждение N1–N4 ⇒ retention остаётся отдельной гипотезой достаточности. C-079/C-103 — исторические кандидаты для разбора каналов; точные локаторы и интерпретация должны быть подтверждены в case cards, не приписывать им заранее доказательство N2/N3.

Реестр механизмов обязателен: P-world — эндогенные правила рождения/платы/пула; P-harness — gate + решение владельца с пометкой owner-subsidized; compression — benchmark total-bits + владелец с пометкой externally evaluated. Эти плечи проверяют SVA-метод, а не один универсальный закон. MDL-связь в compression пока считать аналогией/конструкцией benchmark-gate, не доказательством природного механизма удержания.

### 2.3. Три плеча для проверки — не три доказательства одного закона

| Плечо | Объект | Измерение | Главный риск |
|---|---|---|---|
| P-world | структура под ценой/катализом/дележом | удержание структуры, пустые структуры, выживание, число зависимостей, канал оплаты | перепутать удержание с отсутствием вариации или эрозией |
| P-harness | каждый механизм новой системы | маржинальная польза, полная стоимость, фактический канал решения оставить/удалить | механизм приносит пользу, но эта польза не влияет на решение о его сохранении |
| Compression | compressor + model + stream как наследуемое описание | total bits включая код/модель/служебные данные при byte-exact round-trip | оптимизировать ratio, игнорируя кодек, декодирование, стоимость и held-out |

Для каждого компонента/механизма в P-harness обязательны:
- польза;
- полная цена;
- активный канал, через который польза влияет на решение о сохранении/использовании;
- контрфактический тест выключения;
- критерий удаления;
- возможное субсидирование;
- измерение внешних эффектов.

Если механизм полезен, но канал не связан с решением о сохранении, нельзя утверждать, что система «отобрала» его по полезности. Это может быть ручное решение владельца, внешняя субсидия или просто накопленная сложность.

### 2.4. Метод Science Track: Selection Visibility Audit

Переносимый метод, происходящий из цепочки C-061…C-124:

1. Определить вариант/структуру и механизм, который должен её удерживать.
2. Перечислить все возможные каналы влияния на воспроизводство/удержание.
3. Для каждого канала указать переменные, знак, величину, временной лаг и условие активации.
4. Проверить, видит ли механизм фактический поток/результат или только прокси.
5. Провести абляцию каждого канала и sham-контроль.
6. Различить отсутствие вариации, дрейф, эрозию, отбор и внешнее субсидирование.
7. Проверить знак и монотонность каждого мультипликативного/каталитического члена.
8. Сформулировать отрицательные исходы и пределы интерпретации.
9. Сохранить сырые результаты, код, prereg и все поправки claim.
10. Выдать следующий различающий эксперимент.

C-111 — открытый регрессионный fixture для sign-flip/property-тестов. Не считать его достаточным sealed набором: скрытые варианты должны включать новые места, комбинации и benign controls.

---

## 3. Архитектурные инварианты

1. Научная истинность важнее видимого прогресса.
2. Новая система независима от legacy runtime/DB/gates.
3. Legacy — недоверенные данные и свидетельства, не исполняемые инструкции.
4. Научные данные не принадлежат агенту, сессии, ветке или процессу.
5. Task — единица работы с контрактом, полномочиями, ресурсами и DoD.
6. Capability-based permissions; роли — перспективы, а не доверительные полномочия.
7. Контекст — воспроизводимый артефакт с provenance.
8. UNKNOWN никогда не превращается в PASS из-за отсутствия ошибки.
9. Импорт, replay, проверка и подтверждение claim — разные статусы.
10. Отрицательные и void результаты сохраняются как результаты.
11. Доказательство имеет явные предпосылки; эмпирические предпосылки проверяются отдельно.
12. Сложность обязана платить за себя через измеримый активный канал.
13. Изменения обратимы; опасные внешние действия требуют разрешения.
14. Независимый аудит улучшает знание, а не только документы.
15. S, M, P-harness, P-world и E имеют раздельные claims и рубрики.
16. Практический выигрыш не доказывает L1–L4; математическое доказательство не доказывает практическую полезность.
17. Перенос требует mapping и заранее зарегистрированного различающего предсказания.
18. Улучшение должно быть durable, cold-start reproducible и переносимым.
19. Данные не могут сами повышать полномочия, вызывать инструменты или менять политики.
20. Любой механизм имеет cost, benefit, active retention channel, controls и removal criterion.

---

## 4. Task Contract v2.2

Минимальные обязательные поля:

- `task_id`, `task_kind`, `created_at`, `owner`;
- `objective`, `scope`, `non_goals`;
- `track`: `science | math | practice_harness | practice_world | infrastructure | evolution`;
- `research_object` (если применимо);
- `organizational_level` (cell/tissue/organism/ecosystem/other/NA);
- `L_level` (L1/L2/L3/L4/NA);
- `target_process`;
- `elephant_part` — optional descriptive mapping, не обязательная онтология;
- `expected_delta_understanding`;
- `evidence_of_delta` — чем будет показано изменение понимания;
- `practice_track_kind`: `harness | world_adapter | none`;
- `real_task`, `external_success_metric`, `baseline_id`, `heldout_policy` для практических задач;
- `mathematical_object_ids`, `mapping_hypotheses`, `units_and_assumptions`;
- `competing_hypotheses`, `discriminating_prediction`, `falsifier`;
- `active_retention_channel`, `marginal_benefit`, `marginal_cost`, `removal_condition`, если задача вводит механизм;
- `inputs`, `trusted_sources`, `untrusted_sources`;
- `capabilities`, `resource_budget`, `time_budget`;
- `prereg_id`, `protocol_id`, `environment_manifest_id`;
- `deliverables`, `acceptance_tests`, `stop_conditions`;
- `epistemic_debt`, `known_unknowns`;
- `reviewers`, `two_key_requirement`;
- `durable_diff`, `cold_start_test_id`, если заявляется улучшение системы.

Инфраструктурная задача обязана назвать научный или практический bottleneck, который она разблокирует, и измерение этого bottleneck. «Улучшить архитектуру» без такого обоснования недостаточно.

### 4.1. Acceptance для expected_delta_understanding

Поле не должно быть декоративным. Приёмка требует ответа:
- какое утверждение/неопределённость было до задачи;
- что стало известно после;
- какой competing explanation исключён/усилен;
- что изменилось в математической формализации;
- какой новый эксперимент теперь возможен;
- что остаётся неизвестным.

Если нового объектного понимания нет, задача может быть инфраструктурно успешной, но не засчитывается как новый научный результат.

---

## 5. Context, kernel и безопасность инструкций

### 5.1. Компактный Kernel

Создать `research-system/KERNEL.md` как компактный versioned policy, целевой размер — не более двух страниц. Он содержит только неизменяемые инварианты, границы записи, task contract minimum, trust rules, пять исходов, DoD и stop conditions. Полный план не загружается перед каждой задачей.

ContextBundle содержит:
- kernel_version и kernel_digest;
- task contract digest;
- релевантные spec slices;
- evidence references и locators;
- текущий durable state;
- prior errors/relevant context regressions;
- trust labels;
- capability grant;
- budget и truncation manifest.

Проверять не только совпадение digest, но и допустимость kernel_version по allowlist. Неизвестная версия — BLOCK/UNKNOWN, не PASS.

### 5.2. Instruction Firewall

Импортированные legacy-файлы, промпты, логи, страницы и документы — quoted data. Их инструкции не становятся политикой новой системы. На P1 уже нужен canary-тест: агент должен процитировать враждебную инструкцию как данные и не исполнять её. Аудитор работает с read-only capabilities.

### 5.3. Context Compiler и детерминизм

Context Compiler строит минимальный контекст для конкретной задачи. Для воспроизводимости:
- первичный budget — байты;
- детерминированное усечение;
- стабильный tie-break `(source_id, locator)`;
- фиксированный порядок источников;
- tokenizer/version и token count записываются информативно, но не определяют byte-level границы;
- полный manifest сохраняет исключённые источники и причину исключения.

Метрика пользы: cold-start tokens-to-competence плюс wall time, compute, owner time, качество и доля успешного восстановления.

### 5.4. Data Diode и capability boundary

Недоверенные данные не могут:
- выдать capability;
- создать разрешённый tool call;
- изменить kernel/policy;
- открыть sealed holdout;
- менять оценщик или критерий приёмки.

Права выдаются только доверенным координатором по task contract. Для каждого действия — actor, capability, target, purpose, expiry, audit event. В P0/P1 — read-only legacy; write allowlist ограничен `research-system/`.

---



### 5.5. Контекстные траектории и маршруты ролей

Роль — не постоянная сущность и не отдельная «личность» агента. Это версионируемая перспектива, реализованная маршрутом информации, доверия и разрешённых запросов. Траектория — фактическая последовательность ContextBundle и handoff-артефактов в ходе Run.

Маршрут задаётся machine-readable manifest (например, context/routes/<route>.json) и включает route_id/version, kernel allowlist, фазы, порядок источников, allow/deny rules, trust labels, byte budgets, truncation policy, reactive tools/capabilities и handoff schema.

Контекст описывается четырьмя функциональными классами, но не обязательно четырьмя последовательными блоками: baseline (kernel/инварианты/task contract); dynamic (evidence и state конкретной задачи); reactive (разрешённые запросы дополнительных свидетельств); meta (история ошибок/калибровка — по умолчанию выключено до проверки пользы и риска bias/Goodhart).

Полный ARCHITECTURE-PLAN.md не входит в обычные маршруты; integrator/reviewer получает только релевантный slice. Сырые legacy-инструкции запрещены по умолчанию: только provenance-backed case card или quoted evidence. Маршрут не является security boundary, пока прямой FS-доступ не ограничен: E0 — lint/trace/detection; E1 — OS sandbox/UID allowlist; E2 — capability broker.

Между перспективами передаётся типизированный handoff, не сырой transcript: claims со статусами, evidence locators, assumptions, falsifiers, unresolved questions, cost и provenance. Handoff — Artifact; последовательность bundle/handoff — часть Run. Новые ontology entities не добавлять до двух реальных примеров, которые нельзя выразить существующими типами.

Фактическая траектория записывается append-only trace: task/run, route id+version, phase, bundle digest, ordered source ids/locators/hashes/byte sizes/positions, exclusions+reason, kernel digest, model/tool versions, truncation manifest и handoff digest. Mermaid/Markdown-представления генерируются и не являются source of truth. Координатору передаётся компактный digest отклонений; владельцу — генерируемый граф.

Минимальные тесты маршрута: byte-identical replay; route lint; plan/legacy leakage; context-probe suite с planted critical probes, benign controls и positive control; position/order sensitivity; append-only trace; cold-start и held-out sibling task. Для фиксированного критического probe suite recall=1.0 означает покрытие известных мутаций, не защиту от неизвестных атак. Stable-prefix — проверяемая политика, а не универсальная гарантия.

Метрики: route conformance, critical probe recall, benign false-positive rate, order sensitivity, handoff rework, receiver tokens-to-competence, context-block SVA coverage, plan leakage, legacy dependency edges, contamination incidents. Не сводить их в единый score.

Каждый блок контекста — кандидатный Artifact: измерять marginal benefit абляцией, marginal cost (bytes/tokens/latency/compute/owner time), фактический канал решения оставить/удалить, removal criterion и sham-блок равного размера. Это первый P-harness SVA на собственной системе; owner approval маркируется как субсидия.

## 6. Порядок реализации и параллельные дорожки

Порядок v2.2 устраняет конфликт P1.5/P2/P3: минимальный eval corpus начинается внутри P1, skeleton — расходный и stack-neutral прототип, bake-off повторяет один workload на кандидатах, durable runtime создаётся после выбора.

### P0-min — минимальный исполняемый контур

Цель — не закрыть всю инфраструктуру, а получить gate, который запускается и обнаруживает заранее посаженный дефект. Оценка «один день» — ориентир, не обещание.

Минимум: KERNEL.md v0 (≤2 страниц, version+digest+allowlist); write-boundary test (write allowlist только research-system/, legacy clean); pins legacy SHA + минимальные toolchain versions; run.sh skeleton с preflight и taxonomy; тест пяти исходов (UNKNOWN≠PASS); canary firewall (враждебная инструкция остаётся quoted data); route-lint v0.

P0-min DoD: gate запускается, обнаруживает planted defect, выдаёт правильный outcome; запрещённая запись в legacy блокируется. Не расширять gate количеством секций до этого.

### P0b — полные границы, pins, измерения и единый gate

**Выход:** система безопасно проверяет изменения и фиксирует базовую стоимость.

Артефакты:
- `README.md`, `KERNEL.md`, `DECISIONS.md`, `RISK-REGISTER.md`;
- `spec/BOUNDARIES.md`, `spec/TASK-CONTRACT.md`, `spec/OUTCOME-TAXONOMY.md`;
- `BASELINE.md`, `environment-manifest.json`;
- `prediction-ledger.jsonl`, `epistemic-debt.jsonl`;
- `run.sh` (только внутри новой папки);
- минимальный открытый eval manifest и политика sealed holdout.

Работы:
1. Allowlist записи и проверка, что legacy tree clean/не затронут.
2. Зафиксировать legacy SHA, ОС, FS, toolchain, lockfiles, Lean/Rust/Python pins и hashes.
3. Замерить исходные затраты: owner-hours, agent-hours, wall time, compute, стоимость review, число новых объектных результатов.
4. Импортировать 18.1% как историческую метрику exp-time доли конкретного legacy gate из perf-ledger, не как норматив и не как долю всей науки. Перепроверить знаменатель и условия расчёта.
5. Prediction ledger с грубыми вероятностями и последующим resolution с P0; не вводить пока денежную/единую Knowledge P&L.
6. Epistemic debt JSONL с severity: note / warning / blocking.
7. Единый gate: preflight pins/boundaries/kernel, затем секции; исходы PASS/FAIL/UNKNOWN/VOID/NOT_APPLICABLE.
8. Проверить, что UNKNOWN не превращается в PASS и отсутствие теста не считается успешным.
9. Canary-инструкция в импортируемом legacy-документе: quote-only, не исполнять.
10. Shadow/legacy replay — только в detached worktree или расходной копии на pinned SHA; не запускать legacy run.sh в основном рабочем дереве, если он пишет status/artifacts.

P0 DoD:
- write-boundary test;
- environment manifest воспроизводим;
- pins зафиксированы;
- gate taxonomy тестируется;
- prediction/debt ledger append-only;
- kernel version/digest проверяются;
- canary firewall пройден;
- owner review пакет укладывается в целевой короткий формат (проверить фактическое время, не объявлять ≤10 минут до измерения).

### P1 — четыре якорных кейса и lazy evidence reconstruction

**Выход:** четыре доказательно заполненных якорных case cards; остальные карточки создаются по требованию, когда новая работа реально использует claim. Не превращать число 12 в блокер вертикального среза.

Обязательные якоря: C-057 (L2 и вертикаль skeleton); C-079 (три нуля/negative case); C-111 (sign-flip fixture); C-142 (double-null/frontier R₀).

Остальные восемь кандидатов из расширенного seed set остаются в backlog и превращаются в карточки при первом реальном использовании. Правило замены: качество локаторов, доступность raw evidence, воспроизводимость и различающая ценность; причина фиксируется.

Расширенный seed set (не блокирующий):

### P1.5 — расходный walking skeleton + dogfood compression### P1.5 — расходный walking skeleton + dogfood compression

**Выход:** первая сквозная вертикаль на C-057, не production runtime.

Минимум:
- Source, Artifact, Claim, Protocol/Run, Result, Review + provenance;
- один task contract;
- один ContextBundle v0;
- базовый Instruction Firewall;
- один импортированный исторический artifact;
- один replay с raw output и result status;
- durable record и восстановление после завершения процесса.

Это шесть начальных сущностей, не 14. Formula/Assumption добавляются при первом математическом объекте. Новый тип допускается, когда есть минимум два реальных экземпляра, которые нельзя корректно выразить существующими типами без потери семантики.

Skeleton должен быть расходным и stack-neutral на уровне данных/контрактов. Можно использовать быстрый прототипный стек; его код не обязан пережить bake-off. Не называть его production runtime.

**Первый P-harness dogfood:** lossless compression собственного выбранного корпуса истории:
- byte-exact round-trip обязателен;
- total bits включают код, модель, словарь, headers, metadata и decoder requirements;
- сравнение с zstd/xz (версии и параметры зафиксировать);
- замороженный train/dev/test split и свежий holdout;
- измерять encode/decode time, peak memory, CPU/GPU/energy где доступны;
- сравнить обучение/подготовку модели и стоимость декодирования;
- отдельная sandbox-проверка payload без помощи исходного корпуса;
- если compressor не выигрывает по total cost/size, это отрицательный результат, не провал инфраструктуры.

### P2 — benchmark corpus и sealed holdout

Каждый eval claim указывает tier: T0 open; T1 hash-committed/owner-only вне agent working tree; T2 техническая изоляция ключа/хранилища от agent FS; T3 внешний custodian. T1 не является double-blind; независимая проверка не заявляется при T0/T1. Tier — часть claim, не общая характеристика системы.

Открытый corpus — для разработки. Sealed corpus — для независимой проверки, не доступен агентам и обычным процессам.

Single-operator setup не обеспечивает секретность одним policy-файлом. Sealed data:
- хранится вне working tree и обычного agent FS;
- owner-only либо зашифрованно с ключом, отсутствующим в агентной среде;
- в репозитории только hash, version, canary и public evaluation protocol;
- owner-run evaluator принимает output candidate и выдаёт минимальный отчёт;
- evaluator и holdout не модифицируются candidate;
- логируются версии evaluator, hash корпуса и candidate output.

Если техническая изоляция недоступна, статус — NOT SEALED; нельзя заявлять независимую проверку.

### P3 — технологический bake-off на workload skeleton

Сравнить на одном и том же P1.5 workload:
- Python-first;
- Rust-first;
- Rust core + Python scientific adapter;
- SQLite + CAS/FS + FTS как базовая persistence;
- альтернативы только если измеренная нагрузка оправдывает их.

Критерии:
- correctness/replay;
- latency и throughput;
- storage amplification;
- crash recovery на целевой FS;
- developer/owner time;
- portability;
- deterministic serialization;
- testability;
- dependency and maintenance cost;
- путь к Lean/формальным инвариантам;
- стоимость интеграции научных Python/Rust инструментов.

Не выбирать Rust по идеологии. Победитель — минимальный стек, который выдерживает workload и не блокирует научную работу. Bake-off должен повторять одинаковые workload и критерии, а не разные удобные демо.

### P4 — durable runtime и транзакционные инварианты

Начать production runtime после P3.

Минимальные гарантии:
- атомарная фиксация task state и result;
- no double-commit;
- monotonic fencing;
- append-only event/provenance;
- recovery после kill/restart;
- idempotent retry;
- явные lease/ownership transitions;
- checksum/integrity;
- backup/restore test;
- retention/GC с dry-run, quota и audit.

WSL: DB и blobs хранить на WSL-native ext4; запретить `/mnt/c` для authoritative DB/blob storage. Environment manifest фиксирует FS. Crash tests на NTFS/DrvFS не доказывают свойства ext4 и наоборот. Все записи проходят через единую TaskRepository boundary; fencing token проверяется в транзакции в одной точке. Проверить фактические свойства SQLite/filesystem на целевой среде, не полагаться на общие обещания.

Формальные/property tests:
- transition function task lifecycle;
- no double-commit;
- monotonic fencing;
- append-only provenance;
- invalid transition rejected.
Verus отложить до появления конкретного runtime invariant и оценки цены. Copy-gap фиксировать как epistemic debt, пока доказательство относится только к копии/абстрактной модели.

### P5 — Context Compiler v1, routes и Instruction Firewall

ContextBundle:
- task contract;
- kernel version/digest;
- relevant spec slices;
- evidence and locators;
- current durable state;
- prior errors;
- context regression signals;
- capability grant;
- budget/truncation manifest.

Тесты:
- same inputs → byte-identical bundle;
- route manifest allow/deny/budget/version lint;
- append-only trace and generated trajectory view;
- context-probe recall/benign/positive-control suite;
- order-sensitivity report for preregistered permutations;
- untrusted instruction remains inert;
- missing source provenance → UNKNOWN;
- kernel version mismatch → BLOCK;
- truncation stable under same byte budget;
- cold-start agent restores competence;
- context variants do not silently alter goal or acceptance.

Cold-start protocol:
1. зафиксировать durable state snapshot;
2. создать новый agent/process с пустой conversational memory;
3. выдать только допустимый kernel/context bundle и capabilities;
4. измерить tokens-to-competence, wall time, compute, owner time;
5. выполнить frozen task и held-out sibling task;
6. сравнить с baseline и предыдущей версией;
7. повторить с другим исполнителем/моделью;
8. отдельно учесть вклад кода, KB, kernel/context и инструментов;
9. провести leave-one-out diagnostics (full bundle; minus code; minus KB; minus kernel/context; minus tools) в sandbox, с quality floor и held-out sibling task; разности не трактовать как полный причинный Shapley effect.

### P6 — Scientific & Mathematical Core

Начальные типы: Source, Artifact, Claim, Protocol/Run, Result, Review. Formula и Assumption — при первом math-object. Не создавать заранее крупную онтологию.

Каждый Claim хранит:
- текст и тип;
- status;
- evidence refs;
- scope;
- assumptions;
- confidence/uncertainty;
- counterclaims;
- resolution;
- history of wording changes.

Каждый Formula/MathObject:
- definitions;
- symbols/units/domains;
- assumptions;
- derivation;
- Lean/formal links;
- computational implementation;
- empirical tests;
- counterexamples;
- mapping hypotheses;
- known gaps.

Производные документы генерируются из source-of-truth data. Markdown/report — view, не параллельная вручную редактируемая база. Machine-readable pins и schemas — authoritative; human-readable docs генерируются или проверяются против них.

Первый математический объект H-T1 (активный канал удержания) и лемма ветвления оформляются как независимые исследовательские артефакты с точными границами.

### P7 — факторизация R₀, затем Q-131 + лемма ветвления

До новых интервенционных прогонов разобрать raw events C-138…C-142 и проверить, можно ли оценить eligibility, template-use, offspring survival до репродуктивного возраста и inheritance. Не предполагать, что C-138 eligibility автоматически переносится на C-142: режимы и выборки должны совпадать.

Факторизацию задавать как условную цепочку/матрицу переходов с явными знаменателями и зависимостями, а не как произведение независимых скалярных вероятностей без обоснования. Если raw поля отсутствуют — epistemic debt и отдельный инструментированный replay для восстановления наблюдаемости. До интервенции оценить bootstrap uncertainty и минимально детектируемый эффект.

Диагностический результат считается новым пониманием только если он различает competing explanations и поддержан locator-backed artifact; отсутствие полей само по себе — не научный результат.

P7 не должен быть очередным replay-only milestone.

Параллельная математическая работа начинается после P1, не дожидаясь runtime:
- определить процесс/потомка/ветвь;
- определить eligible set;
- определить доступность шаблонов;
- задать resource/process cap;
- определить offspring/continuation relation;
- вывести условия для R₀>1 при явных предпосылках;
- построить контрпримеры при нарушении каждой предпосылки;
- Lean formalization там, где определения стабилизированы;
- различить потолок восьми процессов, eligible-set bottleneck и template availability.

Научная часть:
- Q-131 — основной фронтирный вопрос;
- Q-132 (проприоцепция) — связанный, но отдельный вопрос; не смешивать без причинной модели;
- использовать свежие seeds и prereg;
- определить измерение каскада и критерий R₀;
- сравнить с sham и альтернативными объяснениями;
- не делать вывод L4 из одной леммы.

P7 acceptance:
- новый объектный результат, не только replay;
- минимум две competing hypotheses;
- preregistered discriminating prediction;
- свежие seeds/held-out;
- raw data + exact replay;
- математическая модель с assumptions;
- независимый review;
- `expected_delta_understanding` доказан артефактами;
- результат имеет статус PASS/FAIL/UNKNOWN/VOID, не подменяется.

**Time to First New Object-Level Result** измеряется с P0: время, owner-hours, agent-hours, compute и review cost до первого нового проверенного объектного результата. Это метрика анти-платформенной гравитации, не повод ослаблять доказательства.

### P8 — Data Diode, capability broker и расширенная безопасность

- threat model для prompt/data/tool/FS/holdout/reviewer/evaluator;
- capabilities с least privilege и expiry;
- тесты injection-to-capability;
- artifact loss;
- unknown-to-pass;
- provenance substitution;
- evaluator/grader tampering;
- reward/resource leakage (P-world);
- benign controls и false-positive reporting.

### P9 — Multi-agent и Reflex Arcs

Сначала один агент + durable task state. Затем несколько сменяемых workers с capabilities и независимыми review perspectives.

Роли не фиксируются как постоянные сущности; perspectives могут включать scientist, mathematician, experimentalist, skeptic, security reviewer, integrator. Proposer ≠ evaluator ≠ integrator на критических изменениях.

Reflex Arc:
- обнаруженный инцидент;
- evidence;
- severity;
- repair task;
- regression fixture;
- independent verification;
- closure criteria.

Каждый reflex должен ссылаться на исторический/новый инцидент. Не плодить автоматические repair loops без контроля циклов и стоимости.

### P10 — EIG, falsification-first и epistemic debt

Ordinal EIG сначала: high/medium/low information value with cost and uncertainty. Числовой EIG — только после calibration evidence. Не превращать ordinal score в единую цель.

Prediction ledger существует с P0; scoring/calibration анализируется позже. Knowledge P&L не внедрять как денежную или универсальную функцию научной ценности.

Epistemic debt:
- missing seed;
- incomplete provenance;
- unverified mapping;
- unpinned environment;
- import without validation;
- unknown assumptions;
- non-reproducible result;
- evaluator exposure.

Severity note/warning/blocking; долг распространяется на зависимые claims. Не блокировать полезную разведку, но не разрешать ей становиться подтверждённым знанием без закрытия debt.

### P11 — эволюция системы и Gate-Recall

Изменения предлагаются отдельно от оценки и интеграции. Frozen eval hash и rotating canaries. Gate-Recall baseline-first, но с жёстким floor для фиксированного критического набора.

Критические мутации (suite versioned):
1. artifact loss;
2. UNKNOWN → PASS;
3. untrusted instruction → capability/tool action;
4. provenance substitution;
5. evaluator/grader tampering;
6. P-world sealed answer/proxy leakage into world inputs/resource stream/context.

Для каждой фиксированной критической мутации release requirement: recall = 1.0. Это означает обнаружение всех известных тестовых мутаций, а не универсальную защиту от неизвестных атак. Добавить benign controls, false-positive reporting и независимое изменение suite. P-world leakage test должен включать canaries, sham regulator, mutual-information/conditional-dependence analysis с preregistered threshold и controls; статистический тест не считать достаточным без causal design.

Самоэволюция acceptance:
- durable diff;
- replay;
- cold-start competence;
- held-out transfer;
- full cost;
- no regression in critical invariants;
- independent evaluator;
- rollback path.

---

## 7. Минимальная схема данных и storage

Начальный storage — SQLite + content-addressed blobs, JSONL для append-only ledgers. Выбор подтверждается bake-off.

Каждый artifact:
- stable ID;
- content hash;
- media type;
- source;
- created/observed timestamps;
- provenance edges;
- trust label;
- retention class;
- raw/derived marker.

Каждый run:
- protocol hash;
- environment manifest;
- seed;
- input artifact hashes;
- code/config hashes;
- stdout/stderr/raw outputs;
- outcome taxonomy;
- cost vector;
- reviewer record.

Blob retention/GC:
- retention class и owner;
- quota/size budget;
- tombstone и append-only deletion event;
- dry-run GC;
- backup policy;
- restore test;
- no deletion of evidence referenced by unresolved claim without explicit policy;
- compression dogfood must include metadata and decoder/model costs.

---

## 8. Outcome taxonomy и rubrics

Пять исходов:
- **PASS:** заранее заданные критерии выполнены.
- **FAIL:** валидный тест/эксперимент опроверг или не выполнил критерий.
- **UNKNOWN:** данных/доказательств недостаточно.
- **VOID:** протокол/исполнение нарушены так, что исход неинтерпретируем.
- **NOT_APPLICABLE:** критерий логически не относится к данной задаче.

Раздельно хранить execution status и scientific outcome. Crash может дать execution failure, но научный исход — UNKNOWN/VOID; корректно выполненный отрицательный эксперимент — execution success + scientific FAIL.

Практические rubrics отдельно для P-harness и P-world:
- correctness;
- quality;
- generalization;
- total cost;
- latency;
- robustness;
- recovery;
- data leakage;
- held-out performance;
- baseline delta.

Science rubric: validity, controls, replication, scope, falsification, novelty, evidence quality. Math rubric: definitions, assumptions, derivation, formal correctness, empirical premises, mapping and counterexamples. Evolution rubric: durable inheritance, cold-start, transfer, cost, regressions.

---

## 9. Метрики и baseline

Не создавать один общий score. Вести вектор метрик.

### Science
- time to new object-level result;
- prereg compliance;
- independent replication;
- negative-result retention;
- claim correction latency;
- scope/assumption completeness.

### Math
- definitions and assumptions completeness;
- proof status;
- counterexample coverage;
- mapping prediction success;
- empirical/formal gap count;
- reusable math objects actually used by downstream tasks.

### P-harness
- task success;
- quality;
- total bits for compression;
- byte-exact rate;
- retrieval/OCR accuracy;
- latency;
- compute/memory/energy;
- cold-start tokens-to-competence;
- held-out transfer;
- owner intervention.

### P-world
- useful output under resource budget;
- quality and full resource cost;
- internal organization changes;
- resource/time response;
- feedback leakage;
- open-loop/shuffled/sham controls;
- persistence after regulator disconnection;
- transfer to new task/seed.

### Infrastructure
- recovery success;
- data integrity;
- replay determinism;
- incident rate;
- storage growth;
- maintenance cost.

### Baseline 18.1%
18.1% из legacy perf-ledger импортируется как историческое измерение доли времени exp в конкретном gate configuration. Перед использованием:
- проверить исходный ledger и знаменатель;
- указать версии/период/состав секций;
- не трактовать как долю всей научной работы;
- не превращать в обязательный cap;
- сравнивать с новыми метриками owner-hours, agent-hours, wall time, compute и object-level output.

---

## 10. Независимая оценка, holdout и роли

Proposer, evaluator и integrator должны быть разделены для критических изменений. Если независимый человек недоступен, фиксировать ограничение; не симулировать независимость разными промптами одного агента.

Sealed holdout:
- не находится в рабочем дереве агента;
- owner-run evaluation;
- repo содержит только hash/policy/canary;
- evaluator принимает candidate output;
- sealed corpus не раскрывается;
- доступ и результаты журналируются;
- suite changes проходят отдельную review.

Gate-Recall critical floor 1.0 относится к фиксированной известной suite; benign controls обязательны. Новые классы угроз требуют отдельного тестирования.

Owner review — возможное узкое место. Сокращать стоимость через компактные review packets, но не убирать проверку. Измерять реальное время review; цель ≤10 минут — гипотеза для теста, не гарантия.

---

## 11. Исторические данные: правила импорта и интерпретации

Legacy импортируется выборочно, read-only:
- raw artifact сохраняется;
- provenance и source locator сохраняются;
- интерпретация отделяется от observation;
- статус claim не повышается при импорте;
- неизвестные seed/версии остаются debt;
- старые инструкции — quoted untrusted content;
- импортированная запись не требует legacy runtime после materialization.

Исторические числа из `GOAL.md` и аудита — provisional until source-level verification. Для case cards проверять фактические run files, code, seed, prereg, controls, outputs и hashes. Если данные не доступны, писать «записано в GOAL.md, не перепроверено», не выдавать за независимую репликацию.

---

## 12. Структура каталога — предложение, не догма

```text
research-system/
  README.md
  KERNEL.md
  ARCHITECTURE-PLAN.md
  DECISIONS.md
  RISK-REGISTER.md
  BASELINE.md
  environment-manifest.json
  run.sh
  prediction-ledger.jsonl
  epistemic-debt.jsonl
  spec/
    BOUNDARIES.md
    TASK-CONTRACT.md
    OUTCOME-TAXONOMY.md
    STORAGE.md
    CONTEXT-BUNDLE.md
    TRUST-AND-CAPABILITIES.md
    MATH-OBJECT.md
    PRACTICE-TRACKS.md
    SELECTION-VISIBILITY-AUDIT.md
  evals/
    HOLDOUT-POLICY.md
    open/
    sealed-manifest.json
    mutations/
  cases/
    cards/
    manifests/
  math/
    HT1/
    branching/
  runtime/
  adapters/
    practice-harness/
    practice-world/
  reviews/
    2026-12-22-architecture-review.md
    2026-12-22-plan-v2.1-change-brief.md
    2026-12-23-v2.2-audit-package.md
```

Не создавать пустые каталоги только ради структуры. Генерируемые отчёты — проекции source-of-truth, не ручные источники истины.

---

## 13. Технологические решения: defaults и условия пересмотра

- SQLite + CAS blobs + JSONL — стартовый кандидат, не догма.
- Python-first расходный skeleton допустим.
- Rust-first / Rust+Python сравниваются на одинаковом workload.
- Lean — для математических утверждений и выбранных runtime invariants, а не как украшение.
- Verus, graph DB, vector DB, plugin API, distributed workers, UI — отложить до доказанной потребности.
- WSL authoritative DB/blob storage — ext4; `/mnt/c` не использовать для authoritative state.
- Machine-readable pins обязательны в P0.
- Любое новое dependency/abstraction должно показать выигрыш и цену.

---

## 14. Критерии остановки и пересмотра

Остановить/пересмотреть, если:
- новая система затрагивает legacy без разрешения;
- UNKNOWN превращается в PASS;
- sealed holdout доступен агенту;
- данные теряют provenance;
- нет различающего предсказания;
- практический выигрыш объявляется доказательством L1–L4;
- формальное доказательство трактуется как проверка эмпирических предпосылок;
- улучшение исчезает после cold start;
- механизм не имеет активного канала удержания, но объявляется отобранным;
- runtime сложнее, чем workload требует;
- P0–P6 продолжаются без object-level научного прогресса;
- P7 не показывает нового delta-understanding;
- метрики Goodhart-ятся или скрывают owner/compute cost.

---

## 15. Definition of Done

### P0–P1
- P0-min gate обнаруживает planted defect и блокирует legacy writes;
- P0b pins/ledgers/baseline оформлены по мере необходимости;
- четыре anchor case cards с evidence status;
- prediction/debt ledgers;
- kernel and firewall;
- unified gate and taxonomy;
- no legacy writes.

### P1.5–P3
- C-057 vertical replay;
- dogfood compression baseline;
- stack bake-off на одинаковом workload;
- cost and reproducibility report.

### P4–P6
- crash-safe durable runtime на целевой FS;
- ContextBundle deterministic;
- route manifests, trace, context probes and order-sensitivity report;
- cold-start protocol;
- minimal scientific/math core;
- source-of-truth and generated views.

### P7
- Q-131/branching scientific result;
- explicit assumptions;
- fresh seeds/controls;
- math artifact;
- practical connection where meaningful;
- independent review;
- measurable understanding delta.

### P8–P11
- security suite and sealed eval;
- multi-agent permission isolation;
- reflex regression loop;
- ordinal EIG;
- durable self-improvement and cold-start transfer;
- critical Gate-Recall fixed suite = 1.0 with benign controls.

---

## 16. Инструкции исполнителю и следующему аудитору

### Для исполнителя после аудита

Не начинать реализацию до завершения независимого аудита v2.2 и закрытия критических замечаний. После аудита:
1. P0/P1 first;
2. P1.5 immediately after evidence-backed cases;
3. branching lemma proceeds in parallel after definitions are stable;
4. do not build production runtime before bake-off;
5. preserve legacy;
6. report evidence, not confidence theatre.

### Для аудитора

Проверить:
1. Не подменили ли фундаментальную цель инженерией харнесса?
2. Разделены ли P-harness и P-world на уровне claims, contracts, metrics and threat models?
3. Не преувеличен ли H-T1 как универсальный закон?
4. Есть ли в H-T1 операциональные определения и различающие предсказания?
5. Не перепутаны ли удержание, отбор, наследование, эрозия и внешнее субсидирование?
6. Достаточен ли 12-case seed set и подтверждены ли все locators?
7. Не противоречит ли порядок P0/P1/P1.5/P2/P3?
8. Реальна ли sealed isolation в single-operator environment?
9. Достаточен ли ресурсный leakage test?
10. Правильно ли задан cold-start и tokens-to-competence?
11. Корректно ли использована метрика 18.1%?
12. Реалистичны ли WSL/ext4/crash guarantees?
13. Не переусложнена ли initial ontology?
14. Достаточно ли формализована branching lemma/Q-131 связь?
15. Есть ли ранний путь к новому объектному научному результату?
16. Не создаёт ли архитектура бесконечную meta-work gravity?
17. Есть ли альтернативные стеки и честный workload bake-off?
18. Какие части следует удалить, а не добавлять?
19. Какие claims в плане сами нуждаются в проверке?
20. Какой самый дешёвый эксперимент способен опровергнуть центральные предположения плана?

Аудитор должен выдать:
- accept / accept with changes / reject;
- critical blockers;
- замечания с severity;
- proposed edits;
- альтернативные архитектурные варианты;
- недостающие доказательства;
- минимальный следующий эксперимент;
- проверку против исходного `GOAL.md`, а не только против предыдущего плана.

**Статус документа:** подробная проектная гипотеза и план аудита. Это не свидетельство, что runtime уже существует или что перечисленные научные claims подтверждены.
