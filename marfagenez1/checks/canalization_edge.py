#!/usr/bin/env python3
"""checks/canalization_edge.py — тест края: канализация против безопасности (`Q-57`, пункт 3).

Зачем прибор. `C-046`/`FINDING-2155` показали, что робастность к привычному износу не даёт
безопасности под новым: точка, устойчивая при `w = 0.10`, гибнет при `w = 0.13`. Это утверждение
о **модели**, и его нельзя получить из гейтов: нужна объявленная модель среды — какие точки
считаются живыми, какой стресс «привычный», какой «новый».

Правило честности (то же, что у остальных проб): **без объявленной модели прибор отвечает
SKIP rc=3 и не выдаёт себя за измерение**. Модель объявляется файлом:

    {
      "name": "lineage-w010-w013",
      "repair_rate": 1.0,
      "intake": 0.5,
      "wear_old": 0.10,
      "wear_new": 0.13,
      "points": [0.20, 0.2282, 0.26, 0.30]
    }

Тогда прибор считает по объявленному правилу `w ≤ ρ·g·I` и печатает:

  * `canalized` — точки, живые при `wear_old`;
  * `released`  — из них те, что гибнут при `wear_new` (криптическая вариация высвобождена);
  * `width`     — сжатие нейтрального волокна `(wear_new − wear_old)/(ρ·I)`.

Коды: 0 — модель объявлена, вердикт посчитан; 3 — SKIP (модели нет); 1 — модель объявлена, но
противоречива (пустой список точек, неположительные `ρ`/`I`, `wear_new < wear_old`); 2 — плохой вызов.

    python3 checks/canalization_edge.py                       # SKIP rc=3, если модели нет
    python3 checks/canalization_edge.py --model lab/canalization-model.json
    python3 checks/canalization_edge.py --selftest
"""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "lab" / "canalization-model.json"

SKIP = 3
RED = 1
USAGE = 2


def load(path: pathlib.Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    for key in ("repair_rate", "intake", "wear_old", "wear_new", "points"):
        if key not in data:
            raise ValueError(f"в модели нет поля {key!r}")
    if data["repair_rate"] <= 0 or data["intake"] <= 0:
        raise ValueError("ρ и I обязаны быть положительными")
    if data["wear_new"] < data["wear_old"]:
        raise ValueError("wear_new меньше wear_old — это не новый стресс")
    if not data["points"]:
        raise ValueError("пустой список точек: мерить нечего")
    return data


def verdict(model: dict) -> dict:
    rho, intake = float(model["repair_rate"]), float(model["intake"])
    w_old, w_new = float(model["wear_old"]), float(model["wear_new"])
    canalized, released = [], []
    for g in model["points"]:
        g = float(g)
        if w_old <= rho * g * intake:
            canalized.append(g)
            if not (w_new <= rho * g * intake):
                released.append(g)
    width = (w_new - w_old) / (rho * intake)
    return {"canalized": canalized, "released": released, "width": width}


def selftest() -> int:
    """Обе стороны: без модели SKIP, с моделью — вердикт; плохая модель — RED."""
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        missing = tmp / "нет.json"
        try:
            load(missing)
            print("FAIL: отсутствующая модель не названа")
            bad += 1
        except FileNotFoundError:
            print("OK   без модели — SKIP (rc=3), а не измерение")

        good = tmp / "model.json"
        good.write_text(json.dumps({
            "name": "selftest", "repair_rate": 1.0, "intake": 0.5,
            "wear_old": 0.10, "wear_new": 0.13,
            "points": [0.20, 0.2282, 0.26, 0.30],
        }), encoding="utf-8")
        v = verdict(load(good))
        if (v["canalized"] == [0.20, 0.2282, 0.26, 0.30]
                and v["released"] == [0.20, 0.2282]
                and abs(v["width"] - 0.06) < 1e-12):
            print("OK   объявленная модель: канализованы 4, высвобождены 2, волокно 0.06")
        else:
            print("FAIL: вердикт по объявленной модели не совпал:", v)
            bad += 1

        broken = tmp / "broken.json"
        broken.write_text(json.dumps({
            "name": "broken", "repair_rate": 0.0, "intake": 0.5,
            "wear_old": 0.13, "wear_new": 0.10, "points": [],
        }), encoding="utf-8")
        try:
            load(broken)
            print("FAIL: противоречивая модель принята")
            bad += 1
        except ValueError:
            print("OK   противоречивая модель названа (rc=1)")
    print(f"CANALIZATION_EDGE_SELFTEST: {bad} failures")
    return RED if bad else 0


def main() -> int:
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    if "--help" in args or "-h" in args:
        print(__doc__)
        return 0
    path = DEFAULT_MODEL
    if "--model" in args:
        i = args.index("--model")
        if i + 1 >= len(args):
            print("--model без пути", file=sys.stderr)
            return USAGE
        path = pathlib.Path(args[i + 1])
    try:
        model = load(path)
    except FileNotFoundError:
        print(
            "SKIP: модели нет — %s. Канализация меряется только на объявленной модели; "
            "без неё прибор не выдаёт себя за измерение (Q-57, пункт 3)." % path
        )
        return SKIP
    except (ValueError, json.JSONDecodeError) as e:
        print("RED: модель объявлена, но противоречива: %s" % e)
        return RED
    v = verdict(model)
    print(f"модель: {model.get('name', path.name)}; ρ = {model['repair_rate']}, I = {model['intake']}")
    print(f"канализованы (живы при w = {model['wear_old']}): {v['canalized']}")
    print(f"высвобождены (гибнут при w = {model['wear_new']}): {v['released']}")
    print(f"сжатие нейтрального волокна: {v['width']:.6f}")
    print("CANALIZATION_EDGE_GREEN: канализация не равна безопасности — вердикт посчитан по объявленной модели")
    return 0


if __name__ == "__main__":
    sys.exit(main())
