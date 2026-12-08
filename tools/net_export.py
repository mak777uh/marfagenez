#!/usr/bin/env python3
"""tools/net_export.py — экспорт миров/сетей в JSON-сеть (S3-мост, RAF-DET).

## Что экспортируется и СТРОКА НОСИТЕЛЯ (обязательная)

Сеть — это СТРУКТУРНАЯ проекция мира, и она не получается из мира выводом:

> «Компоненты сети — это ВИДЫ, а не пулы: `energy`, `substrate`, `integrity`
> (кратности и величины не переносятся). Пулы среды становятся реакциями-истоками
> (`∅ → energy`, `∅ → substrate`: внешний приток 2.0/шаг) и стоками (`leak`:
> substrate → ∅, `wear`: integrity → ∅). Транспорт среда→внутрь (uptake) реакцией
> НЕ является — вид один, и транспорт между пулами одного вида в COT-сети невидим.
> `repair` — реакция `{energy, substrate} → integrity` со стехиометрией
> 1 энергия + 1 субстрат → 1 целость (единицы объявлены: price энергии и 1.0
> субстрата за 1.0 целости). Катализаторов в сети НЕТ — в модели нет
> каталитических зависимостей, процессы оплачены, а не катализированы.
> Кинетика (ставки 0.02/шаг), цена (P), правило живости (энергия > 0) и
> pays_from_flow в сеть НЕ переносятся. Это ОБЪЯВЛЕНИЕ, а не вывод: без него
> прибор превращает модель в другую модель молча.»

Следствие носителя (проверяемое): сеть зависит только от структуры base_setup и
одинакова при любой цене починки P — цена в сеть не входит. Именно поэтому
«детектор обязан говорить „организация“ при P = 300/500/600», а динамика живёт/
умирает по порогу 400 — это и есть проверяемое расхождение структурного и
динамического (docs/FINDING-COT-BRIDGE.md, `checks/net_diff.py`).

## Сети

* `cot-world` — экспорт мира FINDING-CW2-BOUNDARY-THRESHOLD (`core/tests/closure_boundary.rs`,
  `base_setup` + `pays_from_flow=true`, `initial_energy=0`): 6 реакций, без катализаторов.
* `rafNet` (и `rafNoCatalyst`, `unionNet`) — контрактные сети из
  `laws/Medium/Organization.lean:91-143`, для сверки формализмов (`checks/net_diff.py`).

## Коды возврата

0 — записано (печатает пути); 1 — не удалось.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Строка носителя — дословно (см. шапку; дублируется в FINDING-COT-BRIDGE.md).
CARRIER = (
    "Компоненты сети — это ВИДЫ, а не пулы: energy, substrate, integrity (кратности и "
    "величины не переносятся). Пулы среды становятся реакциями-истоками (∅ → energy, "
    "∅ → substrate: внешний приток 2.0/шаг) и стоками (leak: substrate → ∅, wear: "
    "integrity → ∅). Транспорт среда→внутрь (uptake) реакцией НЕ является — вид один, "
    "транспорт между пулами одного вида в COT-сети невидим. repair — реакция "
    "{energy, substrate} → integrity со стехиометрией 1 энергия + 1 субстрат → 1 целость "
    "(единицы объявлены: price энергии и 1.0 субстрата за 1.0 целости). Катализаторов в "
    "сети НЕТ — в модели нет каталитических зависимостей, процессы оплачены, а не "
    "катализированы. Кинетика (ставки 0.02/шаг), цена (P), правило живости (энергия > 0) "
    "и pays_from_flow в сеть НЕ переносятся. Это объявление, а не вывод: без него прибор "
    "превращает модель в другую модель молча."
)


def cot_world() -> dict:
    """Мир FINDING-CW2-BOUNDARY-THRESHOLD как сеть. Параметры — base_setup()
    (core/tests/closure_cw2_arms.rs) + pays_from_flow=true + initial_energy=0
    (мир порога цены); цена P в сеть не входит (см. носителя)."""
    return {
        "name": "cot-world",
        "carrier": CARRIER,
        "source": "core/tests/closure_boundary.rs world(price, from_flow=true), "
                  "base_setup() из core/tests/closure_cw2_arms.rs",
        "molecules": ["energy", "substrate", "integrity"],
        "food": ["energy", "substrate"],
        "reactions": [
            {"name": "inflow_energy", "inputs": [], "outputs": ["energy"], "catalysts": []},
            {"name": "inflow_substrate", "inputs": [], "outputs": ["substrate"], "catalysts": []},
            {"name": "leak", "inputs": ["substrate"], "outputs": [], "catalysts": []},
            {"name": "wear", "inputs": ["integrity"], "outputs": [], "catalysts": []},
            {"name": "repair", "inputs": ["energy", "substrate"], "outputs": ["integrity"],
             "catalysts": []},
        ],
        "kinetics_declared_not_exported": {
            "wear_per_step": 0.005, "leak_share": 0.02, "inflow_per_step": 2.0,
            "repair_rate_cap": 0.02, "repair_price": "P (parameter, NOT in the net)",
        },
    }


def raf_net() -> dict:
    """rafNet — контрактная сеть `laws/Medium/Organization.lean:125`."""
    return {
        "name": "rafNet",
        "lean": "laws/Medium/Organization.lean:91-134",
        "molecules": ["food", "a", "b"],
        "food": ["food"],
        "reactions": [
            {"name": "inflow", "inputs": [], "outputs": ["food"], "catalysts": []},
            {"name": "raf1", "inputs": ["food"], "outputs": ["a"], "catalysts": ["a"]},
            {"name": "raf2", "inputs": ["a"], "outputs": ["b"], "catalysts": ["b"]},
            {"name": "raf3", "inputs": ["b"], "outputs": ["a"], "catalysts": ["a"]},
        ],
    }


def raf_no_catalyst() -> dict:
    """rafNoCatalyst — негативный контроль `Organization.lean:131`."""
    return {
        "name": "rafNoCatalyst",
        "lean": "laws/Medium/Organization.lean:131",
        "molecules": ["food", "a", "b"],
        "food": ["food"],
        "reactions": [
            {"name": "inflow", "inputs": [], "outputs": ["food"], "catalysts": []},
            {"name": "raf1", "inputs": ["food"], "outputs": ["a"], "catalysts": ["a"]},
            {"name": "raf2", "inputs": ["a"], "outputs": ["b"], "catalysts": ["b"]},
            {"name": "raf3", "inputs": ["b"], "outputs": ["a"], "catalysts": []},
        ],
    }


def union_net() -> dict:
    """unionNet — контрпример монотонности `Organization.lean:143`."""
    return {
        "name": "unionNet",
        "lean": "laws/Medium/Organization.lean:134-143",
        "molecules": ["a", "b", "c"],
        "food": [],
        "reactions": [
            {"name": "uni1", "inputs": [], "outputs": ["a"], "catalysts": ["a"]},
            {"name": "uni2", "inputs": [], "outputs": ["b"], "catalysts": ["b"]},
            {"name": "uni3", "inputs": ["a", "b"], "outputs": ["c"], "catalysts": []},
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "results" / "cot-bridge" / "nets"),
                    help="каталог записи (по умолчанию results/cot-bridge/nets)")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for net in (cot_world(), raf_net(), raf_no_catalyst(), union_net()):
        path = out / f"{net['name']}.json"
        path.write_text(json.dumps(net, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
        print(path)
    print(CARRIER)
    return 0


if __name__ == "__main__":
    sys.exit(main())
