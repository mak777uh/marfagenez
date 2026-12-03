import Medium.DriftKernel
import Medium.DriftInvariant
import Medium.BmSpectrum
import Medium.BmSpectral

set_option autoImplicit false

/-!
# Dq7ChainSpectral — спектральная цепочка D-Q7 одним утверждением

Задача T7 (`docs/audit/2026-12-02-PLAN.md`), постановка `S3-formulas-dq7-chain-r1`.
Отчёт с точным перечнем недоказанного: `docs/FINDING-DQ7-CHAIN.md`.

Модуль сшивает четыре одиночки, у которых до сих пор не было ни одного входящего
ребра, — и сшивает их утверждениями, которых не было ни в одном из них:

* `DriftKernel`    — численные мосты c_bm ≈ δ²/4 (`invariant_bridge_*`),
                     стенка ≈ π²p⁴/(B²L²) (`closed_wall_*`), c_eig (`wall_excess_*`);
* `DriftInvariant` — BM-референс δ²/4 по gb (`bm_ref_scaled`, `bm_ref_gb_spread`);
* `BmSpectrum`     — ГЛАВНОСТЬ: λ ≥ μ²/(4D) + D·(π/L)² (`bm_principality`);
* `BmSpectral`     — ХАРАКТЕРИЗАЦИЯ: λ = μ²/(4D) + D·(nπ/L)², n ≥ 1 (`bm_spectrum`).

Центральное утверждение `dq7_chain`: у любой нетривиальной задачи Дирихле
с двумя стенками

    λ = c_eig + D·(π/L)²·(n² − 1),   c_eig := μ²/(4D) + D·(π/L)²,   n ≥ 1,

то есть (i) `c_eig` — нижняя граница; (ii) зазор до `c_eig` КВАНТОВАН шагом
`D·(π/L)²·(n²−1)`; (iii) при n = 1 зазор нулевой. Ни одно из этих утверждений
не лежало ни в одном из четырёх файлов: `bm_spectrum` даёт формулу без зазора,
`bm_principality` — границу без квантования, а `c_eig` как отдельный объект с
своей алгеброй не был определён вовсе.

Здесь НЕТ `sorry`. Всё, что не выводится, вынесено в `docs/FINDING-DQ7-CHAIN.md`:
раздел 2 — то, что осталось численным фактом; раздел 3 — то, что в текущей
формулировке невыразимо и почему.
-/

namespace Medium

/-! ## Часть 1: объект цепочки — спектральная референс-точка и остаток -/

/-- `c_eig` — собственное значение убитого блуждания на отрезке `[0,L]` с двумя
стенками Дирихле, в физической нормировке генератора `A = D·d² + μ·d`:

    c_eig = μ²/(4D) + D·(π/L)².

Первое слагаемое — вклад дрейфа, второе — вклад стенок. Определение заводится
здесь впервые: в `BmSpectrum`/`BmSpectral` эта формула встречается только как
выражение внутри теорем `bm_principality`/`bm_spectrum`, а не как объект, о
котором можно говорить отдельно (и, в частности, сравнивать с измеренным). -/
noncomputable def dq7CEig (D mu L : ℝ) : ℝ :=
  mu * mu / (4 * D) + D * (Real.pi / L) ^ 2

/-- `eps_res` — относительный остаток измеренного `c` к спектральному пределу
`c_eig`: `eps_res = c/c_eig − 1`. Именно эту величину меряет опыт
(`docs/FINDING-DQ7-SYNTHESIS.md`), и именно её в Lean не было. -/
noncomputable def dq7EpsRes (c cEig : ℝ) : ℝ :=
  c / cEig - 1

/-- `c_eig` положительно: оба слагаемых строго положительны при `D > 0`, `L > 0`.
Нужно для перевода допусков на `eps_res` в допуски на `c` (см.
`dq7_epsRes_abs_le`). -/
theorem dq7CEig_pos {D mu L : ℝ} (hD : 0 < D) (hL : 0 < L) : 0 < dq7CEig D mu L := by
  have hdrift : 0 ≤ mu * mu / (4 * D) :=
    div_nonneg (mul_self_nonneg mu) (by nlinarith)
  have hpiL : 0 < Real.pi / L := div_pos Real.pi_pos hL
  have hwall : 0 < D * (Real.pi / L) ^ 2 := mul_pos hD (pow_pos hpiL 2)
  unfold dq7CEig
  linarith

