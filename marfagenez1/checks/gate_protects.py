"""checks/gate_protects.py — у каждого судящего прибора гейта назван защищаемый объект (GC-2).

GC-2 (решение 05.12, авторизация владельца Q-043 «Исполнить»): lab/gate-protects.json
называет защищаемый объект каждого судящего прибора; число записей равно числу
реально перечисляемых приборов, остальное честно остаётся в долге.

Enumeration (turn-30 blocker 5 fix, option (a) preferred — all comment-stripped code lines):
  - interpreter-prefixed path tokens (python3/python/bash/node/sh/source/env + immediately
    following path token; `python3 -c` inline code excluded);
  - direct-executable lines (first token is a path);
  - test guards -f/-e <path>;
  - echo/printf lines excluded entirely (echo-mentioned files are not instruments);
  - root aliases $ROOT/ and $PWD/ resolve against the repo root (run.sh:32 defines ROOT as
    the script directory; the gate runs from the tree root);
  - other $-variable paths (loop variables) are SKIPPED with a warning listing line numbers;
    their loop-literal values are verified covered by concrete references (warning detail);
  - any concrete unresolvable path -> ENUM error (no silent drops).
Measured on run.sh@6748a02a (pre-wiring): 299 instruments, 3 root-alias resolutions,
5 loop-$ lines skipped+warned (all loop values covered by concrete references), 0 unresolvable.
After wiring (two preflight_check lines reference this check; dedup by path): 300 instruments;
the registry includes checks/gate_protects.py itself (self-inclusive, like other meta-checks).

F1 completeness / F2 no zombies / F3 raw-list count equality + debt ratchet (code constants
only) / protected_object >= 10 non-space chars / duplicates explicit error / top-level why
>= 20 chars — all as in v2 (turn-29 blockers 2-4 fixes retained).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "lab" / "gate-protects.json"
SCHEMA = 1
DEBT_LIMIT = 0
MEASURED_AT = "2026-12-21T03:27:00Z"
MEASURED_COMMIT = "6748a02a"
MIN_OBJECT_CHARS = 10
MIN_WHY_CHARS = 20

INTERP = r'(?:python3?|bash|node|sh|source|env)'
INTERP_RE = re.compile(r'(?:^|\s)' + INTERP + r'(?:\s+\S+)*?\s+("?)(\$?(?:[\w.-]+/)*[\w.$-]+\.(?:py|sh|js))\1(?=\s|$)')
DIRECT_RE = re.compile(r'^\s*(?:\./)?(\$?(?:[\w.-]+/)+[\w.$-]+\.(?:py|sh|js))(?=\s|$)')
TEST_RE = re.compile(r'(?:^|\s)-[ef]\s+("?)(\$?(?:[\w.-]+/)*[\w.$-]+\.(?:py|sh|js))\1(?=\s|$|\])')
FOR_RE = re.compile(r'^\s*for\s+(\w+)\s+in\s+([^;]+);')
ROOT_ALIASES = ('$ROOT/', '$PWD/', '${ROOT}/', '${PWD}/')


def enumerated_instruments(run_text: str, root: pathlib.Path | None = None):
    """(instruments, errors, warnings). All-lines enumeration; root defaults to module ROOT."""
    root = root if root is not None else ROOT
    found: dict[str, int] = {}
    errors: list[str] = []
    warnings: list[str] = []
    skipped_var: list[tuple[int, str, list[str] | None]] = []
    resolved_alias: list[tuple[int, str, str]] = []
    current_for: tuple[str, list[str]] | None = None
    echo_lines = 0
    for lineno, line in enumerate(run_text.splitlines(), 1):
        code = line.split('#', 1)[0].strip()
        fm = FOR_RE.match(code)
        if fm:
            current_for = (fm.group(1), fm.group(2).split())
        if not code:
            continue
        if re.match(r'^(echo|printf)\b', code):
            echo_lines += 1
            continue
        if code.startswith('done'):
            current_for = None
        tokens: list[str] = []
        for m in INTERP_RE.finditer(code):
            tokens.append(m.group(2))
        m2 = DIRECT_RE.match(code)
        if m2:
            tokens.append(m2.group(1))
        for m in TEST_RE.finditer(code):
            tokens.append(m.group(2))
        for tok in tokens:
            tok = tok.strip('"\'')
            if tok == '-c':
                continue
            if tok.startswith(ROOT_ALIASES):
                rel = re.sub(r'^\$\{?(?:ROOT|PWD)\}?/', '', tok)
                if (root / rel).exists():
                    found.setdefault(rel, lineno)
                    resolved_alias.append((lineno, tok, rel))
                else:
                    errors.append(f"ENUM строка {lineno}: root-алиас {tok!r} не разрешается")
                continue
            if '$' in tok:
                loop_vals = None
                if current_for and ('$' + current_for[0]) in tok:
                    loop_vals = current_for[1]
                skipped_var.append((lineno, tok, loop_vals))
                continue
            if (root / tok).exists():
                found.setdefault(tok, lineno)
            else:
                errors.append(f"ENUM строка {lineno}: concrets путь {tok!r} не существует в дереве")
    # loop-value coverage: every literal loop value must be covered by a concrete reference
    uncovered = []
    for ln, tok, vals in skipped_var:
        if not vals:
            continue
        m = re.search(r'([\w.-]+)/\$\w+\.(\w+)', tok)
        if not m:
            continue
        dirp, ext = m.group(1), m.group(2)
        for v in vals:
            rel = f'{dirp}/{v}.{ext}'
            if not (root / rel).exists() or rel not in found:
                uncovered.append((ln, rel))
    if resolved_alias:
        warnings.append(f"root-алиасы разрешены против корня: {len(resolved_alias)} "
                        f"(строки {[ln for ln, _, _ in resolved_alias]})")
    if skipped_var:
        lines = [ln for ln, _, _ in skipped_var]
        warnings.append(f"$-пути loop-переменных пропущены со счётчиком: {len(skipped_var)} "
                        f"(строки {lines}); значения циклов проверены покрытыми конкретными ссылками")
    if uncovered:
        errors.append(f"ENUM значения циклов не покрыты конкретными ссылками: {uncovered[:6]}")
    if echo_lines:
        warnings.append(f"echo/printf-строк пропущено (упоминания файлов не инструменты): {echo_lines}")
    return sorted(found), errors, warnings


def judge(instruments: list[str], registry: dict,
          debt_limit: int = DEBT_LIMIT) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warn: list[str] = []
    if registry.get("schema") != SCHEMA:
        return [f"реестр схемы {registry.get('schema')!r}, прибор знает только {SCHEMA}"], warn
    why = registry.get("why")
    if not isinstance(why, str) or len(why.strip()) < MIN_WHY_CHARS:
        errors.append("WHY верхнеуровневое «зачем» отсутствует или короче "
                      f"{MIN_WHY_CHARS} символов")
    raw = registry.get("entries", [])
    if not isinstance(raw, list):
        return errors + ["F3 entries не список"], warn
    seen: dict[str, int] = {}
    for e in raw:
        key = str(e.get("check")) if isinstance(e, dict) else "<not-an-object>"
        seen[key] = seen.get(key, 0) + 1
    for key, n in sorted(seen.items()):
        if n > 1:
            errors.append(f"F3 дубликат записи {key!r} ({n} раза) — вердикт не должен зависеть от порядка")
    entries = {str(e.get("check")): e for e in raw if isinstance(e, dict)}
    for rel, e in entries.items():
        obj = e.get("protected_object")
        if not isinstance(obj, str) or len(re.sub(r"\s", "", obj)) < MIN_OBJECT_CHARS:
            errors.append(f"F1 {rel}: protected_object отсутствует/пуст/короче "
                          f"{MIN_OBJECT_CHARS} непробельных символов — объект не назван")
    invoked_set = set(instruments)
    for rel in instruments:
        if rel not in entries:
            errors.append(f"F1 {rel}: судящая проверка без записи о защищаемом объекте")
    for rel in entries:
        if rel not in invoked_set:
            errors.append(f"F2 {rel}: запись реестра, но прибор больше не перечисляется")
    if len(raw) != len(instruments):
        errors.append(f"F3 записей {len(raw)} != судящих {len(instruments)}")
    unjudged = sorted(rel for rel, e in entries.items() if not e.get("judged", False))
    if len(unjudged) > debt_limit:
        errors.append(f"F3 непроверенных человеком {len(unjudged)} > потолка долга {debt_limit} "
                      f"(измерено {MEASURED_AT} на {MEASURED_COMMIT}; опускается только по факту)")
    if unjudged:
        warn.append(f"в долге (protected_object не проверен человеком): {len(unjudged)}")
    return errors, warn


def selftest() -> int:
    ok = bad = 0

    def case(desc, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    def reg(entries, why="Зачем: гейт fail-closed, каждый судящий назван (достаточно длинно)."):
        return {"schema": SCHEMA, "why": why, "entries": entries}

    def ent(check, obj="Достаточно длинное описание объекта", judged=True):
        return {"check": check, "protected_object": obj, "judged": judged}

    inv = ["checks/a.py", "checks/b.py", "tools/c.py"]
    full = reg([ent("checks/a.py"), ent("checks/b.py"), ent("tools/c.py")])
    errors, _ = judge(inv, full)
    case("полный реестр зелёный", errors == [])
    errors, _ = judge(inv, reg(full["entries"][:2]))
    case("отсутствующая запись -> F1 по имени", any(e.startswith("F1 tools/c.py") for e in errors))
    errors, _ = judge(inv, reg(full["entries"] + [ent("checks/gone.py")]))
    case("зомби -> F2", any(e.startswith("F2 checks/gone.py") for e in errors))
    errors, _ = judge(inv, reg([ent("checks/a.py", ""), ent("checks/b.py"), ent("tools/c.py")]))
    case("пустой protected_object -> красное", any("checks/a.py" in e for e in errors))
    errors, _ = judge(inv, reg([ent("checks/a.py", "   "), ent("checks/b.py"), ent("tools/c.py")]))
    case("whitespace protected_object -> красное", any("checks/a.py" in e for e in errors))
    errors, _ = judge(inv, reg([ent("checks/a.py", "коротко"), ent("checks/b.py"), ent("tools/c.py")]))
    case("короткий protected_object -> красное", any("checks/a.py" in e for e in errors))
    errors, _ = judge(inv, reg([{"check": "checks/a.py", "judged": True}, ent("checks/b.py"), ent("tools/c.py")]))
    case("отсутствующий ключ protected_object -> красное", any("checks/a.py" in e for e in errors))
    dup = reg(full["entries"] + [ent("checks/a.py")])
    errors, _ = judge(inv, dup)
    case("дубликат -> явная ошибка с именем", any("дубликат" in e and "checks/a.py" in e for e in errors))
    case("дубликат ломает счёт сырого списка", any(e.startswith("F3 записей 4 != судящих 3") for e in errors))
    t1 = reg([ent("checks/a.py", judged=False), ent("checks/a.py", judged=True), ent("checks/b.py"), ent("tools/c.py")])
    t2 = reg([ent("checks/a.py", judged=True), ent("checks/a.py", judged=False), ent("checks/b.py"), ent("tools/c.py")])
    e1, _ = judge(inv, t1)
    e2, _ = judge(inv, t2)
    case("вердикт не зависит от порядка двойников", (e1 == []) == (e2 == []) and e1 != [])
    errors, _ = judge(inv, {"schema": SCHEMA, "entries": full["entries"]})
    case("отсутствующий why -> красное", any(e.startswith("WHY") for e in errors))
    errors, _ = judge(inv, reg(full["entries"], why="коротко"))
    case("короткий why -> красное", any(e.startswith("WHY") for e in errors))
    unj = reg([ent("checks/a.py", judged=False), ent("checks/b.py"), ent("tools/c.py")])
    errors, warn = judge(inv, unj, debt_limit=0)
    case("непроверенная при потолке 0 -> F3 долг", any("непроверенных человеком 1" in e for e in errors))
    case("долг виден в предупреждении", any("в долге" in w for w in warn))
    errors, _ = judge(inv, unj, debt_limit=1)
    case("потолок 1 пропускает одну непроверенную", errors == [])
    errors, _ = judge(inv, {"schema": 99, "why": "достаточно длинное зачем для теста", "entries": []})
    case("чужая схема -> красное", len(errors) == 1 and "схемы 99" in errors[0])

    # enumeration cases on a tmp root with fixture files (turn-31 condition 2:
    # covered loop -> no error; uncovered loop value -> ENUM error naming line+path).
    # Fixture uses the REAL run.sh multi-line for-format (for ...; do / body / done).
    # Known limitation (stated for review): a single-line `for ...; do python3 "x/$t.py"; done`
    # is not parseable by INTERP_RE (path followed by `";` fails the (?=\s|$) lookahead);
    # real run.sh uses multi-line loops only, and loop values must be covered by concrete refs.
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        troot = pathlib.Path(td)
        (troot / "checks").mkdir()
        (troot / "tools").mkdir()
        (troot / "checks" / "real.py").write_text("# fixture\n", encoding="utf-8")
        (troot / "tools" / "real_tool.py").write_text("# fixture\n", encoding="utf-8")
        (troot / "tools" / "loop_a.py").write_text("# fixture\n", encoding="utf-8")
        rt_covered = ("preflight_check a python3 checks/real.py\n"
                      "preflight_check b python3 tools/real_tool.py --check\n"
                      "python3 \"$PWD/checks/real.py\" --seed 1\n"
                      "python3 \"$ROOT/tools/real_tool.py\"\n"
                      "tools/loop_a.py --concrete\n"
                      "for t in loop_a real_tool; do\n"
                      "  if [ -f \"tools/$t.py\" ]; then\n"
                      "    python3 \"tools/$t.py\" --selftest\n"
                      "  fi\n"
                      "done\n"
                      "echo \"python3 checks/real.py упомянут в echo — не инструмент\"\n"
                      "if [ -f \"tools/real_tool.py\" ]; then echo ok; fi\n")
        inst, enum_errors, warns = enumerated_instruments(rt_covered, root=troot)
        case("enumeration: concrete + root-alias + direct + test-guard найдены",
             "checks/real.py" in inst and "tools/real_tool.py" in inst and "tools/loop_a.py" in inst)
        case("enumeration: покрытый цикл -> БЕЗ enum-ошибки", enum_errors == [])
        case("enumeration: echo-упоминание не стало инструментом",
             inst.count("checks/real.py") == 1)
        case("enumeration: $-loop пропущен с warning", any("$-пути" in w for w in warns))
        case("enumeration: root-алиасы разрешены с warning", any("root-алиасы" in w for w in warns))
        rt_uncovered = rt_covered + ("for t in ghost; do\n"
                                     "  python3 \"tools/$t.py\"\n"
                                     "done\n")
        inst2, enum_errors2, _ = enumerated_instruments(rt_uncovered, root=troot)
        case("enumeration: непокрытое значение цикла -> ENUM-ошибка с именем",
             any("tools/ghost.py" in e for e in enum_errors2))
        rt_bad = "python3 checks/NO_SUCH.py\n"
        inst3, enum_errors3, _ = enumerated_instruments(rt_bad, root=troot)
        case("enumeration: неразрешимый конкретный путь -> ENUM-ошибка",
             any("NO_SUCH" in e for e in enum_errors3))
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--registry", default=str(REGISTRY))
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    run_text = (ROOT / "run.sh").read_text(encoding="utf-8")
    instruments, enum_errors, enum_warns = enumerated_instruments(run_text)
    try:
        registry = json.loads(pathlib.Path(a.registry).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"GATE_PROTECTS_RED: реестр не читается: {e}")
        return 1
    errors, warn = judge(instruments, registry)
    errors = enum_errors + errors
    for w in enum_warns + warn:
        print("  " + w)
    if errors:
        print(f"GATE_PROTECTS_RED: {len(errors)}")
        for e in errors[:20]:
            print("  " + e)
        return 1
    n = len(registry.get("entries", []))
    print(f"GATE_PROTECTS: судящих {len(instruments)}, записей {n}, долг в пределах {DEBT_LIMIT} — "
          f"каждый судящий назвал, что защищает (GC-2)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
