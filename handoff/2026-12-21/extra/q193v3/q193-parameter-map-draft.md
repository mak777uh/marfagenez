# Q-193 C1 — карта параметров четырёх законов (scratch-драфт)

- Repo: `/root/marfagenez` (WSL), HEAD `53a7f78bd5d0cf72f66eec0bf760e4217af76921` (проверен генератором в рантайме).
- Сгенерировано: 2026-12-21T15:08:23Z UTC. Read-only: репозиторий только читался; запись — только в этот scratch-каталог.
- Машиночитаемые evidence с точными цитатами каждой строки: `q193-parameter-map-evidence.json` (тот же каталог).
- Статус драфта по MATH-CONTOUR-001 §4: **Candidate** (docs/MATH-CONTOUR-001.md:44) — сводка источников, не вывод.
- Ограничение среза (docs/QUEUE.md, Q-193): семантическая сверка **до** любых объединённых неравенств; объединённых неравенств в этом драфте нет.
- Правило контура: совпадение имён символов само по себе связью не считается (docs/MATH-CONTOUR-001.md:19).
- Новых теорем и эмпирических результатов драфт не заявляет; все цитаты — дословные строки источников на HEAD.

## 0. Источники и их статусы (цитаты)

| закон | .lean | запись (record) | FORMULA doc / registry | статус источника |
|---|---|---|---|---|
| HeredityCeiling | `laws/Medium/HeredityCeiling.lean` | `docs/FORMULA-HEREDITY-CEILING.md` (F-036) | registry-связь F-036 (`proves_under_assumptions`, `main_accepted`) | «derived in core Lean» — FORMULA-HEREDITY-CEILING.md:4 |
| RepairEconomy | `laws/Medium/RepairEconomy.lean` | `docs/FINDING-2148.md` | FORMULA doc **не найден**; registry: 0 вхождений (вычислено) | FINDING-2148.md:4-5: «6 теорем, `sorry` нет, `lake build Medium` зелёный» |
| LineageBand | `laws/Medium/LineageBand.lean` | `docs/FINDING-2137.md` (+ замеры FINDING-2136) | FORMULA doc **не найден**; registry: 0 вхождений (вычислено) | FINDING-2137.md:66: «Build completed successfully (18217 jobs), без `sorry`» |
| PriceIdentity | `laws/Medium/PriceIdentity.lean` | `docs/FORMULA-ROUND2-F-012.md` (F-012) | registry-связи F-012 ×3 (`formalizes` + 2× `proves_under_assumptions`, все `main_accepted`) | FORMULA-ROUND2-F-012.md:5: «`derived` … применение к marfagenez пока `postulated`» |
| мир LineageBand | `core/src/lineage.rs` | уравнения шага (цитируются в LineageBand.lean:13-18) | — | FINDING-2137.md:13 |
| вход RepairEconomy | `laws/Medium/MetabolicWorld.lean` (payout), `laws/Medium/SelfReference.lean` (massAfter) | — | — | MetabolicWorld.lean:39; SelfReference.lean:110 |

Вычисленное покрытие registry (`lab/lean-formula-links.json`, подстрока имени .lean-файла): HeredityCeiling → F-036/proves_under_assumptions/main_accepted; RepairEconomy → 0 записей; LineageBand → 0 записей; PriceIdentity → F-012/formalizes/main_accepted, F-012/proves_under_assumptions/main_accepted, F-012/proves_under_assumptions/main_accepted.

## 1. Карта параметров

