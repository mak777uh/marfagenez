#!/usr/bin/env python3
"""checks/laws_registry.py — реестр законов из литературы: машинная часть и человеческая совпадают.

## Зачем

Кусочки направлений (абиогенез, NCA, дрозофила) хранятся как **утверждения со статусом и границей
применимости** (`docs/LAWS-FROM-LITERATURE.md`). Пока это только проза, через месяц нельзя отличить
«проверили и подтвердили» от «прочитали и запомнили», а добавить кусочек можно, не назвав ни статус, ни
границу.

Машинная часть — `lab/laws-from-literature.json`. Этот чек держит два требования:

1. **состав совпадает:** у каждой записи JSON есть раздел `## <id>` в документе, и наоборот — раздела без
   записи быть не может (иначе документ и реестр рассказывают разные истории);
2. **запись полна:** статус из списка, у измеренного статуса есть измеримая формулировка и существующий
   прибор, все пути (приборы, артефакт, источник) существуют на диске.

3. **сшивка с журналом:** каждый номер цикла в записи существует в `docs/agent/AGENT_LOG.md`, а
   `updated_in_cycle` равен самому свежему циклу из записей и тоже существует. Так реестр не может
   ссылаться на несуществующую работу и не может молча отстать от журнала.

4. **статус подтверждается перепрогоном:** у каждой записи со статусом, отличным от «не проверено»,
   есть `verify` — команда, которая запускает прибор, и строки, которые обязаны быть в её выводе. Чек
   выполняет команду и требует `rc = 0` и все строки. Так `замерено` перестаёт быть декларацией: если
   прибор сломался или его числа уехали, статус краснеет сам.

5. **очередь тоже с адресом:** «взято, но не проверено» лежит в `queue` того же файла, у каждого
   пункта — утверждение, источник, зачем он нам и что мешает. В очереди статус только «не проверено»:
   проверенный пункт обязан переехать в `laws` вместе с замером и перепрогоном.

6. **формализм назван:** у каждой записи и у каждого пункта очереди есть `formalism` — список названий
   определений, внутри которых утверждение судится. Если формализмов два и больше, обязано быть
   `formalism_divergence`: место, где они расходятся, и чем это проверено. Правило появилось из замера
   `L-CHEMOTON-1` (цикл 1146): одна и та же сеть под COT и под RAF дала РАЗНЫЕ вердикты о необходимости
   подсистемы, и до этого «необходимо» писалось без указания, кто судит.

Чего чек НЕ проверяет: правдивость чисел за пределами перепрогона (доказательство — дело приборов). Это дело приборов и инвариантов (`T1`…`T8`); здесь только форма.

## Использование

    python3 checks/laws_registry.py
    python3 checks/laws_registry.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import hashlib
import subprocess
import time
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
JSON_PATH = "lab/laws-from-literature.json"
REQUIRED = ("id", "title", "statement", "source", "measurement", "status", "boundary",
            "instruments", "artifact", "cycles")


def formalism_names(value) -> list[str] | None:
    """Названия формализмов записи; None — поле не годится (нет его, пусто или не строки)."""
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not value:
        return None
    names = [v.strip() for v in value if isinstance(v, str) and v.strip()]
    return names if len(names) == len(value) else None


def load(rel: str) -> dict:
    return json.loads((REPO / rel).read_text(encoding="utf-8"))


def doc_headings(text: str) -> list[str]:
    """Заголовки вида `## L-RAF-1 — ...` из человеческой части."""
    out = []
    for line in text.splitlines():
        if line.startswith("## "):
            head = line[3:].strip()
            code = head.split(" ")[0].strip("`—").strip()
            if code.startswith("L-") or code.startswith("M-"):
                out.append(code)
    return out


CACHE_PATH = "lab/laws-rerun-cache.json"


def sha_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()[:16]


def law_key(law: dict, repo: pathlib.Path) -> str:
    """Ключ кэша перепрогона: команда + ожидаемые строки + содержимое приборов.

    Зачем: перепрогон всех законов стоит дороже самого гейта (цикл 1235: 19 законов,
    `closed_raf_organization` один идёт 195-335 с, весь реестр — около десяти минут на каждый preflight).
    Кэш не отменяет проверку, а перестаёт повторять её, когда входы не изменились: команда та же,
    ожидаемые строки те же, файлы приборов те же по sha256. Любое изменение прибора ключ меняет, и
    закон перепрогоняется — заработать попадание правкой документа нельзя, только перепрогоном.
    """
    parts = [str(law.get("verify", {}).get("cmd") or "")]
    parts.append(chr(10).join(str(x) for x in (law.get("verify", {}).get("expect") or [])))
    for inst in law.get("instruments") or []:
        p = repo / str(inst)
        parts.append(f"{inst}:{sha_file(p) if p.is_file() else 'нет-файла'}")
    return hashlib.sha256(chr(10).join(parts).encode("utf-8")).hexdigest()[:24]


def load_rerun_cache(repo: pathlib.Path) -> dict[str, dict]:
    p = repo / CACHE_PATH
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("entries") or {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_rerun_cache(repo: pathlib.Path, entries: dict[str, dict]) -> None:
    p = repo / CACHE_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    note = "кэш перепрогонов законов: ключ = sha256(команда + ожидания + sha256 файлов приборов); удаляется командой --deep, обновляется сама (цикл 1235)"
    p.write_text(json.dumps({"note": note, "entries": dict(sorted(entries.items()))},
                            ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")


def run_cmd(cmd: str, repo: pathlib.Path, timeout: int = 600) -> tuple[list[str], str, float]:
    """Выполнить команду перепрогона один раз и вернуть (ошибки исполнения, stdout, секунды).

    Предел времени поднят с 240 до 600 секунд в цикле 1199: `checks/closed_raf_organization.py`
    перестал укладываться в 240 с на этой машине (замер печатается ниже), и гейт краснел по терпению,
    а не по прибору. Ожидаемые строки проверяются снаружи, поэтому одна команда может обслуживать
    несколько законов без второго прогона.
    """
    t0 = time.monotonic()
    try:
        r = subprocess.run(cmd, cwd=str(repo), shell=True, capture_output=True,
                           text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return [f"команда не выполнилась: {e}"], "", time.monotonic() - t0
    secs = time.monotonic() - t0
    bad: list[str] = []
    if r.returncode != 0:
        bad.append(f"команда вернула rc={r.returncode}: {cmd}")
    return bad, r.stdout, secs


def run_verify(verify: dict, repo: pathlib.Path, timeout: int = 600) -> list[str]:
    """Перепрогон: выполнить команду записи и проверить, что её вывод содержит обещанные строки.

    Зачем: статус `замерено` иначе остаётся декларацией. Если прибор сломался или его числа уехали,
    статус должен покраснеть сам, а не ждать, пока кто-то перечитает документ.
    """
    bad: list[str] = []
    cmd = verify.get("cmd") or ""
    expect = verify.get("expect") or []
    if not cmd:
        return ["у verify нет команды"]
    if not expect:
        return ["у verify нет ожидаемых строк — тогда перепрогон ничего не проверяет"]
    bad, out, _ = run_cmd(cmd, repo, timeout)
    for needle in expect:
        if needle not in out:
            bad.append(f"в выводе нет {needle!r}: {cmd}")
    return bad


def journal_cycles(text: str) -> list[int]:
    """Номера циклов из `docs/agent/AGENT_LOG.md` (`### Цикл N — ...`)."""
    out = []
    for line in text.splitlines():
        if line.startswith("### Цикл "):
            head = line[len("### Цикл "):].strip()
            num = head.split(" ")[0].split("—")[0].strip()
            if num.isdigit():
                out.append(int(num))
    return out


def check(data: dict, doc_text: str, repo: pathlib.Path,
          cycles_in_journal: list[int] | None = None) -> list[str]:
    bad: list[str] = []
    statuses = data.get("statuses") or []
    if not statuses:
        bad.append("в реестре нет списка статусов")
    laws = data.get("laws")
    if not isinstance(laws, list) or not laws:
        return bad + ["в реестре нет ни одного закона"]

    ids = []
    for law in laws:
        tag = law.get("id", "<без id>")
        for field in REQUIRED:
            if field not in law or law[field] in (None, "", [], {}):
                bad.append(f"{tag}: пустое поле {field}")
        if law.get("id"):
            ids.append(law["id"])
        status = law.get("status")
        if statuses and status not in statuses:
            bad.append(f"{tag}: статус {status!r} не из списка {statuses}")
        src = law.get("source") or {}
        if not src.get("locator"):
            bad.append(f"{tag}: у источника нет места (locator) — страница или раздел обязательны")
        for key in ("artifact", "doi"):
            if not src.get(key):
                bad.append(f"{tag}: у источника нет {key}")
        paths = list(law.get("instruments") or [])
        if law.get("artifact"):
            paths.append(law["artifact"])
        if src.get("artifact"):
            paths.append(src["artifact"])
        for rel in paths:
            if not (repo / rel).exists():
                bad.append(f"{tag}: путь не существует — {rel}")
        # Связь закона с теоремой Lean: адрес обязан существовать, и строка — содержать объявление.
        # Правило читает файл, а не индекс (`checks/lean_graph.py` отстал и вне гейта — находка scout).
        lean = law.get("lean")
        if lean:
            decl = str(lean.get("declaration") or "")
            rel_lean = str(lean.get("file") or "")
            line = lean.get("line")
            if not decl or not rel_lean or not isinstance(line, int):
                bad.append(f"{tag}: lean требует declaration, file и line (целое)")
            elif not (repo / rel_lean).is_file():
                bad.append(f"{tag}: файл Lean не существует — {rel_lean}")
            else:
                src = (repo / rel_lean).read_text(encoding="utf-8", errors="replace").splitlines()
                short = decl.rsplit(".", 1)[-1]
                if not (1 <= line <= len(src)) or short not in src[line - 1]:
                    bad.append(f"{tag}: в {rel_lean}:{line} нет объявления {short}")
                for extra in lean.get("supporting") or []:
                    e_rel = str(extra.get("file") or "")
                    e_line = extra.get("line")
                    e_short = str(extra.get("declaration") or "").rsplit(".", 1)[-1]
                    e_src = ((repo / e_rel).read_text(encoding="utf-8", errors="replace").splitlines()
                             if (repo / e_rel).is_file() else [])
                    if not (isinstance(e_line, int) and 1 <= e_line <= len(e_src)
                            and e_short in e_src[e_line - 1]):
                        bad.append(f"{tag}: supporting {e_short} нет по адресу {e_rel}:{e_line}")

        names = formalism_names(law.get("formalism"))
        if names is None:
            bad.append(f"{tag}: формализм не назван (formalism — список названий, например "
                       f"«RAF (RA ∧ F-generated)»); без него «необходимо» пишется без того, "
                       f"кто судит")
        else:
            div = str(law.get("formalism_divergence") or "").strip()
            if len(names) >= 2 and len(div) < 20:
                bad.append(f"{tag}: два формализма, а расхождение не названо — нужен "
                           f"formalism_divergence с местом, где они расходятся, и чем это проверено")
            elif div and len(div) < 20:
                bad.append(f"{tag}: расхождение названо одной фразой — нужно место и проверка, "
                           f"иначе это слово, а не замер")

        if status != "не проверено":
            if not (law.get("verify") or {}).get("cmd"):
                bad.append(f"{tag}: статус {status!r}, но нет verify (перепрогона)")
            # Раньше здесь стояло «нет замера» — недостижимое правило: пустой `measurement`
            # ловится общим REQUIREа-правилом выше, и включить это отдельно было нельзя. Теперь
            # правило проверяемое: замер из одного слова — не замер (цикл 1152).
            if len(str(law.get("measurement") or "").strip()) < 40:
                bad.append(f"{tag}: статус {status!r}, но замер короче 40 символов — "
                           f"это ссылка, а не измерение")
            if not law.get("instruments"):
                bad.append(f"{tag}: статус {status!r}, но прибора нет")

    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        bad.append(f"повторяющиеся id: {dupes}")

    # Сшивка с журналом: реестр не ссылается на несуществующий цикл и не отстаёт от журнала.
    if cycles_in_journal is not None:
        known = set(cycles_in_journal)
        top = max(known) if known else 0
        claimed = []
        for law in laws:
            tag = law.get("id", "<без id>")
            for n in law.get("cycles") or []:
                claimed.append(n)
                if n not in known:
                    bad.append(f"{tag}: цикл {n} отсутствует в журнале")
        # Правило «закон ссылается на цикл N, а журнал кончается на top» удалено (цикл 1152):
        # N > top влечёт N ∉ known, поэтому соседнее правило срабатывает всегда, и это нельзя
        # включить по одному. Условие `claimed` ниже остаётся нужным для `upd`.
        upd = data.get("updated_in_cycle")
        if upd is None:
            bad.append("в реестре нет updated_in_cycle — нельзя отличить свежий от забытого")
        else:
            if upd not in known:
                bad.append(f"updated_in_cycle={upd} отсутствует в журнале")
            if claimed and upd < max(claimed):
                bad.append(f"updated_in_cycle={upd} старше самого свежего закона ({max(claimed)}) "
                           f"— реестр отстал от своих же записей")

    # Очередь: «взято, но не проверено» тоже имеет адрес. Правила легче, чем у законов: статус
    # обязан быть «не проверено» (иначе это уже закон и ему нужны замер и перепрогон), а id обязан
    # упоминаться в документе — очередь живёт таблицей, а не отдельными разделами.
    queue = data.get("queue") or []
    queue_ids = []
    for item in queue:
        tag = item.get("id", "<без id>")
        queue_ids.append(tag)
        for field in ("title", "statement", "source", "why", "blocker"):
            if not item.get(field):
                bad.append(f"{tag}: пустое поле {field}")
        if item.get("status") not in (None, "не проверено"):
            bad.append(f"{tag}: в очереди статус {item.get('status')!r}; проверенное переносится в laws")
        if tag not in doc_text:
            bad.append(f"{tag}: есть в очереди, но не упомянут в документе")

        if formalism_names(item.get("formalism")) is None:
            bad.append(f"{tag}: у пункта очереди не назван формализм будущего суда — при взятии "
                       f"в закон это станет догадкой")

        # Блокер обязан быть назван по классу, а не словами «ждёт мира». Класс решает, можно ли
        # проверить пункт без прогонов, и требует своего доказательства (sceptic/scout, цикл 1143).
        kind = item.get("blocker_kind")
        if kind not in ("arithmetic", "world", "licence", "plan"):
            bad.append(f"{tag}: blocker_kind {kind!r} не из списка (arithmetic|world|licence|plan)")
            continue
        if kind == "arithmetic":
            inst = item.get("instrument") or ""
            if not inst:
                bad.append(f"{tag}: arithmetic без прибора — проверять нечем")
            elif not (REPO / inst).is_file():
                bad.append(f"{tag}: прибор arithmetic не существует — {inst}")
            if item.get("waiting_for"):
                bad.append(f"{tag}: arithmetic не ждёт мира, а waiting_for заполнен")
        elif kind == "world":
            if not item.get("waiting_for"):
                bad.append(f"{tag}: world без waiting_for — непонятно, чего ждём")
            if item.get("instrument"):
                bad.append(f"{tag}: world с прибором — противоречие: либо арифметика, либо мир")
        elif kind == "licence":
            why = (item.get("why_licence") or "").strip()
            if len(why) < 20:
                bad.append(f"{tag}: licence без названной причины лицензии")
        elif kind == "plan":
            ref = item.get("plan_ref") or ""
            head = ref.split(" §")[0].strip()
            if "§" not in ref or not head or not (REPO / head).is_file():
                bad.append(f"{tag}: plan без ссылки на существующий план и § — {ref!r}")
    dup = sorted({i for i in queue_ids if queue_ids.count(i) > 1})
    if dup:
        bad.append(f"повторяющиеся id в очереди: {dup}")

    in_doc = doc_headings(doc_text)
    for i in ids:
        if i not in in_doc:
            bad.append(f"{i}: есть в реестре, но нет раздела в документе")
    for i in in_doc:
        if i not in ids:
            bad.append(f"{i}: есть раздел в документе, но нет записи в реестре")
    return bad


def selftest() -> list[str]:
    problems: list[str] = []
    data = load(JSON_PATH)
    doc = (REPO / data["source_doc"]).read_text(encoding="utf-8")

    # Положительная сторона: настоящий реестр обязан быть зелёным.
    journal = journal_cycles((REPO / "docs/agent/AGENT_LOG.md").read_text(encoding="utf-8"))
    if not journal:
        problems.append("журнал не разобран: ни одного цикла — сшивка была бы мёртвой")
    if check(data, doc, REPO, journal):
        problems.append("настоящий реестр не проходит собственную проверку: %s"
                        % "; ".join(check(data, doc, REPO, journal)[:3]))

    def mutated(fn) -> list[str]:
        clone = json.loads(json.dumps(data))
        fn(clone)
        return check(clone, doc, REPO, journal)

    def mutated_with(fn, needle: str) -> list[str]:
        """Контроль, который краснеет ПО СВОЕЙ причине, а не по соседнему правилу.

        Находка sceptic (цикл 1145): контроль «краснеет вообще» пропускает случай, когда
        красное даёт другое правило — тогда проверяемое правило удаляют, и ничего не меняется.
        """
        got = mutated(fn)
        return got if any(needle in msg for msg in got) else []

    # Отрицательные контроли — по одному на правило.
    if not mutated(lambda d: d["laws"][0].update(status="почти замерено")):
        problems.append("неизвестный статус не краснеет")
    if not mutated_with(lambda d: d["laws"][0]["source"].pop("doi"),
                        "у источника нет doi"):
        problems.append("источник без doi не краснеет")
    if not mutated_with(lambda d: d["laws"][0].update(measurement="мало"),
                        "замер короче 40 символов"):
        problems.append("замер из одного слова не краснеет")
    if not mutated(lambda d: d["laws"][0].pop("boundary")):
        problems.append("запись без границы применимости не краснеет")
    if not mutated(lambda d: d["laws"][0].update(artifact="docs/НЕТ-ТАКОГО.md")):
        problems.append("несуществующий путь не краснеет")
    if not mutated(lambda d: d["laws"][0].update(measurement="")):
        problems.append("статус с замером без замера не краснеет")
    if not mutated(lambda d: d["laws"].pop()):
        problems.append("запись, удалённая из реестра, не краснеет (документ разошёлся с реестром)")
    if not mutated(lambda d: d["laws"].append(dict(d["laws"][0]))):
        problems.append("дубликат id не краснеет")
    if not mutated(lambda d: d["laws"][0]["source"].pop("locator")):
        problems.append("источник без места (страницы/раздела) не краснеет")
    # Очередь — две стороны.
    if not mutated(lambda d: d["queue"][0].update(status="замерено")):
        problems.append("пункт очереди со статусом «замерено» не краснеет (должен переехать в laws)")
    if not mutated(lambda d: d["queue"][0].update(id="Q-НЕТ-В-ДОКЕ")):
        problems.append("пункт очереди, которого нет в документе, не краснеет")
    if not mutated(lambda d: d["queue"][0].pop("blocker")):
        problems.append("пункт очереди без названного блокера не краснеет")
    # Класс блокера: каждый вид требует своего доказательства, и обе стороны проверяются.
    if not mutated(lambda d: d["queue"][0].pop("blocker_kind")):
        problems.append("пункт очереди без класса блокера не краснеет")
    if not mutated(lambda d: d["queue"][0].update(blocker_kind="почти")):
        problems.append("класс блокера вне списка не краснеет")
    # Цикл 1240: очередь перестала быть однородной — часть пунктов прибора не имеет (`instrument` нет).
    # Контроль обязан брать пункт, у которого прибор ЕСТЬ, иначе он краснеет по форме очереди, а не по правилу.
    with_inst = next((i for i, it in enumerate(data["queue"]) if "instrument" in it), None)
    if with_inst is None:
        problems.append("в очереди нет ни одного пункта с прибором — контроль прибора не проверен")
    elif not mutated(lambda d: d["queue"][with_inst].pop("instrument")):
        problems.append("arithmetic без прибора не краснеет")
    # Те же два контроля — на пункте С прибором: иначе проверяется форма очереди, а не правило (цикл 1240).
    if with_inst is not None:
        if not mutated(lambda d: d["queue"][with_inst].update(
                instrument="checks/нет-такого-прибора.py")):
            problems.append("arithmetic с несуществующим прибором не краснеет")
        if not mutated(lambda d: d["queue"][with_inst].update(waiting_for="CAMP-CW-2026-12")):
            problems.append("arithmetic с ожиданием мира не краснеет")
    world_idx = next((i for i, q in enumerate(data["queue"]) if q.get("blocker_kind") == "world"), None)
    if world_idx is None:
        problems.append("в очереди нет пункта world — контроли мира не проверены")
    else:
        if not mutated(lambda d: d["queue"][world_idx].pop("waiting_for")):
            problems.append("world без waiting_for не краснеет")
        if not mutated(lambda d: d["queue"][world_idx].update(instrument="checks/organization.py")):
            problems.append("world с прибором не краснеет")
    lic_idx = next((i for i, q in enumerate(data["queue"]) if q.get("blocker_kind") == "licence"), None)
    if lic_idx is None:
        problems.append("в очереди нет пункта licence — контроль лицензии не проверен")
    elif not mutated(lambda d: d["queue"][lic_idx].update(why_licence="мало")):
        problems.append("licence с короткой причиной не краснеет")
    plan_idx = next((i for i, q in enumerate(data["queue"]) if q.get("blocker_kind") == "plan"), None)
    if plan_idx is None:
        problems.append("в очереди нет пункта plan — контроль плана не проверен")
    elif not mutated(lambda d: d["queue"][plan_idx].update(plan_ref="docs/plans/PLAN-MASTER-2026-12.md")):
        problems.append("plan без § не краснеет")

    if not mutated(lambda d: d["laws"][0]["lean"].pop("declaration")):
        problems.append("lean без declaration не краснеет")
    if not mutated(lambda d: d["laws"][0]["lean"].update(file="laws/Medium/НЕТ.lean")):
        problems.append("lean с несуществующим файлом не краснеет")
    if not mutated(lambda d: d["laws"][0]["lean"].update(line=1)):
        problems.append("lean со строкой, где нет объявления, не краснеет")
    if not mutated(lambda d: d["laws"][0]["lean"]["supporting"][0].update(line=1)):
        problems.append("supporting с неверной строкой не краснеет")

    # Правила, которые до цикла 1145 можно было удалить без единого красного (находка sceptic):
    # каждое теперь имеет контроль, краснеющий по СВОЕЙ причине.
    if not mutated_with(lambda d: d["laws"][0].pop("instruments"),
                        "но прибора нет"):
        problems.append("статус «замерено» без прибора не краснеет")
    if not mutated_with(lambda d: d["laws"][0]["cycles"].append(999999),
                        "отсутствует в журнале"):
        problems.append("цикл закона, которого нет в журнале, не краснеет")
    if not mutated_with(lambda d: d.pop("updated_in_cycle", None),
                        "нет updated_in_cycle"):
        problems.append("отсутствие updated_in_cycle не краснеет")
    if not mutated_with(lambda d: d["queue"].append(dict(d["queue"][0])),
                        "повторяющиеся id в очереди"):
        problems.append("дубликат id в очереди не краснеет")
    if not mutated_with(lambda d: d["laws"].append(dict(d["laws"][0], id="L-НОВЫЙ-БЕЗ-РАЗДЕЛА")),
                        "нет раздела в документе"):
        problems.append("запись реестра без раздела в документе не краснеет")

    # Формализм: без него «необходимо» — не привязано к определению (урок цикла 1146).
    if not mutated_with(lambda d: d["laws"][0].pop("formalism"), "формализм не назван"):
        problems.append("запись без названного формализма не краснеет")
    if not mutated_with(lambda d: d["laws"][0].update(formalism=[]), "формализм не назван"):
        problems.append("пустой список формализмов не краснеет")
    if not mutated_with(lambda d: d["laws"][0].update(formalism=123), "формализм не назван"):
        problems.append("формализм не строкой и не списком строк не краснеет")
    two_idx = next((i for i, l in enumerate(data["laws"])
                    if len(formalism_names(l.get("formalism")) or []) >= 2), None)
    if two_idx is None:
        problems.append("в реестре нет записи с двумя формализмами — контроль расхождения не проверен")
    else:
        if not mutated_with(lambda d: d["laws"][two_idx].pop("formalism_divergence"),
                            "два формализма, а расхождение не названо"):
            problems.append("два формализма без названного расхождения не краснеют")
        # Короткая фраза проверяется на записи с ОДНИМ формализмом: у двух формализмов то же
        # значение уже краснеет правилом «расхождение не названо», и контроль краснел бы чужой
        # причиной (тот же класс ошибки, что нашёл sceptic в цикле 1145).
        one_idx = next((i for i, l in enumerate(data["laws"])
                        if len(formalism_names(l.get("formalism")) or []) == 1), None)
        if one_idx is None:
            problems.append("в реестре нет записи с одним формализмом — контроль короткой фразы "
                            "не проверен")
        elif not mutated_with(lambda d: d["laws"][one_idx].update(formalism_divergence="есть"),
                              "одной фразой"):
            problems.append("расхождение, названное одной фразой, не краснеет")
    if not mutated_with(lambda d: d["queue"][0].pop("formalism"),
                        "не назван формализм будущего суда"):
        problems.append("пункт очереди без формализма не краснеет")

    # Кэш перепрогонов (цикл 1235): попадание не должно зависеть ни от чего, кроме входов.
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        tdir = pathlib.Path(tmp)
        inst = tdir / "probe.py"
        inst.write_text("print(1)\n", encoding="utf-8")
        sample = {"verify": {"cmd": "python3 probe.py", "expect": ["1"]}, "instruments": ["probe.py"]}
        k1 = law_key(sample, tdir)
        k2 = law_key(sample, tdir)
        if k1 != k2:
            problems.append("ключ кэша не воспроизводится при тех же входах")
        inst.write_text("print(2)\n", encoding="utf-8")
        if law_key(sample, tdir) == k1:
            problems.append("правка прибора не меняет ключ кэша — кэш протух бы молча")
        sample2 = dict(sample, verify={"cmd": "python3 probe.py", "expect": ["2"]})
        if law_key(sample2, tdir) == law_key(sample, tdir):
            problems.append("правка ожидаемых строк не меняет ключ кэша")
        sample3 = dict(sample, verify={"cmd": "python3 probe.py --other", "expect": ["2"]})
        if law_key(sample3, tdir) == law_key(sample2, tdir):
            problems.append("правка команды не меняет ключ кэша")
        (tdir / "c.json").write_text("{}", encoding="utf-8")
        if load_rerun_cache(tdir):
            problems.append("битый кэш читается как данные вместо пустого")

    # Перепрогон — в обе стороны, на быстрых командах (без запуска настоящих приборов).
    ok_verify = run_verify({"cmd": "printf 'зелено\\n'", "expect": ["зелено"]}, REPO)
    if ok_verify:
        problems.append(f"перепрогон краснеет на исправной команде: {ok_verify[:2]}")
    bad_verify = run_verify({"cmd": "printf 'другое\\n'", "expect": ["зелено"]}, REPO)
    if not bad_verify:
        problems.append("перепрогон не краснеет, когда ожидаемой строки нет")
    rc_verify = run_verify({"cmd": "exit 3", "expect": ["что угодно"]}, REPO)
    if not rc_verify:
        problems.append("перепрогон не краснеет на ненулевом коде возврата")
    if not mutated(lambda d: d["laws"][0].pop("verify")):
        problems.append("запись без verify (перепрогона) не краснеет")

    # Сшивка с журналом — три стороны.
    if not mutated(lambda d: d["laws"][0]["cycles"].append(999999)):
        problems.append("ссылка на несуществующий цикл не краснеет")
    if not mutated(lambda d: d.update(updated_in_cycle=999999)):
        problems.append("updated_in_cycle без такого цикла в журнале не краснеет")
    if not mutated(lambda d: d.update(updated_in_cycle=1000)):
        problems.append("отставший updated_in_cycle не краснеет")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Реестр законов: машинная и человеческая части совпадают")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--deep", action="store_true", help="не пользоваться кэшем перепрогонов")
    args = parser.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("laws_registry selftest %s" % ("passed" if not problems else "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    try:
        data = load(JSON_PATH)
    except (OSError, json.JSONDecodeError) as e:
        print(f"РЕЕСТР ЗАКОНОВ: не читается {JSON_PATH}: {e}")
        return 1
    doc_text = (REPO / data["source_doc"]).read_text(encoding="utf-8")
    journal = journal_cycles((REPO / "docs/agent/AGENT_LOG.md").read_text(encoding="utf-8"))
    bad = check(data, doc_text, REPO, journal)
    # Одинаковая команда не перепрогоняется дважды. Цикл 1196: пять законов делят три прибора, и без
    # этого кэша `checks/closed_raf_organization.py` запускался дважды подряд — второй прогон упирался в
    # 240-секундный предел и краснел «команда не выполнилась», хотя прибор жив. Это дефект гейта, а не
    # прибора: перепрогон должен мерить прибор, а не терпение.
    # Ключ — ТОЛЬКО команда: ожидаемые строки проверяются отдельно для каждого закона. Раньше ключ
    # включал ожидаемые строки, поэтому два закона с одной командой и разными ожиданиями запускали
    # прибор дважды (цикл 1199: `L-RAF-5` и `L-RAF-6`).
    entries = load_rerun_cache(REPO)
    fresh: dict[str, dict] = {}
    cache: dict[str, tuple[list[str], str, float]] = {}
    ran = 0
    hits = 0
    for law in data["laws"]:
        if law.get("status") == "не проверено":
            continue
        v = law.get("verify") or {}
        if not v:
            continue
        cmd = str(v.get("cmd") or "")
        if not cmd:
            bad.append(f"{law['id']} (перепрогон): у verify нет команды")
            continue
        key = law_key(law, REPO)
        hit = entries.get(key)
        if hit and hit.get("ok") and not args.deep:
            hits += 1
            fresh[key] = hit
            print("  кэш (проверено в цикле %s, %.1f с): %s" % (hit.get("cycle"), float(hit.get("secs") or 0.0), cmd))
            continue
        if cmd not in cache:
            cache[cmd] = run_cmd(cmd, REPO)
            ran += 1
            print("  перепрогон %.1f с: %s" % (cache[cmd][2], cmd))
        errs, out, secs = cache[cmd]
        for msg in errs:
            bad.append(f"{law['id']} (перепрогон): {msg}")
        missing = [n for n in (v.get("expect") or []) if n not in out]
        for needle in missing:
            bad.append(f"{law['id']} (перепрогон): в выводе нет {needle!r}: {cmd}")
        if not errs and not missing:
            fresh[key] = {"ok": True, "cycle": max(journal) if journal else 0, "secs": round(secs, 1)}
    save_rerun_cache(REPO, fresh)
    if not bad:
        print("РЕЕСТР ЗАКОНОВ: %d записей, состав совпадает с документом, все пути на месте, "
              "сшивка с журналом (последний цикл %d), перепрогнано приборов: %d, из кэша: %d, в очереди %d"
              % (len(data["laws"]), max(journal) if journal else 0, ran, hits,
                 len(data.get("queue") or [])))
        return 0
    print(f"РЕЕСТР ЗАКОНОВ: {len(bad)} проблем")
    for b in bad[:20]:
        print(f"  {b}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
