"""tools/seed_jsonl.py — реанализ JSONL по seed без запуска Rust (`Q-114`).

Читает `results/assembly-knockout/seeds.jsonl` (пишется тестом `n36` только при
`MARFA_SEED_JSONL=1`; строки всегда дублируются в stdout прогона), дедуплицирует по
`(arm, seed)` с сохранением ПОСЛЕДНЕЙ строки (прогон дописывает, не перезаписывает)
и отвечает вопрос E4 (`PREREG-ASSEMBLY-KNOCKOUT-001`, вердикты `P4`/`P5`) из файла.

Отсутствующие плечи печатаются как «НЕ ПОСЧИТАНО», а не как ноль. Строки из разных
конфигураций (разные `model_sha`/`prereg_sha`) смешиваться не должны — это красный флаг.

Usage:
    python3 tools/seed_jsonl.py [--path results/assembly-knockout/seeds.jsonl]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "results" / "assembly-knockout" / "seeds.jsonl"

ARMS = ["A", "B", "C", "D", "E"]


def load(path: pathlib.Path) -> dict[tuple[int, str, int], dict]:
    """Дедуп по (rev, arm, seed) с сохранением ПОСЛЕДНЕЙ строки (прогон дописывает)."""
    rows: dict[tuple[int, str, int], dict] = {}
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        key = (int(row.get("rev", 1)), row["arm"], int(row["seed"]))
        rows[key] = row  # последняя строка побеждает
    return rows


def write_summary(rows: dict, out: pathlib.Path) -> None:
    """Машинная запись прогона (summary.json) — генерируется из JSONL, не руками.

    finding_artifacts разрешает ссылку results/<каталог>/ только если в каталоге
    есть машинная запись (summary.json / analysis/ / *.json); seeds.jsonl сам
    записью не является (глоб *.json его не видит).
    """
    revs = sorted({k[0] for k in rows})
    summary = {
        "generated_by": "tools/seed_jsonl.py --write-summary",
        "source": "results/assembly-knockout/seeds.jsonl",
        "note": "сводка прогона E4 (PREREG-ASSEMBLY-KNOCKOUT-001): агрегаты по (rev, arm) из JSONL по seed; числа генерируются из файла, не пишутся рукой",
        "revs": {},
    }
    for rev in revs:
        sub = {k: v for k, v in rows.items() if k[0] == rev}
        model_shas = sorted({r["model_sha"] for r in sub.values()})
        prereg_shas = sorted({r["prereg_sha"] for r in sub.values()})
        arms = {}
        for (_r, arm, _seed), row in sorted(sub.items()):
            a = arms.setdefault(arm, {"seeds": 0, "survived": 0, "births": [], "needs_mean": [],
                                      "cm_c_k_max": 0.0, "cf_c_k_max": 0.0, "residual_abs_max": 0.0})
            a["seeds"] += 1
            a["survived"] += 1 if row["survived"] else 0
            a["births"].append(float(row["births"]))
            a["needs_mean"].append(float(row["needs_mean"]))
            a["cm_c_k_max"] = max(a["cm_c_k_max"], float(row["cm_c_k_max"]))
            a["cf_c_k_max"] = max(a["cf_c_k_max"], float(row["cf_c_k_max"]))
            a["residual_abs_max"] = max(a["residual_abs_max"], abs(float(row["residual"])))
        for arm, a in arms.items():
            n = len(a["births"])
            arms[arm] = {
                "seeds": a["seeds"],
                "survived": a["survived"],
                "births_mean": sum(a["births"]) / n,
                "needs_mean": sum(a["needs_mean"]) / n,
                "cm_c_k_max": a["cm_c_k_max"],
                "cf_c_k_max": a["cf_c_k_max"],
                "residual_abs_max": a["residual_abs_max"],
            }
        summary["revs"][str(rev)] = {
            "model_sha": model_shas,
            "prereg_sha": prereg_shas,
            "arms": arms,
        }
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"summary written: {out}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=str(DEFAULT))
    ap.add_argument("--write-summary", action="store_true",
                    help="сгенерировать results/assembly-knockout/summary.json из JSONL (машинная запись для finding_artifacts)")
    args = ap.parse_args()
    rows = load(pathlib.Path(args.path))
    if not rows:
        print(f"НЕ ПОСЧИТАНО: файл {args.path} отсутствует или пуст")
        return 1
    if args.write_summary:
        out = pathlib.Path(args.path).parent / "summary.json"
        write_summary(rows, out)
        return 0
    revs = sorted({k[0] for k in rows})
    print("=== seed_jsonl: реанализ E4 без запуска Rust (Q-114) ===")
    print(f"ревизии в файле: {revs}")
    rc = 0
    for rev in revs:
        sub = {k: v for k, v in rows.items() if k[0] == rev}
        model_shas = {r["model_sha"] for r in sub.values()}
        prereg_shas = {r["prereg_sha"] for r in sub.values()}
        if len(model_shas) > 1 or len(prereg_shas) > 1:
            print(f"rev {rev}: КРАСНЫЙ ФЛАГ: строки из разных конфигураций смешаны "
                  f"(model_sha {sorted(model_shas)}, prereg_sha {sorted(prereg_shas)})")
            rc = 2
            continue
        by_arm: dict[str, list[dict]] = {a: [] for a in ARMS}
        for (_r, arm, _seed), row in sorted(sub.items()):
            by_arm.setdefault(arm, []).append(row)
        print(f"--- rev {rev} (model_sha {sorted(model_shas)[0]}, prereg_sha {sorted(prereg_shas)[0]}) ---")
        summary: dict[str, tuple[int, float, float, int, float, float]] = {}
        for arm in ARMS:
            rs = by_arm.get(arm) or []
            if not rs:
                print(f"плечо {arm}: НЕ ПОСЧИТАНО (нет строк)")
                continue
            survived = sum(1 for r in rs if r["survived"])
            births = sum(float(r["births"]) for r in rs) / len(rs)
            needs = sum(float(r["needs_mean"]) for r in rs) / len(rs)
            cm_max = max(float(r["cm_c_k_max"]) for r in rs)
            cf_max = max(float(r["cf_c_k_max"]) for r in rs)
            resid = max(abs(float(r["residual"])) for r in rs)
            summary[arm] = (survived, births, needs, len(rs), cm_max, cf_max)
            print(f"плечо {arm}: строк {len(rs)}, выжило {survived}/{len(rs)}, "
                  f"рождений в среднем {births:.1f}, нужд {needs:.3f}, "
                  f"cm[C_K] max {cm_max:.3f}, cf[C_K] max {cf_max:.3f}, |residual| max {resid:.3e}")

        def alive(arm: str) -> int:
            return summary.get(arm, (0, 0.0, 0.0, 0, 0.0, 0.0))[0]

        def births(arm: str) -> float:
            return summary.get(arm, (0, 0.0, 0.0, 0, 0.0, 0.0))[1]

        if "B" not in summary:
            print(f"rev {rev} P4: НЕ ПОСЧИТАНО (нет плеча B)")
        elif alive("B") == 0 and (alive("C") > 0 or births("C") > 0 or alive("E") > 0 or births("E") > 0):
            print(f"rev {rev} P4 (спасение): ПОДТВЕРЖДЕНО из JSONL — при мёртвом B плечи C/E выживают; "
                  "потеря производства сама по себе не смертельна")
        else:
            print(f"rev {rev} P4 (спасение): не подтверждено из JSONL (B живо или C/E мертвы)")
        if "D" not in summary:
            print(f"rev {rev} P5: НЕ ПОСЧИТАНО (нет плеча D)")
        else:
            d = summary["D"]
            if d[0] == 0 and d[4] >= 0.75 and d[5] == 0.0:
                print(f"rev {rev} P5 (материал в D): ПОДТВЕРЖДЕНО из JSONL — линия мертва при "
                      f"cm[C_K] max {d[4]:.3f} >= 0.75 и cf[C_K] max 0; материал без читаемости не спасает")
            else:
                print(f"rev {rev} P5 (материал в D): не подтверждено из JSONL "
                      f"(выжило {d[0]}, cm max {d[4]:.3f}, cf max {d[5]:.3f})")
    return rc


if __name__ == "__main__":
    sys.exit(main())
