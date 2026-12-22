#!/usr/bin/env python3
"""dq7y_axis_report.py — описательная таблица оси gb для DQ7Y.

Что делает: собирает точки из снимка в репозитории и раскладывает их по gb и h,
рядом печатает континуальный ориентир c_eig из ЗАМОРОЖЕННОГО
`predictions_dq7Y.json` (значения для 0.2/0.4/0.6/0.8 взяты оттуда, не пересчитаны),
отклонение, и по каждому gb — разброс по h с механическим правилом выброса.

Чего НЕ делает: не выносит вердиктов PASS/FAIL. Вердикт для gb=0.6 выносит
`verdicts_dq7Y.py` по замороженным критериям; для 0.4/0.8 — `DQ7R/verdicts_dq7r_pipe.py`
со своими критериями. Здесь только факт «что измерено и насколько точки согласны
между собой», чтобы ось была видна целиком и не смешивалась с чужими критериями.
"""
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
POINTS = os.environ.get("DQ7Y_POINTS", os.path.join(HERE, "dq7Y_points.jsonl"))
PRED = os.path.join(HERE, "predictions_dq7Y.json")
OUTLIER_REL = 5e-3


def load(path):
    rows = []
    for ln, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if "gb" not in r or "h" not in r or "c" not in r:
            continue
        conv = r.get("converged", True) is not False and "error" not in r
        rows.append({"gb": float(r["gb"]), "h": float(r["h"]), "c": float(r["c"]),
                     "conv": conv, "iters": r.get("iters"), "engine": r.get("engine")})
    # на (gb,h) держим последнюю сошедшуюся запись
    best = {}
    for r in rows:
        k = (r["gb"], r["h"])
        if k not in best or (r["conv"] and not best[k]["conv"]):
            best[k] = r
    return list(best.values())


def main():
    pred = json.load(open(PRED, encoding="utf-8"))
    c_eig = pred["c_eig"]
    rows = load(POINTS)

    missing_h = sorted({r["h"] for r in rows if r["gb"] == 0.6})
    print(f"снимок: {os.path.basename(POINTS)}  точек: {len(rows)}  "
          f"c_eig из {os.path.basename(PRED)} (заморожен, sha 426357f4…)\n")

    print(f"{'gb':>5} {'h':>11} {'c':>24} {'c_eig':>24} {'c/c_eig-1':>12} {'iters':>8} {'сошлось':>8}")
    for gb in sorted({r["gb"] for r in rows}):
        for r in sorted([x for x in rows if x["gb"] == gb], key=lambda x: -x["h"]):
            ref = c_eig.get(f"{gb:g}")
            rel = (r["c"] / ref - 1) if ref else float('nan')
            print(f"{gb:>5.1f} {r['h']:>11.4e} {r['c']:>24.16e} "
                  f"{ref if ref else float('nan'):>24.16e} {rel:>+12.3e} "
                  f"{str(r['iters']):>8} {'да' if r['conv'] else 'НЕТ':>8}")

    print("\nразброс по h внутри каждого gb (механическое правило "
          f"|c/median-1| > {OUTLIER_REL}):")
    for gb in sorted({r["gb"] for r in rows}):
        sel = [x for x in rows if x["gb"] == gb]
        if len(sel) < 2:
            print(f"  gb={gb:.1f}: точек {len(sel)} — разброс не оценивается")
            continue
        if len(sel) < 3:
            # на двух точках медиана лежит МЕЖДУ ними, и правило выброса объявило бы
            # выбросом обе — это дефект правила, а не свойство данных
            a, b = sorted(x["c"] for x in sel)
            print(f"  gb={gb:.1f}: точек 2 — правило выброса не применяется "
                  f"(медиана легла бы между ними); разброс {(b-a)/a*100:.3f}%")
            continue
        vals = [x["c"] for x in sel]
        med = statistics.median(vals)
        cons = [x for x in sel if abs(x["c"] / med - 1) <= OUTLIER_REL]
        out = [x for x in sel if abs(x["c"] / med - 1) > OUTLIER_REL]
        cv = [x["c"] for x in cons]
        width = (max(cv) - min(cv)) / min(cv) if len(cv) > 1 else 0.0
        ref = c_eig.get(f"{gb:g}")
        mean = statistics.mean(cv)
        print(f"  gb={gb:.1f}: точек {len(sel)}, согласованных {len(cons)}, "
              f"ширина {width*100:.3f}%, среднее {mean:.16e}"
              + (f" ({mean/ref-1:+.3e} к c_eig)" if ref else "")
              + (f"; выброшены h={[o['h'] for o in out]}" if out else ""))
    return 0


if __name__ == '__main__':
    sys.exit(main())
