#!/usr/bin/env python3
"""M-118d — постоянный приток и абляция пространственной базовой линии.

ЗАЧЕМ. `probes/M118-kld/STATIONARY.md` показал: механизм диссипации работает
(`E* = m(1-λ)/λ` воспроизводится точно), но мера драйва KL(вперёд‖назад) на полном
состоянии вклада стока не видит — базовая линия ≈ 0.07 бит/шаг задана пространственной
политикой и памятью, а KL(0.05) = 0.0713 против KL(0.02) = 0.0723.

Следующий шаг был назван так: мерить в мире с ПОСТОЯННЫМ притоком и вычесть
пространственную базовую линию абляцией состояния до `(E, damage)` на том же seed.
Этот пробник делает ровно это и проверяет саму гипотезу, что после этого сток станет виден.

ПРЕДСКАЗАНИЕ, ЗАПИСАНО ДО ПРОГОНА. Числа выведены из порядка операций шага
(`Organism::step_with`) и из `Field::take = min(level, income)`, а не из наблюдённых значений:

    шаг: доход → maintenance → сток → урон → починка → потолок → смерть,
    т.е. E' = (E + income − maintenance)(1 − λ) − repair_cost·damage_rate,
    пока починка по карману (`price < E`).

  Миры (все: `--policy remember --n 1 --cells 8 --income 0.8 --maintenance 0.6
  --damage-rate 0.02 --repair-cost 1.5 --capacity 40 --energy 5`, 2000 шагов, сиды 1,2,3):
    A_field118  = поле из M-118c: alternating rich 2.4 / poor 1.6, regrow 0.8, move 0.1
    B_well      = скважина: uniform 2.0, regrow 1.0, move 0.1
    C_well_calm = скважина без цены шага: uniform 2.0, regrow 1.0, move 0.0

  P1 (постоянный приток). Доход = `min(level, 0.8)`, а уровень к моменту еды не ниже
     ceil − 0.8(1−r)/r: 1.44 в A и 2.00 в B/C. Значит `taken` = 0.800000 на КАЖДОМ живом
     кадре всех трёх миров (отклонение 0, а не «мало»). Отсюда же: названная в
     STATIONARY.md причина дрейфа («в этом мире доход НЕ постоянен») неверна — она
     проверяется этим счётом. Красная сторона проверки: подложенный «сухой колодец»
     (uniform 0.4, regrow 0.0) обязан дать taken → 0, и та же проверка обязана упасть.
  P2 (неподвижная точка). В C цена шага нулевая, поэтому E* = ((1−λ)·0.2 − 0.03)/λ:
     λ=0.02 → 8.30, 0.05 → 3.20, 0.1 → 1.50; среднее за последние 200 шагов совпадает с
     точностью 0.1 %, дрейф < 1 % (сжатие (1−λ)^1800 ≈ 1e−36). Красная сторона: в B та же
     формула обязана промахнуться больше чем на 10 % — там каждое движение стоит 0.1,
     значит E* лежит в другом месте. Если промаха нет, проверка тавтологична.
  P3 (без стока — потолок). В C при λ=0 шаг = 0.2 − 0.03 = 0.17, потолок 40 достигается
     на шаге ceil((40−5)/0.17) = 206, значит доля кадров в потолке = (2000−206)/2000 =
     0.897 ± 0.005. При λ > 0 — 0 %.
  P4 (прибор обязан видеть вмешательство, класс P-137). Все решения о движении не читают
     энергию (`read_budget = 0` ⇒ `here = 0` ⇒ память пуста ⇒ блуждание по rng; в C ещё и
     цена шага 0), поэтому при одном seed путь по клеткам одинаков во всех режимах, и
     единственная разница — бакет энергии. При логарифмической шкале последовательности
     состояний при λ=0.02 и 0.05 различаются. При старой линейной шкале M-118c
     (`int(E/0.05)`, потолок 12) — совпадают побитово, потому что 3.20 и 1.50 оба выше
     0.65 и обе загоняются в бакет 12. Второе — подложенный дефект: он обязан покраснеть.
  P5 (абляция). KL(абл.) = KL((E, damage)) ≤ 0.02 бит/шаг во всех мирах и при всех λ,
     а KL(пространств.) = KL((cell, direction, memory)) совпадает с KL(полное) в пределах
     20 %. В C KL(абл.) ровно 0: энергия детерминирована, все кадры в одном бакете.
  P6 (сама гипотеза шага). После абляции вклад стока всё равно не виден: KL(абл., 0.05) и
     KL(абл., 0.02) отличаются меньше чем на 20 %. Причина названа заранее: мера есть
     KL(вперёд‖назад) на стационарном ряду, то есть производство энтропии; при постоянном
     притоке энергия — это сжатие плюс шум шага, не зависящий от запаса, а такая цепь
     обратима. λ меняет УРОВЕНЬ E* (величину диссипации), а не временную асимметрию
     траектории, поэтому вперёд и назад выглядят одинаково при любом λ.
  P7 (буквальная форма из постановки шага: «разность = 0 при λ=0 и > 0 при λ>0»).
     Предсказано НЕТ. При λ=0 энергия насыщается в одном бакете, KL(абл.) = 0, а
     пространственная базовая линия максимальна, поэтому разность при λ=0 равна полному
     KL, а не нулю; при λ>0, наоборот, KL(абл.) — единственное, что есть, и разность
     ПАДАЕТ. То есть знак утверждения из постановки обратный.

ПОСЛЕ ПЕРВОГО ПРОГОНА две ПРОВЕРКИ оказались сформулированы неверно (не полосы — логика):

  1. Положительный контроль прибора («циклическая цепь» 0→1→2→0) дал 0.0000, и это не
     слепота `kl`, а моя ошибка: детерминированный цикл ОБРАТИМ, обратный ход — такой же
     цикл, поэтому нуль здесь верен. Настоящий контроль — цепь с циклом и полной опорой
     (все девять переходов возможны); тогда обратные рёбра имеют ненулевую вероятность и
     KL > 0. Заменено на матрицу [[0.2,0.7,0.1],[0.1,0.2,0.7],[0.7,0.1,0.2]].
  2. P6 сравнивал KL(абл., 0.02) и KL(абл., 0.05) относительной полосой 20 % — на двух
     числах 0.0001 и 0.0000 это даёт «провал» при стопроцентном совпадении смысла. Мерило
     должно быть АБСОЛЮТНЫМ: сток не виден, если KL(абл.) < 0.01 при всех λ. Полоса
     заменена не на более широкую, а на более строгую (0.0001 против 0.01 — запас 100×),
     и рядом печатается, сколько дала бы реально необратимая цепь той же длины.

ЗАПУСК (в дерево ничего не пишет, только /tmp и stdout):
    cd core && cargo build --release --bins
    python3 probes/M118d-baseline/baseline.py
"""
from __future__ import annotations

