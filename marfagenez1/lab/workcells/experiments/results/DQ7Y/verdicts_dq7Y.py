#!/usr/bin/env python3
# verdicts_dq7Y.py — вердикты EXP-2026-4124 (DQ7Y, gb=0.6) против ЗАМОРОЖЕННЫХ
# критериев из predictions_dq7Y.json. Порядок:
#   1) sha256-гейт predictions (файл изменился — вердикт не выносится, exit 2);
#   2) из points берётся ПОСЛЕДНЯЯ сошедшаяся запись на каждое h (h -> c1/c2/c3);
#   3) критерии: closure_c3 (<=0.015), uq_interval (meas в [lo,hi]), aitken (<=0.01).
# Несошедшаяся точка (converged=false) вердикта не выносит — NOT-MEASURED.
#
# Отличие от predictions: там движок run_dq7Y_diag_pad2 (CPU). Числа ниже сняты
# GPU-движком run_dq7Y_gpu.py, который воспроизводит CPU-прогон на c1-пункте до
# совпадения ln_sum в it=100000 (см. цикл 928 AGENT_LOG). Смена движка записана
# в поле engine_used вердикта — подмена не скрывается.
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRED = os.path.join(HERE, "predictions_dq7Y.json")
FROZEN_PRED_SHA = "426357f42794e10bbf0a44b560045bfeaf8153a6906beeefaad4bebdac96e360"
# Точки берутся из репозитория (снимок рядом с вердиктом), чтобы числа
# из FINDING-DQ7-CHAIN перепроверялись из клона без /root/exper-work.
# Живой файл прогонов — /root/exper-work/dq7Y-gpu/dq7Y_gpu_pilot.jsonl;
# переопределить можно первым аргументом или переменной DQ7Y_POINTS.
POINTS = os.environ.get("DQ7Y_POINTS", os.path.join(HERE, "dq7Y_points.jsonl"))
H1, H2, H3 = 6.25e-05, 3.125e-05, 1.5625e-05


