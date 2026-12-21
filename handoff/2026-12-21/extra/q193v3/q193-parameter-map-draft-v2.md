# Q-193 C1 — карта параметров четырёх законов (scratch-драфт v2, после ревью R1–R5)

- Repo: `/root/marfagenez` (WSL), HEAD `ca54af21a67df265666b7246b1fe279ad4feda7c` (пин; все цитаты получены через `git show HEAD:path`).
- Исторический HEAD v1: `53a7f78bd5d0cf72f66eec0bf760e4217af76921`; rebase чист: изменились только `docs/PROBLEMS.md`, `docs/agent/AGENT_LOG.md`, `docs/agent/AGENT_STATE.md`, `lab/policy/audit-append-only-allowlist.json` — цитируемых файлов среди них нет (пересечение ∅, вычислено).
- Сгенерировано: 2026-12-21T15:28:32Z UTC. Read-only: репозиторий только читался; запись — только в scratch.
- Ревью: `q193-parameter-map-review.md` (CONDITIONAL GO). В v2 применены R1–R5; это НЕ закрытие Q-193.
- Машиночитаемые evidence: `q193-parameter-map-evidence-v2.json`; независимый verifier: `q193_verify_v2.py` (+ лог `q193_verify_v2.log`).
- Статус драфта по MATH-CONTOUR-001 §4: **Candidate** (docs/MATH-CONTOUR-001.md:44).
- Ограничение среза (docs/QUEUE.md:291, Q-193): семантическая сверка **до** любых объединённых неравенств; объединённых неравенств в драфте нет.
- Правило контура: совпадение имён символов само по себе связью не считается (docs/MATH-CONTOUR-001.md:19).
- Новых теорем и эмпирических результатов драфт не заявляет; все цитаты — дословные строки источников на HEAD.

## 0. Источники, статусы, non-attribution (R2) и покрытие registry

| закон | .lean | запись (record) | FORMULA doc / registry | статус источника |
|---|---|---|---|---|
| HeredityCeiling | `laws/Medium/HeredityCeiling.lean` | `docs/FORMULA-HEREDITY-CEILING.md` (F-036) | registry: F-036 ×1 (`proves_under_assumptions`, `main_accepted`) | «derived in core Lean» — FORMULA-HEREDITY-CEILING.md:4 |
| RepairEconomy | `laws/Medium/RepairEconomy.lean` | `docs/FINDING-2148.md` | FORMULA doc **не найден**; registry: 0 записей | FINDING-2148.md:4-5: «6 теорем, `sorry` нет, `lake build Medium` зелёный» |
| LineageBand | `laws/Medium/LineageBand.lean` | `docs/FINDING-2137.md` (+ замеры FINDING-2136) | FORMULA doc **не найден**; registry: 0 записей | FINDING-2137.md:66: «Build completed successfully (18217 jobs), без `sorry`» |
| PriceIdentity | `laws/Medium/PriceIdentity.lean` | `docs/FORMULA-ROUND2-F-012.md` (F-012) | registry: F-012 ×3 (`formalizes` + 2× `proves_under_assumptions`, все `main_accepted`) | FORMULA-ROUND2-F-012.md:5: «`derived` … применение к marfagenez пока `postulated`» |
| мир LineageBand | `core/src/lineage.rs` | уравнения шага + doc-комментарии Env/Rules | — | FINDING-2137.md:13; размерности по R1: lineage.rs:28/30/32/34 |
| вход RepairEconomy | `laws/Medium/MetabolicWorld.lean` (payout), `laws/Medium/SelfReference.lean` (massAfter) | — | registry: 0 записей у обоих (R5) | MetabolicWorld.lean:39; SelfReference.lean:110 |

**Non-attribution (R2).** docs/FORMULA-REPAIR-CAPACITY.md принадлежит laws/Medium/RepairCapacity.lean (узел F-032, декларация Medium.collapse_threshold) и НЕ поставляет единицы/вердикты для RepairEconomy. Его §3 «Единицы» относится к параметрам RepairCapacity (C0, τ, γ, d, Cmin) и не импортируется в строки RepairEconomy.
Evidence: `docs/FORMULA-REPAIR-CAPACITY.md:1`; `docs/FORMULA-REPAIR-CAPACITY.md:14`; `docs/FORMULA-REPAIR-CAPACITY.md:57`; `docs/FORMULA-REPAIR-CAPACITY.md:89`; `laws/Medium/RepairCapacity.lean:69`.

**SUPERSEDED-warning (R2).** SUPERSEDED: план q189-q193-next-slice.md, раздел «Входы», пункт 2 ошибочно перечислял docs/FORMULA-REPAIR-CAPACITY.md («есть §3 Единицы с таблицей RU») как вход RepairEconomy. Этот пункт superseded данной non-attribution строкой (R2 ревью q193-parameter-map-review.md §4): таблица единиц принадлежит закону RepairCapacity (F-032), перенос её единиц на параметры RepairEconomy был бы подменой закона. Исходный файл плана оставлен неизменным для аудита; предупреждение зафиксировано здесь, в draft-v2 §0 и в q193-revision-log.md.

Вычисленное покрытие registry (`lab/lean-formula-links.json` @ ca54af21a67d, по полю `file`): HeredityCeiling → F-036/proves_under_assumptions/main_accepted; RepairEconomy → 0 записей; LineageBand → 0 записей; PriceIdentity → F-012/formalizes/main_accepted, F-012/proves_under_assumptions/main_accepted, F-012/proves_under_assumptions/main_accepted; RepairCapacity → F-032/formalizes/main_accepted; SelfReference → 0 записей; MetabolicWorld → 0 записей.

### 0.1 Правило включения параметров (R5)

В карту включаются: (1) переменные модели (типа ℝ/ℕ), объявленные binders собственных def/theorem четырёх законов и несущие физическую роль в модели закона; (2) runtime-поля, цитируемые уравнениями/прозой закона (для LineageBand — LineageBand.lean:15-18 ↔ core/src/lineage.rs); (3) входные величины композиций, цитируемые теоремами закона (payout — MetabolicWorld.lean:39-42; massAfter — SelfReference.lean:110-111). Не включаются: proof-гипотезы (h…), type-переменные (ι), оракульная механика (s, ok — представлена строкой RE-payout), ссылки на внешние вопросы в модульных доках (repair_G, G, μ(p), p*(δ) — цитаты D-Q12, не binders собственных def), runtime-константы, не цитируемые уравнениями закона.

Граница (явно исключено, чтобы F1 был однозначным):

| символы | причина | evidence |
|---|---|---|
| `repair_G / G / μ(p) / p*(δ)` | ссылки на внешний вопрос D-Q12 в модульном доке HeredityCeiling.lean; не binders собственных def/theorem | `laws/Medium/HeredityCeiling.lean:8`; `laws/Medium/HeredityCeiling.lean:10`; `laws/Medium/HeredityCeiling.lean:11`; `laws/Medium/HeredityCeiling.lean:46` |
| `ι, s, ok` | оракульная механика композиции no_repair_without_verified (MetabolicWorld); представлена строкой RE-payout | `laws/Medium/RepairEconomy.lean:97-100` |
| `wear_shock` | runtime-константа Env, не цитируется уравнениями LineageBand.lean:15-18 | `core/src/lineage.rs:36-37` |
| `birth_cost, max_population` | runtime-константы Rules, не цитируются уравнениями закона | `core/src/lineage.rs:49-51`; `core/src/lineage.rs:58` |
| `mutation` | упомянута в прозе LineageBand.lean:18 («ребёнок наследует g с мутацией»), но не входит в уравнения/теоремы закона; runtime-константа Rules (lineage.rs:52-53,58) | `laws/Medium/LineageBand.lean:18`; `core/src/lineage.rs:52-53`; `core/src/lineage.rs:58` |

Добавленные строки: LB-birth_threshold — runtime-поле `Rules.birth_threshold` (`core/src/lineage.rs:49`), цитируемое `LineageBand.lean:18` (рождение ⟺ e ≥ birth_threshold).

## 1. Карта параметров

Статус размерности: **объявлено** — единица/размерность явно задокументирована в цитируемом источнике (включая runtime doc-комментарии по R1 option a); **не объявлено** — явно не задокументирована (драфт её не выдумывает; если размерность следует из формулы источника, указан локатор-базис).

### 1.1 HeredityCeiling (F-036)

