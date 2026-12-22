#!/usr/bin/env python3
"""checks/campaign_schema.py — файл кампаний проверяется собственной схемой (P-055).

## Зачем

`lab/policy/experiment-campaigns.json` объявляет `schema: "experiment-campaigns/v1"`,
а схема лежит в `lab/schemas/v2/experiment-campaigns.schema.json`. Ни одна проверка
гейта эту пару не сверяла: расхождения накапливались молча, и цена этого — P-054
(Pre-run Gate был неудовлетворим, потому что `design_ids` не было ни у одной кампании).

## Что нашлось при первом прогоне (04.12)

Схема оказалась **неправильной стороной**: она описывала `scope` как массив строк,
тогда как `tools/experiment_prerun.py` читает `scope.families` и `scope.kinds`
(объект) — то есть живой код и живой файл были согласованы между собой, а схема нет.
Поэтому исправлена схема, а не данные: `scope` — объект, `design_ids` — необязательное
поле (при отсутствии объём решают `scope.families`/`kinds`, как и написано в
`_in_scope`), `notes`/`constraints`/`created_at` — законные поля записи.
Единственная правка данных — `notes` у обеих кампаний: схема требует объяснения
объёма, и оно теперь есть.

## Что проверяется

1. Документ проходит схему тем же валидатором подмножества JSON Schema, что и
   `task/v1` (`lab/service/control.py:_validate_schema_subset`) — одна реализация,
   а не вторая, которая разойдётся с первой.
2. `design_ids`, если перечислены, обязаны указывать на существующую спеку
   `docs/designs/<id>.json`: явный список, называющий несуществующий дизайн, —
   обещание, которого нет.

## Использование

    python3 checks/campaign_schema.py             # rc=1 при расхождении
    python3 checks/campaign_schema.py --json
    python3 checks/campaign_schema.py --selftest  # обе стороны: 6 подложенных дефектов

## Границы

Проверяется форма, а не право: истёкшая кампания, превышенный бюджет и `scouting`
вместо прогона — дело `tools/experiment_prerun.py` (G002, плюс `_in_scope`).
Дублировать это здесь значило бы завести второе место, где написано одно правило.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from lab.service.control import _TaskSchemaError, _validate_schema_subset  # noqa: E402

CAMPAIGNS = REPO / "lab" / "policy" / "experiment-campaigns.json"
SCHEMA = REPO / "lab" / "schemas" / "v2" / "experiment-campaigns.schema.json"
DESIGNS = REPO / "docs" / "designs"


def problems(campaigns: dict, schema: dict, designs: pathlib.Path) -> list[str]:
    found: list[str] = []
    try:
        _validate_schema_subset(campaigns, schema, schema, {})
    except _TaskSchemaError as exc:
        found.append(f"схема: {exc}")
    entries = campaigns.get("campaigns") if isinstance(campaigns, dict) else None
    for entry in entries or []:
        if not isinstance(entry, dict):
            continue
        for design_id in entry.get("design_ids") or []:
            if not isinstance(design_id, str):
                continue
            if not (designs / f"{design_id}.json").exists():
                found.append(f"{entry.get('id', '?')}: design_ids называет "
                             f"отсутствующую спеку docs/designs/{design_id}.json")
    return found


def check(campaigns_path: pathlib.Path = CAMPAIGNS, schema_path: pathlib.Path = SCHEMA,
          designs_path: pathlib.Path = DESIGNS, as_json: bool = False) -> int:
    try:
        campaigns = json.loads(campaigns_path.read_text(encoding="utf-8"))
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"CAMPAIGN_SCHEMA_RED: не читается файл: {exc}")
        return 1
    found = problems(campaigns, schema, designs_path)
    if as_json:
        print(json.dumps({"problems": found, "campaigns": len(campaigns.get("campaigns", []))},
                         ensure_ascii=False, indent=2))
    else:
        for item in found:
            print(f"  РАСХОЖДЕНИЕ: {item}")
        print(f"  кампаний: {len(campaigns.get('campaigns', []))}, "
              f"расхождений: {len(found)}")
    if found:
        print("CAMPAIGN_SCHEMA_RED")
        return 1
    if not as_json:
        print("CAMPAIGN_SCHEMA_GREEN: файл кампаний соответствует своей схеме")
    return 0


def selftest() -> int:
    import copy
    import tempfile

    base = {
        "schema": "experiment-campaigns/v1",
        "campaigns": [{
            "id": "CAMP-SELFTEST-1",
            "status": "active",
            "authorized_by": "selftest",
            "authorized_at": "2026-12-01T00:00:00Z",
            "expires_at": "2026-12-31T23:59:59Z",
            "budget_units": 1,
            "spent_units": 0,
            "scope": {"families": ["DQ7"], "kinds": ["confirmatory"]},
            "notes": "selftest",
        }],
    }
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    ok = bad = 0

    def chk(name: str, condition: bool) -> None:
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    with tempfile.TemporaryDirectory(prefix="campaign-schema-") as tmp:
        designs = pathlib.Path(tmp) / "designs"
        designs.mkdir()
        (designs / "EXP-DQ7-T1.json").write_text("{}", encoding="utf-8")

        chk("чистая кампания зелёная", problems(base, schema, designs) == [])

        missing_notes = copy.deepcopy(base)
        del missing_notes["campaigns"][0]["notes"]
        chk("кампания без notes краснеет",
            any("notes" in p for p in problems(missing_notes, schema, designs)))

        wrong_scope = copy.deepcopy(base)
        wrong_scope["campaigns"][0]["scope"] = ["DQ7"]
        chk("scope-массив (старая форма схемы) краснеет",
            any("scope" in p for p in problems(wrong_scope, schema, designs)))

        extra_field = copy.deepcopy(base)
        extra_field["campaigns"][0]["approved_by_owner"] = "yes"
        chk("неизвестное поле записи краснеет",
            any("unknown field" in p for p in problems(extra_field, schema, designs)))

        bad_id = copy.deepcopy(base)
        bad_id["campaigns"][0]["design_ids"] = ["EXP-NOPE-404"]
        chk("design_ids на несуществующую спеку краснеет",
            any("EXP-NOPE-404" in p for p in problems(bad_id, schema, designs)))

        good_id = copy.deepcopy(base)
        good_id["campaigns"][0]["design_ids"] = ["EXP-DQ7-T1"]
        chk("design_ids на существующую спеку зелёный",
            problems(good_id, schema, designs) == [])

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Файл кампаний против своей схемы")
    ap.add_argument("--campaigns", type=pathlib.Path, default=CAMPAIGNS)
    ap.add_argument("--schema", type=pathlib.Path, default=SCHEMA)
    ap.add_argument("--designs", type=pathlib.Path, default=DESIGNS)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    return check(args.campaigns, args.schema, args.designs, as_json=args.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
