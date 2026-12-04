#!/usr/bin/env python3
"""MATH-TC data gate: is `I(CAP,g) = C(CAP,g)*(0.98+g)^2 = kappa*CAP` falsifiable?

## Что проверяется

Заявленный закон (`docs/migrations/MIG-MATH-TC-data-gate.md`, §2) утверждает, что
величина `I = C*(0.98+g)^2` ПРОПОРЦИОНАЛЬНА горизонту `CAP` с одним и тем же
`kappa`. Здесь он сводится к команде, которую можно провалить:

    ratio = C(CAP,g) * (0.98 + g)^2 / CAP        -- обязан быть постоянным

Постоянство проверяется ОТДЕЛЬНО вдоль двух осей: вдоль `CAP` (при `g = 0.4`) и
вдоль `g` (при `CAP = 400`). Закон может выжить по одной оси и умереть по другой,
поэтому один общий вердикт по всем строкам скрыл бы половину ответа.

## Откуда числа (руками не набрано ни одного)

`C` берётся из ЗАМОРОЖЕННЫХ предсказаний двух принятых прогонов, поле `C`
квадратичного фита `lnP = A - B*p - C*p^2` на окне `p в [0.10, 0.15]`:

* ось `g`, `CAP = 400`  — `DQ7L/predictions_dq7l.json`, ключи `quad_gb02/04/08`;
* ось `CAP`, `g = 0.4`  — `DQ7M/predictions_dq7m.json`, ключ `law_fits.cap{200,400,800}`.

Таблица живёт в JSON, а не в прозе, поэтому извлекается машинно. Полной сетки
3x3 НЕТ: существует 5 ячеек из 9, отсутствующие перечисляются в выводе.

`C` — это НЕ измерение: `lab/workcells/experiments/results/DQ7L/theory_dq7l.py`
считает `C` фитом по плотной ТЕОРЕТИЧЕСКОЙ кривой (`survive_exact`), без сидов.
Поэтому у `C` нет статистической ошибки по сидам, и `checks/mde.py` (число плеч
под эффект Δ при разбросе σ) здесь НЕ применим — см. `mde_note()`.

## Происхождение 0.98

`0.98` не фит по проверяемым строкам, а константа механики:
`laws/Medium/ShockShape.lean` объявляет `def baseB (gb) := 0.98 + gb` с
комментарием `B = 1 + gb - LAM_B (run_f dq7e2, LAM_B = 0.02)`. Проверка парсит
Lean и требует `0.98 = 1 - LAM_B`. Отдельно печатается, насколько данные вообще
СПОСОБНЫ отличить объявленные 0.98 от подогнанного свободного сдвига — если
интервал неразличимости широкий, «derived» здесь означает «объявлено», а не
«проверено данными».

## MDE

`MDE` строки = `maxrel` из того же JSON: максимальное относительное расхождение
квадратичного анзаца с теоретической кривой на окне фита. Для пары строк
`MDE = maxrel_i + maxrel_j` (сумма, то есть в пользу закона). Дрейф оси
считается как `(max-min)/mean` по её строкам и сравнивается с `MDE` пары крайних
строк. Дрейф меньше `MDE` провалом НЕ объявляется (`--selftest`, проба P4).

## Вердикт одной строкой

    VERDICT LAW_HOLDS|LAW_FAILS_ALONG_G|LAW_FAILS_ALONG_CAP|INSUFFICIENT_DATA ...

Коды возврата: 0 — закон держится; 1 — опровергнут (названа ось); 2 — данных не
хватает; 4 — прибор не доверяет входу (не воспроизводится фит, разошёлся sha256,
пропал документ моста). 4 отделён от 1 намеренно: «закон неверен» и «числа не те»
— разные утверждения.

## Запуск

    python3 checks/tail_cap_validate.py              # вердикт по принятым данным
    python3 checks/tail_cap_validate.py --selftest   # 6 проб, гейт прибора (preflight)
    python3 checks/tail_cap_validate.py --json       # то же машинно
    python3 checks/tail_cap_validate.py --data-root DIR   # копия данных (посадка дефекта)

`--data-root` отключает проверки происхождения (sha256, воспроизводимость фита):
они осмысленны только для канонического пути, а копия на то и копия. Отключение
печатается явно, чтобы его нельзя было принять за проверку.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DQ7L_REL = "lab/workcells/experiments/results/DQ7L/predictions_dq7l.json"
DQ7M_REL = "lab/workcells/experiments/results/DQ7M/predictions_dq7m.json"
DQ7L_THEORY_REL = "lab/workcells/experiments/results/DQ7L/theory_dq7l.py"
SHOCKSHAPE_REL = "laws/Medium/ShockShape.lean"
BRIDGE_DOC_REL = "docs/migrations/MIG-MATH-TC-data-gate.md"
PREREG_REL = "docs/prereg/MATH-TC-kappa-frozen.md"

#: Оси и их точки. Полная сетка — декартово произведение, для отчёта о покрытии.
CAPS = (200, 400, 800)
GS = (0.2, 0.4, 0.8)
#: Горизонт оси g: предсказания DQ7L заморожены при CAP = 400.
CAP_OF_G_AXIS = 400
#: Шумовой параметр оси CAP: предсказания DQ7M заморожены при g = 0.4.
G_OF_CAP_AXIS = 0.4

VERDICT_HOLDS = "LAW_HOLDS"
VERDICT_G = "LAW_FAILS_ALONG_G"
VERDICT_CAP = "LAW_FAILS_ALONG_CAP"
VERDICT_INSUFFICIENT = "INSUFFICIENT_DATA"

RC_HOLDS = 0
RC_FAILS = 1
RC_INSUFFICIENT = 2
RC_DISTRUST = 4

#: Окно фита квадратичного закона; перечитывается из данных, здесь только запасное.
FIT_WINDOW_FALLBACK = (0.10, 0.15)


# --------------------------------------------------------------------------- #
# данные
# --------------------------------------------------------------------------- #
def _read_json(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _sha256_file(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _sha256_text(txt: str) -> str:
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()


def canonical_json(obj) -> str:
    """Канонический вид для хеша: сортировка ключей, без пробелов, utf-8 как есть."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def load_rows(data_root: str) -> tuple[list[dict], dict, list[str]]:
    """Строки обеих осей + метаданные. Ошибки — списком, не исключением."""
    problems: list[str] = []
    rows: list[dict] = []
    meta: dict = {"window": None, "sources": {}}

    p_l = os.path.join(data_root, DQ7L_REL)
    p_m = os.path.join(data_root, DQ7M_REL)

    d7l = d7m = None
    try:
        d7l = _read_json(p_l)
        meta["sources"]["DQ7L"] = p_l
    except (OSError, json.JSONDecodeError) as exc:
        problems.append("нет или не читается %s: %s" % (DQ7L_REL, exc))
    try:
        d7m = _read_json(p_m)
        meta["sources"]["DQ7M"] = p_m
    except (OSError, json.JSONDecodeError) as exc:
        problems.append("нет или не читается %s: %s" % (DQ7M_REL, exc))

    if d7l is not None:
        for g, key in zip(GS, ("quad_gb02", "quad_gb04", "quad_gb08")):
            fit = d7l.get(key)
            if not isinstance(fit, dict) or "C" not in fit:
                problems.append("в DQ7L нет поля %s.C" % key)
                continue
            rows.append(dict(
                axis="g", cap=CAP_OF_G_AXIS, g=g, C=float(fit["C"]),
                maxrel=float(fit.get("maxrel_fit", float("nan"))),
                label="DQ7L.%s(gb=%.1f)" % (key, g), fit=fit,
            ))
            if meta["window"] is None and "fit_range" in fit:
                meta["window"] = tuple(float(x) for x in fit["fit_range"])
        meta["dense_theory"] = d7l.get("dense_theory") or {}

    if d7m is not None:
        fits = d7m.get("law_fits") or {}
        for cap in CAPS:
            fit = fits.get("cap%d" % cap)
            if not isinstance(fit, dict) or "C" not in fit:
                problems.append("в DQ7M нет поля law_fits.cap%d.C" % cap)
                continue
            rows.append(dict(
                axis="cap", cap=cap, g=G_OF_CAP_AXIS, C=float(fit["C"]),
                maxrel=float(fit.get("maxrel", float("nan"))),
                label="DQ7M.law_fits.cap%d" % cap, fit=fit,
            ))

    if meta["window"] is None:
        meta["window"] = FIT_WINDOW_FALLBACK
    return rows, meta, problems


