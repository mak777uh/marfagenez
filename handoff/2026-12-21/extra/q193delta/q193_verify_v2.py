# -*- coding: utf-8 -*-
"""Q-193 C1 v2 INDEPENDENT verifier (read-only).
Reads the repo ONLY via `git show <SHA>:path` (never the working tree).
Checks, against q193-parameter-map-evidence-v2.json + q193-parameter-map-draft-v2.md:
  1. every locator/quote in evidence matches git show output byte-exactly (>=213 expected)
  2. counts block equals recomputation from raw arrays (parameters, dimensions, pairs, kinds, verdicts, open items)
  3. clean R4 taxonomy: verdict labels and kind labels are exact singletons; counts match raw
  4. registry coverage recomputed from git show JSON equals evidence block (by file field)
  5. R2 non-attribution: FORMULA-REPAIR-CAPACITY locators only inside r2_non_attribution;
     draft-v2 carries the statement; RepairCapacity.lean has collapse_threshold; registry F-032 -> RepairCapacity.lean
  6. R1 cells: LB-I/LB-w/LB-m/LB-rho declared with lineage.rs:28/30/32/34; O1 premise fixed; P2 argument clean
  7. R3: head pin, F1 points at full SHA, rebase intersection empty
  8. R5: inclusion rule + boundary + LB-birth_threshold row; SelfReference/MetabolicWorld registry = 0
  9. overclaim scan of draft-v2: status labels only in scale quotes; every inequality line classified;
     no cross-law chained-inequality patterns outside quotes
Prints a full log to stdout; exit code 0 iff all checks pass.
Run with PYTHONDONTWRITEBYTECODE=1.
"""
import json, subprocess, re, sys, pathlib

REPO = pathlib.Path("/root/marfagenez")
OUT = pathlib.Path("/mnt/c/Users/Admin/.vibe/scratch/63f4b9d9-8de2-4fe8-8012-eaafe8e73a5c")
SHA = "ca54af21a67df265666b7246b1fe279ad4feda7c"
HIST = "53a7f78bd5d0cf72f66eec0bf760e4217af76921"
NOT_ID = "не отождествимо"
NEEDS = "требуется решение"

results = []
def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS" if ok else "FAIL"), "|", name, ("| " + detail) if detail else "")

def git_show(path, sha=SHA):
    r = subprocess.run(["git", "-C", str(REPO), "show", "%s:%s" % (sha, path)],
                       capture_output=True)
    if r.returncode != 0:
        raise SystemExit("git show failed for %s: %s" % (path, r.stderr.decode()[:200]))
    return r.stdout.decode("utf-8")

_cache = {}
def lines(path):
    if path not in _cache:
        _cache[path] = git_show(path).splitlines()
    return _cache[path]

ev = json.loads((OUT / "q193-parameter-map-evidence-v2.json").read_text(encoding="utf-8"))
draft = (OUT / "q193-parameter-map-draft-v2.md").read_text(encoding="utf-8")
draft_lines = draft.splitlines()

# ---------------------------------------------------------------- 1. quotes
quotes = []  # (json_path, locator, quote)
def walk(o, path):
    if isinstance(o, dict):
        if "locator" in o and "quote" in o:
            quotes.append((path, o["locator"], o["quote"]))
        else:
            for k, v in o.items():
                walk(v, path + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, path + "/%d" % i)
walk(ev, "root")

bad = 0
cited_paths = set()
for jpath, loc, quote in quotes:
    p, rng = loc.rsplit(":", 1)
    cited_paths.add(p)
    ls = lines(p)
    if "-" in rng:
        a, b = rng.split("-")
        expect = "\n".join(ls[int(a) - 1:int(b)])
    else:
        expect = ls[int(rng) - 1]
    if expect != quote:
        bad += 1
        print("MISMATCH", jpath, loc)
        print("  json:", repr(quote[:100]))
        print("  repo:", repr(expect[:100]))
check("quotes: all locator/quote pairs match git show %s" % SHA[:12], bad == 0,
      "checked=%d mismatches=%d" % (len(quotes), bad))
