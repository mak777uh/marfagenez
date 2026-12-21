# Q-193 C1 — revision log v1 → v2 (после independent review, CONDITIONAL GO)

- Объект ревью: `q193-parameter-map-review.md` (98 строк, verdict CONDITIONAL GO: mechanical evidence GO 213/213, требуются R1–R4; R5 рекомендована).
- Пин HEAD: `ca54af21a67df265666b7246b1fe279ad4feda7c` (все цитаты v2 получены через `git show HEAD:path`, не working tree).
- Исторический HEAD v1: `53a7f78bd5d0cf72f66eec0bf760e4217af76921`. Rebase чист: `git diff --name-only` даёт только `docs/PROBLEMS.md`, `docs/agent/AGENT_LOG.md`, `docs/agent/AGENT_STATE.md`, `lab/policy/audit-append-only-allowlist.json`; пересечение с цитируемыми файлами — ∅ (вычислено builder'ом и verifier'ом).
- Репозиторий не изменялся: только чтение (`git show`, `git diff`); writers/gates/stage/commit/push не запускались; `PYTHONDONTWRITEBYTECODE=1`.
- Исходники v1 сохранены неизменными для аудита (sha256 до и после совпали):
  - `q193-parameter-map-draft.md` — `a9a1c41b262a8de113332d6dd124dc4a0b2b4cf1515ade39ee18de29a69f6990`
  - `q193-parameter-map-evidence.json` — `abed3e57cd338bc3a37448099d26ae776fd5500230fc39f8afcee81eef719f84`
  - `q189-q193-next-slice.md` — `3b81020490c380e842a6fed546b489a0000eaeef11c04e768d43e3beb27d38b6`
- Новые артефакты v2: `q193-parameter-map-draft-v2.md`, `q193-parameter-map-evidence-v2.json`, `q193_verify_v2.py`, `q193_verify_v2.log`, `q193_build_v2.py` (генератор, для воспроизводимости), этот лог.

## R1–R5 → что изменено → evidence/log

| правка | требование ревью | что изменено в v2 | evidence / log |
|---|---|---|---|
| **R1** (material) | признать runtime-объявления источником размерности (option a, выбор координатора); переклассифицировать LB-I/LB-w/LB-m/LB-ρ по `core/src/lineage.rs:28/30/32/34`; пересчитать счётчики; O1 сохранить открытым, но исправить посылку; P2 переписать | Ячейки LB-I (вещество/особь/шаг, `:28`), LB-w (целость/шаг, `:30`), LB-m (энергия/шаг, `:32`), LB-ρ (целость/энергия, `:34`) → статус «объявлено» с locators на doc-комментарии runtime. O1 переписан: открыта **проекция** runtime-системы единиц на нормированную Lean-модель d∈[0,1], включая единицу `g·I` в `d' = d + w − ρ·g·I` (ложное «ни в lineage.rs» удалено). P2 переписан: RE-ρ=масса/такт (выведена из massAfter) vs LB-ρ=целость/энергия (**объявлена** `:34`) — различие усилено, ложная ссылка на необъявленную LB-ρ убрана | evidence-v2: `r1_runtime_dimension_source`, ячейки `parameters[]`, `open_items[O1]`, `pairs[P2]`; verifier: «R1: LB-I/LB-w/LB-m/LB-rho declared…», «R1: O1 premise fixed…», «R1: P2 argument clean…» — PASS |
| **R2** | явная non-attribution: `docs/FORMULA-REPAIR-CAPACITY.md` принадлежит `laws/Medium/RepairCapacity.lean` (F-032, `Medium.collapse_threshold`), не поставляет единицы/вердикты для RepairEconomy; не импортировать его §3 в RE; план `q189-q193-next-slice.md` п.2 — superseded warning'ом | Добавлен блок `r2_non_attribution` (statement + quotes `FORMULA-REPAIR-CAPACITY.md:1,14,57,89` + `RepairCapacity.lean:69` + registry F-032) и строка в draft-v2 §0; SUPERSEDED-warning зафиксирован в evidence-v2, draft-v2 §0 и здесь. Исходный план оставлен неизменным для аудита. §3 таблицы единиц REPAIR-CAPACITY в строки RE **не импортирован** (verifier: locators на FORMULA-REPAIR-CAPACITY только внутри `r2_non_attribution`) | verifier: «R2: …» ×5 — PASS; registry: F-032 → `RepairCapacity.lean` (`Medium.collapse_threshold`, formalizes) |
| **R3** | перештамповать на текущий полный HEAD `ca54af21…`; F1 должен указывать актуальный SHA; исторический HEAD и rebase-отметку сохранить | `head` = полный SHA в evidence-v2 и draft-v2; `historical_head` = `53a7f78b…`; блок `r3_rebase` с changed_files и пустым пересечением; F1 в draft-v2 §4 указывает на полный SHA и verifier `q193_verify_v2.py` | verifier: «R3: …» ×5 — PASS (включая «F1 points at the actual full SHA», «rebase clean… intersection=[]») |
| **R4** | чистая двухклассовая таксономия kind (5 same-name / 5 semantic); явные определения verdicts; raw verdicts и counts должны совпадать exactly; назвать, что P2/P5 держатся на ролевом аргументе; пересчитать split, не наследуя 5/5 автоматически | `kind` ∈ {`same-name`, `semantic`} (ровно 5/5); verdicts — чистые синглтоны {«не отождествимо», «требуется решение»}; определения verdicts и kind в evidence (`r4_verdict_definitions`, `r4_kind_taxonomy`) и draft-v2 §2; у каждой пары поле `verdict_basis` (P2/P5 явно «role»); counts пересчитаны из raw-массивов и совпадают с блоком exactly | verifier: «R4: …» ×5 — PASS; «counts: block equals recomputation» — PASS. Пере-вывод P1–P10 — таблица ниже |
| **R5** (рекомендована) | расширить O5 (SelfReference.lean и MetabolicWorld.lean тоже 0 registry records); явное правило включения параметров + пограничные символы §8 ревью честно, без раздувания scope | O5 расширен (0 записей у RepairEconomy.lean, LineageBand.lean, **SelfReference.lean, MetabolicWorld.lean** — вычислено по полю `file`); добавлен блок `r5_inclusion_rule` с правилом и явным списком исключений (repair_G/G/μ(p)/p*(δ) — цитаты D-Q12; ι/s/ok — оракульная механика, представлена RE-payout; wear_shock, birth_cost, max_population — runtime-константы вне уравнений; mutation — упомянута в прозе LineageBand.lean:18, но не в уравнениях); добавлена строка **LB-birth_threshold** (runtime-поле, цитируемое LineageBand.lean:18) | verifier: «R5: …» ×3 — PASS; «registry: … SelfReference=0; MetabolicWorld=0» — PASS |

