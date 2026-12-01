#!/usr/bin/env python3
"""tools/empirical_scan.py — цепочка «passed-эксперимент → Lean-теорема».

## Зачем

`passed`-эксперимент не заканчивается FINDING. Он порождает утверждение,
которое можно доказать в Lean — или честно признать, что нельзя без новой
модели. Правило: `docs/LEAN-FROM-EMPIRICS.md`.

Практика 01.12: `FINDING-EXP-2026-4108` (5/5 gates) показал числами, что при
`γ = γ*` коллапс — асимптотика, а Lean этого не знал. Из трёх `passed`
экспериментов только `4108` дал формализуемые утверждения; `4107` — нет,
потому что его монотонность про политику ремонта, которой в Lean нет.
Это не провал, а карта, что добавлять следующим.

## Что проверяет

    --gaps                 `passed`-FINDING без записи в реестре (нарушение правила)
    --check                все теоремы в реестре существуют в laws/
    --upgrade-candidates   формулы, у которых есть и эмпирика, и теорема (кандидаты в verified)
    --selftest

Реестр: `lab/empirical-lean-links.json`.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"
LAWS = REPO / "laws"
REGISTRY = REPO / "lab/empirical-lean-links.json"

#: Признаки того, что FINDING объявляет научный исход passed.
PASSED_RE = re.compile(
    r"(?:scientific_outcome\s*=\s*`?passed|outcome:\*\*\s*`?passed|"
    r"outcome\s*=\s*`?passed|фактический исход\s*`?passed|\*\*passed\*\*)", re.I)

DECL_RE = re.compile(r"^(?:theorem|lemma)\s+([\w'.]+)", re.M)


def proven_names() -> set[str]:
    """Полные имена деклараций: namespace.name, имя с модулем и оба через точку."""
    names: set[str] = set()
    if not LAWS.exists():
        return names
    for f in LAWS.rglob("*.lean"):
        if ".lake" in f.parts or ".cache" in f.parts:
            continue
        ns: list[str] = []
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        mod = ".".join(f.relative_to(LAWS).with_suffix("").parts)
        for line in text.splitlines():
            st = line.strip()
            m = re.match(r"^namespace\s+([\w.]+)", st)
            if m:
                ns.append(m.group(1))
                continue
            if re.match(r"^end\b", st):
                if ns:
                    ns.pop()
                continue
            d = DECL_RE.match(st)
            if d:
                short = d.group(1)
                if ns:
                    names.add(f"{ns[-1]}.{short}")
                    names.add(f"{mod}.{short}")
                    names.add(f"{mod}.{ns[-1]}.{short}")
                else:
                    names.add(short)
                    names.add(f"{mod}.{short}")
    return names


def passed_findings() -> list[str]:
    out = []
    for p in sorted(DOCS.glob("FINDING-*.md")):
        if p.name == "FINDING-LEAN.md":
            continue  # это ПРАВИЛО, а не находка
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not PASSED_RE.search(t):
            continue
        # passed у ФОРМАЛИЗАЦИИ — не эмпирика. FINDING-S3-* прямо говорит:
        # "passed относится к корректности формализации, а не к подтверждённости".
        # История двух прогонов (FINDING-317: первый failed, второй passed) —
        # тоже не эксперимент, а разбор дефекта постановки.
        if "корректности формализации" in t or "дефект постановки" in t:
            continue
        out.append(p.name)
    return out


def load_registry() -> dict:
    if not REGISTRY.exists():
        return {"schema": "empirical-lean-links/v1", "links": []}
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def selftest() -> int:
    ok = bad = 0

    def case(name, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {name}")

    case("passed распознан",
         bool(PASSED_RE.search("**scientific_outcome = passed (5/5 gates")))
    case("outcome:** passed распознан",
         bool(PASSED_RE.search("**Submission outcome:** `passed`.")))
    case("void НЕ passed",
         bool(PASSED_RE.search("**Submission outcome:** `void`")), False)
    case("insensitive НЕ passed",
         bool(PASSED_RE.search("classification = insensitive_by_construction")), False)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gaps", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--upgrade-candidates", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    reg = load_registry()
    links = reg.get("links", [])
    covered = {l["finding"] for l in links}
    passed = passed_findings()

    if a.check:
        known = proven_names()
        bad = 0
        for l in links:
            th = l.get("theorem")
            if not th:
                continue
            if th not in known:
                print(f"  НЕТ ТЕОРЕМЫ: {l['finding']} -> {th}")
                bad += 1
        print(f"\n  записей: {len(links)}, теорем не найдено: {bad}")
        return 0 if bad == 0 else 1

    if a.upgrade_candidates:
        cand = [l for l in links
                if l.get("outcome") == "passed" and l.get("theorem")
                and l.get("formalizable") == "yes"]
        print("=== кандидаты в verified (эмпирика + теорема) ===")
        if not cand:
            print("  нет: ни у одной формулы нет одновременно прогона и теоремы")
        for l in cand:
            print(f"  {l['finding']} -> {l['theorem']}")
            print(f"    утверждение: {l.get('claim', '')[:80]}")
        print("\n  verified требует ТРЁХ: прогон, теорема, связь между ними (docs/LEAN-FROM-EMPIRICS.md §6).")
        return 0

    # по умолчанию и --gaps
    gaps = [f for f in passed if f not in covered]
    print("=== passed-эксперименты и их Lean-следствие ===")
    print(f"  passed FINDING: {len(passed)}")
    print(f"  записей в реестре: {len(links)}")
    print(f"  формализуемо: {sum(1 for l in links if l.get('formalizable') == 'yes')}")
    print(f"  не формализуемо: {sum(1 for l in links if l.get('formalizable') == 'no')}")

    if gaps:
        print(f"\n  ПРОБЕЛЫ ({len(gaps)}) — passed без записи в реестре:")
        for g in gaps:
            print(f"    {g}")
        print("\n  Правило: passed-FINDING не принимается без записи в")
        print("  lab/empirical-lean-links.json — с теоремой ИЛИ со списком missing.")
        return 1

    print("\n  все passed-эксперименты покрыты реестром")
    return 0


if __name__ == "__main__":
    sys.exit(main())
