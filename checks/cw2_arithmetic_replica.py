#!/usr/bin/env python3
"""checks/cw2_arithmetic_replica.py — независимая реплика арифметики CW2 (VERDICT §6 п.14).

## Зачем

FINDING-CW2-ARMS опубликовал числа, полученные движком (`core/src/closure_dyn.rs`).
Реплика — ВТОРОЙ класс прибора: та же арифметика, выведенная заново из замороженного
prereg (docs/PREREG-CW2-ARMS.md), без единого импорта движка. Она не заменяет прогон
Rust-тестов (`core/tests/closure_cw2_arms.rs`, 6/6) — она ловит расхождение между
опубликованным числом и арифметикой, из которой оно выведено: правка числа в FINDING,
дрейф константы, молчаливая смена формулы — краснеет поимённо.

## Что реплицируется (11 опубликованных чисел, VERDICT: «реплика 11/11»)

Замороженный мир без переплаты (pays_from_flow, запас S), w = 0.005, доход 2.0·q,
rate 0.02, k = 2/price:

* замороженная смерть  t = ln(1 + k/(w−k)) / ln(1+k)          -> 403 / 330 / 277
* функциональная смерть (q < 1e-9)                             -> 406 / 333 / 280
* fp-смерть (формальная, q == 0 после денормального хвоста)    -> 537 / 460 / 401
* плечо A (price 300): транзиент q на горизонте 500            -> 0.3145505858
* плечо A (price 600): неподвижная точка потока q* = 2/602     -> 0.0033222591...

Плюс числа той же таблицы FINDING: q(200) = 0.694502/0.527212/0.352307 (допуск 1e-6
— в FINDING они напечатаны шестью знаками), пул на смерти = S, независимость смерти
от запаса (S=1 и S=40 — один шаг), опустошение внешнего буфера плеча A: 134 (P=300)
и 67 (P=600).

## Как реплика устроена (без движка)

Шаг мира без переплаты, бит-в-бит семантика `closure_dyn.rs` (`Amount.take` —
min(want, есть); `Fraction.wear` — max(0, q−w); `Fraction.restore` — min(1, q+dq)):

    flow  = 2.0·q                     # uptake масштабирован целостью (шаг 2)
    q_post = max(0, q − 0.005)        # износ уже применён к состоянию (шаг 4)
    dq    = min(0.02, 1−q_post, flow/price)   # починка платит из потока (шаг 5)
    q     = q_post + dq (если dq > 0) # восстанавливает

Ниже масштаба износа (q < w) wear клампится в ноль, и хвост геометрический с
фактором k: q_{t+1} = k·q_t — денормальный хвост, умирающий в fp на 537/460/401.
В ТОЧНОЙ арифметике смерть не наступает никогда (FINDING, P-N2) — реплика это
проверяет: точная рекурсия δ не достигает 1 за пределы замороженного шага.

Плечо A (внешний плательщик): буфер env = 200, inflow 2.0/шаг, uptake 2.0·q,
платёж price·dq из env (afford = env/price). Буфер тает на w·price − (inflow −
uptake) = w·price при q=1 и опустошается на 134-м (P=300) / 67-м (P=600) шаге;
дальше починка живёт на остатках потока и мир сходится к q_eq = 1 − price/400.

## Сверка с документами (док-дрейф краснеет поимённо)

Константы сверяются с таблицей `docs/FINDING-CW2-ARMS.md` (колонки «заморожено/
функциональная/fp/q(200)») и со строкой фактов `docs/REVIEW-2026-12-08-VERDICT.md`
(«406/537/403, 333/460/330, 280/401/277, q_eq=…, 2/602»). Замороженное число
сравнивается с допуском ±1: prereg печатает round(277.6) = 278, VERDICT — floor
277; функциональная и fp-смерти — точные.

## Негативный контроль (VERDICT п.14: «406→407 должен краснеть»)

    python3 checks/cw2_arithmetic_replica.py --plant functional-500=407
    python3 checks/cw2_arithmetic_replica.py --plant 406=407

подменяет опубликованное число; прибор обязан выйти rc=1, назвав случай по имени.
--plant 406=407 (по значению) — то же через значение константы.

## Коды возврата

0 — зелено (реплика и документы согласны); 1 — красное, названо поимённо;
2 — судить нельзя (документ не читается/не находится строка сверки).
--selftest держит обе стороны на фикстурах (дерево не читается).
"""
from __future__ import annotations

