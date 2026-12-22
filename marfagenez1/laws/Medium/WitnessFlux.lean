import Mathlib

/-!
# Свидетель потока из доказательства §3: арифметика проверена в Lean

`Theorem 2(i)` (Hordijk, Steel & Dittrich, NJP 20:015011, 2018, §3) даёт явный вектор
`v_i = (b+1)^(c-i)` при упорядочении `ρ_F → r_1 … r_k → ρ_X`, для которого `S·v > 0`.

Что здесь формализовано, а что нет. Формализована **арифметика свидетеля**: матрица `S` для
двух измеренных наборов (`paperS3` — пример самих авторов 2004, `unionNet` — наш свидетель) и
утверждение `S·v > 0` по каждой строке, замкнутое `decide`. НЕ формализованы: построение
порядка `r_1 … r_k`, сборка `S` из сети и общая лемма «первый ненулевой элемент строки равен
`+1`» — они остаются в питоне (`checks/closed_raf_organization.py::explicit_flux`,
`docs/FINDING-2036.md`). Файл печатается `tools/gen_witness_lean.py`; руками не правится.
-/

namespace Medium

/-- Скалярное произведение строки на вектор (обе длины равны — это проверяет `allPos`). -/
def dot : List Int → List Int → Int
  | [], _ => 0
  | _, [] => 0
  | a :: as, b :: bs => a * b + dot as bs

/-- Геометрический вектор §3: `v_i = (b+1)^(c-i)`, нумерация с нуля. -/
def geoVec (b c : Nat) : List Int :=
  (List.range c).map (fun i => ((b : Int) + 1) ^ (c - i))

/-- Все строки дают строго положительное произведение. -/
def allPos : List Int → List (List Int) → Bool
  | _, [] => true
  | v, row :: rows => (0 < dot row v) && allPos v rows

/-- `paperS3`: порядок r1 → r2, молекулы a, b, c, d. -/
def paperS3Rows : List (List Int) :=
  [[1, 0, -1, 1, -1, 0, 0, 0],
   [0, 1, -1, -1, 0, -1, 0, 0],
   [0, 0, 1, -1, 0, 0, -1, 0],
   [0, 0, 1, 1, 0, 0, 0, -1]]

def paperS3V : List Int := [256, 128, 64, 32, 16, 8, 4, 2]

theorem paperS3_witness_pos : allPos paperS3V paperS3Rows = true := by decide

/-- Литерал `paperS3V` — это ровно формула §3 при `b = 1`. -/
theorem paperS3V_is_geoVec : geoVec 1 8 = paperS3V := by decide

/-- `unionNet`: порядок uni1 → uni2, молекулы a, b. -/
def unionNetRows : List (List Int) :=
  [[1, 0, -1, 0],
   [0, 1, 0, -1]]

def unionNetV : List Int := [16, 8, 4, 2]

theorem unionNet_witness_pos : allPos unionNetV unionNetRows = true := by decide

/-- Литерал `unionNetV` — это ровно формула §3 при `b = 1`. -/
theorem unionNetV_is_geoVec : geoVec 1 4 = unionNetV := by decide

end Medium
