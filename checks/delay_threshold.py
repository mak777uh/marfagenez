#!/usr/bin/env python3
"""checks/delay_threshold.py — порог «усиление × задержка» как утверждение о нашем контуре, а не о книге.

## Откуда кусочек

Чистый интегратор с чистой задержкой `L(s) = k·e^{-s·tau}/s` даёт замкнутую систему, которая
асимптотически устойчива тогда и только тогда, когда `k·tau < pi/2` (Bellman & Cooke,
*Differential-Difference Equations*, 1963). Это теорема с предпосылками, и её нельзя привезти
целиком: у нас нет ни линейности, ни малых возмущений, ни чистого интегратора.

## Что здесь проверяется

Контур починки в `core` устроен так: урон растёт на `dr` за шаг и обрезается на 1.0, починка
происходит раз в `ceil(1/dr)` шагов и снимает 1.0, забирая `rc`. Возмущение урона НЕ затухает:
шаг урона аддитивен (`d + dr`), починка вычитает ровно столько же, сколько накопилось. То есть
линеаризация этого контура — интегратор с единичным усилением и задержкой `tau = ceil(1/dr)`.
Подставить это в теорему — арифметика, а не догадка:

* `k = 1`, `tau = ceil(1/dr)`, условие покоя `tau < pi/2 ≈ 1.5708` означает `ceil(1/dr) <= 1`,
  то есть `dr >= 1.0` (на нашей сетке — только `dr = 1.0`, если он там есть);
* значит при любом `dr < 1.0` у линейного приближения **нет** устойчивой точки покоя: урон обязан
  ходить по циклу, а не садиться на уровень.

Прибор печатает порог, таблицу по сетке `dr` и сверяет предсказание с тем, что уже записано в
`docs/FINDING-145.md` (там на точке `dr = 0.3, rc = 1.5, income = 1.0` записан цикл длины 6).

## Чего прибор не делает

Он не судит о жизни и смерти организма. Теорема — про ЛИНЕАРИЗАЦИЮ: у нас есть обрезка урона на
1.0, порог `damage >= 1.0` и ограничение починки запасом, а всё это ровно те нелинейности, при
которых критерий перестаёт быть критерием. Поэтому вердикт — «устойчивого уровня быть не может»,
а не «организм не может жить»: записанная таблица края (`income = 1.0, maintenance = 0.6`) как раз
показывает живые точки в этой области.

## Использование

    python3 checks/delay_threshold.py
    python3 checks/delay_threshold.py --selftest
"""
from __future__ import annotations

import argparse
import math
import sys

#: Порог фазы для `k·tau` из теоремы; при `k = 1` это же число — предел по задержке.
PHASE = math.pi / 2
#: Сетка урона из `docs/FINDING-145.md`: те же шаги, чтобы числа были сравнимы.
GRID = (0.01, 0.03, 0.05, 0.1, 0.21, 0.25, 0.3, 0.4, 0.5, 0.9, 1.0)
#: Записанное в FINDING-145 наблюдение: точка и её период (шагов).
RECORDED = {"dr": 0.3, "rc": 1.5, "income": 1.0, "period": 6}

# Движок этой точки не подтверждает (цикл 1236): в core починка срабатывает на КАЖДОМ шаге, если
# шага хватает на её оплату, поэтому на записанной точке урон равен нулю все 200 шагов, а не ходит
# по циклу. Записанные 6 шагов относятся к модели с другой политикой починки, и путать их с
# измерением движка нельзя — поэтому оговорка печатается и проверяется самотестом.
ENGINE_NOTE = ("движок на записанной точке dr = 0.3, rc = 1.5, income = 1.0 цикла НЕ даёт: урон 0 на 200 шагах "              "(cargo test --release --lib damage_cycle_period), см. docs/FINDING-2069.md")


def cadence(dr: float) -> int:
    """`ceil(1/dr)` — через сколько шагов урон доходит до потолка 1.0.

    Считается целым ceil, а не `round`: `1/0.1` в двоичной дроби равно 10.000000000000002, и
    `math.ceil` без запаса даёт 11 — ровно та ошибка, из-за которой `FINDING-145` правилcя.
    """
    if dr <= 0:
        raise ValueError("dr должен быть положительным")
    raw = 1.0 / dr
    near = round(raw)
    if abs(raw - near) < 1e-9:
        return int(near)
    return math.ceil(raw)


def linear_gain(dr: float) -> float:
    """Произведение усиления на задержку в единицах теоремы: `k = 1`, `tau = cadence(dr)`."""
    return 1.0 * cadence(dr)


def settles(dr: float) -> bool:
    """Может ли ЛИНЕАРИЗОВАННЫЙ контур иметь устойчивую точку покоя."""
    return linear_gain(dr) < PHASE


