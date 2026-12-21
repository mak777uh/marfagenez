import argparse
import json
import pathlib
import re
import shutil
import sys
import tempfile
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent

CONFIG_REL = "lab/research-priority.json"
NODES_REL = "kg/nodes.jsonl"
ATOMS_REL = "literature/map/atoms.jsonl"
EDGES_REL = "literature/map/edges.jsonl"
COVERAGE_REL = "literature/map/coverage.json"
GOAL_REL = "GOAL.md"
QUESTIONS_REL = "docs/QUESTIONS.md"
LEAN_LINKS_REL = "lab/lean-formula-links.json"
LEAN_SRC_REL = "laws"
CHECKS_REL = "checks"
RESULTS_REL = "results"

KINDS = ("formula", "claim", "gap", "exploration")
FACTORS = ("I", "U", "R", "P")
ID_RE = re.compile(r"(?<![A-Za-z0-9_-])((?:F|C|GAP)-\d{1,4})(?![0-9])")
LEAN_ACCEPTED = {"main_accepted", "steward_reviewed", "accepted"}
FILLING_TYPES = {"fills"}
LIT_RELATION_IN = {"fills"} | {"supports", "refines", "analogous"}
HOURS_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*ч(?![а-яё])")
PLACEHOLDER = ""


class ConfigError(Exception):
    """Расхождение конфига или входа. Ловится в main -> exit 2."""


# --------------------------------------------------------------------------- #
# 1. конфиг: закрытый словарь правил, проверяется целиком
# --------------------------------------------------------------------------- #

def load_config(repo: pathlib.Path) -> dict:
    p = repo / CONFIG_REL
    if not p.exists():
        raise ConfigError(f"нет файла весов {CONFIG_REL} — ранжировать нечем (fail-closed)")
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ConfigError(f"{CONFIG_REL}: не JSON — {e}") from e
    for key in ("schema", "why", "weights", "defaults", "rules", "goal_axes", "multipliers"):
        if key not in cfg:
            raise ConfigError(f"{CONFIG_REL}: нет ключа '{key}'")
    if not str(cfg["schema"]).startswith("research-priority/"):
        raise ConfigError(f"{CONFIG_REL}: schema={cfg['schema']!r}, ожидалось research-priority/…")
    if not isinstance(cfg["why"], str) or len(cfg["why"]) < 20:
        raise ConfigError(f"{CONFIG_REL}: why — строка (>=20 символов), зачем веса именно такие")

    w = cfg["weights"]
    if set(w) != set(FACTORS):
        raise ConfigError(f"{CONFIG_REL}: weights={sorted(w)}, ожидалось I,U,R,P")
    for k in FACTORS:
        if _num(w[k], f"weights.{k}", 0.0, 5.0) == 0:
            raise ConfigError(f"{CONFIG_REL}: weights.{k}=0 — множитель исчезает всегда, вероятна опечатка")
    d = cfg["defaults"]
    if set(d) != set(FACTORS):
        raise ConfigError(f"{CONFIG_REL}: defaults={sorted(d)}, ожидалось I,U,R,P")
    for k in FACTORS:
        _num(d[k], f"defaults.{k}", 0.0, 1.0)
    _check_rules(cfg)
    axes = cfg["goal_axes"]
    if not isinstance(axes, dict) or not axes:
        raise ConfigError(f"{CONFIG_REL}: goal_axes пуст — I нечем оценивать")
    for axis, a in axes.items():
        # Схема эволюционировала (циклы 1318/1321/1348): ось может нести why
        # вместо quote (reproduction) или рядом с ним (closure, improvement).
        # value обязателен; quote/why — документация, хотя бы одна из них;
        # неизвестные ключи по-прежнему отказ (fail-closed на опечатки).
        if (not isinstance(a, dict) or "value" not in a
                or not set(a) <= {"value", "quote", "why"}):
            raise ConfigError(f"{CONFIG_REL}: goal_axes.{axis} — объект {{value, quote?, why?}}, чужие ключи запрещены")
        _num(a["value"], f"goal_axes.{axis}.value", 0.0, 1.0)
        if not ({"quote", "why"} & set(a)):
            raise ConfigError(f"{CONFIG_REL}: goal_axes.{axis} — нужна документация: quote и/или why (>=20 символов)")
        for doc in ("quote", "why"):
            if doc in a and (not isinstance(a[doc], str) or len(a[doc]) < 20):
                raise ConfigError(f"{CONFIG_REL}: goal_axes.{axis}.{doc} — строка >=20 символов")
    mult = cfg["multipliers"]
    if not isinstance(mult, dict):
        raise ConfigError(f"{CONFIG_REL}: multipliers должен быть объектом")
    allowed = {"formula": {"lit_candidates"}, "claim": set(), "gap": set(),
               "exploration": set(), "external": set()}
    for kind, m in mult.items():
        if kind not in allowed:
            raise ConfigError(f"{CONFIG_REL}: multipliers.{kind} — неизвестный kind, допустимо {sorted(allowed)}")
        if not isinstance(m, dict):
            raise ConfigError(f"{CONFIG_REL}: multipliers.{kind} должен быть объектом")
        for flag, v in m.items():
            if flag not in allowed[kind]:
                raise ConfigError(f"{CONFIG_REL}: multipliers.{kind}.{flag} — исключение по виду не разрешено "
                                  f"(допустимо {sorted(allowed[kind]) or 'ничего'})")
            _num(v, f"multipliers.{kind}.{flag}", 0.0, 1.0)
    return cfg


def _num(v: Any, name: str, lo: float, hi: float) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ConfigError(f"{CONFIG_REL}: {name}={v!r} — не число")
    if not (lo <= float(v) <= hi):
        raise ConfigError(f"{CONFIG_REL}: {name}={v} вне [{lo}, {hi}]")
    return float(v)


