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
  A3  набор путей-адресов **объявлен поимённо** в `kg/evidence_paths.json` (пара «узел|путь»).
      Новый путь обязан быть объявлен правкой файла, а объявленный, которого больше нет, обязан
      быть убран — иначе КРАСНО с именем. Зачем так, а не счётчиком: до 07.12.2026 здесь стоял
      потолок «708», и любой честный рост корпуса (четыре новых workcell/bundle-узла — каждый с
      одним файлом-артефактом) ронял гейт, не называя виновника; поднять потолок значило
      ослабить, а понижать было нечего. Объявленный список называет виновника всегда и требует
      правки в диффе, то есть строже счётчика, а не мягче
  A4  `--selftest` держит обе стороны на синтетическом графе
  A6  путь-адрес свидетельства обязан быть ЗАКОММИЧЕН (`git ls-files`): файл,
      который есть в рабочем дереве, но не в git, на раннере/чистом клоне
      отсутствует, и ссылка там «не ведёт никуда». Так падал hosted-гейт
      (прогон 8f528f7d: мерж 0c990a9c принёс пересборку kg/nodes.jsonl с
      memory-узлами, не закоммитив 10 run-файлов). A6 краснит это в живом
      дереве ДО пуша и поимённо называет файлы для коммита
  A5  `--update` перезаписывает объявленный список текущим состоянием; запускается руками при
      осознанном росте корпуса, и диффа файла достаточно для ревью

Коды возврата: 0 — зелено; 1 — красное; 3 — проверять нечего (нет узлов).

Usage:
    python3 checks/kg_evidence_addresses.py
    python3 checks/kg_evidence_addresses.py --selftest
    python3 checks/kg_evidence_addresses.py --update
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
NODES = ROOT / "kg/nodes.jsonl"
BASELINE = ROOT / "kg/evidence_paths.json"
MAX_NAMED = 8


