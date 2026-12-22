"""B5 phase 2: targeted locator fixes for records whose DOI points at a different
work than the record actually read (found by the 2026-11-30 resolution triage).

L-055: locator.doi 10.1196/annals.1297.094 (2004 Annals) but the verified source
       per via_detail is Gavrilov & Gavrilova 2024, Biochemistry (Mosc) 89:341-355,
       PMC11090256, doi 10.1134/S0006297924020123 -> adopt the real source DOI.
L-061: locator.doi 10.4324/9781003528937-24 is a 2024 chapter of a different work;
       the record itself admits "DOI в locator ведёт на другую работу"; the read
       source is the Moreno & Mossio book via HAL hal-01151449 -> doi null,
       url = HAL deposit.
L-064: locator.doi 10.1371/journal.pcbi.1003195 resolves to "Flux Imbalance
       Analysis..." (2013), but the record read and quotes arXiv:0808.0321
       "Flux networks in metabolic graphs" -> doi null, arxiv = 0808.0321,
       year 2009 per the record's own via_detail.
L-078: locator.doi 10.1038/s41540-024-00383-z (2024) but the verified source per
       via_detail is Sauls, Li & Jun, doi 10.1016/j.ceb.2016.02.004 -> adopt.
L-083: locator.doi 10.1162/106454600568375 resolves to the ECAL'99 debate report,
       while the record quotes Pattee's "Simulations, Realizations, and Theories
       of Life" (1987) via the figshare deposit 10.13140/2.1.1871.8723 ->
       doi null, url = the figshare DOI link.

Run: python3 tools/doi_cache_update.py --write   (before, to have cache fresh)
     python3 <this script>
     python3 tools/doi_cache_update.py --write   (re-resolve new DOIs)
     python3 tools/doi_cache_update.py --sync-registry
     python3 tools/doi_cache_update.py --write   (refresh inputs after sync)
"""

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "docs" / "ELEPHANT-LITERATURE.md"

SECTION_RE = re.compile(r"^### (L-\d{3}) · (.+)$", re.M)
BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.S)

def _fix_l055(b):
    b["locator"]["doi"] = "10.1134/S0006297924020123"
    return b


def _fix_l061(b):
    b["locator"]["doi"] = None
    b["locator"]["url"] = "https://hal.science/hal-01151449"
    return b


def _fix_l064(b):
    b["locator"]["doi"] = None
    b["locator"]["arxiv"] = "0808.0321"
    b["bibliographic"]["year"] = 2009
    return b


def _fix_l078(b):
    b["locator"]["doi"] = "10.1016/j.ceb.2016.02.004"
    return b


def _fix_l083(b):
    b["locator"]["doi"] = None
    b["locator"]["url"] = "https://doi.org/10.13140/2.1.1871.8723"
    return b


FIXES = {
    "L-055": _fix_l055,
    "L-061": _fix_l061,
    "L-064": _fix_l064,
    "L-078": _fix_l078,
    "L-083": _fix_l083,
}


def main() -> int:
    text = REGISTRY.read_text(encoding="utf-8")
    marks = list(SECTION_RE.finditer(text))
    changed = 0
    for i in range(len(marks) - 1, -1, -1):
        lid = marks[i].group(1)
        if lid not in FIXES:
            continue
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        start = marks[i].end()
        body = text[start:end]
        m = BLOCK_RE.search(body)
        if not m:
            print(f"FAIL: {lid} нет json-блока")
            return 1
        try:
            block = json.loads(m.group(1))
        except json.JSONDecodeError as exc:
            print(f"FAIL: {lid} битый JSON: {exc}")
            return 1
        old_doi = (block.get("locator") or {}).get("doi")
        block = FIXES[lid](block)
        new_raw = json.dumps(block, ensure_ascii=False, indent=1)
        body = body[:m.start(1)] + new_raw + body[m.end(1):]
        text = text[:start] + body + text[end:]
        changed += 1
        print(f"  {lid}: doi {old_doi} -> {(block['locator']).get('doi')} (url={bool((block['locator']).get('url'))}, arxiv={(block['locator']).get('arxiv')})")
    REGISTRY.write_text(text, encoding="utf-8")
    print(f"fixed {changed}/5")
    return 0 if changed == 5 else 1


if __name__ == "__main__":
    raise SystemExit(main())