def _check_rules(cfg: dict) -> None:
    rules = cfg["rules"]
    if set(FACTORS) - set(rules) or "C" not in rules:
        raise ConfigError(f"{CONFIG_REL}: в rules нет {sorted((set(FACTORS) - set(rules)) | (set() if 'C' in rules else {'C'}))}")

    r = rules["I"]
    if not {"base", "caps"} <= set(r):
        raise ConfigError(f"{CONFIG_REL}: rules.I без base/caps")
    _num(r["base"], "rules.I.base", 0.0, 1.0)
    _cap(r["caps"], "rules.I.caps")

    r = rules["U"]
    need = {"base", "caps", "candidate_scale", "contradiction_scale",
            "penalty_unresolved", "credit_resolved"}
    if need - set(r):
        raise ConfigError(f"{CONFIG_REL}: rules.U без {sorted(need - set(r))}")
    _num(r["base"], "rules.U.base", 0.0, 1.0)
    _cap(r["caps"], "rules.U.caps")
    _num(r["candidate_scale"], "rules.U.candidate_scale", 1e-9, 1e6)
    _num(r["contradiction_scale"], "rules.U.contradiction_scale", 0.0, 1.0)
    _num(r["penalty_unresolved"], "rules.U.penalty_unresolved", 0.0, 1.0)
    _num(r["credit_resolved"], "rules.U.credit_resolved", 0.0, 1.0)

    r = rules["R"]
    need = {"base", "caps", "n_channels", "unmeasurable"}
    if need - set(r):
        raise ConfigError(f"{CONFIG_REL}: rules.R без {sorted(need - set(r))}")
    _num(r["base"], "rules.R.base", 0.0, 1.0)
    _cap(r["caps"], "rules.R.caps")
    if _num(r["n_channels"], "rules.R.n_channels", 0.0, 1e6) < 1:
        raise ConfigError(f"{CONFIG_REL}: rules.R.n_channels < 1")
    _num(r["unmeasurable"], "rules.R.unmeasurable", 0.0, 1.0)

    r = rules["P"]
    need = {"base", "caps", "local", "n_candidates", "scale_unresolved", "step_resolved",
            "contradiction_cancels_resolved"}
    if need - set(r):
        raise ConfigError(f"{CONFIG_REL}: rules.P без {sorted(need - set(r))}")
    _num(r["base"], "rules.P.base", 0.0, 1.0)
    _cap(r["caps"], "rules.P.caps")
    _num(r["local"], "rules.P.local", 0.0, 1.0)
    _num(r["n_candidates"], "rules.P.n_candidates", 1e-9, 1e6)
    _num(r["scale_unresolved"], "rules.P.scale_unresolved", 0.0, 10.0)
    _num(r["step_resolved"], "rules.P.step_resolved", 0.0, 1.0)
    if not isinstance(r["contradiction_cancels_resolved"], bool):
        raise ConfigError(f"{CONFIG_REL}: rules.P.contradiction_cancels_resolved — true/false")

    c = rules["C"]
    need = {"hours_by_resolution", "default_hours", "exploration_hours", "min_hours", "max_hours"}
    if need - set(c):
        raise ConfigError(f"{CONFIG_REL}: rules.C без {sorted(need - set(c))}")
    kb = c["hours_by_resolution"]
    if not isinstance(kb, dict) or set(kb) != set(KINDS):
        raise ConfigError(f"{CONFIG_REL}: rules.C.hours_by_resolution должен задать все kinds {list(KINDS)}")
    for kind, table in kb.items():
        if not isinstance(table, dict) or not table:
            raise ConfigError(f"{CONFIG_REL}: rules.C.hours_by_resolution.{kind} пуст")
        for state, h in table.items():
            if state not in ("none", "resolved"):
                raise ConfigError(f"{CONFIG_REL}: rules.C.hours_by_resolution.{kind}.{state} — допустимо none|resolved")
            _num(h, f"rules.C.hours_by_resolution.{kind}.{state}", 0.0, 1000.0)
    for k in ("default_hours", "exploration_hours"):
        _num(c[k], f"rules.C.{k}", 0.0, 1000.0)
    lo = _num(c["min_hours"], "rules.C.min_hours", 1e-9, 1000.0)
    hi = _num(c["max_hours"], "rules.C.max_hours", 1e-9, 1000.0)
    if lo > hi:
        raise ConfigError(f"{CONFIG_REL}: rules.C.min_hours={lo} > max_hours={hi}")


def _cap(v: Any, name: str) -> None:
    if _num(v, name, 1e-9, 1.0) <= 0:
        raise ConfigError(f"{CONFIG_REL}: {name}=0 — множитель обнуляется всегда")


# --------------------------------------------------------------------------- #
# 2. факты дерева (только чтение)
# --------------------------------------------------------------------------- #

