#!/usr/bin/env python3
"""checks/closed_raf_organization.py — «замкнутая RAF есть химическая организация», и обратное — нет.

## Откуда утверждение

Scout принёс его из графа литературы: замкнутая RAF является химической организацией, а обратное
неверно (Hordijk, Steel & Dittrich, New J. Phys. 20:015011, 2018,
DOI `10.1088/1367-2630/aa9fcd`, запись `L-113`). **Текст прочитан 10.12** (`docs/FINDING-2030.md`):
учтённый файл `papers/hordijk18-raf-cot.pdf` лежал в дереве с 5 декабря, а запись «мы не читали»
была ошибкой учёта, не доступа. По §2.2 замкнутость определена свойством CP («each reactant and at
least one catalyst» в замыкании F под R′), по §3 — Theorem 2: замкнутая RAF даёт организацию. Наши
`closed_raf` и `closed_raf_strict` — приближения к CP: реакция БЕЗ катализатора CP не удовлетворяет
и в набор не обязана входить, поэтому `unionNet` очерчивает область теоремы, а не опровергает её.

## Что считается

Оба формализма берутся из `checks/organization.py` (определения COT — Dittrich & Speroni di Fenizio
2007, Definition 2/4/5; RAF — Hordijk & Steel, RA ∧ F-generated). Здесь добавляется ровно один
предикат:

* **замкнутая RAF** — набор реакций `R'` есть RAF, и **никакая** реакция вне `R'`, у которой
  катализатор лежит в `closure_supp(R')`, не производит молекулу вне `closure_supp(R')`.
  `closure_supp(R')` — замыкание food под реакциями `R'` (`closure_of_food`), то же, что детектор
  уже считает как `F(R)`.

Имя уточнено в цикле 1170 (`docs/FINDING-2029.md`): в §3 первоисточника `supp(R0)` — **участники**
реакций набора (входы ∪ выходы), а не замыкание еды. Здесь исторически стояло `supp`, и на этом
прочтении посчитаны циклы 1168–1169; поэтому функция переименована, а не переосмыслена. Рядом
появилось прочтение первоисточника — `closed_raf_source` через `participants(R')`.

Проверяются два утверждения, оба перебором подмножеств:

* **F1 (включение).** Для каждого `R'`: замкнутая RAF ⇒ `closure_supp(R')` есть организация
  (Closed ∧ SelfMaintaining). Нарушение — красное: значит два наших детектора расходятся, и это
  важнее любой литературы.
* **F2 (обратное неверно).** Найти организацию `O`, у которой набор **включённых** в `O` реакций
  не является замкнутой RAF. Отсутствие свидетеля — не провал, а результат: обратное на этом
  материале не опровергнуто.

## Границы

* Формализмы — наши (две цитаты из `organization.py`), а не пересказ статьи; пока текст не прочитан,
  это утверждение о **коде**, а не о работе 2018 года.
* Перебор — только малые сети (≤ 8 реакций): вопрос про включение решается на них, а сложность
  `2^|R|` дальше растёт быстрее, чем интерес.
* Реакция с пустыми входами (приток) делает носитель вырожденным (`participants` = {выходы}, а
  `closure_supp` шире) — такие сети названы в печати, чтобы результат не выдавался за общий.

## Использование

    python3 checks/closed_raf_organization.py
    python3 checks/closed_raf_organization.py --selftest
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import io
import itertools
import math
import json
import os
import pathlib
import random
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))
import organization as org  # noqa: E402

NETWORKS = ROOT / "lab/chemoton-knockout.json"
MAX_REACTIONS = 8

CACHE = ROOT / "results" / "closed-raf" / "survey.json"
CACHE_PIN = "cro-verdict-cache/v1"
CACHE_AUDIT_K = 0.05
_FOUND_HOLDER: dict = {}


def closure_supp(net: dict, names) -> frozenset:
    """`closure_supp(R')` — замыкание food под реакциями `R'`."""
    chosen = [r for r in net["reactions"] if r["name"] in set(names)]
    return frozenset(org.closure_of_food(net, chosen, list(net["food"])))


def participants(net: dict, names) -> frozenset:
    """`supp(R')` в смысле §3 первоисточника — молекулы, участвующие в реакциях набора."""
    out: set = set()
    chosen = set(names)
    for r in net["reactions"]:
        if r["name"] in chosen:
            out.update(r["inputs"])
            out.update(r["outputs"])
    return frozenset(out)


def closed_raf_source(net: dict, names) -> bool:
    """Замкнутая RAF в прочтении §3: RAF по `supp(R')`, закрытость — по участникам набора."""
    names = set(names)
    if not names:
        return False
    if not org.raf_source(net, sorted(names))["RAF"]:
        return False
    support = participants(net, names)
    for r in net["reactions"]:
        if r["name"] in names:
            continue
        if not (set(r["catalysts"]) & support):
            continue
        if not all(m in support for m in r["outputs"]):
            return False
    return True


def closed_raf(net: dict, names) -> bool:
    """Замкнутая RAF: RAF ∧ ни одна реакция вне набора не выводит молекулу из `supp` наружу."""
    names = set(names)
    if not names:
        return False
    if not org.raf(net, sorted(names))["RAF"]:
        return False
    support = closure_supp(net, names)
    for r in net["reactions"]:
        if r["name"] in names:
            continue
        if not (set(r["catalysts"]) & support):
            continue
        if not all(m in support for m in r["outputs"]):
            return False
    return True


def o_catalysed(net: dict, molecules) -> set:
    """`o(M)` по §3 статьи 2018: реакции, у которых все реагенты и ХОТЯ БЫ ОДИН катализатор в `M`.

    Авторы называют это «can happen in a catalyzed manner» — именно поэтому реакция без
    катализатора сюда не попадает (пустой квантор существования).
    """
    mol = set(molecules)
    return {r["name"] for r in net["reactions"]
            if all(m in mol for m in r["inputs"]) and any(c in mol for c in r["catalysts"])}


def O_of(net: dict, names) -> frozenset:
    """`O(R') = F ∪ π(R')` — еда плюс все молекулы, произведённые реакциями набора (§3)."""
    prod: set = set(net["food"])
    chosen = set(names)
    for r in net["reactions"]:
        if r["name"] in chosen:
            prod.update(r["outputs"])
    return frozenset(prod)


def closed_raf_cp(net: dict, names) -> bool:
    """Замкнутая RAF дословно по CP (§2.2): RAF и `R' ⊇ o(O(R'))`.

    Это третье прочтение, отличное от наших двух: CP требует «хотя бы один катализатор», поэтому
    реакция без катализатора в набор не обязана входить, а реакция, у которой реагент вне `O(R')`,
    не обязана — её «нельзя применить».
    """
    names = set(names)
    if not names:
        return False
    if not org.raf_source(net, sorted(names))["RAF"]:
        return False
    required = o_catalysed(net, O_of(net, names))
    return required <= names


def uncatalysed_with_inputs(net: dict) -> list[str]:
    """Реакции без катализатора, у которых есть входы. Именно они — настоящая граница теоремы.

    Приток еды `∅→f` без катализатора авторы добавляют сами (`ρ_F`), поэтому он из класса не выводит;
    выводит реакция, которая может идти **без катализа** и при этом расходует молекулы набора.
    """
    return [r["name"] for r in net["reactions"] if not r["catalysts"] and r["inputs"]]


def spontaneous_nonfood(net: dict) -> list[str]:
    """Реакции без катализа и без входов, чей продукт ВНЕ еды.

    Это не `ρ_F` авторов: их приток добавляет только еду. Такая реакция — самопроизвольный источник
    внутри системы, и она уводит молекулу наружу из любого набора, где её нет. Именно она, а не
    «реакция без катализа со входами», ломает Theorem 2(ii) в 9 случаях из 9 на случайных сетях
    (цикл 1178, `docs/FINDING-2034.md`).
    """
    food = set(net["food"])
    return [r["name"] for r in net["reactions"]
            if not r["catalysts"] and not r["inputs"] and not set(r["outputs"]) <= food]


def theorem_class(net: dict) -> bool:
    """Область Theorem 2(ii) в исправленном виде: каждая реакция либо катализируется, либо приток еды.

    В цикле 1176 область называлась «катализируется ЛИБО пуста по входам» — этого мало: спонтанная
    реакция `∅ → x` с `x ∉ F` проходит по входам, но уводит молекулу из `O`, и CP-замкнутая RAF
    перестаёт давать организацию. Проверено случайным перебором (`random_class_search`).
    """
    food = set(net["food"])
    return all(bool(r["catalysts"]) or (not r["inputs"] and set(r["outputs"]) <= food)
               for r in net["reactions"])


def expand_to_rn(net: dict, only=None) -> dict:
    """`RN = (X, R̃±)` дословно по §3: `A + x → B + x` для каждого катализатора, плюс `ρ_F` и `ρ_X`.

    Катализатор добавляется в ОБЕ стороны (мультимножества), затем добавляются приток еды `∅ → f` и
    отток `x → ∅`. Катализа в полученной сети нет вовсе — он стал стехиометрией, как у авторов.

    `only` — набор имён реакций, из которых строится `R̃`. Это НЕ украшение: §3 говорит «let R be any
    subset of R_0», и `RN` строится из **R'**, а не из всей сети. Разница измерена в цикле 1180
    (`docs/FINDING-2035.md`): при `RN` из всей сети `Theorem 2(ii)` нарушается 27 раз на 400 сетях, при
    `RN` из `R'` — ни разу на том же материале. Прежние циклы 1176–1179 мерили эту разницу, принимая её
    за область теоремы.
    """
    chosen = None if only is None else set(only)
    rx: list = []
    for r in net["reactions"]:
        if chosen is not None and r["name"] not in chosen:
            continue
        cats = r["catalysts"] or [None]
        for i, c in enumerate(cats):
            ins = list(r["inputs"]) + ([c] if c else [])
            outs = list(r["outputs"]) + ([c] if c else [])
            name = r["name"] if not c else f'{r["name"]}#{i}'
            rx.append({"name": name, "inputs": ins, "outputs": outs, "catalysts": []})
    for f in net["food"]:
        rx.append({"name": f"in_{f}", "inputs": [], "outputs": [f], "catalysts": []})
    for x in net["molecules"]:
        rx.append({"name": f"out_{x}", "inputs": [x], "outputs": [], "catalysts": []})
    return {"molecules": list(net["molecules"]), "food": list(net["food"]), "reactions": rx}


def stoich_matrix(net: dict, molecules):
    """`S` (молекулы × реакции) и реакции, способные идти внутри `O`. `None` — нет numpy/scipy.

    Реакция «способна идти» здесь по входам, без катализа: в `RN` катализаторов уже нет (он стал
    стехиометрией), а в сырой CRS катализ — не расход молекул, поэтому на баланс он не влияет.
    """
    try:
        import numpy as np  # noqa: F401
    except ImportError:
        return None
    O = set(molecules)
    mol = list(net["molecules"])
    idx = {m: i for i, m in enumerate(mol)}
    firing = [r for r in net["reactions"] if all(m in O for m in r["inputs"])]
    S = np.zeros((len(mol), len(firing)))
    for j, r in enumerate(firing):
        for m in r["inputs"]:
            S[idx[m], j] -= 1.0
        for m in r["outputs"]:
            S[idx[m], j] += 1.0
    return S, firing


def f_generated_order(net: dict, names):
    """Линейный порядок `r_1 … r_k` из доказательства `Theorem 2(i)`: каждый реагент из `F` или продукт
    более ранней реакции. `None` — порядок не строится, то есть набор не F-generated (для CP-замкнутого
    этого быть не может, и тогда это находка, а не пропуск).
    """
    chosen = set(names)
    cur = set(net["food"])
    left = [r for r in net["reactions"] if r["name"] in chosen]
    order: list[str] = []
    while left:
        progressed = False
        for r in list(left):
            if all(m in cur for m in r["inputs"]):
                order.append(r["name"])
                cur.update(r["outputs"])
                left.remove(r)
                progressed = True
        if not progressed:
            return None
    return order


def order_passes(net: dict, names):
    """Сколько проходов жадного порядка понадобилось: 1 — тривиальный порядок, ≥ 2 — настоящая
    последовательная зависимость, `None` — порядок не строится.

    Нужен как мера СЛОЖНОСТИ материала: на 4 × 3 порядок почти всегда укладывается в один проход, и
    «свидетель сверен» звучит громче, чем есть (цикл 1182).
    """
    chosen = set(names)
    cur = set(net["food"])
    left = [r for r in net["reactions"] if r["name"] in chosen]
    passes = 0
    while left:
        passes += 1
        progressed = False
        for r in list(left):
            if all(m in cur for m in r["inputs"]):
                cur.update(r["outputs"])
                left.remove(r)
                progressed = True
        if not progressed:
            return None
    return passes


def explicit_flux(net: dict, names):
    """Явный свидетель из доказательства §3, БЕЗ решателя: `v_i = (b+1)^(c−i)`.

    Порядок столбцов — как в тексте: сначала `ρ_F`, затем расширения `r_1 … r_k`, затем `ρ_X`. Тогда
    первый ненулевой элемент в каждой строке `S` равен `+1`, и при `b` = наибольший модуль отрицательного
    элемента вектор `v_i = (b+1)^(c−i)` даёт `S·v > 0` строго. Всё целочисленно: `S` из целых, `v` из
    целых, поэтому проверка не зависит ни от решателя, ни от допуска — в отличие от линейной программы.

    Возвращает `None`, если порядок не строится; иначе `{"ok", "slack", "min_slack", "columns", "v"}`.
    """
    order = f_generated_order(net, names)
    if order is None:
        return None
    by = {r["name"]: r for r in net["reactions"]}
    O = set(net["food"])
    for n in order:
        O.update(by[n]["outputs"])
    cols: list = []
    for f in net["food"]:
        cols.append({"name": f"in_{f}", "inputs": [], "outputs": [f]})
    for n in order:
        r = by[n]
        for i, c in enumerate(r["catalysts"] or [None]):
            cols.append({"name": n if not c else f"{n}#{i}",
                         "inputs": list(r["inputs"]) + ([c] if c else []),
                         "outputs": list(r["outputs"]) + ([c] if c else [])})
    for m in sorted(O):
        cols.append({"name": f"out_{m}", "inputs": [m], "outputs": []})
    S: dict = {m: [0] * len(cols) for m in O}
    for j, c in enumerate(cols):
        for m in c["inputs"]:
            if m in S:
                S[m][j] -= 1
        for m in c["outputs"]:
            if m in S:
                S[m][j] += 1
    b = max((abs(x) for row in S.values() for x in row if x < 0), default=0)
    cn = len(cols)
    v = [(b + 1) ** (cn - i) for i in range(cn)]
    slack = {m: sum(S[m][j] * v[j] for j in range(cn)) for m in O}
    return {"order": order, "columns": [c["name"] for c in cols], "v": v, "slack": slack,
            "min_slack": min(slack.values()) if slack else 0,
            "ok": bool(slack) and all(x > 0 for x in slack.values())}


def uniform_fails(net: dict, names) -> bool:
    """Контроль пустоты: равномерный вектор `v = 1` обязан НЕ давать `S·v > 0` хотя бы на части наборов.

    Без этого «свидетель работает» ничего не значит: если бы проходил любой вектор, проверка не держала
    бы ни упорядочения, ни геометрического веса.
    """
    got = explicit_flux(net, names)
    if got is None:
        return False
    by = {r["name"]: r for r in net["reactions"]}
    O = set(net["food"])
    for n in got["order"]:
        O.update(by[n]["outputs"])
    cols = []
    for f in net["food"]:
        cols.append({"inputs": [], "outputs": [f]})
    for n in got["order"]:
        r = by[n]
        for i, c in enumerate(r["catalysts"] or [None]):
            cols.append({"inputs": list(r["inputs"]) + ([c] if c else []),
                         "outputs": list(r["outputs"]) + ([c] if c else [])})
    for m in sorted(O):
        cols.append({"inputs": [m], "outputs": []})
    for m in O:
        total = 0
        for c in cols:
            if m in c["inputs"]:
                total -= 1
            if m in c["outputs"]:
                total += 1
        if total <= 0:
            return True
    return False


def flux_margin(net: dict, molecules):
    """Максимум `t` при `v_r ≥ t`, `S·v ≥ 0`, `v_r ≤ 1` — вердикт и его ЗАПАС в одной величине.

    Запас нужен потому, что задача однородна по `λ`: если есть `v > 0` с `S·v ≥ 0`, то `λv` тоже
    решение при любом `λ > 0`, значит оптимум равен ровно 1. Любое промежуточное значение — не
    свойство системы, а шум решателя, и именно его старый код принимал за вердикт при пороге 1e-9.
    `None` — нет scipy (пропуск, а не «нет самоподдержания»).
    """
    try:
        import numpy as np
        from scipy.optimize import linprog
    except ImportError:
        return None
    got = stoich_matrix(net, molecules)
    if got is None:
        return None
    S, firing = got
    n = len(firing)
    c = np.zeros(n + 1)
    c[-1] = -1.0
    A_ub, b_ub = [], []
    for j in range(n):                      # t - v_j ≤ 0
        row = np.zeros(n + 1)
        row[j] = -1.0
        row[-1] = 1.0
        A_ub.append(row)
        b_ub.append(0.0)
    for i in range(S.shape[0]):              # -S·v ≤ 0
        row = np.zeros(n + 1)
        row[:n] = -S[i, :]
        A_ub.append(row)
        b_ub.append(0.0)
    res = linprog(c, A_ub=np.array(A_ub).reshape(-1, n + 1), b_ub=np.array(b_ub),
                  bounds=[(0, None)] * n + [(0, 1)], method="highs")
    if not res.success:
        return 0.0
    return float(res.x[-1])


def flux_self_maintaining(net: dict, molecules):
    """`∃ v: v_r > 0 для r ∈ R_O, v_r = 0 иначе, S·v ≥ 0` — дословно §2.3 (Dittrich–Speroni di Fenizio).

    Возвращает `None`, если scipy нет: тогда это пропуск, а не «самоподдерживается». Наш комбинаторный
    `organization.self_maintaining` (у каждой расходуемой молекулы есть производящая реакция) слабее:
    он не требует согласованных скоростей `S·v ≥ 0` сразу для всех реакций набора. Порог `1e-9` здесь
    исторический; свободный от параметра предикат — `flux_self_maintaining_exact`.
    """
    margin = flux_margin(net, molecules)
    return None if margin is None else bool(margin > 1e-9)


def flux_self_maintaining_exact(net: dict, molecules):
    """Тот же предикат БЕЗ свободного параметра: совместность `v_r ≥ 1`, `S·v ≥ 0`.

    Эквивалентность дословному `v_r > 0` — из однородности конуса: из `v > 0` получается `λv ≥ 1`.
    Поэтому «нет самоподдержания» здесь — это несовместность, а не «оптимум ниже допуска», и числа
    допуска в вердикте больше нет. `None` — нет scipy.
    """
    try:
        import numpy as np
        from scipy.optimize import linprog
    except ImportError:
        return None
    got = stoich_matrix(net, molecules)
    if got is None:
        return None
    S, firing = got
    n = len(firing)
    if n == 0:
        return True
    res = linprog(np.zeros(n), A_ub=-S, b_ub=np.zeros(S.shape[0]),
                  bounds=[(1.0, None)] * n, method="highs")
    return bool(res.success)


def flux_margin_census(net: dict, limit: int = 7) -> dict:
    """Запас `t` по ВСЕМ подмножествам молекул (в `RN`): сколько раз 0, сколько 1, сколько в серой зоне.

    Без счёта с ОБЕИХ сторон заявление «вердикт не зависит от допуска» пустое: если все замеры дают 1,
    расхождений не бывает тривиально, и контроль ничего не держит. Ноль здесь — это несовместность
    (молекула расходуется и не производится внутри), единица — совместность.
    """
    mol = list(net["molecules"])
    if len(mol) > limit:
        return {"zero": 0, "one": 0, "gray": 0, "skipped": f"{len(mol)} молекул > {limit}"}
    rn = expand_to_rn(net)
    zero = one = gray = 0
    for k in range(1, len(mol) + 1):
        for sub in itertools.combinations(mol, k):
            m = flux_margin(rn, sorted(sub))
            if m is None:
                return {"zero": 0, "one": 0, "gray": 0, "skipped": "scipy нет"}
            if m > 1.0 - 1e-9:
                one += 1
            elif m > 1e-9:
                gray += 1
            else:
                zero += 1
    return {"zero": zero, "one": one, "gray": gray, "skipped": ""}


def flux_organization(net: dict, molecules):
    """Организация по Диттриху: закрытость в RN и самоподдержание через потоки. `None` — нет scipy."""
    O = set(molecules)
    for r in net["reactions"]:
        if all(m in O for m in r["inputs"]) and not all(m in O for m in r["outputs"]):
            return False
    return flux_self_maintaining(net, O)


def self_flux_divergences(net: dict) -> list[list[str]]:
    """Множества молекул, где комбинаторное самоподдержание и потоковое расходятся (в сети RN)."""
    out: list[list[str]] = []
    rn = expand_to_rn(net)
    mol = list(net["molecules"])
    if len(mol) > 6:
        return out
    for k in range(1, len(mol) + 1):
        for sub in itertools.combinations(mol, k):
            comb = org.organization(rn, sorted(sub))
            flux = flux_organization(rn, sorted(sub))
            if flux is not None and comb != flux:
                out.append(sorted(sub))
    return out


def organisation_in_rn(net: dict, molecules, only=None) -> bool:
    """Организация ли `O` в `RN` (а не в сырой CRS): закрытость и самоподдержание с притоком/оттоком.

    `only` передаётся в `expand_to_rn`: `RN` из набора `R'` — то, что нужно теореме, — против `RN` из
    всей сети, на котором стояли наши замеры до 1180.
    """
    return org.organization(expand_to_rn(net, only), sorted(molecules))


def all_catalysed(net: dict) -> bool:
    """У каждой реакции есть хотя бы один катализатор? Без этого поля вердикт не говорит, попадает
    ли сеть в область Theorem 2 (её доказательство начинается с «at least one catalyst»)."""
    return all(bool(r["catalysts"]) for r in net["reactions"])


def closed_raf_strict(net: dict, names) -> bool:
    """Второе прочтение замкнутости: смотреть на ВСЕ реакции, способные идти в `supp`.

    Разница с `closed_raf` — ровно в реакциях без катализатора. Первое прочтение требует
    катализатора из `supp`, чтобы считать реакцию «катализируемой изнутри»; второе считает
    реакцию опасной, если её входы лежат в `supp` (она может идти), а выходы — нет. Второе
    совпадает с `Closed` из COT, поэтому включение при нём почти тавтологично; первое — нет, и
    именно на нём `unionNet` даёт контрпример. Держать надо оба: иначе «доказанным» окажется
    то, что следует из выбранного словаря.
    """
    names = set(names)
    if not names:
        return False
    if not org.raf(net, sorted(names))["RAF"]:
        return False
    support = closure_supp(net, names)
    for r in net["reactions"]:
        if r["name"] in names:
            continue
        if not all(m in support for m in r["inputs"]):
            continue
        if not all(m in support for m in r["outputs"]):
            return False
    return True


def enabled_in(net: dict, molecules: frozenset) -> set:
    """Реакции, включённые внутри набора молекул: все входы и все катализаторы в наборе."""
    return {r["name"] for r in net["reactions"]
            if all(m in molecules for m in r["inputs"])
            and all(m in molecules for m in r["catalysts"])}


def organisations(net: dict) -> list:
    out = []
    for k in range(1, len(net["molecules"]) + 1):
        for c in itertools.combinations(net["molecules"], k):
            if org.organization(net, list(c)):
                out.append(frozenset(c))
    return out


def theorem_class_1176(net: dict) -> bool:
    """Область, названная в цикле 1176: «катализируется ИЛИ пуста по входам». Оказалась ШИРЕ настоящей."""
    return all(bool(r["catalysts"]) or not r["inputs"] for r in net["reactions"])


def random_crs(rng, n_mol: int = 4, n_rx: int = 3, food: int = 1) -> dict:
    """Случайная CRS: маленькая, чтобы перебор подмножеств был полным, а не выборочным."""
    mols = [f"m{i}" for i in range(n_mol)]
    rx = []
    for j in range(n_rx):
        ins = rng.sample(mols, rng.choice([0, 1, 1, 2]))
        outs = rng.sample(mols, rng.choice([1, 1, 2]))
        cats = rng.sample(mols, rng.choice([0, 1, 1, 2]))
        rx.append({"name": f"r{j}", "inputs": ins, "outputs": outs, "catalysts": cats})
    return {"molecules": mols, "food": mols[:food], "reactions": rx}


def to_food(net: dict) -> dict:
    """Переносит продукты спонтанных реакций в еду — ровно то, чем класс B отличается от класса A.

    Нужен для причинной проверки: если нарушения внутри A исчезают от одного этого переноса, то причина
    названа верно (состав еды), а не просто «коррелирует с классом».
    """
    fixed = json.loads(json.dumps(net))
    extra = []
    for r in fixed["reactions"]:
        if not r["catalysts"] and not r["inputs"]:
            for m in r["outputs"]:
                if m not in fixed["food"]:
                    extra.append(m)
    fixed["food"] = sorted(set(fixed["food"]) | set(extra))
    return fixed


def random_class_search(trials: int = 400, seed: int = 20261210,
                        sizes=((4, 3, 1), (5, 4, 1), (5, 5, 2))) -> dict:
    """Попытка СЛОМАТЬ область теоремы перебором случайных CRS — на двух размерах сети.

    Считаются две области сразу: названная в цикле 1176 («пусто по входам») и исправленная («приток
    только еды»). Нарушения внутри исправленной — это заявка; нарушения внутри старой — доказательство,
    что старое название было неверным. Плюс причинная проверка: у сетей, которые выходят из B ТОЛЬКО
    из-за спонтанного источника, продукт переносится в еду (`to_food`); если нарушение от этого не
    исчезает, значит причина названа неверно, и это красное.
    """
    rng = random.Random(seed)
    out = {"trials": trials, "seed": seed,
           "sizes": [f"{a}x{b}/f{c}" for a, b, c in sizes],
           "inside_a": 0, "viol_a": 0, "inside_b": 0, "viol_b": 0,
           "spont_only": 0, "spont_viol": 0, "cured": 0, "rprime_bad": 0,
           "witness_sets": 0, "witness_bad": 0, "multi_pass": 0,
           "witness_b": [], "witness_rprime": []}
    for n_mol, n_rx, n_food in sizes:
        for _ in range(trials):
            net = random_crs(rng, n_mol, n_rx, n_food)
            res = survey(net, with_closure=False)
            if "skipped" in res:
                continue
            out["witness_sets"] += len(res["witness_sets"])
            out["witness_bad"] += len(res["witness_bad"])
            out["multi_pass"] += res["multi_pass"]
            if res["t2_rprime"]:
                out["rprime_bad"] += 1
                if len(out["witness_rprime"]) < 3:
                    out["witness_rprime"].append({"net": net, "t2": res["t2_rprime"]})
            in_a = theorem_class_1176(net)
            in_b = theorem_class(net)
            if in_a:
                out["inside_a"] += 1
                if res["t2_violations"]:
                    out["viol_a"] += 1
            if in_b:
                out["inside_b"] += 1
                if res["t2_violations"]:
                    out["viol_b"] += 1
                    if len(out["witness_b"]) < 3:
                        out["witness_b"].append({"net": net, "t2": res["t2_violations"]})
            elif in_a:
                out["spont_only"] += 1
                if res["t2_violations"]:
                    out["spont_viol"] += 1
                    if not survey(to_food(net))["t2_violations"]:
                        out["cured"] += 1
    return out


def random_crs_chem(rng, n_mol: int = 4, n_rx: int = 5, food: int = 1) -> dict:
    """Случайная CRS, ближе к химии: у КАЖДОЙ реакции ровно один катализатор и хотя бы один вход.

    `random_crs` бросает катализаторы как попало (0–2, и реакции без входов), поэтому потери замкнутости
    в нём редки: доля сетей, где вообще есть пара CP-замкнутых наборов, мала. Здесь класс уже: реакция
    оплачивается молекулой и катализируется одной молекулой — так устроены сети статей 2004/2018, и
    вопрос Strategic Review 1187 ставится прямо: частота 2.3 % — свойство явления или нашего генератора.
    """
    mols = [f"m{i}" for i in range(n_mol)]
    rx = []
    for j in range(n_rx):
        ins = rng.sample(mols, rng.choice([1, 1, 2]))
        outs = rng.sample(mols, rng.choice([1, 1, 2]))
        cats = rng.sample(mols, 1)
        rx.append({"name": f"r{j}", "inputs": ins, "outputs": outs, "catalysts": cats})
    return {"molecules": mols, "food": mols[:food], "reactions": rx}


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Доля с интервалом Уилсона (95 %): 14 из 357 — это не «3.9 %», а «3.9 % с вилкой».

    Числа без вилки читаются как точные, а на 357 наблюдениях вилка широкая; считать её кодом дешевле, чем
    спорить словами. Интервал Уилсона, а не нормальный: при малых долях нормальный вылезает за [0, 1].
    """
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / d
    half = (z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def rate_with_interval(k: int, n: int) -> str:
    """Строка для печати: «3.9 % [2.3–6.5] из 357 пар»."""
    lo, hi = wilson_interval(k, n)
    return f"{100.0 * k / n if n else 0:.1f} % [{100 * lo:.1f}–{100 * hi:.1f}] из {n} пар"


def closure_union_search(trials: int = 800, seed: int = 20261214,
                         sizes=((4, 5, 1), (5, 6, 1), (5, 7, 2)),
                         chem: bool = False, targeted: bool = False) -> dict:
    """Естественный свидетель замечания §2.2: ищем потерю замкнутости на сетях с 5–7 реакциями.

    Цикл 1186 мерил только пять готовых сетей: пар CP-замкнутых 5, потерь 0, поэтому отрицательная
    половина держалась фикстурой. Здесь вопрос ставится шире и прямо: перебор случайных CRS, где наборов
    много и применимая реакция вне набора встречается чаще. Считаются ДВЕ вещи сразу — потери
    замкнутости (замечание §2.2) и сохранение RAF при объединении (Lemma 4.1(ii)), чтобы материал говорил
    и за положительную половину.

    Для каждой потери названа ПРИЧИНА, а не только факт: какая реакция вне объединения стала применимой и
    какие именно молекулы из «чужой» половины ей это позволили. Замкнутость каждой половины по CP
    означает, что такая реакция внутри одной половины применимой не была, поэтому причина обязана лежать
    на границе — это проверяется кодом (`outside`, `uses_a`, `uses_b`), а не заявляется.
    """
    rng = random.Random(seed)
    if targeted:
        maker = targeted_crs
        sizes = ((0, 0, 0),)   # контур строится сам, sizes здесь не при чём: иначе один и тот же
                               # генератор прогонялся бы по разу на каждый размер и раздувал счёт
    else:
        maker = random_crs_chem if chem else random_crs
    out = {"trials": trials, "seed": seed, "chem": chem, "targeted": targeted,
           "sizes": [f"{a}x{b}/f{c}" for a, b, c in sizes],
           "nets": 0, "with_closed": 0, "pairs": 0, "losses": 0,
           "raf_pairs": 0, "raf_losses": 0, "cause_not_cross": [], "witnesses": [],
           "pairs_cyclic": 0, "losses_cyclic": 0, "pairs_acyclic": 0, "losses_acyclic": 0,
           "cyclic_inside": 0, "losses_inside": 0,
           "cyclic_spanning": 0, "losses_spanning": 0}
    for n_mol, n_rx, n_food in sizes:
        for _ in range(trials):
            net = targeted_crs(rng) if targeted else maker(rng, n_mol, n_rx, n_food)
            names = [r["name"] for r in net["reactions"]]
            subsets = [tuple(sorted(c)) for k in range(1, len(names) + 1)
                       for c in itertools.combinations(names, k)]
            closed = [s for s in subsets if closed_raf_cp(net, s)]
            rafs = [s for s in subsets if org.raf(net, list(s))["RAF"]]
            out["nets"] += 1
            if closed:
                out["with_closed"] += 1
            for a, b in itertools.combinations(rafs, 2):
                out["raf_pairs"] += 1
                union = tuple(sorted(set(a) | set(b)))
                if not org.raf(net, list(union))["RAF"]:
                    out["raf_losses"] += 1
            for a, b in itertools.combinations(closed, 2):
                out["pairs"] += 1
                union = tuple(sorted(set(a) | set(b)))
                nodes = molecule_cycle_nodes(net, union)
                Oa_c, Ob_c = O_of(net, a), O_of(net, b)
                inside = bool(nodes) and (nodes <= (Oa_c - Ob_c) or nodes <= (Ob_c - Oa_c))
                kind = "cyclic_inside" if inside else ("cyclic_spanning" if nodes else "acyclic")
                out["pairs_cyclic" if nodes else "pairs_acyclic"] += 1
                if nodes:
                    out["cyclic_inside" if inside else "cyclic_spanning"] += 1
                if closed_raf_cp(net, union):
                    continue
                out["losses"] += 1
                out["losses_cyclic" if nodes else "losses_acyclic"] += 1
                if nodes:
                    out["losses_inside" if inside else "losses_spanning"] += 1
                # Причина: реакции вне объединения, которые стали применимыми в O(union), и молекулы,
                # взятые из разных половин.
                O = O_of(net, union)
                Oa, Ob = O_of(net, a), O_of(net, b)
                outside = [r for r in net["reactions"]
                           if r["name"] not in union
                           and all(m in O for m in r["inputs"])
                           and (not r["catalysts"] or any(c in O for c in r["catalysts"]))]
                cross = []
                for r in outside:
                    used = set(r["inputs"]) | set(r["catalysts"])
                    uses_a = sorted(used & (Oa - Ob))
                    uses_b = sorted(used & (Ob - Oa))
                    cross.append({"reaction": r["name"], "inputs": r["inputs"],
                                  "catalysts": r["catalysts"],
                                  "from_a_only": uses_a, "from_b_only": uses_b})
                if not any(c["from_a_only"] and c["from_b_only"] for c in cross):
                    out["cause_not_cross"].append({"a": list(a), "b": list(b), "outside": cross})
                if len(out["witnesses"]) < 3:
                    out["witnesses"].append({"a": list(a), "b": list(b), "union": list(union),
                                             "O": sorted(O), "outside": cross})
    return out


def molecule_cycle_nodes(net: dict, names) -> frozenset | None:
    """Молекулы, лежащие НА цикле в наборе реакций, или `None`, если цикла нет.

    `molecule_cycle` отвечает «да/нет», а для вопроса «где именно проходит контур» нужен состав:
    цикл может лежать целиком в одной половине объединения или пересекать границу. Это разные вещи,
    и мерить их одним словом — значит потерять различие.
    """
    chosen = set(names)
    edges: dict = {}
    for r in net["reactions"]:
        if r["name"] not in chosen:
            continue
        for a in r["inputs"]:
            for b in r["outputs"]:
                if a != b:
                    edges.setdefault(a, set()).add(b)
    best: set = set()

    def walk(start, node, seen):
        nonlocal best
        for nxt in edges.get(node, ()):
            if nxt == start:
                best |= set(seen)
                return
            if nxt not in seen:
                walk(start, nxt, seen + [nxt])

    for m in edges:
        walk(m, m, [m])
    return frozenset(best) if best else None


def molecule_cycle(net: dict, names) -> bool:
    """Есть ли в наборе `R'` цикл по молекулам: `m → m'`, если реакция набора тратит `m` и производит `m'`.

    Нужен как мера того, что материал НЕ вырожден: на случайных малых сетях цикл встречается редко, а спор
    идёт как раз о контурах (`docs/FINDING-2036.md` §5).
    """
    chosen = set(names)
    edges: dict = {}
    for r in net["reactions"]:
        if r["name"] not in chosen:
            continue
        for a in r["inputs"]:
            for b in r["outputs"]:
                if a != b:
                    edges.setdefault(a, set()).add(b)
    mols = set(edges) | {b for row in edges.values() for b in row}
    colour: dict = {}

    def dfs(u) -> bool:
        colour[u] = 1
        for v in edges.get(u, ()):
            if colour.get(v, 0) == 1:
                return True
            if colour.get(v, 0) == 0 and dfs(v):
                return True
        colour[u] = 2
        return False

    return any(colour.get(m, 0) == 0 and dfs(m) for m in mols)


def targeted_crs(rng) -> dict:
    """Целевая сеть: СНАЧАЛА контур `m1 → m2 → m3 → m1`, потом катализаторы и две лишние реакции.

    Случайный генератор контуры почти не даёт, поэтому «свидетель сверен» проверялся на вырожденном
    материале (`docs/FINDING-2036.md` §4). Здесь контур есть по построению, и вопрос — выдержит ли на нём
    конструкция из доказательства.
    """
    mols = ["m0", "m1", "m2", "m3", "m4"]
    rx = []
    for i in range(3):
        a, b = mols[1 + i], mols[1 + (i + 1) % 3]
        rx.append({"name": "c%d" % i, "inputs": [a], "outputs": [b],
                   "catalysts": rng.sample(mols, rng.choice([1, 1, 2]))})
    for j in range(2):
        rx.append({"name": "r%d" % j,
                   "inputs": rng.sample(mols, rng.choice([0, 1, 2])),
                   "outputs": rng.sample(mols, rng.choice([1, 2])),
                   "catalysts": rng.sample(mols, rng.choice([0, 1, 1, 2]))})
    return {"molecules": mols, "food": ["m0"], "reactions": rx}


def targeted_crs_len(rng, length: int = 3, strict: bool = False) -> dict:
    """Целевая сеть с контуром ЗАДАННОЙ длины: `m1 → m2 → … → m_len → m1`.

    `targeted_crs` строит контур длины 3. Вопрос цикла 1192: «контур защищает замкнутость» — это свойство
    контура вообще или именно треугольника? Длины 4–8 проверяются тем же способом.

    `strict=True` убирает ПОВТОРЫ внутри реакции: входы и выходы не пересекаются, катализатор не входит во
    входы (не расходуется). Это и есть проверка гипотезы «защита держится на петлях вида `a → a` или на
    саморасходуемом катализаторе», а не на самом контуре: при `strict=True` таких петель нет по построению.
    Свободный режим не меняется — иначе числа циклов 1191–1192 перестали бы воспроизводиться.
    """
    length = max(3, min(8, length))
    mols = (["m0"] + [f"m{i}" for i in range(1, length + 1)]
            + [f"e{i}" for i in range(1, max(1, length - 2))])
    rx = []
    for i in range(length):
        a = f"m{1 + i}"
        b = f"m{1 + (i + 1) % length}"
        pool = [m for m in mols if m != a] if strict else mols
        rx.append({"name": f"c{i}", "inputs": [a], "outputs": [b],
                   "catalysts": rng.sample(pool, rng.choice([1, 1, 2]))})
    for j in range(2):
        for _ in range(60):
            ins = rng.sample(mols, rng.choice([0, 1, 2]))
            outs = rng.sample(mols, rng.choice([1, 2]))
            cats = rng.sample(mols, rng.choice([0, 1, 1, 2]))
            if not strict:
                break
            if set(ins) & set(outs):
                continue
            if set(cats) & set(ins):
                continue
            break
        rx.append({"name": f"r{j}", "inputs": ins, "outputs": outs, "catalysts": cats})
    return {"molecules": mols, "food": ["m0"], "reactions": rx}


def cycle_search(trials: int = 300, seed: int = 20261213) -> dict:
    """Тот же вопрос, что в `random_class_search`, но на материале с контуром ПО ПОСТРОЕНИЮ.

    Считается главное: сколько CP-замкнутых наборов содержат цикл по молекулам и держится ли на них
    свидетель из доказательства. `cyclic == 0` — красное: значит проверка снова вырождена.
    """
    rng = random.Random(seed)
    out = {"trials": trials, "seed": seed, "cp": 0, "cyclic": 0,
           "rprime_bad": 0, "witness_sets": 0, "witness_bad": 0}
    for _ in range(trials):
        net = targeted_crs(rng)
        res = survey(net)
        if "skipped" in res:
            continue
        out["cp"] += len(res["closed_cp"])
        out["cyclic"] += sum(1 for sub in res["closed_cp"] if molecule_cycle(net, sub))
        out["rprime_bad"] += len(res["t2_rprime"])
        out["witness_sets"] += len(res["witness_sets"])
        out["witness_bad"] += len(res["witness_bad"])
    return out


def closure_union_stratified(trials: int = 1500, seed: int = 20261216,
                             sizes=((4, 5, 1), (5, 5, 2), (5, 6, 1)),
                             mt_floor: int = 10000) -> dict:
    """Сравнение классов при ОДИНАКОВЫХ размерах: сначала стратификация, потом пул.

    Цикл 1189 сравнивал частоты на разных наборах размеров (4×5, 5×6, 5×7 против 5 реакций с контуром) —
    такое сравнение не отличает «класс сетей» от «размер сети». Здесь оба класса идут по одному и тому же
    списку размеров и одному seed, поэтому различие можно приписать классу.

    Пул считается по парам, а не по сетям: доля потерь — это losses / pairs, и складывать надо числители и
    знаменатели. Пул честен только как взвешивание по объёму: если бы эффект класса менял знак между
    размерами, его нельзя было бы складывать — поэтому печатается и разбивка по размерам.
    """
    out = {"trials": trials, "seed": seed, "sizes": [f"{a}x{b}/f{c}" for a, b, c in sizes],
           "per_size": [], "uniform": {"losses": 0, "pairs": 0, "raf_pairs": 0, "raf_losses": 0},
           "chem": {"losses": 0, "pairs": 0, "raf_pairs": 0, "raf_losses": 0},
           "targeted": None, "not_cross": 0}
    for size in sizes:
        row = {"size": f"{size[0]}x{size[1]}/f{size[2]}"}
        for tag, kw in (("uniform", {}), ("chem", {"chem": True})):
            r = closure_union_search(trials=trials, seed=seed, sizes=(size,), **kw)
            row[tag] = {"losses": r["losses"], "pairs": r["pairs"],
                        "rate": rate_with_interval(r["losses"], r["pairs"])}
            out[tag]["losses"] += r["losses"]
            out[tag]["pairs"] += r["pairs"]
            out[tag]["raf_pairs"] += r["raf_pairs"]
            out[tag]["raf_losses"] += r["raf_losses"]
            out["not_cross"] += len(r["cause_not_cross"])
        out["per_size"].append(row)
    mt = max(trials, mt_floor)
    match = closure_union_search(trials=mt, seed=seed, sizes=((5, 5, 1),))
    out["uniform_at_targeted_size"] = {"size": "5x5/f1", "trials": mt, "losses": match["losses"],
                                       "pairs": match["pairs"],
                                       "rate": rate_with_interval(match["losses"], match["pairs"]),
                                       "pairs_cyclic": match["pairs_cyclic"],
                                       "losses_cyclic": match["losses_cyclic"],
                                       "pairs_acyclic": match["pairs_acyclic"],
                                       "losses_acyclic": match["losses_acyclic"]}
    tgt = closure_union_search(trials=mt, seed=seed, targeted=True)
    out["targeted"] = {"trials": mt, "losses": tgt["losses"], "pairs": tgt["pairs"],
                       "pairs_cyclic": tgt["pairs_cyclic"], "losses_cyclic": tgt["losses_cyclic"],
                       "pairs_acyclic": tgt["pairs_acyclic"], "losses_acyclic": tgt["losses_acyclic"],
                       "rate": rate_with_interval(tgt["losses"], tgt["pairs"]),
                       "raf_pairs": tgt["raf_pairs"], "raf_losses": tgt["raf_losses"]}
    out["not_cross"] += len(tgt["cause_not_cross"])
    return out


def closure_union_long_contours(trials: int = 2000, seed: int = 20261218,
                                lengths=(6, 8)) -> dict:
    """Держится ли защита на длинах 6–8 и без петель внутри реакций?

    Два вопроса Strategic Review 1192 в одном замере: (1) контур длиннее пяти; (2) не даёт ли защиту
    повтор молекулы внутри реакции (`a → a`, катализатор, который сам расходуется). Второй режим
    (`strict=True`) убирает такие повторы по построению, поэтому если защита сохраняется и там — повторы
    не причина.
    """
    out = {"trials": trials, "seed": seed, "lengths": list(lengths), "rows": [],
           "cyclic": 0, "cyclic_losses": 0, "acyclic": 0, "acyclic_losses": 0,
           "pairs": 0, "losses": 0}
    for strict in (False, True):
        for length in lengths:
            rng = random.Random(seed)
            row = {"length": length, "strict": strict, "pairs": 0, "losses": 0,
                   "cyclic": 0, "cyclic_losses": 0, "acyclic": 0, "acyclic_losses": 0}
            for _ in range(trials):
                net = targeted_crs_len(rng, length, strict=strict)
                names = [r["name"] for r in net["reactions"]]
                subsets = [tuple(sorted(c)) for k in range(1, len(names) + 1)
                           for c in itertools.combinations(names, k)]
                closed = [s for s in subsets if closed_raf_cp(net, s)]
                for a, b in itertools.combinations(closed, 2):
                    row["pairs"] += 1
                    union = tuple(sorted(set(a) | set(b)))
                    nodes = molecule_cycle_nodes(net, union)
                    lost = not closed_raf_cp(net, union)
                    if nodes:
                        row["cyclic"] += 1
                        row["cyclic_losses"] += 1 if lost else 0
                    else:
                        row["acyclic"] += 1
                        row["acyclic_losses"] += 1 if lost else 0
                    if lost:
                        row["losses"] += 1
            out["rows"].append(row)
            for key in ("pairs", "losses", "cyclic", "cyclic_losses", "acyclic", "acyclic_losses"):
                out[key] += row[key]
    return out


def closure_union_cycle_lengths(trials: int = 4000, seed: int = 20261217,
                                lengths=(3, 4, 5)) -> dict:
    """«Контур защищает замкнутость» — свойство контура вообще или именно треугольника?

    Цикл 1191 показал, что потери замкнутости живут в объединениях БЕЗ молекулярного контура, но контур там
    был длины 3 (так строит `targeted_crs`). Здесь `targeted_crs_len` строит контуры длиной 3, 4 и 5, и тот же
    счёт делит пары на три класса: цикл внутри одной половины, цикл через границу половин, цикла нет.

    Различать «внутри» и «через границу» нужно потому, что защита может объясняться замкнутостью каждой
    половины по отдельности: если цикл лежит внутри, он ничего нового не открывает. Если же защита держится и
    для циклов через границу, объяснение другое — сам круговорот молекул.
    """
    out = {"trials": trials, "seed": seed, "lengths": list(lengths), "per_length": [],
           "pairs": 0, "losses": 0,
           "cyclic_pairs": 0, "cyclic_losses": 0,
           "inside": 0, "inside_losses": 0,
           "spanning": 0, "spanning_losses": 0,
           "acyclic": 0, "acyclic_losses": 0}
    for length in lengths:
        rng = random.Random(seed)
        row = {"length": length, "nets": trials, "pairs": 0, "losses": 0,
               "cyclic": 0, "cyclic_losses": 0, "acyclic": 0, "acyclic_losses": 0,
               "inside": 0, "inside_losses": 0, "spanning": 0, "spanning_losses": 0}
        for _ in range(trials):
            net = targeted_crs_len(rng, length)
            names = [r["name"] for r in net["reactions"]]
            subsets = [tuple(sorted(c)) for k in range(1, len(names) + 1)
                       for c in itertools.combinations(names, k)]
            closed = [s for s in subsets if closed_raf_cp(net, s)]
            for a, b in itertools.combinations(closed, 2):
                row["pairs"] += 1
                union = tuple(sorted(set(a) | set(b)))
                nodes = molecule_cycle_nodes(net, union)
                Oa, Ob = O_of(net, a), O_of(net, b)
                inside = bool(nodes) and (nodes <= (Oa - Ob) or nodes <= (Ob - Oa))
                lost = not closed_raf_cp(net, union)
                if nodes:
                    row["cyclic"] += 1
                    row["inside" if inside else "spanning"] += 1
                else:
                    row["acyclic"] += 1
                if lost:
                    row["losses"] += 1
                    if nodes:
                        row["cyclic_losses"] += 1
                        row["inside_losses" if inside else "spanning_losses"] += 1
                    else:
                        row["acyclic_losses"] += 1
        out["per_length"].append(row)
        for key in ("pairs", "losses", "cyclic_pairs", "cyclic_losses", "inside", "inside_losses",
                    "spanning", "spanning_losses", "acyclic", "acyclic_losses"):
            src = {"cyclic_pairs": "cyclic"}.get(key, key)
            out[key] += row[src]
    return out


def closure_properties(net: dict, subsets=None, rafs=None, closed_cp=None) -> dict:
    """Три утверждения статьи, которые меряются тем же перебором подмножеств.

    `1` — Theorem 2(i), 2018: если `R'` — RAF, то его носитель `O(R')` самоподдерживается в `RN(R')`.
    `2` — Lemma 4.1(ii), 2004: объединение двух RAF снова RAF.
    `3` — замечание §2.2, 2018: объединение двух ЗАМКНУТЫХ RAF замкнутым быть не обязано.

    Нового инструмента не нужно: RAF-предикат, CP-замкнутость и самоподдержание уже написаны.
    Разделены они нарочно: (2) — положительное утверждение, (3) — отрицательное. Мерить только (2)
    значит объявить «замкнутость сохраняется объединением» там, где её теряют.

    Вырожденность названа числами: `raf` и `closed_cp` показывают, было ли что объединять, а
    `t2_pairs`/`t3_pairs` — сколько пар реально проверено. Ноль пар — не «подтверждено».
    """
    names = [r["name"] for r in net["reactions"]]
    if len(names) > MAX_REACTIONS:
        return {"skipped": f"{len(names)} реакций > {MAX_REACTIONS}: перебор не идёт"}
    if subsets is None:
        subsets = [tuple(sorted(c)) for k in range(1, len(names) + 1)
                   for c in itertools.combinations(names, k)]
    if rafs is None:
        rafs = [s for s in subsets if org.raf(net, list(s))["RAF"]]
    if closed_cp is None:
        closed_cp = [s for s in subsets if closed_raf_cp(net, s)]

    # (1) носитель RAF самоподдерживается в RN, построенном ИЗ ЭТОГО R' (§3).
    t1_bad = []
    for s in rafs:
        produced = O_of(net, s)
        rn = expand_to_rn(net, only=list(s))
        if not org.self_maintaining(rn, produced):
            t1_bad.append({"raf": list(s), "O": sorted(produced)})

    # (2) объединение двух RAF — RAF.
    t2_pairs = 0
    t2_bad = []
    for a, b in itertools.combinations(rafs, 2):
        t2_pairs += 1
        union = tuple(sorted(set(a) | set(b)))
        if not org.raf(net, list(union))["RAF"]:
            t2_bad.append({"a": list(a), "b": list(b), "union": list(union)})

    # (3) объединение двух CP-замкнутых RAF — не обязано быть CP-замкнутым.
    t3_pairs = 0
    t3_bad = []
    for a, b in itertools.combinations(closed_cp, 2):
        t3_pairs += 1
        union = tuple(sorted(set(a) | set(b)))
        if not closed_raf_cp(net, union):
            t3_bad.append({"a": list(a), "b": list(b), "union": list(union)})

    return {"raf": len(rafs), "closed_cp": len(closed_cp),
            "t1_violations": t1_bad,
            "t2_pairs": t2_pairs, "t2_violations": t2_bad,
            "t3_pairs": t3_pairs, "t3_violations": t3_bad,
            "t3_witness": (t3_bad[0] if t3_bad else None)}


def survey(net: dict, with_closure: bool = True) -> dict:
    """Перебор: все замкнутые RAF, все организации, нарушения F1 и свидетели F2.

    `with_closure=False` выключает `closure_properties`: перебору случайных классов (1200 сетей на размер)
    он не нужен, а стоит столько же, сколько весь перебор подмножеств, — то есть удваивал время гейта.
    """
    names = [r["name"] for r in net["reactions"]]
    if len(names) > MAX_REACTIONS:
        return {"skipped": f"{len(names)} реакций > {MAX_REACTIONS}: перебор не идёт"}
    closed = []
    for k in range(1, len(names) + 1):
        for subset in itertools.combinations(names, k):
            if closed_raf(net, subset):
                closed.append(tuple(sorted(subset)))
    orgs = organisations(net)
    violations = []
    for subset in closed:
        support = closure_supp(net, subset)
        if not org.organization(net, sorted(support)):
            violations.append({"raf": list(subset), "supp": sorted(support)})
    closed_strict = []
    for k in range(1, len(names) + 1):
        for subset in itertools.combinations(names, k):
            if closed_raf_strict(net, subset):
                closed_strict.append(tuple(sorted(subset)))
    strict_violations = []
    for subset in closed_strict:
        support = closure_supp(net, subset)
        if not org.organization(net, sorted(support)):
            strict_violations.append({"raf": list(subset), "supp": sorted(support)})
    closed_source = []
    for k in range(1, len(names) + 1):
        for subset in itertools.combinations(names, k):
            if closed_raf_source(net, subset):
                closed_source.append(tuple(sorted(subset)))
    source_violations = []
    for subset in closed_source:
        part = participants(net, subset)
        if not org.organization(net, sorted(part)):
            source_violations.append({"raf": list(subset), "supp": sorted(part)})
    closed_cp = []
    for k in range(1, len(names) + 1):
        for subset in itertools.combinations(names, k):
            if closed_raf_cp(net, subset):
                closed_cp.append(tuple(sorted(subset)))
    cp_violations = []
    t2_violations = []
    t2_rprime: list = []
    witness_sets: list = []
    witness_bad: list = []
    multi_pass = 0
    flux_violations = []
    flux_skip = False
    flux_margins: list[float] = []
    flux_disagreements: list[dict] = []
    rn = expand_to_rn(net)
    for subset in closed_cp:
        produced = O_of(net, subset)
        if not org.organization(net, sorted(produced)):
            cp_violations.append({"raf": list(subset), "O": sorted(produced)})
        if not organisation_in_rn(net, produced):
            t2_violations.append({"raf": list(subset), "O": sorted(produced)})
        if not organisation_in_rn(net, produced, only=subset):
            t2_rprime.append({"raf": list(subset), "O": sorted(produced)})
        if (order_passes(net, subset) or 0) > 1:
            multi_pass += 1
        # Свидетель из доказательства §3 против решателя: v_i = (b+1)^(c−i) при S·v > 0.
        wit = explicit_flux(net, subset)
        lp = flux_self_maintaining(expand_to_rn(net, subset), sorted(produced))
        if wit is None:
            witness_bad.append({"raf": list(subset), "why": "порядок r_1…r_k не строится"})
        else:
            witness_sets.append(list(subset))
            if not wit["ok"]:
                witness_bad.append({"raf": list(subset),
                                    "why": f"свидетель не даёт S·v>0: min_slack={wit['min_slack']}"})
            elif lp is False:
                witness_bad.append({"raf": list(subset), "why": "свидетель есть, LP говорит нет"})
        flux_verdict = flux_organization(rn, produced)
        margin = flux_margin(rn, produced)
        exact = flux_self_maintaining_exact(rn, produced)
        if flux_verdict is None or margin is None or exact is None:
            flux_skip = True
            continue
        flux_margins.append(margin)
        if not flux_verdict:
            flux_violations.append({"raf": list(subset), "O": sorted(produced)})
        # Порог не должен решать: сравниваем три исторических допуска с предикатом без параметра.
        by_threshold = {f"{thr:g}": bool(margin > thr) for thr in (1e-6, 1e-9, 1e-12)}
        if len(set(by_threshold.values()) | {exact}) > 1:
            flux_disagreements.append({"raf": list(subset), "O": sorted(produced),
                                       "margin": margin, "exact": exact,
                                       "by_threshold": by_threshold})
    # Серая зона: запас строго между 0 и 1. Математически невозможен (конус однороден), поэтому любое
    # такое значение — шум решателя, и держать его в базе надо числом, а не словами «примерно ноль».
    flux_gray = [m for m in flux_margins if 1e-9 < m < 1.0 - 1e-9]
    census = flux_margin_census(net)
    in_class = theorem_class(net)
    converse = []
    for o in orgs:
        enabled = enabled_in(net, o)
        if not closed_raf(net, enabled):
            converse.append({"organization": sorted(o), "enabled": sorted(enabled)})
    return {"closed_rafs": closed, "closed_strict": closed_strict,
            "closed_source": closed_source, "source_violations": source_violations,
            "closed_cp": closed_cp, "cp_violations": cp_violations,
            "t2_violations": t2_violations,
            "t2_rprime": t2_rprime,
            "witness_sets": witness_sets,
            "witness_bad": witness_bad,
            "multi_pass": multi_pass,
            "theorem_class": in_class,
            "t2_inside_class": (t2_violations if in_class else []),
            "t2_outside_class": ([] if in_class else t2_violations),
            "spontaneous_nonfood": spontaneous_nonfood(net),
            "flux_violations": flux_violations,
            "flux_skip": flux_skip,
            "flux_gray": flux_gray,
            "flux_disagreements": flux_disagreements,
            "flux_census": census,
            "flux_margin_range": ([min(flux_margins), max(flux_margins)] if flux_margins else []),
            "self_flux_divergences": self_flux_divergences(net),
            "uncatalysed_with_inputs": uncatalysed_with_inputs(net),
            "catalysed_all": all_catalysed(net),
            "organisations": [sorted(o) for o in orgs],
            "violations": violations, "strict_violations": strict_violations,
            "converse": converse,
            "flow_reactions": [r["name"] for r in net["reactions"] if not r["inputs"]],
            "closure": (closure_properties(net, closed_cp=closed_cp) if with_closure else None)}


# ------------------------------------------------------------------ selftest ---

FLOW = {
    "molecules": ["food", "a"],
    "food": ["food"],
    "reactions": [
        {"name": "in", "inputs": [], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "out", "inputs": ["a"], "outputs": [], "catalysts": ["a"]},
    ],
}

#: Организация {a} существует, но её включённые реакции не RAF: катализатор `x` не из `supp`.
CONVERSE = {
    "molecules": ["food", "a", "x"],
    "food": ["food"],
    "reactions": [
        {"name": "in", "inputs": [], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "out", "inputs": ["a"], "outputs": [], "catalysts": ["a"]},
        {"name": "in_x", "inputs": [], "outputs": ["a"], "catalysts": ["x"]},
    ],
}


#: Различающая фикстура: катализатор-еда, не участвующая в реакциях набора.
#: Нужна потому, что на нашем материале (5 сетей) вердикты §3 и замыкания совпадают, и подмена
#: `raf_source` на `raf` проходит незаметно (нашёл sceptic, цикл 1172).
#:   r1: ∅ → a, катализатор a  — участники {a}, замыкание {f, a}
#:   r2: ∅ → z, катализатор f  — «опасная» только для замыкания: f ∈ F(R), но f ∉ участников
#:   r3: ∅ → b, катализатор f  — RAF только в прочтении замыкания (§3 его отвергает: f ∉ {b})
DISCRIMINATOR = {
    "molecules": ["f", "a", "b", "z"],
    "food": ["f"],
    "reactions": [
        {"name": "r1", "inputs": [], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "r2", "inputs": [], "outputs": ["z"], "catalysts": ["f"]},
        {"name": "r3", "inputs": [], "outputs": ["b"], "catalysts": ["f"]},
    ],
}

#: Различающая фикстура для замечания §2.2 (2018): объединение двух ЗАМКНУТЫХ RAF замкнутым быть не
#: обязано. `r1: f → a` (катализатор `a`) и `r2: f → b` (катализатор `b`) замкнуты по CP КАЖДАЯ:
#: `O = {f, a}` и `O = {f, b}`, и никакая реакция вне набора в них не включается. В объединении
#: `O = {f, a, b}`, и `r3: a + b → c` (катализатор `a`) становится применимой — она в набор не входит,
#: значит объединение уже не замкнуто. Это ровно то различение, которого на пяти измеренных сетях НЕТ
#: (пар 5, теряют замкнутость 0), поэтому держится оно фикстурой, а не материалом: иначе проверка (3)
#: была бы украшением отрицательного утверждения.
CP_UNION = {
    "molecules": ["f", "a", "b", "c"],
    "food": ["f"],
    "reactions": [
        {"name": "r1", "inputs": ["f"], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "r2", "inputs": ["f"], "outputs": ["b"], "catalysts": ["b"]},
        {"name": "r3", "inputs": ["a", "b"], "outputs": ["c"], "catalysts": ["a"]},
    ],
}


BASELINE = ROOT / "lab/closed-raf-baseline.json"


def cro_self_cycle_net() -> dict:
    """Фикстура S18: чистый контур `m1 → m2 → m3 → m1` без катализа и без лишнего."""
    return {"molecules": ["m0", "m1", "m2", "m3"], "food": ["m0"], "reactions": [
        {"name": "c0", "inputs": ["m1"], "outputs": ["m2"], "catalysts": []},
        {"name": "c1", "inputs": ["m2"], "outputs": ["m3"], "catalysts": []},
        {"name": "c2", "inputs": ["m3"], "outputs": ["m1"], "catalysts": []},
    ]}

#: Пример САМИХ АВТОРОВ (Hordijk & Steel 2004, PDF стр. 2–3, `papers/hordijk04-raf-sets.pdf`):
#: `X = {a..g}`, `R = {r1..r4}`, `C = {(d,r1), (a,r2), (f,r4)}`, `F = {a,b}`; в тексте сказано, что
#: `R0 = {r1,r2}` — RAF. Материал независимый: он не наш и не подогнан под наш предикат. На нём видно,
#: что носитель RAF-набора {a,b,c,d} НЕ организация, и причина ровно та, что на `unionNet`: реакция без
#: катализатора со входами (`r3: c+d → e+f`) — то есть граница области Theorem 2 проходит по примеру
#: из статьи, а не по нашему углу.
PAPER_S3 = {
    "molecules": ["a", "b", "c", "d", "e", "f", "g"],
    "food": ["a", "b"],
    "reactions": [
        {"name": "r1", "inputs": ["a", "b"], "outputs": ["d", "c"], "catalysts": ["d"]},
        {"name": "r2", "inputs": ["b", "c"], "outputs": ["a", "d"], "catalysts": ["a"]},
        {"name": "r3", "inputs": ["c", "d"], "outputs": ["e", "f"], "catalysts": []},
        {"name": "r4", "inputs": ["a", "e"], "outputs": ["f", "g"], "catalysts": ["f"]},
    ],
}

#: Сеть, где потоки сходятся (приток `∅→f` покрывает расход): запас `t` обязан быть 1, а не «< допуска».
GROWTH = {
    "molecules": ["f", "a"],
    "food": ["f"],
    "reactions": [
        {"name": "s1", "inputs": [], "outputs": ["f"], "catalysts": []},
        {"name": "s2", "inputs": ["f"], "outputs": ["a"], "catalysts": []},
        {"name": "s3", "inputs": ["a"], "outputs": ["f"], "catalysts": []},
    ],
}


def counts_from(res: dict) -> dict:
    """Числа из уже посчитанного survey: единый источник для found, базы и аудита кэша (Q-113)."""
    if "skipped" in res:
        return {"skipped": res["skipped"]}
    return {"closed_raf": len(res["closed_rafs"]), "closed_strict": len(res["closed_strict"]),
            "closed_cp": len(res["closed_cp"]), "cp_violations": len(res["cp_violations"]),
            "t2_violations": len(res["t2_violations"]),
            "t2_rprime": len(res["t2_rprime"]),
            "witness_sets": len(res["witness_sets"]),
            "witness_bad": len(res["witness_bad"]),
            "flux_violations": len(res["flux_violations"]),
            "flux_gray": len(res["flux_gray"]),
            "flux_disagreements": len(res["flux_disagreements"]),
            "t2_inside_class": len(res["t2_inside_class"]),
            "spontaneous_nonfood": len(res["spontaneous_nonfood"]),
            "flux_zero": res["flux_census"]["zero"],
            "flux_one": res["flux_census"]["one"],
            "self_flux_divergences": len(res["self_flux_divergences"]),
            "closed_source": len(res["closed_source"]),
            "violations": len(res["violations"]),
            "source_violations": len(res["source_violations"]),
            "closure_raf": res["closure"]["raf"],
            "closure_t1": len(res["closure"]["t1_violations"]),
            "closure_t2_pairs": res["closure"]["t2_pairs"],
            "closure_t2_bad": len(res["closure"]["t2_violations"]),
            "closure_cp": res["closure"]["closed_cp"],
            "closure_t3_pairs": res["closure"]["t3_pairs"],
            "closure_t3_bad": len(res["closure"]["t3_violations"])}


def counts(net: dict) -> dict:
    """Числа, которые прибор печатает: их держит база, иначе мутация меняет их молча."""
    return counts_from(survey(net))


def judge_baseline(found: dict, base: dict) -> list[str]:
    """Храповик в обе стороны: меньше базы — база врёт, больше — появилось новое место."""
    errors: list[str] = []
    if not base:
        return ["база чисел пуста — сравнивать не с чем (запусти --write-baseline)"]
    for name, got in found.items():
        want = base.get(name)
        if want is None:
            errors.append(f"{name}: сети нет в базе чисел — обнови базу осознанно")
            continue
        if want == got:
            continue
        diff = {k: (want.get(k), got.get(k)) for k in set(want) | set(got) if want.get(k) != got.get(k)}
        errors.append(f"{name}: числа разошлись с базой {diff}")
    for name in base:
        if name not in found:
            errors.append(f"{name}: база знает сеть, которой больше нет — база отстала")
    return errors


def selftest() -> list[str]:
    problems: list[str] = []

    # S1: набор из organization.py — замкнутая RAF, и его носитель есть организация (как у Lean).
    rafset = ["raf1", "raf2", "raf3"]
    if not closed_raf(org.RAFNET, rafset):
        problems.append("S1: {raf1,raf2,raf3} на RAFNET не признан замкнутой RAF")
    support = closure_supp(org.RAFNET, rafset)
    if not org.organization(org.RAFNET, sorted(support)):
        problems.append(f"S1b: носитель {sorted(support)} не организация — формализмы разошлись")
    # S1c NEGATIVE: пустой набор — не замкнутая RAF (иначе предикат тривиально истинен).
    if closed_raf(org.RAFNET, []):
        problems.append("S1c NEGATIVE: пустой набор признан замкнутой RAF")

    # S2 NEGATIVE: добавляем реакцию, катализируемую изнутри и выводящую наружу — замкнутость падает.
    leak = json.loads(json.dumps(org.RAFNET))
    leak["molecules"].append("c")
    leak["reactions"].append({"name": "leak", "inputs": [], "outputs": ["c"], "catalysts": ["a"]})
    if closed_raf(leak, rafset):
        problems.append("S2 NEGATIVE: реакция, выводящая молекулу наружу, не сняла замкнутость — "
                        "проверка замкнутости пустая")

    # S3: на потоковой сети организация есть, и обратное ищем перебором, а не глазами.
    res = survey(FLOW)
    if not res["closed_rafs"]:
        problems.append(f"S3: на потоковой сети не нашлось ни одной замкнутой RAF: {res}")
    if res["violations"]:
        problems.append(f"S3b: включение нарушено на потоковой сети: {res['violations']}")

    # S5: контрпример `unionNet` — то, ради чего прибор написан. Первое прочтение даёт
    # нарушение, второе нет; если оба согласны, спор о прочтении пропал и прибор ослеп.
    uni = survey(org.UNIONNET)
    if not uni["violations"]:
        problems.append("S5: на unionNet первое прочтение не дало контрпримера — "
                        "прибор перестал различать прочтения")
    if uni["strict_violations"]:
        problems.append(f"S5b: второе прочтение нарушило включение на unionNet: "
                        f"{uni['strict_violations']} — тут расходятся уже наши формализмы")

    # S6: под прочтением первоисточника (участники, а не замыкание) контрпример обязан выжить:
    # если он пропал, значит спор шёл не о §3, а о нашем имени `supp` — это надо знать.
    if not uni.get("source_violations"):
        problems.append("S6: под прочтением §3 на unionNet контрпример пропал — "
                        "вывод цикла 1168 держится не на том, на чём думали")
    if survey(org.RAFNET).get("source_violations"):
        problems.append("S6b: под прочтением §3 включение нарушено уже на rafNet — "
                        "тогда F1 не о unionNet, а об определении")

    # S7: §3-ветка обязана отличаться от прочтения с замыканием. Без этой фикстуры подмена
    # `raf_source` на `raf` не меняла ни строки вывода (урок sceptic, цикл 1172).
    if not closed_raf_source(DISCRIMINATOR, ["r1"]):
        problems.append("S7: на различающей фикстуре {r1} не признан замкнутой RAF по §3")
    if closed_raf(DISCRIMINATOR, ["r1"]):
        problems.append("S7b: на различающей фикстуре прочтения замкнутости совпали — "
                        "прибор не различает §3 и замыкание")
    if closed_raf_source(DISCRIMINATOR, ["r3"]):
        problems.append("S7c: §3 принял {r3}, хотя его катализатор-еда не участвует в реакциях "
                        "набора — это прочтение замыкания, а не §3")
    if not org.raf(DISCRIMINATOR, ["r3"])["RAF"]:
        problems.append("S7d: на {r3} прочтение замыкания не даёт RAF — тогда фикстура не "
                        "различает детекторы, а совпадение выдаётся за согласие")
    if participants(DISCRIMINATOR, {"r1"}) == closure_supp(DISCRIMINATOR, {"r1"}):
        problems.append("S7e: participants и closure_supp совпали на фикстуре — переименование "
                        "ненаблюдаемо, старое имя можно вернуть молча")

    # S8: CP — третье прочтение, и оно обязано отличаться от обоих наших.
    # (а) На DISCRIMINATOR CP и наше каталитическое прочтение СОВПАДАЮТ — обе отвергают {r1},
    #     потому что r2 (∅→z, катализатор f) применима в O={f,a}. Это тоже контроль: если они
    #     разойдутся здесь, менять надо не CP, а наше прочтение.
    if closed_raf_cp(DISCRIMINATOR, ["r1"]):
        problems.append("S8: по CP {r1} обязан НЕ быть замкнутой: r2 (∅→z, катализатор f) "
                        "применима в O={f,a}, значит обязана входить в набор")
    if closed_raf(DISCRIMINATOR, ["r1"]):
        problems.append("S8b: наше каталитическое прочтение тоже обязано отвергать {r1} — "
                        "на различающей фикстуре оно с CP совпадает")

    # (б) Где CP и наше прочтение РАСХОДЯТСЯ: реакция с реагентом вне O(R'), но катализатором внутри.
    #     CP её не требует (её «нельзя применить»), наше прочтение считает опасной.
    outside_input = {"molecules": ["f", "a", "x", "y"], "food": ["f"], "reactions": [
        {"name": "r1", "inputs": [], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "r5", "inputs": ["x"], "outputs": ["y"], "catalysts": ["a"]},
    ]}
    if not closed_raf_cp(outside_input, ["r1"]):
        problems.append("S8c: CP обязана считать {r1} замкнутой: r5 не применима (реагент x вне "
                        "O={f,a}), значит не требуется в набор")
    if closed_raf(outside_input, ["r1"]):
        problems.append("S8d: наше каталитическое прочтение обязано считать {r1} НЕзамкнутой "
                        "(r5 опасна) — иначе CP и наше прочтение не различаются этой фикстурой")

    # (в) Реакция без катализатора: CP её не требует, и флаг области это называет.
    no_cat = {"molecules": ["a", "b"], "food": [], "reactions": [
        {"name": "r1", "inputs": [], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "r4", "inputs": [], "outputs": ["b"], "catalysts": []},
    ]}
    if not closed_raf_cp(no_cat, ["r1"]):
        problems.append("S8e: CP обязана НЕ требовать реакцию без катализатора (r4) — иначе "
                        "она читается как наше прочтение, а не как текст")
    if not all_catalysed(DISCRIMINATOR) or all_catalysed(no_cat):
        problems.append("S8f: флаг «все реакции катализируются» не различает DISCRIMINATOR и сеть с r4")

    # S9: RN по §3 — расширение и приток/отток. Без них «организация» считается на другой сети.
    rn = expand_to_rn(org.RAFNET)
    if len([r for r in rn["reactions"] if r["name"].startswith("in_")]) != len(org.RAFNET["food"]):
        problems.append("S9: в RN не столько притоков, сколько еды — ρ_F не построена")
    if len([r for r in rn["reactions"] if r["name"].startswith("out_")]) != len(org.RAFNET["molecules"]):
        problems.append("S9b: в RN не столько оттоков, сколько молекул — ρ_X не построена")
    if any(r["catalysts"] for r in rn["reactions"]):
        problems.append("S9c: в RN остались катализаторы — их место в стехиометрии (A + x → B + x)")
    expanded = [r for r in rn["reactions"] if r["name"].startswith("raf1#")]
    if not expanded:
        problems.append("S9d: катализируемые реакции не размножены по катализаторам")
    elif not all(expanded[0]["inputs"] == ["food", "a"] or expanded[0]["inputs"] == ["food"] + ["a"]
                 for _ in expanded):
        problems.append(f"S9e: катализатор не добавлен в обе стороны: {expanded[0]}")

    # S10: теорема проверяется на RN, и на сети ВНУТРИ класса она обязана держаться.
    inside = {"molecules": ["f1", "f2", "a", "b"], "food": ["f1", "f2"], "reactions": [
        {"name": "r1", "inputs": ["f1"], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "r2", "inputs": ["a"], "outputs": ["b"], "catalysts": ["b"]},
        {"name": "r3", "inputs": ["b"], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "r4", "inputs": ["f2"], "outputs": ["b"], "catalysts": ["a"]},
    ]}
    res_inside = survey(inside)
    if res_inside["t2_violations"]:
        problems.append(f"S10: внутри класса теорема нарушена — {res_inside['t2_violations']}")
    if not res_inside["closed_cp"]:
        problems.append("S10b: внутри класса не нашлось ни одной замкнутой RAF — замер пуст")
    if uncatalysed_with_inputs(org.UNIONNET) != ["uni3"]:
        problems.append(f"S10c: граница теоремы названа неверно: "
                        f"{uncatalysed_with_inputs(org.UNIONNET)}")

    # S11: потоковое самоподдержание обязано отличаться от комбинаторного. Фикстура: 2f → a, a → f.
    # Комбинаторно каждая расходуемая молекула производится (f — второй реакцией, a — первой), но
    # согласованных скоростей нет: f требует v2 ≥ 2v1, a требует v2 ≤ v1.
    stoichiometry = {"molecules": ["f", "a"], "food": ["f"], "reactions": [
        {"name": "s1", "inputs": ["f", "f"], "outputs": ["a"], "catalysts": []},
        {"name": "s2", "inputs": ["a"], "outputs": ["f"], "catalysts": []},
    ]}
    comb = org.organization(stoichiometry, ["f", "a"])
    flux = flux_organization(stoichiometry, ["f", "a"])
    if flux is None:
        pass                                    # scipy нет: пропуск, не зелёное
    elif not comb:
        problems.append("S11: комбинаторное самоподдержание не признало {f,a} — фикстура не та")
    elif flux:
        problems.append("S11b: потоковая проверка признала {f,a} самоподдерживающимся (2f → a, a → f) "
                        "— стехиометрии не сходятся, значит Sv ≥ 0 не проверяется")

    # S12: пример САМИХ АВТОРОВ (2004, стр. 2–3). {r1,r2} — RAF по тексту; его носитель {a,b,c,d}
    # организацией не является, и причина та же, что на unionNet: реакция без катализа со входами (r3).
    # Это независимый материал: если теорема ломается на нём, ломается не на нашем углу.
    if not org.raf_source(PAPER_S3, ["r1", "r2"])["RAF"]:
        problems.append("S12: пример авторов ({r1,r2}) не признан RAF — либо фикстура искажена, "
                        "либо raf_source читает §3 не так, как текст")
    supp_paper = closure_supp(PAPER_S3, ["r1", "r2"])
    if supp_paper != frozenset({"a", "b", "c", "d"}):
        problems.append(f"S12b: носитель примера авторов посчитан как {sorted(supp_paper)}, "
                        f"а по тексту cl(F) = [a, b, c, d]")
    if org.organization(PAPER_S3, sorted(supp_paper)):
        problems.append("S12c: носитель примера авторов признан организацией — тогда разрыв "
                        "«RAF ⊋ организация» на этом материале не воспроизводится")
    if uncatalysed_with_inputs(PAPER_S3) != ["r3"]:
        problems.append(f"S12d: причина разрыва на примере авторов названа неверно: "
                        f"{uncatalysed_with_inputs(PAPER_S3)} — ожидалась r3 (без катализа, со входами); "
                        f"если список пуст, разрыв объясняется чем-то другим")
    if not closed_raf_cp(PAPER_S3, ["r1", "r2"]):
        problems.append("S12e: по CP {r1,r2} обязан быть замкнутым: r3 без катализатора CP не требует, "
                        "r4 не применима (e ∉ O)")
    if organisation_in_rn(PAPER_S3, O_of(PAPER_S3, ["r1", "r2"])):
        problems.append("S12f: на примере авторов Theorem 2(ii) не нарушена — тогда эта сеть ВНУТРИ "
                        "класса, и наш рассказ про границу относится не к ней")
    if all_catalysed(PAPER_S3):
        problems.append("S12g: пример авторов признан полностью катализируемым — флаг области врёт")

    # S13: вердикт по потокам не должен зависеть от допуска. Задача однородна по λ, значит оптимум
    # запаса равен ровно 1 (сходится) или 0 (не сходится): промежуточное значение — шум решателя.
    grad = flux_margin(GROWTH, ["f", "a"])
    if grad is None:
        pass                                   # scipy нет: пропуск, не зелёное
    else:
        if grad < 1.0 - 1e-9:
            problems.append(f"S13: на сходящейся сети запас потоков {grad}, а обязан быть 1 — "
                            f"значит шкала запаса не та и порог снова решает за математику")
        if not flux_self_maintaining_exact(GROWTH, ["f", "a"]):
            problems.append("S13b: предикат без параметра отверг сходящуюся сеть — эквивалентность "
                            "«v > 0» и «v ≥ 1» нарушена")
        dead = flux_margin(stoichiometry, ["f", "a"])
        if dead is not None and dead > 1e-9:
            problems.append(f"S13c: на 2f → a, a → f запас {dead}, а обязан быть 0")
        if flux_self_maintaining_exact(stoichiometry, ["f", "a"]):
            problems.append("S13d: предикат без параметра признал 2f → a, a → f самоподдерживающимся")
        # Двусторонность: ноль (несовместность) и единица (совместность) обязаны встречаться ОБА, иначе
        # «не зависит от допуска» проверено только там, где и так всё сходится.
        cen = flux_margin_census(PAPER_S3)
        if cen["gray"]:
            problems.append(f"S13e: серая зона запаса не пуста ({cen}) — вердикт снова висит на допуске")
        if not (cen["zero"] > 0 and cen["one"] > 0):
            problems.append(f"S13f: на примере авторов запас односторонен ({cen}) — расхождений по "
                            f"допуску не бывает тривиально, контроль пуст")

    # S14: ОБЛАСТЬ теоремы. Названная в 1176 («катализируется ИЛИ пуста по входам») шире настоящей:
    # спонтанная реакция `∅→x` с `x ∉ F` проходит по входам, но уводит молекулу из O, и CP-замкнутая
    # RAF перестаёт давать организацию. Сеть ниже — свидетель из случайного перебора (trial 51).
    leaky = {"molecules": ["m0", "m1", "m2", "m3"], "food": ["m0"], "reactions": [
        {"name": "r0", "inputs": [], "outputs": ["m2"], "catalysts": []},
        {"name": "r1", "inputs": ["m1"], "outputs": ["m3", "m1"], "catalysts": ["m3", "m0"]},
        {"name": "r2", "inputs": [], "outputs": ["m0", "m1"], "catalysts": ["m0"]}]}
    if theorem_class_1176(leaky) == theorem_class(leaky):
        problems.append("S14: две области не различаются на сети со спонтанным источником — "
                        "тогда исправление не про них")
    if spontaneous_nonfood(leaky) != ["r0"]:
        problems.append(f"S14b: спонтанный источник назван неверно: {spontaneous_nonfood(leaky)}")
    res_leaky = survey(leaky)
    if not res_leaky["t2_violations"]:
        problems.append("S14c: на сети со спонтанным источником Theorem 2(ii) не нарушена — "
                        "контроль пуст")
    if res_leaky["t2_inside_class"]:
        problems.append("S14d: нарушение записано как ВНУТРИ исправленной области — "
                        "классификация нарушений не та")
    search = random_class_search(trials=120)
    if search["viol_b"]:
        problems.append(f"S14e: перебор нашёл нарушение ВНУТРИ исправленной области: "
                        f"{search['witness_b'][:1]}")
    if not search["viol_a"]:
        problems.append("S14f: внутри области 1176 нарушений нет — старое и новое название области "
                        "неотличимы на переборе, критерий пуст")
    # S15: причина, а не корреляция. Сети, которые выходят из класса ТОЛЬКО спонтанным источником, обязаны
    # лечиться переносом его продукта в еду — это единственное отличие B от A.
    if not search["spont_only"]:
        problems.append("S15: сетей «только спонтанный источник» не нашлось — причинная проверка пуста")
    if search["spont_viol"] != search["cured"]:
        problems.append(f"S15b: причина названа неверно: из {search['spont_viol']} нарушений в классе A "
                        f"снимается переносом продукта в еду {search['cured']}")

    # S16: RN теоремы строится из R', а не из всей сети — «let R be any subset of R_0» (§3). На unionNet
    # разница видна глазами: O = {a,b} не организация в RN всей сети (uni3 выводит c наружу) и организация
    # в RN, построенной из {uni1,uni2}. Если эти два вердикта сойдутся, значит прочтение RN ни при чём и
    # вывод 1180 неверен.
    res_uni = survey(org.UNIONNET)
    if not res_uni["t2_violations"]:
        problems.append("S16: на unionNet нет нарушения в RN всей сети — тогда разница прочтений не видна")
    if res_uni["t2_rprime"]:
        problems.append(f"S16b: в RN из R' на unionNet теорема нарушена: {res_uni['t2_rprime']} — "
                        f"значит дело не в прочтении RN, а в приборе")
    if not organisation_in_rn(org.UNIONNET, ["a", "b"], only=["uni1", "uni2"]):
        problems.append("S16c: в RN из {uni1,uni2} множество {a,b} не организация — тогда вывод "
                        "«дело в прочтении RN» неверен")
    if organisation_in_rn(org.UNIONNET, ["a", "b"]):
        problems.append("S16d: в RN всей сети {a,b} организация — тогда разница прочтений не в этом")

    # S17: свидетель из доказательства §3 БЕЗ решателя. На примере авторов и на unionNet конструкция
    # v_i = (b+1)^(c−i) обязана давать S·v > 0, а равномерный вектор — НЕ давать: иначе проверка не держит
    # ни упорядочения столбцов, ни геометрического веса, и «свидетель работает» — тавтология.
    for net_fix, tag in ((PAPER_S3, "paperS3"), (org.UNIONNET, "unionNet")):
        subset_fix = survey(net_fix)["closed_cp"][0]
        got = explicit_flux(net_fix, subset_fix)
        if got is None or not got["ok"]:
            problems.append(f"S17: на {tag} конструкция из §3 не даёт S·v>0 "
                            f"({got and got.get('min_slack')})")
        if not uniform_fails(net_fix, subset_fix):
            problems.append(f"S17b: на {tag} равномерный вектор тоже проходит — проверка пуста")

    # S18: материал с КОНТУРОМ. `molecule_cycle` обязан его видеть, и на нём свидетель §3 не должен
    # расходиться с LP. Пустой счётчик циклов — красное: значит проверка снова вырождена.
    if not molecule_cycle(cro_self_cycle_net(), ["c0", "c1", "c2"]):
        problems.append("S18: контур m1→m2→m3→m1 не распознан — мера вырожденности сломана")
    cyc = cycle_search(trials=60)
    if not cyc["cyclic"]:
        problems.append("S18b: на целевых сетях не нашлось ни одного набора с циклом — материал вырожден")
    if cyc["rprime_bad"] or cyc["witness_bad"]:
        problems.append(f"S18c: на материале с контуром расхождение: нарушений в RN из R' "
                        f"{cyc['rprime_bad']}, свидетеля {cyc['witness_bad']}")

    # S4: свидетель «обратное неверно» обязан находиться там, где он есть по построению.
    res = survey(CONVERSE)
    if not res["converse"]:
        problems.append("S4 NEGATIVE: свидетель обратного не найден на сети, где он заложен")


    # S22: естественный свидетель замечания §2.2 (цикл 1187). Контроль в обе стороны: поиск ОБЯЗАН найти
    # потери (иначе он вырожден и «9 потерь» — про другое), потери ОБЯЗАНЫ иметь причину на границе
    # половин (замкнутость каждой половины по CP это и означает), а объединение RAF обязано её НЕ терять.
    us = closure_union_search()
    if not us["pairs"]:
        problems.append("S22: перебор не нашёл ни одной пары CP-замкнутых наборов — проверять нечего")
    if not us["losses"]:
        problems.append("S22b: перебор не нашёл ни одной потери замкнутости — тогда замечание §2.2 "
                        "на естественном материале не подтверждено, и статус закона должен это сказать")
    if us["cause_not_cross"]:
        problems.append(f"S22c: {len(us['cause_not_cross'])} потерь без молекулы из «чужой» половины — "
                        f"значит половины не были замкнуты по CP, и причина названа неверно")
    if us["raf_losses"]:
        problems.append(f"S22d: объединение RAF перестало быть RAF в {us['raf_losses']} случаях — "
                        f"Lemma 4.1(ii) сломана на переборе")
    ch = closure_union_search(chem=True)
    if not ch["losses"]:
        problems.append("S22e: на классе «один катализатор, есть входы» потерь замкнутости нет — "
                        "либо класс задан неверно, либо вывод 1187 держится на равномерном генераторе")
    if ch["cause_not_cross"]:
        problems.append(f"S22f: на химическом классе {len(ch['cause_not_cross'])} потерь без молекулы "
                        f"из «чужой» половины — причина названа неверно")
    if ch["raf_losses"]:
        problems.append(f"S22g: на химическом классе объединение RAF перестало быть RAF "
                        f"{ch['raf_losses']} раз")
    tg = closure_union_search(targeted=True)
    if not tg["pairs"]:
        problems.append("S22h: на целевом материале нет ни одной пары CP-замкнутых наборов — "
                        "проверять нечего")
    if tg["cause_not_cross"]:
        problems.append(f"S22i: на целевом материале {len(tg['cause_not_cross'])} потерь без молекулы "
                        f"из «чужой» половины — причина названа неверно")
    if tg["raf_losses"]:
        problems.append(f"S22j: на целевом материале объединение RAF перестало быть RAF "
                        f"{tg['raf_losses']} раз")
    st = closure_union_stratified(trials=300, mt_floor=800)
    if not (st["uniform"]["pairs"] and st["chem"]["pairs"] and st["targeted"]["pairs"]):
        problems.append("S22l: в стратифицированном сравнении у класса нет пар — сравнивать нечего")
    if st["not_cross"]:
        problems.append(f"S22m: в стратифицированном сравнении {st['not_cross']} потерь без молекулы "
                        f"из «чужой» половины")
    if not (st["targeted"]["pairs_cyclic"] and st["targeted"]["pairs_acyclic"]):
        problems.append("S22n: разбивка по контуру вырождена — в одной из групп нет пар")
    lg = closure_union_cycle_lengths(trials=300, lengths=(3, 5))
    if not (lg["cyclic_pairs"] and lg["acyclic"]):
        problems.append("S22o: в разбивке по длине контура одна из групп пуста — контроль вырожден")
    if lg["cyclic_losses"] > lg["acyclic_losses"]:
        problems.append("S22p: потерь с контуром больше, чем без контура — вывод 1191 держался на "
                        "материале, а не на механизме")
    lc = closure_union_long_contours(trials=200, lengths=(6,))
    if not (lc["cyclic"] and lc["acyclic"]):
        problems.append("S22q: у длинных контуров одна из групп пуста — контроль вырожден")
    if lc["cyclic_losses"] > lc["acyclic_losses"]:
        problems.append("S22r: на длинных контурах потерь с контуром больше, чем без него — "
                        "защита не переносится за длину 5")
    lo, hi = wilson_interval(4, 10)
    if not (0.0 < lo < 0.4 < hi < 1.0):
        problems.append(f"S22k: интервал Уилсона для 4 из 10 посчитан неверно: [{lo}, {hi}]")

    # S19: Theorem 2(i) 2018 — носитель RAF самоподдерживается в `RN` из `R'`. Проверка обязана быть
    # непустой: RAF-наборы есть, и предикат самоподдержания умеет краснеть (убираем произведённую молекулу).
    for fixt, tag in ((org.RAFNET, "rafNet"), (PAPER_S3, "paperS3")):
        cl = closure_properties(fixt)
        if cl["raf"] == 0:
            problems.append(f"S19: на {tag} нет ни одного RAF — проверка Theorem 2(i) пустая")
        if cl["t1_violations"]:
            problems.append(f"S19b: на {tag} носитель RAF не самоподдерживается: {cl['t1_violations']}")
    rn_raf = expand_to_rn(org.RAFNET, only=rafset)
    O_raf = O_of(org.RAFNET, rafset)
    produced = sorted(m for m in O_raf if m not in org.RAFNET["food"])
    kills = [m for m in produced if not org.self_maintaining(rn_raf, O_raf - {m})]
    if not kills:
        problems.append("S19c NEGATIVE: ни одна произведённая молекула носителя не нужна для "
                        "самоподдержания — предикат не различает, и Theorem 2(i) на нём «выполняется» даром")

    # S20: Lemma 4.1(ii) 2004 — объединение двух RAF снова RAF. Пара должна существовать, иначе «нет
    # нарушений» означает «нет пар», а не «утверждение держится».
    for fixt, tag in ((org.RAFNET, "rafNet"), (org.UNIONNET, "unionNet")):
        cl = closure_properties(fixt)
        if cl["t2_pairs"] == 0:
            problems.append(f"S20: на {tag} нет ни одной пары RAF — объединение проверять не на чем")
        if cl["t2_violations"]:
            problems.append(f"S20b: на {tag} объединение двух RAF не RAF: {cl['t2_violations']}")

    # S21: замечание §2.2 — положительное и отрицательное утверждения рядом, на ОДНОЙ фикстуре:
    # объединение замкнутых остаётся RAF (Lemma 4.1(ii)) и при этом теряет замкнутость (замечание).
    cp = closure_properties(CP_UNION)
    if not cp["t3_witness"]:
        problems.append("S21: на фикстуре CP_UNION объединение двух замкнутых RAF не потеряло "
                        "замкнутость — проверка замечания §2.2 ничего не различает")
    if cp["t2_violations"]:
        problems.append(f"S21b: на фикстуре CP_UNION объединение перестало быть RAF: "
                        f"{cp['t2_violations']} — замечание про замкнутость, а не про RAF")
    if cp["closed_cp"] < 2:
        problems.append("S21c: на фикстуре CP_UNION меньше двух CP-замкнутых наборов — объединять нечего")

    cache_selftest(problems)

    return problems


# ---------------------------------------------------------- verdict cache (Q-113)
# Q-113 (docs/QUEUE.md): при неизменных входах перебор даёт один и тот же вердикт,
# поэтому ЗЕЛЁНЫЙ вердикт кэшируется артефактом results/closed-raf/survey.json с ключом
# sha256 по всем входам (сети, checks/organization.py, текст прибора, база чисел, пин).
# Полный перебор — только при смене ключа или отсутствии артефакта; на хите
# пересчитывается детерминированная выборка k=5% сетей (аудит), расхождение — красное.
# Красные прогоны не кэшируются. Случайные переборы (closure_union_search и др.)
# детерминированы seed'ами, которые лежат в тексте прибора и потому входят в ключ;
# аудит-пересчёт покрывает именованные сети, а правка любого байта прибора
# инвалидирует артефакт целиком.


def cache_key(root: pathlib.Path = ROOT) -> str:
    """sha256 по всем входам вердикта; root переопределяется только в тестах."""
    h = hashlib.sha256()
    for rel in ("lab/chemoton-knockout.json", "checks/organization.py",
                "checks/" + pathlib.Path(__file__).name, "lab/closed-raf-baseline.json"):
        h.update((root / rel).read_bytes())
        h.update(b"\0")
    h.update(CACHE_PIN.encode())
    return h.hexdigest()


def load_nets() -> dict:
    """Сети вердикта: файл плюс встроенные фикстуры (единый источник для main и аудита)."""
    data = json.loads(NETWORKS.read_text(encoding="utf-8"))
    nets = dict(data["networks"])
    nets["rafNet"] = org.RAFNET
    nets["rafNoCatalyst"] = org.RAFNO_CATALYST
    nets["unionNet"] = org.UNIONNET
    nets["paperS3"] = PAPER_S3          # материал самих авторов (2004, стр. 2–3), не наш
    return nets


def _cache_sample(names, key):
    """Выборка k=5% имён (минимум одно) для аудита хита.

    Семя — ключ плюс дата: внутри одних суток выборка детерминирована, но день ко дню
    ротируется, поэтому за несколько гейтов аудит пересчитывает ВСЕ сети, а не одну
    и ту же; подмена нечитаемой записи артефакта рано или поздно поймана.
    """
    seed = key + ":" + datetime.date.today().isoformat()
    ordered = sorted(names, key=lambda n: hashlib.sha256((seed + ":" + n).encode()).hexdigest())
    k = max(1, int(round(CACHE_AUDIT_K * len(ordered))))
    return ordered[:k]


def load_cache(key: str):
    """Артефакт хита или None: битый, чужой или незелёный артефакт — просто miss."""
    try:
        art = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if (art.get("schema") != 1 or art.get("pin") != CACHE_PIN or art.get("key") != key
            or art.get("rc") != 0 or not isinstance(art.get("stdout"), str)
            or not isinstance(art.get("found"), dict)):
        return None
    return art


def audit_hit(art: dict, nets: dict):
    """Пересчёт выборки: кэшированный вердикт обязан совпасть с пересчётом."""
    found = art["found"]
    names = sorted(nets)
    for n in names:
        if n not in found and "skipped" not in counts(nets[n]):
            return f"{n}: сети нет в артефакте, а пересчёт её не пропускает"
    sampleable = [n for n in names if n in found]
    if not sampleable:
        return "в артефакте нет ни одной сети — аудировать нечего"
    for n in _cache_sample(sampleable, art["key"]):
        got = counts(nets[n])
        if got != found[n]:
            diff = {k: (found[n].get(k), got.get(k))
                    for k in set(got) | set(found[n]) if got.get(k) != found[n].get(k)}
            return f"{n}: пересчёт выборки разошёлся с артефактом {diff}"
    return None


def write_cache(key: str, text: str) -> None:
    """Зелёный вердикт → артефакт (атомарно); вызывается только при rc=0."""
    art = {"schema": 1, "pin": CACHE_PIN, "key": key, "rc": 0, "audit_k": CACHE_AUDIT_K,
           "created": datetime.date.today().isoformat(), "stdout": text,
           "found": json.loads(json.dumps(_FOUND_HOLDER))}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE.with_name(CACHE.name + ".tmp")
    tmp.write_text(json.dumps(art, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, CACHE)
    try:
        shown = CACHE.relative_to(ROOT)
    except ValueError:
        shown = CACHE
    print(f"CLOSED_RAF_CACHE: miss key={key[:12]} — полный перебор зелёный, артефакт записан ({shown})")


def cli(argv: list[str]) -> int:
    """Точка входа: кэш зелёного вердикта (Q-113) поверх неизменённого полного прогона."""
    if "--selftest" in argv or "--write-baseline" in argv:
        return main(argv)
    try:
        key = cache_key()
    except OSError as exc:
        print(f"CLOSED_RAF_CACHE: ключ не считается ({exc}) — полный прогон без кэша")
        return main(argv)
    art = load_cache(key)
    if art is not None:
        try:
            nets = load_nets()
        except (OSError, KeyError, json.JSONDecodeError):
            nets = None
        if nets is not None:
            err = audit_hit(art, nets)
            if err is not None:
                print(f"CLOSED_RAF_RED: артефакт кэша не прошёл аудит: {err}")
                return 1
            sys.stdout.write(art["stdout"])
            net_keys = [n for n in sorted(nets) if n in art["found"]]
            sample = _cache_sample(net_keys, key)
            print(f"CLOSED_RAF_CACHE: hit key={key[:12]}, аудит k={CACHE_AUDIT_K} "
                  f"(ротация по дате {datetime.date.today().isoformat()}): пересчитано "
                  f"{len(sample)} из {len(net_keys)} сетей ({', '.join(sample)}) — совпало с артефактом; "
                  "полный перебор пропущен, входы не изменились")
            return 0
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(argv)
    text = buf.getvalue()
    sys.stdout.write(text)
    if rc == 0:
        write_cache(key, text)
    else:
        print(f"CLOSED_RAF_CACHE: miss key={key[:12]}, rc={rc} — красный прогон не кэшируется")
    return rc


def cache_selftest(problems: list[str]) -> None:
    """S22 (Q-113): кэш вердикта — ключ, хит, аудит порчи, miss, красный не кэшируется.

    Тесты внутрипроцессные на малых фикстурах, полный перебор не запускается:
    цепочка «правка входа → смена ключа» проверена на каждом из четырёх входов
    (включая текст прибора — planted-дефект меняет ключ и потому пересчитывается),
    «хит → аудит → replay» и «miss → полный прогон → запись артефакта» — подменой
    main/load_nets; настоящее красное от расхождения чисел ловит храповик
    judge_baseline (проверен тестами выше).
    """
    global CACHE
    saved = {"CACHE": CACHE, "load_nets": load_nets, "main": main}
    try:
        with tempfile.TemporaryDirectory() as td:
            CACHE = pathlib.Path(td) / "survey.json"

            # S22a/b: ключ чувствителен к КАЖДОМУ входу
            root = pathlib.Path(td) / "tree"
            rels = ("lab/chemoton-knockout.json", "checks/organization.py",
                    "checks/" + pathlib.Path(__file__).name, "lab/closed-raf-baseline.json")
            for rel in rels:
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / rel, p)
            base_key = cache_key(root)
            if len(base_key) != 64:
                problems.append("S22a: ключ не похож на sha256")
            for rel in rels:
                p = root / rel
                original = p.read_bytes()
                p.write_bytes(original + b"\n# planted\n")
                if cache_key(root) == base_key:
                    problems.append(f"S22b: ключ не изменился при правке {rel} — кэш слеп к входу")
                p.write_bytes(original)

            # S22c: хит переигрывает вердикт и проходит аудит
            tiny = {"tinyCycle": cro_self_cycle_net(), "tinyGrowth": GROWTH}
            globals()["load_nets"] = lambda: dict(tiny)
            key = cache_key()
            found = {n: counts(net) for n, net in tiny.items()}
            art = {"schema": 1, "pin": CACHE_PIN, "key": key, "rc": 0,
                   "stdout": "VERDICT-LINE\n", "found": found}
            CACHE.write_text(json.dumps(art), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli([])
            out = buf.getvalue()
            if rc != 0 or "VERDICT-LINE" not in out or "CLOSED_RAF_CACHE: hit" not in out:
                problems.append(f"S22c: хит не сработал (rc={rc}): {out[-300:]}")

            # S22d: аудит ловит порчу артефакта
            bad = json.loads(json.dumps(art))
            for n in bad["found"]:
                for k in list(bad["found"][n]):
                    if isinstance(bad["found"][n][k], int):
                        bad["found"][n][k] += 1
            CACHE.write_text(json.dumps(bad), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli([])
            if rc == 0 or "CLOSED_RAF_RED" not in buf.getvalue():
                problems.append(f"S22d: порча артефакта не поймана аудитом (rc={rc})")

            # S22e/f: miss при чужом ключе → полный прогон → артефакт перезаписан
            def fake_main(argv):
                print("FULL-RUN")
                _FOUND_HOLDER.clear()
                _FOUND_HOLDER.update({n: counts(net) for n, net in tiny.items()})
                return 0
            globals()["main"] = fake_main
            CACHE.write_text(json.dumps({**art, "key": "f" * 64}), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli([])
            out = buf.getvalue()
            if rc != 0 or "FULL-RUN" not in out or "CLOSED_RAF_CACHE: miss" not in out:
                problems.append(f"S22e: miss-ветка не сработала (rc={rc}): {out[-300:]}")
            art2 = json.loads(CACHE.read_text(encoding="utf-8"))
            if art2.get("key") != key or art2.get("found") != found:
                problems.append("S22f: артефакт после miss не перезаписан зелёным вердиктом")

            # S22g: сразу после miss повторный вызов — хит
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli([])
            if rc != 0 or "CLOSED_RAF_CACHE: hit" not in buf.getvalue():
                problems.append(f"S22g: после miss повтор не попал в кэш (rc={rc})")

            # S22h: красный прогон не кэшируется
            def red_main(argv):
                print("RED-RUN")
                return 1
            globals()["main"] = red_main
            CACHE.unlink()
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli([])
            if rc != 1 or CACHE.exists():
                problems.append(f"S22h: красный прогон закэшировался (rc={rc})")
    finally:
        CACHE = saved["CACHE"]
        globals()["load_nets"] = saved["load_nets"]
        globals()["main"] = saved["main"]
        _FOUND_HOLDER.clear()


# -------------------------------------------------------------------- main -----

def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Замкнутая RAF и химическая организация: включение")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--write-baseline", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("closed_raf_organization selftest %s"
              % ("passed" if not problems else "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    try:
        nets = load_nets()
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"CLOSED_RAF_SKIP: сети не читаются ({exc}) — проверять нечего")
        return 3

    found = _FOUND_HOLDER
    found.clear()
    total_closed = total_viol = total_strict_viol = total_converse = 0
    total_rprime = 0
    total_witness = total_witness_bad = total_multi = 0
    total_source_viol = 0
    total_closed_source = 0
    total_t1 = total_t2_pairs = total_t2_bad = 0
    total_t3_pairs = total_t3_bad = total_t3_wit = 0
    for name in sorted(nets):
        res = survey(nets[name])
        if "skipped" in res:
            print(f"  {name}: {res['skipped']}")
            continue
        total_closed += len(res["closed_rafs"])
        total_viol += len(res["violations"])
        total_strict_viol += len(res["strict_violations"])
        total_source_viol += len(res["source_violations"])
        total_rprime += len(res["t2_rprime"])
        total_witness += len(res["witness_sets"])
        total_witness_bad += len(res["witness_bad"])
        total_multi += res["multi_pass"]
        total_closed_source += len(res["closed_source"])
        found[name] = counts_from(res)
        total_converse += len(res["converse"])
        total_t1 += len(res["closure"]["t1_violations"])
        total_t2_pairs += res["closure"]["t2_pairs"]
        total_t2_bad += len(res["closure"]["t2_violations"])
        total_t3_pairs += res["closure"]["t3_pairs"]
        total_t3_bad += len(res["closure"]["t3_violations"])
        total_t3_wit += 1 if res["closure"]["t3_witness"] else 0
        print(f"  {name}: замкнутых RAF {len(res['closed_rafs'])} "
              f"(строгое прочтение {len(res['closed_strict'])}), организаций "
              f"{len(res['organisations'])}, нарушений включения {len(res['violations'])}, "
              f"свидетелей обратного {len(res['converse'])}, "
              f"под §3 замкнутых {len(res['closed_source'])} и нарушений "
              f"{len(res['source_violations'])}, по CP замкнутых {len(res['closed_cp'])} и нарушений "
              f"{len(res['cp_violations'])}, на RN нарушений Theorem 2(ii) "
              f"{len(res['t2_violations'])}, в RN из R' нарушений "
              f"{len(res['t2_rprime'])}, свидетель из §3 даёт S·v>0 "
              f"{len(res['witness_sets']) - len(res['witness_bad'])}, без катализа с входами: "
              f"{len(res['uncatalysed_with_inputs'])}, через потоки нарушений "
              f"{'ПРОПУСК' if res['flux_skip'] else len(res['flux_violations'])}, "
              f"расхождений самоподдержания {len(res['self_flux_divergences'])}, "
              f"запас потоков {res['flux_margin_range']}, серых допусков "
              f"{len(res['flux_gray'])}, расхождений по допуску "
              f"{len(res['flux_disagreements'])}, запас по всем подмножествам "
              f"0/1/серых {res['flux_census']['zero']}/{res['flux_census']['one']}/"
              f"{res['flux_census']['gray']}"
              + (f", приток: {', '.join(res['flow_reactions'])}" if res["flow_reactions"] else "")
              + ("" if res["theorem_class"] else
                 f", ВНЕ класса: спонтанные без еды {res['spontaneous_nonfood'] or '—'}, "
                 f"без катализа с входами {res['uncatalysed_with_inputs'] or '—'}"))
        cl = res["closure"]
        print(f"    утверждения о замкнутых: RAF-наборов {cl['raf']}, нарушений Theorem 2(i) "
              f"{len(cl['t1_violations'])}, пар RAF {cl['t2_pairs']} (объединение не RAF: "
              f"{len(cl['t2_violations'])}), CP-замкнутых {cl['closed_cp']}, пар {cl['t3_pairs']} "
              f"(объединение не замкнуто: {len(cl['t3_violations'])})"
              + ("" if cl["t3_witness"] else ", свидетель §2.2 на этом материале НЕ найден"))
        if cl["t3_witness"]:
            w = cl["t3_witness"]
            print(f"      свидетель §2.2: {w['a']} ∪ {w['b']} = {w['union']} — RAF, но не CP-замкнут")
        for v in res["violations"][:3]:
            print(f"    НАРУШЕНИЕ: RAF {v['raf']} → носитель {v['supp']} не организация")
        for c in res["converse"][:3]:
            print(f"    обратное неверно: организация {c['organization']}, включённые "
                  f"реакции {c['enabled']} — не замкнутая RAF")

    print(f"CLOSURE_PROPERTIES: Theorem 2(i) — нарушений {total_t1}; объединение двух RAF — пар "
          f"{total_t2_pairs}, не-RAF {total_t2_bad}; объединение двух CP-замкнутых — пар "
          f"{total_t3_pairs}, не замкнуто {total_t3_bad} (свидетелей на сетях {total_t3_wit})"
          + ("" if total_t3_bad else
             ": на этом материале вторая половина замечания §2.2 НЕ подтверждена — "
             "ноль пар, где замкнутость теряется, это не «подтверждено»"))
    union_search = closure_union_search()
    print(f"CLOSURE_UNION_SEARCH: случайных CRS по {union_search['trials']} на размер "
          f"{' и '.join(union_search['sizes'])} (seed {union_search['seed']}): сетей "
          f"{union_search['nets']}, с CP-замкнутыми наборами {union_search['with_closed']}, пар "
          f"CP-замкнутых {union_search['pairs']}, ПОТЕРЯЛИ замкнутость при объединении "
          f"{union_search['losses']}; пар RAF {union_search['raf_pairs']}, перестали быть RAF "
          f"{union_search['raf_losses']}; потерь без причины «молекулы из обеих половин» "
          f"{len(union_search['cause_not_cross'])}"
          + (f"; пример: {union_search['witnesses'][0]['a']} ∪ {union_search['witnesses'][0]['b']} "
             f"= {union_search['witnesses'][0]['union']} — применимой стала реакция "
             f"{union_search['witnesses'][0]['outside'][-1]['reaction']} "
             f"(из первой половины {union_search['witnesses'][0]['outside'][-1]['from_a_only'] or '—'}, "
             f"из второй {union_search['witnesses'][0]['outside'][-1]['from_b_only'] or '—'})"
             if union_search['witnesses'] else "; свидетелей нет"))
    chem_search = closure_union_search(chem=True)
    print(f"CLOSURE_UNION_SEARCH_CHEM: тот же перебор на классе «ровно один катализатор и хотя бы один вход "
          f"у каждой реакции» (2400 сетей, seed {chem_search['seed']}): с CP-замкнутыми наборами "
          f"{chem_search['with_closed']}, ПОТЕРЯЛИ замкнутость "
          f"{rate_with_interval(chem_search['losses'], chem_search['pairs'])} "
          f"против {rate_with_interval(union_search['losses'], union_search['pairs'])} в равномерном классе; "
          f"пар RAF {chem_search['raf_pairs']}, перестали быть RAF "
          f"{chem_search['raf_losses']}; потерь без причины на границе половин "
          f"{len(chem_search['cause_not_cross'])}"
          + (f"; пример: {chem_search['witnesses'][0]['a']} ∪ {chem_search['witnesses'][0]['b']} = "
             f"{chem_search['witnesses'][0]['union']} — применимыми стали "
             f"{[o['reaction'] for o in chem_search['witnesses'][0]['outside']]}"
             if chem_search['witnesses'] else "; свидетелей нет"))
    found["closureUnionSearchChem"] = {"nets": chem_search["nets"],
                                       "with_closed": chem_search["with_closed"],
                                       "pairs": chem_search["pairs"],
                                       "losses": chem_search["losses"],
                                       "raf_pairs": chem_search["raf_pairs"],
                                       "raf_losses": chem_search["raf_losses"],
                                       "not_cross": len(chem_search["cause_not_cross"])}
    tgt_search = closure_union_search(targeted=True)
    print(f"CLOSURE_UNION_SEARCH_TARGETED: на целевом материале с контуром m1→m2→m3→m1 по построению "
          f"(2400 сетей, seed {tgt_search['seed']}): с CP-замкнутыми наборами {tgt_search['with_closed']}, "
          f"потеряли замкнутость {rate_with_interval(tgt_search['losses'], tgt_search['pairs'])}; "
          f"пар RAF {tgt_search['raf_pairs']}, перестали быть RAF {tgt_search['raf_losses']}; "
          f"потерь без причины на границе половин {len(tgt_search['cause_not_cross'])}"
          + (f"; пример: {tgt_search['witnesses'][0]['a']} ∪ {tgt_search['witnesses'][0]['b']} = "
             f"{tgt_search['witnesses'][0]['union']}"
             if tgt_search['witnesses'] else "; свидетелей нет"))
    strat = closure_union_stratified()
    cyc_l = (strat["targeted"]["losses_cyclic"]
             + strat["uniform_at_targeted_size"]["losses_cyclic"])
    cyc_p = (strat["targeted"]["pairs_cyclic"]
             + strat["uniform_at_targeted_size"]["pairs_cyclic"])
    acy_l = (strat["targeted"]["losses_acyclic"]
             + strat["uniform_at_targeted_size"]["losses_acyclic"])
    acy_p = (strat["targeted"]["pairs_acyclic"]
             + strat["uniform_at_targeted_size"]["pairs_acyclic"])
    print(f"CLOSURE_UNION_STRATIFIED: один и тот же список размеров "
          f"{' и '.join(strat['sizes'])} и один seed {strat['seed']}, по {strat['trials']} сетей на размер: "
          f"равномерный класс {rate_with_interval(strat['uniform']['losses'], strat['uniform']['pairs'])}, "
          f"«как в химии» {rate_with_interval(strat['chem']['losses'], strat['chem']['pairs'])} — "
          f"интервалы совпадают: КЛАСС СЕТЕЙ (один катализатор против 0–2) частоту не двигает; "
          f"целевой материал с контуром по построению "
          f"({strat['targeted']['trials']} сетей) {strat['targeted']['rate']} против равномерного того же "
          f"размера ({strat['uniform_at_targeted_size']['size']}, "
          f"{strat['uniform_at_targeted_size']['rate']}) — интервалы НЕ касаются: СТРУКТУРА значима. "
          f"РАЗБИВКА по контуру в объединении (пул по двум материалам): "
          f"с контуром {cyc_l}/{cyc_p} = {rate_with_interval(cyc_l, cyc_p)}, "
          f"без контура {acy_l}/{acy_p} = {rate_with_interval(acy_l, acy_p)} — "
          f"потери живут в объединениях БЕЗ контура; "
          f"пар RAF {strat['uniform']['raf_pairs']} + {strat['chem']['raf_pairs']} + "
          f"{strat['targeted']['raf_pairs']}, перестали быть RAF "
          f"{strat['uniform']['raf_losses'] + strat['chem']['raf_losses'] + strat['targeted']['raf_losses']}; "
          f"потерь без причины на границе половин {strat['not_cross']}")
    found["closureUnionStratified"] = {"uniform_losses": strat["uniform"]["losses"],
                                      "uniform_pairs": strat["uniform"]["pairs"],
                                      "chem_losses": strat["chem"]["losses"],
                                      "chem_pairs": strat["chem"]["pairs"],
                                      "targeted_losses": strat["targeted"]["losses"],
                                      "targeted_pairs": strat["targeted"]["pairs"],
                                      "matched_uniform_losses": strat["uniform_at_targeted_size"]["losses"],
                                      "matched_uniform_pairs": strat["uniform_at_targeted_size"]["pairs"],
                                      "cyclic_pairs": (strat["targeted"]["pairs_cyclic"]
                                                       + strat["uniform_at_targeted_size"]["pairs_cyclic"]),
                                      "cyclic_losses": (strat["targeted"]["losses_cyclic"]
                                                        + strat["uniform_at_targeted_size"]["losses_cyclic"]),
                                      "acyclic_pairs": (strat["targeted"]["pairs_acyclic"]
                                                        + strat["uniform_at_targeted_size"]["pairs_acyclic"]),
                                      "acyclic_losses": (strat["targeted"]["losses_acyclic"]
                                                         + strat["uniform_at_targeted_size"]["losses_acyclic"]),
                                      "raf_pairs": (strat["uniform"]["raf_pairs"] + strat["chem"]["raf_pairs"]
                                                    + strat["targeted"]["raf_pairs"]),
                                      "raf_losses": (strat["uniform"]["raf_losses"] + strat["chem"]["raf_losses"]
                                                     + strat["targeted"]["raf_losses"]),
                                      "not_cross": strat["not_cross"]}
    leng = closure_union_cycle_lengths()
    print(f"CLOSURE_UNION_LENGTHS: контуры длиной {' и '.join(str(x) for x in leng['lengths'])} "
          f"(`targeted_crs_len`, по {leng['trials']} сетей на длину, seed {leng['seed']}): пар "
          f"{leng['pairs']}, потерь {leng['losses']}; с контуром "
          f"{leng['cyclic_losses']}/{leng['cyclic_pairs']} = "
          f"{rate_with_interval(leng['cyclic_losses'], leng['cyclic_pairs'])}, без контура "
          f"{leng['acyclic_losses']}/{leng['acyclic']} = "
          f"{rate_with_interval(leng['acyclic_losses'], leng['acyclic'])} — защита не только у треугольника; "
          f"цикл через границу половин {leng['spanning_losses']}/{leng['spanning']}, внутри половины "
          f"{leng['inside_losses']}/{leng['inside']} (внутри мало событий — граница названа)")
    found["closureUnionLengths"] = {"pairs": leng["pairs"], "losses": leng["losses"],
                                    "cyclic_pairs": leng["cyclic_pairs"],
                                    "cyclic_losses": leng["cyclic_losses"],
                                    "acyclic": leng["acyclic"], "acyclic_losses": leng["acyclic_losses"],
                                    "spanning": leng["spanning"], "spanning_losses": leng["spanning_losses"],
                                    "inside": leng["inside"], "inside_losses": leng["inside_losses"]}
    longc = closure_union_long_contours()
    print(f"CLOSURE_UNION_LONG: контуры длиной {' и '.join(str(x) for x in longc['lengths'])} "
          f"в двух режимах (свободный и strict — без петель `a → a` и без расходуемого катализатора), "
          f"по {longc['trials']} сетей на точку, seed {longc['seed']}: пар {longc['pairs']}, потерь "
          f"{longc['losses']}; с контуром {longc['cyclic_losses']}/{longc['cyclic']} = "
          f"{rate_with_interval(longc['cyclic_losses'], longc['cyclic'])}, без контура "
          f"{longc['acyclic_losses']}/{longc['acyclic']} = "
          f"{rate_with_interval(longc['acyclic_losses'], longc['acyclic'])} — защита держится и на длинных "
          f"контурах, и без повторов внутри реакций, то есть повторы не причина")
    found["closureUnionLong"] = {"pairs": longc["pairs"], "losses": longc["losses"],
                                 "cyclic": longc["cyclic"], "cyclic_losses": longc["cyclic_losses"],
                                 "acyclic": longc["acyclic"], "acyclic_losses": longc["acyclic_losses"]}
    found["closureUnionSearchTargeted"] = {"nets": tgt_search["nets"],
                                           "with_closed": tgt_search["with_closed"],
                                           "pairs": tgt_search["pairs"],
                                           "losses": tgt_search["losses"],
                                           "raf_pairs": tgt_search["raf_pairs"],
                                           "raf_losses": tgt_search["raf_losses"],
                                           "not_cross": len(tgt_search["cause_not_cross"])}
    found["closureUnionSearch"] = {"nets": union_search["nets"],
                                    "with_closed": union_search["with_closed"],
                                    "pairs": union_search["pairs"],
                                    "losses": union_search["losses"],
                                    "raf_pairs": union_search["raf_pairs"],
                                    "raf_losses": union_search["raf_losses"],
                                    "not_cross": len(union_search["cause_not_cross"]),
                                    "chem": False}
    search = random_class_search()
    found["randomClassSearch"] = {"inside_a": search["inside_a"], "viol_a": search["viol_a"],
                                  "inside_b": search["inside_b"], "viol_b": search["viol_b"],
                                  "rprime_bad": search["rprime_bad"],
                                  "witness_sets": search["witness_sets"],
                                  "witness_bad": search["witness_bad"],
                                  "multi_pass": search["multi_pass"],
                                  "spont_only": search["spont_only"],
                                  "spont_viol": search["spont_viol"], "cured": search["cured"]}
    print(f"CLOSED_RAF_CLASS: случайных CRS по {search['trials']} на размер "
          f"{' и '.join(search['sizes'])} (seed {search['seed']}), перебор полный: внутри области 1176 "
          f"(«пусто по входам») сетей {search['inside_a']}, нарушений Theorem 2(ii) {search['viol_a']}; "
          f"внутри исправленной («приток только еды») сетей {search['inside_b']}, нарушений "
          f"{search['viol_b']}; причина проверена на {search['spont_only']} сетях, которые выходят из "
          f"класса ТОЛЬКО спонтанным источником: нарушают {search['spont_viol']}, снимается переносом "
          f"продукта в еду {search['cured']}; в RN из R' нарушений {search['rprime_bad']}; "
          f"свидетель из §3 сверен с LP на {search['witness_sets']} наборах, расхождений "
          f"{search['witness_bad']}"
          + (f" — первая: {search['witness_rprime'][0]['t2']}" if search['witness_rprime'] else ""))

    print(f"CLOSED_RAF_WITNESS: доказательство §3 даёт явный вектор v_i = (b+1)^(c-i) при S·v > 0 — "
          f"сверено на {total_witness + search['witness_sets']} CP-замкнутых наборах "
          f"({total_witness} у сетей прибора, {search['witness_sets']} на переборе), расхождений с "
          f"линейной программой {total_witness_bad + search['witness_bad']}; порядок r_1…r_k требовал "
          f"≥ 2 проходов на {total_multi + search['multi_pass']} наборах — на остальных он тривиален")
    if total_witness_bad + search["witness_bad"] or total_witness + search["witness_sets"] < 200:
        print(f"CLOSED_RAF_RED: конструкция из доказательства не сходится с LP "
              f"({total_witness_bad + search['witness_bad']} из "
              f"{total_witness + search['witness_sets']}) или наборов меньше 200 — значит потоковая "
              f"половина держится на решателе, а не на доказательстве")
        return 1

    cyc = cycle_search()
    found["cycleSearch"] = {k: cyc[k] for k in ("cp", "cyclic", "rprime_bad",
                                                "witness_sets", "witness_bad")}
    print(f"CLOSED_RAF_CYCLE: целевые сети с контуром m1→m2→m3→m1 ({cyc['trials']} сетей, "
          f"seed {cyc['seed']}): CP-замкнутых наборов {cyc['cp']}, из них СОДЕРЖАТ цикл по молекулам "
          f"{cyc['cyclic']}; нарушений Theorem 2(ii) в RN из R' {cyc['rprime_bad']}; свидетель из §3 "
          f"сверен на {cyc['witness_sets']} наборах, расхождений {cyc['witness_bad']}")
    if cyc["rprime_bad"] or cyc["witness_bad"]:
        print(f"CLOSED_RAF_RED: на материале с контуром конструкция разошлась — нарушений в RN из R' "
              f"{cyc['rprime_bad']}, расхождений свидетеля {cyc['witness_bad']}")
        return 1
    if not cyc["cyclic"]:
        print(f"CLOSED_RAF_RED: ни один CP-замкнутый набор не содержит цикла — проверка на контурах "
              f"вырождена, о ней нельзя говорить как о проверке")
        return 1

    print(f"CLOSED_RAF_SOURCE: первоисточник прочитан (§3, PDF стр. 3, docs/FINDING-2029.md) — "
          f"под прочтением §3 (участники, а не замыкание) замкнутых RAF {total_closed_source}, "
          f"нарушений включения {total_source_viol}")
    if args.write_baseline:
        BASELINE.write_text(json.dumps({"schema": 1, "networks": found}, ensure_ascii=False,
                                       indent=1) + "\n", encoding="utf-8")
        print(f"CLOSED_RAF_BASELINE: записано сетей {len(found)}")
        return 0

    try:
        base = json.loads(BASELINE.read_text(encoding="utf-8")).get("networks") or {}
    except (OSError, json.JSONDecodeError) as exc:
        print(f"CLOSED_RAF_RED: база чисел не читается ({exc}) — числа без храповика это проза")
        return 2
    drift = judge_baseline(found, base)
    if drift:
        print(f"CLOSED_RAF_RED: числа разошлись с базой — {len(drift)}")
        for d in drift:
            print(f"  {d}")
        return 1

    if total_rprime:
        print(f"CLOSED_RAF_RED: Theorem 2(ii) нарушена в RN, построенной из R' — {total_rprime} раз. "
              f"В этом прочтении теорема держится без условий на класс сетей (доказательство §3 не "
              f"опирается ни на что, кроме F-generated и CP), значит сломан прибор, а не теорема.")
        return 1

    if search["witness_bad"] or search["witness_sets"] < 200:
        print(f"CLOSED_RAF_RED: конструкция из доказательства §3 не сверена как следует — наборов "
              f"{search['witness_sets']} (нужно ≥ 200), расхождений {search['witness_bad']}")
        return 1
    if search["rprime_bad"]:
        print(f"CLOSED_RAF_RED: то же на случайных сетях — {search['rprime_bad']} наборов: "
              f"{search['witness_rprime'][0]['t2']}")
        return 1
    if search["viol_b"]:
        print(f"CLOSED_RAF_RED: теорема нарушена ВНУТРИ исправленной области — {search['viol_b']} из "
              f"{search['inside_b']}; тогда область названа неверно снова")
        return 1
    if search["spont_viol"] != search["cured"]:
        print(f"CLOSED_RAF_RED: причина названа неверно — из {search['spont_viol']} нарушений в классе A "
              f"переносом спонтанного продукта в еду снимается {search['cured']}")
        return 1
    if not search["inside_b"] or not search["viol_a"] or not search["spont_only"]:
        print(f"CLOSED_RAF_RED: перебор потерял зубы (внутри исправленной {search['inside_b']}, "
              f"нарушений старой области {search['viol_a']}) — «ноль внутри» тогда ничего не значит")
        return 1

    if total_strict_viol:
        print(f"CLOSED_RAF_RED: {total_strict_viol} нарушений при СТРОГОМ прочтении — "
              f"расходятся уже наши формализмы, это чинится, а не обсуждается")
        return 1
    if total_viol:
        print(f"CLOSED_RAF_SPLIT: при каталитическом прочтении замкнутости включение нарушено "
              f"{total_viol} раз (см. нарушение выше), при строгом — ни разу")
        print("  Это и есть результат: утверждение «замкнутая RAF есть организация» зависит от "
              "того, считать ли реакцию без катализатора опасной. Текст 2018 года прочитан "
              "(docs/FINDING-2030.md): CP требует «at least one catalyst», поэтому на unionNet "
              "замкнутость CP даёт {uni1,uni2}, а {a,b} организацией не является — то есть "
              "контрпример очерчивает область теоремы, а не опровергает её.")
        print("  Свидетели вне класса: unionNet (`uni3` — без катализа, со входами) и paperS3 "
              "(пример самих авторов 2004, `r3`), плюс случайный перебор показал вторую дыру в "
              "названии области — спонтанные `∅→x` с `x ∉ F` (docs/FINDING-2034.md).")
        return 0
    verdict = ("свидетель найден" if total_converse else
               "свидетеля нет: обратное на этом материале не опровергнуто")
    print(f"CLOSED_RAF_ORGANIZATION: замкнутых RAF {total_closed}, нарушений включения 0; "
          f"обратное — {verdict} (свидетелей {total_converse})")
    print("  граница: формализмы наши (checks/organization.py), текст статьи 2018 не прочитан "
          "(docs/FINDING-2028.md) — это утверждение о коде, а не о работе авторов")
    return 0


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
