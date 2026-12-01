#!/usr/bin/env python3
"""checks/finding_lint.py - CODE-2026-0010 (T-P1-1). Close 'подмена контраста' (A6).

FINDING documents must keep concrete evidence, not vague contrast.
rc=1 (with file) if a FINDING-*.md has NO measurable signal:
  * no number (digit, or number-word with unit, or comparison number);
  * no explicit sign/condition (sign words +/-, >/<, <=/>=, ∀/∃, 'если/if/при/when/unless',
    'не/not/нет/no', 'ровно/exactly', '>=/<=', conditions like 'при X=...', thresholds);
i.e. vague replacements like 'продлевает жизнь; позднее — нет' are rejected.
read-only. usage: python3 checks/finding_lint.py [ROOT]   (scans FINDING-*.md under ROOT; default repo).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

NUM = re.compile(r"\d", re.UNICODE)
# sign / condition markers that count as concrete evidence
SIGN = re.compile(
    r"(?:[+-]|[<>]=?|≤|≥|≠|∀|∃|≤|≥|>=|<=|\bexactly\b|ровно|"
    r"\bif\b|\bwhen\b|\bunless\b|\bno\b|not|"
    r"если|когда|при\s|при\b|услови|иначе|иначе|"
    r"\bnot\b|\bn't\b|нет|не\s|знак|sign|condition|threshold|порог|границ|"
    r"положительн|отрицательн|positive|negative|increase|decrease|выше|ниже|больше|меньше|рост|паден)",
    re.IGNORECASE | re.UNICODE,
)
# vague phrases that are NOT sufficient
VAGUE = re.compile(r"(продлевает жизнь|продлевает|улучшает|лучше|хуже|эффективн|полезн|extends life|better|worse|helps)", re.IGNORECASE)


def has_measurable(text: str) -> bool:
    return bool(NUM.search(text) or SIGN.search(text))


def lint_file(path: Path) -> list[tuple[str, str]]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [(str(path), "cannot read")]
    body = " ".join(line for line in text.splitlines() if not line.startswith("#"))
    issues = []
    if not has_measurable(body):
        issues.append((str(path), "no number and no sign/condition"))
    # vague contrast WITHOUT concrete number/sign anywhere
    if VAGUE.search(body) and not NUM.search(body):
        issues.append((str(path), "vague contrast without number"))
    return issues


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    files = sorted(root.rglob("FINDING-*.md")) if root.is_dir() else ([root] if root.name.startswith("FINDING-") else [])
    issues = []
    for p in files:
        issues.extend(lint_file(p))
    if issues:
        print("FINDING_LINT_FAIL")
        for f, msg in issues:
            print(f"  {f} | {msg}")
        return 1
    print(f"finding ok: {len(files)} FINDING-*.md have number/sign/condition")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