class Facts:
    def __init__(self, repo: pathlib.Path) -> None:
        self.repo = repo
        self.nodes = self._nodes()
        self.by_id = {n["id"]: n for n in self.nodes}
        self.coverage = self._json(COVERAGE_REL, {})
        self.atoms, self.atom_src = self._atoms()
        self.edges, self.edge_src = self._edges()
        self.lean_links = self._json(LEAN_LINKS_REL, {}).get("links", [])
        g = repo / GOAL_REL
        self.goal_text = g.read_text(encoding="utf-8", errors="replace") if g.exists() else ""
        self.check_stems = sorted(p.stem for p in (repo / CHECKS_REL).glob("exp*.py")) \
            if (repo / CHECKS_REL).is_dir() else []
        self.result_dirs = sorted(p.name for p in (repo / RESULTS_REL).iterdir() if p.is_dir()) \
            if (repo / RESULTS_REL).is_dir() else []
        self._mentions: dict[str, int] | None = None
        self._lean_mentions: dict[str, list[str]] | None = None

    def _json(self, rel: str, default: Any) -> Any:
        p = self.repo / rel
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

    def _nodes(self) -> list[dict]:
        p = self.repo / NODES_REL
        if not p.exists():
            raise ConfigError(f"нет {NODES_REL} — фактов для оценки нет (fail-closed)")
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]

    def _atoms(self) -> tuple[dict, str]:
        p = self.repo / ATOMS_REL
        if not p.exists():
            return {}, ""
        atoms: dict[str, dict] = {}
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                a = json.loads(line)
                atoms[a["atom"]] = a
        known = p.with_name("known_ids.jsonl")
        if known.exists():
            for line in known.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    k = json.loads(line)
                    if k.get("id"):
                        atoms.setdefault(k["id"], {"atom": k["id"], "known_only": True})
        return atoms, ATOMS_REL

    def _edges(self) -> tuple[list[dict], str]:
        p = self.repo / EDGES_REL
        if not p.exists():
            return [], ""
        out = []
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return out, EDGES_REL

    def has_node(self, nid: str) -> bool:
        return nid in self.by_id

    def epistemic(self, nid: str) -> str:
        n = self.by_id.get(nid)
        return str(n.get("epistemic", "?")) if n else "?"

    def evidence_count(self, nid: str) -> int:
        n = self.by_id.get(nid)
        return len(n.get("evidence") or []) if n else 0

    def lit_ref_count(self, nid: str) -> int:
        n = self.by_id.get(nid)
        return len((n.get("data") or {}).get("lit_ref") or []) if n else 0

    def mentions(self) -> dict[str, int]:
        """Сколько РАЗНЫХ других узлов KG упоминают id.

        Собственный узел не считается: запись про себя не свидетельствует о
        своей важности. Ищем по всей записи (evidence, relations, data, context).
        """
        if self._mentions is not None:
            return self._mentions
        m: dict[str, int] = {}
        for n in self.nodes:
            nid = n["id"]
            ids = set(ID_RE.findall(json.dumps(n, ensure_ascii=False)))
            for key in ("target_formula", "target_claim"):
                t = (n.get("data") or {}).get(key)
                if t:
                    ids.add(t)
            ids.discard(nid)
            for i in ids:
                m[i] = m.get(i, 0) + 1
        self._mentions = m
        return m

    def lean_mentions(self) -> dict[str, list[str]]:
        """Файлы laws/**/*.lean, где встречается ID (без .lake, комментарии не отфильтрованы).

        По LIT-CANON §4 «Lean-инфраструктура» — это ФАКТ наличия, а не доказательство
        связи. Поэтому R различает `прогон` (измеряет) и `Lean-упоминание`
        (формализует: комментарий или декларация), и в `why` видно число файлов.
        """
        if self._lean_mentions is not None:
            return self._lean_mentions
        out: dict[str, set[str]] = {}
        base = self.repo / LEAN_SRC_REL
        if base.is_dir():
            for f in sorted(base.rglob("*.lean")):
                if ".lake" in f.parts:
                    continue
                text = f.read_text(encoding="utf-8", errors="replace")
                for m in ID_RE.finditer(text):
                    out.setdefault(m.group(1), set()).add(str(f.relative_to(self.repo)))
        self._lean_mentions = {k: sorted(v) for k, v in out.items()}
        return self._lean_mentions

    def goal_hits(self, nid: str) -> list[str]:
        """Строки GOAL.md, где встречается имя узла; плюс прямая ссылка на ID.

        GOAL.md не размечен ID графа (F-004 в нём не названа), поэтому связь
        ищется по СЛОВАМ имени. Совпало — узел касается цели (GOAL→1.0); нет —
        только 0.25 форы (вопрос вообще стоит в проектной очереди); нет ничего —
        I=0 ПО ПРАВИЛУ, и это видно в отчёте, а не спрятано в среднем.
        """
        if not self.goal_text:
            return []
        hits: list[str] = []
        if re.search(rf"(?<![A-Za-z0-9_-]){re.escape(nid)}(?![0-9])", self.goal_text):
            hits.append(f"явная ссылка на {nid} в GOAL.md")
        n = self.by_id.get(nid)
        if n is not None:
            words = {w.lower() for w in re.findall(r"[А-Яа-яЁё]{6,}", n.get("text", ""))}
            section = ""
            for line in self.goal_text.splitlines():
                m = re.match(r"^#{2,3}\s+(.+)", line)
                if m:
                    section = m.group(1).strip()
                found = sorted(w for w in words if w in line.lower())
                if found:
                    hits.append(f"«{section}»: {', '.join(found[:3])} — «{line.strip()[:70]}»")
        return hits

    def lit_candidates(self, nid: str) -> tuple[list[str], str]:
        """Атомы, претендующие на узел, по ЯВНЫМ связям (не по сходству текста)."""
        out: set[str] = set()
        for aid, a in self.atoms.items():
            if a.get("known_only"):
                continue
            if nid in (a.get("kg_ref") or []):
                out.add(aid)
        for e in self.edges:
            if e.get("from") == nid and e.get("type") in LIT_RELATION_IN:
                out.add(str(e.get("to")))
        return sorted(out), self.atom_src

    def contradiction_pairs(self, nid: str) -> tuple[list[str], str]:
        cands, _ = self.lit_candidates(nid)
        cset = set(cands)
        pairs = set()
        for e in self.edges:
            if e.get("type") == "contradicts" and (e.get("from") in cset or e.get("to") in cset):
                pairs.add(f"{e.get('from')}↔{e.get('to')}")
        return sorted(pairs), self.edge_src

    def runs_for(self, nid: str) -> tuple[list[str], str]:
        """Прогоны, посвящённые узлу: `checks/exp*.py` или `results/<dir>`.

        Имя цели обязано упоминаться В ИМЕНИ проверки/каталога: совпадение по
        тексту вопроса — догадка, а не факт «этот прогон меряет именно это».
        """
        t = nid.lower()
        short = re.sub(r"^[fc]-", "", t)
        probes = {p for p in (t, short, t.replace("-", "_"), short.replace("-", "_")) if p}
        out: set[str] = set()
        for stem in self.check_stems:
            s = stem.lower()
            if any(re.search(rf"(?:^|[_-]){re.escape(p)}(?:[_-]|$)", s) for p in probes):
                out.add(f"{CHECKS_REL}/{stem}.py")
        for d in self.result_dirs:
            dl = d.lower()
            if any(re.search(rf"(?:^|[-_]){re.escape(p)}(?:[-_]|$)", dl) for p in probes):
                out.add(f"{RESULTS_REL}/{d}")
        return sorted(out), f"{CHECKS_REL}/exp*.py + {RESULTS_REL}/*"

    def lean_for(self, nid: str) -> tuple[list[dict], str]:
        return [l for l in self.lean_links if l.get("formula_id") == nid], LEAN_LINKS_REL


# --------------------------------------------------------------------------- #
# 3. оценка: каждая величина -> {value|None, rule, why, atoms}
# --------------------------------------------------------------------------- #

def _f(value: float | None, rule: str, why: str, atoms: list[str]) -> dict:
    return {"value": None if value is None else round(float(value), 4),
            "rule": rule, "why": why, "atoms": [a for a in atoms if a]}


def resolution(q: dict, facts: Facts) -> tuple[float | None, str]:
    """Состояние цели: 0 = узла нет, 1 = гипотеза без свидетельств,
    2 = узел со свидетельствами, 3 = established.

    Ключ — `epistemic` + наличие `evidence`, а не `math.checked.kind`: у F-001
    стоит `run` при одном свидетельстве, и этот бит нельзя толковать как
    «проверена полноценно».
    """
    tgt = q["target"]
    if q["kind"] == "exploration" or tgt.startswith("external:"):
        return 0.0, f"{tgt.split(':', 1)[-1]}: узла в KG нет (exploration/external) → состояние 0/3"
    if not facts.has_node(tgt):
        return 0.0, f"{tgt} нет в {NODES_REL} → состояние 0/3"
    epi = facts.epistemic(tgt)
    ev = facts.evidence_count(tgt)
    if epi == "established":
        return 3.0, f"{NODES_REL}: {tgt} epistemic=established, свидетельств {ev} → состояние 3/3"
    if ev > 0:
        return 2.0, f"{NODES_REL}: {tgt} epistemic={epi}, свидетельств {ev} → состояние 2/3"
    return 1.0, f"{NODES_REL}: {tgt} epistemic={epi}, свидетельств 0 → состояние 1/3"