check("quotes: count >= 213", len(quotes) >= 213, "checked=%d" % len(quotes))

# ---------------------------------------------------------------- 2/3. counts + clean taxonomy
P = ev["parameters"]; PAIRS = ev["pairs"]; OPEN = ev["open_items"]; C = ev["counts"]
per_law = {}
for p in P:
    k = p["law"].split(" ")[0]
    per_law[k] = per_law.get(k, 0) + 1
recomputed = {
    "parameters": len(P),
    "parameters_per_law": per_law,
    "pairs_total": len(PAIRS),
    "pairs_kind_split": {k: len([p for p in PAIRS if p["kind"] == k]) for k in ("same-name", "semantic")},
    "verdict_split": {NOT_ID: len([p for p in PAIRS if p["verdict"] == NOT_ID]),
                      NEEDS: len([p for p in PAIRS if p["verdict"] == NEEDS])},
    "open_items": len(OPEN),
    "dimensions_declared": len([p for p in P if p["dimension_status"] == "объявлено"]),
    "dimensions_not_declared": len([p for p in P if p["dimension_status"] == "не объявлено"]),
}
check("counts: block equals recomputation", all(C.get(k) == v for k, v in recomputed.items()),
      "recomputed=%s" % json.dumps(recomputed, ensure_ascii=False))
check("counts: dimension_status values are exactly {объявлено, не объявлено}",
      set(p["dimension_status"] for p in P) <= {"объявлено", "не объявлено"},
      str(sorted(set(p["dimension_status"] for p in P))))
check("R4: verdict labels are clean singletons",
      all(p["verdict"] in (NOT_ID, NEEDS) for p in PAIRS),
      str(sorted(set(p["verdict"] for p in PAIRS))))
check("R4: kind labels are exactly {same-name, semantic}",
      set(p["kind"] for p in PAIRS) == {"same-name", "semantic"},
      str(sorted(set(p["kind"] for p in PAIRS))))
check("R4: counts verdict_split matches raw verdicts",
      C["verdict_split"] == recomputed["verdict_split"], str(C["verdict_split"]))
check("R4: P2 and P5 basis names the role argument",
      all("role" in p["verdict_basis"] or "ролев" in p["verdict_basis"]
          for p in PAIRS if p["id"] in ("P2", "P5")),
      "; ".join("%s: %s" % (p["id"], p["verdict_basis"]) for p in PAIRS if p["id"] in ("P2", "P5")))
check("R4: verdict definitions present",
      ev.get("r4_verdict_definitions", {}).get(NOT_ID) and ev.get("r4_verdict_definitions", {}).get(NEEDS)
      and ev.get("r4_kind_taxonomy", {}).get("same-name") and ev.get("r4_kind_taxonomy", {}).get("semantic"))

# ---------------------------------------------------------------- 4. registry coverage
links = json.loads(git_show("lab/lean-formula-links.json"))
targets = {"heredityceiling.lean": "HeredityCeiling", "repaireconomy.lean": "RepairEconomy",
           "lineageband.lean": "LineageBand", "priceidentity.lean": "PriceIdentity",
           "repaircapacity.lean": "RepairCapacity", "selfreference.lean": "SelfReference",
           "metabolicworld.lean": "MetabolicWorld"}
reg = {v: [] for v in targets.values()}
for sec in ("links", "adjacent", "weaker"):
    for e in links.get(sec, []) or []:
        f = (e.get("file") or "").lower()
        for fn, law in targets.items():
            if f.endswith(fn):
                reg[law].append({"section": sec, "formula_id": e.get("formula_id"),
                                 "declaration": e.get("declaration"), "relation": e.get("relation"),
                                 "review_status": e.get("review_status"), "file": e.get("file")})
def norm(hits):
    return sorted(json.dumps(h, ensure_ascii=False, sort_keys=True) for h in hits)
reg_ok = all(norm(reg[law]) == norm(ev["registry_coverage_computed"]["hits_by_file_field"][law])
             for law in targets.values())
check("registry: recomputed coverage (by file field) equals evidence block", reg_ok,
      "; ".join("%s=%d" % (law, len(reg[law])) for law in targets.values()))
