"""Coverage of the literature registry: what each record can actually support.

Documents should cite these numbers instead of remembering them (the repository has already been bitten
twice by descriptive counts drifting in prose). Offline: reads the registry blocks and `papers/`.

Usage:
    python3 tools/lit_coverage.py             # print
    python3 tools/lit_coverage.py --write    # write literature/coverage.json
    python3 tools/lit_coverage.py --check    # gate mode: red if the committed file is stale
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "docs" / "ELEPHANT-LITERATURE.md"
PAPERS = ROOT / "papers"
OUT = ROOT / "literature" / "coverage.json"

SECTION_RE = re.compile(r"^### (L-\d{3}) · (.+)$", re.M)
BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.S)


def build_report() -> dict:
    text = REGISTRY.read_text(encoding="utf-8")
    marks = list(SECTION_RE.finditer(text))
    levels: dict[str, int] = {}
    total = 0
    with_locator = 0
    with_artifact = 0
    with_abstract_sha = 0
    legacy = 0
    no_locator: list[str] = []
    downgraded: list[str] = []
    for i, m in enumerate(marks):
        lid = m.group(1)
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end]
        blocks = BLOCK_RE.findall(body)
        if len(blocks) != 1:
            continue
        try:
            block = json.loads(blocks[0])
        except json.JSONDecodeError:
            continue
        total += 1
        level = (block.get("access") or {}).get("level")
        levels[level] = levels.get(level, 0) + 1
        loc = block.get("locator") or {}
        has_loc = any(loc.get(k) for k in ("doi", "arxiv", "openalex", "pmid", "url"))
        with_locator += bool(has_loc)
        if not has_loc:
            no_locator.append(lid)
        with_artifact += bool((block.get("access") or {}).get("artifact"))
        with_abstract_sha += bool(block.get("abstract_sha256"))
        legacy += bool(block.get("legacy"))
        if block.get("downgrade_reason"):
            downgraded.append(lid)

    papers = sorted(p.name for p in PAPERS.iterdir() if p.is_file()) if PAPERS.exists() else []
    return {
        "records": total,
        "sections": len(marks),
        "by_level": dict(sorted(levels.items())),
        "with_locator": with_locator,
        "without_locator": len(no_locator),
        "without_locator_ids": no_locator,
        "with_artifact": with_artifact,
        "with_abstract_sha256": with_abstract_sha,
        "legacy": legacy,
        "downgraded": downgraded,
        "papers_files": len(papers),
    }


def check_committed(report: dict) -> int:
    """Gate mode: the committed coverage.json must equal a fresh recount."""
    if not OUT.exists():
        print("COVERAGE_DRIFT: нет literature/coverage.json — запусти python3 tools/lit_coverage.py --write")
        return 1
    try:
        committed = json.loads(OUT.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"COVERAGE_DRIFT: literature/coverage.json не разбирается как JSON: {exc}")
        return 1
    committed.pop("generated_at_utc", None)  # штамп генерации не участвует в сверке
    if committed == report:
        print(f"coverage.json свежий: records {report['records']}, sections {report['sections']}")
        return 0
    print("COVERAGE_DRIFT: literature/coverage.json отстал от реестра — "
          "запусти python3 tools/lit_coverage.py --write (числа в docs обязаны идти отсюда)")
    for k in sorted(set(report) | set(committed)):
        if report.get(k) != committed.get(k):
            print(f"  {k}: в файле {committed.get(k)!r}, по свежему пересчёту {report.get(k)!r}")
    return 1


def main(argv: list[str]) -> int:
    report = build_report()
    if "--check" in argv:
        return check_committed(report)
    if "--write" in argv:
        report = dict(report)
        report["generated_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if "--write" in argv:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"written {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