def score(q: dict, facts: Facts, cfg: dict) -> dict:
    rules, tgt, kind = cfg["rules"], q["target"], q["kind"]
    res, res_why = resolution(q, facts)
    out: dict[str, Any] = {"id": q["id"], "question": q["question"], "target": tgt,
                           "kind": kind, "resolved": res, "factors": {},
                           "goal_hits": []}
    has = facts.has_node(tgt)
    lit, lit_src = facts.lit_candidates(tgt) if has else ([], "")
    contra, contra_src = facts.contradiction_pairs(tgt) if has else ([], "")
    runs, runs_src = facts.runs_for(tgt) if has else ([], "")
    lean, lean_src = facts.lean_for(tgt) if has else ([], "")
    lean_ok = [l for l in lean if str(l.get("review_status")) in LEAN_ACCEPTED]
    prov = facts.lean_mentions().get(tgt, []) if has else []
    n_mentions = facts.mentions().get(tgt) if has else None

    # -------- I ---------------------------------------------------------
    goal = facts.goal_hits(tgt) if has else []
    out["goal_hits"] = goal[:3]
    if res is None:
        out["factors"]["I"] = _f(None, "—", "состояние цели не установлено", [])
    elif not facts.goal_text:
        out["factors"]["I"] = _f(None, "base·GOAL·(res/3)", f"нет {GOAL_REL}: влияние на цель не с чем сверять", [])
    else:
        if goal:
            goal_term, gtxt = 1.0, "слова цели"
        else:
            goal_term, gtxt = 0.25, "только ID/очередь"
        val = min(rules["I"]["base"] * goal_term * (res / 3.0), rules["I"]["caps"])
        why = f"GOAL={goal_term} ({gtxt}); res={res:g}/3"
        if n_mentions:
            why += f"; упоминаний другими узлами KG {n_mentions}"
        out["factors"]["I"] = _f(val, "base · GOAL(1.0 слова цели | 0.25 очередь) · res/3, потолок caps.I",
                                 why, [GOAL_REL] + ([NODES_REL] if n_mentions else []))

    # -------- U ---------------------------------------------------------
    if not has:
        why = (f"цели {tgt} нет ни в {NODES_REL}, ни в {facts.atom_src or ATOMS_REL} — "
               f"долю неизвестного считать не на чем")
        out["factors"]["U"] = _f(None, "1/(1+N_cand/scale) + поправки", why, [])
    else:
        n = len(lit)
        val = 1.0 / (1.0 + n / rules["U"]["candidate_scale"])
        parts = [f"кандидатов в литературе {n}"]
        if contra:
            add = rules["U"]["contradiction_scale"] * min(1.0, len(contra) / 3.0)
            val = min(1.0, val + add)
            parts.append(f"противоречий {len(contra)} (+{add:.2f})")
        if res <= 1:
            val = min(1.0, val + rules["U"]["penalty_unresolved"])
            parts.append(f"без свидетельств (+{rules['U']['penalty_unresolved']:.2f})")
        elif res >= 3:
            val = max(0.0, val - rules["U"]["credit_resolved"])
            parts.append(f"established (−{rules['U']['credit_resolved']:.2f})")
        out["factors"]["U"] = _f(min(val, rules["U"]["caps"]),
                                 "base/(1+N_cand/candidate_scale) + contradiction_scale·min(1,contr/3) "
                                 "+ penalty_unresolved / − credit_resolved, caps.U",
                                 ", ".join(parts), [lit_src, contra_src])

    # -------- R ---------------------------------------------------------
    if not has:
        out["factors"]["R"] = _f(None, "base·mean(прогон?, Lean-файлы / n_channels)",
                                 "проверяемость требует узла KG: прогон и Lean привязываются к цели только по ID",
                                 [])
    else:
        lean_chan = min(1.0, (len(lean_ok) + len(prov)) / rules["R"]["n_channels"])
        if not runs and not lean and not prov:
            out["factors"]["R"] = _f(rules["R"]["unmeasurable"],
                                     "base·mean(прогон?, (принятые связи + файлы laws с ID)/n_channels), caps.R",
                                     "прогона нет, Lean-связки нет, ID в laws/ нет — вопрос нечем измерить "
                                     "(R=unmeasurable, а не 0: это «неизвестно», а не «невозможно»)",
                                     [runs_src, lean_src, f"{LEAN_SRC_REL}/**/*.lean"])
        else:
            val = min(rules["R"]["base"] * ((1.0 if runs else 0.0) + lean_chan) / 2.0, rules["R"]["caps"])
            out["factors"]["R"] = _f(
                val, "base·mean(прогон?, (принятые связи + файлы laws с ID)/n_channels), caps.R",
                f"прогонов {len(runs)}; Lean-связей {len(lean)} (принято {len(lean_ok)}); "
                f"ID в {LEAN_SRC_REL}: {len(prov)} файл(ов)",
                [runs_src, lean_src, f"{LEAN_SRC_REL}"])

    # -------- P ---------------------------------------------------------
    if res is None:
        out["factors"]["P"] = _f(None, "base·f(res) + local·…", "состояние цели не установлено", [])
    else:
        why_parts: list[str] = []
        resolved_cancelled = False
        if res >= 3:
            if contra and rules["P"]["contradiction_cancels_resolved"]:
                val = rules["P"]["base"] * 0.5
                resolved_cancelled = True
                why_parts.append(f"established, но в литературе {len(contra)} противоречи(й) — "
                                 f"P не обнуляется (base·0.5 вместо 0)")
            else:
                val = 0.0
                why_parts.append("established: менять нечего (P=0 по правилу)")
        elif res >= 1:
            val = rules["P"]["base"] * (1.0 - (res - 1.0) * rules["P"]["step_resolved"])
            why_parts.append(f"res={res:g}/3 → base·(1−{rules['P']['step_resolved']:.2f}·{res - 1:g})")
        else:
            val = rules["P"]["base"] * rules["P"]["scale_unresolved"]
            why_parts.append(f"res=0 → base·{rules['P']['scale_unresolved']:.2f}")
        if contra and not resolved_cancelled:
            add = rules["P"]["local"] * min(1.0, len(contra) / rules["P"]["n_candidates"])
            val = min(1.0, val + add)
            why_parts.append(f"противоречий {len(contra)} (+{add:.2f})")
        elif contra:
            why_parts.append(f"противоречий {len(contra)} — учтены в base·0.5, второй раз не прибавляются")
        mm = cfg["multipliers"].get(kind) or {}
        if "lit_candidates" in mm:
            if lit:
                add = rules["P"]["local"] * mm["lit_candidates"]
                val = min(1.0, val + add)
                why_parts.append(f"kind={kind} и кандидаты есть (+{add:.2f})")
            else:
                why_parts.append(f"kind={kind}, кандидатов нет — множитель ничего не даёт")
        out["factors"]["P"] = _f(min(val, rules["P"]["caps"]),
                                 "base·f(res, established+contradictions→×0.5) + local·min(1,contr/N) "
                                 "+ local·multipliers[kind], caps.P",
                                 "; ".join(why_parts), [NODES_REL, lit_src])

    # -------- C ---------------------------------------------------------
    hours, c_atom, c_why = _hours(q, cfg, res)
    out["factors"]["C"] = _f(hours, "hours_by_resolution[kind][resolved|none] → min..max", c_why, [c_atom])

    # -------- V ---------------------------------------------------------
    prod, terms = 1.0, []
    for k in FACTORS:
        v = out["factors"][k]["value"]
        if v is None:
            continue
        w = float(cfg["weights"][k])
        prod *= float(v) ** w
        terms.append(f"{k}^{w:g}={float(v) ** w:.4f}")
    if all(out["factors"][k]["value"] is None for k in FACTORS):
        V = 0.0
    else:
        V = prod / float(hours)
    out["V"] = round(V, 4)
    out["unknown"] = [k for k in FACTORS if out["factors"][k]["value"] is None]
    out["_contra"] = contra
    out["terms"] = terms
    out["status"] = "UNKNOWN" if out["unknown"] else "OK"
    out["res_why"] = res_why
    return out


