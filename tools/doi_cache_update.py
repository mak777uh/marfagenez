"""DOI cache updater for the literature DOI hard-gate (B5, PLAN-AUDIT-MERGE-2026-11-30).

The gate (checks/literature_contract.py, rule R11) checks every registry record that
carries a DOI against an OFFLINE cache, so the gate itself never touches the network.
This tool is the only place that talks to Crossref/EuropePMC:

    python3 tools/doi_cache_update.py                  # resolve, print report, no writes
    python3 tools/doi_cache_update.py --write          # ... and write literature/doi-cache.json
    python3 tools/doi_cache_update.py --sync-registry   # adopt resolved title/year into the registry
                                                       # bibliographic blocks (AFTER reviewing the
                                                       # report; use only where the DOI is right)

Why --sync-registry exists: most legacy bibliographic titles are Russian glosses of the
claim, not the paper's own title, so the fuzzy title check against the publisher's record
is meaningless until the registry carries the canonical title. The sync replaces ONLY
`bibliographic.title` / `bibliographic.year` inside the record's json block; section
headers (Russian glosses) and prose stay untouched.

A DOI that resolves at NEITHER source is recorded as `unresolved` — the gate reddens on
it. That is the Segura/Tomasik phantom-citation class (Q-004/Q-020): fabricated DOIs
must fail, not silently pass. One DOI may back several records (canonical + duplicate_of
pointers), so the cache keeps per-record resolution inputs under `records`.

NEVER run --sync-registry blindly: a title mismatch may mean the DOI points at a
DIFFERENT paper than the record claims (the resolver surfaced several such candidates —
L-041, L-043, L-046, L-064, L-065, L-078, L-083). Those need per-record triage first.
"""

from __future__ import annotations

import difflib
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "docs" / "ELEPHANT-LITERATURE.md"
CACHE = ROOT / "literature" / "doi-cache.json"

SECTION_RE = re.compile(r"^### (L-\d{3}) · (.+)$", re.M)
BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.S)

UA = "marfagenez-doi-gate/1.0 (mailto:mak777uh@users.noreply.github.com)"
TITLE_THRESHOLD = 0.75
SLEEP_BETWEEN = 0.35
RETRIES = 3


def _norm_title(s: str) -> str:
    return " ".join(re.sub(r"[^0-9a-zа-яё]+", " ", (s or "").lower()).split())


def title_ratio(a: str, b: str) -> float:
    na, nb = _norm_title(a), _norm_title(b)
    if not na or not nb:
        return 0.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def _http_json(url: str) -> tuple[int, dict | None]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return exc.code, (json.loads(body) if body.startswith("{") else None)
    except Exception:
        return 0, None


def resolve_crossref(doi: str) -> tuple[str, str | None, int | None] | None:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    status, data = _http_json(url)
    if status == 200 and isinstance(data, dict):
        msg = data.get("message") or {}
        title = (msg.get("title") or [""])[0]
        parts = ((msg.get("issued") or {}).get("date-parts") or [[None]])[0]
        year = parts[0] if parts and isinstance(parts[0], int) else None
        return "crossref", title or None, year
    return None


def resolve_europepmc(doi: str) -> tuple[str, str | None, int | None] | None:
    url = ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:"
           + urllib.parse.quote(f'"{doi}"') + "&format=json")
    status, data = _http_json(url)
    if status == 200 and isinstance(data, dict):
        results = ((data.get("resultList") or {}).get("result")) or []
        if results:
            r = results[0]
            try:
                year = int(r.get("pubYear")) if r.get("pubYear") else None
            except (TypeError, ValueError):
                year = None
            return "europepmc", r.get("title") or None, year
    return None


def resolve(doi: str) -> tuple[str, str | None, int | None, int | None]:
    """(status, source, title, year): 'resolved' or 'unresolved'."""
    for attempt in range(RETRIES):
        hit = resolve_crossref(doi)
        if hit is None:
            hit = resolve_europepmc(doi)
        if hit is not None:
            source, title, year = hit
            if title:
                return "resolved", source, title, year
        if attempt + 1 < RETRIES:
            time.sleep(1.0 + attempt)
    return "unresolved", None, None, None


