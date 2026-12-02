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

# GOAL_KEYWORDS удалён 02.12 (аудит X-5): три зашитых столпа с «развит»,
# «усложн», «complexif» награждали то, что GOAL.md §2 объявляет НЕ критерием.
# Единственный источник опор цели — lab/policy/goal-keywords.json (см. _goal_policy).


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


GOAL_POLICY = REPO / "lab" / "policy" / "goal-keywords.json"


def _goal_policy() -> dict:
    """Опоры цели из ЕДИНОГО источника. Нет файла -> пусто (и goal=None)."""
    if not GOAL_POLICY.exists():
        return {}
    try:
        return json.loads(GOAL_POLICY.read_text(encoding="utf-8")).get("goal") or {}
    except (OSError, json.JSONDecodeError):
        return {}


def goal_proximity(text: str) -> float | None:
    """Доля сработавших ОПОР ЦЕЛИ с учётом весов; ЗАПРЕЩЁННЫЕ слова не дают ничего.

    Было: три зашитых столпа (development/adaptation/mortality), причём
    `development` содержал «развит», «усложн», «complexif» — а GOAL.md §2
    прямо запрещает считать рост сложности критерием. Движок награждал
    запрещённое. Теперь источник — lab/policy/goal-keywords.json.
    Нет файла -> None (множитель выпадает), а НЕ 0.5.
    """
    policy = _goal_policy()
    if not policy:
        return None
    body = norm(text)
    total_w = sum(float((v or {}).get("weight") or 0.0) for v in policy.values())
    if total_w <= 0:
        return None
    got = 0.0
    for v in policy.values():
        words = (v or {}).get("words") or []
        if any(norm(w) in body for w in words):
            got += float((v or {}).get("weight") or 0.0)
    score = got / total_w
    # GOAL.md §2: рост сложности — НЕ критерий успеха. Текст, который опирается
    # на запрещённое слово, не должен получать близость к цели по остальным
    # словам: иначе «усложн» в одном месте и «границ» в другом дают 0.25,
    # хотя первое прямо запрещено. Запрет перекрывает, а не штрафует —
    # это цитата правила, а не новая настройка.
    if _goal_forbidden_hit(body):
        return 0.0
    return score


