# Полный аудит текущего этапа и предыдущих раундов + следующие оптимальные цели (2026-12-27)

## 0. Объём и метод аудита

Проверены:
- последние 12 коммитов и текущее рабочее дерево;
- 54 отчёта в `reports/`, включая сверку старых исследований `2026-12-27-old-experiments-reconciliation.md` и ключевые отчёты предыдущих раундов;
- Lean-граф: 39 теорем в `pilots/def11-organization/knowledge-theorems.txt`, `KnowledgeAll.lean`, `lakefile.toml`, плюс принятые proof artifacts и решения Main;
- main DB: `health`, `knowledge board`, `math proof verify`, stale proofs, projections `GOAL-QUEUE.md` и `SYSTEM-BRIEF.md`;
- `run.ps1 verify` и `run.ps1 verify-full` (fast verify + real Lean proof export/replay + Mathlib pilot smoke);
- `git grep` по tracked-файлам на чужие исследовательские файлы/упоминания (вне старого архива `marfagenez1`).

## 1. Что выполнено в текущем раунде до аудита

### A. Обобщённый отражённый буфер — `ReflectedBufferGeneral.lean`
- `downLoad`, `upLoad L`, `failProb L p n s` — конечная рациональная модель для произвольного порога `L`: нагрузки `0..L−1`, поглощающий отказ при достижении `L`, ремонт 1, приток 0 или 2 с вероятностями `1−p` и `p`, отражение от нуля;
- **принята `lemma_reflected_buffer_failure_general`** (`Medium.COT.reflected_buffer_failure_general`, artifact `be4f50c4…`):
  `failProb L p L 0 = ratPow p L`, то есть вероятность переполнения ровно за минимальные `L` шагов из нуля равна `p^L`;
- `reflected_buffer_no_failure_before_L`: до `L` шагов переполнение невозможно;
- `reflected_buffer_failure_positive`: при `p>0` вероятность `L`-шагового переполнения положительна.

**Границы:** это только минимальный горизонт `L` (все шаги вверх); не вероятность выживания на произвольном/бесконечном горизонте, не положительная возвратность, не популяционная модель, не F-013 и не эмпирика. При `p<1/2` средний приток `2p<1`, но конечный буфер всё равно может переполниться; это подтверждает различие pathwise/buffer-отказа и долгосрочной стохастической устойчивости.

### B. Условная семантика MaxRAF — `RafMaximum.lean`
- `ReactionSubset`, `MaxRAF F N M` (RAF-подмножество `N`, содержащее все RAF-подмножества `N`), `InAllRAFUnion F N r` (существует RAF-подмножество `N`, содержащее `r`);
- **принята `lemma_maxRAF_semantic_union_unique`** (`Medium.COT.maxRAF_members_iff_allRAFUnion`, artifact `ac85ddeb…`): если `MaxRAF F N M` существует, то `r∈M ↔ InAllRAFUnion F N r`;
- `maxRAF_unique_members`: любые два `MaxRAF` имеют одинаковый состав реакций;
- `raf_subset_of_maxRAF`: каждый RAF-подмножество `N` входит в любой `MaxRAF`.

**Границы:** результат **условный на существовании** `MaxRAF`; не доказаны существование/алгоритм/перечисление подмножеств для произвольной конечной сети. Это дополняет доказанную ранее замкнутость конечного объединения RAF (`RAF_unionAll`) и согласуется с verified-источником PMC4428007, но не заменяет теорему существования.

## 2. Найденные проблемы и исправления (audit fixes)

