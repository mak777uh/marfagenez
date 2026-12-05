# DQ7-anchors — литературные якоря линии D-Q7 (нога `M-131`)

**Дата:** 05.12.2026. **Роль:** `lit`. **Ветка:** `vibe/lit-m131`. **HEAD, от которого работа:** `ff47c89c`.
**Предмет:** `context.literature_refs` у семи дизайнов `docs/designs/EXP-DQ7{L,R,S,T,U,V,X}-F1.json`.
**Машинный артефакт:** `literature/anchors/DQ7-anchors.json` (14 записей: 7 дизайнов × 2 ссылки).
**Дизайны не правились** — sha256 всех семи записаны в JSON и сверяются чекером (правило C8).

## 1. Вывод в одну строку

**Обе работы, на которые ссылаются семь дизайнов D-Q7, существуют, атрибутированы верно и подтверждены дословными цитатами из полных текстов, лежащих в репозитории с sha256.** 14 записей из 14 — `verified`. Нога `M-131` по литературе: **было 1 проверенный бандл из 20, стало 8**.

Сразу оговорка, без которой это число читается неверно: **работ две, а бандлов семь** — все семь дизайнов ссылаются на те же `L-051` и `L-104`. Рост «1 → 8» в метрике — это 2 подтверждённые работы (плюс ранее подтверждённая Hordijk, Steel & Dittrich 2018 по линии CW), а не 8 независимых источников.

## 2. Критерий, по которому выносился вердикт

Запись считается якорем, только если выполнены три условия из `docs/LIT-CANON.md` §4:

1. работа существует — есть библиографическая запись (автор, год, название, место);
2. библиография совпадает с заявленной — не «похоже», а совпадают название, год и место;
3. цитата найдена **в полном тексте работы**.

И четвёртое, добавленное в этом цикле: **цитата ищется машинно в файле источника, чей sha256 записан в артефакте** (правило `C11` в `check_anchors.py`). Это принципиально: `verified`, которое агент ставит сам себе, — это снова заявка, а не проверка. Тот же класс дефекта, который P-152 нашёл у метрики.

## 3. Сводная таблица