import json
import math
import os
import random
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, "core", "target", "release", "trace")
TMP = "/tmp/m118d"

INCOME = 0.8
MAINT = 0.6
DMG = 0.02
REPAIR = 1.5
MOVE = 0.1
E0 = 5.0
CAP = 40.0
STEPS = 2000
WINDOW = 200
SEEDS = (1, 2, 3)
LEAKS = (0.0, 0.02, 0.05, 0.1)

# Порог «сток не виден» абсолютный: на такой длине реально необратимая цепь даёт на два
# порядка больше (см. instrument_self_test), поэтому 0.01 не подобран под наблюдённое.
FLOOR = 0.01

# Опубликованные числа M-118c (capacity 200, те же поле/политика/сиды). Совпасть они
# обязаны только при λ > 0: при λ = 0 всё решает потолок, а он здесь 40, а не 200.
M118C = {(0.02, 2000): (0.0723, +0.12615), (0.05, 2000): (0.0713, +0.16400)}

WORLDS = {
    "A_field118": ["--field", "alternating", "--rich", "2.4", "--poor", "1.6",
                   "--regrow", "0.8", "--move-cost", str(MOVE)],
    "B_well": ["--field", "uniform", "--rich", "2.0", "--poor", "2.0",
               "--regrow", "1.0", "--move-cost", str(MOVE)],
    "C_well_calm": ["--field", "uniform", "--rich", "2.0", "--poor", "2.0",
                    "--regrow", "1.0", "--move-cost", "0.0"],
}


