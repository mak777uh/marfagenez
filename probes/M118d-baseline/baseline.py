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

ЗАПУСК (в дерево ничего не пишет, только /tmp и stdout):
    cd core && cargo build --release --bins
    python3 probes/M118d-baseline/baseline.py

Один пункт может провалиться отдельно; при провале полоса НЕ расширяется, а называется
причина (правило из STATIONARY.md и life_equilibrium.rs).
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

# Поле и цена шага — единственное, чем миры различаются. Всё остальное одно и то же,
# иначе разность KL нельзя приписать притоку.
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
    blind_seqs = {}
    for seed in SEEDS:
        trace = run(world, leak, seed)
        seq_blind = states(trace, st_blind)
        blind_seqs[seed] = seq_blind
        full.append(kl(states(trace, st_full)))
        abl.append(kl(states(trace, st_ablated)))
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
        "blind_seqs": blind_seqs,
    }


def predicted_star(leak: float, move: float) -> float:
    """E* из арифметики шага: E' = (E + income − maint − move)(1−λ) − repair·damage."""
    m = INCOME - MAINT - move
    return ((1.0 - leak) * m - REPAIR * DMG) / leak


def instrument_self_test() -> bool:
    """Двусторонняя проверка самого `kl`: он обязан РАЗЛИЧАТЬ обратимую и необратимую цепь.

    Обратимая (симметричная матрица переходов) → ≈ 0 бит/шаг. Необратимая (циклическая
    0→1→2→0) → строго > 0. Если прибор вернёт 0 в обоих случаях, он мёртв; если > 0 в
    обоих — он врёт. Оба провала возможны, поэтому проверка имеет зубы.
    """
    rng = random.Random(7)
    sym = [[0.5, 0.5, 0.0], [0.5, 0.0, 0.5], [0.0, 0.5, 0.5]]
    irrev = [[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]]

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
          f"циклическая = {driven:.4f} (ждём > 1.0)")
    # Строка ниже — документированная слепота: монотонный ряд не имеет пересечения
    # опор, и прибор обязан вернуть 0 там, где истинное KL бесконечно.
    monotone = kl(list(range(20)))
    print(f"  слепота прибора (документирована): KL(строго монотонный ряд) = {monotone:.4f}, "
          f"истинное значение = ∞")
    return reversible < 0.02 and driven > 1.0 and monotone == 0.0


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


