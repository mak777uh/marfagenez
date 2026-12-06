#!/usr/bin/env python3
"""UQ: покрытие замороженных forecast-интервалов измеренными c3.

Для каждой серии DQ7, где в predictions_*.json есть
forecast_intervals_exploratory и в verdicts_dq7*.json — измеренный c3,
проверяем: попал ли замер в замороженный интервал. Только чтение.
"""
import glob
import json
import pathlib

RES = pathlib.Path("/root/marfagenez/lab/workcells/experiments/results")
hits = misses = 0
rows = []
for pp in sorted(glob.glob(str(RES / "DQ7*" / "predictions_dq7*.json"))):
    p = pathlib.Path(pp)
    try:
        pred = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        continue
    fi = pred.get("forecast_intervals_exploratory")
    if not isinstance(fi, dict):
        continue
    # ищем verdicts в том же каталоге
    vdir = p.parent
    for vp in sorted(vdir.glob("verdicts_dq7*.json")):
        try:
            v = json.loads(vp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for gbr in v.get("gb_results", []):
            gb = gbr.get("gb")
            if gb is None or str(gb) not in fi:
                continue
            obs = gbr.get("c3_measured")
            iv = fi[str(gb)]
            if obs is None or not isinstance(iv, dict):
                continue
            lo, hi = iv.get("lo"), iv.get("hi")
            if lo is None or hi is None:
                continue
            inside = lo <= obs <= hi
            hits += inside
            misses += (not inside)
            rows.append((v.get("experiment", p.parent.name), str(gb), obs, lo, hi, inside))

for exp, gb, obs, lo, hi, inside in rows:
    mark = "INSIDE " if inside else "OUTSIDE"
    print(f"{mark} {exp} gb={gb}: obs={obs:.6e} интервал=[{lo:.6e}, {hi:.6e}]")
print(f"\nпокрытие: {hits}/{hits+misses} точек внутри замороженных интервалов")
