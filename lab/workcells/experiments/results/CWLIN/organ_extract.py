"""Read a stoichiometric network out of core/src/organ.rs.  Two independent readers.

Why two readers.  The task says the organ.rs network must be *read*, not drawn,
and the falsifier is that the verdict depends on who wrote the graph down.  The
defence here is not "I was careful": it is two implementations that share only
the written rule below and must agree on the network to the byte.

The rule (as written, and as implemented twice).

  R1. A component is `energy` plus one per part instance.  Part instances are
      the fields declared with type `Part` or `Vec<Part>` in a struct that has
      an `impl <Struct>` block containing a `step` method.  A `Vec<Part>` field
      expands to `parts[0] .. parts[n-1]` with n = CHAIN_LEN, and CHAIN_LEN is
      read from the file itself: organ.rs builds a three-part chain in its own
      tests (`(0..3).map(|_| Part::new(...))`).  If that literal is missing the
      reader fails instead of guessing.
  R2. A reaction is one call `<receiver>.step(` where the receiver is a part
      instance of the enclosing struct.  Its stoichiometry is +1 on that part
      instance and -1 on `energy`: `Part::step` spends `cost` energy to restore
      one unit of integrity.  Unit costs are taken; the cost-scale control
      (`cost_scale_robustness` in verdicts_cwlin.py, reported as
      controls.cost_scale in summary.json) re-runs the network with the
      energy coefficient multiplied by 1/2 and 3 and requires the same
      verdict.
  R3. Ancillary, not used by the LP: the gate argument of each call names the
      parts whose integrity gates this repair.  It is recorded because a
      stoichiometric matrix cannot express a product gate, and the report has
      to say what it dropped instead of pretending it dropped nothing.

Run:  python3 organ_extract.py core/src/organ.rs --compare
"""

import json
import re
import sys

CHAIN_LEN = 3
CHAIN_LEN_LITERAL = "(0..3)"


def _require_chain_literal(text):
    if CHAIN_LEN_LITERAL not in text:
        raise SystemExit("organ.rs no longer contains %s: CHAIN_LEN cannot be "
                         "read from the file, refusing to guess"
                         % CHAIN_LEN_LITERAL)


# ---------------------------------------------------------------------------
# reader A: block regexes
# ---------------------------------------------------------------------------

def read_a(text):
    _require_chain_literal(text)
    part_fields = {}          # struct -> list of part-ish field names
    for match in re.finditer(r"pub struct (\w+) \{(.*?)\n\}", text, re.S):
        struct, body = match.group(1), match.group(2)
        fields = []
        for line in body.splitlines():
            m = re.match(r"\s*pub (\w+)\s*:\s*(Vec<Part>|Part)\s*,", line)
            if m:
                fields.append((m.group(1), m.group(2)))
        if fields:
            part_fields[struct] = fields
    # which structs have an impl with a step method
    steppers = set()
    for match in re.finditer(r"impl (\w+) \{(.*?)\n\}", text, re.S):
        struct, body = match.group(1), match.group(2)
        if re.search(r"fn step\(", body):
            steppers.add(struct)
    components = ["energy"]
    reactions = []
    gating = []
    for struct in sorted(steppers):
        for field, kind in part_fields.get(struct, []):
            instances = ([field] if kind == "Part"
                         else ["%s[%d]" % (field, i) for i in range(CHAIN_LEN)])
            for inst in instances:
                name = "%s.%s" % (struct.lower(), inst)
                if name not in components:
                    components.append(name)
                reactions.append(("repair_%s" % name, {name: "1", "energy": "-1"}))
                gating.append({"reaction": "repair_%s" % name,
                               "gate_source_lines": _gate_lines_a(text, struct, field)})
    return {"components": components,
            "reactions": [{"id": r, "net": n} for r, n in reactions],
            "gating": gating,
            "reader": "A-block-regex"}


def _gate_lines_a(text, struct, field):
    block = None
    for match in re.finditer(r"impl %s \{(.*?)\n\}" % struct, text, re.S):
        if "fn step(" in match.group(1):
            block = match.group(1)
            break
    if block is None:
        return []
    if "." + field + ".step(" not in block:
        return []
    found = []
    for line in block.splitlines():
        if re.search(r"gate\b", line) and ".q" in line:
            found.append(line.strip())
    return found


# ---------------------------------------------------------------------------
# reader B: line state machine, no block regex
# ---------------------------------------------------------------------------

