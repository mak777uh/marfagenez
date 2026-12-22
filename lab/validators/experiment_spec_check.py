#!/usr/bin/env python3
"""checks/experiment_spec_check.py — validate experiment-spec/v2 designs.

What this is for. The old task/v1 schema required only mode, hypothesis, controls
and falsification. Everything that makes an experiment worth its cost — competing
hypotheses, a primary endpoint, an analysis plan, sham, discriminating prediction,
decision delta, Lean context, numerical convergence, budget — lived only in prose.
This checker makes the prose machine-checkable.

It never turns an unknown into PASS. Three outcomes:

    PASS            every required check is present and mechanically verified
    FAIL            a rule is violated
    BLOCKED         a required fact is absent (prereg, budget, declaration, path)
    NOT_APPLICABLE  the rule does not apply, with an explicit reason

Usage:
    python3 checks/experiment_spec_check.py design.json
    python3 checks/experiment_spec_check.py design.json --json
    python3 checks/experiment_spec_check.py --selftest

Read-only. It does not publish tasks, freeze preregistrations or run experiments.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
import tempfile

_HERE = pathlib.Path(__file__).resolve().parent
REPO = _HERE.parent.parent if (_HERE.parent.parent / "lab").is_dir() else _HERE.parent
SCHEMA = REPO / "lab/schemas/v2/experiment-spec.schema.json"

PASS, FAIL, BLOCKED, NA = "PASS", "FAIL", "BLOCKED", "NOT_APPLICABLE"


# ---------------------------------------------------------------- JSON Schema subset
def _type_ok(value, want):
    if want == "null":
        return value is None
    if want == "boolean":
        return isinstance(value, bool)
    if want == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if want == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if want == "string":
        return isinstance(value, str)
    if want == "array":
        return isinstance(value, list)
    if want == "object":
        return isinstance(value, dict)
    return False


def _resolve_ref(root, ref):
    if not ref.startswith("#/"):
        raise ValueError(f"only local $ref supported: {ref}")
    node = root
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        node = node[part]
    return node


def validate(instance, schema, root, path="$"):
    """Return a list of (path, message). Deliberately small and explicit."""
    errors = []
    if schema is True:
        return errors
    if schema is False:
        return [(path, "schema is false")]
    if "$ref" in schema:
        return validate(instance, _resolve_ref(root, schema["$ref"]), root, path)

    if "const" in schema and instance != schema["const"]:
        errors.append((path, f"expected const {schema['const']!r}"))
    if "enum" in schema and instance not in schema["enum"]:
        errors.append((path, f"not in enum {schema['enum']!r}"))

    if "type" in schema:
        wants = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(instance, w) for w in wants):
            errors.append((path, f"expected type {wants}, got {type(instance).__name__}"))
            return errors

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append((path, f"shorter than minLength {schema['minLength']}"))
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append((path, f"longer than maxLength {schema['maxLength']}"))
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append((path, f"does not match pattern {schema['pattern']}"))

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append((path, f"below minimum {schema['minimum']}"))
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append((path, f"above maximum {schema['maximum']}"))
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            errors.append((path, f"not above exclusiveMinimum {schema['exclusiveMinimum']}"))

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append((path, f"fewer than minItems {schema['minItems']}"))
        if "items" in schema:
            for i, item in enumerate(instance):
                errors.extend(validate(item, schema["items"], root, f"{path}[{i}]"))

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append((path, f"missing required field {key!r}"))
        props = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in props:
                errors.extend(validate(value, props[key], root, f"{path}.{key}"))
            elif additional is False:
                errors.append((path, f"unexpected field {key!r}"))
            elif isinstance(additional, dict):
                errors.extend(validate(value, additional, root, f"{path}.{key}"))

    if "allOf" in schema:
        for sub in schema["allOf"]:
            errors.extend(validate(instance, sub, root, path))
    if "anyOf" in schema:
        trials = [validate(instance, sub, root, path) for sub in schema["anyOf"]]
        if all(t for t in trials):
            errors.append((path, "does not match anyOf"))
    if "oneOf" in schema:
        trials = [validate(instance, sub, root, path) for sub in schema["oneOf"]]
        ok = [t for t in trials if not t]
        if len(ok) != 1:
            errors.append((path, f"oneOf matched {len(ok)} branches, expected exactly one"))
    if "if" in schema:
        cond = validate(instance, schema["if"], root, path)
        if not cond and "then" in schema:
            errors.extend(validate(instance, schema["then"], root, path))
        elif cond and "else" in schema:
            errors.extend(validate(instance, schema["else"], root, path))
    return errors


# ---------------------------------------------------------------- helpers
def _sha_eol():
    """Общее правило сверки sha256 с файлом — `lab/validators/sha_eol.py`, один на все проверки.

    Второй копии правила быть не должно: 09.12 (цикл 1137) две проверки, `R013` здесь и `G007` в
    pre-run gate, краснели на одном и том же артефакте политики переводов строк, и каждая копия
    правила нашла бы это заново.
    """
    spec = importlib.util.spec_from_file_location(
        "sha_eol", pathlib.Path(__file__).resolve().parent / "sha_eol.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


SHA_EOL = _sha_eol()


def sha256_file(path: pathlib.Path) -> str | None:
    """sha256 сырых байтов файла; `None`, если файла нет."""
    return SHA_EOL.digests(path).get("raw")


def sha256_file_digests(path: pathlib.Path) -> dict[str, str]:
    """Три sha256 одних и тех же байтов: `raw`, `lf`, `crlf` — правило живёт в `sha_eol.py`."""
    return SHA_EOL.digests(path)


def collect_lean_declarations(root: pathlib.Path) -> set[str]:
    """Full names from namespace blocks; comments stripped conservatively."""
    names: set[str] = set()
    ns: list[str] = []
    decl_re = re.compile(r"^\s*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+)?(?:theorem|lemma|def|abbrev)\s+([A-Za-z_][\w.']*)")
    ns_re = re.compile(r"^\s*namespace\s+([A-Za-z_][\w.']*)")
    end_re = re.compile(r"^\s*end\s+([A-Za-z_][\w.']*)\s*$")
    for path in sorted((root / "laws").rglob("*.lean")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for raw in text.splitlines():
            line = raw.split("--", 1)[0]
            m = ns_re.match(line)
            if m:
                ns.append(m.group(1))
                continue
            m = end_re.match(line)
            if m and ns and ns[-1] == m.group(1):
                ns.pop()
                continue
            m = decl_re.match(line)
            if m:
                name = m.group(1)
                if ns and "." not in name:
                    names.add(".".join(ns + [name]))
                names.add(name)
    return names


def kg_ids(root: pathlib.Path) -> set[str]:
    ids: set[str] = set()
    path = root / "kg/nodes.jsonl"
    if not path.exists():
        return ids
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        try:
            ids.add(json.loads(raw)["id"])
        except (ValueError, KeyError):
            continue
    return ids


def result(code, status, detail, evidence=""):
    return {"code": code, "status": status, "detail": detail, "evidence": evidence}


# ---------------------------------------------------------------- semantic rules


def _dicts(value: object) -> list:
    """Оставить из списка только элементы-dict, НЕ падая на строках.

    Применять ТОЛЬКО к спискам, где схема требует ОБЪЕКТЫ (theorem_refs).
    НЕ применять к спискам строк (kg_refs): там строка — законный элемент,
    и фильтр сделал бы проверку пустой (R009 перестал бы ловить F-999).
    """
    if not isinstance(value, list):
        return []
    return [x for x in value if isinstance(x, dict)]


def _obj(parent: object, key: str) -> dict:
    """Достать вложенный объект, НЕ падая на неверном типе.

    Валидатор обязан ОТВЕЧАТЬ «поле не того типа», а не падать traceback:
    агент, увидевший стектрейс, не знает, что править. Возвращает {} для
    любого не-dict — дальше сработают свои проверки обязательных полей.
    """
    if not isinstance(parent, dict):
        return {}
    v = parent.get(key)
    return v if isinstance(v, dict) else {}


def semantic_check(doc: dict, root: pathlib.Path = REPO) -> list[dict]:
    out: list[dict] = []
    research = doc.get("research", {})
    design = doc.get("design", {})
    hypotheses = research.get("competing_hypotheses", [])
    mode = doc.get("mode")

    # R001 competing explanations
    if mode == "confirmatory":
        out.append(result("R001", PASS if len(hypotheses) >= 2 else FAIL,
                          f"{len(hypotheses)} competing hypotheses (>=2 required)"))
    else:
        justified = bool(doc.get("exploratory_justification"))
        out.append(result("R001", PASS if hypotheses and justified else FAIL,
                          f"exploratory: {len(hypotheses)} hypotheses, justification={'yes' if justified else 'no'}"))

    # R002 quantitative, distinct predictions
    arm_ids = {a.get("id") for a in design.get("arms", [])}
    missing_arms = []
    quantitative = True
    for h in hypotheses:
        for p in h.get("predictions", []):
            if not isinstance(p.get("value"), (int, float)):
                quantitative = False
            if p.get("arm_id") not in arm_ids:
                missing_arms.append(p.get("arm_id"))
    distinct = False
    for i in range(len(hypotheses)):
        for j in range(i + 1, len(hypotheses)):
            met = {}
            for h in (hypotheses[i], hypotheses[j]):
                for p in h.get("predictions", []):
                    met.setdefault(h.get("id"), {})[p.get("metric")] = p.get("value")
            for metric, value in met.get(hypotheses[i].get("id"), {}).items():
                other = met.get(hypotheses[j].get("id"), {}).get(metric)
                if isinstance(value, (int, float)) and isinstance(other, (int, float)) and value != other:
                    distinct = True
    out.append(result("R002", PASS if quantitative and not missing_arms and distinct else FAIL,
                      f"quantitative={quantitative}, unknown arms={sorted(set(missing_arms))}, distinct={distinct}"))

    # R003 primary endpoint is actually predicted
    primary = _obj(research, "primary_endpoint").get("metric")
    metrics = {p.get("metric") for h in hypotheses for p in h.get("predictions", [])}
    out.append(result("R003", PASS if primary in metrics else FAIL,
                      f"primary endpoint {primary!r} appears in predictions={primary in metrics}"))

    # R004 four controls, sham explicit
    controls = design.get("controls", {})
    bad_controls = []
    for name in ("fires", "silent", "specific", "sham"):
        c = controls.get(name)
        if not isinstance(c, dict):
            bad_controls.append(f"{name}:absent")
        elif "not_applicable_reason" in c:
            if len(c["not_applicable_reason"]) < 30:
                bad_controls.append(f"{name}:short-reason")
        elif not (c.get("description") and c.get("expected_outcome")):
            bad_controls.append(f"{name}:incomplete")
    out.append(result("R004", PASS if not bad_controls else FAIL,
                      f"control problems={bad_controls}"))

    # R005 decision delta must be substantive for every outcome
    dd = doc.get("decision_delta", {})
    short = [k for k in ("passed", "failed", "inconclusive", "void")
             if not isinstance(dd.get(k), str) or len(dd.get(k, "")) < 20]
    out.append(result("R005", PASS if not short else FAIL,
                      f"decision_delta missing/short={short}"))

    # R006 cost adds up and is positive
    cost = doc.get("cost", {})
    parts = [cost.get(k, 0) for k in ("design", "execution", "analysis", "review", "reproduction")]
    total = cost.get("total", 0)
    ok = all(isinstance(x, (int, float)) for x in parts + [total])
    ok = ok and abs(sum(parts) - total) <= max(1e-9, 1e-6 * max(1.0, total)) and total > 0
    out.append(result("R006", PASS if ok else FAIL,
                      f"parts={parts}, total={total}, sum={sum(parts) if ok else 'n/a'}"))

    # R007 prereg frozen before confirmatory status
    prereg = doc.get("prereg")
    if mode == "confirmatory":
        if not prereg:
            out.append(result("R007", BLOCKED, "confirmatory design has no frozen preregistration"))
        else:
            path = root / prereg.get("path", "")
            actual = sha256_file(path)
            declared = prereg.get("sha256")
            frozen = prereg.get("frozen_at", "")
            status = doc.get("status")
            ok = actual is not None and actual == declared and status in ("preregistered", "running", "analyzed", "accepted")
            out.append(result("R007", PASS if ok else FAIL,
                              f"prereg exists={actual is not None}, sha_match={actual == declared}, status={status}",
                              str(path)))
    else:
        out.append(result("R007", NA, "exploratory design does not require a frozen prereg"))

    # R008 Lean theorems exist and carry assumptions
    refs = _dicts(_obj(doc, "lean_context").get("theorem_refs", []))
    if not refs:
        gaps = _obj(doc, "lean_context").get("unformalized_gaps", [])
        out.append(result("R008", PASS if gaps else BLOCKED,
                          f"no theorem refs; unformalized gaps recorded={len(gaps)}"))
    else:
        decls = collect_lean_declarations(root)
        missing = [r.get("declaration") for r in refs if r.get("declaration") not in decls]
        no_assumptions = [r.get("declaration") for r in refs if not r.get("assumptions")]
        out.append(result("R008", PASS if not missing and not no_assumptions else FAIL,
                          f"missing declarations={missing}, refs without assumptions={no_assumptions}"))

    # R009 every KG ref resolves
    refs = _obj(doc, "context").get("kg_refs", [])
    known = kg_ids(root)
    missing = [r for r in refs if r not in known]
    out.append(result("R009", PASS if not missing else BLOCKED,
                      f"{len(refs)} KG refs, missing={missing}"))

    # R010 formula context is real and hashed
    fc = _obj(doc, "context").get("formula_context")
    fc = fc if isinstance(fc, dict) else {}
    if fc is None:
        out.append(result("R010", FAIL, "formula_context is null; selection and reason are mandatory"))
    else:
        path = root / fc.get("artifact_path", "")
        actual = sha256_file(path) if path.is_file() and fc.get("selection") == "used" else None
        ok = fc.get("selection") in ("used", "considered_but_excluded", "none_applicable") and len(fc.get("reason", "")) >= 10
        if fc.get("selection") == "used":
            ok = ok and actual == fc.get("snapshot_sha256")
        out.append(result("R010", PASS if ok else FAIL,
                          f"selection={fc.get('selection')}, artifact_sha_match={actual == fc.get('snapshot_sha256') if fc.get('selection') == 'used' else 'n/a'}"))

    # R011 numerical convergence is declared before the run
    nv = design.get("numerical_validation", {})
    ok = bool(nv.get("convergence_plan")) and len(nv.get("resolutions", [])) >= 2 and nv.get("tolerance", -1) >= 0
    out.append(result("R011", PASS if ok else FAIL,
                      f"resolutions={nv.get('resolutions')}, tolerance={nv.get('tolerance')}"))

    # R012 discriminating separation must exceed its own threshold
    dp = doc.get("discriminating_prediction", {})
    sep, thr = dp.get("separation"), dp.get("threshold")
    ok = isinstance(sep, (int, float)) and isinstance(thr, (int, float)) and sep >= thr > 0
    out.append(result("R012", PASS if ok else FAIL, f"separation={sep}, threshold={thr}"))

    # R013 driver hash, when declared, matches the file
    rep = doc.get("reproducibility", {})
    driver = root / rep.get("driver", "")
    declared = rep.get("driver_sha256")
    if declared:
        digests = sha256_file_digests(driver)
        how = next((k for k, v in digests.items() if v == declared), "mismatch")
        out.append(result("R013", PASS if how != "mismatch" else FAIL,
                          f"driver exists={driver.is_file()}, sha_match={how != 'mismatch'} "
                          f"[{how}]", str(driver)))
    else:
        out.append(result("R013", BLOCKED, "driver_sha256 is null; reproducibility cannot be checked"))

    # R014 analysis plan is frozen before data
    ap = doc.get("analysis_plan", {})
    ok = bool(ap.get("primary_cell")) and bool(ap.get("equivalence_rule")) and bool(ap.get("multiple_comparison"))
    out.append(result("R014", PASS if ok else FAIL,
                      f"primary_cell={bool(ap.get('primary_cell'))}, equivalence_rule={bool(ap.get('equivalence_rule'))}, correction={bool(ap.get('multiple_comparison'))}"))

    # R015 status cannot claim analysis before prereg
    status = doc.get("status")
    if status in ("running", "analyzed", "accepted") and not prereg:
        out.append(result("R015", FAIL, f"status={status} without preregistration"))
    else:
        out.append(result("R015", PASS, f"status={status} consistent"))

    # R016 exploratory cost must stay small and justified
    if mode == "exploratory":
        total = cost.get("total", 0)
        ok = bool(doc.get("exploratory_justification")) and isinstance(total, (int, float)) and total <= 20
        out.append(result("R016", PASS if ok else FAIL,
                          f"exploratory cost={total} (<=20 required), justification={bool(doc.get('exploratory_justification'))}"))
    else:
        out.append(result("R016", NA, "confirmatory design"))
    return out


def overall(checks):
    if any(c["status"] == FAIL for c in checks):
        return FAIL
    if any(c["status"] == BLOCKED for c in checks):
        return BLOCKED
    return PASS


# ---------------------------------------------------------------- selftest
def _write(path: pathlib.Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fixture(root: pathlib.Path) -> pathlib.Path:
    _write(root / "kg/nodes.jsonl", '{"id":"F-001","kind":"formula"}\n{"id":"L-104","kind":"claim"}\n')
    _write(root / "laws/Medium/Toy.lean", "namespace Medium\n\ntheorem toy_mono : True := by trivial\n\nend Medium\n")
    _write(root / "driver.rs", "fn main() {}\n")
    _write(root / "formula.json", '{"schema":"formula-context/v1"}\n')
    _write(root / "prereg.json", '{"frozen":true}\n')
    fsha = sha256_file(root / "formula.json")
    psha = sha256_file(root / "prereg.json")
    dsha = sha256_file(root / "driver.rs")
    doc = {
        "schema": "experiment-spec/v2", "id": "EXP-SELFTEST", "version": 1,
        "created_at": "2026-12-02T00:00:00Z", "author_id": "exper",
        "base_commit": "b0fd5f8d", "status": "preregistered", "mode": "confirmatory",
        "research": {
            "question": "Does the toy mechanism change the primary endpoint in the expected direction?",
            "goal_link": "It tests whether a mechanism can alter finite lifespan in the target class.",
            "question_refs": ["Q-011"],
            "competing_hypotheses": [
                {"id": "H1", "statement": "The mechanism increases the endpoint relative to control.",
                 "predictions": [{"metric": "endpoint", "value": 1.5, "unit": "1/step", "arm_id": "test", "falsifier": "endpoint < 1.0"}]},
                {"id": "H2", "statement": "The mechanism leaves the endpoint unchanged relative to control.",
                 "predictions": [{"metric": "endpoint", "value": 1.0, "unit": "1/step", "arm_id": "test", "falsifier": "endpoint > 1.2"}]}
            ],
            "primary_endpoint": {"metric": "endpoint", "unit": "1/step", "direction": "increase",
                                 "equivalence_margin": 0.1, "alpha": 0.05, "correction": "Holm"},
        },
        "context": {
            "kg_refs": ["F-001", "L-104"], "literature_refs": ["LIT-X"],
            "formula_context": {"selection": "used", "snapshot_sha256": fsha,
                                "artifact_path": "formula.json", "reason": "the formula predicts the endpoint"},
            "prior_results": ["DQ7"], "contradictions": [], "gaps": ["GAP-X"],
        },
        "lean_context": {
            "theorem_refs": [{"declaration": "Medium.toy_mono", "file": "laws/Medium/Toy.lean",
                              "assumptions": ["0 < x"], "derived_predictions": ["endpoint is monotone"],
                              "empirical_status": "unchecked"}],
            "counterexamples": [], "units_and_domain": ["endpoint in 1/step"],
            "unformalized_gaps": ["the empirical bridge is not formalized"],
        },
        "design": {
            "target_setup": "Two arms with identical parameters except the toy mechanism.",
            "arms": [
                {"id": "test", "condition": "mechanism on", "role": "test", "expected_effect": {"metric": "endpoint", "value": 1.5, "unit": "1/step"}},
                {"id": "control", "condition": "mechanism off", "role": "control", "expected_effect": {"metric": "endpoint", "value": 1.0, "unit": "1/step"}}
            ],
            "controls": {"fires": {"description": "known positive", "expected_outcome": "effect appears"},
                         "silent": {"description": "identical arms", "expected_outcome": "no effect is measured"},
                         "specific": {"description": "knockout control", "expected_outcome": "effect disappears"},
                         "sham": {"description": "same cost no mechanism", "expected_outcome": "no effect is measured"}},
            "variables": {"manipulated": ["mechanism"], "measured": ["endpoint"], "fixed": ["seed"]},
            "parameters": {"d0": 0.01}, "axes": [{"name": "arm", "values": ["test", "control"]}],
            "seeds": [1, 2, 3],
            "sample_size": {"unit": "seed-world", "n": 64, "power_rationale": "detects a 0.5 effect with 80 percent power"},
            "numerical_validation": {"convergence_plan": "run at two resolutions and require the drift below tolerance",
                                     "resolutions": [0.001, 0.0005], "tolerance": 0.01, "known_issue": None},
        },
        "analysis_plan": {"primary_cell": "test vs control", "secondary": [], "exclusion_rules": ["predeclared only"],
                          "bootstrap": {"resamples": 1000, "seed": 7}, "multiple_comparison": "Holm",
                          "equivalence_rule": "effect below the margin is equivalence, not absence of evidence"},
        "falsification": "The hypothesis is refuted if the endpoint in test is below the control by the margin.",
        "discriminating_prediction": {"metric": "endpoint", "our_value": 1.5, "competitor_value": 1.0,
                                      "unit": "1/step", "separation": 0.5, "threshold": 0.2},
        "decision_delta": {"passed": "Promote the mechanism into the next model revision and queue a replication.",
                           "failed": "Demote the mechanism and close the corresponding research gap.",
                           "inconclusive": "Keep the question open and raise numerical precision before rerun.",
                           "void": "Fix the instrument and rerun only after the control gate is green.",
                           "passed_with_comparator_drift": "Comparator misses the repro threshold for the reason named before the run; measurement stands, repro stays FAIL with the explanation."},
        "cost": {"design": 1, "execution": 4, "analysis": 1, "review": 1, "reproduction": 2,
                 "total": 9, "unit": "relative", "budget_ref": "CAMP-SELFTEST",
                 "compute_placement": {
                     "target": "cpu",
                     "reason": "Small deterministic workload; CPU avoids GPU setup and transfer overhead.",
                     "estimated_wall_seconds": 1.0,
                     "estimated_peak_memory_bytes": 1048576,
                     "compile_overhead_considered": True,
                     "transfer_overhead_considered": True,
                     "smallest_sufficient_test": "Run the smallest exact case that separates the two predicted outcomes.",
                     "cheaper_alternatives": ["symbolic check", "exact enumeration"]
                 }},
        "reproducibility": {"driver": "driver.rs", "driver_sha256": dsha, "toolchain": {"rust": "1.90"},
                            "environment": "wsl", "raw_hash_policy": "sha256 of every raw file",
                            "independent_reproduction_plan": "second agent rebuilds and compares raw hashes"},
        "limitations": ["toy fixture only, not a scientific claim"],
        "exploratory_justification": None,
        "prereg": {"path": "prereg.json", "sha256": psha, "frozen_at": "2026-12-01T00:00:00Z"},
    }
    path = root / "design.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def selftest() -> int:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8")) if SCHEMA.exists() else None
    if schema is None:
        print("selftest: FAIL schema missing", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        path = _fixture(root)
        doc = json.loads(path.read_text(encoding="utf-8"))
        schema_errors = validate(doc, schema, schema)
        checks = semantic_check(doc, root)
        if schema_errors or overall(checks) != PASS:
            print("selftest valid case FAILED", schema_errors, checks, file=sys.stderr)
            return 1

        # The compute-placement extension is optional for backward compatibility,
        # but when supplied it is fully schema-checked.
        legacy = json.loads(json.dumps(doc))
        legacy["cost"].pop("compute_placement")
        if validate(legacy, schema, schema):
            print("selftest legacy design without compute_placement must remain valid", file=sys.stderr)
            return 1
        invalid_compute = json.loads(json.dumps(doc))
        invalid_compute["cost"]["compute_placement"]["target"] = "tpu"
        if not validate(invalid_compute, schema, schema):
            print("selftest invalid compute target must fail schema validation", file=sys.stderr)
            return 1

        mutations = {
            "R001": lambda d: d["research"]["competing_hypotheses"].pop(),
            "R002": lambda d: d["research"]["competing_hypotheses"][1]["predictions"][0].update(value=1.5),
            "R004": lambda d: d["design"]["controls"].pop("sham"),
            "R005": lambda d: d["decision_delta"].update(failed=""),
            "R006": lambda d: d["cost"].update(total=99),
            "R007": lambda d: d.update(prereg=None),
            "R008": lambda d: d["lean_context"]["theorem_refs"][0].update(declaration="Medium.nope"),
            "R009": lambda d: d["context"].update(kg_refs=["F-999"]),
            "R010": lambda d: d["context"]["formula_context"].update(snapshot_sha256="0" * 64),
            "R011": lambda d: d["design"]["numerical_validation"].update(resolutions=[0.001]),
            "R012": lambda d: d["discriminating_prediction"].update(separation=0.1),
            "R013": lambda d: d["reproducibility"].update(driver_sha256="0" * 64),
            "R015": lambda d: d.update(status="analyzed", prereg=None),
        }
        failed = []
        for code, mutate in mutations.items():
            d = json.loads(json.dumps(doc))
            mutate(d)
            got = {c["code"]: c["status"] for c in semantic_check(d, root)}
            if got.get(code) not in (FAIL, BLOCKED):
                failed.append((code, got.get(code)))
        if failed:
            print("selftest mutations not caught:", failed, file=sys.stderr)
            return 1

        # R013: нормализация переводов строк — не слепота. Оба направления проверяются.
        driver = root / doc["reproducibility"]["driver"]
        original = driver.read_bytes()
        driver.write_bytes(original.replace(b"\n", b"\r\n"))
        got = {c["code"]: c["status"] for c in semantic_check(json.loads(json.dumps(doc)), root)}
        if got.get("R013") != PASS:
            print("selftest: CRLF-only driver must still match the declared sha", file=sys.stderr)
            return 1
        driver.write_bytes(original.replace(b"\n", b"\r\n").replace(b"main", b"mian", 1))
        got = {c["code"]: c["status"] for c in semantic_check(json.loads(json.dumps(doc)), root)}
        if got.get("R013") != FAIL:
            print("selftest: a real byte change must fail even with CRLF normalisation", file=sys.stderr)
            return 1
        driver.write_bytes(original)
    print("selftest: OK (16 semantic rules, 13 mutations caught, R013 normalisation held both ways)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate an experiment-spec/v2 design")
    ap.add_argument("file", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--repo", type=pathlib.Path, default=REPO)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.file:
        ap.error("file is required unless --selftest")
    path = pathlib.Path(args.file)
    doc = json.loads(path.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    errors = validate(doc, schema, schema)
    checks = semantic_check(doc, args.repo)
    verdict = FAIL if errors else overall(checks)
    report = {"schema": "experiment-spec-check/v1", "file": str(path),
              "schema_errors": [{"path": p, "message": m} for p, m in errors],
              "checks": checks, "verdict": verdict}
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"=== experiment_spec_check ===\n  file:    {path}\n  schema:  {len(errors)} errors\n  verdict: {verdict}")
        for c in checks:
            print(f"  {c['status']:<15} {c['code']}: {c['detail']}")
        for p, m in errors[:10]:
            print(f"  SCHEMA {p}: {m}")
    return 0 if verdict == PASS else 1


if __name__ == "__main__":
    sys.exit(main())
