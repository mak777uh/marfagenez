# Beer 2015 «Characterizing Autopoiesis in the Game of Life» — аудит (08.12.2026)

**Что в аудите:** Randall D. Beer, «Characterizing Autopoiesis in the Game of Life»,
*Artificial Life* **21**(1):1–19, 2015 (февраль; Epub 22.08.2014), DOI `10.1162/artl_a_00143`,
ISSN 1064-5462; автор — Indiana University. Компаньон: Beer, «Autopoiesis and Enaction in the
Game of Life», Proc. ALIFE 2016, DOI `10.1162/978-0-262-33936-0-ch001` (метаданные; текст не читан).

**Атрибуция сверена по первоисточникам, не по памяти:** Crossref (`api.crossref.org/works/10.1162/artl_a_00143`:
title/authors = [('Randall D.','Beer')], vol 21, issue 1, pages 1–19, issued 2015-02) и PubMed
(PMID 25148547, «Artif Life. 2015 Winter;21(1):1-19»). ResearchGate-страница (ссылка владельца)
не открывалась: анти-бот (403); она и не нужна — ниже полный текст.

**Что именно прочитано.** **Полный текст финальной журнальной вёрстки** с сайта первого автора
(`https://rdbeer.pages.iu.edu/Papers/Beer2015.pdf`, 20 страниц текста = 19 стр. журнала + обложка;
локальная копия `papers/beer15-artl-a-00143.pdf`, sha256 `0251993b1ef6d652…`; извлечённый текст
`papers/beer15-artl-a-00143.txt`). Это авторская выкладка **финальной версии** (колонтитулы
«Artificial Life 21: 1–19 (2015)», © MIT Press), а не препринт. Все цитаты ниже — дословно из
этого файла; числа вхождений — `grep -ic` по нему: boundary 23, process 169, organiz* 90,
**price 0, damage 0, offspring 0, heredit 0**, division 1 (= «subdivision» классов процессов,
стр. 3 — биологического деления в тексте нет), reproduction 2 (оба — метафора GoL-правил,
стр. 1–2), energy 2, cost 1 (= «computational cost», стр. 14), metabolism 2.

## 1. Как в работе операционализируется автопоэзис (дословно, с местом)

**Структура vs организация (стр. 1–2, 5):** «what distinguishes a living system from a nonliving
one is not its material structure, but the particular **organization of processes** supported by
that structure»; «Autopoiesis targets the relational organization of living systems, not their
physical structure».

**Физика решётки (стр. 2):** GoL — «a simple discretized physics»; «this biological vocabulary
[«рождение», «смерть»] is strictly metaphorical». Декей: «persistent GoL patterns that resist
this decay do so only by virtue of their self-sustaining (autopoietic) organization» (стр. 2–3);
асимптотическая плотность U∞≈0.029, а вне окна начальных плотностей «even this tiny asymptotic
1-density cannot be sustained and U∞ quickly collapses to 0» (стр. 3).

**«Химия» процессов (стр. 3–4):** 512 локальных реакций разобраны на классы с числами:
56 production, 84 1-maintenance, 172 destruction, 199 0-maintenance, 1 null; «processes resulting
in 0-components outnumber those resulting in 1-components by nearly three to one, at least partly
explaining the strong decay to quiescence».

**Замыкание (§3, стр. 5):** три шага: «First, we must identify the set of production, destruction,
and maintenance processes that underlie it. Second, we must characterize the interdependencies
between these processes. Third, we must show that these dependencies form a closed network».

**Граница (§4, стр. 5–6):** «we must show that it generates and maintains its own spatial boundary,
which both serves to distinguish it from the rest of the GoL lattice and **plays a necessary role
in the persistence of the whole**». Ключевой ход: часть **0-компонентов** (для блока — кольцо из
12 нулей вокруг четырёх единиц) объявляется частью организации: «the 0-components are part of its
identity»; «if these 0-components were 1-components, the entity would fail to persist as a block».
Итог: «the full organization of a block to be the process dependency network containing 84
dependency links between these 16 1-maintenance and 0-maintenance processes».

**Чем меряется (стр. 4–6, 13):** перечисление процессов с числами, число рёбер зависимости
(блок — 84), организационное замыкание как свойство графа; динамика GoL переописывается как
«a dynamics over process dependency networks», автопоэтические сущности — «invariants with
respect to this organizational dynamics; they are spatially localized, metastable attrac[tors]»
(стр. 13). Движение глайдера и «eaters»/«puffers» — «the GoL analogue of the flow of matter and
energy» и «waste products» (стр. 13) — явно как аналогия.

**Собственные НЕ-утверждения (§7, стр. 14):** «Although we have argued that GoL entities such as
gliders are autopoietic with respect to the Conway physics of GoL, **we do not claim that they
are alive** … this article has analyzed a model of—not an instance of—life». И: «GoL does not
possess a realistic **thermodynamics or anything like conservation of energy or mass**»; among
extensions — «to incorporate more realistic energetic requirements». Цена его метода названа им
самим: поиск сущности = subgraph isomorphism, «an NP-complete problem» (стр. 14).

## 2. Сверка с нашим (COT-аудит 08.12, Q-028, G-006, P* = I/w, плечо C)

