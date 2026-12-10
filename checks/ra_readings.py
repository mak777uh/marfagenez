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
import re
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


def _norm(text: str) -> str:
    """Нормализация для сверки с извлечением из PDF: лигатуры раскрыты, остальное — буквы и цифры.

    В PDF математика набрана кодами шрифта (∈ → `A`, скобки → `ð Þ`), а «fl»/«fi» — лигатурами,
    поэтому сверять надо буквы, а не символы.
    """
    for fancy, plain in (("\ufb02", "fl"), ("\ufb01", "fi"), ("\ufb00", "ff"),
                         ("\ufb03", "ffi"), ("\ufb04", "ffl")):
        text = text.replace(fancy, plain)
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _pdf_text(path: pathlib.Path) -> str | None:
    """Текст PDF. `None` — библиотеки нет: тогда пин не смеет говорить «держится»."""
    opener = None
    for module in ("pymupdf", "fitz"):
        try:
            opener = __import__(module).open
            break
        except (ImportError, AttributeError):
            continue
    if opener is None:
        return None
    try:
        return "".join(page.get_text() for page in opener(str(path)))
    except Exception:  # noqa: BLE001 — файл может быть не PDF; это пропуск, а не провал
        return None


def _registry_sha(law_id: str) -> str:
    """sha256 источника по независимой записи — реестру законов."""
    try:
        data = json.loads((ROOT / "lab/laws-from-literature.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ""
    for rec in data.get("laws", []):
        if rec.get("id") == law_id:
            return str((rec.get("source") or {}).get("sha256", ""))
    return ""


def source_pin(record: dict, nets: dict, registry_sha: str | None = None) -> tuple[list[str], list[str]]:
    """Первоисточник под замком: цитата сверяется с ТЕКСТОМ PDF, а не с самой собой.

    Урок sceptic (цикл 1172). Первая версия склеивала цитаты в одну строку и искала в склейке два
    слова: цитату можно было перевернуть на противоположную («supp(R0) здесь означает замыкание
    еды»), подпись поставить на `/etc/hostname`, а свидетеля выключить удалением `reaction_name` —
    и пин печатал «держится». Поэтому требований пять, и каждое ломает свой способ подделки:

    1. `artifact` лежит внутри `papers/` (относительный путь, без `..`), его `sha256` совпадает с
       записанным — иначе цитата относится к другому файлу;
    2. тот же `sha256` стоит у статьи в реестре законов (`L-RAF-1`) — вторая, независимая запись:
       чтобы подменить источник, надо править два файла, оба под квитанциями;
    3. в цитате `RA` есть `supp(R0)` и нет слов замыкания — перевёрнутый пересказ краснеет по
       запрещённым словам, а не по отсутствию слова;
    4. те же фразы находятся в ТЕКСТЕ PDF вокруг заголовка §3: пин читает источник, а не цитату
       (нет PDF-библиотеки — честный `RA_PIN_SKIP`, а не зелёное);
    5. свидетель назван полностью (`net` + `reaction_name`), прочтения расходятся там, где
       записано, и `raf_source` совпадает с `raf_supp` на всех сетях.

    Возвращает пару (ошибки, пропуски).
    """
    import hashlib
    errors: list[str] = []
    skips: list[str] = []
    quotes = record.get("quotes") or {}
    if not quotes:
        return ["в записи нет цитат — пину нечего держать"], skips
    for key in ("RA", "informal", "F_generated"):
        if key not in quotes:
            errors.append(f"в записи нет цитаты `{key}` — пину не с чем сверять §3")
    ra = str(quotes.get("RA", ""))
    if "supp(R0)" not in ra:
        errors.append("в цитате RA нет `supp(R0)` — прочтение §3 не зафиксировано")
    for banned in ("замыкан", "closure", "cl(r", "f(r)"):
        if banned in ra.lower():
            errors.append(f"цитата RA содержит «{banned}»: это перевёрнутый пересказ — §3 берёт "
                          f"катализатор из supp(R0), участников реакций набора, а не из замыкания")
    if "involved in a reaction in R0" not in str(quotes.get("informal", "")):
        errors.append("в цитате нет «involved in a reaction in R0» — потеряно слово, которое "
                      "отличает участников от замыкания (так и разошёлся атом L-095)")

    rel = str(record.get("artifact", ""))
    artifact = ROOT / rel
    parts = pathlib.PurePosixPath(rel).parts if rel else ()
    if not rel or rel.startswith("/") or ".." in parts:
        errors.append(f"artifact {rel!r} — не относительный путь внутри репозитория: пин не может "
                      f"ссылаться на файл вне дерева")
    elif parts[0] != "papers":
        errors.append(f"artifact {rel!r} лежит вне papers/ — источники живут только там")
    confined = bool(rel) and not rel.startswith("/") and ".." not in parts and parts[:1] == ("papers",)
    want = str(record.get("sha256", ""))
    if not confined:
        pass
    elif not want:
        errors.append("в записи нет sha256 статьи — цитату нечем привязать к файлу")
    elif not artifact.is_file():
        errors.append(f"файл статьи не найден: {rel}")
    else:
        got = hashlib.sha256(artifact.read_bytes()).hexdigest()
        if got != want:
            errors.append(f"sha256 статьи не сходится: записан {want[:12]}…, на диске {got[:12]}…")
        second = _registry_sha("L-RAF-1") if registry_sha is None else registry_sha
        if not second:
            errors.append("в реестре законов у L-RAF-1 нет sha256 источника — второй записи нет, "
                          "подпись не с чем сверить")
        elif second != want:
            errors.append(f"sha256 источника расходится с реестром: в записи {want[:12]}…, в реестре "
                          f"{second[:12]}… — две записи об одном файле разошлись")
        text = _pdf_text(artifact)
        if text is None:
            skips.append("нет библиотеки для чтения PDF (pymupdf/fitz) — цитата с текстом "
                         "источника не сверена")
        else:
            norm = _norm(text)
            if _norm("Autocatalytic sets generated by a food source") not in norm:
                errors.append("в тексте PDF нет заголовка §3 — либо это не та статья, либо "
                              "извлечение сломано")
            for needle, why in ((_norm("reflexively autocatalytic (RA) for Q if for all r"),
                                 "определение RA «reflexively autocatalytic (RA)…»"),
                                (_norm("supp R0"), "`supp(R0)` в определении RA"),
                                (_norm("involved in a reaction in R0"),
                                 "пересказ «at least one molecule involved in a reaction in R0»")):
                if needle not in norm:
                    errors.append(f"в тексте PDF не найдено: {why} — цитата в записи не из этого "
                                  f"файла или извлечение сломано")

    verdict = str(record.get("verdict", ""))
    if "участв" not in verdict:
        errors.append("в `verdict` записи нет слова об участниках («участв…»): запись перестала утверждать, что §3 "
                      "берёт катализатор из участников реакций набора — это поле читается прибором, "
                      "а не для красоты")
    notes = str(record.get("note", "")).strip()
    if len(notes) < 20:
        errors.append("`note` записи пуст или короче 20 знаков — запись без объяснения, зачем она")

    witness = record.get("witness") or {}
    claimed_source = str(witness.get("source", ""))
    claimed_closure = str(witness.get("closure", ""))
    if "не raf" not in claimed_source.lower():
        errors.append(f"witness.source={claimed_source!r}: свидетель обязан утверждать «не RAF» по §3")
    if "raf" not in claimed_closure.lower() or "не raf" in claimed_closure.lower():
        errors.append(f"witness.closure={claimed_closure!r}: свидетель обязан утверждать «RAF» по "
                      f"прочтению с замыканием")
    net_name = str(witness.get("net", ""))
    reaction = str(witness.get("reaction_name", ""))
    net = nets.get(net_name)
    if not net_name or net is None:
        errors.append(f"свидетеля {net_name!r} нет среди сетей — пин не на что наложить")
    elif not reaction:
        errors.append(f"у свидетеля {net_name!r} не названа reaction_name: блок свидетеля "
                      f"выключался удалением поля (урок sceptic, цикл 1172)")
    else:
        src = raf_source(net, [reaction])
        clo = raf_foodclosure(net, [reaction])
        if src or not clo:
            errors.append(f"свидетель {net_name}: ожидалось §3=не RAF и замыкание=RAF, получено "
                          f"§3={src}, замыкание={clo} — прочтения перестали расходиться там, где "
                          f"записано, значит свидетель или детектор изменился")
    for name, n in nets.items():
        names = [r["name"] for r in n["reactions"]]
        if len(names) > MAX_REACTIONS:
            continue
        if raf_source(n, names) != raf_supp(n, names):
            errors.append(f"{name}: прочтение §3 в `organization.py` и в этом приборе разошлись "
                          f"на всём наборе реакций — две реализации одного определения")
    return errors, skips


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

    # S6 NEGATIVE: пин обязан краснеть на каждой подделке, которую нашёл sceptic (цикл 1172):
    # перевёрнутая цитата, чужой файл вместо статьи, выключенный свидетель, чужой sha256.
    try:
        record = json.loads(SOURCE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        problems.append(f"S6: запись первоисточника не читается: {exc}")
        record = None
    if record:
        witness_nets = {"minimal-food-catalyst": MINIMAL}
        serious, skips = source_pin(record, witness_nets)
        if skips:
            problems.append(f"S6 SKIP: пин не проверен — {skips}")
        if serious:
            problems.append(f"S6b NEGATIVE: пин краснеет на настоящей записи: {serious}")

        flipped = json.loads(json.dumps(record))
        flipped["quotes"]["RA"] = ("reflexively autocatalytic (RA) for Q if for all r ∈ R0 there "
                                  "exists an x ∈ supp(R0) — причём supp(R0) здесь означает "
                                  "замыкание еды F")
        if not any("перевёрнутый пересказ" in e for e in source_pin(flipped, witness_nets)[0]):
            problems.append("S6c NEGATIVE: перевёрнутая цитата («supp — это замыкание») не покраснела")

        foreign = json.loads(json.dumps(record))
        foreign["artifact"] = "/etc/hostname"
        if not any("вне дерева" in e or "вне papers/" in e for e in source_pin(foreign, witness_nets)[0]):
            problems.append("S6d NEGATIVE: artifact вне papers/ не покраснел — подпись можно "
                            "поставить на посторонний файл")

        mute = json.loads(json.dumps(record))
        mute["witness"].pop("reaction_name", None)
        if not any("не названа reaction_name" in e for e in source_pin(mute, witness_nets)[0]):
            problems.append("S6e NEGATIVE: свидетель без reaction_name не покраснел — блок "
                            "свидетеля выключается удалением поля")

        wrong = json.loads(json.dumps(record))
        wrong["sha256"] = "0" * 64
        if not any("sha256" in e for e in source_pin(wrong, witness_nets)[0]):
            problems.append("S6f NEGATIVE: чужой sha256 не покраснел — цитата не привязана к файлу")

        flipped_witness = json.loads(json.dumps(record))
        flipped_witness["witness"]["source"] = "RAF (катализатор-еда годится)"
        if not any("witness.source" in e for e in source_pin(flipped_witness, witness_nets)[0]):
            problems.append("S6h NEGATIVE: перевёрнутый witness.source не покраснел — проза свидетеля "
                            "не читается прибором")

        no_verdict = json.loads(json.dumps(record))
        no_verdict["verdict"] = "утверждение не названо"
        if not any("`verdict`" in e for e in source_pin(no_verdict, witness_nets)[0]):
            problems.append("S6i NEGATIVE: verdict без слова «участник» не покраснел")

        split = source_pin(record, witness_nets, registry_sha="0" * 64)[0]
        if not any("расходится с реестром" in e for e in split):
            problems.append("S6g NEGATIVE: расхождение с реестром законов не покраснело — подпись "
                            "можно подменить в одном файле")
    return problems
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
        pin_errors, pin_skips = source_pin(record, nets)
    except (OSError, json.JSONDecodeError) as exc:
        record, pin_errors, pin_skips = {}, [f"запись первоисточника не читается: {exc}"], []

    for name, items in found.items():
        print(f"  {name}: расхождений {len(items)}" + (f" — {items[0]}" if items else ""))
    errors, total = judge(found, baseline)
    errors = errors + pin_errors
    print(f"RA_READINGS: расхождений прочтений {total}, в базе "
          f"{baseline.get('divergences_total')}")
    for skip in pin_skips:
        print(f"RA_PIN_SKIP: {skip}")
    print("  первоисточник: §3 (PDF стр. 3) — катализатор из supp(R0), участников реакций набора; "
          + ("пин НЕ проверен (см. RA_PIN_SKIP выше)" if pin_skips and not pin_errors else
             ("пин держится" if not pin_errors else "пин НЕ держится"))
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
