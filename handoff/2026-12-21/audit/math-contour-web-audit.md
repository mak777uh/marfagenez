---
name: "math-contour-web-audit"
title: "Аудит математического контура из веб-среды"
type: "text/markdown"
---

# Аудит математического контура из веб-среды

**Снимок состояния:** 21 декабря 2026, 18:46 UTC, 21:46 МСК.  
**Горизонт:** 21, 22 и 23 декабря 2026.  
**База:** коммит `ca54af21a67df265666b7246b1fe279ad4feda7c` репозитория `mak777uh/marfagenez`, ветка `master`. ([GitHub](https://github.com/mak777uh/marfagenez/commit/ca54af21a67df265666b7246b1fe279ad4feda7c))  
**Режим аудита:** только чтение. Репозиторий, GitHub, Knowledge и локальный компьютер не изменялись.

## Вопрос аудита

Что реально может продвинуть **математический контур и первую очередь проекта** из текущего веб-окружения за пару дней, не повредив проекту? В область аудита входят Q-149, Q-189, Q-190 и Q-193, а также уже выполненные математические пилоты как опора. Closure World, Chao и другие ответвления сюда не входят.

Фраза «на обычном плане» ниже истолкована как вопрос о **Free вместо текущего Pro**. Это толкование явно отделено от основного аудита, потому что документированные возможности планов не позволяют обещать одинаковый объём работы.

## Краткое резюме

1. **Содержательная работа из этого чата возможна.** На закоммиченной базе можно подготовить семантическую и размерностную карту Q-193, одну карточку композиции Q-189 и одну карточку внешнего свидетельства. Можно заново запускать точные Python-проверки на неизменённых копиях файлов. Это не требует доступа к компьютеру пользователя. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md), [MATH-CONTOUR-001](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-CONTOUR-001.md))

2. **Главный результат аудита Q-193: прямое объединение четырёх законов сейчас необоснованно.** Одинаково названные $\kappa$ и $\rho$ играют разные роли в `HeredityCeiling`, `RepairEconomy` и `LineageBand`. Нужны явные адаптеры с единицами и областью определения. Честным результатом может быть не составной предел, а контрпример несовместимости. ([HeredityCeiling.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/HeredityCeiling.lean), [RepairEconomy.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/RepairEconomy.lean), [LineageBand.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/LineageBand.lean))

3. **Две дешёвые проверки воспроизведены точно.** `resource_margin.py`: самопроверка 7/7 и 5 308 416 точных случаев без расхождений. `closure_separation.py`: самопроверка без ошибок, 22 002 сети, 176 016 `carrier_cases`, ноль расхождений решателей и ноль нарушений выведенных импликаций. Это воспроизведение закоммиченных скриптов, а не независимое доказательство их предпосылок. ([resource_margin.py](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/checks/resource_margin.py), [closure_separation.py](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/checks/closure_separation.py))

4. **Формальный ранг очереди и исполнимость из веба не совпадают.** В очереди тройка движущих задач записана как Q-149 → Q-189 → Q-193, все с `score=0.450`, а Q-190 заблокирован Q-149. Из текущего окружения разумно вести Q-193 и ограниченный срез Q-189 параллельно, а Q-149 ограничить дизайн-ревью без изменений. Закрыть Q-149 или Q-190 здесь нельзя без полной среды, исполнения и независимого ревью. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md))