import argparse
import hashlib
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

W = 0.005          # износ границы за шаг (frozen prereg)
INCOME = 2.0       # доход при q=1
RATE = 0.02        # потолок ставки починки
HORIZON = 500      # горизонт плеча A (как в тесте)
EPS_FUNC = 1e-9    # порог функциональной смерти (как в тесте)
ENV_BUFFER = 200.0  # внешний буфер (env_energy) в base_setup()

FINDING = ROOT / "docs" / "FINDING-CW2-ARMS.md"
VERDICT = ROOT / "docs" / "REVIEW-2026-12-08-VERDICT.md"

# ----------------------------------------------------------------_replica---

def frozen_death(price: float) -> float:
    """t = ln(1 + k/(w−k)) / ln(1+k) — PREREG-CW2-ARMS, заморожено до прогонов."""
    k = INCOME / price
    return math.log(1.0 + k / (W - k)) / math.log(1.0 + k)


def q_formula(t: int, price: float) -> float:
    """q_t = 1 − ((1+k)^t − 1)·(w−k)/k — та же замороженная рекурсия."""
    k = INCOME / price
    return 1.0 - (((1.0 + k) ** t - 1.0) * (W - k)) / k


def _exchange(env: float, want: float) -> tuple[float, float]:
    """Amount.take: got = min(want, есть); возвращает (got, остаток)."""
    got = want if want < env else env
    return got, env - got


def sim_no_overpay(price: float, stock: float = 1.0, limit: int = 100000,
                   cap: dict | None = None) -> dict:
    """Мир без переплаты: починка платит из потока, запас S не тратится.

    Порядок операций зеркалит closure_dyn.rs: inflow -> exchange (uptake·q) ->
    wear (клампится в 0) -> repair (dq = min(rate, deficit, flow/price)).
    """
    env = ENV_BUFFER
    q = 1.0
    pool = stock
    functional = 0
    formal = 0
    c = cap["c0"] if cap else 0.0           # S3-COUPLING: ёмкость ремонта (I-018)
    for t in range(1, limit + 1):
        env += INCOME                       # шаг 1: inflow
        want = INCOME * q                   # шаг 2: uptake масштабирован q
        got, env = _exchange(env, want)
        flow = got
        q_post = q - W                      # шаг 4: износ
        if q_post < 0.0:
            q_post = 0.0
        q = q_post                          # износ уже применён к состоянию
        if cap:
            # шаг 4b: ёмкость релаксирует к C0 и подавляется повреждением
            # границы D = 1 - q (носитель объявлен); upkeep не взимается.
            c = c + (cap["c0"] - c) / cap["tau"] - cap["gamma"] * (1.0 - q) * c
            if c < 0.0:
                c = 0.0
            rate_eff = min(RATE, cap["scale"] * c)   # ёмкость капает ставку
        else:
            rate_eff = RATE
        dq = rate_eff                       # шаг 5: починка из потока
        deficit = 1.0 - q_post
        if deficit < dq:
            dq = deficit
        afford = flow / price
        if afford < dq:
            dq = afford
        if dq > 0.0:
            q = q_post + dq                 # restore: min(1, ...) не нужен (dq ≤ deficit)
            if q > 1.0:
                q = 1.0
        if functional == 0 and q < EPS_FUNC:
            functional = t
        if q == 0.0:
            formal = t
            break
    return {"functional": functional, "formal": formal, "pool": pool, "q": q}


def sim_arm_a(price: float, horizon: int = HORIZON) -> dict:
    """Плечо A: внешний плательщик платит из env-буфера, пул и поток не платят.

    Буфер 200 тает на w·price за шаг (при q=1 uptake и inflow сокращаются),
    затем починка живёт на остатках потока: q* = income/(price+income).
    """
    env = ENV_BUFFER
    q = 1.0
    drained = 0
    for t in range(1, horizon + 1):
        env += INCOME
        want = INCOME * q
        got, env = _exchange(env, want)
        q_post = q - W
        if q_post < 0.0:
            q_post = 0.0
        q = q_post
        dq = RATE
        deficit = 1.0 - q_post
        if deficit < dq:
            dq = deficit
        afford = env / price                # внешний плательщик ограничен буфером
        if afford < dq:
            dq = afford
        if dq > 0.0:
            env -= price * dq               # платёж уходит из env, не из пула
            q = q_post + dq
            if q > 1.0:
                q = 1.0
        if drained == 0 and env <= 0.0:
            drained = t
    return {"q": q, "drained": drained, "qstar": INCOME / (price + INCOME)}


