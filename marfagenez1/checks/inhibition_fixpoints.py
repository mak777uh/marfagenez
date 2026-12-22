#!/usr/bin/env python3
"""checks/inhibition_fixpoints.py — ингибирование и число исходов замыкания.

## Что было не так в первой версии (цикл 1196, разбор `sceptic`)

1. Считались минимальные **замкнутые** множества, а в тексте они назывались «организациями».
   Это не одно и то же: `F={f}`, `r1: f→a` (кат. `f`) — единственное минимальное замкнутое `{f,a}`,
   а организаций ноль (`f` расходуется и не производится).
2. Генератор решал больше, чем ингибирование: при двух катализаторах эффект исчезал совсем
   (0/800 на всех долях), при двух молекулах еды — рос в 2.3 раза.
3. `p` был не «дозой»: ингибитор выбирался независимо, и при `p = 1` 45.3 % дуг оказывались
   мёртвыми (ингибитор в food, в входах или в катализаторах — реакция не может сработать никогда).
4. Один seed на точку читался как «те же сети», хотя выборки независимы; 8/800 и 24/800 —
   выбросы своих распределений (по 10 seed-ам медианы 10 и 20).
5. Синхронный `T` перепроизводит: состояние `{f,a,b}` на фикстуре недостижимо ни при каком порядке
   срабатывания, то есть это свойство нашей параллельной идеализации, а не ингибирования.

## Что считается теперь

Три счётчика на сеть, все про **минимальные по включению** точки:

* `min closed` — разные замкнутые множества;
* `min organizations` — из них те, что проходят `organization.py` (Closed ∧ SelfMaintaining)
  в той же семантике: реакции, применимые при наборе, с учётом ингибиторов;
* `terminals` — сколько разных терминальных состояний достижимо **асинхронно** из food
  (по одной реакции за шаг, все порядки). Это и есть настоящая свобода исхода процесса.

Ингибиторы ставятся **парно**: скелет сети (молекулы, входы, выходы, катализаторы) фиксируется,
затем добавляется `k` живых ингибирующих дуг. «Живая» — ингибитор не в food, не во входах и не в
катализаторах реакции: иначе дуга просто убивает реакцию, а не тормозит её. Сравнение «до/после»
считается точным тестом МакНемара по несогласованным парам.

Ось `p` — доля **живых** ингибирующих дуг. Три конфигурации генератора печатаются всегда: эффект,
который исчезает при двух катализаторах, — это результат, а не шум.

Запуск: python3 checks/inhibition_fixpoints.py [--selftest] [--trials N] [--seeds N]
"""

from __future__ import annotations

import itertools
import math
import random
import sys

MOLECULES = 6
REACTIONS = 5
TRIALS = 200
SEEDS = 10
SEED = 20261220
PS = (0.0, 0.25, 0.5, 1.0)
CONFIGS = (("food1-cat1", 1, 1), ("food2-cat1", 2, 1), ("food1-cat2", 1, 2))

ALL_MOLS = [f"x{i}" for i in range(MOLECULES)]


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - r) / d), min(1.0, (c + r) / d))


def make_skeleton(rng: random.Random, food_n: int, cats_n: int) -> dict:
    food = ALL_MOLS[:food_n]
    reactions = []
    for i in range(REACTIONS):
        k_in = rng.choice((1, 1, 2))
        inputs = sorted(rng.sample(ALL_MOLS, k_in))
        out = rng.choice(ALL_MOLS)
        cats = sorted(rng.sample(ALL_MOLS, cats_n))
        reactions.append({"name": f"r{i}", "inputs": inputs, "outputs": [out],
                          "catalysts": cats, "inhibitors": []})
    return {"food": food, "molecules": list(ALL_MOLS), "reactions": reactions}


def dead(r: dict, food: list[str]) -> bool:
    """Дуга мертва, если ингибитор всегда присутствует, когда реакция применима."""
    inh = set(r.get("inhibitors") or [])
    if not inh:
        return False
    return bool(inh & (set(r["inputs"]) | set(r["catalysts"]) | set(food)))


