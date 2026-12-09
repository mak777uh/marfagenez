#!/usr/bin/env python3
"""checks/chemoton_knockout.py — knockout подсистемы: один отказ, два формализма, вердикт назван заранее.

## Зачем

`Q-CHEMOTON` в `lab/laws-from-literature.json` — утверждение Chemoton: «метаболическая сеть,
воспроизведение шаблонов и мембрана должны работать согласованно; разрушение одной подсистемы
обнуляет остальные». До сих пор это лежало в очереди как «static half считается без прогонов мира»
(`checks/organization.py`), то есть прибор был, а замера не было.

Чек закрывает статическую половину и делает это **сразу в двух формализмах**, потому что вердикт
о необходимости зависит от определения не меньше, чем от сети:

* **COT** (Dittrich & Speroni di Fenizio 2007, `L-042`): C — организация, если Closed ∧
  SelfMaintaining (Definition 2/4/5). Definition 4 требует производства только для того, что
  **расходуется** внутри C.
* **RAF** (Hordijk & Steel 2004, `L-095`): R' — RAF, если каждая реакция катализируется молекулой
  из F(R') (RA) и каждый реагент собирается из еды (F-generated).

## Что именно режется

Knockout — не «удалить молекулу», а «убрать производство, оставить потребителей», иначе отказ
исчезает вместе с расходом и сеть ложно выживает (первая версия прототипа делала именно это).
Два уровня:

* `by: "reaction"` — убрать названные реакции (единичный отказ, генный knockout);
* `by: "producer_of"` — убрать **все** реакции, производящие молекулу, потребителей оставить
  (отказ подсистемы).

`inflow` из RAF-набора исключён (`raf_exclude`): у него нет катализатора, и RA снималась бы всегда —
это свойство краевой реакции, а не наблюдаемый отказ.

## Что чек гарантирует

1. каждая клетка таблицы `lab/chemoton-knockout.json` даёт **заранее записанный** вердикт в обоих
   формализмах; расхождение краснеет поимённо с обоими числами;
2. knockout, не убравший ни одной реакции, — красное (иначе «выжило» означает «ничего не сломали»);
3. каждая молекула из `vocabulary` покрыта клеткой уровня подсистемы — подсистему нельзя забыть;
4. прибор не может быть тривиально летальным: обязаны существовать клетки с выживанием под COT
   и под RAF, а также клетка, где формализмы расходятся (K4/K10);
5. `--selftest` держит обе стороны: настоящий реестр проходит, а подмена ожидания, пропавшая
   клетка, пустое `meaning`, неизвестный `by`, призрачное имя реакции и подменённый детектор
   краснеют **своей** причиной.

Чего чек НЕ проверяет: динамику (потоки, ёмкость ремонта, деление) — она ждёт `G002` и кампании
`CAMP-CW-2026-12`; и не утверждает ничего о реальной химии.

## Использование

    python3 checks/chemoton_knockout.py
    python3 checks/chemoton_knockout.py --selftest
    python3 checks/chemoton_knockout.py --json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REG = "lab/chemoton-knockout.json"
DETECTOR = "checks/organization.py"


def detector():
    """Тот же детектор, что стоит в гейте: не копия определений, а сам прибор."""
    spec = importlib.util.spec_from_file_location("org_detector", REPO / DETECTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def knock(net: dict, knockout: dict) -> tuple[dict, list[str]]:
    """Вернуть (сеть после отказа, имена выживших реакций для RAF)."""
    kind = knockout.get("by")
    names = list(knockout.get("names") or [])
    if kind == "reaction":
        dead = {r["name"] for r in net["reactions"] if r["name"] in names}
    elif kind == "producer_of":
        dead = {r["name"] for r in net["reactions"] if any(m in r["outputs"] for m in names)}
    else:
        raise ValueError(f"неизвестный способ отказа: {kind!r}")
    kept = dict(net, reactions=[r for r in net["reactions"] if r["name"] not in dead])
    return kept, sorted(dead)


def evaluate(reg: dict, mod=None) -> tuple[list[dict], list[str]]:
    """Посчитать все клетки таблицы. Возвращает (результаты, проблемы)."""
    mod = mod or detector()
    bad: list[str] = []
    results: list[dict] = []
    nets = reg.get("networks") or {}
    exclude = set(reg.get("raf_exclude") or [])

    for cell in reg.get("cells") or []:
        tag = cell.get("id") or "<без id>"
        name = cell.get("network")
        net = nets.get(name)
        if net is None:
            bad.append(f"{tag}: сети {name!r} нет в реестре")
            continue
        knockout = cell.get("knockout") or {}
        try:
            kept, dead = knock(net, knockout)
        except ValueError as exc:
            bad.append(f"{tag}: {exc}")
            continue
        if not dead:
            bad.append(f"{tag}: отказ {knockout} не убрал ни одной реакции — «выжило» здесь "
                       f"означает «ничего не сломали»")
            continue
        c = list(net["molecules"])
        cot = mod.organization(kept, c)
        raf_names = [r["name"] for r in kept["reactions"] if r["name"] not in exclude]
        raf = mod.raf(kept, raf_names)["RAF"]
        results.append({"id": tag, "network": name, "dead": dead,
                        "knockout": knockout, "cot": cot, "raf": raf,
                        "expect": cell.get("expect") or {},
                        "meaning": cell.get("meaning") or ""})

    for res in results:
        tag = res["id"]
        expect = res["expect"]
        for key, got in (("cot", res["cot"]), ("raf", res["raf"])):
            want = expect.get(key)
            if not isinstance(want, bool):
                bad.append(f"{tag}: ожидание {key} не задано булевым значением "
                           f"(получено {want!r}) — вердикт не назван заранее")
            elif got != want:
                bad.append(f"{tag}: {key} = {got}, ожидалось {want} при отказе "
                           f"{res['dead']} ({res['meaning'][:60]}...)")
        if len(res["meaning"].strip()) < 20:
            bad.append(f"{tag}: смысл клетки не назван словами (нужно объяснение, что "
                       f"именно проверяется)")

    ids = [r["id"] for r in results]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        bad.append(f"повторяющиеся id клеток: {dupes}")

    # Покрытие словаря подсистем: каждую молекулу обязана резать хотя бы одна клетка.
    for mol in sorted((reg.get("vocabulary") or {})):
        covered = any(mol in (r["knockout"].get("names") or []) for r in results)
        if not covered:
            bad.append(f"молекула {mol!r} из vocabulary не режется ни одной клеткой — "
                       f"подсистему можно забыть, и чек промолчит")

    # Прибор не должен быть тривиально летальным: выживание обязано быть видно.
    if not any(r["cot"] for r in results):
        bad.append("ни одна клетка не выжила под COT — прибор только хоронит и выживание "
                   "не отличает")
    if not any(r["raf"] for r in results):
        bad.append("ни одна клетка не выжила под RAF — прибор только хоронит и выживание "
                   "не отличает")
    if not any(r["cot"] != r["raf"] for r in results):
        bad.append("нет ни одной клетки, где формализмы расходятся — тогда выбор определения "
                   "на вердикт не влияет и замер ничего не говорит")
    return results, bad


def load() -> dict:
    return json.loads((REPO / REG).read_text(encoding="utf-8"))


def selftest() -> list[str]:
    problems: list[str] = []
    reg = load()
    _, bad = evaluate(reg)
    if bad:
        problems.append("настоящий реестр не проходит собственную проверку: %s" % "; ".join(bad[:2]))

    def mutated(fn) -> list[str]:
        clone = json.loads(json.dumps(reg))
        fn(clone)
        return evaluate(clone)[1]

    # C1: перевёрнутое ожидание на выжившей клетке обязано покраснеть.
    surv = next((i for i, c in enumerate(reg["cells"])
                 if c["expect"]["cot"] and c["expect"]["raf"]), None)
    if surv is None:
        problems.append("в реестре нет клетки с выживанием в обоих формализмах — "
                        "контроль ожидания не проверен")
    elif not mutated(lambda d: d["cells"][surv]["expect"].update(cot=False)):
        problems.append("перевёрнутое ожидание COT не краснеет")

    # C2: клетки, где формализмы расходятся, — смысл замера; потерять их все нельзя незаметно.
    # Одну убирать бессмысленно: пока жива вторая, сторож молчит (найдено на первом прогоне).
    divergent = [i for i, c in enumerate(reg["cells"]) if c["expect"]["cot"] != c["expect"]["raf"]]
    if not divergent:
        problems.append("в реестре нет ни одной клетки с расхождением формализмов")
    elif not mutated(lambda d: [d["cells"].pop(i) for i in reversed(divergent)]):
        problems.append("все клетки с расхождением убраны, а сторож молчит")

    # C3: покрытие словаря — убрать клетку уровня подсистемы для шаблона.
    tmpl = next((m for m in (reg.get("vocabulary") or {}) if m == "t"), None)
    if tmpl is None:
        problems.append("в vocabulary нет шаблона t — контроль покрытия не проверен")
    else:
        idx = next((i for i, c in enumerate(reg["cells"])
                    if c["knockout"].get("by") == "producer_of"
                    and tmpl in c["knockout"].get("names", [])), None)
        if idx is None:
            problems.append("нет клетки producer_of для t")
        elif not mutated(lambda d: d["cells"].pop(idx)):
            problems.append("незакрытая подсистема (пропала клетка producer_of t) не краснеет")

    # C4: призрачное имя реакции — иначе отказ тихо пустой.
    if not mutated(lambda d: d["cells"][0]["knockout"].update(names=["нет-такой"])):
        problems.append("отказ по несуществующей реакции не краснеет")

    # C5: неизвестный способ отказа.
    if not mutated(lambda d: d["cells"][0]["knockout"].update(by="почти")):
        problems.append("неизвестный способ отказа не краснеет")

    # C6: клетка без смысла.
    if not mutated(lambda d: d["cells"][0].update(meaning="")):
        problems.append("клетка без объяснения не краснеет")

    # C7: ожидание снято — вердикт не назван заранее.
    if not mutated(lambda d: d["cells"][0]["expect"].pop("raf")):
        problems.append("снятое ожидание RAF не краснеет")

    # C8: подменённый детектор — выживание исчезает, клетки обязаны покраснеть.
    if surv is not None:
        mod = detector()
        mod.organization = lambda *a, **k: False
        _, bad_sab = evaluate(reg, mod=mod)
        if not bad_sab:
            problems.append("детектор, всегда говорящий «не организация», не краснеет")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Knockout подсистемы Chemoton в двух формализмах")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--json", action="store_true", help="печать таблицы клеток как JSON")
    args = parser.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("chemoton_knockout selftest %s"
              % ("passed" if not problems else "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    try:
        reg = load()
    except (OSError, json.JSONDecodeError) as exc:
        print(f"CHEMOTON-KNOCKOUT: не читается {REG}: {exc}")
        return 2
    results, bad = evaluate(reg)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    if bad:
        print(f"CHEMOTON-KNOCKOUT: {len(bad)} проблем")
        for b in bad[:20]:
            print(f"  {b}")
        return 1
    fatal_both = sum(1 for r in results if not r["cot"] and not r["raf"])
    diverge = [r["id"] for r in results if r["cot"] != r["raf"]]
    if not args.json:
        for r in results:
            spec = ",".join((f"prod:{n}" if r["knockout"].get("by") == "producer_of" else n)
                            for n in r["knockout"].get("names") or [])
            print(f"  {r['id']:4s} {r['network']:9s} отказ {spec:14s} "
                  f"COT={'жива' if r['cot'] else 'гибель':5s} RAF={'жива' if r['raf'] else 'гибель'}")
    print("CHEMOTON-KNOCKOUT: клеток %d, гибель под обоими формализмами %d, расхождение %s"
          % (len(results), fatal_both, ", ".join(diverge) or "нет"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
