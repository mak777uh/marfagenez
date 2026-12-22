#!/usr/bin/env python3
"""GC-1: свежесть артефакта покрытия и храповик против `docs/GATE-COVERAGE-BASELINE.json`.

Два вопроса, оба машинные:

    F1  docs/GATE-COVERAGE.json — про ЭТО дерево: sha256 входов (run.sh, LEGACY.txt,
        список checks/*.py) совпадает с пересчитанным
    F2  храповик: в гейте не может стать меньше приборов, сирот — больше, чем в базовой
        записи. Регресс — красное; ЛУЧШЕ базовой тоже красное: «опусти/подними потолок»,
        потому что база, которая не следует за фактом, сама становится ложью

База пишется main'ом на живом дереве (`--write-baseline`) и правится руками только с
названной причиной в самой записи.

    python3 checks/gate_coverage_fresh.py
    python3 checks/gate_coverage_fresh.py --write-baseline
    python3 checks/gate_coverage_fresh.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gate_coverage as gc  # noqa: E402

BASELINE = ROOT / "docs/GATE-COVERAGE-BASELINE.json"
ARTIFACT = ROOT / "docs/GATE-COVERAGE.json"
MAX_NAMED = 8


def judge(payload: dict, baseline: dict, root: pathlib.Path = ROOT) -> tuple[list[str], dict]:
    errors: list[str] = []
    live = gc.census(root)
    if payload.get("inputs_sha256") != live["inputs_sha256"]:
        errors.append("артефакт покрытия отстал от дерева: входы изменились, перезапусти "
                      "`python3 tools/gate_coverage.py --write`")
    stats = {"gate": live["by_kind"]["gate"], "orphan": live["by_kind"]["orphan"]}
    base = {"gate": int(baseline.get("gate", 0)), "orphan": int(baseline.get("orphan", 0))}
    if stats["gate"] < base["gate"]:
        errors.append(f"приборов в гейте {stats['gate']} < базовых {base['gate']} — из гейта что-то "
                      f"исчезло; вернуть или править базу с причиной")
    elif stats["gate"] > base["gate"]:
        errors.append(f"приборов в гейте {stats['gate']} > базовых {base['gate']} — стало лучше; "
                      f"подними базу до {stats['gate']} (храповик ходит только вперёд)")
    if stats["orphan"] > base["orphan"]:
        orphans = sorted(k for k, v in live["units"].items() if v == "orphan")
        named = [o for o in orphans if "checks/" + o.split("/")[-1] not in (payload.get("units") or {})
                 or (payload.get("units") or {}).get(o) != "orphan"]
        errors.append(f"сирот {stats['orphan']} > базовых {base['orphan']} — новый файл checks/ без гейта, "
                      f"импорта и легаси: {orphans[:MAX_NAMED]}")
    elif stats["orphan"] < base["orphan"]:
        errors.append(f"сирот {stats['orphan']} < базовых {base['orphan']} — стало лучше; "
                      f"опусти базу до {stats['orphan']}")
    return errors, {"live": stats, "baseline": base}


def selftest() -> int:
    import shutil
    import tempfile

    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "checks").mkdir()
        (root / "docs").mkdir()
        (root / "tools").mkdir()
        # переписчик обязан существовать в фиксуре: артефакт несёт его версию
        shutil.copy(ROOT / "tools" / "gate_coverage.py", root / "tools" / "gate_coverage.py")
        (root / "run.sh").write_text("preflight_check a python3 checks/a.py\n", encoding="utf-8")
        (root / "checks" / "a.py").write_text("print(1)\n", encoding="utf-8")
        (root / "checks" / "LEGACY.txt").write_text("", encoding="utf-8")
        live = gc.census(root)
        payload = dict(live)
        good = {"gate": live["by_kind"]["gate"], "orphan": live["by_kind"]["orphan"]}
        cases = [
            ("свежий артефакт и факт = базе", payload, good, 0),
            ("артефакт отстал от дерева", dict(payload, inputs_sha256={"run.sh": "0" * 64}), good, 1),
            ("из гейта исчез прибор", payload, {"gate": good["gate"] + 1, "orphan": good["orphan"]}, 1),
            ("в гейте стало больше — подними базу", payload,
             {"gate": good["gate"] - 1, "orphan": good["orphan"]}, 1),
            ("появилась сирота", payload, {"gate": good["gate"], "orphan": good["orphan"] - 1}, 1),
            ("сирот стало меньше — опусти базу", payload,
             {"gate": good["gate"], "orphan": good["orphan"] + 1}, 1),
        ]
        for title, case_payload, base, expected in cases:
            errors, _ = judge(case_payload, base, root)
            code = 0 if not errors else 1
            status = "ok" if code == expected else f"ПРОВАЛ ({errors})"
            print(f"  {status:12s} {title}")
            if code != expected:
                failures.append(title)
    if failures:
        print(f"selftest: ПРОВАЛ {len(failures)} из {len(cases)}: {failures}")
        return 1
    print(f"selftest: OK ({len(cases)} случаев)")
    return 0


def run() -> tuple[int, str]:
    if not ARTIFACT.is_file():
        return 3, "gate_coverage_fresh: проверять нечего — нет docs/GATE-COVERAGE.json (запусти --write)"
    if not BASELINE.is_file():
        return 3, "gate_coverage_fresh: нет базы docs/GATE-COVERAGE-BASELINE.json — храповика нет"
    payload = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    errors, stats = judge(payload, baseline, ROOT)
    lines = [f"в гейте {stats['live']['gate']} (база {stats['baseline']['gate']}), "
             f"сирот {stats['live']['orphan']} (база {stats['baseline']['orphan']})"]
    if errors:
        lines.append("КРАСНОЕ: нарушений " + str(len(errors)))
        lines.extend("  " + message for message in errors)
        return 1, "\n".join(lines)
    lines.append("gate_coverage_fresh: зелено — артефакт свеж, храповик совпадает с фактом")
    return 0, "\n".join(lines)


def write_baseline() -> int:
    live = gc.census()
    baseline = {
        "note": "храповик покрытия: в гейте не меньше, сирот не больше; правится только вперёд, "
                "с причиной в самой записи",
        "measured_at_commit": __import__("subprocess").run(
            ["git", "-C", str(ROOT), "rev-parse", "--short=8", "HEAD"],
            capture_output=True, text=True).stdout.strip(),
        "gate": live["by_kind"]["gate"],
        "orphan": live["by_kind"]["orphan"],
    }
    BASELINE.write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"база записана: gate {baseline['gate']}, orphan {baseline['orphan']} "
          f"(коммит {baseline['measured_at_commit']})")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--write-baseline", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.write_baseline:
        return write_baseline()
    code, report = run()
    print(report)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
