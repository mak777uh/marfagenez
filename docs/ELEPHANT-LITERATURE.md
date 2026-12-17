# ELEPHANT-LITERATURE.md — что наука уже знает про слона

**Дата основания:** 2026-11-20. **Автор:** цикл 291. **Репозиторий:** `marfagenez`.

**Зачем этот файл.** Здесь копится **всё, что наука уже нашла** о том же, о чём мы спрашиваем в `GOAL.md` §1a: граница,
обмен, участие в формировании собственных условий. Не обзор, не эссе — **реестр утверждений** с источниками, чтобы
следующий агент не открывал заново и не приписывал нам чужого.

---

## 0. Как этим пользоваться (правила, без которых файл сгниёт)

**Три части и их порядок неизменны:**

| часть | что внутри | можно ли дополнять |
|---|---|---|
| **§A Реестр** | записи `L-NNN`: одно утверждение = одна запись | **только добавлять в конец**, ID не переиспользуются |
| **§B Банк формул** | записи `F-NNN`: формула в **наших символах** + перевод | только добавлять |
| **§C Соответствия** | таблица «наше ↔ литература» | переписывается сколько угодно |

**Четыре правила.**

1. **Ничего не переписывается задним числом.** Если утверждение оказалось неверным — не удалять: поле `Статус` →
   `опровергнуто`, и абзац `Поправка` датой.
2. **`Проверено` обязательно и честно.** Три значения: **полный текст** (читал статью), **аннотация** (только
   abstract), **вторые руки** (пришло из чужого обзора, ссылку не открывал). Это главное поле файла: «вторые руки» —
   не источник, а **указатель на источник**.
3. **Цитата, а не пересказ** — где возможно. Если цитаты нет, писать `пересказ`.
4. **Каждая запись заканчивается действием.** Поле `Что меняет` — конкретная правка в нашем репозитории или
   `ничего` (с причиной). Реестр без действий превращается в библиотеку.

**Чего здесь не делать:**

- не спорить с литературой в этом файле (для спора — `docs/ELIMINATED.md` и `FINDING-*`);
- не дублировать `POSITIVE.md` (там **наши** результаты) и `NOT-CLAIMED.md` (там **наши** отказы);
- не складывать сюда «жизнь — это…» без операционального следствия: если из утверждения нельзя вывести неравенство
  или измерение — оно не входит.

---

## A. Реестр утверждений

### L-001 · Накопление повреждения даёт экспоненциальный рост смертности