| запись в дизайне | работа | DOI | библиография | цитата | `quote_status` |
|---|---|---|---|---|---|
| `L-051` (индекс 0 во всех 7 дизайнах) | Chao L. (2010), A model for damage load and its implications for the evolution of bacterial aging, *PLoS Genetics* 6(8):e1001076 | [10.1371/journal.pgen.1001076](https://doi.org/10.1371/journal.pgen.1001076) | совпала (PLOS, PubMed 20865171, PMC2928801) | **найдена дословно**, 3 фрагмента | `verified` |
| `L-104` (индекс 1 во всех 7 дизайнах) | McMullin B. (2004), Thirty years of computational autopoiesis: a review, *Artificial Life* 10(3):277–295 | [10.1162/1064546041255548](https://doi.org/10.1162/1064546041255548) | совпала (MIT Press, PubMed 15245628, ACM DL) | **найдена дословно**, 3 фрагмента | `verified` |

Источники, по которым шла сверка (оба в репозитории, оба с sha256):

| файл | что это | sha256 |
|---|---|---|
| `papers/chao10-damage-load.xml` | полный текст BioC-экспорта PMC2928801, 71 241 байт | `c3415b4c9b29e3d7e0d55b6993ee146eaa586ada6b4eafa31059e773855b93af` |
| `papers/chao10-plosgenet.pdf` | издательский PDF PLOS Genetics, 10 страниц | `28a06c1eef3c6e33f22a8a6dc71e942ebf26fe7d4a283d47a027456b305402f9` |
| `papers/mcmullin04-computational-autopoiesis.pdf` | авторский PDF, 26 страниц | `6ab9e596d27f31e307548ba006bd1a3e58ddb90165caae9af54e4454496075e6` |

sha256 XML и PDF Макмаллина совпадают с записями узлов `L-051` и `L-104` в `kg/nodes.jsonl`, то есть цитата проверена на тех же байтах, что и запись карты.

## 4. `L-051` — Chao 2010: порог подтверждён, тождество величин нет

Что проект берёт из этой работы (`kg/claims.jsonl`, `C-004`): «Порог равновесия при симметричном делении у Chao: Πλ ≤ 1/6».

Дословно из источника (машинный поиск, правило `C11`):

> «A mathematical model based on microbes reveals that a cell lineage dividing symmetrically is immortal if lifetime damage rates do not exceed a threshold.» — аннотация, PDF p.1

> «If Πλ>1/6, the doubling time of a lineage never attains an equilibrium and it increases over generations until it is infinitely long (Figure 1B).» — RESULTS, абзац 12825, PDF p.3

> «The threshold of 1/6 delineates the boundary for when cell dividing by fission is mortal or immortal.» — Discussion, PDF p.9

**Что подтверждено.** У симметричного деления есть критический порог на безразмерном произведении Πλ (минимальное время деления × темп накопления повреждения), равный 1/6; выше порога равновесия нет.

**Чего эта цитата НЕ подтверждает.** Проект местами читает якорь как готовый перевод `h = 1 ↔ Πλ = 1/6`. Величины `h` у Чао нет вовсе — порог стоит на Πλ. Перевод остаётся открытым долгом `Q-024` (`docs/prereg/D-Q7.json`, `context.gaps`), и этот артефакт его не закрывает, а лишь фиксирует, что источник подтверждает существование порога, а не тождество величин.

**Оговорка о формуле.** «Equation 11» в артефактах — картинка (`inline-graphic`), её байтов у нас нет. Знак неравенства взят из прозы, которая дважды пишет порог словами (см. цитаты 2 и 3), а не из набора формулы. Это `locator_verified`, а не проверка самого уравнения.

## 5. `L-104` — McMullin 2004: рамка подтверждена; авторство в карте испорчено

Что проект берёт из этой работы (`docs/prereg/D-Q7.md` §10): «`L-104` — рамка, не измерение».

Дословно из источника (машинный поиск, правило `C11`):

> «This paper provides an integrative overview of the sometimes disparate work in this area, and argues that Computational Autopoiesis continues to provide an effective framework for addressing key open problems in Artificial Life.» — Abstract, PDF p.2

> «but as the first English language publication of the theory of autopoiesis to an international audience, the 1974 BioSystems paper remains a key reference, which continues to be widely read and cited.» — раздел 2, PDF p.6

> «The original computational model of autopoiesis was presented in the form of a detailed, natural language, algorithm [46, Appendix].» — раздел 3 The Minimal Model, PDF p.6

**Что подтверждено.** Роль «рамка, а не измерение» — дословно: обзор сам себя называет `integrative overview` и говорит, что CPA остаётся `effective framework`.

**Две неточности в карте, найденные при сверке** (правка `kg/` — не зона роли `lit`, `kg/` собирается `kg.py`; дефект заявлен здесь и в `open_debts` артефакта):

1. **Авторство.** `kg/nodes.jsonl` (узел `L-104`) называет работу «McMullin & Varela 2004». У работы **один автор — Barry McMullin**: MIT Press (`https://direct.mit.edu/artl/article-abstract/10/3/277/2460/Thirty-Years-of-Computational-Autopoiesis-A-Review`), PubMed (`https://pubmed.ncbi.nlm.nih.gov/15245628/`) («Barry McMullin; Thirty Years of Computational Autopoiesis: A Review. Artif Life 2004; 10 (3): 277–295»), карточка ACM DL, Wikidata Q35831900. Varela — предмет обзора, а не соавтор (и умер в 2001, за три года до публикации).
2. **«Вторичный источник уравнений Varela 1974».** Обзор передаёт модель 1974 года как `natural language algorithm`, а не как систему уравнений. Формулировка узла сильнее, чем источник.

**Численная базовая линия источником не поддержана.** `docs/prereg/D-Q7.json` §7 берёт «`N₀ ≈ 300` при `γ = 0.5` — из порядка `L-104`-якоря». В обзоре **нет** ни слова `empiric`, ни `measurement`, ни числа `300`. Это проверено машинно и объявлено в артефакте полем `source_absent_terms` (правило `C13`): чекер сам следит, что этих терминов в источнике нет. Проверка отрицательного утверждения — тоже проверка, и без неё «рамка, не измерение» осталось бы мнением.

## 6. Где источник найти не удалось

Честный список, чтобы не создавать впечатления, что закрыто всё:

* **`CWREP` остаётся `unverified`.** Две его записи разобраны прошлым циклом (`CW-anchors.json`): первая — описание темы «к-chain надёжность: система k-из-m с ремонтом» без автора, года и названия (идентифицировать нечего), вторая — оговорка о методе, а не ссылка. Кандидаты `C-01` (Barlow & Proschan 1965) и `C-02` (Lie, Hwang, Tillman 1977) в репозитории отсутствуют как файлы: `ls papers/ | grep -i -E "barlow|lie|reliab"` даёт только `borgqvist20-repair-resilience.xml`. Полных текстов я не добыл (книга 1965 года и платный обзор 1977-го), поэтому `quote_status` у CWREP **не** поднят. Это же и есть встроенный контроль: правило не разрешает двигать ногу там, где цитаты нет.
* **`interpretation_reviewed = false` у всех 14 записей.** Независимого ревью интерпретации не было ни у одной. Значит `high` здесь стоит по букве канона (`identifier_resolved + bibliography_matched + quote_verified`), а интерпретация утверждения остаётся неотревьюенной. Это видно в каждой записи полем `confidence_note`.
* **`Q-024` не закрыт** (см. §4).
* **Численная линия `N₀ ≈ 300` не подтверждена** (см. §5) — источник, который бы её давал, не найден.

## 7. Движение метрики

Свидетель — `tools/experiment_metrics.py`, ключи `legs_literature_anchor` / `_unverified` / `_unchecked`:

```
$ cd /root/marfagenez && python3 tools/experiment_metrics.py | grep -E "legs_literature"
  "legs_literature_anchor": 1,
  "legs_literature_anchor_unverified": 1,
  "legs_literature_anchor_unchecked": 7,

$ cd /root/wt/lit-m131 && python3 tools/experiment_metrics.py | grep -E "legs_literature"
  "legs_literature_anchor": 8,
  "legs_literature_anchor_unverified": 1,
  "legs_literature_anchor_unchecked": 0,
```

Числа «до» воспроизводятся на ветке в любой момент — не только по памяти: `python3 literature/anchors/two_sided_legs.py` прогон `b1` убирает артефакт и получает ровно `1 / 1 / 7`. Прогон `b0` возвращает `8 / 1 / 0`.

## 8. Проверка в обе стороны

`python3 literature/anchors/two_sided_legs.py` — 12 подложенных дефектов, все краснеют; четыре прогона метрики (зелёный, без артефакта, заявка без цитат, один дизайн `unresolved`) ведут себя как заявлено.

| дефект | что ловится | результат |
|---|---|---|
| `verified` без цитат | C3/C4 | exit=1 |
| из цитаты удалено отрицание (`never attains` → `attains`) | C11 | exit=1 |
| цитата из другой статьи при верном DOI | C11 | exit=1 |
| чужой sha256 источника | C11 | exit=1 |
| источник не существует | C11 | exit=1 |
| чужой sha256 второго (издательского) PDF | C11 | exit=1 |
| `verified` без `source_artifact` | C12 | exit=1 |
| термин объявлен отсутствующим, но найден | C13 | exit=1 |
| счётчик `verified` подкручен | C9 | exit=1 |
| текст ссылки пересказан вместо копии | C10 | exit=1 |
| `high` при `identifier_resolved=false` | C5 | exit=1 |
| чужой sha256 дизайна | C8 | exit=1 |

Отдельный результат, который надо знать координатору: **прогон `b2` показывает, что метрика сама заявку не проверяет.** Артефакт с `quote_status=verified` и пустыми цитатами даёт метрике те же 8 бандлов; ловит его только чекер (exit=1). Значит нога защищена ровно настолько, насколько `check_anchors.py` стоит в воротах. Сейчас он **нигде не вызывается автоматически** (`grep -rn check_anchors run.sh checks/ tools/` пуст) — это долг, и он не в зоне `lit` (`checks/` по канону §3 не наша зона, `tools/experiment_metrics.py` — зона `code`).

Два предложения владельцам (не сделано мной намеренно, чужая зона):

1. `tools/experiment_metrics.py`, в `anchors_by_design`: считать запись `verified` только если у неё непустой `quotes` — одна строка, закрывает `b2` на уровне самой метрики.
2. `run.sh`, секция `exp`: `python3 literature/anchors/check_anchors.py literature/anchors/CW-anchors.json && python3 literature/anchors/check_anchors.py literature/anchors/DQ7-anchors.json` как элемент ворот.

## 9. Что делать с доской

Строки доски, относящиеся к литературе, я не правил: `M-131` — строка с исполнителем `main`, `M-43` и `M-108` — строки роли `lit`, но про карту и карантин рёбер, а не про якоря. Править чужую строку своим числом — тот же класс, что заявка вместо проверки.

Предлагаемая замена ячейки ЗАМЕР в строке `M-131` (вставить владельцу строки):

> ЗАМЕР 05.12 после P-149/P-151/P-152 и разбора якорей D-Q7 (`vibe/lit-m131`): бандлов 20; ноги — формализация 7, свидетельство 18, независимый прогон **0**, литературный якорь **8** (1 неподтверждённый — `CWREP`, 0 непроверенных); `bundles_claim_complete` 0. Восемь бандлов — это семь D-Q7 плюс `CWLIN`; работы при этом две: `L-051` (Chao 2010) и `L-104` (McMullin 2004), обе подтверждены дословными цитатами из файлов с sha256. Свидетель: `python3 tools/experiment_metrics.py`, `python3 literature/anchors/check_anchors.py literature/anchors/DQ7-anchors.json`, `python3 literature/anchors/two_sided_legs.py`.

## 10. Как воспроизвести

```
python3 literature/anchors/build_dq7_anchors.py                     # пересборка артефакта; цитаты проверяются при сборке
python3 literature/anchors/check_anchors.py literature/anchors/DQ7-anchors.json
python3 literature/anchors/check_anchors.py                          # линия CW не сломана: 6 якорей, зелено
python3 literature/anchors/two_sided_legs.py                         # 12 дефектов краснеют, метрика ходит 8/1/0 <-> 1/1/7
python3 literature/anchors/two_sided_test.py                         # старый тест линии CW: 8 из 8 краснеют
python3 tools/experiment_metrics.py | grep legs_literature
```

Если генератор запустить на артефакте, где цитата испорчена, он откажется писать файл (`assert` до записи). Поэтому «пересобрать и получить зелёное» с подделанной цитатой нельзя.