check("R5: SelfReference and MetabolicWorld have 0 registry records",
      len(reg["SelfReference"]) == 0 and len(reg["MetabolicWorld"]) == 0)

# ---------------------------------------------------------------- 5. R2 non-attribution
frc_outside = [jpath for jpath, loc, _ in quotes
               if "FORMULA-REPAIR-CAPACITY" in loc and "/r2_non_attribution" not in jpath]
check("R2: FORMULA-REPAIR-CAPACITY locators only inside r2_non_attribution", not frc_outside,
      str(frc_outside))
check("R2: draft-v2 carries the non-attribution statement",
      "Non-attribution" in draft and "RepairCapacity.lean" in draft and "F-032" in draft)
check("R2: RepairCapacity.lean at HEAD declares collapse_threshold",
      "collapse_threshold" in git_show("laws/Medium/RepairCapacity.lean"))
check("R2: registry has F-032 -> RepairCapacity.lean",
      any(h["formula_id"] == "F-032" and (h["file"] or "").endswith("RepairCapacity.lean")
          for h in reg["RepairCapacity"]))
check("R2: superseded warning present in evidence and draft",
      "SUPERSEDED" in ev["r2_non_attribution"]["superseded_warning"] and "SUPERSEDED" in draft)

# ---------------------------------------------------------------- 6. R1 cells
def param_by_id(pid):
    return next(p for p in P if p["id"] == pid)
r1_map = {"LB-I": "28", "LB-w": "30", "LB-m": "32", "LB-ρ": "34"}
r1_ok = True
for pid, ln in r1_map.items():
    p = param_by_id(pid)
    has = any(e["locator"] == "core/src/lineage.rs:%s" % ln for e in p["dimension_evidence"])
    if not (p["dimension_status"] == "объявлено" and has):
        r1_ok = False
        print("R1 cell bad:", pid, p["dimension_status"], [e["locator"] for e in p["dimension_evidence"]])
check("R1: LB-I/LB-w/LB-m/LB-rho declared with lineage.rs:28/30/32/34", r1_ok)
o1 = next(o for o in OPEN if o["id"] == "O1")["text"]
check("R1: O1 premise fixed (projection, g·I; no false 'nowhere declared')",
      ("проекц" in o1.lower()) and ("g·I" in o1) and ("ни в lineage.rs" not in o1)
      and ("не объявлена ни в" not in o1))
p2 = next(p for p in PAIRS if p["id"] == "P2")
check("R1: P2 argument clean (no false undeclared-LB-rho reference)",
      "не объявлено → O1" not in p2["argument"] and "размерность LB-ρ не объявлено" not in p2["argument"]
      and "целость/энергия" in p2["argument"])
check("R1: r1_runtime_dimension_source block present with option a",
      ev.get("r1_runtime_dimension_source", {}).get("option", "").startswith("a"))

# ---------------------------------------------------------------- 7. R3 re-stamp
check("R3: evidence head pinned to full SHA", ev["head"] == SHA, ev["head"])
check("R3: historical head recorded", ev.get("historical_head") == HIST)
f1_lines = [l for l in draft_lines if l.startswith("1. **F1")]
check("R3: F1 points at the actual full SHA", len(f1_lines) == 1 and SHA in f1_lines[0])
changed = subprocess.run(["git", "-C", str(REPO), "diff", "--name-only", HIST, SHA],
                         capture_output=True, text=True).stdout.split()
inter = sorted(cited_paths & set(changed))
check("R3: rebase clean — no cited file changed between %s and %s" % (HIST[:8], SHA[:8]),
      not inter, "changed=%s intersection=%s" % (changed, inter))
check("R3: evidence rebase block records empty intersection",
      ev["r3_rebase"]["cited_files_intersection_with_changed"] == [])

# ---------------------------------------------------------------- 8. R5 inclusion rule
ir = ev.get("r5_inclusion_rule", {})
check("R5: inclusion rule block with boundary list",
      bool(ir.get("rule")) and len(ir.get("excluded_boundary", [])) >= 4 and bool(ir.get("added_rows")))
