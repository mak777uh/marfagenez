#!/usr/bin/env python3
"""checks/chemoton_knockout.py — knockout подсистемы: один отказ, два формализма, вердикт назван заранее.

## Зачем

`Q-CHEMOTON` в `lab/laws-from-literature.json` — утверждение Chemoton: «метаболическая сеть,
воспроизведение шаблонов и мембрана должны работать согласованно; разрушение одной подсистемы
обнуляет остальные». Статическая половина считается без прогонов мира, и судить её надо сразу двумя
формализмами, потому что вердикт о необходимости зависит от определения не меньше, чем от сети:

* **COT** (Dittrich & Speroni di Fenizio 2007, `L-042`): C — организация, если Closed ∧
  SelfMaintaining (Definition 2/4/5). Definition 4 требует производства только для того, что
  **расходуется** внутри C.
* **RAF** (Hordijk & Steel 2004, `L-095`): R' — RAF, если каждая реакция катализируется молекулой
  из F(R') (RA) и каждый реагент собирается из еды (F-generated).

## Что именно режется

Knockout — не «удалить молекулу», а «убрать производство, оставить потребителей», иначе отказ
исчезает вместе с расходом и сеть ложно выживает. Два уровня:

* `by: "reaction"` — убрать названные реакции (единичный отказ, генный knockout);
* `by: "producer_of"` — убрать **все** реакции, производящие молекулу, потребителей оставить
  (отказ подсистемы). Что сняты именно все производители, проверяется по сети, а не по совпадению
  строк.

`inflow` из RAF-набора исключён (`raf_exclude`): у него нет катализатора, и RA снималась бы всегда —
это свойство краевой реакции, а не наблюдаемый отказ.

## Вакуум: почему «снять всё» — не «жива»

`Closed` и `SelfMaintaining` — утверждения вида «для всех включённых реакций», и на **пустом**
множестве реакций они истинны вакуумно; `raf()` по пустому списку тоже возвращает `True`. Поэтому
клетка, снявшая все реакции, докладывала бы выживание под обоими формализмами — то есть «гибель»
перестала бы отличаться от «ничего не осталось». Такая клетка теперь красная, и это отдельный
контроль (находка `sceptic`, цикл 1148).

## Что чек гарантирует

1. каждая клетка таблицы `lab/chemoton-knockout.json` даёт **заранее записанный** вердикт в обоих
   формализмах; расхождение краснеет поимённо с обоими числами;
2. отказ, не убравший ни одной реакции, — красное; отказ, уничтоживший всю сеть, — тоже красное
   (вакуумная истина не вердикт);
3. каждая молекула из `vocabulary` существует в сети и покрыта клеткой `producer_of`, снимающей
   **все** её производства — подсистему нельзя ни забыть, ни объявить покрытой совпадением строк;
4. каждая объявленная сеть используется хотя бы одной клеткой — иначе резерв можно убрать бесследно;
5. прибор не может быть тривиально летальным: обязаны существовать клетки с выживанием под COT и под
   RAF, а также клетка, где формализмы расходятся (иначе выбор определения на вердикт не влияет);
6. **печать таблицы** — `sha256` канонической записи вердиктов. Закон `L-CHEMOTON-1` сверяет её в
   `verify`, поэтому подмена содержания клетки (а не только числа в сводке) краснит перепрогон: без
   печати клетки `K1`/`K2` можно было поменять отказами, и строка вывода оставалась байт-в-байт той
   же (находка `sceptic`);
7. `--selftest` держит обе стороны: настоящий реестр проходит, а подмена ожидания, пропавшая клетка,
   снятая сеть, повтор id, призрачная молекула, отказ-пустышка и подменённый детектор (включая
   половину `raf`) краснеют **своей** причиной, а не трейсбеком.

Чего чек НЕ проверяет: динамику (потоки, ёмкость ремонта, деление) — она ждёт `G002` и кампании
`CAMP-CW-2026-12`; и не утверждает ничего о реальной химии. Текст `meaning` и `statement` закона
содержательно не сверяются — это названная граница, а не забывчивость.

## Использование

    python3 checks/chemoton_knockout.py
    python3 checks/chemoton_knockout.py --selftest
    python3 checks/chemoton_knockout.py --json
"""
from __future__ import annotations

import argparse
import hashlib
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
    """Вернуть (сеть после отказа, имена снятых реакций)."""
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


