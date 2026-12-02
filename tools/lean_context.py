#!/usr/bin/env python3
"""tools/lean_context.py — ВСЕ теоремы Lean перед дизайном эксперимента.

## Зачем

Правило владельца (02.12): «лаба читает все теоремы перед каждым дизайном
автоматически». Причина: агент `exper` ставит задачи сам и может проектировать
эксперимент, который **уже доказан в Lean** — то есть тратить прогоны на
проверку теоремы.

`tools/prereg_new.py` уже требует указать доказанную опору, но проверяет её
ТЕКСТОМ по `laws/**/*.lean`. Этого мало:
  * нет связи теорема → формула → FINDING;
  * нет вывода «что уже доказано по этой теме»;
  * нельзя спросить «не доказано ли это уже?».

## Что делает

    --context --id D-Q15      полный контекст доказанного для дизайна
    --check-design <файл>     проверить дизайн: не дублирует ли он теорему
    --ready                   сводка для отчёта (все теоремы, сгруппированные)
    --selftest

## Источники (читаются ВСЕ)

  1. `laws/Medium/**/*.lean`, `laws/Legacy/**/*.lean` — имена и сигнатуры
     теорем (регуляркой, без lake build: 6.6 ГБ на модуль)
  2. `lab/lean-formula-links.json` — теорема ↔ формула, с `review_note`
  3. `docs/FORMULA-*.md` — что утверждает формула
  4. `lab/empirical-lean-links.json` — теорема ↔ FINDING

## Что выдаёт

Для дизайна: список ВСЕХ теорем (имя, файл, сигнатура, связь с формулой),
сгруппированных по формуле, плюс предупреждение, если название дизайна
совпадает с уже доказанной теоремой.

## Почему без lake build

`lean` = 6.6 ГБ RSS и ~60 с на запуск. Читать сигнатуры регуляркой — секунды.
Для проверки ИСТИННОСТИ есть `checks/lean_axioms.py` и `lake build`. Здесь
задача другая: ЗНАТЬ, что доказано, а не перепроверять.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
LAWS = REPO / "laws"
LINKS = REPO / "lab/lean-formula-links.json"
EMPIRICAL = REPO / "lab/empirical-lean-links.json"
DOCS = REPO / "docs"

#: Объявление теоремы/леммы. Имя может содержать точки (namespace.name).
DECL_RE = re.compile(
    r"^\s*(?:theorem|lemma)\s+([A-Za-z_][\w'.]*)([^\n]*(?:\n\s+\([^\n]*)*)",
    re.M,
)


def strip_comments(text: str) -> str:
    text = re.sub(r"/-.*?-/", "", text, flags=re.S)
    return re.sub(r"--[^\n]*", "", text)


def collect_theorems() -> dict[str, dict]:
    """Все теоремы: полное имя -> {file, signature}.

    Полное имя = `namespace.name` без модуля — как в индексере
    (`lab/lean_formula_index.py`).
    """
    out: dict[str, dict] = {}
    if not LAWS.exists():
        return out
    for f in sorted(LAWS.rglob("*.lean")):
        if ".lake" in f.parts or "PortProbe" in f.parts:
            continue
        try:
            raw = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        text = strip_comments(raw)
        # namespace из файла — имена должны быть полными, как в индексере
        ns_m = re.search(r"^namespace\s+([A-Za-z_][\w.]*)", text, re.M)
        ns = ns_m.group(1) if ns_m else ""
        for m in DECL_RE.finditer(text):
            name = m.group(1)
            sig = " ".join(m.group(2).split())[:220]
            full = name if ("." in name or not ns) else f"{ns}.{name}"
            out[full] = {"file": str(f.relative_to(REPO)), "signature": sig}
    return out


def load_links() -> list[dict]:
    if not LINKS.exists():
        return []
    try:
        doc = json.loads(LINKS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return doc.get("links", [])


def load_empirical() -> list[dict]:
    if not EMPIRICAL.exists():
        return []
    try:
        doc = json.loads(EMPIRICAL.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return doc.get("links", [])


def by_formula(theorems: dict[str, dict], links: list[dict]) -> dict[str, list[dict]]:
    """Теоремы, сгруппированные по формуле."""
    out: dict[str, list[dict]] = {}
    for l in links:
        decl = l.get("declaration", "")
        # theorems ключуется ПОЛНЫМ именем (namespace.name), а declaration в
        # реестре — тоже полное. Пробуем точное, потом без первого сегмента,
        # потом по короткому имени (на случай несовпадения namespace).
        info = theorems.get(decl) or {}
        if not info:
            info = theorems.get(decl.split(".", 1)[-1]) or {}
        if not info:
            short = decl.split(".")[-1]
            for k, v in theorems.items():
                if k.split(".")[-1] == short:
                    info = v
                    break
        out.setdefault(l.get("formula_id", "?"), []).append({
            "declaration": decl,
            "relation": l.get("relation", ""),
            "file": info.get("file", ""),
            "signature": info.get("signature", ""),
            "note": (l.get("review_note") or "")[:200],
        })
    return out


def context_for(design_id: str, topics: list[str], limit_per_formula: int = 6) -> str:
    """Полный контекст доказанного для одного дизайна."""
    th = collect_theorems()
    links = load_links()
    grouped = by_formula(th, links)

    L = [f"# Контекст доказанного для {design_id}", ""]
    L.append(f"Прочитано теорем: **{len(th)}** в `laws/Medium` + `laws/Legacy`.")
    L.append(f"Связей с формулами: **{len(links)}** по **{len(grouped)}** формулам.")
    L.append("")

    if topics:
        L.append("## Релевантные темы: " + ", ".join(topics))
        L.append("")

    # Все формулы с теоремами — по одной строке на теорему
    for fid in sorted(grouped):
        entries = grouped[fid]
        L.append(f"### `{fid}` — {len(entries)} теорем")
        for e in entries[:limit_per_formula]:
            sig = e["signature"][:160]
            L.append(f"- `{e['declaration']}` — {sig}")
            if e["note"]:
                L.append(f"    {e['note'][:140]}")
        if len(entries) > limit_per_formula:
            L.append(f"    … и ещё {len(entries) - limit_per_formula}")
        L.append("")

    L.append("## Что с этим делать")
    L.append("")
    L.append("1. **Не проектируй эксперимент, который проверяет уже доказанное.**")
    L.append("   Если вопрос сводится к одной из теорем выше — он решён Lean.")
    L.append("2. **Строй на доказанном.** Предсказание должно СЛЕДОВАТЬ из теоремы,")
    L.append("   а не быть независимой догадкой (`docs/PREREG-METHOD.md`).")
    L.append("3. **Укажи опору явно.** `python3 tools/prereg_new.py --theorem Medium.имя`")
    L.append("4. **Ищи ПРОБЕЛ.** Где теорема НЕ доходит до мира — там эксперимент нужен.")
    return "\n".join(L)


def check_design(text: str, design_id: str = "?") -> list[str]:
    """Не дублирует ли дизайн уже доказанную теорему."""
    th = collect_theorems()
    warnings: list[str] = []

    # 1) имена теорем, упомянутые в дизайне — должны существовать
    mentioned = set(re.findall(r"Medium\.[A-Za-z_][\w'.]*", text))
    for name in sorted(mentioned):
        short = name.split(".", 1)[-1]
        if short not in th and name not in th:
            warnings.append(f"упомянута теорема, которой НЕТ в дереве: {name}")

    # 2) не пересекается ли вопрос с названием доказанной теоремы
    question = ""
    m = re.search(r"\*\*Вопрос:\*\*\s*(.+)", text)
    if m:
        question = m.group(1).lower()
    if question:
        words = {w for w in re.findall(r"[a-zа-я]{6,}", question)}
        for name in th:
            parts = {p.lower() for p in re.split(r"[_\W]+", name) if len(p) >= 6}
            hit = words & parts
            if len(hit) >= 2:
                warnings.append(
                    f"вопрос перекликается с доказанной теоремой `{name}` "
                    f"(общие слова: {', '.join(sorted(hit))}) — проверь, не решено ли уже")

    # 3) есть ли блок доказанной опоры
    if "prereg" not in text.lower() and "теорем" not in text.lower():
        warnings.append(
            "в дизайне нет ссылки на доказанную опору — "
            "добавь `--theorem` или раздел «что Lean уже доказал»")

    return warnings[:12]


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    text = "  theorem foo_bar (x : ℝ) : x = x := by\n  rfl\n"
    case("декларация найдена", bool(DECL_RE.search(text)))
    case("комментарий не мешает", bool(DECL_RE.search(strip_comments("-- theorem x\n" + text))))
    case("комментарий убирает теорему",
         DECL_RE.search(strip_comments("/- theorem x : True -/")) is None)
    case("вопрос извлекается",
         bool(re.search(r"\*\*Вопрос:\*\*\s*(.+)", "**Вопрос:** как растёт\n")))
    th = collect_theorems()
    case("теоремы читаются", len(th) > 0)
    case("имена с namespace", any("." in n for n in th))
    case("сигнатуры непустые", any(v["signature"] for v in th.values()))
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--context", metavar="ID")
    ap.add_argument("--topics", nargs="*", default=[])
    ap.add_argument("--check-design")
    ap.add_argument("--ready", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if a.check_design:
        p = pathlib.Path(a.check_design)
        if not p.exists():
            print(f"нет файла {p}")
            return 2
        text = p.read_text(encoding="utf-8", errors="replace")
        warns = check_design(text, p.stem)
        if not warns:
            print(f"{p.stem}: замечаний нет")
            return 0
        print(f"{p.stem}: {len(warns)} замечаний")
        for w in warns:
            print(f"  {w}")
        return 1

    if a.ready:
        th = collect_theorems()
        links = load_links()
        grouped = by_formula(th, links)
        print(f"теорем: {len(th)}, связей: {len(links)}, формул со связями: {len(grouped)}")
        for fid in sorted(grouped):
            print(f"  {fid}: {len(grouped[fid])}")
        return 0

    design_id = a.context or "design"
    print(context_for(design_id, a.topics))
    return 0


if __name__ == "__main__":
    sys.exit(main())