def add_live_inhibitors(net: dict, rng: random.Random, k: int) -> tuple[dict, int, int]:
    """Ставит `k` живых ингибиторов; возвращает сеть, число попыток и число мёртвых попыток."""
    out = {**net, "reactions": [dict(r) for r in net["reactions"]]}
    names = [r["name"] for r in out["reactions"]]
    chosen = rng.sample(names, min(k, len(names)))
    tries = dead_tries = 0
    for name in chosen:
        r = next(x for x in out["reactions"] if x["name"] == name)
        for _ in range(60):
            tries += 1
            cand = rng.choice(out["molecules"])
            r["inhibitors"] = [cand]
            if dead(r, out["food"]):
                dead_tries += 1
                continue
            break
        else:
            r["inhibitors"] = []
    return out, tries, dead_tries


def applicable(r: dict, s: frozenset) -> bool:
    if not set(r["inputs"]) <= s:
        return False
    if not set(r["catalysts"]) <= s:
        return False
    if set(r.get("inhibitors") or []) & s:
        return False
    return True


def step(net: dict, s: frozenset) -> frozenset:
    out = set(s)
    for r in net["reactions"]:
        if applicable(r, s):
            out.update(r["outputs"])
    return frozenset(out)


def closed_sets(net: dict) -> list[frozenset]:
    food = frozenset(net["food"])
    rest = [m for m in net["molecules"] if m not in food]
    found = []
    for k in range(len(rest) + 1):
        for extra in itertools.combinations(rest, k):
            s = frozenset(set(food) | set(extra))
            if step(net, s) == s:
                found.append(s)
    return found


def minimal(sets: list[frozenset]) -> list[frozenset]:
    ordered = sorted(sets, key=len)
    out: list[frozenset] = []
    for s in ordered:
        if not any(m < s for m in out):
            out.append(s)
    return out


def is_org(net: dict, s: frozenset) -> bool:
    """Organisation в семантике organization.py: реакции, применимые при S (с ингибиторами)."""
    import organization as org  # noqa: E402  (путь добавляет вызывающий)

    sub = {"food": list(net["food"]), "molecules": list(net["molecules"]),
           "reactions": [r for r in net["reactions"] if applicable(r, s)]}
    return org.organization(sub, sorted(s))


def terminals(net: dict) -> list[frozenset]:
    """Асинхронные терминальные состояния из food (по одной реакции за шаг)."""
    start = frozenset(net["food"])
    seen = {start}
    stack = [start]
    terms = []
    while stack:
        s = stack.pop()
        nxt = []
        for r in net["reactions"]:
            if applicable(r, s) and not set(r["outputs"]) <= s:
                nxt.append(s | frozenset(r["outputs"]))
        if not nxt:
            terms.append(s)
        for t in nxt:
            if t not in seen:
                seen.add(t)
                stack.append(t)
    return terms


def measure(net: dict) -> dict:
    cs = closed_sets(net)
    mins = minimal(cs)
    orgs = [s for s in mins if is_org(net, s)]
    term = terminals(net)
    reachable_orgs = [s for s in orgs if s in term]
    return {"min_closed": len(mins), "min_org": len(orgs), "terminals": len(term),
            "reachable_orgs": len(reachable_orgs), "all_orgs": orgs}


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