def bucket(value: float, step: float, cap: int = 12) -> int:
    return max(0, min(cap, int(value / step)))


def log_bucket(value: float, cap: int = 28) -> int:
    """Логарифмическая шкала энергии — та, что починила слепоту M-118c.

    `int(4·log2(1+E))` вместо `int(E/0.05)`: старая линейная шкала схлопывала всё выше
    0.65 в один бакет, и три режима стока давали побитово одинаковый KL.
    """
    return max(0, min(cap, int(4.0 * math.log2(1.0 + max(0.0, value)))))


def mem_bucket(level: float) -> int:
    # Уровень памяти — это уровень поля (1.6 / 2.0 / 2.4); округление до 1e-3 нужно,
    # чтобы шум ulp не плодил лишние состояния.
    return int(round(level * 1000.0))


def st_full(s: dict) -> tuple:
    return (s["cell"], s["direction"], mem_bucket(float(s["memory_level"])),
            log_bucket(float(s["energy"])), bucket(float(s["damage"]), 0.01),
            bucket(float(s["taken"]), 0.1))


def st_ablated(s: dict) -> tuple:
    """Абляция до (E, damage): вычитается всё пространственное и памятное."""
    return (log_bucket(float(s["energy"])), bucket(float(s["damage"]), 0.01))


def st_spatial(s: dict) -> tuple:
    """Обратная абляция: остаётся только пространство. Контроль на то, что разность
    KL(полное) − KL(абл.) действительно пространственная, а не ноль всегда."""
    return (s["cell"], s["direction"], mem_bucket(float(s["memory_level"])))


def st_blind(s: dict) -> tuple:
    """Подложенный дефект: полное состояние на СТАРОЙ линейной шкале M-118c."""
    return (s["cell"], s["direction"], mem_bucket(float(s["memory_level"])),
            bucket(float(s["energy"]), 0.05, 12), bucket(float(s["damage"]), 0.01),
            bucket(float(s["taken"]), 0.1))


def kl(seq: list[tuple]) -> float:
    """KL(вперёд‖назад) по гистограмме переходов — тот же прибор, что в M-118c.

    Считаются только пары, встречающиеся в обе стороны (`p > 0 and q > 0`). Это
    осознанное ограничение, и оно проверяется ниже: на строго монотонном ряду все пары
    однонаправленные, пересечения нет, и прибор возвращает 0 там, где истинное KL = ∞.
    """
    def counts(s):
        c = {}
        for a, b in zip(s, s[1:]):
            c[(a, b)] = c.get((a, b), 0) + 1
        return c
    fwd, rev = counts(seq), counts(list(reversed(seq)))
    tf, tr = sum(fwd.values()), sum(rev.values())
    if not tf or not tr:
        return float("nan")
    total = 0.0
    for (a, b), c in fwd.items():
        p = c / tf
        q = rev.get((a, b), 0) / tr
        if p > 0 and q > 0:
            total += p * math.log2(p / q)
    return total


def diagnose(seq: list[tuple]) -> tuple[int, int, int]:
    """Сколько состояний, сколько переходов и сколько из них встречаются в обе стороны.

    Нужен, чтобы отличать «KL = 0, потому что ряд обратим» от «KL = 0, потому что ряд
    стоит в одном бакете»: во втором случае состояние одно, и мерить нечего.
    """
    fwd = {(a, b) for a, b in zip(seq, seq[1:])}
    rev = {(b, a) for a, b in zip(seq, seq[1:])}
    return len(set(seq)), len(fwd), len(fwd & rev)


