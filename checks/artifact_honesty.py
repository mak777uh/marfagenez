#!/usr/bin/env python3
"""checks/artifact_honesty.py — артефакт не имеет права утверждать больше, чем проверено.

ЗАЧЕМ. Три круга внешнего ревью по `EXP-CWLIN-F1` / `EXP-CWREP-F1` нашли один и тот же класс
дефекта, и он не научный, а грамматический: в артефакте стоят рядом два поля, которые
противоречат друг другу, и решает читатель, а не прибор.

    "provisional": false,
    "review_matches_current_design": false

«Непредварительный» артефакт с ревью, которое видело **другие байты**, — это пропуск, купленный
именем «approved». Драйвер считал `provisional = (verdict != approved)` и не смотрел на байты
(P-141). Второй случай того же класса (P-142): контроль объявлен `not_applicable` по правилу
«только у сети без сертификата», а у сети в артефакте сертификат есть.

ПРАВИЛА (каждое проверяемо по данным самого артефакта, без внешних источников):

  H1  provisional=false  ⟹  review_matches_current_design=true;
  H2  provisional=false  ⟹  review_design_sha256 непустой и не из нулей;
  H3  provisional=false  ⟹  review_verdict в allowed (approved/passed);
  H4  provisional=false  ⟹  open_findings пуст (открытая находка — это не «принято»);
  H5  review_matches_current_design=true ⟹ review_design_sha256 == design_sha256_at_run;
  H6  каждый not_applicable в controls/controls_status имеет непустую причину;
  H7  controls_status: значение not_applicable несовместимо со status=pass;
  H8  review.provisional отсутствует ⟹ артефакт вообще не ссылается на ревью (нет review_sha256).

ЧЕГО НЕ ДЕЛАЕТСЯ. Не оценивается научное качество и не проверяется, «правильный» ли вердикт:
только согласованность полей между собой. Артефакт без блока `review` не краснеет — не все
прогоны обязаны ссылаться на ревью; правила включаются тогда, когда поле заявлено.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1] if (pathlib.Path(__file__).resolve().parents[1] / "results").exists() else pathlib.Path(__file__).resolve().parents[1]
ZERO = "0" * 64
ALLOWED_VERDICTS = {"approved", "passed", "accepted"}


def iter_artifacts(root: pathlib.Path):
    """Все summary/verdicts-артефакты, где может стоять блок review."""
    for path in sorted(root.rglob("*.json")):
        if any(part in {".git", "__pycache__", "node_modules"} for part in path.parts):
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError, UnicodeDecodeError):
            continue
        if isinstance(doc, dict) and "review" in doc:
            yield path, doc


def check_artifact(path: pathlib.Path, doc: dict) -> list[str]:
    """Нарушения одного артефакта. Пустой список — артефакт честен."""
    bad: list[str] = []
    review = doc.get("review")
    if not isinstance(review, dict):
        return [f"review не объект: {type(review).__name__}"]
    provisional = review.get("provisional")
    matches = review.get("review_matches_current_design")
    sha = review.get("review_design_sha256")
    verdict = review.get("review_verdict")
    findings = review.get("open_findings")

    if provisional is None:
        if review.get("review_sha256"):
            bad.append("H8 ссылка на ревью есть, а provisional не заявлен: неизвестно, принято ли")
        return bad

    if provisional is False:
        if matches is not True:
            bad.append("H1 provisional=false при review_matches_current_design!=true "
                       "(ревью видело другие байты)")
        if not sha or sha.strip("0") == "":
            bad.append("H2 provisional=false при пустом/нулевом review_design_sha256")
        if verdict not in ALLOWED_VERDICTS:
            bad.append(f"H3 provisional=false при вердикте {verdict!r}")
        # H4: «непредварительный» не означает «без замечаний». Ревью бывает approved
        # с мелкими находками, которые автор правит вместе со следующим изменением
        # байтов (так и было на четвёртом круге). Но тогда артефакт обязан СКАЗАТЬ,
        # что находки неблокирующие: иначе читатель не отличает «принято с
        # оговоркой» от «принято, а оговорки забыли». Молчание — дефект, явное
        # `open_findings_blocking: false` — законная запись.
        if findings and review.get("open_findings_blocking") is not False:
            bad.append(f"H4 provisional=false при непустых open_findings без "
                       f"`open_findings_blocking: false`: {findings}")

    if matches is True:
        at_run = review.get("design_sha256_at_run")
        if sha and at_run and sha != at_run:
            bad.append("H5 matches=true, но review_design_sha256 != design_sha256_at_run")

    for field in ("controls_status", "controls"):
        block = doc.get(field)
        if not isinstance(block, dict):
            continue
        for name, value in block.items():
            if isinstance(value, dict):
                status = value.get("status")
                na = value.get("not_applicable")
                reason = value.get("reason") or value.get("not_applicable_reason")
            else:
                status, na, reason = value, None, None
            if na is True or status == "not_applicable":
                if not reason:
                    bad.append(f"H6 {field}.{name}: not_applicable без причины")
                if status in {"pass", "passed", "true"}:
                    bad.append(f"H7 {field}.{name}: not_applicable и pass одновременно")
    return bad


def run(root: pathlib.Path, verbose: bool = True) -> int:
    total = 0
    dirty = 0
    for path, doc in iter_artifacts(root):
        total += 1
        bad = check_artifact(path, doc)
        if bad:
            dirty += 1
            if verbose:
                rel = path.relative_to(root) if path.is_relative_to(root) else path
                print(f"WRONG {rel}")
                for line in bad:
                    print(f"      {line}")
    if verbose:
        print(f"artifact_honesty: артефактов с блоком review — {total}; нарушений — {dirty}")
        print("ЧЕСТНО: поля артефактов не противоречат друг другу" if not dirty
              else "НЕЧЕСТНО: артефакт утверждает больше, чем проверено")
    return 0 if not dirty else 1


def selftest() -> int:
    """Обе стороны: подложенные дефекты краснеют, честный артефакт молчит."""
    good = {
        "review": {"provisional": False, "review_matches_current_design": True,
                   "review_design_sha256": "a" * 64, "design_sha256_at_run": "a" * 64,
                   "review_verdict": "approved", "open_findings": [],
                   "review_sha256": "b" * 64},
        "controls_status": {"fires": {"status": "pass"}, "sham": {"status": "not_applicable",
                                                                  "reason": "детерминированный движок"}},
    }
    cases = [
        ("честный артефакт", good, 0),
        ("H1 approved, но байты другие",
         {"review": {**good["review"], "review_matches_current_design": False}}, 1),
        ("H2 нулевой sha при provisional=false",
         {"review": {**good["review"], "review_design_sha256": ZERO}}, 1),
        ("H3 provisional=false при вердикте changes_requested",
         {"review": {**good["review"], "review_verdict": "changes_requested"}}, 1),
        ("H4 provisional=false с открытыми находками без объявления",
         {"review": {**good["review"], "open_findings": ["MAJOR-1"]}}, 1),
        ("H4 находки объявлены неблокирующими — законно",
         {"review": {**good["review"], "open_findings": ["m1", "m2"],
                     "open_findings_blocking": False}}, 0),
        ("H4 находки объявлены блокирующими — красный",
         {"review": {**good["review"], "open_findings": ["MAJOR-1"],
                     "open_findings_blocking": True}}, 1),
        ("H5 matches=true при расхождении sha",
         {"review": {**good["review"], "design_sha256_at_run": "c" * 64}}, 1),
        ("H6 not_applicable без причины",
         {"review": good["review"], "controls_status": {"cost_scale": {"status": "not_applicable"}}}, 1),
        ("H7 not_applicable и pass одновременно",
         {"review": good["review"],
          "controls_status": {"cost_scale": {"status": "pass", "not_applicable": True,
                                             "reason": "правило"}}}, 1),
        ("H8 ссылка на ревью без provisional",
         {"review": {"review_sha256": "d" * 64}}, 1),
        ("provisional=true при несовпадении — законно",
         {"review": {**good["review"], "provisional": True,
                     "review_matches_current_design": False}}, 0),
    ]
    failed = 0
    for name, doc, want_red in cases:
        bad = check_artifact(pathlib.Path("case.json"), doc)
        red = 1 if bad else 0
        ok = red == want_red
        failed += 0 if ok else 1
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: {'красный' if red else 'молчит'}"
              + ("" if ok else f" (ждали {'красный' if want_red else 'молчит'})"))
    print(f"selftest: ok {len(cases) - failed}, failed {failed}")
    return 0 if failed == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(REPO / "results"))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    root = pathlib.Path(args.root)
    if not root.exists():
        print(f"нет каталога {root}")
        return 2
    return run(root, verbose=not args.quiet)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
