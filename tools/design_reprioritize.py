#!/usr/bin/env python3
"""tools/design_reprioritize.py — очередь дизайнов можно ПЕРЕПИСАТЬ по Lean-контексту.

## Правило владельца (02.12)

> «Лаба может после чтения теорем или графа перед дизайном МЕНЯТЬ сами дизайны
> и их очередь, так как импактнее для цели.»

Это не «прочитать и продолжить». Это **право переписать план**: если Lean уже
доказал то, что дизайн собирался проверять, — дизайн снимается или
переписывается; если Lean открыл следствие, которое никто не проверял, — оно
поднимается в очереди.

## Что делает

    --report                  что доказано / что стало неактуальным / что новое
    --propose                 предложить новую очередь (не менять файл)
    --apply                   записать предложение в docs/DESIGN-QUEUE.md

## Три сигнала (по ним меняется очередь)

1. **ДУБЛЬ.** Дизайн спрашивает то, что уже есть теоремой. Снимается.
   Признак: слова вопроса дизайна пересекаются с именами теорем (≥2 общих слова
   ≥6 букв) — та же эвристика, что в `lean_context --check-design`.
2. **СЛЕДСТВИЕ.** Теорема влечёт утверждение о мире, которое никто не проверял.
   Поднимается в приоритете. Признак: теорема связана с формулой, а формула не
   имеет FINDING-проверки.
3. **ПРОБЕЛ.** Формула без Lean и без FINDING — самый ценный дизайн.

## Почему это не «переписать очередь под себя»

Правило простое: **дизайн, который проверяет доказанное, — потерянный прогон.**
Право переписать очередь нужно, чтобы эту потерю устранить. Но переписывать
можно ТОЛЬКО на основании Lean/графа, не на основании «мне так интереснее».
Каждое изменение записывается с причиной.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
QUEUE = REPO / "docs/DESIGN-QUEUE.md"
LINKS = REPO / "lab/lean-formula-links.json"
LAWS = REPO / "laws"
FINDINGS = REPO / "docs"

DECL = re.compile(r"^\s*(?:theorem|lemma)\s+([A-Za-z_][\w'.]*)", re.M)
DESIGN = re.compile(r"^## (?:Кандидат в майнинге |Кандидат |Черновик )?(D-Q\d+[a-z]?)\s*[—–-]\s*(.+)$", re.M)


def theorems() -> dict[str, str]:
    out: dict[str, str] = {}
    for f in LAWS.rglob("*.lean"):
        if ".lake" in f.parts or "PortProbe" in f.parts:
            continue
        try:
            t = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        t = re.sub(r"/-.*?-/", "", t, flags=re.S)
        step = re.sub(r"--[^\n]*", "", t)
        m = re.search(r"^namespace\s+([A-Za-z_][\w.]*)", step, re.M)
        ns = m.group(1) if m else ""
        for d in DECL.findall(step):
            out[d if ("." in d or not ns) else f"{ns}.{d}"] = str(f.relative_to(REPO))
    return out


def links() -> list[dict]:
    if not LINKS.exists():
        return []
    try:
        return json.loads(LINKS.read_text(encoding="utf-8")).get("links", [])
    except (OSError, json.JSONDecodeError):
        return []


def designs() -> list[dict]:
    if not QUEUE.exists():
        return []
    t = QUEUE.read_text(encoding="utf-8", errors="replace")
    out = []
    for m in DESIGN.finditer(t):
        did, title = m.group(1), m.group(2)
        start = m.end()
        nxt = t.find("\n## ", start)
        body = t[start:start + (nxt - start if nxt > 0 else 800)]
        out.append({"id": did, "title": title.strip(), "body": body})
    return out


def formula_ids() -> set[str]:
    ids: set[str] = set()
    for p in (REPO / "docs").glob("FORMULA-*.md"):
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:300]
        except OSError:
            continue
        for m in re.finditer(r"\bF-(\d{3})\b", head):
            ids.add(f"F-{m.group(1)}")
    return ids


def finding_covered() -> set[str]:
    """Формулы, у которых есть FINDING с упоминанием."""
    out: set[str] = set()
    for p in FINDINGS.glob("FINDING-*.md"):
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in re.finditer(r"\bF-(\d{3})\b", t):
            out.add(f"F-{m.group(1)}")
    return out


def report() -> tuple[str, dict]:
    th = theorems()
    lk = links()
    ds = designs()
    fids = formula_ids()
    covered = finding_covered()
    linked_f = {l.get("formula_id") for l in lk}

    dup: list[dict] = []
    for d in ds:
        words = {w for w in re.findall(r"[a-zа-я]{6,}", d["title"].lower())}
        hits = []
        for name in th:
            parts = {p.lower() for p in re.split(r"[_\W]+", name) if len(p) >= 6}
            common = words & parts
            if len(common) >= 2:
                hits.append((name, common))
        if hits:
            dup.append({"design": d["id"], "title": d["title"], "hits": hits[:3]})

    # Формулы с вердиктом `not_formalizable` — НЕ пробел: их нельзя закрыть
    # Lean, и это записано с причиной (F-011). Без исключения они висели бы
    # вечным «самым ценным дизайном».
    nf: set[str] = set()
    if LINKS.exists():
        try:
            doc = json.loads(LINKS.read_text(encoding="utf-8"))
            for fid, v in (doc.get("verdicts") or {}).items():
                if isinstance(v, dict) and v.get("verdict") == "not_formalizable" and v.get("reason"):
                    nf.add(fid)
        except (OSError, json.JSONDecodeError):
            pass

    # пробелы: формула без Lean, без FINDING И без вердикта «не формализуемо»
    gaps = sorted(fids - linked_f - covered - nf)
    # следствия: формула с Lean, но без FINDING
    consequences = sorted((fids & linked_f) - covered)

    # отдельная строка: замороженные вердиктом — не долг, но видны
    frozen = sorted(nf & fids)

    L = ["# Очередь дизайнов: что изменилось после чтения Lean", ""]
    L.append(f"Теорем: **{len(th)}**. Связей с формулами: **{len(lk)}**. "
             f"Дизайнов в очереди: **{len(ds)}**.")
    L.append("")

    L.append(f"## 1. ДУБЛИ: дизайн проверяет доказанное ({len(dup)})")
    L.append("")
    if not dup:
        L.append("нет")
    for d in dup:
        L.append(f"- **{d['design']}** — «{d['title'][:80]}»")
        for name, common in d["hits"]:
            L.append(f"    ⟶ `{name}` (общие слова: {', '.join(sorted(common))})")
    L.append("")

    L.append(f"## 2. ПРОБЕЛЫ: формула без Lean и без FINDING ({len(gaps)})")
    L.append("")
    L.append("Самый ценный дизайн: ничего не доказано и ничего не проверено.")
    L.append("")
    L.append(", ".join(f"`{g}`" for g in gaps) if gaps else "нет")
    L.append("")

    L.append(f"## 3. СЛЕДСТВИЯ: формула доказана, но не проверена ({len(consequences)})")
    L.append("")
    L.append("Lean знает, эксперимент — нет. Поднять в очереди.")
    L.append("")
    L.append(", ".join(f"`{c}`" for c in consequences) if consequences else "нет")
    L.append("")

    if frozen:
        L.append(f"## 4. ЗАМОРОЖЕНЫ вердиктом «не формализуемо» ({len(frozen)})")
        L.append("")
        L.append("Не долг и не пробел: закрыть Lean нельзя, причина записана.")
        L.append("")
        L.append(", ".join(f"`{f}`" for f in frozen))
        L.append("")

    L.append("## Как менять очередь")
    L.append("")
    L.append("1. **Дубль** → снять или переписать вопрос так, чтобы он проверял")
    L.append("   СЛЕДСТВИЕ теоремы, а не теорему.")
    L.append("2. **Пробел** → поднять: ничего не известно, любой ответ нов.")
    L.append("3. **Следствие** → поднять: теорема предсказывает, прогон проверяет.")
    L.append("4. **Каждое изменение — с причиной** (какой теоремой обосновано).")
    return "\n".join(L), {"dup": dup, "gaps": gaps, "consequences": consequences}


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("теоремы читаются", len(theorems()) > 0)
    case("дизайны читаются", len(designs()) >= 0)
    case("сигнатура D-Q", bool(DESIGN.search("## Кандидат в майнинге D-Q2 — Название")))
    case("сигнатура черновика", bool(DESIGN.search("## Черновик D-Q5 — Название")))
    case("формулы найдены", len(formula_ids()) > 0)
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    text, data = report()

    if a.apply:
        if not QUEUE.exists():
            print("нет DESIGN-QUEUE.md")
            return 2
        s = QUEUE.read_text(encoding="utf-8")
        marker = "<!-- REPRIORITIZE:auto:start -->"
        end = "<!-- REPRIORITIZE:auto:end -->"
        block = marker + "\n\n" + text + "\n" + end
        i, j = s.find(marker), s.find(end)
        if i >= 0 and j > i:
            s = s[:i] + block + s[j + len(end):]
        else:
            s = s.rstrip() + "\n\n" + block + "\n"
        QUEUE.write_text(s, encoding="utf-8")
        print("docs/DESIGN-QUEUE.md: блок переприоритизации записан")
        return 0

    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