def _goal_forbidden_hit(body: str) -> str | None:
    """Сработавшее ЗАПРЕЩЁННОЕ слово или None. Источник — тот же файл политики."""
    if not GOAL_POLICY.exists():
        return None
    try:
        doc = json.loads(GOAL_POLICY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for w in ((doc.get("forbidden_as_criterion") or {}).get("words") or []):
        if norm(w) and norm(w) in body:
            return w
    return None


def _kg_checked(repo: pathlib.Path) -> dict[str, str]:
    """{formula_id: math.checked.kind} из kg/nodes.jsonl."""
    out: dict[str, str] = {}
    nodes = repo / "kg" / "nodes.jsonl"
    if not nodes.exists():
        return out
    for line in nodes.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        fid = d.get("id")
        kind = ((d.get("math") or {}).get("checked") or {}).get("kind")
        if fid and kind:
            out[str(fid)] = str(kind)
    return out


_KG_CACHE: dict[str, str] | None = None


def _novelty_from_kg(cand: dict, repo: pathlib.Path) -> float | None:
    """Насколько формула ещё НЕ изучена: run=0, doc/literature=0.4, none=1.0.

    Было `0 if answered else 1` — одна по��строковая проверка `F-00x` в тексте,
    из-за которой 0 из 32 формул считались проверенными, хотя у 4 стоит
    `math.checked.kind="run"` и у 8 — непустое.
    """
    global _KG_CACHE
    if _KG_CACHE is None:
        _KG_CACHE = _kg_checked(repo)
    fid = cand.get("formula_id") or cand.get("id")
    if not fid:
        return None
    kind = _KG_CACHE.get(str(fid))
    if kind is None:
        return 1.0            # формулы нет в KG -> не изучена
    if kind == "run":
        return 0.0
    if kind in ("doc", "literature"):
        return 0.4
    return 1.0


def _design_specs(repo: pathlib.Path) -> list[dict]:
    out: list[dict] = []
    d = repo / "docs" / "designs"
    if not d.exists():
        return out
    for f in sorted(d.glob("EXP-*.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def _discriminating(cand: dict, repo: pathlib.Path) -> float | None:
    """Сколько гипотез РАЗЛИЧАЮТ -- не сколько их вообще.

    Было: `(hypotheses - 1)/3` при ЗАШИТОМ hypotheses=2 -> константа 0.333 у всех.
    Теперь: число гипотез с РАЗНЫМИ предсказаниями из спеки, нормализованное.
    Нет данных -> None (выпадает), а не константа.
    """
    n = cand.get("hypotheses")
    if isinstance(n, int) and n > 0:
        return min(1.0, max(0.0, (n - 1) / 3.0))
    refs = set(cand.get("question_refs") or []) | set(cand.get("prior_results") or [])
    best: float | None = None
    for spec in _design_specs(repo):
        if refs and not (refs & set(spec.get("question_refs") or [])):
            continue
        hyps = (spec.get("research") or {}).get("competing_hypotheses") or []
        if not hyps:
            continue
        vals = set()
        for h in hyps:
            for pr in (h.get("predictions") or []):
                vals.add((str(pr.get("metric")), str(pr.get("value"))))
        distinct = len({v[1] for v in vals if v[0]}) or len(vals)
        if distinct > 1:
            best = max(best or 0.0, min(1.0, (distinct - 1) / 3.0))
    return best


def answered_index(repo: pathlib.Path) -> dict:
    """Everything the lab has already measured, keyed by design id and by keyword."""
    registry = repo / "lab/workcells/experiments/results/REGISTRY.md"
    text = registry.read_text(encoding="utf-8", errors="replace") if registry.exists() else ""
    ids = set(re.findall(r"\bDQ[0-9]+[A-Z]?\b", text)) | set(re.findall(r"\bD-Q[0-9]+\b", text))
    kg = load_jsonl(repo / "kg/nodes.jsonl")
    evidence_text = " ".join(norm(n.get("text", "")) for n in kg if n.get("kind") == "evidence")
    return {"ids": ids, "registry_text": norm(text), "evidence_text": evidence_text, "kg": kg}


def _cost_from_spec(cand: dict, repo: pathlib.Path) -> float | None:
    """Цена из СМЕТЫ предрегистрации, а не по типу источника.

    Было `cost = 6` для gap, `8` для formula, `10` для design_queue — то есть
    порядок кандидата определялся ЕГО КАТЕГОРИЕЙ, а не реальной стоимостью.
    Это делало сравнение между категориями невозможным.
    Нет сметы -> None (кандидат не ранжируется), а не штраф константой.
    """
    refs = {str(r) for r in (cand.get("question_refs") or []) if r}
    ref = str(cand.get("ref") or "")
    if ref:
        refs.add(ref)
    if not refs:
        return None

    def _spec_refs(spec: dict) -> set[str]:
        """Явные ссылки спеки на вопросы: research.question_refs и прочие списки."""
        out: set[str] = set()
        research = spec.get("research") or {}
        for key in ("question_refs", "questions", "gap_refs", "formula_refs"):
            for r in (research.get(key) or []):
                out.add(str(r))
        top = spec.get("question_refs")
        if isinstance(top, list):
            for r in top:
                out.add(str(r))
        return out

    best: float | None = None
    for spec in _design_specs(repo):
        sid = str(spec.get("id") or "")
        srefs = _spec_refs(spec)
        # 1) точное совпадение по объявленным ссылкам — основной путь
        hit = bool(refs & srefs)
        # 2) запасной путь: ref входит в id (напр. спек называется D-Q8-N1)
        if not hit and not srefs:
            hit = any(r and r in sid for r in refs)
        if not hit:
            continue
        cost = (spec.get("cost") or {}).get("execution")
        if not isinstance(cost, (int, float)) or cost <= 0:
            cost = (spec.get("cost") or {}).get("total")
        if isinstance(cost, (int, float)) and cost > 0:
            c = float(cost)
            best = c if best is None else min(best, c)
    return best


def _score(cand: dict) -> float | None:
    """score = prod(v_i ** w_i) / cost. НЕИЗВЕСТНОЕ выпадает (w=0), НЕ 0.5.

    Почему произведение, а не взвешенная сумма: при сумме неизвестный член
    заменяется нулём и ТЯНЕТ кандидата вниз одинаково у всех, создавая ничьи.
    При степени с w=0 множитель равен 1 и просто не участвует, а различия
    по остальным членам сохраняются.
    """
    cost = cand.get("cost")
    if not isinstance(cost, (int, float)) or cost <= 0:
        return None            # без цены сравнивать нельзя
    prod = 1.0
    used = 0
    for key in ("novelty", "goal", "discriminating", "gap"):
        v = cand.get(key)
        w = float(WEIGHTS.get(key, 0.0))
        if v is None:
            continue           # выпадает
        v = min(1.0, max(0.0, float(v)))
        prod *= (v ** w) if v > 0 else 0.0
        used += 1
    if used == 0:
        return None
    return round(prod / float(cost), 6)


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
            "answered": False,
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
            "answered": tested,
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
                    "answered": did in idx["ids"],
            })

    for cand in candidates:
        cand["novelty"] = _novelty_from_kg(cand, repo)
        cand["gap_pressure"] = 1.0 if cand["source"] == "kg_gap" else 0.0
        cand["discriminating"] = _discriminating(cand, repo)
        # Цена ТОЛЬКО из сметы. Нет сметы — кандидат не ранжируется.
        cand["cost"] = _cost_from_spec(cand, repo)
        cand["priority"] = _score(cand)
        cand["already_answered"] = bool(cand["answered"])
    return sorted(candidates, key=lambda c: (c["priority"] is None, -(c["priority"] or 0.0), c["id"]))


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
                               "answered": False, "novelty": None, "gap_pressure": 0.0})
        base.update({k: v for k, v in entry.items() if k in ("question", "cost", "hypotheses", "goal", "blocked_by")})
        if "goal" not in entry:
            base["goal"] = goal_proximity(base.get("question", ""))
        base["discriminating"] = _discriminating(base, repo) if repo is not None else None
        if repo is not None:
            ref = str(base.get("ref") or base["id"].replace("OPP-", "")).upper()
            is_answered = bool(base.get("answered")) or ref in answered_ids or norm(ref) in registry_text
            base["answered"] = is_answered
        base["novelty"] = _novelty_from_kg(base, repo)
        base["priority"] = _score(base)
        base["already_answered"] = bool(base.get("answered"))
        by_id[cid] = base
    return sorted(by_id.values(), key=lambda c: (c["priority"] is None, -(c["priority"] or 0.0), c["id"]))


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
        # None — законное значение: нет цены/данных, сравнивать нельзя.
        # Прежнее утверждение `> 0 для всех` было верно ТОЛЬКО пока стоимость
        # была зашита (6/8/10), то есть тест закреплял дефект, который я чиню.
        assert all((c["priority"] is None) or (c["priority"] >= 0)
                   for c in merged if not c["already_answered"]), merged
        assert any(c["priority"] is None for c in merged), "выпадающие множители не проверены"
        assert merged == sorted(merged, key=lambda c: (c["priority"] is None, -(c["priority"] or 0.0), c["id"]))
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
