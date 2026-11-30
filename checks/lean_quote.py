"""Мост claims -> паспорта и laws: model_id и lean_quote проверяемы машиной (B2).

## Зачем

У claim-узлов два поля (PLAN-AUDIT-MERGE, B2):

- `model_id` — ссылка на паспорт модели B1: docs/models/<model_id>.md.
  Ловит ссылку на несуществующий паспорт.
- `lean_quote` — точная строка заключения теоремы; ищется дословно
  в laws/**/*.lean (кроме laws/.lake/): дрейф формулировки и «теорема о
  другой модели» становятся красным гейтом, а не мнением.

Наличие полей не обязательно: не каждый claim маппится на паспорт или
формализацию (бюджетные LP-модели и литературные пороги паспортов не
имеют); корректность присутствующих полей обязательна и fail-closed.

Витрина вместо удаления (B2): узлы no-link/no-source/frontier НЕ
удаляются; чистка — только доказанных дубликатов (invariant duplicate
text в kg/kg.py).

## Запуск

    python3 checks/lean_quote.py
    python3 checks/lean_quote.py --selftest
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = ROOT / "kg" / "claims.jsonl"
NODES = ROOT / "kg" / "nodes.jsonl"
MODELS = ROOT / "docs" / "models"
LAWS = ROOT / "laws"


def claim_sources() -> dict[tuple[str, str], dict]:
    """Все claim-записи из обоих слоёв: источник и витрина."""
    seen: dict[tuple[str, str], dict] = {}
    for path in (CLAIMS, NODES):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                node = json.loads(line)
            except ValueError:
                continue
            if node.get("kind") == "claim" and isinstance(node.get("id"), str):
                seen[(path.name, node["id"])] = node
    return seen


def law_texts(laws_dir: Path) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if not laws_dir.exists():
        return out
    for path in sorted(laws_dir.rglob("*.lean")):
        if ".lake" in path.parts:
            continue
        out.append((str(path.relative_to(ROOT)), path.read_text(encoding="utf-8", errors="replace")))
    return out


def run(claims: dict[tuple[str, str], dict], models_dir: Path,
        laws: list[tuple[str, str]]) -> tuple[int, list[str]]:
    problems: list[str] = []
    checked = 0
    for (src, cid), node in sorted(claims.items()):
        model_id = node.get("model_id")
        quote = node.get("lean_quote")
        if model_id is None and quote is None:
            continue
        checked += 1
        if model_id is not None:
            if not isinstance(model_id, str) or not model_id or "/" in model_id or ".." in model_id:
                problems.append(f"{cid}: model_id обязан быть непустым простым именем ({src})")
            elif not (models_dir / f"{model_id}.md").exists():
                problems.append(f"{cid}: model_id={model_id}: паспорта docs/models/{model_id}.md нет ({src})")
        if quote is not None:
            if not isinstance(quote, str) or not quote.strip():
                problems.append(f"{cid}: lean_quote обязан быть непустой строкой ({src})")
            elif not any(quote in text for _, text in laws):
                problems.append(f"{cid}: lean_quote не найден дословно в laws/**/*.lean ({src})")
    print(f"claims с model_id/lean_quote: {checked} (источники: claims.jsonl + nodes.jsonl)")
    for p in problems:
        print(f"FAIL {p}")
    return (1 if problems else 0), problems


def selftest() -> int:
    ok_all = True
    with tempfile.TemporaryDirectory(prefix="lean-quote-") as tmp:
        models = Path(tmp) / "models"
        models.mkdir()
        (models / "organ.md").write_text("# passport\n", encoding="utf-8")
        laws = [("laws/Medium/X.lean", "theorem t :\n    x8 = 8 * x := by\n")]
        good = {("claims.jsonl", "C-001"): {"id": "C-001", "kind": "claim",
                                            "model_id": "organ", "lean_quote": "x8 = 8 * x := by"}}
        rc, problems = run(good, models, laws)
        ok_good = rc == 0 and not problems
        print(f"  {'ok  ' if ok_good else 'FAIL'} корректные model_id + lean_quote зелёные")
        ok_all = ok_all and ok_good

        bad_model = {("claims.jsonl", "C-002"): {"id": "C-002", "kind": "claim", "model_id": "ghost"}}
        rc, problems = run(bad_model, models, laws)
        ok_model = rc == 1 and any("паспорта" in p for p in problems)
        print(f"  {'ok  ' if ok_model else 'FAIL'} model_id без паспорта ловится")
        ok_all = ok_all and ok_model

        drifted = {("claims.jsonl", "C-003"): {"id": "C-003", "kind": "claim",
                                               "lean_quote": "x8 = 9 * x := by"}}
        rc, problems = run(drifted, models, laws)
        ok_drift = rc == 1 and any("не найден" in p for p in problems)
        print(f"  {'ok  ' if ok_drift else 'FAIL'} дрейф lean_quote ловится")
        ok_all = ok_all and ok_drift

        empty = {("nodes.jsonl", "C-004"): {"id": "C-004", "kind": "claim"}}
        rc, problems = run(empty, models, laws)
        ok_free = rc == 0 and not problems
        print(f"  {'ok  ' if ok_free else 'FAIL'} claim без полей ничего не требует")
        ok_all = ok_all and ok_free
    print(f"selftest: {'ok' if ok_all else 'провал'}")
    return 0 if ok_all else 1


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    rc, _ = run(claim_sources(), MODELS, law_texts(LAWS))
    if rc == 0:
        print("Мост claims -> паспорта/laws: model_id и lean_quote проверены")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
