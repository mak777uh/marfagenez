"""Проверяет, что каждый результат в `results/` соблюдает контракт.

## Зачем

`AGENTS.md` требует пять вещей от каждого эксперимента. Легко забыть одну.
Этот скрипт забыть не даёт.

## Что проверяется

| правило | проверка |
|---|---|
| **§1** | есть `arithmetic`, и он не пуст |
| **§2** | есть все три контроля: `fires`, `silent`, `specific` |
| **§4** | есть `verdict` из пяти |
| **§5** | есть `hashes`, и они **не совпадают** (кроме групп, объявленных в `expected_coincident`) |
| **§6** | есть `limitations` |
| **B4** | записи, созданные ≥ `TOOLCHAIN_STRICT_SINCE` в checks/result.py, несут `toolchain` (rustc/lean/lean_toolchain/verus): записанный хэш воспроизводим только под toolchain, который его произвёл; форма поля проверяется в любом возрасте |
| **B6** | confirmatory v3 (создан ≥ `CONFIRMATORY_STRICT_SINCE` в checks/result.py): `environment_id`/`regime`, `held_out` ≥ 1 среды вне окна дизайна, `log_bf` против лучшего ≤2-строчного предиктора постановки; свип-оптимум — `optimal_set` (ε-множество + bootstrap), точка argmax запрещена |


## Пять исходов, не два

Если контроль провален — вердикт обязан быть `void`, не `failed`.
Если арифметика говорит, что плечи не различаются — `insensitive by construction`.

## Запуск

    python3 checks/contract.py

Код возврата 0 — все результаты соблюдают контракт.
Код возврата 1 — есть нарушения (они печатаются).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from result_commit_test import run as run_commit_pin_tests

import math

import result as result_module
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

SCHEMA_V2 = "marfagenez.experiment-result.v2"
SCHEMA_V3 = "marfagenez.experiment-result.v3"
ROLES = {"verification", "validation"}
PHASES = {"confirmatory", "exploratory"}

VERDICTS = ("passed", "failed", "void", "insensitive by construction", "not applicable")
CONTROL_TESTS = ("fires", "silent", "specific")



def _created_at(data: dict) -> datetime | None:
    raw = data.get("created_at")
    if not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _is_strict_confirmatory(data: dict) -> bool:
    """A confirmatory v3 record that must obey the B6 design discipline.

    Fail-closed: a confirmatory record without a readable `created_at`
    cannot be placed on either side of the cutoff, so it is strict.
    """
    if data.get("schema") != SCHEMA_V3 or data.get("phase") != "confirmatory":
        return False
    created = _created_at(data)
    if created is None:
        return True
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return created >= result_module.CONFIRMATORY_STRICT_SINCE


def _check_environment(data: dict, strict: bool) -> list[str]:
    out: list[str] = []
    for field in ("environment_id", "regime"):
        value = data.get(field)
        if value is None:
            if strict:
                out.append(
                    f"confirmatory: {field} is required — sweeps cluster by "
                    "environment; a seed-world is not an environment (DESIGN §9)"
                )
            continue
        if not isinstance(value, str) or not value.strip():
            out.append(f"confirmatory: {field} must be a non-empty string")
    return out


def _check_held_out(data: dict, strict: bool) -> list[str]:
    held = data.get("held_out")
    if held is None:
        if strict:
            return [
                "confirmatory: held_out is required — at least one "
                "environment/size outside the design window"
            ]
        return []
    if not isinstance(held, list) or not held:
        return [
            "confirmatory: held_out must be a non-empty list of environments "
            "outside the design window"
        ]
    out: list[str] = []
    for i, entry in enumerate(held, 1):
        if not isinstance(entry, dict):
            out.append(f"confirmatory: held_out[{i}] must be an object")
            continue
        if not str(entry.get("environment_id") or "").strip():
            out.append(f"confirmatory: held_out[{i}].environment_id must be non-empty")
        if not str(entry.get("outside_window") or "").strip():
            out.append(
                f"confirmatory: held_out[{i}].outside_window must say what "
                "places this environment outside the design window"
            )
    return out


def _check_optimal_set(data: dict, strict: bool) -> list[str]:
    out: list[str] = []
    if strict and "argmax" in data:
        out.append(
            "confirmatory: a bare argmax point is forbidden for a sweep "
            "optimum — record optimal_set, the ε-optimal set with bootstrap"
        )
    opt = data.get("optimal_set")
    if opt is None:
        return out
    if not isinstance(opt, dict):
        out.append("confirmatory: optimal_set must be an object")
        return out
    eps = opt.get("epsilon")
    if (isinstance(eps, bool) or not isinstance(eps, (int, float))
            or not math.isfinite(eps) or eps < 0):
        out.append("confirmatory: optimal_set.epsilon must be a finite non-negative number")
        eps = None
    entries = opt.get("entries")
    if not isinstance(entries, list) or not entries:
        out.append("confirmatory: optimal_set.entries must be a non-empty list")
        entries = []
    metrics: list[float] = []
    for i, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or "x" not in entry or "metric" not in entry:
            out.append(f"confirmatory: optimal_set.entries[{i}] needs x and metric")
            continue
        m = entry["metric"]
        if isinstance(m, bool) or not isinstance(m, (int, float)) or not math.isfinite(m):
            out.append(f"confirmatory: optimal_set.entries[{i}].metric must be a finite number")
            continue
        metrics.append(float(m))
    if eps is not None and metrics:
        best = max(metrics)
        for i, entry in enumerate(entries, 1):
            if isinstance(entry, dict):
                m = entry.get("metric")
                if (isinstance(m, (int, float)) and not isinstance(m, bool)
                        and best - float(m) > eps):
                    out.append(
                        f"confirmatory: optimal_set.entries[{i}] is beyond "
                        "epsilon of the best — the set must be ε-optimal"
                    )
    boot = opt.get("bootstrap")
    if boot is None:
        if strict:
            out.append(
                "confirmatory: optimal_set.bootstrap is required — an ε-set "
                "without resampling is an argmax point in disguise"
            )
    elif not isinstance(boot, dict):
        out.append("confirmatory: optimal_set.bootstrap must be an object")
    else:
        resamples = boot.get("resamples")
        if isinstance(resamples, bool) or not isinstance(resamples, int) or resamples < 1:
            out.append("confirmatory: optimal_set.bootstrap.resamples must be a positive integer")
        ci = boot.get("ci")
        ok_ci = (
            isinstance(ci, (list, tuple))
            and len(ci) == 2
            and all(
                isinstance(v, (int, float)) and not isinstance(v, bool)
                and math.isfinite(v)
                for v in ci
            )
        )
        if not ok_ci:
            out.append("confirmatory: optimal_set.bootstrap.ci must be a finite [lo, hi] pair")
        elif ci[0] > ci[1]:
            out.append("confirmatory: optimal_set.bootstrap.ci must be ordered [lo, hi]")
    return out


def _check_log_bf(data: dict, strict: bool) -> list[str]:
    lb = data.get("log_bf")
    if lb is None:
        if strict:
            return [
                "confirmatory: log_bf is required — evidence is the log Bayes "
                "factor against the best ≤2-line predictor from the statement "
                "(the first gate of Q-022)"
            ]
        return []
    if not isinstance(lb, dict):
        return ["confirmatory: log_bf must be an object"]
    out: list[str] = []
    predictor = lb.get("predictor")
    if not isinstance(predictor, str) or not predictor.strip():
        out.append("confirmatory: log_bf.predictor must be a non-empty string")
    elif len(predictor) > result_module.LOG_BF_PREDICTOR_MAX:
        out.append(
            "confirmatory: log_bf.predictor is longer than "
            f"{result_module.LOG_BF_PREDICTOR_MAX} characters — the trivial "
            "predictor taken from the statement is short"
        )
    value = lb.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        out.append("confirmatory: log_bf.value must be a finite number")
    observed = lb.get("observed")
    empty = (
        observed is None
        or (isinstance(observed, str) and not observed.strip())
        or (isinstance(observed, (dict, list)) and len(observed) == 0)
    )
    if empty:
        out.append("confirmatory: log_bf.observed must record what was actually seen")
    return out


def _is_strict_toolchain(data: dict) -> bool:
    """A v3 record created at or after TOOLCHAIN_STRICT_SINCE.

    Records without a readable `created_at` are legacy: the field is
    stamped by `new_result`, and a record that cannot be placed on either
    side of the cutoff is old by construction.
    """
    if data.get("schema") != SCHEMA_V3:
        return False
    created = _created_at(data)
    if created is None:
        return False
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return created >= result_module.TOOLCHAIN_STRICT_SINCE


def _check_toolchain(data: dict, strict: bool) -> list[str]:
    tc = data.get("toolchain")
    if tc is None:
        if strict:
            return [
                "toolchain: required for records created at or after "
                "TOOLCHAIN_STRICT_SINCE — a recorded hash is reproducible only "
                "under the rustc/lean/verus that produced it"
            ]
        return []
    if not isinstance(tc, dict) or not tc:
        return ["toolchain: must be a non-empty object of version strings"]
    out: list[str] = []
    for key in ("rustc", "lean"):
        value = tc.get(key)
        if not isinstance(value, str) or not value.strip():
            out.append(f"toolchain: {key} must be a non-empty version string")
    for key, value in tc.items():
        if not isinstance(key, str) or not isinstance(value, str) or not value.strip():
            out.append("toolchain: every member must be a non-empty version string")
    return out


def check_one(path: Path, data: dict) -> list[str]:
    """Returns the list of contract violations for one result."""
    problems: list[str] = []

    # §3 role × phase applies only to new v3 records. Historical v2 records
    # are not rewritten and are not retroactively assigned guessed metadata.
    schema = data.get("schema")
    if schema == SCHEMA_V3:
        role = data.get("role")
        phase = data.get("phase")
        if role not in ROLES:
            problems.append(f"§3: v3 role must be one of {sorted(ROLES)}, got {role!r}")
        if phase not in PHASES:
            problems.append(f"§3: v3 phase must be one of {sorted(PHASES)}, got {phase!r}")
        if role == "validation" and phase == "confirmatory":
            problems.append("§3: validation cannot be confirmatory under the current lab policy")
    elif schema not in (SCHEMA_V2, None):
        problems.append(f"schema: unsupported result schema {schema!r}")

    # §1 arithmetic
    arithmetic = data.get("arithmetic")
    if not arithmetic:
        problems.append("§1: no arithmetic (must be written before the run)")
    elif not isinstance(arithmetic, dict) or not arithmetic:
        problems.append("§1: arithmetic is empty")

    # §2 controls
    #
    # The contract requires the three tests to be RECORDED, not to pass. A test
    # that failed is a result — the verdict must then be `failed` or `void`, and
    # that is checked under §4. Recording a failed test is doing the work
    # correctly; omitting it is the defect.
    controls = data.get("controls") or {}
    missing = [t for t in CONTROL_TESTS if t not in controls]
    if missing:
        problems.append(f"§2: missing control tests: {', '.join(missing)}")

    # §4 verdict
    verdict = data.get("verdict")
    if not verdict:
        problems.append("§4: no verdict (five outcomes, not two)")
    else:
        kind = verdict.get("kind")
        if kind not in VERDICTS:
            problems.append(f"§4: unknown verdict {kind!r}")
        # A failed control cannot be `passed` — that is the defect §4 exists for.
        if kind == "passed" and controls:
            failed = [t for t in CONTROL_TESTS if not controls.get(t, {}).get("passed", False)]
            if failed:
                problems.append(
                    f"§4: verdict is `passed` but controls failed: {', '.join(failed)}"
                )
        # And a failed control with a `failed` or `void` verdict is correct.
        #
        # A `failed` verdict with every control passing is allowed only when the
        # verdict itself says WHY the prediction missed.  That is the whole point
        # of §4: a failure is a result, not a shrug.  The explanation must be in
        # the verdict's `reason` and must be long enough to be a sentence rather
        # than a restatement of the numbers.
        if kind == "void":
            reason = str(verdict.get("reason") or "")
            if len(reason) < 120:
                problems.append(
                    "§4: verdict is `void` but the reason is too short to say why "
                    "the run is unusable"
                )
        # `not applicable` is not `void`: nothing was measured because there was
        # nothing to measure.  It still needs a reason, and the reason must name
        # the parameters at which the carrier is absent — otherwise the entry
        # reads as a claim about the world rather than about one point in it.
        if kind == "not applicable":
            reason = str(verdict.get("reason") or "")
            if len(reason) < 120:
                problems.append(
                    "§4: verdict is `not applicable` but the reason is too short "
                    "to say what is absent and at which parameters"
                )
        if kind in ("failed", "void") and controls:
            failed = [t for t in CONTROL_TESTS if not controls.get(t, {}).get("passed", False)]
            if not failed and kind == "failed":
                reason = str(verdict.get("reason") or "")
                if "EXPLAINED:" not in reason or len(reason) < 120:
                    problems.append(
                        "§4: verdict is `failed` but every control passed — "
                        "the failure is unexplained (add `EXPLAINED: ...` to the "
                        "verdict reason saying why the prediction missed)"
                    )

    # A `void` verdict with a stated reason is a closed record: the run is kept
    # as history and declares itself unusable.  Its numbers are not evidence, so
    # demanding hashes or a verdict that agrees with its controls would be
    # asking a dead run to be alive.  The reason is what makes this honest --
    # `void` with no reason is just a deletion that kept the file.
    void_with_reason = (
        verdict
        and verdict.get("kind") == "void"
        and len(str(verdict.get("reason") or "")) >= 120
        and ("VOID:" in str(verdict.get("reason")) or "EXPLAINED:" in str(verdict.get("reason")))
    )

    # §5 hashes
    #
    # Rule 5 says "two arms with the same hash are one arm".  That is a warning
    # about a *false* contrast: if two arms were meant to differ and their
    # dynamics are identical, the difference was never tested.
    #
    # But an experiment may deliberately contain arms that are *supposed* to
    # coincide -- a control arm.  EXP-37 varies `move_cost` under `stay`, and
    # `stay` never moves, so all four `stay` arms are the same run by
    # construction.  Reporting that as a violation would push an author to
    # delete the very arm that proves the parameter is inert.
    #
    # So the experiment declares which arms are allowed to coincide, in
    # `expected_coincident` (a list of arm-key groups).  A collision inside a
    # declared group is fine; any other collision is a violation.
    hashes = data.get("hashes") or {}
    if not hashes and not void_with_reason:
        problems.append("§5: no dynamics hashes")
    elif hashes:
        groups = data.get("expected_coincident") or []
        allowed = set()
        for g in groups:
            allowed.add(frozenset(g))
        seen: dict[str, list[str]] = {}
        for k, v in hashes.items():
            seen.setdefault(v, []).append(k)
        for h, keys in seen.items():
            if len(keys) < 2:
                continue
            if frozenset(keys) in allowed:
                continue
            problems.append(
                "§5: arms %s share hash %s — they are one arm (declare them in "
                "`expected_coincident` if that is intended)" % (sorted(keys), h)
            )

    # §6 limitations
    if not data.get("limitations"):
        problems.append("§6: no limitations (what this does not prove)")

    # B6 (PLAN-AUDIT-MERGE-2026-11-30): confirmatory design discipline.
    # Legacy records are grandfathered — the fields are required only for
    # records created at or after result_module.CONFIRMATORY_STRICT_SINCE —
    # but whenever a new field is present on ANY record its shape is
    # validated: a malformed held_out/optimal_set/log_bf is a defect at any
    # age.
    strict_confirmatory = _is_strict_confirmatory(data)
    problems.extend(_check_environment(data, strict_confirmatory))
    problems.extend(_check_held_out(data, strict_confirmatory))
    problems.extend(_check_optimal_set(data, strict_confirmatory))
    problems.extend(_check_log_bf(data, strict_confirmatory))
    problems.extend(_check_toolchain(data, _is_strict_toolchain(data)))

    return problems


def main() -> int:
    commit_test_problems = run_commit_pin_tests()
    if commit_test_problems:
        print("FAIL model_commit provenance selftest")
        for problem in commit_test_problems:
            print(f"     {problem}")
        return 1
    if not RESULTS.exists():
        print("results/ does not exist — nothing to check.")
        return 0

    checked = 0
    bad = 0
    skipped = 0
    for path in sorted(RESULTS.rglob("run-*.json")):
        # `_archive/` holds runs recorded before the contract existed. They are
        # kept as history, not as evidence — checking them would only re-report
        # the same known defect forever.
        if "_archive" in path.parts:
            skipped += 1
            continue
        if "experiments" in path.parts:
            # Accepted lab bundles (`experiments/EXP-*`) are pinned by the lab
            # integration chain: byte-identity in the blob store, not the
            # model-run record contract. Their `run-plan.json` is a plan,
            # not a recorded model run.
            skipped += 1
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            # An unparseable result file is a contract violation, not a file to
            # skip: a gate that passes on a corrupted artifact is the exact
            # defect PROTOCOL.md 12.1 exists to prevent (round 6, item 1).
            bad += 1
            print(f"FAIL {path.relative_to(ROOT)}")
            print(f"     cannot parse: {e}")
            continue
        checked += 1
        problems = check_one(path, data)
        rel = path.relative_to(ROOT)
        if problems:
            bad += 1
            print(f"FAIL {rel}")
            for p in problems:
                print(f"     {p}")
        else:
            print(f"OK   {rel}")

    print()
    print(f"Проверено: {checked}, нарушений: {bad}")
    if skipped:
        print(f"Пропущено (results/_archive/ до контракта + бандлы experiments/ lab): {skipped}")
    if bad:
        print()
        print("Нарушения — это не ошибка скрипта. Это результаты, записанные")
        print("до того, как контракт стал обязательным. Их надо либо")
        print("переделать, либо пометить как `void` с причиной.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
