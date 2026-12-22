#!/usr/bin/env python3
"""checks/elephant_map_coverage.py — каждая новая находка обязана быть названа в карте слона.

## Дефект, который это лечит

Карта `docs/ELEPHANT-MAP.md` — ручной документ, и на 14.12 она отставала на восемь находок: последняя
названная — `FINDING-2099`, а `2100–2107` не были названы вовсе. Ни одна проверка гейта за картой не
следила, то есть «карта ведётся» было намерением, а не правилом.

## Правило

Каждая находка с номером выше `BASELINE` обязана быть названа в карте строкой `FINDING-N` — либо в
содержательном пункте, либо в строке `не срез: FINDING-N` с причиной. Старые находки не требуются:
карта — срез, а не индекс.

## Флаги

    python3 checks/elephant_map_coverage.py            # проверка, rc=1 если находка не названа
    python3 checks/elephant_map_coverage.py --selftest  # доказывает, что проверка умеет краснеть

Без флагов — проверка: инструмент только читает.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAP = ROOT / "docs/ELEPHANT-MAP.md"
BASELINE = 2099


def findings(root):
    out = []
    for p in sorted((root / "docs").glob("FINDING-*.md")):
        m = re.search(r"FINDING-(\d+)", p.name)
        if m and int(m.group(1)) > BASELINE:
            out.append((int(m.group(1)), p.name))
    return sorted(out)


def named(text):
    return {int(n) for n in re.findall(r"FINDING-(\d+)", text)}


def check(root):
    mp = root / "docs/ELEPHANT-MAP.md"
    if not mp.exists():
        return ["ELEPHANT_MAP: нет файла карты"]
    have = named(mp.read_text(encoding="utf-8", errors="replace"))
    todo = [(n, name) for n, name in findings(root) if n not in have]
    if not todo:
        return []
    names = ", ".join(f"FINDING-{n}" for n, _ in todo)
    return [f"ELEPHANT_MAP_RED: {len(todo)} находок новее {BASELINE} не названы в карте: {names}"]


def selftest():
    import tempfile

    cases = []
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "docs").mkdir()
        (root / "docs/FINDING-2200.md").write_text("# x\n", encoding="utf-8")
        # 1. находка не названа — краснеет
        (root / "docs/ELEPHANT-MAP.md").write_text("карта без ссылок\n", encoding="utf-8")
        cases.append(("unnamed_red", bool(check(root))))
        # 2. находка названа — зелено
        (root / "docs/ELEPHANT-MAP.md").write_text("пункт: FINDING-2200\n", encoding="utf-8")
        cases.append(("named_green", not check(root)))
        # 3. старая находка не требуется
        (root / "docs/FINDING-2000.md").write_text("# y\n", encoding="utf-8")
        cases.append(("old_ignored", not check(root)))
        # 4. карты нет — краснеет, а не молчит
        (root / "docs/ELEPHANT-MAP.md").unlink()
        cases.append(("no_map_red", bool(check(root))))

    bad = [n for n, ok in cases if not ok]
    for n, ok in cases:
        print(("OK   " if ok else "FAIL ") + n)
    print(f"ELEPHANT_MAP_SELFTEST: {len(cases)} cases, {len(bad)} failures")
    return 0 if not bad else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    problems = check(ROOT)
    for p in problems:
        print(p)
    if problems:
        return 1
    n = len(findings(ROOT))
    print(f"ELEPHANT_MAP_OK: находок новее {BASELINE}: {n}, все названы в карте")
    return 0


if __name__ == "__main__":
    sys.exit(main())