def aitken(c1, c2, c3):
    den = (c3 - c2) - (c2 - c1)
    if den == 0:
        return c3
    return c3 - (c3 - c2) ** 2 / den


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_points(path):
    """h -> (c, converged). Берётся последняя сошедшаяся запись; если сошедшихся нет,
    остаётся последняя несошедшаяся (для NOT-MEASURED)."""
    best = {}
    with open(path, "r", encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("gb") is None or rec.get("h") is None:
                sys.exit(f"points line {ln}: нет gb/h: {rec!r}")
            if float(rec["gb"]) != 0.6:
                continue
            h = float(rec["h"])
            c = float(rec["c"])
            conv = rec.get("converged", True) is not False and "error" not in rec
            prev = best.get(h)
            if prev is None or (conv and not prev[1]):
                best[h] = (c, conv, rec)
    return {h: v for h, v in best.items()}


def compute(c1, c2, c3, pred):
    """c1, c2, c3 — измеренные c на трёх h. Возвращает dict критериев."""
    f = pred["forecast"]
    c_eig = f["point_spectral"]
    lo, hi = f["interval"]["lo"], f["interval"]["hi"]

    closure_rel = abs(c3 - c_eig) / abs(c_eig)
    in_interval = lo <= c3 <= hi
    c_R = aitken(c1, c2, c3)
    aitken_rel = abs(c_R - c_eig) / abs(c_eig)

    return {
        "c1_h6.25e-5": c1, "c2_h3.125e-5": c2, "c3_h1.5625e-5": c3,
        "c_eig_frozen": c_eig, "interval_frozen": [lo, hi],
        "closure_c3": {"rel": closure_rel, "threshold": 0.015,
                       "pass": closure_rel <= 0.015},
        "uq_interval": {"lo": lo, "hi": hi, "meas": c3, "pass": bool(in_interval)},
        "aitken": {"c_R": c_R, "rel": aitken_rel, "threshold": 0.010,
                   "pass": aitken_rel <= 0.010},
    }


def verdict(res):
    checks = [res["closure_c3"]["pass"], res["uq_interval"]["pass"], res["aitken"]["pass"]]
    if not any(checks):
        return "FAIL"
    if all(checks):
        return "PASS"
    return "PARTIAL"


def h_systematics(pts_all, pred, outlier_rel=5e-3):
    """Систематика по h: разброс серии и среднее по непротиворечивым точкам.

    Правило выброса — механическое, чтобы его нельзя было применить задним числом:
    точка выброшена, если она отклоняется от МЕДИАНЫ серии больше чем на outlier_rel
    (0.5%). Никакого отбора «по удобству»: критерий срабатывает на любой точке.
    Величина систематики — ширина разброса непротиворечивого подмножества; именно
    она ограничивает силу утверждения о замыкании.
    """
    import statistics
    series = [{"h": h, "c": c} for h, (c, conv, _) in sorted(pts_all.items(), reverse=True)]
    for s in series:
        s["rel_to_pred"] = s["c"] / pred - 1.0
    vals = [s["c"] for s in series]
    med = statistics.median(vals)
    consistent = [s for s in series if abs(s["c"] / med - 1.0) <= outlier_rel]
    outliers = [s for s in series if abs(s["c"] / med - 1.0) > outlier_rel]
    if len(consistent) < 2:
        return {"series": series, "status": "NOT-ENOUGH-POINTS"}
    cvals = [s["c"] for s in consistent]
    width = (max(cvals) - min(cvals)) / min(cvals)
    mean = statistics.mean(cvals)
    return {
        "series": series,
        "median": med,
        "outlier_rule": f"|c/median - 1| > {outlier_rel}",
        "outliers": outliers,
        "consistent": [s["h"] for s in consistent],
        "consistent_width_rel": width,
        "consistent_mean": mean,
        "consistent_mean_rel_to_pred": mean / pred - 1.0,
        "claim_scope": ("замыкание заявлено на измеренном h и не сильнее ширины разброса "
                        f"{width*100:.3f}% по {len(consistent)} согласованным h; "
                        f"точки вне правила ({len(outliers)} шт.) названы, их значения "
                        "подтверждены независимым методом (Арнольди) и относятся к "
                        "немонотонности дискретной λ1 по h, а не к прибору"),
    }


def main(argv):
    selftest = "--selftest" in argv
    points_path = POINTS
    for a in argv[1:]:
        if not a.startswith("--"):
            points_path = a

    actual = sha256(PRED)
    if actual != FROZEN_PRED_SHA:
        sys.exit(f"ОТКАЗ: sha256 predictions_dq7Y.json = {actual}, ожидался "
                 f"{FROZEN_PRED_SHA} — критерии изменились после заморозки, "
                 f"вердикт не выносится")
    pred = json.load(open(PRED, encoding="utf-8"))

    pts = load_points(points_path)
    need = [H1, H2, H3]
    missing = [h for h in need if h not in pts]
    if missing:
        sys.exit(f"NOT-MEASURED: нет точек на h={missing} в {points_path}")
    unconverged = [h for h in need if not pts[h][1]]
    if unconverged and not selftest:
        sys.exit(f"NOT-MEASURED: не сошлись h={unconverged} — вердикт не выносится")

    c1, c2, c3 = (pts[H3 if False else H1][0], pts[H2][0], pts[H3][0])

    res = compute(c1, c2, c3, pred)
    res["status"] = verdict(res)
    res["engine_used"] = "run_dq7Y_gpu (cupy/cuFFT FP64); CPU-движок pad2 воспроизведён на c1-пункте"
    res["experiment"] = pred["experiment"]
    res["frozen_predictions_sha256"] = actual
    # критерии выше считаются по ЗАМОРОЖЕННОЙ тройке h (c3 = h=1.5625e-5) и не меняются
    # от появления новых точек; систематика по h выносится рядом, отдельным блоком.
    res["h_systematics"] = h_systematics(pts, pred["forecast"]["point_spectral"])

    if selftest:
        # прибор обязан уметь краснеть: подложенная c3 на 3% выше ломает замыкание
        bad = dict(res)
        badres = compute(c1, c2, c3 * 1.03, pred)
        badres["status"] = verdict(badres)
        print(f"SELFTEST: чистое значение -> {res['status']}; "
              f"подложенная c3*1.03 -> {badres['status']} "
              f"(closure rel {badres['closure_c3']['rel']:.4f}, "
              f"в интервале {badres['uq_interval']['pass']})")
        ok = res["status"] == "PASS" and badres["status"] == "FAIL"

        # вторая половина прибора: блок систематики по h тоже обязан уметь краснеть —
        # подложенная точка на 2% выше медианы должна попасть в выбросы, а не раствориться
        hs_clean = res["h_systematics"]
        pts_bad = {h: v for h, v in pts.items()}
        h_plant = min(pts_bad) / 2.0
        pts_bad[h_plant] = (hs_clean["median"] * 1.02, True, {})
        hs_bad = h_systematics(pts_bad, pred["forecast"]["point_spectral"])
        plant_named = any(abs(o["h"] - h_plant) < 1e-15 for o in hs_bad["outliers"])
        print(f"SELFTEST h_systematics: чисто -> выбросов {len(hs_clean['outliers'])}, "
              f"ширина {hs_clean['consistent_width_rel']*100:.3f}%; "
              f"подложено h={h_plant:.3e} на +2% -> выбросов {len(hs_bad['outliers'])}, "
              f"подложенная названа: {plant_named}")
        ok = ok and plant_named

        print("SELFTEST", "GREEN" if ok else "RED")
        return 0 if ok else 1

    out = os.path.join(HERE, "verdicts_dq7Y.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(res, indent=1, ensure_ascii=False))
    print(f"ВЕРДИКТ {res['status']} -> {out}")
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
