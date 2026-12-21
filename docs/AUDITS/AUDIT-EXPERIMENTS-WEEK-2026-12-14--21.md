# marfagenez — отчёт для внешнего аудита: эксперименты недели 14–21 декабря 2026

**Сборка:** 2026-12-21, координатор `main`. **Репозиторий:** https://github.com/mak777uh/marfagenez (ветка `master`, HEAD `6748a02a`).
**Назначение:** передать внешнему аудиту полную картину экспериментов последней недели — что измерено, что опровергнуто, что открыто, — со ссылками на каждый артефакт в репозитории, чтобы аудит шёл по ссылкам, а не по памяти.
**Как читать:** раздел 0 — позиция на лестнице цели; раздел 2 — полная летопись недели (91 находка, все со ссылками); раздел 3 — главные научные результаты с числами; раздел 4 — математика и графы (запрошенные ссылки); раздел 5 — открытые вопросы, где нужна помощь аудита; раздел 6 — честные ограничения.

---

## 0. Одним экраном: где мы на лестнице цели

Цель проекта записана в [`GOAL.md`](https://github.com/mak777uh/marfagenez/blob/master/GOAL.md) как лестница из четырёх уровней (формулировка изменена 17.12.2026 по итогам четырёх внешних аудитов). Уровень не считается достигнутым, пока не выполнены три требования: (а) свидетель, проходящий собственный предикат модели; (б) формальная опора, соответствующая тому же свидетелью; (в) контроль, отличающий достижение от имитации (абляция, sham, спасение, чужой приток).

| Уровень | Состояние (по `GOAL.md`, сверено 21.12) | Чем измерено | Что осталось |
|---|---|---|---|
| **L1 · Сохранение** | **измерено** | `C-052` (сеть пяти процессов, 600/600 шагов жива, абляции ломают мир) + `C-053` (общий пул: книга массы 4.5e-13, энергия 0.0e0) | `Q-62` — сеть с нулевым дефектом книги; `Q-64` — круговорот вещества |
| **L2 · Воспроизводство** | **измерено** (цикл 1351) | `C-057`: описание стало наследуемым объектом (`L = 46`, цена `0.92`/`0.23`); потомок собирает машинерию сам (основатель за 58 шагов, потомки за 15); профиль родителя повторяется до `0.000000` при контроле `0.595238`; без ремонта описания линия кончается на 8-м поколении, с ремонтом проходит 50; sham не собирается, подаренная машинерия живёт 200/200; без цены книга линии рвётся на `0.92` за рождение | `Q-70` — общая среда вместо мира на организм, затем отбор по описанию |
| **L3 · Эволюция организации** | **закрыт окончательно отрицательно** (цикл 1370): носитель-описание не даёт отбора **при текущем правиле дележа** | `C-061`–`C-071`: отбор идёт по **величине** описания, структура невидима (`NC-LF-024`); энергия связывает, вещество — нет (`C-070`: дележ энергии связывает 2675 шагов из 3000, вещества 0); даже структурный дележ энергии структуры преимущества не даёт (`C-071`) | нужен другой механизм дележа/отбора по структуре — открытый вопрос |
| **L4 · Открытая эволюция** | **фронтир, уровень оси `open_evolution` остаётся 2** | новизна порождается и персистирует как наследуемый признак (`C-139`), эндогенный рост подтверждён (`Q-131`), потоковая самооплата собирается (`C-143`); **но** каскад R₀>1 не подтверждён ни в одном confirmatory-прогоне (`C-142`, `n75`: ветвление ~0.1, субкритично); преимущества в конкуренции у выросшей новизны **нет** (третье измерение, `FINDING-2218`) | что мешает каскаду — три измеренных барьера, см. раздел 5 |

Карта цели («слон») с литературой и пробелами: [`docs/ELEPHANT-MAP.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/ELEPHANT-MAP.md); клазулы цели с статусами: [`docs/GOAL-CLAUSES.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/GOAL-CLAUSES.md); машина очереди ходов: [`docs/QUEUE.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/QUEUE.md); карта целей/математики/результатов, собранная специально для аудита (17.12, цикл 1344): [`docs/ATLAS.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/ATLAS.md).

---

## 1. Что за проект и как мы работаем (метод)

**Объект.** Цифровые организмы в симуляторе на Rust (`core/`): наследуемое описание (геном), метаболизм, машинерия, граница, общий пул ресурсов, отбор. Вопрос — какие условия делают возможными сохранение, воспроизводство, эволюцию организации и открытую эволюцию (лестница L1–L4 выше).

**Правила работы** (зафиксированы в [`PROTOCOL.md`](https://github.com/mak777uh/marfagenez/blob/master/PROTOCOL.md), исполняются гейтом [`run.sh`](https://github.com/mak777uh/marfagenez/blob/master/run.sh)):

1. **Prereg до прогона**: гипотеза, плечи, метрики, критерии успеха и фальсификаторы замораживаются коммитом **до** любых данных (примеры: `PREREG-2130`, `PREREG-NOVELTY-001`, `PREREG-SELFPAY-003`, `PREREG-CASCADE-002 rev1–rev3`, `PREREG-DECLARE-001` — все в [`docs/prereg/`](https://github.com/mak777uh/marfagenez/tree/master/docs/prereg)).
2. **Свежие seed'ы** для confirmatory-прогонов; exploratory-seed'ы не переиспользуются.
3. **Контроли**: sham-плечи (разрушают наследование при сохранении распределений), абляции, held-out точки вне сетки подбора.
4. **Целые книги**: масса и энергия сходятся до ~1e-9…1e-13; дефект книги — отдельная измеряемая величина, а не молчаливое допущение.
5. **Find-then-claim**: сначала находка (`docs/FINDING-*.md`), потом клейм (`C-xxx` в [`kg/claims.jsonl`](https://github.com/mak777uh/marfagenez/blob/master/kg/claims.jsonl)); отрицательные результаты записываются наравне с положительными.
6. **Файлы честности**: [`POSITIVE.md`](https://github.com/mak777uh/marfagenez/blob/master/POSITIVE.md) — только подтверждённое; [`NOT-CLAIMED.md`](https://github.com/mak777uh/marfagenez/blob/master/NOT-CLAIMED.md) — чего мы **не** утверждаем; `docs/ELIMINATED.md` — опровергнутое; [`LESSONS.md`](https://github.com/mak777uh/marfagenez/blob/master/LESSONS.md) — уроки с числами.

---

## 2. Летопись недели: 91 находка (14–21.12.2026)

Все номера — ссылки на файлы находок в репозитории. Формат ссылки: `https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-<номер>.md`.

### 14.12 — «живой старт» и пороги (циклы 1269–1291, FINDING-2100…2116)

| Находки | Что измерено |
|---|---|
| [2100](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2100.md)–[2104](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2104.md) | Перезапуск линий памяти/роста в **живых** мирах: живой старт по всей линии 1240–1267; правило клеток `ceil(бюджет/порог)` выполняется 12/12; профиль исследовательского мира |
| [2105](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2105.md) | Порог 2096 — не порог смерти, а порог **насыщения**: неподвижная масса = min(починка, …) |
| [2106](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2106.md), [2107](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2107.md) | Нок процесса производства деталей убивает мир за **89 шагов**; окно восстановимости — **8 шагов**, задаёт его процесс, ближайший к ремонту |
| [2108](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2108.md), [2109](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2109.md) | Способность чинить — **состояние**: урон границе излечим, урон машинерии поглощающий; у бистабильности измеренная граница: способность ниже 0.02–0.12 гибельна |
| [2110](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2110.md) | Формула границы прошла **held-out**: три точки вне сетки подбора, отклонения 1.4% |
| [2111](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2111.md) | Материальная машинерия **не** сделала предел функцией истории (при избытке деталей) |
| [2112](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2112.md) | **PREREG-2120 исполнен**: распределённая машинерия даёт предел по истории (`0.9743` против `0.7265` при равной массе) |
| [2113](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2113.md) | **PREREG-2130 исполнен, H1 провалена**: ребро «машинерия → детали» реализовано и физически слышно, но петлю **не замыкает** — порог не вырос (`0.0545` против открытой петли `0.0556`), исход не зависит от истории, нок не короче. Отклонение от prereg (скалярный режим для плеч A/B) названо до интерпретации |
| [2114](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2114.md), [2115](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2115.md) | Учёт массы/энергии исправлен (детали в машинерии не исчезают); errata к 2112: урон ротируется, предел задаёт наличие нуля, а не среднее |
| [2116](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2116.md) | **PREREG-2131 исполнен**: цена способности чинить платится, но зависимость не создаёт |

### 15.12 — рёбра петли и законы вне сетки (циклы 1296–1316, FINDING-2117…2131)

| Находки | Что измерено |
|---|---|
| [2117](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2117.md) | Ребро «граница → обмен» в насыщенном мире **невидимо**: 36 прогонов, разница массы ровно `0.0000` |
| [2118](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2118.md) | Полосы нет: граница переключается, а не держит промежуточную целость |
| [2119](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2119.md), [2120](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2120.md) | Нокаут производства деталей убивает живой мир на шаге 288 при аналитическом предсказании; окно спасения — 8 шагов, задаёт его **запас деталей** |
| [2121](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2121.md)–[2124](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2124.md) | Порог восстановления `r_crit ≈ 0.0257`; закон отсека верен **вне сетки подбора**; порог линеен по износу (3 точки); правило деления держится вне замороженной точки |
| [2125](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2125.md) | Подвоз деталей **не обходит** порог восстановления машинерии — порог принадлежит петле |
| [2126](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2126.md) | История меняет ответ на одно и то же состояние: память снижает износ на 2.0% |
| [2127](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2127.md)–[2131](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2131.md) | Бюджет одного дохода не даёт закона смеси; демпфер износа держится вне точки; две связи не дают единственного оптимума; цена доли появилась (суперлинейные потери); граница полосы выведена: `dr = I/w_need` |

### 16.12 — замыкание и движущаяся среда (циклы 1317–1321, FINDING-2132…2136)

| Находки | Что измерено |
|---|---|
| [2132](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2132.md) | Стадо задаёт условие своего следующего шага (полнота…) |
| [2133](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2133.md) | **Замыкания нет**: восемь осей на уровне 3 при неработающей… (честный null) |
| [2134](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2134.md) | Ребро границы **впервые несёт нагрузку** — но только 7 шагов |
| [2135](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2135.md) | Потолок накопления **замыкает петлю**: рабочая точка, вы… |
| [2136](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2136.md) | Улучшение есть, но **только за движущейся средой** |

### 17.12 — уравнения, самоописание, первое динамическое замыкание (циклы 1326–1346, FINDING-2137…2159)

| Находки | Что измерено |
|---|---|
| [2137](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2137.md)–[2143](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2143.md) | Полоса и порог вымирания **выведены из уравнений**; замыкание — неподвижная точка шага; испытание имеет закрытую форму (плато 16); порог вторжения выведен из участия, множитель `σ` **подтверждён прогоном**; полоса живости — порог **особи**, а не популяции |
| [2144](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2144.md) | Учёт метаболического мира: событийное время, оракул… |
| [2145](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2145.md), [2146](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2146.md) | Конструктивный геном: синтаксис неограничен; переписывание генома **сохраняет организацию** (`T-EM1`) |
| [2147](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2147.md)–[2152](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2152.md) | Самоописание: описание живёт в сети, которую кодирует; починку описания платит только проверенное извлечение; цена проверки; **неподвижная точка самоописания собрана** (организм ⟺ книга…); свидетель существования; **замыкание держится в динамике** (стационар, поток…) |
| [2153](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2153.md)–[2158](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2158.md) | Масса при производстве основы; полоса выживания измерена — **три предсказания провалены** (честный null); канализация — не безопасность; медиана популяции против доли линии — знак вывода зависит…; починка описания поднимает потолок сложности; рост пространства признаков **не даёт** новизны (конъюнк…) |
| [2159](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2159.md) | **Первое настоящее динамическое замыкание** — и признание… |

### 19.12 — новизна: рост, персистирование, конкуренция, каскад (циклы 1408–1411, FINDING-2214…2220)

| Находка | Вердикт |
|---|---|
| [2214](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2214.md) | Held-out живого окна (Q-104): «цена — рычаг» **НЕ переносится** на всё окно — знак зависимости структуры от цены **переворачивается** при cooldown=80; `C-100` локален к своей точке |
| [2215](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2215.md) | **Алфавит организации МОЖЕТ расти**: операторы G1/G3/G4 порождают новые процессы при целых книгах (приборный прогон Q-106, шаг к L4) |
| [2216](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2216.md) | **Выросшая новизна ПЕРСИСТИРУЕТ под отбором общего пула, и персистирование зависит от наследования фенотипа** (Q-128, PREREG-NOVELTY-001+rev1, клейм `C-139`): плечо B — доля `alpha>11` на поколении 50 равна `1.000` во всех 5 seed'ах; sham-плечо S (наследование разрушено, распределения сохранены) — среднее `0.680`; маржа `0.320` против замороженных `0.2`; P3 (sham различает механизм) истинно |
| [2217](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2217.md) | Репликация n40 на свежих seed'ах **НЕ подтвердила** эффект наследования (P3f ложен); миксер показал: выросшая новизна **проигрывает конкуренцию** (exploratory, цикл 1409) |
| [2218](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2218.md) | Confirmatory s6c (rev2): **преимущества новизны НЕТ** (третье независимое измерение); **каскад R₀ (n42) НЕ подтверждён** на свежих seed'ах (`C-142`: R₀(B)=0.000, 0/31 против sham 0.021); erratum прибора C5 — инварианты книг режимно-специфичны (`C-140`→`C-141`) |
| [2219](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2219.md) | Вакуумная теорема `wall_caps_diversity` в `Novelty.lean` **исправлена**; добавлены тест невакуумности и planted-дефект детектор класса «вакуумная теорема» |
| [2220](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2220.md) | **Полный аудит** кода, математики, научного графа и очереди (цикл 1411) — находки с доказательствами, исправления, новая вершина очереди, дизайн следующих экспериментов |

### 20.12 — самый насыщенный день: эндогенный рост, самооплата, каскад, игры деклараций (циклы 1412–1420, FINDING-2221…2244)

| Находка | Вердикт |
|---|---|
| [2221](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2221.md) → [2222](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2222.md) | **Q-131 (S2) ПОДТВЕРЖДЁН на confirmatory-уровне** (n47, свежие seed'ы, prereg `PREREG-ENDOGROWTH-001-rev2` заморожен до прогона): эндогенный наследуемый disposition порождает новизну **БЕЗ экзогенных операторов** — плечо B достигло потолка алфавита (`alpha=13`) в **5/5** seed'ах при `mu_grow=0` (54 события «рост: ENDO»), чистый контроль D — `alpha=11`, 0 ростов, книги целы. **Но подтверждена и цена**: births падают до **~0.09× контроля** (медиана 0.088, диапазон 0.055–0.687) — новизна **не самоокупается** |
| [2223](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2223.md)–[2225](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2225.md) | Q-133 (N2): каталитический канал гейта самооплаты на `Kind::G` **вакуумен по конструкции** (p_g1 наследует пустые needs); живые каналы в maint — `e_surplus` и `world.energy`; n50 — **VOID-BY-INSTRUMENT** (treatment не дифференцировался); demand-side n53+**n54 confirmatory на свежих seed'ах — ФАЛЬСИФИКАТОР сработал ДВАЖДЫ** (`GsA vs A = 0.0050 ≤ 0.25` в обоих) |
| [2226](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2226.md)–[2228](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2228.md) | Q-135 (Track 2): канал `cf[C_T]` для `Kind::Gt` **живой** в обоих режимах (n52); n55 — **VOID-BY-INSTRUMENT** (`Gts ≡ Gt ≡ S` точно, канал насыщается в миксере); n56 — **ФАЛЬСИФИКАТОР сработал**: price-side гейт **связал** (`gate_closed 0.250`), книги целы, **НО не спас сборку** (`max_assembled_Gt = 0` во всех плечах, `births_Gt = 0`) |
| [2229](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2229.md)–[2231](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2231.md) | Q-134: `I(собственный cf; следующая доля) = 0.0327 бит`, z=99.6 против shuffle-null (p<0.005, 200 перестановок) — **НО** это same-state механическая связка «cf → demand → share», а не предсказание; n57: блокирующие компоненты найдены — G застревает на `cf[C_K]=0.25`, Gt на `cf[C_T]=0.454` и `cf[C_R]→0`; n58–n60: в миксере новизна **СОБИРАЕТСЯ и размножается**, но линия вымирает post-assembly (`cf[C_BD]/cf[C_C] < 0.5` при **избыточной** энергии E=12–22) |
| [2232](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2232.md) → [2233](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2233.md) | Гипотеза H′: diagnostic n61 → **CONFIRMATORY n62 по замороженному PREREG-SELFPAY-003**: `Kind::Gf` (потоковая самооплата, дупликат `p_food`) **собирается 5/5 seed'ов** в maint и **персистирует** на горизонте `C-141` (1500 шагов) — клейм `C-143` |
| [2234](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2234.md) → [2235](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2235.md) | Каскад в Gf-фоне: diagnostic n63 (инструмент работоспособен, null n42 реплицирован в фоне A: `R0_created=0.0000`) → **CONFIRMATORY n64 по замороженному PREREG-CASCADE-Gf-001: ЧАСТИЧНЫЙ РЕЗУЛЬТАТ** — канал **первого поколения** каскада в фоне потоковой самооплаты **ПОДТВЕРЖДЁН** (M1b: `p_gf` выбран шаблоном G1 в **3/10** событий против **0/28** у контроля A) |
| [2236](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2236.md) → [2237](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2237.md) | **Игры деклараций** (PREREG-DECLARE-001): diagnostic n65 — ядро гипотезы поддержано с чистым разделением (правило P: инфляторы побеждают 3/3, честные вымирают) → **CONFIRMATORY n66 (rev1.1, θ=0.15) на свежих seed'ах 5/5: ядро ПОДТВЕРЖДЕНО** — знак отбора на честности объявленного спроса задаётся масштабно-инвариантно |
| [2238](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2238.md)–[2244](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2244.md) | Серия **PREREG-CASCADE-002 (rev1→rev3)**: n69 — клетка A с целыми книгами (9/9), но PA1 не поддержано (`A+Gn` R0_created 0/33); n71 (Addendum A_k) — **A_k не равен нулю структурно**: присоединённая новизна возникает и может доминировать (`A_k_alive=1.0000`, 22 attached); n70 confirmatory — замороженный порог PA1 (≥3/5 seed'ов) **НЕ достигнут** (`A+Gn` POS 2/5 против `A-pure` 0/5), фальсификатор FA не сработал; n72 — root-cause defect **подтверждён изолированным измерением** (старый путь рвёт книгу массы в 2.0% рождений); n73 — mixer clean-path **PB1-rev2 PASS** (defect 0.000e0 во всех 6 прогонах); n74 sweep — арм M (mixer) **не проходит sizing** ни при одном charge_scale (пул съедается метаболизмом, цена копирования не binding); **n75 confirmatory (rev3 addendum, fully-clean maint, K=5 свежих seed'ов): PB1 PASS (15/15 чистых книг); PB2-rev3 НЕ ПОДТВЕРЖДЁН** (T1: R₀ в фоне Gf = 0; T2: Fisher one-sided p=0.977) — количественный отрицательный ответ; ветвление новизны измерено **~0.1, субкритично**; клейма открытого каскада **нет**, `open_evolution` остаётся на уровне 2 |

---

## 3. Главные научные результаты недели (с числами)

1. **L2 (воспроизводство) измерено.** Потомок собирает себя сам из наследуемого описания; профиль родителя повторяется до `0.000000` против контроля `0.595238`; без ремонта описания линия умирает на 8-м поколении, с ремонтом проходит 50; sham не собирается. (`C-057`, цикл 1351.)
2. **L3 закрыто окончательно отрицательно — и причина названа, а не оставлена в тумане.** При текущем правиле дележа отбор идёт по **величине** описания, а не по структуре (`NC-LF-024`); связывает **энергия**, а не вещество (`C-070`: 2675/3000 шагов против 0); даже структурный дележ энергии структуры преимущества не даёт (`C-071`). Это сужает пространство гипотез для L3 до «другого механизма дележа/отбора».
3. **Первое настоящее динамическое замыкание и самоописание** (17.12): неподвижная точка самоописания собрана, замыкание держится в динамике (стационар, поток), переписывание генома сохраняет организацию (`T-EM1`). При этом честно записано: полоса выживания — три предсказания **провалены**; рост пространства признаков новизны **не даёт**.
4. **Новизна: три честных «да» и три честных «нет».**
   - ДА: алфавит организации может расти ([2215](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2215.md)).
   - ДА: выросшая новизна персистирует под отбором **как наследуемый признак** ([2216](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2216.md), `C-139`: 1.000 против sham 0.680).
   - ДА: эндогенный наследуемый disposition порождает новизну **без внешних операторов**, confirmatory 5/5 ([2222](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2222.md)).
   - НЕТ: преимущества в конкуренции у выросшей новизны **нет** — третье независимое измерение ([2217](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2217.md), [2218](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2218.md)).
   - НЕТ: каскад R₀>1 **не подтверждён** ни в одном confirmatory-прогоне ([2218](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2218.md) `C-142`; [2244](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2244.md): ветвление ~0.1, субкритично, Fisher p=0.977).
   - НЕТ (цена): эндогенная новизна **не самоокупается** — births ≈ 0.09× контроля ([2222](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2222.md)).
5. **Потоковая самооплата работает**: `Kind::Gf` собирается 5/5 и персистирует (`C-143`, [2233](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2233.md)); в её фоне **канал первого поколения каскада подтверждён** (3/10 против 0/28, [2235](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2235.md)) — но полный каскад в этом фоне всё равно не emerges ([2244](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2244.md)).
6. **Игры деклараций**: знак отбора на честности объявленного спроса **подтверждён 5/5 на свежих seed'ах** при замороженном θ=0.15 ([2237](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2237.md)) — механизм, при котором инфляция спроса проигрывает, измерен и воспроизводим.
7. **Отрицательные результаты по рёбрам организма**: ребро «машинерия → детали» петлю не замыкает ([2113](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2113.md)); ребро «граница → обмен» в насыщенном мире невидимо, 36 прогонов, разница ровно 0.0000 ([2117](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2117.md)).
8. **Приборная честность как научный результат**: void-by-instrument пойманы **до** любых выводов ([2224](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2224.md), [2227](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2227.md)); фальсификаторы сработали и записаны ([2225](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2225.md) — дважды, [2228](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2228.md)); вакуумная теорема в Lean исправлена вместе с planted-дефект детектором этого класса ([2219](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2219.md)); проведён полный аудит кода/математики/графа/очереди ([2220](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2220.md)).

---

## 4. Математика и графы — запрошенные ссылки

### 4.1 Математический формализм (Lean 4)

- **Дерево формализации:** https://github.com/mak777uh/marfagenez/tree/master/laws — проект Lean 4 (`lakefile.toml`, `lean-toolchain`), **157 файлов** (число на дату аудита; по состоянию на 21.12 живой счётчик — `checks/theorem_count.py`, актуальное число — в `docs/ATLAS.md` §4) по каталогу [`docs/ATLAS.md` §4](https://github.com/mak777uh/marfagenez/blob/master/docs/ATLAS.md). Модули: `Medium.lean`, `Legacy/` (Saturation, SaddleNode, Convergence2, InsuranceBounds, Reaction, Tilt, Equiv, Time, Race, FFI), `PortProbe/Stability/` (Lyapunov, LaSalle, Basic), `Medium/` (Invasion, Responding), `ShockShape.integration.lean`.
- **Словарь формальных определений:** [`docs/LAWS.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/LAWS.md); исследования Lean-направления: [`docs/LEAN-RESEARCH.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/LEAN-RESEARCH.md), [`docs/LEAN-FROM-EMPIRICS.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/LEAN-FROM-EMPIRICS.md), [`docs/LEAN-LINK-AUDIT.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/LEAN-LINK-AUDIT.md).

### 4.2 Математические графы

- **Граф замыкания ограничений (F-022):** [`docs/FORMULA-CLOSURE-GRAPH.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/FORMULA-CLOSURE-GRAPH.md) — замыкание как свойство графа зависимостей; условие степеней (indeg≥1, outdeg≥1) **необходимо, но не достаточно**; контрпример «две независимые петли»; мера — доля вершин в наибольшей сильно связной компоненте. Воспроизведение: `python3 tools/closure_condition.py`.
- **Граф внутреннего ограничения выживания (F-031):** [`docs/FORMULA-VIABILITY-GRAPH.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/FORMULA-VIABILITY-GRAPH.md) — проверка чисел примера Beer et al. 2024 (ALIFE): граф процессов |P|=352, рёбер 5912, сверено дословно с PDF первоисточника.
- **Граф Lean-модулей:** генераторы [`tools/lean_module_graph.py`](https://github.com/mak777uh/marfagenez/blob/master/tools/lean_module_graph.py) и [`tools/lean_graph.py`](https://github.com/mak777uh/marfagenez/blob/master/tools/lean_graph.py); связи формул с объявлениями Lean: [`lab/lean-formula-links.json`](https://github.com/mak777uh/marfagenez/blob/master/lab/lean-formula-links.json); каталог формул `F-001…` с адресами: [`docs/ATLAS.md` §5](https://github.com/mak777uh/marfagenez/blob/master/docs/ATLAS.md).

### 4.3 Граф знаний (kg)

- **Карта графа:** [`kg/INDEX.md`](https://github.com/mak777uh/marfagenez/blob/master/kg/INDEX.md) — **1644 узла, 1624 ребра**: claim 270, evidence 714, experiment 603, formula 36, definition 11, gap 3, archived_run 5, correspondence 2; фронтир: 25 узлов без свидетельств.
- **Данные графа:** [`kg/claims.jsonl`](https://github.com/mak777uh/marfagenez/blob/master/kg/claims.jsonl) (клеймы `C-xxx`), [`kg/contradictions.graph.json`](https://github.com/mak777uh/marfagenez/blob/master/kg/contradictions.graph.json) + генератор [`tools/contradiction_graph.py`](https://github.com/mak777uh/marfagenez/blob/master/tools/contradiction_graph.py); остальные слои (bridges, candidates, definitions, cargo-tests) — в [`kg/`](https://github.com/mak777uh/marfagenez/tree/master/kg).

### 4.4 Карты цели (для навигации аудитора)

- [`docs/ATLAS.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/ATLAS.md) — **карта, собранная специально для аудита** (17.12, цикл 1344): §1 цель и 10 компонент, §2 конвейер задача→prereg→прогон→находка→клейм, §3 формальные определения, §4 каталог Lean-модулей с числом теорем, §5 формулы с адресами, §6 клеймы, §7 индекс находок, §8 сводка по осям с числами, §9 что не заявлено, §10 открытые вопросы и воспроизведение.
- [`docs/ELEPHANT-MAP.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/ELEPHANT-MAP.md) — «карта слона»: какие части формализованы человечеством (ссылки `L-NNN`), что измерено мы, где литература молчит.
- [`docs/GOAL-CLAUSES.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/GOAL-CLAUSES.md) — клазулы G2–G8 со статусами; [`lab/goal-map.json`](https://github.com/mak777uh/marfagenez/blob/master/lab/goal-map.json) — машина карты цели.

---

## 5. Открытые вопросы — где помощь внешнего аудита наиболее ценна

1. **Что мешает каскаду новизны (L4)?** Три барьера измерены независимо: (а) ветвление новизны ~0.1 — субкритично ([2244](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2244.md)); (б) новизна не самоокупается — births ≈ 0.09× контроля ([2222](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2222.md)); (в) выросшая новизна проигрывает конкуренцию — третье измерение ([2218](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2218.md)). Канал первого поколения в фоне самооплаты существует (3/10 против 0/28, [2235](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2235.md)), но второго поколения нет. **Вопрос аудиту:** какая гипотеза снимает барьеры по одному и какой эксперимент это проверит первым?
2. **L3: отбор по структуре описания.** При текущем дележе структура невидима (`NC-LF-024`); энергия связывает, вещество нет (`C-070`). **Вопрос аудиту:** какой механизм дележа/отбора сделает структуру описания причиной различий в воспроизводстве — и как отличить его от имитации?
3. **Q-132 (S3, проприоцепция / acceptance envelope).** Независимый design review (цикл 1431) признал прибор **вырожденным** (void-by-instrument, не биологический null); прогоны запрещены до переработки по 10 обязательным условиям. Артефакт: [`docs/prereg/PREREG-PROPRIO-001-design-review-2026-12-20.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/prereg/PREREG-PROPRIO-001-design-review-2026-12-20.md); очередь: [`docs/QUEUE.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/QUEUE.md) (строка Q-132). **Вопрос аудиту:** ревизия десяти условий переработки прибора до любого freeze.
4. **Q-131 (S2) подтверждён механически** — следующий шаг: снять цену (самоокупаемость новизны). **Вопрос аудиту:** какие механизмы ценообразования проверить первыми, чтобы новизна стала самоокупаемой.
5. **Q-133/Q-135:** demand-side фальсифицирован дважды ([2225](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2225.md)); price-side гейт связывает, но не спасает сборку — блокирующие компоненты названы (`cf[C_K]=0.25`, `cf[C_T]=0.454`, `cf[C_R]→0`, [2230](https://github.com/mak777uh/marfagenez/blob/master/docs/FINDING-2230.md)). **Вопрос аудиту:** достаточно ли этой диагностики для следующего дизайна.
6. **Остатки L1/L2:** `Q-62` (сеть с нулевым дефектом книги), `Q-64` (круговорот вещества), `Q-70` (общая среда вместо мира на организм) — [`docs/QUEUE.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/QUEUE.md).
7. **Правило честности лаборатории:** повторный «stall» (циклы без роста уровней) без нового resolved run **эскалируется владельцу**, а не продлевается автоматически — зафиксировано в [`docs/QUEUE.md`](https://github.com/mak777uh/marfagenez/blob/master/docs/QUEUE.md).

---

## 6. Честные ограничения (что этот отчёт НЕ утверждает)

- Это результаты **конкретного класса цифровых моделей** (Rust-симулятор `core/`), а не утверждения о живых клетках, организмах или детях — см. [`NOT-CLAIMED.md`](https://github.com/mak777uh/marfagenez/blob/master/NOT-CLAIMED.md).
- «Каскад R₀ не подтверждён» — результат для измеренных режимов и горизонтов; **не** доказательство принципиальной невозможности открытой эволюции. Обратно, единичное появление второго поколения не считалось бы подтверждением каскада.
- Уровень оси `open_evolution` остаётся **2**; клейма открытого каскада в репозитории **нет**.
- Часть приборов признана вырожденной и отправлена на переработку **до** прогонов (void-by-instrument); их «нулевые» результаты не интерпретируются как биологические.

---

## 7. Как воспроизвести и проверить

- Единый вход: [`reproduce.sh`](https://github.com/mak777uh/marfagenez/blob/master/reproduce.sh), [`REPRODUCE.md`](https://github.com/mak777uh/marfagenez/blob/master/REPRODUCE.md); гейт всех проверок: [`run.sh`](https://github.com/mak777uh/marfagenez/blob/master/run.sh) (`bash run.sh quick`).
- Прогоны экспериментов — тесты Rust: `cd core && cargo test --release --test shared_lineage <имя_теста> -- --nocapture` (имена заморожены в prereg'ах, например `n75_rev3_confirmatory`, `n66_declare_confirmatory`, `n64_cascade_gf_confirmatory`).
- Каждый FINDING содержит предикат воспроизведения, замороженные параметры, seed'ы и отклонения от prereg, названные до интерпретации.
- Проверка «аудит по ссылкам»: [`docs/ATLAS.md` §10](https://github.com/mak777uh/marfagenez/blob/master/docs/ATLAS.md).

---

*Документ собран координатором `main` 2026-12-21 из данных репозитория на HEAD `6748a02a`. Все числа взяты из файлов находок и `GOAL.md`; ссылки ведут на `master`. Если репозиторий приватный — аудитору нужен доступ на чтение.*