FIXTURE = {
    "food": ["f"],
    "molecules": ["f", "a", "b"],
    "reactions": [
        {"name": "r1", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": ["b"]},
        {"name": "r2", "inputs": ["f"], "outputs": ["b"], "catalysts": ["f"], "inhibitors": ["a"]},
    ],
}

SPENDER = {
    "food": ["f"],
    "molecules": ["f", "a"],
    "reactions": [{"name": "r1", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"],
                   "inhibitors": []}],
}


def selftest() -> int:
    bad = []
    mins = minimal(closed_sets(FIXTURE))
    if len(mins) != 2:
        bad.append(f"S1: на фикстуре обязано быть 2 минимальных замкнутых, есть {len(mins)}")
    term = terminals(FIXTURE)
    if len(term) != 2:
        bad.append(f"S2: на фикстуре обязано быть 2 асинхронных терминала, есть {len(term)}")
    sync = step(FIXTURE, frozenset(["f", "a"]))
    sync2 = step(FIXTURE, frozenset(["f", "b"]))
    if not (sync == frozenset(["f", "a"]) and sync2 == frozenset(["f", "b"])):
        bad.append("S3: синхронный шаг на фикстуре обязан блокироваться взаимно")
    overshoot = frozenset(["f", "a", "b"])
    if any(r == overshoot for r in term):
        bad.append("S4: перепроизводящее {f,a,b} не должно быть асинхронно достижимым")
    mine = measure(SPENDER)
    if mine["min_closed"] != 1 or mine["min_org"] != 0:
        bad.append(f"S5: на расходующей сети ожидалось 1 замкнутое и 0 организаций, "
                   f"получено {mine['min_closed']} и {mine['min_org']}")
    rng = random.Random(SEED)
    for _ in range(40):
        net = make_skeleton(rng, 1, 1)
        if measure(net)["min_org"] > 1:
            bad.append("S6: у монотонной сети (без ингибиторов) не может быть >1 организации")
            break
    net, _, _ = add_live_inhibitors(SPENDER, random.Random(1), 1)
    if dead(net["reactions"][0], net["food"]):
        bad.append("S7: мёртвая дуга осталась после подбора живого ингибитора")
    if bad:
        print("INHIBITION_SELFTEST_FAILED")
        for b in bad:
            print("  " + b)
        return 1
    print("inhibition_fixpoints selftest passed")
    return 0


BYPASS_KINDS = (
    ("A: дубль продукта, входы f, без своего ингибитора", "dup", False),
    ("B: дубль продукта, входы f, свой мёртвый ингибитор", "dup", True),
    ("C: новый продукт, входы f, без своего ингибитора", "new", False),
    ("D: новый продукт, входы f, свой мёртвый ингибитор", "new", True),
    ("E: новый продукт, входы f, ЖИВОЙ ингибитор другой линии", "live", False),
    ("F: новый продукт, входы = продукт r0 (ниже по маршруту)", "down", False),
)
LINE_LETTERS = "abcdegh"  # без "f": f — еда, и линия с буквой f молча съедала себе запрет


def line_names(n: int) -> list[str]:
    return [f"r{ch.upper()}" for ch in LINE_LETTERS[:n]]


def lines_skeleton(n: int, k: int, rng: random.Random) -> dict:
    """`n` линий от одной еды с ПОПАРНЫМ запретом плюс `k` добавок.

    Случайные скелеты `make_skeleton` для вопроса о сдвиге числа исходов не годятся: у них `N = 1` почти
    всегда (199-200 сетей из 200), и сдвигу неоткуда взяться. Здесь `N = n` по построению.
    """
    letters = LINE_LETTERS[:n]
    mols = ["f"] + list(letters) + [f"x{i}" for i in range(k)]
    reactions = []
    for ch in letters:
        reactions.append({"name": f"r{ch.upper()}", "inputs": ["f"], "outputs": [ch],
                          "catalysts": ["f"], "inhibitors": [o for o in letters if o != ch]})
    for i in range(k):
        extra = {"name": f"add{i}", "inputs": [rng.choice(mols)], "outputs": [rng.choice(mols)],
                 "catalysts": [], "inhibitors": []}
        if rng.random() < 0.5:
            extra["catalysts"] = [rng.choice(mols)]
        reactions.append(extra)
    return {"food": ["f"], "molecules": mols, "reactions": reactions}

def with_bypass(net: dict, r0_name: str, arm: str, own_inhibitor: bool,
                live_inhibitor: str | None = None) -> dict:
    """Та же сеть плюс ОДНА обходная реакция вокруг реакции `r0_name`; `arm` задаёт её строение.

    `dup` — тот же продукт и те же входы, что у `r0_name` (дубль маршрута); `new` — новый продукт `y`;
    `live` — новый продукт с ЖИВЫМ ингибитором (продукт другой линии): он срабатывает только там, где этой
    линии нет, и потому может развести уже существующие терминалы; `down` — новый продукт из продукта `r0_name`
    (реакция ниже по маршруту, вход появляется не сразу).
    `own_inhibitor` — добавить служебную молекулу `z`, которой нет в food и которую никто не производит:
    собственное ограничение объявлено, но не срабатывает.
    """
    out = {**net, "molecules": list(net["molecules"]) + [m for m in ("y", "z") if m not in net["molecules"]],
           "reactions": [dict(r) for r in net["reactions"]]}
    r0 = next(r for r in net["reactions"] if r["name"] == r0_name)
    others = [r for r in net["reactions"] if r["name"].startswith("r") and r["name"] != r0_name and len(r["name"]) == 2]
    inputs = [r0["outputs"][0]] if arm == "down" else list(r0["inputs"])
    target = r0["outputs"][0] if arm == "dup" else "y"
    inhibitors = ["z"] if own_inhibitor else []
    if arm == "live" and others:
        inhibitors = [live_inhibitor or others[0]["outputs"][0]]
    out["reactions"].append({"name": "bp", "inputs": inputs, "outputs": [target],
                              "catalysts": list(r0["catalysts"]), "inhibitors": inhibitors})
    return out

def bypass_sweep(seeds: int, trials: int, k: int = 2, n: int = 3) -> dict:
    """Сдвиг числа терминалов при добавлении ОДНОЙ обходной реакции (цикл 1219, `Q-BYPASS-DELTA`).

    Предсказания: (i) `dN <= +1` всегда (Levin 1970 — не больше одного нового класса на одно новое ограничение);
    (ii) рост на единицу только у добавки со СВОИМ ограничением; (iii) обход того же продукта без своего
    ингибитора число исходов не увеличивает (Pfeiffer & Bonhoeffer 2004).
    """
    rows = {label: {"n": 0, "delta": 0, "plus": 0, "plus2": 0, "minus": 0, "zero": 0, "max": -99, "min": 99}
            for label, _, _ in BYPASS_KINDS}
    base = {"n": 0, "n1": 0, "n2": 0, "n3": 0, "ngt": 0}
    for si in range(seeds):
        rng = random.Random(SEED + 611 * si + 13 * k)
        for _ in range(trials):
            net = lines_skeleton(n, k, rng)
            n0 = len(terminals(net))
            base["n"] += 1
            if n0 == 1:
                base["n1"] += 1
            elif n0 == 2:
                base["n2"] += 1
            elif n0 == 3:
                base["n3"] += 1
            else:
                base["ngt"] += 1
            r0 = rng.choice(line_names(n))
            other_pool = [ch for ch in LINE_LETTERS[:n] if f"r{ch.upper()}" != r0]
            live_inh = rng.choice(other_pool)
            for label, product, own in BYPASS_KINDS:
                n1 = len(terminals(with_bypass(net, r0, product, own, live_inh)))
                d = n1 - n0
                row = rows[label]
                row["n"] += 1
                row["delta"] += d
                row["max"] = max(row["max"], d)
                row["min"] = min(row["min"], d)
                if d >= 2:
                    row["plus2"] += 1
                if d == 1:
                    row["plus"] += 1
                elif d == 0:
                    row["zero"] += 1
                else:
                    row["minus"] += 1
    return {"rows": rows, "base": base}


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--bypass" in argv:
        seeds = 10
        trials = 20
        if "--seeds" in argv:
            seeds = int(argv[argv.index("--seeds") + 1])
        if "--trials" in argv:
            trials = int(argv[argv.index("--trials") + 1])
        k = 2 if "--k" not in argv else int(argv[argv.index("--k") + 1])
        ns = (3,) if "--ns" not in argv else tuple(
            int(x) for x in argv[argv.index("--ns") + 1].split(","))
        print("BYPASS: сдвиг числа терминалов при добавлении одной обходной реакции")
        print(f"  скелет из n линий с попарным запретом, добавок k = {k}; сетей {trials} на точку, seed-ов {seeds}")
        for n in ns:
            got = bypass_sweep(seeds, trials, k, n)
            rows = got["rows"]
            base = got["base"]
            print(f"  --- линий {n}: сетей {base['n']}; N = 1 у {base['n1']}, N = 2 у {base['n2']}, N = 3 у {base['n3']}, N > 3 у {base['ngt']}")
            for label, _, _ in BYPASS_KINDS:
                row = rows[label]
                cnt = row["n"]
                mean = row["delta"] / cnt if cnt else 0.0
                print(f"    {label}: dN +2 и выше {row['plus2']}, +1 {row['plus']}, 0 {row['zero']}, <0 {row['minus']}; среднее {mean:+.2f}, min {row['min']}, max {row['max']}")
            p2 = sum(rows[label]["plus2"] for label, _, _ in BYPASS_KINDS)
            own = sum(rows[label]["plus"] + rows[label]["plus2"] for label, _, o in BYPASS_KINDS if o)
            free = sum(rows[label]["plus"] + rows[label]["plus2"] for label, _, o in BYPASS_KINDS if not o)
            print(f"    проверка i: dN >= +2 встретилось {p2} раз; проверка ii: рост со своим объявленным ограничением {own}, без него {free}")
        return 0
    trials = TRIALS
    seeds = SEEDS
    if "--trials" in argv:
        trials = int(argv[argv.index("--trials") + 1])
    if "--seeds" in argv:
        seeds = int(argv[argv.index("--seeds") + 1])
    print("INHIBITION_FIXPOINTS: ингибирование и исходы замыкания")
    print(f"  молекул {MOLECULES}, реакций {REACTIONS}, сетей {trials} на точку, seed-ов {seeds}")
    for tag, food_n, cats_n in CONFIGS:
        print(f"  --- {tag} (food {food_n}, катализаторов {cats_n})")
        for p in PS:
            shares_org, shares_closed, shares_terms = [], [], []
            b_tot = c_tot = 0
            dead_rate = 0.0
            reach_multi = 0
            for si in range(seeds):
                rng = random.Random(SEED + si * 1000)
                k = round(p * REACTIONS)
                multi_org = multi_closed = multi_term = 0
                b = c = 0
                dead_t = tries_t = 0
                for _ in range(trials):
                    base = make_skeleton(rng, food_n, cats_n)
                    before = measure(base)
                    net, tries, dead_tries = add_live_inhibitors(base, rng, k)
                    tries_t += tries
                    dead_t += dead_tries
                    after = measure(net)
                    if after["min_org"] > 1:
                        multi_org += 1
                    if after["min_closed"] > 1:
                        multi_closed += 1
                    if after["terminals"] > 1:
                        multi_term += 1
                    if after["reachable_orgs"] > 1:
                        reach_multi += 1
                    if before["min_org"] == 0 and after["min_org"] > 0:
                        b += 1
                    elif before["min_org"] > 0 and after["min_org"] == 0:
                        c += 1
                shares_org.append(multi_org / trials)
                shares_closed.append(multi_closed / trials)
                shares_terms.append(multi_term / trials)
                b_tot += b
                c_tot += c
                dead_rate = dead_t / tries_t if tries_t else 0.0
            med = sorted(shares_org)[seeds // 2]
            lo, hi = wilson(round(med * trials), trials)
            print(f"    p={p:.2f}: организаций > 1 медиана {100 * med:.1f} % [{100 * lo:.1f}-{100 * hi:.1f}] "
                  f"по {seeds} seed-ам (разброс {100 * min(shares_org):.1f}-{100 * max(shares_org):.1f}); "
                  f"замкнутых > 1 медиана {100 * sorted(shares_closed)[seeds // 2]:.1f} %; "
                  f"терминалов > 1 медиана {100 * sorted(shares_terms)[seeds // 2]:.1f} %; "
                  f"из food достижимо > 1 организации {reach_multi}; "
                  f"парная разница «стало» {b_tot} против «перестало» {c_tot} (МакНемар p={mcnemar(b_tot, c_tot):.3f}); "
                  f"мёртвых дуг {100 * dead_rate:.1f} %")
    print("INHIBITION_FIXPOINTS: ось p — доля живых ингибирующих дуг; организации считаются "
          "organization.py, свобода исхода — асинхронными терминалами")
    return 0


if __name__ == "__main__":
    import pathlib as _pl
    sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1] / "checks"))
    raise SystemExit(main(sys.argv[1:]))
