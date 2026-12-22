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


def design_manifest(repo: pathlib.Path, bundle_id: str) -> dict | None:
    """Паспорт бандла — `docs/designs/EXP-<ID>-F1.json`.

    Зачем это здесь. Прежняя версия считала «есть ли артефакт» по именам файлов РЯДОМ с
    бандлом. Для линии CW это ложь в обе стороны: драйвер у неё `verdicts_cwlin.py` (не `.rs`),
    предрегистрация лежит как `predictions_cwlin.json` (не `PREREG*`), и оба записаны в
    дизайне путём и sha256. Замерено 04.12: для `CWLIN` прежний счётчик давал
    `prereg=False, driver=False` при живых файлах. Поэтому паспорт читается из дизайна, и
    каждый артефакт обязан совпасть по sha256 — «названо» ≠ «есть».
    """
    path = repo / "docs/designs" / f"EXP-{bundle_id}-F1.json"
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    out = {"path": str(path.relative_to(repo)), "driver": False, "prereg": False,
           "literature_refs": 0, "theorem_refs": 0}
    rep = doc.get("reproducibility") or {}
    driver, want = rep.get("driver"), rep.get("driver_sha256")
    if isinstance(driver, str) and isinstance(want, str):
        f = repo / driver
        out["driver"] = f.is_file() and sha256(f) == want
    pre = doc.get("prereg") or {}
    pp, ps = pre.get("path"), pre.get("sha256")
    if isinstance(pp, str) and isinstance(ps, str):
        f = repo / pp
        out["prereg"] = f.is_file() and sha256(f) == ps
    out["literature_refs"] = len((doc.get("context") or {}).get("literature_refs") or [])
    out["theorem_refs"] = len((doc.get("lean_context") or {}).get("theorem_refs") or [])
    return out



def verdict_status(value) -> str:
    """Один вердикт контроля в нормальном виде.

    Три формы живут в дереве, и все три — факт, а не долг: строка (`"fires": "pass"`),
    объект со `status` (дизайн v2) и объект с булевым `pass` (линия CWREP).
    """
    if isinstance(value, str):
        return value.strip().lower()
    if isinstance(value, dict):
        status = value.get("status")
        if isinstance(status, str):
            return status.strip().lower()
        passed = value.get("pass")
        if isinstance(passed, bool):
            return "pass" if passed else "fail"
    return "unknown"


CONTROL_KEYS = ("fires", "silent", "specific", "sham")
CONTROL_OK = ("pass", "not_applicable")


