#!/usr/bin/env python3

"""Impact axis values in the priority config must equal the computed goal vector.



Hand-set impact is the root defect this closes. If the config has no such field

or the axis is unnamed, the check reports SKIP with a reason (rc=3), never silent green.

"""

import json, pathlib, sys, tempfile



ROOT = pathlib.Path(__file__).resolve().parent.parent





def jload(p):

    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))





def compare(vec, cfg):

    axes = cfg.get("goal_axes")

    if not isinstance(axes, dict):

        return [], ["GOAL_AXES_SKIP: no goal_axes in priority config; "

                    "inspect: python3 -c \"import json;print(list(json.load(open('lab/research-priority.json'))))\""]

    red, skip = [], []

    for cid, c in vec["components"].items():

        name = c.get("axis")

        if not name:

            skip.append("GOAL_AXES_SKIP: component %s has no axis mapping" % cid)

            continue

        if name not in axes:

            red.append("GOAL_AXES_RED: axis %s absent in config" % name)

            continue

        want = round(c["level"] / 3.0, 6)

        got = axes[name].get("value") if isinstance(axes[name], dict) else axes[name]

        if not isinstance(got, (int, float)) or abs(float(got) - want) > 1e-6:

            red.append("GOAL_AXES_RED: %s value=%s computed=%.6f (level %d)"

                       % (name, got, want, c["level"]))

    return red, skip





def selftest():

    vec = {"components": {"skin": {"level": 2, "axis": "granica"},

                          "heredity": {"level": 0, "axis": None}}}

    cases = []

    r, s = compare(vec, {"goal_axes": {"granica": {"value": 2 / 3.0}}})

    cases.append(("match_green", not r and len(s) == 1))

    r, _ = compare(vec, {"goal_axes": {"granica": {"value": 1.0}}})

    cases.append(("handset_red_named", len(r) == 1 and "granica" in r[0]))

    r, _ = compare(vec, {"goal_axes": {}})

    cases.append(("missing_axis_red", len(r) == 1))

    r, s = compare(vec, {})

    cases.append(("no_field_skip", not r and len(s) == 1))

    bad = 0

    for n, ok in cases:

        print(("OK   " if ok else "FAIL ") + n); bad += 0 if ok else 1

    print("GOAL_AXES_SELFTEST: %d cases, %d failures" % (len(cases), bad))

    return 1 if bad else 0





def write(vp, cp):
    """Пересчитать значения осей из goal-vector: hand-set значение — ровно тот дефект,
    который эта проверка ловит. Пишется инструментом, а не рукой."""
    vec, cfg = jload(vp), jload(cp)
    axes = cfg.get("goal_axes") or {}
    changed = 0
    for cid, c in vec["components"].items():
        name = c.get("axis")
        if not name or name not in axes:
            continue
        want = round(c["level"] / 3.0, 6)
        cur = axes[name]
        got = cur.get("value") if isinstance(cur, dict) else cur
        if not isinstance(got, (int, float)) or abs(float(got) - want) > 1e-6:
            if isinstance(cur, dict):
                cur["value"] = want
            else:
                axes[name] = {"value": want}
            changed += 1
            print("GOAL_AXES_WRITTEN: %s %s -> %s" % (name, got, want))
    cp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("GOAL_AXES_WRITTEN: %d" % changed)
    return 0


def main():

    if "--selftest" in sys.argv:

        return selftest()

    if "--write" in sys.argv:
        return write(ROOT / "lab/goal-vector.json", ROOT / "lab/research-priority.json")
    vp, cp = ROOT / "lab/goal-vector.json", ROOT / "lab/research-priority.json"

    if not vp.exists() or not cp.exists():

        print("GOAL_AXES_SKIP: goal-vector or priority config absent"); return 3

    red, skip = compare(jload(vp), jload(cp))

    for line in red + skip:

        print(line)

    if red:

        return 1

    return 3 if skip else 0





if __name__ == "__main__":

    sys.exit(main())
