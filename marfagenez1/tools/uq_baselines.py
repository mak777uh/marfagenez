#!/usr/bin/env python3
"""UQ-03 + CODE-UQ-CW: счёт baseline-моделей на измеренных исходах.

DQ7-серия: log score предсказания c3 по gb_results (c3_measured против
B1 spectral = замороженный c_eig и B2 persistence = c2), сигма = порог * c_eig.

CW-серия (CODE-UQ-CW): в CW* вердиктах другая структура — булевы
gates/checks + details. Правило включения в счёт:
  - если в вердиктах есть числовые замеры, сопоставляемые с замороженными
    предсказаниями (value, tol) — точка входит в счёт (гауссов log score
    с сигма = замороженный tol); поля называются поимённо, ничего не
    выдумывается;
  - если числовых замеров нет — честная строка «булевы гейты, числового
    счёта нет»;
  - если файла вердиктов нет — «вердиктов нет, вне счёта».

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


def numeric_leaves(obj):
    """Числовые (не булевы) листья: есть ли в вердиктах числовые замеры."""
    out = []
    if isinstance(obj, dict):
        for k, x in obj.items():
            out += numeric_leaves(x)
    elif isinstance(obj, list):
        for x in obj:
            out += numeric_leaves(x)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out.append(obj)
    return out


def dq7_rows():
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
    return rows


# --- CW-серия ----------------------------------------------------------------

# Замороженный маппинг arm -> сетка в verdicts details.areas (CWVIA);
# имена сеток берутся из файлов, не выводятся: 05 -> 0.5, 1 -> 1.0 и т.п.
CWVIA_ARM_RHO = {"arm_rho0": "0.0", "arm_rho05": "0.5", "arm_rho1": "1.0", "arm_rho2": "2.0"}
# Endpoint предсказания -> короткое имя замера в details.areas:
CWVIA_ENDPOINT_METRIC = {
    "viable_area_fraction_N256": "viable",
    "band_area_fraction_N256": "band",
}


def cw_rows():
    rows = []
    notes = []
    for vp in sorted(glob.glob(str(RES / "CW*" / "verdicts_cw*.json"))):
        vf = pathlib.Path(vp)
        fam = vf.parent.name
        v = json.loads(vf.read_text(encoding="utf-8"))
        pred_files = sorted(glob.glob(str(RES / fam / "predictions_cw*.json")))
        if not pred_files:
            notes.append((fam, "вердикты есть, файла предсказаний нет — вне счёта"))
            continue
        p = json.loads(pathlib.Path(pred_files[0]).read_text(encoding="utf-8"))

        if fam == "CWVIA":
            # Числовые замеры: details.areas[<сетка>][metric] — доля
            # жизнеспособных ячеек и доля plausibility-полосы на именованной
            # сетке; имена полей берутся из файлов, не выводятся.
            areas = v.get("details", {}).get("areas", {})
            if not areas:
                notes.append((fam, "булевы гейты, числового счёта нет"))
                continue
            for arm, ends in p.get("predictions", {}).items():
                rho = CWVIA_ARM_RHO.get(arm)
                if rho is None:
                    notes.append((fam, f"{arm}: нет маппинга arm->сетка, вне счёта"))
                    continue
                key = f"rho{rho}_N256"
                measured = areas.get(key)
                for endpoint, spec in sorted(ends.items()):
                    metric = CWVIA_ENDPOINT_METRIC.get(endpoint)
                    if metric is None or measured is None:
                        notes.append((fam, f"{arm}.{endpoint}: замера нет — вне счёта"))
                        continue
                    value, tol = spec.get("value"), spec.get("tol")
                    obs = measured.get(metric)
                    if obs is None:
                        notes.append((fam, f"{arm}.{endpoint}: в areas нет '{metric}' — вне счёта"))
                        continue
                    rows.append({
                        "exp": fam, "gb": f"rho{rho}", "field": metric,
                        "obs": obs, "center": value, "sigma": tol,
                        "s": gaussian_log_score(obs, value, tol) if tol else None,
                        "exact": tol == 0,
                    })
            continue

        # Остальные CW-семейства: числовых замеров в вердиктах нет — честно.
        if not numeric_leaves(v):
            notes.append((fam, "булевы гейты, числового счёта нет"))
        else:
            notes.append((fam, "числовые листья в вердиктах есть, но нет маппинга на предсказания — вне счёта"))

    for d in sorted(glob.glob(str(RES / "CW*"))):
        fam = pathlib.Path(d).name
        if not glob.glob(str(pathlib.Path(d) / "verdicts_cw*.json")):
            notes.append((fam, "вердиктов нет (verdicts_cw*.json отсутствует) — вне счёта"))
    return rows, notes


def main():
    print("# UQ-03/CODE-UQ-CW: baseline-модели на измеренных исходах")
    print()

    rows = dq7_rows()
    print(f"## DQ7-серия (log score предсказания c3)")
    print()
    print(f"{'эксп':8s} {'gb':>8s} {'B1 spectral':>12s} {'B2 persist':>12s}")
    s1 = s2 = n2 = 0
    for r in rows:
        p_str = f"{r['p']:12.3f}" if r["p"] is not None else "           —"
        print(f"{r['exp']:8s} {str(r['gb']):>8s} {r['s']:12.3f} {p_str}")
        s1 += r["s"]
        if r["p"] is not None:
            s2 += r["p"]
            n2 += 1
    if rows:
        print(f"\nсредний: spectral {s1/len(rows):.3f}  persistence {s2/max(n2,1):.3f}  (точек {len(rows)})")
    else:
        print("нет точек с измеренным c3")
    print()

    cw, notes = cw_rows()
    print("## CW-серия")
    print()
    if cw:
        print(f"{'эксп':8s} {'точка':16s} {'поле':8s} {'замер':>9s} {'центр':>9s} {'сигма':>9s} {'log score':>12s}")
        cs = 0.0
        n_exact = 0
        for r in cw:
            if r["exact"]:
                ok = "EXACT" if r["obs"] == r["center"] else "MISMATCH"
                print(f"{r['exp']:8s} {r['exp'] + '/' + str(r['gb']):16s} {r['field']:8s} "
                      f"{r['obs']:9.4f} {r['center']:9.4f} {'0':>9s} {ok:>12s}")
                n_exact += 1
                if r["obs"] != r["center"]:
                    print(f"FAIL exact-ряд {r['gb']}.{r['field']}: замер {r['obs']} != предсказание {r['center']} (tol=0)")
                continue
            print(f"{r['exp']:8s} {r['exp'] + '/' + str(r['gb']):16s} {r['field']:8s} "
                  f"{r['obs']:9.4f} {r['center']:9.4f} {r['sigma']:9.4f} {r['s']:12.3f}")
            cs += r["s"]
        gauss = [r for r in cw if not r["exact"]]
        if gauss:
            print(f"\nсредний CW log score: {cs/len(gauss):.3f}  "
                  f"(гауссовых точек {len(gauss)}, точных {n_exact})")
    else:
        print("числовых точек нет")
    for fam, note in notes:
        print(f"{fam:8s} {note}")

    # Сводка трёх baseline-ов: DQ7-пара (spectral, persistence) и CW-вердикты
    # как третий — только реально посчитанные числа из замороженных
    # value/tol и замеров; где счёта нет, названо словами.
    print()
    print("## Сводка baseline-ов")
    if rows:
        print(f"  B1 spectral   : {s1/len(rows):.3f} (DQ7, точек {len(rows)})")
        print(f"  B2 persistence: {s2/max(n2,1):.3f} (DQ7, точек {n2})")
    gauss = [r for r in cw if not r["exact"]]
    if gauss:
        print(f"  B3 CW-вердикты: {cs/len(gauss):.3f} "
              f"(гауссовых точек {len(gauss)}, точных {n_exact})")
    else:
        print("  B3 CW-вердикты: числового счёта нет")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
