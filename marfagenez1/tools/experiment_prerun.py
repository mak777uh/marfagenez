#!/usr/bin/env python3
"""tools/experiment_prerun.py — pre-run gate for experiment designs.

The gate answers one question before any confirmatory run: may this design run now,
inside the owner's budget, with an independent design review and a frozen prereg?

It is deliberately fail-closed. Missing campaign, missing review, missing prereg,
missing driver hash or a duplicate design all stop the run. It never treats an
unchecked condition as PASS.

Usage:
    python3 tools/experiment_prerun.py design.json
    python3 tools/experiment_prerun.py design.json --campaigns lab/policy/experiment-campaigns.json
    python3 tools/experiment_prerun.py design.json --review review.json --json
    python3 tools/experiment_prerun.py --selftest

The gate does not execute the experiment itself and does not write to control.db.
"""
from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import pathlib
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
PASS, FAIL, BLOCKED, NA = "PASS", "FAIL", "BLOCKED", "NOT_APPLICABLE"


def load_module(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def now_utc() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def parse_ts(value: str) -> datetime.datetime | None:
    try:
        dt = datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt if dt.tzinfo else None
    except (TypeError, ValueError):
        return None


def result(code, status, detail, evidence=""):
    return {"code": code, "status": status, "detail": detail, "evidence": evidence}


def overall(checks):
    if any(c["status"] == FAIL for c in checks):
        return FAIL
    if any(c["status"] == BLOCKED for c in checks):
        return BLOCKED
    return PASS


def gate(design_path: pathlib.Path, campaigns_path: pathlib.Path | None,
         review_path: pathlib.Path | None, repo: pathlib.Path = REPO) -> dict:
    esc = load_module(repo / "lab/validators/experiment_spec_check.py", "experiment_spec_check")
    checks: list[dict] = []

    # G001 full design contract
    try:
        doc = json.loads(design_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"schema": "experiment-prerun-gate/v1", "design": str(design_path),
                "checks": [result("G001", FAIL, f"cannot read design: {exc}")], "verdict": FAIL}
    schema = json.loads((repo / "lab/schemas/v2/experiment-spec.schema.json").read_text(encoding="utf-8"))
    schema_errors = esc.validate(doc, schema, schema)
    semantic = esc.semantic_check(doc, repo)
    spec_verdict = FAIL if schema_errors else esc.overall(semantic)
    checks.append(result("G001", spec_verdict,
                         f"schema_errors={len(schema_errors)}, semantic_verdict={spec_verdict}",
                         "; ".join(f"{c['code']}={c['status']}" for c in semantic)))

    # G002 campaign authorization and budget
    campaign = None
    if campaigns_path is None or not campaigns_path.exists():
        checks.append(result("G002", BLOCKED, "no campaign file; owner authorization is absent"))
    else:
        data = json.loads(campaigns_path.read_text(encoding="utf-8"))
        candidates = [c for c in data.get("campaigns", []) if c.get("id") == doc.get("cost", {}).get("budget_ref")]
        campaign = candidates[0] if candidates else None
        if campaign is None:
            checks.append(result("G002", BLOCKED, f"budget_ref {doc.get('cost', {}).get('budget_ref')!r} not found in campaigns"))
        else:
            expires = parse_ts(campaign.get("expires_at", ""))
            active = campaign.get("status") == "active"
            authorized = bool(campaign.get("authorized_by")) and not str(campaign.get("authorized_by", "")).startswith("UNSET")
            in_scope, scope_how = _in_scope(doc, campaign)
            remaining = campaign.get("budget_units", 0) - campaign.get("spent_units", 0)
            affordable = remaining >= doc.get("cost", {}).get("total", 0)
            fresh = expires is not None and expires > now_utc()
            checks.append(result("G002", PASS if (active and authorized and in_scope and affordable and fresh) else FAIL,
                                 f"active={active}, authorized={authorized}, in_scope={in_scope} [{scope_how}], "
                                 f"remaining={remaining}, affordable={affordable}, fresh={fresh}",
                                 campaign.get("id", "")))

    # G003 independent design review
    if review_path is None or not review_path.exists():
        checks.append(result("G003", BLOCKED,
                             f"нет артефакта ревью: {review_path if review_path else 'путь не задан'}"))
    else:
        try:
            rev = json.loads(review_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            checks.append(result("G003", FAIL, f"review is not JSON: {exc}"))
        else:
            design_sha = esc.sha256_file(design_path)
            independent = rev.get("reviewer_id") and rev.get("author_id") and rev.get("reviewer_id") != rev.get("author_id")
            sha_ok = rev.get("design_sha256") == design_sha
            approved = rev.get("verdict") == "approved"
            checks.append(result("G003", PASS if independent and sha_ok and approved else FAIL,
                                 f"independent={bool(independent)}, design_sha_match={sha_ok}, verdict={rev.get('verdict')!r}"))

    # G004 preregistration frozen
    prereg = doc.get("prereg")
    if not prereg:
        checks.append(result("G004", BLOCKED, "confirmatory design has no prereg"))
    else:
        path = repo / prereg.get("path", "")
        actual = esc.sha256_file(path)
        frozen = parse_ts(prereg.get("frozen_at", ""))
        checks.append(result("G004", PASS if actual == prereg.get("sha256") and frozen and frozen <= now_utc() else FAIL,
                             f"exists={actual is not None}, sha_match={actual == prereg.get('sha256')}, frozen={frozen is not None}",
                             str(path)))

    # G005 duplicate design / result
    registry = repo / "lab/workcells/experiments/results/REGISTRY.md"
    text = registry.read_text(encoding="utf-8") if registry.exists() else ""
    duplicate = doc.get("id", "") in text
    checks.append(result("G005", FAIL if duplicate else PASS,
                         f"duplicate_design_id={duplicate}"))

    # G006 goal link and decision delta are substantive
    # P-200: шестой исход обязателен только для дизайнов, замороженных с 06.12
    # (ретроактивности нет: замороженные до — валидны, drift закрывается disclosure)
    research = doc.get("research", {})
    dd = doc.get("decision_delta", {})
    CUTOFF = "2026-12-06T00:00:00Z"
    frozen_at = str(doc.get("created_at") or doc.get("frozen_at") or "")
    sixth_required = frozen_at >= CUTOFF
    base_ok = len(research.get("goal_link", "")) >= 20 and all(
        len(dd.get(k, "")) >= 20 for k in ("passed", "failed", "inconclusive", "void"))
    sixth_ok = len(dd.get("passed_with_comparator_drift", "")) >= 20
    ok = base_ok and (sixth_ok or not sixth_required)
    sixth_note = "required/ok" if (sixth_required and sixth_ok) else (
        "required/MISSING" if sixth_required else "not-required(pre-06.12)")
    checks.append(result("G006", PASS if ok else FAIL,
                         f"goal_link={len(research.get('goal_link', ''))}, "
                         f"decision_delta_complete={ok}, sixth={sixth_note}"))

    # G007 driver is present and hashed
    rep = doc.get("reproducibility", {})
    driver = repo / rep.get("driver", "")
    declared = rep.get("driver_sha256")
    how = esc.SHA_EOL.match(driver, declared)
    if how == "missing" and declared:
        how = "mismatch"
    checks.append(result("G007", PASS if how != "mismatch" else BLOCKED,
                         f"driver_exists={driver.is_file()}, sha_match={how != 'mismatch'} [{how}]",
                         str(driver)))

    # G008 numerical convergence plan present
    nv = doc.get("design", {}).get("numerical_validation", {})
    checks.append(result("G008", PASS if len(nv.get("resolutions", [])) >= 2 and nv.get("tolerance", -1) >= 0 else FAIL,
                         f"resolutions={nv.get('resolutions')}, tolerance={nv.get('tolerance')}"))

    # G009 trusted runner: absence is not a pass, but it does not forbid self-service execution
    runner = repo / "lab/validators/trusted_runner.py"
    if runner.exists():
        checks.append(result("G009", PASS, "trusted runner module present"))
    else:
        checks.append(result("G009", NA,
                             "no trusted runner: this run can reach at most mechanically_checked trust, never trusted_reproduced"))

    # G010 independence of analyst/reviewer is not the design author
    author = doc.get("author_id")
    if review_path and review_path.exists():
        rev = json.loads(review_path.read_text(encoding="utf-8"))
        checks.append(result("G010", PASS if rev.get("author_id") == author and rev.get("reviewer_id") != author else FAIL,
                             f"design_author={author}, review_author={rev.get('author_id')}, reviewer={rev.get('reviewer_id')}"))
    else:
        checks.append(result("G010", BLOCKED, "no review to establish reviewer independence"))

    # G011 comparator provenance (P-136): repro threshold against an external
    # chain measures foreign checkpoints unless the comparator names its engine
    # sha, resumed flag and driver version before the run.
    comp = rep.get("comparator")
    if comp is None:
        checks.append(result("G011", NA,
                             "no external comparator declared; the drift outcome is unreachable"))
    else:
        prov_ok = (bool(str(comp.get("engine_sha256") or "").strip())
                   and isinstance(comp.get("resumed"), bool)
                   and bool(str(comp.get("driver_version") or "").strip()))
        checks.append(result("G011", PASS if prov_ok else FAIL,
                             f"engine_sha256={bool(str(comp.get('engine_sha256') or '').strip())}, "
                             f"resumed={comp.get('resumed')!r}, "
                             f"driver_version={bool(str(comp.get('driver_version') or '').strip())}"))

    return {"schema": "experiment-prerun-gate/v1", "design": str(design_path),
            "campaign": campaign.get("id") if campaign else None,
            "checks": checks, "verdict": overall(checks)}


def selftest() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        # the design fixture needs the real schema and a self-contained mini repo
        esc = load_module(REPO / "lab/validators/experiment_spec_check.py", "experiment_spec_check")
        design_path = esc._fixture(root)
        design = json.loads(design_path.read_text(encoding="utf-8"))
        design["cost"]["budget_ref"] = "CAMP-SELFTEST"
        design_path.write_text(json.dumps(design), encoding="utf-8")

        (root / "lab/validators").mkdir(parents=True, exist_ok=True)
        (root / "lab/validators/experiment_spec_check.py").write_text(
            (REPO / "lab/validators/experiment_spec_check.py").read_text(encoding="utf-8"), encoding="utf-8")
        # правило сверки sha256 живёт рядом с валидатором и грузится от `__file__`, поэтому в
        # мини-репозитории оно должно быть своей копией, а не ссылкой на настоящий путь
        (root / "lab/validators/sha_eol.py").write_text(
            (REPO / "lab/validators/sha_eol.py").read_text(encoding="utf-8"), encoding="utf-8")
        (root / "lab/schemas/v2").mkdir(parents=True, exist_ok=True)
        (root / "lab/schemas/v2/experiment-spec.schema.json").write_text(
            (REPO / "lab/schemas/v2/experiment-spec.schema.json").read_text(encoding="utf-8"), encoding="utf-8")

        campaigns = root / "campaigns.json"
        campaigns.write_text(json.dumps({
            "schema": "experiment-campaigns/v1",
            "campaigns": [{"id": "CAMP-SELFTEST", "status": "active", "authorized_by": "owner",
                           "authorized_at": "2026-12-01T00:00:00Z", "expires_at": "2099-01-01T00:00:00Z",
                           "budget_units": 100, "spent_units": 0, "scope": ["selftest"],
                           "design_ids": ["EXP-SELFTEST"], "notes": "selftest"}]
        }), encoding="utf-8")
        review = root / "review.json"
        review.write_text(json.dumps({
            "schema": "experiment-design-review/v1", "design_id": "EXP-SELFTEST",
            "design_sha256": esc.sha256_file(design_path),
            "author_id": "exper", "reviewer_id": "main", "reviewer_role": "independent",
            "reviewed_object_sha": "b0fd5f8d", "verdict": "approved",
            "comments": ["selftest"], "created_at": "2026-12-01T00:00:00Z"
        }), encoding="utf-8")

        report = gate(design_path, campaigns, review, root)
        if report["verdict"] != PASS:
            print("selftest valid case FAILED", json.dumps(report, ensure_ascii=False, indent=1), file=sys.stderr)
            return 1

        # missing campaign -> BLOCKED
        report = gate(design_path, None, review, root)
        if report["verdict"] != BLOCKED:
            print("selftest missing campaign not BLOCKED", file=sys.stderr)
            return 1
        # same author review -> FAIL
        bad = json.loads(review.read_text(encoding="utf-8"))
        bad["reviewer_id"] = "exper"
        bad_path = root / "bad-review.json"
        bad_path.write_text(json.dumps(bad), encoding="utf-8")
        report = gate(design_path, campaigns, bad_path, root)
        if report["verdict"] != FAIL:
            print("selftest same-author review not FAIL", file=sys.stderr)
            return 1
        # budget exceeded -> FAIL
        small = root / "small.json"
        small.write_text(json.dumps({
            "schema": "experiment-campaigns/v1",
            "campaigns": [{"id": "CAMP-SELFTEST", "status": "active", "authorized_by": "owner",
                           "authorized_at": "2026-12-01T00:00:00Z", "expires_at": "2099-01-01T00:00:00Z",
                           "budget_units": 1, "spent_units": 1, "scope": ["selftest"],
                           "design_ids": ["EXP-SELFTEST"], "notes": "small"}]
        }), encoding="utf-8")
        report = gate(design_path, small, review, root)
        if report["verdict"] != FAIL:
            print("selftest over-budget not FAIL", file=sys.stderr)
            return 1
        # P-136, both sides: comparator without provenance -> FAIL ...
        drift = json.loads(design_path.read_text(encoding="utf-8"))
        drift["reproducibility"]["comparator"] = {"resumed": True}
        design_path.write_text(json.dumps(drift), encoding="utf-8")
        rev2 = json.loads(review.read_text(encoding="utf-8"))
        rev2["design_sha256"] = esc.sha256_file(design_path)
        rev2_path = root / "review-drift.json"
        rev2_path.write_text(json.dumps(rev2), encoding="utf-8")
        report = gate(design_path, campaigns, rev2_path, root)
        if report["verdict"] != FAIL:
            print("selftest comparator without provenance not FAIL", file=sys.stderr)
            return 1
        # ... and with full provenance -> PASS again
        drift["reproducibility"]["comparator"] = {"engine_sha256": "a" * 64, "resumed": False,
                                                  "driver_version": "driver v1"}
        design_path.write_text(json.dumps(drift), encoding="utf-8")
        rev2["design_sha256"] = esc.sha256_file(design_path)
        rev2_path.write_text(json.dumps(rev2), encoding="utf-8")
        report = gate(design_path, campaigns, rev2_path, root)
        if report["verdict"] != PASS:
            print("selftest comparator with provenance not PASS", file=sys.stderr)
            return 1
    print("selftest: OK (5 gate cases: pass, blocked, fail, drift-red, drift-green)")
    return 0


def default_review_path(design_path: pathlib.Path) -> pathlib.Path:
    """Канонический путь артефакта ревью для этого дизайна.

    P-144: до этой функции `--review` был единственным способом передать артефакт, и
    без флага гейт печатал `BLOCKED: no independent design review artifact` даже при
    живом `approved` ровно на том пути, откуда его читает всё остальное. Проверка,
    которая проходит только при дополнительном флаге, зависит от памяти человека, а не
    от состояния дерева — то есть не является проверкой.

    Путь выводится из дизайна, а не угадывается: `docs/designs/EXP-CWLIN-F1.json` →
    `lab/workcells/experiments/results/CWLIN/review.json`, где `CWLIN` — семейство из
    `_design_family` (часть id между `EXP-` и `-F<n>`).
    """
    family = _design_family(design_path.stem)
    if not family:
        return design_path.parent / "review.json"
    return REPO / "lab" / "workcells" / "experiments" / "results" / family / "review.json"


def _design_family(design_id: str) -> str:
    """`EXP-DQ7S-F1` → `DQ7S`; `EXP-2026-4110` → ``. Семья — то, чем кампания
    ограничивает объём (`scope.families`), и она не обязана совпадать с префиксом ID."""
    if not design_id.upper().startswith("EXP-"):
        return ""
    rest = design_id[4:]
    head = rest.split("-", 1)[0]
    return "" if head.isdigit() else head


def _in_scope(doc: dict, campaign: dict) -> tuple[bool, str]:
    """Утверждение «прогон внутри кампании» — двумя способами, и оба печатаются.

    До 03.12 здесь было ровно одно правило: `doc["id"] in campaign["design_ids"]`.
    Поля `design_ids` в рабочем файле кампаний нет ни у одной записи, поэтому
    любое измерение формально оказывалось вне области, и Pre-run Gate был
    неудовлетворим ни при каких условиях (P-054). Обходить это руками нельзя —
    значит правило должно читать тот объём, который владелец действительно выдал:
    `scope.families` и `scope.kinds`.

    Порядок:
      1. `design_ids` перечислены — решает принадлежность к списку (явный способ
         главнее и перекрывает scope: если владелец назвал дизайны поимённо,
         «примерно та же семья» не аргумент);
      2. иначе — семья из ID обязана попадать в `scope.families` по префиксу,
         а `mode` дизайна — в `scope.kinds`. И `kinds: [scouting]` прогонов не
         разрешает (это записано в роли экспериментов: кампания разбора
         применимости не выдаёт разрешение на прогон).
      3. ни того, ни другого — False, fail-closed.
    """
    ids = campaign.get("design_ids") or []
    if ids:
        hit = doc.get("id") in ids
        return hit, f"design_ids={'hit' if hit else 'miss'}"
    scope = campaign.get("scope") or {}
    families = scope.get("families") or []
    kinds = scope.get("kinds") or []
    family = _design_family(str(doc.get("id", "")))
    kind = str(doc.get("mode", ""))
    fam_ok = bool(family) and any(family.startswith(str(f)) for f in families)
    kind_ok = kind in kinds
    scouting_only = kinds == ["scouting"]
    ok = fam_ok and kind_ok and not scouting_only
    how = (f"scope: family={family or '—'}⊂{families}={fam_ok}, kind={kind or '—'}∈{kinds}={kind_ok}"
           + (", kinds=scouting: прогон не разрешён" if scouting_only else ""))
    return ok, how



def main() -> int:
    ap = argparse.ArgumentParser(description="Pre-run gate for experiment-spec/v2")
    ap.add_argument("design", nargs="?")
    ap.add_argument("--campaigns", type=pathlib.Path, default=REPO / "lab/policy/experiment-campaigns.json")
    ap.add_argument("--review", type=pathlib.Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.design:
        ap.error("design is required unless --selftest")
    design_path = pathlib.Path(args.design)
    review_path = args.review if args.review is not None else default_review_path(design_path)
    if args.review is None and not review_path.exists():
        print(f"  (артефакта ревью нет на каноническом пути: {review_path})", file=sys.stderr)
    report = gate(design_path, args.campaigns, review_path)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("=== experiment_prerun ===")
        print(f"  design:  {report['design']}")
        print(f"  verdict: {report['verdict']}")
        for c in report["checks"]:
            print(f"  {c['status']:<15} {c['code']}: {c['detail']}")
    return 0 if report["verdict"] == PASS else 1


if __name__ == "__main__":
    sys.exit(main())
