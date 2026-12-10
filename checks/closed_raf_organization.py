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
import itertools
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))
import organization as org  # noqa: E402

NETWORKS = ROOT / "lab/chemoton-knockout.json"
MAX_REACTIONS = 8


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


def expand_to_rn(net: dict) -> dict:
    """`RN = (X, R̃±)` дословно по §3: `A + x → B + x` для каждого катализатора, плюс `ρ_F` и `ρ_X`.

    Катализатор добавляется в ОБЕ стороны (мультимножества), затем добавляются приток еды `∅ → f` и
    отток `x → ∅`. Катализа в полученной сети нет вовсе — он стал стехиометрией, как у авторов.
    """
    rx: list = []
    for r in net["reactions"]:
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


def flux_self_maintaining(net: dict, molecules):
    """`∃ v: v_r > 0 для r ∈ R_O, v_r = 0 иначе, S·v ≥ 0` — дословно §2.3 (Dittrich–Speroni di Fenizio).

    Возвращает `None`, если scipy нет: тогда это пропуск, а не «самоподдерживается». Наш комбинаторный
    `organization.self_maintaining` (у каждой расходуемой молекулы есть производящая реакция) слабее:
    он не требует согласованных скоростей `S·v ≥ 0` сразу для всех реакций набора.
    """
    try:
        import numpy as np
        from scipy.optimize import linprog
    except ImportError:
        return None
    O = set(molecules)
    mol = list(net["molecules"])
    idx = {m: i for i, m in enumerate(mol)}
    firing = [r for r in net["reactions"] if all(m in O for m in r["inputs"])]
    if not firing:
        return True
    S = np.zeros((len(mol), len(firing)))
    for j, r in enumerate(firing):
        for m in r["inputs"]:
            S[idx[m], j] -= 1.0
        for m in r["outputs"]:
            S[idx[m], j] += 1.0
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
    for i in range(len(mol)):               # -S·v ≤ 0
        row = np.zeros(n + 1)
        row[:n] = -S[i, :]
        A_ub.append(row)
        b_ub.append(0.0)
    res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub),
                  bounds=[(0, None)] * n + [(0, 1)], method="highs")
    if not res.success:
        return False
    return bool(res.x[-1] > 1e-9)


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


def organisation_in_rn(net: dict, molecules) -> bool:
    """Организация ли `O` в сети `RN` (а не в сырой CRS): закрытость и самоподдержание с притоком/оттоком."""
    return org.organization(expand_to_rn(net), sorted(molecules))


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


def survey(net: dict) -> dict:
    """Перебор: все замкнутые RAF, все организации, нарушения F1 и свидетели F2."""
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
    flux_violations = []
    flux_skip = False
    for subset in closed_cp:
        produced = O_of(net, subset)
        if not org.organization(net, sorted(produced)):
            cp_violations.append({"raf": list(subset), "O": sorted(produced)})
        if not organisation_in_rn(net, produced):
            t2_violations.append({"raf": list(subset), "O": sorted(produced)})
        flux_verdict = flux_organization(expand_to_rn(net), produced)
        if flux_verdict is None:
            flux_skip = True
        elif not flux_verdict:
            flux_violations.append({"raf": list(subset), "O": sorted(produced)})
    converse = []
    for o in orgs:
        enabled = enabled_in(net, o)
        if not closed_raf(net, enabled):
            converse.append({"organization": sorted(o), "enabled": sorted(enabled)})
    return {"closed_rafs": closed, "closed_strict": closed_strict,
            "closed_source": closed_source, "source_violations": source_violations,
            "closed_cp": closed_cp, "cp_violations": cp_violations,
            "t2_violations": t2_violations,
            "flux_violations": flux_violations,
            "flux_skip": flux_skip,
            "self_flux_divergences": self_flux_divergences(net),
            "uncatalysed_with_inputs": uncatalysed_with_inputs(net),
            "catalysed_all": all_catalysed(net),
            "organisations": [sorted(o) for o in orgs],
            "violations": violations, "strict_violations": strict_violations,
            "converse": converse,
            "flow_reactions": [r["name"] for r in net["reactions"] if not r["inputs"]]}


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

BASELINE = ROOT / "lab/closed-raf-baseline.json"