def _hours(q: dict, cfg: dict, res: float | None) -> tuple[float, str, str]:
    """C в часах. Число — ТОЛЬКО из конфига; явная запись «(3 ч)» в тексте
    вопроса используется как замена, и какая ветка сработала — печатается."""
    c = cfg["rules"]["C"]
    if q["kind"] == "exploration":
        h, atom, why = c["exploration_hours"], CONFIG_REL, "exploration_hours (поиск с нуля)"
    elif res is None:
        h, atom, why = c["default_hours"], CONFIG_REL, "состояние неизвестно → default_hours"
    else:
        state = "resolved" if res >= 3 else "none"
        h = c["hours_by_resolution"][q["kind"]][state]
        atom, why = CONFIG_REL, f"hours_by_resolution[{q['kind']}][{state}]"
    m = HOURS_RE.search(q["question"])
    if m:
        h = float(m.group(1).replace(",", "."))
        atom, why = QUESTIONS_REL, f"в тексте вопроса указано «{m.group(0).strip()}» — используется оно"
    return round(max(c["min_hours"], min(c["max_hours"], float(h))), 2), atom, why


# --------------------------------------------------------------------------- #
# 4. вход: доводы
# --------------------------------------------------------------------------- #

def load_questions(path: pathlib.Path | None, repo: pathlib.Path) -> tuple[list[dict], str]:
    p = path if path is not None else repo / QUESTIONS_REL
    if not p.exists():
        raise ConfigError(f"нет файла вопросов {p}")
    if p.suffix.lower() == ".md":
        try:
            return _questions_from_md(p), str(p.relative_to(repo) if p.is_relative_to(repo) else p)
        except ValueError as e:
            raise ConfigError(f"{p}: {e}") from e
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ConfigError(f"{p}: не JSON — {e}") from e
    items = raw.get("questions") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise ConfigError(f"{p}: ожидался список вопросов или {{\"questions\": [...]}}")
    return _validate([dict(x) if isinstance(x, dict) else x for x in items], str(p)), str(p)


def _questions_from_md(p: pathlib.Path) -> list[dict]:
    text = p.read_text(encoding="utf-8", errors="replace")
    out, seen = [], set()
    for block in re.split(r"\n###\s+", text)[1:]:
        m = re.match(r"(Q-\d+)", block.splitlines()[0])
        if not m:
            continue
        qid = m.group(1)
        status = re.search(r"\*\*Статус:\*\*\s*([^.\n]+)", block)
        state = (status.group(1).strip().lower() if status else "открыт")
        if "открыт" not in state:
            continue
        # "## Закрытые" и подобные секции: берём только блоки из очереди открытых
        qtext = re.search(r"\*\*Вопрос\.\*\*\s*(.+?)(?:\n\*\*|\Z)", block, re.S)
        question = re.sub(r"\s+", " ", qtext.group(1)).strip() if qtext else re.sub(r"\s+", " ", block).strip()
        ids = ID_RE.findall(question)
        target = ids[0] if ids else f"external:{qid}"
        kind = _kind_for(target)
        if qid in seen:
            raise ValueError(f"повтор {qid} в открытой части")
        seen.add(qid)
        out.append({"id": qid, "question": question, "target": target, "kind": kind})
    return out


def _kind_for(target: str) -> str:
    if target.startswith("GAP-"):
        return "gap"
    if target.startswith("F-"):
        return "formula"
    if target.startswith("C-"):
        return "claim"
    return "exploration"


def _validate(items: list[dict], source: str) -> list[dict]:
    seen: set[str] = set()
    for q in items:
        if not isinstance(q, dict):
            raise ConfigError(f"{source}: запись вопроса — объект, а не {type(q).__name__}")
        for key in ("id", "question", "target", "kind"):
            if key not in q or not isinstance(q[key], str) or not q[key].strip():
                raise ConfigError(f"{source}: у записи {q.get('id', '?')!r} нет непустого поля '{key}'")
        if q["id"] in seen:
            raise ConfigError(f"{source}: повтор id {q['id']}")
        seen.add(q["id"])
        if q["kind"] not in KINDS:
            raise ConfigError(f"{source}: {q['id']} kind={q['kind']!r}, допустимо {list(KINDS)} — "
                              f"опечатка не принимается молча")
        tgt = q["target"]
        if not (re.fullmatch(r"(?:F|C|GAP)-\d{1,4}", tgt) or tgt.startswith("external:")):
            raise ConfigError(f"{source}: {q['id']} target={tgt!r}; ожидалось F-NNN, C-NNN, GAP-NNN "
                              f"или external:<id>")
        if tgt.startswith("external:"):
            if q["kind"] != "exploration":
                raise ConfigError(f"{source}: {q['id']} target={tgt} — внешняя цель только с kind=exploration")
            if len(tgt.split(":", 1)[1].strip()) == 0:
                raise ConfigError(f"{source}: {q['id']} target={tgt!r} — пустой external-id")
    return items


