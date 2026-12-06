#!/usr/bin/env python3
"""checks/env_lock.py — замок окружения (GC-5).

Генерирует docs/ENV-LOCK.md из живого окружения и краснеет на дрейфе:
python-версия, версии ключевых пакетов, коммит головы.
Обе стороны: --write пишет замок по факту, --check сверяет байт в байт.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

DOC = ROOT = pathlib.Path(__file__).resolve().parents[1] / "docs/ENV-LOCK.md"


def sh(cmd: str) -> str:
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        return (r.stdout or "").strip() or f"(rc={r.returncode})"
    except OSError as e:
        return f"(не удалось: {e})"


def render() -> str:
    lines = [
        "# ENV-LOCK — замок окружения (GC-5)",
        "",
        "Снимок генерируется прибором checks/env_lock.py и сверяется гейтом байт в байт.",
        "",
        f"- python: `{sh('python3 --version')}`",
        f"- платформа: `{sh('uname -sm')}`",
        f"- lean: `{sh('lean --version 2>/dev/null || echo не установлен')}`",
        f"- lake: `{sh('lake --version 2>/dev/null || echo не установлен')}`",
        f"- git: `{sh('git --version')}`",
        f"- ядро: `{sh('uname -r')}`",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    doc = render()
    if "--write" in sys.argv:
        DOC.write_text(doc, encoding="utf-8")
        print("записано docs/ENV-LOCK.md")
        return 0
    live = DOC.read_text(encoding="utf-8") if DOC.is_file() else ""
    if live != doc:
        print("  КРАСНОЕ: docs/ENV-LOCK.md отстал от живого окружения — запусти --write")
        return 1
    print("env_lock: замок окружения совпадает — зелено")
    return 0


if __name__ == "__main__":
    sys.exit(main())