| # | Находка | Статус | Исправление |
|---|---|---|---|
| 1 | **Не доказана нормировка вероятностной массы** четырёхсостоянийной модели `ReflectedMarkov` (`loadNext`/`loadDist` назывались распределением, но сумма масс не была теоремой). | Исправлено | Новый файл `ReflectedMarkovMass.lean` (принятые исходные файлы не менялись, SHA сохранены); доказаны `loadNext_mass`, `loadDist_mass`; **принята `lemma_reflected_markov_mass_conservation`** (`Medium.COT.loadDist_mass`, artifact `2b25830d…`): сумма вероятностей четырёх состояний равна 1 для всех rational `p` и всех `n`. |
| 2 | **Проекции разъезжались с main DB** после обновлений графа/бэкапа; `verify-full` дважды падал на `SYSTEM-BRIEF.md differs from Workbench health projection`. Быстрый `verify` до этого проходил, что маскировало дрейф. | Исправлено | Обновлены `GOAL-QUEUE.md`/`SYSTEM-BRIEF.md` после всех изменений DB; в `spec/KNOWLEDGE-LOOP.md` добавлен **Projection and full-verify gate**; в шаблон аудита добавлена проверка verification/projections. Финальный `run.ps1 verify-full` — exit 0. |
| 3 | **Преувеличение связи F-013 с toy-моделью:** формула выживания `q^n` и stationary median `ρ^(m+1)=1/2` имеют лишь одинаковую форму степенного уравнения. | Задокументировано и ограничено | В `note-f013-toy-geometric-boundary-2026-12-27` и notes зафиксировано: `q` — вероятность выживания на конечном горизонте, `ρ` — отношение stationary birth-death; нет отображения `q↔ρ` и нет вывода F-013. Дополнительно отмечена область определения `copyFidelity`/`repairChance`: при нулевых знаменателях Lean `Rat` даёт 0; для «вероятностной» интерпретации нужны `grossBirths>0`, `repair+damageInflow>0`, `copyErrors<=grossBirths`. |
| 4 | **MaxRAF-результат легко принять за безусловный/конструктивный.** | Ограничено в отчётах/заметках/контексте | Во всех записях явно: conditional on existence; нет перечисления, единственности существования или алгоритма; ранее уже исправлено least→max направление. |
| 5 | **Новый литературный кандидат Royal Society 2020** с формулировкой «union of RAFs … unique maxRAF» проверен, но `isOpenAccess=N`, CC-лицензия отсутствует. | Не зарегистрирован | Не добавлять как verified source; в `note-literature-transfer-map` зафиксирован отказ; используется существующий verified PMC4428007 (CC BY 4.0). |
| 6 | **Мелкие Lean-предупреждения** о deprecation `if_neg/if_pos` в `ReflectedBufferGeneral.lean` и конструкторах `Mol.c` в старых файлах. | Не ошибки | Не редактировать уже принятые исходники (иначе изменится source SHA и proof станет stale); учитывать при следующих новых файлах. Сборка/guard проходит. |

## 3. Аудит предыдущих этапов (кратко)

- **2026-12-25 инфраструктура/Lean-пилоты:** реальные Lean-доказательства, Mathlib пилоты F-018/F-013; в текущем `verify-full` все Mathlib targets (F-018, F-013, BirthDeath, refuters, median, p*) PASS. Регрессий нет.
- **2026-12-26 DEF-11/статические/сборка/граф:** данные и отчёты согласованы; C-007/F-018 признаны refuted/проверенными и не переоткрывались; `mass_maintaining_not_closed` admitted; DEF-11 integer-flux ограничение остаётся явным.
- **2026-12-27 maintenance/lineage-раунды:** принятые леммы (maintenance one-step/multi-step, lineage accounting/dynamics/reflection) имеют stale=0; ограничения (Int-арифметика, детерминированные нагрузки, нет real LP/эмпирики) не размыты новыми результатами. Real LP/Theorem 1 остаётся замороженным.
- **2026-12-27 литературные раунды:** 9 works / 9 verified passages / 9 verified stances; все зарегистрированные источники имеют права, проверенные полные тексты и verified stance. Метаданные без полного текста и Royal Society без OA не засчитаны. Literature transfer protocol, diminishing-returns gate, fixed-point direction check и buffer scope gate действуют.
- **Сверка старых исследований:** подтверждено отсутствие повторного запуска C-007/F-018, DEF-11 и lab-запросов; эмпирическая ось остаётся `not_tested`; большие эксперименты не запускались. F-013 остаётся архивным Mathlib-якорем, а не следствием toy-моделей.

