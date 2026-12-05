"""EXP-2026-4123 — D3 (`docs/REVISION-DQ9-prereg.md`): внутренний ремонт против внешнего rescue.

## Прибор — существующий, не переписанный

`core/src/bin/exp_b_unit.rs` (`EXP-2026-4107`) уже содержит обе руки, которые требует D3:

* `B3-ko2` — **внутреннее восстановление**: два плановых отказа (`ko1` на шаге 5, `ko2` на
  шаге 10), внешнего вмешательства нет;
* `rescue` — то же расписание отказов и тот же seed, плюс внешний rescue на шаге 15
  (`max(n, k_self)`).

Расписание объявлено самим прибором: `SCHEDULE_FINGERPRINT = "t*=5;t**=10;t***=15;m=3;k=2;r0=R0/2"`,
`M_MODULES = 3`, `K_MIN = 2`. Парность обеспечивается `--seed-base`: оба плеча бегут на одном
и том же seed, а расписание отказов от seed не зависит — поэтому `t_cross` обязан совпасть
по построению, и именно это проверяется КОНТРОЛЕМ ПЕРВЫМ.

Скрипт ничего не моделирует сам: он запускает бинарь, читает пошаговую трассу
(`--steps-out`) и считает по ней `t_cross` (первый шаг с `n_t < k_self`) и факт возврата
(`n_t ≥ k_self` после пересечения). Заодно он проверяет трассу против теоремы
`internal_never_returns` из `laws/Medium/RepairAbsorbing.lean`: если во внутренней руке
после пересечения хоть раз `n_t ≥ k_self`, теорема и прибор расходятся — это отдельная улика.

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
        python3 results/experiments/EXP-2026-4123/rescue_arms.py

Горизонт прибора — 40 шагов (`WINDOW_T`), и это не «побольше»: `t_cross` объявленного
расписания равен 10, окно возврата после него — 5 шагов до rescue; горизонт в 4 раза
больше `t_cross` (P-102: горизонт связан с масштабом, а не с терпением).
"""

from __future__ import annotations

import csv
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
BIN = ROOT / "core" / "target" / "release" / "exp_b_unit"
K_SELF = 2
M_MODULES = 3
SEED_BASE = 5401
SEEDS = 8
INTERNAL_ARM = "B3-ko2"
RESCUE_ARM = "rescue"
REGISTERED_T_CROSS = 1283
DECLARED_SCHEDULE = "t*=5;t**=10;t***=15;m=3;k=2;r0=R0/2"
ENV_PINS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def run_instrument() -> tuple[pathlib.Path, pathlib.Path]:
    steps_path = HERE / "steps.csv"
    arms_path = HERE / "arms.csv"
    cmd = [str(BIN), "--seeds", str(SEEDS), "--seed-base", str(SEED_BASE),
           "--steps-out", str(steps_path)]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, check=False)
    if out.returncode != 0:
        raise SystemExit(f"прибор упал rc={out.returncode}: {out.stderr[-800:]}")
    arms_path.write_text(out.stdout, encoding="utf-8")
    print(f"прибор: {' '.join(cmd)} -> rc=0; шаги: {steps_path.name}")
    return arms_path, steps_path


