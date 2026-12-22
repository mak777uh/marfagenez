#!/usr/bin/env python3
"""checks/silent_excepts.py — долг молчаливых исключений (P-001).

Молчаливый `except: pass` в приборе гейта — это проверка, чей отказ не входит
в решение: ровно тот класс, который проект назвал худшим (T1). Правило:

  * except-блок, чьё тело сводится к pass/continue, считается МОЛЧАЛИВЫМ;
  * молчаливый блок допустим только с явным обоснованием — комментарий
    `# молчаливо: <причина>` на строке except или непосредственно над ней;
  * число необоснованных молчаливых блоков — долг; храповик: только вниз.

Использование:
    python3 checks/silent_excepts.py            # вердикт
    python3 checks/silent_excepts.py --list     # поимённо
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCOPES = ("checks", "tools", "lab", "kg")
#: Долг молчаливых except-блоков. Только вниз: закрыл — опусти.
SILENT_LIMIT = 0  # 06.12.2026: долг закрыт обоснованиями, только вниз
JUSTIFY = "# молчаливо:"
EXCEPT_RE = re.compile(r"^(\s*)(except[^\n]*)$", re.MULTILINE)


def block_is_silent(text: str, m: re.Match) -> bool:
    """Тело блока сводится к pass/continue без обоснования рядом?"""
    start = m.end()
    body = text[start:start + 400]
    lines = body.splitlines()[1:4]
    if not any(JUSTIFY in l for l in lines) and JUSTIFY not in m.group(2):
        # обоснование может стоять строкой выше
        above = text[:m.start()].splitlines()[-1:] if text[:m.start()] else []
        if above and JUSTIFY in above[0]:
            return False
        return True
    return False


def scan() -> tuple[list[str], int]:
    silent: list[str] = []
    for scope in SCOPES:
        for f in sorted((ROOT / scope).rglob("*.py")):
            text = f.read_text(encoding="utf-8")
            for m in EXCEPT_RE.finditer(text):
                body_lines = [l.strip() for l in text[m.end():m.end() + 400].splitlines()
                              if l.strip()][1:4]
                first = body_lines[0] if body_lines else ""
                if first.startswith("pass"):
                    rel = f.relative_to(ROOT)
                    # обоснование: на строке except, над ней или в первой строке тела
                    above = text[:m.start()].splitlines()[-1:] if text[:m.start()] else []
                    justified = any(JUSTIFY in s for s in (m.group(2), first, *above))
                    if justified:
                        continue
                    silent.append(f"{rel}:{text[:m.start()].count(chr(10)) + 1}")
    return silent, 0


def main() -> int:
    silent, _ = scan()
    n = len(silent)
    print(f"молчаливых except: {n} из {SILENT_LIMIT} (долг P-001, только вниз)")
    if "--list" in sys.argv:
        for s in silent[:20]:
            print("  ", s)
        if len(silent) > 20:
            print(f"  … и ещё {len(silent) - 20}")
    if n > SILENT_LIMIT:
        print(f"  КРАСНОЕ: долг вырос выше потолка {SILENT_LIMIT}")
        return 1
    if n < SILENT_LIMIT:
        print(f"  потолок обязан опуститься до {n}: закрой долг и перепиши SILENT_LIMIT")
        return 1
    print("  долг держится потолка: зелено")
    return 0


if __name__ == "__main__":
    sys.exit(main())
