#!/usr/bin/env python3
"""tools/experiment_passport.py — build an Experiment Passport from a bundle.

A passport is not a claim of trust. It is a content-addressed record of what exists:
task/commit (when known), driver, environment, parameters, seeds, prereg, raw data,
analysis, controls, deviations, review and reproduction. The trust level is computed
from evidence, never assigned by the author.

Trust ladder (only upward with evidence):
    self_reported          bundle exists, but required evidence is missing
    mechanically_checked   prereg + finding + raw + analysis + driver hashes all match
    independently_reproduced  a second agent rebuilt and raw hashes match
    trusted_reproduced     a trusted runner attestation exists (not available today)

Usage:
    python3 tools/experiment_passport.py lab/workcells/experiments/results/DQ7N
    python3 tools/experiment_passport.py results/DQ7N --design design.json --json
    python3 tools/experiment_passport.py results/DQ7N --write
    python3 tools/experiment_passport.py --selftest

Read-only unless --write. Writes only to lab/state/experiment-passports/.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
PASSPORT_DIR = REPO / "lab/state/experiment-passports"


def load_module(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256(path: pathlib.Path) -> str | None:
    try:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def artifact(path: pathlib.Path | None, root: pathlib.Path) -> dict | None:
    if path is None:
        return None
    try:
        rel = str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        rel = str(path)
    return {"path": rel, "sha256": sha256(path), "exists": path.is_file(), "bytes": path.stat().st_size if path.is_file() else 0}


def pick(bundle: pathlib.Path, patterns: list[str]) -> pathlib.Path | None:
    files = [p for p in bundle.iterdir() if p.is_file()] if bundle.is_dir() else []
    for pattern in patterns:
        rx = re.compile(pattern, re.IGNORECASE)
        for path in sorted(files):
            if rx.search(path.name):
                return path
    return None


def pick_all(bundle: pathlib.Path, patterns: list[str]) -> list[pathlib.Path]:
    files = [p for p in bundle.iterdir() if p.is_file()] if bundle.is_dir() else []
    seen: list[pathlib.Path] = []
    for path in sorted(files):
        if any(re.search(p, path.name, re.IGNORECASE) for p in patterns):
            seen.append(path)
    return seen


def parse_json(path: pathlib.Path | None) -> dict:
    if path is None or not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def parse_finding(path: pathlib.Path | None) -> tuple[str, list[str]]:
    if path is None or not path.is_file():
        return "unknown", []
    text = path.read_text(encoding="utf-8", errors="replace")
    outcome = "unknown"
    m = re.search(r"scientific_outcome\s*[:=]\s*[`]?([a-z_]+)", text, re.IGNORECASE)
    if m:
        outcome = m.group(1).lower()
    limitations: list[str] = []
    lines = text.splitlines()
    in_lim = False
    for line in lines:
        if re.match(r"^\s*#{1,6}\s+.*(ограничен|limitation)", line, re.IGNORECASE):
            in_lim = True
            continue
        if in_lim and re.match(r"^\s*#{1,6}\s+", line):
            break
        if in_lim:
            item = re.sub(r"^\s*[-*]\s*", "", line).strip()
            if item:
                limitations.append(item)
    return outcome, limitations


def manifest_hash(entries: list[dict]) -> str:
    h = hashlib.sha256()
    for e in sorted(entries, key=lambda x: x.get("path", "")):
        h.update(f"{e.get('path')}:{e.get('sha256')}\n".encode())
    return h.hexdigest()


def build(bundle: pathlib.Path, repo: pathlib.Path = REPO, design_path: pathlib.Path | None = None,
          prereg_path: pathlib.Path | None = None, review_path: pathlib.Path | None = None,
          author_id: str | None = None) -> dict:
    esc = load_module(repo / "lab/validators/experiment_spec_check.py", "experiment_spec_check")
    # Дизайн ищется по соглашению имени бандла, если путь не задан: без него автор известен только
    # как литерал по умолчанию, проверка независимости воспроизведения вырождается в тождество
    # (P-154, замер 05.12.2026: дизайн `exper-2`, `reproduced_by: exper-2`, а паспорт — «независимо»).
    if design_path is None:
        guess = repo / "docs/designs" / ("EXP-" + bundle.name + "-F1.json")
        if guess.is_file():
            design_path = guess
    design = parse_json(design_path)
    # АВТОР БЕРЁТСЯ ИЗ ДИЗАЙНА, А НЕ ИЗ УМОЛЧАНИЯ CLI.
    #
    # Найдено 05.12.2026 на живых данных: дизайн `EXP-DQ7V-F1.json` объявляет `author_id: exper-2`,
    # а `reproduction.json` — `reproduced_by: exper-2`, то есть тот же агент воспроизвёл свой же
    # прогон. Паспорт всё равно ставил `independently_reproduced`, потому что по умолчанию
    # `author_id` был литералом "exper", и правило `reproduced_by != author_id` выполнялось
    # тождественно. Это fail-open ровно в том месте, которое отвечает за независимость: поле
    # автора бралось не из документа, а из значения по умолчанию. Теперь умолчание — «взять из
    # дизайна», а CLI-флаг остаётся для случаев, когда дизайна нет.
    declared_author = design.get("author_id") if isinstance(design, dict) else None
    author_id = author_id or (declared_author if isinstance(declared_author, str) and declared_author else "exper")
    prereg = prereg_path or pick(bundle, [r"^PREREG", r"^prereg"])
    finding = pick(bundle, [r"^FINDING", r"^finding"])
    deviations = pick_all(bundle, [r"^DEVIATIONS", r"^DEVIATION"])
    raw = pick_all(bundle, [r"confirmatory.*\.csv$", r"^raw.*\.csv$", r"\.csv$"])
    analysis = pick_all(bundle, [r"^analy[sz]e.*\.py$", r"^analysis.*\.json$", r"^theory.*\.py$"])
    driver = pick(bundle, [r"\.rs$"])
    binary = pick(bundle, [r"\.bin$", r"^target/"])
    controls_doc = parse_json(pick(bundle, [r"^controls\.json$"]))
    review_doc = parse_json(review_path or pick(bundle, [r"^review.*\.json$"]))
    reproduction_doc = parse_json(pick(bundle, [r"^reproduction.*\.json$"]))
    trusted_doc = parse_json(pick(bundle, [r"^trusted.*attestation.*\.json$", r"^attestation.*\.json$"]))
    outcome, limitations = parse_finding(finding)

    arts = {
        "prereg": artifact(prereg, bundle),
        "finding": artifact(finding, bundle),
        "deviations": [artifact(p, bundle) for p in deviations],
        "raw": [artifact(p, bundle) for p in raw],
        "analysis": [artifact(p, bundle) for p in analysis],
    }
    notes: list[str] = []
    for key in ("prereg", "finding"):
        if arts[key] is None:
            notes.append(f"missing {key}")
    if not arts["raw"]:
        notes.append("missing raw data")
    if not arts["analysis"]:
        notes.append("missing analysis artifact")
    if driver is None:
        notes.append("missing driver")

    prereg_sha_ok = False
    if prereg and prereg.is_file():
        actual = sha256(prereg)
        declared = (design.get("prereg") or {}).get("sha256")
        prereg_sha_ok = actual is not None and actual == declared
        if not prereg_sha_ok:
            notes.append("prereg sha does not match design/prereg declaration")

    mechanical = bool(arts["prereg"] and arts["finding"] and arts["raw"] and arts["analysis"]
                      and driver and prereg_sha_ok)
    independent = bool(reproduction_doc.get("independent_build") and reproduction_doc.get("hashes_match")
                       and reproduction_doc.get("reproduced_by") and reproduction_doc.get("reproduced_by") != author_id)
    trusted = bool(trusted_doc.get("attested") and trusted_doc.get("runner_id")
                   and trusted_doc.get("gate_script_sha256") and trusted_doc.get("sandbox_image_digest"))
    if trusted and independent:
        trust = "trusted_reproduced"
    elif independent:
        trust = "independently_reproduced"
    elif mechanical:
        trust = "mechanically_checked"
    else:
        trust = "self_reported"

    controls = {}
    for name in ("fires", "silent", "specific", "sham"):
        entry = controls_doc.get(name) if isinstance(controls_doc, dict) else None
        if isinstance(entry, dict):
            controls[name] = {"status": entry.get("status", "unknown"), "evidence": str(entry.get("evidence", ""))}
        else:
            controls[name] = {"status": "unknown", "evidence": "no controls.json in bundle"}
    reviewer_id = review_doc.get("reviewer_id")
    review_author = review_doc.get("author_id", author_id)
    independent_review = bool(reviewer_id and review_author and reviewer_id != review_author)

    experiment_id = design.get("id") or bundle.name
    safe_id = re.sub(r"[^A-Za-z0-9._-]+", "-", str(experiment_id)).upper()
    passport = {
        "schema": "experiment-passport/v1",
        "id": f"PASS-{safe_id}"[:128],
        "experiment_id": str(experiment_id),
        "created_at": now_iso(),
        "author_id": author_id,
        "base_commit": design.get("base_commit"),
        "bundle_path": str(bundle),
        "task": {"task_id": None, "task_version": None, "task_version_sha256": None},
        "model": {
            "driver_path": str(driver.relative_to(bundle)) if driver else None,
            "driver_sha256": sha256(driver) if driver else None,
            "binary_path": str(binary.relative_to(bundle)) if binary else None,
            "binary_sha256": sha256(binary) if binary else None,
            "model_version": None,
        },
        "environment": {
            "toolchain": (design.get("reproducibility") or {}).get("toolchain", {}),
            "sandbox_image_digest": None,
            "network_profile": None,
            "host": None,
        },
        "parameters": (design.get("design") or {}).get("parameters", {}),
        "seeds": (design.get("design") or {}).get("seeds", []),
        "artifacts": arts,
        "controls": controls,
        "reproduction": {
            "deterministic_replay": bool(reproduction_doc.get("deterministic_replay")),
            "independent_build": bool(reproduction_doc.get("independent_build")),
            "reproduced_by": reproduction_doc.get("reproduced_by"),
            "reproduced_at": reproduction_doc.get("reproduced_at"),
            "hashes_match": reproduction_doc.get("hashes_match"),
            "trusted_runner": {
                "attested": bool(trusted_doc.get("attested")),
                "runner_id": trusted_doc.get("runner_id"),
                "gate_script_sha256": trusted_doc.get("gate_script_sha256"),
                "sandbox_image_digest": trusted_doc.get("sandbox_image_digest"),
            },
        },
        "review": {
            "reviewer_id": reviewer_id,
            "reviewer_role": review_doc.get("reviewer_role"),
            "author_id": review_author,
            "independent": independent_review,
            "reviewed_object_sha": review_doc.get("reviewed_object_sha"),
            "verdict": review_doc.get("verdict"),
        },
        "trust_level": trust,
        "scientific_outcome": outcome,
        "limitations": limitations,
        "integration": {"kg_nodes": [], "formula_updates": [], "lean_candidates": [], "next_experiments": []},
        "provenance": {
            "generated_by": "tools/experiment_passport.py",
            "generated_at": now_iso(),
            "source_hashes": {e["path"]: e["sha256"] for e in [x for x in [arts["prereg"], arts["finding"]] if x] + arts["raw"] + arts["analysis"]},
            "notes": notes,
        },
    }
    # integration: which KG nodes mention this experiment id
    kg = repo / "kg/nodes.jsonl"
    if kg.exists():
        hits = []
        for line in kg.read_text(encoding="utf-8").splitlines():
            if experiment_id in line:
                try:
                    hits.append(json.loads(line).get("id"))
                except ValueError:
                    # молчаливо: битая строка чужого манифеста — читаем только id, не наш контракт
                    continue
        passport["integration"]["kg_nodes"] = [h for h in hits if h]
    passport["provenance"]["source_hashes"]["__manifest__"] = manifest_hash(
        [x for x in [arts["prereg"], arts["finding"]] if x] + arts["raw"] + arts["analysis"])
    return passport


def validate_passport(passport: dict, repo: pathlib.Path = REPO) -> list[tuple[str, str]]:
    esc = load_module(repo / "lab/validators/experiment_spec_check.py", "experiment_spec_check")
    schema = json.loads((repo / "lab/schemas/v2/experiment-passport.schema.json").read_text(encoding="utf-8"))
    return esc.validate(passport, schema, schema)


def selftest() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td) / "repo"
        bundle = root / "results/DQ-SELFTEST"
        bundle.mkdir(parents=True)
        (root / "kg").mkdir(parents=True)
        (root / "kg/nodes.jsonl").write_text('{"id":"F-001"}\n', encoding="utf-8")
        (root / "laws/Medium").mkdir(parents=True)
        (root / "laws/Medium/Toy.lean").write_text("namespace Medium\ntheorem toy : True := by trivial\nend Medium\n", encoding="utf-8")
        (root / "lab/validators").mkdir(parents=True, exist_ok=True)
        # reuse the real checker module
        (root / "lab/validators/experiment_spec_check.py").write_text((REPO / "lab/validators/experiment_spec_check.py").read_text(encoding="utf-8"), encoding="utf-8")
        (root / "lab/schemas/v2").mkdir(parents=True)
        (root / "lab/schemas/v2/experiment-passport.schema.json").write_text((REPO / "lab/schemas/v2/experiment-passport.schema.json").read_text(encoding="utf-8"), encoding="utf-8")
        (root / "lab/schemas/v2/experiment-spec.schema.json").write_text((REPO / "lab/schemas/v2/experiment-spec.schema.json").read_text(encoding="utf-8"), encoding="utf-8")

        prereg = bundle / "PREREG-DQ-SELFTEST.json"
        prereg.write_text(json.dumps({"frozen": True}), encoding="utf-8")
        design = root / "design.json"
        design.write_text(json.dumps({"id": "DQ-SELFTEST", "base_commit": "b0fd5f8d",
                                      "prereg": {"sha256": sha256(prereg)},
                                      "reproducibility": {"toolchain": {"rust": "1.90"}},
                                      "design": {"parameters": {"d0": 0.01}, "seeds": [1, 2]}}), encoding="utf-8")
        (bundle / "FINDING-DQ-SELFTEST.md").write_text("scientific_outcome: passed\n\n## Ограничения\n- model only\n", encoding="utf-8")
        (bundle / "confirmatory.csv").write_text("seed,value\n1,1\n", encoding="utf-8")
        (bundle / "analyze.py").write_text("print(1)\n", encoding="utf-8")
        (bundle / "driver.rs").write_text("fn main() {}\n", encoding="utf-8")
        (bundle / "controls.json").write_text(json.dumps({"fires": {"status": "pass", "evidence": "x"},
                                                           "silent": {"status": "pass", "evidence": "x"},
                                                           "specific": {"status": "pass", "evidence": "x"},
                                                           "sham": {"status": "pass", "evidence": "x"}}), encoding="utf-8")

        p = build(bundle, root, design, prereg, author_id="exper")
        if p["trust_level"] != "mechanically_checked":
            print("selftest expected mechanically_checked, got", p["trust_level"], p["provenance"]["notes"], file=sys.stderr)
            return 1
        errors = validate_passport(p, root)
        if errors:
            print("selftest schema errors", errors, file=sys.stderr)
            return 1

        (bundle / "reproduction.json").write_text(json.dumps({"independent_build": True, "hashes_match": True,
                                                               "reproduced_by": "main", "deterministic_replay": True}), encoding="utf-8")
        p = build(bundle, root, design, prereg, author_id="exper")
        if p["trust_level"] != "independently_reproduced":
            print("selftest expected independently_reproduced, got", p["trust_level"], file=sys.stderr)
            return 1

        (bundle / "trusted_runner_attestation.json").write_text(json.dumps({"attested": True, "runner_id": "runner-1",
                                                                             "gate_script_sha256": "a" * 64,
                                                                             "sandbox_image_digest": "sha256:abc"}), encoding="utf-8")
        p = build(bundle, root, design, prereg, author_id="exper")
        if p["trust_level"] != "trusted_reproduced":
            print("selftest expected trusted_reproduced, got", p["trust_level"], file=sys.stderr)
            return 1

        # self-review must not create independence
        # ОБЕ СТОРОНЫ ДЛЯ НЕЗАВИСИМОСТИ: тот же агент не даёт ступени, другой — даёт.
        repro = bundle / "reproduction.json"
        repro.write_text(json.dumps({"independent_build": True, "hashes_match": True,
                                     "reproduced_by": "exper", "deterministic_replay": True}), encoding="utf-8")
        p_same = build(bundle, root, design, prereg, author_id="exper")
        assert p_same["trust_level"] != "independently_reproduced", p_same["trust_level"]
        repro.write_text(json.dumps({"independent_build": True, "hashes_match": True,
                                     "reproduced_by": "someone-else", "deterministic_replay": True}), encoding="utf-8")
        p_other = build(bundle, root, design, prereg, author_id="exper")
        assert p_other["trust_level"] in ("independently_reproduced", "trusted_reproduced"), p_other["trust_level"]

        (bundle / "review.json").write_text(json.dumps({"reviewer_id": "exper", "author_id": "exper", "verdict": "approved"}), encoding="utf-8")
        p = build(bundle, root, design, prereg, author_id="exper")
        if p["review"]["independent"]:
            print("selftest self-review marked independent", file=sys.stderr)
            return 1
    print("selftest: OK (trust ladder + schema + self-review)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Build an Experiment Passport")
    ap.add_argument("bundle", nargs="?")
    ap.add_argument("--design", type=pathlib.Path)
    ap.add_argument("--prereg", type=pathlib.Path)
    ap.add_argument("--review", type=pathlib.Path)
    ap.add_argument("--author", default=None)
    # Умолчание --author убрано намеренно: литерал "exper" перебивал автора из дизайна и делал проверку
    # независимости воспроизведения тождественно истинной (P-154).
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.bundle:
        ap.error("bundle is required unless --selftest")
    bundle = pathlib.Path(args.bundle)
    passport = build(bundle, REPO, args.design, args.prereg, args.review, args.author)
    errors = validate_passport(passport)
    if errors:
        print("passport schema errors:", errors[:5], file=sys.stderr)
    if args.write:
        PASSPORT_DIR.mkdir(parents=True, exist_ok=True)
        out = PASSPORT_DIR / f"{passport['id']}.json"
        out.write_text(json.dumps(passport, ensure_ascii=False, indent=2), encoding="utf-8")
        if not args.json:
            print(f"written: {out}")
    if args.json or not args.write:
        print(json.dumps(passport, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
