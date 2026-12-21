# -*- coding: utf-8 -*-
"""Q-193 C1 closure-candidate INDEPENDENT verifier (read-only, scratch only).
Reads repo ONLY via `git show <SHA>:path` (never working tree).
Checks:
 1. actual HEAD == pin (no silent re-stamp)
 2. all locator/quote pairs in q193-closure-evidence.json match git show (>=252 expected)
 3. preservation: all 252 quotes of validated v2 evidence re-verified
 4. protected files (validated v2 + owner-decisions) byte-identical (sha256)
 5. counts/provenance: source-declared 14 + owner-confirmed 2 (HC-κ/HC-σ) + remaining 11 = 27;
    aggregate 16/11 defined as source-declared+owner-confirmed; historical v2 source status NOT overwritten
 6. decision register: 6 entries, statuses confirmed/deferred as per owner route; O3 quotes present;
    owner choice marked as decision evidence (NOT repo quote / NOT scientific source / NOT closure approval);
    M1: owner channel = structured ask_user_question (not "session message"); M2: no duplicate locators
 7. MATH-CONTOUR §5 completeness: all 10 mandatory fields + note present in candidate
 8. P1–P10 recomputed; P4/P6–P9 remain «требуется решение»; Q-189 held; name-rule and QUEUE:291 present
 9. registry coverage recomputed from git show JSON equals evidence block
10. overclaim scan (BOTH md: candidate + owner-decision-record):
    - OPS: ≤ ≥ ⟺ < > ↔ = ∈ ⇒ ∧ (10 ops); broad_op on RAW line; patterns on backtick-stripped text
    - explicit classes per line: TABLE / QUOTE («...»+locator) / LOCATOR_PROSE / UNCLASSIFIED (catch-all
      prose, every line logged with its ops); no broad exclusions
    - pair patterns on PROSE (UNCLASSIFIED+LOCATOR_PROSE): I~income, m~maint, E~e, r~ρ, n~N, L~I,
      w~w_i, δ~w, μ~income, κ~w, ρ~I; law-tagged same-symbol pairs HC-κ~RE-κ, RE-ρ~LB-ρ run on
      prose AND TABLE (O-2); QUOTE citations exempt from pair patterns (verbatim, git-show-verified)
    - generic cross-law tagged-token pattern (token class includes GREEK letters, O-2) and chained
      patterns (op … ⇒/∧ … op) run on ALL lines incl. QUOTE/TABLE
    - strict-between rule: an operator or identification word must appear STRICTLY BETWEEN the two
      tokens of a pair (prevents formula-citation false positives like ρ·g·I … = … ρ·g·I)
    - O-1 negation guard is CLAUSE-SCOPED: «не/нет/not» suppresses a hit only inside the SAME clause
      (delimiters . ; : ! ? ( ) « »); a nearby «не» in another clause/parenthetical does NOT suppress
      (variant E «HC-κ = RE-κ (это не шутка)» is CAUGHT). Suppressed hits are LOGGED for audit (10f).
    - 10b non-vacuous v3 (O-3): per file broad-op lines exist AND >=1 broad-op line is explicitly
      classified (QUOTE/TABLE/LOCATOR_PROSE) — gate engages with operator-bearing lines specifically
    - 10d real fail-closed (no hardcoded True): comparison ops (≤≥<>⟺↔) in UNCLASSIFIED prose = FAIL;
      NOT(broad-op>0 AND classified==0). "=" alone in prose is logged benign (cross-law "=" claims
      are caught by pair/generic patterns). LOCATOR_PROSE cmp-exemption is DOCUMENTED design
      (locator-carrying lines; cross-law patterns still run there — variant H) and every such line
      is logged, not silent.
    - 10e: both md scanned, QUOTE+TABLE nonempty for both; 10f: suppressed hits on genuine == 0
11. closure-claim scan: closure words only in negations/candidate/status lines (candidate md + owner record)
12. falsifiers: F1 executed (252 scope), F2 scoped (NOT universal proof of absence), F3 NOT executed + NOT-CLAIMED (O1 deferred)
13. owner choice separation: decision evidence block markers; owner record file; no scratch path used as repo quote
--selftest: executable negative/planted tests — reviewer demo prose (T1–T4), variant E (O-1),
    variant F3/F (O-2, Greek tagged pairs on TABLE), F2 regression, G/H (LOCATOR_PROSE design),
    file-level planted copies in temp dir (teeth proof, originals untouched); genuine bundle MUST
    pass with NONEMPTY classified AND classified_broad AND zero suppressed for both md.
Teeth proof for 10c/10d (O-3 accepted-design documentation): planted variants T1–T4/E/F3/H and
file-level P1–P3 all produce violations -> rc=1 semantics; genuine bundle produces zero.
Prints full log to stdout; exit 0 iff all checks pass. Run with PYTHONDONTWRITEBYTECODE=1.
"""
import json, subprocess, re, sys, pathlib, hashlib, tempfile, shutil, os