5. **Текущая песочница не заменяет полноценный репозиторий.** При прямой проверке доступны Python и подготовленный пакет для анализа данных, но нет Git, Rust, Lean, Verus, pytest и hypothesis. Внешняя сеть и установка пакетов из оболочки недоступны. Поэтому компиляция Lean/Rust, полный гейт и дорогие прогоны здесь не обещаются. Vibe Code Web является отдельным управляемым сценарием и не засчитан как возможность этого чата. ([Vibe Code Web](https://docs.mistral.ai/vibe/code/web), [Code Interpreter](https://docs.mistral.ai/vibe/work/web/code-interpreter))

6. **Free не означает «то же самое, только медленнее».** Code Interpreter в Work доступен только на платных планах. На странице тарифов у Free указаны ограниченные сообщения, веб-поиски и сеансы кодирования. Текстовый математический разбор возможен, но воспроизведение скриптов, доступные коннекторы и двухдневный объём на Free нужно проверять в конкретном аккаунте, а не переносить автоматически с Pro. ([Code Interpreter](https://docs.mistral.ai/vibe/work/web/code-interpreter), [Pricing](https://mistral.ai/pricing))

## Методология

- Зафиксирована публичная committed база `ca54af21`; очередь и статусы сверены с `docs/QUEUE.md`, а стадии контура с `MATH-CONTOUR-001`. Локальное незакоммиченное состояние не выдавалось за свежий факт. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md), [MATH-CONTOUR-001](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-CONTOUR-001.md))
- Четыре Lean-файла Q-193 и проверяемые Python-скрипты получены как точные копии публичных blob-объектов. Размеры и Git blob SHA сверены. Семантический разбор выполнен по тексту определений и теорем, без заявления о новой компиляции.
- Два Python-чека запущены на этих точных копиях. Отдельно сохранены самопроверка, полный `--check`, код возврата и фактический вывод. Совпадение вывода означает воспроизводимость скрипта на этой базе, не независимую проверку научной интерпретации.
- `LineageBand.lean` сопоставлен с фактическим `core/src/lineage.rs`, включая стохастический износ, clamp, поддержание, стоимость рождения, цикл рождения и ограничение популяции. ([lineage.rs](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/core/src/lineage.rs))
- Для внешнего свидетеля Q-189 inspected запись L-113, открытый авторский PDF и доступные фрагменты страницы издателя. Непрочитанный полный раздел не считается проверенным. ([L-113](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/ELEPHANT-LITERATURE.md), [авторский PDF](https://www.worldwidewanderings.net/Publications/closedRAFs.pdf))
- Границы записи, гейта и отчётности сверены с [правилами проекта](knowledge://knowledge/marfagenez/KNOWLEDGE.md). Выводы разделены на четыре класса: **воспроизведено**, **семантический разбор**, **предлагаемый план**, **недоступно из текущего окружения**.

## Результаты

### 1. Что уже воспроизведено на committed базе

Запуски выполнены на побайтовых копиях публичных скриптов. ([resource_margin.py](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/checks/resource_margin.py), [closure_separation.py](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/checks/closure_separation.py))

| Проверка | Фактический результат | Что это означает и чего не означает |
|---|---:|---|
| `resource_margin.py --selftest` | 7 случаев, 0 ошибок | Работают положительный контроль, границы и внедрённые мутанты. |
| `resource_margin.py --check` | 5 308 416 точных случаев, 0 расхождений, код возврата 0, около 1 с | Воспроизведён перебор объявленной SharedPool-подмодели с постоянным спросом. Нет Rust-, Lean- или эмпирического подтверждения. |
| Контрпример с фиксированным $\tau$ | предсказание $2/5$, фактическое $M'=-2/25$, $\lambda=5/6$ | Подтверждена граница упрощения с фиксированным $\tau$. Нельзя переносить результат на смену обязательного набора или общий случай. |
| `closure_separation.py --selftest` | 0 ошибок | Внутренние проверки скрипта прошли. |
| `closure_separation.py --check` | 22 002 сети, 176 016 `carrier_cases`, `dual_mm=176016`, `solver_mismatches=0`, `derived_implication_violations=0`, код возврата 0, около 10 с | Воспроизведён конечный перебор классов A/B. Это `Derived` + `Computationally verified` только в объявленном объёме, не `universal theorem`. |

Границы пилотов записаны в их карточках. ([MATH-PILOT-01](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-PILOT-01-RESOURCE-MARGIN.md), [MATH-PILOT-02](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-PILOT-02-CLOSURE-SEPARATION.md))

**Важное предупреждение по Q-192:** `static_org_not_dynamic_fix = 6985` и `dynamic_min_never = 6985` описывают одно и то же множество в этом переборе. Это не два независимых свидетельства. `DynamicOrg` остаётся прокси достижимости по полному носителю, а не `SurvivesStep`, устойчивостью к возмущениям или построением RAF-ядра. ([MATH-PILOT-02](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-PILOT-02-CLOSURE-SEPARATION.md))

### 2. Q-193: главная семантическая находка

#### 2.1 Четыре формализации говорят о разных величинах

**HeredityCeiling.** Здесь $errFlux(\mu,L)=\mu L$, $selfFlux(\mu,\kappa,L)=(\mu+\kappa)L$, $ceiling(\mu,r)=r/\mu$ и $selfCeiling(\mu,\kappa,r)=r/(\mu+\kappa)$. Следовательно, $\kappa$ имеет ту же роль и размерность, что добавочный член ошибки на символ $\mu$, а $r$ покрывает поток ошибок $\mu L$. Числовой пример в файле даёт потолки 60 и 48 при $\mu=0.02$, $\kappa=0.005$, $r=1.2$, с потерянной долей $1/5$. ([HeredityCeiling.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/HeredityCeiling.lean))

**SelfReference и RepairEconomy.** Здесь $massAfter(c_0,\delta,\rho,n)=c_0-n\delta+n\rho$, поэтому $\delta$ и $\rho$ являются потоками массы за такт. В `reserveRepair` резерв уменьшается на $n\kappa\rho$, значит этот $\kappa$ является стоимостью ресурса за единицу ремонта, а не добавкой к ошибке копирования из `HeredityCeiling`. При $n>0$ и $\kappa\geq0$ теорема `repair_feasible_iff` даёт существование неубывающих массы и резерва тогда и только тогда, когда $maint+\kappa\delta\leq income$; при $\kappa>0$ также следует $\rho\leq(income-maint)/\kappa$. ([SelfReference.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/SelfReference.lean), [RepairEconomy.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/RepairEconomy.lean))

**LineageBand и Rust.** В Lean используется $d'=d+w-\rho gI$. В фактическом Rust `repair_rate` документирован как количество целости, возвращаемое единицей энергии, отданной в ремонт. Это не поток массы ремонта из `RepairEconomy`. ([LineageBand.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/LineageBand.lean), [lineage.rs](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/core/src/lineage.rs))

**PriceIdentity.** Каноническая запись: $\Delta\bar z=Cov(w,z)/\bar w+E[w\Delta z]/\bar w$, где $z$ и $\Delta z$ несут $U_z$, а $w$ безразмерно. Lean-файл доказывает `price_identity_unnormalised`, то есть тождество, умноженное на $N$. Отдельной теоремы с нормированной канонической формулой в файле нет. ([PriceIdentity.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/PriceIdentity.lean), [F-012](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/FORMULA-ROUND2-F-012.md))

| Символ | Конфликт смысла | Требование перед композицией |
|---|---|---|
| $\kappa$ | В `HeredityCeiling` это добавка к ошибке на символ; в `RepairEconomy` это цена ресурса за единицу ремонта. | Явный адаптер с единицами, знаком, областью значений и обоснованием перехода. Без него подстановка одной формулы в другую запрещена. |
| $\rho$ | В `SelfReference` и `RepairEconomy` это масса ремонта за такт; в `LineageBand` и Rust это целость, восстановленная на единицу ресурса. | Отдельные имена или документированный преобразователь величин. Совпадение буквы не является совпадением смысла. |
| $r$ | В `HeredityCeiling` это мощность ремонта, покрывающая $\mu L$; в других контурах бюджет может быть ресурсом или энергией. | Указать, какой именно поток покрывается и за какой интервал времени. |
| $w$ | В `LineageBand` это износ; в `PriceIdentity` это абсолютная приспособленность или число потомков. | Не переносить обозначение между контурами без переименования. |
| $z,\Delta z$ | В `PriceIdentity` это признак и его передающий сдвиг; автоматической связи с $g$ из `LineageBand` нет. | Задать отображение признака и фактические веса родитель → потомок. |

**Вывод:** совместная допустимая область не может быть объявлена до адаптеров. Если после их явной записи окажется, что ограничения несовместимы, контрпример несовместимости будет полноценным и полезным выходом Q-193, а не неудачей аудита. Это прямо соответствует границе первого среза в очереди. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md))

#### 2.2 Дополнительные замечания семантического review

- `LineageBand.lean` называет уравнения «дословно» взятыми из Rust, но фактический шаг Rust также содержит `wear_shock`, `max(0)` для случайного износа, clamp $d$ в $[0,1]$, вычитание maintenance, `birth_cost`, цикл `while` для рождений и `max_population`. Сам Lean-файл честно ограничивает траекторные и достаточностные выводы, но слово «дословно» требует поправки или явного указания детерминированного проекционного шага. ([LineageBand.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/LineageBand.lean), [lineage.rs](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/core/src/lineage.rs))
- Имя `band_empty_iff_extinction` сильнее доказанного содержания. Теорема устанавливает пустоту одномерной полосы неравенств, но сама по себе не доказывает вымирание линии с рождениями, мутациями и конкуренцией. Это надо исправить в имени, комментарии или дополнительной теореме, не меняя задним числом научный статус. ([LineageBand.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/LineageBand.lean))
- `growth_monotone_in_g` доказывает только монотонность притока энергии $I(1-g)$. Из неё одной не следуют направленный отбор в популяции или измеренное падение среднего $g$. Для этого нужны `PriceIdentity`, фактические веса родителей и потомков, правила рождения и смерти. ([LineageBand.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/LineageBand.lean), [lineage.rs](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/core/src/lineage.rs))
- В `PriceIdentity.lean` комментарии говорят о положительной полной приспособленности, тогда как `selection_identity` и `transmission_identity` используют гипотезу `wSum N w ≠ 0`. Это не синтаксический дефект, но комментарий, гипотезы и требуемая нормировка надо согласовать. Применение к marfagenez остаётся `postulated`, и эквивалентности Real и Rust `f64` файл не доказывает. ([PriceIdentity.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/PriceIdentity.lean), [F-012](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/FORMULA-ROUND2-F-012.md))

### 3. Q-189: безопасный ограниченный срез

#### 3.1 Карточка композиции

Разумный первый срез: оформить **уже выведенную в Q-192 цепочку** как повторяемую карточку композиции и аудит её проекции:

1. $\mathrm{MassMaintaining}\Rightarrow\mathrm{SelfMaintaining}$;
2. непустой step-fixpoint даёт `Closed` в объявленном конечном классе;
3. на непустом fixpoint записано следствие $\mathrm{MassMaintaining}\Rightarrow\mathrm{Organization}$;
4. проекция этой цепочки сверяется с внешними результатами COT и closed-RAF, с явным списком совпадений и расхождений.

Это регистрация и проверка существующего вывода через уже существующие ATLAS, KG, Formula и литературный контуры. Это **не новая теорема**, не повышение статуса и не повод создавать параллельный реестр. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md), [MATH-PILOT-02](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-PILOT-02-CLOSURE-SEPARATION.md))

#### 3.2 Кандидат внешнего свидетельства: L-113

Лучший уже названный в проекте кандидат: Hordijk, Steel и Dittrich (2018), *Autocatalytic sets and chemical organizations: modeling self-sustaining reaction networks at the origin of life*, New Journal of Physics 20, 015011, DOI `10.1088/1367-2630/aa9fcd`. ([L-113](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/ELEPHANT-LITERATURE.md))

| Поле evidence-карточки | Что уже можно записать | Статус |
|---|---|---|
| Точный локатор | Figure 5, сравнение числа closed RAFs и химических организаций в 120 maxRAFs. | Прочитанные фрагменты авторского PDF и издателя. |
| Значение и единицы | **27 из 120 экземпляров**, то есть 27 maxRAFs из 120; в них число closed RAFs на единицу меньше числа химических организаций. | Число воспроизведено в прочитанных фрагментах поиска, сырые данные по каждому экземпляру не получены. |
| Условия модели | Бинарная полимерная модель, $n=6$, $p=0.0050$, только прямые реакции лигации; размеры maxRAFs до примерно 200 реакций. | Условия указаны для Figure 5. |
| Содержательный контроль | Closed RAFs являются химическими организациями, но обратное не обязательно. Отдельный разбор CAF и food-set надо сверить с полным разделом перед финальной карточкой. | Общее направление подтверждено L-113 и PDF; детали контроля остаются частичными. |
| Метод и цена | Вычислительное перечисление сравниваемых объектов. По прочитанным фрагментам, даже около 20 реакций могут дать более 1 000 subRAFs, а самые большие вычисления организаций в выборке занимали до одного часа на процессоре 1,50 ГГц. | Подтверждает отказ от непродуманного большого перебора. |
| Неопределённость и сырые данные | Нет сырых данных по каждому экземпляру, сидов, неопределённости выборки и полного постраничного локатора в текущем аудите. | **Открыто.** |
| Доступ | Авторский PDF открывается; автоматическое открытие страницы издателя недоступно. | Частичный доступ, без зеркал и обходов. |
| Ограничение переноса | 120 случайных бинарных полимерных сетей не являются эмпирической валидацией природы или marfagenez. | Обязательная оговорка. |

Источники для числовых условий Figure 5 и значения 27/120: ([авторский PDF](https://www.worldwidewanderings.net/Publications/closedRAFs.pdf), [страница издателя](https://iopscience.iop.org/article/10.1088/1367-2630/aa9fcd)).

Отдельно нельзя смешивать Figure 5 с примером Figure 2: в последнем используются другие параметры, $n=5$, $p=0.0045$, восемь реакций и 29 subRAFs. ([авторский PDF](https://www.worldwidewanderings.net/Publications/closedRAFs.pdf))

**Статус среза:** карточка может быть подготовлена как `Candidate`, но Q-189 нельзя объявить завершённым, пока не добавлены сырые данные или явный пробел в данных, неопределённость, полная сверка раздела и явная проекция на классы A/B проекта.

### 4. План на 21, 22 и 23 декабря

| Приоритет | Безопасный срез | Ожидаемый выход | Граница |
|---|---|---|---|
| 1 | **Q-193, семантическая и размерностная карта** | Таблица параметров, единиц, предпосылок и адаптеров для четырёх файлов; инвентарь сохранённых данных n47 с разделением discovery/validation; составной `Candidate` bound либо контрпример несовместимости. | `price=2` и `predicted_delta 2→2` относятся только к этому срезу. Нет объединённого прогона и автоматического роста уровня. |
| 2 | **Q-189, одна композиция и одно внешнее свидетельство** | Карточка существующей Q-192 композиции и evidence-карточка L-113 с полями, пробелами и ограничениями переноса. | Только существующие реестры. Нет параллельного реестра и счёта кандидатов как научного прогресса. |
| 3 | **Q-149, только дизайн-ревью без изменений** | Записка для ревью по F-036 и `proves_under_assumptions`, устаревшему индексу, нерабочим связям F-023, расходящимся словарям статусов, проводке `leangraph` и внедрённым тестам. | Нельзя заявлять разблокировку или закрытие без исполнения в полной среде и независимого ревью. |
| 4 | **Дешёвые повторные проверки** | Повторная самопроверка и `--check` на точных копиях после предложенных правок, с сохранением кода возврата и вывода. | Не заменяют Rust, Lean, полный гейт и независимое научное ревью. |

Порядок и цены срезов взяты из committed очереди. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md))

**Что не входит в двухдневный план:**

- Q-190 остаётся заблокированным до Q-149. Нельзя наращивать формальный и KG-слой поверх красного `leangraph`. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md))
- Историческая часть Q-191 не восстанавливается из отсутствующих сырых данных n58, n59, n60, n61 и n62. Один synthetic `step()` не подтверждает исторические численные $M/\Gamma$. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md))
- Сырые логи отдельных событий серий с n47 по n75 в закоммиченном дополнении графа отмечены как неперсистированные. Для n47 возможен инвентарь сохранённых агрегатов, но не обещание независимой исторической валидации. ([MATH-GRAPH-SUPPLEMENT](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-GRAPH-SUPPLEMENT-2026-12-21.md))
- Q-132, Q-134 и Q-139 остаются parked или design-blocked, а не опровергнутыми научными гипотезами. ([QUEUE](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md))
- Большие прогоны не запускаются без конкурирующих количественных предсказаний, различающего прибора с planted controls, MDE, замороженных правил seed/exclusion и полной оценки стоимости.

