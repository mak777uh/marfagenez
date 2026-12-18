"""Минимально детектируемый эффект (MDE): сколько плеч нужно, чтобы увидеть Δ.

## Зачем

`PROTOCOL-0` п. 3 требует рядом с `arithmetic` поле `mde`. Горизонт отвечает
на вопрос «успеет ли мир ответить»; `mde` — на другой: «увидим ли мы ответ,
если он есть». Прогон на 30 сидах при σ ≈ 0.2 различает только эффекты
≳ 10 %. Всё меньшее — `void`, а не `failed`: инструмент не увидел эффект,
мир не сказал «нет».

## Формула

    n = 2·(z_{α/2} + z_β)²·σ² / Δ²

σ — разброс изучаемой величины **между сидами** (не внутри прогона),
Δ — эффект в тех же единицах, α = 0.05 (двусторонний), мощность 0.8.

При σ = 0.2: 6280 плеч для 1 %, 252 для 5 %, 63 для 10 %.

## Парный дизайн — другой счёт, а не та же формула

Когда оба плеча идут на ОДНИХ И ТЕХ ЖЕ сидах, единица сравнения — разность
внутри пары `D_i = Y_{B,i} − Y_{A,i}`, и её разброс σ_D измеряется пилотом:

    n_pairs = (z_{α/2} + z_β)²·σ_D² / Δ²

Множителя 2 нет: пара уже есть сравнение. При независимых плечах σ_D² = 2σ²,
и формула сводится к прежней — поэтому `--paired` не заменяет, а дополняет:
путать счёт нельзя, и `--selftest` проверяет тождество числом.

Годится она только если парность настоящая: те же сиды и одинаковый порядок
расходования случайных потоков в обоих плечах. Если правка мира сдвигает
розыгрыши, разность внутри пары перестаёт быть разностью одного и того же
шума, и σ_D может превысить σ√2 — тогда парность стоит дороже, чем экономит.
Это свойство мира, которое измеряют, а не допущение формулы.

## Запуск

    python3 checks/mde.py             # таблица 3 σ × 3 Δ
    python3 checks/mde.py --selftest  # таблица сверяется с зашитыми числами
    python3 checks/mde.py --sigma 0.2 --effect 0.05

`--selftest` — гейт: числа 393/16/4, 6280/252/63, 39245/1570/393 зашиты в
этом файле и обязаны совпасть с тем, что считает `checks/result.py:set_mde`.
Зашитые числа взяты из внешнего разбора (`docs/REVIEW-emergence-notes.md`
§3.1), поэтому расхождение — это либо ошибка кода, либо ошибка разбора,
и молчать о нём нельзя.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from result import arms_needed, arms_needed_paired, set_mde, set_mde_paired  # noqa: E402

SIGMAS = (0.05, 0.20, 0.50)
EFFECTS = (0.01, 0.05, 0.10)

#: Rows are σ between seeds, columns are Δ (1 %, 5 %, 10 %).
EXPECTED = {
    (0.05, 0.01): 393,
    (0.05, 0.05): 16,
    (0.05, 0.10): 4,
    (0.20, 0.01): 6280,
    (0.20, 0.05): 252,
    (0.20, 0.10): 63,
    (0.50, 0.01): 39245,
    (0.50, 0.05): 1570,
    (0.50, 0.10): 393,
}


def table() -> None:
    print("σ между сидами | Δ = 1 % | Δ = 5 % | Δ = 10 %")
    print("---|---|---|---")
    for sigma in SIGMAS:
        cells = " | ".join(str(arms_needed(sigma, effect)) for effect in EFFECTS)
        print(f"{sigma:.2f} | {cells}")


def selftest() -> int:
    bad = 0
    print("таблица (σ × Δ):")
    for sigma in SIGMAS:
        for effect in EFFECTS:
            got = arms_needed(sigma, effect)
            want = EXPECTED[(sigma, effect)]
            ok = got == want
            bad += not ok
            print(
                f"  {'OK  ' if ok else 'FAIL'} σ={sigma:.2f} Δ={effect:.2f} "
                f"-> {got} (ожидалось {want})"
            )

    # `set_mde` must write the same number it computes, and the field must be
    # the part of the measurement that appears only when it is asked for.
    result: dict = {}
    set_mde(result, 0.20, 0.05)
    got = (result.get("mde") or {}).get("arms_needed")
    ok = got == 252
    bad += not ok
    print(f"  {'OK  ' if ok else 'FAIL'} set_mde(σ=0.20, Δ=0.05) -> {got} (ожидалось 252)")

    # Scaling: four times the seed spread needs four times the arms.
    ok = arms_needed(0.40, 0.10) == 4 * arms_needed(0.20, 0.10)
    bad += not ok
    print(f"  {'OK  ' if ok else 'FAIL'} 4·σ ⇒ 4·n (Δ = 10 %)")

    # A negative or zero effect is not a question; it must raise, not divide.
    try:
        arms_needed(0.2, 0.0)
        ok = False
    except ValueError:
        ok = True
    bad += not ok
    print(f"  {'OK  ' if ok else 'FAIL'} Δ = 0 отвергается, а не делится на ноль")

    # Парный дизайн: при независимых плечах σ_D² = 2σ², и счёт совпадает
    # с прежним — тождество, а не совпадение.
    pair_cases = 0
    for sigma in SIGMAS:
        for effect in EFFECTS:
            got = arms_needed_paired(sigma * 2.0 ** 0.5, effect)
            want = arms_needed(sigma, effect)
            ok = got == want
            bad += not ok
            pair_cases += 1
            print(
                f"  {'OK  ' if ok else 'FAIL'} парный σ_D=σ√2={sigma * 2.0 ** 0.5:.4f} "
                f"Δ={effect:.2f} -> {got} (независимый {want})"
            )

    # При идеальной парности (σ_D = σ) нужно вдвое меньше пар: множителя 2 нет.
    ok = arms_needed_paired(0.20, 0.05) * 2 == arms_needed(0.20, 0.05)
    bad += not ok
    pair_cases += 1
    print(f"  {'OK  ' if ok else 'FAIL'} σ_D=σ ⇒ ровно вдвое меньше (126 против 252)")

    # Поле отчёта называет дизайн: парный счёт нельзя принять за независимый.
    paired_result: dict = {}
    set_mde_paired(paired_result, 0.20, 0.05)
    mde = paired_result.get("mde") or {}
    ok = mde.get("design") == "paired" and mde.get("arms_needed") == 126
    bad += not ok
    pair_cases += 1
    print(f"  {'OK  ' if ok else 'FAIL'} set_mde_paired(σ_D=0.20, Δ=0.05) -> "
          f"{mde.get('design')}/{mde.get('arms_needed')} (ожидалось paired/126)")

    # Нулевой разброс разностей — не вопрос: отказ, а не деление на ноль.
    try:
        arms_needed_paired(0.0, 0.05)
        ok = False
    except ValueError:
        ok = True
    bad += not ok
    pair_cases += 1
    print(f"  {'OK  ' if ok else 'FAIL'} σ_D = 0 отвергается, а не даёт ноль плеч")

    total = len(SIGMAS) * len(EFFECTS) + 3 + pair_cases
    print()
    print(f"selftest: {total - bad}/{total}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MDE: arms needed to detect an effect")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--sigma", type=float)
    parser.add_argument("--effect", type=float)
    parser.add_argument(
        "--paired",
        action="store_true",
        help="σ — это σ_D, разброс ПАРНЫХ разностей (те же сиды в обоих плечах)",
    )
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    if args.sigma is not None and args.effect is not None:
        if args.paired:
            print(arms_needed_paired(args.sigma, args.effect))
        else:
            print(arms_needed(args.sigma, args.effect))
        return 0
    table()
    return 0


if __name__ == "__main__":
    sys.exit(main())