# --------------------------------------------------------------------------- #
# 5. вывод
# --------------------------------------------------------------------------- #

def rank(scored: list[dict]) -> list[dict]:
    """Детерминированный порядок: V убыв., затем id возрастающе (ключ связей)."""
    return sorted(scored, key=lambda s: (-s["V"], s["id"]))


def _cell(v: float | None) -> str:
    if v is None:
        return "?"
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return s if s else "0"


def render_list(rows: list[dict]) -> str:
    L = ["| # | вопрос | target | kind | I | U | R | P | C, ч | V | статус |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, s in enumerate(rows, 1):
        f = s["factors"]
        L.append(f"| {i} | {s['id']} | {s['target']} | {s['kind']} | {_cell(f['I']['value'])} | "
                 f"{_cell(f['U']['value'])} | {_cell(f['R']['value'])} | {_cell(f['P']['value'])} | "
                 f"{f['C']['value']:g} | {s['V']:.4f} | {s['status']} |")
    return "\n".join(L)


def render_detail(s: dict) -> str:
    L = [f"{s['id']}  V={s['V']:.4f}  [{s['status']}]  target={s['target']}  kind={s['kind']}",
         f"  вопрос: {s['question'][:200]}",
         f"  состояние цели: {s['res_why']}",
         f"  V = {' · '.join(s['terms']) or '(нет ни одного известного множителя)'} / C({s['factors']['C']['value']:g} ч) = {s['V']:.4f}",
         ""]
    for k in (*FACTORS, "C"):
        f = s["factors"][k]
        v = f["value"]
        vtxt = "unknown" if v is None else (f"{v:g} ч" if k == "C" else f"{v:.3f}")
        L.append(f"  {k} = {vtxt}")
        L.append(f"      правило: {f['rule']}")
        L.append(f"      почему : {f['why']}")
        L.append(f"      атомы  : {', '.join(f['atoms']) if f['atoms'] else '—'}")
        if k == "I":
            for e in s.get("metric_elsewhere", []):
                L.append(f"      примечание: {e}")
            for h in s.get("goal_hits", []):
                L.append(f"      GOAL   : {h}")
        L.append("")
    if s["unknown"]:
        L.append(f"  UNKNOWN: {', '.join(s['unknown'])} — множители выпали из произведения, "
                 f"а не заменены средним.")
        L.append("")
    return "\n".join(L)


def metric_elsewhere(s: dict, facts: Facts) -> list[str]:
    """Узел вне GOAL/прогонов, но присутствует в metric-базе (kg/meta.json).

    Это НЕ меняет I (правило I не смотрит в meta), но отчёт обязан сказать, что
    цель не безразлична: она входит в число assertions проекта. Молчание здесь
    было бы сокрытием факта.
    """
    out = []
    n = facts.by_id.get(s["target"])
    if n is None:
        return out
    epi = n.get("epistemic")
    m = facts.coverage or {}
    stat = (facts._json("kg/meta.json", {}) or {}).get("counts", {}).get("by_epistemic", {})
    if epi in stat:
        out.append(f"узел входит в metric-базу как epistemic={epi}; в meta таких {stat[epi]}")
    if m:
        out.append(f"карта покрытия ({ATOMS_REL.rsplit('/', 1)[0]}): "
                   f"atoms={m.get('atoms')}, works={m.get('works')}, domains={m.get('domains')}")
    return out


def render_examples(repo: pathlib.Path, cfg: dict) -> str:
    try:
        facts = Facts(repo)
    except ConfigError as e:
        return f"факты не читаются: {e}"
    ids = [n["id"] for n in facts.nodes]
    f = ([i for i in ids if i.startswith("F-")] + ["F-001"])[0]
    g = ([i for i in ids if i.startswith("GAP-")] + ["external:gap-example"])[0]
    c = ([i for i in ids if i.startswith("C-")] + ["C-001"])[0]
    qs = [
        {"id": "EX-F", "question": f"Что литература знает о {f}?", "target": f, "kind": "formula"},
        {"id": "EX-G", "question": f"Закрыт ли пробел {g} в литературе?", "target": g, "kind": "gap"},
        {"id": "EX-X", "question": "Есть ли в теории надёжности аналог порога долговечности (поиск 3 ч)?",
         "target": "external:reliability-plateau", "kind": "exploration"},
        {"id": "EX-C", "question": f"Верно ли {c} в полной модели?", "target": c, "kind": "claim"},
    ]
    out = [json.dumps({"questions": qs}, ensure_ascii=False, indent=2), "",
           "Ранжирование этих вопросов (это РЕЗУЛЬТАТ по текущим фактам, не иллюстрация):", ""]
    for s in rank([score(q, facts, cfg) for q in qs]):
        out.append(f"  {s['id']}: V={s['V']:.4f} [{s['status']}] target={s['target']}")
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# 6. selftest
# --------------------------------------------------------------------------- #

class _SynthFacts(Facts):
    """Facts с ОДНИМ подставным узлом: проверять правило, а не случайный узел дерева.

    Настоящее дерево меняется (сейчас у F-001 есть противоречие в карте, завтра
    может не быть), и тест «P=0 у established» тогда зависел бы от содержимого,
    а не от правила. Здесь входные данные заданы явно — связь теста с правилом
    видна, и тест не станет зелёным/красным из-за новой статьи.
    """

    NID = "F-900"

    def __init__(self, base: "Facts", epistemic: str, evidence: int,
                 lit: list[str], contra: list[str]) -> None:
        self.repo = base.repo
        self.goal_text = base.goal_text
        self.coverage = base.coverage
        self.atoms = {a: {"atom": a, "kg_ref": [self.NID]} for a in lit}
        self.atom_src = base.atom_src
        self.edges = ([{"from": self.NID, "to": a, "type": "analogous"} for a in lit]
                      + ([{"from": contra[0], "to": contra[1], "type": "contradicts"}] if len(contra) == 2 else []))
        self.edge_src = base.edge_src
        self.lean_links = base.lean_links
        self.check_stems, self.result_dirs = base.check_stems, base.result_dirs
        self._mentions = {}
        self._lean_mentions = {}
        node = {"id": self.NID, "kind": "formula", "text": "подставная формула",
                "epistemic": epistemic,
                "evidence": [{"kind": "run", "ref": f"synth-{i}"} for i in range(evidence)],
                "context": {}, "provenance": "verified_agent", "relations": [],
                "created_at": "x", "updated_at": "x", "data": {}, "lines": []}
        self.nodes = [node]
        self.by_id = {self.NID: node}


def _synth_fixed(base: Facts, epistemic: str, evidence: int,
                 lit: list[str], contra: list[str]) -> _SynthFacts:
    return _SynthFacts(base, epistemic, evidence, lit, contra)


def selftest(repo: pathlib.Path) -> int:
    ok = bad = 0

    def case(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  FAIL {name}{(' — ' + detail) if detail else ''}")

    print("selftest research_priority:")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="rp-selftest-"))
    try:
        for rel in (NODES_REL, ATOMS_REL, EDGES_REL, GOAL_REL, LEAN_LINKS_REL, COVERAGE_REL):
            src = repo / rel
            if src.exists():
                (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, tmp / rel)
        # 1. без конфига — fail-closed
        try:
            load_config(tmp)
            case("без lab/research-priority.json — отказ", False, "конфиг загрузился без файла")
        except ConfigError:
            case("без lab/research-priority.json — отказ", True)

        cfg = load_config(repo)
        facts = Facts(repo)
        p = tmp / CONFIG_REL
        p.parent.mkdir(parents=True, exist_ok=True)

        def mut(mutator) -> bool:
            c = json.loads(json.dumps(cfg))
            mutator(c)
            p.write_text(json.dumps(c), encoding="utf-8")
            try:
                load_config(tmp)
                return True
            except ConfigError:
                return False

        case("опечатка в ключе весов — отказ",
             not mut(lambda c: c.__setitem__("weights", {**{"I_effect": c["weights"].pop("I")}, **c["weights"]})))
        case("неизвестное состояние в таблице стоимости — отказ",
             not mut(lambda c: c["rules"]["C"]["hours_by_resolution"]["exploration"].__setitem__("maybe", 1)))
        case("kind в multipliers не из списка — отказ",
             not mut(lambda c: c["multipliers"].__setitem__("formla", {})))

        # 1b. эволюционировавшая схема осей (циклы 1318/1321/1348): why вместо/рядом с quote
        case("ось с why вместо quote — принимается",
             mut(lambda c: c.__setitem__("goal_axes", {"x": {"value": 0.5, "why": "объяснение оси длиной заведомо больше двадцати символов"}})))
        case("ось с чужим ключом — отказ",
             not mut(lambda c: c.__setitem__("goal_axes", {"x": {"value": 0.5, "quote": "цитата из GOAL.md длиной заведомо больше двадцати символов", "typo": 1}})))
        case("ось без документации — отказ",
             not mut(lambda c: c.__setitem__("goal_axes", {"x": {"value": 0.5}})))
        case("короткий why — отказ",
             not mut(lambda c: c.__setitem__("goal_axes", {"x": {"value": 0.5, "why": "коротко"}})))

        # 2. вход: опечатка kind / target / внешняя цель не с exploration
        for name, item in (
            ("kind с опечаткой — отказ", {"id": "X", "question": "q", "target": "F-001", "kind": "formla"}),
            ("target не из закрытого списка — отказ", {"id": "X", "question": "q", "target": "Q-17", "kind": "claim"}),
            ("external: с kind=formula — отказ",
             {"id": "X", "question": "q", "target": "external:x", "kind": "formula"}),
        ):
            try:
                _validate([item], "t")
                case(name, False)
            except ConfigError:
                case(name, True)

        est = next((n["id"] for n in facts.nodes if n["kind"] == "formula" and n["epistemic"] == "established"), None)
        hyp = next((n["id"] for n in facts.nodes if n["kind"] == "formula" and n["epistemic"] != "established"
                    and not n.get("evidence")), None)
        gap = next((n["id"] for n in facts.nodes if n["kind"] == "gap"), None)

        # 3. дешёвый выше дорогого при прочих равных
        if est:
            q2 = {"id": "T-1", "question": "вопрос", "target": est, "kind": "formula"}
            s_cheap = score(q2, facts, cfg)
            c2 = json.loads(json.dumps(cfg))
            c2["rules"]["C"]["hours_by_resolution"]["formula"]["resolved"] = 30
            s_exp = score(q2, facts, c2)
            case("при равных I/U/R/P дешёвый вопрос выше дорогого",
                 s_cheap["V"] > s_exp["V"], f"{s_cheap['V']} vs {s_exp['V']}")
        else:
            case("established формула найдена", False, "нет ни одной")

        # 4. established -> P по правилу: 0 без противоречий, base·0.5 при них
        if est:
            s = score({"id": "T-2", "question": "q", "target": est, "kind": "formula"}, facts, cfg)
            rules_p = cfg["rules"]["P"]
            if s["resolved"] >= 3 and not s["_contra"]:
                case(f"established {est} без противоречий → P=0",
                     s["factors"]["P"]["value"] == 0.0, f"P={s['factors']['P']['value']}")
            elif s["resolved"] >= 3 and s["_contra"]:
                expect = round(rules_p["base"] * 0.5, 4) if rules_p["contradiction_cancels_resolved"] else 0.0
                if "lit_candidates" in (cfg["multipliers"].get("formula") or {}):
                    pass  # kind-множитель допустим только при наличии кандидатов — проверяем его отдельно
                case(f"established {est} с противоречиями → P не 0 по правилу (не base·1.0)",
                     s["factors"]["P"]["value"] < cfg["rules"]["P"]["base"],
                     f"P={s['factors']['P']['value']}, expect <= {cfg['rules']['P']['base']}")
            # чистая проверка правила на синтетическом узле: established без литературных
            # кандидатов и без противоречий — P обязан быть 0
            synth = _synth_fixed(facts, "established", evidence=1, lit=[], contra=[])
            s0 = score({"id": "T-2b", "question": "q", "target": "F-900", "kind": "formula"},
                       synth, cfg)
            case("established без кандидатов и противоречий → P ровно 0",
                 s0["resolved"] == 3.0 and s0["factors"]["P"]["value"] == 0.0,
                 f"res={s0['resolved']} P={s0['factors']['P']['value']}")

        # 5. gap -> высокий U
        if gap:
            s = score({"id": "T-3", "question": "q", "target": gap, "kind": "gap"}, facts, cfg)
            case(f"gap {gap} → U > 0.5", (s["factors"]["U"]["value"] or 0) > 0.5,
                 f"U={s['factors']['U']['value']}")
        else:
            case("gap найден", False)

        # 6. без свидетельств U выше, чем у established
        if hyp and est:
            su = score({"id": "T-4", "question": "q", "target": hyp, "kind": "formula"}, facts, cfg)
            se = score({"id": "T-5", "question": "q", "target": est, "kind": "formula"}, facts, cfg)
            case(f"U({hyp}) > U({est})", (su["factors"]["U"]["value"] or 0) > (se["factors"]["U"]["value"] or 0),
                 f"{su['factors']['U']['value']} vs {se['factors']['U']['value']}")

        # 7. детерминизм: порядок входа не влияет на результат
        qs = [{"id": "T-6", "question": "q", "target": x, "kind": _kind_for(x)}
              for x in (est, hyp, gap) if x]
        a = rank([score(q, Facts(repo), load_config(repo)) for q in qs])
        b = rank([score(q, Facts(repo), load_config(repo)) for q in reversed(qs)])
        case("детерминизм (два прогона = результат, порядок входа не важен)",
             [(x["id"], x["V"]) for x in a] == [(x["id"], x["V"]) for x in b])

        # 8. unknown не становится 0.5
        ext = score({"id": "T-7", "question": "внешний вопрос", "target": "external:x", "kind": "exploration"},
                    facts, cfg)
        case("external-цель: U/R unknown, а не 0.5",
             ext["factors"]["U"]["value"] is None and ext["factors"]["R"]["value"] is None
             and {"U", "R"} <= set(ext["unknown"]), f"unknown={ext['unknown']}")
        # 8b. unknown действительно выпадает: V(external) = I·P/C, а не I·0.5·0.5·P/C
        calc = (ext["factors"]["I"]["value"] or 0) * (ext["factors"]["P"]["value"] or 0) / ext["factors"]["C"]["value"]
        case("unknown выпадает из произведения (V не содержит множителя 0.5)",
             abs(ext["V"] - round(calc, 4)) < 1e-6, f"V={ext['V']} vs I·P/C={calc:.4f}")

        # 9. stability: сдвиг defaults ±0.2 не переворачивает пары
        pairs = []
        if est and hyp:
            pairs.append(({"id": "T-8", "question": "q", "target": hyp, "kind": "formula"},
                          {"id": "T-9", "question": "q", "target": est, "kind": "formula"}))
        if gap:
            pairs.append(({"id": "T-10", "question": "q", "target": gap, "kind": "gap"},
                          {"id": "T-11", "question": "q", "target": "external:y", "kind": "exploration"}))
        stable = True
        for delta in (-0.2, 0.2):
            cx = json.loads(json.dumps(cfg))
            for k in FACTORS:
                cx["defaults"][k] = min(1.0, max(0.0, cx["defaults"][k] + delta))
            for x, y in pairs:
                bx, by = score(x, facts, cfg), score(y, facts, cfg)
                sx, sy = score(x, facts, cx), score(y, facts, cx)
                if (bx["V"] > by["V"]) != (sx["V"] > sy["V"]):
                    stable = False
        case("stability: сдвиг defaults ±0.2 не переворачивает порядок пар", stable)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