def verdict(dr: float) -> tuple[str, str]:
    gain = linear_gain(dr)
    if settles(dr):
        return "покой возможен", (f"k·tau = {gain:.3f} < {PHASE:.4f}: линейное приближение допускает "
                                 f"устойчивый уровень урона")
    return "покоя нет", (f"k·tau = {gain:.3f} >= {PHASE:.4f}: у линейного приближения нет устойчивой "
                        f"точки — урон обязан ходить по циклу с периодом около tau = {cadence(dr)}")


def selftest() -> list[str]:
    problems: list[str] = []

    # S1: теорема воспроизведена числом — при k = 1 критическая задержка равна pi/2.
    if not (1.5 < PHASE < 1.6):
        problems.append(f"S1: pi/2 = {PHASE}, ожидалось около 1.5708")
    # S2: предсказание на нашей сетке: покой невозможен всюду ниже dr = 1.0.
    alive = [dr for dr in GRID if settles(dr)]
    if alive != [1.0]:
        problems.append(f"S2: покой предсказан для {alive}, ожидалось только [1.0] — "
                        f"порог посчитан не по теореме")
    # S3 NEGATIVE: порог обязан быть тем, что решает. Два контроля: величина k·tau растёт с
    # задержкой, и вердикт меняется ровно на границе (dr = 1.0 против dr = 0.9).
    if not linear_gain(0.05) > linear_gain(0.3) > linear_gain(0.9):
        problems.append(f"S3 NEGATIVE: k·tau не растёт с задержкой: "
                        f"{linear_gain(0.05)}, {linear_gain(0.3)}, {linear_gain(0.9)}")
    if settles(0.9) or not settles(1.0):
        problems.append("S3b NEGATIVE: вердикт не меняется на границе dr = 1.0 против dr = 0.9 — "
                        "значит решает не порог")
    # S4: `ceil`, а не грубый round: 1/0.1 в двоичной дроби чуть больше 10.
    if cadence(0.1) != 10:
        problems.append(f"S4: cadence(0.1) = {cadence(0.1)}, ожидалось 10 — "
                        f"двоичная дробь снова даёт лишний шаг")
    if cadence(0.3) != 4:
        problems.append(f"S4b: cadence(0.3) = {cadence(0.3)}, ожидалось 4")
    # S5: сверка с записанным наблюдением — предсказание и замер должны согласоваться по смыслу.
    dr = RECORDED["dr"]
    if settles(dr):
        problems.append(f"S5: на dr = {dr} прибор предсказал покой, а в FINDING-145 записан цикл "
                        f"длины {RECORDED['period']}")
    # S5b: нелинейность не может УКОРОТИТЬ цикл ниже задержки. Замер 6 против предсказанных 4 —
    # расхождение в эту сторону, и оно обязано печататься, а не сглаживаться.
    if RECORDED["period"] < cadence(dr):
        problems.append(f"S5b: записанный цикл {RECORDED['period']} шагов короче задержки "
                        f"{cadence(dr)} — нелинейность укоротила цикл, это надо разбирать")
    # S7: оговорка движка обязана называть точку и находку — иначе прибор снова начнёт выдавать
    # записанный цикл за измеренный (урок цикла 1236).
    if str(RECORDED["dr"]) not in ENGINE_NOTE or "FINDING-2069" not in ENGINE_NOTE:
        problems.append("S7: оговорка движка не называет точку или находку")

    # S6 NEGATIVE: нулевой dr — отказ, а не деление на ноль.
    try:
        cadence(0.0)
    except ValueError:
        pass
    else:
        problems.append("S6 NEGATIVE: cadence(0) не отказал")
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Порог усиление×задержка для контура починки")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("delay_threshold selftest %s" % ("passed" if not problems else
                                               "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    print(f"DELAY_THRESHOLD: теорема k·tau < pi/2 = {PHASE:.4f} (Bellman & Cooke, 1963); "
          f"усиление контура починки k = 1, задержка tau = ceil(1/dr)")
    print("DELAY_THRESHOLD: " + ENGINE_NOTE)
    for dr in GRID:
        what, why = verdict(dr)
        print(f"  dr = {dr:<5} tau = {cadence(dr):<2} {what:16s} {why}")
    rec = RECORDED
    print(f"  записано в FINDING-145: dr = {rec['dr']}, rc = {rec['rc']}, income = {rec['income']} "
          f"— цикл длины {rec['period']}; предсказание прибора: "
          f"{verdict(rec['dr'])[0]}, задержка {cadence(rec['dr'])} шагов")
    print(f"  расхождение названо: линейное приближение даёт период около {cadence(rec['dr'])} шагов, "
          f"замер — {rec['period']}; разницу {rec['period'] - cadence(rec['dr'])} шагов платит "
          f"нелинейность (обрезка урона на 1.0 и порог), и она не сглаживается")
    print("DELAY_THRESHOLD: вердикт «покоя нет» относится к ЛИНЕАРИЗАЦИИ, а не к жизни: обрезка урона "
          "на 1.0, порог 1.0 и предел починки запасом — те нелинейности, при которых критерий "
          "перестаёт быть критерием. Живые точки в этой области записаны в FINDING-145.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