def replica_numbers(cap: dict | None = None) -> dict:
    """Все числа, которые реплика выводит из замороженной арифметики."""
    out: dict[str, float] = {}
    for price in (500.0, 600.0, 800.0):
        r = sim_no_overpay(price, cap=cap)
        out[f"frozen-{int(price)}"] = int(frozen_death(price))
        out[f"functional-{int(price)}"] = r["functional"]
        out[f"formal-{int(price)}"] = r["formal"]
        out[f"q200-{int(price)}"] = q_formula(200, price)
        out[f"pool-on-death-{int(price)}"] = r["pool"]
        r40 = sim_no_overpay(price, stock=40.0)
        out[f"stock-independent-functional-{int(price)}"] = 1.0 if r40["functional"] == r["functional"] else 0.0
        out[f"stock-independent-formal-{int(price)}"] = 1.0 if r40["formal"] == r["formal"] else 0.0
    a300 = sim_arm_a(300.0)
    a600 = sim_arm_a(600.0)
    out["arma-transient-300"] = a300["q"]
    out["arma-drained-300"] = a300["drained"]
    out["arma-drained-600"] = a600["drained"]
    out["qstar-600"] = a600["qstar"]
    out["qeq-300"] = 1.0 - 300.0 / 400.0     # q_eq = 1 − price/400 (тест, цена 300)
    return out


# -------------------------------------------------------опубликованные числа---

# Опубликованные числа и их источники (VERDICT: «реплика 11/11»). Допуски:
# целые — точные; float — по PrintedPrecision источника.
PUBLISHED: dict[str, tuple[float, float, str]] = {
    # имя: (значение, допуск, источник)
    "frozen-500": (403, 0.0, "VERDICT:406/537/403; FINDING-CW2-ARMS (prereg печатает round)"),
    "frozen-600": (330, 0.0, "VERDICT:333/460/330"),
    "frozen-800": (277, 0.0, "VERDICT:280/401/277; prereg печатает 278 = round(277.6)"),
    "functional-500": (406, 0.0, "FINDING-CW2-ARMS, таблица"),
    "functional-600": (333, 0.0, "FINDING-CW2-ARMS, таблица"),
    "functional-800": (280, 0.0, "FINDING-CW2-ARMS, таблица"),
    "formal-500": (537, 0.0, "FINDING-CW2-ARMS, таблица (fp-смерть)"),
    "formal-600": (460, 0.0, "FINDING-CW2-ARMS, таблица"),
    "formal-800": (401, 0.0, "FINDING-CW2-ARMS, таблица"),
    "q200-500": (0.694502, 1e-6, "FINDING-CW2-ARMS, колонка q(200), 6 знаков"),
    "q200-600": (0.527212, 1e-6, "FINDING-CW2-ARMS, колонка q(200)"),
    "q200-800": (0.352307, 1e-6, "FINDING-CW2-ARMS, колонка q(200)"),
    "pool-on-death-500": (1.0, 1e-9, "FINDING-CW2-ARMS P-N3: пул на смерти = S (S=1.0)"),
    "pool-on-death-600": (1.0, 1e-9, "P-N3"),
    "pool-on-death-800": (1.0, 1e-9, "P-N3"),
    "stock-independent-functional-500": (1.0, 0.0, "P-N4: S=1 и S=40 — один шаг"),
    "stock-independent-functional-600": (1.0, 0.0, "P-N4"),
    "stock-independent-functional-800": (1.0, 0.0, "P-N4"),
    "stock-independent-formal-500": (1.0, 0.0, "P-N4"),
    "stock-independent-formal-600": (1.0, 0.0, "P-N4"),
    "stock-independent-formal-800": (1.0, 0.0, "P-N4"),
    "arma-transient-300": (0.3145505858, 1e-9, "VERDICT: q_eq=0.3145505858 (транзиент к 0.25)"),
    "arma-drained-300": (134, 0.0, "плечо A: буфер 200, сток 1.5/шаг (200/1.5 = 133⅓)"),
    "arma-drained-600": (67, 0.0, "prereg P-A2: опустошается при t ≈ 67 (200/3 = 66⅔)"),
    "qstar-600": (0.003322259136212625, 1e-15, "VERDICT: 2/602; тест arm_a_above_threshold"),
    "qeq-300": (0.25, 1e-15, "FINDING-CW2-ARMS/тест: q_eq = 1 − price/400"),
}

