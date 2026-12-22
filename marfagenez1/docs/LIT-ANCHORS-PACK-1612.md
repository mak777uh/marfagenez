# Литературные якоря пакета 16–17.12: 25 источников в статусе `no_text`

**Цикл:** 1331. **Агент:** `main`. **Задача:** `Q-53`. **Зачем файл:** PDF-программа пришла с
библиографией из 25 позиций, но без текстов. По нашим правилам (`docs/ELEPHANT-LITERATURE.md`,
`checks/lit_*`) это `no_text` с адресом поиска, а **не** «проверено: аннотация». Файл фиксирует список и
условие перевода в класс `L-`: полный текст в `papers/` с `sha256` и дословная цитата.

Ни одна строка здесь не является свидетельством. Это очередь чтения, а не знание.

## Состояние

* позиций: **25**;
* с полным текстом в `papers/`: **0**;
* переведены в наши символы: **0**;
* литературный класс из этого списка не повышен ни у одного клейма.

## Список (URL из PDF, порядок сохранён)

| # | источник | зачем нам | статус |
|---|---|---|---|
| 1 | Kampis, *Computability, Self-Reference, and Self-Amendment* | самореференция как свойство системы, а не метафора (`Q-51`) | `no_text` |
| 2 | *How Semantic Closure Enables Open-Ended Evolution?* (arXiv 2404.04374) | семантическое замыкание ↔ открытая эволюция (`Q-51`) | `no_text` |
| 3 | Klein Bottle Logophysics I (academia.edu) | топологическая самореференция; читать с осторожностью — вне основного русла | `no_text` |
| 4 | Klein Bottle Logophysics I (researchgate) | то же, дубль | `no_text` |
| 5 | *Complexification of eukaryote phenotype: Adaptive immunity* | иммунная память как двигатель сложности (`Q-57`) | `no_text` |
| 6 | *Self-Referential Introspection in Large Language Models* | самоотчёт модели как оракул — и почему он не годится (`Q-50`, `Q-56`) | `no_text` |
| 7 | *Genome as a functional program* (arXiv 2006.09980) | геном как конструкция, не скаляр (`Q-51`) | `no_text` |
| 8 | *Genomic Intelligence as Über Bio-Cybersecurity* | замыкание + защита, риторика Гёделя; проверять скептически | `no_text` |
| 9 | *The Past, Present, and Future of Artificial Life* | рамка новизны (`Q-53`) | `no_text` |
| 10 | *Self-Modifying Code in Open-Ended Evolutionary Systems* (arXiv 2201.06858) | переписывание описания внутри системы (`Q-51`) | `no_text` |
| 11 | *Canalization as a stabilizing principle of gene regulatory networks* (arXiv 2511.17905) | канализация ≠ безопасность (`Q-57`) | `no_text` |
| 12 | *Cryptic genetic variation shapes adaptive evolutionary potential* (eLife 40789) | криптическая вариация и край канала (`Q-57`) | `no_text` |
| 13 | *Open-endedness in synthetic biology* (SciAdv adi3621) | открытая новизна в другом домене | `no_text` |
| 14 | *Biological Robustness: Paradigms, Mechanisms, Systems Principles* | робастность vs надёжность (`Q-57`) | `no_text` |
| 15 | CACM 10.1145/1400181.1400200 | общая рамка самореференции/вычислимости | `no_text` |
| 16 | SEP, *Intuitionistic Type Theory* | типы как основа конструктивного генома (`Q-51`) | `no_text` |
| 17 | Wikipedia, *Intuitionistic type theory* | справочно, не свидетельство | `no_text` |
| 18 | *Chemical Organization Theory as a General Modeling Framework* (MDPI 12/4/111) | решётка организаций (`Q-51`, `Organization.lean`) | `no_text` |
| 19 | *Chemical Organisation Theory* (Bull. Math. Biol. 2006) | первичная ссылка теории организаций | `no_text` |
| 20 | *The Complexity-Stability Debate, Chemical Organization Theory* (arXiv 1911.08006) | устойчивость организаций vs сложность | `no_text` |
| 21 | *Goal Directedness, Chemical Organizations, and Cybernetic* | организация как цель — проверить, не телеология ли | `no_text` |
| 22 | arXiv q-bio/0406011 (2004) | ранняя работа по организациям | `no_text` |
| 23 | CIES, *Artificial Life and Open-Ended Evolution* | рамка новизны | `no_text` |
| 24 | Chemical Organization Theory (Jena) | программная ссылка теории | `no_text` |
| 25 | *Finding Chemical Organisations in Matter-Conserving AChems* (ALIFE 2022) | сохранение массы в организациях — прямо к `Q-43` | `no_text` |

## Условие повышения до `L-`

1. Полный текст (PDF) в `papers/` с `sha256`.
2. Дословная цитата нужной формулировки с номером страницы.
3. Перевод в наши символы: какое утверждение, при каких условиях, что у нас уже есть.
4. Только после этого — запись `L-` и, если есть теорема, ссылка в `lab/lean-formula-links.json`.

Пункты 11, 12, 14 нужны раньше остальных: они держат `Q-57` (иммунная память ≠ канализация). Пункты
18–20, 24, 25 — раньше для `Q-51` (решётка организаций). Пункт 25 прямо связан с нашей `Q-43`
(сохранение массы) и потому стоит третьим.
