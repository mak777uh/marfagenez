#!/usr/bin/env python3
"""tools/trusted_reproducibility.py — доказательство «две независимые сборки».

## Задача (T-P2-1)

Аудит: «Прагматичный trusted runner: профиль «две независимые сборки, побайтовая
идентичность raw», вторая — эфемерный hosted runner. Приёмка: `trusted_reproduced`
присваивается только при побайтовой идентичности raw».

## Почему это нужно

`trust_level` уже различает `manual` / `local_build` / `two_independent_builds`
(T-P0-4). Но пока он ставится ДЕКЛАРАТИВНО: кто-то пишет `two_independent_builds`
в payload валидации, и никто не проверяет, были ли действительно две сборки и
совпали ли байты.

01.12 найдено (P-015): ключ `crashDump` без префикса `experimental.` WSL МОЛЧА
игнорировала — я объявил проблему решённой, а дампы писались. Тот же класс:
декларация заменяет доказательство.

## Как проверяет

Для пары манифестов (две сборки одного кандидата):

    python3 tools/trusted_reproducibility.py --builds A.json B.json

Манифест — JSON `{"files": {"путь": "sha256"}}` либо NDJSON `{"path":..., "sha256":...}`.

Проверки:
1. набор путей совпадает (какого файла нет в одной сборке — расхождение);
2. для каждого общего пути `sha256` совпадает побайтово;
3. сборки независимы: у них разные `build_id` (иначе это одна сборка дважды);
4. вердикт `trusted_reproduced` даётся ТОЛЬКО при 1+2+3.

## Использование

    python3 tools/trusted_reproducibility.py --builds A.json B.json
    python3 tools/trusted_reproducibility.py --selftest
rc=0 и `trusted_reproduced` в выводе — можно ставить этот trust_level.
rc=1 — нельзя, и в выводе сказано, чем именно сборки разошлись.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys


def load_manifest(path: str) -> dict:
    """Прочитать манифест сборки: JSON {files:{path:sha}} или NDJSON {path,sha256}."""
    p = pathlib.Path(path)
    raw = p.read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        raise ValueError(f"{path}: пустой манифест")

    # NDJSON?
    lines = [l for l in raw.splitlines() if l.strip()]
    if len(lines) > 1 and all(l.lstrip().startswith("{") for l in lines):
        files: dict[str, str] = {}
        build_id = None
        for l in lines:
            d = json.loads(l)
            if "path" in d and "sha256" in d:
                files[str(d["path"])] = str(d["sha256"])
            if build_id is None and "build_id" in d:
                build_id = str(d["build_id"])
        return {"files": files, "build_id": build_id}

    d = json.loads(raw)
    if not isinstance(d, dict):
        raise ValueError(f"{path}: манифест должен быть объектом")
    files = d.get("files", d)
    if not isinstance(files, dict):
        raise ValueError(f"{path}: files должен быть объектом path -> sha256")
    return {"files": {str(k): str(v) for k, v in files.items()},
            "build_id": d.get("build_id")}


def compare(a: dict, b: dict) -> tuple[bool, list[str]]:
    """Вернуть (ok, причины). ok=True только при полном совпадении и независимости."""
    reasons: list[str] = []

    fa, fb = a["files"], b["files"]
    only_a = sorted(set(fa) - set(fb))
    only_b = sorted(set(fb) - set(fa))
    if only_a:
        reasons.append(f"только в A: {len(only_a)} файлов ({', '.join(only_a[:3])}...)")
    if only_b:
        reasons.append(f"только в B: {len(only_b)} файлов ({', '.join(only_b[:3])}...)")

    differing = [p for p in set(fa) & set(fb) if fa[p] != fb[p]]
    if differing:
        reasons.append(f"разные sha256: {len(differing)} ({', '.join(differing[:3])}...)")

    if a.get("build_id") and a.get("build_id") == b.get("build_id"):
        reasons.append(f"НЕ независимы: одинаковый build_id={a['build_id']}")

    if not a.get("build_id") or not b.get("build_id"):
        reasons.append("build_id отсутствует хотя бы в одном манифесте — "
                       "независимость не доказана")

    return (not reasons), reasons


def selftest() -> int:
    ok = bad = 0

    def check(name: str, got: bool, want: bool) -> None:
        nonlocal ok, bad
        if got == want:
            ok += 1
        else:
            bad += 1
            print(f"  SELFTEST FAIL: {name}")

    A = {"files": {"a.olean": "11" * 32, "b.olean": "22" * 32}, "build_id": "build-A"}
    B = {"files": {"a.olean": "11" * 32, "b.olean": "22" * 32}, "build_id": "build-B"}
    C = {"files": {"a.olean": "11" * 32, "b.olean": "33" * 32}, "build_id": "build-C"}
    D = {"files": {"a.olean": "11" * 32, "b.olean": "22" * 32}, "build_id": "build-A"}
    E = {"files": {"a.olean": "11" * 32}, "build_id": "build-E"}
    F = {"files": {"a.olean": "11" * 32, "b.olean": "22" * 32}, "build_id": None}

    check("идентичные разные сборки -> ok", compare(A, B)[0], True)
    check("разный байт -> не ok", compare(A, C)[0], False)
    check("тот же build_id -> не независимы", compare(A, D)[0], False)
    check("не хватает файла -> не ok", compare(A, E)[0], False)
    check("нет build_id -> не доказано", compare(A, F)[0], False)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--builds", nargs=2, metavar=("A", "B"))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if not a.builds:
        ap.print_help()
        return 2

    try:
        ma = load_manifest(a.builds[0])
        mb = load_manifest(a.builds[1])
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"ОШИБКА чтения манифеста: {e}")
        return 1

    print(f"A: {len(ma['files'])} файлов, build_id={ma.get('build_id')}")
    print(f"B: {len(mb['files'])} файлов, build_id={mb.get('build_id')}")

    ok, reasons = compare(ma, mb)
    print()
    if ok:
        print("TRUSTED_REPRODUCED: две независимые сборки совпали побайтово")
        print("  -> этот trust_level можно ставить в валидацию")
        return 0
    print("NOT_TRUSTED: ставить two_independent_builds нельзя")
    for r in reasons:
        print(f"  - {r}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
