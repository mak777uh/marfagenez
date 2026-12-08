#!/usr/bin/env python3

"""Question ledger: refuse to re-ask what is answered or eliminated.



Signature = sha1(world | sorted mechanisms | observable | intervention | cell).

Override needs reason + link + decision. Seeding validates every answer address.

rc=0 new/allowed, rc=1 collision or bad address (named), rc=2 usage, rc=3 no ledger.

"""

import hashlib, json, pathlib, sys, tempfile



ROOT = pathlib.Path(__file__).resolve().parent.parent

LEDGER = ROOT / "lab/questions.jsonl"

CLOSED = {"answered", "eliminated"}

REASONS = {"replication", "projection", "new-mechanism", "prior-void"}





def signature(t):

    key = "|".join([t["world"], ",".join(sorted(t["mechanisms"])), t["observable"],

                    t["intervention"], t.get("cell", "*")])

    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]





def read_ledger(p):

    if not p.exists():

        return None

    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]





def check(task, rows):

    sig = signature(task)

    hits = [r for r in rows if r["signature"] == sig and r["status"] in CLOSED]

    if not hits:

        return 0, ["QUESTION_NEW: " + sig]

    ov = task.get("override") or {}

    if ov.get("reason") in REASONS and ov.get("link") and ov.get("decision"):

        return 0, ["QUESTION_OVERRIDE: %s reason=%s" % (sig, ov["reason"])]

    return 1, ["QUESTION_DEDUP_RED: %s already %s -> %s (%s)"

               % (sig, r["status"], r["answer_address"], r["qid"]) for r in hits]





def seed(path, root):

    rows = read_ledger(LEDGER) or []

    known = {r["signature"] for r in rows}

    red, added = [], 0

    for t in json.loads(pathlib.Path(path).read_text(encoding="utf-8")):

        addr = t["answer_address"].split("@")[0]

        if not (root / addr).exists():

            red.append("SEED_ADDRESS_RED: %s -> %s" % (t["qid"], addr)); continue

        sig = signature(t)

        if sig in known:

            continue

        rows.append(dict(t, signature=sig)); known.add(sig); added += 1

    if red:

        for r in red:

            print(r)

        return 1

    with LEDGER.open("w", encoding="utf-8") as f:

        for r in rows:

            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("QUESTION_LEDGER_SEEDED: +%d, total %d" % (added, len(rows)))

    return 0





def selftest():

    t = {"world": "life", "mechanisms": ["paid-read", "memory"],

         "observable": "policy-share", "intervention": "price-sweep", "cell": "*"}

    rows = [{"qid": "L-perception", "signature": signature(t), "status": "eliminated",

             "answer_address": "docs/WHERE-WE-ARE.md"}]

    cases = [("repeat_refused", check(t, rows)[0] == 1),

             ("address_named", "docs/WHERE-WE-ARE.md" in check(t, rows)[1][0])]

    t2 = dict(t, world="closure-world")

    cases.append(("new_world_allowed", check(t2, rows)[0] == 0))

    t3 = dict(t, override={"reason": "replication", "link": "docs/x.md", "decision": "Q-1"})

    cases.append(("override_allowed", check(t3, rows)[0] == 0))

    t4 = dict(t, override={"reason": "replication"})

    cases.append(("partial_override_refused", check(t4, rows)[0] == 1))

    bad = 0

    for n, ok in cases:

        print(("OK   " if ok else "FAIL ") + n); bad += 0 if ok else 1

    print("QUESTION_DEDUP_SELFTEST: %d cases, %d failures" % (len(cases), bad))

    return 1 if bad else 0





def main():

    if "--selftest" in sys.argv:

        return selftest()

    if "--seed" in sys.argv:

        return seed(sys.argv[sys.argv.index("--seed") + 1], ROOT)

    if "--task" not in sys.argv:

        print("usage: --task <json> | --seed <json> | --selftest"); return 2

    rows = read_ledger(LEDGER)

    if rows is None:

        print("QUESTION_DEDUP_SKIP: no ledger"); return 3

    rc, msgs = check(json.loads(pathlib.Path(sys.argv[sys.argv.index("--task") + 1])

                               .read_text(encoding="utf-8")), rows)

    for m in msgs:

        print(m)

    return rc





if __name__ == "__main__":

    sys.exit(main())
