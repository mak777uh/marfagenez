#!/usr/bin/env python3
"""checks/net_diff.py — сверка «структура ↔ динамика» на ОДНОЙ сети (S3-мост, RAF-DET).

## Три ответа на одном объекте

1. **Python-детектор** (`checks/organization.py`, COT Definition 2/4/5 дословно —
   `docs/audit/COT-2026-12-08.md` §2) на экспорт-сети `cot-world.json`
   (`tools/net_export.py`): множество C = {energy, substrate, integrity}.
2. **Lean-вердикты** — ЯВНАЯ ТАБЛИЦА (выбор, см. «Почему таблица»), закреплённая
   теоремами `laws/Medium/Organization.lean` (каждый вердикт — `decide`-доказанная
   теорема с местом): на КОНТРАКТНЫХ сетях `rafNet`/`rafNoCatalyst`/`unionNet`.
   Стороной моста «одна сеть» служит `rafNet`: его JSON-экспорт структурно
   сверяется с Lean-инстансом по списку реакций (имена/входы/выходы/катализаторы),
   затем Python-детектор и Lean обязаны дать один ответ на каждой из 6 строк.
3. **Динамика движка** — замороженные вердикты FINDING-CW2-BOUNDARY-THRESHOLD
   (порог P* = 400, мир pays_from_flow, initial_energy = 0; Rust-прогон —
   `core/tests/cot_bridge.rs`, зелёный в сьюте). Сеть при ЛЮБОЙ цене одна и та же
   (цена в экспорт не входит — носитель объявлен), поэтому детектор обязан
   отвечать «организация» при P = 300/500/600, а движок — жить/умереть:
   P=300 жива на 500 шагов, P=500/600 — смерть на шаге 1.

**Результат моста (если зелено):** «структурная замкнутость не есть
жизнеспособность» — измерение на одном объекте в двух формализмах: структура
говорит «организация» при любой цене, динамика умирает при P ≥ 400.

## Почему таблица, а не кодогенерация Lean

Сгенерировать Lean-инстанс из JSON и прогнать `decide` — значит завести
`lake build` в preflight-путь (минуты, хрупкая сборка на 8 ГБ RAM) ради
вердиктов, которые УЖЕ закреплены теоремами в репо (они не «чужие числа», а
принятые проверки L-ORG). Таблица ниже — их ровная проекция с местом в файле;
её дрейф ловится тестом `laws` (и сам `net_diff` краснеет, если теорема
переименована). Кодогенерация остаётся возможным апгрейдом прибора, не заменой.

## Негативный контроль

`--selftest`: подмена (сеть без катализатора / сеть с лишним стоком) обязана
краснить ПО ИМЕНИ случая; сверка с Lean-таблицей на подменённой сети — тоже.

## Коды возврата

0 — зелено (мост измерен); 1 — красное (поимённо); 2 — судить нельзя
(нет сети/артефакта). `--preflight` — только дешёвая часть (без требования
results/cot-bridge/nets — их создаёт net_export; отсутствуют → rc=2, не красное).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from organization import RAFNET as LEAN_RAFNET, RAFNO_CATALYST as LEAN_NOCA, UNIONNET, organization, raf

ROOT = Path(__file__).resolve().parent.parent
NETS = ROOT / "results" / "cot-bridge" / "nets"

# --- Lean-вердикты (явная таблица; каждый — decide-теорема с местом) ---
LEAN: dict[tuple[str, str], bool] = {
    ("rafNet", "food,a,b"): True,          # raf_organization (:616)
    ("rafNet", "a,b"): False,              # raf_without_food_not_organization (:622)
    ("rafNet", "food,b"): True,            # raf_food_b_organization (:627)
    ("rafNoCatalyst", "food,b"): False,    # raf_catalyst_dropped_rejects (:634)
    ("unionNet", "a"): True,               # union_left_organization (:656)
    ("unionNet", "a,b"): False,            # closed_not_monotone_in_set (:393)
}

NETS_BY_NAME = {"rafNet": LEAN_RAFNET, "rafNoCatalyst": LEAN_NOCA, "unionNet": UNIONNET}

# Ручная таблица (3-5 случаев) с ОЖИДАЕМЫМ ответом и причиной по определениям.
MANUAL = [
    ("rafNet", "food,a,b", True,
     "Def 2: приток даёт пищу в C; Def 4: a расходуется и производится (raf1/raf3), b — raf2; замкнуто и самоподдержано"),
    ("rafNet", "a,b", False,
     "Def 2 нарушено: приток (∅→food) активен всегда и выносит food наружу C"),
    ("rafNoCatalyst", "food,b", False,
     "Def 2: raf3 без катализатора активна в C=[food,b] и выносит a наружу"),
    ("unionNet", "a,b", False,
     "Def 2: uni3 включается ровно при расширении до [a,b] и выносит c (замыкание не монотонно)"),
]

# Экспорт с ценой в структуре (PREREG-COT-PRICE-EXPORT): цена -> «организация» в
# токенной кодировке. Кратностная обязана отвечать True везде (P1) — это и проверяется.
PRICE_ENCODING = [(300, True), (400, True), (500, False), (600, False)]

# Замороженные вердикты движка (FINDING-CW2-BOUNDARY-THRESHOLD; Rust: cot_bridge.rs).
ENGINE = [
    (300, {"alive": True, "death_step": None}),
    (500, {"alive": False, "death_step": 1}),
    (600, {"alive": False, "death_step": 1}),
]


def structural_match(net: dict, lean_net: dict) -> list[str]:
    """Структурное соответствие JSON-сети и Lean-инстанса (одна сеть — два языка)."""
    bad = []
    for key in ("molecules", "food"):
        if sorted(net[key]) != sorted(lean_net[key]):
            bad.append(f"{key}: {net[key]} != Lean {lean_net[key]}")
    lr = {r["name"]: r for r in lean_net["reactions"]}
    jr = {r["name"]: r for r in net["reactions"]}
    if sorted(lr) != sorted(jr):
        bad.append(f"реакции: {sorted(jr)} != Lean {sorted(lr)}")
    for name in sorted(set(lr) & set(jr)):
        for key in ("inputs", "outputs", "catalysts"):
            if sorted(jr[name][key]) != sorted(lr[name][key]):
                bad.append(f"{name}.{key}: {jr[name][key]} != Lean {lr[name][key]}")
    return bad


def _net_export_module():
    """tools/net_export.py как модуль: кодировки цены берутся из одного места."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("net_export", ROOT / "tools" / "net_export.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def export_nets_to(path: Path) -> None:
    """Сети для preflight: генерируем net_export во временный каталог (без results)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "net_export", ROOT / "tools" / "net_export.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    path.mkdir(parents=True, exist_ok=True)
    for net in (mod.cot_world(), mod.raf_net(), mod.raf_no_catalyst(), mod.union_net()):
        (path / f"{net['name']}.json").write_text(
            json.dumps(net, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_diff(preflight: bool, nets: Path | None = None) -> tuple[int, list[str]]:
    global NETS
    mod_price = _net_export_module()
    if nets is not None:
        NETS = nets
    red: list[str] = []
    # (1) Структурное соответствие JSON ↔ Lean (одна сеть в двух формализмах)
    for name, lean_net in NETS_BY_NAME.items():
        path = NETS / f"{name}.json"
        if not path.exists():
            if preflight:
                # Сети генерируются прибором во временный каталог: preflight
                # не зависит от артефактов results/ (PROTOCOL §13).
                export_nets_to(NETS)
            if not path.exists():
                return 2, [f"rc=2: сети {NETS.name} не генерируются — не хватает tools/net_export.py"]
        net = json.loads(path.read_text(encoding="utf-8"))
        bad = structural_match(net, lean_net)
        if bad:
            red.extend(f"СТРУКТУРА {name}: {b}" for b in bad)
    # (2) Детектор против Lean-таблицы: 6/6 на тех же сетях
    for (net_name, c_str), want in LEAN.items():
        got = organization(NETS_BY_NAME[net_name], c_str.split(","))
        if got != want:
            red.append(f"NET-DIFF ({net_name}, C=[{c_str}]): детектор {got}, Lean {want} — "
                       "расхождение формализмов на одной сети")
    # (3) Ручная таблица (3-5 случаев) — ожидаемый ответ по определениям
    for net_name, c_str, want, why in MANUAL:
        got = organization(NETS_BY_NAME[net_name], c_str.split(","))
        if got != want:
            red.append(f"РУЧНОЙ ({net_name}, C=[{c_str}]): детектор {got}, ожидание {want} — {why}")
    # (4) Динамика движка против структуры: та же сеть при любой цене — «организация»
    cot = json.loads((NETS / "cot-world.json").read_text(encoding="utf-8"))
    verdicts = []
    for price, engine in ENGINE:
        org = organization(cot, cot["molecules"])
        verdicts.append((price, org, engine))
        if not org:
            red.append(f"СТРУКТУРА cot-world при P={price}: детектор говорит «не организация» — "
                       "цена в сеть не входит, детектор обязан говорить «организация» "
                       "при любой цене; если он различает цены — экспорт врёт, ищи в носителе")
    # (6) Альтернативный экспорт: цена В СТРУКТУРЕ. Две кодировки одного и того же
    # мира (docs/PREREG-COT-PRICE-EXPORT.md, прогнозы P1-P2):
    #   кратность — вид повторён в `repair`; словарь видов её не видит, поэтому
    #               вердикт обязан не зависеть от цены (P1);
    #   токены    — платёж входит отдельными видами `pay01…`; нехватка видна, и
    #               вердикт меняется ровно на `P* = I/w` (P2). Порог при этом
    #               ВНЕСЁН в кодировку (`k = w·P/0.05`, `M = I/0.05`), поэтому
    #               совпадение с динамикой — перевод арифметики, а не вывод.
    # Провал P1 (кратностная кодировка различает цены) — находка против носителя.
    price_verdicts = []
    for price, want_tokens in PRICE_ENCODING:
        mult = mod_price.cot_world_price_multiplicity(price)
        tok = mod_price.cot_world_price_tokens(price)
        got_mult = organization(mult, mult["molecules"])
        got_tok = organization(tok, tok["molecules"])
        price_verdicts.append((price, got_mult, got_tok))
        if not got_mult:
            red.append(f"НОСИТЕЛЬ P={price}: кратностная кодировка говорит «не организация» — "
                       "словарь видов обязан не видеть кратность; если видит, цена всё же "
                       "входит в структуру и часть FINDING-COT-BRIDGE неверна")
        if got_tok != want_tokens:
            red.append(f"КОДИРОВКА P={price}: токены {got_tok}, заморожено {want_tokens} — "
                       "порог I/w разошёлся с кодировкой; искать в кодировке, не в прогнозе")
    if preflight:
        # Дешёвая часть закончена: вердикты движка приходят из Rust-теста (не preflight).
        return (1 if red else 0), red
    # (5) Мост: структура «организация» при любой цене, динамика — жизнь/смерть.
    for price, org, engine in verdicts:
        if org == engine["alive"] and price != 300:
            red.append(f"МОСТ P={price}: детектор {org} совпал с движком {engine} — "
                       "не празднуй: либо цена всё же вошла в сеть (носитель врёт), "
                       "либо порог ушёл; сверка FINDING-CW2-BOUNDARY-THRESHOLD")
    if not all(v[1] for v in verdicts):
        red.append("СТРУКТУРА: детектор обязан говорить «организация» на всех трёх ценах "
                   "(сеть одна при любой цене); got: "
                   + ", ".join(f"P={p}:{v[1]}" for p, _, _ in [] or verdicts))
    if not (verdicts[0][2]["alive"] and not verdicts[1][2]["alive"] and not verdicts[2][2]["alive"]):
        red.append("ДВИЖОК: замороженная картина нарушена — мир обязан жить при P=300 "
                   "и умереть на шаге 1 при P=500/600; got: "
                   + ", ".join(f"P={v[0]}:{v[2]}" for v in verdicts))
    if red:
        return 1, red
    print("net_diff: одна сеть, три формализма согласны — детектор «организация» при "
          "P=300/500/600; движок: 300 жива@500, 500/600 смерть@1 (порог 400). "
          "«Структурная замкнутость не есть жизнеспособность» — измерение, не риторика.")
    print("  цена в структуре: кратность невидима словарю видов (организация везде), "
          "токены различают ровно на P* = I/w — порог внесён кодировкой, а не выведен: "
          + ", ".join(f"P={p}: mult={m}, tok={tk}" for p, m, tk in price_verdicts))
    print(f"  Lean-вердиктов сверено: {len(LEAN)}; ручных случаев: {len(MANUAL)}; "
          f"RAF на rafNet-ядре: {raf(LEAN_RAFNET, ['raf1', 'raf2', 'raf3'])['RAF']}, "
          f"на cot-world (без катализаторов): RAF=false — процессы мира оплачены, не катализированы.")
    return 0, red


def selftest() -> int:
    """Обе стороны: подмена краснеет поимённо (в памяти, без дерева)."""
    fail: list[str] = []
    # P1: сверка с Lean-таблицей зелена на эталонных сетях
    for (net_name, c_str), want in LEAN.items():
        got = organization(NETS_BY_NAME[net_name], c_str.split(","))
        if got != want:
            fail.append(f"P1 ({net_name}, C=[{c_str}]): {got} != Lean {want}")
    # P2 (негативный, поимённо): rafNoCatalyst обязан отличаться от rafNet
    if organization(LEAN_NOCA, ["food", "b"]) == organization(LEAN_RAFNET, ["food", "b"]):
        fail.append("P2 NEGATIVE (rafNoCatalyst): снятие катализатора не меняет вердикт детектора")
    # P3 (негативный, поимённо): подменённая сеть (лишний сток, выносящий вид) обязана разорвать закрытость
    planted = {"molecules": ["food", "a"], "food": ["food"],
               "reactions": [
                   {"name": "inflow", "inputs": [], "outputs": ["food"], "catalysts": []},
                   {"name": "raf1", "inputs": ["food"], "outputs": ["a"], "catalysts": ["a"]},
                   {"name": "bad", "inputs": ["a"], "outputs": ["alien"], "catalysts": []}]}
    if organization(planted, ["food", "a"]):
        fail.append("P3 NEGATIVE (planted bad→alien): реакция, выносящая alien наружу C, "
                    "обязана разорвать Closed — детектор пропустил")
    # P4: мост-логика: детектор «организация» при трёх ценах (сеть одна), движок — нет
    prices = [p for p, _ in ENGINE]
    if prices != [300, 500, 600]:
        fail.append(f"P4: замороженные точки движка {prices} != [300, 500, 600]")
    # P5 (обе стороны, поимённо): ЦЕНА В СТРУКТУРЕ (PREREG-COT-PRICE-EXPORT).
    mod = _net_export_module()
    # (а) токены: при P=500 платёж не покрыт притоком; если дать запас звеньев —
    # тот же мир обязан стать организацией. Значит вердикт держится на замкнутости
    # по платежу, а не на самой цене.
    tok_poor = mod.cot_world_price_tokens(500)
    if organization(tok_poor, tok_poor["molecules"]):
        fail.append("P5a NEGATIVE (tokens, P=500): требуемых звеньев больше, чем даёт "
                    "приток, а детектор говорит «организация» — нехватка платежа не видна")
    tok_rich = mod.cot_world_price_tokens(500)
    tok_rich["molecules"] = (["energy", "substrate", "integrity"]
                             + [f"pay{i:02d}" for i in range(1, 61)])
    for r in tok_rich["reactions"]:
        if r["name"] == "inflow_energy":
            r["outputs"] = [f"pay{i:02d}" for i in range(1, 61)]
    if not organization(tok_rich, tok_rich["molecules"]):
        fail.append("P5a POSITIVE (tokens, P=500 + запас звеньев): платёж покрыт, а "
                    "детектор говорит «не организация» — вердикт держится не на замкнутости")
    # (б) кратность: вердикт обязан не зависеть от того, сколько раз повторён реагент
    cheap, dear = mod.cot_world_price_multiplicity(20), mod.cot_world_price_multiplicity(600)
    if organization(cheap, cheap["molecules"]) != organization(dear, dear["molecules"]):
        fail.append("P5b NEGATIVE (multiplicity): вердикт зависит от кратности реагента — "
                    "словарь видов видит величину, носитель в FINDING-COT-BRIDGE неверен")
    if fail:
        print("net_diff --selftest: КРАСНОЕ:")
        for f in fail:
            print(f"  FAIL {f}")
        return 1
    print("net_diff --selftest: зелено (P1-P5, обе стороны, негативные поимённо)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true", help="фикстуры в памяти, дерево не читается")
    ap.add_argument("--nets", default=None, metavar="DIR",
                    help="каталог сетей (по умолчанию results/cot-bridge/nets)")
    ap.add_argument("--preflight", action="store_true",
                    help="только дешёвая часть (без движок-артефакта); отсутствует сеть → rc=2")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    rc, red = run_diff(preflight=args.preflight,
                       nets=Path(args.nets) if args.nets else None)
    for r in red:
        print(f"  RED {r}")
    if rc == 0 and not args.preflight:
        pass
    return rc


if __name__ == "__main__":
    sys.exit(main())