## Пересчёт размерностей (R1+R5)

| | v1 (HEAD 53a7f78b) | v2 (HEAD ca54af21) |
|---|---|---|
| параметров | 26 | **27** (добавлена LB-birth_threshold, R5) |
| размерность «объявлено» | 10 | **14** (LB-I, LB-w, LB-m, LB-ρ переклассифицированы по lineage.rs:28/30/32/34, R1) |
| размерность «не объявлено» | 16 | **13** (16 − 4 переклассифицированных + 1 новая строка LB-birth_threshold) |
| по законам | HC 5, RE 9, LB 8, PI 4 | HC 5, RE 9, **LB 9**, PI 4 |

## Пере-вывод вердиктов P1–P10 (R4: split пересчитан, не унаследован)

Определения (R4): «не отождествимо» = источники дают несовместимые роли/размерности (отождествление противоречило бы источникам); «требуется решение» = источники молчат об общей единице/проекции, отождествление возможно, но требует явного решения. Проводящая линия: same-name пары с различающимися в источниках ролями → «не отождествимо»; semantic-пары одного рода величин с разными носителями/единицами или молчащими источниками → «требуется решение»; категориально разные виды величин → «не отождествимо».

| пара | v1 | v2 | basis (v2) | почему |
|---|---|---|---|---|
| P1 κ=κ | не отождествимо (смешанная метка отсутствовала, но counts писали 5) | **не отождествимо** | role + dimension | роли и форсированные формулами размерности различны (без изменений по сути) |
| P2 ρ=ρ | «не отождествимо (по роли); размерность LB-ρ не объявлено → O1» — **смешанная метка, counts не совпадали** | **не отождествимо** (чистая метка) | role (primary) + dimension | R1: LB-ρ теперь объявлена (целость/энергия, lineage.rs:34); ложная ссылка удалена; различие усилено |
| P3 w vs w_i | не отождествимо | **не отождествимо** | role + dimension (обе объявлены) | LB-w теперь объявлена «целость/шаг» (lineage.rs:30); аргумент обновлён |
| P4 E vs e | требуется решение | **требуется решение** | sources silent on common unit | единицы обеих не объявлены; роли близки |
| P5 n vs N | не отождествимо | **не отождествимо** | **role** (явно названо по R4) | роли явно различны (такты vs родители) |
| P6 r↔ρ | требуется решение | **требуется решение** | sources silent on unification; dimensions recorded | LB-ρ теперь объявлена (целость/энергия) — факт записан в аргумент; унификация семейства «починка» по-прежнему требует решения |
| P7 I↔income | требуется решение | **требуется решение** | sources silent | LB-I теперь объявлена (вещество/особь/шаг, :28); RE-income единица не объявлена |
| P8 m↔maint | требуется решение | **требуется решение** | sources silent; rule MATH-CONTOUR:19 | LB-m теперь объявлена (энергия/шаг, :32); runtime-совпадение имён `maint` не является связью |
| P9 δ↔w | требуется решение | **требуется решение** | sources silent on projection | LB-w теперь объявлена (целость/шаг, :30); носители различны («износ описания» vs «износ целости») |
| P10 L↔I | не отождествимо | **не отождествимо** | role (категориально разные виды: длина vs поток) | LB-I объявлена (:28); аргумент обновлён |

