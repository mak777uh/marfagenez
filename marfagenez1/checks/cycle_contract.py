#!/usr/bin/env python3

"""Cycle contract: target, signature, prior reading, predicted delta, artifact, outcome.



The science tag is derived from the artifact, never typed. Entries older than

adoption_cycle are printed as information only (no retroactivity, P-200).

rc=0 ok, rc=1 red (named cycle), rc=2 config error, rc=3 nothing checked.

"""

import json, pathlib, re, sys



ROOT = pathlib.Path(__file__).resolve().parent.parent

FIELDS = ("target", "signature", "read", "predicted_delta", "artifact", "outcome")

OUTCOMES = {"passed", "failed", "void", "insensitive_by_construction", "not_applicable"}

LINE = re.compile(r"^\s*-\s*\*\*(\w+):\*\*\s*(.+?)\s*$")





def parse(text):

    entries, cur = [], None

    for ln in text.splitlines():

        if ln.startswith("### Цикл"):

            m = re.search(r"Цикл\s+(\d+)", ln)

            cur = {"n": int(m.group(1)) if m else -1, "head": ln, "f": {}}

            entries.append(cur)

        elif cur is not None:

            m = LINE.match(ln)

            if m:

                cur["f"][m.group(1)] = m.group(2)

    return entries





def resolves(token, root, claims):

    t = token.strip().split("@")[0]

    if re.fullmatch(r"C-\d+", t):

        return t in claims

    if re.fullmatch(r"L-\d+", t):

        p = root / "docs/ELEPHANT-LITERATURE.md"

        return p.exists() and t in p.read_text(encoding="utf-8", errors="replace")

    if t.startswith("ELIMINATED#"):

        return (root / "docs/ELIMINATED.md").exists()

    return (root / t).exists()





def check_entry(e, root, claims, vec, ledger):

    f, red = e["f"], []

    for k in FIELDS:

        if k not in f:

            red.append("CYCLE_RED: %d missing field %s" % (e["n"], k))

    if red:

        return red

    if vec and f["target"] not in vec["components"]:

        red.append("CYCLE_RED: %d unknown target %s" % (e["n"], f["target"]))

    sig = f["signature"].split()[0]

    hits = [r for r in ledger if r["signature"] == sig]

    if not hits:

        red.append("CYCLE_RED: %d signature %s not in ledger" % (e["n"], sig))

    # Вопрос, заданный В ЭТОМ ЖЕ цикле и закрытый им, — не повторный вопрос: ledger несёт
    # метку `asked_cycle` (номер цикла, который его задал), и въезд разрешён без override.
    # Без метки поведение прежнее: закрытый вопрос в новом цикле красный.
    elif (any(r["status"] in {"answered", "eliminated"} for r in hits) and "override" not in f
          and not any(r.get("asked_cycle") == e["n"] for r in hits)):

        red.append("CYCLE_RED: %d re-asks closed question %s" % (e["n"], sig))

    if not any(resolves(x, root, claims) for x in f["read"].split(",")):

        red.append("CYCLE_RED: %d no resolvable prior reading" % e["n"])

    art = f["artifact"]

    real = not art.lower().startswith("none") and (root / art.split("@")[0]).exists()

    if art.lower().startswith("none") and len(art) < 16:

        red.append("CYCLE_RED: %d artifact none without reason" % e["n"])

    if f["outcome"] not in OUTCOMES:

        red.append("CYCLE_RED: %d bad outcome %s" % (e["n"], f["outcome"]))

    derived = "science" if (real or "claim" in f) else "harness"

    typed = (re.findall(r"\[(science|harness|debt)\]", e["head"]) or ["none"])[0]

    if typed != derived and not (derived == "harness" and typed == "debt"):

        red.append("CYCLE_RED: %d tag %s but derived %s" % (e["n"], typed, derived))

    return red