def table_digest(results: list[dict]) -> str:
    """Печать таблицы: что именно посчитано, а не только сколько."""
    payload = [[r["id"], r["network"], r["knockout"], r["dead"], r["cot"], r["raf"]]
               for r in results]
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def evaluate(reg: dict, mod=None) -> tuple[list[dict], list[str]]:
    """Посчитать все клетки таблицы. Возвращает (результаты, проблемы)."""
    mod = mod or detector()
    bad: list[str] = []
    results: list[dict] = []
    nets = reg.get("networks") or {}
    exclude = set(reg.get("raf_exclude") or [])
    cells = reg.get("cells") or []
    if not cells:
        return [], ["в реестре нет ни одной клетки — проверять нечего"]

    for cell in cells:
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
        if not kept["reactions"]:
            bad.append(f"{tag}: отказ {dead} уничтожил всю сеть — Closed и SelfMaintaining на "
                       f"пустом множестве реакций истинны вакуумно, поэтому «жива» здесь не вердикт")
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

    # Каждая объявленная сеть обязана кем-то использоваться: иначе «резерв», объявленный в реестре,
    # можно удалить бесследно, и ничто этого не заметит.
    used = {r["network"] for r in results}
    for name in sorted(nets):
        if name not in used:
            bad.append(f"сеть {name!r} объявлена, но не используется ни одной клеткой — "
                       f"её содержимое ничем не закреплено")

    # Покрытие словаря: молекула существует в сети И есть клетка producer_of, снимающая ВСЕ её
    # производства. Совпадение строк не считается покрытием (находка sceptic).
    known_mols: set[str] = set()
    for net in nets.values():
        known_mols |= set(net.get("molecules") or [])
    for mol in sorted((reg.get("vocabulary") or {})):
        if mol not in known_mols:
            bad.append(f"молекула {mol!r} из vocabulary отсутствует во всех сетях — покрытие "
                       f"фиктивно")
            continue
        covered = False
        for res in results:
            if res["knockout"].get("by") != "producer_of":
                continue
            if mol not in (res["knockout"].get("names") or []):
                continue
            producers = {x["name"] for x in nets[res["network"]]["reactions"]
                         if mol in x["outputs"]}
            if producers and producers <= set(res["dead"]):
                covered = True
                break
        if not covered:
            bad.append(f"молекула {mol!r}: нет клетки producer_of, снимающей все её производства — "
                       f"уровень подсистемы не проверен")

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

    def cells() -> list[dict]:
        return reg.get("cells") or []

    def mutated(fn) -> list[str]:
        clone = json.loads(json.dumps(reg))
        fn(clone)
        return evaluate(clone)[1]

    def mutated_with(fn, needle: str, mod=None) -> list[str]:
        """Контроль обязан краснеть СВОЕЙ причиной, а не соседним правилом."""
        clone = json.loads(json.dumps(reg))
        fn(clone)
        try:
            got = evaluate(clone, mod=mod)[1]
        except Exception as exc:  # noqa: BLE001 — трейсбек вместо диагноза сам по себе дефект
            return [f"контроль уронил прибор: {type(exc).__name__}: {exc}"]
        return got if any(needle in msg for msg in got) else []

    _, bad = evaluate(reg)
    if bad:
        problems.append("настоящий реестр не проходит собственную проверку: %s" % "; ".join(bad[:2]))
    if not cells():
        return problems + ["в реестре нет клеток — контроли не на чем строить"]

    # C1: перевёрнутое ожидание на выжившей клетке обязано покраснеть.
    surv = next((i for i, c in enumerate(cells())
                 if (c.get("expect") or {}).get("cot") and (c.get("expect") or {}).get("raf")), None)
    if surv is None:
        problems.append("в реестре нет клетки с выживанием в обоих формализмах — "
                        "контроль ожидания не проверен")
    elif not mutated(lambda d: d["cells"][surv]["expect"].update(cot=False)):
        problems.append("перевёрнутое ожидание COT не краснеет")

    # C2: пропажа ВСЕХ клеток расхождения обязана краснеть правилом о расхождении. Убирать одну
    # бессмысленно (жива вторая), поэтому проверяется и подменой детектора, где расхождения нет.
    divergent = [i for i, c in enumerate(cells())
                 if (c.get("expect") or {}).get("cot") != (c.get("expect") or {}).get("raf")]
    if not divergent:
        problems.append("в реестре нет ни одной клетки с расхождением формализмов")
    elif not mutated_with(lambda d: [d["cells"].pop(i) for i in reversed(divergent)],
                          "расходятся"):
        problems.append("все клетки с расхождением убраны, а правило о расхождении молчит")
    flat = detector()
    flat.raf = lambda net, names=None: {"RA": True, "F_generated": True, "RAF":
                                        flat.organization(net, net["molecules"])}
    if not mutated_with(lambda d: None, "расходятся", mod=flat):
        problems.append("детектор, у которого RAF совпадает с COT, не краснит правило о расхождении")

    # C3: покрытие словаря — пропавшая клетка уровня подсистемы для шаблона.
    if "t" not in (reg.get("vocabulary") or {}):
        problems.append("в vocabulary нет шаблона t — контроль покрытия не проверен")
    else:
        idx = next((i for i, c in enumerate(cells())
                    if (c.get("knockout") or {}).get("by") == "producer_of"
                    and "t" in ((c.get("knockout") or {}).get("names") or [])), None)
        if idx is None:
            problems.append("нет клетки producer_of для t")
        elif not mutated_with(lambda d: d["cells"].pop(idx), "все её производства"):
            problems.append("незакрытая подсистема (пропала клетка producer_of t) не краснеет")

    # C4: призрачная молекула — покрытие не должно закрываться совпадением строк.
    ghost = "z-нет-в-сети"
    if not mutated_with(lambda d: d.setdefault("vocabulary", {}).update({ghost: "призрак"}),
                        "отсутствует во всех сетях"):
        problems.append("молекула vocabulary, которой нет в сети, не краснеет")

    # C5: отказ-пустышка (ни одной реакции) и отказ, уничтоживший сеть целиком (вакуумная истина).
    if not mutated_with(lambda d: d["cells"][0]["knockout"].update(names=["нет-такой"]),
                        "не убрал ни одной реакции"):
        problems.append("отказ по несуществующей реакции не краснеет")
    base_name = next(iter(reg.get("networks") or {}), None)
    all_names = [r["name"] for r in (reg.get("networks") or {}).get(base_name, {}).get("reactions", [])]
    if not mutated_with(lambda d: d["cells"].append(
            {"id": "C-ВСЁ", "network": base_name,
             "knockout": {"by": "reaction", "names": list(all_names)},
             "expect": {"cot": True, "raf": True},
             "meaning": "контрольный отказ, снимающий сеть целиком"}),
            "уничтожил всю сеть"):
        problems.append("отказ, снимающий всю сеть, не краснеет (вакуумная истина проходит)")

    # C6: сеть без клеток и повтор id.
    if not mutated_with(lambda d: d["networks"].update(
            {"unused": json.loads(json.dumps(d["networks"][base_name]))}),
            "не используется ни одной клеткой"):
        problems.append("объявленная, но неиспользуемая сеть не краснеет")
    if not mutated_with(lambda d: d["cells"].append(json.loads(json.dumps(d["cells"][0]))),
                        "повторяющиеся id клеток"):
        problems.append("повтор id клеток не краснеет")

    # C7: клетка без смысла, снятое ожидание, неизвестный способ отказа.
    if not mutated_with(lambda d: d["cells"][0].update(meaning=""), "смысл клетки не назван"):
        problems.append("клетка без объяснения не краснеет")
    if not mutated_with(lambda d: d["cells"][0]["expect"].pop("raf"), "не задано булевым"):
        problems.append("снятое ожидание RAF не краснеет")
    if not mutated_with(lambda d: d["cells"][0]["knockout"].update(by="почти"),
                        "неизвестный способ отказа"):
        problems.append("неизвестный способ отказа не краснеет")
    if not mutated_with(lambda d: d["cells"][0].update(network="нет-такой"),
                        "нет в реестре"):
        problems.append("клетка с несуществующей сетью не краснеет")

    # C8: подменённый детектор — обе половины, не только organization.
    dead_mod = detector()
    dead_mod.organization = lambda *a, **k: False
    if not mutated_with(lambda d: None, "не выжила под COT", mod=dead_mod):
        problems.append("детектор, всегда говорящий «не организация», не краснит сторож COT")
    dead_raf = detector()
    dead_raf.raf = lambda net, names=None: {"RA": False, "F_generated": False, "RAF": False}
    if not mutated_with(lambda d: None, "не выжила под RAF", mod=dead_raf):
        problems.append("детектор, всегда говорящий «не RAF», не краснит сторож RAF")

    # C9: печать таблицы обязана меняться от смысла, а не только от числа клеток.
    results, _ = evaluate(reg)
    base_digest = table_digest(results)
    swapped = json.loads(json.dumps(reg))
    if len(swapped["cells"]) >= 2:
        a, b = swapped["cells"][0], swapped["cells"][1]
        a["knockout"], b["knockout"] = b["knockout"], a["knockout"]
        swapped_results, swapped_bad = evaluate(swapped)
        if swapped_bad:
            problems.append("обмен отказами между клетками краснит по другой причине — "
                            "печать проверить нельзя")
        elif table_digest(swapped_results) == base_digest:
            problems.append("печать таблицы не меняется при обмене смыслом клеток — "
                            "закон не заметит подмены")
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
    print("ПЕЧАТЬ ТАБЛИЦЫ: %s" % table_digest(results))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
