#!/usr/bin/env python3
"""Compute distance to the goal from evidence; ratchet forbids silent regression.

Levels: 0 no module, 1 module only, 2 resolved run + claim edge,
3 two instrument classes AND a resolved held-out or projection marker.

The map declares addresses only. Levels are never hand-written.

An address in `runs` resolves in one of two ways: as a path in the tree, or as an id
of a node in `kg/nodes.jsonl`. The second form exists because part of the project is
measured by a code test (`cargo test --lib`) and has no directory of results — with
paths only, level 2 was unreachable by construction for those components, so the
instrument could not move no matter what the experiments said (audit 14.12.2026).

`--max-stall N` gives the instrument a motor: red when the levels have not grown for
more than N cycles. A record whose decision contains `stall-accepted` moves the anchor
too, but only as a named decision with a reason — silence is what the check forbids.

rc=0 ok, rc=1 red (named), rc=2 config error, rc=3 nothing to check.
"""

import argparse, hashlib, json, pathlib, re, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
VECTOR_JSON = ROOT / "lab/goal-vector.json"
BASELINE_JSON = ROOT / "lab/goal-vector-baseline.json"
HISTORY_JSONL = ROOT / "lab/goal-vector-history.jsonl"

# A cargo test run and an archived run are the same kind of instrument as a saved
# result: an executed measurement. Without these two keys claims of the production
# line contributed no class at all, and `--check` stayed silent about it.
CLASS = {"formula": "formal", "lean": "formal", "proof": "formal",
         "experiment": "numeric", "result": "numeric", "run": "numeric",
         "archived_run": "numeric", "literature": "literature"}


def sha_of_tool():
    return hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()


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


def node_ids(root):
    p = root / "kg/nodes.jsonl"
    if not p.exists():
        return set()
    out = set()
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.add(json.loads(line)["id"])
    return out


def run_resolves(root, addr, nodes):
    return (root / addr).exists() or addr in nodes


def compute(root):
    mp = root / "lab/goal-map.json"
    if not mp.exists():
        return None, ["GOAL_MAP_MISSING: lab/goal-map.json"]
    idx, nodes, errs, comps = claims_index(root), node_ids(root), [], {}
    for cid, c in jload(mp)["components"].items():
        mod, classes, level = c.get("module") or "", set(), 0
        if mod and not (root / mod).exists():
            errs.append("MAP_ADDRESS_RED: %s module %s" % (cid, mod))
        if mod and (root / mod).exists():
            level = 1
            runs = []
            for r in c.get("runs", []):
                if run_resolves(root, r, nodes):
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


def history(root):
    p = root / "lab/goal-vector-history.jsonl"
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def cycle_of(rec):
    c = rec.get("cycle")
    if isinstance(c, int):
        return c
    m = re.search(r"(\d{3,5})", str(rec.get("decision", "")))
    return int(m.group(1)) if m else None


def current_cycle(root):
    p = root / "docs/agent/AGENT_LOG.md"
    if not p.exists():
        return None
    ns = [int(m.group(1)) for m in
          re.finditer(r"^#+ *\u0426\u0438\u043a\u043b +(\d+)", p.read_text(encoding="utf-8"), re.M)]
    return max(ns) if ns else None


def levels_of(rec):
    comps = (rec.get("vector") or {}).get("components") or {}
    return {k: v.get("level", 0) for k, v in comps.items()}


def stall_red(root, n):
    """Red when no component grew for more than `n` cycles."""
    if n is None:
        return []
    h, cur = history(root), current_cycle(root)
    if not h or cur is None:
        return []
    prev, anchor = None, None
    for rec in h:
        lv, cyc = levels_of(rec), cycle_of(rec)
        if anchor is None and cyc is not None:
            anchor = cyc
        grew = prev is not None and cyc is not None and any(
            lv.get(k, 0) > prev.get(k, 0) for k in lv)
        accepted = "stall-accepted" in str(rec.get("decision", ""))
        if cyc is not None and (grew or accepted):
            anchor = cyc
        prev = lv
    if anchor is None or cur - anchor <= n:
        return []
    return ["GOAL_STALL_RED: %d \u0446\u0438\u043a\u043b\u043e\u0432 \u0431\u0435\u0437 "
            "\u0440\u043e\u0441\u0442\u0430 \u0443\u0440\u043e\u0432\u043d\u0435\u0439 (\u043f"
            "\u043e\u0441\u043b\u0435\u0434\u043d\u0438\u0439 \u0440\u043e\u0441\u0442 \u0432 "
            "\u0446\u0438\u043a\u043b\u0435 %d \u043f\u0440\u0438 \u043f\u043e\u0440\u043e\u0433\u0435 %d): "
            "\u043d\u0443\u0436\u0435\u043d \u0445\u043e\u0434 \u0441 predicted_delta \u0432 docs/QUEUE.md "
            "\u0438\u043b\u0438 \u0437\u0430\u043f\u0438\u0441\u044c stall-accepted \u0441 \u043f\u0440\u0438\u0447\u0438\u043d\u043e\u0439"
            % (cur - anchor, anchor, n)]


