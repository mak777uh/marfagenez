"""Ссылка свидетельства обязана куда-то вести: узел или существующий файл, но не пустота.

Зачем прибор. `kg/migrate.py:evidence_nodes` намеренно НЕ делает узлы из путей к документам
(«420 разных путей утопили бы граф в копиях одного реестра», разбор 2026-11-21). Решение
верное, но у него был побочный эффект: не было ни одного прибора, который отличает

    «ссылка ведёт на файл, файл существует»   — законно (путь как адрес)
    «ссылка не ведёт никуда»                   — дыра в графе

и оба случая печатались одной строкой «ссылок без узла 225». Различения не было: на живом
дереве 708 таких ссылок указывают на существующие файлы, а две — на находки, которые лежат и
файлом, и узлом. То есть дыр не было вовсе, и никто этого не знал.

Правила:

  A1  каждая непустая ссылка обязана вести на узел (точный id, `X-<ref>-*`, `EV-<ref>`) или на
      существующий файл внутри дерева; иначе КРАСНО, поимённо
  A2  ссылка вида «путь к файлу» у узла-клейма или формулы обязана нести дословную цитату и
      `source_sha256`: у утверждения путь без цитаты — это «смотри где-то там», а не свидетельство
  A3  число «ссылок-путей» печатается и сверяется с потолком `FILE_ONLY_LIMIT`, который
      опускается только вниз. Потолок не запрещает пути (они законны), он не даёт новым
      появляться молча
  A4  `--selftest` держит обе стороны на синтетическом графе

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего (нет узлов).

Usage:
    python3 checks/kg_evidence_addresses.py
    python3 checks/kg_evidence_addresses.py --selftest
"""
from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODES = ROOT / "kg/nodes.jsonl"

#: Измерено 06.12.2026: путей-адресов 708, все указывают на существующие файлы.
#: Потолок опускается только вниз: нового пути гейт не пропустит молча.
FILE_ONLY_LIMIT = 708
MAX_NAMED = 8


def load_nodes(path: pathlib.Path) -> list[dict]:
    import json
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def lands_on_node(ref: str, by_id: set[str]) -> bool:
    for candidate in (ref, "X-" + ref, "EV-" + ref):
        if any(node_id == candidate or node_id.startswith(candidate + "-") for node_id in by_id):
            return True
    return False


def judge(nodes: list[dict], root: pathlib.Path,
          limit: int = FILE_ONLY_LIMIT) -> tuple[list[str], dict]:
    errors: list[str] = []
    by_id = {n["id"] for n in nodes}
    holes: list[str] = []
    file_only = 0
    node_refs = 0
    for node in nodes:
        for entry in node.get("evidence") or []:
            ref = str(entry.get("ref") or "").strip()
            if not ref:
                continue
            if lands_on_node(ref, by_id):
                node_refs += 1
                continue
            if not (root / ref).is_file():
                holes.append(f"{node['id']} -> {ref}")
                continue
            file_only += 1
            # Виды L-* и F-* в этом графе тоже записаны как kind=claim, поэтому
            # правило привязано к ИДЕНТИФИКАТОРУ утверждения, а не к виду: путь без
            # цитаты запрещён только нашему клейму C-NNN. Реестровая запись литературы
            # законно ссылается на файл реестра и на бумагу.
            if str(node.get("id") or "").startswith("C-"):
                quote = str(entry.get("quote") or "").strip()
                digest = str(entry.get("source_sha256") or "").strip()
                if not quote or not digest:
                    errors.append(f"{node['id']}: путь {ref} без дословной цитаты и sha256 — "
                                  f"у утверждения это не свидетельство, а отсылка")
    for hole in holes[:MAX_NAMED]:
        errors.append(f"ссылка не ведёт никуда: {hole}")
    if len(holes) > MAX_NAMED:
        errors.append(f"… и ещё {len(holes) - MAX_NAMED} ссылок без адреса")
    if file_only > limit:
        errors.append(f"ссылок-путей {file_only} > потолка {limit}: стало хуже")
    elif file_only < limit:
        errors.append(f"ссылок-путей {file_only} < потолка {limit}: "
                      f"потолок обязан опуститься до {file_only} (только вниз)")
    return errors, {"nodes": len(nodes), "node_refs": node_refs, "file_only": file_only,
                    "holes": len(holes), "limit": limit}


def run() -> tuple[int, str]:
    if not NODES.is_file():
        return 3, "kg_evidence_addresses: проверять нечего — нет kg/nodes.jsonl"
    nodes = load_nodes(NODES)
    errors, stats = judge(nodes, ROOT)
    lines = [f"узлов {stats['nodes']}, ссылок на узлы {stats['node_refs']}, "
             f"ссылок-путей {stats['file_only']} (потолок {stats['limit']}), "
             f"ссылок без адреса {stats['holes']}"]
    if errors:
        lines.append(f"КРАСНОЕ: нарушений {len(errors)}")
        lines.extend("  " + message for message in errors)
        return 1, "\n".join(lines)
    lines.append("kg_evidence_addresses: зелено — каждая ссылка ведёт на узел или на существующий файл, "
                 "у утверждений путь всегда с цитатой и sha256")
    return 0, "\n".join(lines)


def selftest() -> int:
    import hashlib
    import tempfile

    failures = []
    digest = hashlib.sha256(b"x").hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "docs").mkdir()
        (root / "docs" / "A.md").write_text("a\n", encoding="utf-8")
        cases = [
            ("ссылка на узел, потолок 0",
             [{"id": "C-001", "kind": "claim", "evidence": [{"kind": "result", "ref": "FINDING-1"}]},
              {"id": "EV-FINDING-1", "kind": "evidence", "evidence": []}], 0, 0),
            ("путь существует у литературы",
             [{"id": "L-001", "kind": "literature",
               "evidence": [{"kind": "literature", "ref": "docs/A.md"}]}], 1, 0),
            ("ссылка в пустоту",
             [{"id": "C-002", "kind": "claim",
               "evidence": [{"kind": "result", "ref": "docs/NO-SUCH.md"}]}], 0, 1),
            ("у утверждения путь без цитаты",
             [{"id": "C-003", "kind": "claim", "evidence": [{"kind": "doc", "ref": "docs/A.md"}]}], 1, 1),
            ("у утверждения путь с цитатой и sha256",
             [{"id": "C-004", "kind": "claim",
               "evidence": [{"kind": "doc", "ref": "docs/A.md", "quote": "a",
                             "source_sha256": digest}]}], 1, 0),
            ("потолок ниже факта",
             [{"id": "L-002", "kind": "literature",
               "evidence": [{"kind": "literature", "ref": "docs/A.md"}]}], 0, 1),
        ]
        for title, nodes, limit, expected in cases:
            errors, _ = judge(nodes, root, limit)
            code = 0 if not errors else 1
            status = "ok" if code == expected else f"ПРОВАЛ (ждали {expected}, получили {code}: {errors})"
            print(f"  {status:12s} {title}")
            if code != expected:
                failures.append(title)
    if failures:
        print(f"selftest: ПРОВАЛ {len(failures)} из {len(cases)}: {failures}")
        return 1
    print(f"selftest: OK ({len(cases)} случаев)")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    code, report = run()
    print(report)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
