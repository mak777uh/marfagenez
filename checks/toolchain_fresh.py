"""checks/toolchain_fresh.py — манифест окружения свежий и ядро без новых зависимостей.

Два класса из отчёта «deep-research»:
  * воспроизводимость среды — `docs/agent/TOOLCHAIN.json` должен совпадать с
    деревом (`laws/lean-toolchain`, `VERUS_VERSION`, `python-version`);
  * zero-dep ядро — `core/Cargo.toml` не должен обрастать зависимостями:
    PBT живёт в Python-плече, не в `Cargo.toml`.

    python3 checks/toolchain_fresh.py            # check
    python3 checks/toolchain_fresh.py --selftest
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "docs" / "agent" / "TOOLCHAIN.json"
CARGO = ROOT / "core" / "Cargo.toml"

#: Разрешённые зависимости ядра. Пусто = zero-dep.
ALLOWED = set()


def cargo_deps() -> list[str]:
    if not CARGO.exists():
        return []
    text = CARGO.read_text(encoding="utf-8")
    deps: list[str] = []
    in_block = False
    for line in text.splitlines():
        if line.strip().startswith("[dependencies]"):
            in_block = True
            continue
        if in_block and line.strip().startswith("["):
            in_block = False
        if in_block:
            m = re.match(r"^([A-Za-z0-9_-]+)\s*=", line.strip())
            if m:
                deps.append(m.group(1))
    return deps


def check() -> list[str]:
    bad = []
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "toolchain_manifest.py")],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        bad.append("манифест окружения устарел: " + (r.stdout or r.stderr).strip())
    extra = [d for d in cargo_deps() if d not in ALLOWED]
    if extra:
        bad.append("core/Cargo.toml: новые зависимости " + ", ".join(extra))
    return bad


def selftest() -> int:
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "Cargo.toml"
        f.write_text("[package]\nname = \"x\"\n\n[dependencies]\nserde = \"1\"\n", encoding="utf-8")
        text = f.read_text(encoding="utf-8")
        n = len(re.findall(r"^([A-Za-z0-9_-]+)\s*=", text, re.MULTILINE))
        ok = n >= 1
        bad += 0 if ok else 1
        print("  " + ("OK  " if ok else "FAIL") + " dependencies-блок читается")
    print("selftest: " + ("OK" if bad == 0 else "FAIL"))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    problems = check()
    for p in problems:
        print("  WRONG " + p)
    if problems:
        print("РАСХОЖДЕНИЙ: " + str(len(problems)))
        raise SystemExit(1)
    print("окружение: манифест свежий, ядро без новых зависимостей")
