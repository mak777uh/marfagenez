"""Долг доказательности: цитаты fragment/full, которые никто не проверял.

Читает ТОЛЬКО литературную карту и ничего не пишет. По docs/LIT-CANON.md §4
locator_status=verified значит «DOI разрешился», а не «цитата подтверждена».
Для fragment/full полного текста нет, поэтому такие цитаты не могут считаться
проверенными автоматически.

Печатает числа «до»: сколько ячеек с цитатой fragment/full, сколько из них
помечены locator_status=verified и сколько имеют confidence=high без
quote_verified. Это исторический долг, а не регресс: --strict даёт код 1
для будущего гейта, по умолчанию код 0 (информационно, как mapedges).

Usage:
    python3 checks/lit_status_audit.py
    python3 checks/lit_status_audit.py --strict
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ATOMS = ROOT / "literature" / "map" / "atoms.jsonl"


def load(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def audit(atoms: list[dict]) -> dict:
    frag = [
        atom for atom in atoms
        if any(
            isinstance(work, dict)
            and work.get("access") in ("fragment", "full")
            and work.get("quote")
            for work in (atom.get("works") or [])
        )
    ]
    verified = [atom for atom in frag if atom.get("locator_status") == "verified"]
    high = [atom for atom in verified if atom.get("confidence") == "high"]
    quote_ok = [
        atom for atom in frag
        if any(
            isinstance(work, dict) and work.get("quote_status") == "verified"
            for work in (atom.get("works") or [])
        )
    ]
    return {
        "atoms": len(atoms),
        "fragment_full_quotes": len(frag),
        "locator_verified": len(verified),
        "high_without_quote_verified": len(high),
        "quote_verified": len(quote_ok),
        "high_ids": [atom.get("atom") for atom in high],
    }


def main(argv: list[str]) -> int:
    result = audit(load(ATOMS))
    print(
        "lit_status: atoms={atoms} fragment_full_quotes={fragment_full_quotes} "
        "locator_verified={locator_verified} high_without_quote_verified={high_without_quote_verified} "
        "quote_verified={quote_verified}".format(**result)
    )
    if result["high_without_quote_verified"]:
        print("ИНФОРМАЦИОННО: это исторический долг, не регресс; map_ingest больше не ставит high без quote_verified.")
        print("  примеры: " + ", ".join(str(x) for x in result["high_ids"][:10]))
    if "--strict" in argv and result["high_without_quote_verified"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