def controls_verdict_from_run(repo: pathlib.Path, bundle_id: str, experiment: str | None) -> tuple[bool, str]:
    """Вердикты контролей могут жить не в объявлении, а в артефакте прогона.

    Замерено 04.12 на линии CW: `lab/workcells/experiments/results/CWLIN/controls.json` объявляет
    контроли ДО прогона (`what`, `expected`, `pass_rule`) и поля `status` в нём нет вообще —
    по построению. Вердикты лежат в `results/experiments/EXP-2026-4121/run-cwlin.json` в
    `summary.controls_status` по каждой сети. Прежняя метрика искала `status` в объявлении,
    поэтому `with_controls_pass` был 0 из 19 при живых и пройденных контролях. Это не «долг
    проекта», это слепота метрики (P-149).
    """
    root = repo / "results/experiments"
    found = []
    if root.is_dir():
        named, other = [], []
        for d in sorted(root.iterdir()):
            if not d.is_dir():
                continue
            for f in sorted(d.glob("run-*.json")):
                if bundle_id.lower() not in f.name.lower():
                    continue
                try:
                    doc = json.loads(f.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                summary = doc.get("summary") or {}
                maps = []
                flat = summary.get("controls_status")
                if isinstance(flat, dict) and flat:
                    maps.append(flat)
                grouped = summary.get("controls")
                if isinstance(grouped, dict) and any(k in grouped for k in CONTROL_KEYS):
                    maps.append({"_single": grouped})
                if maps:
                    (named if experiment and d.name == experiment else other).append((f, maps))
        # Сначала артефакт из объявленного прогона, иначе — единственный по имени бандла:
        # объявление может ссылаться на каталог, которого уже нет после переименования задачи.
        found = named or other
    if not found:
        return False, "none"
    checked = 0
    for f, maps in found:
        for status in maps:
            for network, values in status.items():
                if not isinstance(values, dict):
                    return False, str(f.relative_to(repo)) + " (форма не та)"
                seen = [verdict_status(values.get(k)) for k in CONTROL_KEYS]
                if not all(v in CONTROL_OK for v in seen):
                    return False, str(f.relative_to(repo)) + ":" + str(network)
                checked += 1
    if not checked:
        return False, "none"
    return True, str(found[0][0].relative_to(repo)) + " (" + str(checked) + " сетей)"


PASSPORTS = "lab/state/experiment-passports"
TRUSTED_LEVELS = {"independently_reproduced", "trusted_reproduced"}


def passport_trust(repo: pathlib.Path, bundle_id: str) -> str:
    """Ступень доверия из паспорта эксперимента (`tools/experiment_passport.py --write`).

    Пока паспортов не написано ни одного — честный ответ `none`, а не «наверное, проверено».
    """
    # P-155: `tools/experiment_passport.py` пишет паспорт под именем `PASS-<id дизайна>.json`,
    # то есть `PASS-EXP-DQ7V-F1.json`, а метрика искала `DQ7V.json` и не находила ничего.
    # Ступень доверия существовала, нога «независимый прогон» не могла включиться ни разу.
    for name in (bundle_id + ".json", bundle_id.lower() + ".json",
                 "PASS-EXP-" + bundle_id + "-F1.json", "PASS-" + bundle_id + ".json"):
        f = repo / PASSPORTS / name
        if f.is_file():
            try:
                doc = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return "none"
            level = doc.get("trust_level")
            return str(level) if isinstance(level, str) else "none"
    return "none"


def finding_document(repo: pathlib.Path, bundle_id: str) -> str | None:
    """Документ-свидетельство, если он ссылается на дизайн этого бандла.

    Замерено 04.12.2026: у `CWLIN` свидетельство ЕСТЬ — `docs/FINDING-EXP-2026-4121.md`, и в нём
    прямым текстом `**Дизайн:** docs/designs/EXP-CWLIN-F1.json`. Метрика его не видела, потому что
    искала `FINDING*` рядом с бандлом (`lab/workcells/experiments/results/CWLIN/`), а документ
    назван по номеру прогона, не по имени семейства. Это тот же класс, что драйвер `.py` и
    предрегистрация `predictions_*.json`: измеряли расположение, а не существование.

    Ссылка проверяется по существу: файл обязан быть в индексе git и содержать идентификатор
    дизайна `EXP-<ID>-F1`. Обе стороны: убрать из документа строку с дизайном — нога пропадает.
    """
    design_id = f"EXP-{bundle_id}-F1"
    docs = repo / "docs"
    if not docs.is_dir():
        return None
    listed = set()
    try:
        out = subprocess.run(["git", "ls-files", "docs/FINDING-*.md"], cwd=repo,
                             capture_output=True, text=True, timeout=20, check=False)
        if out.returncode == 0:
            listed = {line.strip() for line in out.stdout.splitlines() if line.strip()}
    except (OSError, subprocess.SubprocessError):
        listed = set()
    for f in sorted(docs.glob("FINDING-*.md")):
        rel = str(f.relative_to(repo))
        # В индексе — значит в истории; untracked документ чужим агентом не засчитываем.
        if listed and rel not in listed:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if design_id in text:
            return rel
    return None


ANCHOR_DIR = "literature/anchors"
ANCHOR_OK = {"verified", "quote_verified"}


def anchors_by_design(repo: pathlib.Path) -> dict:
    """Проверенные литературные якоря по дизайнам, из машинного артефакта лит-аудита.

    Зачем. До 05.12 нога «литературный якорь» считала ЗАПИСИ в `design.json.context.literature_refs`,
    то есть заявку, а не проверку. Аудит линии CW (`literature/anchors/CW-anchors.json`) показал,
    насколько это разные вещи: записей 5, подтверждённых дословной цитатой — 0, одна запись
    приписана не тем авторам (Schilling 2019 не существует, содержание принадлежит Hordijk, Steel
    & Dittrich 2018), одна вообще не является ссылкой. Считать заявку якорем — тот же класс, что
    считать имя файла артефактом (P-149, P-151).
    """
    out: dict = {}
    d = repo / ANCHOR_DIR
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.json")):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for entry in doc.get("anchors") or []:
            design = entry.get("design")
            if not isinstance(design, str):
                continue
            slot = out.setdefault(design, {"verified": 0, "unverified": 0, "artifact": str(f.relative_to(repo))})
            status = str(entry.get("quote_status") or "unresolved").strip().lower()
            if status in ANCHOR_OK:
                slot["verified"] += 1
            else:
                slot["unverified"] += 1
    return out


def claim_legs(repo: pathlib.Path, bundle: dict, anchors: dict | None = None) -> dict:
    """Четыре ноги утверждения — дословно по `M-131`: формализация, свидетельство,
    независимый прогон, литературный якорь. Плюс `checked` — качество свидетельства
    (контроли прошли и есть артефакт ревью), но это не нога, а условие его силы.
    """
    anchors = anchors if anchors is not None else anchors_by_design(repo)
    manifest = bundle.get("manifest") or {}
    trust = passport_trust(repo, bundle["id"])
    witness_doc = finding_document(repo, bundle["id"])
    design_path = "docs/designs/EXP-" + bundle["id"] + "-F1.json"
    audit = anchors.get(design_path) or {}
    verified = int(audit.get("verified", 0))
    unverified = int(audit.get("unverified", 0))
    if verified:
        anchor_state = "verified"
    elif unverified:
        anchor_state = "unverified"
    elif manifest.get("literature_refs"):
        anchor_state = "unchecked"
    else:
        anchor_state = "none"
    return {
        "formalization": bool(manifest.get("theorem_refs")),
        "witness": bool(bundle["legs"].get("finding")) or bool(witness_doc),
        "witness_source": witness_doc or ("bundle" if bundle["legs"].get("finding") else "none"),
        "independent_run": trust in TRUSTED_LEVELS,
        "literature_anchor": verified > 0,
        "literature_anchor_state": anchor_state,
        "literature_anchor_artifact": audit.get("artifact"),
        "checked": bool(bundle["controls_pass"]) and bool(bundle["review"]),
        "trust_level": trust,
    }


def bundle_report(path: pathlib.Path, repo: pathlib.Path | None = None) -> dict:
    repo = repo or REPO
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
    controls_source = "none"
    declared_experiment = None
    for name in files:
        if re.match(r"^controls.*\.json$", name, re.IGNORECASE):
            try:
                sc = json.loads((path / name).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(sc.get("experiment"), str):
                declared_experiment = sc["experiment"]
            vals = [verdict_status(sc.get(k)) for k in CONTROL_KEYS if k in sc]
            if len(vals) == 4 and all(v in CONTROL_OK for v in vals):
                controls_ok = True
                controls_source = name
    if not controls_ok:
        controls_ok, controls_source = controls_verdict_from_run(repo, path.name, declared_experiment)
    review = any(re.search(r"^review.*\.json$", n, re.IGNORECASE) for n in files)
    manifest = design_manifest(repo, path.name)
    legs = dict(present)
    if manifest:
        legs["driver"] = present["driver"] or manifest["driver"]
        legs["prereg"] = present["prereg"] or manifest["prereg"]
    # `complete` ОБЯЗАН включать controls_pass и review. Прежняя формула
    # `all(present.values())` считала бандл полным, если рядом лежит controls.json —
    # даже когда контроль провален, и даже без ревью. Это fail-open в самой метрике,
    # которой измеряется `M-131` (записано как P-149).
    return {
        "id": path.name,
        "files": len(files),
        "present": present,
        "legs": legs,
        "manifest": manifest,
        "complete": all(legs.values()) and controls_ok and review,
        "review": review,
        "controls_pass": controls_ok,
        "controls_source": controls_source,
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
    """P-172: интеграция — это УЗЕЛ с этим источником, а не совпадение имени в тексте.

    Раньше метрика искала id бандла ПОДСТРОКОЙ в nodes.jsonl: имена вроде CAPMEAS не
    встречаются ни в одном узле, поэтому покрытие всегда было 0 — при 427 узлах
    экспериментов в графе. Теперь проверяется провенанс: у узла в data.source должен
    стоять путь этой сдачи (results/experiments/<id>/...). Рёбра считаются отдельно
    (`bundles_linked`), потому что связь с утверждением — следующий шаг, и мешать эти
    два числа значило бы снова получить «ноль, который ничего не объясняет».
    """
    path = repo / "kg/nodes.jsonl"
    if not path.exists():
        return {"available": False, "nodes": 0, "bundles_mentioned": 0,
                "bundles_linked": 0, "missing": [b["id"] for b in bundles]}
    CLAIM_KINDS = {"supports", "refutes", "qualifies", "predicted_by", "contradicts",
                   "tests", "measures"}
    sources, linked = set(), set()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            node = json.loads(line)
        except Exception:
            continue
        src = str((node.get("data") or {}).get("source") or "")
        if not src:
            continue
        sources.add(src)
        # «Связан» — это ребро К УТВЕРЖДЕНИЮ, а не любое ребро вообще: `has_data`
        # говорит лишь о том, что мы сохранили файл, и не делает эксперимент знанием.
        # Иначе число росло бы от одной записи данных (та же ошибка, что и подстрока).
        if any((rel or {}).get("type") in CLAIM_KINDS for rel in (node.get("relations") or [])):
            linked.add(src)
    def belongs(src: str, bundle_id: str) -> bool:
        # сегмент пути, а не подстрока: иначе CAPMEAS совпал бы с CAPMEAS2 и наоборот
        return ("/" + bundle_id + "/") in ("/" + src)

    mentioned = [b["id"] for b in bundles if any(belongs(s, b["id"]) for s in sources)]
    linked_ids = [b["id"] for b in bundles if any(belongs(s, b["id"]) for s in linked)]
    # P-176: клейм-связь нельзя мерить только по 21 каталогу `lab/workcells/...`:
    # сдачи живут в ДВУХ деревьях, и мост «сдача → утверждение» применяется к
    # results/experiments/<ID>/ тоже. Иначе связь есть, а число её не видит.
    claim_dirs, linked_dirs = set(), set()
    for rel_root in ("lab/workcells/experiments/results", "results/experiments"):
        base = repo / rel_root
        if not base.is_dir():
            continue
        for d in base.iterdir():
            if not d.is_dir():
                continue
            prefix = "/" + d.name + "/"
            if any(prefix in ("/" + s) for s in sources):
                claim_dirs.add(d.name)
            if any(prefix in ("/" + s) for s in linked):
                linked_dirs.add(d.name)
    return {"available": True, "nodes": len(path.read_text(encoding="utf-8", errors="replace").splitlines()),
            "bundles_mentioned": len(mentioned), "bundles_linked": len(linked_ids),
            "missing": [b["id"] for b in bundles if b["id"] not in mentioned],
            "unlinked": [b["id"] for b in bundles if b["id"] not in linked_ids],
            "submissions": len(claim_dirs), "submissions_with_claim_edge": len(linked_dirs),
            "submissions_without_claim_edge": sorted(claim_dirs - linked_dirs)}


def measure(repo: pathlib.Path = REPO) -> dict:
    results_dir = repo / "lab/workcells/experiments/results"
    bundles = [bundle_report(p, repo) for p in sorted(results_dir.iterdir()) if p.is_dir()] if results_dir.exists() else []
    anchors = anchors_by_design(repo)
    for b in bundles:
        b["claim_legs"] = claim_legs(repo, b, anchors)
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
        "with_design": sum(1 for b in bundles if b["manifest"]),
        "legs_formalization": sum(1 for b in bundles if b["claim_legs"]["formalization"]),
        "legs_witness": sum(1 for b in bundles if b["claim_legs"]["witness"]),
        "legs_independent_run": sum(1 for b in bundles if b["claim_legs"]["independent_run"]),
        "legs_literature_anchor": sum(1 for b in bundles if b["claim_legs"]["literature_anchor"]),
        "legs_literature_anchor_unverified": sum(
            1 for b in bundles if b["claim_legs"]["literature_anchor_state"] == "unverified"),
        "legs_literature_anchor_unchecked": sum(
            1 for b in bundles if b["claim_legs"]["literature_anchor_state"] == "unchecked"),
        "bundles_claim_complete": sum(1 for b in bundles if all(
            b["claim_legs"][k] for k in ("formalization", "witness", "independent_run", "literature_anchor"))),
        "with_verified_driver": sum(1 for b in bundles if b["legs"]["driver"]),
        "with_literature_anchor": sum(1 for b in bundles if b["manifest"] and b["manifest"]["literature_refs"] > 0),
        "with_lean_formalization": sum(1 for b in bundles if b["manifest"] and b["manifest"]["theorem_refs"] > 0),
        "known_outcome": sum(1 for b in bundles if b["scientific_outcome"] != "unknown"),
        "prereg_before_run_coverage": round(cover("prereg") / n, 4) if n else None,
        "review_coverage": round(sum(1 for b in bundles if b["review"]) / n, 4) if n else None,
        "raw_coverage": round(cover("raw") / n, 4) if n else None,
        "kg_integration_coverage": round(kg["bundles_mentioned"] / n, 4) if n and kg["available"] else None,
        "kg_claim_links": kg.get("bundles_linked"),
        "kg_submissions": kg.get("submissions"),
        "kg_claim_edges": kg.get("submissions_with_claim_edge"),
        "kg_claim_link_coverage": (round(kg["bundles_linked"] / n, 4)
                                   if n and kg["available"] else None),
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
        "| complete bundles (prereg+finding+deviations+controls+raw+analysis+driver, controls PASS, review present) | " + str(m["bundles_complete"]) + " | " + str(m["bundles"]) + " |",
        "| with a design passport (`docs/designs/EXP-<ID>-F1.json`) | " + str(m["with_design"]) + " | " + str(m["bundles"]) + " |",
        "| driver verified by sha256 through the passport | " + str(m["with_verified_driver"]) + " | " + str(m["bundles"]) + " |",
        "| with a literature anchor in the design | " + str(m["with_literature_anchor"]) + " | " + str(m["bundles"]) + " |",
        "| with a Lean formalization (`lean_context.theorem_refs` non-empty) | " + str(m["with_lean_formalization"]) + " | " + str(m["bundles"]) + " |",
        "| claim legs (M-131): formalization / witness / independent run / literature anchor | "
        + str(m["legs_formalization"]) + " / " + str(m["legs_witness"]) + " / "
        + str(m["legs_independent_run"]) + " / " + str(m["legs_literature_anchor"]) + " | " + str(m["bundles"]) + " |",
        "| claims with all four legs (the `M-131` number) | " + str(m["bundles_claim_complete"]) + " | " + str(m["bundles"]) + " |",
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
        # `complete` теперь требует ещё controls PASS и artifact ревью. В фикстуре ревью
        # есть только у DQ1A — значит полный бандл ровно один. Прежнее ожидание 4
        # закрепляло fail-open: бандл без ревью считался полным (P-149).
        assert m["bundles_complete"] == 1, m["bundles_complete"]
        assert m["with_controls_pass"] == 4, m["with_controls_pass"]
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

        # ОБЕ СТОРОНЫ ДЛЯ НОВЫХ ПРАВИЛ: (а) артефакт ревью добавляет полноту,
        # (б) провал контроля её снимает.
        (results / "DQ1B" / "review.json").write_text("{}", encoding="utf-8")
        m3 = measure(root)
        assert m3["bundles_complete"] == 2, m3["bundles_complete"]
        (results / "DQ1B" / "controls.json").write_text(
            json.dumps({"fires": {"status": "fail"}, "silent": {"status": "pass"},
                        "specific": {"status": "pass"}, "sham": {"status": "pass"}}),
            encoding="utf-8")
        m4 = measure(root)
        assert m4["bundles_complete"] == 1, m4["bundles_complete"]
        assert m4["with_controls_pass"] == 3, m4["with_controls_pass"]

        # КОНТРОЛИ ИЗ АРТЕФАКТА ПРОГОНА: объявление без `status` вовсе не значит «провал».
        # DQ1B: controls.json без статусов + run-артефакт с вердиктами -> зачёт; порча вердикта -> снятие.
        (results / "DQ1B" / "controls.json").write_text(
            json.dumps({"schema": "dq/v1", "fires": {"what": "x"}, "silent": {"what": "x"},
                        "specific": {"what": "x"}, "sham": {"what": "x"}}), encoding="utf-8")
        run_dir = root / "results/experiments/EXP-TEST-1"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "run-dq1b.json").write_text(json.dumps({
            "summary": {"controls_status": {"net1": {"fires": "pass", "silent": "pass",
                                                     "specific": "not_applicable", "sham": "pass"}}}
        }), encoding="utf-8")
        m7 = measure(root)
        by7 = {b["id"]: b for b in m7["bundle_detail"]}
        assert by7["DQ1B"]["controls_pass"], by7["DQ1B"]
        assert "run-dq1b.json" in by7["DQ1B"]["controls_source"], by7["DQ1B"]["controls_source"]
        (run_dir / "run-dq1b.json").write_text(json.dumps({
            "summary": {"controls": {"fires": {"pass": False, "note": "x"},
                                     "silent": {"pass": True}, "specific": {"pass": True},
                                     "sham": {"pass": True}}}
        }), encoding="utf-8")
        m8 = measure(root)
        by8 = {b["id"]: b for b in m8["bundle_detail"]}
        assert not by8["DQ1B"]["controls_pass"], by8["DQ1B"]

        # ПАСПОРТ: драйвер и предрегистрация вне бандла засчитываются ТОЛЬКО по sha256.
        # DQ1C и DQ1D уже полные? Нет — у них нет ревью; поэтому проверяем ровно `legs`.
        outside = root / "docs/designs"
        outside.mkdir(parents=True, exist_ok=True)
        (results / "DQ1C" / "driver.rs").unlink()
        (results / "DQ1C" / "PREREG-DQ.md").unlink()
        driver = root / "somewhere/driver_c.py"
        driver.parent.mkdir(parents=True, exist_ok=True)
        driver.write_text("print(1)", encoding="utf-8")
        import hashlib as _h
        (outside / "EXP-DQ1C-F1.json").write_text(json.dumps({
            "reproducibility": {"driver": "somewhere/driver_c.py",
                                "driver_sha256": _h.sha256(driver.read_bytes()).hexdigest()},
            "prereg": {"path": "somewhere/driver_c.py",
                       "sha256": _h.sha256(driver.read_bytes()).hexdigest()},
            "context": {"literature_refs": ["a", "b"]},
        }), encoding="utf-8")
        m5 = measure(root)
        by_id = {b["id"]: b for b in m5["bundle_detail"]}
        assert by_id["DQ1C"]["legs"]["driver"] and by_id["DQ1C"]["legs"]["prereg"], by_id["DQ1C"]
        assert by_id["DQ1C"]["manifest"]["literature_refs"] == 2
        assert m5["with_literature_anchor"] == 1, m5["with_literature_anchor"]
        assert m5["with_lean_formalization"] == 0
        # (в) подмена содержимого драйвера обязана снять зачёт
        driver.write_text("print(2)", encoding="utf-8")
        m6 = measure(root)
        by_id6 = {b["id"]: b for b in m6["bundle_detail"]}
        assert not by_id6["DQ1C"]["legs"]["driver"], by_id6["DQ1C"]
        assert not by_id6["DQ1C"]["legs"]["prereg"], by_id6["DQ1C"]

        # СВИДЕТЕЛЬСТВО ПО ССЫЛКЕ НА ДИЗАЙН: документ в docs/, названный по номеру прогона,
        # засчитывается бандлу, если в нём назван идентификатор дизайна и он в индексе git.
        (root / "docs").mkdir(parents=True, exist_ok=True)
        finding = root / "docs/FINDING-EXP-9001.md"
        finding.write_text("**Дизайн:** docs/designs/EXP-DQ1C-F1.json\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=root, check=False)
        subprocess.run(["git", "add", "docs/FINDING-EXP-9001.md"], cwd=root, check=False)
        m_w = measure(root)
        by_w = {b["id"]: b for b in m_w["bundle_detail"]}
        assert by_w["DQ1C"]["claim_legs"]["witness"], by_w["DQ1C"]["claim_legs"]
        assert by_w["DQ1C"]["claim_legs"]["witness_source"] == "docs/FINDING-EXP-9001.md"
        assert not by_w["DQ1A"]["claim_legs"]["witness_source"] == "docs/FINDING-EXP-9001.md"
        # обратная сторона: убрать ссылку на дизайн — нога свидетельства пропадает
        finding.write_text("ничего про этот дизайн\n", encoding="utf-8")
        m_w2 = measure(root)
        by_w2 = {b["id"]: b for b in m_w2["bundle_detail"]}
        assert by_w2["DQ1C"]["claim_legs"]["witness_source"] == "bundle", by_w2["DQ1C"]["claim_legs"]

        # ЛИТЕРАТУРНЫЙ ЯКОРЬ: заявка в дизайне больше не считается проверкой.
        good = root / "literature/anchors"
        good.mkdir(parents=True, exist_ok=True)
        (good / "t.json").write_text(json.dumps({"anchors": [
            {"design": "docs/designs/EXP-DQ1A-F1.json", "quote_status": "verified"},
        ]}), encoding="utf-8")
        m_a = measure(root)
        by_a = {b["id"]: b for b in m_a["bundle_detail"]}
        assert by_a["DQ1A"]["claim_legs"]["literature_anchor"], by_a["DQ1A"]["claim_legs"]
        assert by_a["DQ1A"]["claim_legs"]["literature_anchor_state"] == "verified"
        (good / "t.json").write_text(json.dumps({"anchors": [
            {"design": "docs/designs/EXP-DQ1A-F1.json", "quote_status": "unresolved"},
        ]}), encoding="utf-8")
        m_b = measure(root)
        by_b = {b["id"]: b for b in m_b["bundle_detail"]}
        assert not by_b["DQ1A"]["claim_legs"]["literature_anchor"], by_b["DQ1A"]["claim_legs"]
        assert by_b["DQ1A"]["claim_legs"]["literature_anchor_state"] == "unverified"
        assert m_b["legs_literature_anchor"] == 0 and m_b["legs_literature_anchor_unverified"] == 1

        # НОГИ УТВЕРЖДЕНИЯ: независимый прогон берётся из паспорта, а не из надежды.
        passports = root / "lab/state/experiment-passports"
        passports.mkdir(parents=True, exist_ok=True)
        (passports / "DQ1A.json").write_text(json.dumps({"trust_level": "mechanically_checked"}), encoding="utf-8")
        m9 = measure(root)
        by9 = {b["id"]: b for b in m9["bundle_detail"]}
        assert not by9["DQ1A"]["claim_legs"]["independent_run"], by9["DQ1A"]["claim_legs"]
        assert m9["legs_independent_run"] == 0, m9["legs_independent_run"]
        (passports / "DQ1A.json").write_text(json.dumps({"trust_level": "independently_reproduced"}), encoding="utf-8")
        m10 = measure(root)
        by10 = {b["id"]: b for b in m10["bundle_detail"]}
        assert by10["DQ1A"]["claim_legs"]["independent_run"], by10["DQ1A"]["claim_legs"]
        assert m10["legs_independent_run"] == 1, m10["legs_independent_run"]
        assert by10["DQ1A"]["claim_legs"]["witness"], by10["DQ1A"]["claim_legs"]

        # P-155, вторая сторона: тот же паспорт, но под тем именем, которое создаёт
        # `tools/experiment_passport.py` (`PASS-EXP-<ID>-F1.json`). Низкая ступень — ноги нет,
        # высокая — нога есть. Проверяется именно реальное имя файла, а не удобное.
        (passports / "DQ1A.json").unlink()
        real = passports / "PASS-EXP-DQ1A-F1.json"
        real.write_text(json.dumps({"trust_level": "self_reported"}), encoding="utf-8")
        by11 = {b["id"]: b for b in measure(root)["bundle_detail"]}
        assert not by11["DQ1A"]["claim_legs"]["independent_run"], by11["DQ1A"]["claim_legs"]
        real.write_text(json.dumps({"trust_level": "independently_reproduced"}), encoding="utf-8")
        m12 = measure(root)
        by12 = {b["id"]: b for b in m12["bundle_detail"]}
        assert by12["DQ1A"]["claim_legs"]["independent_run"], by12["DQ1A"]["claim_legs"]
        assert m12["legs_independent_run"] == 1, m12["legs_independent_run"]

        md = render_md(m, "abc123")
        assert "Experimenter metrics" in md
    print("selftest: OK (bundle coverage, complete needs controls+review both ways, passport by sha256 both ways, passport file name P-155 both ways, series stop both ways, KG coverage, gates)")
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