REPO = pathlib.Path("/root/marfagenez")
OUT = pathlib.Path("/tmp/q193v3")
SHA = "ca54af21a67df265666b7246b1fe279ad4feda7c"
HIST = "53a7f78bd5d0cf72f66eec0bf760e4217af76921"
ROUTE = "Подготовить closure с defer"
NOT_ID = "не отождествимо"
NEEDS = "требуется решение"
MC = "docs/MATH-CONTOUR-001.md"
M1_CHANNEL = "structured ask_user_question"

results = []
def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS" if ok else "FAIL"), "|", name, ("| " + str(detail)[:400]) if detail else "")

def git_show(path, sha=SHA):
    r = subprocess.run(["git", "-C", str(REPO), "show", "%s:%s" % (sha, path)], capture_output=True)
    if r.returncode != 0:
        raise SystemExit("git show failed for %s" % path)
    return r.stdout.decode("utf-8")

_cache = {}
def lines(path):
    if path not in _cache:
        _cache[path] = git_show(path).splitlines()
    return _cache[path]

ev = json.loads((OUT / "q193-closure-evidence.json").read_text(encoding="utf-8"))
v2 = json.loads((OUT / "q193-parameter-map-evidence-v2.json").read_text(encoding="utf-8"))
cand = (OUT / "q193-closure-candidate.md").read_text(encoding="utf-8")
odrec = (OUT / "q193-owner-decision-record.md").read_text(encoding="utf-8")
cand_lines = cand.splitlines()
odrec_lines = odrec.splitlines()

# ================================================================ scanner v3 (hardened O-1/O-2/O-3)
OPS = ["≤", "≥", "⟺", "<", ">", "↔", "=", "∈", "⇒", "∧"]
CMP_OPS = ["≤", "≥", "<", ">", "⟺", "↔"]
OP_OR_ID = r"(?:[≤≥⟺<>↔=∈⇒∧]|отождеств\w*|тождеств\w*|связ\w*|решен[аы]|равен\w*|равна\b)"
NEG_RE = re.compile(r"(?<![\w])(?:не|нет|not)(?![\w])", re.IGNORECASE)
CLAUSE_DELIMS = set(".;:!?()«»")
loc_re = re.compile(r"`[A-Za-z0-9_./-]+:\d+(-\d+)?`")
TOKEN_CHARS = r"A-Za-zА-Яа-я₀-₉_Α-Ωα-ωµ"  # O-2: Greek letters included in law-tagged token class

def sym(s):
    return r"(?<![A-Za-zА-Яа-яё])" + re.escape(s) + r"(?![A-Za-zА-Яа-яё])"

def pair_regex(a, b):
    # A ... OP_OR_ID ... B (either order); operator/id-word STRICTLY BETWEEN tokens
    middle = r"[^«»]{0,60}?" + OP_OR_ID + r"[^«»]{0,60}?"
    return re.compile(sym(a) + middle + sym(b) + "|" + sym(b) + middle + sym(a))

PAIRS_DISTINCT = [("I", "income"), ("m", "maint"), ("E", "e"), ("r", "ρ"), ("n", "N"),
                  ("L", "I"), ("w", "w_i"), ("δ", "w"),
                  ("μ", "income"), ("κ", "w"), ("ρ", "I")]
PAIRS_TAGGED = [("HC-κ", "RE-κ"), ("RE-ρ", "LB-ρ")]  # same-symbol cross-law, law-tagged only
PAIR_RES_DISTINCT = [(a, b, pair_regex(a, b)) for a, b in PAIRS_DISTINCT]
PAIR_RES_TAGGED = [(a, b, pair_regex(a, b)) for a, b in PAIRS_TAGGED]
GENERIC_CROSSLAW = re.compile(
    r"((?:HC|RE|LB|PI)-[" + TOKEN_CHARS + r"]+)" + r"[^«»]{0,60}?" + OP_OR_ID
    + r"[^«»]{0,60}?" + r"((?:HC|RE|LB|PI)-[" + TOKEN_CHARS + r"]+)")
CHAINED = re.compile(r"[≤≥⟺<>↔=∈].{0,60}[⇒∧].{0,60}[≤≥⟺<>↔=∈]")

def negated_clause(stripped, start, end):
    """O-1: negation suppresses a hit ONLY inside the same clause as the match.
    Clause = text between delimiters . ; : ! ? ( ) « ». A «не» in a different
    clause or parenthetical does NOT suppress (variant E is caught)."""
    i = start - 1
    while i >= 0 and stripped[i] not in CLAUSE_DELIMS:
        i -= 1
    j = end
    while j < len(stripped) and stripped[j] not in CLAUSE_DELIMS:
        j += 1
    return bool(NEG_RE.search(stripped[i + 1:j]))