```json
{
 "L": "L-001",
 "locator": {
  "doi": "10.1371/journal.pone.0233384",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0233384",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/ledberg20-damage-mortality.xml",
  "bytes": 117229,
  "sha256": "4e6df105baca4f79b1cb5cca59f257ea7cf1a2ba2481b083d8c456170dfa2e4e",
  "retrieved_at": "2026-11-28T06:40:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC7272078 BioC full-text XML (Ledberg 2020, PLOS ONE, doi:10.1371/journal.pone.0233384); заголовок и аннотация подтверждают: экспоненциальный рост смертности — generic property модели накопления повреждения"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Exponential increase in mortality with age is a generic property of a simple model system of damage accumulation and death",
  "year": 2020,
  "first_author": "Ledberg"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Ledberg, A. (2020). *Exponential increase in mortality with age is a generic property of a simple model
system of damage accumulation and death.* PLOS ONE 15(6): e0233384.
**Ссылка.** https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0233384 (DOI 10.1371/journal.pone.0233384)
**фрагмент** PMC7272078 BioC XML (papers/ledberg20-damage-mortality.xml, sha256 4e6df105…, 2026-11-28); «generic property of a simple model system of damage accumulation and death» и экспоненциальный рост смертности сверены с abstract/введением.
**Утверждение (пересказ).** В простой модели накопления повреждения с ограниченной починкой **экспоненциальный рост
смертности с возрастом** — генерик-свойство, а не особенность людей.
**Что даёт нам.** Наш §4.12 (`μ = floor + rate·(1−q)^p + λ·damage`) — это **та же рамка**; значит «накопление → смерть»
мы не открываем.
**Чем отличается.** У нас повреждение **не чинится вовсе**, поэтому смертность **линейна** по `D`, а не экспоненциальна
по возрасту. Это **другой режим той же рамки**, и его надо называть.
**Что меняет.** В §8.3 указать: «мы в линейном режиме», и не называть закон Гомпертца нашим.

---

### L-002 · Мёртвое плато — то, что модели накопления воспроизводят плохо

```json
{
 "L": "L-002",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "secondary_only",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": null,
  "via": "none",
  "via_detail": null
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Мёртвое плато — то, что модели накопления воспроизводят плохо",
  "year": 2026,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** критика модели Ledberg в контексте позднего плато смертности (по отзывам 2026-11-20 ссылается на Raz et al.,
*Nature Aging*).
**Ссылка.** нет прямой; **вторые руки** — из отзыва, не проверено.
**Проверено.** **вторые руки.**
**Утверждение (пересказ).** Стандартные модели накопления «insufficiently account for a late-life absence of increased
mortality», то есть **плато смертности** остаётся необъяснённым.
**Что даёт нам.** Наш результат про **корневую расходимость** и порог `h = 1` может закрывать именно этот разрыв:
плато у нас — **решение**, а не постулат.
**Чем отличается.** Ничего не отличается — это **потенциальная ниша** для нашей модели, и её надо проверить на данных.
**Что меняет.** Q-021 и внешний якорь: сравнить наши кривые `S(T)` с плато в реальных данных (см. L-006).

---

### L-003 · Disposable soma: ресурс делится между починкой и потомством, оптимум явно моделируется

```json
{
 "L": "L-003",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://en.wikipedia.org/wiki/Disposable_soma_theory_of_aging",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/wikipedia-disposable-soma.html",
  "bytes": 325317,
  "sha256": "42ba566425dfaa0728ef7c70eedf880d028cd648709edcb59d6dc4dc747db627",
  "retrieved_at": "2026-11-28T08:05:00Z",
  "via": "publisher",
  "via_detail": "en.wikipedia.org/wiki/Disposable_soma_theory_of_aging HTML (снимок страницы); цитата «trade-off between growth, reproduction, and DNA repair maintenance» сверена дословно; вторичный источник — уровень не выше fragment_read"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "article",
    "to": "sections"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Disposable soma theory of aging",
  "year": null,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Kirkwood; формальные модели — см. L-004; обзор — Wikipedia «Disposable soma theory of aging».
**Ссылка.** https://en.wikipedia.org/wiki/Disposable_soma_theory_of_aging
**фрагмент** papers/wikipedia-disposable-soma.html (Wikipedia, sha256 42ba5664…, 2026-11-28); «organisms age due to an evolutionary trade-off between growth, reproduction, and DNA repair maintenance» сверено дословно; источник вторичный — первичная литература Kirkwood остаётся за L-004.
**Утверждение (цитата из обзора).** «organisms age due to an evolutionary **trade-off between growth, reproduction,
and DNA repair maintenance**».
**Что даёт нам.** Наш §4.13 (запас против целости) — **та же постановка в другой валюте**.
**Чем отличается.** Второе назначение у нас — **запас**, а не потомство; потомства в нашей модели нет.
**Что меняет.** В §4.13 писать «версия disposable soma», а не «наш выбор».

---

### L-004 · Оптимальная доля и закон Гомпертца выводятся вместе

```json
{
 "L": "L-004",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "https://openalex.org/W2325711645",
  "pmid": null,
  "url": "https://academic.oup.com/evolut/article/49/6/1055/6870614",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-12-07T11:15:08Z",
  "via": "openalex",
  "via_detail": "OpenAlex W2325711645: Abrams & Ludwig 1995, Evolution 49(6):1055-1066, doi:10.1111/j.1558-5646.1995.tb04433.x; заголовок/авторы верифицированы 2026-12-06, аннотация — abstract_inverted_index (sha256 в access); прежняя legacy-запись была URL-only без даты чтения"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "2cac2b7805eaf728d6800fd38dc351bc704057ffbfa84fff5ab8120fbaa224c9",
 "bibliographic": {
  "title": "Optimality theory, Gompertz’ law, and the disposable soma theory of senescence",
  "year": 1995,
  "first_author": "Abrams & Ludwig"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Abrams & Ludwig (1995). *Optimality theory, Gompertz' law, and the disposable soma theory of senescence.*
Evolution 49(6): 1055.
**Ссылка.** https://academic.oup.com/evolut/article/49/6/1055/6870614 (**403 при попытке открыть**).
**Проверено.** **вторые руки** (аннотация в поиске).
**Утверждение (пересказ).** Динамическое программирование даёт **оптимальное соотношение** между репродукцией,
отведением энергии на починку и смертностью, и из этого выходит **закон Гомпертца**.
**Что даёт нам.** «Распределение ресурса → закон смертности» — программа **1995 года**. Наша §4.13 + §4.12 — её
частный случай.
**Чем отличается.** У нас нет потомства; у них вывод смертности из стратегии, у нас — из бюджета.
**Что меняет.** §8.3: назвать эту программу предшественником; не заявлять новизну связки.

---

### L-005 · Порог доли удержания повреждения известен

```json
{
 "L": "L-005",
 "locator": {
  "doi": "10.1371/journal.pgen.1001076",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://journals.plos.org/plosgenetics/article?id=10.1371/journal.pgen.1001076",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/chao10-damage-load.xml",
  "bytes": 71241,
  "sha256": "c3415b4c9b29e3d7e0d55b6993ee146eaa586ada6b4eafa31059e773855b93af",
  "retrieved_at": "2026-11-28T06:40:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC2928801 BioC full-text XML (Chao 2010, PLOS Genetics, doi:10.1371/journal.pgen.1001076); цитата про immortality ниже порога damage rate сверена дословно с abstract"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "A Model for Damage Load and Its Implications for the Evolution of Bacterial Aging",
  "year": 2010,
  "first_author": "Chao"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Chao, L. (2010). *A model for damage load and its implications for the evolution of bacterial aging.*
PLOS Genetics 6(8): e1001076.
**Ссылка.** https://journals.plos.org/plosgenetics/article?id=10.1371/journal.pgen.1001076
**фрагмент** PMC2928801 BioC XML (papers/chao10-damage-load.xml, sha256 c3415b4c…, 2026-11-28); «a cell lineage dividing symmetrically is immortal if lifetime damage rates do not exceed a threshold… the lineage becomes mortal» сверено дословно с abstract.
**Утверждение (цитата).** «a cell lineage dividing symmetrically is **immortal if lifetime damage rates do not exceed a
threshold**… the lineage **becomes mortal**».
**Что даёт нам.** Это **тот же порог**, что наш `h = 1`: ниже — плато, выше — рост.
**Чем отличается.** У нас `h` — доля повреждения, передаваемая потомку, и порог падает **ровно на 1**, потому что
починки нет вовсе.
**Что меняет.** Снять заявку «порог найден нами». Остаётся **форма расходимости** (см. L-014, F-003) — единственный
кандидат на своё.

---

### L-006 · Все кривые выживания — растяжения одной

```json
{
 "L": "L-006",
 "locator": {
  "doi": "10.1038/nature16550",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://www.nature.com/articles/nature16550",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/stroustrup16-nature16550.pdf",
  "bytes": 1892642,
  "sha256": "6b16e76081d97e4ffc5ca42bb59c2660bf62f3f894d0904108f309707fe8fdde",
  "retrieved_at": "2026-11-27T08:55:00Z",
  "via": "pmc-author-manuscript",
  "via_detail": "author manuscript PDF (UNC Carolina Digital Repository, PMCID PMC4828198), 28 стр., текстовый слой; цитаты верифицированы"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1",
    "to": "28",
    "note": "manuscript incl. supp."
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "The temporal scaling of Caenorhabditis elegans ageing",
  "year": 2016,
  "first_author": "Stroustrup et al."
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Stroustrup et al. (2016). *The temporal scaling of Caenorhabditis elegans ageing.* Nature 530, 103–107.
**Ссылка.** **вторые руки** — из отзыва 2026-11-20; ссылку не открывал.
**Проверено.** **полный текст** papers/stroustrup16-nature16550.pdf (author manuscript, PMCID PMC4828198, sha256 6b16e760…), 2026-11-27; «all alter lifespan distributions by an apparent stretching or shrinking of time», «a single effective rate constant of ageing, k_r», «transiently alter k_r … a permanent effect on remaining lifespan» — сверено с текстом.
**Утверждение (по полному тексту).** Кривые выживания при разных вмешательствах совпадают после растяжения времени — то есть
старение масштабируется.
**Что даёт нам.** Внешний якорь для «жизнь как скорость»: если у нас `S(T)` тоже масштабируется, это **одно** число
сравнения с реальными данными.
**Что меняет.** Эксперимент: построить `S(T)` при разных `λδ` и проверить масштабирование.

---

### L-007 · Страховка сдвигает оптимум с пика на пологий склон

```json
{
 "L": "L-007",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC6590291/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/haaland19-insurance.xml",
  "bytes": 81281,
  "sha256": "8fad20679652e0628351b409bada71d0bdceead0bdd1f2418ce6bfe7418b7e3b",
  "retrieved_at": "2026-11-28T05:39:04Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC6590291 BioC full-text XML (Haaland, Wright, Tufto & Ratikainen 2019, Evolution, doi:10.1111/evo.13659); цитата про сдвиг оптимума при insurance сверена дословно; остальные источники записи — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Страховка сдвигает оптимум с пика на пологий склон",
  "year": 2019,
  "first_author": "Haaland"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Haaland, Wright, Tufto, Ratikainen (2019). *Short-term insurance versus long-term bet-hedging strategies as
adaptations to variable environments.* Evolution 73(2): 145–157.
**Ссылка.** https://pmc.ncbi.nlm.nih.gov/articles/PMC6590291/
**Проверено.** **фрагмент** PMC6590291 BioC XML (papers/haaland19-insurance.xml, sha256 8fad2067…, 2026-11-28); цитата «insurance causes the optimal phenotype to shift…» найдена в тексте дословно.
**Утверждение (цитата).** «insurance causes the optimal phenotype to **shift from the peak to down the less steeply
decreasing side** of the fitness function». Пример там же: птица **запасает жир**, когда температура изменчивее.
**Что даёт нам.** Наш сдвиг оптимума при засухе (§4.13) — **описанный эффект обрыва**, а не наше открытие.
**Чем отличается.** Только числа: у нас оптимальная доля 0.75 и ширина полосы 3–10 %.
**Что меняет.** §4.13: назвать insurance/cliff-edge; добавить сравнение с их мультипликативным критерием (Q-019).

---

### L-008 · Bet-hedging и банк семян

```json
{
 "L": "L-008",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1111/j.1469-185X.2012.00225.x",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/starrfelt12-biolrev.pdf",
  "bytes": 838684,
  "sha256": "623025f8f036624b5e9677fc397789161eefac20d42c74608f738ae252c8bde2",
  "retrieved_at": "2026-11-27T09:00:00Z",
  "via": "publisher-pdf",
  "via_detail": "тот же артефакт, что L-038 (Starrfelt & Kokko 2012, Biol Rev 87:742-755); DOI канонически у L-038; обзор прямо разбирает Cohen 1966 (germination strategies), Seger & Brockmann 1987, Philippi & Seger 1989 — первичные классические работы остаются вторыми руками через обзор"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "bet-hedging-review",
    "to": "seed-bank-passage"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Bet-hedging и банк семян",
  "year": 1966,
  "first_author": "Cohen"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Cohen (1966); Seger & Brockmann (1987); Philippi & Seger (1989); Starrfelt & Kokko (2012); Evans & Dennehy
(2005) — «germ banking».
**Ссылка.** **вторые руки** — из отзывов 2026-11-20.
**Проверено.** **фрагмент** papers/starrfelt12-biolrev.pdf (Starrfelt & Kokko 2012, sha256 623025f8…), 2026-11-27; Cohen 1966/Seger-Brockmann 1987/Philippi-Seger 1989 разобраны в обзоре — первоисточники вторые руки.

**Утверждение (по обзору Starrfelt & Kokko 2012; классика — пересказ).** При **мультипликативном** критерии приспособленности и стохастической среде оптимум —
диверсификация или «банк» покоящихся единиц; банк семян — bet-hedging против катастроф.
**Что даёт нам.** Наша «полоса» может быть описана либо как **insurance** (L-007), либо как **банк** — это разные
формализмы с разными предсказаниями.
**Что меняет.** Q-019: если критерий у нас аддитивный — называть полосу «эффект обрыва», а не bet-hedging.

---

### L-009 · Насыщаемое удаление и порог: прямой аналог

```json
{
 "L": "L-009",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/karin19-nc.xml",
  "bytes": 115999,
  "sha256": "a33bc0fbb13fcf365f0c0271350f6183de66c00404bec34df3568f3ec2c710f9",
  "retrieved_at": "2026-11-27T10:15:00Z",
  "via": "europepmc-oa-fulltext",
  "via_detail": "Nat Commun 10:5495, PMC6889273 fullTextXML; SnC turnover замедляется с возрастом (период полураспада дни→недели), κ = halfway saturation point for removal, пороговая смерть при флуктуациях SnC воспроизводит Гомпертца — сверено по полному тексту"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [{"type": "article", "from": "1", "to": "full"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Насыщаемое удаление и порог: прямой аналог",
  "year": 2019,
  "first_author": "Karin"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Karin, Agrawal, Alon (2019), Nature Communications — о насыщаемом удалении сенесцентных клеток.
**Ссылка.** **вторые руки** — из отзыва 2026-11-20; **высший приоритет проверки**.
**Проверено.** **полный текст**: Karin, Agrawal, Porat, Krizhanovsky & Alon, «Senescent cell turnover slows with age providing an explanation for the Gompertz law», Nat Commun 10:5495 (2019), papers/karin19-nc.xml (PMC6889273), 2026-11-27; removal rate SnC замедляется с возрастом, κ — точка насыщения удаления, пороговая смерть при флуктуациях — сверено по полному тексту.
**Утверждение (пересказ).** Удаление повреждения насыщается, и из этого следует порог между «держит» и «накапливает».
**Что даёт нам.** **Прямой аналог нашего `h = 1`**; если у них есть формула расходимости у порога — наш последний
кандидат на новизну исчезает.
**Что меняет.** До чтения этой работы **не заявлять** ничего о новизне порога.

---

### L-010 · Теория надёжности: отказ как выброс нагрузки

```json
{
 "L": "L-010",
 "locator": {
  "doi": "10.1159/000369011",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1159/000369011",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/gavrilov14-gerontology-pmc4475490.xml",
  "bytes": 80772,
  "sha256": "2f37ac4e0bc2952bce7bf8388035dcab7165dd5f91bae252acb4879e24de102e",
  "retrieved_at": "2026-11-27T21:00:00Z",
  "via": "ncbi-efetch-pmc",
  "via_detail": "Gavrilov & Gavrilova, Gerontology 61:364-371 (2015), PMC4475490, DOI 10.1159/000369011; обзор их reliability theory: избыточность/резервы, exhaustion redundancy → mortality leveling-off, Gompertz force of mortality — сверено по полному тексту; первичные работы 1991/2001 остаются вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "article",
    "from": "1",
    "to": "full"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "New Developments in the Biodemography of Aging and Longevity",
  "year": 2014,
  "first_author": "Gavrilov & Gavrilova"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Gavrilov & Gavrilova (1991, 2001) — надёжностная (reliability) теория старения.
**Ссылка.** **вторые руки** — из отзывов.
**Проверено.** **полный текст**: Gavrilov & Gavrilova, «New Developments in the Biodemography of Aging and Longevity», Gerontology 61:364 (2015), papers/gavrilov14-gerontology-pmc4475490.xml (PMC4475490), 2026-11-27; reliability theory: отказ как выброс нагрузки на избыточность, exhaustion redundancy → leveling-off — сверено по их же обзору; первичные 1991/2001 — вторые руки.
**Утверждение (пересказ).** Организм — система с отказами; смертность растёт как вероятность выхода нагрузки за
предел; даёт Гомпертц и объясняет плато.
**Что даёт нам.** **Язык**, которого нам не хватает: `μ` — интенсивность отказов, `q` — запас прочности, `D` — износ.
Их аппарат старше и строже нашего.
**Что меняет.** В §4.12 перейти на термины надёжности («время до отказа», «интенсивность отказов»).

---

### L-011 · Frailty и vitality: две системы с равным состоянием не равны

```json
{
 "L": "L-011",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": "510638",
  "url": "https://pubmed.ncbi.nlm.nih.gov/510638/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/vaupel79-frailty-mortality.pdf",
  "bytes": 246882,
  "sha256": "cfae6ebce0450c98731ca6a059fc53390376fa5da4b7ae8732cf038eafcdd184",
  "retrieved_at": "2026-11-28T13:05:00Z",
  "via": "author-site-pdf",
  "via_detail": "скан Vaupel, Manton & Stallard 1979, Demography 16:439-454 (PMID 510638, doi:10.2307/2061224) с сайта первого автора user.demogr.mpg.de/jwv/pdf/ (идентичен копии ressources-actuarielles.net ISFA); Duke ePDF за JS-challenge, JSTOR платный. PDF — скан без текстового слоя, OCR rapidocr по 16 стр.; аннотация и раздел Results сверены дословно: «standard methods overestimate current life expectancy ... while underestimating rates of individual aging», «overestimation becomes more significant as heterogeneity increases»; вторая половина записи (Li & Anderson, vitality) остаётся вторыми руками"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "results (Tables 1-3)"
   }
  ]
 },
 "abstract_sha256": "145400b20a3a1624b8c3e5d4bd4de6e6426f9d44745653e839e42cb5188a162c",
 "bibliographic": {
  "title": "Frailty и vitality: две системы с равным состоянием не равны",
  "year": 1979,
  "first_author": "Vaupel"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Vaupel, Manton, Stallard (1979) — frailty; Li & Anderson — vitality.
**Ссылка.** **вторые руки.**
**Проверено.** **фрагмент** скан с сайта Vaupel (papers/vaupel79-frailty-mortality.pdf, sha256 cfae6ebc…, OCR rapidocr, 2026-11-28); «standard methods overestimate current life expectancy … underestimating rates of individual aging», «overestimation becomes more significant as heterogeneity increases» — сверено дословно; vitality (Li & Anderson) — вторые руки.

**Утверждение (по аннотации Vaupel-Manton-Stallard 1979; vitality — пересказ).** Скрытая гетерогенность frailty меняет динамику смертности: стандартные таблицы переоценивают ожидаемую продолжительность жизни и недооценивают индивидуальное старение; лица с равным возрастом неравны по скрытой переменной.
**Что даёт нам.** Наш результат «339 / 258 / 128 при равной целости» (§4.12) — **это ровно frailty**.
**Чем отличается.** У них скрытая переменная — статистический конструкт; у нас — **измеренная** (`damage`), с
уравнением и проверкой.
**Что меняет.** §4.12: назвать это frailty; заявить отличие: **измеримость** истории.

---

### L-012 · DEB: правило κ и приоритет поддержания

```json
{
 "L": "L-012",
 "locator": {
  "doi": "10.1080/23737867.2014.11414482",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1080/23737867.2014.11414482",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/ledder14-deb-lib.pdf",
  "bytes": 823499,
  "sha256": "fdcbd10ec4977254d1650ff155c95d0470509d27c54a66a3c0ab0b492194ed00",
  "retrieved_at": "2026-11-28T05:00:00Z",
  "via": "author-site-pdf",
  "via_detail": "Ledder 2014 «The basic dynamic energy budget model and some implications», Letters in Biomathematics 1:221-233, PDF с gledder1.github.io (13 стр.); прочитаны §model structure/fluxes/maintenance; Kooijman первоисточники (1986/2000/2010) цитируются внутри, прямого чтения нет"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "model-structure",
    "to": "maintenance"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "The Basic Dynamic Energy Budget Model and Some Implications",
  "year": 2014,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Kooijman — Dynamic Energy Budget theory.
**Ссылка.** **вторые руки.**
**Проверено.** **фрагмент** papers/ledder14-deb-lib.pdf (Ledder 2014, sha256 fdcbd10e…), 2026-11-28; Kooijman — цитируемый первоисточник внутри работы.

**Утверждение (по фрагментам Ledder 2014; Kooijman — пересказ внутри).** Мобилизованный из резерва поток J_C делится: доля κ — на соматические нужды (поддержание структуры + рост), остаток — на maturation/reproduction; поддержание — расход на замену потерь метаболизма, пропорционален структуре W; резерв и maturity поддержания не требуют.
**Что даёт нам.** Наш `income − maintenance ≥ Σ u_i·cost_i` — **их бюджетное неравенство** в упрощённом виде.
**Что меняет.** §4.10/§4.11: сослаться на DEB как на общую рамку бюджета.

---

### L-013 · Pirt и поддержание у микробов

```json
{
 "L": "L-013",
 "locator": {
  "doi": "10.1098/rspb.1965.0069",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "https://openalex.org/W2052078471",
  "pmid": "4378482",
  "url": "https://doi.org/10.1098/rspb.1965.0069",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-11-28T05:18:34Z",
  "via": "openalex",
  "via_detail": "OpenAlex abstract_inverted_index, W2052078471; PubMed PMID 4378482 имеет только титул без аннотации — полный текст (Proc R Soc B 1965) недоступен"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "58377eb9288b34600b4ff957c618cd8f475228280bf3e0f638fd20b01d107040",
 "bibliographic": {
  "title": "The maintenance energy of bacteria in growing cultures",
  "year": 1965,
  "first_author": "Pirt"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Pirt (1965) — maintenance energy.
**Ссылка.** https://doi.org/10.1098/rspb.1965.0069 (DOI/PMID верифицированы) **вторые руки.**
**Проверено.** **аннотация** OpenAlex (W2052078471, doi:10.1098/rspb.1965.0069), 2026-11-28; PubMed даёт только титул, полный текст не читался.
**Утверждение (пересказ).** Часть энергии уходит на поддержание, не на рост; есть «коэффициент поддержания».
**Что даёт нам.** Наш `maintenance` — это их член; наша «цена кожи» — его геометрическая версия.
**Что меняет.** В §4.7 указать: `maintenance` — стандартный член, а новое у нас — его зависимость от целости.

---

### L-014 · Две независимые опасности и оптимальный ремонт

```json
{
 "L": "L-014",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "secondary_only",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": null,
  "via": "none",
  "via_detail": null
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Две независимые опасности и оптимальный ремонт",
  "year": 2024,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Gavrilov? нет — **Tomasik et al. (2024), JTB** — «Agelessness is possible under the disposable soma theory but
system complexity makes it unlikely».
**Ссылка.** **вторые руки** — из отзыва 2026-11-20.
**Проверено.** **вторые руки.** ⚠ **2026-11-27, MSG-DEVIN-S7-Q020-1:** «Tomasik et al. (2024), JTB» не существует — Brian Tomasik философ-эссеист, такой статьи нет; цитата «Agelessness is possible...» вероятно пересказ/выдумка. Запись оставлена как есть до решения main: утверждение §4.14 опирается на фантомный источник.
**Утверждение (пересказ отзыва, с цитатой из статьи).** «evolution could select for its complete removal if the
mortality risk it poses is severe enough and its repair does not pose too large of a penalty to reproduction»; при
**нескольких типах повреждения** полное устранение старения редко выгодно.
**Что даёт нам.** Их статический вывод «несколько опасностей → полный ремонт неоптимален» — **наш §4.14**
(сдвиг оптимума `1.0 → 0.8 → 0.6`) в динамике.
**Что меняет.** Q-020: проверить, не является ли наше `c ≤ 1` их пределом `rmax → ∞`.

---

### L-015 · Замкнутость ограничений — возможно, **их** определение нашего критерия

```json
{
 "L": "L-015",
 "locator": {
  "doi": "10.1007/978-94-017-9837-2",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://hal.science/hal-01151449",
  "none": true
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/moreno15-biological-autonomy-intro-hal01151449.pdf",
  "bytes": 509205,
  "sha256": "fa1148aacfc7327e43db7851940e96a26b0dd3d8ba99705ca6db9bb69ebaa070",
  "retrieved_at": "2026-11-27T21:45:00Z",
  "via": "hal-author-deposit",
  "via_detail": "Moreno & Mossio, Biological Autonomy (Springer 2015), HAL hal-01151449 — только глава Introduction (53 стр.), не вся книга; closure of constraints, self-maintenance, autonomy definitions — сверено; Mossio-Saborido-Moreno 2009 и остальные главы — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "chapter",
    "from": "Introduction",
    "to": "Introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Biological Autonomy",
  "year": 2015,
  "first_author": "Moreno & Mossio"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Moreno & Mossio (2015) *Biological Autonomy*; Mossio, Saborido & Moreno (2009); Montévil & Mossio (2015).
**Ссылка.** **вторые руки** — из отзыва 2026-11-20.
**Проверено.** **фрагмент**: Moreno & Mossio, «Biological Autonomy», Springer 2015, HAL hal-01151449 — глава Introduction, papers/moreno15-biological-autonomy-intro-hal01151449.pdf (sha256 fa1148aa…), 2026-11-27; «closure of constraints» как явное определение самоопределения, organization = closed and functional — сверено; книга прочитана только по введению. Mossio, Saborido & Moreno 2009 — вторые руки.
**Утверждение (пересказ).** Живое — система, части которой **поддерживают ограничения**, делающие возможным
существование целого; организация = **замкнутость ограничений**.
**Что даёт нам.** Наш критерий «участие в формировании условий собственного существования» (`GOAL.md` §1a) может быть
**дословно их определением**. Это самый серьёзный риск для заявки на новизну.
**Что меняет.** **До любых заявлений** сверить §9.1 с их формализмом; если совпадает — писать «наша модель — рабочая
реализация их критерия, и вот измеренные числа».

---

### L-016 · Химотон: три подсистемы и требование замкнутости

```json
{
 "L": "L-016",
 "locator": {
  "doi": "10.1093/acprof:oso/9780198507260.003.0004",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "https://openalex.org/W2476679662",
  "pmid": null,
  "url": "https://doi.org/10.1093/acprof:oso/9780198507260.003.0004",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-11-28T05:15:33Z",
  "via": "openalex",
  "via_detail": "OpenAlex abstract_inverted_index, W2476679662 (Szathmáry 2003, глава в The Major Transitions in Evolution); оригинал Gánti 1975/2003 недоступен — уровень аннотации, не первоисточника; правка 2026-12-06: первый (и единственный) автор главы по OpenAlex W2476679662 — Eörs Szathmáry, глава О работе Gánti, им не написана; источник по OpenAlex — Oxford University Press eBooks, 2003"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "6d29472c384e934b26f93ba9227eab933d413369a66c8ebbc0c4af242e836b5a",
 "bibliographic": {
  "title": "The biological significance of Gánti’s work in 1971 and today",
  "year": 2003,
  "first_author": "Szathmáry"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Gánti (1975, 2003).
**Ссылка.** **вторые руки.**
**Проверено.** **аннотация** OpenAlex (Szathmáry 2003 о работе Gánti, doi:10.1093/acprof:oso/9780198507260.003.0004), 2026-11-28; текст Gánti не читался — цикл метаболизма+шаблон подтверждён аннотацией, третий компонент (мембрана) остаётся вторыми руками.
**Утверждение (пересказ).** Минимальная живая единица — **три** подсистемы (мембрана, метаболизм, информация),
связанные в цикл; каждая производится системой.
**Что даёт нам.** Это ровно наш **потолок 3**: «две независимые величины и обмен». У Ганти — три и с требованием
самопроизводства.
**Что меняет.** В `MODEL-CEILINGS.md` добавить: третий потолок имеет **готовую постановку** (химотон), и наша задача —
не изобрести, а **измерить**.

---

### L-017 · Индивидуальность как передача информации

```json
{
 "L": "L-017",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/krakauer20-iti.xml",
  "bytes": 417896,
  "sha256": "0c9c2105544f69e357141d367789b53fb6e7519db5a6fc49779f4ff84a142020",
  "retrieved_at": "2026-11-27T10:30:00Z",
  "via": "europepmc-oa-fulltext",
  "via_detail": "Theory Biosci 139:358-368, PMC7244620 fullTextXML; individuals = aggregates preserving measure of temporal information; unique/shared/complementary information decomposition — сверено по полному тексту"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "article",
    "from": "1",
    "to": "full"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Индивидуальность как передача информации",
  "year": 2020,
  "first_author": "Krakauer et al."
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Krakauer et al. (2020) — information theory of individuality (ITI).
**Ссылка.** **вторые руки.**
**Проверено.** **полный текст**: Krakauer, Bertschinger, Olbrich, Flack & Ay, «The information theory of individuality», Theory Biosci 139:358 (2020), papers/krakauer20-iti.xml (PMC7244620, DOI 10.1007/s12064-020-00313-7), 2026-11-27; индивидуум = агрегат, сохраняющий меру темпоральной информации; разложение unique/shared/complementary information — сверено.
**Утверждение (пересказ).** Индивидуальность — это **мера** (передача информации от частей к целому), а не
философский статус.
**Что даёт нам.** Готовый **операциональный** способ мерить «слона» по временным рядам, не зная, какая переменная —
кожа.
**Что меняет.** Эксперимент «чужой учёный»: применить их меру к нашим рядам и к неживым контролям.

---

### L-018 · Кожа как Markov blanket — и критика этой аналогии

```json
{
 "L": "L-018",
 "locator": {
  "doi": "10.1098/rsif.2013.0475",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1098/rsif.2013.0475",
  "none": true
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/friston13-rsif.xml",
  "bytes": 112821,
  "sha256": "bee295d43165ce23f90e76441cfdc40e1a7e18b742f93c2fa0bef3e95674684c",
  "retrieved_at": "2026-11-27T21:15:00Z",
  "via": "ncbi-efetch-pmc",
  "via_detail": "Friston, J R Soc Interface 10:20130475, PMC3730701; Markov blanket как необходимое следствие короткодействующих связей, life = emergent property ergodic random dynamical system with Markov blanket, free-energy minimization — сверено по полному тексту; критика Bruineberg et al. 2022 остаётся вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "article",
    "from": "1",
    "to": "full"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Life as we know it",
  "year": 2013,
  "first_author": "Friston"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Friston (2013) — Markov blankets; критика — Bruineberg et al. (2022).
**Ссылка.** **вторые руки.**
**Проверено.** **полный текст**: Friston, «Life as we know it», J R Soc Interface 10:20130475 (2013), papers/friston13-rsif.xml (PMC3730701, DOI 10.1098/rsif.2013.0475), 2026-11-27; Markov blanket как эмерджентное свойство эргодической системы, homoeostasis/autopoiesis через free-energy — сверено; критика Bruineberg et al. 2022 — вторые руки.
**Утверждение (пересказ).** Граница системы задаётся статистической независимостью внутреннего от внешнего при
условии границы; критика: статистическая граница **не** равна биологической.
**Что даёт нам.** Наша «кожа» — **физическая** граница с ценой. Различие с Friston — готовый аргумент, что мы мерим
**вещь**, а не статистику.
**Что меняет.** §8.x: одно предложение о различии.

---

### L-019 · Автономия как базовая организация

```json
{
 "L": "L-019",
 "locator": {
  "doi": "10.1162/1064546041255584",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "https://openalex.org/W2125999985",
  "pmid": null,
  "url": "https://doi.org/10.1162/1064546041255584",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/ruizmirazo04-basic-autonomy.pdf",
  "bytes": 182819,
  "sha256": "995413cb2786e6cc071f6b7364a8a850aec50ab8b60a37303a763d290fd04683",
  "retrieved_at": "2026-11-28T12:45:00Z",
  "via": "web-pdf",
  "via_detail": "авторская рукопись Ruiz-Mirazo & Moreno, Artificial Life 10(3):235-259 (2004), doi:10.1162/1064546041255584 (MIT Press закрыт, direct.mit.edu за Cloudflare); PDF с reading-list Sussex users.sussex.ac.uk/~inmanh/adsys10/Readings/ (25 стр., штамп c⃝2004 MIT на каждой странице); аннотация и раздел 2 сверены дословно: «the conception of basic autonomy ... as the capacity of a system to manage the flow of matter and energy through it so that it can, at the same time, regulate, modify, and control»"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "section 2 (Origins of Autonomous Systems)"
   }
  ]
 },
 "abstract_sha256": "199eeae1bfa96fc993131bdc900113ea6b6a5c7441f78e9608514594dad8271f",
 "bibliographic": {
  "title": "Basic Autonomy as a Fundamental Step in the Synthesis of Life",
  "year": 2004,
  "first_author": "Ruiz-Mirazo & Moreno"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Ruiz-Mirazo & Moreno (2004, 2012).
**Ссылка.** https://doi.org/10.1007/s11229-011-9874-z ; https://doi.org/10.1162/1064546041255584 (DOI верифицированы по Crossref) **вторые руки.**
**Проверено.** **фрагмент** авторской рукописи Ruiz-Mirazo & Moreno через reading-list Sussex (papers/ruizmirazo04-basic-autonomy.pdf, sha256 995413cb…, 2026-11-28); аннотация и §2 сверены — basic autonomy как способность управлять потоком вещества и энергии, самоподдерживающая динамика (W-C cycle).
**Утверждение (пересказ).** Базовая автономия — способность системы поддерживать себя за счёт обмена с внешней
средой; должна быть **операциональной**.
**Что даёт нам.** Ещё один «готовый критерий», пересекающийся с L-015.
**Что меняет.** Та же сверка, что L-015.

---

### L-020 · Катастрофа ошибок и порог точности

```json
{
 "L": "L-020",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/eigen71.pdf",
  "bytes": 7655752,
  "sha256": "f51e8a9954652dc5166daad53acab986b3c8836697ff5f5004d972a927086e53",
  "retrieved_at": "2026-11-27T09:40:00Z",
  "via": "evolocus-pdf",
  "via_detail": "Eigen1971.pdf (59 стр.), прочитаны §I-II + фрагменты IV-VI; error copies/master copy/threshold — сверено"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "section", "from": "§I-II"}, {"type": "section", "from": "§IV-VI (фрагменты)"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Катастрофа ошибок и порог точности",
  "year": 1971,
  "first_author": "Eigen"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Eigen (1971) — quasispecies и `Q_crit`; Orgel (1963); Kowald & Kirkwood (1994).
**Ссылка.** **вторые руки.**
**Проверено.** **фрагмент первоисточника**: Eigen 1971 (Naturwissenschaften 58:465-523, англ. перевод, papers/eigen71.pdf, sha256 f51e8a99…), 2026-11-27; прочитаны §I–II и фрагменты §IV–VI — «master copy and its (reproducible) comet tail of error copies», «A minimum threshold of accuracy … is required in order to preserve the information of the selected state», sliding selfadjusting threshold — сверено с текстом. Полный разбор σq^ν-формул — не выполнен (математика OCR-шумная).
**Утверждение (пересказ).** Есть **порог точности копирования**, ниже которого наследственная информация не
удерживается; для смертности — возможность вывести угасание из **повреждения аппарата починки**.
**Что даёт нам.** Формальный аналог нашего `h = 1`: нелинейность порога из-за обратной связи; и путь закрыть Q-021.
**Что меняет.** Q-021: ввести «повреждение починки» и проверить, выйдет ли экспоненциальная смертность.

---

### L-021 · Минимальная клетка: ограничение кинетическое, а не энергетическое

```json
{
 "L": "L-021",
 "locator": {
  "doi": "10.1371/journal.pcbi.1000872",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1000872",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/piedrafita10-self-maintaining.xml",
  "bytes": 61959,
  "sha256": "8babfe1b4c5c7cba308a7c264d800380ba4b993f59b39f9314cdd53f5921122d",
  "retrieved_at": "2026-11-28T06:40:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC2916848 BioC full-text XML (Piedrafita et al. 2010, PLOS Comput Biol, doi:10.1371/journal.pcbi.1000872); (M,R)-система с автокатализом и бистабильностью подтверждена по abstract/author summary; Piedrafita 2012 и WCM syn3A (Agmon 2020) — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "author summary"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "A Simple Self-Maintaining Metabolic System: Robustness, Autocatalysis, Bistability",
  "year": 2010,
  "first_author": "Piedrafita et al."
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Piedrafita et al. (2010), PLOS Comput Biol; Piedrafita et al. (2012); Agmon (2020) — WCM syn3A.
**Ссылка.** https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1000872 ;
https://www.cell.com/cell/fulltext/S0092-8674(21)01488-4
**фрагмент** PMC2916848 BioC XML (papers/piedrafita10-self-maintaining.xml, sha256 8babfe1b…, 2026-11-28); «self-maintaining metabolic system… autocatalysis, bistability» подтверждено по abstract/author summary; вторая половина записи (WCM syn3A, кинетическое ограничение) — вторые руки.
**Утверждение (пересказ).** Самоподдерживающаяся метаболическая система с автокатализом и бистабильностью; коллапс —
переход в тривиальное состояние; в минимальной клетке ограничение — **скорость синтеза**, а не бюджет.
**Что даёт нам.** Наш закон цены — **энергетический бюджет**, а не кинетика. Это надо писать явно, иначе нас прочтут
как «закон минимальной клетки».
**Что меняет.** §4.11: одна строка о типе ограничения.

---

### L-022 · Несовместимость с disposable soma — сигнал, а не баг

```json
{
 "L": "L-022",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "secondary_only",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": null,
  "via": "none",
  "via_detail": null
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Несовместимость с disposable soma — сигнал, а не баг",
  "year": 2026,
  "first_author": "обзор"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** обзор 2026-11-20 (не статья).
**Ссылка.** нет.
**Проверено.** **вторые руки** (и это **не** источник, а гипотеза).
**Утверждение (пересказ).** Если при `c ≤ 1` кожа поддерживается без затрат, то в нашей модели **старение не
обязательно**, тогда как disposable soma утверждает оптимальность конечного ремонта.
**Что даёт нам.** Либо наше `c ≤ 1` — **предельный режим** их модели (тогда мы не альтернатива), либо у нас
**действительно другой класс** (тогда это сильное утверждение).
**Что меняет.** Q-020 — решить до любых заявлений.



### L-023 · Модель Chao, восстановленная по тексту: порог `Πλ = 1/6`, и это **складка**

```json
{
 "L": "L-023",
 "locator": {
  "doi": "10.1371/journal.pgen.1001076",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1371/journal.pgen.1001076",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/chao10-plosgenet.pdf",
  "bytes": 344646,
  "sha256": "28a06c1eef3c6e33f22a8a6dc71e942ebf26fe7d4a283d47a027456b305402f9",
  "retrieved_at": "2026-11-27T08:45:00Z",
  "via": "publisher-pdf",
  "via_detail": "journals.plos.org printable PDF (PLoS Genetics 6(8):e1001076), 10 стр., текстовый слой; цитаты верифицированы как подстроки"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1",
    "to": "10"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "A Model for Damage Load and Its Implications for the Evolution of Bacterial Aging",
  "year": 2010,
  "first_author": "Chao"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null,
 "duplicate_of": "L-005"
}
```



**Кто.** Chao, L. (2010). PLOS Genetics 6(8): e1001076. Реконструкция — внешнее ревью 2026-11-20 (второй документ),
с сверкой по двум опубликованным числам.
**Ссылка.** https://doi.org/10.1371/journal.pgen.1001076 ; полный текст https://pmc.ncbi.nlm.nih.gov/articles/PMC2928801/
**Проверено.** **полный текст** papers/chao10-plosgenet.pdf (PLoS printable PDF, sha256 28a06c1e…), 2026-11-27; ключевые места сверены с текстом: «If Pl.1/6, the doubling time of a lineage never attains an equilibrium and it increases over generations until it is infinitely long», «At the threshold of Pl = 1/6…», условия вещественности равновесий (ур. 9a/9b) — согласуется со складкой из реконструкции.
**Утверждение (по полному тексту).** У Чао асимметрия деления `a`; порог — **складка** (saddle-node); груз
повреждения в пороге **конечен**; обратный корень расходится у **производной** и у **времени до сенесценции**;
асимметрия **сдвигает** порог в диапазон `[1/6, 1/2]`.
**Что даёт нам.** **Огромное.** Это снимает наш последний кандидат на новизну: `√` у порога — **универсальный масштаб
складки**, известный вне биологии.
**Чем отличается.** У нас порог стоит на `h = 1` — это **не** `Πλ`; без явного перевода переменных сравнение
**недействительно**.
**Что меняет.** `FINDING-316`: заявку на новизну `√` снять. Новое содержание — **тип перехода**, не масштаб (L-024).

---

### L-024 · Смертность как канал удаления превращает складку в непрерывную расходимость

```json
{
 "L": "L-024",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "secondary_only",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": null,
  "via": "none",
  "via_detail": null
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Смертность как канал удаления превращает складку в непрерывную расходимость",
  "year": 2026,
  "first_author": "внешнее ревью"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** внешнее ревью 2026-11-20 (утверждение о нашем результате, не цитата из статьи).
**Проверено.** **вторые руки.**
**Утверждение (цитата ревью).** «смертность как канал удаления повреждения превращает складку в непрерывную
расходимость с показателем 1/2… формулировка „повреждение останавливает само себя“ — не ваша (она у Chao буквально),
ваша — **тип перехода**».
**Что даёт нам.** Правильную формулировку нашего вклада: не «порог» и не «корень», а **переход от складки к
непрерывной расходимости**, потому что у нас повреждение уходит через смерть, а не через деление.
**Что меняет.** §4.12: переписать акцент; `POSITIVE.md` §8.3: строку про `√` заменить на эту.

---

### L-025 · Замыкание ограничений: структура, а не баланс

```json
{
 "L": "L-025",
 "locator": {
  "doi": "10.1016/j.jtbi.2015.02.029",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2107475155",
  "pmid": "25752259",
  "url": "https://doi.org/10.1016/j.jtbi.2015.02.029",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/montevil15-closure-constraints.pdf",
  "bytes": 691117,
  "sha256": "db728480eee0a144b43140508b9e1976b15be2018919b5a643e600e5c5b0abda",
  "retrieved_at": "2026-11-28T07:21:00Z",
  "via": "repository",
  "via_detail": "HAL author deposit hal-01192916 (Montévil & Mossio 2015, JTB 372:179-191, doi:10.1016/j.jtbi.2015.02.029), файл получен через web.archive.org snapshot 20240513 (hal.science отдаёт 403); «constraints realise closure, i.e. mutual dependence» — дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": "2875e9cc69fc532b616922ab01f3ee14eeb2b0e61bea88418d089064222d3c0f",
 "bibliographic": {
  "title": "Biological organisation as closure of constraints",
  "year": 2015,
  "first_author": "Montévil & Mossio"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null,
 "duplicate_of": "L-094"
}
```



**Кто.** Montévil & Mossio (2015), JTB 372:179–191; Mossio, Saborido & Moreno (2009).
**Проверено.** **фрагмент**: HAL-депозит hal-01192916 (авторская версия JTB 2015), papers/montevil15-closure-constraints.pdf через Wayback, 2026-11-28; «constraints realise closure, i.e. mutual dependence such that they both depend on and contribute to maintaining each other» — дословно; прочитаны аннотация и разделы про closure/границы. Дубль L-094 — та же работа.

**Утверждение (по аннотации Montévil, Mossio & Longo 2015 — общий абстракт с L-094; Mossio-Saborido-Moreno 2009 — вторые руки).** Биологическая организация — замыкание ограничений: причинная сеть взаимно поддерживающих ограничений, где каждое ограничение зависит хотя бы от одного другого и хотя бы одно другое зависит от него; замыкание ≠ баланс потоков.
**Что даёт нам.** Прямой аналог нашего §4.10 — но **структурный тест** (граф зависимостей), а не неравенство.
**Что меняет.** Добавить в модель **граф зависимостей** как отдельный объект; проверить нашему «порядку смерти».

---

### L-026 · Химические организации: формальное замыкание множеств

```json
{
 "L": "L-026",
 "locator": {
  "doi": null,
  "arxiv": "q-bio/0501016",
  "arxiv_version": "v1",
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/q-bio/0501016",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/dittrich07-bmb-arxiv-qbio0501016.pdf",
  "bytes": 192340,
  "sha256": "729aafad73a495e7dbd8f9b3ef7a18e55b103d80cce60abd44e7f0fcfb629391",
  "retrieved_at": "2026-11-27T10:45:00Z",
  "via": "arxiv-pdf",
  "via_detail": "arXiv:q-bio/0501016v1 (Bull Math Biol 69:1199-1232, 2007), Dittrich & Speroni di Fenizio, 20 стр., 42k chars; closed/self-maintaining/semi-organization/organization определения, решётка union/intersection организаций — сверено; Kaleta et al. 2008 остаётся вторым руками"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "section", "from": "definitions", "to": "lattice"}, {"type": "page", "from": "4", "to": "5"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Химические организации: формальное замыкание, самоподдержание и масс-поддержание через поток",
  "year": 2007,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Dittrich & Speroni di Fenizio (2007), Bull Math Biol; Kaleta et al. (2008).
**Проверено.** **фрагмент**: Dittrich & Speroni di Fenizio, «Chemical organization theory», Bull Math Biol 69:1199 (2007), arXiv:q-bio/0501016, papers/dittrich07-bmb-arxiv-qbio0501016.pdf (sha256 729aafad…), 2026-11-27; organization = closed + self-maintaining, организации образуют решётку с union/intersection — сверено; «две части как два organization-множества с общим food set» — прямое следствие union-операции. Kaleta et al. 2008 — вторые руки.
**Утверждение (пересказ).** Два уровня членства: **self-maintaining** — множество замкнуто по реакциям и не имеет «внешней» подпитки видов, и **mass-maintaining** — существует вектор потока `v`, дающий `M v ≥ 0` по каждой молекуле (Definition 6); организация есть замкнутое И mass-maintaining (Definition 7). Формальное определение **самоподдерживающегося множества** видов в реакционной сети
(chemical organization): множество замкнуто по реакциям и не имеет «внешней» подпитки своих видов.
**Что даёт нам.** Готовый **комбинаторный** язык для «организации» — без энергии, только структура.
**Различие определений (цикл 1218).** В записи было только КОМБИНАТОРНОЕ самоподдержание, и это неполно.
В тексте артефакта (стр. 4–5) определений два: **Definition 6** — множество mass-maintaining, если существует
вектор потока `v ∈ Rⁿ`, положительный на применимых реакциях, нулевой вне них и дающий `M v ≥ 0` по каждой
молекуле; и **Definition 7** — организация есть множество замкнутое И mass-maintaining. Там же контрпример:
обратимая реакция в проточном реакторе даёт комбинаторно самоподдерживающееся множество, которое не является
mass-maintaining — «обе молекулы распадаются и недостаточно воспроизводятся». Цитаты сверены как подстроки
текстового слоя: «We call such sets mass-maintaining», «there exists a flux vector v ∈ Rn». На это различие
опираются наши `L-FLUX-1` (членство по присутствию шире членства по работе, `docs/FINDING-2051.md`) и
`L-CONSUME-3` (под меткой работы класс сосуществования почти пуст, `docs/FINDING-2052.md`). В артефакте главы
(`papers/cot07-df.pdf`, запись `L-042`) слова «mass-maintaining» в текстовом слое нет вовсе — 0 вхождений
против 24 в препринте, поэтому в графе определение и отсутствовало.
**Что меняет.** Кандидат в механизм третьего потолка: две части как два organization-множества с общим food set.

---

### L-027 · RAF-множества: замыкание есть, универсальной доли нет

```json
{
 "L": "L-027",
 "locator": {
  "doi": "10.3390/e12071733",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.3390/e12071733",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/hordijk10-entropy-e12071733.pdf",
  "bytes": 178795,
  "sha256": "2d3aaa9c0217434b2ca86efd2a7b87d3973c60af5d590ff87b621590328ca10b",
  "retrieved_at": "2026-11-27T09:55:00Z",
  "via": "publisher-pdf",
  "via_detail": "mdpi-res Entropy 12(7):1733 (2010), Hordijk-Hein-Steel review, 10 стр.; RAF-определение, polynomial-time алгоритм — сверено; канонические IJMS-2011/2004 работы остаются частично вторыми руками"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1733",
    "to": "1742"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Autocatalytic Sets and the Origin of Life",
  "year": 2010,
  "first_author": "Hordijk"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Hordijk, Kauffman & Steel (2011), IJMS 12:3085; Mossel & Steel (2005), JTB 233:327–336.
**Проверено.** **фрагмент**: Hordijk-Hein-Steel, «Autocatalytic Sets and the Origin of Life», Entropy 12:1733-1742 (2010), papers/hordijk10-entropy-e12071733.pdf (sha256 2d3aaa9c…), 2026-11-27; RAF = RA (каждая реакция катализируется членом множества) + F (реагенты из food set), polynomial-time алгоритм — сверено. Каноническая IJMS 12:3085 (Hordijk-Kauffman-Steel 2011) и Mossel-Steel 2005 — вторые руки.
**Утверждение (пересказ).** RAF определимо формально (каждая реакция катализируется членом множества; все реагенты
строятся из food set), но **универсальной доли** реакций, необходимой для замыкания, нет.
**Что меняет.** Убрать из плана ожидание «доля реакций»; вместо неё — **порог по вероятности** и размер food set.

---

### L-028 · Viability: выживание — множество траекторий, а не мгновенный порог

```json
{
 "L": "L-028",
 "locator": {
  "doi": null,
  "arxiv": "0906.3506",
  "arxiv_version": "v1",
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/0906.3506",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/viability09-ecosystem-arxiv0906.3506.pdf",
  "bytes": 442289,
  "sha256": "2d8f955d6bd1e1faafd9304e230e11ca73d501b6f761ce1bd17bdcad9ca7786d",
  "retrieved_at": "2026-11-27T23:30:00Z",
  "via": "arxiv-pdf",
  "via_detail": "Ocaña Anaya, De Lara, Oliveros-Ramos & Tam, «Viability Kernel for Ecosystem Management Models», arXiv:0906.3506 (19 стр.); прочитаны §1-2 (определение V(f,D), viability domain, алгоритм Vk); Aubin 1991 и Saint-Pierre 1994 — цитируются внутри как первоисточники, Maidens 2013 не читался"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "sec1-intro",
    "to": "sec2-discrete-time-viability"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Viability: выживание — множество траекторий, а не мгновенный порог",
  "year": 1991,
  "first_author": "Aubin"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Aubin (1991); Saint-Pierre (1994); Maidens et al. (2013), Automatica.
**Проверено.** **фрагмент** papers/viability09-ecosystem-arxiv0906.3506.pdf (arXiv 0906.3506, sha256 2d8f955d…), 2026-11-27; Aubin 1991/Saint-Pierre 1994 — цитируемые первоисточники внутри работы, Maidens 2013 — вторые руки.

**Утверждение (по фрагментам arXiv:0906.3506; Aubin/Saint-Pierre — цитируемые первоисточники).** Viability kernel V(f,D) — множество начальных состояний, из которых существует управление, удерживающее систему в допустимом множестве D для всех t∈N; равно объединению/наибольшему viability domain; вычисляется убывающей последовательностью Vk (условия сходимости — Saint-Pierre 1994).
**Что даёт нам.** Наш `q_min` — мгновенный порог; viability — **допуск на будущее**. Это готовый ответ на
«допуск вместо точки» (§4.13): полоса — **сечение viability kernel**.
**Что меняет.** Проверить, является ли наша полоса проекцией viability kernel; если да — назвать её так.

---

### L-029 · Порог ошибок Эйгена: точность против длины

```json
{
 "L": "L-029",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/eigen71.pdf",
  "bytes": 7655752,
  "sha256": "f51e8a9954652dc5166daad53acab986b3c8836697ff5f5004d972a927086e53",
  "retrieved_at": "2026-11-27T09:40:00Z",
  "via": "evolocus-pdf",
  "via_detail": "та же копия; точность↔длина в фрагментах IV-VI"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "section", "from": "§I-II"}, {"type": "section", "from": "§IV-VI (фрагменты)"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Порог ошибок Эйгена: точность против длины",
  "year": 1971,
  "first_author": "Eigen"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Eigen (1971); Eigen & Schuster (1977).
**Проверено.** **фрагмент первоисточника**: Eigen 1971, papers/eigen71.pdf (sha256 f51e8a99…), 2026-11-27; «length restrictions essentially imposed by the quality factors», порог точности для сохранения информации — сверено. Формула σq^ν явно в прочитанных фрагментах не выписана — остаётся пересказом.
**Утверждение (пересказ).** Максимальная длина, удерживаемая отбором, ограничена точностью копирования; порог
записывается через `σ q^ν` (по ревью) — **не** через `h`.
**Что меняет.** Q-024: без перевода переменных наше `h = 1` **нельзя** сопоставлять с порогом Эйгена.

---

### L-030 · Термодинамика замыкания: цены есть, универсальной формулы нет

```json
{
 "L": "L-030",
 "locator": {
  "doi": null,
  "arxiv": "1209.1179",
  "arxiv_version": "v1",
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/1209.1179",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/england13-arxiv-1209.1179.pdf",
  "bytes": 2751718,
  "sha256": "ee43b219c742db84edf7f79048bbfa3b63810a165599c44ff112a71fa58de579",
  "retrieved_at": "2026-11-27T10:05:00Z",
  "via": "arxiv-pdf",
  "via_detail": "arXiv:1209.1179v1 (JCP 139:121923), England Statistical physics of self-replication, 5 стр., 22k chars; detailed-balance переходной матрицы, граница точности копирования от теплоотдачи — сверено; Kolchinsky-2024/Fodor-2016/Aguilera-2022 остаются вторыми руками"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "page", "from": "1", "to": "5"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Термодинамика замыкания: цены есть, универсальной формулы нет",
  "year": 2013,
  "first_author": "England"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** England (2013); Kolchinsky (2024); Fodor et al. (2016), PRL; Aguilera et al. (2022), Phys Life Rev.
**Проверено.** **фрагмент**: England, «Statistical Physics of Self-Replication», arXiv:1209.1179 (JCP 139:121923), papers/england13-arxiv-1209.1179.pdf (sha256 ee43b219…), 2026-11-27; детальное равновесие π(→i|j)π(→j|i)=exp[−β∆Q] и граница точности копирования от диссипации — сверено. Kolchinsky 2024, Fodor 2016, Aguilera 2022 — вторые руки.
**Утверждение (пересказ).** Работа на поддержание ограничений физически осмысленна, но **универсальной
термодинамической формулы замыкания нет**; диссипативная адаптация и MEPP — спорные принципы.
**Что меняет.** Наш `income − maintenance` — **бюджет**, не термодинамика; так и писать.

---

### L-031 · Индивидуальность: единого теста нет

```json
{
 "L": "L-031",
 "locator": {
  "doi": "10.1007/s10539-025-10001-9",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1007/s10539-025-10001-9",
  "none": true
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/schenkel24-internal-conflicts.html",
  "bytes": 376305,
  "sha256": "9e5d7affe562a90e32969f1eaff64663e01037c98fb53a85e143e674409de25f",
  "retrieved_at": "2026-11-28T07:13:00Z",
  "via": "repository",
  "via_detail": "bioRxiv preprint 10.1101/2024.02.05.578856 (Schenkel, Patten & Agren, те же авторы и ORCID, что у Biol Philos 2025 DOI 10.1007/s10539-025-10001-9): Quantifying internal conflicts and their threats to organismal form and fitness; полный HTML статьи; метрики fitness unity / trait unity подтверждены в тексте"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "methods/examples"
   }
  ]
 },
 "abstract_sha256": "9b1b9827958823c46adda58d9eeb36586cdaa29a2ccb7eaf62980ab47af66f19",
 "bibliographic": {
  "title": "Internal conflicts and the measurement of evolutionary individuality",
  "year": 2025,
  "first_author": "Queller & Strassmann"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Queller & Strassmann (2009); Schenkel, Patten & Ågren (2025), Biol Philos 40:29; Clarke (2010); Krakauer 2020.
**Проверено.** **фрагмент**: bioRxiv-препринт той же работы (Schenkel, Patten & Ågren 2024/2025), papers/schenkel24-internal-conflicts.html, 2026-11-28; «We introduce a mathematical framework to capture the threat posed by internal conflicts and develop two metrics… fitness unity and trait unity» — дословно; применено к genomic imprinting и sex ratio distortion. Springer-версия по-прежнему недоступна; Queller & Strassmann 2009 — вторые руки.
**Утверждение (пересказ).** Списки критериев есть, единого операционального теста нет; тесты зависят от вопроса.
**Что меняет.** Не искать «тест индивидуальности», а **выбрать** один (Krakauer ITI) и применить к нашим рядам.

---

### L-032 · Assembly theory: сложность сборки, но не организация

```json
{
 "L": "L-032",
 "locator": {
  "doi": "10.1038/s41586-023-06600-9",
  "arxiv": "2206.02279",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/2206.02279",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/sharma23-arxiv-2206.02279.pdf",
  "bytes": 2082487,
  "sha256": "a4dea5df52c48963ae7bb2eaa166c88a8b331a28fe1c1d886e0c46408d996e8e",
  "retrieved_at": "2026-11-27T09:05:00Z",
  "via": "arxiv-pdf",
  "via_detail": "arXiv:2206.02279 PDF (версия Nature 2023, 22 стр.); assembly index, selection, evolution — сверено; ответ Kempes et al. 2025 остаётся вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1",
    "to": "22"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Assembly theory explains and quantifies selection and evolution",
  "year": 2023,
  "first_author": "Sharma et al."
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Sharma et al. (2023), Nature; ответ на критику — Kempes et al. (2025).
**Проверено.** **полный текст (arXiv-версия Nature-статьи)** papers/sharma23-arxiv-2206.02279.pdf (sha256 a4dea5df…), 2026-11-27; индекс сборки как мера сложности и его границы сверены с текстом; критика Kempes et al. (2025) — вторые руки.
**Утверждение (по полному тексту; вторичные источники — пересказ).** Индекс сборки измеряет **сложность**, не **организацию**; цены поддержания в нём нет.
**Что меняет.** Не использовать как аналог нашей организации.

---

### L-033 · Протоклетки: числа по проницаемости и делению

```json
{
 "L": "L-033",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/budin11-protocell-membranes.html",
  "bytes": 237083,
  "sha256": "dfe740d431749379a9f3bfda2456f86ed575919924ae81a75cd93e5ccf1d5eb6",
  "retrieved_at": "2026-11-28T08:05:00Z",
  "via": "repository",
  "via_detail": "PNAS 108(13):5249-5254 (2011), Budin & Szostak, doi:10.1073/pnas.1100498108, PMC3069173 не в OA-подмножестве — полный HTML взят из web.archive.org snapshot 20241203220933 (pnas.org/doi/full); аннотация и Results сверены: «surprisingly low levels of phospholipids can drive protocell membrane growth» — дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Physical effects underlying the transition from primitive to modern cell membranes",
  "year": 2011,
  "first_author": "Budin"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Zhu & Szostak (2009) JACS 131:5705; Budin & Szostak (2011) PNAS 108:5249; Budin, Debnath & Szostak (2012)
JACS 134:20812; Breuer et al. (2019) eLife; Pelletier et al. (2021) Cell 184:2430; Thornburg et al. (2022) Cell.
**Проверено.** **фрагмент**: PNAS full-text HTML через web.archive.org snapshot 20241203220933 (papers/budin11-protocell-membranes.html, sha256 dfe740d4…, 2026-11-28); аннотация и Results сверены — «surprisingly low levels of phospholipids can drive protocell membrane growth» и каскад селективных давлений на метаболизм/транспорт дословно.
**Утверждение (пересказ).** Есть измеренные проницаемости и условия роста/деления везикул; **цены** поддержания
границы как функции целости — нет.
**Что меняет.** Именно здесь наша цена `c·d·q_min` может быть **числом**, которого у них нет.

---

### L-034 · Niche construction: обратная связь есть, скалярной меры нет

```json
{
 "L": "L-034",
 "locator": {
  "doi": "10.1073/pnas.96.18.10242",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": "10468593",
  "url": "https://doi.org/10.1073/pnas.96.18.10242",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/laland99-niche-construction.html",
  "bytes": 246927,
  "sha256": "f22fc9c2a2ff82f823c8553df0144b1b135b8130eaac3d6957bdb11ea19e569e",
  "retrieved_at": "2026-11-28T07:27:00Z",
  "via": "publisher",
  "via_detail": "PNAS 96(18):10242-10247 (1999), Laland, Odling-Smee & Feldman, doi:10.1073/pnas.96.18.10242; живой pnas.org за Cloudflare — полный HTML взят из web.archive.org snapshot 20200624; «niche construction is responsible for hitherto-neglected forms of feedback in evolution» — дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "discussion"
   }
  ]
 },
 "abstract_sha256": "e74a7f37151fd86719ee98a12a10412a1790eed030f5271f93d25ffb46deac68",
 "bibliographic": {
  "title": "Evolutionary consequences of niche construction and their implications for ecology",
  "year": 1999,
  "first_author": "Jones"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Jones, Lawton & Shachak (1994) Oikos 69:373; Laland, Odling-Smee & Feldman (1999) PNAS 96:10242;
Odling-Smee et al. (2013) Am Nat; Mitteroecker et al. (2016) PNAS.
**Проверено.** **фрагмент**: PNAS full-text HTML через web.archive.org snapshot 20200624 (pnas.org живой — Cloudflare), papers/laland99-niche-construction.html, 2026-11-28; прочитаны аннотация, введение и обсуждение: «niche construction is responsible for hitherto-neglected forms of feedback in evolution, whereby legacies of ancestral modified natural selection pressures affect the subsequent evolution of later generations» — дословно; двухлокусная модель и выводы про feedback подтверждены. Jones 1994, Odling-Smee 2013, Mitteroecker 2016 — вторые руки.
**Утверждение (по аннотации Laland, Odling-Smee & Feldman 1999; Jones 1994, Odling-Smee 2013, Mitteroecker 2016 — вторые руки).** Ниша-конструкция — модификация распределения ресурсов организмами; двухлокусная модель показывает: даже слабая конструкция меняет отбор (фиксация deleterious аллелей, стабильные полиморфизмы там, где их не ждали). Записывают ΔR, но универсальной скалярной меры «силы конструкции» нет.
**Что меняет.** Наш §4.9 (`spent = 0`) — узкий и измеримый случай; назвать его так.

---

### L-035 · Cliff-edge, риск и оптимальность

```json
{
 "L": "L-035",
 "locator": {
  "doi": "10.1371/journal.pone.0034889",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1371/journal.pone.0034889",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/vercken12-plosone-e34889.pdf",
  "bytes": 450630,
  "sha256": "54ded2570019d12ab64e5c951f45ad59fbe2776d04a2773c862d7f3c0a7f48f7",
  "retrieved_at": "2026-11-27T08:55:00Z",
  "via": "publisher-pdf",
  "via_detail": "journals.plos.org printable PDF (PLoS ONE 7(4):e34889), 9 стр.; Jensen’s inequality, phenotypic variance, genotype fitness — сверено с текстом; Stephens-Charnov 1982 и Kussell-Leibler 2005 остаются вторыми руками (paywall)"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1",
    "to": "9"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Don't Fall Off the Adaptation Cliff: When Asymmetrical Fitness Selects for Suboptimal Traits",
  "year": 2012,
  "first_author": "Vercken et al."
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Vercken et al. (2012) PLoS ONE 7:e34889; Stephens & Charnov (1982); Kussell & Leibler (2005) Science 309:2075;
Haaland et al. (2019) Proc R Soc B 286:20192070.
**Проверено.** **частично первый источник**: Vercken et al. 2012 PLoS ONE 7:e34889 — полный текст papers/vercken12-plosone-e34889.pdf (sha256 54ded257…), 2026-11-27; асимметричная fitness-функция + фенотипическая дисперсия → ESS ниже фенотипического оптимума через Jensen’s inequality, «genotype fitness» = reproductive value по распределению — сверено. Stephens & Charnov (1982) и Kussell & Leibler (2005) — по-прежнему вторые руки.
**Утверждение (по тексту Vercken 2012; остальные — пересказ).** У обрыва оптимум сдвигается; риск-чувствительные стратегии количественно описаны;
bet-hedging оптимален, когда критерий **геометрический**.
**Что меняет.** Q-019 остаётся ключевым: наш критерий аддитивный → «bet-hedging» не наше слово.

---

### L-036 · Надёжность: `μ` как интенсивность отказов

```json
{
 "L": "L-036",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/gavrilov14-gerontology-pmc4475490.xml",
  "bytes": 80772,
  "sha256": "2f37ac4e0bc2952bce7bf8388035dcab7165dd5f91bae252acb4879e24de102e",
  "retrieved_at": "2026-11-27T21:00:00Z",
  "via": "ncbi-efetch-pmc",
  "via_detail": "Gavrilov & Gavrilova, Gerontology 61:364-371 (2015), PMC4475490, DOI 10.1159/000369011; обзор их reliability theory: избыточность/резервы, exhaustion redundancy → mortality leveling-off, Gompertz force of mortality — сверено по полному тексту; первичные работы 1991/2001 остаются вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "article",
    "from": "1",
    "to": "full"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Надёжность: `μ` как интенсивность отказов",
  "year": 2001,
  "first_author": "Gavrilov & Gavrilova"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Gavrilov & Gavrilova (2001), JTB; обзор 2024.
**Проверено.** **полный текст**: тот же обзор Gavrilov & Gavrilova 2015 (PMC4475490), 2026-11-27; μ как интенсивность отказов (force/hazard of mortality), Gompertz-закон как геометрическая прогрессия — сверено; первичная JTB 2001 — вторые руки.
**Утверждение (пересказ).** Смертность — интенсивность отказов системы с запасом прочности; даёт Гомпертца и плато.
**Что меняет.** Язык §4.12: «время до отказа», «интенсивность отказов».

---

### L-037 · **Пустое пересечение**: у моделей повреждения нет цены границы

```json
{
 "L": "L-037",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "secondary_only",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": null,
  "via": "none",
  "via_detail": null
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "**Пустое пересечение**: у моделей повреждения нет цены границы",
  "year": 2026,
  "first_author": "вывод ревью"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** вывод ревью 2026-11-20 (и его собственный поиск).
**Проверено.** **вторые руки** — и это **гипотеза о пробеле**, не факт.
**Утверждение (цитата).** «Модели старения (Chao, Borgqvist) **не имеют цены мембраны**; протоклеточные модели
**не имеют наследования повреждения**. Пересечение выглядит пустым — **но я не проводил исчерпывающего поиска**».
**Что даёт нам.** Настоящий кандидат на своё: **повреждение + граница в одном бюджете**. И готовые запросы:
`protocell damage inheritance asymmetric division model`, `vesicle maintenance cost damage segregation`,
`lipid world repair budget lineage`.
**Что меняет.** Возглавить следующий поиск; от «мы нашли закон» перейти к «мы сшили два незамкнутых поля».
**Проверено 2026-11-29 (lit, три готовых запроса + три уточняющих, OpenAlex + полные тексты):**
`protocell damage inheritance asymmetric division model`, `vesicle maintenance cost damage segregation`,
`lipid world repair budget lineage`, плюс `membrane damage repair energetic cost single cell model`,
`protocell membrane turnover damage inheritance`, `cellular senescence membrane maintenance energy budget`.
Ближайшие кандидаты проверены по полному тексту: **bioRxiv 10.1101/446302** (динамическая модель
повреждения+починки+асимметричного деления, 22 с.) — цены мембраны/границы в бюджете **нет**
(«membrane» — 1 вхождение, в списке литературы); **Front. Aging 10.3389/fragi.2024.1376060** (PMC11137231,
обзор SAI) — стоимость деградации и протоклеточные везикулы обсуждаются **качественно и раздельно**,
единого количественного бюджета «повреждение + граница» нет. **Пересечение подтверждено пустым** на
уровне количественных моделей — линия «повреждение + цена границы» наша (шаг 1 §3 ELEPHANT-MAP).

### L-038 · Bet-hedging: критерий и три ловушки

```json
{
 "L": "L-038",
 "locator": {
  "doi": "10.1111/j.1469-185X.2012.00225.x",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1111/j.1469-185X.2012.00225.x",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/starrfelt12-biolrev.pdf",
  "bytes": 838684,
  "sha256": "623025f8f036624b5e9677fc397789161eefac20d42c74608f738ae252c8bde2",
  "retrieved_at": "2026-11-27T09:25:00Z",
  "via": "author-site-pdf",
  "via_detail": "Starrfelt12.pdf с kokkonuts.org (Biol. Rev. 87:742-755, 14 стр.); variance/correlation decomposition bet-hedging — сверено; Cohen 1966, Lewontin-Cohen 1969, Seger-Brockmann 1987, Frank-Slatkin 1990 остаются вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "742",
    "to": "755"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Bet‐hedging—a triple trade‐off between means, variances and correlations",
  "year": 2012,
  "first_author": "Cohen"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Cohen (1966); Lewontin & Cohen (1969); Seger & Brockmann (1987); Frank & Slatkin (1990); Starrfelt & Kokko
(2012), Biol. Rev., doi:10.1111/j.1469-185X.2012.00225.x.
**Проверено.** **полный текст** papers/starrfelt12-biolrev.pdf (Starrfelt & Kokko, Biol. Rev. 87:742-755, sha256 623025f8…), 2026-11-27; декомпозиция genotypic fitness variance на within-individual variance + correlations, консервативные vs диверсифицированные стратегии как концы континуума — сверено. Cohen (1966) и остальные классические работы — вторые руки.
**Утверждение (по полному тексту Starrfelt-Kokko; классика — пересказ).** Bet-hedging — жертва средним ради снижения дисперсии; решающее различие —
**коррелированы ли катастрофы между особями**: при общей флуктуации работает геометрическое среднее, при независимых
исходах в большой популяции — арифметическое. **Ловушка:** смерть делает геометрическое среднее **нулём**.
**Что меняет.** `Q-019`: дизайн 2×2 {общие / идиосинкратические} × {арифметика / геометрия}.

---

### L-039 · Скалярная память: максимум смещён (winner's curse), стандарт — UCB

```json
{
 "L": "L-039",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://proceedings.neurips.cc/paper_files/paper/2010/file/091d584fced301b442654dd8c23b3fc9-Paper.pdf",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/vanhasselt10-neurips.pdf",
  "bytes": 195211,
  "sha256": "f94cf09e58b6392da4d81504cd6349ae432023f08dc040d11c1b6d23a9a4f542",
  "retrieved_at": "2026-11-27T10:30:00Z",
  "via": "author-site-pdf",
  "via_detail": "van Hasselt 2010 Double Q-learning, NeurIPS 23 proceedings PDF (9 стр., ~33k chars текста); прочитаны §1-2 (overestimation bias, winner's curse, Jensen, double estimator); Auer et al. 2002 и Thrun-Schwartz 1993 остаются вторыми руками"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "sec1",
    "to": "sec2.2"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Скалярная память: максимум смещён (winner's curse), стандарт — UCB",
  "year": 1993,
  "first_author": "Thrun & Schwartz"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Thrun & Schwartz (1993); van Hasselt (2010); Auer, Cesa-Bianchi & Fischer (2002).
**Проверено.** **фрагмент** papers/vanhasselt10-neurips.pdf (NeurIPS 2010, sha256 f94cf09e…), 2026-11-27; §1-2 прочитаны, цитаты сверены; Auer et al. 2002 и Thrun-Schwartz 1993 — вторые руки.
**Утверждение (по первичному тексту van Hasselt 2010; Auer/Thrun-Schwartz — пересказ).** Q-learning завышает action values из-за положительного смещения max по шумным оценкам — winner's curse, следует из неравенства Йенсена; double estimator (разделение выбора и оценки, иногда занижает) сходится там, где Q-learning проваливается. Альтернатива — UCB mean+k*sigma/sqrt(n) (Auer et al., вторые руки).
**Что меняет.** `Q-010`: четыре плеча — max / mean / UCB / sham.

---

### L-040 · Калибровка и sharpness — стандартные метрики

```json
{
 "L": "L-040",
 "locator": {
  "doi": "10.1198/016214506000001437",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/gneiting07-jasa.pdf",
  "bytes": 556804,
  "sha256": "d31a0c5f0ae8fec1a0a6544db5d056645b2d7296d71b44a2e8efb293c7d87ba2",
  "retrieved_at": "2026-11-27T09:15:00Z",
  "via": "author-site-pdf",
  "via_detail": "Gneiting2007jasa.pdf с sites.stat.washington.edu/raftery (JASA 102:359-378, 20 стр.); proper scoring rules, calibration, sharpness — сверено; Gneiting-Balabdaoui-Raftery JRSS-B 2007 остаётся вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "359",
    "to": "378"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Strictly Proper Scoring Rules, Prediction, and Estimation",
  "year": 2007,
  "first_author": "Gneiting & Raftery"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Gneiting & Raftery (2007), JASA, doi:10.1198/016214506000001437; Gneiting, Balabdaoui & Raftery (2007),
JRSS-B, doi:10.1111/j.1467-9868.2007.00587.x.
**Проверено.** **полный текст** papers/gneiting07-jasa.pdf (JASA 102:359-378, sha256 d31a0c5f…), 2026-11-27; strictly proper scoring rules, calibration vs sharpness — сверено с текстом. Gneiting, Balabdaoui & Raftery (JRSS-B 2007) — вторые руки.
**Утверждение (по полному тексту; JRSS-B — пересказ).** Brier (бинарное), CRPS (непрерывное); калибровка и **sharpness** — раздельно; strictly
proper scoring rules — единственные, где честно говорить правду.
**Что меняет.** `Q-012` и прибор `Q-022`: те же метрики — к исследователю, а не к организму.

---

### L-041 · Sizer / adder / timer: канон регуляции размера

```json
{
 "L": "L-041",
 "locator": {
  "doi": "10.1146/annurev-biophys-070317-032955",
  "arxiv": "1801.00494",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/1801.00494",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/amir18-arxiv-1801.00494.pdf",
  "bytes": 3869356,
  "sha256": "5e3dd8ee7067f8ac4bcc1fae30d46c88ae2fff7a846cc5756d3984538376cb08",
  "retrieved_at": "2026-11-27T09:05:00Z",
  "via": "arxiv-pdf",
  "via_detail": "arXiv:1801.00494 PDF (= Ann. Rev. Biophys. обзор Ho, Lin & Amir, 13 стр.); sizer/adder/timer, |a|<2 — сверено; Donachie 1968, Campos 2014, Taheri-Araghi 2015 остаются вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1",
    "to": "13"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Modeling Cell Size Regulation: From Single-Cell-Level Statistics to Molecular Mechanisms and Population-Level Effects",
  "year": 2018,
  "first_author": "Donachie"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Donachie (1968); Campos et al. (2014); Taheri-Araghi et al. (2015); Ho, Lin & Amir (2018),
doi:10.1146/annurev-biophys-070317-032955.
**Проверено.** **полный текст (arXiv-версия обзора)** papers/amir18-arxiv-1801.00494.pdf (sha256 5e3dd8ee…), 2026-11-27; три механизма sizer/adder/timer и условие |a|<2 сверены с текстом; Donachie (1968), Campos (2014), Taheri-Araghi (2015) — вторые руки.
**Утверждение (по полному тексту; вторичные источники — пересказ).** Три механизма; параметризация `s_d = a·s_b + b`, `a = 0 / 1 / 2`. Устойчивость
распределения ⟺ `|a| < 2`; стационарная дисперсия `σ²/(1 − (a/2)²)`.
**Что меняет.** `Q-013`: у наших приёмов есть канонические имена; сверять **распределение**, не среднее.

---

### L-042 · Chemical organization theory: формальное замыкание

```json
{
 "L": "L-042",
 "locator": {
  "doi": "10.1007/s11538-006-9130-8",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://home.pietrosperoni.it/wp-content/uploads/2006/11/Chapter-11.pdf",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/cot07-df.pdf",
  "bytes": 450196,
  "sha256": "c011aa0b2f0fdb2f8ed1cd0537e3353bfd3036f66d7ab10e18be1b6c93c37c22",
  "retrieved_at": "2026-11-27T08:45:00Z",
  "via": "author-site-pdf",
  "via_detail": "Chapter-11.pdf с home.pietrosperoni.it (Springer Systems Biology ch.11, 33 стр.), текстовый слой; цитаты верифицированы как подстроки"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "361",
    "to": "393"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Chemical Organisation Theory",
  "year": 2007,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Dittrich & Speroni di Fenizio (2007), Bull. Math. Biol., doi:10.1007/s11538-006-9130-8; обзор 2024,
doi:10.3390/systems12040111.
**Проверено.** **полный текст** papers/cot07-df.pdf (глава 11, Dittrich & Speroni di Fenizio, Systems Biology/Springer 2007, sha256 c011aa0b…), 2026-11-27; определения closure/self-maintenance, теорема «стационарное состояние = организация», решётка организаций и food set сверены с текстом посимвольно (батч s7zeu).
**Утверждение (по полному тексту).** Организация — множество видов, **замкнутое** по реакциям и **самоподдерживающееся**;
организации образуют **решётку**. Границы, мембраны, цены и наследования в базовом формализме **нет**.
**Что меняет.** `Q-028`: кандидат в третий потолок; бюджет добавляется руками (левое ядро стехиометрии + потоки = LP).

---

### L-043 · RAF: три разные задачи, и только две полиномиальны

```json
{
 "L": "L-043",
 "locator": {
  "doi": "10.1186/s13322-014-0006-2",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1186/s13322-014-0006-2",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/hordijk15-jsystchem.xml",
  "bytes": 70137,
  "sha256": "c7b303d7511116be9073bff5030b98f9a672c48eb0f2b352013238a4a89ca2fd",
  "retrieved_at": "2026-11-27T09:55:00Z",
  "via": "europepmc-fulltext-xml",
  "via_detail": "europepmc PMC4333308, Hordijk-Steel «Autocatalytic sets and boundaries», J Syst Chem 6:1 (2015); polynomial-time алгоритмы RAF/irrRAF — сверено по тексту; NP-полнота минимальной irrRAF — из вторых рук; обзор Entropy 2010 читан отдельно как L-027"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "lines",
    "from": 1,
    "to": 14
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Autocatalytic sets and boundaries",
  "year": 2015,
  "first_author": "Hordijk & Steel"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Hordijk & Steel (2004); Hordijk, Kauffman & Steel (2011), IJMS 12:3085; PMC4428007.
**Проверено.** **фрагмент**: тот же обзор Entropy 2010 + J Syst Chem 2015 (papers/hordijk15-jsystchem.xml, PMC4333308), 2026-11-27; polynomial-time алгоритм нахождения RAF и minimal RAF — сверено по тексту; NP-полнота минимальной irrRAF и экспоненциальное число irrRAF — из вторых рук (в обзорах не выписаны явно).
**Утверждение (пересказ).** Максимальная RAF — **полиномиально**; любая irrRAF — полиномиально; **минимальная по
мощности** irrRAF — **NP-полна**; число irrRAF может быть экспоненциальным.
**Что меняет.** `Q-006`: нельзя «найти один irrRAF» превращать в «найти минимальный».

---

### L-044 · Экологическая стехиометрия: возврат вещества в среду

```json
{
 "L": "L-044",
 "locator": {
  "doi": "10.1890/0012-9658(1999)080[0735:TSOCDN]2.0.CO;2",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "https://openalex.org/W2121153333",
  "pmid": null,
  "url": "https://doi.org/10.1890/0012-9658(1999)080%5B0735:TSOCDN%5D2.0.CO;2",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-11-28T04:46:50Z",
  "via": "openalex",
  "via_detail": "OpenAlex abstract_inverted_index, W2121153333; Wiley/ESA страница блокирует ботов, полный текст недоступен — только аннотация"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "f0e9968b01d6475413a6503830bad14cf56531d993aa0b9faa57a7627cf8deb4",
 "bibliographic": {
  "title": "THE STOICHIOMETRY OF CONSUMER-DRIVEN NUTRIENT RECYCLING: THEORY, OBSERVATIONS, AND CONSEQUENCES",
  "year": 1999,
  "first_author": "Elser & Urabe"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Elser & Urabe (1999), Ecology; Daufresne & Hedin (2005); Tilman (1982); Nicholson (1954).
**Проверено.** **аннотация** OpenAlex (W2121153333, doi:10.1890/0012-9658(1999)080[0735:TSOCDN]2.0.CO;2), 2026-11-28; полный текст недоступен (Wiley/ESA блокирует ботов), фрагмент не читался.
**Утверждение (пересказ).** Потребители возвращают азот и фосфор; состав организма задаёт соотношение выделяемого —
обратная связь «потребитель ↔ ресурс»; выигрывает **наименьший `R*`**; contest vs scramble — разные механизмы дележа.
**Что меняет.** `Q-011`: `w = α·изъятие` с задержкой `τ` и **инвариант** `Σ(поле + организм + отход) = const`;
выбрать contest или scramble **до** прогона.

---

### L-045 · Надёжность и Гомпертц без постулата `μ`

```json
{
 "L": "L-045",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/gavrilov14-gerontology-pmc4475490.xml",
  "bytes": 80772,
  "sha256": "2f37ac4e0bc2952bce7bf8388035dcab7165dd5f91bae252acb4879e24de102e",
  "retrieved_at": "2026-11-27T21:00:00Z",
  "via": "ncbi-efetch-pmc",
  "via_detail": "Gavrilov & Gavrilova, Gerontology 61:364-371 (2015), PMC4475490, DOI 10.1159/000369011; обзор их reliability theory: избыточность/резервы, exhaustion redundancy → mortality leveling-off, Gompertz force of mortality — сверено по полному тексту; первичные работы 1991/2001 остаются вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "article",
    "from": "1",
    "to": "full"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Надёжность и Гомпертц без постулата `μ`",
  "year": 1991,
  "first_author": "Гаврилов и Гаврилова"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Гаврилов и Гаврилова (1991, 2001); Strehler & Mildvan (1960).
**Проверено.** **полный текст**: Gavrilov & Gavrilova 2015 (PMC4475490), 2026-11-27; Gompertz без постулата μ — вытекает из reliability-структуры (резервы + случайные удары), плюс результат DMF: замедление ничтожно до 106 лет — сверено; Strehler & Mildvan 1960 — вторые руки.
**Утверждение (пересказ).** Избыточность с начальным грузом дефектов и её исчерпание дают гомперцеву смертность
**без постулата** `μ`; внешние числа — время удвоения смертности, корреляция Стрелера–Милдвана, плато смертности.
**Что меняет.** `Q-021`: путь надёжнее самоссылки; и структурная проверка — детерминированный порог даёт
**дельта-функцию** времени жизни.

---

### L-046 · Error catastrophe: известный отрицательный результат

```json
{
 "L": "L-046",
 "locator": {
  "doi": "10.1006/jtbi.1994.1089",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pubmed.ncbi.nlm.nih.gov/8022192/",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-11-27T09:40:00Z",
  "via": "pubmed-abstract",
  "via_detail": "PubMed efetch PMID 8022192, J Theor Biol 168:75-94 (1994); полный текст закрыт (Elsevier)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "abstract"
   }
  ]
 },
 "abstract_sha256": "0b9ef7f96c02eadfa7ed26c8cd0b2766e43f1e151e0a6a468f7006e62c48d2d2",
 "bibliographic": {
  "title": "Towards a Network Theory of Ageing: A Model Combining the Free Radical Theory and the Protein Error Theory",
  "year": 1994,
  "first_author": "Orgel"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Orgel (1963); Kowald & Kirkwood (1994), JTB, doi:10.1006/jtbi.1994.1089.
**Проверено.** **аннотация** PubMed PMID 8022192 (sha256 0b9ef7f9…), 2026-11-27; «increased radical production and/or insufficient radical protection can destabilize an otherwise stable translation system», positive correlation maintenance-energy↔lifespan — сверено с abstract. Полный текст закрыт.
**Утверждение (пересказ).** Наивная самоссылка (ошибки повреждают аппарат синтеза) обычно **не даёт разгона** —
система выходит на стационар. Для экспоненциальной смертности нужна **нелинейность** или насыщение.
**Что меняет.** `Q-021`: ожидание «самоссылка → Гомпертц» литературой **не подтверждено**.

---

### L-047 · Интегральная обратная связь: среднее держится, дисперсия растёт

```json
{
 "L": "L-047",
 "locator": {
  "doi": "10.1016/j.cels.2016.01.004",
  "arxiv": "1410.6064",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/1410.6064",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/briat16-arxiv-1410.6064.pdf",
  "bytes": 2350616,
  "sha256": "5036d32176bcde430b4bb3cfe3891ac7c657898ad828cd3827786ebac3538b82",
  "retrieved_at": "2026-11-27T08:55:00Z",
  "via": "arxiv-pdf",
  "via_detail": "arXiv:1410.6064v7 PDF (Cell Systems 2(6):624-640), 19 стр., текстовый слой; antithetic integral feedback, perfect adaptation, шум — сверено; Lindner et al. 2008 остаётся вторыми руками"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1",
    "to": "19"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Antithetic Integral Feedback Ensures Robust Perfect Adaptation in Noisy Biomolecular Networks",
  "year": 2016,
  "first_author": "Briat"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Briat, Gupta & Khammash (2016) antithetic integral feedback; Lindner et al. (2008).
**Проверено.** **полный текст (arXiv)**: Briat, Gupta & Khammash 2016, arXiv:1410.6064v7 = Cell Systems 2(6):624-640, papers/briat16-arxiv-1410.6064.pdf (sha256 5036d321…), 2026-11-27; antithetic integral feedback → robust perfect adaptation, эксплуатация шума, малый метаболический груз — сверено с текстом. Lindner et al. 2008 — по-прежнему вторые руки.
**Утверждение (по полному тексту arXiv; Lindner — пересказ).** Интегральная связь даёт robust perfect adaptation (среднее закреплено), но **ценой роста
дисперсии**; полоса с отражающими границами даёт усечённое распределение и **робастна** к сдвигу вероятностей.
**Что меняет.** `Q-013`: то, что у нас выжила только полоса, **согласуется с теорией**; различать по форме
распределения.

---

### L-048 · Порог ошибок Эйгена как безразмерная группа

```json
{
 "L": "L-048",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": null,
  "none": true
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/eigen71.pdf",
  "bytes": 7655752,
  "sha256": "f51e8a9954652dc5166daad53acab986b3c8836697ff5f5004d972a927086e53",
  "retrieved_at": "2026-11-27T09:40:00Z",
  "via": "evolocus-pdf",
  "via_detail": "та же копия; selection equilibrium/optimum value в §II-III"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "section", "from": "§I-II"}, {"type": "section", "from": "§IV-VI (фрагменты)"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Порог ошибок Эйгена как безразмерная группа",
  "year": 1971,
  "first_author": "Eigen"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Eigen (1971); Eigen & Schuster (1977); обзоры quasispecies (PMC7105236, PMC3466355).
**Проверено.** **фрагмент первоисточника**: Eigen 1971, papers/eigen71.pdf (sha256 f51e8a99…), 2026-11-27; sliding threshold, selection equilibrium как метастабильное состояние, «evolution is fastest if Q is as small as possible, but … must be above the threshold» — сверено. Граница μ_c = ln σ/ν — вторые руки (в прочитанных фрагментах явно не найдена).
**Утверждение (пересказ).** `σ·q^ν > 1`; граница `μ_c = ln σ / ν`.
**Что меняет.** `Q-024`: наш `h = 1` **не** эта граница; перевод — только через безразмерные группы и нормальные
формы; прямое сопоставление `h` и `Πλ` недействительно.

---

### L-049 · Один прибор: калибровка исследователя = калибровка организма

```json
{
 "L": "L-049",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/gneiting07-jasa.pdf",
  "bytes": 556804,
  "sha256": "d31a0c5f0ae8fec1a0a6544db5d056645b2d7296d71b44a2e8efb293c7d87ba2",
  "retrieved_at": "2026-11-27T09:15:00Z",
  "via": "author-site-pdf",
  "via_detail": "тот же артефакт, что L-040 (Gneiting & Raftery 2007 JASA, полный PDF); для L-049 использованы разделы о proper scoring rules и log-score; DOI не дублируется, каноническая запись — L-040"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "proper-scoring-rules",
    "to": "log-score"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Один прибор: калибровка исследователя = калибровка организма",
  "year": null,
  "first_author": "те же"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** те же, что `L-039` и `L-040`.
**Проверено.** **фрагмент** papers/gneiting07-jasa.pdf (Gneiting & Raftery 2007, тот же артефакт что L-040, sha256 d31a0c5f…), 2026-11-27.
**Утверждение (по Gneiting & Raftery 2007; DOI канонически у L-040).** Log-score по strictly proper scoring rule — локально собственная мера точности вероятностных прогнозов; искажение (недооценка/переоценка) строго проигрывает по ожиданию — эквивалент информационному выигрышу по Кульбаку-Лейблеру.
**Что меняет.** `Q-022`: прибор — **лог-счёт по предрегистрации** (вероятность до прогона) + **MDL** (число независимых постулатов).

---

### L-050 · COT + потоки = LP, и «цена» как двойственная переменная

```json
{
 "L": "L-050",
 "locator": {
  "doi": "10.1038/nbt.1614",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": "20212490",
  "url": "https://doi.org/10.1038/nbt.1614",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/orth10-fba-bioc.xml",
  "bytes": 33791,
  "sha256": "bdbcff976c0fadaee234bc5f8ec5f2ee1e45848ecbc96b5018025b988d5c9682",
  "retrieved_at": "2026-11-28T04:45:00Z",
  "via": "ncbi-bioc",
  "via_detail": "Orth, Thiele & Palsson 2010 «What is flux balance analysis?», Nat Biotechnol 28:245-248, PMC3108565; получен через NCBI BioC API (BioC_xml, unicode) — текстовый слой ~16k chars; прочитаны §constraints/objective/FBA-определение; двойственные цены в источнике НЕ покрыты — вторая половина записи остаётся синтезом/вторыми руками"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "constraints",
    "to": "objective-function"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "What is flux balance analysis?",
  "year": 2010,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Dittrich & Speroni di Fenizio (2007) + традиция FBA.
**Проверено.** **фрагмент** papers/orth10-fba-bioc.xml (Orth-Thiele-Palsson 2010, BioC-текст, sha256 bdbcff97…), 2026-11-28; LP-половина записи подтверждена первичным текстом; двойственные цены — вторые руки (синтез).

**Утверждение (по фрагменту Orth-Thiele-Palsson 2010; COT-сторона и двойственные цены — пересказ).** FBA: mass-balance Sv=0 + границы потоков + линейная целевая функция → решение LP; выход — распределение потоков v, оптимизирующее objective. Двойственная переменная и её изломы — утверждение синтеза, в прочитанном фрагменте не проверено.
**Что меняет.** «Цена кожи» может стать вычисляемым числом; предсказание — **изломы** в цене.

---

### L-051 · Порог `Πλ = 1/6` **подтверждён локатором**

```json
{
 "L": "L-051",
 "locator": {
  "doi": "10.1371/journal.pgen.1001076",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://journals.plos.org/plosgenetics/article/figures?id=10.1371/journal.pgen.1001076",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/chao10-damage-load.xml",
  "bytes": 71241,
  "sha256": "c3415b4c9b29e3d7e0d55b6993ee146eaa586ada6b4eafa31059e773855b93af",
  "retrieved_at": "2026-11-28T06:40:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC2928801 BioC full-text XML (Chao 2010, PLOS Genetics, doi:10.1371/journal.pgen.1001076); «Πλ = 0.10 is less than the threshold of 1/6 (Equation 11)» и «Because Πλ>1/6, Equation 11 is not satisfied» сверены дословно; страница рисунков PLOS и глава ASU — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "figure legends",
    "to": "results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "A Model for Damage Load and Its Implications for the Evolution of Bacterial Aging",
  "year": 2010,
  "first_author": "Chao"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "duplicate_of": "L-005"
}
```



**Кто.** Chao, L. (2010), PLOS Genetics 6(8): e1001076 — страница рисунков и уравнения;
учебная глава «Cellular senescence» (ASU, PDF).
**Ссылка.** https://journals.plos.org/plosgenetics/article/figures?id=10.1371/journal.pgen.1001076 ;
https://biodesign.asu.edu/cellular-evolution/wp-content/uploads/sites/23/2023/02/Ch11_Senescence_FINAL.pdf
**фрагмент** PMC2928801 BioC XML (papers/chao10-damage-load.xml, sha256 c3415b4c…, 2026-11-28): «lifetime damage rate of Πλ = 0.10 is less than the threshold of 1/6 (Equation 11)» и «Because Πλ>1/6, Equation 11 is not satisfied» найдены в тексте дословно; страница рисунков и глава ASU остаются вторыми руками.
damage rate of **Πλ = 0.10 is less than the threshold of 1/6** (Equation 11)»; в главе — «With symmetric division
(α = 1), the criterion for equilibrium reduces to **Pcλ ≤ 1/6**».
**Утверждение (цитата).** Порог симметричного деления — `Πλ ≤ 1/6`; при `Πλ > 1/6` уравнение 11 не имеет
вещественного решения.
**Что меняет.** Снимает из `SYNTHESIS-2026-11-20.md` §9 пункт «не принял Πλ = 1/6»: **принято с локатором**.
Наше `h = 1` по-прежнему **не** `Πλ`.

---

### L-052 · Асимметричное деление **протоклеток** — ближайший сосед нашего пересечения

```json
{
 "L": "L-052",
 "locator": {
  "doi": "10.1162/isal_a_00722",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1162/isal_a_00722",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/villani24-asym-division.xml",
  "bytes": 94859,
  "sha256": "0e446711a71269584791fece2ae03d3aa9eb1100ac98ce777be1f2e4dd8dbf9b",
  "retrieved_at": "2026-11-28T06:40:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC11049191 BioC full-text XML (Villani, Alboresi & Serra 2024, Entropy 26:281, doi:10.3390/e26040281); «synchronization (between duplication of the genetic material and fission of the lipid container)» сверена дословно; работа ALIFE doi:10.1162/isal_a_00722 — по аннотации"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Asymmetrical division in protocells",
  "year": 2024,
  "first_author": "ALIFE"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Asymmetrical division in protocells» (ALIFE 2024), doi:10.1162/isal_a_00722; «Models of Protocells
Undergoing Asymmetrical Division» (2024), PMC11049191.
**Ссылка.** https://doi.org/10.1162/isal_a_00722 ; https://pmc.ncbi.nlm.nih.gov/articles/PMC11049191/
**фрагмент** PMC11049191 BioC XML (papers/villani24-asym-division.xml, sha256 0e446711…, 2026-11-28); «synchronization (between duplication of the genetic material and fission of the lipid container)» сверено дословно; ALIFE-работа (doi:10.1162/isal_a_00722) — по аннотации.
**Утверждение (пересказ).** Устойчивый рост популяции протоклеток требует **синхронизации** дупликации генетического
материала и деления липидного контейнера; при асимметричном делении условия синхронизации меняются.
**Что даёт нам.** Это ближайшая работа к **пустому пересечению** (`L-037`): протоклетки + **асимметричное деление**.
Но **повреждения мембраны и его наследования** в аннотации нет — цена границы не входит.
**Что меняет.** Пересечение пока **не закрыто**; в `ELEPHANT-MAP.md` §2 записать: ближайший сосед — эта линия,
отличие наше — **повреждение границы и его цена**.

---

### L-053 · Стохастическая модель старения: повреждение, починка, асимметрия деления

```json
{
 "L": "L-053",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC6631810/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/song19-senescence.xml",
  "bytes": 76286,
  "sha256": "9c9af3b9fdc9658b27b062cf19a3a76cca14c61dfc9876e625665014050cf41d",
  "retrieved_at": "2026-11-28T05:39:04Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC6631810 BioC full-text XML (Song & Açar 2019, BMC Bioinformatics, doi:10.1186/s12859-019-2921-3 «Stochastic modeling of aging cells…»); детерминированная модель асимметрии повреждения/деления сверена; остальные источники — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Стохастическая модель старения: повреждение, починка, асимметрия деления",
  "year": 2019,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Stochastic modeling of aging cells reveals how damage accumulation, repair, and cell-division asymmetry affect
clonal senescence and population fitness (2019), PMC6631810.
**Ссылка.** https://pmc.ncbi.nlm.nih.gov/articles/PMC6631810/
**Проверено.** **фрагмент** PMC6631810 BioC XML (papers/song19-senescence.xml, sha256 9c9af3b9…, 2026-11-28); модель асимметричного распределения повреждения и объёма сверена с текстом.
**Утверждение (пересказ).** Детерминированная модель асимметричного распределения повреждения и объёма клетки давала
один вывод; **стохастическая** версия меняет предсказания о клональном старении и приспособленности популяции.
**Что даёт нам.** Это **прямой аналог** нашей линии «прошлое»: повреждение + починка + асимметрия при делении.
Значит наша модель без деления — **вырожденный случай** их схемы.
**Что меняет.** В `POSITIVE.md` §4.12: назвать рамку; отдельно указать отличие — у нас **нет деления**, канал удаления
только смерть.

---

### L-054 · Наследование повреждения: модель «происхождения старения»

```json
{
 "L": "L-054",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC2049046/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/ackermann07-aging-origin.xml",
  "bytes": 76018,
  "sha256": "597ee7dae0322950bc51e35588ff2dac30e6515560d5d56a9fd2181aea273009",
  "retrieved_at": "2026-11-28T05:39:04Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC2049046 BioC full-text XML (Ackermann, Chao, Bergstrom et al. 2007, doi:10.1111/j.1474-9726.2007.00281.x «On the evolutionary origin of aging»); цитата «At the start of a generation…» сверена дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "On the evolutionary origin of aging",
  "year": 2007,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «On the evolutionary origin of aging» (2007), PMC2049046 (Erjavec и соавт.).
**Ссылка.** https://pmc.ncbi.nlm.nih.gov/articles/PMC2049046/
**Проверено.** **фрагмент** PMC2049046 BioC XML (papers/ackermann07-aging-origin.xml, sha256 597ee7da…, 2026-11-28); цитата «At the start of a generation, each individual contains…» найдена дословно.
**Утверждение (цитата из фрагмента).** «At the start of a generation, each individual contains a certain amount of
damage d, which was conferred to it by its parent…»; параметр `a` — доля повреждения, передаваемая потомку
(`a = 0` симметрично, `a = 1` полностью асимметрично).
**Что даёт нам.** Параметр `a` — это **наш `h`** в другой записи. Значит перевод возможен: `h ↔ a`.
**Что меняет.** `Q-024`: первая **конкретная** пара соответствия; сравнение `h = 1` с `a` и `Πλ` — следующий шаг.

---

### L-055 · Надёжность: Гомпертц **и плато** из исчерпания избыточности

```json
{
 "L": "L-055",
 "locator": {
  "doi": "10.1134/S0006297924020123",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "http://longevity-science.org/JTB-01.pdf",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/gavrilov24-mortality-review.html",
  "bytes": 269426,
  "sha256": "04f2f16f6aec551675de4bbf7ed447a11382ffd6a159606b5af3172025259b2a",
  "retrieved_at": "2026-11-28T08:05:00Z",
  "via": "pmc",
  "via_detail": "PMC11090256 full-text HTML (Gavrilov & Gavrilova 2024, Biochemistry (Mosc) 89:341-355, doi:10.1134/S0006297924020123); «human mortality rates double approximately every 8 years of adult age: μ(x)=Re^αx» и «late-life mortality plateaus» сверены дословно; JTB-2001 (longevity-science.org) и Ann NY Acad Sci 2004 — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "review body"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Exploring Patterns of Human Mortality and Aging: A Reliability Theory Viewpoint",
  "year": 2024,
  "first_author": "Гаврилов и Гаврилова"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Gavrilov & Gavrilova (2001), JTB — «The Reliability Theory of Aging and Longevity»; Гаврилов и Гаврилова
(2004), Ann. NY Acad. Sci., doi:10.1196/annals.1297.094; обзор 2024, PMC11090256.
**Ссылка.** http://longevity-science.org/JTB-01.pdf ; https://doi.org/10.1196/annals.1297.094 ;
https://pmc.ncbi.nlm.nih.gov/articles/PMC11090256/ (**fetch заблокирован**: домен резолвится в приватный адрес)
**фрагмент** papers/gavrilov24-mortality-review.html (PMC11090256, sha256 04f2f16f…, 2026-11-28); «human mortality rates double approximately every 8 years of adult age: μ(x) = Re^αx» и «late-life mortality leveling-off… plateaus» сверены дословно; первоисточники (JTB-2001, Ann NY Acad Sci 2004) — вторые руки.
**Утверждение (цитаты из фрагментов).** «According to the Gompertz law, human mortality rates **double approximately
every 8 years** of adult age: `μ(x) = R·e^{αx}`». «It predicts the late-life… mortality plateaus, as an inevitable
consequence of **redundancy exhaustion** at extreme old ages». «Redundancy is a key notion for understanding aging…
systems, which are redundant in numbers of irreplaceable elements, do deteriorate».
**Что даёт нам.** **Замена постулату `μ`**: и Гомпертц, и **плато** выводятся из архитектуры системы (избыточность →
её исчерпание), а не задаются. Это прямой ответ на нашу дыру «пол старения взят извне».
**Что меняет.** `Q-021`: путь — **не** самоссылка починки (у неё известный отрицательный результат, `L-046`), а
избыточность с начальным грузом дефектов.

---

### L-056 · Плато смертности как установленный феномен, а не артефакт

```json
{
 "L": "L-056",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC6703938/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/gavrilov20-mortality-decay.xml",
  "bytes": 68512,
  "sha256": "676ef552817c1124745cafced3c093b1a9ad212145d94d87ff16f3b5879b5846",
  "retrieved_at": "2026-11-28T05:39:04Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC6703938 BioC XML (Gavrilov et al. 2020, doi:10.1159/000500141 — Kannisto-модель, Gompertz law, mortality deceleration/late-life mortality); раздел о позднем плато сверен; обзор 2024 (PMC11090256) и прочие источники — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "New trend in old-age mortality: Gompertzialization of mortality trajectory",
  "year": 2024,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** обзор 2024 (PMC11090256); «New trend in old-age mortality: Gompertzialization of mortality trajectory»
(2019), PMC6703938; Laird & Sherratt (2009), JEB — «decelerating selection for system reliability».
**Ссылка.** https://pmc.ncbi.nlm.nih.gov/articles/PMC6703938/ ;
https://people.uleth.ca/~robert.laird/Laird%20and%20Sherratt%202009%20JEB.pdf
**Проверено.** **фрагмент** PMC6703938 BioC XML (papers/gavrilov20-mortality-decay.xml, sha256 676ef552…, 2026-11-28); материал о Kannisto/Gompertz и замедлении смертности в позднем возрасте сверен; остальные источники — вторые руки.
**Утверждение (пересказ).** Позднее плато смертности — **наблюдаемый** феномен; вопрос не «есть ли оно», а какая
модель его воспроизводит. Laird & Sherratt дают **эволюционный** механизм: отбор по надёжности системы замедляется с
возрастом.
**Что даёт нам.** **Внешний якорь** для нашего §4.12: если наша модель даёт плато как решение, его есть с чем
сравнить — внешние числа: удвоение смертности каждые ~8 лет, положение плато, его высота.
**Что меняет.** `PREDICTIONS.md`: предсказание про **форму** нашей кривой (плато или нет) с вероятностью.

---

### L-057 · Одноклеточные делят ресурс между **асимметричным распределением** и **починкой**

```json
{
 "L": "L-057",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10705550/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/biorxiv23-unicellular-damage.xml",
  "bytes": 121990,
  "sha256": "085bbcae753e904ca81b711e171ab4e9386c8d285af93f2216d42193330e8649",
  "retrieved_at": "2026-11-28T05:39:04Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC10705550 BioC XML (bioRxiv 2023.11.21.568103 «Balance between asymmetric allocation and repair of somatic damage…»); два способа обращения с повреждением (асимметрия/репарация, нормировки y≡1, r≡R/E) сверены"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Одноклеточные делят ресурс между **асимметричным распределением** и **починкой**",
  "year": 2023,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Unicellular life balances asymmetric allocation and repair of somatic damage representing the origin of r/K
selection» (2023), PNAS, PMC10705550.
**Ссылка.** https://pmc.ncbi.nlm.nih.gov/articles/PMC10705550/
**Проверено.** **фрагмент** PMC10705550 BioC XML (papers/biorxiv23-unicellular-damage.xml, sha256 085bbcae…, 2026-11-28); нормировки y≡1, r≡R/E и два канала утилизации повреждения сверены.
**Утверждение (пересказ).** В модели одноклеточного есть **два способа обращения с повреждением**: передать его
асимметрично потомкам или **починить**; баланс между ними объясняет происхождение r/K-стратегий.
**Что даёт нам.** Это **ближайший аналог** нашей линии «выбор» (`§4.13`, `§4.14`): та же развилка, только второе
назначение у них — **асимметрия**, у нас — **запас**.
**Что меняет.** `POSITIVE.md` §4.13: назвать рамку; наше отличие — второе назначение **запас против засухи**, а не
передача повреждения.

---

### L-058 · Кривые выживания выводятся из **оптимального распределения ресурса**

```json
{
 "L": "L-058",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://ruj.uj.edu.pl/xmlui/handle/item/263279",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/cichon00-survivorship-curves.pdf",
  "bytes": 214309,
  "sha256": "917d1c4e3e17e35ea3ed3b5380edb5972ab99b1f606ce3cc8da2a8bf963b08e3",
  "retrieved_at": "2026-11-28T14:20:00Z",
  "via": "author-site-pdf",
  "via_detail": "авторский PDF Cichoń & Kozłowski 2000, Evol Ecol Res 2:857-870 (ruj.uj.edu.pl item/263279 — только метаданные, bundles пусты по DSpace 7 API; citeseerx 10.1.1.485.6642 мёртв, snapshots нет); PDF с личной страницы автора cyberspace.cyfronet.krakow.pl/~uxcichon/abs/00_2.pdf через Wayback snapshot 20170809043620 (хост теперь 403 geo-block и редиректит на home.cyf-kr.edu.pl, тоже 403); аннотация и введение сверены дословно: «the rate of ageing is highest under high extrinsic mortality and lowest under low mortality», «repair intensity varies with age, being highest early in life, diminishing later and stopping completely well before the end of the maximum expected life»"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction/model setup"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Ageing and typical survivorship curves result from optimal resource allocation",
  "year": 2000,
  "first_author": "Cichoń"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Ageing and typical survivorship curves result from optimal resource allocation» (2000); «A life history model
of somatic damage associated with resource acquisition: damage protection or prevention?» (JCU).
**Ссылка.** https://ruj.uj.edu.pl/xmlui/handle/item/263279 ; https://researchonline.jcu.edu.au/42556/
**Проверено.** **фрагмент** авторский PDF через Wayback (papers/cichon00-survivorship-curves.pdf, sha256 917d1c4e…, 2026-11-28); «rate of ageing is highest under high extrinsic mortality and lowest under low mortality», «repair intensity varies with age… stopping completely well before the end of the maximum expected life» — сверено дословно.
**Утверждение (пересказ).** Интенсивность починки **меняется с возрастом**; стратегия распределения отвечает на
**внешнюю смертность**; при высокой внешней смертности темп старения выше. Вторая работа: ресурс не ограничен
извне — есть **оптимальный приток** и оптимальное распределение.
**Что даёт нам.** Готовый **внешний якорь**: если наша модель даёт кривые выживания, они должны ложиться в эту
типологию; и предсказание «высокая внешняя смертность → быстрее старение» проверяемо у нас.
**Что меняет.** `Q-013`-линия и `PREDICTIONS.md`: предсказание про **влияние внешней смертности** на наш оптимум.

---

### L-059 · DEB: правило κ, приоритет поддержания и голодание

```json
{
 "L": "L-059",
 "locator": {
  "doi": "10.30707/lib1.2ledder",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://www.sciencedirect.com/science/article/abs/pii/S1385110106000311",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/ledder14-basic-deb.pdf",
  "bytes": 678638,
  "sha256": "dd00c1a909ab54ed30ea5a778c71f99e3cbf5a1ef40cd5b2f8b6aea7224b77ed",
  "retrieved_at": "2026-11-28T07:21:00Z",
  "via": "repository",
  "via_detail": "Letters in Biomathematics 1(1) 2014, Glenn Ledder, «The Basic Dynamic Energy Budget Model and Some Implications», doi:10.30707/lib1.2ledder; журнал на сломанном PKP-OJS, PDF получен через web.archive.org snapshot 20210415; κ-правило и maintenance costs JS/JH подтверждены в тексте"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "The Basic Dynamic Energy Budget Model and Some Implications",
  "year": 2014,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Kooijman (1986, 2000) — DEB; «An introduction to DEB models…» (2006); «The Basic DEB Model and Some
Implications» (2014), doi:10.30707/lib1.2ledder.
**Ссылка.** https://www.sciencedirect.com/science/article/abs/pii/S1385110106000311 ;
https://doi.org/10.30707/lib1.2ledder
**Проверено.** **фрагмент**: Letters in Biomathematics (PKP-OJS, сайт битый — 400), papers/ledder14-basic-deb.pdf через Wayback, 2026-11-28; «the fraction κ allocated for somatic uses and the remaining fraction allocated for maturation or reproduction. Costs JS and JH for somatic and maturity maintenance are deducted» — дословно; starvation и maintenance разобраны в тексте. Kooijman 1986/2000 и обзор 2006 остаются вторыми руками.
**Утверждение (пересказ).** Энергия делится **правилом κ**: доля κ идёт на поддержание сомы, `1−κ` — на рост и
размножение; при голодании животное живёт, пока **запас оплачивает поддержание**; в DEBkiss при голодании рост
останавливается, а поддержание платится из ветви `1−κ`.
**Что даёт нам.** Формальная версия нашей связки «целость против запаса»: у них то же деление бюджета, но **приоритет
поддержания** задан правилом, а не выводится.
**Что меняет.** `Q-020`: сравнивать наше `c ≤ 1` надо с их пределом «поддержание бесплатно», где приоритет уже не
работает.

---

### L-060 · Графы «процесс–обеспечение»: замыкание становится вычислимым

```json
{
 "L": "L-060",
 "locator": {
  "doi": "10.1016/j.biosystems.2025.105567",
  "arxiv": "2411.17012",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1016/j.biosystems.2025.105567",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/arXiv-2411.17012-brown-vittadello.txt",
  "bytes": 81691,
  "sha256": "f4d973f548b22cf86d579f368aab3d0e379098193b6431e77a5a90110b12b708",
  "retrieved_at": null,
  "via": "publisher",
  "via_detail": "https://doi.org/10.1016/j.biosystems.2025.105567"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": []
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Studying organisational closure in biological systems with process-enablement graphs",
  "year": 2025,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Studying organisational closure in biological systems with process-enablement graphs» (2025), BioSystems,
doi:10.1016/j.biosystems.2025.105567; препринт arXiv:2411.17012.
**Ссылка.** https://doi.org/10.1016/j.biosystems.2025.105567 ; https://arxiv.org/html/2411.17012
**Проверено.** **полный текст** arXiv-версии (`arXiv:2411.17012v2`, 81 691 байт, локальная копия
`papers/arXiv-2411.17012-brown-vittadello.txt`); журнальная версия — только аннотация (домен был закрыт
до 2026-11-21, см. `LITERATURE-GAPS.md`).
**Утверждение (пересказ аннотации).** Разные теории самоорганизации формулируют «поддержание условий собственного
существования» по-разному, из-за чего признаки самоорганизации трудно выделять и сравнивать. Авторы строят
**граф-теоретический формализм** (process-enablement graphs), чтобы это делать.
**Что даёт нам.** **Главное для третьего потолка:** замыкание перестаёт быть философским термином и становится
**свойством графа** — значит его можно **посчитать** на нашей модели: узлы — процессы/части, рёбра — «обеспечивает».
По полному тексту: замыкание (`Definition 3.2`) — у **каждого** процесса есть хотя бы одна входящая и одна
исходящая прямая связь (`q → p → r`); **строго** замкнутый граф равносилен одному циклу (`Theorem 3.4`);
циклы объявлены «строительными блоками» замыкания, а гомоморфизмы требуется «сохраняющие циклы».
**Что меняет.** `Q-028` и третий потолок: кандидат на **операциональный критерий**. **Поправка по полному
тексту:** их условие **слабее** сильной связности (достаточно in/out-степени ≥ 1) и **не** равно доле в
наибольшей SCC; строгая версия — ровно цикл. То есть `GAP-01` остаётся разрывом, но формулируется по теореме,
а не по догадке (`F-022`).

**Поправка (цикл 1163, `docs/FINDING-2028.md`).** `access.level: full_text_examined` здесь **не
подтверждён**: файл `papers/arXiv-2411.17012-brown-vittadello.txt` (81 691 байт, sha256 `f4d973f5…`)
на диске — это страница PMC2928801 «A Model for Damage Load and Its Implications for the Evolution of
Bacterial Aging», а не препринт `arXiv:2411.17012`; слова `closed` в файле нет ни разу. Ша сходится,
потому что `checks/literature_contract.py` доказывает неизменность файла, а не тождество источника.
Следствие: пересказ `Definition 3.2` и `Theorem 3.4` из этой записи **не читается по нашей копии**, и
`L-060` не идёт в реестр законов, пока текст не прочитан. Дополнительно: наша теорема
`Medium.closure_condition_not_sufficient` даёт контрпример к прочтению «замыкание = условие
in/out-степени ⇒ один цикл» (граф двух независимых петель), поэтому сначала надо различить
«Definition 3.2» и «строго замкнутый», а не переносить теорему на `F-022`.

---

### L-061 · Формальное условие замыкания ограничений (цитата)

```json
{
 "L": "L-061",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://hal.science/hal-01151449",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/moreno15-biological-autonomy.pdf",
  "bytes": 588518,
  "sha256": "3aa97f2f76b3f8c53c8052ffabd06e81845f5acc0dde7b728dc86449a6d104e6",
  "retrieved_at": "2026-11-28T07:31:00Z",
  "via": "repository",
  "via_detail": "HAL deposit hal-01151449 — Moreno & Mossio, Biological Autonomy: A Philosophical and Theoretical Enquiry (Springer 2015); книга, не глава: DOI в locator (10.4324/9781003528937-24) ведёт на другую работу (глава El-Hani про closure of constraints) — несоответствие locator оставлено, артефакт соответствует bibliographic; hal.science 403 — PDF через web.archive.org snapshot 20181104"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "introduction",
    "to": "chapter 1"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Biological Autonomy",
  "year": 2015,
  "first_author": "глава Routledge"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": "копии текста нет в papers/"
}
```



**Кто.** Montévil & Mossio (2015), JTB 372:179–191; Moreno & Mossio (2015) «Biological Autonomy»; глава Routledge
(2024), doi:10.4324/9781003528937-24; CASP concept view.
**Ссылка.** https://pubmed.ncbi.nlm.nih.gov/25752259/ ; https://doi.org/10.4324/9781003528937-24 ;
https://www.biologicalpurpose.org/conceptual/o
**Проверено.** **фрагмент**: HAL-депозит hal-01151449 (Springer book Moreno & Mossio 2015) через web.archive.org snapshot 20181104, papers/moreno15-biological-autonomy.pdf, 2026-11-28; «it starts with the basics, closure and self-maintenance, then a complex form of closure called autonomy, the foundational organisation of all life» и определение autopoiesis/operational closure — дословно. Внимание: DOI в locator указывает на другую работу — зафиксировано в via_detail.
**Утверждение (цитаты из фрагментов).** «We characterize biological organization as a **closure of constraints**, where
constraints are defined at a given time scale and are **interdependent**». «A set of constraints C realizes closure if,
**for each constraint C…**». «In a system exhibiting organizational closure, **each constraint will depend directly on
at least one other**…».
**Что даёт нам.** Это **условие на граф**, а не метафора: у каждого ограничения есть хотя бы одна зависимость внутрь
множества. Плюс различение **процессов** и **ограничений** — у нас его нет, и, возможно, отсюда наша «связь частей без
разделения».
**Что меняет.** `§4.10`: наша связь частей — это **зависимость**, а не **ограничение**; различение ввести в термины.

---

### L-062 · Двойственные переменные LP — это **химические потенциалы**

```json
{
 "L": "L-062",
 "locator": {
  "doi": "10.1103/PhysRevLett.99.108101",
  "arxiv": "q-bio/0702021",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1103/PhysRevLett.99.108101",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/warren07-duality-metabolism.pdf",
  "bytes": 204308,
  "sha256": "2ab2db2a8dbcd7184a74de0c8d471c84142eec107575b83abc9d0b9cd4dd486a",
  "retrieved_at": "2026-11-28T07:13:00Z",
  "via": "arxiv-pdf",
  "via_detail": "arXiv:q-bio/0702021v2 PDF (Warren & Jones 2007, версия PRL 99:108101): dual LP задаче метаболизма дана термодинамическая интерпретация; «shadow prices are chemical potential analogues» — дословно в аннотации и разделе 2"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Duality, Thermodynamics, and the Linear Programming Problem in Constraint-Based Models of Metabolism",
  "year": 2007,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Duality, Thermodynamics, and the Linear Programming Problem in Constraint-Based Models of Metabolism» (2007),
Phys. Rev. Lett. 99:108101, doi:10.1103/PhysRevLett.99.108101; препринт arXiv:q-bio/0702021.
**Ссылка.** https://doi.org/10.1103/PhysRevLett.99.108101
**Проверено.** **фрагмент**: arXiv:q-bio/0702021v2 (PDF, 4 с.), papers/warren07-duality-metabolism.pdf, 2026-11-28; цитата «the dual to the linear programming problem… shadow prices are chemical potential analogues… minimise free energy consumption given a free energy drain» подтверждена дословно (abstract + раздел 2, таблица primal/dual). Журнальная версия PRL за paywall.
**Утверждение (цитата).** «the dual to the linear programming problem that arises in constraint-based models of
metabolism can be given a **thermodynamic interpretation** in which the **shadow prices are chemical potential
analogues**, and the objective is to minimise free energy consumption given a free energy drain».
**Что даёт нам.** **Наша «цена кожи» получает физический смысл:** двойственная переменная ограничения — это не
бухгалтерия, а **аналог химического потенциала**. Это соединяет `B` (бюджет) с `C` (организация) и с термодинамикой.
**Что меняет.** `§4.7`/§4.10: «цена удержания» — **двойственная цена**, а не постулат; и у неё должна быть
**размерность потенциала**, а не «единиц вещества».

---

### L-063 · COT как **структурная** рамка, независимая от кинетики

```json
{
 "L": "L-063",
 "locator": {
  "doi": "10.46793/match.96-3.03426",
  "arxiv": "q-bio/0501016",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/pdf/q-bio/0501016",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/dittrich05-arxiv-qbio0501016.pdf",
  "bytes": 192340,
  "sha256": "729aafad73a495e7dbd8f9b3ef7a18e55b103d80cce60abd44e7f0fcfb629391",
  "retrieved_at": "2026-11-28T07:55:00Z",
  "via": "arxiv",
  "via_detail": "arXiv:q-bio/0501016v1 PDF (Dittrich & Speroni di Fenizio 2005); «chemical organization as a closed and mass-maintaining set of components» и разделение static/dynamic analysis сверены; вторая работа записи (MATCH 2026, doi:10.46793/match.96-3.03426) — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "static analysis"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Chemical Organization Theory: A Structural Framework for Analyzing Reaction Networks",
  "year": 2026,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Dittrich & Speroni di Fenizio (2005), arXiv:q-bio/0501016; «Chemical Organization Theory: A Structural
Framework for Analyzing Reaction Networks» (2026), doi:10.46793/match.96-3.03426.
**Ссылка.** https://arxiv.org/pdf/q-bio/0501016 ; https://doi.org/10.46793/match.96-3.03426
**фрагмент** papers/dittrich05-arxiv-qbio0501016.pdf (arXiv:q-bio/0501016, sha256 729aafad…, 2026-11-28); «a chemical organization as a closed and mass-maintaining set of components» и structural static analysis, не зависящий от кинетики, сверены с текстом; MATCH-работа 2026 — вторые руки.
**Утверждение (пересказ).** COT даёт **структурную и алгебраическую** рамку: организации — **замкнутые и
самоподдерживающиеся** множества видов; выводы не зависят от кинетических допущений.
**Что даёт нам.** Организацию можно **вычислить** из стехиометрии, без динамики — то есть третий потолок можно
проверить **комбинаторно**, до всякого прогона.
**Что меняет.** `Q-028`: брать как **вычислимый** критерий; ожидать решётку организаций, а не одну.

---

### L-064 · Инвариант из стехиометрии и цена предположения о стационарности

```json
{
 "L": "L-064",
 "locator": {
  "doi": null,
  "arxiv": "0808.0321",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/0808.0321",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/warren09-fluxnetworks.pdf",
  "bytes": 718600,
  "sha256": "e403fd94d8ba8d7e0f7f89abf14465276c53fe16367046af3bebd21c58e355ab",
  "retrieved_at": "2026-11-28T07:55:00Z",
  "via": "arxiv",
  "via_detail": "arXiv:0808.0321v2 PDF (Warren, Duarte Queiros & Jones 2009, «Flux networks in metabolic graphs»); «network of conserved fluxes… combining the reaction fluxes with a conserved metabolite property such as molecular weight» сверено дословно; PLOS pcbi.1003195 (FIAB) — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "methods"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Flux networks in metabolic graphs",
  "year": 2009,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Flux networks in metabolic graphs» (2008), arXiv:0808.0321; «Flux Imbalance Analysis and the Sensitivity of
Cellular Growth to Changes in Metabolite Pools» (2013), PLOS Comput Biol, doi:10.1371/journal.pcbi.1003195.
**Ссылка.** https://arxiv.org/abs/0808.0321 ; https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1003195
**фрагмент** papers/warren09-fluxnetworks.pdf (arXiv:0808.0321v2, sha256 e403fd94…, 2026-11-28); «a network of conserved fluxes can be assigned to the edges of such a graph by combining the reaction fluxes with a conserved metabolite property such as molecular weight» сверено дословно; FIAB-работа (PLOS pcbi.1003195) — вторые руки.
**Утверждение (пересказ).** (1) Консервативные потоки можно назначить рёбрам графа, комбинируя потоки с **консервативным
свойством** метаболита (например, молекулярной массой) — то есть инвариант строится из **левого ядра** стехиометрии.
(2) Классический FBA предполагает **стационарность** внутренних метаболитов; отказ от этого предположения меняет
предсказания роста.
**Что даёт нам.** Прямой рецепт нашего `T-4` (инвариант вещества): **левое ядро** матрицы стехиометрии, а не
«договорились, что сумма сохраняется». И предупреждение: наша модель как раз **не** стационарна, поэтому FBA-оценки
переносить нельзя.
**Что меняет.** `DESIGN-LEAN-SYNTHESIS.md` T-4: формулировать через левое ядро.

---

### L-065 · Ядро выживания: определение и **алгоритм**

```json
{
 "L": "L-065",
 "locator": {
  "doi": "10.1137/0328044",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1137/0328044",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": null,
  "via": "publisher",
  "via_detail": "https://doi.org/10.1137/0328044"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "A Survey of Viability Theory",
  "year": 1990,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": "копии текста нет в papers/"
}
```



**Кто.** Aubin (1991) «Viability Theory»; «A Survey of Viability Theory» (1990), SIAM J. Control, doi:10.1137/0328044;
«Viability kernel computation based on interval methods» (2015); «Interval Based Parallel Computing of the Viability
Kernel» (2016).
**Ссылка.** https://doi.org/10.1137/0328044 ; https://kam.mff.cuni.cz/conferences/swim2015/abstracts/monnet.pdf
**Проверено.** **аннотация/фрагмент.**
**Утверждение (цитата из фрагмента).** «The subset of evolutions viable in K is denoted by `V(K) := {x(·) | ∀t ≥ 0,
x(t) ∈ K}`»; `x₀` **viable** in `K` если возможно **оставаться в `K` бесконечно долго**; численно ядро
приближается **итерациями** (дискретные и интервальные методы).
**Что даёт нам.** `q_min` — мгновенное ограничение; **ядро выживания** — это множество состояний, из которых можно
**остаться внутри навсегда**. Наша «полоса допуска» может оказаться **проекцией** ядра.
**Что меняет.** `§4.13`: переформулировать «допуск» как **проекцию ядра выживания** — это даёт формальное определение
вместо описания.

---

### L-066 · Пространство выживания: граница как **геометрическая** величина

```json
{
 "L": "L-066",
 "locator": {
  "doi": null,
  "arxiv": "2605.16753",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/html/2605.16753",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/mcshaffrey26-viability-space.html",
  "bytes": 500324,
  "sha256": "6e123b909b50112739d889fb909c89770812a2c8767d97d6e5dc4f7aa8e09e1b",
  "retrieved_at": "2026-11-28T07:55:00Z",
  "via": "arxiv",
  "via_detail": "arXiv:2605.16753 HTML (McShaffrey & Beer 2026, «Viability Space Decomposition»); «a viability boundary ∂V_α that differentiates the viability region… from the complement… where life is impossible» сверено дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "section III"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Viability Space Decomposition: A geometric partition of survival outcomes in single- and multi-agent systems",
  "year": null,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Viability Space Decomposition: A geometric partition of survival outcomes in single- and multi-agent systems»
(arXiv:2605.16753).
**Ссылка.** https://arxiv.org/html/2605.16753
**фрагмент** papers/mcshaffrey26-viability-space.html (arXiv:2605.16753 HTML, sha256 6e123b90…, 2026-11-28); «a set of constraints creates a viability boundary ∂V_α that differentiates the viability region V_α where an agent can exist from the complement… where life is impossible» сверено дословно.
**Утверждение (пересказ аннотации).** В **viability space** набор ограничений создаёт **границу выживания**
`∂V_α`, отделяющую область, где агент может существовать, от дополнения, где «жизнь невозможна».
**Что даёт нам.** Это буквально наша картина: **полоса** — область в пространстве параметров, где система живёт
неограниченно долго, а её **границы** — поверхность. И это даёт **язык**: не «оптимум 0.75», а **область** `V_α` и
её **граница**.
**Что меняет.** `POSITIVE.md` §4.13: заменить «оптимум — плато» на «**область выживания** с границей»; ширина
области — измеряемая величина (у нас 3–10 %).

---

### L-067 · ITI: индивидуальность как **сохраняемая временная целостность**

```json
{
 "L": "L-067",
 "locator": {
  "doi": "10.1007/s12064-020-00313-7",
  "arxiv": "1412.2447",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://link.springer.com/article/10.1007/s12064-020-00313-7",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/krakauer20-iti.xml",
  "bytes": 417896,
  "sha256": "0c9c2105544f69e357141d367789b53fb6e7519db5a6fc49779f4ff84a142020",
  "retrieved_at": "2026-11-28T07:10:00Z",
  "via": "europepmc-oa-fulltext",
  "via_detail": "europepmc-oa-fulltext: papers/krakauer20-iti.xml (Krakauer, Flack & Bertschinger 2020, Theory Biosci 139:358-368, PMC7244620, doi:10.1007/s12064-020-00313-7); тот же артефакт, что у L-017; цитаты «temporal integrity», «rigorous quantitative methods», «propagate» сверены в файле"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "formalism"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "The information theory of individuality",
  "year": 2020,
  "first_author": "Theory in Biosciences"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Krakauer, Flack & Bertschinger (2020), «The information theory of individuality», Theory in Biosciences,
doi:10.1007/s12064-020-00313-7; препринт arXiv:1412.2447; обзор SFI (2020).
**Ссылка.** https://link.springer.com/article/10.1007/s12064-020-00313-7 ; https://arxiv.org/abs/1412.2447
**фрагмент** papers/krakauer20-iti.xml (JATS full-text, PMC7244620, sha256 0c9c2105…, 2026-11-28; тот же артефакт, что у L-017); «individuals are aggregates that preserve a measure of temporal integrity, i.e., “propagate” information» и «few rigorous quantitative methods» сверены дословно.
**Утверждение (цитаты).** «There is little agreement about what individuals are and **few rigorous quantitative
methods** for their identification. Here, we propose that individuals are aggregates that **preserve a measure of
temporal integrity**, i.e., “propagate” in time». И: индивидуальность **непрерывна, а не бинарна, вложена, возможна на
любом уровне**; метод **алгоритмически выделяет** границы система–среда, а не предполагает их.
**Что даёт нам.** Готовый **операциональный** способ измерить слона по **временному ряду**, не зная, какая переменная
«кожа». Это закрывает пробел из `ELEPHANT-MAP` §2 («количественной меры участия нет нигде») хотя бы для одной части.
**Что меняет.** `Q-018`: появляется внешняя мера; `ELEPHANT-MAP` часть 9 — не «не измеряли», а «есть формула, не
применяли».

---

### L-068 · Информационная индивидуальность **требует причинности**, а не корреляции

```json
{
 "L": "L-068",
 "locator": {
  "doi": "10.1007/s13194-023-00566-1",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://link.springer.com/article/10.1007/s13194-023-00566-1",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/bourrat24-causal-individuality.html",
  "bytes": 355879,
  "sha256": "1d51a1af23f7943c938c15d7bcd59ec46b305c5477c7e051cb86b199c8e0ac71",
  "retrieved_at": "2026-11-28T07:31:00Z",
  "via": "publisher",
  "via_detail": "European Journal for Philosophy of Science (Springer, hybrid OA), Bourrat 2024, doi:10.1007/s13194-023-00566-1; живой Springer за challenge — полный HTML через web.archive.org snapshot 20251214; «deriving a causal information-theoretic measure of individuality» — дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "theory/applications"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Adding causality to the information-theoretic perspective on individuality",
  "year": 2024,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Adding causality to the information-theoretic perspective on individuality» (2024), European Journal for
Philosophy of Science, doi:10.1007/s13194-023-00566-1.
**Ссылка.** https://link.springer.com/article/10.1007/s13194-023-00566-1
**Проверено.** **фрагмент**: Springer full-text HTML через web.archive.org snapshot 20251214 (link.springer.com отдаёт challenge), papers/bourrat24-causal-individuality.html, 2026-11-28; «I rectify this shortcoming by deriving a causal information-theoretic measure of individuality» — дословно; разделы Basics of information theory и реализация меры прочитаны.
**Утверждение (пересказ).** Информационные меры индивидуальности, основанные на взаимной информации, дают **корреляцию**,
а не причинность; автор применяет **интервенционистские** меры причинности к индивидуальности.
**Что даёт нам.** Важное: ITI без интервенций может завышать индивидуальность. **Но наша модель — симулятор**, значит
интервенции (выключить часть, обнулить поток) у нас **есть**. Это преимущество, которого нет у полевых данных.
**Что меняет.** `P-009`: применять ITI **вместе** с интервенциями (нок-аут части), а не только на траекториях.

---

### L-069 · ΦID: разложение информационной динамики на шесть режимов

```json
{
 "L": "L-069",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC12501198/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/mediano25-iid-taxonomy.xml",
  "bytes": 113252,
  "sha256": "fa1e8c1d7de29894ae4ff804d591916496f8478fec947c6e4751be24b4b7adde",
  "retrieved_at": "2026-11-28T05:39:04Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC12501198 BioC XML (Mediano, Rosas, Luppi et al. 2025, PNAS, doi:10.1073/pnas.2423297122 «Toward a unified taxonomy of information dynamics via Integrated Information Decomposition»); ΦID-таксономия (storage/transfer/copy…) сверена"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Toward a unified taxonomy of information dynamics via Integrated Information Decomposition",
  "year": 2025,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Toward a unified taxonomy of information dynamics via Integrated Information Decomposition» (2025),
PMC12501198.
**Ссылка.** https://pmc.ncbi.nlm.nih.gov/articles/PMC12501198/
**Проверено.** **фрагмент** PMC12501198 BioC XML (papers/mediano25-iid-taxonomy.xml, sha256 fa1e8c1d…, 2026-11-28); ΦID-таксономия информационной динамики сверена с текстом.
**Утверждение (пересказ).** ΦID даёт **таксономию** информационной динамики: storage, transfer, copy и др. — шесть
качественно разных режимов; каждый выражается в решётке слагаемых.
**Что даёт нам.** Язык, чтобы отличить «память» от «передачи» и «копирования» — то, что у нас смешано в линии
восприятия/памяти.
**Что меняет.** `§3` линии памяти: назвать режимы по ΦID; не называть памятью то, что является переносом.

---

### L-070 · Приближение Тулджапурака: цена дисперсии — **число**

```json
{
 "L": "L-070",
 "locator": {
  "doi": "10.1016/j.tree.2020.02.004",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://www.sciencedirect.com/science/article/pii/S0169534720300501",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/hilde20-demographic-buffering.pdf",
  "bytes": 1527901,
  "sha256": "6252c8808b5911e9dab2fa150a1aad90154efbfb5d6c73fbccceefedce91b639",
  "retrieved_at": "2026-11-28T07:43:00Z",
  "via": "repository",
  "via_detail": "NTNUOpen Brage/DSpace bitstream main.pdf (handle 11250/2672816, Hilde et al. 2020 TREE 35(6), doi:10.1016/j.tree.2020.02.004); живой nva.sikt.no перенаправляет на NVA, чей /download требует auth — PDF получен через web.archive.org snapshot 20240913045757 (Range-resume, файл 1527901 байт); приближение Tuljapurkar (Box 1, Equation 1) и demographic buffering сверены"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "Box 1 + introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "The Demographic Buffering Hypothesis: Evidence and Challenges",
  "year": 2020,
  "first_author": "Hilde"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Tuljapurkar (1990, 2010); «The Demographic Buffering Hypothesis: Evidence and Challenges» (2020), TREE,
doi:10.1016/j.tree.2020.02.004; «Environmental variance, population growth and evolution» (2010), J. Anim. Ecol.,
doi:10.1111/j.1365-2656.2009.01619.x.
**Ссылка.** https://www.sciencedirect.com/science/article/pii/S0169534720300501 ;
https://besjournals.onlinelibrary.wiley.com/doi/10.1111/j.1365-2656.2009.01619.x
**Проверено.** **фрагмент** NTNUOpen Brage/DSpace PDF через web.archive.org snapshot 20240913045757 (papers/hilde20-demographic-buffering.pdf, sha256 6252c880…, 2026-11-28); Box 1 Equation 1 и раздел demographic buffering сверены.
**Утверждение (пересказ).** При **малой вариации** и **отсутствии временной автокорреляции** долгосрочная стохастическая
скорость роста большой популяции приближается как `log λ_s ≈ log λ̄ − σ²/(2λ̄²)` — в статье это Tuljapurkar approximation, Box 1.
**Что даёт нам.** Это **цена страховки в числах**, и её можно **предсказать до прогона** (`F-016`). Плюс гипотеза
демографического буферирования: отбор снижает чувствительность к изменчивости **самых важных** параметров.
**Что меняет.** `P-010`: измерить `log λ_s` для наших стратегий и сравнить с приближением.

---

### L-071 · Диверсификация стоит дорого, и её темп — не универсален

```json
{
 "L": "L-071",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC4312886/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/bethedge14-courting-disaster.xml",
  "bytes": 79153,
  "sha256": "2265515d5493b7ae9b437fc10256f15e0aefb89fb4701a165a916e3d5876dff8",
  "retrieved_at": "2026-11-28T05:39:04Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC4312886 BioC XML (Ratcliff, Hawthorne & Libby 2014, Evolution, doi:10.1111/evo.12568 «Courting disaster: How diversification rate affects fitness under risk»); bet-hedging через диверсификацию и роль темпа диверсификации сверены"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Courting disaster: How diversification rate affects fitness under risk",
  "year": 2014,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Courting disaster: How diversification rate affects fitness under risk» (2014), PMC4312886.
**Ссылка.** https://pmc.ncbi.nlm.nih.gov/articles/PMC4312886/
**Проверено.** **фрагмент** PMC4312886 BioC XML (papers/bethedge14-courting-disaster.xml, sha256 2265515d…, 2026-11-28); тезис о bet-hedging через диверсификацию фенотипов сверен.
**Утверждение (пересказ).** Bet-hedging через диверсификацию фенотипов; **темп диверсификации** меняется на порядки,
и выигрыш зависит от характеристик риска и организации.
**Что даёт нам.** Предупреждение: «полоса» не обязана быть одинаковой при разных **темпах** и **масштабах** риска —
значит и у нас ширина полосы должна зависеть от частоты катастроф (у нас она зависела, `FINDING-314`).
**Что меняет.** `FINDING-314`: назвать это согласием с литературой, а не отдельным выводом.

---

### L-072 · Зерно среды и число решений решают, **какой** bet-hedging работает

```json
{
 "L": "L-072",
 "locator": {
  "doi": "10.1098/rspb.2019.2070",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://royalsocietypublishing.org/doi/abs/10.1098/rspb.2019.2070",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/haaland19-grain-bethedging.xml",
  "bytes": 96907,
  "sha256": "7779305046a966a09582ae4f0d71c4386bcb9bbae1763d0dd1cfecb122fd1525",
  "retrieved_at": "2026-11-28T07:10:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC6939271 BioC full-text XML (Haaland, Wright & Ratikainen 2019, Proc R Soc B 286:20192070, doi:10.1098/rspb.2019.2070); «multiplicative fitness accumulation, caused by coarser environmental grain and fewer decision events… favours CBH» сверено дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Bet-hedging across generations can affect the evolution of variance-sensitive strategies within generations",
  "year": 2019,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Bet-hedging across generations can affect the evolution of variance-sensitive strategies within generations»
(2019), Proc. R. Soc. B 286:20192070, doi:10.1098/rspb.2019.2070.
**Ссылка.** https://royalsocietypublishing.org/doi/abs/10.1098/rspb.2019.2070
**фрагмент** PMC6939271 BioC XML (papers/haaland19-grain-bethedging.xml, sha256 77793050…, 2026-11-28); «multiplicative fitness accumulation, caused by coarser environmental grain and fewer decision events selection, favours CBH via greater variance aversion» сверено дословно — зерно среды и число решений действительно переключают режим bet-hedging.
**Утверждение (пересказ).** **Мультипликативное** накопление приспособленности (крупное зерно среды, мало независимых
решений) благоприятствует **консервативному** bet-hedging; **аддитивное** (много независимых решений) — стратегиям,
чувствительным к дисперсии **внутри** поколения.
**Что даёт нам.** Это и есть **критерий различения**, которого не хватало `Q-019`: не «арифметика или геометрия», а
**зерно среды и число независимых решений**.
**Что меняет.** `Q-019`: дизайн эксперимента — общая катастрофа (крупное зерно) против идиосинкратической (мелкое
зерно) при **одинаковом среднем**.

---

### L-073 · Рост мембраны протоклетки: **скорость зависит от внешнего липида**

```json
{
 "L": "L-073",
 "locator": {
  "doi": "10.3390/life15050724",
  "arxiv": "1901.04406",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://www.mdpi.com/2075-1729/15/5/724",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/taneja25-protocell-dynamics.xml",
  "bytes": 115354,
  "sha256": "2d2e97592b770a62c8855beb79472305f745820fc430ffc38e6d4066729e3b1d",
  "retrieved_at": "2026-11-28T07:10:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC12113545 BioC full-text XML (Taneja & Higgs 2025, Life 15:724, doi:10.3390/life15050724); «volume growth via osmosis», «membrane growth rate depends on the external lipid concentration and on the tension» сверены дословно; arXiv:1901.04406 — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Protocell Dynamics: Modelling Growth and Division of Lipid Vesicles Driven by an Autocatalytic Reaction",
  "year": 2025,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Protocell Dynamics: Modelling Growth and Division of Lipid Vesicles Driven by an Autocatalytic Reaction»
(2025), Life 15(5):724, doi:10.3390/life15050724; «Dynamics of growth and form in prebiotic vesicles» (2019),
arXiv:1901.04406.
**Ссылка.** https://www.mdpi.com/2075-1729/15/5/724 ; https://arxiv.org/pdf/1901.04406
**фрагмент** PMC12113545 BioC XML (papers/taneja25-protocell-dynamics.xml, sha256 2d2e9759…, 2026-11-28); «autocatalytic reaction drives volume growth via osmosis. Membrane area grows due to addition of lipids from the environment. The membrane growth rate depends on the external lipid concentration and on the tension in the membrane» сверено дословно; препринт arXiv:1901.04406 — вторые руки.
**Утверждение (цитаты).** «The autocatalytic reaction drives volume growth **via osmosis**. Membrane area grows due to
addition of lipids from the environment. **The membrane growth rate depends on the external** [lipid]». В препринте:
динамика определяется **встраиванием амфифилов**, **потоком жидкости через мембрану** и **упругими деформациями**.
**Что даёт нам.** Это **цена границы в их языке**: рост площади лимитирован **внешним** липидом, а не внутренней
починкой. Наш `c·d·q_min` — цена **удержания** целости, их — цена **наращивания** площади. Разные величины, и это надо
различать.
**Что меняет.** `§4.7`: противопоставить «цена удержания» и «цена роста»; первая — наша.

---

### L-074 · Проницаемость как **движущая сила отбора**

```json
{
 "L": "L-074",
 "locator": {
  "doi": "10.1038/s41598-017-02799-6",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://www.nature.com/articles/s41598-017-02799-6",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/piedrafita17-permeability.xml",
  "bytes": 70595,
  "sha256": "09fcdf7e1ac44b546427a66475b32c0908b4d607f379c1b349b3b99f485716f4",
  "retrieved_at": "2026-11-28T07:10:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC5466667 BioC full-text XML (Piedrafita, Monnard & Mavelli 2017, Sci Rep, doi:10.1038/s41598-017-02799-6); «critical amphiphile concentration for vesicle formation (cvc)» и зависимость устойчивости от состава липидов сверены дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Permeability-driven selection in a semi-empirical protocell model: the roots of prebiotic systems evolution",
  "year": 2017,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Permeability-driven selection in a semi-empirical protocell model: the roots of prebiotic systems evolution»
(2017), Scientific Reports, doi:10.1038/s41598-017-02799-6.
**Ссылка.** https://www.nature.com/articles/s41598-017-02799-6
**фрагмент** PMC5466667 BioC XML (papers/piedrafita17-permeability.xml, sha256 09fcdf7e…, 2026-11-28); «critical amphiphile concentration for vesicle formation (cvc)» и «vesicle robustness increased with the content in one or the other fatty-acid derivative» сверено дословно.
**Утверждение (пересказ).** Устойчивость везикулы зависит от **состава липидов**: есть **критическая концентрация
амфифила** для образования везикулы (`cvc`), и проницаемость связана с составом; отбор по проницаемости действует как
эволюционный фактор.
**Что даёт нам.** Наш `gate`/проницаемость — не свободный параметр: у него есть **физическая цена** и **порог**
(`cvc`). То есть проницаемость — компромисс: больше → больше питания, но меньше удержания.
**Что меняет.** `§4.10` (цена границы): добавить «проницаемость как компромисс», а не только «удержание».

---

### L-075 · Критерий «когда реакционная сеть — метаболизм», поддерживающий рост и деление

```json
{
 "L": "L-075",
 "locator": {
  "doi": "10.3390/life11090966",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.3390/life11090966",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/higgs21-metabolism-criteria.xml",
  "bytes": 156085,
  "sha256": "784726251ebc6b5b6c0a89284a8fb85cd564f71da3adcbeaef113aefa297eb1f",
  "retrieved_at": "2026-11-28T07:10:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC8469938 BioC full-text XML (Higgs 2021, Life 11:966, doi:10.3390/life11090966); критерии «metabolism… support growth and division of protocells» подтверждены по заголовку/аннотации/введению"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "When Is a Reaction Network a Metabolism? Criteria for Simple Metabolisms That Support Growth and Division of Protocells",
  "year": 2021,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «When Is a Reaction Network a Metabolism? Criteria for Simple Metabolisms That Support Growth and Division of
Protocells» (2021), Life 11(9):966, doi:10.3390/life11090966.
**Ссылка.** https://doi.org/10.3390/life11090966
**фрагмент** PMC8469938 BioC XML (papers/higgs21-metabolism-criteria.xml, sha256 78472625…, 2026-11-28); заголовок «Criteria for Simple Metabolisms That Support Growth and Division of Protocells» и abstract подтверждают заявленный критерий на сеть с ростом и делением.
**Утверждение (пересказ).** Сформулированы **критерии**, при которых реакционная сеть является метаболизмом, способным
поддерживать **рост и деление** протоклетки; рост площади мембраны связан с синтезом липида.
**Что даёт нам.** Прямой конкурент нашему `F-022` (замыкание как граф): у них **критерий на сеть** с требованием роста
и деления. Сравнить: что у них требуется сверх замыкания (вероятно, **производство липида внутри**).
**Что меняет.** `Q-028`: сравнивать с этим критерием, а не с общим COT.

---

### L-076 · Эффект матрицы: размер потомков **наследуется** без генов

```json
{
 "L": "L-076",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://ncbi.nlm.nih.gov/pmc/articles/PMC2931742/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/markvoort10-vesicle-matrix.html",
  "bytes": 176762,
  "sha256": "e0bf2f51f5bf802f6e37a21a8bcb1c8e354480dc334398871cdfa64f9e5c35e3",
  "retrieved_at": "2026-11-28T08:05:00Z",
  "via": "pmc",
  "via_detail": "PMC2931742 full-text HTML (Markvoort et al. 2010, Biophys J 99:1520-1528, doi:10.1016/j.bpj.2010.06.057); «size distribution of the newly formed vesicles is strongly biased toward that of the seed vesicles» и «matrix effect» сверены дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Self-Reproduction of Fatty Acid Vesicles: A Combined Experimental and Simulation Study",
  "year": 2010,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Self-Reproduction of Fatty Acid Vesicles: A Combined Experimental and Simulation Study» (2010),
PMC2931742.
**Ссылка.** https://ncbi.nlm.nih.gov/pmc/articles/PMC2931742/
**фрагмент** papers/markvoort10-vesicle-matrix.html (PMC2931742, sha256 e0bf2f51…, 2026-11-28); «the size distribution of the newly formed vesicles is strongly biased toward that of the seed vesicles. This so-called matrix effect» сверено дословно.
**Утверждение (цитаты).** «the size distribution of the newly formed vesicles is strongly **biased toward that of the
seed vesicles**» — эффект **матрицы**.
**Что даёт нам.** Наследование **формы** (размера) без генетического носителя — аналог нашей линии «наследование
морфологии есть, но линия расходится» (§4.5). У них — **притяжение** к размеру затравки, у нас — дрейф.
**Что меняет.** §4.5: указать, что в эксперименте есть **стабилизация**, а у нас — дрейф; возможная причина — отсутствие
матричного механизма.

---

### L-077 · Прямая и обратная линия родства дают **разные средние**

```json
{
 "L": "L-077",
 "locator": {
  "doi": "10.3389/fphy.2018.00064",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://www.frontiersin.org/journals/physics/articles/10.3389/fphy.2018.00064/full",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/thomas18-cell-size-homeostasis.html",
  "bytes": 832807,
  "sha256": "3cefaf360324c1ccd32d3bb6c6a7c21a69a3e77020c9deabdd5a48e61b48e7b2",
  "retrieved_at": "2026-11-28T08:05:00Z",
  "via": "publisher",
  "via_detail": "Frontiers in Physics full-text HTML (Thomas 2018, doi:10.3389/fphy.2018.00064); «the mean cell size in a forward lineage is independent of the division error CVp while it increases with CVp in backward lineages» сверено дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "results",
    "to": "figure 1-2"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Analysis of Cell Size Homeostasis at the Single-Cell and Population Level",
  "year": 2018,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Analysis of Cell Size Homeostasis at the Single-Cell and Population Level» (2018), Frontiers in Physics,
doi:10.3389/fphy.2018.00064.
**Ссылка.** https://www.frontiersin.org/journals/physics/articles/10.3389/fphy.2018.00064/full
**фрагмент** papers/thomas18-cell-size-homeostasis.html (Frontiers, sha256 3cefaf36…, 2026-11-28); «the mean cell size in a forward lineage is independent of the division error CVp while it increases with CVp in backward lineages» сверено дословно.
**Утверждение (цитата).** «the mean cell size in a **forward lineage** is independent of the division error CV while it
**increases** with CV in **backward lineages**».
**Что даёт нам.** Это **методологическая ловушка**, ровно та же, что мы нашли у себя: измерять по траектории или по
случайной выборке — **разные средние**. У нас это была «калибровка на траектории против зондирующей выборки»
(`L-040`, `Q-012`).
**Что меняет.** `Q-012`: назвать это **forward/backward lineage bias** и явно указать, какую линию мы измеряем.

---

### L-078 · Adder: клетка добавляет **постоянную** величину, а не тянется к размеру

```json
{
 "L": "L-078",
 "locator": {
  "doi": "10.1016/j.ceb.2016.02.004",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC5660915/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/sauls16-adder.xml",
  "bytes": 79144,
  "sha256": "6648cd56606b7d3686bd7b65cc6c2925816517c5992c305c9b82d2a160924030",
  "retrieved_at": "2026-11-28T05:36:12Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC5660915 BioC full-text XML (Sauls, Li & Jun, «Adder and a coarse-grained approach to cell size homeostasis in bacteria», Cell Cycle 2017 Suppl, doi:10.1016/j.ceb.2016.02.004); adder-принцип и coarse-grained модель сверены; PMC4960620 и npj 2024 (doi:10.1038/s41540-024-00383-z) остаются вторыми руками/аннотацией"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Adder and a coarse-grained approach to cell size homeostasis in bacteria",
  "year": 2016,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «A mechanistic stochastic framework for regulating bacterial cell division» (2016), PMC4960620; «Adder and a
coarse-grained approach to cell size homeostasis in bacteria» (2016), PMC5660915; «Mechanisms of cell size regulation in
slow-growing E. coli: discriminating models beyond the adder» (2024), npj Syst. Biol.,
doi:10.1038/s41540-024-00383-z.
**Ссылка.** https://pmc.ncbi.nlm.nih.gov/articles/PMC5660915/ ; https://www.nature.com/articles/s41540-024-00383-z
**Проверено.** **фрагмент** PMC5660915 BioC XML (papers/sauls16-adder.xml, sha256 6648cd56…, 2026-11-28): adder-принцип «add a nearly constant size between birth and division, regardless of their birth size» и coarse-grained модель сверены; PMC4960620 и npj 2024 — вторые руки/аннотация.
**Утверждение (пересказ).** В устойчивом росте клетки добавляют между рождением и делением **почти постоянный**
размер, независимо от размера при рождении; механизм связывают с **числом стадий** и накоплением предшественников.
**Что даёт нам.** Adder — **третий механизм** рядом с нашим «сила ∝ ошибке» и «полоса»; и он **робастен** там, где
sizer накапливает ошибку.
**Что меняет.** `Q-013`: добавить adder как четвёртое плечо в сравнение распределений, а не только порогов.

---

### L-079 · Предсказание adder в числах: `CV² = ln 4 − 1`

```json
{
 "L": "L-079",
 "locator": {
  "doi": "10.31219/osf.io/ea6yx",
  "arxiv": "2411.08327",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/2411.08327",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/ocal24-arxiv-2411.08327.pdf",
  "bytes": 629581,
  "sha256": "76ec39349b25061244547c21b6e60a99d5ba2f86cbc12acae9b035d9f9cdafe4",
  "retrieved_at": "2026-11-28T05:30:02Z",
  "via": "arxiv-pdf",
  "via_detail": "arXiv:2411.08327 PDF (Öçal & Stumpf, Cell size distributions in lineages, 10 стр.); OSF-препринт doi:10.31219/osf.io/ea6yx (источник CV²=ln4−1) остаётся на уровне аннотации — фрагментный уровень по arXiv-источнику"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1",
    "to": "10"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Statistical properties of dynamical models underlying cell size homeostasis",
  "year": 2023,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Statistical properties of dynamical models underlying cell size homeostasis» (2023),
doi:10.31219/osf.io/ea6yx; «Cell size distributions in lineages» (2024), arXiv:2411.08327.
**Ссылка.** https://doi.org/10.31219/osf.io/ea6yx ; https://arxiv.org/abs/2411.08327
**Проверено.** **фрагмент (arXiv, полный PDF)** papers/ocal24-arxiv-2411.08327.pdf (sha256 76ec3934…, 2026-11-28): стационарное распределение размеров при рождении, inspection paradox, моментные тождества Eqs.(12)–(15), pl(V)=Fb(V)−Fb(V/2) для симметричного деления, timer исключён, multi-generational memory допустима; OSF-препринт (doi:10.31219/osf.io/ea6yx) — только аннотация.
**Утверждение (цитаты).** При `β = 1/2` с вероятностью один «`CV²_s = log(4) − 1`»; в линиях измеряют
`CV_h ≈ 0.07–0.09` — «small amount of stochasticity at division».
**Что даёт нам.** **Готовое число для сверки:** `ln 4 − 1 = 0.386` — дисперсия, которую даёт чистый adder. Если наш
регулятор даёт другую — он **не** adder, и это измеримо.
**Что меняет.** `P-012`: сравнить с 0.386.

---

### L-080 · Нормальные формы трёх локальных бифуркаций

```json
{
 "L": "L-080",
 "locator": {
  "doi": "10.1142/S0218127417501450",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://ocw.mit.edu/courses/12-006j-nonlinear-dynamics-chaos-fall-2022/mit12_006jf22_lec2-3.pdf",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/mitocw-12.006j-lec2-3.pdf",
  "bytes": 645234,
  "sha256": "d5051fc7d2e80506592b6ca7a54ee6ce21904dcc4b53e7d747a35bf512f1accd",
  "retrieved_at": "2026-11-28T07:55:00Z",
  "via": "publisher",
  "via_detail": "MIT OCW 12.006J lectures 2-3 PDF; «x˙ = r + x²» (saddle-node) и «x˙ = rx − x³» (supercritical pitchfork) сверены дословно; KCC-анализ (doi:10.1142/S0218127417501450) — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "lectures 2-3",
    "to": "bifurcation sections"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "KCC Analysis of the Normal Form of Typical Bifurcations in One-Dimensional Dynamical Systems: Geometrical Invariants of Saddle-Node, Transcritical, and Pitchfork Bifurcations",
  "year": 2017,
  "first_author": "MIT OCW"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** MIT OCW 12.006J, лекции 2–3; «KCC Analysis of the Normal Form of Typical Bifurcations in One-Dimensional
Dynamical Systems» (2017), Int. J. Bifurcation and Chaos, doi:10.1142/S0218127417501450.
**Ссылка.** https://ocw.mit.edu/courses/12-006j-nonlinear-dynamics-chaos-fall-2022/mit12_006jf22_lec2-3.pdf ;
https://doi.org/10.1142/S0218127417501450
**фрагмент** papers/mitocw-12.006j-lec2-3.pdf (MIT OCW 12.006J lec 2-3, sha256 d5051fc7…, 2026-11-28); «x˙ = r + x²» и «x˙ = rx − x³» сверены дословно, разделы saddle-node/transcritical/pitchfork на месте; KCC-статья — вторые руки.
**Утверждение (цитаты).** «saddle-node: `ṅ = r + n²`; transcritical: `ṅ = rn − n²`; supercritical pitchfork:
`ṅ = rn − n³`». «The second term vanishes because… f(x) is tangent to the x-axis at `r = r_c`. Then
`ẋ = a(r − r_c) + b(x − x*)²`… Appropriate rescalings bring us back to `ẋ = r + x²`».
**Что даёт нам.** Точный **критерий**, чем наш случай **не** является: у нас нет касания и нет пары корней — значит
наша классификация «полюс, не бифуркация» (`FINDING-316`, `SYNTHESIS` §1.2) согласуется с каноном.
**Что меняет.** `Q-027`: закрыт терминологически; слова «складка/вилка» — только после проверки касания.

---

### L-081 · Классы универсальности и показатели для трёх бифуркаций

```json
{
 "L": "L-081",
 "locator": {
  "doi": "10.1016/j.cnsns.2016.04.008",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1016/j.cnsns.2016.04.008",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/leonel16-universality-classes.pdf",
  "bytes": 1311444,
  "sha256": "9207d687073150b19e2b90ae2240d13fdb322794b6db19cec9815528f38c4650",
  "retrieved_at": "2026-11-28T07:13:00Z",
  "via": "repository",
  "via_detail": "UNESP repository (repositorio.unesp.br, handle 11449/168586) — авторская PDF-версия CNSNS 39 (2016) 520-528, doi:10.1016/j.cnsns.2016.04.008; scaling formalism для saddle-node / transcritical / supercritical pitchfork"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Defining universality classes for three different local bifurcations",
  "year": 2016,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Defining universality classes for three different local bifurcations» (2016), CNSNS,
doi:10.1016/j.cnsns.2016.04.008.
**Ссылка.** https://doi.org/10.1016/j.cnsns.2016.04.008
**Проверено.** **фрагмент**: репозиторий UNESP (авторская версия), papers/leonel16-universality-classes.pdf, 2026-11-28; аннотация и введение подтверждают: скейлинг-формализм для трёх локальных бифуркаций, показатели α, β, z и δ, классы универсальности. Читалась авторская версия из репозитория UNESP.
**Утверждение (пересказ).** Сходимость к неподвижной точке **у бифуркации и около неё** описывается скейлинг-формализмом
для трёх типов (складка, транскритическая, надкритическая вилка); у каждого свой набор показателей.
**Что даёт нам.** Показатель **не универсален по числу каналов** (`F-018`), он привязан к **типу** и порядку ведущего
члена. Это подтверждает опровержение нашего `1/(m+1)`.
**Что меняет.** `Q-026`: окончательно снят; в `QUESTIONS.md` формулировка «опровергнут контрпримером + литературой».

---

### L-082 · Несовершенная бифуркация: **шум сглаживает переход**

```json
{
 "L": "L-082",
 "locator": {
  "doi": "10.1002/cpa.3160320103",
  "arxiv": "2405.19947",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1002/cpa.3160320103",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/golubitsky79-imperfect-bifurcation.pdf",
  "bytes": 4330794,
  "sha256": "f8abfba05b2fe33c4e6e579dd5747c06342c8feea1bf10bd8982bbf3ad23bd15",
  "retrieved_at": "2026-11-28T14:50:00Z",
  "via": "author-site-pdf",
  "via_detail": "авторский репринт Golubitsky & Schaeffer 1979, CPAM 32:1-77 (doi:10.1002/cpa.3160320103; Wiley за бот-блоком, DTIC-копия была чужой работой) с reprint-сайта первого автора asc.ohio-state.edu/golubitsky.4/reprintweb-0.5/output/papers/imperfect_bifurcation.pdf (78 стр., текстовый слой); введение и §1-2 сверены дословно: «we use the theory of singularities to study bifurcation diagrams when subjected to small perturbations or imperfections», «all possible perturbed diagrams in some suitable qualitative way»; показательная ε^(2/3) в этой работе явно не утверждается (классический результат катастроф — помечено в записи как пересказ)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction / reduction setup"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "A theory for imperfect bifurcation via singularity theory",
  "year": 1979,
  "first_author": "Golubitsky"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Golubitsky & Schaeffer (1979), «A theory for imperfect bifurcation via singularity theory», CPAM,
doi:10.1002/cpa.3160320103; «A Statistical Theory for Imperfect Bifurcation» (1982), SIAM J. Appl. Math.,
doi:10.1137/0142011; «Universal finite-time scaling in the transcritical, saddle-node, and pitchfork discrete and
continuous bifurcations» (2024), arXiv:2405.19947.
**Ссылка.** https://doi.org/10.1002/cpa.3160320103 ; https://arxiv.org/abs/2405.19947
**Проверено.** **фрагмент** авторский репринт через сайт Golubitsky (papers/golubitsky79-imperfect-bifurcation.pdf, sha256 f8abfba0…, 2026-11-28); «bifurcation diagrams when subjected to small perturbations or imperfections», классификация всех возмущённых диаграмм — сверено дословно; ε^(2/3) как явная формула в тексте не встречается (отмечено в via_detail).
**Утверждение (пересказ).** У реальных систем есть **несовершенства** (шум, конечный размер, асимметрия); теория
несовершенных бифуркаций описывает, как они **сглаживают** переход. Для складки ширина переходной области растёт как
**`ε^(2/3)`** от величины несовершенства `ε` (классический результат), а не линейно.
**Что даёт нам.** Наш «порог» в конечной системе **не может** быть резким: шум и конечный `N` его размывают. Значит
**ширина размытия** — измеримая величина с **предсказанным показателем 2/3**.
**Что меняет.** `P-013`: измерить ширину перехода против амплитуды шума и проверить наклон в log-log.

---

### L-083 · Симуляция против реализации: что мы вправе утверждать

```json
{
 "L": "L-083",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "https://openalex.org/W127152159",
  "pmid": null,
  "url": "https://doi.org/10.13140/2.1.1871.8723",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-12-07T11:15:08Z",
  "via": "openalex",
  "via_detail": "OpenAlex W127152159: Pattee 1987, Simulations, Realizations, and Theories of Life; первый автор Howard Hunt Pattee верифицирован по authorships 2026-12-06; аннотация — abstract_inverted_index (sha256 в access); DOI 10.13140/2.1.1871.8723 — ResearchGate/DataCite, в Crossref нет, поэтому locator.doi остаётся null, резолв через openalex"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "27103b3384866237f9511b11cd1d829164dbd16e8b54e7e3d58bfb5f22db9f6f",
 "bibliographic": {
  "title": "Simulations, Realizations, and Theories of Life",
  "year": 1987,
  "first_author": "Pattee"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": "копии текста нет в papers/"
}
```



**Кто.** Bedau (1987), «Simulations, Realizations, and Theories of Life»; «Artificial life: Discipline or method?»
(2000), doi:10.1162/106454600568375; «Simulation and Artificial Life» (2017), Springer.
**Ссылка.** https://doi.org/10.13140/2.1.1871.8723 ; https://doi.org/10.1162/106454600568375
**Проверено.** **аннотация/фрагмент.**
**Утверждение (пересказ).** Различаются **симуляция** (модель, описывающая жизнь) и **реализация** (система, которая
ею **является**). Главная методологическая трудность ALife — «**связать результаты симуляции с системой, которую
симулируют**».
**Что даёт нам.** Название для нашей дисциплины: мы делаем **симуляцию** и **не** заявляем реализацию. Значит все наши
утверждения — **о модели**, и это не скромность, а корректность.
**Что меняет.** `000-why.md`: добавить различение «симуляция/реализация» одной строкой.

---

### L-084 · Как **мерить** открытость: набор метрик и его критика

```json
{
 "L": "L-084",
 "locator": {
  "doi": null,
  "arxiv": "2006.03079",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "http://workshops.alife.org/oee4/papers/stepney-oee4-camera-ready.pdf",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/stepney-oee4-oe-metrics.pdf",
  "bytes": 255823,
  "sha256": "b588a55930a926f0a5cdbacc6108bc31248726b25de0a2d913f1b47a0cd6b544",
  "retrieved_at": "2026-11-28T07:55:00Z",
  "via": "publisher",
  "via_detail": "Stepney OEE4 camera-ready PDF; «classical measures such as Levenshtein edit distance, Shannon information, and Kolmogorov complexity» и MODES (Dolson et al. 2019, Artificial Life 25(1):50-73) сверены; arXiv:2006.03079 — вторые руки"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Modelling and measuring open-endedness",
  "year": 2019,
  "first_author": "OEE"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** Stepney, «Modelling and measuring open-endedness» (OEE4); «The MODES Toolbox: Measurements of Open-Ended
Dynamics in Evolving Systems» (2019), Artificial Life 25(1):50;
«The Importance of Open-Endedness (for the Sake of Open-Endedness)» (2020), arXiv:2006.03079.
**Ссылка.** http://workshops.alife.org/oee4/papers/stepney-oee4-camera-ready.pdf ;
https://direct.mit.edu/artl/article/25/1/50/2915/The-MODES-Toolbox ;
https://arxiv.org/abs/2006.03079
**фрагмент** papers/stepney-oee4-oe-metrics.pdf (OEE4, sha256 b588a559…, 2026-11-28); «classical measures such as Levenshtein edit distance, Shannon information, and Kolmogorov complexity» и ссылка на MODES Toolbox сверены дословно; arXiv:2006.03079 — вторые руки.
**Утверждение (пересказ).** Открытость меряют **Levenshtein**, **энтропией Шеннона**, **колмогоровской сложностью** и
набором специальных метрик (MODES); единого определения нет, есть **спор**: открытость или сложность решений важнее
(Hintze).
**Что даёт нам.** Если мы захотим утверждать «модель открыта/не открыта», у нас есть **набор инструментов** и
предупреждение, что это **спорная** величина. Пока мы этого не утверждаем — и правильно.
**Что меняет.** `008-where-next.md`: если появится линия открытости — начинать с MODES, а не с определения.

---

### L-085 · Оценка открытости **субъективна**, и это признано

```json
{
 "L": "L-085",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "http://workshops.alife.org/oee2/abstracts/stanley-soros-oee2-submission.pdf",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/stanley-oee2-subjectivity.pdf",
  "bytes": 32885,
  "sha256": "cdf2e9b66e0109fe0745a8c586558df641d523ea3c961791d695e79d7ec26998",
  "retrieved_at": "2026-11-28T07:55:00Z",
  "via": "publisher",
  "via_detail": "Stanley & Soros OEE2 submission PDF (1-2 стр.); «open-endedness may be in part a subjective notion… in the eye of the beholder» сверено дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "quoted passages"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "The Role of Subjectivity in the Evaluation of Open-Endedness",
  "year": null,
  "first_author": "OEE"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «The Role of Subjectivity in the Evaluation of Open-Endedness» (OEE2).
**Ссылка.** http://workshops.alife.org/oee2/abstracts/stanley-soros-oee2-submission.pdf
**фрагмент** papers/stanley-oee2-subjectivity.pdf (OEE2 submission, sha256 cdf2e9b6…, 2026-11-28); «This paper examines whether one reason for this difficulty may be that open-endedness is in part a subjective notion… in the eye of the beholder» сверено дословно.
**Утверждение (пересказ).** Определение открытости «удивительно трудно зафиксировать»; часть трудности — в том, что
**оценка** зависит от наблюдателя.
**Что даёт нам.** Прямое подтверждение нашей практики: **предрегистрация** и **число** вместо оценки. Если мера
субъективна, единственный выход — записать метрику и предсказание **до** прогона.
**Что меняет.** `WORK-LOOPS.md` §10 и `PREDICTIONS.md`: это не формальность, а ответ на известную проблему.

---

### L-086 · Ограничение выживания **выводится** из графа процессов — и это уже сделано

```json
{
 "L": "L-086",
 "locator": {
  "doi": "10.1162/isal_a_00739",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1162/isal_a_00739",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/beer24-intrinsic-viability.pdf",
  "bytes": 3444604,
  "sha256": "1ae03c76d07032cc698707b0fddb94778cacd2ffef97ba7cc10ebbbb3871bb43",
  "retrieved_at": "2026-11-28T12:35:00Z",
  "via": "author-site-pdf",
  "via_detail": "авторская версия Beer, McShaffrey & Gaul, Proc. ALIFE 2024 (MIT Press, doi:10.1162/isal_a_00739, стр. 192-200); direct.mit.edu за Cloudflare-challenge, iris.uniroma1.it proceedings-PDF за JS-check — PDF взят с сайта первого автора rdbeer.pages.iu.edu/Papers/BeerALife2024.pdf (9 стр., совпадает со страницами сборника); аннотация и введение сверены дословно: «derive the intrinsic viability constraint of an emergent individual from its closed network of constitutive process interdependencies», «no explicit construction of the resulting intrinsic viability constraint has ever been carried out»"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Deriving The Intrinsic Viability Constraint of an Emergent Individual from First Principles",
  "year": 2024,
  "first_author": "Beer"
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": "копии текста нет в papers/"
}
```



**Кто.** «Deriving The Intrinsic Viability Constraint of an Emergent Individual from First Principles» (2024),
ALIFE, doi:10.1162/isal_a_00739.
**Ссылка.** https://doi.org/10.1162/isal_a_00739
**Проверено.** **фрагмент** авторский PDF Beer, McShaffrey & Gaul через rdbeer.pages.iu.edu (papers/beer24-intrinsic-viability.pdf, sha256 1ae03c76…, 2026-11-28); аннотация и введение сверены — интринзикное viability-ограничение выводится из операционного замыкания индивидуума на примере глайдера Game of Life.
**Утверждение (цитаты).** Граф включает «a total of **352 processes and 5 912 dependency links**»; «the same process may
appear multiple times but still have distinct identities because their dependencies differ». Работа **выводит
внутреннее ограничение выживания** (intrinsic viability constraint) индивида из первых принципов.
**Что даёт нам.** **Огромное:** направление 5.1 из `ZOOM-OUT-2` (совместимость ядра выживания и замыкания) **уже
занято**. Причём в масштабе, до которого мы не дотягиваем (352 процесса против наших ~10 частей).
**Что меняет.** `ZOOM-OUT-2` §5.1: переписать как «сверить», а не «сделать первыми». Наш шанс — **не** вывод
ограничения, а **измерение цены** этого ограничения (`F-023`).

---

### L-087 · Теория выживания на границе жизнь–смерть: заявка на недостающее

```json
{
 "L": "L-087",
 "locator": {
  "doi": "10.1038/s41540-026-00718-y",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://www.nature.com/articles/s41540-026-00718-y",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/mcshaffrey26-viability.xml",
  "bytes": 123080,
  "sha256": "31ce2582f93e27353fc18244ef18b8ce52ba7dadfaecd62defcb5ad09c7bafed",
  "retrieved_at": "2026-11-28T07:10:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC13280017 BioC full-text XML (McShaffrey, Agmon & Beer 2026, npj Syst Biol Appl, doi:10.1038/s41540-026-00718-y); «Computational biology needs a theory of viability that confronts the life-death boundary» сверено дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Matters of life and death in computational cell biology",
  "year": 2026,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** «Matters of life and death in computational cell biology» (2026), npj Systems Biology and Applications,
doi:10.1038/s41540-026-00718-y.
**Ссылка.** https://www.nature.com/articles/s41540-026-00718-y
**фрагмент** PMC13280017 BioC XML (papers/mcshaffrey26-viability.xml, sha256 31ce2582…, 2026-11-28); «we lack principles for how dynamics interact with them… Computational biology needs a theory of viability that confronts the life-death boundary» сверено дословно.
**Утверждение (пересказ).** «Many cell models deal with constraints for life's persistence, yet we lack **principles**
for how dynamics interact with them… **Computational biology needs a theory of viability** that confronts the life–death
boundary».
**Что даёт нам.** Прямое подтверждение, что **общая теория** пока не построена: модели есть, **принципов** нет. Это
наша ниша — не «ещё модель», а **свод принципов** с числами.
**Что меняет.** `ZOOM-OUT-2` §5.1: формулировка «свод принципов» вместо «теорема о совместимости».

---

### L-088 · Viability ≠ survival: различение, которого нам не хватало

```json
{
 "L": "L-088",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://apsframework.org/articles/viability-the-organising-principle-of-biological-persistence/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/aps-viability-survival.html",
  "bytes": 51921,
  "sha256": "ba42782e4321e7f3a9d2dfda0282cbb533a7163e484620b8b2b6f04655c4027b",
  "retrieved_at": "2026-11-28T07:55:00Z",
  "via": "publisher",
  "via_detail": "APS Publishing Platform HTML: viability-the-organising-principle (papers/aps-viability-survival.html) и constraint-how-organisation-becomes-persistence (papers/aps-constraint-closure.html); обе цитаты сверены дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "quoted passages",
    "to": "quoted passages"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Viability — The Organising Principle of Biological Persistence",
  "year": null,
  "first_author": null
 },
 "legacy": true,
 "legacy_reason": "запись написана до контракта 2026-11-21",
 "downgrade_reason": null
}
```



**Кто.** APS Publishing Platform: «Viability — The Organising Principle of Biological Persistence»; «Constraint — How
Organisation Becomes Persistence»; «Constraint Closure — What It Does and What It Does Not Do».
**Ссылка.** https://apsframework.org/articles/viability-the-organising-principle-of-biological-persistence/ ;
https://apsframework.org/articles/constraint-how-organisation-becomes-persistence/
**фрагмент** papers/aps-viability-survival.html + papers/aps-constraint-closure.html (APS Framework, sha256 ba42782e…/7188285d…, 2026-11-28); «Survival describes an outcome… whereas viability concerns the organisational conditions» и «Constraint closure occurs when constraints form networks of mutual dependence» сверены дословно.
**Утверждение (цитаты).** «**Survival** describes an **outcome** — the continued existence of a system — whereas
**viability** concerns the **organisational conditions** under which continued functioning remains possible». «Constraint
closure occurs when constraints form **networks of mutual dependence**».
**Что даёт нам.** Чистое различение, которого у нас не было: наша «жизнь» — это **outcome** (сколько шагов), а
«выживание» в их смысле — **условия** (набор состояний). Это ровно `F-024` (ядро) против нашей метрики шагов.
**Что меняет.** `POSITIVE.md`: развести «продолжительность» и «условия продолжения»; первое — измерено, второе —
вычислимо.

**Триаж AUD-T3 (2026-12-06): правка метаданных + перезаякоривание, уровень доступа не понижается.** «first_author» «Constraint — How» — артефакт парсинга (начало заголовка второй статьи, Constraint — How Organisation Becomes Persistence); автора на странице APS нет → null. Год 2010 ничем не подтверждается (дат на странице нет) → null. Источник — объясняющий сайт (APS Publishing Platform), не рецензируемое издание, поэтому различение выживание/жизнеспособность перезаякорено на первичные источники реестра: L-065 (Aubin 1990, SIAM J. Control Optim. 28:749-788 — ядро выживания, определение), L-025 (Montévil & Mossio 2015, JTB 372:179-191 — замыкание ограничений), L-086 (Beer, McShaffrey & Gaul 2024, ALIFE — intrinsic viability constraint из замкнутой сети конститутивных зависимостей), L-087 (McShaffrey, Agmon & Beer 2026, npj Syst Biol Appl — «moves the conditions for survival front-and-center», viability space decomposition). Уровень fragment_read остаётся: обе цитаты верифицированы дословно по артефактам, источник различения — вторые руки.

---

---

## B. Банк формул

Все формулы записаны **в наших символах**; столбец «как у них» — их обозначения, если известны.

### F-001 · Кумулятивная опасность и жизнь
**Линии.** smert

```
H(T) = ∫₀ᵀ μ(t) dt          смерть наступает при H(T) = 1   (63.2-й перцентиль, НЕ средняя)
μ(t) = μ₀ + λδt             при линейном росте повреждения
⇒ μ₀T + (λδ/2)T² = 1        наше уравнение жизни (FINDING-297)
средняя E[T] = ∫₀^∞ exp(−H(t)) dt
```
**Откуда.** надёжностная рамка: L-001, L-010.
**Что важно.** Форма распределения — **Вейбулл с k = 2 (Рэлей)** в пределе `μ₀ → 0`; при `μ₀ > 0` — не чистый Вейбулл.
**Наши числа.** `T(H=1)` = 348 / 261 / 129; **средние** = 332.7 / 253.8 / 127.8; измерено 339 / 258 / 128.

### F-002 · Порог доли удержания
**Линии.** porog

```
Dₙ₊₁ = h·Dₙ + δ·T          рекуррентность повреждения по поколениям
D* = δ·T / (1 − h)         конечное плато при h < 1
h ≥ 1                      плато нет (рост)
```
**Откуда.** L-005 (Chao 2010), L-014.
**Наши числа.** плато 2.02 / 3.28 / 5.80 / 8.68 для `h` = 0.90 / 0.95 / 0.98 / 0.99.

**Поправка 25.11.2026.** Эти числа — **не плато и не воспроизводимы**. Поиск по репозиторию не нашёл
ни скрипта, ни прогона, из которых они получены (единственное вхождение — эта строка). Проверка по
формуле: если бы это были неподвижные точки `δ·T/(1−h)`, произведение `δ·T` было бы общим, а оно
падает в 2,3 раза (0,202 / 0,164 / 0,116 / 0,0868). При `δ·T = 0,2` записанные значения совпадают с
`D_n = δ·T·(1 − h^n)/(1 − h)` при `n ≈ 33 / 43 / 57`, то есть это **снимки на конечном горизонте**.
Настоящие пределы при `δ·T = 0,2`: **2 / 4 / 10 / 20**. Горизонт в исходной записи не указан, поэтому
числа нельзя повторить; пользоваться следует пределами, а если нужен снимок — указывать `n` и `δ·T`.
Подробный разбор: `docs/UNITS-AUDIT.md` §4, `docs/FINDING-343.md`.

### F-003 · Самоограничение повреждения (корневой закон)
**Линии.** porog

```
λ·D² + μ₀·D = δ/(1 − h)                 равновесие: рост = смертность
D* = ( −μ₀ + √(μ₀² + 4λδ/(1−h)) ) / (2λ)
режимы:  h < 1 − δ/(μ₀D):  D* ≈ δ/(μ₀(1−h))      ЛИНЕЙНЫЙ
         иначе:            D* ≈ √( δ/(λ(1−h)) )   КОРНЕВОЙ  (показатель −1/2)
```
**Откуда.** наше (`FINDING-308`, `309`); в литературе формы не встречено (L-005, L-009 — проверить).
**Наши числа.** проверено на семи точках, ≤3 %; корневой режим — только с `h ≥ 0.97`.

### F-004 · Цена поддержания и замыкание
**Линии.** obmen

```
приход = c_y·σ·p·f̄            доход формы
расход = f₀ + μ·n + κ·n²/p     поддержание + починка + издержки
жива ⟺ приход ≥ расход
```
**Откуда.** L-012 (DEB), L-013 (Pirt).
**Наше.** §4.4 и §4.10 — та же схема с геометрией.

**Интерпретация (25.11.2026).** `n` — масса (г), `p` — безразмерная доля; иначе уравнение допускает
второе прочтение (`n` — число особей в шт), где `μ` и `κ` имеют другие единицы. Разбор и таблица двух
вариантов: `docs/UNITS-AUDIT.md` §5.

### F-005 · Доля ресурса в поддержание (правило κ)
**Линии.** obmen

```
энергия = κ·E   на поддержание сомы
        + (1−κ)·E  на рост и размножение
```
**Откуда.** L-012.
**Наше.** `income − maintenance` против `Σ u_i·cost_i` — та же схема без роста.


### F-006 · Складка Chao и её универсальный масштаб
**Линии.** porog

```
порог:            Πλ = 1/6            (Π — время повреждения, λ — темп)
асимметрия a:     сдвигает порог в [1/6, 1/2]
при h → h_c:      D*  конечно
                  dD*/dh ~ (h_c − h)^(−1/2)
                  T_senescence ~ (h_c − h)^(−1/2)
                  N(ε)·√ε → 1.706
```
**Откуда.** L-023 (реконструкция Chao 2010 по обзору).
**Что это значит для нас.** `√` — **не наше**: это универсальный масштаб складки (saddle-node, интермиттентность
I типа). Наш вклад может быть только в **типе перехода** (L-024).

### F-007 · Порог ошибок
**Линии.** proshloe

```
σ · q^ν = 1        граница удержания информации (общая форма по ревью)
L_max ≈ ln(σ) / (1 − q)        классическая оценка
```
**Откуда.** L-029.
**Наше.** `h = 1` **не** равно этому порогу; нужен перевод переменных (Q-024).

### F-008 · Viability kernel
**Линии.** vybor

```
Viab(K) = { x₀ ∈ K : ∃ траектория x(·), x(0) = x₀, x(t) ∈ K ∀t ≥ 0 }
```
**Откуда.** L-028.
**Наше.** `q_min` — проекция этого множества на ось `q`, а не само множество.

### F-009 · Замыкание ограничений (структурное)
**Линии.** svoi-usloviya
**Единицы.** вершины и степени — штуки; мера замыкания — доля вершин в наибольшей SCC, безразмерная (0…1).
**Проверка.** `EXP-CLOSURE-MEASURE` (`FINDING-319`): цепочка 0.25, частичный цикл 0.75, замкнутый цикл 1.0.

```
для каждого ограничения Cᵢ:  ∃ j ≠ i : Cᵢ зависит от Cⱼ
                             ∃ k ≠ i : Cₖ зависит от Cᵢ
```
**Откуда.** L-025.
**Наше.** §4.10 («части зависят друг от друга») — это условие **в графе**, а не неравенство в бюджете.

### F-010 · RAF
**Линии.** organizaciya

```
R' ⊆ R  есть RAF, если
  ∀ r ∈ R': катализатор r ∈ (молекулы, порождённые R' из food set F)
  все реагенты r строятся из F
```
**Откуда.** L-027.
**Наше.** Ни один из наших механизмов пока не проверен на это условие.

### F-011 · Ниша и её изменение
**Линии.** svoi-usloviya

```
ΔR = R_original − R_modified          эко-подпись (ecosystem signature)
НАБРОСОК, А НЕ ФОРМУЛА: R не определена (вектор откликов? набор признаков? индекс?), опоры в карте
нет (0 из 1125 ячеек), единицы «1» верны только для безразмерной R. Проверено и записано:
FORMULA-NICHE.md. До определения R формулу нельзя ни посчитать, ни опровергнуть.
```
**Откуда.** L-034.
**Наше.** `spent = 0` — вырожденный случай `ΔR = 0` при полном самообеспечении.

### F-012 · Многоуровневый отбор (Прайс)
**Линии.** organizaciya

```
Δz̄ = Cov(w, z)/w̄ + E[w·Δz]/w̄
```
**Откуда.** L-031 (Queller & Strassmann).
**Наше.** Пока не используется; нужен, если появится организация с разделением.

### F-013 · Цепь рождения–смерти и «честная вероятность» как медиана
**Линии.** individualnost

```
π(i) = π(0) · Π_{j<i} p_j / Π_{j≤i} q_j          стационарное распределение
±1 шаг, ρ = p/q < 1, стенка снизу:  π(n) = (1−ρ)ρⁿ
медиана m  ⇒  ρ ≈ 2^(−1/(m+1)),   p* = ρ/(1+ρ)

m = 4/10/16  →  p* = 0.4654 / 0.4843 / 0.4898
время релаксации ~ (√q − √p)^(−2) ≈ 5·10³ шагов при p ≈ 0.49
```
**Откуда.** `L-049`, `L-013`; внешний разбор 2026-11-20.
**Предсказание до прогона:** измеренная `p*` **зависит от `N`**; если поколений меньше релаксации — мерим транзиент.

### F-014 · Порог полосы без возвращающей силы
**Линии.** vybor, porog

```
δ_c ≈ σ_g · √(2 ln N)
σ_g ≈ 0.1, N ≈ 10³  →  δ_c ≈ 0.37   (середина нашего окна 0.2…0.5)
```
**Откуда.** `L-041`. **Различитель:** зависимость `δ_c` от `N`.
**Проверка различителя — провалена (2026-11-24, `FINDING-339`).** Измеренная нейтральная точка мутации
`p_grow*` (`FINDING-221`, 0.27) при смене числа мутаций `N` от 200 до 20 000 **не выросла**, как требовала
бы формула (предсказание +0.120), а **упала** на −0.028: 0.269 / 0.268 / 0.267 / 0.246 / 0.241.
Значит `p_grow*` — не `δ_c`: это точка баланса роста и удаления. Сама формула в своей области не проверена
и остаётся `hypothesis`.

### F-015 · Sizer / adder / timer
**Линии.** individualnost

```
s_d = a·s_b + b        a = 0 (sizer), 1 (adder), 2 (timer)
s_b' = (a/2)·s_b + b/2
устойчивость распределения  ⟺  |a| < 2
стационарная дисперсия      =  σ²/(1 − (a/2)²)
```
**Откуда.** `L-041`.

### F-016 · Цена страховки (Тулджапурак)
**Линии.** vybor

```
log λ_s ≈ log λ̄ − σ²/(2λ̄²)
```
**Откуда.** `L-038`. **Предрегистрируемое число** для Q-019.

### F-017 · Порог ошибок Эйгена
**Линии.** proshloe

```
σ·q^ν > 1        граница;   μ_c = ln σ / ν
```
**Откуда.** `L-048`. **Не равно** нашему `h = 1`.

### F-018 · Показатель и порядок нелинейности
**Линии.** porog

```
ε = a·x^k  ⇒  x ~ ε^(1/k)     показатель = 1/(порядок ведущего члена)
два линейных канала:  ε = (a+b)x  ⇒  показатель 1  (НЕ 1/2)
два квадратичных:     ε = (Σb)x²  ⇒  показатель 1/2
```
**Откуда.** `L-050`-контекст, внешний разбор; **опровергает** нашу гипотезу `1/(m+1)`.

### F-019 · Критерий равновесия Chao (подтверждён локатором)
**Линии.** porog

```
симметричное деление (a = 1):   Πλ ≤ 1/6      критерий существования равновесия
Πλ = 0.10  →  равновесие есть (пример из статьи)
Πλ > 1/6   →  уравнение не имеет вещественного решения
асимметрия a сдвигает границу
```
**Откуда.** `L-051` (PLOS figures + глава ASU). **IMPORTED 02.12:** критерий `Πλ ≤ 1/6` — дословная цитата Chao 2010 (проверено по полному тексту `papers/chao10-damage-load.xml`, `docs/NOVELTY-F002-F006-F019.md`). Это НЕ наша формула: заявка на новизну невозможна в принципе.
**Наше.** `h = 1` — **другой параметр**; перевод через `a` (`L-054`) — открытая работа.

### F-020 · Надёжность: Гомпертц, Макегам и плато из избыточности
**Линии.** smert

```
Гомпертц:      μ(x) = R · e^(αx)          удвоение примерно каждые 8 лет взрослой жизни
Макегам:       μ(x) = μ₀ + R · e^(αx)     начальная смертность + возрастная компонента
Плато:         при исчерпании избыточности число работоспособных элементов падает,
               и μ выходит на уровень, заданный архитектурой (не экспонента)
```
**Откуда.** `L-055`, `L-056`.
**Наше.** Наш `μ = floor + rate·(1−q)^p + λ·damage` — **феноменологическая** версия: `floor` играет роль плато,
но он **взят извне**. Надёжностная рамка выводит и то и другое.

### F-021 · Правило κ и приоритет поддержания
**Линии.** obmen

```
поток ассимиляции J_A делится:  κ·J_A → поддержание сомы,  (1−κ)·J_A → рост и размножение
голодание:  κ·J_A < J_M   ⇒   поддержание платится из ветви (1−κ), рост останавливается
запас оплачивает поддержание, пока не исчерпан
```
**Откуда.** `L-059`.
**Наше.** Наш бюджет `income − maintenance ≥ Σ u_i·cost_i` — та же схема **без роста**; различие: у нас второе
назначение — **запас против засухи**, у них — потомство.
**Проверка различия — тождество, а не тест (2026-11-24, `FINDING-340`).** При эндогенной κ
(`κ = maintenance/income`) величины `ρ_s` и `ρ_s^κ` совпадают тождественно (разница 5·10⁻¹⁷), то есть две
«гипотезы» — одна формула. Различить записи можно только при **экзогенной** κ: тогда граница по доходу —
сдвиг `0.615` (абсолютная схема) против пропорции `0.03` (κ = 0.5).

### F-022 · Замыкание как свойство графа
**Линии.** svoi-usloviya

```
граф зависимостей ограничений:  вершины C = {c₁…cₙ},  ребро cᵢ → cⱼ  «cᵢ зависит от cⱼ»

условие отсутствия источников и стоков (формула из L-061, СЛАБЕЕ замыкания):
                                 ∀ c ∈ C:  indeg_C(c) ≥ 1  и  outdeg_C(c) ≥ 1
усиление (наша гипотеза):        подграф C сильно связен
мера (предложение):              доля вершин в наибольшей сильно связной компоненте
```
**Откуда.** `L-060`, `L-061`.
**Граница интерпретации.** SCC/отсутствие источников и стоков — только топологические признаки.
Они НЕ гарантируют, что сеть может работать: нужны доступные food/resources, положительные потоки,
баланс вещества/энергии, каталитические зависимости и ограничения мощностей. Сильная связность —
кандидат на структурное замыкание, но не operational closure и не достаточное условие жизнеспособности.

**Наше.** Это превращает «участие в формировании собственных условий» в топологическую меру:
доля узлов в крупнейшей SCC. Её нельзя называть степенью материального самоподдержания без
отдельного flux-feasibility/RAF теста.

### F-023 · Двойственная задача и смысл цены
**Линии.** granica

```
прямая:   max  cᵀv      при  S·v = 0,  l ≤ v ≤ u          (S — стехиометрия, v — потоки)
двойственная:  min  uᵀy⁺ + lᵀy⁻   при  Sᵀ·y ≥ c,  y свободна
y — двойственные переменные (теневые цены);
    физический смысл — химические потенциалы (L-062)

инварианты состояния: левое ядро S: {w : wᵀS = 0}, ẋ = S·v
                 → d(wᵀx)/dt = wᵀS·v = 0, то есть wᵀx сохраняется (L-064)
сдвиг двойственных цен: Sᵀ(y + αw) = Sᵀy, то есть y не уникален вдоль w
НЕ следует: wᵀv постоянно — это неверно для потока v
```
**Откуда.** `L-062`, `L-064`.
**Наше.** «Цена кожи» = компонента `y` ограничения на мембрану. Сдвиг `y → y + αw` оставляет ограничения
двойственной задачи неизменными, поэтому сравнивать абсолютные компоненты `y` можно только после фиксации
калибровки/gauge. **Предсказание:** выбранная нормированная компонента цены может быть кусочно-постоянной
и менять значение при смене активного базиса; это проверяется параметрическим LP, а не следует из одного
условия `wᵀS=0`.

### F-024 · Ядро выживания и его граница
**Линии.** vybor

```
K — множество ограничений (например, q ≥ q_min, w ≥ 0)
V(K) = { x₀ ∈ K : ∃ траектория x(·), x(0)=x₀, x(t) ∈ K  ∀t ≥ 0 }        ядро выживания
дискретная детерминированная аппроксимация:
  K₀ = K, K_{i+1} = K_i ∩ F⁻¹(K_i)                       (убывающая последовательность)
управляемая/робастная версия:
  K_{i+1} = {x ∈ K_i : ∃a ∈ A_self(x), ∀u ∈ U, f(x,a,u) ∈ K_i}

граница выживания:   ∂V_α = ∂{ параметры : система остаётся в K навсегда }
наша «полоса»  →  проекция V(K) на ось alpha
ширина полосы  →  расстояние между границами ∂V по этой оси
```
**Единицы.** `K`, `V` — множества состояний (не числа); `F` — отображение шага (безразмерное); `alpha` и `band` — доля дохода, безразмерные.
**Проверка.** **не проведена.** Нужен прогон: построить `K` по бюджету, итерировать `K_{i+1} = K_i ∩ F⁻¹(K_i)` до сходимости, спроецировать `V(K)` на ось доли и сравнить ширину с измеренной полосой 3–10 %. Это и есть эксперимент 1.1 плана.
**Ограничение.** Первая итерация корректна для фиксированного детерминированного отображения без собственного выбора и возмущений.
Для политики самого организма нужен контролируемый predecessor: действие должно принадлежать доступному самому организму
множеству `A_self(x)`, а внешнее воздействие проверяется через `∀u ∈ U`. Нельзя подставлять всеведущий внешний контроллер.
Полный текст первоисточника L-065 в просмотренной выборке не найден (2026-11-24, OpenAlex `closed`); самостоятельная
верификация по первоисточнику остаётся открытой.
**Откуда.** `L-065`, `L-066`.
**Наше.** Наша полоса (3–10 %) — не «допуск», а **толщина** `V(K)` вдоль оси доли. Это проверяемо вычислением.

### F-025 · ITI: разложение временной информации
**Линии.** proshloe

```
временная целостность:   I(X_t ; X_{t+1})
не аддитивная гипотеза без условий, а chain rule для выбранного разбиения Z=(E,M,C):
  I(Y ; E,M,C) = I(Y ; E) + I(Y ; M | E) + I(Y ; C | E,M)
  E — переменные среды; M — память/состояние самого индивида; C — коллективные переменные.
  Это точная декомпозиция при заданном порядке, но не доказательство независимости/причинности вкладов.

индивидуальность  ~  доля I_ind + I_col  в общей временной информации
```
**Откуда.** `L-067`, `L-069`.
**Наше.** Chain rule — тождество, а не найденный механизм индивидуальности. Условная информация
`I(Y;M|E)` измеряет добавочную предсказательную информацию памяти сверх среды в выбранном описании;
причинную роль памяти нельзя выводить из mutual information — нужна интервенция памяти с контролем среды.
Для наших рядов: `q(t)`, `w(t)`, число живых, поле. Нужны перестановочный нуль, блокировка памяти и
контроль доступности информации самому агенту.

### F-026 · Зерно среды задаёт тип bet-hedging
**Линии.** vybor

```
крупное зерно (катастрофа общая для всех, мало независимых решений):
      приспособленность накапливается МУЛЬТИПЛИКАТИВНО  →  консервативный bet-hedging
      (жертва средним ради снижения дисперсии)
мелкое зерно (решения независимы, много событий):
      накопление АДДИТИВНО  →  дисперсия усредняется, «оптимизм» допустим
```

**Наш критерий (`Q-019`)**: переключать **общность катастрофы** при одинаковом среднем и смотреть, **сдвигается ли**
оптимум по среднему. Сдвиг в сторону меньшего среднего = bet-hedging; отсутствие сдвига = эффект Йенсена.

**Статус (25.11.2026).** Собственная конструкция, а не извлечение: критерий `Q-019` придуман нами (переключать общность катастрофы при одинаковом среднем и смотреть, сдвигается ли оптимум). «Откуда» поэтому пуст. Поиск источника 25.11.2026 (Europe PMC, `openAccess=Y`, запросы про bet-hedging и зерно среды) подходящей цитаты не дал — см. `docs/ANCHOR-AUDIT.md`.

### F-027 · Цена роста против цены удержания
**Линии.** obmen

```
рост площади:      dA/dt = k_inc · [липид]_вне − γ · A          (L-073)
рост объёма:       осмос, движим автокаталитической реакцией
деление:           при достижении соотношения A/V (или критического размера)
проницаемость:     P = P(состав),  есть порог cvc                 (L-074)

наше:   цена УДЕРЖАНИЯ целости  c·d·q_min   ≠   цена РОСТА площади k_inc·[липид]
```
**Откуда.** `L-073`, `L-074`.
**Наше.** Наш `c ≤ 1` — про **удержание**; у протоклеток вопрос про **рост**. Это разные бюджеты, и их нельзя путать.

### F-028 · Adder, sizer и линии родства
**Линии.** individualnost

```
правило:            s_d = a·s_b + b        (a = 0 sizer, 1 adder, 2 timer)
adder в числах:     CV²_s = ln 4 − 1 ≈ 0.386      (при beta = 1/2)
                    ВНИМАНИЕ: это свойство МОДЕЛИ С ШУМОМ добавки ≈ 0,5, а не правила s_d = a·s_b + b;
                    при нулевом шуме CV_s = 0, а наблюдаемое CV_h ≈ 0,07…0,09 в 4–5 раз ниже (FORMULA-ADDER.md)
наблюдаемое:        CV_h ≈ 0.07…0.09              (малая стохастика деления)

линия родства:      forward  — среднее НЕ зависит от CV ошибки деления
                    backward — среднее РАСТЁТ с CV
```
**Откуда.** `L-077`, `L-078`, `L-079`.
**Наше.** Измерять надо **явно названную** линию; иначе сравнение с 0.386 недействительно.

### F-029 · Нормальные формы и размытие перехода
**Линии.** porog

```
saddle-node:      ẋ = r + x²          (касание → пара корней)
transcritical:    ẋ = r·x − x²
pitchfork:        ẋ = r·x − x³        (нужна симметрия)

несовершенная складка с несовершенством ε:
      переход размыт на ширину  Δ ~ ε^(2/3)      (классический результат, L-082)
```
**Единицы.** `r` — 1/время; `x` — состояние, безразмерное; `eps` — параметр несовершенства, безразмерный; `Delta` — ширина перехода, в единицах `x`.
**Проверка.** **не проведена.** Закон `Delta ~ eps^(2/3)` взят из литературы (`L-082`), у нас своего измерения показателя нет. Что нужно: серия прогонов с разным `eps` и измерение ширины перехода; ожидаемый показатель 2/3.
**Ограничение.** Смешивать с нашим `h = 1` нельзя: у нас полюс, у Chao складка (`GAP-02`).
**Откуда.** `L-080`…`L-082`.
**Наше.** Наш «порог `h = 1`» — **полюс**, а не складка; но в конечной системе он всё равно **размыт**, и у размытия
есть **свой показатель**, который можно измерить.

### F-030 · Метрики открытости (если понадобятся)
**Линии.** organizaciya

```
изменение (novelty):     прирост числа ячеек за шаг (коммит);
                         Левенштейн между поколениями НЕ ИСПОЛЬЗУЕТСЯ — у карты нет поколений,
                         она растёт непрерывно (проверено: FORMULA-OPENNESS.md, раздел про операциональность)
разнообразие:            энтропия Шеннона по типам
сложность:               колмогоровская (аппроксимация сжатием)
MODES:                   набор из нескольких метрик динамики
```
**Откуда.** `L-084`, `L-085`.
**Наше.** Мы **не** заявляем открытость; если заявим — начинать с MODES и предрегистрации, потому что сама оценка
признана **субъективной**.

### F-031 · Внутреннее ограничение выживания из графа
**Линии.** granica

```
граф процессов:      вершины P (процессы), рёбра — зависимости; |P| = 352, рёбер 5912 (пример L-086)
внутреннее ограничение выживания:  множество конфигураций, при которых
      граф зависимостей остаётся самоподдерживающимся

наше:  q ≥ q_min, w ≥ 0 — гипотеза грубой проекции этого множества на две оси (не выведенное равенство)
```
**Откуда.** `L-086`, `F-022`.
**Наше.** Мы считаем **outcome** (шаги), они — **условия** (`L-088`). Связка: наши пороги = **проекция** их
ограничения.

---

### F-033 · Квадратичный закон хвоста вымирания и его CAP-скейлинг
**Линии.** porog, smert

```
закон хвоста (D-Q7l):   P(p) = exp(A − B·p − C·p²),  κ(p) = B + 2·C·p
заморожено (gb=0.4, d=0.001, фит по теории p ∈ [0.10, 0.15]):
      A = 0.385916, B = 6.120862, C = 225.925592
CAP-структура (D-Q7m):  lnP = a0 − CAP·(β·p + γ·p²),  B = CAP·β, C = CAP·γ
измерено:               β = 0.0148/0.0153/0.0152, γ = 0.5691/0.5648/0.5638
                        на CAP = 200/400/800 (поправки 0.2–0.6%)
```

**Откуда.** `FINDING-DQ7l` (квадратичный показатель, LlQ1 11/11, LlQ2 4/4),
`FINDING-DQ7m` (CAP-скейлинг, MqQ1 9/9, MqQ2 5/5), модули `Medium.TailLaw` и
`Medium.CapScale`.
**Статус вывода.** Форма **феноменологическая**: получена на DP-теории и
подтверждена out-of-sample, из первых принципов не выведена. `NOT-CLAIMED`:
глубже `p = 0.17` не измерено.
**Что здесь определение, а не закон.** «B, C ∝ CAP» выполняется тождественно:
при любом ненулевом горизонте найдутся `β = B/CAP`, `γ = C/CAP`
(`Medium.TailCapComposition.cap_split_free`). Измеримое содержание — не
линейность, а **независимость наклона `γ = C/CAP` от горизонта**
(`Medium.TailCapComposition.capLinear_iff_cross`, эмпирика D-Q7m).
**Чего не хватает для теоремы.** Определения горизонта как числа шагов с
однородным пер-шаговым законом: арифметическое ядро есть
(`Medium.TailCapComposition.horizon_sum_scales`), сама однородность шага
(i.i.d.-предположение DP-машины) в репозитории не определена нигде.

---

### F-032 · Стационарная ёмкость ремонта: порог и доступность upkeep
**Линии.** porog, smert

```
непрерывная capacity-модель:
  dC/dt = (C0 - C)/tau - gamma*d*C
  C* = C0/(1 + tau*gamma*d)
  capacity-upkeep (ОТДЕЛЬНАЯ гипотеза): cR*C* <= E
      <=> cR <= E*(1 + tau*gamma*d)/C0
текущий Rust Compartment (дискретный ledger, другая цена):
  C_{n+1} = max(0, C_n + (C0-C_n)/tau - gamma*D*C_n)
  q_{n+1} = min(1, (1-q_decay)*q_n + doneₙ)
  energy charge = p_q*doneₙ, p_q = repair_cost (энергия / единицу целостности)
  член capacity-upkeep p_C*C_n в текущем Rust НЕ списывается
выведенное граничное требование при q_min:
  C_min,derived = q_decay*q_min/repair_scale
```
**Адреса объявления (Lean).** Порог коллапса — `Medium.collapse_threshold`
(`laws/Medium/RepairCapacity.lean`): `C* <= Cmin <-> gamma* <= gamma`,
`gamma* = (C0 - Cmin)/(tau*d*Cmin)`, равенство включено; `Medium.collapse_threshold_pos`
даёт `gamma* > 0` при `0 < Cmin < C0`. Пол ремонта из износа границы —
`Medium.CompartmentDiscrete.repair_capacity_floor_iff`:
`decay*q_min <= repairScale*C <-> repairCapacityFloor decay q_min repairScale <= C`.
Связи с объявлениями — `lab/lean-formula-links.json` (`review_status: main_accepted`).
**Откуда.** `docs/FORMULA-REPAIR-CAPACITY.md`; формализация и Lean-воспроизведение — `SUB-S3-formulas-v2-1`.
Стационарная цена `c_R*C*` относится только к optional capacity-upkeep модели и НЕ совпадает с реализованной Rust ценой `p_q*done`. Для текущего Rust физический порог мощности выводится из потока восстановления границы; `F-024` остаётся отдельным условием membership ядра выживания.

### F-034 · Порог цены замыкания: сколько может стоить единица целости
**Линии.** porog, granica

```
required(P) = P * (w * q_min)          поток, который требует износ при поле q_min
required(P) <= I * q_min
  <=>  P * (w * q_min) <= I * q_min
  <=>  P <= P* = I / w                 при q_min = 1 это L1 статьи
drift(S, P) = P*w - I
  t(P) = S/(P*w - I) при P > P*        смерть от пустого запаса, не от границы
  t(P) = 1 при S = 0 и P >= P*         пустое плечо умирает в первом же шаге
```

**Адреса объявления (Lean).** Форма неравенства — `Medium.CompartmentDiscrete.boundary_repair_price_ceiling_iff`
(`laws/Medium/CompartmentDiscrete.lean:150`): из `0 < decay`, `0 < qmin` следует
`price*(decay*qmin) <= surplus <-> price <= surplus/(decay*qmin)`. Минимальный поток, который не
даёт целости провалиться, — `Medium.CompartmentDiscrete.boundary_floor_iff_at_floor`; оплата из
потока не уменьшает запас — `Medium.CompartmentDiscrete.energy_non_decreasing_when_repair_affordable`.
Связи с объявлениями — `lab/lean-formula-links.json` (`review_status: main_accepted`).

**Откуда.** `docs/FORMULA-PRICE-CEILING.md`; прогон `results/experiments/EXP-CWPSTAR`
(`core/src/bin/exp_pstar_cliff.rs`), прогноз заморожен в `docs/PREREG-CLAIM-PSTAR.md`.
Теорема даёт ФОРМУ неравенства над `ℝ`, а не числа: пороги 400/500/600 — арифметика `I/w`
в конкретной кинетике движка (`closure_dyn.rs`), и совпадение ℝ-арифметики с f64-арифметикой
движка не доказано ни теоремой, ни прогоном.

### F-035 · Организация как предикат: `Closed ∧ SelfMaintaining`

```
COT (Dittrich & Speroni di Fenizio, L-042):
  Enabled(C, r)         := (∀ m ∈ r.inputs, m ∈ C) ∧ (∀ m ∈ r.catalysts, m ∈ C)
  Closed(N, C)          := ∀ r ∈ N.rxn, r.Enabled C → ∀ m ∈ r.outputs, m ∈ C
  UsedUp(N, C, m)       := ∃ r ∈ N.rxn, r.Enabled C ∧ m ∈ r.inputs
  Produced(N, C, m)     := ∃ r ∈ N.rxn, r.Enabled C ∧ m ∈ r.outputs
  SelfMaintaining(N, C) := ∀ m, m ∈ C → UsedUp N C m → Produced N C m
  Organization(N, C)    := Closed N C ∧ SelfMaintaining N C
```

**Адреса объявления (Lean).** Определение — `Medium.COT.Organization`
(`laws/Medium/Organization.lean:196`). Решатель — `Medium.organization_iff_organizationB`
(`laws/Medium/Organization.lean:286`): через него зарегистрирован `Decidable`, поэтому `decide`
решает **то же** `Organization`, а не его дубликат. Положительный пример — `Medium.raf_organization`
(`laws/Medium/Organization.lean:585`): в RAF-сети `[food, a, b]` организация есть. Негативные
контроли: `Medium.closed_not_selfmaintaining` (`laws/Medium/Organization.lean:617`) — та же сеть без
притока замкнута, но не самоподдерживается; `Medium.raf_catalyst_dropped_rejects`
(`laws/Medium/Organization.lean:603`) — снятый катализатор разрушает организацию;
`Medium.union_not_organization` (`laws/Medium/Organization.lean:636`) — объединение двух организаций
организацией не обязано быть. Связи с объявлениями — `lab/lean-formula-links.json` (семь записей,
`review_status: main_accepted`, поле `file` стоит). Узел определения в графе — `DEF-11`.

**Откуда.** `docs/FORMULA-COT-ORGANIZATION.md`; формальная сторона —
`laws/Medium/Organization.lean` (43 `theorem`, 0 `sorry`, core Lean без Mathlib), sha256 файла
`e03fcb6622da2fc2236e16f503460bfd94aba5f5e0dbd59e767cbffff7356021`. Это **определение и его
свойства**, не закон о мире: ни одного измерения запись не заявляет, прогона у неё нет и быть не
может (почему это не стало клеймом — `docs/PROBLEMS.md` P-207, дефект схемы опоры).
Линия словаря v1 не назначена намеренно: `organizaciya` в `kg/lines.json` — это организация
**с разделением** (`DEF-04`), а COT-организация — предикат химии; склеить два разных предмета под
одним словом значило бы повторить дрейф определений. `MassMaintaining` (`Definition 6`) и решётка
организаций (`Definition 12`) здесь не заявлены: первое требует LP, вторая числа не даёт.

### F-036 · Потолок наследственности: починка описания держит сложность, самоописание урезает
**Линии.** closure, granica

```
errFlux μ L        = μ * L                       поток ошибок на описание длины L
maintainable μ r L := errFlux μ L <= r           починка мощности r покрывает поток
ceiling μ r        = r / μ                       сколько символов починка удерживает

maintainable μ r L  <=>  L <= r/μ                 (μ > 0)  условие роста сложности: μ·L < repair_G
r = 0               <=>  L = 0                   без починки удерживается только пустое описание
μ = 0               =>   ∀ L, maintainable       потолка нет
maintainable μ r (L+1) <=> μ <= r - μ·L          рост на символ требует запаса не меньше цены

selfFlux μ κ L      = (μ + κ) * L                символ платит и за свою починку
selfMaintainable μ κ r L <=> L <= r/(μ + κ)      потолок самоописания
κ > 0               =>   r/(μ + κ) < r/μ         строго ниже
(ceiling - selfCeiling)/ceiling = κ/(μ + κ)      потерянная доля не зависит от r
σ⁻¹ < exp(-μ·L)     <=>  μ·L < ln σ              quasispecies-якорь
```

**Адреса объявления (Lean).** `Medium.Heredity.maintainable_iff_le_ceiling`
(`laws/Medium/HeredityCeiling.lean:76`) — эквивалентность удержания и потолка; `no_repair_only_empty`
(`:82`) — без починки только пустое описание; `error_free_unbounded` (`:93`) — при `μ = 0` потолка нет;
`growable_iff_slack` (`:113`) — условие роста на символ; `ceiling_mono_repair` / `ceiling_antitone_error`
(`:100`/`:106`) — монотонность потолка; `self_maintainable_iff` (`:120`) — потолок самоописания;
`self_ceiling_lt` (`:127`) — строгость штрафа `κ > 0`; `self_share_lost` (`:133`) — потерянная доля
`κ/(μ+κ)`; `faithful_gt_inv_iff` (`:147`) — quasispecies-якорь. Числовые свидетельства:
`witness_ceilings` (`:153`), `witness_share_lost` (`:160`), `witness_self_shrinks` (`:166`).
Связи с объявлениями — `lab/lean-formula-links.json` (`review_status: main_accepted`).

**Откуда.** `docs/FORMULA-HEREDITY-CEILING.md`; формальная сторона — `laws/Medium/HeredityCeiling.lean`
(13 `theorem`, 0 `sorry`, аксиомы ⊆ `{propext, Classical.choice, Quot.sound}`). Сверка арифметики в
`f64` — `core/tests/heredity_ceiling.rs` (5 тестов, зелёные), это **не** эксперимент: проверено только,
что `f64` не расходится с `ℝ` на числах записи. Числа модели: при `μ = 0.02`, `κ = 0.005`, `r = 1.2`
потолок `60`, потолок самоописания `48`, потерянная доля `1/5`; описание длины `50` удерживается без
самоописания и не удерживается с ним. Различающего наблюдения у формы нет: `κ` (цена самоописания) в
движке не параметризован, поэтому прогон `p*(δ)` из `D-Q12` — дело кампании, а до него запись держится
доказательством, а не измерением (`no_lab_implication_reason`). Переноса на биохимию полимераз нет
(`NC-LF-004`); актуализация длинных описаний не заявляется (`NC-LF-002`).

## C. Соответствия: наше ↔ литература

| наше | что это оказывается | записи |
|---|---|---|
| §4.7 цена кожи `c·d·q_min` | член поддержания (Pirt, DEB) + геометрия | L-012, L-013, F-004 |
| §4.9 «плательщики 1.00» | **следствие постановки** (u = 0 = не чинится) | — |
| §4.10 цена границы/глубины | бюджетное неравенство DEB | L-012, F-005 |
| §4.11 разделение через поток | автокаталитическое самоподдержание (Piedrafita) | L-021 |
| §4.12 «жизнь = 1/μ» | кумулятивная опасность; Вейбулл k = 2 | L-001, L-010, F-001 |
| §4.12 прошлое (339/258/128) | **frailty / vitality** | L-011 |
| §4.12 порог `h = 1` | порог доли удержания (Chao) | L-005, F-002 |
| §4.12 корневой закон | **снято:** `√` — универсальный масштаб складки (Chao) | L-023, F-006 |
| §4.13 выбор/полоса | **insurance / cliff-edge** | L-007, L-008 |
| §4.14 две опасности | статический вывод Tomasik в динамике | L-014 |
| §9.1 «нет организации с разделением» | **замкнутость ограничений** (Moreno–Mossio); химотон (Gánti); chemical organizations | L-015, L-016, L-025, L-026 |

---

## D. Чего в литературе, по нашим данным, **нет** (там наша модель может дать число)

> **Обновлено 2026-11-20 после второго обзора.** Прежний список начинался с «формы расходимости у порога» — **это
> снято**: `√` у порога — универсальный масштаб складки (L-023, F-006).

1. **Сшивка «повреждение + граница» в один бюджет** — **главный кандидат** (L-037): у моделей старения нет цены
   мембраны, у протоклеточных моделей нет наследования повреждения.
2. **Тип перехода**: смертность как канал удаления превращает складку в непрерывную расходимость (L-024) — это
   утверждение о механизме, а не о масштабе.
3. **Цена границы как функция её целости** (`c·d·q_min`) — в DEB цена постоянна, у протоклеток её нет (L-033).
4. **Полоса допуска как сечение viability kernel** (L-028) — проверяемо, и в литературе так не сформулировано.
5. **Числа для полосы** (3 %, 10 %) — у L-007 и L-035 качественно.

## E. Что читать первым (для следующего агента)

| порядок | запись | зачем |
|---|---|---|
| 1 | **L-009** Karin–Alon 2019 | решает судьбу единственного кандидата на новизну |
| 2 | **L-015** Moreno–Mossio | решает, наш ли критерий слона |
| 3 | **L-005** Chao 2010 полный текст | есть ли у них расходимость у порога |
| 4 | **L-014** Tomasik 2024 | предел `c ≤ 1` |
| 5 | **L-010, L-011** надёжность и frailty | язык и предшественники «прошлого» |

---

## F. Журнал файла

| дата | что сделано |
|---|---|
| 2026-11-20 | файл заведён; 22 записи, 5 формул; источники — два поисковых сеанса и три внешних отзыва. **Полный текст читался только у L-007**; остальное — аннотации и вторые руки |
| 2026-11-20 | **круг 013 (новое направление)**: `L-086`…`L-088`, `F-031` — внутреннее ограничение выживания **уже выведено** из графа процессов (352 процесса, 5912 связей); различение **viability ≠ survival** |
| 2026-11-20 | **круг кампании 012**: `L-083`…`L-085`, `F-030` — симуляция против реализации; метрики открытости и их субъективность. **Кампания 12 областей пройдена** |
| 2026-11-20 | **круг кампании 011**: `L-080`…`L-082`, `F-029` — нормальные формы трёх бифуркаций; **несовершенная бифуркация** размывает переход с показателем **2/3** |
| 2026-11-20 | **круг кампании 010**: `L-077`…`L-079`, `F-028` — forward/backward линии дают разные средние; adder предсказывает `CV² = ln 4 − 1 ≈ 0.386` |
| 2026-11-20 | **круг кампании 009**: `L-073`…`L-076`, `F-027` — рост мембраны лимитирован **внешним** липидом; проницаемость как компромисс с порогом; критерий метаболизма; эффект матрицы |
| 2026-11-20 | **круг кампании 008**: `L-070`…`L-072`, `F-026` — зерно среды и число независимых решений задают **тип** bet-hedging; приближение Тулджапурака даёт цену дисперсии числом |
| 2026-11-20 | **круг кампании 007**: `L-067`…`L-069`, `F-025` — ITI как **вычислимая мера** индивидуальности; причинная критика требует **интервенций**, а они у нас есть |
| 2026-11-20 | **круг кампании 006**: `L-065`, `L-066`, `F-024` — ядро выживания и его **граница**; наша «полоса» = проекция ядра, её ширина = расстояние между границами |
| 2026-11-20 | **круг кампании 005**: `L-062`…`L-064`, `F-023` — двойственные цены = **химические потенциалы**; COT как структурная рамка; инвариант из **левого ядра** стехиометрии |
| 2026-11-20 | **круг кампании 004**: `L-060`, `L-061`, `F-022` — замыкание ограничений как **свойство графа** (process-enablement graphs, 2025); появляется вычислимая мера третьего потолка |
| 2026-11-20 | **круг кампании 003**: `L-057`…`L-059`, `F-021` — баланс «асимметрия против починки» (PNAS 2023), кривые выживания из оптимального распределения, правило κ и приоритет поддержания |
| 2026-11-20 | **круг кампании 002**: `L-055`, `L-056`, `F-020` — надёжность объясняет **и Гомпертца, и плато**; плато подтверждено как феномен, а не артефакт |
| 2026-11-20 | **круг кампании 001**: `L-051`…`L-054`, `F-019`; порог `Πλ = 1/6` подтверждён локатором; найдены протоклетки с асимметричным делением (2024) и стохастическая модель старения (2019) |
| 2026-11-20 | **третий обзор (сетевой разбор очереди)**: добавлены `L-038`…`L-050`, `F-013`…`F-018`; опровергнут закон `1/(m+1)`, порог переклассифицирован в **полюс**; см. `docs/SYNTHESIS-2026-11-20.md` |
| 2026-11-20 | **второй обзор**: добавлены `L-023`…`L-037`, формулы `F-006`…`F-012`; снят кандидат на новизну `√`; §D переписан — главный пробел теперь **сшивка повреждения и границы** |
| 2026-11-29 | **L-037 закрыт поиском**: три готовых запроса + три уточняющих (OpenAlex); ближайшие кандидаты (bioRxiv 446302, Front. Aging SAI-обзор PMC11137231) проверены по полному тексту — единого бюджета «повреждение+граница» нет; пересечение пусто, линия наша |

### L-089 · Minimal Conditions for Protocell Stationary Growth

```json
{
 "L": "L-089",
 "locator": {
  "doi": "10.1162/artl_a_00165",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W1941562954",
  "pmid": null,
  "url": "https://doi.org/10.1162/artl_a_00165",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/bigan15-protocell-stationary.pdf",
  "bytes": 1266917,
  "sha256": "73f4c354828878700d81fe1c40339c42ae06f6a4003adcda146505941d15e4da",
  "retrieved_at": "2026-11-28T07:31:00Z",
  "via": "publisher",
  "via_detail": "Artificial Life (MIT Press), Bigan, Steyaert & Douady 2015, doi:10.1162/artl_a_00165; живой MIT Press за challenge — PDF из web.archive.org snapshot mitpressjournals.org 20210303; «each moiety must be fed… each siphon is fed» — дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": "b73cd7168aa7f06fdaeaf53b2c2ca5a1fca6ef64294ca7a3e8a7a58f2077c29c",
 "bibliographic": {
  "title": "Minimal Conditions for Protocell Stationary Growth",
  "year": 2015,
  "first_author": "Erwan Bigan"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Minimal Conditions for Protocell Stationary Growth (2015). Erwan Bigan; Jean‐Marc Steyaert; Stéphane Douady
**Ссылка.** https://doi.org/10.1162/artl_a_00165
**Проверено.** **фрагмент**: MIT Press PDF через web.archive.org snapshot 20210303 (direct.mit.edu отдаёт challenge), papers/bigan15-protocell-stationary.pdf, 2026-11-28; «self-replication of a chemical system encapsulated within a membrane growing from within is possible without any explicit feature such as autocatalysis or metabolic closure» и «A necessary condition is that each moiety must be fed, and a sufficient condition is that each siphon is fed» — дословно; минимальные топологические условия (moiety/siphon) подтверждены.
**Утверждение.** минимальные условия стационарного роста протоклетки: топологическое условие на химическую сеть, а не баланс энергии
**Что даёт нам.** — (суждение не сделано).

### L-090 · The “protocell”: A mathematical model of self-maintenance

```json
{
 "L": "L-090",
 "locator": {
  "doi": "10.1016/0303-2647(86)90008-0",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2004037730",
  "pmid": null,
  "url": "https://doi.org/10.1016/0303-2647(86)90008-0",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-11-27T07:20:00Z",
  "via": "pubmed-efetch",
  "via_detail": "eutils.ncbi.nlm.nih.gov efetch db=pubmed id=3801605 (abstract text)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "8809a277f22f6cc9289f6257a8edfc8080e28cf2b2f0e137876e27b73da5aa0b",
 "bibliographic": {
  "title": "The “protocell”: A mathematical model of self-maintenance",
  "year": 1986,
  "first_author": "Helmut Schwegler"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** The “protocell”: A mathematical model of self-maintenance (1986). Helmut Schwegler; Kazuaki Tarumi
**Ссылка.** https://doi.org/10.1016/0303-2647(86)90008-0
**Проверено.** **аннотация** PubMed/efetch (PMID 3801605), 2026-11-27, sha256 8809a277f22f…; полный текст не читался.
**Утверждение.** самоподдержание протоклетки как динамика с подвижной границей и обратной связью, а не арифметическое условие
**Что даёт нам.** — (суждение не сделано).

### L-091 · Synergistic effects of repair, resilience and retention of damage determine the conditions for replicative ageing

```json
{
 "L": "L-091",
 "locator": {
  "doi": "10.1038/s41598-020-58444-2",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W3003628019",
  "pmid": null,
  "url": "https://doi.org/10.1038/s41598-020-58444-2",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/borgqvist20-repair-resilience.xml",
  "bytes": 108090,
  "sha256": "259d798a402f4889092dbe5db03d5a5fe6475e955c98533a1af71f9dc402bf0f",
  "retrieved_at": "2026-11-28T06:40:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC6994596 BioC full-text XML (Borgqvist, Welkenhuysen & Cvijović 2020, Sci Rep, doi:10.1038/s41598-020-58444-2); abstract подтверждает синергию repair/resilience/retention damage для условий репликативного старения"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": "c9aa631adffeebb8170948f9230784453c1b168f2a4e5d088b30febf3044ee1d",
 "bibliographic": {
  "title": "Synergistic effects of repair, resilience and retention of damage determine the conditions for replicative ageing",
  "year": 2020,
  "first_author": "Johannes Borgqvist"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Synergistic effects of repair, resilience and retention of damage determine the conditions for replicative ageing (2020). Johannes Borgqvist; Niek Welkenhuysen; Marija Cvijović
**Ссылка.** https://doi.org/10.1038/s41598-020-58444-2
**фрагмент** PMC6994596 BioC XML (papers/borgqvist20-repair-resilience.xml, sha256 259d798a…, 2026-11-28); заголовок и abstract подтверждают: repair, resilience и retention of damage совместно определяют условия репликативного старения.
**Утверждение.** ремонт, устойчивость и удержание повреждения одновременно определяют условия репликативного старения
**Что даёт нам.** — (суждение не сделано).

### L-092 · Balance between asymmetric allocation and repair of somatic damage in unicellular life forms as an ancient form of r/K selection

```json
{
 "L": "L-092",
 "locator": {
  "doi": "10.1073/pnas.2400008121",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W4398794048",
  "pmid": null,
  "url": "https://doi.org/10.1073/pnas.2400008121",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/biba24-asymmetric-rk.xml",
  "bytes": 84278,
  "sha256": "77ea6a7f4a12efbcd072f9825ec59dda53a063bd937b68860ab6f3f50533d39d",
  "retrieved_at": "2026-11-28T07:10:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC11145259 BioC full-text XML (Biba, Wolf, Koonin & Rochman 2024, PNAS, doi:10.1073/pnas.2400008121); заголовок и significance подтверждают баланс асимметричного распределения и ремонта повреждений как r/K-стратегию"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "significance"
   }
  ]
 },
 "abstract_sha256": "ebabcff3082d5b89ad953d89a0f66a54e364de056ba8b01e029cb7a08ff6c842",
 "bibliographic": {
  "title": "Balance between asymmetric allocation and repair of somatic damage in unicellular life forms as an ancient form of r/K selection",
  "year": 2024,
  "first_author": "Dmitry Biba"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Balance between asymmetric allocation and repair of somatic damage in unicellular life forms as an ancient form of r/K selection (2024). Dmitry Biba; Yuri I. Wolf; Eugene V. Koonin; Nash D. Rochman
**Ссылка.** https://doi.org/10.1073/pnas.2400008121
**фрагмент** PMC11145259 BioC XML (papers/biba24-asymmetric-rk.xml, sha256 77ea6a7f…, 2026-11-28); заголовок «Balance between asymmetric allocation and repair of somatic damage in unicellular life forms as an ancient form of r/K selection» и significance подтверждают утверждение.
**Утверждение.** компромисс между асимметричным распределением повреждения и его ремонтом как стратегия популяции
**Что даёт нам.** — (суждение не сделано).

### L-093 · Autopoiesis: The organization of living systems, its characterization and a model

```json
{
 "L": "L-093",
 "locator": {
  "doi": "10.1016/0303-2647(74)90031-8",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2093020640",
  "pmid": null,
  "url": "https://doi.org/10.1016/0303-2647(74)90031-8",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/varela74.pdf",
  "bytes": 1195955,
  "sha256": "f5b8ae7ff67dd1cc95672455a86979d5c64e592b12941360d41b145f8946ac27",
  "retrieved_at": "2026-11-27T07:35:00Z",
  "via": "monoskop-pdf-scan-ocr",
  "via_detail": "Varela_Maturana_Uribe_1974_Autopoiesis.pdf (BioSystems 5:187-196), 10 стр., OCR rapidocr_onnxruntime по колонкам; цитаты верифицированы как подстроки OCR-текста"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [{"type": "page", "from": "187", "to": "196", "note": "OCR"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Autopoiesis: The organization of living systems, its characterization and a model",
  "year": 1974,
  "first_author": "Francisco J. Varela"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Autopoiesis: The organization of living systems, its characterization and a model (1974). Francisco J. Varela; Humberto R. Maturana; R. Uribe
**Ссылка.** https://doi.org/10.1016/0303-2647(74)90031-8
**Проверено.** **полный текст** скан PDF (monoskop-зеркало), 2026-11-27, sha256 f5b8ae7f…; все 10 страниц OCR'нуты по колонкам, ключевые разделы прочитаны, цитаты верифицированы (батч s7zer).
**Утверждение.** Varela, Maturana & Uribe 1974 — автопоэтическая организация: единство производится сетью продукций компонентов, участвующих в той же сети; организация не воплощена в свойствах компонентов; граница производится самой динамикой и создаёт условия для неё; самоподдержание первично, воспроизведение — логически и операционально вторично; аллопоэтические системы неавтономны.
**Что даёт нам.** «Автономный барьер» слона — это в точности требование VMU-1974: граница, произведённая динамикой, создающая условия для себя; организация (отношения) важнее компонентов; кристалл-подобная фиксация границы без самовоспроизводства = единство, но не автопоэзис — наш damage=1 порог без самовосстанавливающейся границы был бы аллопоэтическим.

### L-094 · Biological organisation as closure of constraints

```json
{
 "L": "L-094",
 "locator": {
  "doi": "10.1016/j.jtbi.2015.02.029",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2107475155",
  "pmid": null,
  "url": "https://doi.org/10.1016/j.jtbi.2015.02.029",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/montevil15-closure-constraints.pdf",
  "bytes": 691117,
  "sha256": "db728480eee0a144b43140508b9e1976b15be2018919b5a643e600e5c5b0abda",
  "retrieved_at": "2026-11-28T07:21:00Z",
  "via": "repository",
  "via_detail": "HAL author deposit hal-01192916 (Montévil & Mossio 2015, JTB 372:179-191, doi:10.1016/j.jtbi.2015.02.029), файл получен через web.archive.org snapshot 20240513 (hal.science отдаёт 403); «constraints realise closure, i.e. mutual dependence» — дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": "2875e9cc69fc532b616922ab01f3ee14eeb2b0e61bea88418d089064222d3c0f",
 "bibliographic": {
  "title": "Biological organisation as closure of constraints",
  "year": 2015,
  "first_author": "Maël Montévil"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Biological organisation as closure of constraints (2015). Maël Montévil; Matteo Mossio
**Ссылка.** https://doi.org/10.1016/j.jtbi.2015.02.029
**Проверено.** **фрагмент**: HAL-депозит hal-01192916 (авторская версия JTB 2015), papers/montevil15-closure-constraints.pdf через Wayback, 2026-11-28; «constraints realise closure, i.e. mutual dependence such that they both depend on and contribute to maintaining each other» — дословно; каноническая запись, дубль L-025.
**Утверждение.** Montévil & Mossio 2015 — организация как замыкание ограничений; словесная рамка «организация оплачивает свои ограничения»
**Что даёт нам.** — (суждение не сделано).

### L-095 · Detecting autocatalytic, self-sustaining sets in chemical reaction systems

```json
{
 "L": "L-095",
 "locator": {
  "doi": "10.1016/j.jtbi.2003.11.020",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W1995205814",
  "pmid": null,
  "url": "https://doi.org/10.1016/j.jtbi.2003.11.020",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/hordijk04-raf-sets.pdf",
  "bytes": 1100792,
  "sha256": "013fda2a4417bde596ef05427e3636fb8da5cbe11048f7443b44064835340e93",
  "retrieved_at": "2026-11-28T08:05:00Z",
  "via": "repository",
  "via_detail": "author-hosted PDF: math.canterbury.ac.nz/~m.steel/Non_UC/files/research/autocatalytic-edited.pdf (Hordijk & Steel, JTB, doi:10.1016/j.jtbi.2003.11.020); «polynomial-time algorithm», RAF-наборы и irreducible subsystems сверены дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "algorithm sections"
   }
  ]
 },
 "abstract_sha256": "af58bbfccf244c5807f18ac1617c73c00c5e1099c7a6f7f2846a4fd8f2ae4a71",
 "bibliographic": {
  "title": "Detecting autocatalytic, self-sustaining sets in chemical reaction systems",
  "year": 2004,
  "first_author": "Wim Hordijk"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Detecting autocatalytic, self-sustaining sets in chemical reaction systems (2003). Wim Hordijk; Mike Steel
**Ссылка.** https://doi.org/10.1016/j.jtbi.2003.11.020
**фрагмент** papers/hordijk04-raf-sets.pdf (author PDF, sha256 013fda2a…, 2026-11-28); «a polynomial-time algorithm that determines whether any given set of molecules, reactions and catalysations contains a subsystem that is both autocatalytic and able to be sustained» и определение RAF-сетов сверены дословно.
**Утверждение.** Hordijk & Steel 2004 — детекция автокаталитических самоподдерживающихся множеств (RAF)
**Что даёт нам.** — (суждение не сделано).

### L-096 · Asymmetric segregation of protein aggregates is associated with cellular aging and rejuvenation

```json
{
 "L": "L-096",
 "locator": {
  "doi": "10.1073/pnas.0708931105",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W1984571004",
  "pmid": null,
  "url": "https://doi.org/10.1073/pnas.0708931105",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/lindner08-protein-aggregates.html",
  "bytes": 329369,
  "sha256": "39e8868dfa27fa6ce107f204676d4448f7d5aa1649d2b6caff5e913d1b76e734",
  "retrieved_at": "2026-11-28T07:27:00Z",
  "via": "publisher",
  "via_detail": "PNAS 105(8):3076 (2008), Lindner, Madden, Démarez, Stewart & Taddéi, doi:10.1073/pnas.0708931105; PMC-запись содержит только front matter, полный HTML взят из web.archive.org snapshot 20210506; «>30% of the loss of reproductive ability» — дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "results/discussion"
   }
  ]
 },
 "abstract_sha256": "f40390e03121bbb204842d6b5c8b44d7bdea2c9aac77224eae0f362f2b24213f",
 "bibliographic": {
  "title": "Asymmetric segregation of protein aggregates is associated with cellular aging and rejuvenation",
  "year": 2008,
  "first_author": "Ariel B. Lindner"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Asymmetric segregation of protein aggregates is associated with cellular aging and rejuvenation (2008). Ariel B. Lindner; Richard Madden; Alice Démarez; Eric J. Stewart; François Taddéi
**Ссылка.** https://doi.org/10.1073/pnas.0708931105
**Проверено.** **фрагмент**: PNAS full-text HTML через web.archive.org snapshot 20210506 (PMC отдаёт только abstract, BioC — no result), papers/lindner08-protein-aggregates.html, 2026-11-28; «This accretion is associated with >30% of the loss of reproductive ability (aging)… asymmetric strategy whereby dividing cells segregate damage at the expense of aging individuals, resulting in the perpetuation of the population» — дословно; time-lapse/IbpA-эксперимент описан в results.
**Утверждение.** Lindner et al. 2008 — асимметричная сегрегация агрегатов связана со старением и омоложением
**Что даёт нам.** — (суждение не сделано).

### L-097 · THE MAINTENANCE OF THE ACCURACY OF PROTEIN SYNTHESIS AND ITS RELEVANCE TO AGEING

```json
{
 "L": "L-097",
 "locator": {
  "doi": "10.1073/pnas.49.4.517",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2062776142",
  "pmid": null,
  "url": "https://doi.org/10.1073/pnas.49.4.517",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/orgel63david.pdf",
  "bytes": 686846,
  "sha256": "69749f7761e7df721791c0d48d09058f45fae6acfc893b7614f5bd5bddbd1287",
  "retrieved_at": "2026-11-27T07:05:00Z",
  "via": "pmc-scanned-pdf",
  "via_detail": "PMC299893 PDF (pnas00171-0095.pdf) via davidson.edu course mirror; текстовый слой PDF, 5 стр. 517-521"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [{"type": "page", "from": "517", "to": "521"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "THE MAINTENANCE OF THE ACCURACY OF PROTEIN SYNTHESIS AND ITS RELEVANCE TO AGEING",
  "year": 1963,
  "first_author": "Leslie Eleazer Orgel"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** THE MAINTENANCE OF THE ACCURACY OF PROTEIN SYNTHESIS AND ITS RELEVANCE TO AGEING (1963). Leslie Eleazer Orgel
**Ссылка.** https://doi.org/10.1073/pnas.49.4.517
**Проверено.** **полный текст** PMC299893 (PDF-скан с текстовым слоем, зеркало davidson.edu), 2026-11-27, sha256 69749f77…; все 5 страниц прочитаны, цитаты верифицированы посимвольно (батч s7zep).
**Утверждение.** Оргель 1963 — катастрофа ошибок: аппарат точности повреждает сам себя. Полный текст уточняет: уравнение (1) — непрерывное dp/dt = a·p (p = p₀·e^{at}), катастрофа = частота ошибок, при которой необходимый для жизни процесс становится критически неэффективным; спасает только клеточный отбор — в тканях без деления селекции нет и накопление ошибок особенно опасно; автор ограничивает претензию («один источник прогрессивного ухудшения», не «механизм старения»).
**Что даёт нам.** Q-021: первоисточник самоссылки прочитан напрямую — она НЕ самоподдерживающаяся без отбора; наш случай (один компартмент, нет популяции с селекцией) — уязвимейший режим Оргеля, но наша граница damage=1 играет роль внешнего ареста, которого у него не было.

### L-098 · Stochastic modeling of aging cells reveals how damage accumulation, repair, and cell-division asymmetry affect clonal senescence and population fitness

```json
{
 "L": "L-098",
 "locator": {
  "doi": "10.1186/s12859-019-2921-3",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2961272871",
  "pmid": null,
  "url": "https://doi.org/10.1186/s12859-019-2921-3",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/song19-senescence.xml",
  "bytes": 76286,
  "sha256": "9c9af3b9fdc9658b27b062cf19a3a76cca14c61dfc9876e625665014050cf41d",
  "retrieved_at": "2026-11-28T06:40:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC6631810 BioC full-text XML (Song & Açar 2019, BMC Bioinformatics, doi:10.1186/s12859-019-2921-3); тот же артефакт, что у L-053 — модель повреждение+ремонт+асимметрия деления уже сверена"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": "5475aab1b456e5b6e17e3579f1cdff8bbecb56f89341888972428da424c6aa59",
 "bibliographic": {
  "title": "Stochastic modeling of aging cells reveals how damage accumulation, repair, and cell-division asymmetry affect clonal senescence and population fitness",
  "year": 2019,
  "first_author": "Ruijie Song"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Stochastic modeling of aging cells reveals how damage accumulation, repair, and cell-division asymmetry affect clonal senescence and population fitness (2019). Ruijie Song; Murat Açar
**Ссылка.** https://doi.org/10.1186/s12859-019-2921-3
**фрагмент** PMC6631810 BioC XML (papers/song19-senescence.xml, sha256 9c9af3b9…, 2026-11-28; тот же артефакт, что у L-053); abstract подтверждает: damage accumulation, repair и cell-division asymmetry влияют на clonal senescence и fitness.
**Утверждение.** Song & Acar 2019 — стохастическая модель старения: повреждение, ремонт, асимметрия деления
**Что даёт нам.** — (суждение не сделано).

### L-099 · Evolution of ageing

```json
{
 "L": "L-099",
 "locator": {
  "doi": "10.1038/270301a0",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W1993091967",
  "pmid": null,
  "url": "https://doi.org/10.1038/270301a0",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-11-27T07:20:00Z",
  "via": "pubmed-efetch",
  "via_detail": "eutils.ncbi.nlm.nih.gov efetch db=pubmed id=593350 (abstract text)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "ce70a680cd1f6bd8d3855ff23d46dc75ba771d278ca82e483d7e8195652c71c7",
 "bibliographic": {
  "title": "Evolution of ageing",
  "year": 1977,
  "first_author": "Thomas B. L. Kirkwood"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Evolution of ageing (1977). Thomas B. L. Kirkwood
**Ссылка.** https://doi.org/10.1038/270301a0
**Проверено.** **аннотация** PubMed/efetch (PMID 593350), 2026-11-27, sha256 ce70a680cd1f…; полный текст не читался.
**Утверждение.** Kirkwood 1977 — эволюция старения: компромисс ремонта и размножения
**Что даёт нам.** — (суждение не сделано).

### L-100 · Selforganization of matter and the evolution of biological macromolecules

```json
{
 "L": "L-100",
 "locator": {
  "doi": "10.1007/bf00623322",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2087895317",
  "pmid": null,
  "url": "https://doi.org/10.1007/BF00623322",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/eigen71.pdf",
  "bytes": 7655752,
  "sha256": "f51e8a9954652dc5166daad53acab986b3c8836697ff5f5004d972a927086e53",
  "retrieved_at": "2026-11-27T07:40:00Z",
  "via": "evolocus-pdf",
  "via_detail": "Eigen1971.pdf (Naturwissenschaften 58:465-523, англ. перевод), 59 стр.; прочитаны фрагменты §I-II (предпосылки, отбор, quality factor, error copies, hypercycle), цитаты верифицированы"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "section", "from": "§I.1-1.2"}, {"type": "section", "from": "§II.1-II.6"}, {"type": "section", "from": "Fig.13"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Selforganization of matter and the evolution of biological macromolecules",
  "year": 1971,
  "first_author": "Manfred Eigen"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Selforganization of matter and the evolution of biological macromolecules (1971). Manfred Eigen
**Ссылка.** https://doi.org/10.1007/BF00623322
**Проверено.** **фрагменты** полного текста (evolocus-зеркало PDF, 59 стр.), 2026-11-27, sha256 f51e8a99…; прочитаны §I–II и подписи рисунков, цитаты верифицированы (батч s7zer); §III–VI (стохастика, фазы) не читаны.
**Утверждение.** Eigen 1971 — самоорганизация требует замкнутого цикла реакций и каталитических связей; ошибка при репликации наследуема; master copy несёт «кометный хвост» error copies; точность держится отбором (член «repair of errors»/«back flow of information» пренебрежим для master copy); максимальная воспроизводимая информация Vmax·ln2 привязана к точности распознавания цифр; гиперцикл — связанные циклы стабилизируют, а не конкурируют.
**Что даёт нам.** Оргелю (L-097) не хватало механизма, удерживающего точность — у Эйгена это селекция по W_i со скользящим порогом; repair-поток в его уравнениях — «обратный поток информации», пренебрежимый для master copy, т.е. у Эйгена починка слабее отбора; наш контур имеет и то и другое — структурно богаче.

### L-101 · Statistical theory of asymmetric damage segregation in clonal cell populations

```json
{
 "L": "L-101",
 "locator": {
  "doi": "10.1016/j.mbs.2023.108980",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W4321202971",
  "pmid": null,
  "url": "https://doi.org/10.1016/j.mbs.2023.108980",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/pikovsky23-damage-segregation.xml",
  "bytes": 106079,
  "sha256": "10c712c8dec105cb61e75afa2bf8f381059669bbba82b2b016c3ececcb628155",
  "retrieved_at": "2026-11-28T07:13:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC9949173 BioC full-text XML (= arXiv:2302.08071, Math. Biosci. 2023, doi:10.1016/j.mbs.2023.108980): статистическая теория асимметричной сегрегации повреждений; хаотические lineage-траектории, фрактальные распределения, Frobenius-Perron"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": "19a77cd8f9276a19512126128eb9b1baecf3c5f8c7ea2fc3ce4dd927878f8078",
 "bibliographic": {
  "title": "Statistical theory of asymmetric damage segregation in clonal cell populations",
  "year": 2023,
  "first_author": "ARKADY S. PIKOVSKY"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Statistical theory of asymmetric damage segregation in clonal cell populations (2023). ARKADY S. PIKOVSKY; Lev S. Tsimring
**Ссылка.** https://doi.org/10.1016/j.mbs.2023.108980
**Проверено.** **фрагмент**: PMC9949173 BioC XML, papers/pikovsky23-damage-segregation.xml, 2026-11-28; аннотация и введение/модели прочитаны: ADS в одноклеточных, детерминированные правила дают хаотические траектории повреждения и фрактальные стационарные распределения (IFS/Frobenius-Perron). Связь с Chao 2010 подтверждена через модель 1a2a3a и ссылку [9].
**Утверждение.** Найдено при починке чужого DOI (внешний ответ приписал работе Chao 2010 неверный DOI): статистическая теория асимметричной сегрегации повреждения в клональных популяциях, 2023. Сама работа Chao 2010 по-прежнему не подтверждена — её DOI в ответе был ложным.
**Что даёт нам.** — (суждение не сделано).

### L-102 · A network theory of ageing: the interactions of defective mitochondria, aberrant proteins, free radicals and scavengers in the ageing process

```json
{
 "L": "L-102",
 "locator": {
  "doi": "10.1016/s0921-8734(96)90005-3",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2041793728",
  "pmid": null,
  "url": "https://doi.org/10.1016/S0921-8734(96)90005-3",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-11-27T07:20:00Z",
  "via": "pubmed-efetch",
  "via_detail": "eutils.ncbi.nlm.nih.gov efetch db=pubmed id=8649456 (abstract text)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "cffeb61ff0c90b423d29d0482871ef64730ae19cfae1b9555367d1ffa00a5a4c",
 "bibliographic": {
  "title": "A network theory of ageing: the interactions of defective mitochondria, aberrant proteins, free radicals and scavengers in the ageing process",
  "year": 1996,
  "first_author": "Axel Kowald"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** A network theory of ageing: the interactions of defective mitochondria, aberrant proteins, free radicals and scavengers in the ageing process (1996). Axel Kowald; Thomas B. L. Kirkwood
**Ссылка.** https://doi.org/10.1016/S0921-8734(96)90005-3
**Проверено.** **аннотация** PubMed/efetch (PMID 8649456), 2026-11-27, sha256 cffeb61ff0c9…; полный текст не читался.
**Утверждение.** Kowald & Kirkwood 1996 — сетевая теория старения: повреждение бьёт по системе удаления (scavengers), ремонт ремонтирует сам себя
**Что даёт нам.** — (суждение не сделано).

### L-103 · Self-maintenance and Self-reproduction in an Abstract Cell Model

```json
{
 "L": "L-103",
 "locator": {
  "doi": "10.1006/jtbi.2000.2121",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2010069344",
  "pmid": null,
  "url": "https://doi.org/10.1006/jtbi.2000.2121",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/ono00-abstract-cell.pdf",
  "bytes": 382933,
  "sha256": "32139dbbc938dcc5292ca79d77ea2a31440f4e60b7938d2c56a2618839daddef",
  "retrieved_at": "2026-11-28T12:30:00Z",
  "via": "author-site-pdf",
  "via_detail": "авторская версия Ono & Ikegami, JTB 206:243-253 (2000), doi:10.1006/jtbi.2000.2121, PMID 10966762; sacral.c.u-tokyo.ac.jp мёртв, а publications-страница — JS Google Sites без прямых PDF — PDF (~nono/book2/publications/jtb2000b.pdf) получен через web.archive.org snapshot 20031023142306 (CDX domain-запрос sacral.c.u-tokyo.ac.jp/*.pdf); аннотация и способы воспроизведения сверены дословно: «self-maintaining cell has the potential to reproduce itself spontaneously», «releases autocatalytic chemicals that create new cells outside the mother cell», «grows larger and divides itself into daughter cells by creating a new internal dividing membrane»"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "introduction"
   }
  ]
 },
 "abstract_sha256": "86b9b5f7c811481c5a31d275c8dbb094d5a193ddde0e3c4830626369ed0e9daa",
 "bibliographic": {
  "title": "Self-maintenance and Self-reproduction in an Abstract Cell Model",
  "year": 2000,
  "first_author": "Ono"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Self-maintenance and Self-reproduction in an Abstract Cell Model (2000). Naoaki Ono; Takashi Ikegami
**Ссылка.** https://doi.org/10.1006/jtbi.2000.2121
**Проверено.** **фрагмент** авторский PDF Ono & Ikegami через web.archive.org snapshot 20031023142306 (papers/ono00-abstract-cell.pdf, sha256 32139dbb…, 2026-11-28); аннотация и оба способа воспроизведения сверены дословно — метаболический цикл производит самосборочную мембрану, клетка либо выпускает автокаталитические химикалии наружу, либо делится внутренней мембраной.
**Утверждение.** Ono & Ikegami 2000 — самоподдерживающаяся клетка в абстрактной модели: метаболический цикл производит самосборочную мембрану, и показаны два способа самовоспроизведения в зависимости от подвижности химикалий.
**Что даёт нам.** — (суждение не сделано).

### L-104 · Thirty Years of Computational Autopoiesis: A Review

```json
{
 "L": "L-104",
 "locator": {
  "doi": "10.1162/1064546041255548",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2129280699",
  "pmid": null,
  "url": "https://doi.org/10.1162/1064546041255548",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/mcmullin04-computational-autopoiesis.pdf",
  "bytes": 216408,
  "sha256": "6ab9e596d27f31e307548ba006bd1a3e58ddb90165caae9af54e4454496075e6",
  "retrieved_at": "2026-11-28T07:27:00Z",
  "via": "author-site-pdf",
  "via_detail": "авторская версия Barry McMullin, «30 Years of Computational Autopoiesis: A Review» (Artificial Life 10(3) 2004, doi:10.1162/1064546041255548); MIT Press за challenge — PDF с eeng.dcu.ie через web.archive.org snapshot 20260403; цитирует Ono & Ikegami JTB 2000 (L-103)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "history/survey"
   }
  ]
 },
 "abstract_sha256": "298331aea217142570d50bfa39ae9f251e936c8ef818f07561665d6aec97646e",
 "bibliographic": {
  "title": "Thirty Years of Computational Autopoiesis: A Review",
  "year": 2004,
  "first_author": "Barry McMullin"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Thirty Years of Computational Autopoiesis: A Review (2004). Barry McMullin
**Ссылка.** https://doi.org/10.1162/1064546041255548
**Проверено.** **фрагмент**: author-hosted PDF McMullin (preprint к Artificial Life 10(3) 2004) через web.archive.org snapshot 20260403, papers/mcmullin04-computational-autopoiesis.pdf, 2026-11-28; «Computational Autopoiesis—the realisation of autopoietic entities in computational media—holds an important and distinctive role within the field of Artificial Life» — дословно; обзор истории Varela-Maturana-Uribe и более поздних реализаций прочитан частично.
**Утверждение.** McMullin & Varela 2004 — реимплементация автопоэзиса: вторичный источник уравнений Varela 1974
**Что даёт нам.** — (суждение не сделано).

### L-105 · Closure to efficient causation, computability and artificial life

```json
{
 "L": "L-105",
 "locator": {
  "doi": "10.1016/j.jtbi.2009.11.010",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2158631600",
  "pmid": null,
  "url": "https://doi.org/10.1016/j.jtbi.2009.11.010",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/cardenas10-closure-efficient-causation.pdf",
  "bytes": 890931,
  "sha256": "ef6c64b37105aa125227b05d364f5f1d2844ce98942727266e858421083f40ff",
  "retrieved_at": "2026-11-28T07:31:00Z",
  "via": "repository",
  "via_detail": "HAL author deposit hal-00564468, Cárdenas, Letelier, Gutiérrez, Cornish-Bowden & Soto-Andrade, Author's Accepted Manuscript JTB 263(1):79 (2010), doi:10.1016/j.jtbi.2009.11.010; hal.science 403 — PDF через web.archive.org snapshot 20200626"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "model/results"
   }
  ]
 },
 "abstract_sha256": "54410c5bf7ced90fa118d38659b635a0aec2b75445df995b2a0b3709594606f5",
 "bibliographic": {
  "title": "Closure to efficient causation, computability and artificial life",
  "year": 2010,
  "first_author": "María Luz Cárdenas"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Closure to efficient causation, computability and artificial life (2009). María Luz Cárdenas; Juan‐Carlos Letelier; Claudio Gutiérrez; Athel J. Cornish-Bowden; Jorge Antonio Soto-Andrade
**Ссылка.** https://doi.org/10.1016/j.jtbi.2009.11.010
**Проверено.** **фрагмент**: HAL-депозит hal-00564468 (AAM, JTB 2010) через web.archive.org snapshot 20200626, papers/cardenas10-closure-efficient-causation.pdf, 2026-11-28; «closure to efficient causation can certainly have computable models… autopoiesis… is claimed to have computable models (McMullin, 2004)» и различие organizational vs structural closure — дословно; раздел про hypersets/closure разобран.
**Утверждение.** Cárdenas et al. 2010 — замыкание организации в формальной модели (есть corrigendum 2011)
**Что даёт нам.** — (суждение не сделано).

### L-106 · Proteasome inhibition by lipofuscin/ceroid during postmitotic aging of fibroblasts

```json
{
 "L": "L-106",
 "locator": {
  "doi": "10.1096/fj.99-0843com",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2012221118",
  "pmid": null,
  "url": "https://doi.org/10.1096/fj.99-0843com",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/sitte2000-proteasome-lipofuscin.pdf",
  "bytes": 2587398,
  "sha256": "6c2898efac148b3fe3849d8aba8257d1d572a4c572d280890973710c38fcc979",
  "retrieved_at": "2026-11-22T02:22:34Z",
  "via": "wayback",
  "via_detail": "web.archive.org/web/20210816000912id_/faseb.onlinelibrary.wiley.com/doi/pdf/10.1096/fj.99-0843com"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {"type": "section", "from": "abstract", "to": "results"}
  ]
 },
 "abstract_sha256": "b5d9d6929ccee2e69aeb3b9ead1f97780de595b122f44a7094620cd765e1c090",
 "bibliographic": {
  "title": "Proteasome inhibition by lipofuscin/ceroid during postmitotic aging of fibroblasts",
  "year": 2000,
  "first_author": "Nicolle Sitte"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Proteasome inhibition by lipofuscin/ceroid during postmitotic aging of fibroblasts (2000). Nicolle Sitte; Michael Huber; Tilman Grune; Axel Ladhoff; Wolf‐Dietrich Doecke; Thomas Von Zglinicki
**Ссылка.** https://doi.org/10.1096/fj.99-0843com
**Проверено.** PDF Sitte et al. 2000 (FASEB J 14:1490-1498), 9 стр., через Wayback-снапшот Wiley; цитата дословно: «We found that proteasome is directly inhibited by lipofuscin/ceroid.» / «A close correlation has been reported between lipofuscin/ceroid accumulation and aging rate in several mammalian species despite widely differing maximum life spans».
**Утверждение.** Sitte et al. 2000 — липофусцин ингибирует протеасому: измеряемая связь груза повреждения и способности к удалению
**Что даёт нам.** — (суждение не сделано).

### L-107 · Lipofuscin inhibits the proteasome by binding to surface motifs

```json
{
 "L": "L-107",
 "locator": {
  "doi": "10.1016/j.freeradbiomed.2010.12.011",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W1980062352",
  "pmid": null,
  "url": "https://doi.org/10.1016/j.freeradbiomed.2010.12.011",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-11-27T07:20:00Z",
  "via": "pubmed-efetch",
  "via_detail": "eutils.ncbi.nlm.nih.gov efetch db=pubmed id=21167934 (abstract text)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "3c0d328dab7fd7e404f10d2d4dfcbb14859cbee4ef45e575bc78697ef456cf8a",
 "bibliographic": {
  "title": "Lipofuscin inhibits the proteasome by binding to surface motifs",
  "year": 2011,
  "first_author": "Annika Höhn"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Lipofuscin inhibits the proteasome by binding to surface motifs (2010). Annika Höhn; Tobias Jung; Stefanie Grimm; Betül Catalgol; Daniela Weber; Tilman Grune
**Ссылка.** https://doi.org/10.1016/j.freeradbiomed.2010.12.011
**Проверено.** **аннотация** PubMed/efetch (PMID 21167934), 2026-11-27, sha256 3c0d328dab7f…; полный текст не читался.
**Утверждение.** Höhn et al. 2011 — титрование протеасомы липофусцином: константа ингибирования как кандидат на ι
**Что даёт нам.** — (суждение не сделано).

### L-108 · Damage dynamics and the role of chance in the timing of E. coli cell death

```json
{
 "L": "L-108",
 "locator": {
  "doi": "10.1038/s41467-023-37930-x",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W4366278330",
  "pmid": null,
  "url": "https://doi.org/10.1038/s41467-023-37930-x",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/yang23-damage-chance.xml",
  "bytes": 88542,
  "sha256": "b07e750ab6bb9474f18e4f135c854a21bea43ccea8444d08ac5ec03513e43799",
  "retrieved_at": "2026-11-28T06:40:00Z",
  "via": "pmc-bioc-xml",
  "via_detail": "PMC10113371 BioC full-text XML (Yang et al. 2023, Nat Commun, doi:10.1038/s41467-023-37930-x); «noise is amplified by a rising production of damage that saturates its own removal» сверено дословно"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract",
    "to": "results"
   }
  ]
 },
 "abstract_sha256": "4b5d86ce670c0d988861f731158c4d24d22408beb290dc52471c0ebea5e4bb6c",
 "bibliographic": {
  "title": "Damage dynamics and the role of chance in the timing of E. coli cell death",
  "year": 2023,
  "first_author": "Yifan Yang"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Damage dynamics and the role of chance in the timing of E. coli cell death (2023). Yifan Yang; Omer Karin; Avi Mayo; Alon Bar; Xiaohu Song; Peipei Chen
**Ссылка.** https://doi.org/10.1038/s41467-023-37930-x
**фрагмент** PMC10113371 BioC XML (papers/yang23-damage-chance.xml, sha256 b07e750a…, 2026-11-28); «a stochastic mechanism in which noise is amplified by a rising production of damage that saturates its own removal» сверено дословно с abstract.
**Утверждение.** Damage dynamics and the role of chance in the timing of E. coli cell death (2023) — измеряемая динамика повреждения и насыщаемый ремонт
**Что даёт нам.** — (суждение не сделано).

### L-109 · Evolution of Swarm Robotics Systems with Novelty Search

```json
{
 "L": "L-109",
 "locator": {
  "doi": null,
  "arxiv": "1304.3362",
  "arxiv_version": "v1",
  "openalex": null,
  "pmid": null,
  "url": "https://arxiv.org/abs/1304.3362",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/gomes16-novelty-swarm-arxiv1304.3362.pdf",
  "bytes": 1793000,
  "sha256": "ebd7c28ee96b1a8e5be2d606759f811007340764688e656458887638b32adcb9",
  "retrieved_at": "2026-11-27T21:02:18Z",
  "via": "arxiv-pdf",
  "via_detail": "arXiv:1304.3362v1 (11 Apr 2013, Swarm Intelligence manuscript, 34 стр.); прочитаны abstract+intro+related work; цитаты сверены дословно: «solutions are rewarded based on their novelty, rather than their quality with respect to a predefined objective», «Due to the absence of a static objective, novelty search is unaffected by premature convergence»"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "section", "from": "abstract", "to": "related work"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Evolution of Swarm Robotics Systems with Novelty Search",
  "year": 2013,
  "first_author": "Jorge Gomes"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Evolution of Swarm Robotics Systems with Novelty Search (2013). Jorge Gomes; Paulo Urbano; Anders Christensen
**Ссылка.** https://arxiv.org/abs/1304.3362
**Проверено.** **фрагмент** arXiv PDF, 2026-11-27T21:02:18Z, abstract+intro+related work; две цитаты сверены дословно.
**Утверждение.** Evolution of Swarm Robotics Systems with Novelty Search (2013) — novelty search вознаграждает решения за новизну, а не за качество относительно предзаданной цели; отсутствие статической цели защищает от преждевременной сходимости
**Что даёт нам.** — (суждение не сделано).

### L-110 · A Dynamic Energy Budget (DEB) Model for the Keystone Predator Pisaster ochraceus

```json
{
 "L": "L-110",
 "locator": {
  "doi": "10.1371/journal.pone.0104658",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1371/journal.pone.0104658",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/pisaster14-deb.xml",
  "bytes": 182947,
  "sha256": "eb6525c309643d2c525c5a2a691d3dbb85775e23aa9d94e5501298c473decfae",
  "retrieved_at": "2026-11-27T21:12:21Z",
  "via": "pmc-xml",
  "via_detail": "PLoS ONE 9(8):e104658, PMC4148243 (Monaco, Wethey & Helmuth 2014); прочитаны abstract+model description+Fig.1+Table 1; κ=0.58±0.07 на соматическую ветвь, shrinkage при голодании; РАСХОЖДЕНИЕ: атом FAST-S8A-01 (literature/map/inbox/fast-s8a-atoms-20261127.jsonl) называет авторов «Hambrook, Menge, Walters, Davis & Washburn (2014)» по тому же DOI — фактические авторы Monaco/Wethey/Helmuth; атом подлежит исправлению лит-потоком"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "section", "from": "abstract", "to": "model description"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "A Dynamic Energy Budget (DEB) Model for the Keystone Predator Pisaster ochraceus",
  "year": 2014,
  "first_author": "Caitlin Monaco"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** A Dynamic Energy Budget (DEB) Model for the Keystone Predator Pisaster ochraceus (2014). Caitlin Monaco; David Wethey; Brian Helmuth
**Ссылка.** https://doi.org/10.1371/journal.pone.0104658
**Проверено.** **фрагмент** PMC XML, 2026-11-27T21:12:21Z, abstract+model description+Fig.1+Table 1.
**Утверждение.** A Dynamic Energy Budget (DEB) Model for the Keystone Predator Pisaster ochraceus (2014) — DEB-модель ключевого хищника: κ=0.58±0.07 на соматическую ветвь, shrinkage при голодании
**Что даёт нам.** — (суждение не сделано).


### L-111 · Extreme Value Theory and Applications (NIST SP 866)

```json
{
 "L": "L-111",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication866.pdf",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/nist-sp866-evt.pdf",
  "bytes": 16561869,
  "sha256": "a67e3adac28d7ae9825e2fbdcfab34994c3041c58cf4b7fb499e52c83ba8ded7",
  "retrieved_at": "2026-11-28T05:30:38Z",
  "via": "publisher-pdf",
  "via_detail": "NIST Special Publication 866, proc. Conf. on Extreme Value Theory and Applications vol.3 (Gaithersburg 1993, eds Galambos/Lechner/Simiu), nvlpubs.nist.gov; прочитаны разделы Statistics of Extremes (domain of attraction, characteristic largest value) и раздел нормировки Gumbel-экстремумов в pitting-приложении; OCR-слой скана местами повреждён"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [{"type": "section", "from": "Statistics of Extremes (domain of attraction)", "to": "pitting-depth normalization eq.(16)"}]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Extreme Value Theory and Applications (NIST SP 866)",
  "year": 1994,
  "first_author": "Galambos, Lechner & Simiu (eds)"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** NIST Special Publication 866 — сборник трудов конференции по EVT (том 3, 1994); статьи Smith (domain of attraction) и др.
**Ссылка.** https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication866.pdf
**Проверено.** **фрагмент** PDF, 2026-11-28, разделы EVT/домены притяжения и нормировка экстремумов.
**Утверждение (по фрагментам).** Наибольшее из n независимых наблюдений имеет CDF [F_X(x)]^n и при n→∞ сходится к одному из трёх доменов (Gumbel/Fréchet/Weibull); характерное наибольшее значение u_n определяется условием F_X(u_n)=1−1/n; константа нормировки для Gumbel-экстремумов записана как a_i=√(2 ln n).
**Что даёт нам.** Статистический якорь для F-014 (δ_c≈σ_g√(2 ln N)): порог «полосы без возвращающей силы» — оценка характерного максимума, а не постулат; зависимость от N логарифмически-слабая.
**Что меняет.** Карта: атомы FAST-S8I-01/02 (literature/map/inbox/fast-s8i-*).

---

### L-112 · Constraint closure: ограничения замыкаются во взаимозависимые сети

```json
{
 "L": "L-112",
 "locator": {
  "doi": null,
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://apsframework.org/articles/constraint-how-organisation-becomes-persistence/",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/aps-constraint-closure.html",
  "bytes": 31542,
  "sha256": "7188285d8ee30ee9582f6334c475af9cb1952b5e5e22b8e8131a13dd98f9c882",
  "retrieved_at": "2026-11-28T07:55:00Z",
  "via": "publisher",
  "via_detail": "APS Publishing Platform HTML «Constraint — How Organisation Becomes Persistence» (papers/aps-constraint-closure.html); «Constraint closure occurs when constraints form networks of mutual dependence» сверено дословно; артефакт сохранён в батче lit-3 как второй источник L-088, здесь выделена собственная запись-якорь (R9)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "quoted passages",
    "to": "quoted passages"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Constraint — How Organisation Becomes Persistence",
  "year": 2026,
  "first_author": null
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** «Constraint — How Organisation Becomes Persistence». APS Publishing Platform, APS Framework.
**Ссылка.** https://apsframework.org/articles/constraint-how-organisation-becomes-persistence/
**фрагмент** papers/aps-constraint-closure.html (APS Framework, sha256 7188285d…, 2026-11-28, батч lit-3); «Constraint closure occurs when constraints form networks of mutual dependence» и «Constraint closure explains how organisation becomes self-maintaining» сверены дословно.
**Утверждение.** Ограничения — не лимиты, а организованные отношения, направляющие активность в сохраняющее непрерывность русло; constraint closure — сеть взаимозависимых ограничений — делает организацию самоподдерживающейся и устойчиво персистентной.
**Что даёт нам.** — (суждение не сделано).

---

### L-113 · Hordijk, Steel & Dittrich 2018 — замкнутые RAF это химические организации

```json
{
 "L": "L-113",
 "locator": {
  "doi": "10.1088/1367-2630/aa9fcd",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1088/1367-2630/aa9fcd",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/hordijk18-raf-cot.pdf",
  "bytes": 1159597,
  "sha256": "4003cb107da8b334bee638a028843b88e906c53fb24b9373e34ccd0a0e33ad42",
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "open-access-pdf",
  "via_detail": "iopscience.iop.org/article/10.1088/1367-2630/aa9fcd/pdf (IOP, PAPER OPEN ACCESS), 14 страниц"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   },
   {
    "type": "section",
    "from": "1. Introduction"
   },
   {
    "type": "section",
    "from": "2. Methods (closed RAF)"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Autocatalytic sets and chemical organizations: modeling self-sustaining reaction networks at the origin of life",
  "year": 2018,
  "first_author": "Wim Hordijk"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Hordijk, W.; Steel, M.; Dittrich, P. (2018). *Autocatalytic sets and chemical organizations: modeling self-sustaining reaction networks at the origin of life.* New Journal of Physics 20(1): 015011.
**Ссылка.** https://doi.org/10.1088/1367-2630/aa9fcd
**Проверено.** **фрагмент**: papers/hordijk18-raf-cot.pdf (iopscience.iop.org/article/10.1088/1367-2630/aa9fcd/pdf (IOP, PAPER OPEN ACCESS), 14 страниц, sha256 4003cb10…), 2026-12-05T08:35:00Z; дословные цитаты найдены машинным поиском в файле (правило C11 в literature/anchors/check_anchors.py); места: Abstract (с. 1); 1. Introduction (с. 2).
**Утверждение (цитата).** «In particular, we show that so-called closed RAFs are chemical organizations, but that the converse is not necessarily true.» Вторая цитата: «This corrects a minor error in Contreras et al (2011), by showing that only closed autocatalytic subsets are chemical organizations.»
**Что даёт нам.** Ближайшая опора волны F: связывает RAF (L-027, L-043, L-095) с химическими организациями (L-026, L-042, L-063). Направление связи важнее самого факта: организация шире замкнутой RAF, поэтому «замкнутость по процессам» из L-060 нельзя молча отождествлять с RAF.
**Что меняет.** В карте появляется мост RAF↔COT, которого не было (L-026 и L-043 стояли рядом без ребра). В коде — ничего.

### L-114 · Steel, Hordijk & Smith 2013 — наименьшая RAF NP-трудна, irrRAF полиномиальны

```json
{
 "L": "L-114",
 "locator": {
  "doi": "10.1016/j.jtbi.2013.04.032",
  "arxiv": "1212.4450",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1016/j.jtbi.2013.04.032",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/steel13-minimal-raf.pdf",
  "bytes": 507649,
  "sha256": "38ea11498117cca0dfbc473866870c74e5266e4192df3eadbe9dc407640c64db",
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "arxiv-preprint-pdf",
  "via_detail": "arxiv.org/pdf/1212.4450 — препринт печатной статьи J. Theor. Biol. 332:96-107 (2013), 28 страниц"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   },
   {
    "type": "section",
    "from": "1. Introduction"
   },
   {
    "type": "section",
    "from": "4. Algorithmic questions"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Minimal autocatalytic networks",
  "year": 2013,
  "first_author": "Mike Steel"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Steel, M.; Hordijk, W.; Smith, J. (2013). *Minimal autocatalytic networks.* Journal of Theoretical Biology 332: 96-107.
**Ссылка.** https://doi.org/10.1016/j.jtbi.2013.04.032
**Проверено.** **фрагмент**: papers/steel13-minimal-raf.pdf (arxiv.org/pdf/1212.4450 — препринт печатной статьи J. Theor. Biol. 332:96-107 (2013), 28 страниц, sha256 38ea1149…), 2026-12-05T08:35:00Z; дословные цитаты найдены машинным поиском в файле (правило C11 в literature/anchors/check_anchors.py); места: Abstract (с. 1); Abstract (с. 1); 4.1 (с. 7).
**Утверждение (цитата).** «While it is easy to determine whether a chemical reaction system contains an RAF (in which case there is a unique largest one [13]), we prove that finding a smallest RAF is an NP-hard problem.» Вторая цитата: «However, irreducible RAFs (irrRAFs) can be constructed in polynomial time, and we show it is possible to determine in polynomial time whether a bounded size set of these irrRAFs contain the smallest RAFs within a system.»
**Что даёт нам.** Закрывает долг L-043, где NP-полнота минимальной irrRAF стояла «из вторых рук»: теперь это первый автор, дословно.
**Что меняет.** Ничего в коде; L-043 не переписан задним числом (правило реестра), вместо этого появилась запись-первоисточник L-114.

### L-115 · Weller-Davies, Steel & Hein 2020 — цена ограничения: замкнутая RAF NP-полна

```json
{
 "L": "L-115",
 "locator": {
  "doi": "10.1016/j.mbs.2020.108365",
  "arxiv": "1910.09051",
  "arxiv_version": null,
  "openalex": null,
  "pmid": "32360772",
  "url": "https://doi.org/10.1016/j.mbs.2020.108365",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/weller20-combinatorial-arxiv.pdf",
  "bytes": 1672260,
  "sha256": "ddaa376f6a831207e55d5c24488cd61f4f2cc73903c9e45d62530ca03559d288",
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "arxiv-preprint-pdf",
  "via_detail": "arxiv.org/pdf/1910.09051 — препринт тех же трёх авторов под заголовком «Combinatorial results for network-based models of metabolic origins», 29 страниц; печатная работа вышла как Math. Biosci. 325:108365"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   },
   {
    "type": "section",
    "from": "1. Introduction"
   },
   {
    "type": "section",
    "from": "4. Closed RAFs"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Complexity results for autocatalytic network models",
  "year": 2020,
  "first_author": "Oliver Weller-Davies"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": "Текст прочитан по препринту arXiv:1910.09051, чей заголовок отличается от печатного. Тождество работы установлено по авторам и содержанию, не по заголовку, поэтому confidence понижена до medium."
}
```

**Кто.** Weller-Davies, O.; Steel, M.; Hein, J. (2020). *Complexity results for autocatalytic network models.* Mathematical Biosciences 325: 108365.
**Ссылка.** https://doi.org/10.1016/j.mbs.2020.108365
**Проверено.** **фрагмент**: papers/weller20-combinatorial-arxiv.pdf (arxiv.org/pdf/1910.09051 — препринт тех же трёх авторов под заголовком «Combinatorial results for network-based models of metabolic origins», 29 страниц; печатная работа вышла как Math. Biosci. 325:108365, sha256 ddaa376f…), 2026-12-05T08:35:00Z; дословные цитаты найдены машинным поиском в файле (правило C11 в literature/anchors/check_anchors.py); места: 4. Closed RAFs (с. 12); 2. Definitions (с. 3).
**Утверждение (цитата).** «We solve the open problem posed in [11, 25] by demonstrating the NP-completeness of finding closed subRAF.» Вторая цитата: «it turns out that there is a (polynomial-time) algorithm for computing the maxRAF within a given CRS, if one exists at all [8].»
**Что даёт нам.** «Карта стен» §4 в точном виде: сложность даёт не сама RAF, а ДОБАВЛЕННОЕ ограничение. Это прямой аргумент к Q-006 (нельзя «найти одну RAF» превращать в «найти минимальную замкнутую»).
**Что меняет.** Ничего в коде; в карте появляется явная граница класса задач по RAF.

### L-116 · Kelly 1956 — темп роста капитала равен информационному темпу канала

```json
{
 "L": "L-116",
 "locator": {
  "doi": "10.1002/j.1538-7305.1956.tb03809.x",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1002/j.1538-7305.1956.tb03809.x",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/kelly56-information-rate.pdf",
  "bytes": 102470,
  "sha256": "d422b93805694672f64a1daacbc7396504d4718f55d115c45cd29afbc5a477bb",
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "reproduced-pdf",
  "via_detail": "princeton.edu/~wbialek/rome/refs/kelly_56.pdf — воспроизведение статьи с разрешения AT&T, 10 страниц, с пометой «reproduced with permission of AT&T»"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   },
   {
    "type": "section",
    "from": "1. Introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "A New Interpretation of Information Rate",
  "year": 1956,
  "first_author": "J. L. Kelly"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Kelly, J. L., Jr. (1956). *A New Interpretation of Information Rate.* Bell System Technical Journal 35(4): 917-926.
**Ссылка.** https://doi.org/10.1002/j.1538-7305.1956.tb03809.x
**Проверено.** **фрагмент**: papers/kelly56-information-rate.pdf (princeton.edu/~wbialek/rome/refs/kelly_56.pdf — воспроизведение статьи с разрешения AT&T, 10 страниц, с пометой «reproduced with permission of AT&T», sha256 d422b938…), 2026-12-05T08:35:00Z; дословные цитаты найдены машинным поиском в файле (правило C11 в literature/anchors/check_anchors.py); места: Аннотация (с. 1).
**Утверждение (цитата).** «The maximum exponential rate of growth of the gambler's capital is equal to the rate of transmission of information over the channel.»
**Что даёт нам.** Это и есть «ценность информации» из §4 п.4: скаляр, которым меряется цена знания. У нас на него опирается линия Kelly/Rivoire (checks/perception_signal.py) — сама формула не наша.
**Что меняет.** Ничего в коде; в карте впервые появляется первоисточник линии «цена взгляда».

### L-117 · Rivoire & Leibler 2011 — ценность информации для популяции в меняющейся среде

```json
{
 "L": "L-117",
 "locator": {
  "doi": "10.1007/s10955-011-0166-2",
  "arxiv": "1010.5092",
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1007/s10955-011-0166-2",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/rivoire11-value-information.pdf",
  "bytes": 974794,
  "sha256": "0778270a6185bda574f9ea72d84510dae3c1f3566dc0226b3c5779e9dc8fe05a",
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "arxiv-preprint-pdf",
  "via_detail": "arxiv.org/pdf/1010.5092 — препринт печатной статьи J. Stat. Phys. 142(6):1124-1166, 32 страницы"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   },
   {
    "type": "section",
    "from": "1. Introduction"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "The Value of Information for Populations in Varying Environments",
  "year": 2011,
  "first_author": "Olivier Rivoire"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Rivoire, O.; Leibler, S. (2011). *The Value of Information for Populations in Varying Environments.* Journal of Statistical Physics 142(6): 1124-1166.
**Ссылка.** https://doi.org/10.1007/s10955-011-0166-2
**Проверено.** **фрагмент**: papers/rivoire11-value-information.pdf (arxiv.org/pdf/1010.5092 — препринт печатной статьи J. Stat. Phys. 142(6):1124-1166, 32 страницы, sha256 0778270a…), 2026-12-05T08:35:00Z; дословные цитаты найдены машинным поиском в файле (правило C11 в literature/anchors/check_anchors.py); места: Аннотация (с. 1).
**Утверждение (цитата).** «The notion of information pervades informal descriptions of biological systems, but formal treatments face the problem of defining a quantitative measure of information rooted in a concept of fitness, which is itself an elusive notion.» Вторая цитата: «Here, we present a model of population dynamics where this problem is amenable to a mathematical analysis.»
**Что даёт нам.** Даёт рамку для «цены взгляда» на уровне популяции, а не одной ставки: сравнивать можно темпы роста, а не выигрыши. Полезно там, где наша граница оценивается через выживание линии.
**Что меняет.** Ничего в коде; в карте линия «цена взгляда» получает вторую опору (после L-116).

### L-118 · Csete & Doyle 2004 — bow tie: устойчивость и хрупкость из одного горлышка

```json
{
 "L": "L-118",
 "locator": {
  "doi": "10.1016/j.tibtech.2004.07.007",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1016/j.tibtech.2004.07.007",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/csete04-bowties.pdf",
  "bytes": 123820,
  "sha256": "1b8fa2497eb1ba608e3aa7e868792c4227258928077b3b5460b69f83df5e7cc2",
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "author-copy-pdf",
  "via_detail": "cs.cornell.edu/~ginsparg/physics/Phys446-546/doyle_bowties.pdf — авторская копия, 5 страниц (= печатные 446-450)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   },
   {
    "type": "section",
    "from": "текст о bow-tie и хрупкости"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Bow ties, metabolism and disease",
  "year": 2004,
  "first_author": "Marie Csete"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Csete, M.; Doyle, J. (2004). *Bow ties, metabolism and disease.* Trends in Biotechnology 22(9): 446-450.
**Ссылка.** https://doi.org/10.1016/j.tibtech.2004.07.007
**Проверено.** **фрагмент**: papers/csete04-bowties.pdf (cs.cornell.edu/~ginsparg/physics/Phys446-546/doyle_bowties.pdf — авторская копия, 5 страниц (= печатные 446-450), sha256 1b8fa249…), 2026-12-05T08:35:00Z; дословные цитаты найдены машинным поиском в файле (правило C11 в literature/anchors/check_anchors.py); места: Аннотация (с. 1); раздел о bow-tie (с. 2).
**Утверждение (цитата).** «Highly organized, universal structures underlying biological and technological networks mediate effective trade-offs among efficiency, robustness and evolvability, with predictable fragilities that can be used to understand disease pathogenesis.» Вторая цитата: «This robust design has inherent fragilities. In a bow-tie structure, a chief source of fragility is that the universal common currencies responsible for robustness can be easily hijacked by parasites or used to amplify pathological processes.»
**Что даёт нам.** Язык «robust yet fragile» для нашего узкого места: граница, которая одновременно держит систему и является её слабым звеном. Это опора для формулировки, а не формула.
**Что меняет.** Ничего в коде; в карте появляется опора для «горлышка» — до этого ее не было вовсе (grep Csete по реестру давал 0).

### L-119 · Carlson & Doyle 2002 — HOT: robust yet fragile

```json
{
 "L": "L-119",
 "locator": {
  "doi": "10.1073/pnas.012582499",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": "11875207",
  "url": "https://doi.org/10.1073/pnas.012582499",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "openalex",
  "via_detail": "api.openalex.org/works/https://doi.org/10.1073/pnas.012582499 — аннотация; полного текста нет: pnas.org/doi/pdf отдаёт 403, pmc.ncbi.nlm.nih.gov/articles/PMC128573 — тоже"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   }
  ]
 },
 "abstract_sha256": "2714f8b3a18e0bba30fba77de6bdf7fe3b81f9283e764c1bbd856c7d64f242ce",
 "bibliographic": {
  "title": "Complexity and robustness",
  "year": 2002,
  "first_author": "J. M. Carlson"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": "Читалась только аннотация. Дословной цитаты из полного текста нет, поэтому quote_status=unresolved и запись не может считаться литературным якорем — ровно то правило, из-за которого P-152 переделывал метрику."
}
```

**Кто.** Carlson, J. M.; Doyle, J. (2002). *Complexity and robustness.* Proceedings of the National Academy of Sciences 99(suppl_1): 2538-2545.
**Ссылка.** https://doi.org/10.1073/pnas.012582499
**Проверено.** **фрагмент**: None (api.openalex.org/works/https://doi.org/10.1073/pnas.012582499 — аннотация; полного текста нет: pnas.org/doi/pdf отдаёт 403, pmc.ncbi.nlm.nih.gov/articles/PMC128573 — тоже, sha256 None…), 2026-12-05T08:35:00Z; **аннотация** (sha256 2714f8b3…), полного текста нет, поэтому уровень abstract_read, а не фрагмент.
**Утверждение (цитата из аннотации, НЕ из полного текста).** «highly structured, nongeneric, self-dissimilar internal configurations, and (ii) robust yet fragile external behavior»
**Что даёт нам.** Вторая опора линии bow-tie/robust-yet-fragile (после L-118); в §4 п.5 названа как «Carlson & Doyle (HOT)».
**Что меняет.** Ничего: цитаты полного текста нет, поэтому запись НЕ якорь, а указатель (см. поле Проверено).

### L-120 · Centler, Kaleta, Speroni di Fenizio & Dittrich 2008 — алгоритмы иерархии организаций

```json
{
 "L": "L-120",
 "locator": {
  "doi": "10.1093/bioinformatics/btn228",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1093/bioinformatics/btn228",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "openalex",
  "via_detail": "api.openalex.org + api.unpaywall.org — аннотация и статус OA; полного текста у нас нет: издатель открыл PDF (bronze), но автоматический доступ блокируется (OUP отдаёт 403), PMC-копии нет"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   }
  ]
 },
 "abstract_sha256": "8c9d82588990d868685bfa5f566c29cdef5f9ad0f9da682e3152f461faeb165d",
 "bibliographic": {
  "title": "Computing chemical organizations in biological networks",
  "year": 2008,
  "first_author": "Florian Centler"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": "Читалась только аннотация: открытая издательская копия есть (bronze по OpenAlex и Unpaywall), но машинно её не получить — OUP отвечает 403, PMC-копии нет, CiteseerX 429/404. Атрибуция в разборе §4 ( Centler & Dittrich 2008 ) неточна: авторов четыре (Crossref: Centler, Kaleta, Speroni di Fenizio, Dittrich).",
 "open_copy": {
  "found": true,
  "oa_status": "bronze",
  "url": "https://academic.oup.com/bioinformatics/article-pdf/24/14/1611/49047883/bioinformatics_24_14_1611.pdf",
  "checked_at": "2026-12-05T21:10:00Z",
  "by": [
   {
    "source": "OpenAlex",
    "url": "https://api.openalex.org/works/doi:10.1093/bioinformatics/btn228",
    "quote": "open_access: {is_oa: true, oa_status: bronze, oa_url: <OUP pdf>}"
   },
   {
    "source": "Unpaywall",
    "url": "https://api.unpaywall.org/v2/10.1093/bioinformatics/btn228",
    "quote": "is_oa: true, oa_status: bronze, 1 location (host_type: publisher)"
   },
   {
    "source": "EuropePMC",
    "url": "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:%2210.1093/bioinformatics/btn228%22",
    "quote": "hitCount 1; isOpenAccess N; inPMC N; hasPDF N — PMC-копии нет"
   }
  ],
  "fetch": {
   "artifact": null,
   "attempts": [
    "OUP article-pdf (+Referer): HTTP 403, text/html",
    "OUP article-pdf?login=false: HTTP 403",
    "CiteseerX 10.1.1.631.4492 (локация из OpenAlex): HTTP 429, затем document?repid=rep1: HTTP 404",
    "TBI Vienna PREPRINTS/06-08-001.pdf: скачан 366542 байта, но это ДРУГАЯ работа (Benkö, Centler, Dittrich, Flamm, Stadler, Stadler — A Topological Approach to Chemical Organizations), отвергнут"
   ],
   "why_level_unchanged": "access.level означает, что прочли МЫ. Байтов нет — fragment_read не выставляется, иначе уровень стал бы декларацией"
  }
 }
}
```

**Кто.** Centler, F.; Kaleta, C.; Speroni di Fenizio, P.; Dittrich, P. (2008). *Computing chemical organizations in biological networks.* Bioinformatics 24(14): 1611-1618.
**Ссылка.** https://doi.org/10.1093/bioinformatics/btn228
**Проверено.** **фрагмент**: None (api.openalex.org/works/https://doi.org/10.1093/bioinformatics/btn228 — аннотация; api.openalex.org + api.unpaywall.org — аннотация и статус OA; полного текста у нас нет: издатель открыл PDF (bronze), но автоматический доступ блокируется (OUP отдаёт 403), PMC-копии нет, sha256 None…), 2026-12-05T08:35:00Z; **аннотация** (sha256 8c9d8258…), полного текста нет, поэтому уровень abstract_read, а не фрагмент.
**Утверждение (цитата из аннотации, НЕ из полного текста).** «The network is decomposed into algebraically closed and self-maintaining subnetworks called organizations.»
**Что даёт нам.** Закрывает вторую половину §4 п.2 (алгоритмы), опираясь на COT из L-026/L-042. Пока — указатель, не якорь.
**Что меняет.** Ничего: цитаты полного текста нет. Атрибуция уточнена: у работы ЧЕТЫРЕ автора, а не «Centler & Dittrich», как в разборе §4.

**Открытая копия (P-169, 2026-12-05T21:10:00Z).** Копия ЕСТЬ: OpenAlex is_oa: true, oa_status: bronze; Unpaywall подтверждает независимо (is_oa: true, oa_status: bronze, локация одна — издательская). Запись paywalled была устаревшей. Но байтов у нас нет: OUP отдаёт 403 (в т.ч. с ?login=false), CiteseerX — 429/404, PMC-копии нет (EuropePMC: inPMC N). Скачанный по пути PDF с TBI Vienna оказался другой работой (Benkö и др., A Topological Approach to Chemical Organizations) и в papers/ не положен. Поэтому уровень остаётся abstract_read: уровень говорит, что прочли МЫ, а не что разрешает издатель.

### L-121 · Hofmeyr 2021 — клетка, замкнутая по действующим причинам, биохимически реализуемо

```json
{
 "L": "L-121",
 "locator": {
  "doi": "10.1016/j.biosystems.2021.104463",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": "34166730",
  "url": "https://doi.org/10.1016/j.biosystems.2021.104463",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-12-05T08:35:00Z",
  "via": "pubmed",
  "via_detail": "eutils.ncbi.nlm.nih.gov efetch, PMID 34166730 — аннотация; препринт bioRxiv 10.1101/2021.06.07.447371 существует, но PDF отдаёт 403"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "section",
    "from": "abstract"
   }
  ]
 },
 "abstract_sha256": "38b79e6781901e0d49afa52e11c00dfd4718a6709eefb82c157a74e9861fe1ca",
 "bibliographic": {
  "title": "A biochemically-realisable relational model of the self-manufacturing cell",
  "year": 2021,
  "first_author": "Jan-Hendrik S. Hofmeyr"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": "Читалась только аннотация (PubMed). Полного текста нет: издатель закрыт, препринт bioRxiv отдаёт 403."
}
```

**Кто.** Hofmeyr, J.-H. S. (2021). *A biochemically-realisable relational model of the self-manufacturing cell.* Biosystems 207: 104463.
**Ссылка.** https://doi.org/10.1016/j.biosystems.2021.104463
**Проверено.** **фрагмент**: None (eutils.ncbi.nlm.nih.gov efetch, PMID 34166730 — аннотация; препринт bioRxiv 10.1101/2021.06.07.447371 существует, но PDF отдаёт 403, sha256 None…), 2026-12-05T08:35:00Z; **аннотация** (sha256 38b79e67…), полного текста нет, поэтому уровень abstract_read, а не фрагмент.
**Утверждение (цитата из аннотации, НЕ из полного текста).** «the processes in the living cell can be divided into three classes of efficient causes that produce each other, so making the cell closed to efficient causation, the hallmark of an organism»
**Что даёт нам.** Опора §4 п.6: замыкание причинности не метафизика, а конструкция из трёх классов процессов. Родственно L-094 (closure of constraints) и L-105, но с биохимической реализацией.
**Что меняет.** Ничего: цитаты полного текста нет, запись — указатель.

### L-122 · Cover & Thomas, Elements of Information Theory, гл. 6 «Gambling and Data Compression»

```json
{
 "L": "L-122",
 "locator": {
  "doi": "10.1002/047174882X.ch6",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": null,
  "pmid": null,
  "url": "https://doi.org/10.1002/047174882X.ch6",
  "none": false
 },
 "access": {
  "level": "metadata_only",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": null,
  "via": "crossref",
  "via_detail": "api.crossref.org/works/10.1002/047174882X.ch6 — глава 6 учебника, заголовок «Gambling and Data Compression»; текста главы нет (книга)"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {
    "type": "metadata",
    "from": "crossref"
   }
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Gambling and Data Compression",
  "year": 2005,
  "first_author": "Thomas M. Cover"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": "Учебник, полного текста в репозитории нет и цитаты нет. Проверено только то, что DOI ведёт на главу 6 Gambling and Data Compression, то есть ссылка не фантомная. Открытой копии нет: перечень мест — в open_copy.checked.",
 "open_copy": {
  "found": false,
  "oa_status": "closed",
  "checked_at": "2026-12-05T21:10:00Z",
  "checked": [
   {
    "where": "OpenAlex",
    "url": "https://api.openalex.org/works/doi:10.1002/047174882X.ch6",
    "result": "is_oa: false, oa_status: closed, any_repository_has_fulltext: false; единственная локация — Wiley eBooks без pdf_url"
   },
   {
    "where": "Unpaywall",
    "url": "https://api.unpaywall.org/v2/10.1002/047174882X.ch6",
    "result": "is_oa: false, oa_locations: 0"
   },
   {
    "where": "EuropePMC",
    "url": "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:%2210.1002/047174882X.ch6%22",
    "result": "hitCount 0 — в индексе нет"
   },
   {
    "where": "Crossref",
    "url": "https://api.crossref.org/works/10.1002/047174882X.ch6",
    "result": "license только TDM (10.1002/tdm_license_1.1), открытой лицензии нет; link ведёт на onlinelibrary.wiley.com/doi/pdf/"
   },
   {
    "where": "Wiley PDF напрямую",
    "url": "https://onlinelibrary.wiley.com/doi/pdf/10.1002/047174882X.ch6",
    "result": "HTTP 403, text/html"
   },
   {
    "where": "препринт-серверы",
    "result": "не применимо: это глава учебника (type: book-chapter), препринтов у глав учебников не бывает"
   }
  ],
  "verdict": "отказ подтверждён: легальной открытой копии нет; отсутствие копии установлено перечислением шести мест, а не молчанием"
 }
}
```

**Кто.** Cover, T. M.; Thomas, J. A. (2005). *Gambling and Data Compression.* Elements of Information Theory (Wiley).
**Ссылка.** https://doi.org/10.1002/047174882X.ch6
**Проверено.** **фрагмент**: None (api.crossref.org/works/10.1002/047174882X.ch6 — глава 6 учебника, заголовок «Gambling and Data Compression»; текста главы нет (книга), sha256 None…), 2026-12-05T08:35:00Z; **метаданные** (Crossref); текста главы нет, поэтому уровень metadata_only.
**Утверждение (пересказ).** Ссылка §4 «Cover–Thomas гл. 6» указывает на главу «Gambling and Data Compression» — то есть на связку «ставки ↔ сжатие», ту же линию, что L-116 (Kelly).
**Что даёт нам.** Уточняет, КУДА именно указывает ссылка на учебник: не «ценность информации» вообще, а глава про ставки и сжатие.
**Что меняет.** Ничего: это книга, дословной цитаты нет; уровень metadata_only — проверены только метаданные главы.

**Открытой копии нет (P-169, 2026-12-05T21:10:00Z).** Проверено шесть мест: OpenAlex (closed, локация только Wiley eBooks без pdf_url), Unpaywall (is_oa: false, 0 локаций), EuropePMC (hitCount 0), Crossref (лицензия только TDM, не открытая), прямой Wiley PDF (403), препринт-серверы (не применимо к главе учебника). Отказ подтверждён.

### L-123 · Design for a Brain

```json
{
 "L": "L-123",
 "locator": {
  "doi": "10.1007/978-94-015-1320-3",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W4230226650",
  "pmid": null,
  "url": "https://doi.org/10.1007/978-94-015-1320-3",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/ashby60-design-for-a-brain.txt",
  "bytes": 684718,
  "sha256": "0006793bafba46794a6d3b7158ef172a560a190b17701b4ff6d5b9fb52d4fea9",
  "retrieved_at": "2026-12-08T18:45:49Z",
  "via": "archive.org",
  "via_detail": "OCR-текст скана 2-го издания (1960) с archive.org (identifier designforbrainor00ashb, файл designforbrainor00ashb_djvu.txt); прочитаны главы 7-9 частично: S.7/10-7/11, S.9/16, гл.8 введение"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": [
   {"type": "section", "from": "7/10", "to": "7/11"},
   {"type": "section", "from": "9/16", "to": "9/16"}
  ]
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "Design for a Brain",
  "year": 1960,
  "first_author": "W. Ross Ashby"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** W. Ross Ashby, Design for a Brain: The Origin of Adaptive Behavior, 2-е изд. (Chapman & Hall, 1960); DOI 10.1007/978-94-015-1320-3 (Springer, переиздание). Атрибуция: Crossref (query + work-рекорд) и скан archive.org.
**Ссылка.** https://doi.org/10.1007/978-94-015-1320-3 ; текст: https://archive.org/details/designforbrainor00ashb
**Проверено.** **фрагмент** papers/ashby60-design-for-a-brain.txt (OCR скана 2-го издания, archive.org, sha256 0006793b…, 2026-12-08); главы 7-9 частично. Дословно: «Some variable, or several, called 'essential', is given to act on a system S so that if the variable (or all of them) is within given limits, S is unchanging; but if it is outside the limits, S changes always» (S.7/10); «all the possible equilibria of the whole have the essential variables within the given limits» (S.7/11, veto-теорема); «the system demonstrates, after the impulse, its power of returning to the state of equilibrium, it demonstrates, after the change of parameter-value, its power of returning the field (of its main variables) to a stable form» (S.9/16); два класса возмущений: «(1) Frequent (or even continuous) small impulsive disturbances to the main variables. (2) Occasional changes, of step-function form, to its parameters» (S.9/16).
**Утверждение (пересказ).** Ультрастабильность — адаптация **двойным** контуром: непрерывные малые возмущения гасятся обычной обратной связью к равновесию, редкие изменения параметров среды — перестройкой (step-function) полей, возвращающей «существенные переменные» в пределы. Не цена и не граница: пределы заданы списком, выживание = возврат в них.
**Что даёт нам.** Словарь для различения двух режимов возмущений: у нас это разница между непрерывным стоком и сменой режима границы (плечо C, L3). Ashby — родословная идеи «выживание = удержание названных переменных в пределах» без бюджета: у него пределы **заданы**, у нас они **покупаются** (P* = I/w).
**Что меняет.** В тексте статьи: одна строка родословной «survival = named variables within limits (Ashby) vs survival = the limits are paid for (наша L1)». Q-028 не меняет.** Что НЕ доказывает: что ультрастабильность эквивалентна нашей целости — у Ashby нет ресурса, нет границы, нет наследования.

### L-124 · The representation of biological systems from the standpoint of the theory of categories

```json
{
 "L": "L-124",
 "locator": {
  "doi": "10.1007/bf02477890",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W1964465385",
  "pmid": null,
  "url": "https://doi.org/10.1007/BF02477890",
  "none": false
 },
 "access": {
  "level": "metadata_only",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-12-08T18:46:01Z",
  "via": "openalex",
  "via_detail": "api.openalex.org/works/https://doi.org/10.1007/BF02477890"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": null,
 "bibliographic": {
  "title": "The representation of biological systems from the standpoint of the theory of categories",
  "year": 1958,
  "first_author": "Robert Rosén"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Robert Rosen, «The representation of biological systems from the standpoint of the theory of categories», Bulletin of Mathematical Biophysics 20(4):317-341 (декабрь 1958); атрибуция сверена по Crossref (`api.crossref.org/works/10.1007/BF02477890`: автор Robert Rosen, vol 20, iss 4, pp 317-341, issued 1958-12) и OpenAlex.
**Ссылка.** https://doi.org/10.1007/BF02477890
**Проверено.** **только метаданные** (quote_status: no_text, P-186): текст за paywall Springer, легального полного текста не найдено (archive.org не проверялся на скан — Springer-журнал 1958 в open library отсутствует по поиску; сканов не найдено). НЕ цитировать содержание: (M,R)-замыкание здесь пересказ со вторых рук (Piedrafita et al. 2010, L-021-линия).
**Утверждение (пересказ со вторых рук, не по тексту).** (M,R)-системы: метаболические компоненты восстанавливают сами механизмы, которые их производят; «жизнь» = замыкание в категории. Для нас это COT-подобная рамка замыкания БЕЗ границы, цены и ресурса.
**Что даёт нам.** Пока ничего сверх L-042: наша линия Q-028 уже стоит на COT, который моложе и вычислим. Rosen — историческая родословная замыкания; брать как ссылку одного уровня с Матураной-Варелой, не как прибор. Чтение первоисточника — отдельный наряд, если Q-028-линия захочет категориальную форму.

### L-125 · The Principles of Life

```json
{
 "L": "L-125",
 "locator": {
  "doi": "10.1093/acprof:oso/9780198507260.001.0001",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W1548526721",
  "pmid": null,
  "url": "https://doi.org/10.1093/acprof:oso/9780198507260.001.0001",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-12-08T18:46:07Z",
  "via": "openalex",
  "via_detail": "api.openalex.org/works/https://doi.org/10.1093/acprof:oso/9780198507260.001.0001"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "7b28ab7c2ef7f30afb4d5c5cd0bba5ccc49509f25aed0353a74ae259e74c9899",
 "bibliographic": {
  "title": "The Principles of Life",
  "year": 2003,
  "first_author": "T. Gánti"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Tibor Gánti, The Principles of Life (Oxford University Press, 2003-09-18; перевод «The Principles of Life» из «Az élet elve» I-II, 1971/1987); атрибуция сверена по Crossref (`10.1093/acprof:oso/9780198507260.001.0001`, issued 2003-09-18, автор Ganti) и OpenAlex W1548526721.
**Ссылка.** https://doi.org/10.1093/acprof:oso/9780198507260.001.0001
**Проверено.** **аннотация** OpenAlex (abstract_inverted_index, sha256 7b28ab7c…), 2026-12-08; текст книги за paywall OUP — НЕ читан. Примат первоисточника: L-016 (химотон) стоит на главе Szathmáry О работе Gánti — это вторые руки; при конфликте слов первоисточник — здесь.
**Утверждение (пересказ аннотации, P-186).** Химотон: автокаталитический цикл + шаблонный цикл + мембранный цикл, каждый производится системой; «сущностные свойства жизни» следуют из организации без ДНК.
**Что даёт нам.** Наш потолок 3 («две независимые величины и обмен») имеет родословную из 1971 года; важное отличие: у химотона мембрана — производимый компонент, но **цены** её поддержания в явном виде нет (проверить при чтении текста — отдельный наряд; тогда же сверить «три цикла» с нашим «две величины и обмен»).
**Что меняет.** Ничего в приборах; в тексте статьи — строка родословной потолка 3. G-006 не трогает: деления с наследованием повреждения в химотоне нет.

### L-126 · Quantifying Robustness in a Spatial Model of Metabolism-Boundary Co-Construction

```json
{
 "L": "L-126",
 "locator": {
  "doi": "10.7551/978-0-262-32621-6-ch082",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2334917176",
  "pmid": null,
  "url": "https://doi.org/10.7551/978-0-262-32621-6-ch082",
  "none": false
 },
 "access": {
  "level": "abstract_read",
  "artifact": null,
  "bytes": null,
  "sha256": null,
  "retrieved_at": "2026-12-08T18:49:12Z",
  "via": "openalex",
  "via_detail": "api.openalex.org/works/https://doi.org/10.7551/978-0-262-32621-6-ch082"
 },
 "inspection": {
  "scope": "partial",
  "reviewed_ranges": []
 },
 "abstract_sha256": "13d47e89b1d8739b73f8fe4ac5dd94a0633129e3c1ed2bfc42a6b84781f76551",
 "bibliographic": {
  "title": "Quantifying Robustness in a Spatial Model of Metabolism-Boundary Co-Construction",
  "year": 2014,
  "first_author": "Eran Agmon"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Eran Agmon, Alexander J. Gates, Valentin Churavy, Randall D. Beer, «Quantifying Robustness in a Spatial Model of Metabolism-Boundary Co-Construction», Artificial Life 14: Proceedings of the Fourteenth International Conference on the Synthesis and Simulation of Living Systems, pp. 514-521, 2014-07-30; атрибуция по Crossref (`10.7551/978-0-262-32621-6-ch082`, в записи Crossref первый автор сломан (None) — канонический список по OpenAlex). Это работа [3] из Beer 2015 (см._audit/AUTOPOIESIS-GOL-2026-12-08.md).
**Ссылка.** https://doi.org/10.7551/978-0-262-32621-6-ch082
**Проверено.** **аннотация** OpenAlex (abstract_inverted_index, sha256 13d47e89…), 2026-12-08; полный текст за Cloudflare-стеной MIT Press (unpaywall: is_oa=true, но url_for_pdf=null; прямые ссылки не найдены) — НЕ читан. По наряду (цена/повреждение/деление) по аннотации: **цены нет, накопления повреждения нет, деления нет** — есть «disintegration following harsh perturbations, and self-repair in response to lighter perturbations»; «continued maintenance is equated with robustness and quantitatively investigated». Оговорка: это по аннотации; полный текст может уточнить.
**Утверждение (пересказ аннотации, P-186).** Пространственная модель автопоэзиса: граница и метаболизм строят друг друга (co-construction); выживание = продолжающееся поддержание, оно же robustness, квантифицировано; зависимости robustness — пространственность, идентичность, устойчивость, правильная спецификация возмущений.
**Что даёт нам.** Ближайший сосед CW4 (нокаут/спасение): у них уже есть словарь «лёгкое возмущение → саморемонт, жёсткое → распад» и квантификация выживания. Отличие от нас сохраняется: robustness у них — свойство динамики заданной физики, не **бюджет**; цена ремонта/границы не формулируется (по аннотации). Связать с COT-аудитом п.4 (забираем после CW4).
**Что меняет.** Если CW4 покажет спасение/распад — сверить их таксономию возмущений с нашей; ожидание: у нас появится цена, у них её нет. G-006 остаётся пустой: ни накопления повреждения, ни наследования, ни деления.

### L-127 · Characterizing Autopoiesis in the Game of Life

```json
{
 "L": "L-127",
 "locator": {
  "doi": "10.1162/artl_a_00143",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W2014805262",
  "pmid": null,
  "url": "https://doi.org/10.1162/artl_a_00143",
  "none": false
 },
 "access": {
  "level": "full_text_examined",
  "artifact": "papers/beer15-artl-a-00143.pdf",
  "bytes": 1428459,
  "sha256": "0251993b1ef6d65209e4a1f49b6b293103b52bf7f9056acf4924e0747b4f770a",
  "retrieved_at": "2026-12-08T18:50:39Z",
  "via": "author-site-pdf",
  "via_detail": "финальная журнальная вёрстка с сайта первого автора (rdbeer.pages.iu.edu/Papers/Beer2015.pdf); полный разбор с дословными цитатами — docs/audit/AUTOPOIESIS-GOL-2026-12-08.md (цикл 1041); ResearchGate-страница не открывалась (403), не потребовалась"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {
    "type": "page",
    "from": "1",
    "to": "19"
   }
  ]
 },
 "abstract_sha256": "2d0bd667ed1a954536d587d1c39e3fb53cb9a5bcd6e4bca54721efd84420e609",
 "bibliographic": {
  "title": "Characterizing Autopoiesis in the Game of Life",
  "year": 2015,
  "first_author": "Randall D. Beer"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null
}
```

**Кто.** Randall D. Beer, «Characterizing Autopoiesis in the Game of Life», Artificial Life 21(1):1-19, 2015 (Epub 22.08.2014); DOI 10.1162/artl_a_00143; атрибуция по Crossref и PubMed (PMID 25148547).
**Ссылка.** https://doi.org/10.1162/artl_a_00143
**Проверено.** **полный текст** финальной вёрстки (papers/beer15-artl-a-00143.pdf, sha256 0251993b…, 2026-12-08, аудит docs/audit/AUTOPOIESIS-GOL-2026-12-08.md): операционализация = процессы (512 локальных реакций: 56 production / 84 1-maintenance / 172 destruction / 199 0-maintenance / 1 null), замыкание сети зависимостей (§3), граница из 0-компонентов как часть организации (§4: блок = 16 поддерживаемых процессов, 84 связи); «we do not claim that they are alive» и «GoL does not possess a realistic thermodynamics or anything like conservation of energy or mass» (§7); grep полного текста: price 0, damage 0, offspring 0, heredit 0.
**Утверждение (пересказ).** Устойчивые паттерны GoL (block/blinker/glider) — самопостроящиеся сети процессов, поддерживающие собственную границу; автопоэзис формализуем на дискретной решётке без сохранения; организации — инварианты «организационной динамики» (метастабильные аттракторы).
**Что даёт нам.** Условие границы — недостающая половина COT-рамки Q-028 (COT границу явно исключает, Beer её операционализирует); родословная «структура vs организация» для §1 статьи; его §7-самоограничения — подтверждение пустой ниши G-006 из первых рук.
**Что меняет.** G-006: формулировка сужается — «граница как таковая» операционализирована; пусто = тройное пересечение (повреждение + деление + цена). L1-L4 не затронуты (в GoL нет ресурса и нет экономики). 

### L-128 · Beer 2015 — извлечённый текст (двойник L-127 для обратного индекса)

```json
{
 "L": "L-128",
 "locator": {
  "doi": "10.1162/artl_a_00143",
  "arxiv": null,
  "arxiv_version": null,
  "openalex": "W4407434061",
  "pmid": "25148547",
  "url": "https://doi.org/10.1162/artl_a_00143",
  "none": false
 },
 "access": {
  "level": "fragment_read",
  "artifact": "papers/beer15-artl-a-00143.txt",
  "bytes": 65960,
  "sha256": "6595e9b07dc52d46da358615293b154ea100a929bead59f9a165141a4672ab9b",
  "retrieved_at": "2026-12-08T18:50:39Z",
  "via": "author-site-pdf",
  "via_detail": "извлечённый текст (pymupdf, постранично), ПРОИЗВОДНЫЙ от papers/beer15-artl-a-00143.pdf (sha256 0251993b1ef6d65209e4a1f49b6b293103b52bf7f9056acf4924e0747b4f770a); запись-двойник L-127, где лежит привязка к первоисточнику; журнал цитат — docs/audit/AUTOPOIESIS-GOL-2026-12-08.md"
 },
 "inspection": {
  "scope": "full",
  "reviewed_ranges": [
   {"type": "page", "from": "1", "to": "19"}
  ]
 },
 "abstract_sha256": "2d0bd667ed1a",
 "bibliographic": {
  "title": "Characterizing Autopoiesis in the Game of Life",
  "year": 2015,
  "first_author": "Randall D. Beer"
 },
 "legacy": false,
 "legacy_reason": null,
 "downgrade_reason": null,
 "duplicate_of": "L-127"
}
```

**Кто.** Randall D. Beer, «Characterizing Autopoiesis in the Game of Life», Artificial Life 21(1):1-19, 2015 — та же работа, что L-127; эта запись существует потому, что прибор R9 привязывает файлы papers/ к записям, а поле `artifact` в записи одно: PDF (первоисточник) держит L-127, извлечённый текст — L-128.
**Ссылка.** https://doi.org/10.1162/artl_a_00143
**Проверено.** **фрагмент** papers/beer15-artl-a-00143.txt (pymupdf-извлечение из PDF с sha256 0251993b1ef6d65209e4a1f49b6b293103b52bf7f9056acf4924e0747b4f770a, 2026-12-08); по этому тексту сняты все цитаты аудита (AUTOPOIESIS-GOL-2026-12-08.md) и числа вхождений (price 0, damage 0, offspring 0, heredit 0).
**Утверждение.** См. L-127 (двойник; содержательных различий нет — артефакт производный).
**Что даёт нам.** См. L-127.
