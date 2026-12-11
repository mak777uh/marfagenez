#!/usr/bin/env python3
"""checks/header_invariant.py — модуль обязан назвать закон, прибором которого он служит.

## Зачем

Аудит по правилам GRACE 7 (цикл 1228, docs/audit/2026-12-11-GRACE7.md §1) нашёл единственное
полностью отсутствующее звено доказательной цепочки: закон и код жили отдельно. 17 законов
перепрогоняются, у каждого назван прибор — но сам прибор не говорил, какому закону служит, и
связь «строка кода изменилась → закон устоял или нет» держалась памятью агента.

## Правило

В шапке модуля -- строка `//! Инвариант: <id закона> — <утверждение одной фразой>`. Обязанность
выводится из реестра, а не из списка в чеке: если закон называет модуль своим прибором
(`instruments`), этот модуль обязан нести анкер на этот закон. Подложить пустой список нельзя.

Три вида находок:
  1. анкер называет закон, которого нет в реестре;
  2. анкер называет закон, прибор которого -- другой файл (украшение: модуль не служит этому
     закону);
  3. модуль назван прибором закона, но анкера на него нет.

## Использование

    python3 checks/header_invariant.py
    python3 checks/header_invariant.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import tempfile

ANCHOR = re.compile(r"^//!\s*Инвариант:\s*(L-[A-Z0-9-]+)\s*[—-]\s*(\S.*)$")
MIN_TEXT = 15


def anchors(text: str) -> list[tuple[str, str]]:
    out = []
    for line in text.splitlines():
        hit = ANCHOR.match(line.strip())
        if hit:
            out.append((hit.group(1), hit.group(2).strip()))
    return out


def problems(src: pathlib.Path, registry: dict, required_from_laws: bool = True) -> list[str]:
    laws = {law["id"]: law for law in registry.get("laws", [])}
    found: list[str] = []
    required: dict[str, list[str]] = {}
    if required_from_laws:
        for law in laws.values():
            for inst in law.get("instruments", []):
                if inst.startswith("core/src/") and inst.endswith(".rs"):
                    required.setdefault(inst, []).append(law["id"])
    seen: dict[str, set[str]] = {}
    for path in sorted(src.glob("*.rs")):
        rel = f"core/src/{path.name}"
        got = anchors(path.read_text(encoding="utf-8"))
        seen[rel] = {law_id for law_id, _ in got}
        for law_id, text in got:
            if law_id not in laws:
                found.append(f"{rel}: анкер на закон {law_id}, которого нет в реестре")
                continue
            if len(text) < MIN_TEXT:
                found.append(f"{rel}: анкер {law_id} короче {MIN_TEXT} символов — это не утверждение")
            inst = laws[law_id].get("instruments", [])
            if rel not in inst:
                found.append(
                    f"{rel}: называет закон {law_id}, но прибор закона — {inst or 'не назван'}"
                )
    for rel, law_ids in sorted(required.items()):
        for law_id in law_ids:
            if law_id not in seen.get(rel, set()):
                found.append(f"{rel}: закон {law_id} называет этот модуль прибором, а анкера нет")
    return found


def selftest() -> int:
    good_law = {"id": "L-TEST-1", "instruments": ["core/src/world.rs"]}
    registry = {"laws": [good_law]}
    ok_line = "//! Инвариант: L-TEST-1 — пул на потолке равносилен нулевой работе линии"
    bad: list[tuple[str, str]] = [
        ("мир без анкера", "//! просто шапка\n"),
        ("неизвестный закон", "//! Инвариант: L-NOPE-9 — что-то достаточно длинное\n"),
        (
            "короткий анкер",
            "//! Инвариант: L-TEST-1 — коротко\n",
        ),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "world.rs").write_text(ok_line + "\n", encoding="utf-8")
        if problems(root, registry):
            print("SELFTEST FAIL: правильный анкер не принят")
            return 1
        for name, body in bad:
            (root / "world.rs").write_text(body, encoding="utf-8")
            if not problems(root, registry):
                print(f"SELFTEST FAIL: {name} не покраснел")
                return 1
        (root / "other.rs").write_text(ok_line + "\n", encoding="utf-8")
        (root / "world.rs").write_text(ok_line + "\n", encoding="utf-8")
        if not problems(root, registry):
            print("SELFTEST FAIL: чужой модуль с чужим анкером не покраснел")
            return 1
        print("SELFTEST: 5 ok, 0 bad")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    repo = pathlib.Path(__file__).resolve().parents[1]
    registry = json.loads((repo / "lab/laws-from-literature.json").read_text(encoding="utf-8"))
    found = problems(repo / "core" / "src", registry)
    total = sum(len(anchors(p.read_text(encoding="utf-8"))) for p in (repo / "core" / "src").glob("*.rs"))
    if found:
        print("HEADER_INVARIANT_RED:")
        for line in found:
            print(f"  {line}")
        return 1
    print(f"HEADER_INVARIANT_GREEN: анкеров {total}, законов {len(registry.get('laws', []))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