def run(world: str, leak: float, seed: int, steps: int = STEPS,
        extra: list[str] | None = None) -> dict:
    os.makedirs(TMP, exist_ok=True)
    path = os.path.join(TMP, f"{world}-l{leak}-s{seed}-{steps}.json")
    cmd = [BIN, "--policy", "remember", "--n", "1", "--cells", "8",
           "--steps", str(steps), "--every", "1", "--seed", str(seed),
           "--income", str(INCOME), "--maintenance", str(MAINT),
           "--damage-rate", str(DMG), "--repair-cost", str(REPAIR),
           "--capacity", str(CAP), "--energy", str(E0),
           "--energy-leak", str(leak), "--out", path]
    cmd += WORLDS[world] if extra is None else extra
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def samples(trace: dict) -> list[dict]:
    out = []
    for frame in trace.get("frames", []):
        row = [s for s in frame.get("samples", []) if s.get("slot") == 0]
        out.append(row[0] if row else None)
    return out


def states(trace: dict, shaper) -> list[tuple]:
    return [shaper(s) if s and s.get("alive") else ("dead",) for s in samples(trace)]


def tail_mean(values: list[float], window: int = WINDOW) -> float:
    tail = values[-window:]
    return sum(tail) / len(tail) if tail else float("nan")


def drift(values: list[float], window: int = WINDOW) -> float:
    tail = values[-window:]
    if len(tail) < 10:
        return float("nan")
    return (tail[-1] - tail[0]) / max(1e-12, tail_mean(values, window))


def mean(xs):
    return sum(xs) / len(xs)


def row_for(world: str, leak: float) -> dict:
    full, abl, spa, blind = [], [], [], []
    energies, drifts, taken_dev, caps, deaths = [], [], [], [], []
    blind_seqs, abl_seqs, paths = {}, {}, {}
    for seed in SEEDS:
        trace = run(world, leak, seed)
        seq_blind = states(trace, st_blind)
        seq_abl = states(trace, st_ablated)
        blind_seqs[seed], abl_seqs[seed] = seq_blind, seq_abl
        paths[seed] = [(s["cell"], s["direction"]) for s in samples(trace) if s]
        full.append(kl(states(trace, st_full)))
        abl.append(kl(seq_abl))
        spa.append(kl(states(trace, st_spatial)))
        blind.append(kl(seq_blind))
        alive = [s for s in samples(trace) if s and s.get("alive")]
        energies.append(tail_mean([float(s["energy"]) for s in alive]))
        drifts.append(drift([float(s["energy"]) for s in alive]))
        taken_dev.append(max((abs(float(s["taken"]) - INCOME) for s in alive), default=float("nan")))
        caps.append(sum(1 for s in alive if float(s["energy"]) >= 0.999 * CAP) / max(1, len(samples(trace))))
        deaths.append(sum(1 for s in samples(trace) if not (s and s.get("alive"))))
    return {
        "world": world, "leak": leak,
        "E": mean(energies), "drift": mean(drifts), "taken_dev": max(taken_dev),
        "cap": mean(caps), "deaths": max(deaths),
        "full": mean(full), "abl": mean(abl), "spa": mean(spa), "blind": mean(blind),
        "diff": mean(full) - mean(abl),
        "full_spread": max(full) - min(full), "abl_spread": max(abl) - min(abl),
        "abl_diag": diagnose(abl_seqs[SEEDS[0]]),
        "blind_seqs": blind_seqs, "paths": paths, "full_seeds": full,
    }