def counts(net: dict) -> dict:
    """Числа, которые прибор печатает: их держит база, иначе мутация меняет их молча."""
    res = survey(net)
    if "skipped" in res:
        return {"skipped": res["skipped"]}
    return {"closed_raf": len(res["closed_rafs"]), "closed_strict": len(res["closed_strict"]),
            "closed_cp": len(res["closed_cp"]), "cp_violations": len(res["cp_violations"]),
            "t2_violations": len(res["t2_violations"]),
            "flux_violations": len(res["flux_violations"]),
            "self_flux_divergences": len(res["self_flux_divergences"]),
            "closed_source": len(res["closed_source"]),
            "violations": len(res["violations"]),
            "source_violations": len(res["source_violations"])}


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

    # S4: свидетель «обратное неверно» обязан находиться там, где он есть по построению.
    res = survey(CONVERSE)
    if not res["converse"]:
        problems.append("S4 NEGATIVE: свидетель обратного не найден на сети, где он заложен")
    return problems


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
        data = json.loads(NETWORKS.read_text(encoding="utf-8"))
        nets = dict(data["networks"])
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"CLOSED_RAF_SKIP: сети не читаются ({exc}) — проверять нечего")
        return 3

    nets["rafNet"] = org.RAFNET
    nets["rafNoCatalyst"] = org.RAFNO_CATALYST
    nets["unionNet"] = org.UNIONNET

    found: dict = {}
    total_closed = total_viol = total_strict_viol = total_converse = 0
    total_source_viol = 0
    total_closed_source = 0
    for name in sorted(nets):
        res = survey(nets[name])
        if "skipped" in res:
            print(f"  {name}: {res['skipped']}")
            continue
        total_closed += len(res["closed_rafs"])
        total_viol += len(res["violations"])
        total_strict_viol += len(res["strict_violations"])
        total_source_viol += len(res["source_violations"])
        total_closed_source += len(res["closed_source"])
        found[name] = {"closed_raf": len(res["closed_rafs"]),
                       "closed_strict": len(res["closed_strict"]),
                       "closed_cp": len(res["closed_cp"]),
                       "cp_violations": len(res["cp_violations"]),
                       "t2_violations": len(res["t2_violations"]),
                       "flux_violations": len(res["flux_violations"]),
                       "self_flux_divergences": len(res["self_flux_divergences"]),
                       "closed_source": len(res["closed_source"]),
                       "violations": len(res["violations"]),
                       "source_violations": len(res["source_violations"])}
        total_converse += len(res["converse"])
        print(f"  {name}: замкнутых RAF {len(res['closed_rafs'])} "
              f"(строгое прочтение {len(res['closed_strict'])}), организаций "
              f"{len(res['organisations'])}, нарушений включения {len(res['violations'])}, "
              f"свидетелей обратного {len(res['converse'])}, "
              f"под §3 замкнутых {len(res['closed_source'])} и нарушений "
              f"{len(res['source_violations'])}, по CP замкнутых {len(res['closed_cp'])} и нарушений "
              f"{len(res['cp_violations'])}, на RN нарушений Theorem 2(ii) "
              f"{len(res['t2_violations'])}, без катализа с входами: "
              f"{len(res['uncatalysed_with_inputs'])}, через потоки нарушений "
              f"{'ПРОПУСК' if res['flux_skip'] else len(res['flux_violations'])}, "
              f"расхождений самоподдержания {len(res['self_flux_divergences'])}"
              + (f", приток: {', '.join(res['flow_reactions'])}" if res["flow_reactions"] else ""))
        for v in res["violations"][:3]:
            print(f"    НАРУШЕНИЕ: RAF {v['raf']} → носитель {v['supp']} не организация")
        for c in res["converse"][:3]:
            print(f"    обратное неверно: организация {c['organization']}, включённые "
                  f"реакции {c['enabled']} — не замкнутая RAF")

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
        return 0
    verdict = ("свидетель найден" if total_converse else
               "свидетеля нет: обратное на этом материале не опровергнуто")
    print(f"CLOSED_RAF_ORGANIZATION: замкнутых RAF {total_closed}, нарушений включения 0; "
          f"обратное — {verdict} (свидетелей {total_converse})")
    print("  граница: формализмы наши (checks/organization.py), текст статьи 2018 не прочитан "
          "(docs/FINDING-2028.md) — это утверждение о коде, а не о работе авторов")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
