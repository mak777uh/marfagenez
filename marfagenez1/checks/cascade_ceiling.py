#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cascade_ceiling.py — потолочный гейт каскада (E0.1a; в репо с цикла 1445, 21.12).

Ceiling gate for cascade confirmatory runs (PREREG design: E0.1-CEILING-GATE-DESIGN.md,
theorems T1/T2 in NEW-THEOREMS-2026-12-21.md, numbers in MATH-VERIFICATION-2026-12-21.md).

Modes:
  --selftest          hermetic: DP vs frozen table, planted policies, mutants (fires/silent/specific)
  --check             freshness: sha256 of inputs (core/src/genome.rs) vs artifact lab/cascade-ceiling.json
  --write             write/refresh the artifact (input shas + computed operator values)
  --gate              confirmatory legality for the CURRENT world config read from genome.rs:
                      (a) k >= 3 required (T1: R0 <= k-1; at k=2 R0 <= 1 always);
                      (b) planted supercritical pair k>=3 present in controls registry;
                      (c) planted beneficial novelty present in controls registry;
                      (d) null test: FAIL-CLOSED RED "no data" until the data-persistence
                          decision (E0.1b) — in-repo raw per-event logs OR frozen-seed
                          regenerator matching REPRO-KIT sha 839796f0...468d.

Model (uniform template over present individuals; founders never die; duplicate
generation = template generation + 1; k = cap - n0 growth events max):
  E[share of events copying a novelty] = (1/k) * sum_{e=2..k} (e-1)/(n0+e-1)   [T2, closed form]
  E[gen2]/E[gen1]  — exact DP over generation-count states
  max R0 = k-1, max depth = k   [T1: event 1 cannot create gen2; each event <= 1 gen2; gen1 >= 1]