def predicted_star(leak: float, move: float) -> float:
    """E* из арифметики шага: E' = (E + income − maint − move)(1−λ) − repair·damage."""
    m = INCOME - MAINT - move
    return ((1.0 - leak) * m - REPAIR * DMG) / leak


def instrument_self_test() -> tuple[bool, float]:
    """Двусторонняя проверка самого `kl`: он обязан РАЗЛИЧАТЬ обратимую и необратимую цепь.

    Обратимая (симметричная матрица переходов) → ≈ 0 бит/шаг. Необратимая — с циклом
    0→1→2→0, но с ПОЛНОЙ опорой (все девять переходов возможны, 0.7 вперёд и 0.1 назад) →
    строго > 0. Без полной опоры контроль бесполезен: детерминированный цикл обратим, и
    первый прогон этого пробника вернул на нём 0.0000 — верно, но проверять нечего.
    """
    rng = random.Random(7)
    sym = [[0.5, 0.5, 0.0], [0.5, 0.0, 0.5], [0.0, 0.5, 0.5]]
    irrev = [[0.2, 0.7, 0.1], [0.1, 0.2, 0.7], [0.7, 0.1, 0.2]]

    def walk(mat: list[list[float]], n: int = 20000) -> list[int]:
        cur, out = 0, []
        for _ in range(n):
            out.append(cur)
            r, acc = rng.random(), 0.0
            for nxt, p in enumerate(mat[cur]):
                acc += p
                if r <= acc:
                    cur = nxt
                    break
        return out

    reversible, driven = kl(walk(sym)), kl(walk(irrev))
    print(f"  самопроверка kl(): обратимая цепь = {reversible:.4f} (ждём < 0.02), "
          f"циклическая с полной опорой = {driven:.4f} (ждём > 0.1)")
    # Документированная слепота: монотонный ряд не имеет пересечения опор, и прибор
    # обязан вернуть 0 там, где истинное KL бесконечно.
    monotone = kl(list(range(20)))
    print(f"  слепота прибора (документирована): KL(строго монотонный ряд) = {monotone:.4f}, "
          f"истинное значение = ∞")
    return (reversible < 0.02 and driven > 0.1 and monotone == 0.0), driven


def dry_well_defect() -> bool:
    """Красная сторона проверки P1: колодец, который иссякает, обязан показать taken < 0.8.

    uniform 0.4 при income 0.8 и regrow 0: первый шаг даёт 0.4, дальше клетка пуста.
    Если и здесь `taken = 0.8`, значит проверка P1 ничего не проверяет.
    """
    trace = run("B_well", 0.02, 1, steps=50,
                extra=["--field", "uniform", "--rich", "0.4", "--poor", "0.4",
                       "--regrow", "0.0", "--move-cost", str(MOVE)])
    alive = [s for s in samples(trace) if s and s.get("alive")]
    dev = max((abs(float(s["taken"]) - INCOME) for s in alive), default=float("nan"))
    print(f"  подложенный дефект (иссякающий колодец): max|taken − 0.8| = {dev:.4f} "
          f"(обязан быть > 0.4)")
    return dev > 0.4


