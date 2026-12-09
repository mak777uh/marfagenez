#!/usr/bin/env python3

"""Compute distance to the goal from evidence; ratchet forbids silent regression.



Levels: 0 no module, 1 module only, 2 resolved run + claim edge,

3 two instrument classes AND a resolved held-out or projection marker.

The map declares addresses only. Levels are never hand-written.



rc=0 ok, rc=1 red (named), rc=2 config error, rc=3 nothing to check.

"""

import argparse, hashlib, json, pathlib, sys, tempfile



ROOT = pathlib.Path(__file__).resolve().parent.parent

def sha_of_tool():
    return hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()

VECTOR_JSON = ROOT / "lab/goal-vector.json"

BASELINE_JSON = ROOT / "lab/goal-vector-baseline.json"

HISTORY_JSONL = ROOT / "lab/goal-vector-history.jsonl"

CLASS = {"formula": "formal", "lean": "formal", "proof": "formal",

         "experiment": "numeric", "result": "numeric", "literature": "literature"}





def jload(p):

    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))





def claims_index(root):

    p = root / "kg/claims.jsonl"

    if not p.exists():

        return {}

    out = {}

    for line in p.read_text(encoding="utf-8").splitlines():

        if line.strip():

            r = json.loads(line)

            out[r["id"]] = r

    return out





def compute(root):

    mp = root / "lab/goal-map.json"

    if not mp.exists():

        return None, ["GOAL_MAP_MISSING: lab/goal-map.json"]

    idx, errs, comps = claims_index(root), [], {}

    for cid, c in jload(mp)["components"].items():

        mod, classes, level = c.get("module") or "", set(), 0

        if mod and not (root / mod).exists():

            errs.append("MAP_ADDRESS_RED: %s module %s" % (cid, mod))

        if mod and (root / mod).exists():

            level = 1

            runs = []

            for r in c.get("runs", []):

                if (root / r).exists():

                    runs.append(r)

                else:

                    errs.append("MAP_ADDRESS_RED: %s run %s" % (cid, r))

            edges = []

            for k in c.get("claims", []):

                if k not in idx:

                    errs.append("MAP_ADDRESS_RED: %s claim %s" % (cid, k))

                    continue

                edges.append(k)

                for e in idx[k].get("evidence", []):

                    cl = CLASS.get(e.get("kind"))

                    if cl:

                        classes.add(cl)

            if c.get("proof"):

                if (root / c["proof"]).exists():

                    classes.add("formal")

                else:

                    errs.append("MAP_ADDRESS_RED: %s proof %s" % (cid, c["proof"]))

            if runs and edges:

                level = 2

            marker = None

            for key in ("heldout", "projection"):

                if c.get(key):

                    if (root / c[key]).exists():

                        marker = key

                    else:

                        errs.append("MAP_ADDRESS_RED: %s %s %s" % (cid, key, c[key]))

            if level == 2 and len(classes) >= 2 and marker:

                level = 3

        comps[cid] = {"level": level, "classes": sorted(classes),

                      "weight": int(c.get("weight", 1)),

                      "axis": c.get("axis"), "next": c.get("next", "")}

    dist = sum(v["weight"] * (3 - v["level"]) for v in comps.values())

    return {"schema": "goal-vector/1", "components": comps, "distance": dist}, errs





def ratchet(root, vec):

    bp = root / "lab/goal-vector-baseline.json"

    if not bp.exists():

        return []

    base = jload(bp).get("levels", {})

    return ["GOAL_RATCHET_RED: %s %d < baseline %d" % (k, v["level"], base[k])

            for k, v in vec["components"].items()

            if k in base and v["level"] < base[k]]