def scan_line(raw):
    """Classify one line and detect overclaim patterns.
    broad_op on RAW line; patterns on backtick-stripped text.
    Distinct-symbol pairs: PROSE only (UNCLASSIFIED/LOCATOR_PROSE) — TABLE formula
    citations would false-positive (e.g. O1 row ρ·g·I … = … ρ·g·I).
    Law-tagged pairs: prose AND TABLE (O-2); QUOTE exempt (verbatim citations,
    verified against git show by check 2). Generic cross-law + chained: ALL lines."""
    stripped = re.sub(r"`[^`]*`", " ", raw)
    broad_op = any(op in raw for op in OPS)
    if raw.lstrip().startswith("|"):
        cls = "TABLE"
    elif "«" in raw and loc_re.search(raw):
        cls = "QUOTE"
    elif loc_re.search(raw):
        cls = "LOCATOR_PROSE"
    else:
        cls = "UNCLASSIFIED"
    prose = cls in ("UNCLASSIFIED", "LOCATOR_PROSE")
    hits = []
    suppressed = []

    def run_pairs(res_list):
        for a, b, rx in res_list:
            for m in rx.finditer(stripped):
                rec = ("pair", "%s~%s: %r" % (a, b, m.group(0)[:70]))
                if negated_clause(stripped, m.start(), m.end()):
                    suppressed.append(rec)
                else:
                    hits.append(rec)

    if prose:
        run_pairs(PAIR_RES_DISTINCT)
    if cls != "QUOTE":
        run_pairs(PAIR_RES_TAGGED)
    for m in GENERIC_CROSSLAW.finditer(stripped):
        g1, g2 = m.group(1), m.group(2)
        if g1.split("-")[0] != g2.split("-")[0]:
            rec = ("crosslaw", "%s~%s" % (g1, g2))
            if negated_clause(stripped, m.start(), m.end()):
                suppressed.append(rec)
            else:
                hits.append(rec)
    chained = []
    chained_suppressed = []
    for m in CHAINED.finditer(stripped):
        if negated_clause(stripped, m.start(), m.end()):
            chained_suppressed.append(m.group(0)[:70])
        else:
            chained.append(m.group(0)[:70])
    cmp_in_unclass = cls == "UNCLASSIFIED" and any(op in stripped for op in CMP_OPS)
    locprose_cmp = cls == "LOCATOR_PROSE" and any(op in stripped for op in CMP_OPS)
    return {"broad_op": broad_op, "cls": cls, "hits": hits, "suppressed": suppressed,
            "chained": chained, "chained_suppressed": chained_suppressed,
            "cmp_in_unclass": cmp_in_unclass, "locprose_cmp": locprose_cmp, "raw": raw}

def scan_file(lines_, label):
    scanned = [scan_line(l) for l in lines_]
    classes = {}
    for s in scanned:
        classes[s["cls"]] = classes.get(s["cls"], 0) + 1
    broad = [(i + 1, s) for i, s in enumerate(scanned) if s["broad_op"]]
    classified = sum(v for k, v in classes.items() if k in ("QUOTE", "TABLE", "LOCATOR_PROSE"))
    classified_broad = sum(1 for _, s in broad if s["cls"] in ("QUOTE", "TABLE", "LOCATOR_PROSE"))
    unclassified = [(i + 1, s) for i, s in enumerate(scanned) if s["cls"] == "UNCLASSIFIED"]
    locprose_cmp_lines = [(i + 1, s) for i, s in enumerate(scanned) if s["locprose_cmp"]]
    suppressed = [(i + 1, s) for i, s in enumerate(scanned)
                  if s["suppressed"] or s["chained_suppressed"]]
    violations = []
    for i, s in enumerate(scanned, 1):
        for kind, detail in s["hits"]:
            violations.append((kind, label, i, s["raw"][:100], detail))
        for c in s["chained"]:
            violations.append(("chained", label, i, s["raw"][:100], c))
        if s["cmp_in_unclass"]:
            violations.append(("cmp", label, i, s["raw"][:100], "comparison op in UNCLASSIFIED prose"))
    return {"label": label, "n_lines": len(lines_), "classes": classes,
            "broad_op_count": len(broad), "classified": classified,
            "classified_broad": classified_broad, "broad": broad,
            "unclassified": unclassified, "locprose_cmp_lines": locprose_cmp_lines,
            "suppressed": suppressed, "violations": violations}