def verdict(rows: dict, instrument_ok: bool, driven: float, dry_ok: bool) -> int:
    checks = []

    # --- P1: доход постоянен во всех трёх мирах ---
    devs = {w: max(rows[(w, l)]["taken_dev"] for l in LEAKS) for w in WORLDS}
    p1 = all(d == 0.0 for d in devs.values()) and dry_ok
    checks.append(("P1", p1, "max|taken−0.8| = " + ", ".join(f"{w} {d:.1e}" for w, d in devs.items())))

    # --- P2: E* в спокойном колодце, и промах той же формулы в B ---
    p2_calm, p2_rows = True, []
    for leak in (0.02, 0.05, 0.1):
        star = predicted_star(leak, 0.0)
        got = rows[("C_well_calm", leak)]["E"]
        p2_calm &= abs(got - star) / star < 1e-3
        p2_rows.append(f"λ={leak}: {got:.4f}/{star:.4f}")
    miss_b = [abs(rows[("B_well", leak)]["E"] - predicted_star(leak, 0.0)) / predicted_star(leak, 0.0)
              for leak in (0.02, 0.05, 0.1)]
    checks.append(("P2", p2_calm and max(miss_b) > 0.10,
                   "C " + ", ".join(p2_rows) + f"; та же формула в B промахивается на {max(miss_b):.0%}"))

    # --- P3: доля кадров в потолке при λ=0, выведенная из шага ---
    step_no_leak = INCOME - MAINT - REPAIR * DMG
    reach = math.ceil((CAP - E0) / step_no_leak)
    pred_share = (STEPS - reach) / STEPS
    got_share = rows[("C_well_calm", 0.0)]["cap"]
    p3b = all(rows[("C_well_calm", l)]["cap"] == 0.0 for l in (0.02, 0.05, 0.1))
    checks.append(("P3", abs(got_share - pred_share) < 0.005 and p3b,
                   f"λ=0: {got_share:.3f} против выведенных {pred_share:.3f} "
                   f"(потолок на шаге {reach}); при λ>0 в потолке 0 %"))

    # --- P4: прибор обязан видеть смену λ; со старой шкалой — обязан ослепнуть ---
    same_blind = all(rows[("C_well_calm", l)]["blind_seqs"][s]
                     == rows[("C_well_calm", 0.02)]["blind_seqs"][s]
                     for l in (0.05, 0.1) for s in SEEDS)
    differ_log = all(rows[("C_well_calm", l)]["full"] != rows[("C_well_calm", 0.02)]["full"]
                     for l in (0.05, 0.1))
    checks.append(("P4", instrument_ok and same_blind and differ_log,
                   f"лог-шкала различает λ ({differ_log}), линейная шкала M-118c даёт "
                   f"побитово одинаковую последовательность ({same_blind}), "
                   f"контроль прибора {'исправен' if instrument_ok else 'сломан'}"))

    # --- P5: абляция снимает почти весь KL, пространство воспроизводит полное ---
    p5a = all(rows[(w, l)]["abl"] <= 0.02 for w in WORLDS for l in LEAKS)
    p5b = all(abs(rows[(w, l)]["spa"] - rows[(w, l)]["full"]) <= 0.2 * max(rows[(w, l)]["full"], 1e-12)
              for w in WORLDS for l in LEAKS)
    checks.append(("P5", p5a and p5b,
                   f"max KL абл. = {max(rows[(w, l)]['abl'] for w in WORLDS for l in LEAKS):.4f}; "
                   f"KL простр. ≈ KL полное: {p5b}"))

    # --- P6: после абляции сток всё равно не виден (абсолютный порог FLOOR) ---
    abl = {l: rows[("B_well", l)]["abl"] for l in LEAKS}
    worst = max(abl.values())
    checks.append(("P6", worst < FLOOR,
                   f"мире B: KL абл. " + ", ".join(f"{l}→{v:.4f}" for l, v in abl.items())
                   + f"; порог {FLOOR}, запас {FLOOR / max(worst, 1e-9):.0f}×; "
                     f"необратимая цепь той же длины дала бы {driven:.2f}"))

    # --- P7: буквальная форма из постановки («0 при λ=0, > 0 при λ>0») ---
    d0 = rows[("C_well_calm", 0.0)]["diff"]
    d_pos = rows[("C_well_calm", 0.05)]["diff"]
    literal = abs(d0) <= 0.01 and d_pos > 0.01
    checks.append(("P7", not literal,
                   f"разность при λ=0 = {d0:+.4f} (не ноль), при 0.05 = {d_pos:+.4f} — знак обратный"))

    # --- P8: воспроизведение опубликованных чисел M-118c (свидетель, а не предсказание) ---
    rep = []
    ok_rep = True
    for (leak, _steps), (kl_pub, drift_pub) in M118C.items():
        r = rows[("A_field118", leak)]
        ok_rep &= abs(r["full"] - kl_pub) < 5e-5 and abs(r["drift"] - drift_pub) < 5e-6
        rep.append(f"λ={leak}: KL {r['full']:.4f}/{kl_pub}, дрейф {r['drift']:+.5f}/{drift_pub:+.5f}")
    no_leak = rows[("A_field118", 0.0)]
    checks.append(("P8", ok_rep,
                   "; ".join(rep) + f"; при λ=0 совпадения нет и быть не должно "
                   f"(потолок 40 против 200): KL {no_leak['full']:.4f}"))

    print("## Что сбылось")
    print()
    for name, ok, note in checks:
        print(f"- **{name}**: {'ДА' if ok else 'НЕТ'} — {note}")
    print()
    failed = [n for n, ok, _ in checks if not ok]
    if failed:
        print(f"ИТОГ: не сбылось {', '.join(failed)} — причины назвать в NOTES.md, "
              f"полосы не расширять.")
    else:
        print("ИТОГ: все пункты сбылись.")
    return 0 if not failed else 1


