#!/usr/bin/env python3
"""GC-1: агрегатор покрытия гейта — кто в гейте, кто легаси, кто сирота.

Схема `gate-coverage/v1`. Детерминизм: никаких mtime и «сейчас», входы — только
`run.sh`, `checks/LEGACY.txt` и список `checks/*.py`; артефакт несёт их sha256.

Классификация каждого `checks/*.py`:

    gate       строка `preflight_check ... checks/<name>.py` в `run.sh` или
             вызов `python3 checks/<name>.py` в теле run.sh
    imported   имя модуля встречается в другом `checks/*.py` или `tools/*.py`
    legacy     назван в `checks/LEGACY.txt` (исторический зонд)
    orphan     ни то, ни другое, ни третье — файл, о котором nobody знает: ДЕФЕКТ

Режимы:

    --write     перезаписать docs/GATE-COVERAGE.json
    --json      напечатать артефакт
    --dups      повторные метки/команды в гейте — красное
    --selftest  обе стороны на синтетическом дереве
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUN = ROOT / "run.sh"
LEGACY = ROOT / "checks/LEGACY.txt"
CHECKS = ROOT / "checks"
OUT = ROOT / "docs/GATE-COVERAGE.json"
CALL_RE = re.compile(r"^\s*preflight_check\s+(\S+)\s+(.+?)\s*$")
BODY_CALL_RE = re.compile(r"python3\s+checks/([A-Za-z0-9_./-]+\.py)")
INSTRUMENT_RE = re.compile(r"((?:checks|tools)/[A-Za-z0-9_./-]+\.py)")
SCHEMA = "gate-coverage/v1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def census(root: pathlib.Path = ROOT) -> dict:
    run_text = (root / "run.sh").read_text(encoding="utf-8")
    legacy_names = set()
    legacy = root / "checks/LEGACY.txt"
    if legacy.is_file():
        for line in legacy.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                legacy_names.add(line.split("—")[0].strip())
    gate_labels: dict[str, str] = {}
    gate_instruments: dict[str, str] = {}
    for line in run_text.splitlines():
        code = line.split("#", 1)[0]
        match = CALL_RE.match(code)
        if not match:
            continue
        label, command = match.group(1), match.group(2)
        if label in gate_labels and gate_labels[label] != command:
            raise ValueError(f"дублирующая метка гейта: {label}")
        gate_labels.setdefault(label, command)
        found = INSTRUMENT_RE.search(command)
        if found and found.group(1).startswith("checks/"):
            gate_instruments.setdefault(found.group(1), label)
    # вызов python3 checks/<name>.py в теле run.sh — тоже исполнение гейтом,
    # даже если строки preflight_check у прибора нет
    for line in run_text.splitlines():
        code = line.split("#", 1)[0]
        for body_call in BODY_CALL_RE.finditer(code):
            gate_instruments.setdefault("checks/" + body_call.group(1), "run-body")
    units: dict[str, str] = {}
    for path in sorted((root / "checks").glob("*.py")):
        rel = "checks/" + path.name
        if rel in gate_instruments:
            units[rel] = "gate"
        else:
            module = path.stem
            imported = False
            for other in list((root / "checks").glob("*.py")) + list((root / "tools").glob("*.py")):
                if other == path:
                    continue
                try:
                    source = other.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if re.search(r"\b" + re.escape(module) + r"\b", source):
                    imported = True
                    break
            units[rel] = ("imported" if imported
                          else ("legacy" if (rel in legacy_names or path.name in legacy_names) else "orphan"))
    payload = {
        "schema": SCHEMA,
        "inputs_sha256": {
            # версия самого переписчика: правка инструмента обязана менять артефакт,
            # иначе дата артефакта отстаёт и проверка артефактов краснеет справедливо
            # в фиксстурах selftest переписчика может не быть — тогда None
            "tools/gate_coverage.py": sha256_bytes(
                (root / "tools/gate_coverage.py").read_bytes())
            if (root / "tools/gate_coverage.py").is_file() else None,
            "run.sh": sha256_bytes(run_text.encode("utf-8")),
            "checks/LEGACY.txt": sha256_bytes(legacy.read_bytes()) if legacy.is_file() else None,
            "checks_listing": sha256_bytes(
                json.dumps(sorted(p.name for p in (root / "checks").glob("*.py"))).encode("utf-8")),
        },
        "gate_lines": len(gate_labels),
        "instruments": len(gate_instruments),
        "units": units,
        "by_kind": {kind: sum(1 for v in units.values() if v == kind)
                    for kind in ("gate", "imported", "legacy", "orphan")},
    }
    return payload


def duplicates() -> list[str]:
    problems = []
    seen_label: dict[str, str] = {}
    seen_command: dict[str, str] = {}
    for line in RUN.read_text(encoding="utf-8").splitlines():
        match = CALL_RE.match(line.split("#", 1)[0])
        if not match:
            continue
        label, command = match.group(1), match.group(2)
        if label in seen_label and seen_label[label] != command:
            problems.append(f"метка {label} дважды с разными командами: {seen_label[label]} / {command}")
        if command in seen_command and seen_command[command] != label:
            problems.append(f"команда {command} дважды: {seen_command[command]} / {label}")
        seen_label.setdefault(label, command)
        seen_command.setdefault(command, label)
    return problems


def write(root: pathlib.Path = ROOT) -> int:
    payload = census(root)
    # артефакт пишется именованной константой OUT — checks/tool_artifacts.py (P-009)
    # обязан видеть путь выхода; в тестовой фиксуре путь свой, а не живой OUT
    target = OUT if root == ROOT else root / "docs/GATE-COVERAGE.json"
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"записано docs/GATE-COVERAGE.json: приборов {payload['instruments']}, "
          f"юнитов {len(payload['units'])}, "
          + ", ".join(f"{kind} {count}" for kind, count in payload["by_kind"].items()))
    return 0 if not payload["by_kind"]["orphan"] else 1


def selftest() -> int:
    import tempfile

    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "checks").mkdir()
        (root / "docs").mkdir()
        (root / "run.sh").write_text(
            "preflight_check doc_links python3 checks/doc_links.py\n"
            "preflight_check doc_links_selftest python3 checks/doc_links.py --selftest\n",
            encoding="utf-8")
        (root / "checks" / "doc_links.py").write_text("print('x')\n", encoding="utf-8")
        (root / "checks" / "old_probe.py").write_text("print('y')\n", encoding="utf-8")
        (root / "checks" / "LEGACY.txt").write_text(
            "old_probe.py — исторический зонд\n", encoding="utf-8")
        (root / "checks" / "orphan.py").write_text("print('z')\n", encoding="utf-8")
        payload = census(root)
        if payload["by_kind"] != {"gate": 1, "imported": 0, "legacy": 1, "orphan": 1}:
            failures.append(f"классификация неверна: {payload['by_kind']}")
        code = write(root)
        if code != 1:
            failures.append(f"сиропа обязана краснить --write: rc={code}")
        (root / "checks" / "orphan.py").unlink()
        code = write(root)
        if code != 0:
            failures.append("после удаления сироты обязано быть зелено")
        (root / "run.sh").write_text(
            "preflight_check a python3 checks/doc_links.py\n"
            "preflight_check a python3 checks/old_probe.py\n", encoding="utf-8")
        try:
            census(root)
            failures.append("дублирующая метка с разными командами обязана падать")
        except ValueError:
            pass
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "checks").mkdir()
        (root / "docs").mkdir()
        (root / "checks" / "gchost.py").write_text("print(1)\n", encoding="utf-8")
        # вызов в теле run.sh — гейт
        (root / "run.sh").write_text(
            "if [ -f checks/gchost.py ]; then python3 checks/gchost.py; fi\n",
            encoding="utf-8")
        payload = census(root)
        if payload["by_kind"]["gate"] != 1:
            failures.append(f"вызов в теле run.sh обязан считаться гейтом: {payload['by_kind']}")
        # упоминание без вызова — не гейт
        (root / "run.sh").write_text(
            "if [ -f checks/gchost.py ]; then echo x; fi\n"
            "# python3 checks/gchost.py\n", encoding="utf-8")
        payload = census(root)
        if payload["by_kind"] != {"gate": 0, "imported": 0, "legacy": 0, "orphan": 1}:
            failures.append(f"упоминание без вызова не обязано быть гейтом: {payload['by_kind']}")
    if failures:
        print("selftest: КРАСНОЕ")
        for failure in failures:
            print("  -", failure)
        return 1
    print("selftest: OK (классификация, сирота краснит, дубликатор ругается)")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--dups", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.dups:
        problems = duplicates()
        if problems:
            print("ДУБЛИ: " + "; ".join(problems))
            return 1
        print("дублей меток и команд в гейте нет")
        return 0
    if args.json:
        print(json.dumps(census(), ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.write:
        return write()
    payload = census()
    print(f"gate-coverage: приборов {payload['instruments']}, юнитов checks {len(payload['units'])}, "
          + ", ".join(f"{kind} {count}" for kind, count in payload["by_kind"].items()))
    if payload["by_kind"]["orphan"]:
        print("КРАСНОЕ: в checks/ есть файлы, о которых nobody знает (не в гейте, не импортируются, "
              "не легаси): " + ", ".join(sorted(k for k, v in payload["units"].items() if v == "orphan")[:6]))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
