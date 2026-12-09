#!/usr/bin/env python3
"""checks/verus_core_parity.py — паритет «закон Verus ↔ код core»: у каждой функции есть вердикт.

## Зачем

§3 T7 плана: для каждого закона Verus нужен либо двойник в `core` с parity-тестом, либо честная пометка
«закон об абстрактной модели». Без машинной записи это решается «по удобству»: берутся три закона, для
которых двойник уже есть, и двенадцать забываются.

Реестр — `lab/verus-core-parity.json`. Он строится из двух файлов: `verus/integer_laws.rs` (что доказано) и
`core/src/bridge.rs` (что реально вызывается из Rust и какие тесты это проверяют).

## Что проверяет

1. **полнота:** на каждую функцию `rust_*` в Verus есть запись; и наоборот, в записях нет лишних имён;
2. **вердикт двойника:** `twin` требует, чтобы `pub fn lean_<имя>` действительно был в `bridge.rs`, а
   названный тест — в файле;
3. **пометка:** `abstract` требует непустую причину;
4. **сила проверки:** `differential` значит, что тест сравнивает значения (имя содержит `agrees`);
   `reachability` — только достижимость символа. Храповик `differential_baseline`: число
   дифференциальных проверок не должно уменьшаться — иначе «упрочнение» тихо откатывается;
5. **долг назван словами:** у каждой `reachability` есть `why_not_differential` — почему сверки
   значений нет. Без этого «только достижимость» — просто слово, и долг исчезает из памяти.

Чего чек НЕ проверяет: правильность самих формул и совпадение значений — это дело differential-тестов,
которые запускает `cargo test`, а не этот чек.

## Использование

    python3 checks/verus_core_parity.py
    python3 checks/verus_core_parity.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REG = "lab/verus-core-parity.json"


def parse(reg: dict, verus_text: str, bridge_text: str) -> list[str]:
    bad: list[str] = []
    laws = reg.get("laws") or []
    if not laws:
        return ["в реестре нет ни одной записи"]

    in_verus = sorted(re.findall(r'fn (rust_\w+)', verus_text))
    registered = [l.get("function") for l in laws]
    seen: set[str] = set()
    for fn in registered:
        if fn in seen:
            bad.append(f"{fn}: две записи на одну функцию — вердикт неоднозначен")
        seen.add(fn)

    for fn in in_verus:
        if fn not in registered:
            bad.append(f"{fn}: есть в Verus, но нет записи в {REG} — вердикт не назван")
    for fn in registered:
        if fn not in in_verus:
            bad.append(f"{fn}: запись есть, а функции в Verus нет")

    diff = 0
    for law in laws:
        tag = law.get("function") or "<без имени>"
        verdict = law.get("verdict")
        if verdict not in ("twin", "abstract"):
            bad.append(f"{tag}: вердикт {verdict!r} не из списка (twin|abstract)")
            continue
        if not law.get("reason"):
            bad.append(f"{tag}: причина не названа")
        if verdict == "abstract":
            # Причину abstract проверяет общее правило выше: пустая причина уже названа строкой
            # «причина не названа». Второй `bad.append` на то же условие недостижим отдельно и
            # удалён (цикл 1152) — правило, которое нельзя включить по одному, не правило.
            continue
        name = tag[len("rust_"):]
        if f"pub fn lean_{name}" not in bridge_text:
            bad.append(f"{tag}: вердикт twin, но pub fn lean_{name} в bridge.rs не найден")
        test = law.get("test")
        if test:
            tfile, tname = test
            if not (REPO / tfile).exists():
                bad.append(f"{tag}: файл теста не существует — {tfile}")
            elif f"fn {tname}" not in bridge_text:
                bad.append(f"{tag}: тест {tname} в {tfile} не найден")
        strength = law.get("strength")
        if strength not in ("differential", "reachability", None):
            bad.append(f"{tag}: сила проверки {strength!r} не из списка")
        if strength == "differential":
            if not test or "agree" not in test[1]:
                bad.append(f"{tag}: заявлена дифференциальная проверка, а тест не про сравнение")
            else:
                diff += 1
        if strength == "reachability" and not (law.get("why_not_differential") or "").strip():
            bad.append(f"{tag}: только достижимость, и не сказано, почему дифференциальной сверки нет")
    base = reg.get("differential_baseline")
    if base is None:
        bad.append("в реестре нет differential_baseline — храповик не работает")
    elif diff < base:
        bad.append(f"дифференциальных проверок стало {diff}, а база {base} — откат")
    return bad


def load():
    return json.loads((REPO / REG).read_text(encoding="utf-8"))


def selftest() -> list[str]:
    problems: list[str] = []
    if not (REPO / "verus/integer_laws.rs").exists() or not (REPO / "core/src/bridge.rs").exists():
        return ["нет verus/integer_laws.rs или core/src/bridge.rs — проверять нечего"]
    reg = load()
    verus = (REPO / "verus/integer_laws.rs").read_text(encoding="utf-8")
    bridge = (REPO / "core/src/bridge.rs").read_text(encoding="utf-8")

    if parse(reg, verus, bridge):
        problems.append("настоящий реестр не проходит собственную проверку: %s"
                        % "; ".join(parse(reg, verus, bridge)[:2]))

    def mutated(fn) -> list[str]:
        clone = json.loads(json.dumps(reg))
        fn(clone)
        return parse(clone, verus, bridge)

    def mutated_with(fn, needle: str, verus_text: str = verus) -> list[str]:
        """Контроль обязан краснеть СВОЕЙ причиной, а не соседним правилом (урок цикла 1145)."""
        clone = json.loads(json.dumps(reg))
        fn(clone)
        got = parse(clone, verus_text, bridge)
        return got if any(needle in msg for msg in got) else []

    def drop_last(d):
        d["laws"].pop()

    if not mutated(drop_last):
        problems.append("функция, удалённая из реестра, не краснеет")
    if not mutated(lambda d: d["laws"].append(dict(d["laws"][0]))):
        problems.append("дубликат записи не краснеет")
    # Вердикт мутируем у reachability-записи: у differential подмена вердикта уменьшает счёт
    # храповика, и красное приходило бы от храповика, а не от правила (находка sceptic).
    reach_idx = next((i for i, l in enumerate(reg["laws"])
                      if l.get("strength") == "reachability"), None)
    if reach_idx is None:
        problems.append("в реестре нет reachability-записи — контроль вердикта не проверен")
    elif not mutated(lambda d: d["laws"][reach_idx].update(verdict="почти")):
        problems.append("неизвестный вердикт не краснеет")
    victim = next(l["function"] for l in reg["laws"]
                  if l["verdict"] == "twin" and l.get("strength") == "differential")
    stripped = bridge.replace("pub fn lean_" + victim[len("rust_"):], "pub fn gone_by_selftest")
    if stripped == bridge:
        problems.append("selftest: не удалось убрать обёртку двойника — контроль не проверен")
    elif not parse(reg, verus, stripped):
        problems.append("twin без обёртки в bridge.rs не краснеет")
    if not mutated(lambda d: d["laws"][1].update(reason="")):
        problems.append("запись без причины не краснеет")
    abstract_idx = next((i for i, l in enumerate(reg["laws"])
                         if l.get("verdict") == "abstract"), None)
    if abstract_idx is None:
        problems.append("в реестре нет abstract-записи — контроль причины не проверен")
    elif not mutated(lambda d: d["laws"][abstract_idx].update(reason="")):
        problems.append("abstract без причины не краснеет")
    if not mutated(lambda d: d.update(differential_baseline=99)):
        problems.append("храповик: занижённое число differential не краснеет")
    reach = [l for l in reg["laws"] if l.get("strength") == "reachability"]
    if not reach:
        problems.append("в реестре нет ни одной reachability-записи — контроль ниже не проверен")
    elif not mutated(lambda d: d["laws"][reg["laws"].index(reach[0])].update(why_not_differential="")):
        problems.append("reachability без причины не краснеет")

    # Семь правил, которые до цикла 1152 выключались без единого красного (список sceptic).
    if not mutated_with(
            lambda d: d["laws"].append({"function": "rust_НЕТ-ТАКОЙ", "verdict": "abstract",
                                        "reason": "функции нет в Verus"}),
            "а функции в Verus нет"):
        problems.append("запись на несуществующую функцию не краснеет")
    diff_idx = next((i for i, l in enumerate(reg["laws"])
                     if l.get("strength") == "differential" and l.get("test")), None)
    if diff_idx is None:
        problems.append("в реестре нет differential-записи с тестом — контроли теста не проверены")
    else:
        if not mutated_with(lambda d: d["laws"][diff_idx]["test"].__setitem__(
                0, "core/src/НЕТ-ТАКОГО.rs"), "файл теста не существует"):
            problems.append("тест в несуществующем файле не краснеет")
        if not mutated_with(lambda d: d["laws"][diff_idx]["test"].__setitem__(
                1, "gone_agrees_by_selftest"), "не найден"):
            problems.append("названный тест, которого нет в bridge.rs, не краснеет")
    if reach:
        r_idx = reg["laws"].index(reach[0])
        if not mutated_with(lambda d: d["laws"][r_idx].update(strength="почти"),
                            "сила проверки"):
            problems.append("сила проверки вне списка не краснеет")
        if not mutated_with(lambda d: d["laws"][r_idx].update(strength="differential"),
                            "не про сравнение"):
            problems.append("differential без сравнения значений не краснеет")
    if not mutated_with(lambda d: d.pop("differential_baseline", None),
                        "нет differential_baseline"):
        problems.append("отсутствие храповика не краснеет")
    # Причина abstract: после снятия дубля контроль обязан целиться в правило «причина не названа».
    abstract_idx = next((i for i, l in enumerate(reg["laws"]) if l.get("verdict") == "abstract"), None)
    if abstract_idx is not None and not mutated_with(
            lambda d: d["laws"][abstract_idx].update(reason=""), "причина не названа"):
        problems.append("abstract без причины не краснеет правилом «причина не названа»")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Паритет законов Verus и кода core")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("verus_core_parity selftest %s"
              % ("passed" if not problems else "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    try:
        reg = load()
    except (OSError, json.JSONDecodeError) as e:
        print(f"VERUS↔CORE: не читается {REG}: {e}")
        return 1
    verus = (REPO / "verus/integer_laws.rs").read_text(encoding="utf-8")
    bridge = (REPO / "core/src/bridge.rs").read_text(encoding="utf-8")
    bad = parse(reg, verus, bridge)
    laws = reg["laws"]
    diff = sum(1 for l in laws if l.get("strength") == "differential")
    reach = sum(1 for l in laws if l.get("strength") == "reachability")
    abstract = sum(1 for l in laws if l.get("verdict") == "abstract")
    if not bad:
        print("VERUS↔CORE: %d функций Verus; двойник + differential %d, только достижимость %d, "
              "abstract %d (база differential %d)"
              % (len(laws), diff, reach, abstract, reg.get("differential_baseline")))
        return 0
    print(f"VERUS↔CORE: {len(bad)} проблем")
    for b in bad[:20]:
        print(f"  {b}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
