"""Мост laws/ <-> реестры: ссылки в заголовках .lean существуют.

## Зачем

Заголовки (`/-! ... -/`) в `laws/*.lean` ссылаются на инсайты (`I-NNN`) и
утверждения/опровержения (`C-NNN`). До сих пор связь существовала только в
README и коммит-сообщениях: теорема могла формализовать несуществующий или
переименованный узел, и никто бы не заметил. Этот скрипт делает её
проверяемой машиной:

- каждый `I-NNN` в `laws/**/*.lean` существует в `docs/INSIGHTS.md`;
- каждый `C-NNN` существует в `kg/nodes.jsonl` (kind=claim) или в
  `docs/CLAIMS.md` (исторический формат `C-NNNN`).

Обратное направление (инсайт ⇒ есть теорема) сознательно не проверяется:
не каждый собранный инсайт обязан быть формализован; ссылка в никуда —
дефект, отсутствие теоремы — нормальное состояние открытого инсайта.

## Запуск

    python3 checks/lean_refs.py
    python3 checks/lean_refs.py --selftest
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAWS = ROOT / "laws"
INSIGHTS = ROOT / "docs" / "INSIGHTS.md"
CLAIMS_DOC = ROOT / "docs" / "CLAIMS.md"
NODES = ROOT / "kg" / "nodes.jsonl"

REF_RE = re.compile(r"\b([IC]-\d{3,4})\b")
INSIGHT_HEADER_RE = re.compile(r"^##\s+(I-\d{3})\b", re.MULTILINE)
CLAIM_DOC_RE = re.compile(r"\b(C-\d{4})\b")


def law_files(laws_dir: Path) -> list[Path]:
    # Сборочный `.lake` — не наш код: на раннере это настоящий каталог с исходниками
    # Mathlib (локально симлинк, поэтому расхождение видно только на CI).
    return sorted(p for p in laws_dir.rglob("*.lean")
                  if p.is_file() and ".lake" not in p.parts)


def known_ids(insights: Path, claims_doc: Path, nodes: Path) -> set[str]:
    known: set[str] = set()
    if insights.exists():
        known.update(INSIGHT_HEADER_RE.findall(insights.read_text(encoding="utf-8")))
    if claims_doc.exists():
        known.update(CLAIM_DOC_RE.findall(claims_doc.read_text(encoding="utf-8")))
    if nodes.exists():
        for line in nodes.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                node = json.loads(line)
            except ValueError:
                continue
            if node.get("kind") == "claim" and isinstance(node.get("id"), str):
                known.add(node["id"])
    return known


def run(laws_dir: Path, insights: Path, claims_doc: Path, nodes: Path) -> tuple[int, list[str]]:
    known = known_ids(insights, claims_doc, nodes)
    problems: list[str] = []
    files = law_files(laws_dir)
    files_with_refs = 0
    refs_total = 0
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        refs = set(REF_RE.findall(text))
        if refs:
            files_with_refs += 1
            refs_total += len(refs)
        rel = path.relative_to(laws_dir.parent)
        for ref in sorted(refs):
            if ref not in known:
                problems.append(f"{rel}: {ref} не найден ни в одном реестре (INSIGHTS.md / CLAIMS.md / kg claims)")
    print(f"laws/*.lean: файлов {len(files)}, с ссылками I-/C-: {files_with_refs} (ссылок: {refs_total})")
    for p in problems:
        print(f"FAIL {p}")
    print(f"реестры: известных id {len(known)}")
    return (1 if problems else 0), problems


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="lean-refs-") as tmp:
        root = Path(tmp)
        laws = root / "laws"
        laws.mkdir()
        insights = root / "INSIGHTS.md"
        claims = root / "CLAIMS.md"
        nodes = root / "nodes.jsonl"
        (laws / "Good.lean").write_text("/-! insight I-001 and claims C-0002, C-002 -/", encoding="utf-8")
        (laws / "Bad.lean").write_text("/-! insight I-002 -/", encoding="utf-8")
        insights.write_text("# I\n## I-001 — open\n", encoding="utf-8")
        claims.write_text("C-0002: text\n", encoding="utf-8")
        nodes.write_text(json.dumps({"id": "C-002", "kind": "claim"}) + "\n", encoding="utf-8")
        rc, problems = run(laws, insights, claims, nodes)
        ok_dangling = rc == 1 and len(problems) == 1 and "I-002" in problems[0]
        insights.write_text("# I\n## I-001 — open\n## I-002 — open\n", encoding="utf-8")
        rc2, _ = run(laws, insights, claims, nodes)
        ok_green = rc2 == 0
        print(f"  {'ok  ' if ok_dangling else 'FAIL'} висячая ссылка ловится")
        print(f"  {'ok  ' if ok_green else 'FAIL'} после регистрации ссылка зелёная")
        return 0 if (ok_dangling and ok_green) else 1


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        result = selftest()
        print(f"selftest: {'ok' if result == 0 else 'провал'}")
        return result
    rc, _ = run(LAWS, INSIGHTS, CLAIMS_DOC, NODES)
    if rc == 0:
        print("Мост laws ↔ реестры: все ссылки существуют")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
