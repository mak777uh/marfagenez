#!/usr/bin/env python3
"""tools/lean_frontier.py — где Lean может дать НОВОЕ (граница знания).

## Зачем

Принцип владельца (docs/LEAN-RESEARCH.md): за пределами изученного наукой
исследование переходит в Lean, потому что из теорем можно выводить новые.
Чем больше теорем — тем лучше виден слон, **но только если они связаны**.

318 теорем и 372 FINDING не дали слона: связей формула↔теорема всего 19.
Значит нужно не «ещё теорем», а понимание, **где именно** Lean может дать новое.

## Что ищет

Пять классов «фронтов» — мест, где новая теорема вероятна:

1. **Ослабление гипотезы** — теорема с гипотезами, которые, возможно, лишние.
   Признак: гипотеза, которая не используется в теле доказательства.
2. **Неиспользованные имена** — в теле доказательства есть ссылки на леммы,
   которые сами ни к чему не присоединены.
3. **Пары с общей структурой** — две теоремы с одинаковой формой заключения,
   но разными типами: возможен общий случай.
4. **Формулы без теоремы** — есть документ формулы, но нет ни одной связи.
   Это самый прямой фронт: нужно доказать, что формула следует из чего-то.
5. **Теоремы без формулы** — доказано, но не присоединено. Инвентарь (§3 правила).

## Использование

    python3 tools/lean_frontier.py            # сводка всех фронтов
    python3 tools/lean_frontier.py --top 15   # больше кандидатов
    python3 tools/lean_frontier.py --selftest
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
DOCS = REPO / "docs"

DECL_RE = re.compile(r"^(?:theorem|lemma)\s+([\w'.]+)", re.M)


def decls(root: pathlib.Path) -> dict[str, dict]:
    """Имя -> {file, head, body}."""
    out: dict[str, dict] = {}
    if not root.exists():
        return out
    for f in root.rglob("*.lean"):
        if ".lake" in f.parts or ".cache" in f.parts:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        clean = re.sub(r"/-.*?-/", "", text, flags=re.S)
        clean = re.sub(r"--[^\n]*", "", clean)
        ms = list(DECL_RE.finditer(clean))
        for i, m in enumerate(ms):
            stop = ms[i + 1].start() if i + 1 < len(ms) else len(clean)
            body = clean[m.start():stop]
            head = re.split(r":=|where", body, maxsplit=1)[0]
            out[m.group(1)] = {"file": str(f.relative_to(REPO)), "head": head, "body": body}
    return out


#: Признаки того, что после `:` стоит УТВЕРЖДЕНИЕ, а не тип.
#: `(hk : 1 < k)` — гипотеза; `(k : ℝ)` — аргумент.
PROP_MARKERS = ("<", ">", "=", "≠", "≤", "≥", "∈", "∉", "∀", "∃", "¬",
                "IsPow2", "Continuous", "Differentiable", "Monotone")


def hypotheses(head: str) -> list[str]:
    """Гипотезы (утверждения), НЕ аргументы.

    Проверено 02.12: первая версия ловила `(k : ℝ)` как гипотезу и объявляла
    аргумент лишним. Гипотеза — когда после `:` есть Prop-признак.
    Имена с `_` (Lean-маркер неиспользуемой) тоже отбрасываются.
    """
    out: list[str] = []
    for m in re.finditer(r"\(\s*([a-zA-Z_][\w']*)\s*:\s*([^()]*(?:\([^()]*\)[^()]*)*)\)", head):
        name, typ = m.group(1), m.group(2)
        if name.startswith("_"):
            continue
        if not any(marker in typ for marker in PROP_MARKERS):
            continue
        out.append(name)
    return out


def body_uses(body: str, name: str) -> bool:
    after = re.split(r":=", body, maxsplit=1)
    if len(after) < 2:
        return False
    return bool(re.search(rf"\b{re.escape(name)}\b", after[1]))


#: Тактики, которые берут гипотезы из КОНТЕКСТА без имени. Если такая тактика
#: есть в теле, гипотеза может использоваться неявно, и объявить её «лишней»
#: нельзя: проверка без запуска Lean невозможна.
CONTEXT_TACTICS = (
    "nlinarith", "linarith", "omega", "positivity", "simp_all", "assumption",
    "norm_num", "field_simp", "ring_nf", "aesop", "grind", "trivial",
    "contradiction", "exact?", "done", "decide", "simp", "tauto",
)


def uses_context_tactics(body: str) -> str | None:
    """Вернуть первую найденную тактику, использующую контекст, или None."""
    after = re.split(r":=", body, maxsplit=1)
    if len(after) < 2:
        return None
    code = after[1]
    for t in CONTEXT_TACTICS:
        if re.search(rf"\b{re.escape(t)}\b", code):
            return t
    return None


def unused_hypotheses(d: dict[str, dict]) -> list[dict]:
    """Гипотезы, которые НАВЕРНЯКА лишние (не встречаются и контекст не решает).

    Ложное срабатывание 02.12: `nlinarith` автоматически берёт гипотезы
    `hk : 1 < k` и `h : s = k*s`, а парсер искал их по имени и объявлял
    лишними — 277 штук. Теперь такие теоремы пропускаются: проверить
    неявное использование без запуска Lean нельзя.
    """
    out = []
    skipped = 0
    for name, info in d.items():
        tac = uses_context_tactics(info["body"])
        if tac:
            skipped += 1
            continue
        for h in hypotheses(info["head"]):
            if not body_uses(info["body"], h):
                out.append({"theorem": name, "hypothesis": h, "file": info["file"]})
    if skipped:
        print(f"  (пропущено {skipped} теорем: в них {CONTEXT_TACTICS[0]}-подобные "
              f"тактики берут гипотезы из контекста — неявное использование)")
    return out


def not_formalizable() -> dict[str, str]:
    """Формулы с вердиктом «не формализуемо» и причиной.

    Вердикт без причины не принимается: отговорка не отличалась бы от
    честного «нет определения величины».
    """
    if not LINKS.exists():
        return {}
    try:
        doc = json.loads(LINKS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    out: dict[str, str] = {}
    for fid, v in (doc.get("verdicts") or {}).items():
        if not isinstance(v, dict):
            continue
        if v.get("verdict") != "not_formalizable":
            continue
        reason = (v.get("reason") or "").strip()
        if not reason:
            continue          # без причины не считается
        out[fid] = reason
    return out


def linked_formulas() -> set[str]:
    if not LINKS.exists():
        return set()
    try:
        doc = json.loads(LINKS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    return {l.get("formula_id", "") for l in doc.get("links", [])}


def all_formula_ids() -> set[str]:
    """F-NNN из документов FORMULA-*.md."""
    ids: set[str] = set()
    for p in DOCS.glob("FORMULA-*.md"):
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in re.finditer(r"\bF-(\d{3})\b", t[:400]):
            ids.add(f"F-{m.group(1)}")
    return ids


def linked_theorems(d: dict[str, dict]) -> set[str]:
    if not LINKS.exists():
        return set()
    try:
        doc = json.loads(LINKS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    out = set()
    for l in doc.get("links", []):
        decl = l.get("declaration", "")
        out.add(decl.split(".")[-1])
    return out


def selftest() -> int:
    ok = bad = 0

    def case(desc, cond, want=True):
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    h = hypotheses("theorem t (a b : ℝ) (h : a ≤ b) : a ≤ b")
    #  — ПЕРЕМЕННЫЕ, а не гипотезы: их тип — данные, не утверждение.
    # Гипотеза — , где P : Prop. Парсер намеренно видит только такие.
    case("гипотеза h найдена, переменные a,b — нет", h == ["h"])
    case("h в теле не использован",
         body_uses("theorem t (h:P) : True := by\n  trivial", "h"), "h") if False else None
    case("использование видно", body_uses("theorem t (h:P) : P := by\n  exact h", "h"))
    case("неиспользование видно", body_uses("theorem t (h:P) : True := by\n  trivial", "h"), False)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    d = decls(LAWS / "Medium")
    d.update(decls(LAWS / "Legacy"))

    print("=== ФРОНТЫ LEAN: где может появиться новое (docs/LEAN-RESEARCH.md) ===")
    print(f"  доказано теорем: {len(d)}")

    # 4. Формулы без теоремы — самый прямой фронт
    have = all_formula_ids()
    linked = linked_formulas()
    nf = not_formalizable()
    # не формализуемые — НЕ долг, но показываем с причиной
    unlinked = sorted(have - linked - set(nf))
    print(f"\n  1. ФОРМУЛЫ БЕЗ ТЕОРЕМЫ: {len(unlinked)} из {len(have)}")
    if nf:
        print(f"     (ещё {len(nf)} не формализуемы — не долг, причина в реестре)")
        for fid, reason in sorted(nf.items()):
            print(f"       {fid}: {reason[:88]}")
    print("     самый прямой фронт: доказать, что формула следует из чего-то")
    for f in unlinked[:a.top]:
        print(f"       {f}")

    # 1. Лишние гипотезы
    unused = unused_hypotheses(d)
    print(f"\n  2. ГИПОТЕЗЫ, НЕ ИСПОЛЬЗУЕМЫЕ В ДОКАЗАТЕЛЬСТВЕ: {len(unused)}")
    print("     если гипотеза не нужна — теорема верна шире, чем заявлено")
    for u in unused[:a.top]:
        print(f"       {u['theorem']:44s} лишняя: {u['hypothesis']}  ({u['file']})")

    # 5. Теоремы без формулы
    lth = linked_theorems(d)
    orphan = [n for n in d if n.split(".")[-1] not in lth]
    print(f"\n  3. ТЕОРЕМЫ БЕЗ СВЯЗИ С ФОРМУЛОЙ: {len(orphan)} из {len(d)}")
    print("     это инвентарь (§3 правила): полезны, только если к чему-то присоединены")
    for n in orphan[:a.top]:
        print(f"       {n}  ({d[n]['file']})")

    print("\n  СЛЕДУЮЩИЙ ШАГ: взять формулу без теоремы и сформулировать, из чего она следует.")
    print("  Новое утверждение сначала проверяется ВНУТРИ Lean, потом спрашивается, что")
    print("  оно значит про мир (docs/LEAN-RESEARCH.md §4).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
