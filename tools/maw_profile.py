#!/usr/bin/env python3
"""tools/maw_profile.py — MAW-профиль последовательности (минимальные отсутствующие слова).

## Что это

Minimal Absent Word: слово, которого в последовательности НЕТ, но все его
подслова ЕСТЬ. Если `aWb` — MAW, то `aW` и `Wb` встречаются, а `aWb` нет.

Распределение MAW по длинам — информационная подпись текста: какие
последовательности «невозможны» при данной структуре повторов.
Не про гены и не про белки, а про организацию самого текста.

Метод: Innocenti, arXiv:2611.35294 (`mawmetal`, MIT). Их программа под
macOS/Metal считает геномы; здесь — референсная реализация на Python для
ЛЮБОЙ последовательности над любым алфавитом.

## Правило (важно, на нём я ошибался)

MAW длины L — слово ОТСУТСТВУЕТ, но ОБА его подслова длины L−1 ПРИСУТСТВУЮТ.
Для L=2 подслова — отдельные буквы, значит обе буквы должны быть в тексте.
Пример: в "AAAA" слово "AC" НЕ MAW, потому что подслово "C" отсутствует.

## Ограничение

`mawmetal` работает с геномами в Гбит. Эта реализация — для малых
последовательностей (до ~100 тысяч символов): O(n·k) на длину слова.
Для генома нужен `mawmetal` на их железе.

Геномных данных у нас сейчас нет. Инструмент готов к ним, но не выдумывает.

## Использование

    python3 tools/maw_profile.py --seq ACGTACGTACGT
    python3 tools/maw_profile.py --file genome.fa --k-min 1 --k-max 8
    python3 tools/maw_profile.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import sys


def all_words(seq: str, k: int) -> set[str]:
    """Все слова длины k в последовательности."""
    if k == 0:
        return {""}
    return {seq[i:i + k] for i in range(len(seq) - k + 1)}


def maw_profile(seq: str, k_min: int = 1, k_max: int = 6) -> dict[int, int]:
    """Число MAW по длинам.

    MAW длины L: слово отсутствует, но ОБА подслова длины L-1 присутствуют.
    Перебор по L: для каждого L берём (L-1)-слова, приставляем буквы алфавита,
    оставляем те, которых нет, но у которых и левое, и правое подслово есть.
    """
    seq = seq.upper()
    alphabet = sorted(set(seq))
    present: dict[int, set[str]] = {k: all_words(seq, k) for k in range(0, k_max + 1)}
    profile: dict[int, int] = {}
    for L in range(max(k_min, 1), k_max + 1):
        have = present[L]
        sub = present[L - 1]
        count = 0
        for a in alphabet:
            for w in sub:
                cand = a + w
                if cand in have:
                    continue
                # подслова: cand[:-1] и cand[1:]
                if cand[:-1] in sub and cand[1:] in sub:
                    count += 1
        profile[L] = count
    return profile


def read_fasta(path: str) -> str:
    """Первая последовательность из FASTA (или весь файл как одну строку)."""
    text = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    if text.lstrip().startswith(">"):
        lines = [l.strip() for l in text.splitlines() if l and not l.startswith(">")]
        return "".join(lines)
    return "".join(text.split())


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool, want: bool = True) -> None:
        nonlocal ok, bad
        if cond == want:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    # ACGTACGTACGT: все 4 буквы есть; присутствуют пары AC CG GT TA (4 из 16).
    # Отсутствующих 12, у всех обе буквы есть -> MAW длины 2 = 12.
    case("ACGT-повтор: MAW длины 2 = 12",
         maw_profile("ACGTACGTACGT", 2, 2)[2] == 12)

    # ACGT: все 4 буквы; пары AC CG GT (3 из 16) -> MAW длины 2 = 13.
    case("ACGT: MAW длины 2 = 13",
         maw_profile("ACGT", 2, 2)[2] == 13)

    # AAAA: только буква A. Любая отсутствующая пара с другой буквой имеет
    # отсутствующее подслово -> не MAW. AA присутствует -> MAW длины 2 = 0.
    case("AAAA: MAW длины 2 = 0",
         maw_profile("AAAA", 2, 2)[2] == 0)

    # A: слово AA отсутствует, оба подслова (A и A) есть -> ровно 1.
    case("A: MAW длины 2 = 1 (слово AA)",
         maw_profile("A", 2, 2)[2] == 1)

    # Согласованность: MAW длины 1 — отсутствующие буквы, у которых есть
    # пустое подслово (всегда). Для ACGT все 4 буквы есть -> 0.
    case("ACGT: MAW длины 1 = 0",
         maw_profile("ACGT", 1, 1)[1] == 0)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seq")
    ap.add_argument("--file")
    ap.add_argument("--k-min", type=int, default=1)
    ap.add_argument("--k-max", type=int, default=6)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if a.seq:
        seq = a.seq
    elif a.file:
        seq = read_fasta(a.file)
    else:
        ap.print_help()
        return 2

    if len(seq) > 2_000_000:
        print(f"  ОСТАНОВ: {len(seq)} символов — это для mawmetal, не для Python.")
        print("  Референсная реализация годится до ~100-200 тысяч символов.")
        return 2

    print("=== MAW-профиль ===")
    print(f"  длина: {len(seq)}, алфавит: {''.join(sorted(set(seq.upper())))}")
    prof = maw_profile(seq, a.k_min, a.k_max)
    print(f"  {'длина':>6} {'MAW':>8}")
    for L in sorted(prof):
        print(f"  {L:>6} {prof[L]:>8}")
    print(f"\n  всего MAW: {sum(prof.values())}")
    print("  Для генома в Гбит нужен mawmetal (macOS/Metal) — docs/MAW-AND-ARCHITECTURE.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