### 5. Почему проект не пострадает

- Вся работа ведётся на зафиксированной committed базе и отдельных точных копиях. Нет stage, commit, push, merge, удаления, изменения статусов или Knowledge.
- Незакоммиченные локальные пакеты Q-149/Q-193, WSL-состояние, `control.db`, caches, toolchains и review-черновики из этого чата недоступны. Они не перезаписываются и не считаются свежепроверенными. Для работы именно с ними нужен одноразовый export patch/archive и последующий upload пользователем.
- GitHub connector сейчас использован только для чтения. Даже если write-операции технически доступны, публикация требует отдельного явного решения. Предпочтительный будущий маршрут: отдельная ветка и PR после зелёного gate и независимого review, не direct `master`.
- Отрицательный результат сохраняется как результат. Несовместимость параметров, отсутствующие данные и неподтверждённый перенос не маскируются под успех.
- В текущем connector нет инструментов dispatch/runs/logs для GitHub Actions. CI как путь для Rust, Lean или экспериментов здесь не обещается без отдельной проверки workflow и разрешений.

### 6. Что доступно и недоступно в текущем окружении

| Доступно прямо сейчас | Недоступно или не подтверждено |
|---|---|
| Чтение выбранных файлов, каталогов, веток и коммитов публичного GitHub-репозитория через connector. | Полный git clone/archive в shell, доступ к WSL и компьютеру пользователя. |
| Python, TypeScript, точная арифметика и подготовленный scientific Python bundle: NumPy, SciPy, pandas, SymPy, matplotlib, statsmodels, sklearn, networkx. | Git, cargo/rustc, Lean/lake/elan, Verus, pytest, hypothesis по прямой проверке среды. |
| Запуск небольших детерминированных проверок на стандартной библиотеке и доступных пакетах. | Установка пакетов и внешняя сеть из shell. Полный `run.sh all`, Rust/Lean compilation и дорогие эксперименты. |
| Чтение публичных веб-страниц через отдельный web tool. | Автоматический перенос возможностей Vibe Code Web в этот чат. |