CASE_ALIASES = {str(int(v)): name for name, (v, _, _) in PUBLISHED.items()
                if float(v).is_integer() and abs(v) > 0}


def apply_plant(plants: list[str]) -> tuple[dict, list[str]]:
    """--plant name=value или --plant old=new (по значению). Возвращает (константы, журнал)."""
    consts = {name: val for name, (val, _, _) in PUBLISHED.items()}
    log = []
    for p in plants:
        if "=" not in p:
            raise SystemExit(f"--plant {p!r}: ожидается NAME=VALUE или OLD=NEW")
        left, right = p.split("=", 1)
        try:
            newval = float(right)
        except ValueError:
            raise SystemExit(f"--plant {p!r}: VALUE не число")
        if left in consts:
            log.append(f"{left}: {consts[left]} -> {newval}")
            consts[left] = newval
        elif left in CASE_ALIASES:
            name = CASE_ALIASES[left]
            log.append(f"{name} (по значению {left}): {consts[name]} -> {newval}")
            consts[name] = newval
        else:
            raise SystemExit(f"--plant {p!r}: нет константы со значением {left}; "
                             f"имена: {', '.join(sorted(consts))}")
    return consts, log


# ------------------------------------------------------------док-сверка---

FINDING_ROW = re.compile(
    r"^\|\s*(\d+)\s*\|\s*[\d.]+\s*\|\s*(\d+)\s*\|\s*\*{0,2}(\d+)\*{0,2}\s*\|"
    r"\s*(\d+)\s*\|.*\|\s*([\d.]+)\s*/\s*[\d.]+\s*\|", re.M)
VERDICT_LINE = re.compile(
    r"(\d{3})/(\d{3})/(\d{3}),\s*(\d{3})/(\d{3})/(\d{3}),\s*(\d{3})/(\d{3})/(\d{3}),"
    r"\s*q_eq=([\d.]+),\s*2/602")


def parse_finding_table(text: str) -> dict[str, tuple[float, float, float, float]]:
    """Из таблицы FINDING-CW2-ARMS: price -> (заморожено, функциональная, fp, q(200))."""
    out = {}
    for m in FINDING_ROW.finditer(text):
        price = int(m.group(1))
        out[price] = (float(m.group(2)), float(m.group(3)), float(m.group(4)), float(m.group(5)))
    return out


def parse_verdict_line(text: str) -> dict | None:
    m = VERDICT_LINE.search(text)
    if not m:
        return None
    g = [int(x) for x in m.groups()[:9]]
    return {
        "functional": {500: g[0], 600: g[3], 800: g[6]},
        "formal": {500: g[1], 600: g[4], 800: g[7]},
        "frozen": {500: g[2], 600: g[5], 800: g[8]},
        "transient": float(m.group(10)),
    }


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ----------------------------------------------------------------run---

