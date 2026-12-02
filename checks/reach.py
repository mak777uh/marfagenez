#!/usr/bin/env python3
"""Which .lean files does the build actually reach?

LESSONS #1: a file that sits in the repository is not necessarily compiled.
It happened twice -- 35 unreachable files on 2026-11-11, then 48 on
2026-11-13. The check "count of .olean equals count of .lean" does not
catch it, because stale .olean files from earlier runs satisfy the
equality while the build reads none of them. The check that does catch it
is reachability: walk the import graph from the entry points that
lakefile.toml names, then compare with what is on disk.

T5 (plan 2026-12-02): an unreachable module is of two kinds, and the report
used to show them as one number -- "NOT reached: 10". Eight of the ten were
the PortProbe port, which `laws/lakefile.toml` itself calls "NOT part of any
default target", and one was the staging copy of an already integrated file.
Both are decisions, not defects. A decision that nobody wrote down is
indistinguishable from a defect, so it is written down here: `OUT_OF_SCOPE`
names every module left out on purpose, with the reason and the owner. The
run now prints two numbers -- "вне цели осознанно: N" and "NOT reached: M" --
and only M can make the check red.

The list is checked in the other direction too: an entry that is actually
compiled, or an entry that matches no file, is red. Otherwise the table
would rot into a place where anything can be hidden.

Usage:
    python3 checks/reach.py            # report
    python3 checks/reach.py --strict   # exit 1 if anything unreachable
    python3 checks/reach.py --selftest # both directions on a temporary tree
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAWS = os.path.normpath(os.path.join(HERE, "..", "laws"))

IMPORT = re.compile(r"^\s*import\s+([\w.]+)", re.M)

#: Модули, которые в дереве есть, но целью сборки не являются, — по решению.
#: Ключ — имя lean_lib (исключается и сам как цель сборки) или полное имя
#: модуля; значение — причина. Пустая причина запрещена: это и есть дефект,
#: который класс вводится ловить.
OUT_OF_SCOPE = {
    "PortProbe": (
        "порт mcdoll/DynamicalSystems (Apache-2.0): probe отвечает на один вопрос — "
        "сколько из Lyapunov/LaSalle ломается на нашем lean-toolchain. "
        "laws/lakefile.toml: «NOT part of any default target: nothing in Medium/Legacy "
        "may import it»; корневого laws/PortProbe.lean нет, сборка сюда не заходит"
    ),
    "ShockShape.integration": (
        "заготовка интеграции: содержание уже в laws/Medium/ShockShape.lean "
        "(различие — блок #print axioms, 10 строк). В сборку не входит, иначе те же "
        "24 теоремы компилировались бы дважды под двумя именами"
    ),
}

#: Владелец каждого решения: кто снимает запись, когда причина исчезнет.
OUT_OF_SCOPE_OWNER = {
    "PortProbe": "formalizer",
    "ShockShape.integration": "formalizer",
}


def module_to_path(laws, mod):
    """`Medium.Field` -> laws/Medium/Field.lean"""
    return os.path.join(laws, *mod.split(".")) + ".lean"


def imports_of(path):
    if not os.path.exists(path):
        return []
    return IMPORT.findall(open(path, encoding="utf-8").read())


def entry_points(laws, out_of_scope=None):
    """Every lean_lib name in lakefile.toml, plus defaultTargets.

    defaultTargets alone is not enough: `Legacy` is a separate lean_lib that
    `lake build Legacy` builds on demand, and its files are compiled even
    though a bare `lake build` does not start there. Libraries that are
    deliberately out of scope are not entry points: the lakefile says so.
    """
    out_of_scope = OUT_OF_SCOPE if out_of_scope is None else out_of_scope
    toml_path = os.path.join(laws, "lakefile.toml")
    names = []
    if os.path.exists(toml_path):
        text = open(toml_path, encoding="utf-8").read()
        for m in re.finditer(r'\[\[lean_lib\]\][^\[]*?name\s*=\s*"([^"]+)"', text):
            names.append(m.group(1))
        m = re.search(r"defaultTargets\s*=\s*\[([^\]]*)\]", text)
        if m:
            names.extend(re.findall(r'"([^"]+)"', m.group(1)))
    if not names:
        names = ["Medium", "Legacy"]
    seen = []
    for n in names:
        if n in out_of_scope or n in seen:
            continue
        seen.append(n)
    return seen


def scope_key(mod, out_of_scope=None):
    """Which decision covers this module, if any (exact name or a library prefix)."""
    out_of_scope = OUT_OF_SCOPE if out_of_scope is None else out_of_scope
    if mod in out_of_scope:
        return mod
    for key in out_of_scope:
        if mod.startswith(key + "."):
            return key
    return None


def files_on_disk(laws):
    out = set()
    for dirpath, _dirnames, filenames in os.walk(laws):
        if ".lake" in dirpath.split(os.sep):
            continue
        for f in filenames:
            if not f.endswith(".lean"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, f), laws)
            out.add(rel[: -len(".lean")].replace(os.sep, "."))
    return out


def scan(laws, out_of_scope=None):
    """Walk the import graph and split what is left over into defect and decision."""
    out_of_scope = OUT_OF_SCOPE if out_of_scope is None else out_of_scope
    roots = entry_points(laws, out_of_scope)
    seen = set()
    stack = list(roots)
    missing = []

    while stack:
        mod = stack.pop()
        if mod in seen:
            continue
        seen.add(mod)
        path = module_to_path(laws, mod)
        if not os.path.exists(path):
            # Mathlib, Std, Init, Lean: external packages, not our files.
            if os.sep not in mod and mod in {"Mathlib", "Std", "Init", "Lean"}:
                continue
            if mod.split(".")[0] in {"Mathlib", "Std", "Init", "Lean"}:
                continue
            missing.append(mod)
            continue
        for dep in imports_of(path):
            if dep not in seen:
                stack.append(dep)

    on_disk = files_on_disk(laws)
    left_over = sorted(on_disk - seen)

    excluded = {}   # decision key -> [modules]
    unreached = []
    for mod in left_over:
        key = scope_key(mod, out_of_scope)
        if key is None:
            unreached.append(mod)
        else:
            excluded.setdefault(key, []).append(mod)

    # Запись, которая ничего не исключает, — мёртвая: причина исчезла, а строка
    # осталась. Её не видно, пока не проверить и это направление.
    dead_entries = sorted(k for k in out_of_scope if k not in excluded and not any(
        scope_key(m, out_of_scope) == k for m in seen))

    # Обратное направление: «исключён решением», но сборка его читает.
    stale_excluded = sorted(m for m in seen if scope_key(m, out_of_scope))

    return {
        "roots": roots,
        "reached": seen,
        "on_disk": on_disk,
        "excluded": excluded,
        "unreached": unreached,
        "missing": sorted(set(missing)),
        "dead_entries": dead_entries,
        "stale_excluded": stale_excluded,
        "out_of_scope": out_of_scope,
    }


def edge_count(rep):
    return len(rep["unreached"]) + len(rep["missing"]) + len(rep["dead_entries"]) + len(rep["stale_excluded"])


def report(rep, owners=None):
    owners = OUT_OF_SCOPE_OWNER if owners is None else owners
    excluded_total = sum(len(v) for v in rep["excluded"].values())
    print("entry points      :", ", ".join(rep["roots"]))
    print("reached modules   :", len(rep["reached"]))
    print("modules on disk   :", len(rep["on_disk"]))
    print("вне цели осознанно:", excluded_total)
    for key in rep["out_of_scope"]:
        mods = rep["excluded"].get(key, [])
        if not mods:
            continue
        owner = owners.get(key, "не назван")
        print("   решение «%s» (владелец: %s), модулей: %d" % (key, owner, len(mods)))
        print("      причина: " + rep["out_of_scope"][key])
        for m in mods:
            print("        " + m)
    print("NOT reached       :", len(rep["unreached"]))
    for m in rep["unreached"]:
        print("   ", m)
    if rep["missing"]:
        print("imported but missing on disk:", len(rep["missing"]))
        for m in rep["missing"]:
            print("   ", m)
    if rep["dead_entries"]:
        print("решения, которые ничего не исключают (снять или объяснить):", len(rep["dead_entries"]))
        for m in rep["dead_entries"]:
            print("   ", m)
    if rep["stale_excluded"]:
        print("исключено решением, но сборка это читает (решение больше не верно):",
              len(rep["stale_excluded"]))
        for m in rep["stale_excluded"]:
            print("   ", m)


def selftest():
    """Both directions on a temporary tree: quiet tree green, planted defect red."""
    import tempfile

    bad = 0
    table = {"Probe": "selftest: probe-библиотека вне цели"}

    def tree(root, files, drop=()):
        for rel, text in files.items():
            if rel in drop:
                continue
            path = os.path.join(root, rel.replace(".", os.sep) + ".lean")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        os.makedirs(root, exist_ok=True)
        with open(os.path.join(root, "lakefile.toml"), "w", encoding="utf-8") as fh:
            fh.write('defaultTargets = ["Main"]\n[[lean_lib]]\nname = "Main"\n'
                     '\n[[lean_lib]]\nname = "Probe"\n')
        return root

    base = {
        "Main": "import Main.A\n",
        "Main.A": "\n",
        "Probe.X": "\n",
    }

    def case(name, files, expect, drop=()):
        with tempfile.TemporaryDirectory() as d:
            rep = scan(tree(d, files, drop), table)
            got = {
                "rc": 1 if edge_count(rep) else 0,
                "вне цели": sum(len(v) for v in rep["excluded"].values()),
                "unreached": rep["unreached"],
                "stale_excluded": rep["stale_excluded"],
                "dead_entries": rep["dead_entries"],
            }
            ok = all(got[k] == v for k, v in expect.items())
            print("  " + ("ok   " if ok else "FAIL ") + name)
            if not ok:
                print("        ждали %s, получили %s" % (expect, got))
            return 0 if ok else 1

    # 1. чистое дерево: probe исключён решением, недостижимых нет
    bad += case("чистое дерево -> rc=0, вне цели 1",
                dict(base), {"rc": 0, "вне цели": 1, "unreached": []})
    # 2. planted defect: модуль на диске, который никто не импортирует
    bad += case("подброшенный недостижимый модуль -> rc=1",
                dict(base, **{"Main.Zombie": "\n"}),
                {"rc": 1, "unreached": ["Main.Zombie"]})
    # 3. planted defect: probe начали импортировать — решение больше не верно
    bad += case("исключённое стало достижимым -> rc=1",
                dict(base, **{"Main": "import Main.A\nimport Probe.X\n"}),
                {"rc": 1, "stale_excluded": ["Probe.X"]})
    # 4. planted defect: запись исключения ничего не исключает
    bad += case("мёртвая запись исключения -> rc=1",
                dict(base), {"rc": 1, "dead_entries": ["Probe"]}, drop=("Probe.X",))
    # 5. путь через цепочку импортов достижим: проверка не путает глубину
    bad += case("достижимость по цепочке -> rc=0",
                dict(base, **{"Main": "import Main.A\n", "Main.A": "import Main.B\n",
                              "Main.B": "\n"}),
                {"rc": 0, "unreached": []})
    print("selftest: " + ("OK" if bad == 0 else "FAIL"))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()

    laws = LAWS
    if "--laws" in argv:
        laws = os.path.abspath(argv[argv.index("--laws") + 1])
    rep = scan(laws)
    report(rep)

    failed = edge_count(rep)
    if failed:
        print("\nFAIL: every .lean file must be reachable from an entry point, "
              "or be named in OUT_OF_SCOPE with a reason.")
        if "--strict" in argv:
            return 1
        return 0
    print("\nOK: every .lean file is reachable from an entry point "
          "or left out by a named decision (%d)."
          % sum(len(v) for v in rep["excluded"].values()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
