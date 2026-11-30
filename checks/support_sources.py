"""Опора записи — это сумма четырёх источников, а не один.

Три раза подряд вывод «у записи нет опоры» оказывался неверным, потому что проверялось одно поле:
сначала `math.checked`, потом пары сшивки, потом `lit_ref`. Этот файл механизирует правило:

    опора = evidence ∪ math.checked ∪ lit_ref ∪ пары сшивки

Проверяет только `claim` и `formula` со статусом `established`: у них опора обязана быть. Прогоны
(`experiment`) не проверяются — у них опора-прогон и это нормально.

Правило доступа (B5, PLAN-AUDIT-MERGE-2026-11-30): `secondary_only` и `none` НЕ поддерживают
`established`. Литературная ссылка считается опорой только если запись реестра имеет уровень
`full_text_examined` / `fragment_read` / `abstract_read`: вторичные источники и «не читал» не
прокладывают путь к установленному статусу. Краснеет только если у записи **вообще нет** ни одного
источника после применения правила доступа; слабая литературная опора при наличествующем другом
источнике видна в выводе, но не ошибка этой проверки (дальше — docs/STITCH-AUDIT.md).

Запуск: python3 checks/support_sources.py
"""

from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODES = ROOT / "kg" / "nodes.jsonl"
VERDICTS = ROOT / "docs" / "REDTEAM-STITCH-VERDICTS.json"
OVERRIDES = ROOT / "docs" / "STITCH-OVERRIDES.json"
REGISTRY = ROOT / "docs" / "ELEPHANT-LITERATURE.md"

SECTION_RE = re.compile(r"^### (L-\d{3}) · (.+)$", re.M)
BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.S)
LEVELS_OK = {"full_text_examined", "fragment_read", "abstract_read"}


def load_verdicts() -> dict[str, str]:
    v: dict[str, str] = {}
    if VERDICTS.exists():
        v.update(json.loads(VERDICTS.read_text(encoding="utf-8")))
    if OVERRIDES.exists():
        for k, o in json.loads(OVERRIDES.read_text(encoding="utf-8")).items():
            if o.get("verdict"):
                v[k] = o["verdict"]
    return v


def registry_levels() -> dict[str, str]:
    """L-NNN -> access.level: какой уровень доступа у самой бумаги в реестре."""
    out: dict[str, str] = {}
    if not REGISTRY.exists():
        return out
    text = REGISTRY.read_text(encoding="utf-8")
    marks = list(SECTION_RE.finditer(text))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        blocks = BLOCK_RE.findall(text[m.end():end])
        if len(blocks) != 1:
            continue
        try:
            block = json.loads(blocks[0])
        except json.JSONDecodeError:
            continue
        out[m.group(1)] = (block.get("access") or {}).get("level") or ""
    return out


def main() -> int:
    nodes = [json.loads(l) for l in NODES.read_text(encoding="utf-8").splitlines() if l.strip()]
    verdicts = load_verdicts()
    levels = registry_levels()

    stitched: dict[str, list[str]] = {}
    for key, verdict in verdicts.items():
        if "|" not in key:
            continue
        _, node = key.split("|", 1)
        stitched.setdefault(node, []).append(verdict)

    bad = []
    weak = []
    checked = 0
    for n in nodes:
        if n.get("kind") not in ("claim", "formula") or n.get("epistemic") != "established":
            continue
        checked += 1
        sources = []
        if n.get("evidence"):
            sources.append("evidence")
        if ((n.get("math") or {}).get("checked") or {}).get("kind") not in (None, "", "none"):
            sources.append("math.checked")
        refs = ((n.get("data") or {}).get("lit_ref") or [])
        strong = [r for r in refs if levels.get(r) in LEVELS_OK]
        weak_refs = [r for r in refs if levels.get(r) not in LEVELS_OK]
        if strong:
            sources.append("lit_ref")
        if weak_refs:
            weak.append((n["id"], weak_refs, [levels.get(r) for r in weak_refs]))
        if stitched.get(n["id"]):
            sources.append("stitch")
        if not sources:
            bad.append(n["id"])

    if weak:
        print(f"ОПОРА: {len(weak)} записей держат weak-ссылки (secondary_only/none/вне реестра):")
        for nid, refs, lvls in weak[:20]:
            print(f"  {nid}: {refs} -> {lvls}")

    if bad:
        print(f"ОПОРА: {len(bad)} записей со статусом established без единого источника "
              f"(после правила доступа: lit_ref уровня secondary_only/none опорой не считается):")
        for nid in bad:
            print(f"  {nid}")
        print("Проверено четыре источника: evidence, math.checked, lit_ref (fragment_read и выше), пары сшивки.")
        return 1

    print(f"ОПОРА: у всех {checked} записей claim/formula со статусом established есть хотя бы один "
          f"источник (evidence / math.checked / lit_ref fragment_read+ / сшивка); "
          f"weak-ссылок (secondary_only/none): {len(weak)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
