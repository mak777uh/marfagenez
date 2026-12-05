#!/usr/bin/env python3
"""checks/kg_bridge_candidates.py — машинная проверка файла связей «эксперимент -> узел KG».

Зачем (M-145)
=============
`kg_integration_coverage = 0.0`: двадцать один бандл экспериментов и 1218 узлов графа живут
отдельно. Внешний агент владельца прислал файл связей, владелец проверил его выборочно (см.
`docs/INBOX/EXTERNAL-001/VERDICT.md`). Выборочная проверка — это утверждение о выборке, а не о
файле: без прибора файл связей остаётся файлом, которому верят на слово. Этот прибор читает
файл целиком и не верит ничему, что можно пересчитать.

Что проверяется (и чего не хватает каждой записи — печатается поимённо)
=======================================================================
| буква | свойство | как падает |
|---|---|---|
| (а) | схема записи: `bundle`, `exp_id`, `kg_nodes`, `relation`, `evidence{file,quote,sha256}`, `why`, `confidence` | названа запись и недостающее поле |
| (б) | `exp_id` существует как каталог `results/experiments/<exp_id>` | назван `exp_id` |
| (в) | каждый `kg_node` есть в `kg/nodes.jsonl` (по `id`) | назван узел; при опечатке — ближайший существующий |
| (г) | цитата встречается в `evidence.file` ДОСЛОВНО | названа цитата и файл; диагноз различает «неточна» (совпадает после нормализации) и «выдумана» |
| (д) | `sha256` = 64 hex и совпадает с файлом, ЛИБО рядом есть непустой `sha256_repinned_by` | назван ожидаемый и фактический sha |
| (е) | `relation` из `supports|contradicts|uses` | назван `relation` |
| (ж) | `why` непустой (и `confidence` из `high|medium|low`) | названа запись |

Перепин: `sha256_repinned_by` — законная жизнь провенанса, а не подлог, НО только с причиной.
Молчаливый перепин (поле есть, текст пустой) прибор считает нарушением; отсутствие поля при
несовпадении sha — тоже нарушение. Проверено обеими сторонами в `--selftest`.

Три вещи прибор называет, но НЕ считает нарушением (замечания, не вердикт)
=========================================================================
1. **Короткая цитата** (< 30 символов) — дословность доказана, а различает мало.
2. **Повтор пары (exp_id, узел)** в разных записях — покрытие не растёт, а записей больше.
3. **Пустой `kg_nodes` при `status: "not_found"` и БЕЗ `relation`** — честное «узла не нашлось».
   Такая запись покрытия не даёт, и прибор печатает её отдельным счётом («связей N из M записей»).

А вот отношение без цели — НАРУШЕНИЕ, и это главное, что прибор добавил к сверке владельца
==========================================================================================
`relation: "uses"` при пустом `kg_nodes` — это связь с одним концом: у отношения нет узла, к
которому оно относится. Формально такая запись проходит любую выборку (все поля на месте) и
именно поэтому опасна: «22 записи» звучит как «22 связи», а связей меньше. Правило:
`status: "not_found"` => `kg_nodes` пуст И `relation` не указан; названы узлы => `status` не
`not_found`; `relation` без узлов => нарушение. `--lenient` понижает это до замечания — но
ослабление тогда произнесено явно, а не подразумевается.

Чего прибор НЕ проверяет — и это важно
======================================
Он проверяет СУЩЕСТВОВАНИЕ и ДОСЛОВНОСТЬ, а не СМЫСЛ. Цитата, найденная дословно, ещё не
означает, что она поддерживает именно этот узел и именно этим отношением. Смысл разобран
записью на запись в `docs/agent/KG-BRIDGE-REVIEW.md` — с прочтением цитаты в контексте
`FINDING`. Прибор без этого разбора был бы ровно тем, чем был файл до него: числом на месте
доказательства. Поэтому вердикт прибора — «кандидаты машинно состоятельны», а не «связи верны».

Использование
=============
    python3 checks/kg_bridge_candidates.py                 # docs/INBOX/EXTERNAL-001/bridge.jsonl
    python3 checks/kg_bridge_candidates.py --selftest
    python3 checks/kg_bridge_candidates.py path/to/bridge.jsonl --verbose
    python3 checks/kg_bridge_candidates.py --require-nodes # пустой kg_nodes = нарушение
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import pathlib
import re
import sys
import tempfile
from dataclasses import dataclass
from typing import Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_BRIDGE = "docs/INBOX/EXTERNAL-001/bridge.jsonl"
DEFAULT_NODES = "kg/nodes.jsonl"
EXPERIMENTS = "results/experiments"

ALLOWED_RELATIONS = ("supports", "contradicts", "uses")
ALLOWED_CONFIDENCE = ("high", "medium", "low")
REQUIRED_TOP = ("bundle", "exp_id", "kg_nodes", "relation", "evidence", "why", "confidence")
REQUIRED_EVIDENCE = ("file", "quote", "sha256")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MIN_QUOTE = 30


@dataclass
class Report:
    rc: int
    text: str


def norm_ws(s: str) -> str:
    """Нормализация только пробелов и «умных» дефисов: чтобы отличить неточную цитату от выдуманной."""
    s = s.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", s).strip()


def load_nodes(path: pathlib.Path) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            node = json.loads(line)
            nid = node.get("id")
            if isinstance(nid, str):
                out[nid] = node
    return out


def sha256_of(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(root: pathlib.Path, bridge_path: pathlib.Path, require_nodes: bool = False,
          verbose: bool = False, lenient: bool = False) -> Report:
    out: List[str] = []
    violations: List[str] = []
    notices: List[str] = []

    out.append("=== kg_bridge_candidates: файл связей «эксперимент -> узел KG» ===")
    out.append("  файл связей: %s" % bridge_path)
    nodes_path = root / DEFAULT_NODES
    out.append("  узлы:        %s" % nodes_path)
    out.append("")

    if not bridge_path.is_file():
        return Report(rc=1, text="\n".join(out + [
            "KG_BRIDGE_RED: файла связей нет: %s" % bridge_path,
            "  - нарушение: файл связей не найден (верить нечему)",
        ]))
    if not nodes_path.is_file():
        return Report(rc=1, text="\n".join(out + [
            "KG_BRIDGE_RED: нет %s — узлы сверить не с чем" % DEFAULT_NODES,
            "  - нарушение: файл узлов не найден",
        ]))

    nodes = load_nodes(nodes_path)
    out.append("  узлов в графе: %d" % len(nodes))

    raw = bridge_path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    records: List[dict] = []
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            violations.append("строка %d: это не JSON (%s) — запись не разобрать" % (lineno, exc))
            continue
        if not isinstance(rec, dict):
            violations.append("строка %d: запись не объект, а %s" % (lineno, type(rec).__name__))
            continue
        records.append({"__line__": lineno, **rec})

    out.append("  записей: %d (строк %d)" % (len(records), len(lines)))
    out.append("")

    links = 0
    all_bundles: set = set()
    link_nodes: Dict[str, set] = {}
    seen_pairs: Dict[tuple, int] = {}
    empty_records: List[str] = []
    short_quotes: List[str] = []
    repinned = 0

    for rec in records:
        lineno = rec["__line__"]
        tag = "строка %d" % lineno
        exp_id = rec.get("exp_id") if isinstance(rec.get("exp_id"), str) else None
        if exp_id:
            tag = "%s (%s)" % (tag, exp_id)
        problems: List[str] = []

        # (а) схема
        # `relation` не требуется у честного «узла не нашлось»: у отношения нет
        # второго конца, и требовать его значило бы заставлять писать связь там,
        # где её нет. Проба обещала это (not_found без relation — зелено), но её
        # фикстура передавала ключ со значением None, то есть проверяла пустоту,
        # а не отсутствие. Живой файл вскрыл разницу: у него ключа нет вовсе.
        for field in REQUIRED_TOP:
            if field == "relation" and rec.get("status") == "not_found":
                continue
            if field not in rec:
                problems.append("нет поля %s" % field)
        if isinstance(rec.get("bundle"), str) and rec["bundle"].strip():
            all_bundles.add(rec["bundle"].strip())
        if "bundle" in rec and (not isinstance(rec["bundle"], str) or not rec["bundle"].strip()):
            problems.append("bundle пустой или не строка")
        if exp_id is None:
            problems.append("exp_id пустой или не строка")
        kg_nodes = rec.get("kg_nodes")
        if not isinstance(kg_nodes, list):
            problems.append("kg_nodes не список")
            kg_nodes = []
        elif not kg_nodes:
            empty_records.append(tag)
            if require_nodes:
                problems.append("kg_nodes пуст — запись не связывает бандл ни с одним узлом")
        evidence = rec.get("evidence")
        if not isinstance(evidence, dict):
            problems.append("evidence не объект")
            evidence = {}
        for field in REQUIRED_EVIDENCE:
            if field not in evidence:
                problems.append("в evidence нет поля %s" % field)
        why = rec.get("why")
        if not isinstance(why, str) or not why.strip():
            problems.append("why пустой (связь без обоснования — заявка, а не связь)")
        conf = rec.get("confidence")
        if conf is not None and conf not in ALLOWED_CONFIDENCE:
            problems.append("confidence %r вне %s" % (conf, list(ALLOWED_CONFIDENCE)))

        # (е) отношение
        relation = rec.get("relation")
        if relation is not None and relation not in ALLOWED_RELATIONS:
            problems.append("relation %r вне %s" % (relation, list(ALLOWED_RELATIONS)))
        # отношение обязано иметь цель: иначе это связь без второго конца
        status = rec.get("status")
        if status is not None and status not in ("found", "not_found"):
            problems.append("status %r вне ['found', 'not_found']" % (status,))
        dangling: List[str] = []
        if status == "not_found":
            if kg_nodes:
                dangling.append("status not_found, но названы узлы %s — статус и связь "
                                "противоречат друг другу" % (kg_nodes,))
            if relation is not None:
                dangling.append("status not_found, а relation %r указан: отношение без цели "
                                "(у связи нет ни одного узла)" % (relation,))
        elif relation is not None and not kg_nodes:
            dangling.append("relation %r указан, а kg_nodes пуст — отношение без цели" % (relation,))
        elif relation is None and kg_nodes:
            dangling.append("узлы названы, а relation не указан — связь без отношения")
        if dangling:
            if lenient:
                for d in dangling:
                    notices.append("%s: %s (--lenient: названо, но вердикт не меняет)" % (tag, d))
            else:
                problems.extend(dangling)

        # (б) эксперимент
        if exp_id and not (root / EXPERIMENTS / exp_id).is_dir():
            problems.append("каталога %s/%s нет" % (EXPERIMENTS, exp_id))

        # (в) узлы
        for node in kg_nodes:
            if not isinstance(node, str):
                problems.append("kg_node %r не строка" % (node,))
                continue
            if node in nodes:
                links += 1
                link_nodes.setdefault(rec.get("bundle", "?"), set()).add(node)
                pair = (exp_id, node)
                if pair in seen_pairs:
                    notices.append("%s: пара (%s, %s) уже была в строке %d — покрытие не растёт"
                                   % (tag, exp_id, node, seen_pairs[pair]))
                else:
                    seen_pairs[pair] = lineno
                continue
            near = difflib.get_close_matches(node, list(nodes), n=1, cutoff=0.8)
            problems.append("узла %s нет в %s%s"
                            % (node, DEFAULT_NODES, (" (похож на %s)" % near[0]) if near else ""))

        # (г) дословность цитаты, (д) sha
        ev_file = evidence.get("file")
        quote = evidence.get("quote")
        if isinstance(ev_file, str) and ev_file.strip():
            target = (root / ev_file).resolve()
            try:
                inside = target == root.resolve() or root.resolve() in target.parents
            except OSError:
                inside = False
            if not inside:
                problems.append("evidence.file %r выходит за дерево" % ev_file)
            elif not target.is_file():
                problems.append("файла %s нет — цитату сверять не с чем" % ev_file)
            else:
                body = target.read_text(encoding="utf-8", errors="replace")
                if isinstance(quote, str) and quote.strip():
                    if quote in body:
                        if len(quote.strip()) < MIN_QUOTE:
                            short_quotes.append("%s: цитата %d символов" % (tag, len(quote.strip())))
                    elif norm_ws(quote) and norm_ws(quote) in norm_ws(body):
                        problems.append("цитата НЕТОЧНА в %s: совпадает только после нормализации "
                                        "пробелов/дефисов — «%s…»"
                                        % (ev_file, quote.strip()[:60]))
                    else:
                        problems.append("цитаты нет в %s ВОВСЕ — «%s…»"
                                        % (ev_file, quote.strip()[:60]))
                # sha
                claimed = evidence.get("sha256")
                actual = sha256_of(target)
                repin = evidence.get("sha256_repinned_by")
                if claimed is None:
                    pass  # уже названо выше как отсутствующее поле
                elif not isinstance(claimed, str) or not SHA_RE.match(claimed):
                    problems.append("sha256 %r не 64 hex-символа" % (claimed,))
                elif claimed != actual:
                    if isinstance(repin, str) and repin.strip():
                        repinned += 1
                        notices.append("%s: sha перепинен с причиной — «%s» (было %s…, сейчас %s…)"
                                       % (tag, repin.strip()[:80], claimed[:12], actual[:12]))
                    elif repin is not None:
                        problems.append("sha не совпадает (%s… против %s…), а sha256_repinned_by "
                                        "пустой — молчаливый перепин"
                                        % (claimed[:12], actual[:12]))
                    else:
                        problems.append("sha не совпадает (%s… против %s…) и перепина нет"
                                        % (claimed[:12], actual[:12]))

        if problems:
            violations.append("%s: %s" % (tag, "; ".join(problems)))
            out.append("  RED  %s" % tag)
            for pr in problems:
                out.append("        - " + pr)
        elif verbose:
            out.append("  ok   %s: %d узл., %s, цитата дословна" % (tag, len(kg_nodes), relation))

    # итог
    out.append("")
    if notices:
        out.append("  замечания (вердикт не меняют):")
        for n in notices:
            out.append("    ~ " + n)
        out.append("")
    if empty_records:
        out.append("  пусто: %d записей не называют ни одного узла и покрытия НЕ дают — %s"
                   % (len(empty_records), ", ".join(empty_records)))
        if require_nodes:
            out.append("    (с --require-nodes это нарушение: файл связей обязан связывать)")
    if short_quotes:
        out.append("  короткие цитаты (< %d символов): %s" % (MIN_QUOTE, "; ".join(short_quotes)))
    if empty_records or short_quotes:
        out.append("")

    bundles_covered = len([b for b, v in link_nodes.items() if v])
    out.append("  связей (запись+узел, узел существует): %d" % links)
    out.append("  записей-заявок в файле: %d, из них связей: %d, not_found: %d"
               % (len(records), len(records) - len(empty_records), len(empty_records)))
    out.append("  различных узлов в связях: %d" % len({n for v in link_nodes.values() for n in v}))
    out.append("  бандлов с узлами: %d из %d в файле" % (bundles_covered, len(all_bundles)))
    out.append("  записей с перепином, названным причиной: %d" % repinned)
    out.append("")
    if violations:
        out.append("KG_BRIDGE_RED: нарушений %d" % len(violations))
        for v in violations:
            out.append("  - " + v)
        return Report(rc=1, text="\n".join(out))
    out.append("KG_BRIDGE_GREEN: записей-заявок %d, связей %d (узлов %d), нарушений 0 — каждая связь "
               "машинно состоятельна (эксперимент, узел, дословная цитата, sha или объявленный "
               "перепин, отношение с целью, why)"
               % (len(records), len(records) - len(empty_records), links))
    out.append("  вердикт прибора: КАНДИДАТЫ состоятельны. Смысл связи (цитата действительно "
               "поддерживает узел) проверяется разбором docs/agent/KG-BRIDGE-REVIEW.md")
    return Report(rc=0, text="\n".join(out))


# ----------------------------------------------------------------------------- selftest

FIXTURE_NODES = [
    {"id": "L-060", "text": "Узлы-пробы: замыкание в графе процессов вычислимо.", "kind": "law"},
    {"id": "F-031", "text": "Узлы-пробы: формула с двумя знаками.", "kind": "formula"},
    {"id": "CORR-01", "text": "Узлы-пробы: поправка.", "kind": "corr"},
]

FIXTURE_FINDING = """# FINDING проба

