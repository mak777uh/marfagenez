#!/usr/bin/env python3
"""checks/lean_index_carry.py — отрицательный контроль правила «verbatim carry».

## Зачем

`lab/lean_formula_index.py` запрещал ЛЮБОЕ совпадение полного имени декларации.
Конвенция репозитория другое разрешает: модуль вправе нести чужой блок
**verbatim** (шапка `laws/Medium/GammaAnchor.lean`: «self-contained: carries the
eight BmSpectrum v9 lemmas verbatim»), и Lean видит имена помодульно. С 02.12
такие файлы появились, пересборка индекса стала невозможна — и никто не заметил,
потому что гейт звал валидатор без привязки к HEAD, а тот молчал предупреждением
`W003`. Итог: 805 деклараций в индексе против 1264 в дереве, треть Lean-контура
невидима приборам (цикл 1322).

## Что проверяет

Правило разделено надвое, и оба плеча проверяются на реальном индексаторе в
одноразовом git-дереве (не на копии логики — иначе прибор валидирует себя):

  * одинаковый текст заголовка + один `kind` → **carry**: одна запись в индексе,
    источники названы в `carried_verbatim_in`, сводка в `duplicate_carries`;
  * разный текст под одним именем → **падение** (exit 2, «conflicting declarations»).

Usage:
    python3 checks/lean_index_carry.py --selftest
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEXER = ROOT / "lab" / "lean_formula_index.py"

CARRY = """import Mathlib

namespace Medium

theorem carry_lemma (n : Nat) : n = n := by rfl

end Medium
"""

DIVERGENT = """import Mathlib

namespace Medium

theorem carry_lemma (n m : Nat) : n = m := by rfl

end Medium
"""


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-c", "user.email=check@local", "-c", "user.name=carry-check", *args],
        cwd=repo, text=True, capture_output=True, check=False,
    )


def build_fixture(repo: Path) -> None:
    (repo / "laws" / "Medium").mkdir(parents=True)
    (repo / "kg").mkdir()
    (repo / "lab").mkdir()
    (repo / "laws" / "lean-toolchain").write_text("leanprover/lean4:v4.9.0\n", encoding="utf-8")
    (repo / "laws" / "lake-manifest.json").write_text('{"packages": []}\n', encoding="utf-8")
    (repo / "kg" / "nodes.jsonl").write_text(
        '{"id": "F-1", "kind": "formula", "label": "x", "data": {"statement": "x"}}\n', encoding="utf-8")
    (repo / "lab" / "lean-formula-links.json").write_text(
        '{"schema": "lean-formula-links/v1", "links": []}\n', encoding="utf-8")
    (repo / "laws" / "Medium" / "A.lean").write_text(CARRY, encoding="utf-8")
    (repo / "laws" / "Medium" / "B.lean").write_text(CARRY, encoding="utf-8")
    git(repo, "init", "-q", ".")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "fixture: verbatim carry")


def run_indexer(repo: Path, out: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(INDEXER), "--repo", str(repo), "--output", str(out)],
        text=True, capture_output=True, check=False,
    )


def selftest() -> int:
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="lean-carry-") as tmp:
        repo = Path(tmp) / "repo"
        build_fixture(repo)

        out = repo / "index-carry.json"
        proc = run_indexer(repo, out)
        if proc.returncode != 0:
            problems.append(f"carry rejected: rc={proc.returncode} {proc.stderr.strip()[:200]}")
        elif not out.exists():
            problems.append("carry: index artifact not written")
        else:
            index = json.loads(out.read_text(encoding="utf-8"))
            names = [d.get("full_name") for d in index.get("declarations") or []]
            if names != ["Medium.carry_lemma"]:
                problems.append(f"carry: expected one entry, got {names}")
            carries = index.get("duplicate_carries") or []
            if len(carries) != 1 or len(carries[0].get("modules") or []) != 2:
                problems.append(f"carry: duplicate_carries not recorded: {carries}")
            decl = (index.get("declarations") or [{}])[0]
            if (decl.get("carried_verbatim_in") or []) != ["Medium.B"]:
                problems.append(f"carry: carried_verbatim_in={decl.get('carried_verbatim_in')}")

        (repo / "laws" / "Medium" / "B.lean").write_text(DIVERGENT, encoding="utf-8")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "fixture: divergent statement under one name")
        proc = run_indexer(repo, repo / "index-divergent.json")
        if proc.returncode != 2:
            problems.append(f"divergence not rejected: rc={proc.returncode}")
        if "conflicting declarations share one name" not in (proc.stderr or ""):
            problems.append(f"divergence message missing: {proc.stderr.strip()[:200]}")

    if problems:
        print("LEAN_CARRY_SELFTEST: FAIL")
        for item in problems:
            print(f"  - {item}")
        return 1
    print("LEAN_CARRY_SELFTEST: OK (verbatim carry accepted, one entry; divergence rejected)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" not in argv:
        print(__doc__)
        return 2
    return selftest()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
