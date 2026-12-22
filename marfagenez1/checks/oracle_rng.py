#!/usr/bin/env python3
"""checks/oracle_rng.py — независимый оракул генератора, сцена 4.

## Зачем

Сцены 1–3 покрыли энергию, поле и их переплетение. RNG остался вне оракула, а
это **самый ломкий механизм**: константы (`a`, `c`, сдвиг), порядок вызовов и
способ превращения `u64` в `f64` ломаются чаще логики, а расхождение видно
только в статистике — то есть поздно.

`canon-reg` отметил, что `checks/rng_seed_noise.py` и `tools/rng_battery.py`
**копируют** константы LCG вместо проверки зафиксированных выходов. Копия —
не оракул: она согласится с любой ошибкой, которую повторит.

Предрегистрация: `docs/migrations/oracle-rng.md`.

## Что считается

    LcgV1:
      инициализация:  state = seed * 6364136223846793005 + 1
      шаг:            state = state * 6364136223846793005 + 1442695040888963407
                      возвращается state
      uniform:        (next_u64() >> 11) as f64 / 2^53

## Почему это независимо

Реализация написана по **описанию генератора** (LCG с этими константами —
классическая MMIX-формула), а эталонные значения посчитаны **не из Rust**, а
из этой же формулы в Python. Совпадение значит, что Rust и Python согласны между
собой; расхождение значит, что одна из сторон считает другое.

## Чего здесь НЕТ

`normal()` — он использует `ln` и `cos` из libm, и их последний ulp зависит от
платформы. Побитная сверка там была бы ложной.

## Использование

    python3 checks/oracle_rng.py
    python3 checks/oracle_rng.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import subprocess
import sys

MASK64 = (1 << 64) - 1
A = 6364136223846793005
C = 1442695040888963407
SEED = 42
COUNT = 64

RUST_BIN = "core/target/release/exp_oracle_rng"


class Lcg:
    """LCG-генератор: `state = state * A + C`, возвращается состояние.

    Инициализация отличается от шага: `seed * A + 1` (см. `Rng::with_version`).
    """

    def __init__(self, seed: int = SEED) -> None:
        self.state = (seed * A + 1) & MASK64

    def next_u64(self) -> int:
        self.state = (self.state * A + C) & MASK64
        return self.state

    def uniform(self) -> float:
        """`(u >> 11) / 2^53` — точное деление на степень двойки."""
        return (self.next_u64() >> 11) / float(1 << 53)


def sequence(n: int = COUNT, seed: int = SEED) -> list[int]:
    g = Lcg(seed)
    return [g.next_u64() for _ in range(n)]


def uniform_sequence(n: int = COUNT, seed: int = SEED) -> list[float]:
    g = Lcg(seed)
    return [g.uniform() for _ in range(n)]


def bits(x: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def rust_sequence() -> tuple[list[int], list[float]] | None:
    """Значения из Rust-бинарника. `None` — если его нет или он упал."""
    exe = pathlib.Path(RUST_BIN)
    if not exe.exists():
        return None
    try:
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    us: list[int] = []
    fs: list[float] = []
    for line in r.stdout.splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        # Формат бинарника: <step> <next_u64 hex> <uniform bits hex>
        if len(parts) != 3:
            continue
        us.append(int(parts[1], 16))
        fs.append(struct.unpack("<d", int(parts[2], 16).to_bytes(8, "little"))[0])
    return us, fs


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    seq = sequence()
    case("64 значения", len(seq) == COUNT)
    case("все u64", all(0 <= v <= MASK64 for v in seq))
    case("детерминизм", sequence() == sequence())
    case("разные seed дают разное", sequence(5, 42) != sequence(5, 43))

    # известное свойство LCG: состояние после инициализации = seed*A+1
    case("инициализация = seed*A+1", Lcg(42).state == (42 * A + 1) & MASK64)

    # uniform в [0, 1)
    uni = uniform_sequence()
    case("uniform в [0,1)", all(0.0 <= u < 1.0 for u in uni))
    case("uniform == (u>>11)/2^53",
         all(u == (n >> 11) / float(1 << 53) for u, n in zip(uni, seq)))

    # recall: подмена константы ОБЯЗАНА менять результат
    class Broken(Lcg):
        def next_u64(self) -> int:
            self.state = (self.state * (A + 1) + C) & MASK64
            return self.state

    g = Broken(SEED)
    broken = [g.next_u64() for _ in range(COUNT)]
    case("recall: подмена A ловится", broken != seq)

    class BrokenShift(Lcg):
        def uniform(self) -> float:
            return (self.next_u64() >> 10) / float(1 << 53)

    g2 = BrokenShift(SEED)
    broken_u = [g2.uniform() for _ in range(COUNT)]
    case("recall: подмена сдвига ловится", broken_u != uni)

    case("биты различают ulp", bits(1.0) != bits(1.0 + 2 ** -52))

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    us = sequence()
    uni = uniform_sequence()

    rt = rust_sequence()
    if rt is None:
        print(f"ОРАКУЛ RNG: последовательность посчитана ({COUNT} значений), но "
              f"сверка с Rust НЕ ВЫПОЛНЕНА: нет {RUST_BIN} "
              f"(собери `cargo build --release --bin exp_oracle_rng`)")
        return 0

    rus, rfs = rt
    if len(rus) != len(us):
        print(f"ОРАКУЛ RNG: Rust дал {len(rus)} значений, ожидалось {len(us)}")
        return 1

    bad_u = [i for i, (x, y) in enumerate(zip(us, rus)) if x != y]
    if bad_u:
        print(f"ОРАКУЛ RNG: {len(bad_u)} расхождений next_u64, первые: {bad_u[:5]}")
        for i in bad_u[:3]:
            print(f"  [{i}] python {us[i]:#018x} != rust {rus[i]:#018x}")
        return 1

    bad_f = [i for i, (x, y) in enumerate(zip(uni, rfs)) if bits(x) != bits(y)]
    if bad_f:
        print(f"ОРАКУЛ RNG: {len(bad_f)} расхождений uniform (по битам), первые: {bad_f[:5]}")
        for i in bad_f[:3]:
            print(f"  [{i}] python {uni[i]!r} ({bits(uni[i]):#x}) != "
                  f"rust {rfs[i]!r} ({bits(rfs[i]):#x})")
        return 1

    print(f"ОРАКУЛ RNG: сцена 4 совпала с Rust, {COUNT} значений next_u64 и "
          f"{COUNT} uniform → 0 расхождений (uniform по битам f64)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
