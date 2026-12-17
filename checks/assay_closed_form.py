#!/usr/bin/env python3
"""checks/assay_closed_form.py — у испытания есть закрытая форма, и она обязана сходиться с замером.

Зачем отдельный прибор. `FINDING-2136` записал числа испытания (`13 → 16 → 16 → 16`, `19`) и `ḡ` рядом
с ними. Числа выглядели как «улучшение насыщается». `FINDING-2139` показал, что это **выведенная**
арифметика шага: износ в испытании детерминирован (`wear_shock = 0`), поэтому

    assay(g) = ⌈ 1 / (w_a − ρ·I_a·g) ⌉,       w_a − ρ·I_a·g > 0

и плато `16` — это `assay(0.2241)`, а не потолок механизма. Проверка держит обе половины утверждения:

  R1  константы режима берутся из кода `core/src/lineage.rs` (`assay_steps`), а не из головы: меняется
      `intake`/`wear`/`repair_rate` — прибор краснеет, и вывод обязан быть переписан, а не подогнан;
  R2  формула обязана воспроизвести КАЖДОЕ записанное наблюдение (`FINDING-2136`, пять пар `ḡ → assay`);
  R3  плато объясняется значением, а не отказом: `assay(0.2241) = 16` и `assay(0.2781) = 19` — то есть
      разница плеч `A` и `D` (3 поколения) тоже выводится, а не наблюдается.

Коды возврата: 0 зелено, 1 КРАСНО (поимённо), 2 СУДИТЬ НЕЛЬЗЯ (код мира не прочитан).

Usage:
    python3 checks/assay_closed_form.py
    python3 checks/assay_closed_form.py --selftest
"""
from __future__ import annotations

import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "core" / "src" / "lineage.rs"

#: наблюдения `FINDING-2136` §3: (плечо, поколение, ḡ, assay)
OBSERVED = [
    ("все плечи", 0, 0.1483, 13),
    ("A", 20, 0.2241, 16),
    ("A", 40, 0.2262, 16),
    ("A", 60, 0.2271, 16),
    ("D", 60, 0.2781, 19),
]

ENV_RE = re.compile(
    r"Env\s*\{\s*intake:\s*(?P<intake>[\d.]+)\s*,\s*wear:\s*(?P<wear>[\d.]+)\s*,"
    r"\s*maint:\s*(?P<maint>[\d.]+)\s*,\s*repair_rate:\s*(?P<repair>[\d.]+)\s*,"
    r"\s*wear_shock:\s*(?P<shock>[\d.]+)\s*\}"
)


def read_env() -> dict[str, float]:
    """Константы испытания из кода мира. Не найдены — «судить нельзя», а не «зелено»."""
    text = SRC.read_text(encoding="utf-8", errors="replace")
    m = ENV_RE.search(text)
    if not m:
        raise LookupError("в core/src/lineage.rs не найден литерал Env{...} внутри assay_steps")
    return {k: float(v) for k, v in m.groupdict().items()}


def assay_closed_form(g: float, env: dict[str, float]) -> int:
    """Время до `d ≥ 1` при детерминированном износе: ⌈1/(wear − repair·intake·g)⌉."""
    delta = env["wear"] - env["repair"] * env["intake"] * g
    if delta <= 0:
        return 10**9  # износ не растёт: смерть по целости недостижима
    return math.ceil(1.0 / delta)


def check(env: dict[str, float]) -> list[str]:
    bad: list[str] = []
    if env["shock"] != 0.0:
        bad.append(
            "в испытании wear_shock != 0: закрытая форма ⌈1/Δ⌉ выведена для детерминированного износа, "
            "при шуме нужен закон первого выхода — FINDING-2139 §6"
        )
    for arm, gen, g, assay in OBSERVED:
        got = assay_closed_form(g, env)
        mark = "ok " if got == assay else "FAIL"
        print(f"  {mark} {arm:>9} поколение {gen:>2}: g {g:.4f} → вывод {got}, замер {assay}")
        if got != assay:
            bad.append(f"{arm}/{gen}: вывод {got} против замера {assay} при g = {g}")
    return bad


def selftest() -> int:
    bad = 0
    env = read_env()
    ok = assay_closed_form(0.1483, env) == 13
    bad += 0 if ok else 1
    print("  " + ("OK  " if ok else "FAIL") + " формула воспроизводит старт (13)")
    # подложенный дефект: изменённая константа режима обязана ломать сверку
    broken = dict(env)
    broken["wear"] = env["wear"] + 0.02
    planted = assay_closed_form(0.1483, broken) != 13
    bad += 0 if planted else 1
    print("  " + ("OK  " if planted else "FAIL") + " подложенная правка износа краснеет")
    # подложенный дефект: шум в испытании обязан запрещать закрытую форму
    noisy = dict(env)
    noisy["shock"] = 0.01
    caught = any("wear_shock" in p for p in check(noisy))
    bad += 0 if caught else 1
    print("  " + ("OK  " if caught else "FAIL") + " шум в испытании назван, а не проглочен")
    print("selftest: " + ("OK" if bad == 0 else "FAIL"))
    return 1 if bad else 0


def main() -> int:
    try:
        env = read_env()
    except LookupError as e:
        print("СУДИТЬ НЕЛЬЗЯ: " + str(e))
        return 2
    print(
        "испытание: intake {intake}, wear {wear}, maint {maint}, repair_rate {repair}".format(**env)
    )
    bad = check(env)
    if bad:
        print("РАСХОЖДЕНИЙ: " + str(len(bad)))
        for b in bad:
            print("  WRONG " + b)
        return 1
    print("assay_closed_form: зелено — пять замеров выведены из констант режима")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    raise SystemExit(main())
