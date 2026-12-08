"""Does the README still describe the model that exists?

The README claims things are *absent* from the model, and those claims go stale the moment a
feature is added. This happened for three rows at once (read price, policy variation, a space of
configurations): the README said "no cost" and "no variation" for fourteen cycles after both had
been built.

No language model and no judgement - three mechanical rules:

  1. every declared feature must be **mentioned** in the README by its code name;
  2. every declared stale phrase must be **gone** from the README;
  3. the two showcases (README and POSITIVE) must not contradict each other about the
     same part of the elephant: "не сделано" in one and "да/частично" in the other is
     the defect the owner named on 08.12.2026 ("дефект витрины, а не мелочь") - the
     README called the trunk "one number without a price" while reading had been paid
     since FINDING-156, and POSITIVE called the skin absent while `skin.rs` and the
     compartment theorems were in the tree.

    python3 checks/readme_features.py
"""

from __future__ import annotations

import pathlib
import sys

# code features that the README must acknowledge by name
FEATURES = [
    ("read_cost", "the price of a look"),
    ("sight_radius", "a window of perception"),
    ("set_policy_mutation", "variation between parent and child"),
    ("birth_cost_per_cell", "birth priced by size"),
    ("ShapeEconomy", "the economy of a shape"),
    ("Pool", "a shared stock"),
    ("fixed_cost", "a cost every form pays once"),
]

# phrases that were true once and must not come back
STALE = [
    "без затрат и без решения",
    "вариации и передачи организации",
    "цена и выбор при чтении среды",
    # `structure` was removed on 2026-11-14 (decision D2). A sentence that still defines it
    # describes a model that no longer exists.
    "structure ≡ 1 − damage",
]


#: Признаки вердикта в таблицах частей слона (README и POSITIVE).
NEGATIVE = ("не сделано", "**нет**", "| нет ", "нет |")
PARTIAL = ("частично",)
POSITIVE_WORD = ("**да**", "сделано", "закон доказан")


def part_verdicts(text: str) -> dict[str, str]:
    """Вердикт по каждой части слона из таблицы: {'хобот': 'negative'|'partial'|'positive'}.

    Читаются только строки-таблицы, начинающиеся с `| **` — в остальной прозе те же
    слова встречаются случайно (и это ловилось: `goal_features` уже ограничивал
    область по той же причине).
    """
    out: dict[str, str] = {}
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("| **") or s.count("|") < 3:
            continue
        name = s.split("**")[1].strip().lower()
        name = name.split("(")[0].strip()
        low = s.lower()
        if any(w in low for w in NEGATIVE):
            verdict = "negative"
        elif any(w in low for w in PARTIAL):
            verdict = "partial"
        elif any(w in low for w in POSITIVE_WORD):
            verdict = "positive"
        else:
            continue
        # первая строка побеждает: имя части встречается в таблице один раз
        out.setdefault(name, verdict)
    return out


def contradictions(readme: str, positive: str) -> list[str]:
    """Части, о которых две витрины говорят разное. Пустой список — согласны."""
    a, b = part_verdicts(readme), part_verdicts(positive)
    bad = []
    for part, va in a.items():
        vb = b.get(part)
        if vb is None:
            continue
        if {va, vb} == {"negative", "partial"} or {va, vb} == {"negative", "positive"}:
            bad.append(f"витрины противоречат друг другу: «{part}» — README={va}, POSITIVE={vb}")
    return bad


def main(argv: list[str]) -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    path = root / "README.md"
    if not path.exists():
        print(f"missing {path}")
        return 1
    text = path.read_text(encoding="utf-8")
    low = text.lower()
    bad = 0

    for symbol, what in FEATURES:
        if symbol.lower() in low:
            print(f"  ok    the README mentions {symbol} ({what})")
        else:
            print(f"  WRONG the README never mentions {symbol} ({what}) - it exists in the code")
            bad += 1

    print()
    for phrase in STALE:
        if phrase.lower() in low:
            print(f"  WRONG stale claim still in the README: {phrase!r}")
            bad += 1
        else:
            print(f"  ok    stale claim gone: {phrase!r}")

    print()
    pos = root / "POSITIVE.md"
    if pos.exists():
        for msg in contradictions(text, pos.read_text(encoding="utf-8")):
            print(f"  WRONG {msg}")
            bad += 1
        if not contradictions(text, pos.read_text(encoding="utf-8")):
            print("  ok    README и POSITIVE не противоречат друг другу по частям слона")

    print()
    if bad:
        print(f"РАСХОЖДЕНИЙ: {bad}")
        return 1
    print("README описывает ту модель, которая есть.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
