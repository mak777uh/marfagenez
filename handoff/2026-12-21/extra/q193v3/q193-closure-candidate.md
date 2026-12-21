# Q-193 C1 — closure candidate (route: «Подготовить closure с defer»)

**Статус: closure candidate на independent review — ЭТО НЕ ЗАКРЫТИЕ Q-193 C1.**

- Repo: `/root/marfagenez` (WSL); HEAD пин `ca54af21a67df265666b7246b1fe279ad4feda7c`; actual HEAD проверен перед сборкой и совпадает с пином — молчаливая перештамповка не выполнялась.
- Owner route: «Подготовить closure с defer» (decision evidence; НЕ repo quote, НЕ научный источник, НЕ approval closure); record: `q193-owner-decision-record.md`.
- Evidence: `q193-closure-evidence.json`; verifier: `q193_closure_verify.py` + `q193_closure_verify.log`.
- Validated v2 (`q193-parameter-map-draft-v2.md`, `q193-parameter-map-evidence-v2.json`, `q193-revision-log.md`, `q193_verify_v2.py/.log`, `q193-parameter-map-review-v2.md`) и `q193-owner-decisions.md` сохранены byte-identical (sha256 в evidence, проверяется verifier'ом).
- Repo writes = 0; writers/gates/stage/commit/push не запускались.
- Научный статус результата остаётся **Candidate** (MATH-CONTOUR-001.md:44); owner decisions/defer статус НЕ повышают.
- Объединённых межзаконных неравенств нет (docs/QUEUE.md:291); связей по совпадению имён нет (MATH-CONTOUR-001.md:19).

## A. Полная карточка MATH-CONTOUR §5

Источник обязательных полей: `docs/MATH-CONTOUR-001.md:53` — «## 5. Обязательная карточка результата»
Введение §5, `docs/MATH-CONTOUR-001.md:55`: «Каждый математический результат получает компактную карточку в существующем документе/KG-записи:»

### A1. вопрос и точная область действия

Поле §5 (`docs/MATH-CONTOUR-001.md:57`): «- вопрос и точная область действия;»

Q-193 C1: семантическая карта параметров HeredityCeiling, RepairEconomy, LineageBand, PriceIdentity **до** любых объединённых неравенств. Scope anchor: `docs/QUEUE.md:291` (строка Q-193; полная дословная цитата — в evidence `scope_anchor`).
Точная область: 27 параметров четырёх законов + decision/defer register O1–O6 + вердикты P1–P10; closure candidate процесса, не научный результат.

### A2. исходные источники с локаторами и provenance

Поле §5 (`docs/MATH-CONTOUR-001.md:58`): «- исходные источники с локаторами и provenance;»

Источники с локаторами и provenance — evidence-v2 `sources` (переполучены через `git show` на пине) + registry coverage (вычислено): HeredityCeiling=1 (F-036), PriceIdentity=3 (F-012), RepairCapacity=1 (F-032), RepairEconomy/LineageBand/SelfReference/MetabolicWorld=0.
Provenance разделена: source-declared / owner-confirmed derived / not declared — см. §C.

### A3. определения, переменные, размерности и предпосылки

Поле §5 (`docs/MATH-CONTOUR-001.md:59`): «- определения, переменные, размерности и предпосылки;»

Определения, переменные, размерности и предпосылки — validated parameter map v2 §1 (27 параметров, локаторы и дословные цитаты в evidence-v2).
Provenance размерностей: source-declared **14**, owner-confirmed derived **2** (HC-κ, HC-σ по decision O3), remaining not declared **11** из 27; aggregate **16/11** = source-declared + owner-confirmed (определение в evidence `provenance.aggregate.definition`; исторический source status v2 не перезаписан).

### A4. вывод и статус из §4

Поле §5 (`docs/MATH-CONTOUR-001.md:60`): «- вывод и статус из §4;»

Вывод: parameter-map Candidate; вердикты P1–P10 без изменений (split 5/5; P4/P6–P9 остаются **требуется решение**).
Статус из §4: **Candidate** (`docs/MATH-CONTOUR-001.md:44`: «| **Candidate** | Найдена потенциальная закономерность; предпосылки и проверка ещё не замкнуты |»). Owner decisions/defer статус НЕ повышают.

### A5. исполняемая дешёвая проверка и её команда

Поле §5 (`docs/MATH-CONTOUR-001.md:61`): «- исполняемая дешёвая проверка и её команда;»

F1 (исполнена независимо): механическая сверка evidence с файлами на HEAD через `git show` — 252/252 (review-v2 §2) + author verifier rc=0, 33/33 (`q193_verify_v2.log`).
Команды: `PYTHONDONTWRITEBYTECODE=1 python3 q193_verify_v2.py` ; `PYTHONDONTWRITEBYTECODE=1 python3 q193_closure_verify.py` (лог: `q193_closure_verify.log`).

### A6. runtime-соответствие и что именно в коде остаётся вне модели

Поле §5 (`docs/MATH-CONTOUR-001.md:62`): «- runtime-соответствие и что именно в коде остаётся вне модели;»

Runtime-соответствие: для LineageBand объявлено (`core/src/lineage.rs:28-37,132-136`); для HC/RE/PI — **defer O4**, проекции не объявлены.
Ограничение вне модели: `laws/Medium/PriceIdentity.lean:34`: «  No theorem here equates real arithmetic with Rust f64 arithmetic.»
Проекция runtime-единиц LB на нормированную d-модель — **defer O1** (включая единицу `g·I`).

### A7. эмпирические свидетели отдельно от математических

Поле §5 (`docs/MATH-CONTOUR-001.md:63`): «- эмпирические свидетели отдельно от математических;»

Эмпирические свидетели: **не утверждаются** (decision O6). Исторические агрегаты n47 (`docs/FINDING-2222.md`) используются только как discovery-контекст, отдельно от математики.
Per-event данные пишутся как **не сохранено** (правило §5, `docs/MATH-CONTOUR-001.md:68`); исторический свидетель `docs/MATH-GRAPH-SUPPLEMENT-2026-12-21.md:46`: «- Сырые per-event логи n47–n75 не персистированы → ребро «демография → null f/7» пока не заполняется данными (E0.1b fail-closed до решения).»

### A8. фальсификатор и минимальный контрпример

Поле §5 (`docs/MATH-CONTOUR-001.md:64`): «- фальсификатор и минимальный контрпример;»

F1 — исполнена (см. A5). F2 — scoped search по κ: в цитируемом scope общее объявление единицы для HC-κ/RE-κ не найдено; **это не универсальное доказательство отсутствия** (scope: 11 файлов, список в evidence `falsifiers.F2.scope_definition`).
F3 — **NOT executed, NOT-CLAIMED**: O1 deferred, составные LB-неравенства запрещены до отдельного решения; минимальный контрпример не строится.

### A9. discovery/validation-разделение исторических данных

Поле §5 (`docs/MATH-CONTOUR-001.md:65`): «- discovery/validation-разделение исторических данных;»

n47 — только discovery-контекст; validation-группа не названа → остаётся discovery. Правило `docs/MATH-CONTOUR-001.md:86`: «Для старых серий явно разделяются **discovery** и **validation**. Результат, использованный для подбора формулы, не выдаётся за её независимое подтверждение. Если данных недостаточно, остаётся интервал или «неизвестно», а не псевдоточная реконструкция.»
Примечание §5 (`docs/MATH-CONTOUR-001.md:68`): «Отсутствующие per-event данные пишутся как «не сохранено». Реконструкция из агрегатов и догадки запрещены.»

### A10. следующий самый дешёвый различающий шаг

Поле §5 (`docs/MATH-CONTOUR-001.md:66`): «- следующий самый дешёвый различающий шаг.»

Следующий самый дешёвый различающий шаг: **focused independent review этого closure candidate** (draft + evidence + verifier log).
После review — execution owner decisions в repo отдельным пакетом (если approved); Q-189 остаётся held до Q-149 wiring + C4/C5.

## B. Owner decision / defer register

Источник решений: выбор владельца «Подготовить closure с defer» (decision evidence; record: `q193-owner-decision-record.md`).

| id | status | решение | остаточные ограничения |
|---|---|---|---|
| O1 | **deferred** | явный defer проекции runtime→нормированная LineageBand d∈[0,1], включая единицу g·I в d' = d + w − ρ·g·I | любые составные LB-неравенства запрещены до отдельного решения владельца; F3 не исполняется и явно NOT-CLAIMED, пока O1 deferred; проекция runtime-единиц (lineage.rs:28/30/32/34) на нормированную модель не сведена |
| O2 | **deferred** | явный defer единиц RepairEconomy E/c₀/резерв/масса и производных (maint/income/κ/δ/ρ) | RE-параметры не участвуют в составных неравенствах до отдельного решения; размерности остаются выведенными из формул, не объявленными |
| O3 | **confirmed** | владелец подтверждает выведенные размерности: HC-κ = размерность μ; HC-σ = безразмерная | подтверждение относится только к HC-κ и HC-σ; остальные со статусом **не объявлено** сохраняются (O2/O4) |
| O4 | **deferred** | явный defer runtime-проекций для HeredityCeiling/RepairEconomy/PriceIdentity | RUNTIME-стадия контура не заявляется; ограничение PriceIdentity.lean:34 (ℝ ≠ Rust f64) сохранено |
| O5 | **deferred** | явный defer registry/FORMULA-покрытия outside C1 (RepairEconomy/LineageBand/SelfReference/MetabolicWorld = 0 записей) | связь с Q-149 сохранена (реестр/аудит/проводка — пакет Q-149); Q-189 остаётся held до Q-149 wiring + C4/C5; пробел задокументирован как известное ограничение карты |
| O6 | **confirmed** | n47-проекции alpha↔L / births↔w_i / mu_grow↔μ остаются НЕ утверждёнными | per-event данные «не сохранено» (MATH-GRAPH-SUPPLEMENT-2026-12-21.md:46); реконструкция из агрегатов запрещена (MATH-CONTOUR-001.md:68); статус Empirically supported НЕ присваивается (MATH-CONTOUR-001.md:48); любая инструментальная проверка — только через отдельный замороженный prereg |

- P4/P6–P9 остаются со статусом «требуется решение» (verdicts не менялись).
- связи по совпадению имён символов не заявляются (MATH-CONTOUR-001.md:19).
- объединённые межзаконные неравенства не заявляются (docs/QUEUE.md:291).
- Q-189 остаётся held до Q-149 wiring + C4/C5.

## C. Provenance counts (честное разделение)

- source-declared dimensions: **14** (HC-mu, HC-L, HC-r, RE-n, LB-w, LB-ρ, LB-I, LB-m, LB-g, LB-d, PI-N, PI-w_i, PI-z_i, PI-Δz_i).
- owner-confirmed derived (decision O3): **+2** (HC-κ, HC-σ) — НЕ явное объявление в исходных .lean/FORMULA; исторический source status v2 сохранён.
- remaining not declared: **11** из 27 (RE-c0, RE-δ, RE-ρ, RE-E, RE-maint, RE-income, RE-κ, RE-payout, LB-e, LB-rate, LB-birth_threshold).
- aggregate **16/11** = source-declared (14) + owner-confirmed (2) / remaining (11); определение: aggregate 16/11 = source-declared (14) + owner-confirmed derived (2) / remaining not declared (11); НЕ перезаписывает исторический source status validated v2 (там HC-κ/HC-σ остаются «не объявлено»)

## D. Вердикты P1–P10 (без изменений)

split: **не отождествимо** — 5, **требуется решение** — 5; kind: same-name 5 / semantic 5. P4/P6–P9 остаются **требуется решение**.
Правила: `docs/MATH-CONTOUR-001.md:19`: «2. **Сопоставление.** Общие переменные, размерности, предпосылки, различные estimand, противоречия и пробелы. Совпадение имён символов само по себе связью не считается.»; `docs/QUEUE.md:291` (QUEUE.md:291) — объединённых неравенств нет.

## E. Чего этот candidate НЕ доказывает / NOT-CLAIMED

- **НЕ закрытие Q-193 C1** — статус closure candidate на independent review.
- F3 **NOT executed, NOT-CLAIMED** (O1 deferred); составных LB-неравенств нет.
- Никаких новых теорем, эмпирики, численных предсказаний; Empirically supported НЕ присваивается (O6).
- Runtime-проекции HC/RE/PI не заявлены (O4 deferred); единицы RE не объявлены (O2 deferred).
- Registry/FORMULA-покрытие не наращено (O5 deferred outside C1); Q-189 held.
- Owner-confirmed derivation (O3) НЕ означает, что единицы были явно объявлены в исходных источниках.

## F. Следующие шаги

1. **Focused independent review этого closure candidate** (candidate md + closure-evidence.json + verifier log).
2. При GO ревью — execution owner decisions в repo отдельным Approved-пакетом (вне этого scratch).
3. Q-189 — только после Q-149 wiring + C4/C5 (held).

---
Counts: параметров 27 (HC 5 / RE 9 / LB 9 / PI 4); размерности source-declared 14 + owner-confirmed 2 / remaining 11 (aggregate 16/11); пар 10 (same-name 5 / semantic 5); verdicts 5/5; decision register 6 (confirmed 2 / deferred 4).

Protected files (byte-identical, sha256 в evidence `protected_files`): `q193-parameter-map-draft-v2.md`, `q193-parameter-map-evidence-v2.json`, `q193-revision-log.md`, `q193_verify_v2.py`, `q193_verify_v2.log`, `q193-parameter-map-review-v2.md`, `q193-owner-decisions.md`, `q193-parameter-map-draft.md`, `q193-parameter-map-evidence.json`.
Repo writes = 0.
