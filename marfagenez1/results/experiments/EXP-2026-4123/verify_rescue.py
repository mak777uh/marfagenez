"""EXP-2026-4123 — проверка ячейки D3 по её же правилу: предсказание против факта и контроль.

Правило взято из `docs/REVISION-DQ9-prereg.md`, ячейка `D3` (машинная часть, `control` и
`failure`), и переписано здесь как код, а не как суждение:

* **предсказание.** `P(возврат | порог пересёкнут) = 0` при внутреннем восстановлении;
  `> 0` и не меньше `1/8` на 8 парных seed при внешнем rescue.
* **контроль.** `t_cross` — число шагов до пересечения порога — обязан совпасть в обеих
  руках. Контроль проверяется ПЕРВЫМ: если он разошёлся, руки различаются расписанием
  отказов, а не механизмом замыкания, и опыт о замыкании не говорит ничего.
* **зарегистрированное значение контроля** — `t_cross = 1283`. Оно сверяется отдельно:
  расхождение здесь не «почти получилось», а признание, что зарегистрированное значение
  не воспроизводится объявленным расписанием.

Вердикт по правилу, а не по желанию:

    контроль разошёлся по рукам          -> INCONCLUSIVE (control_diverged)
    контроль сошёлся, но не 1283          -> INCONCLUSIVE (control_value_not_reproducible)
    контроль 1283, предсказание держится  -> PASS
    контроль 1283, предсказание нарушено  -> FAIL

    python3 results/experiments/EXP-2026-4123/verify_rescue.py
    python3 results/experiments/EXP-2026-4123/verify_rescue.py --selftest
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import tempfile
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE / "run-rescue.json"
REGISTERED_T_CROSS = 1283
MIN_RESCUE_SHARE = Fraction(1, 8)


def load(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def judge(run: dict) -> dict:
    rows: list[dict] = run["rows"]
    problems: list[str] = []
    by_seed: dict[tuple[str, int], dict[str, dict]] = {}
    for row in rows:
        by_seed.setdefault((row["mode"], int(row["seed"])), {})[row["arm"]] = row

    # --- контроль первым: t_cross обязан совпасть по seed в обеих руках ---
    for (mode, seed), arms in sorted(by_seed.items()):
        if set(arms) != {"internal", "rescue"}:
            problems.append(f"контроль t_cross: у seed {seed} ({mode}) нет обеих рук")
            continue
        a, b = arms["internal"]["t_cross"], arms["rescue"]["t_cross"]
        if a != b:
            problems.append(
                f"контроль t_cross разошёлся по рукам: seed {seed} ({mode}) "
                f"internal={a} rescue={b}")

    control_diverged = bool(problems)

    # --- зарегистрированное значение контроля ---
    t_cross_values = sorted({r["t_cross"] for r in rows if r["arm"] == "internal"},
                            key=lambda v: (v is None, v))
    registered_match = all(v == REGISTERED_T_CROSS for v in t_cross_values)

    # --- предсказание ---
    per_mode: dict[str, dict] = {}
    evaluated: list[bool] = []
    for mode in sorted({r["mode"] for r in rows}):
        arms = {"internal": [r for r in rows if r["mode"] == mode and r["arm"] == "internal"],
                "rescue": [r for r in rows if r["mode"] == mode and r["arm"] == "rescue"]}
        internal_returns = sum(1 for r in arms["internal"] if r["returned"])
        rescue_returns = sum(1 for r in arms["rescue"] if r["returned"])
        n_rescue = len(arms["rescue"])
        share = Fraction(rescue_returns, n_rescue) if n_rescue else Fraction(0)
        crossed = any(r["t_cross"] is not None for r in arms["internal"])
        if not crossed:
            # Порог не пересечён ни в одной руке: у руки rescue нет предмета, и режим
            # ничего не говорит ни за, ни против предсказания. Это не «ноль возвратов».
            mode_status = "no_crossing"
            mode_holds = None
        else:
            mode_status = "evaluated"
            mode_holds = internal_returns == 0 and share >= MIN_RESCUE_SHARE
            evaluated.append(mode_holds)
        per_mode[mode] = {
            "status": mode_status,
            "internal_returns": internal_returns,
            "internal_runs": len(arms["internal"]),
            "rescue_returns": rescue_returns,
            "rescue_runs": n_rescue,
            "rescue_share": str(share),
            "min_required": str(MIN_RESCUE_SHARE),
            "prediction_holds": mode_holds,
        }
    prediction_holds = bool(evaluated) and all(evaluated)

    if control_diverged:
        verdict, why = "INCONCLUSIVE", "control_diverged"
    elif not registered_match:
        verdict, why = "INCONCLUSIVE", "control_value_not_reproducible"
    elif prediction_holds:
        verdict, why = "PASS", "prediction_and_control_hold"
    else:
        verdict, why = "FAIL", "prediction_refuted"

    letter_of_prereg = ("FAIL" if (control_diverged or not registered_match
                                    or not prediction_holds) else "PASS")
    return {
        "schema": "dq9-d3-verdict/v1",
        "experiment_id": run.get("experiment_id"),
        "cell": "D3",
        "registered": {"t_cross": REGISTERED_T_CROSS,
                       "min_rescue_share": str(MIN_RESCUE_SHARE)},
        "measured": {"t_cross_values": t_cross_values,
                     "registered_control_match": registered_match,
                     "control_diverged": control_diverged,
                     "per_mode": per_mode},
        "prediction_holds": prediction_holds,
        "verdict": verdict,
        "why": why,
        "by_letter_of_prereg_failure_condition": letter_of_prereg,
        "problems": problems,
    }


def selftest() -> int:
    base = load(RUN)
    fails = 0

    def case(name: str, mutate, expect_verdict: str, expect_problem: str | None) -> None:
        nonlocal fails
        run = json.loads(json.dumps(base))
        mutate(run)
        out = judge(run)
        ok = out["verdict"] == expect_verdict and (
            expect_problem is None or any(expect_problem in p for p in out["problems"]))
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: verdict={out['verdict']} why={out['why']}")
        if not ok:
            fails += 1

    def shift_one_arm(run):
        for row in run["rows"]:
            if row["seed"] == 5401 and row["arm"] == "rescue":
                row["t_cross"] = 1282

    def make_internal_return(run):
        for row in run["rows"]:
            if row["arm"] == "internal":
                row["returned"] = True

    def registered(run):
        for row in run["rows"]:
            row["t_cross"] = REGISTERED_T_CROSS
            if row["arm"] == "rescue":
                row["returned"] = True

    case("живой артефакт: контроль сошёлся, но не 1283",
         lambda r: None, "INCONCLUSIVE", None)
    case("подложен сдвиг t_cross в одной руке (1282)",
         shift_one_arm, "INCONCLUSIVE", "контроль t_cross разошёлся по рукам")
    case("внутренняя рука вернулась хотя бы раз",
         make_internal_return, "INCONCLUSIVE", None)
    case("всё как зарегистрировано (t_cross = 1283, предсказание держится)",
         registered, "PASS", None)
    print(f"\nselftest: {'OK' if not fails else 'ПРОВАЛОВ ' + str(fails)}")
    return 0 if not fails else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", default=str(RUN))
    ap.add_argument("--write", action="store_true", help="записать verdict.json")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()

    run = load(pathlib.Path(args.run))
    out = judge(run)
    if args.write:
        (HERE / "verdict.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for p in out["problems"]:
        print(f"  WRONG {p}")
    m = out["measured"]
    print(f"контроль t_cross: измеренные значения {m['t_cross_values']}; "
          f"совпал по рукам = {not m['control_diverged']}; "
          f"равен зарегистрированному 1283 = {m['registered_control_match']}")
    for mode, d in m["per_mode"].items():
        print(f"  {mode:<13} internal возвратов {d['internal_returns']}/{d['internal_runs']}; "
              f"rescue {d['rescue_returns']}/{d['rescue_runs']} = {d['rescue_share']} "
              f"(нужно >= {d['min_required']})")
    print(f"вердикт: {out['verdict']} ({out['why']}); "
          f"по букве условия провала D3: {out['by_letter_of_prereg_failure_condition']}")
    return 1 if out["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
