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
POINTS = "/root/exper-work/dq7Y-gpu/dq7Y_gpu_pilot.jsonl"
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