| id | символ | роль (источник) | размерность | статус | определение | runtime-имя |
|---|---|---|---|---|---|---|
| HC-mu | `μ` | доля ошибочных символов на поколение (docs/FORMULA-HEREDITY-CEILING.md:20; laws/Medium/HeredityCeiling.lean:54) | доля ошибочных символов на поколение (проза; формальная таблица единиц в записи отсутствует) (docs/FORMULA-HEREDITY-CEILING.md:20) | объявлено | laws/Medium/HeredityCeiling.lean:55 | не объявлено |
| HC-L | `L` | длина описания (в символах) (docs/FORMULA-HEREDITY-CEILING.md:20; laws/Medium/HeredityCeiling.lean:15-16) | символы (проза: «сколько символов починка способна удержать») (laws/Medium/HeredityCeiling.lean:15-16) | объявлено | laws/Medium/HeredityCeiling.lean:61 | не объявлено |
| HC-r | `r` | мощность починки (сколько ошибок за поколение она снимает) (docs/FORMULA-HEREDITY-CEILING.md:20-21) | ошибки за поколение (= размерность errFlux μ·L; проза) (docs/FORMULA-HEREDITY-CEILING.md:20-21) | объявлено | laws/Medium/HeredityCeiling.lean:58 | не объявлено |
| HC-κ | `κ` | цена содержания починки на символ (самоописание) (docs/FORMULA-HEREDITY-CEILING.md:36-37; laws/Medium/HeredityCeiling.lean:27-28) | не объявлено (явная единица не названа); из selfFlux μ κ L = (μ + κ)·L следует размерность μ (laws/Medium/HeredityCeiling.lean:64) | не объявлено | laws/Medium/HeredityCeiling.lean:64; laws/Medium/HeredityCeiling.lean:67 | не объявлено |
| HC-σ | `σ` | quasispecies-порог: доля верных копий exp(−μ·L) держится выше σ⁻¹ (laws/Medium/HeredityCeiling.lean:139; docs/FORMULA-HEREDITY-CEILING.md:51) | не объявлено (явно); σ⁻¹ сравнивается с безразмерной долей faithful, откуда σ безразмерна (laws/Medium/HeredityCeiling.lean:140-141) | не объявлено | laws/Medium/HeredityCeiling.lean:73 | не объявлено |

Точные цитаты:

- **HC-mu** роль, `docs/FORMULA-HEREDITY-CEILING.md:20`: «Пусть `μ` — доля ошибочных символов на поколение, `L` — длина описания, `r` — мощность починки»
- **HC-mu** роль, `laws/Medium/HeredityCeiling.lean:54`: «/-- Поток ошибок на описание длины `L` при доле ошибочных символов `μ`. -/»
- **HC-mu** размерность-базис, `docs/FORMULA-HEREDITY-CEILING.md:20`: «Пусть `μ` — доля ошибочных символов на поколение, `L` — длина описания, `r` — мощность починки»
- **HC-mu** определение, `laws/Medium/HeredityCeiling.lean:55`: «def errFlux (μ L : ℝ) : ℝ := μ * L»
- **HC-mu** примечание: входит в errFlux μ L = μ·L и в quasispecies-якорь μ·L < ln σ
- **HC-L** роль, `docs/FORMULA-HEREDITY-CEILING.md:20`: «Пусть `μ` — доля ошибочных символов на поколение, `L` — длина описания, `r` — мощность починки»
- **HC-L** роль, `laws/Medium/HeredityCeiling.lean:15-16`: «`errFlux μ L = μ·L` — поток ошибок на описание длины `L`; `maintainable μ r L` — починка мощности `r` его покрывает; `ceiling μ r = r/μ` — сколько символов починка способна удержать.»
- **HC-L** размерность-базис, `laws/Medium/HeredityCeiling.lean:15-16`: «`errFlux μ L = μ·L` — поток ошибок на описание длины `L`; `maintainable μ r L` — починка мощности `r` его покрывает; `ceiling μ r = r/μ` — сколько символов починка способна удержать.»
- **HC-L** определение, `laws/Medium/HeredityCeiling.lean:61`: «def maintainable (μ r L : ℝ) : Prop := errFlux μ L ≤ r»
- **HC-r** роль, `docs/FORMULA-HEREDITY-CEILING.md:20-21`: «Пусть `μ` — доля ошибочных символов на поколение, `L` — длина описания, `r` — мощность починки (сколько ошибок за поколение она снимает). Поток ошибок `errFlux μ L = μ·L`; описание удерживается,»
- **HC-r** размерность-базис, `docs/FORMULA-HEREDITY-CEILING.md:20-21`: «Пусть `μ` — доля ошибочных символов на поколение, `L` — длина описания, `r` — мощность починки (сколько ошибок за поколение она снимает). Поток ошибок `errFlux μ L = μ·L`; описание удерживается,»
- **HC-r** определение, `laws/Medium/HeredityCeiling.lean:58`: «def ceiling (μ r : ℝ) : ℝ := r / μ»
- **HC-κ** роль, `docs/FORMULA-HEREDITY-CEILING.md:36-37`: «Если описание обязано кодировать и свою починку, символ платит дважды: `selfFlux μ κ L = (μ + κ)·L`, где `κ` — цена содержания починки на символ. Тогда»
- **HC-κ** роль, `laws/Medium/HeredityCeiling.lean:27-28`: «Самореферентное описание обязано кодировать и **свою машинерию починки** с ценой `κ` на символ, поэтому поток ошибок становится `(μ + κ)·L`, а потолок — `selfCeiling μ κ r = r/(μ + κ)`.»
- **HC-κ** размерность-базис, `laws/Medium/HeredityCeiling.lean:64`: «def selfFlux (μ κ L : ℝ) : ℝ := (μ + κ) * L»
- **HC-κ** определение, `laws/Medium/HeredityCeiling.lean:64`: «def selfFlux (μ κ L : ℝ) : ℝ := (μ + κ) * L»
- **HC-κ** определение, `laws/Medium/HeredityCeiling.lean:67`: «def selfCeiling (μ κ r : ℝ) : ℝ := r / (μ + κ)»
- **HC-κ** примечание: размерностный вывод из формулы источника, не явное объявление (O3)
- **HC-σ** роль, `laws/Medium/HeredityCeiling.lean:139`: «/-- Quasispecies-якорь: верная копия держится выше `σ⁻¹` ровно тогда, когда `μ·L < ln σ`. -/»
- **HC-σ** роль, `docs/FORMULA-HEREDITY-CEILING.md:51`: «Доля верных копий `faithful μ L = exp(−μ·L)` держится выше `σ⁻¹` ровно тогда, когда `μ·L < ln σ`»
- **HC-σ** размерность-базис, `laws/Medium/HeredityCeiling.lean:140-141`: «theorem faithful_gt_inv_iff {σ μ L : ℝ} (hσ : 0 < σ) :     σ⁻¹ < faithful μ L ↔ μ * L < Real.log σ := by»
- **HC-σ** определение, `laws/Medium/HeredityCeiling.lean:73`: «def faithful (μ L : ℝ) : ℝ := Real.exp (-(μ * L))»
- **HC-σ** примечание: вывод подтверждён ревью §2 (O3)

### 1.2 RepairEconomy (запись FINDING-2148)

