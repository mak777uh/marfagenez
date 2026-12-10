#!/usr/bin/env python3
"""checks/ra_readings.py — два прочтения RA под одним именем: считаем, где вердикты расходятся.

## Долг, который этот прибор закрывает

В дереве живут два детектора RAF, и они по-разному отвечают на вопрос «откуда может взяться
катализатор реакции»:

* `checks/raf_kauffman.py` — катализатор обязан лежать в `supp(R')`, то есть среди молекул, которые
  участвуют в реакциях набора (входы ∪ выходы). Так написан алгоритм γ (ReduceToRA) и так записано
  в `L-RAF-1`.
* `checks/organization.py` — катализатор обязан лежать в `F(R)`, то есть в замыкании food под
  реакциями набора; еда входит туда по определению.

Разница видна на минимальной сети: если реакция `∅ → a` катализируется молекулой `food` из food-множества,
то `supp = {a}` (food в реакциях не участвует) и первое прочтение говорит «не RAF», а `F(R) = {food, a}`
и второе говорит «RAF». Два вердикта об одном и том же наборе — и оба уже используются в Lean,
реестре и отчётах.

Решать, какое прочтение «настоящее», по пересказу было нельзя — и **текст прочитан** (цикл 1170,
§3, PDF стр. 3, `docs/FINDING-2029.md`). Дословно: «reflexively autocatalytic (RA) for Q if for all
r ∈ R0 there exists an x ∈ supp(R0) : (x, r) ∈ C», и пересказ самих авторов: «every reaction is
catalysed by at least one molecule **involved in a reaction in R0**». `supp(R0)` — участники реакций
набора, а не замыкание еды. Значит судит прочтение `raf_kauffman` (`supp`), а прочтение
`organization.py` (катализатор из `F(R)`) — **другой формализм под тем же именем RA**, а не второе
равноправное чтение. Пересказ атома `L-095` («либо в food set F, либо произведена другой реакцией из
R'») с §3 расходится: он шире, он и породил расхождение.

Поэтому прибор делает две вещи: считает расхождения (храповик ниже остаётся — прочтение с замыканием
продолжает жить в `checks/organization.py::raf` и в замерах 1120–1169) и **прибивает первоисточник**:
`lab/ra-source.json` хранит цитату, место и sha256 файла статьи, а `source_pin()` проверяет, что файл
на диске — та самая статья, что цитата цела и что прочтение §3 в `organization.py::raf_source`
совпадает с прочтением `raf_supp` этого прибора. Пока пина нет, «верно прочтение X» — утверждение о
нашем коде; с пином — утверждение о §3.

## Что считается

Для каждой сети перебираются все непустые подмножества реакций и сравниваются вердикты
`RAF_supp` и `RAF_foodclosure` (условие F-generated у обоих одинаковое). Печатаются расхождения
поимённо, а их число сверяется с `lab/ra-readings.json`:

* расхождений **больше** базы — красное: появилось новое место, где имя RA означает разное;
* **меньше** — тоже красное: база, которая не следует за фактом, становится ложью (тот же храповик,
  что у `gate_coverage_fresh`).

## Границы

Прибор не решает, какое прочтение верно, и не переписывает детекторы: он называет расхождение и его
цену. Пока текст Hordijk–Steel не прочитан целиком, перенос «верного» прочтения в код был бы выдачей
пересказа за источник.

## Использование

    python3 checks/ra_readings.py
    python3 checks/ra_readings.py --write-baseline
    python3 checks/ra_readings.py --selftest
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

BASELINE = ROOT / "lab/ra-readings.json"
SOURCE = ROOT / "lab/ra-source.json"
NETWORKS = ROOT / "lab/chemoton-knockout.json"
MAX_REACTIONS = 8

#: Минимальный свидетель расхождения: катализатор — еда, в реакциях не участвует.
MINIMAL = {
    "molecules": ["food", "a"],
    "food": ["food"],
    "reactions": [{"name": "r1", "inputs": [], "outputs": ["a"], "catalysts": ["food"]}],
}


def supp(net: dict, names) -> set:
    """`supp(R')` — молекулы, участвующие в реакциях набора (входы ∪ выходы)."""
    out: set = set()
    chosen = set(names)
    for r in net["reactions"]:
        if r["name"] in chosen:
            out.update(r["inputs"])
            out.update(r["outputs"])
    return out


def raf_supp(net: dict, names) -> bool:
    """Прочтение `raf_kauffman`: катализатор из `supp(R')`."""
    names = set(names)
    chosen = [r for r in net["reactions"] if r["name"] in names]
    if not chosen:
        return False
    support = supp(net, names)
    ra = all(any(c in support for c in r["catalysts"]) for r in chosen)
    fr = org.closure_of_food(net, chosen, list(net["food"]))
    fgen = all(all(m in fr for m in r["inputs"]) for r in chosen)
    return ra and fgen


def raf_foodclosure(net: dict, names) -> bool:
    """Прочтение `organization.py`: катализатор из `F(R)` (замыкание еды)."""
    names = list(names)
    if not names:
        return False
    return bool(org.raf(net, names)["RAF"])


def raf_source(net: dict, names) -> bool:
    """Прочтение §3 первоисточника: катализатор из `supp(R')` — участников реакций набора."""
    names = list(names)
    if not names:
        return False
    return bool(org.raf_source(net, names)["RAF"])


def source_pin(record: dict, nets: dict) -> list[str]:
    """Первоисточник под замком: файл тот, цитата цела, две реализации §3 сходятся.

    Три требования:
    1. `artifact` на диске имеет записанный `sha256` — иначе цитата относится к другой статье;
    2. в цитате есть `supp(R0)` и слова «involved in a reaction in R0» — именно они отделяют
       участников от замыкания, и именно их пересказ атома `L-095` потерял;
    3. на записанном свидетеле прочтение §3 говорит «не RAF», а замыкание — «RAF»; и `raf_source`
       (`organization.py`) совпадает с `raf_supp` (этот прибор) на всех сетях.
    """
    import hashlib
    errors: list[str] = []
    if not record.get("quotes"):
        errors.append("в записи нет цитат — пину нечего держать")
        return errors
    joined = " ".join(record["quotes"].values())
    if "supp(R0)" not in joined:
        errors.append("в цитате нет `supp(R0)` — прочтение §3 не зафиксировано")
    if "involved in a reaction in R0" not in joined:
        errors.append("в цитате нет «involved in a reaction in R0» — потеряно слово, которое "
                      "отличает участников от замыкания (так и разошёлся атом L-095)")
    artifact = ROOT / record.get("artifact", "")
    want = record.get("sha256", "")
    if not want:
        errors.append("в записи нет sha256 статьи — цитату нечем привязать к файлу")
    elif not artifact.is_file():
        errors.append(f"файл статьи не найден: {record.get('artifact')}")
    else:
        got = hashlib.sha256(artifact.read_bytes()).hexdigest()
        if got != want:
            errors.append(f"sha256 статьи не сходится: записан {want[:12]}…, на диске {got[:12]}…")
    witness = record.get("witness") or {}
    net = nets.get(witness.get("net", ""))
    reaction = witness.get("reaction_name", "")
    if net is None:
        errors.append(f"свидетеля {witness.get('net')!r} нет среди сетей — пин не на что наложить")
    elif reaction:
        src = raf_source(net, [reaction])
        clo = raf_foodclosure(net, [reaction])
        if src or not clo:
            errors.append(f"свидетель {witness.get('net')}: ожидалось §3=не RAF и замыкание=RAF, "
                          f"получено §3={src}, замыкание={clo} — прочтения перестали расходиться "
                          f"там, где записано, значит свидетель или детектор изменился")
    for name, n in nets.items():
        names = [r["name"] for r in n["reactions"]]
        if len(names) > MAX_REACTIONS:
            continue
        if raf_source(n, names) != raf_supp(n, names):
            errors.append(f"{name}: прочтение §3 в `organization.py` и в этом приборе разошлись "
                          f"на всём наборе реакций — две реализации одного определения")
    return errors


def divergences(net: dict) -> list[str]:
    """Наборы реакций, где два прочтения дают разные вердикты (поимённо)."""
    names = [r["name"] for r in net["reactions"]]
    if len(names) > MAX_REACTIONS:
        return []
    out = []
    for k in range(1, len(names) + 1):
        for subset in itertools.combinations(sorted(names), k):
            left = raf_supp(net, subset)
            right = raf_foodclosure(net, subset)
            if left != right:
                out.append(f"{'+'.join(subset)}: supp={left}, F(R)={right}")
    return out


def collect() -> dict[str, list[str]]:
    nets = {"minimal-food-catalyst": MINIMAL,
            "rafNet": org.RAFNET, "rafNoCatalyst": org.RAFNO_CATALYST,
            "unionNet": org.UNIONNET}
    try:
        data = json.loads(NETWORKS.read_text(encoding="utf-8"))
        nets.update(data["networks"])
    except (OSError, KeyError, json.JSONDecodeError):
        pass
    return {name: divergences(net) for name, net in sorted(nets.items())}


def judge(found: dict[str, list[str]], baseline: dict) -> tuple[list[str], int]:
    errors: list[str] = []
    total = sum(len(v) for v in found.values())
    base_total = int(baseline.get("divergences_total", -1))
    base_map = baseline.get("divergences") or {}
    if base_total < 0:
        errors.append("в базе нет divergences_total — сравнивать не с чем")
    elif total > base_total:
        errors.append(f"расхождений {total}, в базе {base_total}: появилось новое место, где имя RA "
                      f"означает разное — назови его и обнови базу осознанно")
    elif total < base_total:
        errors.append(f"расхождений {total}, в базе {base_total}: база отстала от факта — "
                      f"опусти её (--write-baseline), иначе она врёт")
    for name, items in found.items():
        if name not in base_map:
            errors.append(f"сеть {name} появилась в наборе после записи базы — обнови базу")
        elif len(items) != len(base_map[name]):
            errors.append(f"{name}: расхождений {len(items)}, в базе {len(base_map[name])}")
    return errors, total


def selftest() -> list[str]:
    problems: list[str] = []

    # S1: минимальный свидетель обязан расходиться — иначе прибор не видит саму разницу.
    d = divergences(MINIMAL)
    if len(d) != 1:
        problems.append(f"S1: на минимальной сети ожидалось 1 расхождение, получено {len(d)}: {d}")
    if d and "supp=False" not in d[0]:
        problems.append(f"S1b: минимальный свидетель назван неверно: {d[0]}")

    # S2 NEGATIVE: там, где еда участвует в реакции, прочтения обязаны сойтись. Если разойдутся
    # и здесь, прибор ловит не разницу прочтений, а что-то ещё.
    agree = {"molecules": ["food", "a"], "food": ["food"],
             "reactions": [{"name": "r1", "inputs": ["food"], "outputs": ["a"],
                            "catalysts": ["food"]}]}
    if divergences(agree):
        problems.append(f"S2 NEGATIVE: прочтения разошлись там, где еда участвует в реакции: "
                        f"{divergences(agree)}")

    # S3: пустой набор не RAF ни в одном прочтении (предикат не должен быть тривиально истинным).
    if raf_supp(MINIMAL, []) or raf_foodclosure(MINIMAL, []):
        problems.append("S3: пустой набор признан RAF — вердикт тривиален")

    # S4 NEGATIVE: храповик обязан краснеть в обе стороны.
    found = {"x": ["a+b: supp=True, F(R)=False"]}
    errs, _ = judge(found, {"divergences_total": 2, "divergences": {"x": ["a+b: supp=True, F(R)=False"]}})
    if not any("отстала" in e for e in errs):
        problems.append("S4 NEGATIVE: база больше факта не краснеет")
    errs, _ = judge(found, {"divergences_total": 0, "divergences": {"x": []}})
    if not any("появилось новое" in e for e in errs):
        problems.append("S4b NEGATIVE: факт больше базы не краснеет")

    # S5: прочтение §3 обязано отвергать катализатор, которого нет среди участников реакций набора.
    if raf_source(MINIMAL, ["r1"]):
        problems.append("S5: прочтение §3 приняло катализатор-еду, не участвующую в реакциях набора")
    if raf_source(MINIMAL, ["r1"]) and not raf_supp(MINIMAL, ["r1"]):
        problems.append("S5b: raf_supp и raf_source разошлись на минимальном свидетеле")

    # S6 NEGATIVE: пин обязан краснеть, если цитата потеряла слово «участвует в реакции R0» —
    # ровно это и случилось с пересказом атома L-095.
    try:
        record = json.loads(SOURCE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        problems.append(f"S6: запись первоисточника не читается: {exc}")
        record = None
    if record:
        witness_nets = {"minimal-food-catalyst": MINIMAL}
        serious = source_pin(record, witness_nets)
        if serious:
            problems.append(f"S6b NEGATIVE: пин краснеет на настоящей записи: {serious}")
        loose = json.loads(json.dumps(record))
        loose["quotes"]["informal"] = "every reaction is catalysed by some molecule"
        if not any("involved in a reaction in R0" in e for e in source_pin(loose, witness_nets)):
            problems.append("S6c NEGATIVE: потеря слова «involved in a reaction in R0» не покраснела")
        wrong = json.loads(json.dumps(record))
        wrong["sha256"] = "0" * 64
        if not any("sha256" in e for e in source_pin(wrong, witness_nets)):
            problems.append("S6d NEGATIVE: чужой sha256 не покраснел — цитата не привязана к файлу")
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Два прочтения RA: где вердикты расходятся")
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("ra_readings selftest %s" % ("passed" if not problems else
                                           "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    found = collect()
    total = sum(len(v) for v in found.values())
    if args.write_baseline:
        payload = {"schema": 1, "note": "храповик: расхождения прочтений RA считаются, а не терпятся",
                   "divergences_total": total, "divergences": found}
        BASELINE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"RA_READINGS: база записана, расхождений {total}")
        return 0

    try:
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"RA_READINGS_RED: база не читается: {exc}")
        return 2

    nets = {"minimal-food-catalyst": MINIMAL, "rafNet": org.RAFNET,
            "rafNoCatalyst": org.RAFNO_CATALYST, "unionNet": org.UNIONNET}
    try:
        nets.update(json.loads(NETWORKS.read_text(encoding="utf-8"))["networks"])
    except (OSError, KeyError, json.JSONDecodeError):
        pass
    try:
        record = json.loads(SOURCE.read_text(encoding="utf-8"))
        pin_errors = source_pin(record, nets)
    except (OSError, json.JSONDecodeError) as exc:
        record, pin_errors = {}, [f"запись первоисточника не читается: {exc}"]

    for name, items in found.items():
        print(f"  {name}: расхождений {len(items)}" + (f" — {items[0]}" if items else ""))
    errors, total = judge(found, baseline)
    errors = errors + pin_errors
    print(f"RA_READINGS: расхождений прочтений {total}, в базе "
          f"{baseline.get('divergences_total')}")
    print("  первоисточник: §3 (PDF стр. 3) — катализатор из supp(R0), участников реакций набора; "
          "пин " + ("держится" if not pin_errors else "НЕ держится")
          + (f" — {record.get('locator')}" if record.get("locator") else ""))
    if errors:
        print(f"RA_READINGS_RED: {len(errors)}")
        for e in errors:
            print(f"  {e}")
        return 1
    print("RA_READINGS: состав совпадает с базой; имя RA расходится ровно там, где записано")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