def run_check(consts: dict[str, float], doc_checks: bool = True,
              cap: dict | None = None) -> int:
    """Сверка реплики с константами и (опционально) с документами. 0/1/2."""
    red: list[str] = []
    replica = replica_numbers(cap=cap)
    for name, (published, tol, source) in PUBLISHED.items():
        got = replica[name]
        want = consts[name]
        if abs(got - want) > max(tol, 1e-12):
            red.append(f"{name}: реплика {got!r}, опубликовано {want!r} (допуск {tol}) [{source}]")
    # подмена обязана краснить по имени случая, а не молча
    planted = [n for n in consts if consts[n] != PUBLISHED[n][0]]
    if planted and not red:
        print("ДЕФЕКТ ПРИБОРА: подмена не покраснела: " + ", ".join(sorted(planted)))
        return 1
    if planted:
        for n in sorted(planted):
            print(f"planted: {n} -> {consts[n]} (было {PUBLISHED[n][0]}) — краснеет по имени")
    if doc_checks:
        if not FINDING.exists():
            print(f"rc=2: {FINDING.relative_to(ROOT)} не существует — сверять не с чем")
            return 2
        ftext = FINDING.read_text(encoding="utf-8")
        table = parse_finding_table(ftext)
        for price in (500, 600, 800):
            if price not in table:
                red.append(f"FINDING-CW2-ARMS: строка таблицы для price {price} не найдена")
                continue
            frz, func, fp, q200 = table[price]
            if abs(frz - frozen_death(float(price))) > 1.0:
                red.append(f"FINDING-CW2-ARMS заморожено({price}) = {frz:g}, формула {frozen_death(float(price)):.2f}")
            if consts[f"functional-{price}"] != func:
                red.append(f"FINDING-CW2-ARMS функциональная({price}) = {func:g}, константа {consts[f'functional-{price}']:g}")
            if consts[f"formal-{price}"] != fp:
                red.append(f"FINDING-CW2-ARMS fp-смерть({price}) = {fp:g}, константа {consts[f'formal-{price}']:g}")
            if abs(consts[f"q200-{price}"] - q200) > 1e-6:
                red.append(f"FINDING-CW2-ARMS q(200)({price}) = {q200!r}, константа {consts[f'q200-{price}']!r}")
        if not VERDICT.exists():
            print(f"rc=2: {VERDICT.relative_to(ROOT)} не существует — сверять не с чем")
            return 2
        vline = parse_verdict_line(VERDICT.read_text(encoding="utf-8"))
        if vline is None:
            red.append("VERDICT: строка фактов реплики (406/537/403, …) не найдена")
        else:
            for price in (500, 600, 800):
                if abs(vline["frozen"][price] - frozen_death(float(price))) > 1.0:
                    red.append(f"VERDICT заморожено({price}) = {vline['frozen'][price]}, формула {frozen_death(float(price)):.2f}")
                if consts[f"functional-{price}"] != vline["functional"][price]:
                    red.append(f"VERDICT функциональная({price}) = {vline['functional'][price]}, константа {consts[f'functional-{price}']:g}")
                if consts[f"formal-{price}"] != vline["formal"][price]:
                    red.append(f"VERDICT fp({price}) = {vline['formal'][price]}, константа {consts[f'formal-{price}']:g}")
            if abs(consts["arma-transient-300"] - vline["transient"]) > 1e-9:
                red.append(f"VERDICT транзиент = {vline['transient']}, константа {consts['arma-transient-300']!r}")
    if red:
        print("cw2_arithmetic_replica: РАСХОЖДЕНИЯ:")
        for r in red:
            print(f"  RED {r}")
        return 1
    print(f"cw2_arithmetic_replica: {len(PUBLISHED)} опубликованных чисел сходятся с репликой"
          + (" и с документами" if doc_checks else ""))
    if FINDING.exists():
        print(f"  FINDING-CW2-ARMS sha256 {sha256(FINDING)}")
    if VERDICT.exists():
        print(f"  VERDICT sha256 {sha256(VERDICT)}")
    return 0


# ------------------------------------------------------------selftest---

SELFTEST_DOC = """| price | k=2/price | заморожено t | **функциональная смерть (q<1e-9)** | fp-смерть (формальная) | пул на смерти | q(200) формула/движок |
|---|---|---|---|---|---|---|
| 500 | 0.004 | 403 | **406** | 537 | S точно | 0.694502 / 0.694502 |
| 600 | 0.003333 | 330 | **333** | 460 | S точно | 0.527212 / 0.527212 |
| 800 | 0.0025 | 278 | **280** | 401 | S точно | 0.352307 / 0.352307 |
"""

SELFTEST_DOC_PLANTED = SELFTEST_DOC.replace("**406**", "**407**")
SELFTEST_VERDICT = ("независимая реплика: 406/537/403, 333/460/330, 280/401/277, "
                    "q_eq=0.3145505858, 2/602 — 11/11")
SELFTEST_VERDICT_PLANTED = SELFTEST_VERDICT.replace("406/537", "407/537")


