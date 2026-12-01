"""tools/toolchain_manifest.py — один машинный манифест окружения.

Отчёт «deep-research» просит воспроизводимость среды. Пины уже есть, но
разбросаны: `laws/lean-toolchain`, `VERUS_VERSION` в `gate.yml`, `python-version`,
`apt-get install`. Манифест собирает их в `docs/agent/TOOLCHAIN.json` и сверяет
с фактом. Ничего не ставит и не меняет — только читает.

    python3 tools/toolchain_manifest.py            # check
    python3 tools/toolchain_manifest.py --write    # собрать манифест
    python3 tools/toolchain_manifest.py --selftest
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "agent" / "TOOLCHAIN.json"


def _read(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8") if p.exists() else ""


def _ver(cmd: str, flag: str):
    try:
        r = subprocess.run([cmd, flag], capture_output=True, text=True, timeout=15)
        text = (r.stdout or r.stderr).strip()
        return text.splitlines()[0] if text else None
    except Exception:
        return None


def collect() -> dict:
    gate = _read(".github/workflows/gate.yml")
    verus = re.search(r'VERUS_VERSION:\s*"([^"]+)"', gate)
    py = re.search(r'python-version:\s*"([^"]+)"', gate)
    rust = re.search(r"rustup toolchain install ([^ ]+)", gate)
    apt = re.findall(r"apt-get install --yes ([^\n]+)", gate)
    return {
        "schema": "toolchain/v1",
        "lean_toolchain": _read("laws/lean-toolchain").strip(),
        "verus_version": verus.group(1) if verus else None,
        "ci_python": py.group(1) if py else None,
        "ci_rust_toolchain": rust.group(1) if rust else None,
        "ci_apt": [a.strip() for a in apt],
        "local": {
            "python": _ver("python3", "--version"),
            "node": _ver("node", "--version"),
            "z3": _ver("z3", "--version"),
            "gcc": _ver("gcc", "--version"),
        },
    }


def render(m: dict) -> str:
    return json.dumps(m, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str]) -> int:
    m = collect()
    if "--write" in argv:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(render(m), encoding="utf-8")
        print("записано: " + str(OUT))
        return 0
    if "--selftest" in argv:
        bad = 0
        ok = bool(m["lean_toolchain"])
        bad += 0 if ok else 1
        print("  " + ("OK  " if ok else "FAIL") + " lean-toolchain прочитан")
        ok2 = bool(m["verus_version"])
        bad += 0 if ok2 else 1
        print("  " + ("OK  " if ok2 else "FAIL") + " VERUS_VERSION найден")
        print("selftest: " + ("OK" if bad == 0 else "FAIL"))
        return 1 if bad else 0
    if not OUT.exists():
        print("TOOLCHAIN: манифеста нет — запусти --write")
        return 1
    if OUT.read_text(encoding="utf-8") != render(m):
        print("TOOLCHAIN: манифест устарел — запусти --write")
        return 1
    print("TOOLCHAIN: манифест свежий")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