Прибор вычисляет замыкание и сечения отказа на типизированном графе процессов точно и машинно.

| N2_shared_dependency | ClosedCandidate | 1 | (1,1,1) | **3**,0,0 — {pA},{pB},{pD} |

Обрезано ограничителем: приход stock <- Y·L·q·d, убыль q <- q·d.
"""


def _fixture(root: pathlib.Path, bridge_lines: List[str], finding: str = FIXTURE_FINDING) -> None:
    (root / "kg").mkdir(parents=True, exist_ok=True)
    (root / EXPERIMENTS / "EXP-2026-9999").mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(parents=True, exist_ok=True)
    with (root / DEFAULT_NODES).open("w", encoding="utf-8") as fh:
        for n in FIXTURE_NODES:
            fh.write(json.dumps(n, ensure_ascii=False) + "\n")
    (root / "docs/FINDING-PROBE.md").write_text(finding, encoding="utf-8")
    (root / DEFAULT_BRIDGE).parent.mkdir(parents=True, exist_ok=True)
    (root / DEFAULT_BRIDGE).write_text("\n".join(bridge_lines) + "\n", encoding="utf-8")


def _rec(**over) -> str:
    rec = {
        "bundle": "PROBE",
        "exp_id": "EXP-2026-9999",
        "kg_nodes": ["L-060"],
        "relation": "supports",
        "evidence": {
            "file": "docs/FINDING-PROBE.md",
            "quote": "замыкание и сечения отказа на типизированном графе процессов",
            "sha256": "",
        },
        "confidence": "medium",
        "why": "проба: цитата прямо называет замыкание на графе процессов.",
    }
    ev_over = over.pop("evidence", {})
    rec.update(over)
    rec["evidence"].update(ev_over)
    if not rec["evidence"]["sha256"]:
        rec["evidence"]["sha256"] = "0" * 64  # подменим ниже на настоящий
    return json.dumps(rec, ensure_ascii=False)


def selftest() -> int:
    ok = 0
    bad = 0
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="kg_bridge_"))
    real_sha = hashlib.sha256(FIXTURE_FINDING.encode("utf-8")).hexdigest()

    def probe(title: str, lines: List[str], want_rc: int, want: List[str],
              must_not: Optional[List[str]] = None, require_nodes: bool = False,
              finding: str = FIXTURE_FINDING, drop_bridge: bool = False,
              lenient: bool = False) -> None:
        nonlocal ok, bad
        root = tmp / ("p%d" % len(list(tmp.iterdir())))
        root.mkdir(parents=True, exist_ok=True)
        _fixture(root, lines, finding)
        if drop_bridge:
            (root / DEFAULT_BRIDGE).unlink()
        rep = check(root, root / DEFAULT_BRIDGE, require_nodes=require_nodes, verbose=True,
                    lenient=lenient)
        missing = [w for w in want if w not in rep.text]
        present = [w for w in (must_not or []) if w in rep.text]
        if rep.rc == want_rc and not missing and not present:
            ok += 1
            print("  проба ok — " + title)
        else:
            bad += 1
            print("  ПРОБА FAIL — %s (rc=%d, ждали %d, нет: %s, лишнее: %s)"
                  % (title, rep.rc, want_rc, missing, present))

    clean = _rec(evidence={"sha256": real_sha})
    probe("чистая запись — зелено", [clean], 0,
          ["KG_BRIDGE_GREEN", "связей (запись+узел, узел существует): 1", "различных узлов в связях: 1"])

    probe("выдуманная цитата — краснеет по дословности, запись названа",
          [_rec(evidence={"sha256": real_sha,
                          "quote": "эта цитата выдумана и в файле её нет никогда"})], 1,
          ["KG_BRIDGE_RED", "строка 1 (EXP-2026-9999)", "цитаты нет в docs/FINDING-PROBE.md ВОВСЕ",
           "эта цитата выдумана"])

    probe("цитата неточна (совпадает после нормализации) — краснеет с ДРУГИМ диагнозом",
          [_rec(evidence={"sha256": real_sha,
                          "quote": "замыкание  и сечения отказа на типизированном\nграфе процессов"})], 1,
          ["цитата НЕТОЧНА"], ["ВОВСЕ"])

    probe("несуществующий узел — краснеет по узлу, с подсказкой",
          [_rec(evidence={"sha256": real_sha}, kg_nodes=["L-0600"])], 1,
          ["KG_BRIDGE_RED", "узла L-0600 нет в kg/nodes.jsonl", "похож на L-060"])

    probe("несуществующий exp_id — краснеет", [_rec(evidence={"sha256": real_sha},
                                                    exp_id="EXP-2026-0000")], 1,
          ["EXP-2026-0000", "нет"])

    probe("sha не совпадает, перепин НАЗВАН причиной — зелено",
          [_rec(evidence={"sha256": "1" * 64, "sha256_repinned_by": "main: файл правился merge"})], 0,
          ["KG_BRIDGE_GREEN", "sha перепинен с причиной"])

    probe("sha не совпадает, перепина НЕТ — краснеет",
          [_rec(evidence={"sha256": "1" * 64})], 1,
          ["KG_BRIDGE_RED", "sha не совпадает", "перепина нет"])

    probe("перепин МОЛЧАЛИВЫЙ (поле пустое) — краснеет",
          [_rec(evidence={"sha256": "1" * 64, "sha256_repinned_by": "   "})], 1,
          ["молчаливый перепин"])

    probe("sha не hex — краснеет", [_rec(evidence={"sha256": "zz" * 32})], 1,
          ["не 64 hex"])

    probe("relation maybe — краснеет", [_rec(evidence={"sha256": real_sha}, relation="maybe")], 1,
          ["relation 'maybe' вне"])

    probe("запись без why — краснеет", [_rec(evidence={"sha256": real_sha}, why="   ")], 1,
          ["why пустой"])

    probe("confidence вне словаря — краснеет",
          [_rec(evidence={"sha256": real_sha}, confidence="certain")], 1,
          ["confidence 'certain' вне"])

    probe("evidence.file не существует — краснеет",
          [_rec(evidence={"sha256": real_sha, "file": "docs/NET-TAKOGO.md"})], 1,
          ["файла docs/NET-TAKOGO.md нет"])

    probe("evidence.file выходит за дерево — краснеет",
          [_rec(evidence={"sha256": real_sha, "file": "../../etc/passwd"})], 1,
          ["выходит за дерево"])

    probe("пустой kg_nodes — зелено, но замечанием (запись не связывает)",
          [_rec(evidence={"sha256": real_sha}, kg_nodes=[], relation=None)], 0,
          ["KG_BRIDGE_GREEN", "пусто: 1 записей не называют ни одного узла",
           "записей-заявок в файле: 1, из них связей: 0, not_found: 1"],
          ["связей (запись+узел, узел существует): 1"])

    probe("пустой kg_nodes с --require-nodes — краснеет",
          [_rec(evidence={"sha256": real_sha}, kg_nodes=[], relation=None)], 1,
          ["KG_BRIDGE_RED", "kg_nodes пуст"], require_nodes=True)

    # отношение без цели — класс, который проходит любую выборку
    not_found_ok = _rec(evidence={"sha256": real_sha}, kg_nodes=[], relation=None,
                        status="not_found")
    # у живого not_found-файла ключа relation НЕТ вовсе, а не None: проба обязана
    # проверять именно этот случай, иначе она проверяет свою же фикстуру
    _d = json.loads(not_found_ok)
    _d.pop("relation", None)
    not_found_ok = json.dumps(_d, ensure_ascii=False)
    probe("not_found без узлов и без relation — зелено", [not_found_ok], 0,
          ["KG_BRIDGE_GREEN", "not_found: 1"])

    probe("not_found, а relation 'uses' указан — краснеет: отношение без цели",
          [_rec(evidence={"sha256": real_sha}, kg_nodes=[], relation="uses", status="not_found")], 1,
          ["KG_BRIDGE_RED", "отношение без цели"])

    probe("relation без узлов (как в живом файле) — краснеет",
          [_rec(evidence={"sha256": real_sha}, kg_nodes=[], relation="uses")], 1,
          ["KG_BRIDGE_RED", "отношение без цели"])

    probe("то же с --lenient — названо, вердикт не меняет",
          [_rec(evidence={"sha256": real_sha}, kg_nodes=[], relation="uses")], 0,
          ["KG_BRIDGE_GREEN", "(--lenient: названо, но вердикт не меняет)"], lenient=True)

    probe("not_found, но узлы названы — краснеет",
          [_rec(evidence={"sha256": real_sha}, kg_nodes=["L-060"], status="not_found")], 1,
          ["KG_BRIDGE_RED", "статус и связь противоречат"])

    probe("status вне словаря — краснеет",
          [_rec(evidence={"sha256": real_sha}, status="maybe")], 1,
          ["status 'maybe' вне"])

    probe("битая JSON-строка — краснеет с номером строки",
          [clean, "{это не json}"], 1, ["строка 2", "не JSON"])

    probe("короткая цитата — замечание, не вердикт",
          [_rec(evidence={"sha256": real_sha, "quote": "| (1,1,1) |"})], 0,
          ["KG_BRIDGE_GREEN", "короткие цитаты"], ["KG_BRIDGE_RED"])

    probe("две записи на одну пару — покрытие не растёт, пара названа",
          [clean, clean], 0,
          ["KG_BRIDGE_GREEN", "пара (EXP-2026-9999, L-060) уже была в строке 1",
           "связей (запись+узел, узел существует): 2"])

    probe("файла связей нет — краснеет", [], 1, ["KG_BRIDGE_RED", "файла связей нет"],
          drop_bridge=True)

    print("  SELFTEST: %d ok, %d bad" % (ok, bad))
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="машинная проверка файла связей «эксперимент -> узел KG»")
    ap.add_argument("bridge", nargs="?", default=None, help="файл связей (по умолчанию %s)" % DEFAULT_BRIDGE)
    ap.add_argument("--root", default=None, help="корень дерева (по умолчанию корень репозитория)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--require-nodes", action="store_true", help="пустой kg_nodes = нарушение")
    ap.add_argument("--lenient", action="store_true",
                    help="«отношение без цели» — замечание, а не нарушение (ослабление произнесено)")
    ap.add_argument("--verbose", action="store_true", help="печатать и зелёные записи")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    root = pathlib.Path(a.root).resolve() if a.root else ROOT
    bridge = pathlib.Path(a.bridge) if a.bridge else root / DEFAULT_BRIDGE
    rep = check(root, bridge, require_nodes=a.require_nodes, verbose=a.verbose, lenient=a.lenient)
    print(rep.text)
    return rep.rc


if __name__ == "__main__":
    sys.exit(main())