def analyse(steps_path: pathlib.Path) -> tuple[list[dict], dict]:
    rows = list(csv.DictReader(steps_path.open(encoding="utf-8")))
    traces: dict[tuple[str, int], list[tuple[int, int, str]]] = {}
    for r in rows:
        traces.setdefault((r["arm"], int(r["seed"])), []).append(
            (int(r["step"]), int(r["n_t"]), r["event"]))

    out: list[dict] = []
    for arm in (INTERNAL_ARM, RESCUE_ARM):
        for seed in range(SEED_BASE, SEED_BASE + SEEDS):
            trace = traces.get((arm, seed), [])
            t_cross = next((t for t, n, _ in trace if n < K_SELF), None)
            returned_at = next((t for t, n, _ in trace
                                if t_cross is not None and t > t_cross and n >= K_SELF), None)
            out.append({
                "mode": "instrument",
                "arm": "internal" if arm == INTERNAL_ARM else "rescue",
                "arm_label": arm,
                "seed": seed,
                "t_cross": t_cross,
                "returned": returned_at is not None,
                "returned_at": returned_at,
                "n_at_rescue": next((n for t, n, e in trace if e == "rescue"), None),
                "final_n": trace[-1][1] if trace else None,
                "steps_observed": len(trace),
                "events": [f"{t}:{e}" for t, n, e in trace if e],
            })

    # парность: до шага rescue трассы обязаны быть одинаковыми
    paired_until_15 = True
    for seed in range(SEED_BASE, SEED_BASE + SEEDS):
        a = [(t, n) for t, n, _ in traces.get((INTERNAL_ARM, seed), []) if t < 15]
        b = [(t, n) for t, n, _ in traces.get((RESCUE_ARM, seed), []) if t < 15]
        paired_until_15 = paired_until_15 and a == b

    # теорема Lean против трассы: во внутренней руке после пересечения n_t не растёт
    lean_invariant_holds = True
    for seed in range(SEED_BASE, SEED_BASE + SEEDS):
        trace = traces.get((INTERNAL_ARM, seed), [])
        crossed = False
        for _, n, _ in trace:
            if n < K_SELF:
                crossed = True
            elif crossed:
                lean_invariant_holds = False
    return out, {"paired_until_rescue": paired_until_15,
                 "lean_invariant_holds": lean_invariant_holds}


def main() -> int:
    if not BIN.exists():
        raise SystemExit(f"нет бинаря {BIN}; соберите: cargo build --release --bin exp_b_unit")
    arms_path, steps_path = run_instrument()
    rows, checks = analyse(steps_path)

    per_arm = {}
    for arm in ("internal", "rescue"):
        rs = [r for r in rows if r["arm"] == arm]
        returns = sum(1 for r in rs if r["returned"])
        per_arm[arm] = {
            "n_seeds": len(rs),
            "returned": returns,
            "p_return": returns / len(rs),
            "t_cross_per_seed": {r["seed"]: r["t_cross"] for r in rs},
        }

    result = {
        "schema": "dq9-d3-arms/v1",
        "experiment_id": HERE.name,
        "cell": "D3",
        "instrument": {
            "path": "core/src/bin/exp_b_unit.rs",
            "binary": "core/target/release/exp_b_unit",
            "command": f"{BIN.name} --seeds {SEEDS} --seed-base {SEED_BASE} --steps-out steps.csv",
            "schedule_fingerprint": DECLARED_SCHEDULE,
            "m": M_MODULES, "k_self": K_SELF,
            "arms": {"internal": INTERNAL_ARM, "rescue": RESCUE_ARM},
        },
        "registered": {"t_cross": REGISTERED_T_CROSS, "min_return_share": "1/8",
                       "source": "docs/REVISION-DQ9-prereg.md", "cell": "D3"},
        "seeds": list(range(SEED_BASE, SEED_BASE + SEEDS)),
        "checks": checks,
        "per_arm": per_arm,
        "rows": rows,
        "environment_pins": {k: os.environ.get(k) for k in ENV_PINS},
    }
    (HERE / "run-rescue.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (HERE / "table.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    print(f"записано: run-rescue.json ({len(rows)} строк, seed {SEED_BASE}..{SEED_BASE + SEEDS - 1})")
    for arm, d in per_arm.items():
        print(f"  {arm:<9} P(возврат) = {d['p_return']:.3f} ({d['returned']}/{d['n_seeds']}); "
              f"t_cross = {sorted(set(d['t_cross_per_seed'].values()))}")
    print(f"  парность до rescue = {checks['paired_until_rescue']}; "
          f"инвариант Lean держится на трассе = {checks['lean_invariant_holds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
