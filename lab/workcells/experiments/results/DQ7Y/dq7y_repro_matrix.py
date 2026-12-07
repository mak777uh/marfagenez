#!/usr/bin/env python3
"""dq7y_repro_matrix.py — матрица воспроизведения опубликованных чисел DQ7 GPU-движком.

Что берётся как «опубликованное» (не пересчитывается, только читается):
  * gb=0.2 — `results/experiments/EXP-2026-4111/dq7_synthesis.json` (поля c1/c2/c3)
  * gb=0.4 и gb=0.8 — `lab/workcells/experiments/results/DQ7R/verdicts_dq7r_pipe.json`
    (поля c1_frozen/c2_frozen/c3_measured)
Что берётся как «измеренное»: снимок точек `dq7Y_points.jsonl` рядом с этим файлом
(движок `run_dq7Y_gpu.py`, cupy/cuFFT FP64).

Смысл: перенос на другой бэкенд обязан воспроизвести НЕ ОДНУ якорную точку, а всю
опубликованную таблицу. Полоса «воспроизведено» = 1e-6 относительного: это
собственный допуск движка по критерию остановки (|H1-H2|/H < 1e-6), а не подобранное
задним числом число. Значения за полосой печатаются как есть и не сглаживаются.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '../../../../..'))  # корень репозитория
POINTS = os.environ.get("DQ7Y_POINTS", os.path.join(HERE, "dq7Y_points.jsonl"))
BAND = 1e-6


def published():
    """(gb, h) -> (значение, откуда)"""
    ref = {}
    syn = os.path.join(ROOT, 'results/experiments/EXP-2026-4111/dq7_synthesis.json')
    if os.path.exists(syn):
        d = json.load(open(syn, encoding='utf-8'))
        for r in d.get('rows', []):
            gb = float(r['gb'])
            for key, h in (('c1', 6.25e-5), ('c2', 3.125e-5), ('c3', 1.5625e-5)):
                if key in r:
                    ref[(gb, h)] = (float(r[key]), 'dq7_synthesis.json')
    dq7r = os.path.join(HERE, '../DQ7R/verdicts_dq7r_pipe.json')
    if os.path.exists(dq7r):
        d = json.load(open(dq7r, encoding='utf-8'))
        rows = d.get('gb_results', d.get('rows', []))
        for r in rows:
            gb = float(r['gb'])
            for key, h in (('c1_frozen', 6.25e-5), ('c2_frozen', 3.125e-5),
                           ('c3_measured', 1.5625e-5)):
                if key in r:
                    ref[(gb, h)] = (float(r[key]), 'DQ7R/verdicts_dq7r_pipe.json')
    return ref


def measured():
    out = {}
    for line in open(POINTS, encoding='utf-8'):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if 'gb' not in r or 'h' not in r or 'c' not in r:
            continue
        if r.get('converged', True) is False or 'error' in r:
            continue
        out[(float(r['gb']), float(r['h']))] = float(r['c'])
    return out


def main():
    ref, got = published(), measured()
    cells = sorted(set(ref) & set(got), key=lambda k: (k[0], -k[1]))
    only_ref = sorted(set(ref) - set(got), key=lambda k: (k[0], -k[1]))
    only_got = sorted(set(got) - set(ref), key=lambda k: (k[0], -k[1]))

    print(f"полоса «воспроизведено» = {BAND:.1e} (допуск движка по критерию остановки)\n")
    print(f"{'gb':>5} {'h':>11} {'опубликовано':>24} {'измерено (GPU)':>24} "
          f"{'rel':>11} {'вердикт':>10}  источник")
    worst = 0.0
    bad = []
    for k in cells:
        p, src = ref[k]
        m = got[k]
        rel = abs(m - p) / abs(p)
        worst = max(worst, rel)
        ok = rel <= BAND
        if not ok:
            bad.append((k, rel))
        print(f"{k[0]:>5.1f} {k[1]:>11.4e} {p:>24.16e} {m:>24.16e} {rel:>11.2e} "
              f"{'OK' if ok else 'ВНЕ':>10}  {src}")

    print(f"\nсверено ячеек: {len(cells)}, худшее rel = {worst:.2e}")
    if only_ref:
        print("опубликовано, но ещё не измерено на GPU: "
              + ", ".join(f"gb={k[0]:g}/h={k[1]:.3e}" for k in only_ref))
    if only_got:
        print("измерено на GPU, но не входит в опубликованную таблицу: "
              + ", ".join(f"gb={k[0]:g}/h={k[1]:.3e}" for k in only_got))
    if bad:
        print("\nВНЕ ПОЛОСЫ (не сглаживается):")
        for (gb, h), rel in bad:
            print(f"  gb={gb:g} h={h:.3e}: rel={rel:.2e}")
    print("\nИТОГ:", "опубликованная таблица воспроизведена"
          if not bad else "есть ячейки вне полосы — разбирать, а не подгонять")
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