| id | символ | роль (источник) | размерность | статус | определение | runtime-имя |
|---|---|---|---|---|---|---|
| RE-c0 | `c₀` | начальная масса описания (laws/Medium/SelfReference.lean:110; docs/FINDING-2148.md:17) | не объявлено (единица массы не названа); из massAfter следует «масса» (laws/Medium/SelfReference.lean:111) | не объявлено | laws/Medium/SelfReference.lean:111 | не объявлено |
| RE-δ | `δ` | износ описания (docs/FINDING-2148.md:15; laws/Medium/RepairEconomy.lean:10) | не объявлено (явно); из massAfter c₀ − n·δ + n·ρ следует масса/такт (laws/Medium/SelfReference.lean:111) | не объявлено | laws/Medium/SelfReference.lean:111 | не объявлено |
| RE-ρ | `ρ` | починка (темп); «починка не меньше износа» ρ ≥ δ (docs/FINDING-2148.md:15; laws/Medium/RepairEconomy.lean:10) | не объявлено (явно); из massAfter следует масса/такт; «κ·ρ за такт» объявлено в прозе (laws/Medium/SelfReference.lean:111; laws/Medium/RepairEconomy.lean:12-13) | не объявлено | laws/Medium/SelfReference.lean:111 | не объявлено |
| RE-E | `E` | резерв (docs/FINDING-2148.md:14) | не объявлено (единица резерва не названа); входит в reserveRepair как E + n·income − … (laws/Medium/RepairEconomy.lean:44-45) | не объявлено | laws/Medium/RepairEconomy.lean:44-45 | не объявлено |
| RE-maint | `maint` | содержание за такт (docs/FINDING-2148.md:14; laws/Medium/RepairEconomy.lean:43) | не объявлено (базовая единица резерва не названа); «за такт» объявлено в прозе (docs/FINDING-2148.md:14) | не объявлено | laws/Medium/RepairEconomy.lean:44-45 | не объявлено |
| RE-income | `income` | доход за такт; в композиции no_repair_without_verified доход = payout оракула (docs/FINDING-2148.md:14; laws/Medium/RepairEconomy.lean:100; laws/Medium/MetabolicWorld.lean:39) | не объявлено (базовая единица не названа); «за такт» объявлено в прозе (docs/FINDING-2148.md:14) | не объявлено | laws/Medium/RepairEconomy.lean:44-45 | не объявлено |
| RE-κ | `κ` | цена починки на единицу починки (κ·ρ за такт) (docs/FINDING-2148.md:14-15; laws/Medium/RepairEconomy.lean:43) | не объявлено (явно); из reserveRepair и massAfter следует резерв/масса (laws/Medium/RepairEconomy.lean:44-45; laws/Medium/SelfReference.lean:111) | не объявлено | laws/Medium/RepairEconomy.lean:44-45 | не объявлено |
| RE-n | `n` | число тактов (laws/Medium/RepairEconomy.lean:44; laws/Medium/RepairEconomy.lean:62) | счёт тактов (тип ℕ; «за такт» в прозе записей) (laws/Medium/RepairEconomy.lean:44) | объявлено | laws/Medium/RepairEconomy.lean:44-45 | не объявлено |
| RE-payout | `payout` | проверенное извлечение: доход платит оракул, ok e — извлечение проверено (laws/Medium/MetabolicWorld.lean:39; laws/Medium/MetabolicWorld.lean:40-42) | не объявлено (p : ℝ, единица не названа) (laws/Medium/MetabolicWorld.lean:40-42) | не объявлено | laws/Medium/MetabolicWorld.lean:40-42 | не объявлено |

Точные цитаты:

- **RE-c0** роль, `laws/Medium/SelfReference.lean:110`: «/-- **Учёт материальной основы**: масса описания после `n` тактов при износе `δ` и починке `ρ`. -/»
- **RE-c0** роль, `docs/FINDING-2148.md:17`: «* масса описания: `massAfter c δ ρ n = c − n·δ + n·ρ` (`SelfReference`);»
- **RE-c0** размерность-базис, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-c0** определение, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-c0** примечание: O2
- **RE-δ** роль, `docs/FINDING-2148.md:15`: «починки, износ описания `δ`, починка `ρ`. Тогда»
- **RE-δ** роль, `laws/Medium/RepairEconomy.lean:10`: «`Q-51`/`Q-50`, смыкание. `SelfReference` доказал, что описание держится неравенством `ρ ≥ δ` (починка»
- **RE-δ** размерность-базис, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-δ** определение, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-ρ** роль, `docs/FINDING-2148.md:15`: «починки, износ описания `δ`, починка `ρ`. Тогда»
- **RE-ρ** роль, `laws/Medium/RepairEconomy.lean:10`: «`Q-51`/`Q-50`, смыкание. `SelfReference` доказал, что описание держится неравенством `ρ ≥ δ` (починка»
- **RE-ρ** размерность-базис, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-ρ** размерность-базис, `laws/Medium/RepairEconomy.lean:12-13`: «доход платит только оракул за проверенное извлечение. Здесь два учёта смыкаются: починка стоит работы (`κ·ρ` за такт), и тогда «описание живо» превращается в проверяемое условие на поток.»
- **RE-ρ** определение, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-ρ** примечание: в P2 сравнивается с LB-ρ=целость/энергия (lineage.rs:34, объявлено)
- **RE-E** роль, `docs/FINDING-2148.md:14`: «Учёт: резерв `E`, содержание `maint` за такт, доход `income` за такт, цена починки `κ` на единицу»
- **RE-E** размерность-базис, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
- **RE-E** определение, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
- **RE-E** примечание: O2
- **RE-maint** роль, `docs/FINDING-2148.md:14`: «Учёт: резерв `E`, содержание `maint` за такт, доход `income` за такт, цена починки `κ` на единицу»
- **RE-maint** роль, `laws/Medium/RepairEconomy.lean:43`: «/-- Резерв с починкой: доход за такт, содержание за такт и цена починки `κ·ρ` за такт. -/»
- **RE-maint** размерность-базис, `docs/FINDING-2148.md:14`: «Учёт: резерв `E`, содержание `maint` за такт, доход `income` за такт, цена починки `κ` на единицу»
- **RE-maint** определение, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
- **RE-income** роль, `docs/FINDING-2148.md:14`: «Учёт: резерв `E`, содержание `maint` за такт, доход `income` за такт, цена починки `κ` на единицу»
- **RE-income** роль, `laws/Medium/RepairEconomy.lean:100`: «    ¬ ∃ ρ, c₀ ≤ massAfter c₀ δ ρ s.card ∧ E ≤ reserveRepair E maint (payout s ok p) κ ρ s.card := by»
- **RE-income** роль, `laws/Medium/MetabolicWorld.lean:39`: «/-- Доход за интервал событий: платит оракул, `ok e` — извлечение проверено. -/»
- **RE-income** размерность-базис, `docs/FINDING-2148.md:14`: «Учёт: резерв `E`, содержание `maint` за такт, доход `income` за такт, цена починки `κ` на единицу»
- **RE-income** определение, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
- **RE-κ** роль, `docs/FINDING-2148.md:14-15`: «Учёт: резерв `E`, содержание `maint` за такт, доход `income` за такт, цена починки `κ` на единицу починки, износ описания `δ`, починка `ρ`. Тогда»
- **RE-κ** роль, `laws/Medium/RepairEconomy.lean:43`: «/-- Резерв с починкой: доход за такт, содержание за такт и цена починки `κ·ρ` за такт. -/»
- **RE-κ** размерность-базис, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
- **RE-κ** размерность-базис, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-κ** определение, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
- **RE-n** роль, `laws/Medium/RepairEconomy.lean:44`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=»
- **RE-n** роль, `laws/Medium/RepairEconomy.lean:62`: «theorem repair_feasible_iff (c₀ δ E maint income κ : ℝ) {n : ℕ} (hn : 0 < n) (hκ : 0 ≤ κ) :»
- **RE-n** размерность-базис, `laws/Medium/RepairEconomy.lean:44`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=»
- **RE-n** определение, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
- **RE-payout** роль, `laws/Medium/MetabolicWorld.lean:39`: «/-- Доход за интервал событий: платит оракул, `ok e` — извлечение проверено. -/»
- **RE-payout** роль, `laws/Medium/MetabolicWorld.lean:40-42`: «noncomputable def payout {ι : Type*} (s : Finset ι) (ok : ι → Prop) [DecidablePred ok]     (p : ℝ) : ℝ :=   s.sum (fun e => if ok e then p else 0)»
- **RE-payout** размерность-базис, `laws/Medium/MetabolicWorld.lean:40-42`: «noncomputable def payout {ι : Type*} (s : Finset ι) (ok : ι → Prop) [DecidablePred ok]     (p : ℝ) : ℝ :=   s.sum (fun e => if ok e then p else 0)»
- **RE-payout** определение, `laws/Medium/MetabolicWorld.lean:40-42`: «noncomputable def payout {ι : Type*} (s : Finset ι) (ok : ι → Prop) [DecidablePred ok]     (p : ℝ) : ℝ :=   s.sum (fun e => if ok e then p else 0)»
- **RE-payout** примечание: внешний вход закона; в RepairEconomy income подставляется payout s ok p

### 1.3 LineageBand (запись FINDING-2137, мир core/src/lineage.rs)

| id | символ | роль (источник) | размерность | статус | определение | runtime-имя |
|---|---|---|---|---|---|---|
| LB-w | `w` | износ целости за шаг в уравнении d' = d + w − ρ·g·I (laws/Medium/LineageBand.lean:16; core/src/lineage.rs:30; core/src/lineage.rs:133) | целость/шаг — ОБЪЯВЛЕНО в runtime (core/src/lineage.rs:30, R1 option a); d нормирована clamp(0,1) (:135), смерть при d ≥ 1 (LineageBand.lean:17) (core/src/lineage.rs:30; core/src/lineage.rs:135; laws/Medium/LineageBand.lean:17) | объявлено | laws/Medium/LineageBand.lean:49 | `wear` — core/src/lineage.rs:30-31,42,133 |
| LB-ρ | `ρ` | эффективность починки: сколько целости возвращает единица энергии, отданная в починку (core/src/lineage.rs:34; laws/Medium/LineageBand.lean:16; core/src/lineage.rs:134; docs/FINDING-2137.md:52-53) | целость/энергия — ОБЪЯВЛЕНО в runtime (core/src/lineage.rs:34, R1 option a) (core/src/lineage.rs:34) | объявлено | laws/Medium/LineageBand.lean:49 | `repair_rate` — core/src/lineage.rs:34-35,42,134 |
| LB-I | `I` | приток вещества на особь за шаг; в рост идёт доля (1 − g) (core/src/lineage.rs:28; laws/Medium/LineageBand.lean:15; core/src/lineage.rs:132) | вещество/особь/шаг — ОБЪЯВЛЕНО в runtime (core/src/lineage.rs:28, R1 option a) (core/src/lineage.rs:28) | объявлено | laws/Medium/LineageBand.lean:57 | `intake` — core/src/lineage.rs:28-29,42,132 |
| LB-m | `m` | поддержание: энергия, которую особь тратит за шаг независимо от починки (core/src/lineage.rs:32; laws/Medium/LineageBand.lean:15; core/src/lineage.rs:136) | энергия/шаг — ОБЪЯВЛЕНО в runtime (core/src/lineage.rs:32, R1 option a) (core/src/lineage.rs:32) | объявлено | laws/Medium/LineageBand.lean:57 | `maint` — core/src/lineage.rs:32-33,42,136 |
| LB-g | `g` | доля притока: (1 − g) идёт в рост, g — в починку (ρ·g·I) (laws/Medium/LineageBand.lean:15-16; core/src/lineage.rs:132) | безразмерная доля (проза: «доля») (laws/Medium/LineageBand.lean:15) | объявлено | laws/Medium/LineageBand.lean:49 | `o.g` — core/src/lineage.rs:132-134 |
| LB-e | `e` | состояние: энергия; смерть при e ≤ 0, рождение при e ≥ birth_threshold (laws/Medium/LineageBand.lean:15-18; core/src/lineage.rs:154) | не объявлено (единица состояния e явно не названа; m объявлено как энергия/шаг — lineage.rs:32, но единица запаса e не объявлена; birth_threshold=1.20 — значение, не единица) (core/src/lineage.rs:58; core/src/lineage.rs:32) | не объявлено | core/src/lineage.rs:132 | `o.e` — core/src/lineage.rs:132,136,154 |
| LB-d | `d` | состояние: повреждение; смерть при d ≥ 1 (laws/Medium/LineageBand.lean:16-17; core/src/lineage.rs:135) | нормированная доля [0,1] (clamp в runtime lineage.rs:135; порог смерти 1, LineageBand.lean:17) (core/src/lineage.rs:135; laws/Medium/LineageBand.lean:17) | объявлено | core/src/lineage.rs:133 | `o.d` — core/src/lineage.rs:133-135 |
| LB-rate | `rate` | постоянная скорость урона в испытании assay: гибель на ⌈1/rate⌉ (laws/Medium/LineageBand.lean:126-129) | не объявлено (явно); из n·rate ≥ 1 при пороге d ≥ 1 следует 1/шаг в нормированных единицах d (laws/Medium/LineageBand.lean:128-129) | не объявлено | laws/Medium/LineageBand.lean:128-129 | не объявлено |
| LB-birth_threshold | `birth_threshold` | порог рождения по энергии: рождение ⟺ e ≥ birth_threshold (laws/Medium/LineageBand.lean:18; core/src/lineage.rs:49) | не объявлено (единица порога не названа; значение по умолчанию 1.20 — lineage.rs:58, значение не единица) (core/src/lineage.rs:58) | не объявлено | core/src/lineage.rs:49 | `Rules.birth_threshold` — core/src/lineage.rs:49,58 |

Точные цитаты:

- **LB-w** роль, `laws/Medium/LineageBand.lean:16`: «    d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I»
- **LB-w** роль, `core/src/lineage.rs:30`: «    /// Износ целости за шаг (`w`).»
- **LB-w** роль, `core/src/lineage.rs:133`: «            o.d += (wear + rng.sym(wear_shock)).max(0.0);»
- **LB-w** размерность-базис, `core/src/lineage.rs:30`: «    /// Износ целости за шаг (`w`).»
- **LB-w** размерность-базис, `core/src/lineage.rs:135`: «            o.d = o.d.clamp(0.0, 1.0);»
- **LB-w** размерность-базис, `laws/Medium/LineageBand.lean:17`: «    смерть ⟺ d ≥ 1 ∨ e ≤ 0          — эндогенно, по состоянию, а не по оценке наблюдателя»
- **LB-w** определение, `laws/Medium/LineageBand.lean:49`: «theorem wear_band_lower {w rho I g : ℝ} (hrho : 0 < rho) (hI : 0 < I)»
- **LB-w** примечание: R1: переклассифицировано из «не объявлено»; измерение «+0.005 за поколение» — FINDING-2137.md:17-18
- **LB-ρ** роль, `core/src/lineage.rs:34`: «    /// Эффективность починки: сколько целости возвращает единица энергии, отданная в починку (`ρ`).»
- **LB-ρ** роль, `laws/Medium/LineageBand.lean:16`: «    d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I»
- **LB-ρ** роль, `core/src/lineage.rs:134`: «            o.d -= repair_rate * o.g * intake;»
- **LB-ρ** роль, `docs/FINDING-2137.md:52-53`: «Из `band_nonempty_iff` при `I = 0.5, m = 0.35, w = 0.10`: полоса непуста ⟺ `ρ ≥ w/(I − m) = 2/3`. То есть **порог по коэффициенту починки** `ρ_crit = 0.6667`:»
- **LB-ρ** размерность-базис, `core/src/lineage.rs:34`: «    /// Эффективность починки: сколько целости возвращает единица энергии, отданная в починку (`ρ`).»
- **LB-ρ** определение, `laws/Medium/LineageBand.lean:49`: «theorem wear_band_lower {w rho I g : ℝ} (hrho : 0 < rho) (hI : 0 < I)»
- **LB-ρ** примечание: R1: переклассифицировано из «не объявлено»; проекция на нормированную d-модель — O1
- **LB-I** роль, `core/src/lineage.rs:28`: «    /// Приток вещества на особь за шаг (`I`).»
- **LB-I** роль, `laws/Medium/LineageBand.lean:15`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m»
- **LB-I** роль, `core/src/lineage.rs:132`: «            o.e += intake * (1.0 - o.g);»
- **LB-I** размерность-базис, `core/src/lineage.rs:28`: «    /// Приток вещества на особь за шаг (`I`).»
- **LB-I** определение, `laws/Medium/LineageBand.lean:57`: «theorem energy_band_upper {I m g : ℝ} (hI : 0 < I) (hbal : m ≤ I * (1 - g)) :»
- **LB-I** примечание: R1: переклассифицировано из «не объявлено»
- **LB-m** роль, `core/src/lineage.rs:32`: «    /// Поддержание: энергия, которую особь тратит за шаг независимо от починки (`m`).»
- **LB-m** роль, `laws/Medium/LineageBand.lean:15`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m»
- **LB-m** роль, `core/src/lineage.rs:136`: «            o.e -= maint;»
- **LB-m** размерность-базис, `core/src/lineage.rs:32`: «    /// Поддержание: энергия, которую особь тратит за шаг независимо от починки (`m`).»
- **LB-m** определение, `laws/Medium/LineageBand.lean:57`: «theorem energy_band_upper {I m g : ℝ} (hI : 0 < I) (hbal : m ≤ I * (1 - g)) :»
- **LB-m** примечание: R1: переклассифицировано из «не объявлено»; runtime-имя `maint` совпадает с RE-maint — P8
- **LB-g** роль, `laws/Medium/LineageBand.lean:15-16`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m     d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I»
- **LB-g** роль, `core/src/lineage.rs:132`: «            o.e += intake * (1.0 - o.g);»
- **LB-g** размерность-базис, `laws/Medium/LineageBand.lean:15`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m»
- **LB-g** определение, `laws/Medium/LineageBand.lean:49`: «theorem wear_band_lower {w rho I g : ℝ} (hrho : 0 < rho) (hI : 0 < I)»
- **LB-e** роль, `laws/Medium/LineageBand.lean:15-18`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m     d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I     смерть ⟺ d ≥ 1 ∨ e ≤ 0          — эндогенно, по состоянию, а не по оценке наблюдателя     рождение ⟺ e ≥ birth_threshold  — по энергии; ребёнок наследует g с мутацией»
- **LB-e** роль, `core/src/lineage.rs:154`: «            while o.e >= self.rules.birth_threshold && live_n + newborns.len() < cap {»
- **LB-e** размерность-базис, `core/src/lineage.rs:58`: «        Self { birth_threshold: 1.20, birth_cost: 0.40, max_population: 400, mutation: 0.020 }»
- **LB-e** размерность-базис, `core/src/lineage.rs:32`: «    /// Поддержание: энергия, которую особь тратит за шаг независимо от починки (`m`).»
- **LB-e** определение, `core/src/lineage.rs:132`: «            o.e += intake * (1.0 - o.g);»
- **LB-d** роль, `laws/Medium/LineageBand.lean:16-17`: «    d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I     смерть ⟺ d ≥ 1 ∨ e ≤ 0          — эндогенно, по состоянию, а не по оценке наблюдателя»
- **LB-d** роль, `core/src/lineage.rs:135`: «            o.d = o.d.clamp(0.0, 1.0);»
- **LB-d** размерность-базис, `core/src/lineage.rs:135`: «            o.d = o.d.clamp(0.0, 1.0);»
- **LB-d** размерность-базис, `laws/Medium/LineageBand.lean:17`: «    смерть ⟺ d ≥ 1 ∨ e ≤ 0          — эндогенно, по состоянию, а не по оценке наблюдателя»
- **LB-d** определение, `core/src/lineage.rs:133`: «            o.d += (wear + rng.sym(wear_shock)).max(0.0);»
- **LB-d** примечание: нормированная Lean-модель; проекция runtime-единиц на неё — O1
- **LB-rate** роль, `laws/Medium/LineageBand.lean:126-129`: «/-- **Форма испытания.** Пока урон растёт с постоянной скоростью `rate > 0`, гибель по урону наступает ровно на наименьшем `n` с `n·rate ≥ 1`, то есть на `⌈1/rate⌉`. -/ theorem assay_kill_iff {rate : ℝ} (hpos : 0 < rate) (n : ℕ) :     (1 : ℝ) ≤ (n : ℝ) * rate ↔ (1 : ℝ) / rate ≤ (n : ℝ) := by»
- **LB-rate** размерность-базис, `laws/Medium/LineageBand.lean:128-129`: «theorem assay_kill_iff {rate : ℝ} (hpos : 0 < rate) (n : ℕ) :     (1 : ℝ) ≤ (n : ℝ) * rate ↔ (1 : ℝ) / rate ≤ (n : ℝ) := by»
- **LB-rate** определение, `laws/Medium/LineageBand.lean:128-129`: «theorem assay_kill_iff {rate : ℝ} (hpos : 0 < rate) (n : ℕ) :     (1 : ℝ) ≤ (n : ℝ) * rate ↔ (1 : ℝ) / rate ≤ (n : ℝ) := by»
- **LB-birth_threshold** роль, `laws/Medium/LineageBand.lean:18`: «    рождение ⟺ e ≥ birth_threshold  — по энергии; ребёнок наследует g с мутацией»
- **LB-birth_threshold** роль, `core/src/lineage.rs:49`: «    pub birth_threshold: f64,»
- **LB-birth_threshold** размерность-базис, `core/src/lineage.rs:58`: «        Self { birth_threshold: 1.20, birth_cost: 0.40, max_population: 400, mutation: 0.020 }»
- **LB-birth_threshold** определение, `core/src/lineage.rs:49`: «    pub birth_threshold: f64,»
- **LB-birth_threshold** примечание: R5: добавлена строка — runtime-поле, цитируемое LineageBand.lean:18

### 1.4 PriceIdentity (F-012)

| id | символ | роль (источник) | размерность | статус | определение | runtime-имя |
|---|---|---|---|---|---|---|
| PI-N | `N` | число родителей (docs/FORMULA-ROUND2-F-012.md:19-21; laws/Medium/PriceIdentity.lean:11-12) | счёт (тип Nat) (laws/Medium/PriceIdentity.lean:40) | объявлено | laws/Medium/PriceIdentity.lean:40 | не объявлено |
| PI-w_i | `w_i` | абсолютная приспособленность родителя (число потомков) (docs/FORMULA-ROUND2-F-012.md:19-20; docs/FORMULA-ROUND2-F-012.md:47; laws/Medium/PriceIdentity.lean:27-28) | 1 (число потомков; таблица единиц записи и комментарий .lean) (docs/FORMULA-ROUND2-F-012.md:47; laws/Medium/PriceIdentity.lean:27-28) | объявлено | laws/Medium/PriceIdentity.lean:40 | не объявлено |
| PI-z_i | `z_i` | признак родителя i (docs/FORMULA-ROUND2-F-012.md:19-20; docs/FORMULA-ROUND2-F-012.md:45) | U_z (единицы признака; таблица единиц записи) (docs/FORMULA-ROUND2-F-012.md:45; laws/Medium/PriceIdentity.lean:27) | объявлено | laws/Medium/PriceIdentity.lean:43 | не объявлено |
| PI-Δz_i | `Δz_i` | изменение признака: средний признак потомков z_i + Δz_i (docs/FORMULA-ROUND2-F-012.md:20-21; docs/FORMULA-ROUND2-F-012.md:46) | U_z (таблица единиц записи) (docs/FORMULA-ROUND2-F-012.md:46; laws/Medium/PriceIdentity.lean:27) | объявлено | laws/Medium/PriceIdentity.lean:56 | не объявлено |

Точные цитаты:

- **PI-N** роль, `docs/FORMULA-ROUND2-F-012.md:19-21`: «Пусть родителей `N`, признак родителя `i` равен `z_i`, его абсолютная приспособленность — `w_i ≥ 0`, а средний признак его потомков — `z_i + Δz_i`. Все средние ниже берутся по родителям с одним и тем же нормировочным множителем `1/N`:»
- **PI-N** роль, `laws/Medium/PriceIdentity.lean:11-12`: «  with N parents, parent trait z_i, absolute fitness w_i, and mean offspring   trait z_i + Delta z_i.  All averages use the same 1/N factor.»
- **PI-N** размерность-базис, `laws/Medium/PriceIdentity.lean:40`: «noncomputable def wSum (N : Nat) (w : Fin N -> Real) : Real := Finset.univ.sum fun i => w i»
- **PI-N** определение, `laws/Medium/PriceIdentity.lean:40`: «noncomputable def wSum (N : Nat) (w : Fin N -> Real) : Real := Finset.univ.sum fun i => w i»
- **PI-w_i** роль, `docs/FORMULA-ROUND2-F-012.md:19-20`: «Пусть родителей `N`, признак родителя `i` равен `z_i`, его абсолютная приспособленность — `w_i ≥ 0`, а средний признак его потомков — `z_i + Δz_i`. Все средние ниже берутся»
- **PI-w_i** роль, `docs/FORMULA-ROUND2-F-012.md:47`: «\| `w`, `w_i`, `w̄` \| число потомков / относительная приспособленность \| `1` \|»
- **PI-w_i** роль, `laws/Medium/PriceIdentity.lean:27-28`: «  Model and units.  z and Delta z carry U_z, w is a number of offspring   (unit 1), Cov carries U_z.  Total fitness must be positive; at zero neither»
- **PI-w_i** размерность-базис, `docs/FORMULA-ROUND2-F-012.md:47`: «\| `w`, `w_i`, `w̄` \| число потомков / относительная приспособленность \| `1` \|»
- **PI-w_i** размерность-базис, `laws/Medium/PriceIdentity.lean:27-28`: «  Model and units.  z and Delta z carry U_z, w is a number of offspring   (unit 1), Cov carries U_z.  Total fitness must be positive; at zero neither»
- **PI-w_i** определение, `laws/Medium/PriceIdentity.lean:40`: «noncomputable def wSum (N : Nat) (w : Fin N -> Real) : Real := Finset.univ.sum fun i => w i»
- **PI-z_i** роль, `docs/FORMULA-ROUND2-F-012.md:19-20`: «Пусть родителей `N`, признак родителя `i` равен `z_i`, его абсолютная приспособленность — `w_i ≥ 0`, а средний признак его потомков — `z_i + Δz_i`. Все средние ниже берутся»
- **PI-z_i** роль, `docs/FORMULA-ROUND2-F-012.md:45`: «\| `z`, `z_i`, `z̄`, `z̄'` \| признак и его средние \| `U_z` (единицы признака) \|»
- **PI-z_i** размерность-базис, `docs/FORMULA-ROUND2-F-012.md:45`: «\| `z`, `z_i`, `z̄`, `z̄'` \| признак и его средние \| `U_z` (единицы признака) \|»
- **PI-z_i** размерность-базис, `laws/Medium/PriceIdentity.lean:27`: «  Model and units.  z and Delta z carry U_z, w is a number of offspring»
- **PI-z_i** определение, `laws/Medium/PriceIdentity.lean:43`: «noncomputable def zSum (N : Nat) (z : Fin N -> Real) : Real := Finset.univ.sum fun i => z i»
- **PI-Δz_i** роль, `docs/FORMULA-ROUND2-F-012.md:20-21`: «`w_i ≥ 0`, а средний признак его потомков — `z_i + Δz_i`. Все средние ниже берутся по родителям с одним и тем же нормировочным множителем `1/N`:»
- **PI-Δz_i** роль, `docs/FORMULA-ROUND2-F-012.md:46`: «\| `Δz`, `Δz_i`, `Δz̄` \| изменение признака \| `U_z` \|»
- **PI-Δz_i** размерность-базис, `docs/FORMULA-ROUND2-F-012.md:46`: «\| `Δz`, `Δz_i`, `Δz̄` \| изменение признака \| `U_z` \|»
- **PI-Δz_i** размерность-базис, `laws/Medium/PriceIdentity.lean:27`: «  Model and units.  z and Delta z carry U_z, w is a number of offspring»
- **PI-Δz_i** определение, `laws/Medium/PriceIdentity.lean:56`: «noncomputable def eSum (N : Nat) (w dz : Fin N -> Real) : Real :=»

## 2. Вердикты: определения и таксономия (R4)

- **«не отождествимо»** = источники дают несовместимые роли/размерности; отождествление противоречило бы источникам.
- **«требуется решение»** = источники молчат об общей единице/проекции; отождествление возможно, но требует явного решения владельца/исполнителя (в C1 не принимается).
- Kind-таксономия (двухклассовая): `same-name` = один базовый символ (с учётом регистра/индекса) в разных законах; `semantic` = разные символы, семантически пересекающаяся роль.
- P2 и P5 держатся на ролевом аргументе (у P2 после R1 дополнительно доступен размерностный: LB-ρ объявлена lineage.rs:34); P1, P3 — ролевой + размерностный; P10 — ролевой (категориально разные виды величин).

### 2.1 Пары same-name (5)

| id | символы | законы | verdict | basis | аргумент | evidence (локаторы) |
|---|---|---|---|---|---|---|
| P1 | κ = κ | HeredityCeiling × RepairEconomy | **не отождествимо** | role + dimension (обе размерности выведены из формул источников) | Роли в источниках различны: HC-κ — «цена содержания починки на символ» (самоописание), RE-κ — «цена починки на единицу починки». Размерности, форсированные формулами самих источников, различны: HC-κ входит в (μ+κ)·L → размерность μ («доля ошибочных символов на поколение»); RE-κ входит в κ·ρ «за такт» и в maint + κ·δ ≤ income → резерв/масса. Обе размерности выведены из формул, явно не объявлены (O2/O3). | `docs/FORMULA-HEREDITY-CEILING.md:36-37`; `laws/Medium/HeredityCeiling.lean:64`; `docs/FORMULA-HEREDITY-CEILING.md:20`; `docs/FINDING-2148.md:14-15`; `laws/Medium/RepairEconomy.lean:43`; `laws/Medium/RepairEconomy.lean:44-45`; `laws/Medium/RepairEconomy.lean:62-64` |
| P2 | ρ = ρ | RepairEconomy × LineageBand | **не отождествимо** | role (primary); после R1 дополнительно dimension (LB-ρ объявлена) | RE-ρ — темп починки массы описания: роль «починка не меньше износа» ρ ≥ δ (RepairEconomy.lean:10), размерность масса/такт выведена из massAfter (SelfReference.lean:111), явно не объявлена. LB-ρ — «эффективность починки: сколько целости возвращает единица энергии, отданная в починку» (core/src/lineage.rs:34) — размерность целость/энергия ОБЪЯВЛЕНА в runtime (R1, option a). Роли различны; размерности различны (масса/такт vs целость/энергия) — после R1 различие усиливается. Вердикт держится на ролевом аргументе; размерностный аргумент теперь также доступен. | `laws/Medium/RepairEconomy.lean:10`; `laws/Medium/SelfReference.lean:111`; `core/src/lineage.rs:34`; `laws/Medium/LineageBand.lean:16`; `core/src/lineage.rs:134`; `docs/FINDING-2137.md:52-53` |
| P3 | w vs w_i | LineageBand × PriceIdentity | **не отождествимо** | role + dimension (обе объявлены) | LB-w — «износ целости за шаг» (core/src/lineage.rs:30, объявлено; уравнение d' = d + w − ρ·g·I, LineageBand.lean:16; runtime wear :133), PI-w_i — абсолютная приспособленность с объявленной единицей 1 «число потомков» (FORMULA-ROUND2-F-012.md:47; PriceIdentity.lean:27-28). Один базовый символ w, несовместимые роли и размерности. | `core/src/lineage.rs:30`; `laws/Medium/LineageBand.lean:16`; `laws/Medium/LineageBand.lean:17`; `core/src/lineage.rs:133`; `docs/FORMULA-ROUND2-F-012.md:47`; `laws/Medium/PriceIdentity.lean:27-28` |
| P4 | E vs e | RepairEconomy × LineageBand | **требуется решение** | sources silent on common unit | RE-E — «резерв» (FINDING-2148.md:14), единица не объявлена; входит в reserveRepair (RepairEconomy.lean:44-45). LB-e — энергия состояния (e' = e + I·(1−g) − m, LineageBand.lean:15; смерть при e ≤ 0 :17; runtime o.e :132,136), единица состояния явно не объявлена (m объявлено как энергия/шаг — lineage.rs:32, но единица запаса e не названа). Источники молчат об общей единице; роли семантически близки («запас»). | `docs/FINDING-2148.md:14`; `laws/Medium/RepairEconomy.lean:44-45`; `laws/Medium/LineageBand.lean:15`; `laws/Medium/LineageBand.lean:17`; `core/src/lineage.rs:136`; `core/src/lineage.rs:32` |
| P5 | n vs N | RepairEconomy × PriceIdentity | **не отождествимо** | role (R4: названо явно) | Оба счётные (ℕ / Nat), роли явно различны в источниках: RE-n — число тактов в massAfter/reserveRepair (RepairEconomy.lean:44; SelfReference.lean:111), PI-N — число родителей в Price-identity (PriceIdentity.lean:40; FORMULA-ROUND2-F-012.md:19-21). Вердикт держится на ролевом аргументе, не на размерностном (R4). | `laws/Medium/RepairEconomy.lean:44`; `laws/Medium/SelfReference.lean:111`; `laws/Medium/PriceIdentity.lean:40`; `docs/FORMULA-ROUND2-F-012.md:19-21` |

### 2.2 Пары semantic (5)

| id | символы | законы | verdict | basis | аргумент | evidence (локаторы) |
|---|---|---|---|---|---|---|
| P6 | r ↔ ρ | HeredityCeiling × RepairEconomy × LineageBand | **требуется решение** | sources silent on cross-law unification; dimensions recorded | Разные символы; источники не связывают r и ρ. Размерности зафиксированы: HC-r — «мощность починки (сколько ошибок за поколение снимает)» (FORMULA-HEREDITY-CEILING.md:20-21, объявлено в прозе); RE-ρ — масса/такт (выведена из massAfter, SelfReference.lean:111); LB-ρ — целость/энергия (core/src/lineage.rs:34, объявлено). Унификация семейства «починка» в составной предел источниками не установлена и требует явного решения; в C1 решение не принимается. | `docs/FORMULA-HEREDITY-CEILING.md:20-21`; `laws/Medium/SelfReference.lean:111`; `core/src/lineage.rs:34`; `laws/Medium/LineageBand.lean:16` |
| P7 | I ↔ income | LineageBand × RepairEconomy | **требуется решение** | sources silent on common unit/projection | LB-I — «приток вещества на особь за шаг» (core/src/lineage.rs:28, объявлено; уравнение e', LineageBand.lean:15; runtime intake :132). RE-income — «доход за такт» (FINDING-2148.md:14), единица не объявлена; в композиции no_repair_without_verified доход = payout оракула (RepairEconomy.lean:100; MetabolicWorld.lean:39-42). Источники молчат об общей единице/проекции «приток = доход». | `core/src/lineage.rs:28`; `laws/Medium/LineageBand.lean:15`; `core/src/lineage.rs:132`; `docs/FINDING-2148.md:14`; `laws/Medium/RepairEconomy.lean:100`; `laws/Medium/MetabolicWorld.lean:39` |
| P8 | m ↔ maint | LineageBand × RepairEconomy | **требуется решение** | sources silent; runtime name coincidence — rule MATH-CONTOUR:19 | LB-m — «поддержание: энергия, которую особь тратит за шаг» (core/src/lineage.rs:32, объявлено; LineageBand.lean:15). RE-maint — «содержание за такт» (FINDING-2148.md:14), единица не объявлена. Runtime-имя совпадает (`maint`, lineage.rs:33,42,136) — но совпадение имён само по себе связью не считается (MATH-CONTOUR-001.md:19); единицы не сведены. | `core/src/lineage.rs:32`; `laws/Medium/LineageBand.lean:15`; `core/src/lineage.rs:136`; `core/src/lineage.rs:42`; `docs/FINDING-2148.md:14`; `docs/MATH-CONTOUR-001.md:19` |
| P9 | δ ↔ w | RepairEconomy × LineageBand | **требуется решение** | sources silent on projection between carriers | Обе роли — «износ», но носители в источниках различны: RE-δ — «износ описания» (FINDING-2148.md:15), размерность масса/такт выведена из massAfter (SelfReference.lean:111), явно не объявлена; LB-w — «износ целости за шаг» (core/src/lineage.rs:30, объявлено; runtime wear :133; d нормирована [0,1], :135). Источники молчат о проекции между носителями; решение требуется. | `docs/FINDING-2148.md:15`; `laws/Medium/SelfReference.lean:111`; `core/src/lineage.rs:30`; `laws/Medium/LineageBand.lean:16`; `core/src/lineage.rs:133`; `core/src/lineage.rs:135` |
| P10 | L ↔ I | HeredityCeiling × LineageBand | **не отождествимо** | role (категориально разные виды величин: длина vs поток) | Разные символы и категориально разные виды величин: HC-L — длина описания в символах (FORMULA-HEREDITY-CEILING.md:20; HeredityCeiling.lean:15-16), LB-I — приток вещества на особь за шаг (core/src/lineage.rs:28, объявлено; LineageBand.lean:15). Отождествление длины и потока противоречило бы ролям источников. | `docs/FORMULA-HEREDITY-CEILING.md:20`; `laws/Medium/HeredityCeiling.lean:15-16`; `core/src/lineage.rs:28`; `laws/Medium/LineageBand.lean:15`; `core/src/lineage.rs:132` |

Точные цитаты пар — в `q193-parameter-map-evidence-v2.json` (поле `pairs[].evidence`).

## 3. n47 — только сохранённые агрегаты FINDING-2222

- Дизайн прогона, `docs/FINDING-2222.md:9`: «## Результаты (confirmatory: 5 плеч × 5 свежих seed’ов SEED+7000+k × 12000 шагов, режим maint_setup/run_grow)»
- Prereg заморожен до прогона, `docs/FINDING-2222.md:3`: «**Дата:** 2026-12-20. Цикл: `1412`. Prereg: `docs/prereg/PREREG-ENDOGROWTH-001-rev2.md` (заморожен ДО прогона; exploratory n46 — FINDING-2221, seed’ы SEED+6000+k НЕ переиспользованы).»

| агрегат | локатор | цитата |
|---|---|---|
| M2 первичный (max alpha плеча B) | `docs/FINDING-2222.md:19` | «- **M2 (первичный): ПРОЙДЕН** — 5/5 seed’ов с max alpha ≥ 12 при замороженном пороге ≥ 4/5 (все пять = 13, потолок алфавита).» |
| M6 цена (births-ratio B/D) | `docs/FINDING-2222.md:21` | «- **M6 (честная цена): births-ratio B/D по парам seed’ов = [0.088, 0.055, 0.687, 0.130, 0.075], медиана ≈ 0.088.**» |
| контроль D чист | `docs/FINDING-2222.md:20` | «- **M1/M5 (прибор): пройдены** — D чист (0 событий, alpha ≤ 11), книги defect = 0 во всех плечах, изоляция A (ENDO = 0).» |
| строка плеча B (таблица) | `docs/FINDING-2222.md:14` | «\| B (эндогенный, mu_grow=0) \| **13, 13, 13, 13, 13** \| 13, 13, 13, 13, 13 \| 54 (54) \| 89, 76, 825, 160, 88 \| 0 \|» |
| строка плеча D (таблица) | `docs/FINDING-2222.md:16` | «\| D (негативный контроль) \| 11, 11, 11, 11, 11 \| 11×5 \| **0 (0)** \| 1009, 1379, 1201, 1231, 1167 \| 0 \|» |
| сводка (alpha=13 5/5, mu_grow=0, медиана 0.088, диапазон 0.055–0.687) | `docs/FINDING-2222.md:5` | «**Слону:** механическая гипотеза S2 подтверждена на confirmatory-уровне: линия, несущая наследуемый growth disposition, порождает новизну БЕЗ внешней «терапии» — плечо B достигло потолка алфавита (alpha = 13) в 5/5 свежих seed’ов при mu_grow = 0 (54 события «рост: ENDO»), при чистом контроле D (alpha = 11, 0 ростов) и целых книгах. Но подтверждена И цена: births в B падают до ~0.09× контроля (медиана ratios 0.088; диапазон 0.055–0.687) — новизна НЕ самоокупается (механизм C-140/C-141). Для слона: «свобода без оплаты — bondage» подтвердилась количественно; гейт L4 (самоокупающийся каскад) остаётся не достигнутым, следующий шаг — N2/Q-133 (PREREG-SELFPAY-001).» |
| предикат прогона | `docs/FINDING-2222.md:7` | «**Предикат:** `cd core && cargo test --release --test shared_lineage n47 -- --nocapture` → `N47 M2: плечо B max_alpha >= 12 в 5/5 seed’ов (замороженный порог rev2: >= 4/5)`; плечо D: `max_alpha [11, 11, 11, 11, 11]`, `growth_total 0`; `defect_max 0.00e0` во всех плечах; `test n47_endogrowth_confirmatory ... ok`. Прогон выполнен в цикле 1412; rev2 заморожен коммитом 6a8440db ДО прогона.» |

- **per-event: не сохранено** — `docs/MATH-GRAPH-SUPPLEMENT-2026-12-21.md:46`: «- Сырые per-event логи n47–n75 не персистированы → ребро «демография → null f/7» пока не заполняется данными (E0.1b fail-closed до решения).»
- **Discovery-оговорка.** n47 был confirmatory для чужого prereg (PREREG-ENDOGROWTH-001-rev2, M2/M6 заморожены до прогона). Для Q-193 C1 это исторические данные: драфт не подгоняет под них никакую формулу, поэтому использует их только как качественный контекст; любое количественное использование требует явно названной held-out группы (validation), иначе — discovery.
  - Правило контура, `docs/MATH-CONTOUR-001.md:86`: «Для старых серий явно разделяются **discovery** и **validation**. Результат, использованный для подбора формулы, не выдаётся за её независимое подтверждение. Если данных недостаточно, остаётся интервал или «неизвестно», а не псевдоточная реконструкция.»
  - Запрет реконструкции, `docs/MATH-CONTOUR-001.md:68`: «Отсутствующие per-event данные пишутся как «не сохранено». Реконструкция из агрегатов и догадки запрещены.»
- **Проекции на параметры не объявлены.** Ни один параметр четырёх законов не имеет объявленной проекции на агрегаты n47. Кандидаты проекций (alpha↔L, births↔w_i, mu_grow↔μ) источниками НЕ объявлены и в драфте не утверждаются; mu_grow — параметр прогона n47 (FINDING-2222.md:5,14), а μ — доля ошибочных символов на поколение (FORMULA-HEREDITY-CEILING.md:20): разные роли.

## 4. Фальсификаторы (самые дешёвые)

1. **F1 — полнота/точность карты.** Независимый reviewer находит в одном из четырёх .lean-файлов параметр, отсутствующий в §1 (с учётом правила включения §0.1), либо локатор `file:line`, чья строка не совпадает с `quote` в evidence JSON. Минимальный контрпример — любая такая пара (локатор, строка). Механически исполняется verifier'ом `q193_verify_v2.py` сверкой `q193-parameter-map-evidence-v2.json` с файлами на HEAD `ca54af21a67df265666b7246b1fe279ad4feda7c` через `git show` (лог: `q193_verify_v2.log`).
2. **F2 — вердикт «не отождествимо» для κ (P1).** Фальсификатор: найти в источниках явное объявление общей единицы для HC-κ и RE-κ либо формулу, связывающую их. Пока такого объявления нет, вердикт стоит на различии ролей (FORMULA-HEREDITY-CEILING.md:36-37 vs FINDING-2148.md:14-15) и форсированных формулами размерностях (HeredityCeiling.lean:64 vs RepairEconomy.lean:43-45,62-64).
3. **F3 — будущий составной предел (вне C1).** Конечный контрпример в совместимой допустимой области; строится только после принятия карты и решений O1–O6. В C1 не строится — ограничение QUEUE.md:291 «до композиции».

## 5. Чего этот драфт не доказывает

- Не доказывает ни одного составного неравенства и не отождествляет ни одну пару параметров: вердикты «требуется решение» (P4, P6–P9) остаются открытыми; O1–O6 — решения владельца/исполнителя, драфт их не принимает.
- Не подтверждает эмпирически ни один закон: агрегаты n47 не валидируют параметры четырёх законов (проекции не объявлены, §3).
- Не присваивает новых статусов доказательности: статусы законов цитируются из источников (§0); сама карта — **Candidate** (MATH-CONTOUR-001.md:44). Присвоение статусов по шкале §4 делает independent reviewer.
- Не восполняет размерности со статусом «не объявлено» (§1): они остаются открытыми items (O2–O4).
- Не решает проекцию runtime-единиц на нормированную Lean-модель LineageBand (O1, посылка после R1 исправлена).
- Ничего не утверждает о соответствии ℝ-арифметики Rust f64 (PriceIdentity.lean:34: «No theorem here equates real arithmetic with Rust f64 arithmetic»).
- Не закрывает пробел покрытия registry/FORMULA-доков (O5, включая SelfReference/MetabolicWorld по R5) и не импортирует единицы FORMULA-REPAIR-CAPACITY.md в RepairEconomy (R2).

## 6. Открытые items для владельца/исполнителя (O1–O6; ревью их не решает)

- **O1.** Открыта ПРОЕКЦИЯ системы единиц runtime на нормированную Lean-модель LineageBand (после R1 посылка исправлена: размерности runtime ОБЪЯВЛЕНЫ). Runtime объявляет: I = вещество/особь/шаг (lineage.rs:28), w = целость/шаг (:30), m = энергия/шаг (:32), ρ = целость/энергия (:34). Lean-модель нормирует повреждение d ∈ [0,1] (clamp lineage.rs:135; порог смерти d ≥ 1, LineageBand.lean:17). Не сведено, какую единицу несёт g·I в d' = d + w − ρ·g·I (LineageBand.lean:16) при переходе runtime → нормированная модель. Решение владельца; в C1 не решается. _(evidence: `core/src/lineage.rs:28`; `core/src/lineage.rs:30`; `core/src/lineage.rs:32`; `core/src/lineage.rs:34`; `core/src/lineage.rs:135`; `laws/Medium/LineageBand.lean:16`; `laws/Medium/LineageBand.lean:17`)_
- **O2.** Явные единицы RepairEconomy (резерв E, масса описания c₀) не названы ни в RepairEconomy.lean, ни в FINDING-2148. Нужны явные единицы. Решение владельца/исполнителя. _(evidence: `docs/FINDING-2148.md:14`; `laws/Medium/RepairEconomy.lean:44-45`; `laws/Medium/SelfReference.lean:111`)_
- **O3.** Подтверждение выведенных размерностей HC-κ (размерность μ) и HC-σ (безразмерна) — reviewer подтверждает или объявляет явно. Ревью §2 подтвердило вывод по первоисточникам; формальное объявление остаётся за reviewer. _(evidence: `laws/Medium/HeredityCeiling.lean:64`; `laws/Medium/HeredityCeiling.lean:140-141`)_
- **O4.** Runtime-проекции для HeredityCeiling, RepairEconomy, PriceIdentity — объявить или маркировать «не объявлено». Для LineageBand проекции объявлены (lineage.rs:28-37,132-136); для остальных трёх законов в прочитанных источниках runtime-соответствие не объявлено. _(evidence: `core/src/lineage.rs:42`; `core/src/lineage.rs:132-136`; `laws/Medium/PriceIdentity.lean:34`)_
- **O5.** Пробел registry/FORMULA-покрытия (R5: расширен): 0 записей в lab/lean-formula-links.json у RepairEconomy.lean, LineageBand.lean, SelfReference.lean, MetabolicWorld.lean (вычислено по полю file); FORMULA-доки есть только у HeredityCeiling (F-036) и PriceIdentity (F-012); записи RepairEconomy/LineageBand — FINDING-2148/FINDING-2137. Решение владельца, вне C1. _(evidence: `docs/FINDING-2148.md:4`; `docs/FINDING-2137.md:13`)_
- **O6.** Гипотезы проекций агрегатов n47 на параметры (alpha↔L, births↔w_i, mu_grow↔μ) источниками не объявлены; любая такая проекция — гипотеза, требующая явного решения владельца. В драфте не утверждается. _(evidence: `docs/FINDING-2222.md:5`; `docs/FORMULA-HEREDITY-CEILING.md:20`; `docs/FORMULA-ROUND2-F-012.md:47`)_

## 7. Статусы по MATH-CONTOUR-001 §4 (цитаты шкалы)

- `docs/MATH-CONTOUR-001.md:44`: «\| **Candidate** \| Найдена потенциальная закономерность; предпосылки и проверка ещё не замкнуты \|»
- `docs/MATH-CONTOUR-001.md:45`: «\| **Derived** \| Получен вывод из явно объявленных предпосылок \|»
- `docs/MATH-CONTOUR-001.md:46`: «\| **Formally verified** \| Вывод проверен Lean в тех же предпосылках \|»
- `docs/MATH-CONTOUR-001.md:47`: «\| **Computationally verified** \| Проверены точные конечные случаи или независимо проверенный численный сертификат \|»
- `docs/MATH-CONTOUR-001.md:48`: «\| **Empirically supported** \| Есть независимые экспериментальные данные, не использованные для подгонки \|»
- `docs/MATH-CONTOUR-001.md:49`: «\| **Cross-domain supported** \| Есть воспроизведение на независимых классах систем с явным projection-планом \|»

---
Счётчики v2 (пересчитаны после R1/R5): параметров — 27 (по законам: HeredityCeiling 5, LineageBand 9, PriceIdentity 4, RepairEconomy 9); размерности объявлено — 14, не объявлено — 13; пар — 10 (same-name — 5, semantic — 5); вердиктов «не отождествимо» — 5, «требуется решение» — 5; открытых items — 6.

Verdict split пересчитан после R1 (не унаследован автоматически): см. q193-revision-log.md, таблица пере-вывода P1–P10.

Драфт v2 подготовлен read-only; репозиторий не изменялся; исходники v1 (`q193-parameter-map-draft.md`, `q193-parameter-map-evidence.json`) сохранены неизменными для аудита. Требуется focused independent re-review именно v2 (draft-v2 + evidence-v2 + verifier-лог); Q-193 C1 этим драфтом НЕ закрывается.