def verdict(rows: dict, instrument_ok: bool, dry_ok: bool) -> int:
    checks = []

    # --- P1: доход постоянен во всех трёх мирах ---
    devs = {w: max(rows[(w, l)]["taken_dev"] for l in LEAKS) for w in WORLDS}
    p1 = all(d == 0.0 for d in devs.values()) and dry_ok
    checks.append(("P1", p1, "max|taken−0.8| = " + ", ".join(f"{w} {d:.1e}" for w, d in devs.items())))

    # --- P2: E* в спокойном колодце, и промах той же формулы в B ---
    tol = 1e-3
    p2_calm, p2_rows = True, []
    for leak in (0.02, 0.05, 0.1):
        star = predicted_star(leak, 0.0)
        got = rows[("C_well_calm", leak)]["E"]
        p2_calm &= abs(got - star) / star < tol
        p2_rows.append(f"λ={leak}: {got:.4f}/{star:.4f}")
    miss_b = [abs(rows[("B_well", leak)]["E"] - predicted_star(leak, 0.0)) / predicted_star(leak, 0.0)
              for leak in (0.02, 0.05, 0.1)]
    p2_teeth = max(miss_b) > 0.10
    p2 = p2_calm and p2_teeth
    checks.append(("P2", p2, "C " + ", ".join(p2_rows) + f"; промах той же формулы в B {max(miss_b):.0%}"))

    # --- P3: доля кадров в потолке при λ=0, выведенная из шага ---
    step_no_leak = INCOME - MAINT - REPAIR * DMG
    reach = math.ceil((CAP - E0) / step_no_leak)
    pred_share = (STEPS - reach) / STEPS
    got_share = rows[("C_well_calm", 0.0)]["cap"]
    p3a = abs(got_share - pred_share) < 0.005
    p3b = all(rows[("C_well_calm", l)]["cap"] == 0.0 for l in (0.02, 0.05, 0.1))
    checks.append(("P3", p3a and p3b,
                   f"λ=0: {got_share:.3f} против выведенных {pred_share:.3f} "
                   f"(потолок на шаге {reach}); при λ>0 в потолке 0 %"))

    # --- P4: прибор обязан видеть смену λ; со старой шкалой — обязан ослепнуть ---
    same_blind = all(rows[("C_well_calm", l)]["blind_seqs"][s]
                     == rows[("C_well_calm", 0.02)]["blind_seqs"][s]
                     for l in (0.05, 0.1) for s in SEEDS)
    differ_log = all(rows[("C_well_calm", l)]["full"] != rows[("C_well_calm", 0.02)]["full"]
                     for l in (0.05, 0.1))
    checks.append(("P4", instrument_ok and same_blind and differ_log,
                   f"лог-шкала различает λ ({differ_log}), линейная шкала M-118c совпадает "
                   f"побитово ({same_blind})"))

    # --- P5: абляция снимает почти весь KL, пространство воспроизводит полное ---
    p5a = all(rows[(w, l)]["abl"] <= 0.02 for w in WORLDS for l in LEAKS)
    p5b = all(abs(rows[(w, l)]["spa"] - rows[(w, l)]["full"]) <= 0.2 * max(rows[(w, l)]["full"], 1e-12)
              for w in WORLDS for l in LEAKS)
    checks.append(("P5", p5a and p5b,
                   f"max KL абл. = {max(rows[(w, l)]['abl'] for w in WORLDS for l in LEAKS):.4f}; "
                   f"KL простр. ≈ KL полное: {p5b}"))

    # --- P6: после абляции сток всё равно не виден ---
    abl = {l: rows[("B_well", l)]["abl"] for l in LEAKS}
    close = lambda a, b: abs(a - b) <= 0.2 * max(abs(a), abs(b), 1e-12)
    p6 = close(abl[0.05], abl[0.02])
    checks.append(("P6", p6, f"мире B: KL абл. {abl[0.02]:.4f} (0.02) против {abl[0.05]:.4f} (0.05)"))

    # --- P7: буквальная форма из постановки («0 при λ=0, > 0 при λ>0») ---
    d0 = rows[("C_well_calm", 0.0)]["diff"]
    d_pos = rows[("C_well_calm", 0.05)]["diff"]
    literal = abs(d0) <= 0.01 and d_pos > 0.01 * max(d_pos, 1.0)
    checks.append(("P7", not literal,
                   f"разность при λ=0 = {d0:+.4f} (не ноль), при 0.05 = {d_pos:+.4f} — знак обратный"))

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
    instrument_ok = instrument_self_test()
    dry_ok = dry_well_defect()
    print(f"  прибор различает обратимое/необратимое: {'ДА' if instrument_ok else 'НЕТ'}")
    print(f"  проверка постоянства дохода имеет зубы: {'ДА' if dry_ok else 'НЕТ'}")
    print()

    rows = {}
    for world in WORLDS:
        print(f"## Мир {world}")
        print()
        print("| λ | ср. E (хвост) | дрейф | max\\|taken−0.8\\| | в потолке | смертей | "
              "KL полное | KL абл. | KL простр. | разность | KL вслепую |")
        print("|---|---|---|---|---|---|---|---|---|---|---|")
        for leak in LEAKS:
            r = rows[(world, leak)] = row_for(world, leak)
            print(f"| {leak} | {r['E']:.4f} | {r['drift']:+.5f} | {r['taken_dev']:.1e} | "
                  f"{r['cap']:.1%} | {r['deaths']} | {r['full']:.4f} | {r['abl']:.4f} | "
                  f"{r['spa']:.4f} | {r['diff']:+.4f} | {r['blind']:.4f} |")
        print()

    return verdict(rows, instrument_ok, dry_ok)


if __name__ == "__main__":
    sys.exit(main())
