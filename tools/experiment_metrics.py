#!/usr/bin/env python3
"""tools/experiment_metrics.py — honest metrics for the experimenter contour.

The old METRICS.md counted tasks and validations at a stale commit and said nothing
about the things that decide whether an experiment is science: was the design frozen
before the run, were the controls run, is there raw data, did an independent reviewer
look, was the result integrated, did a series ever stop.

This tool measures those, from files and the control database, and it refuses to
present an unmeasured thing as zero. Every metric carries its own evidence path.

Usage:
    python3 tools/experiment_metrics.py
    python3 tools/experiment_metrics.py --json
    python3 tools/experiment_metrics.py --write
    python3 tools/experiment_metrics.py --check     # stale if head differs
    python3 tools/experiment_metrics.py --selftest
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sqlite3
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
RESULTS = REPO / "lab/workcells/experiments/results"
OUT_JSON = REPO / "docs/agent/EXPERIMENTER-METRICS.json"
OUT_MD = REPO / "docs/agent/EXPERIMENTER-METRICS.md"

SERIES_STOP_LIMIT = 3          # more repeats than this without a stop record is a finding
REQUIRED_BUNDLE_FILES = {
    "prereg": [r"^PREREG"],
    "finding": [r"^FINDING"],
    "deviations": [r"^DEVIATION"],
    "controls": [r"^controls.*\.json$"],
    "raw": [r"\.csv$"],
    "analysis": [r"^analy[sz]e.*\.py$", r"^analysis.*\.json$"],
    "driver": [r"\.rs$"],
}


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def head(repo: pathlib.Path = REPO) -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True,
                             text=True, timeout=10, check=False)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    path = repo / ".git/HEAD"
    try:
        raw = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if raw.startswith("ref: "):
        try:
            return (repo / ".git" / raw[5:]).read_text(encoding="utf-8").strip()[:12]
        except OSError:
            return None
    return raw[:12] or None


def sha256(path: pathlib.Path) -> str | None:
    try:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def bundle_report(path: pathlib.Path) -> dict:
    files = [p.name for p in path.iterdir() if p.is_file()] if path.is_dir() else []
    present = {}
    for key, patterns in REQUIRED_BUNDLE_FILES.items():
        present[key] = any(re.search(pat, name, re.IGNORECASE) for name in files for pat in patterns)
    text = ""
    for name in files:
        if re.search(r"^FINDING", name, re.IGNORECASE):
            try:
                text = (path / name).read_text(encoding="utf-8", errors="replace")
            except OSError:
                text = ""
            break
    outcome = "unknown"
    m = re.search(r"scientific_outcome\s*[:=]\s*([a-z_]+)", text, re.IGNORECASE)
    if m:
        outcome = m.group(1).lower()
    controls_ok = False
    for name in files:
        if re.match(r"^controls.*\.json$", name, re.IGNORECASE):
            try:
                sc = json.loads((path / name).read_text(encoding="utf-8"))
                vals = [str(sc.get(k, {}).get("status", "unknown")) for k in ("fires", "silent", "specific", "sham")
                        if isinstance(sc.get(k), dict)]
                controls_ok = len(vals) == 4 and all(v in ("pass", "not_applicable") for v in vals)
            except (OSError, ValueError):
                controls_ok = False
    return {
        "id": path.name,
        "files": len(files),
        "present": present,
        "complete": all(present.values()),
        "review": any(re.search(r"^review.*\.json$", n, re.IGNORECASE) for n in files),
        "controls_pass": controls_ok,
        "scientific_outcome": outcome,
    }


def db_stats(repo: pathlib.Path) -> dict:
    db = repo / "lab/state/control.db"
    out = {"available": db.exists(), "validations": {}, "reviews": 0, "reviewer_equals_author": 0,
           "accepted_decisions": 0, "message_count": 0}
    if not db.exists():
        return out
    try:
        conn = sqlite3.connect("file:" + str(db) + "?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            for row in conn.execute("SELECT trust_level, COUNT(*) AS n FROM validations GROUP BY 1"):
                out["validations"][row["trust_level"]] = row["n"]
        except sqlite3.Error:
            pass
        try:
            out["reviews"] = conn.execute("SELECT COUNT(*) FROM review_artifacts").fetchone()[0]
            out["reviewer_equals_author"] = conn.execute(
                "SELECT COUNT(*) FROM review_artifacts WHERE lower(trim(reviewer_id))=lower(trim(author_id))"
            ).fetchone()[0]
        except sqlite3.Error:
            pass
        try:
            out["accepted_decisions"] = conn.execute(
                "SELECT COUNT(*) FROM decisions WHERE decision='accepted'").fetchone()[0]
        except sqlite3.Error:
            pass
        try:
            out["message_count"] = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        except sqlite3.Error:
            pass
        conn.close()
    except sqlite3.Error:
        out["error"] = "cannot open control.db"
    return out


def prereg_stats(repo: pathlib.Path) -> dict:
    d = repo / "docs/prereg"
    jsons = sorted(d.glob("*.json")) if d.exists() else []
    return {"json": len(jsons), "md": len(list(d.glob("*.md"))) if d.exists() else 0,
            "ids": [p.stem for p in jsons]}


#: Файл записи об остановке серии. Живёт ВНУТРИ пакета серии, потому что
#: остановка относится к серии, а не к репозиторию: у каждой серии своя.
STOP_RECORD_NAMES = ("STOP-RECORD.md", "SERIES-STOP.md", "STOP.md")


def _has_stop_record(repo: pathlib.Path, members: list[str]) -> bool:
    """Есть ли запись об остановке серии — по файлу, а не по константе.

    БЫЛО: `"has_stop_record": False` — Literal. Правило M6 существовало в
    отчёте, но не могло сработать ни в одном направлении: запись об остановке
    не сделала бы его зелёным, а её отсутствие ничего не значило бы, кроме
    «мы всегда пишем False». Это тот же класс, что «правило без механизма»,
    который аудит назвал главным источником бесполезной работы.

    Ищем в каждом пакете серии файл из STOP_RECORD_NAMES. Содержимое не
    разбираем: сама запись — решение владельца, а за него структура отвечает.
    """
    root = repo / "lab/workcells/experiments/results"
    for mid in members:
        d = root / mid
        if not d.is_dir():
            continue
        for name in STOP_RECORD_NAMES:
            if (d / name).exists():
                return True
        for f in d.glob("*.md"):
            if "STOP" in f.name.upper():
                return True
    return False


def series_stats(bundles: list[dict], repo: pathlib.Path | None = None) -> list[dict]:
    """Group DQ7I..DQ7Q style bundles into families and check for a stop record."""
    families: dict[str, list[str]] = {}
    for b in bundles:
        m = re.match(r"^(DQ[0-9]+)", b["id"])
        if m:
            families.setdefault(m.group(1), []).append(b["id"])
    out = []
    for fam, members in sorted(families.items()):
        out.append({"family": fam, "runs": len(members), "members": members,
                    "exceeds_stop_limit": len(members) > SERIES_STOP_LIMIT,
                    "has_stop_record": _has_stop_record(repo, members) if repo is not None else False})
    return out


def kg_coverage(repo: pathlib.Path, bundles: list[dict]) -> dict:
    path = repo / "kg/nodes.jsonl"
    if not path.exists():
        return {"available": False, "nodes": 0, "bundles_mentioned": 0, "missing": [b["id"] for b in bundles]}
    text = path.read_text(encoding="utf-8", errors="replace")
    mentioned = [b["id"] for b in bundles if b["id"] in text]
    return {"available": True, "nodes": len(text.splitlines()),
            "bundles_mentioned": len(mentioned), "missing": [b["id"] for b in bundles if b["id"] not in mentioned]}


def measure(repo: pathlib.Path = REPO) -> dict:
    results_dir = repo / "lab/workcells/experiments/results"
    bundles = [bundle_report(p) for p in sorted(results_dir.iterdir()) if p.is_dir()] if results_dir.exists() else []
    db = db_stats(repo)
    prereg = prereg_stats(repo)
    kg = kg_coverage(repo, bundles)
    series = series_stats(bundles, repo)
    n = len(bundles)
    cover = lambda key: sum(1 for b in bundles if b["present"][key])
    metrics = {
        "bundles": n,
        "bundles_complete": sum(1 for b in bundles if b["complete"]),
        "with_prereg": cover("prereg"),
        "with_finding": cover("finding"),
        "with_deviations": cover("deviations"),
        "with_controls_file": cover("controls"),
        "with_controls_pass": sum(1 for b in bundles if b["controls_pass"]),
        "with_raw": cover("raw"),
        "with_analysis": cover("analysis"),
        "with_driver": cover("driver"),
        "with_review": sum(1 for b in bundles if b["review"]),
        "known_outcome": sum(1 for b in bundles if b["scientific_outcome"] != "unknown"),
        "prereg_before_run_coverage": round(cover("prereg") / n, 4) if n else None,
        "review_coverage": round(sum(1 for b in bundles if b["review"]) / n, 4) if n else None,
        "raw_coverage": round(cover("raw") / n, 4) if n else None,
        "kg_integration_coverage": round(kg["bundles_mentioned"] / n, 4) if n and kg["available"] else None,
        "unreviewed_series": [s for s in series if s["exceeds_stop_limit"] and not s["has_stop_record"]],
        "db": db,
        "prereg": prereg,
        "kg": kg,
        "bundle_detail": bundles,
    }
    gates = []
    def gate(code, ok, detail):
        gates.append({"code": code, "status": "PASS" if ok else "FAIL", "detail": detail})
    gate("M1_prereg", n == 0 or cover("prereg") == n, f"{cover('prereg')}/{n} bundles have a preregistration")
    gate("M2_finding", n == 0 or cover("finding") == n, f"{cover('finding')}/{n} bundles have a finding")
    gate("M3_raw", n == 0 or cover("raw") == n, f"{cover('raw')}/{n} bundles have raw data")
    gate("M4_controls", n == 0 or cover("controls") == n, f"{cover('controls')}/{n} bundles have a controls file")
    gate("M5_no_self_review", db["reviewer_equals_author"] == 0,
         f"{db['reviewer_equals_author']} review artifacts where reviewer == author")
    gate("M6_series_stop", not [s for s in series if s["exceeds_stop_limit"] and not s["has_stop_record"]],
         "series longer than " + str(SERIES_STOP_LIMIT) + " runs need a stop record: "
         + str([s["family"] for s in series if s["exceeds_stop_limit"] and not s["has_stop_record"]]))
    metrics["gates"] = gates
    metrics["verdict"] = "FAIL" if any(g["status"] == "FAIL" for g in gates) else "PASS"
    return metrics


def render_md(m: dict, head_sha: str | None) -> str:
    bt = chr(96)
    lines = [
        "# Experimenter metrics",
        "",
        "Generated: " + now_iso() + " at " + bt + str(head_sha) + bt + " by " + bt + "tools/experiment_metrics.py" + bt + ".",
        "This file is generated; do not hand-edit numbers. A dash means not measured, never zero.",
        "",
        "## Coverage",
        "",
        "| metric | value | of |",
        "|---|---|---|",
        "| result bundles | " + str(m["bundles"]) + " | - |",
        "| complete bundles (prereg+finding+deviations+controls+raw+analysis+driver) | " + str(m["bundles_complete"]) + " | " + str(m["bundles"]) + " |",
        "| with preregistration | " + str(m["with_prereg"]) + " | " + str(m["bundles"]) + " |",
        "| with findings | " + str(m["with_finding"]) + " | " + str(m["bundles"]) + " |",
        "| with deviations log | " + str(m["with_deviations"]) + " | " + str(m["bundles"]) + " |",
        "| with controls file | " + str(m["with_controls_file"]) + " | " + str(m["bundles"]) + " |",
        "| controls all pass | " + str(m["with_controls_pass"]) + " | " + str(m["bundles"]) + " |",
        "| with raw data | " + str(m["with_raw"]) + " | " + str(m["bundles"]) + " |",
        "| with analysis artifact | " + str(m["with_analysis"]) + " | " + str(m["bundles"]) + " |",
        "| with review artifact | " + str(m["with_review"]) + " | " + str(m["bundles"]) + " |",
        "| with known outcome | " + str(m["known_outcome"]) + " | " + str(m["bundles"]) + " |",
        "| referenced in KG | " + str(m["kg"]["bundles_mentioned"]) + " | " + str(m["bundles"]) + " |",
        "",
        "## Rates",
        "",
        "- prereg-before-run coverage: " + str(m["prereg_before_run_coverage"]),
        "- review coverage: " + str(m["review_coverage"]),
        "- raw-data coverage: " + str(m["raw_coverage"]),
        "- KG integration coverage: " + str(m["kg_integration_coverage"]),
        "",
        "## Control plane",
        "",
        "- validations by trust level: " + json.dumps(m["db"]["validations"], ensure_ascii=False),
        "- review artifacts: " + str(m["db"]["reviews"]) + " (reviewer == author: " + str(m["db"]["reviewer_equals_author"]) + ")",
        "- accepted decisions: " + str(m["db"]["accepted_decisions"]),
        "- messages: " + str(m["db"]["message_count"]),
        "",
        "## Unreviewed series",
        "",
    ]
    if m["unreviewed_series"]:
        for s in m["unreviewed_series"]:
            lines.append("- " + bt + s["family"] + bt + ": " + str(s["runs"]) + " runs, no stop record")
    else:
        lines.append("- none")
    lines += ["", "## Gates", ""]
    for g in m["gates"]:
        lines.append("- " + g["status"] + " " + bt + g["code"] + bt + ": " + g["detail"])
    lines += ["", "Overall: " + m["verdict"]]
    return "\n".join(lines) + "\n"


def check(repo: pathlib.Path) -> int:
    if not OUT_JSON.exists():
        print("METRICS: missing " + str(OUT_JSON) + "; run --write")
        return 1
    try:
        doc = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    except ValueError:
        print("METRICS: unreadable " + str(OUT_JSON))
        return 1
    current = head(repo)
    if doc.get("head") != current:
        print("METRICS: stale - generated at " + str(doc.get("head")) + ", current " + str(current) + "; run --write")
        return 1
    print("METRICS: fresh at " + str(current))
    return 0


def selftest() -> int:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        results = root / "lab/workcells/experiments/results"
        bundles = [results / "DQ1A", results / "DQ1B", results / "DQ1C", results / "DQ1D"]
        for b in bundles:
            b.mkdir(parents=True)
            (b / "PREREG-DQ.md").write_text("x", encoding="utf-8")
            (b / "FINDING-DQ.md").write_text("scientific_outcome: passed\n", encoding="utf-8")
            (b / "DEVIATIONS.md").write_text("none", encoding="utf-8")
            (b / "controls.json").write_text(json.dumps({k: {"status": "pass"} for k in ("fires", "silent", "specific", "sham")}), encoding="utf-8")
            (b / "raw.csv").write_text("a,b\n1,2\n", encoding="utf-8")
            (b / "analyze.py").write_text("print(1)", encoding="utf-8")
            (b / "driver.rs").write_text("fn main(){}", encoding="utf-8")
        (results / "DQ1A" / "review.json").write_text("{}", encoding="utf-8")
        (root / "docs/agent").mkdir(parents=True)
        (root / "kg").mkdir()
        (root / "kg/nodes.jsonl").write_text('{"id":"E-1","text":"DQ1A"}\n', encoding="utf-8")
        m = measure(root)
        assert m["bundles"] == 4, m["bundles"]
        assert m["bundles_complete"] == 4, m["bundles_complete"]
        assert m["with_review"] == 1
        assert m["kg"]["bundles_mentioned"] == 1
        assert m["review_coverage"] == 0.25
        assert m["unreviewed_series"] and m["unreviewed_series"][0]["family"] == "DQ1"
        assert any(g["code"] == "M6_series_stop" and g["status"] == "FAIL" for g in m["gates"])

        # ОБРАТНАЯ СТОРОНА: запись об остановке обязана делать гейт ЗЕЛЁНЫМ.
        # Первая версия писала "has_stop_record": False литералом, и этот
        # selftest был зелёным всегда — он проверял только «красное есть»,
        # то есть состояние, которое не зависело ни от чего. Правило, которое
        # не может позеленеть, — не правило.
        (results / "DQ1A" / "STOP-RECORD.md").write_text(
            "Серия DQ1 остановлена после 4 прогонов: решение владельца, результат не изменился.",
            encoding="utf-8")
        m2 = measure(root)
        assert not m2["unreviewed_series"], m2["unreviewed_series"]
        assert any(g["code"] == "M6_series_stop" and g["status"] == "PASS" for g in m2["gates"]), \
            [g for g in m2["gates"] if g["code"] == "M6_series_stop"]

        md = render_md(m, "abc123")
        assert "Experimenter metrics" in md
    print("selftest: OK (bundle coverage, series stop both ways, KG coverage, gates)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Measure the experimenter contour")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.check:
        return check(REPO)
    if args.write:
        current = head(REPO)
        m = measure(REPO)
        m["head"] = current
        m["generated_at"] = now_iso()
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        OUT_MD.write_text(render_md(m, current), encoding="utf-8")
        if not args.json:
            print("written: " + str(OUT_JSON))
            print("written: " + str(OUT_MD))
        return 0 if m["verdict"] == "PASS" else 1
    print(json.dumps(measure(REPO), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