/-! ## Часть 2: главное утверждение цепочки -/

/-- **T7 / S3-formulas-dq7-chain-r1: сшивка одним утверждением.**

Пусть `φ` — нетривиальное решение задачи Дирихле `D·φ'' + μ·φ' + λ·φ = 0` на
`[0,L]` (`φ(0) = φ(L) = 0`, `φ` не равна нулю тождественно). Тогда существует
целое `n ≥ 1` такое, что

    λ = c_eig + D·(π/L)²·(n² − 1),   c_eig = μ²/(4D) + D·(π/L)².

Формула получается из `BmSpectral.bm_spectrum` (характеризация) переписыванием:
`n²π²/L² = π²/L² + (n²−1)π²/L²`, то есть вклад стенок распадается на
фундаментальный `D·(π/L)²` (он уже сидит внутри `c_eig`) и зазор
`D·(π/L)²·(n²−1)`. Это и есть «одно утверждение вместо четырёх файлов»: формула
`c_eig`, квантование зазора и (ниже) нижняя граница — три следствия одного
разбора, а не три независимых поверья. -/
theorem dq7_chain (phi phi1 phi2 : ℝ → ℝ) (D mu lam L : ℝ)
    (hD : 0 < D) (hL : 0 < L)
    (hphi : ∀ x, HasDerivAt phi (phi1 x) x)
    (hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x)
    (hODE : ∀ x, D * phi2 x + mu * phi1 x + lam * phi x = 0)
    (hw0 : phi 0 = 0) (hwL : phi L = 0) (hne : ∃ x0, phi x0 ≠ 0) :
    ∃ n : ℤ, 1 ≤ n ∧
      lam = dq7CEig D mu L + D * (((n : ℝ) * (n : ℝ) - 1) * Real.pi * Real.pi / (L * L)) := by
  obtain ⟨n, hn1, hlam⟩ :=
    bm_spectrum phi phi1 phi2 D mu lam L hD hL hphi hphi1 hODE hw0 hwL hne
  refine ⟨n, hn1, ?_⟩
  have hsq : (Real.pi / L) ^ 2 = Real.pi * Real.pi / (L * L) := by
    rw [div_pow]
    ring
  have hkey : D * (((n : ℝ) * (n : ℝ)) * Real.pi * Real.pi / (L * L))
      = D * (Real.pi * Real.pi / (L * L))
        + D * (((n : ℝ) * (n : ℝ) - 1) * Real.pi * Real.pi / (L * L)) := by
    ring
  rw [hlam]
  unfold dq7CEig
  rw [hsq, hkey]
  ring

/-- **Та же граница, выведенная из характеризации.** Если известно только
`bm_spectrum` (полный спектр), главность `c_eig ≤ λ` получается как следствие:
из `n ≥ 1` следует `n² − 1 ≥ 0`, а `D·π²/L² > 0`, значит зазор неотрицателен.
Это содержательный вывод, а не переименование: `BmSpectrum.bm_principality`
доказывает ту же границу независимо, и совпадение двух выводов — проверка, что
родители не противоречат друг другу (см. `dq7_principality_from_bm_principality`). -/
theorem dq7_principality_from_characterization (phi phi1 phi2 : ℝ → ℝ) (D mu lam L : ℝ)
    (hD : 0 < D) (hL : 0 < L)
    (hphi : ∀ x, HasDerivAt phi (phi1 x) x)
    (hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x)
    (hODE : ∀ x, D * phi2 x + mu * phi1 x + lam * phi x = 0)
    (hw0 : phi 0 = 0) (hwL : phi L = 0) (hne : ∃ x0, phi x0 ≠ 0) :
    dq7CEig D mu L ≤ lam := by
  obtain ⟨n, hn1, hlam⟩ :=
    dq7_chain phi phi1 phi2 D mu lam L hD hL hphi hphi1 hODE hw0 hwL hne
  have hn1' : (1 : ℝ) ≤ (n : ℝ) := by exact_mod_cast hn1
  have hnn : (1 : ℝ) ≤ (n : ℝ) * (n : ℝ) := by
    have h := mul_self_le_mul_self (by norm_num : (0 : ℝ) ≤ 1) hn1'
    simpa using h
  have hsq : (0 : ℝ) ≤ (n : ℝ) * (n : ℝ) - 1 := by linarith
  have hpi0 : (0 : ℝ) ≤ Real.pi := le_of_lt Real.pi_pos
  have hL2 : (0 : ℝ) < L * L := by nlinarith
  have hgap : 0 ≤ D * (((n : ℝ) * (n : ℝ) - 1) * Real.pi * Real.pi / (L * L)) := by
    have hcore : 0 ≤ ((n : ℝ) * (n : ℝ) - 1) * Real.pi * Real.pi / (L * L) :=
      div_nonneg (mul_nonneg (mul_nonneg hsq hpi0) hpi0) (le_of_lt hL2)
    exact mul_nonneg (le_of_lt hD) hcore
  rw [hlam]
  linarith