def selftest():

    bad = 0

    with tempfile.TemporaryDirectory() as td:

        root = pathlib.Path(td)

        for d in ("lab", "core/src", "kg", "results/experiments/EXP-T", "laws", "docs/prereg"):

            (root / d).mkdir(parents=True, exist_ok=True)

        (root / "core/src/x.rs").write_text("// module\n", encoding="utf-8")

        (root / "laws/T.lean").write_text("-- proof\n", encoding="utf-8")

        (root / "docs/prereg/T.md").write_text("heldout\n", encoding="utf-8")

        (root / "kg/claims.jsonl").write_text(json.dumps(

            {"id": "C-T", "evidence": [{"kind": "experiment"}, {"kind": "formula"}]}) + "\n",

            encoding="utf-8")

        m = {"components": {"x": {"module": "core/src/x.rs", "claims": ["C-T"],

                                  "runs": ["results/experiments/EXP-T"],

                                  "proof": "laws/T.lean", "heldout": "docs/prereg/T.md",

                                  "weight": 2}}}

        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")

        vec, errs = compute(root)

        cases = [("level3", vec["components"]["x"]["level"] == 3 and not errs)]

        (root / "docs/prereg/T.md").unlink()

        v2, e2 = compute(root)

        cases.append(("no_marker_level2", v2["components"]["x"]["level"] == 2 and len(e2) == 1))

        (root / "results/experiments/EXP-T").rmdir()

        v3, e3 = compute(root)

        cases.append(("no_run_level1", v3["components"]["x"]["level"] == 1))

        (root / "lab/goal-vector-baseline.json").write_text(json.dumps({"levels": {"x": 3}}),

                                                           encoding="utf-8")

        cases.append(("ratchet_fires", len(ratchet(root, v3)) == 1))

        m["components"]["x"]["claims"] = ["C-FAKE"]

        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")

        _, e4 = compute(root)

        cases.append(("fake_claim_named", any("C-FAKE" in s for s in e4)))

        # Уровень 0: компонент без модуля — не «ошибка адреса», а честный ноль (цикл 1153).
        m0 = {"components": {"y": {"claims": [], "weight": 1}}}
        (root / "lab/goal-map.json").write_text(json.dumps(m0), encoding="utf-8")
        v0, e0 = compute(root)
        cases.append(("level0_no_module", v0["components"]["y"]["level"] == 0 and not e0))

        # Несуществующий модуль обязан быть назван и даёт уровень 0.
        m["components"]["x"]["module"] = "core/src/НЕТ.rs"
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        v1, e1 = compute(root)
        cases.append(("module_missing_named",
                      v1["components"]["x"]["level"] == 0
                      and any("module" in s and "НЕТ" in s for s in e1)))

        # Модуль и прогон возвращены; несуществующий proof обязан быть назван и не давать formal.
        m["components"]["x"]["module"] = "core/src/x.rs"
        m["components"]["x"]["proof"] = "laws/НЕТ.lean"
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        v2b, e2b = compute(root)
        cases.append(("proof_missing_named",
                      any("proof" in s for s in e2b)
                      and "formal" not in v2b["components"]["x"]["classes"]))

        # Критерий «два класса»: один класс при маркере не поднимает на уровень 3.
        m["components"]["x"].pop("proof", None)
        m["components"]["x"]["claims"] = ["C-ONE"]
        (root / "kg/claims.jsonl").write_text(
            json.dumps({"id": "C-ONE", "evidence": [{"kind": "experiment"}]}) + "\n",
            encoding="utf-8")
        (root / "docs/prereg/T.md").write_text("heldout\n", encoding="utf-8")
        m["components"]["x"]["heldout"] = "docs/prereg/T.md"
        m["components"]["x"]["runs"] = ["results/experiments/EXP-T"]
        (root / "results/experiments/EXP-T").mkdir(parents=True, exist_ok=True)
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        v2c, _ = compute(root)
        cases.append(("one_class_stays_2", v2c["components"]["x"]["level"] == 2))

        # Ветка маркера `projection`: тот же смысл под другим именем ключа.
        m["components"]["x"].pop("heldout", None)
        m["components"]["x"]["projection"] = "docs/prereg/T.md"
        m["components"]["x"]["claims"] = ["C-T"]
        # В фикстуре остались оба клейма: C-ONE писался на предыдущем шаге, и без C-T появилась бы
        # ошибка адреса клейма, то есть контроль краснел бы не из-за маркера.
        (root / "kg/claims.jsonl").write_text(
            json.dumps({"id": "C-T", "evidence": [{"kind": "experiment"}, {"kind": "formula"}]}) + "\n"
            + json.dumps({"id": "C-ONE", "evidence": [{"kind": "experiment"}]}) + "\n",
            encoding="utf-8")
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        v2d, e2d = compute(root)
        cases.append(("projection_marker_works",
                      v2d["components"]["x"]["level"] == 3 and not e2d))

    for name, ok in cases:

        print(("OK   " if ok else "FAIL ") + name)

        bad += 0 if ok else 1

    print("GOAL_VECTOR_SELFTEST: %d cases, %d failures" % (len(cases), bad))

    return 1 if bad else 0





def main():

    ap = argparse.ArgumentParser()

    ap.add_argument("--write", action="store_true")

    ap.add_argument("--check", action="store_true")

    ap.add_argument("--bless", action="store_true")

    ap.add_argument("--decision")

    ap.add_argument("--selftest", action="store_true")

    a = ap.parse_args()

    if a.selftest:

        return selftest()

    vec, errs = compute(ROOT)
    if vec:
        vec["tool_sha256"] = sha_of_tool()

    if vec is None:

        print("\n".join(errs)); return 2

    for e in errs:

        print(e)

    if a.bless:

        if not a.decision:

            print("BLESS_RED: --decision required"); return 2

        BASELINE_JSON.write_text(

            json.dumps({"levels": {k: v["level"] for k, v in vec["components"].items()},
                        "tool_sha256": sha_of_tool()},

                       ensure_ascii=False, indent=1), encoding="utf-8")

        with HISTORY_JSONL.open("a", encoding="utf-8") as f:

            f.write(json.dumps({"decision": a.decision, "vector": vec}, ensure_ascii=False) + "\n")

        print("GOAL_BASELINE_BLESSED: %s distance=%d" % (a.decision, vec["distance"]))

        return 1 if errs else 0

    if a.write:

        VECTOR_JSON.write_text(json.dumps({**vec, "tool_sha256": sha_of_tool()}, ensure_ascii=False, indent=1),

                                                  encoding="utf-8")

        print("GOAL_VECTOR_WRITTEN: distance=%d" % vec["distance"])

        return 1 if errs else 0

    if a.check:

        gp = VECTOR_JSON

        if not gp.exists():

            print("GOAL_VECTOR_RED: not generated"); return 1

        red = errs + ratchet(ROOT, vec)

        if jload(gp) != vec:

            red.append("GOAL_VECTOR_RED: stale, regenerate from goal-map")

        for r in red:

            print(r)

        print("GOAL_VECTOR: distance=%d, red=%d" % (vec["distance"], len(red)))

        return 1 if red else 0

    print(json.dumps(vec, ensure_ascii=False, indent=1))

    return 0





if __name__ == "__main__":

    sys.exit(main())