def coverage(rows: list[dict]) -> tuple[list[str], list[str]]:
    """Покрытие полной сетки CAP x g: что есть, чего нет."""
    have = {(r["cap"], round(r["g"], 10)) for r in rows}
    present, missing = [], []
    for cap in CAPS:
        for g in GS:
            cell = "CAP=%d,g=%.1f" % (cap, g)
            (present if (cap, round(g, 10)) in have else missing).append(cell)
    return present, missing


# --------------------------------------------------------------------------- #
# происхождение 0.98
# --------------------------------------------------------------------------- #
def base_origin(data_root: str) -> dict:
    """Читает 0.98 из Lean и сверяет с LAM_B, объявленным там же в комментарии."""
    path = os.path.join(data_root, SHOCKSHAPE_REL)
    out = dict(base=None, lam_b=None, origin="UNKNOWN", source=SHOCKSHAPE_REL, note="")
    try:
        src = open(path, encoding="utf-8").read()
    except OSError as exc:
        out["note"] = "нет %s: %s" % (SHOCKSHAPE_REL, exc)
        return out

    mdef = re.search(r"def\s+baseB\s*\(gb\s*:\s*ℝ\)\s*:\s*ℝ\s*:=\s*([0-9.]+)\s*\+\s*gb", src)
    mlam = re.search(r"LAM_B\s*=\s*([0-9.]+)", src)
    if mdef:
        out["base"] = float(mdef.group(1))
    if mlam:
        out["lam_b"] = float(mlam.group(1))

    if out["base"] is None:
        out["note"] = "определение baseB не найдено в %s" % SHOCKSHAPE_REL
        return out
    if out["lam_b"] is None:
        out["origin"] = "DERIVED_NO_CONST"
        out["note"] = "0.98 объявлено, но LAM_B в комментарии не найден"
        return out
    derived = 1.0 - out["lam_b"]
    if abs(out["base"] - derived) <= 1e-12:
        out["origin"] = "DERIVED"
        out["note"] = ("0.98 = 1 - LAM_B, LAM_B = %.3f — константа механики run_f, "
                       "не фит по проверяемым строкам" % out["lam_b"])
    else:
        out["origin"] = "FITTED_OR_UNEXPLAINED"
        out["note"] = ("0.98 != 1 - LAM_B (1 - %.3f = %.6f): происхождение не выведено"
                       % (out["lam_b"], derived))
    return out