/-- **Та же граница из второго родителя** — прямое применение
`BmSpectrum.bm_principality`. Формулировка совпадает с
`dq7_principality_from_characterization` дословно, но доказательство берётся из
другого файла: если бы `BmSpectrum` и `BmSpectral` расходились в нормировке,
эти две теоремы стали бы несовместимыми, и это было бы видно. -/
theorem dq7_principality_from_bm_principality (phi phi1 phi2 : ℝ → ℝ) (D mu lam L : ℝ)
    (hD : 0 < D) (hL : 0 < L)
    (hphi : ∀ x, HasDerivAt phi (phi1 x) x)
    (hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x)
    (hODE : ∀ x, D * phi2 x + mu * phi1 x + lam * phi x = 0)
    (hw0 : phi 0 = 0) (hwL : phi L = 0) (hne : ∃ x0, phi x0 ≠ 0) :
    dq7CEig D mu L ≤ lam :=
  bm_principality phi phi1 phi2 D mu lam L hD hL hphi hphi1 hODE hw0 hwL hne

/-- На основном состоянии (`n = 1`) зазор до `c_eig` равен нулю. Достижимость в
Lean здесь НЕ утверждается (нет теории существования решений ОДУ — см. FINDING
§3.1); утверждается только, что если зазор нулевой, то `λ = c_eig` ровно. -/
theorem dq7_gap_at_fundamental (D L : ℝ) :
    D * (((1 : ℝ) * (1 : ℝ) - 1) * Real.pi * Real.pi / (L * L)) = 0 := by
  ring

