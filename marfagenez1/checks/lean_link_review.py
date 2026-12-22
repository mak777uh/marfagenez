#!/usr/bin/env python3
"""checks/lean_link_review.py — ревью реестра связей «формула ↔ Lean».

## Зачем

`lab/lean-formula-links.json` утверждает, что декларация `laws/**` формализует
запись формулы. До 08.12 из 103 связей основной секции `links` 95 были
`unreviewed`: граф держал Lean на семи связях, а остальные не открывал никто.
Аудит 02.12 поймал 187 связей класса «имя совпало — модель другая», поэтому
прибор не пытается судить о математике: он держит то, что проверяется машиной,
и падает закрытым на четырёх дефектах.

    E1 декларация принятой связи не найдена в laws/**     (fail-closed)
    E2 дубликат пары (formula_id, declaration)
    E3 у связи нет поля `file` (путь декларации)
    E4 статус broken/revoked без причины (пустой review_note)

`file` — не украшение: `laws/Legacy/InsuranceBounds.lean` объявлен внутри
`namespace Medium`, поэтому имя `Medium.insurance_error_bound` не говорит, где
искать декларацию. Пока поля не было, Legacy-лейн в реестре был невидим (B5).

E1 и E2 — красное для ЛЮБОЙ секции: принятая связь и дубликат не бывают
«историей». E3 — красное для секции `links` (основной реестр) и для любой
записи с принятым статусом; секции `adjacent`/`weaker` — история «та же тема,
другая модель», и поле там не требуется (это названо, а не забыто).

Обход `laws/**` берётся из `checks/lean_refs.py` (`law_files`), чтобы два
прибора не расходились в том, какие файлы считаются частью `laws/`.

## Запуск

    python3 checks/lean_link_review.py
    python3 checks/lean_link_review.py --selftest
    python3 checks/lean_link_review.py --json
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import lean_refs  # noqa: E402  — тот же обход laws/**, что у моста реестров
import lean_graph  # noqa: E402 — семантический граф формула ↔ Lean

ROOT = HERE.parent
LINKS = ROOT / "lab" / "lean-formula-links.json"
LAWS = ROOT / "laws"

SECTIONS = ("links", "weaker", "adjacent")
ACCEPTED = {"main_accepted", "accepted", "steward_reviewed"}
WITH_REASON = {"broken", "revoked", "rejected"}
#: Причина короче этого — не причина, а отговорка («нет»).
MIN_REASON = 20

DECL_RE = re.compile(
    r"^\s*(?:@\[[^\]]*\]\s*)?(?:noncomputable\s+|private\s+|protected\s+|partial\s+|unsafe\s+)*"
    r"(?:theorem|lemma|def|abbrev|structure|class|instance)\s+([A-Za-z0-9_'!.]+)")
NS_RE = re.compile(r"^\s*namespace\s+([A-Za-z0-9_.']+)")


def declaration_index(laws_dir: Path) -> dict[str, list[tuple[str, int, str]]]:
    """Имя декларации -> [(путь, строка, накопленные namespace)] по laws/**."""
    index: dict[str, list[tuple[str, int, str]]] = {}
    if not laws_dir.is_dir():
        return index
    for path in lean_refs.law_files(laws_dir):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = str(path.relative_to(laws_dir.parent))
        spaces: list[str] = []
        for lineno, line in enumerate(text.splitlines(), 1):
            ns = NS_RE.match(line)
            if ns:
                spaces.append(ns.group(1))
            decl = DECL_RE.match(line)
            if decl:
                index.setdefault(decl.group(1), []).append((rel, lineno, ".".join(spaces)))
    return index


def find_declaration(declaration: str, index) -> tuple[str, int] | None:
    """`Medium.X.y` -> (путь, строка) с учётом namespace; иначе первый тёзка по имени."""
    parts = declaration.split(".")
    short, ns = parts[-1], ".".join(parts[:-1])
    hits = index.get(short, [])
    if not hits:
        return None
    for rel, lineno, flat in hits:
        if not ns:
            return rel, lineno
        if flat == ns or flat.endswith("." + ns) or ns.endswith("." + flat):
            return rel, lineno
    rel, lineno, _ = hits[0]
    return rel, lineno


def run(links_path: Path, laws_dir: Path) -> tuple[int, list[str], dict]:
    try:
        data = json.loads(links_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL реестр не читается: {links_path}: {exc}")
        return 2, [str(exc)], {}
    index = declaration_index(laws_dir)
    problems: list[str] = []
    checked = 0
    seen: dict[tuple[str, str], str] = {}
    accepted_checked = 0
    with_file = 0

    for section in SECTIONS:
        for link in data.get(section, []) or []:
            checked += 1
            fid = str(link.get("formula_id", "?"))
            decl = str(link.get("declaration", "?"))
            status = str(link.get("review_status", ""))
            name = f"{fid} {decl}"
            # E2: дубликат пары в любой секции
            key = (fid, decl)
            if key in seen:
                problems.append(f"E2 {name}: дубликат (formula_id, declaration) — уже есть в секции {seen[key]}")
            else:
                seen[key] = section
            # E3: поле file
            rel_file = link.get("file")
            if rel_file:
                with_file += 1
            elif section == "links" or status in ACCEPTED:
                problems.append(f"E3 {name}: нет поля `file` (путь декларации в laws/)")
            # E4: broken/revoked без причины
            if status in WITH_REASON:
                reason = str(link.get("review_note", "") or "").strip()
                if len(reason) < MIN_REASON:
                    problems.append(f"E4 {name}: статус {status}, но причина пустая или короче {MIN_REASON} символов")
            # E1: декларация существует
            if status in ACCEPTED:
                accepted_checked += 1
                found = find_declaration(decl, index)
                if found is None:
                    problems.append(f"E1 {name}: декларация НЕ найдена в laws/** (статус {status})")
                    continue
                if rel_file and found[0] != rel_file:
                    problems.append(
                        f"E1 {name}: поле `file`={rel_file}, а декларация объявлена в {found[0]}:{found[1]}")
                elif rel_file:
                    path = laws_dir.parent / rel_file
                    try:
                        if decl.split(".")[-1] not in path.read_text(encoding="utf-8", errors="replace"):
                            problems.append(f"E1 {name}: в {rel_file} нет имени {decl.split('.')[-1]}")
                    except OSError:
                        problems.append(f"E1 {name}: файл {rel_file} не читается")

    semantic_report = None
    if links_path.resolve() == LINKS.resolve() and laws_dir.resolve() == LAWS.resolve():
        # The existing preflight invokes this script in quick/all. Run the deeper
        # semantic graph check here so it cannot remain a green, uncalled tool.
        index_path, index_error = lean_graph.ensure_index()
        if index_path is None:
            detail = index_error or "unknown index build failure"
            problems.append(f"E5 semantic Lean graph: pinned index unavailable: {detail}")
            semantic_report = {"ok": False, "errors": [{"code": "E014", "detail": detail}], "warnings": []}
        else:
            try:
                head = lean_graph.current_head()
                semantic_report = lean_graph.validate(
                    lean_graph.load_json(index_path),
                    lean_graph.load_json(lean_graph.LINKS),
                    lean_graph.load_formulas(lean_graph.NODES),
                    lean_graph.registered_kinds(),
                    head,
                    head,
                    strict=False,
                )
                for item in semantic_report.get("errors", []):
                    problems.append(
                        f"E5 semantic Lean graph {item.get('code', 'unknown')}: "
                        f"{item.get('detail', 'no detail')}"
                    )
            except (OSError, ValueError, TypeError, RuntimeError) as exc:
                problems.append(f"E5 semantic Lean graph: validator failed closed: {exc}")
                semantic_report = {
                    "ok": False,
                    "errors": [{"code": "E015", "detail": str(exc)}],
                    "warnings": [],
                }

    review = data.get("review") if isinstance(data.get("review"), dict) else {}
    links = data.get("links") or []
    reviewed = sum(1 for r in links if r.get("review_status") != "unreviewed")
    print(f"связи: проверено {checked}, с полем file {with_file}, принятых проверено {accepted_checked}")
    print(f"декларации laws/**: имён {len(index)}; ревью основной секции: reviewed {reviewed}/{len(links)}")
    if semantic_report is not None:
        print(
            "семантический граф Lean: "
            f"ok={semantic_report.get('ok')}, "
            f"errors={len(semantic_report.get('errors', []))}, "
            f"warnings={len(semantic_report.get('warnings', []))}"
        )
    for p in problems:
        print(f"FAIL {p}")
    stats = {
        "checked": checked,
        "with_file": with_file,
        "accepted_checked": accepted_checked,
        "links_total": len(links),
        "links_reviewed": reviewed,
        "problems": len(problems),
        "declarations": len(index),
        "semantic_graph": (
            {
                "ok": bool(semantic_report.get("ok")),
                "errors": len(semantic_report.get("errors", [])),
                "warnings": len(semantic_report.get("warnings", [])),
            }
            if semantic_report is not None
            else None
        ),
    }
    if not problems:
        print("Реестр связей формула ↔ Lean: принятые декларации существуют, дубликатов нет, file на месте")
    return (1 if problems else 0), problems, stats


def _registry(links, weaker=(), adjacent=(), review=None) -> dict:
    return {
        "schema": "lean-formula-links/v1",
        "links": list(links),
        "weaker": list(weaker),
        "adjacent": list(adjacent),
        "review": review or {},
    }


def _link(decl, fid="F-001", status="main_accepted", rel_file="laws/Medium/Good.lean", note="проверено"):
    rec = {"formula_id": fid, "declaration": decl, "relation": "formalizes", "review_status": status,
           "assumptions": ["x : ℝ"], "review_note": note}
    if rel_file:
        rec["file"] = rel_file
    return rec


def selftest() -> int:
    ok = True

    def case(title: str, links, expect_red: bool, expect_code: str, laws_files: dict[str, str],
             weaker=(), adjacent=(), expect_rc2: bool = False):
        nonlocal ok
        with tempfile.TemporaryDirectory(prefix="lean-link-review-") as tmp:
            root = Path(tmp)
            laws = root / "laws"
            laws.mkdir()
            for rel, body in laws_files.items():
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(body, encoding="utf-8")
            reg = root / "links.json"
            reg.write_text(json.dumps(_registry(links, weaker, adjacent), ensure_ascii=False), encoding="utf-8")
            rc, problems, _ = run(reg, laws)
            if expect_rc2:
                good = rc == 2
            elif expect_red:
                good = rc == 1 and any(p.startswith(expect_code) for p in problems)
            else:
                good = rc == 0 and not problems
        print(f"  {'ok  ' if good else 'FAIL'} {title}")
        ok = ok and good

    good_laws = {"laws/Medium/Good.lean": "namespace Medium\n\ntheorem survivor : True := trivial\n\nend Medium\n"}
    clean = [_link("Medium.survivor"), _link("Medium.other", fid="F-002")]
    clean_laws = dict(good_laws)
    clean_laws["laws/Medium/Good.lean"] += "\ntheorem other : True := trivial\n"
    case("чистое состояние зелёное", clean, False, "", clean_laws)

    ghost = [_link("Medium.survivor"), _link("Medium.ghost", fid="F-002")]
    case("E1: принятая связь на несуществующую декларацию краснеет по имени",
         ghost, True, "E1 F-002 Medium.ghost", clean_laws)

    dup = [_link("Medium.survivor"), _link("Medium.survivor", fid="F-001")]
    case("E2: дубликат (formula_id, declaration) краснеет", dup, True, "E2 F-001 Medium.survivor", clean_laws)

    nofile = [_link("Medium.survivor", rel_file=None)]
    case("E3: связь без поля file краснеет", nofile, True, "E3 F-001 Medium.survivor", clean_laws)

    noreason = [_link("Medium.survivor", status="broken", note="")]
    case("E4: broken без причины краснеет", noreason, True, "E4 F-001 Medium.survivor", clean_laws)

    reasoned = [_link("Medium.survivor", status="broken", note="ПРИЧИНА: декларация формулирует другую модель")]
    case("E4-обратная сторона: broken с причиной зелёный", reasoned, False, "", clean_laws)

    wrongfile = [_link("Medium.survivor", rel_file="laws/Medium/Elsewhere.lean")]
    case("E1: file указывает не туда, где объявлена декларация", wrongfile, True, "E1 F-001 Medium.survivor",
         dict(clean_laws, **{"laws/Medium/Elsewhere.lean": "namespace Medium\n-- пусто\nend Medium\n"}))

    history = [_link("Medium.survivor")]
    case("история (weaker без file) не краснеет",
         history, False, "",
         clean_laws,
         weaker=[{"formula_id": "F-003", "declaration": "Medium.survivor", "relation": "weaker_case",
                  "review_status": "unreviewed", "review_note": ""}])

    with tempfile.TemporaryDirectory(prefix="lean-link-review-") as tmp:
        broken_json = Path(tmp) / "links.json"
        broken_json.write_text("{не json", encoding="utf-8")
        rc, _, _ = run(broken_json, Path(tmp) / "laws")
        good = rc == 2
        print(f"  {'ok  ' if good else 'FAIL'} нечитаемый реестр — rc=2 (судить нельзя)")
        ok = ok and good

    semantic_rc = lean_graph.selftest()
    semantic_ok = semantic_rc == 0
    print(f"  {'ok  ' if semantic_ok else 'FAIL'} semantic graph validator selftest")
    ok = ok and semantic_ok
    print(f"selftest: {'ok' if ok else 'провал'}")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    rc, problems, stats = run(LINKS, LAWS)
    if "--json" in argv:
        print(json.dumps(stats, ensure_ascii=False))
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
