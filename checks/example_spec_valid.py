#!/usr/bin/env python3
"""checks/example_spec_valid.py — пример-политика обязан держаться своей схемы.

Зачем прибор. `lab/policy/spec-v2-example.json` — образец, по которому авторы
новых дизайнов копируют формат `experiment-spec/v2`. Разошёлся со схемой — и
вал ошибок валидатора становится нормой, а не сигналом (P-197: 62 ошибки на
HEAD 8352b838, никто не заметил, потому что пример ничем не проверялся).

Правила:
  E1  пример валиден против `lab/schemas/v2/experiment-spec.schema.json` — 0 ошибок;
  E2  `--selftest` держит обе стороны: настоящий пример зелёный; копия с удалённым
      обязательным полем `decision_delta.passed_with_comparator_drift` красная.

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего (нет примера или схемы).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "lab/policy/spec-v2-example.json"
SCHEMA = ROOT / "lab/schemas/v2/experiment-spec.schema.json"


def _validator():
    spec = importlib.util.spec_from_file_location(
        "experiment_spec_check", ROOT / "lab/validators/experiment_spec_check.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def judge(example_path: pathlib.Path, schema_path: pathlib.Path) -> tuple[int, str]:
    if not example_path.is_file() or not schema_path.is_file():
        return 3, "example_spec_valid: проверять нечего — нет примера или схемы"
    esc = _validator()
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    doc = json.loads(example_path.read_text(encoding="utf-8"))
    errors = esc.validate(doc, schema, schema)
    if errors:
        lines = [f"example_spec_valid: КРАСНОЕ — пример разошёлся со схемой, ошибок {len(errors)}"]
        lines.extend(f"  {path}: {msg}" for path, msg in errors[:8])
        if len(errors) > 8:
            lines.append(f"  … и ещё {len(errors) - 8}")
        return 1, "\n".join(lines)
    return 0, (f"example_spec_valid: зелено — пример-политика {example_path.name} "
               f"валиден против схемы {schema_path.name}")


def selftest() -> int:
    rc, message = judge(EXAMPLE, SCHEMA)
    if rc != 0:
        print(f"selftest: настоящий пример красный — {message}", file=sys.stderr)
        return 1
    import tempfile
    doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    # подложенный дефект: обязательное поле шестого исхода удалено
    del doc["decision_delta"]["passed_with_comparator_drift"]
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td) / "example.json"
        tmp.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        rc, _ = judge(tmp, SCHEMA)
        if rc == 0:
            print("selftest: пример без обязательного поля остался зелёным", file=sys.stderr)
            return 1
    print("selftest: OK (2 случая: настоящий пример зелёный, копия без обязательного поля красная)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    rc, message = judge(EXAMPLE, SCHEMA)
    print(message)
    return rc


if __name__ == "__main__":
    sys.exit(main())