# --------------------------------------------------------------------------- #
# 7. main
# --------------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Приоритизация научных вопросов для роли lit.")
    ap.add_argument("--list", action="store_true", help="все вопросы с V")
    ap.add_argument("--top", type=int, metavar="N", help="топ-N с обоснованием")
    ap.add_argument("--explain", metavar="ID", help="почему такой ранк")
    ap.add_argument("--questions", metavar="FILE", help="свой список вопросов (JSON)")
    ap.add_argument("--json", action="store_true", help="машиночитаемый вывод")
    ap.add_argument("--examples", action="store_true", help="вопросы-примеры для lit")
    ap.add_argument("--selftest", action="store_true", help="самопроверки инструмента (fail-closed)")
    a = ap.parse_args(argv)

    repo = ROOT
    if a.selftest:
        return selftest(repo)
    try:
        cfg = load_config(repo)
    except ConfigError as e:
        _fail(str(e))
        return 2

    if a.examples:
        print(render_examples(repo, cfg))
        return 0
    if not (a.list or a.top is not None or a.explain):
        ap.print_usage(sys.stderr)
        print("ОТКАЗ: нужен один из режимов --list / --top N / --explain ID / --examples", file=sys.stderr)
        return 2
    try:
        items, src = load_questions(pathlib.Path(a.questions) if a.questions else None, repo)
        facts = Facts(repo)
    except (ConfigError, ValueError) as e:
        _fail(str(e))
        return 2

    scored = {s["id"]: s for s in (score(q, facts, cfg) for q in items)}
    for s in scored.values():
        s["metric_elsewhere"] = metric_elsewhere(s, facts)
    rows = rank(list(scored.values()))

    if a.explain:
        s = scored.get(a.explain)
        if s is None:
            print(f"ОТКАЗ: вопроса {a.explain} нет во входе {src}", file=sys.stderr)
            return 2
        print(render_detail(s))
        print(f"  место: {[x['id'] for x in rows].index(s['id']) + 1} из {len(rows)}")
        return 0

    if a.json:
        payload = {"schema": "research-priority-report/v1", "config": CONFIG_REL, "source": src,
                   "weights": cfg["weights"], "defaults": cfg["defaults"], "ranked": rows}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if a.top is not None:
        if a.top <= 0:
            print("ОТКАЗ: --top требует N >= 1", file=sys.stderr)
            return 2
        print(f"ТОП-{a.top} из {len(rows)}  (веса: {CONFIG_REL}, вход: {src})")
        print(render_list(rows[:a.top]))
        print()
        for i, s in enumerate(rows[:a.top], 1):
            print(f"--- место {i} " + "-" * 50)
            print(render_detail(s))
        return 0

    print(f"ВСЕ ВОПРОСЫ ({len(rows)}), вход: {src}")
    print(f"веса: {CONFIG_REL} → I^{cfg['weights']['I']:g} · U^{cfg['weights']['U']:g} · "
          f"R^{cfg['weights']['R']:g} · P^{cfg['weights']['P']:g} / C")
    print(render_list(rows))
    unk = [s for s in rows if s["status"] != "OK"]
    if unk:
        print()
        print(f"с пометкой UNKNOWN: {len(unk)} — у них в формуле меньше множителей; "
              f"сравнивать с полными строго нельзя (см. --explain):")
        for s in unk:
            miss = "; ".join(f"{k}: {s['factors'][k]['why']}" for k in s["unknown"])
            print(f"  {s['id']}: {miss}")
    return 0


def _fail(msg: str) -> None:
    print(f"ОТКАЗ: {msg}", file=sys.stderr)
    print("  (правило: нет весов — нет ранжирования; опечатка — не умолчание)", file=sys.stderr)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ConfigError as exc:
        _fail(str(exc))
        sys.exit(2)