def selftest():
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        for d in ("lab", "core/src", "kg", "results/experiments/EXP-T", "laws",
                  "docs/prereg", "docs/agent"):
            (root / d).mkdir(parents=True, exist_ok=True)
        (root / "core/src/x.rs").write_text("// module\n", encoding="utf-8")
        (root / "laws/T.lean").write_text("-- proof\n", encoding="utf-8")
        (root / "docs/prereg/T.md").write_text("heldout\n", encoding="utf-8")
        (root / "docs/agent/AGENT_LOG.md").write_text("# log\n", encoding="utf-8")
        (root / "kg/claims.jsonl").write_text(json.dumps(
            {"id": "C-T", "evidence": [{"kind": "experiment"}, {"kind": "formula"}]}) + "\n",
            encoding="utf-8")
        # Узел-эксперимент из графа: прогон, у которого нет каталога результатов.
        (root / "kg/nodes.jsonl").write_text(json.dumps({"id": "EXP-NODE"}) + "\n",
                                           encoding="utf-8")
        m = {"components": {"x": {"module": "core/src/x.rs", "claims": ["C-T"],
                                 "runs": ["results/experiments/EXP-T"],
                                 "proof": "laws/T.lean", "heldout": "docs/prereg/T.md",
                                 "weight": 2}}}
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        vec, errs = compute(root)
        cases = [("level3", vec["components"]["x"]["level"] == 3 and not errs)]

        (root / "docs/prereg/T.md").unlink()
        m["components"]["x"].pop("heldout", None)
        v2, e2 = compute(root)
        cases.append(("no_marker_level2", v2["components"]["x"]["level"] == 2 and len(e2) == 1))

        (root / "results/experiments/EXP-T").rmdir()
        v3, e3 = compute(root)
        cases.append(("no_run_level1", v3["components"]["x"]["level"] == 1))

        # Прогон, названный id узла графа, — тот же прогон (мост для cargo-тестов).
        m["components"]["x"]["runs"] = ["EXP-NODE"]
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        v3n, e3n = compute(root)
        cases.append(("node_run_counts", v3n["components"]["x"]["level"] == 2 and not e3n))

        # Несуществующий id узла обязан быть назван — иначе «прогон» был бы подписью.
        m["components"]["x"]["runs"] = ["EXP-NOPE"]
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        v3b, e3b = compute(root)
        cases.append(("node_run_missing_named",
                      v3b["components"]["x"]["level"] == 1
                      and any("EXP-NOPE" in s for s in e3b)))

        m["components"]["x"]["runs"] = ["results/experiments/EXP-T"]
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        (root / "lab/goal-vector-baseline.json").write_text(
            json.dumps({"levels": {"x": 3}}), encoding="utf-8")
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

        m["components"]["x"]["module"] = "core/src/НЕТ.rs"
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        v1, e1 = compute(root)
        cases.append(("module_missing_named",
                      v1["components"]["x"]["level"] == 0
                      and any("module" in s and "НЕТ" in s for s in e1)))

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

        m["components"]["x"].pop("heldout", None)
        m["components"]["x"]["projection"] = "docs/prereg/T.md"
        m["components"]["x"]["claims"] = ["C-T"]
        (root / "kg/claims.jsonl").write_text(
            json.dumps({"id": "C-T", "evidence": [{"kind": "experiment"}, {"kind": "formula"}]}) + "\n"
            + json.dumps({"id": "C-ONE", "evidence": [{"kind": "experiment"}]}) + "\n",
            encoding="utf-8")
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        v2d, e2d = compute(root)
        cases.append(("projection_marker_works",
                      v2d["components"]["x"]["level"] == 3 and not e2d))

        # Клейм, опёртый прогоном кода (`kind: run`), даёт числовой класс.
        (root / "kg/claims.jsonl").write_text(
            json.dumps({"id": "C-T", "evidence": [{"kind": "run"}, {"kind": "formula"}]}) + "\n",
            encoding="utf-8")
        cases.append(("run_class_numeric",
                      compute(root)[0]["components"]["x"]["level"] == 3))

        # Мотор: рост внутри порога — зелено; тишина дольше порога — красно;
        # stall-accepted двигает якорь, но обязан быть названным решением.
        log = root / "docs/agent/AGENT_LOG.md"
        m["components"]["x"].pop("projection", None)
        (root / "lab/goal-map.json").write_text(json.dumps(m), encoding="utf-8")
        hp = root / "lab/goal-vector-history.jsonl"

        def rec(cycle, level, decision=""):
            v = {"components": {"x": {"level": level, "classes": [], "weight": 2,
                                     "axis": None, "next": ""}}}
            return {"decision": decision or ("цикл %d" % cycle), "cycle": cycle, "vector": v}

        log.write_text("### Цикл 1000 — старт\n", encoding="utf-8")
        hp.write_text(json.dumps(rec(1000, 1), ensure_ascii=False) + "\n", encoding="utf-8")
        log.write_text("### Цикл 1010 — десять\n", encoding="utf-8")
        cases.append(("stall_within_limit", not stall_red(root, 20)))
        log.write_text("### Цикл 1030 — тридцать\n", encoding="utf-8")
        cases.append(("stall_over_limit_red",
                      len(stall_red(root, 20)) == 1
                      and "GOAL_STALL_RED" in stall_red(root, 20)[0]))
        with hp.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec(1030, 1, "stall-accepted: причина названа"),
                               ensure_ascii=False) + "\n")
        cases.append(("stall_accepted_moves_anchor", not stall_red(root, 20)))
        with hp.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec(1040, 2), ensure_ascii=False) + "\n")
        log.write_text("### Цикл 1055 — шестьдесят пять\n", encoding="utf-8")
        cases.append(("growth_moves_anchor", not stall_red(root, 20)))
        log.write_text("### Цикл 1090 — девяносто\n", encoding="utf-8")
        cases.append(("growth_then_silence_red", len(stall_red(root, 20)) == 1))
        cases.append(("stall_needs_cycle_numbers", not stall_red(root, None)))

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
    ap.add_argument("--max-stall", type=int, default=None,
                    help="красно, если уровни не растут дольше N циклов")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    vec, errs = compute(ROOT)
    if vec is None:
        print("\n".join(errs))
        return 2
    vec["tool_sha256"] = sha_of_tool()
    for e in errs:
        print(e)

    if a.bless:
        if not a.decision:
            print("BLESS_RED: --decision required")
            return 2
        BASELINE_JSON.write_text(
            json.dumps({"levels": {k: v["level"] for k, v in vec["components"].items()},
                        "tool_sha256": sha_of_tool()},
                       ensure_ascii=False, indent=1), encoding="utf-8")
        last = history(ROOT)
        same = bool(last) and last[-1].get("decision") == a.decision
        if not same:
            with HISTORY_JSONL.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"decision": a.decision,
                                    "cycle": current_cycle(ROOT), "vector": vec},
                                   ensure_ascii=False) + "\n")
        print("GOAL_BASELINE_BLESSED: %s distance=%d" % (a.decision, vec["distance"]))
        return 1 if errs else 0

    if a.write:
        VECTOR_JSON.write_text(json.dumps(vec, ensure_ascii=False, indent=1), encoding="utf-8")
        print("GOAL_VECTOR_WRITTEN: distance=%d" % vec["distance"])
        return 1 if errs else 0

    if a.check:
        gp = VECTOR_JSON
        if not gp.exists():
            print("GOAL_VECTOR_RED: not generated")
            return 1
        red = errs + ratchet(ROOT, vec)
        if jload(gp) != vec:
            red.append("GOAL_VECTOR_RED: stale, regenerate from goal-map")
        red += stall_red(ROOT, a.max_stall)
        for r in red:
            print(r)
        print("GOAL_VECTOR: distance=%d, red=%d" % (vec["distance"], len(red)))
        return 1 if red else 0

    print(json.dumps(vec, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
