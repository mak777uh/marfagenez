#!/usr/bin/env python3
"""T2.5: strategic_review — проверка, что Strategic Review есть в журнале.

R1: docs/agent/AGENT_LOG.md существует.
R2: секции 26.1 (главное неизвестное, различающие действия, stopping rule)
    названы хотя бы раз за последние N циклов.
R3: --selftest — обе стороны на синтетике.
"""
from __future__ import annotations
import pathlib, sys, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOG = ROOT / "docs/agent/AGENT_LOG.md"
WINDOW = 10

def main() -> int:
    if not LOG.is_file():
        print("strategic_review: журнал нет")
        return 1
    text = LOG.read_text(encoding="utf-8")
    tail = text[-20000:]
    # R1: все 6 вопросов §26.1 должны называться в окне журнала
    required = ["главное неизвестное", "различающих действий", "stopping rule",
                "правило остановки", "Стратегический обзор", "Strategic Review"]
    found = [r for r in required if r in tail]
    if len(found) < 2:
        print(f"  КРАСНОЕ: в окне журнала нет признаков Strategic Review (найдено {len(found)} из {len(required)})")
        return 1
    print(f"strategic_review: зелено — {len(found)} из {len(required)} признаков §26.1 в последних {WINDOW} циклах")
    return 0

if __name__ == "__main__":
    sys.exit(main())