def selftest():

    import tempfile

    with tempfile.TemporaryDirectory() as td:

        root = pathlib.Path(td)

        (root / "docs").mkdir(); (root / "results/experiments/EXP-T").mkdir(parents=True)

        (root / "docs/ELIMINATED.md").write_text("x", encoding="utf-8")

        claims, vec = {"C-009"}, {"components": {"repair2": {}}}

        ledger = [{"signature": "aaa", "status": "open"},

                  {"signature": "bbb", "status": "eliminated"}]

        good = {"n": 1, "head": "### Цикл 1 [science]", "f": {

            "target": "repair2", "signature": "aaa", "read": "C-009",

            "predicted_delta": "repair2 1->2", "artifact": "results/experiments/EXP-T",

            "outcome": "passed"}}

        cases = [("good_green", not check_entry(good, root, claims, vec, ledger))]

        bad1 = json.loads(json.dumps(good)); bad1["f"]["signature"] = "bbb"

        cases.append(("closed_question_red", bool(check_entry(bad1, root, claims, vec, ledger))))
        same = ledger + [{"signature": "ccc", "status": "answered", "asked_cycle": 1}]
        ok_cc = json.loads(json.dumps(good)); ok_cc["f"]["signature"] = "ccc"
        cases.append(("same_cycle_ask_and_answer_green",
                      not check_entry(ok_cc, root, claims, vec, same)))
        other = ledger + [{"signature": "ccc", "status": "answered", "asked_cycle": 2}]
        cases.append(("closed_in_another_cycle_red",
                      bool(check_entry(ok_cc, root, claims, vec, other))))

        bad2 = json.loads(json.dumps(good)); bad2["f"]["artifact"] = "none"

        cases.append(("tag_inflation_red", bool(check_entry(bad2, root, claims, vec, ledger))))

        bad3 = json.loads(json.dumps(good)); bad3["f"]["read"] = "C-999"

        cases.append(("unreadable_prior_red", bool(check_entry(bad3, root, claims, vec, ledger))))

        bad4 = json.loads(json.dumps(good)); del bad4["f"]["target"]

        cases.append(("missing_target_red", bool(check_entry(bad4, root, claims, vec, ledger))))

    bad = 0

    for n, ok in cases:

        print(("OK   " if ok else "FAIL ") + n); bad += 0 if ok else 1

    print("CYCLE_CONTRACT_SELFTEST: %d cases, %d failures" % (len(cases), bad))

    return 1 if bad else 0





def main():

    if "--selftest" in sys.argv:

        return selftest()

    cp = ROOT / "lab/controller.json"

    if not cp.exists():

        print("CYCLE_CONTRACT_SKIP: no controller.json"); return 3

    cfg = json.loads(cp.read_text(encoding="utf-8"))

    lp = ROOT / cfg["paths"]["agent_log"]

    if not lp.exists():

        print("CYCLE_CONTRACT_SKIP: no agent log"); return 3

    claims = set()

    kp = ROOT / "kg/claims.jsonl"

    if kp.exists():

        claims = {json.loads(l)["id"] for l in kp.read_text(encoding="utf-8").splitlines() if l.strip()}

    vp = ROOT / cfg["paths"]["goal_vector"]

    vec = json.loads(vp.read_text(encoding="utf-8")) if vp.exists() else None

    qp = ROOT / cfg["paths"]["questions"]

    ledger = [json.loads(l) for l in qp.read_text(encoding="utf-8").splitlines() if l.strip()] if qp.exists() else []

    n = int(sys.argv[sys.argv.index("--last") + 1]) if "--last" in sys.argv else 1

    entries = [e for e in parse(lp.read_text(encoding="utf-8", errors="replace"))

               if e["n"] >= cfg["adoption_cycle"]]

    if not entries:

        print("CYCLE_CONTRACT_SKIP: no entries at or after adoption_cycle"); return 3

    red = []

    for e in entries[-n:]:

        red += check_entry(e, ROOT, claims, vec, ledger)

    for r in red:

        print(r)

    print("CYCLE_CONTRACT: %d entries checked, %d red" % (min(n, len(entries)), len(red)))

    return 1 if red else 0





if __name__ == "__main__":

    sys.exit(main())
