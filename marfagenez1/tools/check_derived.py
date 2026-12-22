"""tools/check_derived.py — мета-чек реестра производных артефактов (X-07, `4.5).

Один обход вместо N проверок свежести: у каждого генерируемого файла есть
sources, generator, check, recall_class; файл существует; generator/check
существует (с аргументами, как в реестре); auto_regen_hook, если задан, имеет
вид модуль::функция и функция на месте. Запись без recall_class — FAIL.

    python3 tools/check_derived.py            # check
    python3 tools/check_derived.py --selftest
"""
from __future__ import annotations

import json
import pathlib
import shlex
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "tools" / "derived_registry.json"
FIELDS = ("artifact", "sources", "generator", "check", "recall_class", "owner")


def load(path=None):
    doc = json.loads((path or REGISTRY).read_text(encoding="utf-8"))
    arts = doc.get("artifacts")
    if not isinstance(arts, list) or not arts:
        raise SystemExit("реестр производных пуст или испорчен")
    return arts


def _exists(spec):
    mod, _, func = spec.partition("::")
    if func:
        path = ROOT / mod
        if not path.exists():
            return False
        try:
            return ("def " + func + "(") in path.read_text(encoding="utf-8")
        except OSError:
            return False
    parts = shlex.split(spec)
    if not parts:
        return False
    return (ROOT / parts[0]).exists()


def check(path=None):
    bad = []
    for art in load(path):
        name = art.get("artifact", "<без имени>")
        for f in FIELDS:
            if f not in art:
                bad.append(name + ": нет поля " + f)
        if not (ROOT / name).exists():
            bad.append(name + ": файла нет")
        if not art.get("sources"):
            bad.append(name + ": пустые sources")
        if not _exists(art.get("generator", "")):
            bad.append(name + ": generator не найден: " + str(art.get("generator")))
        if not _exists(art.get("check", "")):
            bad.append(name + ": check не найден: " + str(art.get("check")))
        hook = art.get("auto_regen_hook")
        if hook and not _exists(hook):
            bad.append(name + ": auto_regen_hook не найден: " + str(hook))
        if not art.get("recall_class"):
            bad.append(name + ": нет recall_class")
    return bad


def selftest():
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        reg = pathlib.Path(d) / "derived_registry.json"
        cases = [
            ("missing generator", "tools/nope.py", "tools/nope.py", "k", True),
            ("clean entry", "tools/check_derived.py", "tools/check_derived.py --selftest", "k", False),
            ("missing recall_class", "tools/check_derived.py", "tools/check_derived.py", None, True),
        ]
        for label, gen, chk, rc, want in cases:
            entry = {"artifact": "README.md", "sources": ["x"], "generator": gen,
                     "check": chk, "owner": "main"}
            if rc is not None:
                entry["recall_class"] = rc
            reg.write_text(json.dumps({"version": 2, "artifacts": [entry]}), encoding="utf-8")
            got = check(reg)
            ok = bool(got) == want
            bad += 0 if ok else 1
            print("  " + ("OK  " if ok else "FAIL") + " " + label + " -> " + str(len(got)) + " problems")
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
    print("реестр производных: записи полны, файлы и генераторы на месте")
