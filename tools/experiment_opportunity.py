#!/usr/bin/env python3
"""tools/experiment_opportunity.py — Experiment Opportunity Engine.

The lab had a design queue written by hand and a result registry written by hand.
Nothing connected them: the queue did not know which questions were already answered,
and the registry did not feed back into what to run next. This engine does the
connection mechanically and ranks what is worth running next.

It answers three questions, in order:

    1. What is already answered?      (results REGISTRY + KG evidence + Lean links)
    2. What is still open?            (KG gap nodes, unanswered formulas, queue items)
    3. What is worth the next run?    (expected information gain per cost)

Scoring is explicit and auditable, never a hidden model:

    priority = (w_new * novelty
              + w_goal * goal_proximity
              + w_disc * discriminating_power
              + w_gap  * gap_pressure) / max(cost, 1)

Every input that produced a candidate is recorded in provenance, so a ranking can
be traced back to a KG node, a formula or a queue item.

Usage:
    python3 tools/experiment_opportunity.py --discover
    python3 tools/experiment_opportunity.py --discover --json
    python3 tools/experiment_opportunity.py --curated lab/workcells/experiments/OPPORTUNITIES.json
    python3 tools/experiment_opportunity.py --write
    python3 tools/experiment_opportunity.py --selftest

Read-only unless --write. Writes only docs/agent/experiment-opportunities.{json,md}.
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
OUT_JSON = REPO / "docs/agent/experiment-opportunities.json"
OUT_MD = REPO / "docs/agent/experiment-opportunities.md"

# Weights are fixed and published so a ranking can be argued with, not guessed at.
WEIGHTS = {"novelty": 3.0, "goal": 2.0, "discriminating": 2.5, "gap": 1.5}

GOAL_KEYWORDS = {
    "development": ["развит", "development", "усложн", "complexif", "наслед", "inherit", "геном", "genome"],
    "adaptation": ["адапт", "adapt", "приспособ", "fitness", "отбор", "selection", "сред"],
    "mortality": ["смерт", "mortal", "конечн", "finite", "lifespan", "жизн", "распад", "dissolution"],
}


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def load_jsonl(path: pathlib.Path) -> list[dict]:
    out: list[dict] = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            out.append(item)
    return out


def goal_proximity(text: str) -> float:
    """How many of the three goal pillars a sentence touches, normalised to 0..1."""
    body = norm(text)
    hit = sum(1 for words in GOAL_KEYWORDS.values() if any(w in body for w in words))
    return hit / len(GOAL_KEYWORDS)


def answered_index(repo: pathlib.Path) -> dict:
    """Everything the lab has already measured, keyed by design id and by keyword."""
    registry = repo / "lab/workcells/experiments/results/REGISTRY.md"
    text = registry.read_text(encoding="utf-8", errors="replace") if registry.exists() else ""
    ids = set(re.findall(r"\bDQ[0-9]+[A-Z]?\b", text)) | set(re.findall(r"\bD-Q[0-9]+\b", text))
    kg = load_jsonl(repo / "kg/nodes.jsonl")
    evidence_text = " ".join(norm(n.get("text", "")) for n in kg if n.get("kind") == "evidence")
    return {"ids": ids, "registry_text": norm(text), "evidence_text": evidence_text, "kg": kg}


def discover(repo: pathlib.Path = REPO) -> list[dict]:
    idx = answered_index(repo)
    candidates: list[dict] = []
    seen_keys: set[str] = set()

    def add(cand: dict) -> None:
        key = cand["id"]
        if key in seen_keys:
            return
        seen_keys.add(key)
        candidates.append(cand)

    # 1. explicit gaps in the KG carry the strongest signal: someone wrote down that
    #    the lab does not know something.
    for node in idx["kg"]:
        if node.get("kind") != "gap":
            continue
        text = str(node.get("text") or node.get("title") or "")
        data = node.get("data") if isinstance(node.get("data"), dict) else {}
        add({
            "id": "OPP-" + str(node.get("id")),
            "source": "kg_gap",
            "ref": node.get("id"),
            "question": text[:400] or ("close gap " + str(node.get("id"))),
            "goal": goal_proximity(text),
            "hypotheses": 2,
            "answered": False,
            "cost": 6,
            "blocked_by": data.get("blocked_by", []),
        })

    # 2. formulas that exist but have no empirical evidence attached are open questions
    #    by construction: the theory says something and nobody looked.
    linked = set()
    links_path = repo / "lab/lean-formula-links.json"
    if links_path.exists():
        try:
            links = json.loads(links_path.read_text(encoding="utf-8"))
            linked = {x.get("formula_id") or x.get("formula") for x in links.get("links", [])}
        except ValueError:
            linked = set()
    for node in idx["kg"]:
        if node.get("kind") != "formula":
            continue
        fid = node.get("id", "")
        text = str(node.get("text") or "")
        if not text:
            continue
        tested = fid.lower() in idx["evidence_text"] or fid.lower() in idx["registry_text"]
        add({
            "id": "OPP-" + fid,
            "source": "formula",
            "ref": fid,
            "question": "is " + fid + " empirically true in the target system: " + text[:200],
            "goal": goal_proximity(text),
            "hypotheses": 2,
            "answered": tested,
            "cost": 8,
            "formalized": fid in linked,
        })

    # 3. queue items are the human-curated line; keep them even when discovery misses them
    queue = repo / "docs/DESIGN-QUEUE.md"
    if queue.exists():
        body = queue.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"(?m)^\s*\d+\.\s+\*\*(D-Q[0-9]+)[^*]*\*\*\s*[—-]\s*(.+)$", body):
            did, desc = m.group(1), m.group(2)
            add({
                "id": "OPP-" + did,
                "source": "design_queue",
                "ref": did,
                "question": desc[:400],
                "goal": goal_proximity(desc),
                "hypotheses": 2,
                "answered": did in idx["ids"],
                "cost": 10,
            })

    for cand in candidates:
        cand["novelty"] = 0.0 if cand["answered"] else 1.0
        cand["gap_pressure"] = 1.0 if cand["source"] == "kg_gap" else 0.0
        cand["discriminating"] = min(1.0, max(0.0, (int(cand.get("hypotheses", 1)) - 1) / 3.0))
        cost = max(1.0, float(cand.get("cost", 10)))
        numerator = (WEIGHTS["novelty"] * cand["novelty"]
                     + WEIGHTS["goal"] * cand["goal"]
                     + WEIGHTS["discriminating"] * cand["discriminating"]
                     + WEIGHTS["gap"] * cand["gap_pressure"])
        cand["priority"] = round(numerator / cost, 4)
        cand["already_answered"] = bool(cand["answered"])
    return sorted(candidates, key=lambda c: (-c["priority"], c["id"]))


def merge_curated(candidates: list[dict], curated: list[dict], repo: pathlib.Path | None = None) -> list[dict]:
    """Curated entries override discovery on cost and hypotheses, never on answered."""
    by_id = {c["id"]: c for c in candidates}
    answered_ids = set()
    registry_text = ""
    if repo is not None:
        idx = answered_index(repo)
        answered_ids = {x.upper() for x in idx["ids"]}
        registry_text = idx["registry_text"]
    for entry in curated:
        cid = entry.get("id")
        if not cid:
            continue
        base = by_id.get(cid, {"id": cid, "source": "curated", "ref": entry.get("ref", cid),
                               "answered": False, "novelty": 1.0, "gap_pressure": 0.0})
        base.update({k: v for k, v in entry.items() if k in ("question", "cost", "hypotheses", "goal", "blocked_by")})
        if "goal" not in entry:
            base["goal"] = goal_proximity(base.get("question", ""))
        base["discriminating"] = min(1.0, max(0.0, (int(base.get("hypotheses", 1)) - 1) / 3.0))
        if repo is not None:
            ref = str(base.get("ref") or base["id"].replace("OPP-", "")).upper()
            is_answered = bool(base.get("answered")) or ref in answered_ids or norm(ref) in registry_text
            base["answered"] = is_answered
        base["novelty"] = 0.0 if base.get("answered") else 1.0
        cost = max(1.0, float(base.get("cost", 10)))
        numerator = (WEIGHTS["novelty"] * base["novelty"] + WEIGHTS["goal"] * base["goal"]
                     + WEIGHTS["discriminating"] * base["discriminating"]
                     + WEIGHTS["gap"] * float(base.get("gap_pressure", 0.0)))
        base["priority"] = round(numerator / cost, 4)
        base["already_answered"] = bool(base.get("answered"))
        by_id[cid] = base
    return sorted(by_id.values(), key=lambda c: (-c["priority"], c["id"]))


def head_commit(repo: pathlib.Path) -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True,
                             text=True, timeout=10, check=False)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    git = repo / ".git/HEAD"
    try:
        raw = git.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if raw.startswith("ref: "):
        ref = repo / ".git" / raw[5:]
        try:
            return ref.read_text(encoding="utf-8").strip()[:12]
        except OSError:
            return None
    return raw[:12] or None


def report(candidates: list[dict], repo: pathlib.Path) -> dict:
    open_items = [c for c in candidates if not c["already_answered"]]
    answered = [c for c in candidates if c["already_answered"]]
    return {
        "schema": "experiment-opportunities/v1",
        "generated_at": now_iso(),
        "head": head_commit(repo),
        "weights": WEIGHTS,
        "counts": {"candidates": len(candidates), "open": len(open_items), "answered": len(answered)},
        "top": open_items[:20],
        "excluded_as_answered": [{"id": c["id"], "ref": c.get("ref"), "question": c.get("question", "")[:160]} for c in answered],
        "method": "priority = (3*novelty + 2*goal + 2.5*discriminating + 1.5*gap) / cost",
    }


def render_md(doc: dict) -> str:
    bt = chr(96)
    lines = [
        "# Experiment opportunities",
        "",
        "Generated: " + doc["generated_at"] + " at " + bt + str(doc["head"]) + bt + ". "
        "Machine-generated by " + bt + "tools/experiment_opportunity.py" + bt + "; a ranking is a proposal, not an order.",
        "",
        "Weights: " + json.dumps(doc["weights"]) + ". Formula: " + bt + doc["method"] + bt + ".",
        "",
        "Candidates: " + str(doc["counts"]["candidates"]) + " total, " + str(doc["counts"]["open"]) + " open, "
        + str(doc["counts"]["answered"]) + " already answered and excluded from the top.",
        "",
        "| # | id | source | priority | question | answered |",
        "|---|---|---|---|---|---|",
    ]
    for i, c in enumerate(doc["top"], 1):
        q = str(c.get("question", "")).replace("|", "/")[:120]
        lines.append("| " + str(i) + " | " + bt + str(c["id"]) + bt + " | " + str(c["source"]) + " | "
                     + str(c["priority"]) + " | " + q + " | no |")
    lines += ["", "## Excluded because a result already exists", ""]
    if doc["excluded_as_answered"]:
        for c in doc["excluded_as_answered"][:40]:
            lines.append("- " + bt + str(c["id"]) + bt + " (" + str(c.get("ref")) + "): " + str(c.get("question", "")))
    else:
        lines.append("- none")
    lines += ["", "## What this does not do", "",
              "- It does not decide the science and does not start a run.",
              "- It does not read a design as approved; approval is " + bt + "tools/experiment_prerun.py" + bt + ".",
              "- A high priority only means: cheap, open, and close to the three goal pillars."]
    return "\n".join(lines) + "\n"


def selftest() -> int:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "kg").mkdir()
        (root / "docs/agent").mkdir(parents=True)
        (root / "lab/workcells/experiments/results").mkdir(parents=True)
        (root / "kg/nodes.jsonl").write_text("\n".join([
            json.dumps({"id": "G-001", "kind": "gap", "text": "unknown: does inheritance change adaptation"}),
            json.dumps({"id": "F-001", "kind": "formula", "text": "finite lifespan follows from hazard"}),
            json.dumps({"id": "F-002", "kind": "formula", "text": "mortality threshold"}),
        ]) + "\n", encoding="utf-8")
        (root / "lab/workcells/experiments/results/REGISTRY.md").write_text(
            "| DQ7 | survival window | ok |\n", encoding="utf-8")
        (root / "docs/DESIGN-QUEUE.md").write_text(
            "1. **D-Q8 (НОВЫЙ): ниша feedback** — участие в создании своих условий\n", encoding="utf-8")
        found = discover(root)
        ids = {c["id"] for c in found}
        assert "OPP-G-001" in ids, ids
        assert "OPP-D-Q8" in ids, ids
        # DQ7 exists in the registry, so an opportunity keyed to it must be marked answered
        curated = [{"id": "OPP-DQ7", "ref": "DQ7", "question": "repeat DQ7 survival window", "cost": 5}]
        merged = merge_curated(found, curated, root)
        dq7 = [c for c in merged if c["id"] == "OPP-DQ7"][0]
        assert dq7["already_answered"] is True, dq7
        assert all(c["priority"] > 0 for c in merged if not c["already_answered"]), merged
        assert merged == sorted(merged, key=lambda c: (-c["priority"], c["id"]))
        doc = report(merged, root)
        assert doc["counts"]["open"] >= 1
        md = render_md(doc)
        assert "Experiment opportunities" in md
    print("selftest: OK (discovery, answered exclusion, ranking, report)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Rank open experiment opportunities")
    ap.add_argument("--curated", type=pathlib.Path)
    ap.add_argument("--discover", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    candidates = discover(REPO) if (args.discover or not args.curated) else []
    if args.curated:
        data = json.loads(args.curated.read_text(encoding="utf-8"))
        entries = data.get("opportunities", data) if isinstance(data, dict) else data
        candidates = merge_curated(candidates, entries, REPO)
    doc = report(candidates, REPO)
    if args.write:
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        OUT_MD.write_text(render_md(doc), encoding="utf-8")
        if not args.json:
            print("written: " + str(OUT_JSON))
            print("written: " + str(OUT_MD))
    if args.json or not args.write:
        print(json.dumps(doc, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