def registry_records() -> list[dict]:
    text = REGISTRY.read_text(encoding="utf-8")
    marks = list(SECTION_RE.finditer(text))
    out = []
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
        doi = ((block.get("locator") or {}).get("doi") or "").strip().lower()
        if doi:
            bib = block.get("bibliographic") or {}
            out.append({"L": lid, "doi": doi,
                        "title": bib.get("title"), "year": bib.get("year")})
    return out


def main(argv: list[str]) -> int:
    do_write = "--write" in argv
    do_sync = "--sync-registry" in argv
    recs = registry_records()
    by_doi: dict[str, list[dict]] = {}
    for r in recs:
        by_doi.setdefault(r["doi"], []).append(r)
    print(f"registry: {len(recs)} записей с DOI, {len(by_doi)} уникальных DOI")

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    entries: dict[str, dict] = {}
    unresolved = []
    mismatches = []
    for doi, owners in by_doi.items():
        status, source, rtitle, ryear = resolve(doi)
        rec_info = {}
        for r in owners:
            ratio = title_ratio(r["title"] or "", rtitle or "")
            year_ok = r["year"] is not None and ryear is not None and abs(int(r["year"]) - int(ryear)) <= 1
            rec_info[r["L"]] = {"registry_title": r["title"], "registry_year": r["year"],
                               "title_match": round(ratio, 3), "year_match": bool(year_ok)}
        entries[doi] = {"status": status, "source": source,
                        "resolved_title": rtitle, "resolved_year": ryear,
                        "records": rec_info, "resolved_at": now}
        for r in owners:
            info = rec_info[r["L"]]
            if status == "unresolved":
                unresolved.append((r["L"], doi))
                print(f"  UNRESOLVED {r['L']} {doi}")
            elif info["title_match"] < TITLE_THRESHOLD or not info["year_match"]:
                mismatches.append(r["L"])
                print(f"  mismatch {r['L']} {doi}: ratio={info['title_match']:.2f} "
                      f"reg_year={r['year']} resolved_year={ryear}")
                print(f"           registry : {(r['title'] or '')[:90]}")
                print(f"           resolved  : {(rtitle or '')[:90]}")
            else:
                print(f"  ok        {r['L']} {doi} ratio={info['title_match']:.2f} year={ryear}")
        time.sleep(SLEEP_BETWEEN)

    report = {"version": 2, "updated_at": now,
              "threshold_title": TITLE_THRESHOLD, "entries": entries}
    print(f"unique DOIs: {len(entries)}, resolved: {len(entries) - len(unresolved)}/{len(entries)}, "
          f"unresolved: {len(unresolved)}, title/year mismatches: {len(mismatches)} {mismatches}")

    if do_write:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"written {CACHE.relative_to(ROOT)}")

    if do_sync:
        if unresolved:
            print("sync ABORTED: есть unresolved DOI — сначала разберись с ними (фантомный класс Q-004/Q-020)")
            return 1
        text = REGISTRY.read_text(encoding="utf-8")
        marks = list(SECTION_RE.finditer(text))
        changed = 0
        for i in range(len(marks) - 1, -1, -1):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            body_start, body_end = marks[i].end(), end
            body = text[body_start:body_end]
            m = BLOCK_RE.search(body)
            if not m:
                continue
            try:
                block = json.loads(m.group(1))
            except json.JSONDecodeError:
                continue
            doi = ((block.get("locator") or {}).get("doi") or "").strip().lower()
            if not doi or doi not in entries:
                continue
            e = entries[doi]
            if e["status"] != "resolved" or not e["resolved_title"]:
                continue
            bib = block.get("bibliographic") or {}
            if bib.get("title") == e["resolved_title"] and bib.get("year") == e["resolved_year"]:
                continue
            bib["title"], bib["year"] = e["resolved_title"], e["resolved_year"]
            block["bibliographic"] = bib
            new_raw = json.dumps(block, ensure_ascii=False, indent=1)
            body = body[:m.start(1)] + new_raw + body[m.end(1):]
            text = text[:body_start] + body + text[body_end:]
            changed += 1
        REGISTRY.write_text(text, encoding="utf-8")
        print(f"sync: bibliographic обновлён у {changed} записей (канонические title/year из резолва)")

    return 0 if not unresolved else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