Статус размерности: **объявлено** — единица/размерность явно задокументирована в источнике; **не объявлено** — явно не задокументирована (драфт её не выдумывает; если размерность следует из формулы источника, указан локатор-базис).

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
- **HC-κ** примечание: размерностный вывод из формулы источника, не явное объявление
- **HC-σ** роль, `laws/Medium/HeredityCeiling.lean:139`: «/-- Quasispecies-якорь: верная копия держится выше `σ⁻¹` ровно тогда, когда `μ·L < ln σ`. -/»
- **HC-σ** роль, `docs/FORMULA-HEREDITY-CEILING.md:51`: «Доля верных копий `faithful μ L = exp(−μ·L)` держится выше `σ⁻¹` ровно тогда, когда `μ·L < ln σ`»
- **HC-σ** размерность-базис, `laws/Medium/HeredityCeiling.lean:140-141`: «theorem faithful_gt_inv_iff {σ μ L : ℝ} (hσ : 0 < σ) :     σ⁻¹ < faithful μ L ↔ μ * L < Real.log σ := by»
- **HC-σ** определение, `laws/Medium/HeredityCeiling.lean:73`: «def faithful (μ L : ℝ) : ℝ := Real.exp (-(μ * L))»

### 1.2 RepairEconomy (запись FINDING-2148)

