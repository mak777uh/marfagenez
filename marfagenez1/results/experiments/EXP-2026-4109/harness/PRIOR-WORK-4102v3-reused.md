# EXP-2026-4102 v3 — обязательный prior-work search (§15)

## Постановка и версия

- Task: `EXP-2026-4102`, version 3.
- Task SHA256: `8085b377d4925871a12e44a2052c6ed1e0cff4fdb206580ae8fe48d5729bac9e`.
- Base commit: `4efd39d6aac8e80ca0692f5d1e6c4ceb4ec18b66`.
- Дата поиска: 2026-11-29.
- Назначение: обязательный §15-closeout по требованию main после обновления базы. Гипотеза, модель, seeds, controls, gates, tolerances и правило классификации не меняются.

## Внутренний научный граф и формульные документы

Точная база проверена через `git show`/read-only SQLite. Хеши источников и полные выдержки сохранены в `raw/exactbase-graph-literature.txt` (SHA256 `be7914cea3f470ee23b2713af47c93de305155201e8abf515a5394d91721fc47`).

Проверены `kg/nodes.jsonl`, `literature/map/atoms.jsonl`, `literature/map/insights.jsonl`, `docs/INSIGHTS.md`, `docs/QUESTIONS.md`, `docs/QUESTIONS-KG.md` и `docs/FORMULA-*.md`.

- `I-039`: две независимые оси порога — уровень и темп; совместная форма пока гипотеза.
- `I-040`: литература обычно измеряет оси порознь; нужен эксперимент с обеими осями в одной системе.
- `I-049`: на имеющихся градуированных данных показатели скорости 1, 2 и 3 неразличимы.
- `I-050`: три точки при фиксированной дозе не различают линейную, квадратичную и экспоненциальную формы; нужно не менее пяти скоростей.
- `I-055`: нужны одновременно накопленное изменение и скорость; известные немонотонности не оправдывают заранее выбирать квадратичный показатель.
- `DIP31-0005`, `DIP34-0002`, `DIP34-0005`, `B16-01-0001`, `B16-01-0003` присутствуют в atoms и подтверждают механизмы насыщаемого клиренса, rate-induced tipping и совместного действия скорости/шума.
- `C-005` в `kg/nodes.jsonl` относится к корневой расходимости и не является claim D-Q5. `FINDING-316` относится к классификации полюса/бифуркации и не является результатом D-Q5.
- В `docs/FORMULA-*.md` прямого D-Q5 уравнения не найдено. Ближайший содержательный результат — `docs/FORMULA-SWITCH.md`: сигнал появляется лишь при совместном выполнении порога по скорости и накопленного изменения, а отношение времён ответа/рампа входит как отдельная переменная.

Таким образом, внутренний граф уже содержит постановку D-Q5 и её ограничения; новой прямой репликации опубликованного D-Q5 результата нет.

## Внешняя литература

База: Europe PMC. Пять поисков вернули 889 записей; просмотрено 295 записей на уровне title/abstract/metadata, после удаления шести дублей — 289 уникальных; два источника прочитаны полностью. Точные запросы, hitCount, отбор, access level, raw-файлы и SHA256 находятся в `search-log.json`.

Наиболее релевантные источники:

1. Thames (1985), [An 'incomplete-repair' model for survival after fractionated and continuous irradiations](https://doi.org/10.1080/09553008514550461), PMID 3872284. Абстракт: interfraction interval, dose per fraction и dose rate влияют на survival через incomplete repair; модель сравнивается с LPL и имеет пределы применимости.
2. Ling et al. (2010), [Dose-rate effects in external beam radiotherapy redux](https://doi.org/10.1016/j.radonc.2010.03.014), PMID 20363041. Абстракт: operative variable — overall beam-on time; рассматриваются radical recombination, sublethal-damage repair и α/β.
3. Matsuya et al. (2018), [Investigation of dose-rate effects and cell-cycle distribution under protracted exposure](https://doi.org/10.1038/s41598-018-26556-5), PMC5974424. Полный текст, Abstract/Introduction/Model Overview, Eqs. 1–5: damage induction, lethal transformation и repair разделены; при низкой скорости успевает repair, а cell-cycle redistribution может модулировать и обращать dose-rate effect.
4. Terashima et al. (2017), [Impact of time interval and dose rate on cell survival](https://doi.org/10.1093/jrr/rrx025), PMC5710595. Полный текст, Methods/Results/Discussion: при одинаковом total dose 2 Gy survival меняется при 1.0/1.5/2.0 Gy/min и разных интервалах; только три скорости, нет ramp-versus-constant equal-integral контроля и нет выбора `v^m`.
5. Sazykina & Kryshev (2016), [Simulation of population response to ionizing radiation in an ecosystem with a limiting resource](https://doi.org/10.1016/j.jenvrad.2015.09.015), PMID 26408836. Абстракт: analytical steady states зависят нелинейно от chronic dose rate; endpoint — morbidity/mortality/population biomass, а не D-Q5 organism mortality.
6. Cucinotta & Smirnova (2024), [Continuous partial-body irradiation modeling](https://doi.org/10.1667/rade-23-00222.1), PMID 38616047. Абстракт: surviving lymphocytes зависят и от дозы, и от скорости непрерывного облучения.
7. Tsunoyama et al. (2019), [Verification of a dose rate-responsive dynamic equilibrium model](https://doi.org/10.1080/09553002.2019.1569772), PMID 30648901. Абстракт: mutation frequency в мышах зависит от dose rate; endpoint и схема отличаются.

Попытка получить полный текст PMC3473681 через Europe PMC fullTextXML завершилась HTTP 500; URL не повторялся, источник не используется как full-text evidence.

## Решение о репликации / изменении дизайна / новизне

Прямых репликаций не найдено. Решение: **дизайн не меняется; выполняется требуемый main version-fence closeout D-Q5 v3 на новой базе**. Не делается claim широкой новизны самого факта dose-rate effect — он хорошо известен. Узкая новизна ограничена замороженной синтетической постановкой D-Q5: 5×5 уровень/скорость, equal-integrated-dose constant control, отдельные seeds и заранее заданное AICc/held-out-seed различение `v^1`, `v^2`, `v^3`.

## Граф и аудит

Внешние источники не доказывают исход D-Q5 и не будут записаны как экспериментальные evidence. Если для интеграции потребуется KG-cell, он будет отдельно направлен main/knowledge через `comment` proposal со ссылками на источники, `I-039/I-040/I-049/I-050/I-055` и задачу; прямое редактирование `kg/` запрещено. Поиск не используется для переписывания gates после результатов.
