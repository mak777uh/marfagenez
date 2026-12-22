"""tools/strict_support.py — доля строгой опоры (кандидат M-02, audit §6.2).

Определение (аудит 01.12, §4.6): строгая опора = доля записей, у которых
есть полный текст (full_text_examined) среди всех первичных записей (L+F).
Повторяет наблюдение «~12%»: 18/144 ≈ 12,5%.

    python3 tools/strict_support.py            # check
    python3 tools/strict_support.py --write    # обновить docs/agent/STRICT-SUPPORT.md
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
COV = ROOT / "literature" / "coverage.json"
OUT = ROOT / "docs" / "agent" / "STRICT-SUPPORT.md"


def compute() -> dict:
    cov = json.loads(COV.read_text(encoding="utf-8"))
    by_level = cov.get("by_level") or {}
    full = int(by_level.get("full_text_examined", 0))
    records = int(cov.get("records", 0))
    formulas = 0
    l_nodes = 0
    nodes = ROOT / "kg" / "nodes.jsonl"
    if nodes.exists():
        for line in nodes.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            n = json.loads(line)
            if n.get("kind") == "formula":
                formulas += 1
    claims = ROOT / "kg" / "claims.jsonl"
    if claims.exists():
        for line in claims.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            if json.loads(line).get("id", "").startswith("L-"):
                l_nodes += 1
    denom = records + formulas
    return {
        "full_text_examined": full,
        "records": records,
        "formulas": formulas,
        "l_nodes": l_nodes,
        "denominator": denom,
        "strict_support": round(full / denom, 4) if denom else None,
    }


def render(m: dict) -> str:
    pct = m["strict_support"]
    pct_s = ("%.1f%%" % (pct * 100)).replace(".", ",") if pct is not None else "—"
    L = [
        "# СТРОГАЯ ОПОРА — генерируется, не редактировать руками",
        "",
        "> Определение: `full_text_examined / (records + formulas)`. Кандидат M-02 (§6.2).",
        "> Генерируется `python3 tools/strict_support.py --write`.",
        "",
        "| метрика | значение |",
        "|---|---|",
        "| full_text_examined | " + str(m["full_text_examined"]) + " |",
        "| records (литература) | " + str(m["records"]) + " |",
        "| формулы в KG | " + str(m["formulas"]) + " |",
        "| знаменатель | " + str(m["denominator"]) + " |",
        "| **строгая опора** | **" + pct_s + "** |",
        "",
    ]
    return "\n".join(L)


def main(argv: list[str]) -> int:
    m = compute()
    if "--write" in argv:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(render(m), encoding="utf-8")
        print("записано: " + str(OUT))
        return 0
    if OUT.exists():
        cur = OUT.read_text(encoding="utf-8")
        if cur != render(m):
            print("STRICT-SUPPORT: файл устарел — запусти --write")
            return 1
        print("STRICT-SUPPORT: свежий")
        return 0
    print("STRICT-SUPPORT: файла нет — запусти --write")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
