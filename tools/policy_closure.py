#!/usr/bin/env python3
"""tools/policy_closure.py - P-13: Capability Monotonicity для ролей.

Документ 2 (стр. 3, 25) требует: при добавлении/разделении агента потомок не
получает прав, которых не было у родителя (Capability Monotonicity), а
запрещённые корни не сужаются. В lab/policy/rights.json роли плоские, поэтому
проверка честно делится на две:

1) без --baseline (всегда): внутренняя непротиворечивость --
   * обязательные роли на месте;
   * write_scope_roots роли не пересекается с её же forbidden_roots;
   * только main имеет may_push_master=true;
   * protected_canon (из роли coder) целиком входит в forbidden_roots каждой
     роли, у которой forbidden_roots вообще объявлены;
   * если у роли объявлен parent -- write_scope(child) подмножество
     write_scope(parent), forbidden(child) надмножество forbidden(parent),
     may_push_master(child) => may_push_master(parent).

2) с --baseline REF: сравнение с правами на REF --
   * новая роль обязана объявить parent и пройти closure против него;
   * расширение write_scope существующей роли печатается как WARN
     (--strict превращает WARN в rc=1).

Это не «проверка ради проверки»: без неё новая роль может молча получить
tools/ или обойти kg/. rc=0 чисто; rc=1 нарушение; rc=2 ошибка входа.

Запуск:
    python3 tools/policy_closure.py
    python3 tools/policy_closure.py --baseline origin/master
    python3 tools/policy_closure.py --strict
    python3 tools/policy_closure.py --selftest
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REQUIRED_ROLES = ["coder", "main", "exper", "lit"]
RIGHTS = "lab/policy/rights.json"


def norm(s: str) -> str:
    s = str(s).replace("\\", "/").strip()
    while s.startswith("./"):
        s = s[2:]
    return s.rstrip("/")


def inside(path: str, root: str) -> bool:
    p, r = norm(path), norm(root)
    if r.endswith("*"):
        return p.startswith(r[:-1])
    return p == r or p.startswith(r + "/")


def load(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_ref(root: Path, ref: str) -> dict:
    r = subprocess.run(["git", "-C", str(root), "show", ref + ":" + RIGHTS],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"не читается {RIGHTS} на {ref}: {r.stderr.strip()}")
    return json.loads(r.stdout)


def _git_role(role: dict) -> dict:
    return role.get("git") or {}


def check(cur: dict, base: dict | None = None) -> tuple[list[str], list[str]]:
    bad: list[str] = []
    warn: list[str] = []
    roles = cur.get("roles") or {}
    for name in REQUIRED_ROLES:
        if name not in roles:
            bad.append(f"нет обязательной роли {name!r}")
    coder = roles.get("coder") or {}
    protected = coder.get("forbidden_roots") or []
    for name, role in roles.items():
        ws = role.get("write_scope_roots") or []
        fb = role.get("forbidden_roots") or []
        for w in ws:
            for f in fb:
                if inside(w, f):
                    bad.append(f"{name}: write_scope {w!r} внутри своего forbidden {f!r}")
        if name != "main" and _git_role(role).get("may_push_master"):
            bad.append(f"{name}: may_push_master=true, разрешено только main")
        if name != "main" and fb:
            for p in protected:
                if not any(inside(p, f) for f in fb):
                    bad.append(f"{name}: protected {p!r} не закрыт forbidden_roots")
        if "parent" in role:
            parent = roles.get(role["parent"])
            if not parent:
                bad.append(f"{name}: parent={role['parent']!r} не существует")
                continue
            pws = parent.get("write_scope_roots") or []
            pfb = parent.get("forbidden_roots") or []
            for w in ws:
                if not any(inside(w, x) for x in pws):
                    bad.append(f"{name}: write_scope {w!r} не входит в права родителя {role['parent']!r}")
            for f in pfb:
                if not any(inside(f, x) for x in fb):
                    bad.append(f"{name}: forbidden родителя {f!r} не унаследован")
            if _git_role(role).get("may_push_master") and not _git_role(parent).get("may_push_master"):
                bad.append(f"{name}: may_push_master=true, у родителя false")
    if base is not None:
        old_roles = base.get("roles") or {}
        for name, role in roles.items():
            if name not in old_roles:
                if not role.get("parent"):
                    bad.append(f"новая роль {name!r}: нет parent (Capability Monotonicity)")
                continue
            old_ws = old_roles[name].get("write_scope_roots") or []
            new_ws = role.get("write_scope_roots") or []
            added = [w for w in new_ws if not any(inside(w, o) for o in old_ws)]
            if added:
                warn.append(f"{name}: расширен write_scope: {', '.join(added)}")
            old_fb = old_roles[name].get("forbidden_roots") or []
            new_fb = role.get("forbidden_roots") or []
            lost = [f for f in old_fb if not any(inside(f, x) for x in new_fb)]
            if lost:
                warn.append(f"{name}: сужен forbidden_roots: {', '.join(lost)}")
    return bad, warn


def selftest() -> int:
    good = {"roles": {
        "coder": {"write_scope_roots": ["tools/"], "forbidden_roots": ["kg/"], "git": {}},
        "main": {"write_scope_roots": ["tools/", "docs/"], "git": {"may_push_master": True}},
        "exper": {"git": {}}, "lit": {"git": {}},
        "helper": {"parent": "coder", "write_scope_roots": ["tools/x/"],
                   "forbidden_roots": ["kg/"], "git": {}},
    }}
    bad, warn = check(good)
    if bad:
        print("selftest FAIL: корректные права отвергнуты:", bad)
        return 1
    broken = json.loads(json.dumps(good))
    broken["roles"]["helper"]["write_scope_roots"].append("docs/")
    bad, _ = check(broken)
    if not any("не входит в права родителя" in x for x in bad):
        print("selftest FAIL: выход ребёнка за права родителя не пойман:", bad)
        return 1
    broken2 = json.loads(json.dumps(good))
    del broken2["roles"]["helper"]["parent"]
    bad, _ = check(broken2, base={"roles": {k: v for k, v in good["roles"].items() if k != "helper"}})
    if not any("нет parent" in x for x in bad):
        print("selftest FAIL: новая роль без parent не поймана:", bad)
        return 1
    print("selftest OK: closure соблюдён, выход за права и новая роль без parent пойманы")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Capability Monotonicity для lab/policy/rights.json")
    ap.add_argument("--root", default=".")
    ap.add_argument("--baseline", help="git-ref для сравнения (например origin/master)")
    ap.add_argument("--strict", action="store_true", help="WARN считать провалом")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    root = Path(args.root).resolve()
    try:
        cur = load(root / RIGHTS)
        base = load_ref(root, args.baseline) if args.baseline else None
    except Exception as e:  # noqa: BLE001
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    bad, warn = check(cur, base)
    roles = cur.get("roles") or {}
    for name, role in roles.items():
        print(f"role={name:<6} ws={len(role.get('write_scope_roots') or []):<2} "
              f"forbidden={len(role.get('forbidden_roots') or []):<2} "
              f"push_master={str(bool(_git_role(role).get('may_push_master'))).lower():<5} "
              f"parent={role.get('parent', '-')}")
    for w in warn:
        print("WARN " + w)
    for b in bad:
        print("FAIL " + b)
    if bad or (args.strict and warn):
        print(f"POLICY_CLOSURE_RED: нарушений {len(bad)}, предупреждений {len(warn)}")
        return 1
    print(f"POLICY_CLOSURE_GREEN: ролей {len(roles)}, нарушений 0, предупреждений {len(warn)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