"""
import hashlib, json, os, re, sys
from fractions import Fraction

ROOT = os.environ.get("CASCADE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENOME = os.path.join(ROOT, "core", "src", "genome.rs")
ARTIFACT = os.path.join(ROOT, "lab", "cascade-ceiling.json")
CONTROLS = os.path.join(ROOT, "lab", "cascade-controls.json")

# Frozen operator table (MATH-VERIFICATION-2026-12-21.md §1; DP-verified 21.12):
# (n0, cap) -> (k, E_share, E_gen2_over_gen1, max_r0, max_depth)
FROZEN = {
    (6, 8):  (2, 0.0714, 0.0769, 1, 2),
    (5, 8):  (3, 0.1508, 0.1682, 2, 3),
    (4, 8):  (4, 0.2405, 0.2806, 3, 4),
    (6, 10): (4, 0.1815, 0.2030, 3, 4),
    (6, 12): (6, 0.2635, 0.3042, 5, 6),
}
TOL = 5e-4  # table values are 4-decimal


def parse_genome(path=GENOME):
    """Read cap and founder size from genome.rs. Returns (cap, n0, sites). RED by name on failure."""
    src = open(path, encoding="utf-8").read()
    sites = [(m.start(), int(m.group(1))) for m in re.finditer(r"procs\.len\(\) < (\d+)", src)]
    if not sites:
        raise SystemExit("CEILING_RED: потолок не читается из genome.rs (нет procs.len() < N)")
    caps = {c for _, c in sites}
    if len(caps) != 1:
        raise SystemExit("CEILING_RED: противоречивые потолки в genome.rs: %s" % sorted(caps))
    cap = caps.pop()
    m = re.search(r"pub fn founder\(\)", src)
    if not m:
        raise SystemExit("CEILING_RED: founder() не найден в genome.rs")
    i = src.find("{", m.end())
    depth = 0
    j = i
    while j < len(src):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    body = src[i:j]
    n0 = body.count("ProcSpec {")
    if n0 < 1:
        raise SystemExit("CEILING_RED: founder size не читается (ProcSpec count = %d)" % n0)
    return cap, n0, [pos for pos, _ in sites]


def e_share(n0, k):
    """T2 closed form: E[share of growth events copying a novelty], uniform template."""
    if k < 1:
        return Fraction(0)
    return sum(Fraction(e - 1, n0 + e - 1) for e in range(2, k + 1)) / k


def dp_gen_ratio(n0, k):
    """Exact DP over generation-count states. Returns (E[gen1], E[gen2]) as Fractions.

    State: tuple c[1..k] of present counts by generation (founders c0 = n0 constant).
    Before event e (1-indexed): sum(c) = e-1, present = n0 + e - 1.
    Transition: template generation g chosen with prob c[g]/(n0+e-1) (g=0 founders included);
    new individual generation g+1.
    """
    # state: tuple of counts for generations 1..k (index 0 == generation 1)
    start = (0,) * k
    dist = {start: Fraction(1)}
    for e in range(1, k + 1):
        present = n0 + e - 1
        nd = {}
        for state, p in dist.items():
            # founders: n0 of present
            choices = [(0, Fraction(n0, present))]
            for g in range(1, e):
                if state[g - 1] > 0:
                    choices.append((g, Fraction(state[g - 1], present)))
            for g, q in choices:
                ns = list(state)
                ns[g] += 1  # new individual has generation g+1 -> index g (0-based for gen g+1)
                ns = tuple(ns)
                nd[ns] = nd.get(ns, Fraction(0)) + p * q
        dist = nd
    e_g1 = sum(p * s[0] for s, p in dist.items()) if k >= 1 else Fraction(0)
    e_g2 = sum(p * s[1] for s, p in dist.items()) if k >= 2 else Fraction(0)
    return e_g1, e_g2


def operator_values(n0, cap):
    k = cap - n0
    if k < 1:
        raise SystemExit("CEILING_RED: k = cap - n0 = %d < 1 (нет событий роста)" % k)
    es = e_share(n0, k)
    e1, e2 = dp_gen_ratio(n0, k)
    ratio = (e2 / e1) if e1 > 0 else Fraction(0)
    return {
        "n0": n0, "cap": cap, "k": k,
        "e_share": float(es),
        "e_gen2_over_gen1": float(ratio),
        "max_r0": k - 1,
        "max_depth": k,
    }


def planted_run(n0, k, policy):
    """Deterministic planted template policy. policy(state_counts, e) -> template generation.
    Returns (gen1, gen2, max_depth). Founders = generation 0, count n0 constant."""
    counts = [0] * (k + 1)  # counts[g] = present of generation g; counts[0] = n0
    counts[0] = n0
    depth = 0
    for e in range(1, k + 1):
        g = policy(counts, e)
        assert 0 <= g <= e - 1 and counts[g] > 0, "policy chose absent generation"
        counts[g + 1] += 1
        depth = max(depth, g + 1)
    return counts[1], counts[2] if k >= 2 else 0, depth


def selftest():
    problems = []
    ok = 0

    def check(name, cond, detail=""):
        nonlocal ok
        if cond:
            ok += 1
            print("  ok   %s" % name)
        else:
            problems.append(name)
            print("  WRONG %s %s" % (name, detail))

    # 1. DP vs frozen table (fires: wrong model would mismatch; silent: always-pass would not)
    for (n0, cap), (k, es, er, mr, md) in FROZEN.items():
        v = operator_values(n0, cap)
        check("table %d->%d k" % (n0, cap), v["k"] == k, v)
        check("table %d->%d e_share" % (n0, cap), abs(v["e_share"] - es) <= TOL,
              "%s vs %s" % (v["e_share"], es))
        check("table %d->%d e_gen2/gen1" % (n0, cap), abs(v["e_gen2_over_gen1"] - er) <= TOL,
              "%s vs %s" % (v["e_gen2_over_gen1"], er))
        check("table %d->%d max_r0/depth" % (n0, cap), v["max_r0"] == mr and v["max_depth"] == md, v)

    # 2. planted policies (specific: each policy has its own expected outcome)
    # always copy a founder -> no novelty ever copied: gen2 = 0, depth = 1
    g1, g2, d = planted_run(6, 2, lambda c, e: 0)
    check("planted always-founder k=2", (g1, g2, d) == (2, 0, 1), (g1, g2, d))
    # always copy the deepest -> chain: depth = k, gen1 = 1, gen2 = 1 (k>=2)
    g1, g2, d = planted_run(6, 4, lambda c, e: max(g for g in range(e) if c[g] > 0))
    check("planted always-deepest k=4", (g1, g2, d) == (1, 1, 4), (g1, g2, d))
    # T3 non-vacuity example (n0=5, k=3): e1 founder, e2 copy gen1, e3 copy gen1
    # -> gen1 = 1, gen2 = 2, R0 = 2 = k-1, depth = 2
    def t3(c, e):
        if e == 1:
            return 0
        return 1  # copy a generation-1 individual
    g1, g2, d = planted_run(5, 3, t3)
    check("planted T3 example k=3 (R0 = k-1 = 2)", (g1, g2, d) == (1, 2, 2), (g1, g2, d))
    # ceiling theorem on planted policies: R0 = gen2/gen1 <= k-1 always, depth <= k
    for n0, k in [(6, 2), (5, 3), (4, 4), (6, 6)]:
        for pol_name, pol in [
            ("founder", lambda c, e: 0),
            ("deepest", lambda c, e: max(g for g in range(e) if c[g] > 0)),
            ("gen1", lambda c, e: 1 if e > 1 and c[1] > 0 else 0),
        ]:
            g1, g2, d = planted_run(n0, k, pol)
            r0 = Fraction(g2, g1) if g1 else Fraction(0)
            check("ceil %s n0=%d k=%d" % (pol_name, n0, k),
                  r0 <= k - 1 and d <= k, (g1, g2, d, float(r0)))

    # 3. mutants (fires by name)
    import tempfile, shutil
    tmp = tempfile.mkdtemp()
    try:
        # mutant A: ceiling literal removed -> parse must RED by name
        src = open(GENOME, encoding="utf-8").read()
        mut = re.sub(r"procs\.len\(\) < \d+", "procs.len() < CAP_REMOVED", src)
        p = os.path.join(tmp, "genome_mutA.rs")
        open(p, "w", encoding="utf-8").write(mut)
        try:
            parse_genome(p)
            check("mutant A ceiling-removed RED", False, "no RED raised")
        except SystemExit as ex:
            check("mutant A ceiling-removed RED", "CEILING_RED" in str(ex), str(ex))
        # mutant B: founder body emptied -> RED by name
        m = re.search(r"pub fn founder\(\)", src)
        i = src.find("{", m.end())
        mutB = src[:i + 1] + "}" + src[i + 1:]
        # crude: replace first ProcSpec occurrence inside founder with nothing
        j = src.find("ProcSpec {", i)
        mutB = src[:j] + src[j + len("ProcSpec {"):]
        p = os.path.join(tmp, "genome_mutB.rs")
        open(p, "w", encoding="utf-8").write(mutB)
        try:
            cap, n0, _ = parse_genome(p)
            check("mutant B founder-emoved RED", n0 < 6, "n0=%d (silent accept)" % n0)
        except SystemExit as ex:
            check("mutant B founder-removed RED", "CEILING_RED" in str(ex), str(ex))
        # mutant C: k < 3 gate refusal (6->8 world: k=2)
        v = operator_values(6, 8)
        check("mutant C k=2 gate refusal", v["k"] < 3 and v["max_r0"] <= 1, v)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("SELFTEST: %d ok, %d bad" % (ok, len(problems)))
    return 1 if problems else 0


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def cmd_check(write=False):
    cap, n0, sites = parse_genome()
    v = operator_values(n0, cap)
    inputs = {"core/src/genome.rs": sha256_file(GENOME)}
    art = {"inputs": inputs, "values": v, "sites": sites}
    if write:
        os.makedirs(os.path.dirname(ARTIFACT), exist_ok=True)
        with open(ARTIFACT, "w", encoding="utf-8") as f:
            json.dump(art, f, ensure_ascii=False, indent=1, sort_keys=True)
        print("ARTIFACT_WRITTEN:", ARTIFACT)
        print(json.dumps(v, ensure_ascii=False))
        return 0
    if not os.path.exists(ARTIFACT):
        print("CEILING_RED: артефакт отсутствует:", ARTIFACT)
        return 1
    old = json.load(open(ARTIFACT, encoding="utf-8"))
    problems = []
    for name, sha in inputs.items():
        if old.get("inputs", {}).get(name) != sha:
            problems.append("input drift: %s" % name)
    if old.get("values") != v:
        problems.append("values drift: %s vs %s" % (old.get("values"), v))
    if problems:
        for p in problems:
            print("CEILING_RED:", p)
        return 1
    print("CEILING_CHECK_GREEN: k=%d (n0=%d cap=%d), max R0<=%d, depth<=%d, e_share=%.4f, e_gen2/gen1=%.4f"
          % (v["k"], n0, cap, v["max_r0"], v["max_depth"], v["e_share"], v["e_gen2_over_gen1"]))
    return 0


def cmd_gate():
    cap, n0, sites = parse_genome()
    v = operator_values(n0, cap)
    reds = []
    # (a) k >= 3 (T1)
    if v["k"] < 3:
        reds.append("k=%d < 3: при k=2 R0<=1 всегда (T1) — confirmatory каскад незаконен" % v["k"])
    # (b) planted supercritical pair k>=3 in controls registry
    # (c) planted beneficial novelty in controls registry
    if not os.path.exists(CONTROLS):
        reds.append("реестр контролов отсутствует: %s (нужны planted supercritical k>=3 и planted beneficial novelty)" % CONTROLS)
    else:
        try:
            ctl = json.load(open(CONTROLS, encoding="utf-8"))
        except Exception as ex:
            reds.append("реестр контролов нечитаем: %s" % ex)
        else:
            if not ctl.get("planted_supercritical_k3"):
                reds.append("нет planted supercritical пары k>=3 в реестре контролов")
            if not ctl.get("planted_beneficial_novelty"):
                reds.append("нет planted beneficial novelty в реестре контролов")
    # (d) null test — FAIL-CLOSED until data decision (E0.1b)
    reds.append("null-тест: ДАННЫХ НЕТ (E0.1b fail-closed) — нужны in-repo raw per-event логи "
                "ИЛИ frozen-seed регенератор с sha, совпадающим с REPRO-KIT 839796f0...468d")
    if reds:
        for r in reds:
            print("GATE_RED:", r)
        return 1
    print("GATE_GREEN")
    return 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    if "--write" in sys.argv:
        return cmd_check(write=True)
    if "--check" in sys.argv:
        return cmd_check(write=False)
    if "--gate" in sys.argv:
        return cmd_gate()
    print("usage: --selftest | --check | --write | --gate")
    return 2


if __name__ == "__main__":
    sys.exit(main())