## 4. Итоговая верификация

- `run.ps1 verify-full`: **exit 0** — fast verify + real Lean proof checker/export/replay + all 7 Mathlib pilot targets PASS; `SYSTEM-BRIEF.md matches Workbench health projection`, `GOAL-QUEUE.md matches Workbench DB projection`.
- Health: **ok**; events **1670**; assertions **39 total / 29 accepted**; proofs **28**; stale proofs **0**; notes **23**; links **88**; WIP **0**; stale_blocked **0**; blocked **7**; evidence **9 works / 9 verified passages / 9 verified stances**.
- Backup: `C:\MarfagenezData\backups\20261227-post-general-audit-round`; DB SHA-256 `614a2a211389bf972d89f1fe2703d01bd779eaa266c527a21378a57fd206a50e`.
- Текущее рабочее дерево после коммита чисто; чужие исследовательские файлы/упоминания в tracked-файлах отсутствуют (старый архив `marfagenez1` не переписывался).

## 5. Что остаётся слабым / что улучшать

1. **Стохастика всё ещё ограничена:** общий буфер доказывает только вероятность переполнения на минимальном горизонте `L`; нет полной вероятности выживания/поглощения на всех горизонтах, нет stationary/positive recurrence, нет ветвящейся популяции и строгой связи с F-013.
2. **RAF:** `MaxRAF` — условная семантика; нет конструкции/существования maxRAF для произвольной конечной сети и нет общей связи с `closureN` (только конкретный свидетель).
3. **Литература:** небольшая выборка (9 источников); нужен систематический поиск по reflected random walk/finite buffer и RAF subRAFs; новые источники — только с открытой лицензией и полным текстом.
4. **Аудит-автоматизация:** проверка проекций теперь входит в verify-full; но автоматического сравнения заявлений в отчётах с DB/артефактами нет — нужен ручной/скриптовый audit checklist при каждом крупном раунде.
5. **Риск роста мелких теорем:** 39 теорем, много простых следствий; дальнейшие принятые результаты должны закрывать один из крупных долгов ниже, а не увеличивать счётчик.

## 6. Предложение следующих оптимальных пунктов

1. **Полная задача отражённой цепи для произвольного `L`:** определить вероятность поглощения/выживания на произвольном горизонте (не только минимальном `L`); доказать для конечной цепи при `p>0` вероятность eventual absorption = 1 или точную рекуррентную формулу; затем проверить stationary distribution/positive recurrence при условиях дрейфа. Это самый большой прирост к стохастическому слою и подготовке к F-013.
2. **F-013 bridge:** построить рациональную stationary geometric birth-death chain с параметром `ρ` и доказать её медианный/хвостовой закон (аналог F-013), сравнить с toy `q^n`; либо найти контрпример к переносу. Это соединит архивный Mathlib-якорь с нашей рациональной моделью.
3. **MaxRAF existence/algorithm:** определить конструктивный оператор для конечного `N` (или перечисление подмножеств без изменения принятых файлов), доказать существование единственного maxRAF при наличии RAF и дать вычислительную процедуру; закрыть условность `lemma_maxRAF_semantic_union_unique`.
4. **Литература (transfer protocol):** систематически проверить открытые источники по (a) positive recurrence/absorption reflected random walk, (b) finite-buffer overflow, (c) RAF/CAF max union и subRAFs; только OA/CC с полным текстом; обновить verified passages/stances и гипотезы.
5. **Минимальный эксперимент — только после п.1–2:** согласовать с владельцем один маленький прогон, различающий mean-drift vs finite-buffer и toy-geometric vs stationary-median; большие миры и новые lab-запросы не запускать до готовности модели и отдельного решения.