check("R5: LB-birth_threshold row added",
      any(p["id"] == "LB-birth_threshold" for p in P))
check("R5: every parameter has role and definition evidence",
      all(p["role_evidence"] and p["definition_evidence"] for p in P))

# ---------------------------------------------------------------- 9. overclaim scan of draft-v2
STATUS_WORDS = ["Empirically supported", "Formally verified", "Cross-domain supported", "Computationally verified"]
loc_re = re.compile(r"`[A-Za-z0-9_./-]+:\d+(-\d+)?`")
sec = ""
status_bad = []
ineq_classes = {"QUOTE": 0, "TABLE": 0, "LOCATOR_PROSE": 0, "UNCLASSIFIED": 0}
unclassified = []
OPS = ["≤", "≥", "⟺"]
def sym(s):
    return r"(?<![A-Za-zА-Яа-яё])" + re.escape(s) + r"(?![A-Za-zА-Яа-яё])"
FORBIDDEN = [
    re.compile(sym("μ") + r".{0,80}[≤≥].{0,80}" + sym("income")),
    re.compile(sym("income") + r".{0,80}[≤≥].{0,80}" + sym("μ")),
    re.compile(sym("κ") + r".{0,60}[≤≥].{0,60}" + sym("w")),
    re.compile(sym("δ") + r".{0,60}[≤≥].{0,60}" + sym("w")),
    re.compile(sym("ρ") + r".{0,60}[≤≥].{0,60}" + sym("I")),
    re.compile(r"[≤≥].{0,40}⇒.{0,40}[≤≥]"),
    re.compile(r"[≤≥].{0,40}∧.{0,40}[≤≥]"),
]
forbidden_hits = []
for i, l in enumerate(draft_lines, 1):
    if l.startswith("## "):
        sec = l
    if any(w in l for w in STATUS_WORDS):
        if not (l.lstrip().startswith("- `") and "MATH-CONTOUR-001.md:4" in l):
            status_bad.append((i, l[:80]))
    if any(op in l for op in OPS):
        is_table = l.startswith("|")
        is_quote = ("«" in l) and bool(loc_re.search(l))
        if is_table and ("## 1." in sec or "## 2." in sec or "## 0" in sec):
            ineq_classes["TABLE"] += 1
        elif is_quote:
            ineq_classes["QUOTE"] += 1
        elif loc_re.search(l):
            ineq_classes["LOCATOR_PROSE"] += 1
        else:
            ineq_classes["UNCLASSIFIED"] += 1
            unclassified.append((i, l[:100]))
        # forbidden cross-law chained patterns: prose lines only (tables/quotes are evidence cells)
        if not is_table and not is_quote:
            stripped = re.sub(r"`[^`]*`", " ", l)
            for rx in FORBIDDEN:
                if rx.search(stripped):
                    forbidden_hits.append((i, rx.pattern, l[:100]))
check("overclaim: status labels appear only in §7 scale quotes", not status_bad, str(status_bad))
check("overclaim: every inequality line classified (quote/table/locator-prose)",
      ineq_classes["UNCLASSIFIED"] == 0,
      "classes=%s unclassified=%s" % (ineq_classes, unclassified[:5]))
check("overclaim: no cross-law chained-inequality patterns outside quotes",
      not forbidden_hits, str(forbidden_hits[:5]))
check("overclaim: map labeled Candidate in draft",
      "**Candidate**" in draft and "MATH-CONTOUR-001.md:44" in draft)
check("inequality-line audit logged", True, "classes=%s" % ineq_classes)

# ---------------------------------------------------------------- summary
fails = [r for r in results if not r[1]]
print()
print("=== SUMMARY ===")
print("quotes checked: %d, mismatches: %d" % (len(quotes), bad))
print("checks total: %d, failed: %d" % (len(results), len(fails)))
for name, ok, detail in fails:
    print("FAILED:", name, "|", detail)
print("RESULT:", "ALL_CHECKS_PASS" if not fails else "CHECKS_FAILED")
sys.exit(0 if not fails else 1)