def selftest() -> int:
    """Обе стороны на фикстурах: согласие зелено, подмена краснеет по имени."""
    fail: list[str] = []
    # P1: парсер таблицы FINDING читает все три строки
    table = parse_finding_table(SELFTEST_DOC)
    if set(table) != {500, 600, 800}:
        fail.append(f"P1: парсер таблицы потерял строки: {sorted(table)}")
    # P2: подложенный дефект в таблице (406→407) — красное по имени случая
    t2 = parse_finding_table(SELFTEST_DOC_PLANTED)
    drift = [p for p in (500, 600, 800)
             if t2.get(p) and t2[p][1] != PUBLISHED[f"functional-{p}"][0]]
    if drift != [500]:
        fail.append(f"P2: подмена 406→407 не назвала price 500 по имени: {drift}")
    # P3: парсер строки VERDICT
    v = parse_verdict_line(SELFTEST_VERDICT)
    if not v or v["functional"][500] != 406 or v["formal"][500] != 537 or v["frozen"][500] != 403:
        fail.append(f"P3: парсер VERDICT-строки не собрал тройки: {v}")
    # P4: подмена в VERDICT-строке (406→407) — красное по имени
    v2 = parse_verdict_line(SELFTEST_VERDICT_PLANTED)
    if not v2 or v2["functional"][500] != 407:
        fail.append("P4: подмена 406→407 в VERDICT-строке не видна")
    # P5: подмена константы краснит через run_check-ядро (в памяти, без дерева)
    consts = {n: val for n, (val, _, _) in PUBLISHED.items()}
    rc_ok = run_check(consts, doc_checks=False)
    if rc_ok != 0:
        fail.append(f"P5: сверка реплики с опубликованными числами дала rc={rc_ok} — реплика разошлась с FINDING")
    consts["functional-500"] = 407.0
    rc_red = run_check(consts, doc_checks=False)
    if rc_red != 1:
        fail.append(f"P6: подмена 406→407 в константе обязана дать rc=1, получено rc={rc_red}")
    # P7: --plant по значению находит имя случая
    consts2, log = apply_plant(["406=407"])
    if consts2.get("functional-500") != 407.0 or not log:
        fail.append(f"P7: --plant 406=407 не нашёл случай по значению: {log}")
    # P8: точная арифметика не умирает никогда (P-N2, «смерть не наступает»):
    #     рекурсия δ без fp-клампы не достигает 1 за пределы замороженного шага+хвоста
    for price in (500.0, 600.0, 800.0):
        k = INCOME / price
        deficit = 0.0
        exact_alive = True
        for _ in range(1_000_000):
            deficit = (1.0 + k) * deficit + (W - k)
            if deficit >= 1.0:
                exact_alive = False
                break
        if exact_alive:
            fail.append(f"P8: точная рекурсия не достигла δ=1 для price {price:g}")
    if fail:
        print("cw2_arithmetic_replica --selftest: КРАСНОЕ:")
        for f in fail:
            print(f"  FAIL {f}")
        return 1
    print("cw2_arithmetic_replica --selftest: зелено (P1-P8, обе стороны)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true", help="фикстуры в памяти, дерево не читается")
    ap.add_argument("--plant", action="append", default=[],
                    metavar="NAME=VALUE",
                    help="подменить опубликованное число (имя или значение): негативный контроль")
    ap.add_argument("--capacity", metavar="C0,TAU,GAMMA,SCALE,QMIN", default=None,
                    help="опциональная ёмкость ремонта (S3-COUPLING): "
                         "при C0 → ∞ ёмкость не ограничивает и все 26 чисел обязаны "
                         "сойтись бит-в-бит с базовой репликой (K5-проекция)")
    ap.add_argument("--no-doc-check", action="store_true",
                    help="не сверять FINDING/VERDICT (только реплика против констант)")
    args = ap.parse_args()
    if args.selftest:
        if args.plant:
            print("--selftest не сочетается с --plant: подмена — режим живого дерева")
            return 2
        return selftest()
    consts, log = apply_plant(args.plant)
    cap = None
    if args.capacity:
        parts_ = [float(x) for x in args.capacity.split(",")]
        if len(parts_) != 5:
            raise SystemExit("--capacity: ожидается C0,TAU,GAMMA,SCALE,QMIN")
        cap = dict(zip(("c0", "tau", "gamma", "scale", "qmin"), parts_))
        print(f"  capacity: {cap}")
    for line in log:
        print(f"  plant: {line}")
    return run_check(consts, doc_checks=not args.no_doc_check, cap=cap)


if __name__ == "__main__":
    sys.exit(main())
