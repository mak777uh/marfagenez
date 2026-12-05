"""Названное и измеренное — одна вещь (P-112, класс «права на имя»).

## Зачем

`EXP-DIVISION-THRESHOLD` простоял в дереве как «порог разделения», хотя мерил порог
`Flow` по внешнему притоку: в арифметике записи `predicted_threshold_yield = 5/3`, а
порог `Division` идёт по `u_b` и в этих плечах фиксирован. Ни одна проверка на это не
краснела: имена артефактов не сверялись с тем, что в них записано.

Правило здесь одно и узкое: **имя обязано называть ту модель и ту величину, которые
запись объявила измеренными**, а объявленное `what_varies` обязано совпадать с тем, что
действительно варьируется между плечами.

## Что проверяется (для каждой записи из `REGISTRY`)

* `R1` `experiment_id` совпадает с именем каталога — адрес и имя не расходятся;
* `R2` в имени есть ровно один токен модели (`FLOW`, `DIVISION`) и он совпадает с
  `measured.model`; имя без токена модели — красное (fail-closed: имя обязано называть
  модель, а не молчать о ней);
* `R3` токен величины в имени (`YIELD`, `UB`) соответствует `measured.quantity`, а токен
  `THRESHOLD` требует записанного значения (`measured.value`) и точной формы
  (`measured.exact`);
* `R4` `what_varies.varied` совпадает с параметрами, которые реально различаются между
  плечами (разбираются подписи плеч вида `yield=1.5, stock_max=100000`) — молчаливое
  «мерил одно, назвал другое» ловится здесь даже при верном токене модели;
* `R5` запись из `REGISTRY`, которой нет на диске, — красное: реестр не может тихо
  отставать от дерева.

Реестр намеренно явный: старые записи v1/v2 не обязаны объявлять `measured`, и требовать
этого задним числом значило бы переписать историю. Новый артефакт попадает в реестр тем
же коммитом, что и создаётся, — это и есть «права на имя».

## Чего проверка не делает

Не решает, верна ли арифметика и вердикт записи (это `checks/contract.py` и сами
экспериментальные приборы), и не переименовывает ничего сама.

    python3 checks/artifact_name_matches_measured.py
    python3 checks/artifact_name_matches_measured.py --selftest
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: Записи, которые обязаны объяснять своё имя. Новый артефакт добавляется сюда тем же
#: коммитом, что и сам артефакт (P-112).
REGISTRY = ("EXP-FLOW-YIELD-THRESHOLD",)

MODEL_TOKENS = {"FLOW": "Flow", "DIVISION": "Division"}
QUANTITY_TOKENS = {"YIELD": "yield", "UB": "u_b"}

LABEL_PARAM_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^\s,;]+)")


ABSENT = "<absent>"


def varied_parameters(conditions: dict) -> set[str]:
    """Параметры, которые реально различаются между плечами (по подписям плеч).

    Отсутствие параметра в плече — тоже значение: плечо `yield=1.5` против
    `yield=1.5, stock_max=100000` варьирует именно `stock_max`, и промолчать об этом
    значит выдать запись с двумя осями за запись с одной.
    """
    labels = [dict(LABEL_PARAM_RE.findall(str(arm.get("label", ""))))
              for arm in conditions.values()]
    names = {name for label in labels for name in label}
    seen: dict[str, set[str]] = {name: set() for name in names}
    for label in labels:
        for name in names:
            seen[name].add(label.get(name, ABSENT))
    return {name for name, values in seen.items() if len(values) > 1}


def name_tokens(experiment_id: str) -> list[str]:
    body = experiment_id[4:] if experiment_id.startswith("EXP-") else experiment_id
    return [t for t in body.split("-") if t]


def problems_for(record: dict, dirname: str) -> list[str]:
    """All name/measured contradictions in one record. Empty list means honest."""
    out: list[str] = []
    eid = str(record.get("experiment_id", ""))
    if eid != dirname:
        out.append(f"R1 experiment_id {eid!r} != имя каталога {dirname!r}")
    tokens = name_tokens(eid)
    models = [MODEL_TOKENS[t] for t in tokens if t in MODEL_TOKENS]
    measured = record.get("measured") or {}
    model = measured.get("model")
    if not models:
        out.append("R2 в имени нет токена модели (FLOW/DIVISION) — имя не называет модель")
    elif len(models) > 1:
        out.append(f"R2 в имени больше одной модели: {models}")
    elif model and models[0] != model:
        out.append(f"R2 имя обещает {models[0]}, запись объявляет model={model!r}")
    elif model is None:
        out.append("R2 запись не объявляет measured.model — сверять имя не с чем")

    quantities = [QUANTITY_TOKENS[t] for t in tokens if t in QUANTITY_TOKENS]
    quantity = str(measured.get("quantity", ""))
    if quantities and quantity:
        if not any(quantity.startswith(q) for q in quantities):
            out.append(f"R3 имя обещает величину {quantities}, запись объявляет {quantity!r}")
    elif quantities and not quantity:
        out.append("R3 запись не объявляет measured.quantity — сверять имя не с чем")

    if "THRESHOLD" in tokens:
        if measured.get("value") is None or not measured.get("exact"):
            out.append("R3 имя обещает порог, а measured.value/measured.exact не записаны")

    declared = (record.get("what_varies") or {}).get("varied")
    conditions = record.get("conditions") or {}
    if declared is None:
        out.append("R4 запись не объявляет what_varies.varied — это и есть «имя без адреса»")
    else:
        declared_names = {str(d).split()[0].strip("()") for d in declared}
        actual = varied_parameters(conditions)
        if declared_names != actual:
            out.append("R4 what_varies.varied "
                       f"{sorted(declared_names)} != фактически варьируемые {sorted(actual)}")
        if not actual:
            out.append("R4 в записи ни один параметр не варьируется — плечи не различимы")
    return out


def check(root: pathlib.Path) -> list[str]:
    problems: list[str] = []
    results = root / "results"
    for eid in REGISTRY:
        runs = sorted((results / eid).glob("run-*.json")) if (results / eid).is_dir() else []
        if not runs:
            problems.append(f"R5 реестр называет {eid}, а записи на диске нет")
            continue
        for run in runs:
            try:
                record = json.loads(run.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                problems.append(f"{eid}/{run.name}: не разбирается ({exc})")
                continue
            for p in problems_for(record, eid):
                problems.append(f"{eid}/{run.name}: {p}")
    return problems


def _fixture(root: pathlib.Path, eid: str, record: dict) -> None:
    d = root / "results" / eid
    d.mkdir(parents=True, exist_ok=True)
    (d / "run-2026-01-01T00-00-00.json").write_text(
        json.dumps(record, ensure_ascii=False), encoding="utf-8")


def _honest(eid: str = "EXP-FLOW-YIELD-THRESHOLD") -> dict:
    return {
        "experiment_id": eid,
        "measured": {"model": "Flow", "quantity": "yield_rate", "value": 5 / 3, "exact": "5/3"},
        "what_varies": {"varied": ["yield (A, B)", "stock_max (C против B)"]},
        "conditions": {
            "A": {"label": "yield=1.0"},
            "B": {"label": "yield=1.5"},
            "C": {"label": "yield=1.5, stock_max=100000"},
        },
    }


def selftest() -> int:
    global REGISTRY
    saved = REGISTRY
    fails = 0

    def case(name: str, setup, expect_problem: str | None) -> None:
        nonlocal fails
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            globals()["REGISTRY"] = setup(root)
            got = check(root)
        if expect_problem is None:
            ok = not got
        else:
            ok = any(expect_problem in g for g in got)
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: {got if got else 'нарушений нет'}")
        if not ok:
            fails += 1

    def honest(root):
        _fixture(root, "EXP-FLOW-YIELD-THRESHOLD", _honest())
        return ("EXP-FLOW-YIELD-THRESHOLD",)

    def renamed_back_to_division(root):
        rec = _honest()
        rec["experiment_id"] = "EXP-DIVISION-THRESHOLD"
        _fixture(root, "EXP-DIVISION-THRESHOLD", rec)
        return ("EXP-DIVISION-THRESHOLD",)

    def id_drifts_from_dir(root):
        _fixture(root, "EXP-FLOW-YIELD-THRESHOLD", _honest("EXP-DIVISION-THRESHOLD"))
        return ("EXP-FLOW-YIELD-THRESHOLD",)

    def names_no_model(root):
        rec = _honest("EXP-THRESHOLD")
        _fixture(root, "EXP-THRESHOLD", rec)
        return ("EXP-THRESHOLD",)

    def lies_about_varies(root):
        rec = _honest()
        rec["what_varies"]["varied"] = ["yield (A, B)"]
        _fixture(root, "EXP-FLOW-YIELD-THRESHOLD", rec)
        return ("EXP-FLOW-YIELD-THRESHOLD",)

    def division_without_u_b(root):
        # имя и model/quantity согласованы, но фактически варьируется yield: остаётся R4
        rec = _honest("EXP-DIVISION-UB-THRESHOLD")
        rec["measured"]["model"] = "Division"
        rec["measured"]["quantity"] = "u_b"
        rec["what_varies"]["varied"] = ["u_b (A, B)"]
        _fixture(root, "EXP-DIVISION-UB-THRESHOLD", rec)
        return ("EXP-DIVISION-UB-THRESHOLD",)

    def registry_points_nowhere(root):
        return ("EXP-GONE",)

    case("честная запись зелёная", honest, None)
    case("имя вернули к «деление»", renamed_back_to_division, "R2 имя обещает Division")
    case("id разошёлся с каталогом", id_drifts_from_dir, "R1 experiment_id")
    case("имя без токена модели", names_no_model, "R2 в имени нет токена модели")
    case("what_varies скрывает ось", lies_about_varies, "R4 what_varies.varied")
    case("Division названа, u_b не варьируется", division_without_u_b, "R4 what_varies.varied")
    case("реестр указывает в пустоту", registry_points_nowhere, "R5 реестр называет")

    REGISTRY = saved
    print(f"\nselftest: {'OK' if not fails else 'ПРОВАЛОВ ' + str(fails)}")
    return 0 if not fails else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(ROOT), help="корень дерева (для selftest/отладки)")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    problems = check(pathlib.Path(args.root))
    if problems:
        for p in problems:
            print(f"  WRONG {p}")
        print(f"\nимя расходится с измеренным: {len(problems)}")
        return 1
    print(f"имя и измеренное сходятся: записей в реестре {len(REGISTRY)} "
          f"({', '.join(REGISTRY)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