Ответ на три вопроса наряда:

**(а) Операциональный критерий, которого у нас нет — ДА, один, и он дополняет COT, а не дублирует
его.** Наша линия Q-028 стоит на COT: организация = замкнутое + самоподдерживающееся множество,
граница в COT **явно исключена** («This property does not apply to organizations» — §3 обзора
2024, дословно в `docs/audit/COT-2026-12-08.md` §2). Beer достраивает вторую половину
определения Матураны–Варелы: **условие границы** — сеть сама производит и поддерживает
пространственную границу, и эта граница участвует в выживании (его §4: 0-компоненты как
поддерживаемая мембрана). У нас нет процедуры ответа «является ли пространственное пятно
организацией с границей» — его §3+§4 дают её для дискретной решётки без сохранения. Это
**метод вынесения вердикта, а не измерение**: цены, ставок и потоков в нём нет — см. (в).

**(б) Готовый отрицательный результат, который придётся цитировать — НЕТ.** Отрицательных
результатов о ценах/бюджетах/выживаемости в работе нет (grep: price 0, cost 1 = вычислительная
сложность). Что мы **обязаны** цитировать — его честное НЕ-утверждение («we do not claim that
they are alive») и его собственную запись отсутствия сохранения/термодинамики — иначе мы
припишем ему больше, чем он утверждал.

**(в) Ничего — не так; но и пересмотра наших чисел — тоже нет.** Ни один из L1–L4 (порог
P* = I/w, кривая исчерпания капитала, плечо C, внешний плательщик) в работе не затронут:
в GoL нет ресурса, который можно экономить, — есть только локальный закон и декей к квescенции.
Наше закрытие книг массы/энергии (`World::verify`) не затронуто. Его окно начальных плотностей
(U∞→0 вне окна, стр. 3) — **параллель**, а не совпадение с нашим порогом вымирания 219–229:
у него окно по плотности живых клеток в фиксированной физике, у нас — по капиталу поддержания
при платящей границе; численно ничего общего.

## 3. Вердикт

**Первый пункт — ниша G-006.** **НЕ рушит** — подтверждает числами: наследуемое повреждение,
деление с асимметрией, цена/бюджет границы — 0 вхождений (damage, offspring, heredit, price;
«division» — единственный раз как «subdivision» реакций). **НО формулировка ниши сужается и это
надо зафиксировать**: «граница» как таковая больше не пуста — Beer операционализировал
самоподдержание границы на решётке (§4). Пустым остаётся **тройное пересечение**
«наследуемое повреждение + деление + цена границы»; цена границы остаётся нашей — его собственный
§7 называет «more realistic energetic requirements» **будущим расширением**, то есть местом,
где он остановился. Ближайший родственник ниши в его группе — Agmon, Gates, Churavy, Beer (2014),
«Quantifying robustness in a spatial model of metabolism-boundary co-construction» (его [3]) —
отдельно проверить следующим литературным нарядом, до того как утверждать «никто не считал».

| # | что | зачем нам | цена | вердикт |
|---|---|---|---|---|
| 1 | Позиционирование §1: «структура vs организация» и автопоэтический словарь | наша «кожа» и «организация» читаются как неологизмы без родословной Матураны–Варелы через Beer | одна строка в PAPER-v2 §2.1 + литературный атом L-xxx | **забираем** |
| 2 | Условие границы (§4): 0-компоненты как поддерживаемая мембрана | недостающая половина COT-рамки для Q-028: «замкнуто+самоподдерживается» + «границу держит сама сеть» | вхождение в текст статьи; прибором становится только по решению владельца | **забираем как рамку** |
| 3 | Его §7-самоограничения («not alive», «no conservation») | литературное подтверждение нашей ниши из первых рук | строки в G-006/VERDICT | **забираем** |
| 4 | Процедура §3→§4 как прибор «организация/не-организация» для пятна кожи | мог бы стать проверкой структуры, не цены | subgraph isomorphism NP-complete (его строка); у нас пятна малы, но прибор надо строить и мерить отдельно | **отложено за владельцем** |

**Не забираем:** интерпретацию устойчивых паттернов как «организмов» (его собственное «we
tentatively interpret»), «eaters»/«puffers» как обмен веществ (метафора), всё поле enaction
(компаньон 2016 не читан — не притворяемся, что читали).

**Что этот аудит НЕ утверждает:** что у Бира «всё хорошо» с критерием (проверен только этот
текст); что его метод у нас сработает на наших мирах (не прогонялось); что полный журнал
цитат покрывает статью — цитаты взяты из авторской вёрстки (sha256 `0251993b…`), расхождения
с журнальным PDF MIT Press не сверялись (он за 403).

## 4. Действия (не в этом коммите)

1. `PAPER-v2` §2.1: одна строка родословной (Матурана–Варела → Beer 2015: граница без цены;
   COT → замыкание без границы; наше — цена границы с сохранением). Правка текста.
2. Литературный атом L-xxx по Beer 2015 (PDF уже лежит в `papers/`) — наряд lit, вместе с
   проверкой Agmon et al. 2014.
3. G-006: сузить формулировку пустой ниши на «повреждение + деление + цена границы» и
   записать Beer как подтверждение из первых рук.