Итоговый split v2: «не отождествимо» — 5 (P1, P2, P3, P5, P10), «требуется решение» — 5 (P4, P6, P7, P8, P9). Split совпадает с v1 по числу, но **не унаследован автоматически**: каждая пара пере-выведена по новым определениям и фактам R1 (см. таблицу); изменились метки (P2 теперь чистая), basis-поля и аргументы (P2, P3, P6–P10). Raw verdicts и counts block совпадают exactly (verifier: «counts: block equals recomputation», «R4: counts verdict_split matches raw verdicts» — PASS).

## Verifier v2 —summary (лог: `q193_verify_v2.log`)

- Команда: `PYTHONDONTWRITEBYTECODE=1 python3 q193_verify_v2.py` (читает repo только через `git show ca54af21…:path`).
- **FINAL_RC=0**; проверок 33, failed 0; результат `ALL_CHECKS_PASS`.
- Цитаты: **252 проверено, 0 расхождений** (≥213 требуется; точное число пересчитано — 252; рост относительно v1 за счёт новых цитат R1/R2/R5: lineage.rs:28/30/32/34/36-37/49-53/58, FORMULA-REPAIR-CAPACITY.md:1/14/57/89, RepairCapacity.lean:69, QUEUE.md:291, границы включения HC:8/10/11/46, RE:97-100, LB:18).
- Registry coverage независимо пересчитан из `git show` JSON и совпадает с evidence (HeredityCeiling=1, PriceIdentity=3, RepairCapacity=1, RepairEconomy=0, LineageBand=0, SelfReference=0, MetabolicWorld=0).
- Overclaim-скан draft-v2: статус-слова только в цитатах шкалы §7; все строки с ≤/≥/⟺ классифицированы (QUOTE 22, TABLE 9, LOCATOR_PROSE 2, UNCLASSIFIED 0); cross-law chained-inequality паттернов вне цитат — 0; карта помечена Candidate.
- Два первых прогона verifier дали 2 FAIL — оба оказались ложными срабатываниями самого verifier'а (регэксп ловил буквы внутри слов FINDING/LineageBand; строка added_rows без backtick-локаторов). Исправлены builder (backticks) и verifier (word-boundary lookarounds + scan только prose-строк, таблицы/цитаты — evidence-ячейки); финальный прогон чистый. История правок verifier'а сохранена в его исходнике.

## Оставшиеся решения владельца/исполнителя (O1–O6; ревью и драфт их НЕ решают)

- **O1** (посылка после R1 исправлена): проекция системы единиц runtime (I=вещество/особь/шаг `:28`, w=целость/шаг `:30`, m=энергия/шаг `:32`, ρ=целость/энергия `:34`) на нормированную Lean-модель d∈[0,1] (clamp `:135`, порог `d ≥ 1` LineageBand.lean:17), включая единицу `g·I` в `d' = d + w − ρ·g·I` (LineageBand.lean:16). — владелец.
- **O2**: явные единицы RepairEconomy (резерв E, масса c₀). — владелец/исполнитель.
- **O3**: формальное подтверждение/объявление выведенных размерностей HC-κ (размерность μ) и HC-σ (безразмерна). — reviewer.
- **O4**: runtime-проекции для HeredityCeiling/RepairEconomy/PriceIdentity — объявить или маркировать «не объявлено». — владелец/исполнитель.
- **O5**: пробел registry/FORMULA-покрытия (включая SelfReference.lean и MetabolicWorld.lean, R5). — владелец, вне C1.
- **O6**: гипотезы проекций агрегатов n47 на параметры (alpha↔L, births↔w_i, mu_grow↔μ) — не объявлены источниками, в драфте не утверждаются. — владелец.

## Что нужно дальше

**Focused independent re-review именно v2**: `q193-parameter-map-draft-v2.md` + `q193-parameter-map-evidence-v2.json` + `q193_verify_v2.py`/`q193_verify_v2.log` (rc=0, 252/252 цитат). Ревьюеру предлагается: (1) независимо перепрогнать verifier или сверить evidence с `git show ca54af21…:path`; (2) проверить пере-вывод P1–P10 и переклассификацию LB-* (R1) по первоисточникам; (3) подтвердить non-attribution (R2) и правило включения (R5) либо указать пропущенные пограничные символы; (4) вынести решения O1–O6 или оставить их открытыми.

**Q-193 C1 этим пакетом НЕ закрывается.** Новых теорем, эмпирических результатов и численных предсказаний нет; все числа — дословные цитаты источников на HEAD `ca54af21a67df265666b7246b1fe279ad4feda7c`. Объединённых межзаконных неравенств в v2 нет (ограничение QUEUE.md:291). Репозиторий не изменялся; запись — только в scratch.