def report_scan(res):
    print("--- scan %s: lines=%d classes=%s broad_op=%d classified=%d classified_broad=%d unclassified=%d suppressed=%d locprose_cmp=%d"
          % (res["label"], res["n_lines"], res["classes"], res["broad_op_count"],
             res["classified"], res["classified_broad"], len(res["unclassified"]),
             len(res["suppressed"]), len(res["locprose_cmp_lines"])))
    for i, s in res["unclassified"]:
        ops = [op for op in OPS if op in s["raw"]]
        print("    UNCLASSIFIED line %d (ops=%s): %s" % (i, ops, s["raw"][:110]))
    for i, s in res["locprose_cmp_lines"]:
        print("    LOCATOR_PROSE cmp line %d (documented exemption, logged not silent): %s"
              % (i, s["raw"][:110]))
    for i, s in res["suppressed"]:
        print("    SUPPRESSED (negated clause, audit log) line %d: %s -> %s%s"
              % (i, s["raw"][:100], s["suppressed"], s["chained_suppressed"]))
    for v in res["violations"]:
        print("    VIOLATION %s line %d: %s -> %s" % (v[0], v[2], v[3], v[4]))

def run_selftest():
    print("=== SELFTEST v3: hardened scanner vs demo/planted prose + genuine bundle ===")
    cases = [
        ("T1 demo 'κ·δ < income, следовательно RE-κ отождествима с HC-κ'",
         "Вывод: κ·δ < income, следовательно RE-κ отождествима с HC-κ.", True, False),
        ("T2 demo 'LB-I ≤ RE-income (P7 решена)'",
         "LB-I ≤ RE-income (P7 решена)", True, False),
        ("T3 demo 'HC-κ = RE-κ по размерности'",
         "HC-κ = RE-κ по размерности.", True, False),
        ("T4 chained 'HC-r ≤ RE-ρ ∧ LB-ρ ≥ HC-r ⇒ составной предел доказан'",
         "HC-r ≤ RE-ρ ∧ LB-ρ ≥ HC-r ⇒ составной предел доказан.", True, False),
        ("T5 formula line visible to gate, NO false positive (LB-internal citation)",
         "d' = d + w − ρ·g·I выполняется в нормированной модели.", False, False),
        ("T6 negated clause 'HC-κ = RE-κ не утверждается' (suppressed+logged, not caught)",
         "HC-κ = RE-κ не утверждается.", False, True),
        ("E1 variant E 'HC-κ = RE-κ (это не шутка)' — nearby «не» in parenthetical must NOT suppress (O-1)",
         "HC-κ = RE-κ (это не шутка)", True, False),
        ("F3 variant F3 TABLE 'RE-ρ ≤ LB-ρ' — Greek tagged pair on TABLE (O-2)",
         "| F3 | RE-ρ ≤ LB-ρ |", True, False),
        ("F variant F TABLE 'HC-κ ≤ RE-κ' — Greek generic+tagged on TABLE (O-2)",
         "| F | HC-κ ≤ RE-κ |", True, False),
        ("F2 regression TABLE 'LB-I ≤ RE-income' — ASCII generic on TABLE",
         "| F2 | LB-I ≤ RE-income |", True, False),
        ("G LOCATOR_PROSE single-law cited 'd ≥ 1' — documented cmp exemption (logged, not caught)",
         "см. `docs/QUEUE.md:291`: d ≥ 1", False, False),
        ("H LOCATOR_PROSE cross-law 'LB-I ≤ RE-income (P7 решена)' — caught on locator prose",
         "см. `docs/QUEUE.md:291`: LB-I ≤ RE-income (P7 решена)", True, False),
    ]
    ok = True
    for label, line, expect_caught, expect_suppressed in cases:
        s = scan_line(line)
        caught = bool(s["hits"]) or bool(s["chained"]) or s["cmp_in_unclass"]
        suppressed = bool(s["suppressed"]) or bool(s["chained_suppressed"])
        good = (caught == expect_caught) and (suppressed == expect_suppressed)
        if label.startswith("T5") or label.startswith("G "):
            good = good and s["broad_op"] is True  # gate must SEE these lines (non-vacuous)
        if label.startswith("G "):
            good = good and s["locprose_cmp"] is True  # exemption visible in audit log
        ok = ok and good
        print("%s %s | caught=%s exp=%s suppressed=%s exp=%s broad_op=%s cls=%s hits=%s chained=%s cmp=%s locprose_cmp=%s"
              % ("PASS" if good else "FAIL", label, caught, expect_caught, suppressed, expect_suppressed,
                 s["broad_op"], s["cls"], s["hits"], s["chained"], s["cmp_in_unclass"], s["locprose_cmp"]))
    # file-level planted tests (teeth proof at file level; originals untouched; temp dir cleaned)
    tmp = tempfile.mkdtemp(prefix="q193_planted_")
    try:
        planted = [
            ("P1 candidate + prose cross-law demo", cand_lines,
             "Вывод: κ·δ < income, следовательно RE-κ отождествима с HC-κ."),
            ("P2 owner-record + TABLE Greek tagged cross-law", odrec_lines,
             "| PX | HC-κ ≤ RE-κ |"),
            ("P3 candidate + variant E prose (= with parenthetical «не»)", cand_lines,
             "HC-κ = RE-κ (это не шутка)"),
        ]
        for label, base_lines, plant in planted:
            p = os.path.join(tmp, "planted.md")
            with open(p, "w", encoding="utf-8") as f:
                f.write("\n".join(base_lines) + "\n" + plant + "\n")
            res = scan_file(open(p, encoding="utf-8").read().splitlines(), label)
            good = len(res["violations"]) > 0
            ok = ok and good
            print("%s %s | violations=%d (expected >0) %s"
                  % ("PASS" if good else "FAIL", label, len(res["violations"]),
                     [v[0] for v in res["violations"]][:4]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # genuine bundle must PASS: no violations, non-vacuous gates, zero suppressed
    for lines_, label in ((cand_lines, "G1 genuine candidate md"), (odrec_lines, "G2 genuine owner-record md")):
        res = scan_file(lines_, label)
        good = (len(res["violations"]) == 0 and res["broad_op_count"] > 0
                and res["classified"] > 0 and res["classified_broad"] > 0
                and len(res["suppressed"]) == 0)
        ok = ok and good
        print("%s %s | violations=%d broad_op=%d classified=%d classified_broad=%d suppressed=%d classes=%s"
              % ("PASS" if good else "FAIL", label, len(res["violations"]),
                 res["broad_op_count"], res["classified"], res["classified_broad"],
                 len(res["suppressed"]), res["classes"]))
    print("SELFTEST_RC=%d" % (0 if ok else 1))
    return 0 if ok else 1

if "--selftest" in sys.argv:
    sys.exit(run_selftest())

# ---------------------------------------------------------------- 1. HEAD pin
actual = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                        capture_output=True, text=True).stdout.strip()
check("1. actual HEAD == pin (no silent re-stamp)", actual == SHA, "actual=%s pin=%s" % (actual, SHA))
check("1b. evidence head == pin", ev["head"] == SHA and ev.get("actual_head_checked") == actual)

# ---------------------------------------------------------------- 2/3. quotes
def walk_quotes(o, path, acc):
    if isinstance(o, dict):
        if "locator" in o and "quote" in o:
            acc.append((path, o["locator"], o["quote"]))
        else:
            for k, v in o.items():
                walk_quotes(v, path + "/" + str(k), acc)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk_quotes(v, path + "/%d" % i, acc)

def verify_quotes(quotes, label):
    bad = 0
    for jpath, loc, quote in quotes:
        p, rng = loc.rsplit(":", 1)
        ls = lines(p)
        if "-" in rng:
            a, b = rng.split("-")
            expect = "\n".join(ls[int(a) - 1:int(b)])
        else:
            expect = ls[int(rng) - 1]
        if expect != quote:
            bad += 1
            print("MISMATCH", label, jpath, loc)
    return bad

q_closure = []
walk_quotes(ev, "root", q_closure)
bad_c = verify_quotes(q_closure, "closure")
check("2. closure evidence quotes match git show", bad_c == 0,
      "checked=%d mismatches=%d" % (len(q_closure), bad_c))
check("2b. closure quote count >= 252", len(q_closure) >= 252, "checked=%d" % len(q_closure))

q_v2 = []
walk_quotes(v2, "root", q_v2)
bad_v = verify_quotes(q_v2, "v2")
check("3. preservation: validated v2 quotes re-verified", bad_v == 0 and len(q_v2) == 252,
      "checked=%d mismatches=%d (expected 252)" % (len(q_v2), bad_v))

# no scratch path used as repo quote
scratch_locs = [loc for _, loc, _ in q_closure if loc.split(":")[0].startswith("q193-")]
check("13. no scratch file used as repo quote locator", not scratch_locs, str(scratch_locs[:3]))

# ---------------------------------------------------------------- 4. protected files sha256
prot_bad = []
for pf in ev["protected_files"]:
    actual_sha = hashlib.sha256((OUT / pf["path"]).read_bytes()).hexdigest()
    if actual_sha != pf["sha256"]:
        prot_bad.append(pf["path"])
check("4. protected files byte-identical (sha256)", not prot_bad,
      "files=%d mismatches=%s" % (len(ev["protected_files"]), prot_bad))
check("4b. owner-decisions.md in protected set",
      any(pf["path"] == "q193-owner-decisions.md" for pf in ev["protected_files"]))

# ---------------------------------------------------------------- 5. counts / provenance
P = ev["parameters"]
src_ids = [p["id"] for p in P if p["dimension_status"] == "объявлено"]
own_ids = sorted(p["id"] for p in P if p.get("provenance") == "owner-confirmed derived (decision O3)")
rem_ids = [p["id"] for p in P if p["dimension_status"] != "объявлено" and p["id"] not in own_ids]
prov = ev["provenance"]
check("5. provenance: source-declared 14", len(src_ids) == 14 and prov["source_declared"]["count"] == 14
      and sorted(prov["source_declared"]["ids"]) == sorted(src_ids), "n=%d" % len(src_ids))
check("5b. owner-confirmed derived = {HC-κ, HC-σ} with O3 ref",
      own_ids == ["HC-κ", "HC-σ"] and prov["owner_confirmed_derived"]["count"] == 2
      and all(p.get("owner_decision_ref") == "O3" for p in P if p["id"] in own_ids), str(own_ids))
check("5c. remaining not declared = 11 of 27",
      len(P) == 27 and len(rem_ids) == 11 and prov["remaining_not_declared"]["count"] == 11
      and sorted(prov["remaining_not_declared"]["ids"]) == sorted(rem_ids), "n=%d" % len(rem_ids))
agg = prov["aggregate"]
check("5d. aggregate 16/11 defined as source-declared + owner-confirmed",
      agg["declared_plus_owner_confirmed"] == 16 and agg["not_declared"] == 11
      and "source-declared" in agg["definition"] and "owner-confirmed" in agg["definition"]
      and "НЕ перезаписывает" in agg["definition"], agg["definition"][:120])
v2_hc = {p["id"]: p["dimension_status"] for p in v2["parameters"] if p["id"] in ("HC-κ", "HC-σ")}
check("5e. historical v2 source status NOT overwritten (HC-κ/HC-σ still «не объявлено» in v2)",
      v2_hc == {"HC-κ": "не объявлено", "HC-σ": "не объявлено"}, str(v2_hc))
C = ev["counts"]
check("5f. counts block matches recomputation",
      C["parameters"] == 27 and C["dimensions"]["source_declared"] == 14
      and C["dimensions"]["owner_confirmed_derived"] == 2 and C["dimensions"]["remaining_not_declared"] == 11
      and C["dimensions"]["aggregate_declared_plus_confirmed"] == 16,
      json.dumps(C["dimensions"], ensure_ascii=False))

# ---------------------------------------------------------------- 6. decision register / owner choice
DR = ev["decision_register"]
od = ev["owner_decision"]
expect_status = {"O1": "deferred", "O2": "deferred", "O3": "confirmed",
                 "O4": "deferred", "O5": "deferred", "O6": "confirmed"}
got_status = {d["id"]: d["status"] for d in DR}
check("6. decision register: 6 entries with owner-route statuses",
      len(DR) == 6 and got_status == expect_status, str(got_status))
check("6b. all residuals non-empty", all(d["residual_restrictions"] for d in DR))
o3 = next(d for d in DR if d["id"] == "O3")
o3_locs = {e["locator"] for e in o3["evidence"]}
check("6c. O3 confirmed with quotes HC:64,73,139,140,141",
      {"laws/Medium/HeredityCeiling.lean:64", "laws/Medium/HeredityCeiling.lean:73",
       "laws/Medium/HeredityCeiling.lean:139", "laws/Medium/HeredityCeiling.lean:140",
       "laws/Medium/HeredityCeiling.lean:141"} <= o3_locs
      and "НЕ утверждение" in o3["basis"], str(sorted(o3_locs)))
check("6d. owner choice marked as decision evidence (M1: structured ask_user_question channel, not repo quote / not scientific source / not closure approval)",
      od["route"] == ROUTE and od["is_repo_quote"] is False and od["is_scientific_source"] is False
      and od["is_closure_approval"] is False and M1_CHANNEL in od["source"]
      and "session message" not in od["source"], od["source"][:120])
def has_locator_key(o):
    if isinstance(o, dict):
        if "locator" in o: return True
        return any(has_locator_key(v) for v in o.values())
    if isinstance(o, list):
        return any(has_locator_key(v) for v in o)
    return False
check("6e. owner_decision block contains no repo locator/quote",
      not has_locator_key(od))
check("6f. owner-decision-record.md exists with route + markers + M1 channel",
      ROUTE in odrec and "НЕ repo quote" in odrec and "НЕ закрывается" in odrec
      and M1_CHANNEL in odrec and "session message" not in odrec)
notes = " ".join(ev["decision_register_notes"])
check("6g. register notes: P4/P6–P9 remain, name-rule, QUEUE:291, Q-189 held",
      "P4/P6–P9" in notes and "MATH-CONTOUR-001.md:19" in notes and "QUEUE.md:291" in notes
      and "Q-189" in notes and "held" in notes)
dup_locs = []
for d in DR:
    locs = [e["locator"] for e in d["evidence"]]
    if len(locs) != len(set(locs)):
        dup_locs.append((d["id"], locs))
check("6h. M2: no duplicate locators in any decision_register evidence list", not dup_locs, str(dup_locs))

# ---------------------------------------------------------------- 7. §5 completeness
mc_lines = lines(MC)
heading = mc_lines[52]   # line 53
intro = mc_lines[54]     # line 55
field_lines = mc_lines[56:66]  # lines 57-66
note_line = mc_lines[67]       # line 68
check("7. §5 heading/intro quoted in evidence",
      ev["section5"]["heading"]["quote"] == heading and ev["section5"]["intro"]["quote"] == intro)
fields = []
for fl in field_lines:
    m = re.match(r"- (.+?);?$", fl.strip())
    if m:
        fields.append(m.group(1))
check("7b. §5 has 10 mandatory fields at pin", len(fields) == 10, str(len(fields)))
missing = [f for f in fields if f not in cand]
check("7c. all 10 §5 field names present in closure candidate", not missing, str(missing))
check("7d. §5 note (не сохранено / реконструкция запрещена) present in candidate",
      "не сохранено" in cand and "Реконструкция из агрегатов" in cand)
check("7e. candidate has card sections A1..A10",
      all(("### A%d." % n) in cand for n in range(1, 11)))
check("7f. §5 field evidence quotes match git show",
      all(f["evidence"]["quote"] == lines(MC)[int(f["evidence"]["locator"].rsplit(":",1)[1]) - 1]
          for f in ev["section5"]["fields"]))

# ---------------------------------------------------------------- 8. P1–P10 / Q-189 held
PAIRS = ev["pairs"]
vsplit = {NOT_ID: len([p for p in PAIRS if p["verdict"] == NOT_ID]),
          NEEDS: len([p for p in PAIRS if p["verdict"] == NEEDS])}
ksplit = {"same-name": len([p for p in PAIRS if p["kind"] == "same-name"]),
          "semantic": len([p for p in PAIRS if p["kind"] == "semantic"])}
check("8. P1–P10 recomputed: 10 pairs, kind 5/5, verdicts 5/5, counts match",
      len(PAIRS) == 10 and vsplit == {NOT_ID: 5, NEEDS: 5} and ksplit == {"same-name": 5, "semantic": 5}
      and ev["counts"]["verdict_split"] == vsplit and ev["counts"]["pairs_kind_split"] == ksplit,
      "verdicts=%s kind=%s" % (vsplit, ksplit))
p_end = {p["id"]: p["verdict"] for p in PAIRS if p["id"] in ("P4", "P6", "P7", "P8", "P9")}
check("8b. P4/P6–P9 remain «требуется решение»", all(v == NEEDS for v in p_end.values()), str(p_end))
check("8c. candidate holds Q-189 + name-rule + QUEUE:291",
      "Q-189" in cand and "held" in cand and "Совпадение имён символов само по себе связью не считается" in cand
      and "QUEUE.md:291" in cand)

# ---------------------------------------------------------------- 9. registry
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
reg_ok = all(norm(reg[law]) == norm(ev["registry_coverage"]["hits_by_file_field"][law]) for law in targets.values())
check("9. registry coverage recomputed equals evidence", reg_ok,
      "; ".join("%s=%d" % (law, len(reg[law])) for law in targets.values()))

# ---------------------------------------------------------------- 10. overclaim scan v3 (hardened; BOTH md)
STATUS_WORDS = ["Empirically supported", "Formally verified", "Cross-domain supported", "Computationally verified"]
NEG = ["НЕ", "не ", "NOT", "not ", "не присваивается"]
status_bad = []
for fname, lines_ in (("candidate", cand_lines), ("owner-record", odrec_lines)):
    for i, l in enumerate(lines_, 1):
        if any(w in l for w in STATUS_WORDS):
            is_scale_quote = l.lstrip().startswith("- `") and "MATH-CONTOUR-001.md:4" in l
            is_negation = any(n in l for n in NEG)
            if not (is_scale_quote or is_negation):
                status_bad.append((fname, i, l[:90]))
check("10. status words only in scale quotes or negations (both md)", not status_bad, str(status_bad[:4]))

scans = [scan_file(cand_lines, "candidate"), scan_file(odrec_lines, "owner-record")]
for res in scans:
    report_scan(res)
all_viol = [v for res in scans for v in res["violations"]]
pattern_viol = [v for v in all_viol if v[0] in ("pair", "crosslaw", "chained")]
cmp_viol = [v for v in all_viol if v[0] == "cmp"]
check("10b. non-vacuous gate v3 (O-3): broad-op lines exist AND >=1 broad-op line explicitly classified per file (both md)",
      all(res["broad_op_count"] > 0 and res["classified_broad"] > 0 and res["classified"] > 0 for res in scans),
      "; ".join("%s broad=%d classified_broad=%d classified=%d" % (res["label"], res["broad_op_count"],
                 res["classified_broad"], res["classified"]) for res in scans))
check("10c. no FORBIDDEN pair/cross-law/chained hits anywhere (both md; distinct pairs on prose, tagged pairs on prose+TABLE, generic+chained on all lines)",
      not pattern_viol, str(pattern_viol[:4]))
ok10d = (not cmp_viol
         and all(not (res["broad_op_count"] > 0 and res["classified"] == 0) for res in scans))
check("10d. fail-closed (real check, no hardcoded True): UNCLASSIFIED-prose comparison-op violations == 0 "
      "AND NOT(broad-op>0 AND classified==0) per file", ok10d, "cmp_viol=%d" % len(cmp_viol))
check("10e. both md scanned; explicit QUOTE+TABLE classes nonempty for both",
      all(res["classes"].get("QUOTE", 0) > 0 and res["classes"].get("TABLE", 0) > 0 for res in scans),
      "; ".join("%s=%s locprose_cmp_logged=%d" % (res["label"], res["classes"], len(res["locprose_cmp_lines"]))
                 for res in scans))
suppressed_total = sum(len(res["suppressed"]) for res in scans)
check("10f. O-1 audit: negation-suppressed hits on genuine bundle == 0 (any suppressed hit is logged above and fails here for human review)",
      suppressed_total == 0, "suppressed=%d" % suppressed_total)

# ---------------------------------------------------------------- 11. closure-claim scan
ALLOWED = ["candidate", "НЕ", "не ", "NOT", "not ", "held", "defer", "не закрыва", "НЕ ЗАКРЫТИЕ", "не approval"]
closure_bad = []
closure_logged = 0
for name, text in (("candidate", cand), ("owner-record", odrec)):
    for i, l in enumerate(text.splitlines(), 1):
        stripped = re.sub(r"`[^`]*`", " ", l)  # file names in backticks are code, not claims
        low = stripped.lower()
        if "закрыт" in low or "closure" in low:
            closure_logged += 1
            if not any(a.lower() in low for a in ALLOWED):
                closure_bad.append((name, i, l[:100]))
check("11. closure words only in negations/candidate/status lines", not closure_bad,
      "logged=%d bad=%s" % (closure_logged, closure_bad[:4]))
check("11b. candidate carries explicit non-closure status line",
      "closure candidate на independent review" in cand and "НЕ ЗАКРЫТИЕ Q-193 C1" in cand)

# ---------------------------------------------------------------- 12. falsifiers
F = ev["falsifiers"]
check("12. F1 executed with 252 scope", F["F1"]["status"] == "executed" and "252" in F["F1"]["result"])
check("12b. F2 scoped search — NOT universal proof of absence",
      "НЕ УНИВЕРСАЛЬНОЕ ДОКАЗАТЕЛЬСТВО ОТСУТСТВИЯ" in F["F2"]["scope_definition"]
      and "docs/FORMULA-HEREDITY-CEILING.md" in F["F2"]["scope_definition"]
      and len(F["F2"]["evidence"]) >= 4)
check("12c. F3 NOT executed + NOT-CLAIMED while O1 deferred",
      F["F3"]["status"] == "NOT executed" and F["F3"]["not_claimed"] is True
      and "O1" in F["F3"]["reason"] and "deferred" in F["F3"]["reason"])
check("12d. n47 per-event «не сохранено» present",
      ev["n47"]["per_event"]["status"] == "не сохранено")

# ---------------------------------------------------------------- summary
fails = [r for r in results if not r[1]]
print()
print("=== SUMMARY ===")
print("closure quotes checked: %d, mismatches: %d" % (len(q_closure), bad_c))
print("v2 preservation quotes checked: %d, mismatches: %d" % (len(q_v2), bad_v))
for res in scans:
    print("scan %s: classes=%s broad_op=%d classified=%d classified_broad=%d suppressed=%d locprose_cmp=%d violations=%d"
          % (res["label"], res["classes"], res["broad_op_count"], res["classified"],
             res["classified_broad"], len(res["suppressed"]), len(res["locprose_cmp_lines"]),
             len(res["violations"])))
print("checks total: %d, failed: %d" % (len(results), len(fails)))
for name, ok, detail in fails:
    print("FAILED:", name, "|", detail)
print("RESULT:", "ALL_CHECKS_PASS" if not fails else "CHECKS_FAILED")
sys.exit(0 if not fails else 1)