Vibe Code Web описан как отдельный управляемый cloud sandbox, где агент клонирует авторизованный репозиторий, редактирует файлы, запускает команды и тесты и готовит ветку или PR. Это полезный будущий маршрут, но **другой продуктовый контур**, не доказательство возможностей текущего чата. ([Vibe Code Web](https://docs.mistral.ai/vibe/code/web))

### 7. Если «обычный план» означает Free

- Официальная документация прямо говорит: Code Interpreter в Vibe Work доступен только на платных планах. Он изолирован, не имеет internet access и использует предустановленные пакеты. ([Code Interpreter](https://docs.mistral.ai/vibe/work/web/code-interpreter))
- На странице тарифов Free описан как план с ограниченными сообщениями, веб-поисками и coding sessions. Pro предлагает больше использования, all-day coding и создание spreadsheets/slides. Абсолютные квоты и доступность конкретного GitHub connector для вашего возможного Free-аккаунта из этих страниц не следуют. ([Pricing](https://mistral.ai/pricing))
- Следовательно, на Free разумно ожидать текстовый разбор формул, чтение источников и подготовку карточек. Но текущие Python-воспроизведения, набор коннекторов и объём двухдневной работы **не гарантированы**. Их надо один раз проверить в самом Free-аккаунте. Это оценка границы, а не заявление, что Free совсем не может запускать coding sessions.

## Открытые вопросы

1. Какие явные адаптеры связывают $\kappa$, $\rho$ и $r$ между четырьмя формализациями, с какими единицами и областями определения?
2. Существует ли после этих адаптеров совместная допустимая область и составной предел, или правильный ответ Q-193 является контрпримером несовместимости?
3. Какие агрегаты n47 реально сохранены, какие из них можно использовать для discovery, а какие для независимой validation?
4. Где находятся raw per-instance data и seeds для Figure 5 L-113, какова sampling uncertainty и как точно проектировать классы A/B проекта на COT/RAF-объекты статьи?
5. Какое семантическое решение по Q-149 примет независимое review: развивать `proves_under_assumptions`, менять классификацию F-036 или выбирать другой явный контракт? До решения нельзя молча переименовывать связь.
6. Какие фактические лимиты, модели и коннекторы будут доступны в конкретном Free-аккаунте?

## Рекомендации и следующие шаги

1. **Зафиксировать базу и не менять статусы.** Работать только от `ca54af21`; все новые утверждения помечать `Candidate`, пока не пройдены требуемые проверки.
2. **Сначала сделать Q-193 semantic map.** Выписать адаптеры до любых объединённых неравенств. Если честного адаптера нет, остановиться на контрпримере несовместимости.
3. **Параллельно подготовить ограниченную Q-189 карточку.** Использовать существующую Q-192 композицию и L-113, явно оставив missing raw data, uncertainty и projection to A/B открытыми.
4. **Q-149 оформить только как review memo.** Не выдавать дизайн исправления за исправленный прибор. Исполнение перенести в среду с Git, Rust, Lean и полным gate.
5. **Любую будущую публикацию отделить от аудита.** Нужны отдельное разрешение пользователя, ветка, PR, зелёный gate и независимое review. Не публиковать напрямую в `master`.
6. **Следующий практический шаг из этого чата:** подготовить черновик семантической карты Q-193 и карточку L-113 как редактируемые документы, без записи в проект.

## Примечания к источникам

| Источник | Достоверность | Последнее обновление |
|---|---:|---|
| [GitHub: коммит ca54af21](https://github.com/mak777uh/marfagenez/commit/ca54af21a67df265666b7246b1fe279ad4feda7c) | 5/5 | 2026-12-21 |
| [GitHub: docs/QUEUE.md](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/QUEUE.md) | 5/5 | 2026-12-21 |
| [GitHub: docs/MATH-CONTOUR-001.md](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-CONTOUR-001.md) | 5/5 | 2026-12-21 |
| [GitHub: checks/resource_margin.py](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/checks/resource_margin.py) | 5/5 | 2026-12-21 |
| [GitHub: checks/closure_separation.py](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/checks/closure_separation.py) | 5/5 | 2026-12-21 |
| [GitHub: MATH-PILOT-01-RESOURCE-MARGIN.md](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-PILOT-01-RESOURCE-MARGIN.md) | 5/5 | 2026-12-21 |
| [GitHub: MATH-PILOT-02-CLOSURE-SEPARATION.md](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/MATH-PILOT-02-CLOSURE-SEPARATION.md) | 5/5 | 2026-12-21 |
| [GitHub: HeredityCeiling.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/HeredityCeiling.lean) | 4/5 | 2026-12-21 |
| [GitHub: RepairEconomy.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/RepairEconomy.lean) | 4/5 | 2026-12-21 |
| [GitHub: LineageBand.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/LineageBand.lean) | 4/5 | 2026-12-21 |
| [GitHub: PriceIdentity.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/PriceIdentity.lean) | 4/5 | 2026-12-21 |
| [GitHub: SelfReference.lean](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/laws/Medium/SelfReference.lean) | 4/5 | 2026-12-21 |
| [GitHub: core/src/lineage.rs](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/core/src/lineage.rs) | 5/5 | 2026-12-21 |
| [GitHub: FORMULA-ROUND2-F-012.md](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/FORMULA-ROUND2-F-012.md) | 5/5 | 2026-12-21 |
| [GitHub: ELEPHANT-LITERATURE.md, L-113](https://github.com/mak777uh/marfagenez/blob/ca54af21a67df265666b7246b1fe279ad4feda7c/docs/ELEPHANT-LITERATURE.md) | 4/5 | 2026-12-21 |
| [Hordijk, Steel, Dittrich: авторский PDF](https://www.worldwidewanderings.net/Publications/closedRAFs.pdf) | 4/5 | 2018 |
| [IOPscience: страница статьи](https://iopscience.iop.org/article/10.1088/1367-2630/aa9fcd) | 3/5 | 2018 |
| [Mistral Docs: Vibe Code Web](https://docs.mistral.ai/vibe/code/web) | 5/5 | - |
| [Mistral Docs: Code Interpreter](https://docs.mistral.ai/vibe/work/web/code-interpreter) | 5/5 | - |
| [Mistral: Pricing](https://mistral.ai/pricing) | 5/5 | - |

**Оговорки к источникам.** Lean-файлы получили 4/5 не потому, что текст ненадёжен, а потому что в этом окружении выполнен семантический разбор без новой Lean-компиляции. У статьи L-113 авторский PDF inspected, но не весь нужный раздел сверено постранично; страница издателя дала inspected search snippets, а её полное автоматическое открытие было недоступно. Поэтому детали Figure 5 остаются частично проверенными до финальной evidence-карточки. Динамические страницы Mistral не показали дату обновления, поэтому в таблице стоит `-`; они прочитаны 21 декабря 2026.

## Где мы на пути к слону

Мы пока не приблизили слона как работающую самоподдерживающуюся систему. Но аудит сделал его карту честнее: перед тем как складывать формулы о ремонте, копировании и наследовании, надо проверить, говорят ли они об одном и том же. Если окажется, что эти куски несовместимы, мы вовремя уйдём от ложного моста. Если адаптеры найдутся, следующий шаг станет проверяемым, а не построенным на совпадении букв.