| id | символ | роль (источник) | размерность | статус | определение | runtime-имя |
|---|---|---|---|---|---|---|
| RE-c0 | `c₀` | начальная масса описания (laws/Medium/SelfReference.lean:110; docs/FINDING-2148.md:17) | не объявлено (единица массы не названа); из massAfter следует «масса» (laws/Medium/SelfReference.lean:111) | не объявлено | laws/Medium/SelfReference.lean:111 | не объявлено |
| RE-δ | `δ` | износ описания (масса за такт) (docs/FINDING-2148.md:15; laws/Medium/RepairEconomy.lean:10) | не объявлено (явно); из massAfter c₀ − n·δ + n·ρ следует масса/такт (laws/Medium/SelfReference.lean:111) | не объявлено | laws/Medium/SelfReference.lean:111 | не объявлено |
| RE-ρ | `ρ` | починка (темп, масса за такт); «починка не меньше износа» ρ ≥ δ (docs/FINDING-2148.md:15; laws/Medium/RepairEconomy.lean:10) | не объявлено (явно); из massAfter следует масса/такт; «κ·ρ за такт» объявлено в прозе (laws/Medium/SelfReference.lean:111; laws/Medium/RepairEconomy.lean:12-13) | не объявлено | laws/Medium/SelfReference.lean:111 | не объявлено |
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
- **RE-δ** роль, `docs/FINDING-2148.md:15`: «починки, износ описания `δ`, починка `ρ`. Тогда»
- **RE-δ** роль, `laws/Medium/RepairEconomy.lean:10`: «`Q-51`/`Q-50`, смыкание. `SelfReference` доказал, что описание держится неравенством `ρ ≥ δ` (починка»
- **RE-δ** размерность-базис, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-δ** определение, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-ρ** роль, `docs/FINDING-2148.md:15`: «починки, износ описания `δ`, починка `ρ`. Тогда»
- **RE-ρ** роль, `laws/Medium/RepairEconomy.lean:10`: «`Q-51`/`Q-50`, смыкание. `SelfReference` доказал, что описание держится неравенством `ρ ≥ δ` (починка»
- **RE-ρ** размерность-базис, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-ρ** размерность-базис, `laws/Medium/RepairEconomy.lean:12-13`: «доход платит только оракул за проверенное извлечение. Здесь два учёта смыкаются: починка стоит работы (`κ·ρ` за такт), и тогда «описание живо» превращается в проверяемое условие на поток.»
- **RE-ρ** определение, `laws/Medium/SelfReference.lean:111`: «noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ»
- **RE-E** роль, `docs/FINDING-2148.md:14`: «Учёт: резерв `E`, содержание `maint` за такт, доход `income` за такт, цена починки `κ` на единицу»
- **RE-E** размерность-базис, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
- **RE-E** определение, `laws/Medium/RepairEconomy.lean:44-45`: «noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=   E + n * income - n * maint - n * κ * ρ»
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
| LB-w | `w` | износ (урон за шаг) в уравнении d' = d + w − ρ·g·I (laws/Medium/LineageBand.lean:16; core/src/lineage.rs:133) | не объявлено (явно); d нормирована clamp(0,1) и смерть при d ≥ 1, измерение «+0.005 за поколение» (core/src/lineage.rs:135; laws/Medium/LineageBand.lean:17; docs/FINDING-2137.md:17-18) | не объявлено | laws/Medium/LineageBand.lean:49 | `wear` — core/src/lineage.rs:31,42,133 |
| LB-ρ | `ρ` | коэффициент починки: починка ρ·g·I вычитается из повреждения (laws/Medium/LineageBand.lean:16; core/src/lineage.rs:134; docs/FINDING-2137.md:52-53) | не объявлено; из d' = d + w − ρ·g·I следует, что ρ·g·I имеет размерность w (laws/Medium/LineageBand.lean:16; core/src/lineage.rs:134) | не объявлено | laws/Medium/LineageBand.lean:49 | `repair_rate` — core/src/lineage.rs:35,42,134 |
| LB-I | `I` | приток: в рост идёт доля (1 − g) притока (laws/Medium/LineageBand.lean:15; core/src/lineage.rs:132) | не объявлено (явно); из e' = e + I·(1−g) − m следует энергия/шаг (laws/Medium/LineageBand.lean:15; core/src/lineage.rs:132) | не объявлено | laws/Medium/LineageBand.lean:57 | `intake` — core/src/lineage.rs:29,42,132 |
| LB-m | `m` | поддержание: вычитается из энергии за шаг (laws/Medium/LineageBand.lean:15; core/src/lineage.rs:136) | не объявлено (явно); из e' следует энергия/шаг (laws/Medium/LineageBand.lean:15; core/src/lineage.rs:136) | не объявлено | laws/Medium/LineageBand.lean:57 | `maint` — core/src/lineage.rs:42,136 |
| LB-g | `g` | доля притока: (1 − g) идёт в рост, g — в починку (ρ·g·I) (laws/Medium/LineageBand.lean:15-16; core/src/lineage.rs:132) | безразмерная доля (проза: «доля») (laws/Medium/LineageBand.lean:15) | объявлено | laws/Medium/LineageBand.lean:49 | `o.g` — core/src/lineage.rs:132-134 |
| LB-e | `e` | состояние: энергия; смерть при e ≤ 0, рождение при e ≥ birth_threshold (laws/Medium/LineageBand.lean:15-18; core/src/lineage.rs:154) | не объявлено (единица энергии не названа; birth_threshold = 1.20 по умолчанию) (core/src/lineage.rs:58) | не объявлено | core/src/lineage.rs:132 | `o.e` — core/src/lineage.rs:132,136,154 |
| LB-d | `d` | состояние: повреждение; смерть при d ≥ 1 (laws/Medium/LineageBand.lean:16-17; core/src/lineage.rs:135) | нормированная доля [0,1] (clamp в runtime; порог смерти 1) (core/src/lineage.rs:135; laws/Medium/LineageBand.lean:17) | объявлено | core/src/lineage.rs:133 | `o.d` — core/src/lineage.rs:133-135 |
| LB-rate | `rate` | постоянная скорость урона в испытании assay: гибель на ⌈1/rate⌉ (laws/Medium/LineageBand.lean:126-129) | не объявлено (явно); из n·rate ≥ 1 при пороге d ≥ 1 следует 1/шаг в нормированных единицах d (laws/Medium/LineageBand.lean:128-129) | не объявлено | laws/Medium/LineageBand.lean:128-129 | не объявлено |

Точные цитаты:

- **LB-w** роль, `laws/Medium/LineageBand.lean:16`: «    d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I»
- **LB-w** роль, `core/src/lineage.rs:133`: «            o.d += (wear + rng.sym(wear_shock)).max(0.0);»
- **LB-w** размерность-базис, `core/src/lineage.rs:135`: «            o.d = o.d.clamp(0.0, 1.0);»
- **LB-w** размерность-базис, `laws/Medium/LineageBand.lean:17`: «    смерть ⟺ d ≥ 1 ∨ e ≤ 0          — эндогенно, по состоянию, а не по оценке наблюдателя»
- **LB-w** размерность-базис, `docs/FINDING-2137.md:17-18`: «В цикле 1321 полоса `w/(ρI) ≤ g ≤ 1 − m/I` и порог вымирания `w > I − m` (при `ρ = 1`) были **замерены**: при сдвиге `+0.005` за поколение популяция вымирала на 16-м поколении, при `+0.00073` — шла за краем. Это»
- **LB-w** определение, `laws/Medium/LineageBand.lean:49`: «theorem wear_band_lower {w rho I g : ℝ} (hrho : 0 < rho) (hI : 0 < I)»
- **LB-ρ** роль, `laws/Medium/LineageBand.lean:16`: «    d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I»
- **LB-ρ** роль, `core/src/lineage.rs:134`: «            o.d -= repair_rate * o.g * intake;»
- **LB-ρ** роль, `docs/FINDING-2137.md:52-53`: «Из `band_nonempty_iff` при `I = 0.5, m = 0.35, w = 0.10`: полоса непуста ⟺ `ρ ≥ w/(I − m) = 2/3`. То есть **порог по коэффициенту починки** `ρ_crit = 0.6667`:»
- **LB-ρ** размерность-базис, `laws/Medium/LineageBand.lean:16`: «    d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I»
- **LB-ρ** размерность-базис, `core/src/lineage.rs:134`: «            o.d -= repair_rate * o.g * intake;»
- **LB-ρ** определение, `laws/Medium/LineageBand.lean:49`: «theorem wear_band_lower {w rho I g : ℝ} (hrho : 0 < rho) (hI : 0 < I)»
- **LB-I** роль, `laws/Medium/LineageBand.lean:15`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m»
- **LB-I** роль, `core/src/lineage.rs:132`: «            o.e += intake * (1.0 - o.g);»
- **LB-I** размерность-базис, `laws/Medium/LineageBand.lean:15`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m»
- **LB-I** размерность-базис, `core/src/lineage.rs:132`: «            o.e += intake * (1.0 - o.g);»
- **LB-I** определение, `laws/Medium/LineageBand.lean:57`: «theorem energy_band_upper {I m g : ℝ} (hI : 0 < I) (hbal : m ≤ I * (1 - g)) :»
- **LB-m** роль, `laws/Medium/LineageBand.lean:15`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m»
- **LB-m** роль, `core/src/lineage.rs:136`: «            o.e -= maint;»
- **LB-m** размерность-базис, `laws/Medium/LineageBand.lean:15`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m»
- **LB-m** размерность-базис, `core/src/lineage.rs:136`: «            o.e -= maint;»
- **LB-m** определение, `laws/Medium/LineageBand.lean:57`: «theorem energy_band_upper {I m g : ℝ} (hI : 0 < I) (hbal : m ≤ I * (1 - g)) :»
- **LB-g** роль, `laws/Medium/LineageBand.lean:15-16`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m     d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I»
- **LB-g** роль, `core/src/lineage.rs:132`: «            o.e += intake * (1.0 - o.g);»
- **LB-g** размерность-базис, `laws/Medium/LineageBand.lean:15`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m»
- **LB-g** определение, `laws/Medium/LineageBand.lean:49`: «theorem wear_band_lower {w rho I g : ℝ} (hrho : 0 < rho) (hI : 0 < I)»
- **LB-e** роль, `laws/Medium/LineageBand.lean:15-18`: «    e' = e + I·(1 − g) − m          — в рост идёт доля (1 − g) притока, минус поддержание m     d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I     смерть ⟺ d ≥ 1 ∨ e ≤ 0          — эндогенно, по состоянию, а не по оценке наблюдателя     рождение ⟺ e ≥ birth_threshold  — по энергии; ребёнок наследует g с мутацией»
- **LB-e** роль, `core/src/lineage.rs:154`: «            while o.e >= self.rules.birth_threshold && live_n + newborns.len() < cap {»
- **LB-e** размерность-базис, `core/src/lineage.rs:58`: «        Self { birth_threshold: 1.20, birth_cost: 0.40, max_population: 400, mutation: 0.020 }»
- **LB-e** определение, `core/src/lineage.rs:132`: «            o.e += intake * (1.0 - o.g);»
- **LB-d** роль, `laws/Medium/LineageBand.lean:16-17`: «    d' = d + w − ρ·g·I              — повреждение: износ w, починка ρ·g·I     смерть ⟺ d ≥ 1 ∨ e ≤ 0          — эндогенно, по состоянию, а не по оценке наблюдателя»
- **LB-d** роль, `core/src/lineage.rs:135`: «            o.d = o.d.clamp(0.0, 1.0);»
- **LB-d** размерность-базис, `core/src/lineage.rs:135`: «            o.d = o.d.clamp(0.0, 1.0);»
- **LB-d** размерность-базис, `laws/Medium/LineageBand.lean:17`: «    смерть ⟺ d ≥ 1 ∨ e ≤ 0          — эндогенно, по состоянию, а не по оценке наблюдателя»
- **LB-d** определение, `core/src/lineage.rs:133`: «            o.d += (wear + rng.sym(wear_shock)).max(0.0);»
- **LB-rate** роль, `laws/Medium/LineageBand.lean:126-129`: «/-- **Форма испытания.** Пока урон растёт с постоянной скоростью `rate > 0`, гибель по урону наступает ровно на наименьшем `n` с `n·rate ≥ 1`, то есть на `⌈1/rate⌉`. -/ theorem assay_kill_iff {rate : ℝ} (hpos : 0 < rate) (n : ℕ) :     (1 : ℝ) ≤ (n : ℝ) * rate ↔ (1 : ℝ) / rate ≤ (n : ℝ) := by»
- **LB-rate** размерность-базис, `laws/Medium/LineageBand.lean:128-129`: «theorem assay_kill_iff {rate : ℝ} (hpos : 0 < rate) (n : ℕ) :     (1 : ℝ) ≤ (n : ℝ) * rate ↔ (1 : ℝ) / rate ≤ (n : ℝ) := by»
- **LB-rate** определение, `laws/Medium/LineageBand.lean:128-129`: «theorem assay_kill_iff {rate : ℝ} (hpos : 0 < rate) (n : ℕ) :     (1 : ℝ) ≤ (n : ℝ) * rate ↔ (1 : ℝ) / rate ≤ (n : ℝ) := by»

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

## 2. Попарная таблица одноимённых символов между законами

| id | символы | законы | verdict | размерностный аргумент | evidence (локаторы) |
|---|---|---|---|---|---|
| P1 | κ = κ | HeredityCeiling × RepairEconomy | **не отождествимо** | Роли в источниках различны: HC-κ — «цена содержания починки на символ» (самоописание), RE-κ — «цена починки на единицу починки». Размерности, форсированные формулами самих источников, различны: HC-κ входит в (μ+κ)·L → размерность μ («доля ошибочных символов на поколение»); RE-κ входит в κ·ρ «за такт» и в maint + κ·δ ≤ income → резерв/масса. | docs/FORMULA-HEREDITY-CEILING.md:36-37; laws/Medium/HeredityCeiling.lean:64; docs/FORMULA-HEREDITY-CEILING.md:20; docs/FINDING-2148.md:14-15; laws/Medium/RepairEconomy.lean:43; laws/Medium/RepairEconomy.lean:44-45; laws/Medium/RepairEconomy.lean:62-64 |
| P2 | ρ = ρ | RepairEconomy × LineageBand | **не отождествимо (по роли); размерность LB-ρ не объявлено → открытый item O1** | RE-ρ — темп починки массы описания («починка не меньше износа» ρ ≥ δ; massAfter → масса/такт). LB-ρ — коэффициент при g·I в уравнении повреждения d' = d + w − ρ·g·I (runtime repair_rate). Роли различны; размерность LB-ρ источниками явно не объявлена. | laws/Medium/RepairEconomy.lean:10; laws/Medium/SelfReference.lean:111; laws/Medium/LineageBand.lean:16; core/src/lineage.rs:134; docs/FINDING-2137.md:52-53 |
| P3 | w vs w_i | LineageBand × PriceIdentity | **не отождествимо** | Один базовый символ w, но LB-w — износ в уравнении повреждения d' = d + w − ρ·g·I (смерть при d ≥ 1; runtime wear), а PI-w_i — абсолютная приспособленность с объявленной единицей 1 «число потомков». Разные величины, разные единицы. | laws/Medium/LineageBand.lean:16; laws/Medium/LineageBand.lean:17; core/src/lineage.rs:133; docs/FORMULA-ROUND2-F-012.md:47; laws/Medium/PriceIdentity.lean:27-28 |
| P4 | E vs e | RepairEconomy × LineageBand | **требуется решение** | Обе величины — «запас», но в разных моделях: RE-E — резерв в reserveRepair (E + n·income − n·maint − n·κ·ρ), LB-e — энергия состояния в e' = e + I·(1−g) − m (runtime o.e; смерть при e ≤ 0). Единицы обеих не объявлены, общая единица источниками не установлена. | laws/Medium/RepairEconomy.lean:44-45; docs/FINDING-2148.md:14; laws/Medium/LineageBand.lean:15; laws/Medium/LineageBand.lean:17; core/src/lineage.rs:136 |
| P5 | n vs N | RepairEconomy × PriceIdentity | **не отождествимо** | Оба счётные (ℕ / Nat), но роли различны: RE-n — число тактов в massAfter/reserveRepair, PI-N — число родителей в Price-identity. | laws/Medium/RepairEconomy.lean:44; laws/Medium/SelfReference.lean:111; laws/Medium/PriceIdentity.lean:40; docs/FORMULA-ROUND2-F-012.md:19-21 |

## 3. Семантически пересекающиеся пары (разные символы, одна роль)

| id | символы | законы | verdict | размерностный аргумент | evidence (локаторы) |
|---|---|---|---|---|---|
| P6 | r ↔ ρ | HeredityCeiling × RepairEconomy × LineageBand | **требуется решение** | Семейство «починка»: HC-r — «мощность починки (сколько ошибок за поколение снимает)» (размерность ошибки/поколение), RE-ρ — масса/такт (из massAfter), LB-ρ — коэффициент (размерность не объявлена). Три разные размерности под одной ролью; соответствие источниками не установлено. | docs/FORMULA-HEREDITY-CEILING.md:20-21; laws/Medium/SelfReference.lean:111; laws/Medium/LineageBand.lean:16 |
| P7 | I ↔ income | LineageBand × RepairEconomy | **требуется решение** | LB-I — приток в уравнении энергии e' (runtime intake); RE-income — «доход за такт», в композиции равный payout оракула (MetabolicWorld). Обе размерности не объявлены; отождествление «приток = доход» источниками не установлено. | laws/Medium/LineageBand.lean:15; core/src/lineage.rs:132; docs/FINDING-2148.md:14; laws/Medium/RepairEconomy.lean:100; laws/Medium/MetabolicWorld.lean:39 |
| P8 | m ↔ maint | LineageBand × RepairEconomy | **требуется решение** | LB-m — «поддержание m» в e' (.lean), при этом runtime-имя то же `maint` (lineage.rs:42,136); RE-maint — «содержание за такт» в резерве описания. Совпадение имён само по себе связью не считается (MATH-CONTOUR-001.md:19); единицы не сверены. | laws/Medium/LineageBand.lean:15; core/src/lineage.rs:136; core/src/lineage.rs:42; docs/FINDING-2148.md:14; docs/MATH-CONTOUR-001.md:19 |
| P9 | δ ↔ w | RepairEconomy × LineageBand | **требуется решение** | Обе роли — «износ», но носители разные: RE-δ — износ массы описания (massAfter → масса/такт), LB-w — износ повреждения d (runtime wear; d нормирована [0,1] clamp). Размерность LB-w явно не объявлена. | laws/Medium/SelfReference.lean:111; docs/FINDING-2148.md:15; laws/Medium/LineageBand.lean:16; core/src/lineage.rs:133; core/src/lineage.rs:135 |
| P10 | L ↔ I | HeredityCeiling × LineageBand | **не отождествимо** | Разные символы и роли: HC-L — длина описания в символах, LB-I — приток (runtime intake). Пересечения по имени нет; отождествление невозможно по роли. | docs/FORMULA-HEREDITY-CEILING.md:20; laws/Medium/HeredityCeiling.lean:15-16; laws/Medium/LineageBand.lean:15; core/src/lineage.rs:132 |

Точные цитаты пар — в `q193-parameter-map-evidence.json` (поле `pairs[].evidence`).

## 4. n47 — только сохранённые агрегаты FINDING-2222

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

## 5. Фальсификаторы (самые дешёвые)

1. **F1 — полнота/точность карты.** Независимый reviewer находит в одном из четырёх .lean-файлов параметр, отсутствующий в §1, либо локатор `file:line`, чья строка не совпадает с `quote` в evidence JSON. Минимальный контрпример — любая такая пара (локатор, строка). Проверяется механически сверкой `q193-parameter-map-evidence.json` с файлами на HEAD `53a7f78bd5d0cf72f66eec0bf760e4217af76921`.
2. **F2 — вердикт «не отождествимо» для κ (P1).** Фальсификатор: найти в источниках явное объявление общей единицы для HC-κ и RE-κ либо формулу, связывающую их. Пока такого объявления нет, вердикт стоит на различии ролей (FORMULA-HEREDITY-CEILING.md:36-37 vs FINDING-2148.md:14-15) и форсированных формулами размерностях (HeredityCeiling.lean:64 vs RepairEconomy.lean:43-45,62-64).
3. **F3 — будущий составной предел (вне C1).** Конечный контрпример в совместимой допустимой области; строится только после принятия карты. В C1 не строится — ограничение Q-193 «до композиции».

## 6. Чего этот драфт не доказывает

- Не доказывает ни одного составного неравенства и не отождествляет ни одну пару параметров: вердикты «требуется решение» (P4, P6–P9) остаются открытыми.
- Не подтверждает эмпирически ни один закон: агрегаты n47 не валидируют параметры четырёх законов (проекции не объявлены, §4).
- Не присваивает новых статусов доказательности: статусы законов цитируются из источников (§0); сама карта — **Candidate** (MATH-CONTOUR-001.md:44). Присвоение статусов по шкале §4 (MATH-CONTOUR-001.md:44-49) делает independent reviewer.
- Не восполняет размерности со статусом «не объявлено» (§1): они остаются открытыми items (O1–O3).
- Ничего не утверждает о соответствии ℝ-арифметики Rust f64 (PriceIdentity.lean:34: «No theorem here equates real arithmetic with Rust f64 arithmetic»).
- Не закрывает пробел покрытия registry/FORMULA-доков для RepairEconomy и LineageBand (O5).

## 7. Открытые items для independent review

- **O1.** Размерность LB-ρ не объявлена ни в LineageBand.lean, ни в FINDING-2137, ни в lineage.rs. Из d' = d + w − ρ·g·I и clamp d∈[0,1] следует ρ·g·I в долях/шаг, но явного объявления нет. Нужна явная единица до любых составных неравенств. _(evidence: `laws/Medium/LineageBand.lean:16`; `core/src/lineage.rs:134`; `core/src/lineage.rs:135`)_
- **O2.** Единицы RepairEconomy (резерв E, масса описания c₀) не названы ни в RepairEconomy.lean, ни в FINDING-2148. Нужны явные единицы. _(evidence: `docs/FINDING-2148.md:14`; `laws/Medium/RepairEconomy.lean:44-45`; `laws/Medium/SelfReference.lean:111`)_
- **O3.** Единицы HC-κ и HC-σ явно не названы (следуют из формул selfFlux и faithful_gt_inv_iff). Reviewer должен подтвердить размерностные выводы или объявить их. _(evidence: `laws/Medium/HeredityCeiling.lean:64`; `laws/Medium/HeredityCeiling.lean:140-141`)_
- **O4.** Runtime-проекции параметров объявлены только для LineageBand (через core/src/lineage.rs: wear/repair_rate/intake/maint/g/e/d). Для HeredityCeiling, RepairEconomy, PriceIdentity runtime-соответствие в прочитанных источниках не объявлено. _(evidence: `core/src/lineage.rs:42`; `core/src/lineage.rs:132-136`; `laws/Medium/PriceIdentity.lean:34`)_
- **O5.** FORMULA-доки и registry-узлы есть только у HeredityCeiling (F-036) и PriceIdentity (F-012); RepairEconomy (запись FINDING-2148) и LineageBand (запись FINDING-2137) FORMULA-дока и registry-связи не имеют (вычислено по lab/lean-formula-links.json). Пробел покрытия — решение за reviewer/владельцем, в C1 не закрывается. _(evidence: `docs/FINDING-2148.md:4`; `docs/FINDING-2137.md:13`)_
- **O6.** Проекции агрегатов n47 на параметры четырёх законов (alpha↔L, births↔w_i, mu_grow↔μ) источниками не объявлены; любая такая проекция — гипотеза, требующая явного решения. В драфте не утверждается. _(evidence: `docs/FINDING-2222.md:5`; `docs/FORMULA-HEREDITY-CEILING.md:20`; `docs/FORMULA-ROUND2-F-012.md:47`)_

## 8. Статусы по MATH-CONTOUR-001 §4 (цитаты шкалы)

- `docs/MATH-CONTOUR-001.md:44`: «\| **Candidate** \| Найдена потенциальная закономерность; предпосылки и проверка ещё не замкнуты \|»
- `docs/MATH-CONTOUR-001.md:45`: «\| **Derived** \| Получен вывод из явно объявленных предпосылок \|»
- `docs/MATH-CONTOUR-001.md:46`: «\| **Formally verified** \| Вывод проверен Lean в тех же предпосылках \|»
- `docs/MATH-CONTOUR-001.md:47`: «\| **Computationally verified** \| Проверены точные конечные случаи или независимо проверенный численный сертификат \|»
- `docs/MATH-CONTOUR-001.md:48`: «\| **Empirically supported** \| Есть независимые экспериментальные данные, не использованные для подгонки \|»
- `docs/MATH-CONTOUR-001.md:49`: «\| **Cross-domain supported** \| Есть воспроизведение на независимых классах систем с явным projection-планом \|»

---
Счётчики: параметров — 26 (объявлено размерностей — 10, не объявлено — 16); пар — 10 (одноимённых — 5, семантических — 5); вердиктов «не отождествимо» — 5, «требуется решение» — 5.

Драфт подготовлен read-only; репозиторий не изменялся. Для финального independent review нужны: (1) механическая сверка evidence JSON с файлами на HEAD; (2) решения по O1–O6; (3) подтверждение вердиктов P1–P10 или контрпримеры по F1/F2.