def read_b(text):
    """Line state machine with brace depth.  Shares no regex with reader A."""
    _require_chain_literal(text)
    lines = text.splitlines()

    # pass 1: struct -> part-ish fields, by brace depth
    struct_fields = {}
    current = None
    depth = 0
    for line in lines:
        s = line.strip()
        if current is None:
            if s.startswith("pub struct ") and s.rstrip().endswith("{"):
                current = s.split()[2].rstrip("{").strip()
                struct_fields.setdefault(current, [])
                depth = s.count("{") - s.count("}")
                if depth <= 0:
                    current = None
            continue
        if s.startswith("pub ") and ": Part," in s:
            struct_fields[current].append(
                (s.split("pub ", 1)[1].split(":", 1)[0].strip(), "Part"))
        elif s.startswith("pub ") and ": Vec<Part>," in s:
            struct_fields[current].append(
                (s.split("pub ", 1)[1].split(":", 1)[0].strip(), "Vec<Part>"))
        depth += s.count("{") - s.count("}")
        if depth <= 0:
            current = None

    # pass 2: impl blocks, step bodies, receiver calls
    components = ["energy"]
    reactions = []
    gating = []
    impl_name = None
    depth = 0
    in_step = False
    level_at_fn = 0
    for line in lines:
        s = line.strip()
        if impl_name is None:
            if s.startswith("impl ") and s.rstrip().endswith("{"):
                impl_name = s.split()[1].rstrip("{").strip()
                depth = s.count("{") - s.count("}")
                if depth <= 0:
                    impl_name = None
            continue
        opens = s.count("{")
        closes = s.count("}")
        if in_step and depth > level_at_fn and ".step(" in s:
            for receiver in s.replace("(", " (").split():
                if not receiver.startswith("self."):
                    continue
                field = ""
                for ch in receiver[5:]:
                    if ch.isalnum() or ch == "_":
                        field += ch
                    else:
                        break
                declared = dict(struct_fields.get(impl_name, []))
                if field not in declared:
                    continue
                if declared[field] == "Part":
                    instances = [field]
                else:
                    instances = ["%s[%d]" % (field, i) for i in range(CHAIN_LEN)]
                for inst in instances:
                    name = "%s.%s" % (impl_name.lower(), inst)
                    if name not in components:
                        components.append(name)
                    reactions.append(
                        ("repair_%s" % name, {name: "1", "energy": "-1"}))
                    gating.append({"reaction": "repair_%s" % name,
                                   "call_line": s})
        if "fn step(" in s and impl_name is not None:
            in_step = True
            level_at_fn = depth
        depth += opens - closes
        if in_step and depth <= level_at_fn:
            in_step = False
        if depth <= 0:
            impl_name = None
    seen, unique = set(), []
    for rid, net in reactions:
        if rid in seen:
            continue
        seen.add(rid)
        unique.append((rid, net))
    gating_seen, gating_unique = set(), []
    for item in gating:
        if item["reaction"] in gating_seen:
            continue
        gating_seen.add(item["reaction"])
        gating_unique.append(item)
    return {"components": components,
            "reactions": [{"id": r, "net": n} for r, n in unique],
            "gating": gating_unique,
            "reader": "B-line-machine"}


def ordered(extraction):
    """Deterministic order: readers may meet the same parts in a different order."""
    return {
        "components": ["energy"] + sorted(c for c in extraction["components"]
                                          if c != "energy"),
        "reactions": sorted(extraction["reactions"], key=lambda r: r["id"]),
    }


def network_from(extraction):
    from cwlin import Network
    fixed = ordered(extraction)
    return Network(
        "organ_rs_extracted",
        fixed["components"],
        [(r["id"], r["net"]) for r in fixed["reactions"]],
        source="core/src/organ.rs, rule R1-R3, reader %s" % extraction["reader"],
    )


def canonical(extraction):
    fixed = ordered(extraction)
    return json.dumps(fixed, sort_keys=True, ensure_ascii=False)


def compare(extraction_a, extraction_b):
    """(agree?, sha256 of the canonical network) for the two readers."""
    import hashlib
    ca, cb = canonical(extraction_a), canonical(extraction_b)
    return (ca == cb), hashlib.sha256(ca.encode("utf-8")).hexdigest()


def main(argv):
    if len(argv) < 2:
        raise SystemExit("usage: organ_extract.py core/src/organ.rs [--compare]")
    path = argv[1]
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    a = read_a(text)
    b = read_b(text)
    same = canonical(a) == canonical(b)
    import hashlib
    report = {
        "path": path,
        "chain_len": CHAIN_LEN,
        "chain_len_literal_found": CHAIN_LEN_LITERAL in text,
        "readers_agree": same,
        "sha256_a": hashlib.sha256(canonical(a).encode("utf-8")).hexdigest(),
        "sha256_b": hashlib.sha256(canonical(b).encode("utf-8")).hexdigest(),
        "components": ordered(a)["components"],
        "reactions": ordered(a)["reactions"],
        "gating": a["gating"],
    }
    if not same:
        ca, cb = canonical(a), canonical(b)
        report["first_difference_at"] = next(
            (i for i, (x, y) in enumerate(zip(ca, cb)) if x != y), min(len(ca), len(cb)))
        report["canonical_a"] = ca
        report["canonical_b"] = cb
    if "--compare" in argv:
        report["network_b"] = b
    print(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True))
    return 0 if same else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
