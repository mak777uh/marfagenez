import sys
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'checks'))
import organization as org
import closed_raf_organization as cro

def witness_data(net, names):
    got = cro.explicit_flux(net, names)
    assert got is not None and got["ok"], (names, got)
    by = {r["name"]: r for r in net["reactions"]}
    O = set(net["food"])
    for n in got["order"]:
        O.update(by[n]["outputs"])
    O = sorted(O)
    cols = []
    for f in net["food"]:
        cols.append(([], [f]))
    for n in got["order"]:
        r = by[n]
        for c in (r["catalysts"] or [None]):
            ins = list(r["inputs"]) + ([c] if c else [])
            outs = list(r["outputs"]) + ([c] if c else [])
            cols.append((ins, outs))
    for m in O:
        cols.append(([m], []))
    rows = []
    for m in O:
        row = []
        for ins, outs in cols:
            row.append(outs.count(m) - ins.count(m))
        rows.append(row)
    return O, rows, got["v"], got["order"]

def lean_list(xs):
    return "[" + ", ".join(str(x) for x in xs) + "]"

blocks = []
for label, net, names in (
        ("paperS3", cro.PAPER_S3, ["r1", "r2"]),
        ("unionNet", org.UNIONNET, ["uni1", "uni2"])):
    O, rows, v, order = witness_data(net, names)
    blocks.append((label, O, rows, v, order))

lines = []
lines.append("import Mathlib")
lines.append("")
lines.append("/-!")
lines.append("# Свидетель потока из доказательства §3: арифметика проверена в Lean")
lines.append("")
lines.append("`Theorem 2(i)` (Hordijk, Steel & Dittrich, NJP 20:015011, 2018, §3) даёт явный вектор")
lines.append("`v_i = (b+1)^(c-i)` при упорядочении `ρ_F → r_1 … r_k → ρ_X`, для которого `S·v > 0`.")
lines.append("")
lines.append("Что здесь формализовано, а что нет. Формализована **арифметика свидетеля**: матрица")
lines.append("`S` для двух измеренных наборов (`paperS3` — пример самих авторов 2004, `unionNet` — наш")
lines.append("свидетель) и утверждение `S·v > 0` по каждой строке, замкнутое `decide`. НЕ")
lines.append("формализованы: построение порядка `r_1 … r_k`, сборка `S` из сети и общая лемма «первый")
lines.append("ненулевой элемент строки равен `+1`». Они остаются в питоне")
lines.append("(`checks/closed_raf_organization.py::explicit_flux`, `docs/FINDING-2036.md`).")
lines.append("-/")
lines.append("")
lines.append("namespace Medium")
lines.append("")
lines.append("/-- Скалярное произведение строки на вектор (обе длины равны — это проверяет `checkRow`). -/")
lines.append("def dot : List Int → List Int → Int")
lines.append("  | [], _ => 0")
lines.append("  | _, [] => 0")
lines.append("  | a :: as, b :: bs => a * b + dot as bs")
lines.append("")
lines.append("/-- Геометрический вектор §3: `v_i = (b+1)^(c-i)`, нумерация с нуля. -/")
lines.append("def geoVec (b c : Nat) : List Int :=")
lines.append("  (List.range c).map (fun i => ((b : Int) + 1) ^ (c - i))")
lines.append("")
lines.append("/-- Все строки дают строго положительное произведение. -/")
lines.append("def allPos : List Int → List (List Int) → Bool")
lines.append("  | _, [] => true")
lines.append("  | v, row :: rows => (0 < dot row v) && allPos v rows")
lines.append("")
for label, O, rows, v, order in blocks:
    lines.append("/-- `%s`: порядок %s, молекулы %s. -/" % (label, " → ".join(order), ", ".join(O)))
    lines.append("def %sRows : List (List Int) :=" % label)
    lines.append("  [%s," % lean_list(rows[0]))
    for row in rows[1:-1]:
        lines.append("   %s," % lean_list(row))
    lines.append("   %s]" % lean_list(rows[-1]))
    lines.append("")
    lines.append("def %sV : List Int := %s" % (label, lean_list(v)))
    lines.append("")
    lines.append("theorem %s_witness_pos : allPos %sV %sRows = true := by decide"
                 % (label, label, label))
    lines.append("")
    lines.append("/-- Литерал `%sV` — это ровно формула §3 при `b = 1`. -/" % label)
    lines.append("theorem %sV_is_geoVec : geoVec 1 %d = %sV := by decide"
                 % (label, len(v), label))
    lines.append("")
lines.append("end Medium")
lines.append("")

out = "\n".join(lines)
open('laws/Medium/WitnessFlux.lean', 'w', encoding='utf-8').write(out)
print("written, lines:", len(lines))