# --------------------------------------------------------------------------- #
# фит: своя наименьшая квадратов, чтобы сверить с замороженными C
# --------------------------------------------------------------------------- #
def quad_fit(rows: list[tuple[float, float]]) -> tuple[list[float], float]:
    """lnP = a0 - a1*p - a2*p^2 через нормальные уравнения 3x3. Без numpy."""
    A = [[0.0] * 3 for _ in range(3)]
    b = [0.0] * 3
    for p, P in rows:
        v = (1.0, -p, -p * p)
        y = math.log(P)
        for i in range(3):
            b[i] += v[i] * y
            for j in range(3):
                A[i][j] += v[i] * v[j]
    M = [A[i][:] + [b[i]] for i in range(3)]
    for c in range(3):
        piv = max(range(c, 3), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        if abs(M[c][c]) < 1e-18:
            raise ValueError("вырожденная система")
        for r in range(3):
            if r != c:
                f = M[r][c] / M[c][c]
                for k in range(c, 4):
                    M[r][k] -= f * M[c][k]
    coef = [M[i][3] / M[i][i] for i in range(3)]
    maxrel = max(abs(math.exp(coef[0] - coef[1] * p - coef[2] * p * p) / P - 1) for p, P in rows)
    return coef, maxrel


def _grid_rows(dense: list, lo: float, hi: float) -> list[tuple[float, float]]:
    return [(float(p), float(P)) for p, P in dense if lo - 1e-9 <= float(p) <= hi + 1e-9]


def integrity(rows: list[dict], meta: dict, data_root: str) -> list[str]:
    """Сверка: замороженный C обязан быть фитом своей же плотной кривой."""
    bad: list[str] = []
    dense = meta.get("dense_theory") or {}
    lo, hi = meta["window"]
    for r in rows:
        if r["axis"] != "g":
            continue
        key = "gb%.2d" % int(round(r["g"] * 10))
        grid = dense.get(key)
        if not grid:
            bad.append("INTEGRITY нет dense_theory.%s для %s" % (key, r["label"]))
            continue
        pts = _grid_rows(grid, lo, hi)
        if len(pts) < 4:
            bad.append("INTEGRITY в окне [%.3f,%.3f] всего %d точек для %s"
                       % (lo, hi, len(pts), r["label"]))
            continue
        coef, _ = quad_fit(pts)
        dev = abs(coef[2] - r["C"]) / r["C"]
        if dev > 1e-3:
            bad.append("INTEGRITY C в %s = %.9f, а фит его же кривой даёт %.9f (расхождение %.3f%%)"
                       % (r["label"], r["C"], coef[2], 100 * dev))
    return bad


def provenance(data_root: str) -> tuple[list[str], dict]:
    """sha256 замороженных предсказаний против объявленных в репозитории."""
    bad: list[str] = []
    got: dict = {}
    p_l = os.path.join(data_root, DQ7L_REL)
    p_m = os.path.join(data_root, DQ7M_REL)
    try:
        src = open(os.path.join(data_root, DQ7L_THEORY_REL), encoding="utf-8").read()
        decl = re.search(r"sha256\s+([0-9a-f]{64})", src)
        actual = _sha256_file(p_l)
        got["DQ7L"] = actual
        if not decl:
            bad.append("PROVENANCE theory_dq7l.py не объявляет sha256 предсказаний")
        elif decl.group(1) != actual:
            bad.append("PROVENANCE sha256 DQ7L %s != объявленного в theory_dq7l.py %s"
                       % (actual[:16], decl.group(1)[:16]))
    except OSError as exc:
        bad.append("PROVENANCE нет %s: %s" % (DQ7L_THEORY_REL, exc))

    # sha256 DQ7M объявлен в документе моста и в prereg; проверяем по документу моста.
    try:
        doc = open(os.path.join(data_root, BRIDGE_DOC_REL), encoding="utf-8").read()
        m = re.search(r"DQ7M_SHA256\s*=\s*([0-9a-f]{64})", doc)
        actual = _sha256_file(p_m)
        got["DQ7M"] = actual
        if not m:
            bad.append("PROVENANCE в %s нет строки DQ7M_SHA256=<hex>" % BRIDGE_DOC_REL)
        elif m.group(1) != actual:
            bad.append("PROVENANCE sha256 DQ7M %s != объявленного %s"
                       % (actual[:16], m.group(1)[:16]))
    except OSError as exc:
        bad.append("PROVENANCE нет %s: %s" % (BRIDGE_DOC_REL, exc))
    return bad, got


# --------------------------------------------------------------------------- #
# мост параметров и сам collapse-тест
# --------------------------------------------------------------------------- #
def bridge(base: float, meta: dict) -> dict:
    """Мост: что именно означает каждая величина и где композиция заявлена."""
    lo, hi = meta["window"]
    return {
        "law": "I(CAP,g) = C(CAP,g)*(0.98+g)^2 = kappa*CAP",
        "g": ("gb — шумовой параметр механики удара (ShockShape: p = m*gb, шум шага "
              "p*sqrt2/(0.98+gb)); в DQ7L это ОСЬ фита, в DQ7M он ЗАМОРОЖЕН на 0.4"),
        "CAP": ("CAP — горизонт: число шагов вымирания (CapScale.horSurv вносит CAP "
                "МНОЖИТЕЛЕМ внутрь экспоненты); в DQ7M это ОСЬ фита, в DQ7L он "
                "ЗАМОРОЖЕН на 400"),
        "base": base,
        "base_meaning": "0.98 = 1 - LAM_B — база дрейфа, а НЕ коэффициент B закона хвоста",
        "two_B_warning": ("B фита (%s) и база дрейфа (%.3f) — разные величины: "
                          "TailCapComposition.cb2_tailbase_breaks записывает, что "
                          "инвариант 430 считается именно с базой дрейфа"
                          % ("6.120862 при CAP=400", 0.98 + G_OF_CAP_AXIS)),
        "fit_window": [lo, hi],
        "interval": ("p in [%.2f, %.2f] — единственное окно, где определены C; "
                     "вне него C не существует, поэтому экстраполяция на другие "
                     "горизонты вне {200,400,800} не проверяема" % (lo, hi)),
        "axes": {"cap": "CAP in %s при g=%.1f" % (list(CAPS), G_OF_CAP_AXIS),
                 "g": "g in %s при CAP=%d" % (list(GS), CAP_OF_G_AXIS)},
    }


def ratio_of(row: dict, base: float) -> float:
    return row["C"] * (base + row["g"]) ** 2 / row["cap"]


def axis_test(rows: list[dict], axis: str, base: float) -> dict:
    sub = sorted([r for r in rows if r["axis"] == axis], key=lambda r: r["cap"] if axis == "cap" else r["g"])
    if len(sub) < 2:
        return dict(axis=axis, n=len(sub), ok=False,
                    verdict=VERDICT_INSUFFICIENT,
                    why="на оси %s меньше двух строк (%d) — дрейф не измерить" % (axis, len(sub)))
    vals = [ratio_of(r, base) for r in sub]
    mean = sum(vals) / len(vals)
    lo_i = min(range(len(vals)), key=lambda i: vals[i])
    hi_i = max(range(len(vals)), key=lambda i: vals[i])
    drift = (vals[hi_i] - vals[lo_i]) / mean
    mde = abs(sub[lo_i]["maxrel"]) + abs(sub[hi_i]["maxrel"])
    fails = drift > mde
    return dict(
        axis=axis, n=len(sub), ok=True,
        rows=[dict(label=r["label"], cap=r["cap"], g=r["g"], C=r["C"],
                   maxrel=r["maxrel"], ratio=v) for r, v in zip(sub, vals)],
        mean=mean, drift=drift, mde=mde, fails=fails,
        lo=sub[lo_i]["label"], hi=sub[hi_i]["label"],
        verdict=(VERDICT_G if axis == "g" else VERDICT_CAP) if fails else VERDICT_HOLDS,
    )


def b_sensitivity(rows: list[dict]) -> dict:
    """Насколько данные вообще способны отличить объявленные 0.98 от подогнанного сдвига."""
    gs = sorted([r for r in rows if r["axis"] == "g"], key=lambda r: r["g"])
    if len(gs) < 3:
        return dict(ok=False)
    mde = abs(gs[0]["maxrel"]) + abs(gs[-1]["maxrel"])

    def drift_at(b: float) -> float:
        v = [r["C"] * (b + r["g"]) ** 2 / CAP_OF_G_AXIS for r in gs]
        m = sum(v) / len(v)
        return (max(v) - min(v)) / m

    grid = [0.70 + 0.0005 * i for i in range(1201)]
    scored = [(drift_at(b), b) for b in grid]
    best_drift, best_b = min(scored)
    inside = [b for d, b in scored if d <= mde]
    return dict(
        ok=True, mde=mde, b_opt=best_b, drift_opt=best_drift,
        drift_declared=drift_at(0.98),
        band=[min(inside), max(inside)] if inside else None,
        band_width=(max(inside) - min(inside)) if inside else 0.0,
        distinguishable=bool(inside) and not (min(inside) <= 0.98 <= max(inside)),
    )


def window_jackknife(rows: list[dict], meta: dict) -> dict:
    """Устойчивость коллапса к сдвигу окна фита внутри шага сетки (ось g)."""
    dense = meta.get("dense_theory") or {}
    let = [r for r in rows if r["axis"] == "g"]
    if len(let) < 3 or not dense:
        return dict(ok=False)
    lo, hi = meta["window"]
    shifts = [(-0.005, 0.0), (0.005, 0.0), (0.0, -0.005), (0.0, 0.005), (-0.005, -0.005), (0.005, 0.005)]
    out = []
    for dlo, dhi in shifts:
        wlo, whi = round(lo + dlo, 6), round(hi + dhi, 6)
        cs = []
        for r in let:
            grid = dense.get("gb%.2d" % int(round(r["g"] * 10)))
            pts = _grid_rows(grid or [], wlo, whi)
            if len(pts) < 4:
                cs = []
                break
            coef, _ = quad_fit(pts)
            cs.append(r["C"] * 0.0 + coef[2])  # C из сдвинутого окна
        if not cs:
            continue
        vals = [c * (0.98 + r["g"]) ** 2 / CAP_OF_G_AXIS for c, r in zip(cs, let)]
        m = sum(vals) / len(vals)
        out.append(dict(window=[wlo, whi], drift=(max(vals) - min(vals)) / m))
    if not out:
        return dict(ok=False)
    return dict(ok=True, cases=out, worst=max(c["drift"] for c in out))


def mde_note() -> str:
    return ("MDE строки = maxrel (макс. относительное расхождение анзаца с кривой на окне фита); "
            "для пары maxrel_i + maxrel_j. checks/mde.py не применим: он считает число плеч под "
            "эффект Δ при разбросе σ между сидами, а C здесь — фит по детерминированной "
            "теоретической кривой, сидов у него нет")


# --------------------------------------------------------------------------- #
# предрегистрация: замороженный kappa и предсказание held-out
# --------------------------------------------------------------------------- #
def heldout(rows: list[dict], base: float, data_root: str) -> dict:
    """kappa считается по оси g, предсказание заморожено и проверяется по хешу."""
    out: dict = dict(ok=False)
    path = os.path.join(data_root, PREREG_REL)
    try:
        doc = open(path, encoding="utf-8").read()
    except OSError as exc:
        out["error"] = "нет %s: %s" % (PREREG_REL, exc)
        return out

    m = re.search(r"```json\s*\n(.*?)```", doc, re.S)
    if not m:
        out["error"] = "в %s нет блока ```json" % PREREG_REL
        return out
    try:
        frozen = json.loads(m.group(1))
    except json.JSONDecodeError as exc:
        out["error"] = "блок json в %s не читается: %s" % (PREREG_REL, exc)
        return out

    declared = frozen.pop("sha256", None)
    actual = _sha256_text(canonical_json(frozen))
    out["sha256_ok"] = (declared == actual)
    out["sha256"] = actual
    if not out["sha256_ok"]:
        out["error"] = ("sha256 замороженного предсказания = %s, объявлено %s: "
                        "блок правили после заморозки" % (actual[:16], str(declared)[:16]))
        return out

    # kappa обязан пересчитываться из подмножества фита, а не быть вписанным числом
    fit_axis = frozen.get("fitting_axis")
    gs = [r for r in rows if r["axis"] == fit_axis]
    if len(gs) < 2:
        out["error"] = "подмножество фита (%s) пусто или мало" % fit_axis
        return out
    kappa_re = sum(ratio_of(r, base) for r in gs) / len(gs)
    out["kappa_recomputed"] = kappa_re
    out["kappa_frozen"] = frozen.get("kappa")
    out["kappa_ok"] = abs(kappa_re - float(frozen.get("kappa", 0.0))) <= 1e-9
    if not out["kappa_ok"]:
        out["error"] = ("kappa в prereg = %.12f, а по строкам оси %s = %.12f"
                        % (float(frozen.get("kappa", 0.0)), fit_axis, kappa_re))
        return out

    checks = []
    for cap_s, pred in sorted((frozen.get("predictions") or {}).items(), key=lambda kv: int(kv[0])):
        cap = int(cap_s)
        act = [r for r in rows if r["axis"] == "cap" and r["cap"] == cap]
        if not act:
            checks.append(dict(cap=cap, measured=False))
            continue
        r = act[0]
        act_ratio = ratio_of(r, base)
        pred_ratio = float(pred["I_over_CAP"])
        mde = abs(r["maxrel"]) + abs(pred["mde_from_row_maxrel"])
        checks.append(dict(
            cap=cap, measured=True, predicted=pred_ratio, actual=act_ratio,
            rel_err=(act_ratio - pred_ratio) / pred_ratio, mde=mde,
            within_mde=abs(act_ratio - pred_ratio) / pred_ratio <= mde,
        ))
    out["ok"] = True
    out["held_out"] = checks
    out["held_out_all_within_mde"] = all(c.get("within_mde", True) for c in checks)
    return out


# --------------------------------------------------------------------------- #
# вердикт
# --------------------------------------------------------------------------- #
def evaluate(data_root: str, check_provenance: bool = True) -> dict:
    rows, meta, problems = load_rows(data_root)
    present, missing = coverage(rows)
    # Механика (ShockShape) и документ моста принадлежат репозиторию, а не копии
    # данных: при --data-root они читаются из канонического дерева.
    origin_root = data_root if check_provenance else REPO
    base_info = base_origin(origin_root)
    base = base_info["base"] if base_info["base"] is not None else 0.98

    distrust: list[str] = list(problems)
    hashes: dict = {}
    if check_provenance:
        prov_bad, hashes = provenance(data_root)
        distrust += prov_bad
        distrust += integrity(rows, meta, data_root)
        if not os.path.exists(os.path.join(data_root, BRIDGE_DOC_REL)):
            distrust.append("BRIDGE нет документа моста %s" % BRIDGE_DOC_REL)

    t_cap = axis_test(rows, "cap", base)
    t_g = axis_test(rows, "g", base)

    if not t_cap["ok"] or not t_g["ok"]:
        verdict = VERDICT_INSUFFICIENT
        why = "; ".join(x["why"] for x in (t_cap, t_g) if not x.get("ok"))
    elif distrust:
        verdict = VERDICT_INSUFFICIENT
        why = "вход не воспроизводится: " + "; ".join(distrust[:3])
    else:
        why = ""
        fails = [t for t in (t_g, t_cap) if t["fails"]]
        if not fails:
            verdict = VERDICT_HOLDS
        else:
            # если провалились обе оси, называем ту, где дрейф превышает MDE сильнее
            worst = max(fails, key=lambda t: t["drift"] / t["mde"] if t["mde"] > 0 else float("inf"))
            verdict = worst["verdict"]

    if verdict in (VERDICT_G, VERDICT_CAP):
        rc = RC_FAILS
    elif verdict == VERDICT_HOLDS:
        rc = RC_HOLDS
    else:
        rc = RC_DISTRUST if distrust else RC_INSUFFICIENT

    return dict(
        verdict=verdict, rc=rc, why=why,
        rows=rows, meta=meta, base=base, base_info=base_info,
        bridge=bridge(base, meta),
        cap=t_cap, g=t_g,
        present=present, missing=missing,
        distrust=distrust, hashes=hashes,
        b_sens=b_sensitivity(rows),
        jack=window_jackknife(rows, meta),
        heldout=(heldout(rows, base, data_root) if check_provenance else
                 dict(ok=False, error=("копия данных (--data-root): замороженное "
                                       "предсказание проверяется только на каноническом пути"))),
        mde_note=mde_note(),
        data_root=data_root, provenance_checked=check_provenance,
    )


def verdict_line(res: dict) -> str:
    parts = [res["verdict"]]
    for t in (res["cap"], res["g"]):
        if t.get("ok"):
            parts.append("%s: drift %.4f%% vs MDE %.4f%% -> %s"
                         % (t["axis"], 100 * t["drift"], 100 * t["mde"],
                            "FAIL" if t["fails"] else "holds"))
        else:
            parts.append("%s: n=%d (нет строк)" % (t["axis"], t["n"]))
    parts.append("coverage %d/9" % len(res["present"]))
    parts.append("base=%.3f %s" % (res["base"], res["base_info"]["origin"]))
    return "VERDICT " + " | ".join(parts)


def report(res: dict) -> None:
    print("== MATH-TC data gate: I(CAP,g) = C*(0.98+g)^2 = kappa*CAP ==")
    print()
    print("-- мост параметров --")
    for k in ("law", "g", "CAP", "base", "base_meaning", "two_B_warning", "fit_window", "interval"):
        print("  %-13s %s" % (k + ":", res["bridge"][k]))
    for k, v in res["bridge"]["axes"].items():
        print("  ось %-9s %s" % (k + ":", v))
    print()
    print("-- строки (из замороженных предсказаний, не набраны руками) --")
    print("  %-26s %6s %5s %14s %10s %12s"
          % ("источник", "CAP", "g", "C", "maxrel", "I/CAP"))
    for r in sorted(res["rows"], key=lambda r: (r["axis"], r["cap"], r["g"])):
        ratio = ratio_of(r, res["base"])
        print("  %-26s %6d %5.1f %14.6f %10.6f %12.6f"
              % (r["label"], r["cap"], r["g"], r["C"], r["maxrel"], ratio))
    print("  покрытие полной сетки 3x3: есть %d из 9" % len(res["present"]))
    if res["missing"]:
        print("  ОТСУТСТВУЮТ (данных нет, не выдуманы): %s" % ", ".join(res["missing"]))
    print()
    print("-- collapse по осям (порознь: закон может выжить на одной и умереть на другой) --")
    for t in (res["cap"], res["g"]):
        if not t.get("ok"):
            print("  ось %-3s НЕ ИЗМЕРИМА: %s" % (t["axis"], t["why"]))
            continue
        print("  ось %-3s n=%d  drift=(max-min)/mean=%.4f%%  MDE=%s=%.4f%%  -> %s"
              % (t["axis"], t["n"], 100 * t["drift"],
                 "maxrel_lo+maxrel_hi", 100 * t["mde"],
                 "ПРОВАЛ" if t["fails"] else "держится"))
        print("        крайние строки: %s (%.6f) vs %s (%.6f)"
              % (t["lo"], min(r["ratio"] for r in t["rows"]), t["hi"],
                 max(r["ratio"] for r in t["rows"])))
    print()
    print("-- происхождение 0.98 --")
    bi = res["base_info"]
    print("  0.98 = %.3f, LAM_B = %s, происхождение: %s"
          % (bi["base"] if bi["base"] is not None else float("nan"),
             bi["lam_b"], bi["origin"]))
    print("  %s" % bi["note"])
    bs = res["b_sens"]
    if bs.get("ok"):
        print("  данные различают сдвиг базы лишь до: b_opt=%.4f (drift %.4f%%), "
              "полоса при drift<=MDE: %s"
              % (bs["b_opt"], 100 * bs["drift_opt"],
                 ("[%.4f, %.4f], ширина %.4f" % (bs["band"][0], bs["band"][1], bs["band_width"]))
                 if bs["band"] else "нет"))
        if not bs["distinguishable"] and bs["band"] and bs["band"][0] <= 0.98 <= bs["band"][1]:
            print("  ВЫВОД: 0.98 не отличимо данными от подогнанного сдвига — "
                  "«derived» здесь объявлено, а не проверено таблицей")
    print()
    jk = res["jack"]
    if jk.get("ok"):
        print("-- честность к окну фита (ось g): сдвиг окна на полшага --")
        for c in jk["cases"]:
            print("  окно [%.3f,%.3f] -> drift %.4f%%" % (c["window"][0], c["window"][1], 100 * c["drift"]))
        print("  худший дрейф %.4f%% против объявленного окна %.4f%%"
              % (100 * jk["worst"], 100 * res["g"]["drift"]))
    print()
    ho = res["heldout"]
    print("-- предрегистрация: kappa по оси g, held-out по оси CAP --")
    if not ho.get("ok"):
        print("  НЕ ПРОВЕРЕНО: %s" % ho.get("error"))
    else:
        print("  sha256 замороженного блока совпал: %s" % ho["sha256"][:16])
        print("  kappa_frozen=%.12f  kappa_пересчитан=%.12f" % (ho["kappa_frozen"], ho["kappa_recomputed"]))
        for c in ho["held_out"]:
            if not c.get("measured"):
                print("  CAP=%4d НЕ ИЗМЕРЕН (строки нет) — предсказание не проверено" % c["cap"])
                continue
            print("  CAP=%4d предсказано I/CAP=%.6f, факт %.6f, ошибка %+.4f%% "
                  "(MDE %.4f%%) -> %s"
                  % (c["cap"], c["predicted"], c["actual"], 100 * c["rel_err"],
                     100 * c["mde"], "в MDE" if c["within_mde"] else "ВНЕ MDE"))
    print()
    if res["distrust"]:
        print("-- прибор не доверяет входу --")
        for d in res["distrust"]:
            print("  %s" % d)
        print()
    print("MDE: %s" % res["mde_note"])
    print()
    print(verdict_line(res))
    if res["why"]:
        print("почему: %s" % res["why"])


# --------------------------------------------------------------------------- #
# посадки дефектов
# --------------------------------------------------------------------------- #
def _clone(res: dict) -> tuple[list[dict], dict]:
    rows = [dict(r) for r in res["rows"]]
    meta = {"window": res["meta"]["window"],
            "dense_theory": json.loads(json.dumps(res["meta"].get("dense_theory") or {}))}
    return rows, meta


def plant_cap_drift(res: dict, factor: float = 1.5, at_cap: int = 800) -> tuple[list[dict], dict]:
    """Дефект A: C на одном конце оси CAP умножен на 1.5 — дрейф только по CAP."""
    rows, meta = _clone(res)
    for r in rows:
        if r["axis"] == "cap" and r["cap"] == at_cap:
            r["C"] *= factor
    return rows, meta


def plant_g_drift(res: dict, factor: float = 1.5, at_g: float = 0.8) -> tuple[list[dict], dict]:
    """Дефект B: кривизна теоретической кривой на одном конце оси g умножена на 1.5.

    Правится ПЛОТНАЯ кривая (P *= exp(-(f-1)*C*p^2)), и C пересчитывается из неё.
    Иначе посадка ломала бы сверку «замороженный C = фит его же кривой» и ловилась
    бы не дрейфом, а расхождением, то есть не тем прибором.
    """
    rows, meta = _clone(res)
    dense = meta["dense_theory"]
    lo, hi = meta["window"]
    for r in rows:
        if r["axis"] == "g" and abs(r["g"] - at_g) < 1e-9:
            key = "gb%.2d" % int(round(r["g"] * 10))
            c_old = r["C"]
            grid = [[float(p), float(P) * math.exp(-(factor - 1.0) * c_old * float(p) ** 2)]
                    for p, P in dense[key]]
            dense[key] = grid
            coef, maxrel = quad_fit(_grid_rows(grid, lo, hi))
            r["fit"] = dict(r["fit"], A=coef[0], B=coef[1], C=coef[2], maxrel_fit=maxrel)
            r["C"] = coef[2]
            r["maxrel"] = maxrel
    return rows, meta


def plant_flat_plus_epsilon(res: dict, eps: float = 1e-3, at_cap: int = 800) -> tuple[list[dict], dict]:
    """Дефект C (контроль): ось CAP приведена к общему kappa, дрейф eps < MDE."""
    rows, meta = _clone(res)
    kappa = sum(ratio_of(r, 0.98) for r in rows if r["axis"] == "g") / 3
    for r in rows:
        if r["axis"] == "cap":
            r["C"] = kappa * r["cap"] / (0.98 + r["g"]) ** 2
    for r in rows:
        if r["axis"] == "cap" and r["cap"] == at_cap:
            r["C"] *= 1.0 + eps
    return rows, meta


def plant_integrity(res: dict) -> tuple[list[dict], dict]:
    """Дефект D: замороженный C подменён, плотная кривая — нет."""
    rows, meta = _clone(res)
    for r in rows:
        if r["axis"] == "g" and abs(r["g"] - 0.4) < 1e-9:
            r["C"] *= 1.02
    return rows, meta


def evaluate_synthetic(rows: list[dict], meta: dict, base: float, data_root: str,
                       extra_distrust: list[str] | None = None,
                       check_provenance: bool = True) -> dict:
    """Вердикт по подставленным строкам — тем же кодом, что и по настоящим."""
    present, missing = coverage(rows)
    distrust = list(extra_distrust or [])
    if check_provenance:
        distrust += integrity(rows, meta, REPO)

    t_cap = axis_test(rows, "cap", base)
    t_g = axis_test(rows, "g", base)
    if not t_cap["ok"] or not t_g["ok"]:
        verdict = VERDICT_INSUFFICIENT
        why = "; ".join(x["why"] for x in (t_cap, t_g) if not x.get("ok"))
    elif distrust:
        verdict = VERDICT_INSUFFICIENT
        why = "вход не воспроизводится: " + "; ".join(distrust[:3])
    else:
        why = ""
        fails = [t for t in (t_g, t_cap) if t["fails"]]
        if not fails:
            verdict = VERDICT_HOLDS
        else:
            worst = max(fails, key=lambda t: t["drift"] / t["mde"] if t["mde"] > 0 else float("inf"))
            verdict = worst["verdict"]
    rc = (RC_FAILS if verdict in (VERDICT_G, VERDICT_CAP)
          else RC_HOLDS if verdict == VERDICT_HOLDS
          else RC_DISTRUST if distrust else RC_INSUFFICIENT)
    return dict(verdict=verdict, rc=rc, why=why, cap=t_cap, g=t_g,
                present=present, missing=missing, distrust=distrust,
                base=base, rows=rows, meta=meta)


# --------------------------------------------------------------------------- #
# selftest: прибор обязан уметь краснеть на посаженном и молчать на малом
# --------------------------------------------------------------------------- #
def selftest() -> int:
    print("== tail_cap_validate selftest: умеет ли прибор краснеть ==")
    real = evaluate(REPO)
    base = real["base"]
    bad = 0
    total = 0

    def check(name: str, cond: bool, msg: str) -> None:
        nonlocal bad, total
        total += 1
        bad += not cond
        print("  %s %s" % ("ok  " if cond else "FAIL", name))
        if not cond:
            print("       %s" % msg)

    # P0: настоящие данные дают тот же вердикт, что и файловый прогон, и он не пуст
    check("P0 честный вердикт по принятым данным = %s (rc=%d)" % (real["verdict"], real["rc"]),
          real["verdict"] in (VERDICT_HOLDS, VERDICT_G, VERDICT_CAP),
          "вердикт по настоящим данным: %s (%s)" % (real["verdict"], real["why"]))
    check("P0b у настоящих данных есть обе оси по 3 строки",
          real["cap"].get("n") == 3 and real["g"].get("n") == 3,
          "cap n=%s g n=%s" % (real["cap"].get("n"), real["g"].get("n")))
    check("P0c sha256 замороженных предсказаний воспроизводятся (%s)"
          % ", ".join("%s=%s" % (k, v[:8]) for k, v in sorted(real["hashes"].items())),
          not real["distrust"] and bool(real["hashes"]),
          "недоверие ко входу: %s" % real["distrust"])

    # P1: дрейф x1.5 вдоль CAP -> назван CAP, ось g не тронута, rc != 0
    rows, meta = plant_cap_drift(real, 1.5)
    r1 = evaluate_synthetic(rows, meta, base, REPO)
    named = [t["axis"] for t in (r1["cap"], r1["g"]) if t["fails"]]
    check("P1 посадка x1.5 вдоль CAP -> %s, rc=%d, названа ось %s"
          % (r1["verdict"], r1["rc"], named),
          r1["verdict"] == VERDICT_CAP and r1["rc"] != 0 and named == ["cap"],
          "ожидалось LAW_FAILS_ALONG_CAP только по оси cap, получено %s (%s)"
          % (r1["verdict"], named))
    check("P1b дрейф по CAP вырос: %.2f%% против %.2f%% у настоящих данных"
          % (100 * r1["cap"]["drift"], 100 * real["cap"]["drift"]),
          r1["cap"]["drift"] > 10 * real["cap"]["drift"],
          "дрейф не вырос: %.4f%%" % (100 * r1["cap"]["drift"]))

    # P2: дрейф x1.5 вдоль g -> названа ось g (хотя CAP у настоящих данных тоже красный)
    rows, meta = plant_g_drift(real, 1.5)
    r2 = evaluate_synthetic(rows, meta, base, REPO)
    check("P2 посадка x1.5 вдоль g -> %s, rc=%d, сверка C с кривой проходит"
          % (r2["verdict"], r2["rc"]),
          r2["verdict"] == VERDICT_G and r2["rc"] != 0 and not r2["distrust"],
          "ожидалось LAW_FAILS_ALONG_G при чистой сверке, получено %s (недоверие %s)"
          % (r2["verdict"], r2["distrust"]))

    # P3: дрейф меньше MDE провалом НЕ называется
    rows, meta = plant_flat_plus_epsilon(real, 1e-3)
    r3 = evaluate_synthetic(rows, meta, base, REPO)
    check("P3 дрейф %.4f%% < MDE %.4f%% по CAP -> %s (не провал)"
          % (100 * r3["cap"]["drift"], 100 * r3["cap"]["mde"], r3["verdict"]),
          r3["verdict"] == VERDICT_HOLDS and r3["rc"] == 0,
          "малый дрейф объявлен провалом: %s rc=%d" % (r3["verdict"], r3["rc"]))
    # и наоборот: тот же eps, но вдвое больше MDE — уже провал? нет: 0.1% < MDE 0.48%
    rows, meta = plant_flat_plus_epsilon(real, 1e-2)
    r3b = evaluate_synthetic(rows, meta, base, REPO)
    check("P3b дрейф 1%% > MDE по CAP -> провал (порог работает в обе стороны)",
          r3b["cap"]["fails"] is True,
          "дрейф %.4f%% против MDE %.4f%% не назван провалом"
          % (100 * r3b["cap"]["drift"], 100 * r3b["cap"]["mde"]))

    # P4: пропала ось -> INSUFFICIENT_DATA, а не выдумка
    rows, meta = _clone(real)
    rows = [r for r in rows if r["axis"] != "cap"]
    r4 = evaluate_synthetic(rows, meta, base, REPO)
    check("P4 без строк оси CAP -> %s, rc=%d" % (r4["verdict"], r4["rc"]),
          r4["verdict"] == VERDICT_INSUFFICIENT and r4["rc"] == RC_INSUFFICIENT,
          "ожидалось INSUFFICIENT_DATA rc=2, получено %s rc=%d" % (r4["verdict"], r4["rc"]))

    # P5: C подменён, кривая нет -> прибор не доверяет входу (rc=4), а не молчит
    rows, meta = plant_integrity(real)
    r5 = evaluate_synthetic(rows, meta, base, REPO)
    check("P5 C подменён без кривой -> rc=%d и INTEGRITY поимённо" % r5["rc"],
          r5["rc"] == RC_DISTRUST and any("INTEGRITY" in d and "gb04" in d for d in r5["distrust"]),
          "ожидалось rc=4 с INTEGRITY gb04, получено rc=%d %s" % (r5["rc"], r5["distrust"]))

    # P6: сдвиг окна фита рвёт коллапс сильнее, чем MDE — это должно быть ВИДНО
    jk = real["jack"]
    check("P6 сдвиг окна фита виден отдельно от MDE (худший %.2f%% против %.4f%% по MDE)"
          % (100 * jk.get("worst", 0.0), 100 * real["g"]["mde"]),
          jk.get("ok") and jk["worst"] > real["g"]["mde"],
          "джекнайф окна не показал чувствительности выше MDE")

    print()
    print("selftest: %d/%d" % (total - bad, total))
    return 0 if bad == 0 else 1


# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="MATH-TC data gate: collapse test for I(CAP,g)=C*(0.98+g)^2")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--data-root", default=None,
                    help="копия данных; проверки происхождения при этом отключаются и это печатается")
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()

    root = os.path.abspath(a.data_root) if a.data_root else REPO
    check_prov = a.data_root is None
    res = evaluate(root, check_provenance=check_prov)

    if a.json:
        slim = {k: v for k, v in res.items() if k not in ("rows",)}
        slim["rows"] = [{k: r[k] for k in ("axis", "cap", "g", "C", "maxrel", "label")} for r in res["rows"]]
        print(json.dumps(slim, ensure_ascii=False, indent=1, default=str))
        return res["rc"]

    if not check_prov:
        print("PROVENANCE ОТКЛЮЧЕНА: читается копия %s, а не канонический путь." % root)
        print("  (sha256 и сверка C с плотной кривой НЕ проверялись — это копия для посадки дефекта)")
        print()
    report(res)
    return res["rc"]


if __name__ == "__main__":
    sys.exit(main())
