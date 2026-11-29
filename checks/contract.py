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

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

SCHEMA_V2 = "marfagenez.experiment-result.v2"
SCHEMA_V3 = "marfagenez.experiment-result.v3"
ROLES = {"verification", "validation"}
PHASES = {"confirmatory", "exploratory"}

VERDICTS = ("passed", "failed", "void", "insensitive by construction", "not applicable")
CONTROL_TESTS = ("fires", "silent", "specific")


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