def load_nodes(path: pathlib.Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_declared(path: pathlib.Path) -> set[str] | None:
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return set(data.get("refs") or [])


def lands_on_node(ref: str, by_id: set[str]) -> bool:
    for candidate in (ref, "X-" + ref, "EV-" + ref):
        if any(node_id == candidate or node_id.startswith(candidate + "-") for node_id in by_id):
            return True
    return False


def tracked_files(root: pathlib.Path) -> set[str] | None:
    """Пути в git-индексе; None — git не отвечает (fail-closed: A6 не судят молча)."""
    try:
        proc = subprocess.run(["git", "-C", str(root), "ls-files", "-z"],
                              capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return {p.decode("utf-8", "replace") for p in proc.stdout.split(b"\0") if p}


def judge(nodes: list[dict], root: pathlib.Path,
          declared: set[str] | None) -> tuple[list[str], dict]:
    errors: list[str] = []
    tracked = tracked_files(root)
    if tracked is None:
        errors.append("git ls-files не отвечает — закоммиченность путей-адресов не проверить "
                      "(A6 fail-closed): это не зелено, разберись со средой")
    by_id = {n["id"] for n in nodes}
    holes: list[str] = []
    current: set[str] = set()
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
            current.add(f"{node['id']}|{ref}")
            if tracked is not None and ref not in tracked:
                errors.append(f"путь не в git: {node['id']}|{ref} — файл есть в дереве, "
                              f"но не закоммичен; раннер его не увидит: закоммить или не ссылайся")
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

    if declared is None:
        errors.append(f"объявленного списка нет: {BASELINE.name} — создай руками "
                      f"`python3 checks/kg_evidence_addresses.py --update`")
    else:
        new = sorted(current - declared)
        stale = sorted(declared - current)
        for item in new[:MAX_NAMED]:
            errors.append(f"новый путь не объявлен: {item} — либо объяви "
                          f"(`--update`, диффа видно в ревью), либо не добавляй")
        if len(new) > MAX_NAMED:
            errors.append(f"… и ещё {len(new) - MAX_NAMED} необъявленных путей")
        for item in stale[:MAX_NAMED]:
            errors.append(f"объявленный путь исчез: {item} — убери строку из {BASELINE.name}")
        if len(stale) > MAX_NAMED:
            errors.append(f"… и ещё {len(stale) - MAX_NAMED} исчезнувших путей")
    return errors, {"nodes": len(nodes), "node_refs": node_refs, "file_only": len(current),
                    "holes": len(holes),
                    "declared": -1 if declared is None else len(declared)}


def run(update: bool = False) -> tuple[int, str]:
    if not NODES.is_file():
        return 3, "kg_evidence_addresses: проверять нечего — нет kg/nodes.jsonl"
    nodes = load_nodes(NODES)
    errors, stats = judge(nodes, ROOT, load_declared(BASELINE) if not update else None)
    if update:
        current = set()
        by_id = {n["id"] for n in nodes}
        for node in nodes:
            for entry in node.get("evidence") or []:
                ref = str(entry.get("ref") or "").strip()
                if ref and not lands_on_node(ref, by_id) and (ROOT / ref).is_file():
                    current.add(f"{node['id']}|{ref}")
        BASELINE.write_text(json.dumps(
            {"note": "объявленные пути-адреса свидетельств (узел|путь); новый путь объявляется "
                     "правкой этого файла, см. checks/kg_evidence_addresses.py A3",
             "refs": sorted(current)}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        return 0, f"kg_evidence_addresses: объявлено {len(current)} путей-адресов в {BASELINE.name}"
    lines = [f"узлов {stats['nodes']}, ссылок на узлы {stats['node_refs']}, "
             f"путей-адресов {stats['file_only']} (объявлено {stats['declared']}), "
             f"ссылок без адреса {stats['holes']}"]
    if errors:
        lines.append(f"КРАСНОЕ: нарушений {len(errors)}")
        lines.extend("  " + message for message in errors)
        return 1, "\n".join(lines)
    lines.append("kg_evidence_addresses: зелено — каждая ссылка ведёт на узел или на существующий файл, "
                 "каждый путь-адрес объявлен поимённо, у утверждений путь всегда с цитатой и sha256")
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
        # A6 требует git-репозиторий: A.md закоммичен, B.md — нет
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "selftest@example"], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "selftest"], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "add", "docs/A.md"], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-qm", "fixture"], cwd=root, check=True, capture_output=True)
        (root / "docs" / "B.md").write_text("b\n", encoding="utf-8")
        lit = [{"id": "L-001", "kind": "literature",
                "evidence": [{"kind": "literature", "ref": "docs/A.md"}]}]
        claim_ok = [{"id": "C-004", "kind": "claim",
                     "evidence": [{"kind": "doc", "ref": "docs/A.md", "quote": "a",
                                   "source_sha256": digest}]}]
        cases = [
            ("ссылка на узел при пустом объявленном списке",
             [{"id": "C-001", "kind": "claim", "evidence": [{"kind": "result", "ref": "FINDING-1"}]},
              {"id": "EV-FINDING-1", "kind": "evidence", "evidence": []}], set(), 0),
            ("путь объявлен поимённо",
             lit, {"L-001|docs/A.md"}, 0),
            ("новый путь не объявлен — красное по имени",
             lit, set(), 1),
            ("объявленный путь исчез — красное по имени",
             [{"id": "L-002", "kind": "literature", "evidence": []}], {"L-002|docs/A.md"}, 1),
            ("ссылка в пустоту",
             [{"id": "C-002", "kind": "claim",
               "evidence": [{"kind": "result", "ref": "docs/NO-SUCH.md"}]}], set(), 1),
            ("у утверждения путь без цитаты",
             [{"id": "C-003", "kind": "claim", "evidence": [{"kind": "doc", "ref": "docs/A.md"}]}],
             {"C-003|docs/A.md"}, 1),
            ("у утверждения путь с цитатой и sha256",
             claim_ok, {"C-004|docs/A.md"}, 0),
            ("объявленного списка нет — fail-closed",
             lit, None, 1),
            ("A6: путь на незакоммиченный файл — красное по имени",
             [{"id": "L-003", "kind": "literature",
               "evidence": [{"kind": "literature", "ref": "docs/B.md"}]}], set(), 1),
            ("A6: объявление не спасает незакоммиченный файл",
             [{"id": "L-004", "kind": "literature",
               "evidence": [{"kind": "literature", "ref": "docs/B.md"}]}],
             {"L-004|docs/B.md"}, 1),
        ]
        for title, nodes, declared, expected in cases:
            errors, _ = judge(nodes, root, declared)
            code = 0 if not errors else 1
            status = "ok" if code == expected else f"ПРОВАЛ (ждали {expected}, получили {code}: {errors})"
            print(f"  {status:12s} {title}")
            if code != expected:
                failures.append(title)
        if failures:
            print(f"selftest: ПРОВАЛ {len(failures)} из {len(cases)}: {failures}")
            return 1
    print(f"selftest: OK ({len(cases)} случаев, обе стороны: объявлено/не объявлено/исчезло/дыра/цитата)")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    code, report = run(update=args.update)
    print(report)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
