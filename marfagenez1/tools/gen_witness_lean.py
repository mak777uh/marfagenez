#!/usr/bin/env python3
"""tools/gen_witness_lean.py — печатает `laws/Medium/WitnessFlux.lean` из живого замера.

Свидетель из доказательства `Theorem 2(i)` (`v_i = (b+1)^(c-i)` при `S·v > 0`) живёт в двух местах:
в питоне (`checks/closed_raf_organization.py::explicit_flux`) и в Lean
(`laws/Medium/WitnessFlux.lean`, `decide`). Файл не пишется руками: матрица `S` и вектор `v` берутся
из того же замера, поэтому расхождение между замером и доказательством видно как изменение файла
(`checks/witness_lean.py` держит это в гейте).

    python3 tools/gen_witness_lean.py            # перезаписать файл
    python3 tools/gen_witness_lean.py --check    # только сравнить (rc=1 при дрейфе)
"""
from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))

LEAN_PATH = ROOT / "laws/Medium/WitnessFlux.lean"


def witness_data(net, names):
    """Строки `S` (молекулы × столбцы), молекулы и вектор `v` из `explicit_flux`."""
    import closed_raf_organization as cro

    got = cro.explicit_flux(net, names)
    if got is None or not got["ok"]:
        raise SystemExit(f"свидетель не строится для {names}: {got}")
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
            cols.append((list(r["inputs"]) + ([c] if c else []),
                         list(r["outputs"]) + ([c] if c else [])))
    for m in O:
        cols.append(([m], []))
    rows = []
    for m in O:
        rows.append([outs.count(m) - ins.count(m) for ins, outs in cols])
    return O, rows, got["v"], got["order"]


def _lst(xs) -> str:
    return "[" + ", ".join(str(x) for x in xs) + "]"


def render() -> str:
    """Текст Lean-файла. Единственный источник — живой замер, не литералы."""
    import closed_raf_organization as cro
    import organization as org

    blocks = []
    for label, net, names in (
            ("paperS3", cro.PAPER_S3, ["r1", "r2"]),
            ("unionNet", org.UNIONNET, ["uni1", "uni2"])):
        blocks.append((label,) + witness_data(net, names))

    L: list[str] = []
    add = L.append
    add("import Mathlib")
    add("")
    add("/-!")
    add("# Свидетель потока из доказательства §3: арифметика проверена в Lean")
    add("")
    add("`Theorem 2(i)` (Hordijk, Steel & Dittrich, NJP 20:015011, 2018, §3) даёт явный вектор")
    add("`v_i = (b+1)^(c-i)` при упорядочении `ρ_F → r_1 … r_k → ρ_X`, для которого `S·v > 0`.")
    add("")
    add("Что здесь формализовано, а что нет. Формализована **арифметика свидетеля**: матрица `S` для")
    add("двух измеренных наборов (`paperS3` — пример самих авторов 2004, `unionNet` — наш свидетель) и")
    add("утверждение `S·v > 0` по каждой строке, замкнутое `decide`. НЕ формализованы: построение")
    add("порядка `r_1 … r_k`, сборка `S` из сети и общая лемма «первый ненулевой элемент строки равен")
    add("`+1`» — они остаются в питоне (`checks/closed_raf_organization.py::explicit_flux`,")
    add("`docs/FINDING-2036.md`). Файл печатается `tools/gen_witness_lean.py`; руками не правится.")
    add("-/")
    add("")
    add("namespace Medium")
    add("")
    add("/-- Скалярное произведение строки на вектор (обе длины равны — это проверяет `allPos`). -/")
    add("def dot : List Int → List Int → Int")
    add("  | [], _ => 0")
    add("  | _, [] => 0")
    add("  | a :: as, b :: bs => a * b + dot as bs")
    add("")
    add("/-- Геометрический вектор §3: `v_i = (b+1)^(c-i)`, нумерация с нуля. -/")
    add("def geoVec (b c : Nat) : List Int :=")
    add("  (List.range c).map (fun i => ((b : Int) + 1) ^ (c - i))")
    add("")
    add("/-- Все строки дают строго положительное произведение. -/")
    add("def allPos : List Int → List (List Int) → Bool")
    add("  | _, [] => true")
    add("  | v, row :: rows => (0 < dot row v) && allPos v rows")
    add("")
    for label, O, rows, v, order in blocks:
        add("/-- `%s`: порядок %s, молекулы %s. -/" % (label, " → ".join(order), ", ".join(O)))
        add("def %sRows : List (List Int) :=" % label)
        add("  [%s," % _lst(rows[0]))
        for row in rows[1:-1]:
            add("   %s," % _lst(row))
        add("   %s]" % _lst(rows[-1]))
        add("")
        add("def %sV : List Int := %s" % (label, _lst(v)))
        add("")
        add("theorem %s_witness_pos : allPos %sV %sRows = true := by decide" % (label, label, label))
        add("")
        add("/-- Литерал `%sV` — это ровно формула §3 при `b = 1`. -/" % label)
        add("theorem %sV_is_geoVec : geoVec 1 %d = %sV := by decide" % (label, len(v), label))
        add("")
    add("end Medium")
    add("")
    return "\n".join(L)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Печать Lean-файла свидетеля из замера")
    ap.add_argument("--check", action="store_true", help="только сравнить с файлом на диске")
    args = ap.parse_args(argv)

    text = render()
    if args.check:
        on_disk = LEAN_PATH.read_text(encoding="utf-8") if LEAN_PATH.exists() else ""
        if on_disk != text:
            print(f"DRIFT: {LEAN_PATH.relative_to(ROOT)} разошёлся с замером — запусти без --check")
            return 1
        print("OK: Lean-файл совпадает с замером")
        return 0
    LEAN_PATH.write_text(text, encoding="utf-8")
    print(f"written: {LEAN_PATH.relative_to(ROOT)}, строк {len(text.splitlines())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