/-- Первое возбуждённое состояние и выше отстоят от `c_eig` СТРОГО: при `n ≥ 2`
зазор положителен. Вместе с `dq7_principality_from_characterization` это даёт
квантование: `c_eig` — минимум дискретного набора с шагом
`D·(π/L)²·(n²−1)`, а не «просто нижняя граница». -/
theorem dq7_gap_strict_pos (D L : ℝ) (hD : 0 < D) (hL : 0 < L) (n : ℤ)
    (hn1 : 1 ≤ n) (hn : n ≠ 1) :
    0 < D * (((n : ℝ) * (n : ℝ) - 1) * Real.pi * Real.pi / (L * L)) := by
  have hn2 : (2 : ℤ) ≤ n := by omega
  have hn2' : (2 : ℝ) ≤ (n : ℝ) := by exact_mod_cast hn2
  have hsq : (0 : ℝ) < (n : ℝ) * (n : ℝ) - 1 := by nlinarith [hn2']
  have hL2 : (0 : ℝ) < L * L := by nlinarith
  have hcore : 0 < ((n : ℝ) * (n : ℝ) - 1) * Real.pi * Real.pi / (L * L) :=
    div_pos (mul_pos (mul_pos hsq Real.pi_pos) Real.pi_pos) hL2
  exact mul_pos hD hcore

/-! ## Часть 3: перевод физических параметров — два слагаемых `c_eig` по
отдельности равны тем величинам, которые `DriftKernel` проверял численно

`DriftKernel.invariant_bridge_*` проверяет `c_bm ≈ δ²/4` (дрейфовый вклад),
`DriftKernel.closed_wall_*` проверяет `стенка ≈ π²p⁴/(B²L²)`. Ниже — чистая
алгебра: при подстановке `D = p⁴/B²`, `μ = p²δ/B` первое слагаемое `c_eig`
есть РОВНО `δ²/4`, а второе — РОВНО `π²p⁴/(B²L²)`. То есть оба численных моста
ядра — это два слагаемых одной формулы, а не два независимых совпадения.

Что здесь НЕ доказано: что физическая задача D-Q7 действительно имеет
`D = p⁴/B²` и `μ = p²δ/B`. Это подстановка (анзац), она принята как условие
теоремы и вынесена в FINDING §2.3 / §3.2. -/
theorem dq7_drift_term_bridge (p B delta : ℝ) (hp : p ≠ 0) (hB : B ≠ 0) :
    (p ^ 2 * delta / B) * (p ^ 2 * delta / B) / (4 * (p ^ 4 / B ^ 2))
      = delta * delta / 4 := by
  have hp4 : p ^ 4 ≠ 0 := pow_ne_zero 4 hp
  have hB2 : B ^ 2 ≠ 0 := pow_ne_zero 2 hB
  field_simp

/-- Второе слагаемое `c_eig` при `D = p⁴/B²` есть ровно `π²p⁴/(B²L²)` — та
величина, которую `DriftKernel.closed_wall_*` сверяет с измеренным eig2 на
трёх gb с допуском 0.1%. -/
theorem dq7_wall_term_bridge (p B L : ℝ) (hp : p ≠ 0) (hB : B ≠ 0) (hL : L ≠ 0) :
    (p ^ 4 / B ^ 2) * (Real.pi / L) ^ 2 = Real.pi * Real.pi * p ^ 4 / (B ^ 2 * L ^ 2) := by
  have hp4 : p ^ 4 ≠ 0 := pow_ne_zero 4 hp
  have hB2 : B ^ 2 ≠ 0 := pow_ne_zero 2 hB
  rw [div_pow]
  field_simp

/-- **Разложение `c_eig` на два проверенных моста**: при `D = p⁴/B²`,
`μ = p²δ/B`

    c_eig = δ²/4 + π²p⁴/(B²L²).

Правая часть — это ровно «BM-референс плюс стенка»: первое слагаемое есть
`DriftInvariant.bm_ref_scaled` (значения δ²/4 по gb) и `DriftKernel.invariant_bridge_*`,
второе — `DriftKernel.closed_wall_*`. Так формула цепочки становится суммой двух
чисел, каждое из которых уже сверено с опытом по отдельности (`dq7_decomp_gb*`). -/
theorem dq7_cEig_decomposition (p B delta L : ℝ) (hp : p ≠ 0) (hB : B ≠ 0) (hL : L ≠ 0) :
    dq7CEig (p ^ 4 / B ^ 2) (p ^ 2 * delta / B) L
      = delta * delta / 4 + Real.pi * Real.pi * p ^ 4 / (B ^ 2 * L ^ 2) := by
  unfold dq7CEig
  rw [dq7_drift_term_bridge p B delta hp hB, dq7_wall_term_bridge p B L hp hB hL]

/-! ## Часть 4: остаток `eps_res` — что из «убывает с измельчением h» доказуемо -/

/-- Допуск на `eps_res` переводится в допуск на `c`: при `c_eig > 0`

    |eps_res| ≤ t  ↔  |c − c_eig| ≤ t·c_eig.

Без этого перевода проценты из FINDING (`0.76 %`) нельзя прикладывать к числам
`DriftKernel` (они живут в шкале 10^15 в единицах `c`). -/
theorem dq7_epsRes_abs_le {c cEig t : ℝ} (hc : 0 < cEig) :
    |dq7EpsRes c cEig| ≤ t ↔ |c - cEig| ≤ t * cEig := by
  have hcne : cEig ≠ 0 := ne_of_gt hc
  have hrew : dq7EpsRes c cEig = (c - cEig) / cEig := by
    unfold dq7EpsRes
    field_simp
  rw [hrew, abs_div, abs_of_pos hc]
  constructor
  · intro h
    have h2 := mul_le_mul_of_nonneg_right h (le_of_lt hc)
    rwa [div_mul_cancel₀ _ hcne] at h2
  · intro h
    rw [div_le_iff₀ hc]
    exact h

/-- **Единственная форма «убывания остатка», которая доказуема**: если ошибка
дискретизации квадратична по шагу, `c(h) = c_eig + K·h²`, то при измельчении
`0 < h₂ ≤ h₁` остаток по модулю не растёт:

    |eps_res(c(h₂))| ≤ |eps_res(c(h₁))|.

Это УСЛОВНОЕ утверждение: анзац `c(h) = c_eig + K·h²` берётся гипотезой, он НЕ
доказан (оценки ошибки дискретизации в репозитории не формализованы — FINDING
§3.3). Безусловного монотонного убывания в Lean нет: измеренные точки при
gb = 0.2 ему прямо противоречат, см. `dq7_grid02_third_grid_worse`. -/
theorem dq7_epsRes_mono_of_quadratic (cEig K : ℝ) (hc : 0 < cEig) {h1 h2 : ℝ}
    (h2pos : 0 < h2) (hle : h2 ≤ h1) :
    |dq7EpsRes (cEig + K * (h2 * h2)) cEig| ≤ |dq7EpsRes (cEig + K * (h1 * h1)) cEig| := by
  have e2 : dq7EpsRes (cEig + K * (h2 * h2)) cEig = K * (h2 * h2) / cEig := by
    unfold dq7EpsRes
    field_simp
    ring
  have e1 : dq7EpsRes (cEig + K * (h1 * h1)) cEig = K * (h1 * h1) / cEig := by
    unfold dq7EpsRes
    field_simp
    ring
  rw [e2, e1]
  have l2 : |K * (h2 * h2) / cEig| = |K| * (h2 * h2) / cEig := by
    rw [abs_div, abs_of_pos hc, abs_mul, abs_of_nonneg (mul_self_nonneg h2)]
  have l1 : |K * (h1 * h1) / cEig| = |K| * (h1 * h1) / cEig := by
    rw [abs_div, abs_of_pos hc, abs_mul, abs_of_nonneg (mul_self_nonneg h1)]
  rw [l2, l1, div_le_div_iff_of_pos_right hc]
  have hs : h2 * h2 ≤ h1 * h1 := by nlinarith
  exact mul_le_mul_of_nonneg_left hs (abs_nonneg K)

/-! ## Часть 5: числа FINDING — остаток по трём gb (шкала 10^15, Int)

Источник: `docs/FINDING-DQ7-SYNTHESIS.md` (EXP-2026-4111) и
`docs/FINDING-EXP-2026-4110.md` (D-Q7s). Числа `c_eig` совпадают с теми, что уже
стоят в `DriftKernel.wall_excess_*`, поэтому шкала и округление те же (10^15,
усечение; расхождение округления ≤ 1·10^-15, что на четыре порядка меньше любого
допуска ниже).

`c_eig`: gb=0.2 → 259649929, gb=0.4 → 257056061, gb=0.8 → 254241587.
`c_R` (Айтен по трём сеткам): 260485668 / 255103014 / 254879550.
-/

/-- gb=0.2: `|eps_res(c_R)| ≤ 0.33 %` (измерено 0.3219 %). Через
`dq7_epsRes_abs_le` это `10000·|c_R − c_eig| ≤ 33·c_eig`. -/
theorem dq7_res_gb02 :
    10000 * abs ((260485668 : ℤ) - 259649929) ≤ 33 * 259649929 := by decide

/-- gb=0.4: `|eps_res(c_R)| ≤ 0.76 %` (измерено 0.7598 %) — **худший остаток
всей сетки**. Это и есть число, которое называется «худший остаток 0.76 %». -/
theorem dq7_res_gb04 :
    10000 * abs ((255103014 : ℤ) - 257056061) ≤ 76 * 257056061 := by decide

/-- gb=0.8: `|eps_res(c_R)| ≤ 0.26 %` (измерено 0.2509 %). -/
theorem dq7_res_gb08 :
    10000 * abs ((254879550 : ℤ) - 254241587) ≤ 26 * 254241587 := by decide

/-- Тот же худший остаток (gb=0.4) уже в единицах `eps_res`: перевод integer-факта
`dq7_res_gb04` в вещественное неравенство `|eps_res| ≤ 0.76 %` через
`dq7_epsRes_abs_le`. Это связывает шкалу `DriftKernel` (10^15) с процентами
FINDING. -/
theorem dq7_worst_residual_real :
    |dq7EpsRes ((255103014 : ℝ) / 1000000000000000) ((257056061 : ℝ) / 1000000000000000)|
      ≤ 76 / 10000 := by
  have hcE : (0 : ℝ) < (257056061 : ℝ) / 1000000000000000 := by norm_num
  rw [dq7_epsRes_abs_le hcE]
  have hstep : (255103014 : ℝ) / 1000000000000000 - (257056061 : ℝ) / 1000000000000000
      = -(1953047 / 1000000000000000) := by norm_num
  rw [hstep, abs_neg]
  have hpos : (0 : ℝ) < 1953047 / 1000000000000000 := by norm_num
  rw [abs_of_pos hpos]
  have hbound : (1953047 : ℝ) / 1000000000000000
      ≤ (76 / 10000) * ((257056061 : ℝ) / 1000000000000000) := by norm_num
  exact hbound

/-! ### Убывание остатка: данные gb=0.2 против строгой монотонности

Сетки gb=0.2 в порядке измельчения: `h = 6.25e-5 → 3.125e-5 → 1.5625e-5`,
то есть `c1 = 253492294`, `c2 = 259137707`, `c3 = 260225851` (шкала 10^15).
Отклонение от `c_eig = 259649929` по модулю: 6157635 → 512222 → 575921, в
процентах: 2.37 % → 0.197 % → 0.222 %.
-/

/-- Первое измельчение остаток действительно уменьшает: `|c1 − c| > |c2 − c|`. -/
theorem dq7_grid02_first_refinement_improves :
    abs ((253492294 : ℤ) - 259649929) > abs ((259137707 : ℤ) - 259649929) := by decide

/-- **Второе измельчение остаток УВЕЛИЧИВАЕТ**: `|c2 − c| < |c3 − c|`. Это прямое
опровержение безусловной формулировки «eps_res убывает с измельчением h»: на
измеренных числах gb=0.2 убывание нарушается в третьей точке (0.197 % → 0.222 %).
В Lean убывает не каждый шаг, а только огибающая, и то лишь при квадратичном
анзаце (см. `dq7_epsRes_mono_of_quadratic`); численное замыкание опирается на
выбор оценки `c_R`, а он — предмет FINDING §2.6, а не теоремы. -/
theorem dq7_grid02_third_grid_worse :
    abs ((259137707 : ℤ) - 259649929) < abs ((260225851 : ℤ) - 259649929) := by decide

/-! ### Разложение `c_eig` по gb: BM-референс + стенка ≈ `c_eig` с 0.1 %

`bm_ref` по gb — из `DriftInvariant` (249824200 / 249845200 / 249875400),
`wall` — `DriftKernel.closed_wall_*` (9659007 / 7062698 / 4245577),
`c_eig` — из FINDING. Сумма двух слагаемых воспроизводит `c_eig` на всех трёх gb
с точностью лучше 0.1 % (0.064 % / 0.058 % / 0.047 %) — это и есть численная
проверка того, что `c_eig` разлагается ровно на те две величины, которые
проверялись по отдельности.
-/

/-- gb=0.2: `bm_ref + wall` против `c_eig` — не хуже 0.1 %. -/
theorem dq7_decomp_gb02 :
    1000 * abs ((249824200 : ℤ) + 9659007 - 259649929) ≤ 259649929 := by decide

/-- gb=0.4: `bm_ref + wall` против `c_eig` — не хуже 0.1 %. -/
theorem dq7_decomp_gb04 :
    1000 * abs ((249845200 : ℤ) + 7062698 - 257056061) ≤ 257056061 := by decide

/-- gb=0.8: `bm_ref + wall` против `c_eig` — не хуже 0.1 %. -/
theorem dq7_decomp_gb08 :
    1000 * abs ((249875400 : ℤ) + 4245577 - 254241587) ≤ 254241587 := by decide

#print axioms dq7CEig_pos
#print axioms dq7_chain
#print axioms dq7_principality_from_characterization
#print axioms dq7_principality_from_bm_principality
#print axioms dq7_gap_at_fundamental
#print axioms dq7_gap_strict_pos
#print axioms dq7_drift_term_bridge
#print axioms dq7_wall_term_bridge
#print axioms dq7_cEig_decomposition
#print axioms dq7_epsRes_abs_le
#print axioms dq7_epsRes_mono_of_quadratic
#print axioms dq7_res_gb02
#print axioms dq7_res_gb04
#print axioms dq7_res_gb08
#print axioms dq7_worst_residual_real
#print axioms dq7_grid02_first_refinement_improves
#print axioms dq7_grid02_third_grid_worse
#print axioms dq7_decomp_gb02
#print axioms dq7_decomp_gb04
#print axioms dq7_decomp_gb08

end Medium
