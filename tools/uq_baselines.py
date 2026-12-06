#!/usr/bin/env python3
"""UQ-03: счёт baseline-моделей предсказания c3 на измеренных исходах DQ7-серии.

Модели (обе честно out-of-sample относительно замера):
  B1 spectral    — центр = c_eig (замороженный спектральный якорь), сигма = thr*c_eig
  B2 persistence — центр = c2 (последний измеренный до запуска), сигма = thr*c_eig

Запуск: python3 tools/uq_baselines.py  (только чтение)
"""
import glob
import json
import math
import pathlib

RES = ROOT = pathlib.Path("/root/marfagenez/lab/workcells/experiments/results")


def gaussian_log_score(obs, center, sigma):
    z = (obs - center) / sigma
    return -0.5 * z * z - math.log(sigma) - 0.5 * math.log(2 * math.pi)


def main():
    rows = []
    for vp in sorted(glob.glob(str(RES / "DQ7*" / "verdicts_dq7*.json"))):
        v = json.loads(pathlib.Path(vp).read_text(encoding="utf-8"))
        exp = v.get("experiment", pathlib.Path(vp).parent.name)
        for gbr in v.get("gb_results", []):
            obs = gbr.get("c3_measured")
            ceig = gbr.get("c_eig_frozen")
            c2 = gbr.get("c2_frozen")
            if obs is None or ceig is None:
                continue
            thr = gbr.get("O1_threshold", 0.015)
            rows.append({
                "exp": exp, "gb": gbr.get("gb"), "obs": obs,
                "s": gaussian_log_score(obs, ceig, thr * ceig),
                "p": gaussian_log_score(obs, c2, thr * ceig) if c2 else None,
            })
    if not rows:
        print("нет точек с измеренным c3 — бенчмарк пуст")
        return 1
    print(f"{'эксп':8s} {'gb':>8s} {'B1 spectral':>12s} {'B2 persist':>12s}")
    s1 = s2 = n2 = 0
    for r in rows:
        p_str = f"{r['p']:12.3f}" if r["p"] is not None else "           —"
        print(f"{r['exp']:8s} {str(r['gb']):>8s} {r['s']:12.3f} {p_str}")
        s1 += r["s"]
        if r["p"] is not None:
            s2 += r["p"]
            n2 += 1
    print(f"\nсредний: spectral {s1/len(rows):.3f}  persistence {s2/max(n2,1):.3f}  (точек {len(rows)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
