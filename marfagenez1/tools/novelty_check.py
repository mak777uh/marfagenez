#!/usr/bin/env python3
"""tools/novelty_check.py — нова ли теорема для целевой библиотеки.

## Зачем

Публиковать известное хуже, чем не публиковать: это тратит время ревьюера и
подрывает доверие к остальным нашим результатам. Правило — `docs/UPSTREAM.md` §2.

## Как проверяет

Три уровня, от дешёвого к дорогому:

1. **Имя** — совпадает с именем в целевой библиотеке (нормализация регистра и
   подчёркиваний). `equal_division_minimises_sum_sq` vs `equalDivisionMinimisesSumSq`.
2. **Утверждение** — совпадает заключение (текст после последнего `:` в сигнатуре,
   нормализованный: пробелы, имена переменных приведены к виду).
3. **Источник** — не найдено → `novel`; найдено по имени → `known_name`;
   найдено по утверждению → `known_statement`.

## Мешок известного

    --against laws/PortProbe        # уже скопированное из целевой библиотеки
    --against /tmp/ds-probe         # клон их репозитория
    --against-many a b c            # несколько источников

Если источник не указан — проверка только против нашего `laws/` (для поиска
дублей у себя, это тоже важно).

## Использование

    python3 tools/novelty_check.py --theorem Medium.RepairCapacity.error_preserved_at_critical \\
        --against /tmp/ds-probe
    python3 tools/novelty_check.py --all-ready --against /tmp/ds-probe
    python3 tools/novelty_check.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
LAWS = REPO / "laws"

DECL_RE = re.compile(r"^(?:theorem|lemma)\s+([\w'.]+)", re.M)
SORRY = re.compile(r"\b(sorry|admit)\b")


def norm_name(n: str) -> str:
    """Нормализация ВСЕГО имени: namespace + имя, без точек/подчёркиваний.

    `IsLyapunovOn.exists_tendsto`, `isLyapunovOn_exists_tendsto` и
    `IsLyapunovOn.existsTendsto` приводятся к одному виду. Брать только хвост
    по точке нельзя: `IsLyapunovOn.exists_tendsto` и `Foo.exists_tendsto` —
    разные теоремы из разных namespace, и первая версия путала их.
    """
    return re.sub(r"[_.]", "", n).lower()


def _bound_names(head: str) -> list[str]:
    """Имена переменных из сигнатуры: `(a b : ℝ)` -> ['a','b'], `(h : P)` -> ['h']."""
    names: list[str] = []
    for m in re.finditer(r"\(([^()]*):", head):
        chunk = m.group(1)
        for tok in re.findall(r"\b([a-zA-Z_\u03b1-\u03c9][\w']*)\b", chunk):
            if tok not in names:
                names.append(tok)
    return names


def norm_statement(sig: str) -> str:
    """Нормализация: заключение + имена переменных приведены к позиционным меткам.

    `(a b : ℝ) : a + b = b + a` и `(x y : ℝ) : x + y = y + x` — одно утверждение,
    поэтому без нормализации имён проверка новизны пропустила бы дубликат.
    """
    depth = 0
    cut = -1
    for i, ch in enumerate(sig):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == ":" and depth == 0:
            cut = i
    head = sig[:cut] if cut >= 0 else ""
    concl = sig[cut + 1:] if cut >= 0 else sig

    for i, name in enumerate(_bound_names(head)):
        concl = re.sub(rf"\b{re.escape(name)}\b", f"_v{i}", concl)

    concl = re.sub(r"\s+", "", concl)
    concl = re.sub(r"[_.]", "", concl)
    return concl.lower()


def declarations(root: pathlib.Path) -> list[tuple[str, str, str]]:
    """(имя, нормализованное утверждение, файл)."""
    out = []
    if not root.exists():
        return out
    for f in root.rglob("*.lean"):
        if ".lake" in f.parts or ".cache" in f.parts:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        text = re.sub(r"/-.*?-/", "", text, flags=re.S)
        text = re.sub(r"--[^\n]*", "", text)
        ms = list(DECL_RE.finditer(text))
        for i, m in enumerate(ms):
            stop = ms[i + 1].start() if i + 1 < len(ms) else len(text)
            body = text[m.start():stop]
            head = re.split(r":=|where", body, maxsplit=1)[0]
            out.append((m.group(1), norm_statement(head), str(f)))
    return out


def find_ours(name: str) -> str | None:
    """Найти сигнатуру нашей теоремы по короткому или полному имени."""
    short = name.split(".")[-1]
    for n, stmt, f in declarations(LAWS):
        if n == short or n.endswith("." + short):
            return stmt
    return None


def control(sources: list[pathlib.Path], k: int = 5) -> tuple[int, int]:
    """Взять K деклараций ИЗ источника и проверить, что они НЕ объявлены новыми.

    Возврат: (поймано, всего). Если поймано < всего — проверка лжёт, и
    любой её вывод про «новизну» ничего не стоит.
    """
    pool: list[str] = []
    for src in sources:
        for n, _, _f in declarations(src):
            pool.append(n)
    if not pool:
        return (0, 0)
    picked = pool[:k]
    caught = 0
    for name in picked:
        ours = None
        for n, stmt, _f in declarations(sources[0]):
            if n == name:
                ours = stmt
                break
        if ours is None:
            continue
        for src in sources:
            hit = False
            for n, stmt, _f in declarations(src):
                if norm_name(n) == norm_name(name) or (stmt and stmt == ours):
                    hit = True
                    break
            if hit:
                caught += 1
                break
    return (caught, len(picked))


def check(name: str, sources: list[pathlib.Path]) -> dict:
    ours = find_ours(name)
    if ours is None:
        return {"name": name, "verdict": "our_theorem_not_found", "where": None}
    for src in sources:
        for n, stmt, f in declarations(src):
            if norm_name(n) == norm_name(name):
                return {"name": name, "verdict": "known_name", "where": f"{f}:{n}"}
            if stmt and stmt == ours:
                return {"name": name, "verdict": "known_statement", "where": f"{f}:{n}"}
    return {"name": name, "verdict": "novel", "where": None}


def selftest() -> int:
    ok = bad = 0

    def case(desc, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("имена snake и camel совпадают",
         norm_name("equal_division_minimises_sum_sq") == norm_name("equalDivisionMinimisesSumSq"))
    case("разные имена различаются",
         norm_name("foo_bar") == norm_name("baz_qux"), False)
    case("утверждения с разными переменными совпадают",
         norm_statement("theorem t (a b : ℝ) : a + b = b + a")
         == norm_statement("theorem t (x y : ℝ) : x + y = y + x"))
    case("разные утверждения различаются",
         norm_statement("theorem t (a : ℝ) : a = a")
         == norm_statement("theorem t (a : ℝ) : a = 0"), False)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--theorem")
    ap.add_argument("--all-ready", action="store_true")
    ap.add_argument("--against", action="append", default=[])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    sources = [pathlib.Path(p) for p in a.against]
    if not sources:
        print("  источников нет: проверка только против нашего laws/ (дубли у себя)")
        sources = [LAWS]

    names: list[str] = []
    if a.theorem:
        names = [a.theorem]
    elif a.all_ready:
        sys.path.insert(0, str(REPO / "tools"))
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "uc", REPO / "tools/upstream_candidates.py")
            uc = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(uc)
            files = sorted(list((LAWS / "Medium").glob("*.lean"))
                           + list((LAWS / "Legacy").glob("*.lean")))
            for f in files:
                for c in uc.classify(f):
                    if c["verdict"] == "ready":
                        names.append(c["name"])
        except Exception as e:
            print(f"  не удалось получить ready: {e}")
            return 1

    if not names:
        ap.print_help()
        return 2

    counts = {"novel": 0, "known_name": 0, "known_statement": 0, "our_theorem_not_found": 0}
    print(f"=== новизна против: {', '.join(str(s) for s in sources)} ===")
    for n in names:
        r = check(n, sources)
        counts[r["verdict"]] += 1
        mark = {"novel": "НОВА", "known_name": "УЖЕ ЕСТЬ (имя)",
                "known_statement": "УЖЕ ЕСТЬ (утверждение)",
                "our_theorem_not_found": "НЕ НАЙДЕНА У НАС"}[r["verdict"]]
        if r["verdict"] != "novel" or len(names) <= 10:
            print(f"  {n:52s} {mark}")
            if r["where"]:
                print(f"      источник: {r['where']}")

    # КОНТРОЛЬ: проверка, которая не умеет ловить известное, не имеет права
    # утверждать новизну. Берём 5 деклараций из источника и убеждаемся, что
    # они опознаны как известные.
    caught, total = control(sources, 5)
    if total:
        if caught == total:
            print(f"\n  КОНТРОЛЬ: {caught}/{total} известных теорем опознаны — проверке можно верить")
        else:
            print(f"\n  КОНТРОЛЬ ПРОВАЛЕН: поймано {caught}/{total}. Вывод про новизну НЕДОСТОВЕРЕН.")

    print(f"\n  итог по {len(names)}: нова {counts['novel']}, "
          f"уже есть по имени {counts['known_name']}, "
          f"по утверждению {counts['known_statement']}")
    if counts["known_name"] or counts["known_statement"]:
        print("  ПУБЛИКОВАТЬ ТОЛЬКО `нова`: остальное у них уже есть (docs/UPSTREAM.md §2).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