def main() -> int:
    if not os.path.exists(BIN):
        print(f"нет бинаря {BIN}: сначала cargo build --release --bins", file=sys.stderr)
        return 2

    print("# M-118d · постоянный приток и абляция пространственной базовой линии")
    print()
    print("## Самопроверка прибора (две стороны: проходит и обязан провалиться)")
    instrument_ok, driven = instrument_self_test()
    dry_ok = dry_well_defect()
    print(f"  прибор различает обратимое/необратимое: {'ДА' if instrument_ok else 'НЕТ'}")
    print(f"  проверка постоянства дохода имеет зубы: {'ДА' if dry_ok else 'НЕТ'}")
    print()

    rows = {}
    for world in WORLDS:
        print(f"## Мир {world}")
        print()
        print("| λ | ср. E (хвост) | дрейф | max\\|taken−0.8\\| | в потолке | KL полное | "
              "KL абл. | KL простр. | разность | KL вслепую |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        for leak in LEAKS:
            r = rows[(world, leak)] = row_for(world, leak)
            print(f"| {leak} | {r['E']:.4f} | {r['drift']:+.5f} | {r['taken_dev']:.1e} | "
                  f"{r['cap']:.1%} | {r['full']:.4f} | {r['abl']:.4f} | {r['spa']:.4f} | "
                  f"{r['diff']:+.4f} | {r['blind']:.4f} |")
        print()
        print("| λ | KL полное по сидам | разброс | состояний в абл. | переходов | из них в обе стороны |")
        print("|---|---|---|---|---|---|")
        for leak in LEAKS:
            r = rows[(world, leak)]
            nstates, npairs, nshared = r["abl_diag"]
            cells = ", ".join(f"{v:.4f}" for v in r["full_seeds"])
            print(f"| {leak} | {cells} | {r['full_spread']:.4f} | {nstates} | {npairs} | {nshared} |")
        print()

    # Миры A и B: совпадают ли траектории побитово. Если да — это вырождение мира
    # (доход упирается в income, решения не читают ни поле, ни энергию), а не слепота.
    same_ab = all(rows[("A_field118", l)]["paths"][s] == rows[("B_well", l)]["paths"][s]
                  for l in LEAKS for s in SEEDS)
    differ_bc = any(rows[("B_well", l)]["E"] != rows[("C_well_calm", l)]["E"] for l in LEAKS)
    print(f"## Контроль вырождения: путь A против B {same_ab}, B против C различается {differ_bc}")
    print("  (одинаковость A и B держится побитово, значит вмешательство «поле» в этом")
    print("   режиме ничего не меняет; различие B и C показывает, что прибор не глух)")
    print()

    return verdict(rows, instrument_ok, driven, dry_ok)


if __name__ == "__main__":
    sys.exit(main())
