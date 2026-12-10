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
    converse = []
    for o in orgs:
        enabled = enabled_in(net, o)
        if not closed_raf(net, enabled):
            converse.append({"organization": sorted(o), "enabled": sorted(enabled)})
    return {"closed_rafs": closed, "closed_strict": closed_strict,
            "closed_source": closed_source, "source_violations": source_violations,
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
                       "closed_source": len(res["closed_source"]),
                       "violations": len(res["violations"]),
                       "source_violations": len(res["source_violations"])}
        total_converse += len(res["converse"])
        print(f"  {name}: замкнутых RAF {len(res['closed_rafs'])} "
              f"(строгое прочтение {len(res['closed_strict'])}), организаций "
              f"{len(res['organisations'])}, нарушений включения {len(res['violations'])}, "
              f"свидетелей обратного {len(res['converse'])}, "
              f"под §3 замкнутых {len(res['closed_source'])} и нарушений "
              f"{len(res['source_violations'])}"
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
