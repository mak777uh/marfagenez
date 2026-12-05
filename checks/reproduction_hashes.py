#!/usr/bin/env python3
"""Хеши воспроизведения: `hashes_match: true` обязано быть числом, а не словом.

Зачем отдельный прибор. Ступень доверия `independently_reproduced` в паспорте
эксперимента (`tools/experiment_passport.py`) держится на трёх полях файла
`reproduction.json`: `independent_build`, `hashes_match: true` и
`reproduced_by != author`. Нога «независимый прогон» у трёх утверждений
(`DQ7L`, `DQ7V`, `DQ7X` — ровно те, на которых стоит `M-131`) включена именно
поэтому. Но `hashes_match` — это ПИСЬМО, а не измерение: в дереве нет ни одной
проверки, которая пересчитывает `deposited_sha256` из `artifacts[]` (замер
05.12.2026: `grep -rln deposited_sha256 checks/ tools/` — пусто). Значит запись
может разойтись с байтами, и никто об этом не узнает.

Правила (закрытый список):

  H0  `hashes_match: true` без `artifacts[]` или без `deposited_sha256`
      у каждой записи -> КРАСНО: утверждение без проверяемого числа
  H1  файл из `artifacts[].file` обязан существовать в каталоге сдачи
  H2  sha256 файла обязан совпасть с `deposited_sha256`
      (печатаются оба значения — читателю видно, что именно сравнили)
  H3  `reproduced_by` обязан быть непустым: «воспроизвёл никто» — не воспроизведение
  H4  при `independent_build: true` обязан быть назван `clone` — место сборки,
      отдельное от авторского; иначе «независимая сборка» ничем не подтверждена
  H5  `reproduced_at` обязан быть в виде ISO-8601 (дата без времени — не запись)

Прибор ничего не чинит и ничего не удаляет: он называет расхождение поимённо.

    python3 checks/reproduction_hashes.py            # живое дерево
    python3 checks/reproduction_hashes.py --json
    python3 checks/reproduction_hashes.py --selftest # обе стороны, на tmp-дереве

Коды возврата:

  0  зелено: все объявленные хеши пересчитаны и совпали
  1  КРАСНО: есть нарушения, перечислены поимённо
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUNDLE_ROOTS = ("lab/workcells/experiments/results", "results/experiments")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def reproduction_files(root: pathlib.Path) -> list[pathlib.Path]:
    out: list[pathlib.Path] = []
    for rel in BUNDLE_ROOTS:
        base = root / rel
        if base.is_dir():
            out.extend(sorted(p for p in base.glob("*/reproduction.json") if p.is_file()))
    return out


def check_one(path: pathlib.Path) -> dict:
    bundle_dir = path.parent
    name = bundle_dir.name
    problems: list[str] = []
    files_checked = 0
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"bundle": name, "path": str(path), "problems": [f"{name}: H9 файл не читается: {exc}"],
                "files_checked": 0, "declared": None}

    declared = doc.get("hashes_match")
    artifacts = doc.get("artifacts") or []
    if declared is True:
        if not artifacts:
            problems.append(f"{name}: H0 объявлено hashes_match=true, а artifacts[] пуст — "
                            "утверждение без проверяемого числа")
        for art in artifacts:
            if not isinstance(art, dict):
                problems.append(f"{name}: H0 запись artifacts[] не объект")
                continue
            rel = art.get("file")
            want = art.get("deposited_sha256")
            if not rel:
                problems.append(f"{name}: H0 в artifacts[] запись без file")
                continue
            if not isinstance(want, str) or not HEX64.match(want):
                problems.append(f"{name}: H0 у {rel} нет deposited_sha256 (64 hex) — "
                                "сверять нечего")
                continue
            target = bundle_dir / rel
            if not target.is_file():
                problems.append(f"{name}: H1 файл {rel} из artifacts[] отсутствует в каталоге сдачи")
                continue
            got = sha256_file(target)
            files_checked += 1
            if got != want:
                problems.append(f"{name}: H2 {rel} — записано {want[:16]}…, пересчитано {got[:16]}…")

    reproduced_by = doc.get("reproduced_by")
    if not isinstance(reproduced_by, str) or not reproduced_by.strip():
        problems.append(f"{name}: H3 reproduced_by пуст — «воспроизвёл никто»")

    if doc.get("independent_build") is True:
        clone = doc.get("clone")
        if not isinstance(clone, str) or not clone.strip():
            problems.append(f"{name}: H4 independent_build=true, но clone не назван")

    when = doc.get("reproduced_at")
    if not isinstance(when, str) or not ISO.match(when):
        problems.append(f"{name}: H5 reproduced_at {when!r} не ISO-8601 с временем")

    return {"bundle": name, "path": str(path), "problems": problems,
            "files_checked": files_checked, "declared": declared}


def report(root: pathlib.Path) -> dict:
    paths = reproduction_files(root)
    rows = [check_one(p) for p in paths]
    problems = [p for row in rows for p in row["problems"]]
    return {
        "root": str(root),
        "reproductions": len(paths),
        "files_checked": sum(row["files_checked"] for row in rows),
        "declared_matches": sum(1 for row in rows if row["declared"] is True),
        "problems": problems,
        "by_bundle": [{"bundle": row["bundle"], "problems": len(row["problems"]),
                       "files_checked": row["files_checked"]} for row in rows],
    }


def selftest() -> int:
    """Обе стороны на tmp-дереве: чистая запись зелёная, каждая подмена красная."""
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        base = root / BUNDLE_ROOTS[0] / "PROBE"
        base.mkdir(parents=True)
        (base / "run.csv").write_text("a,b\n1,2\n", encoding="utf-8")
        good_sha = sha256_file(base / "run.csv")

        def write(doc: dict) -> None:
            (base / "reproduction.json").write_text(json.dumps(doc), encoding="utf-8")

        clean = {"independent_build": True, "hashes_match": True, "reproduced_by": "probe-agent",
                 "reproduced_at": "2026-12-05T09:22:43Z", "clone": "/root/repro-probe",
                 "artifacts": [{"file": "run.csv", "deposited_sha256": good_sha}]}
        write(clean)
        r = report(root)
        if r["problems"]:
            failures.append("clean case should be green: " + str(r["problems"]))
        if r["files_checked"] != 1:
            failures.append("clean case should check 1 file, got " + str(r["files_checked"]))

        # H2: байты изменились после записи хеша
        (base / "run.csv").write_text("a,b\n1,3\n", encoding="utf-8")
        r = report(root)
        if not any("H2" in p for p in r["problems"]):
            failures.append("tampered bytes must be H2: " + str(r["problems"]))
        (base / "run.csv").write_text("a,b\n1,2\n", encoding="utf-8")

        # H0: слово без числа
        write({**clean, "artifacts": []})
        r = report(root)
        if not any("H0" in p for p in r["problems"]):
            failures.append("hashes_match without artifacts must be H0: " + str(r["problems"]))

        # H1: файла нет
        write({**clean, "artifacts": [{"file": "absent.csv", "deposited_sha256": good_sha}]})
        r = report(root)
        if not any("H1" in p for p in r["problems"]):
            failures.append("absent artifact must be H1: " + str(r["problems"]))

        # H3/H4/H5: нет того, кто воспроизвёл; сборка не названа; дата без времени
        write({"independent_build": True, "hashes_match": True, "reproduced_by": "",
               "reproduced_at": "2026-12-05",
               "artifacts": [{"file": "run.csv", "deposited_sha256": good_sha}]})
        r = report(root)
        for code in ("H3", "H4", "H5"):
            if not any(code in p for p in r["problems"]):
                failures.append(f"missing {code}: " + str(r["problems"]))

        # чистая запись возвращается в зелёное
        write(clean)
        r = report(root)
        if r["problems"]:
            failures.append("restored clean case must be green: " + str(r["problems"]))

    if failures:
        print("reproduction_hashes --selftest: КРАСНОЕ")
        for f in failures:
            print("  -", f)
        return 1
    print("reproduction_hashes --selftest: зелено (6 случаев, обе стороны)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    root = ROOT
    for i, arg in enumerate(argv):
        if arg == "--root" and i + 1 < len(argv):
            root = pathlib.Path(argv[i + 1])
    rep = report(root)
    if "--json" in argv:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"записей воспроизведения: {rep['reproductions']}, "
              f"объявлено hashes_match: {rep['declared_matches']}, "
              f"пересчитано файлов: {rep['files_checked']}")
        for row in rep["by_bundle"]:
            mark = "ok  " if row["problems"] == 0 else "RED "
            print(f"  {mark} {row['bundle']}: файлов {row['files_checked']}, нарушений {row['problems']}")
        for p in rep["problems"]:
            print("  RED ", p)
    if rep["problems"]:
        print(f"reproduction_hashes: КРАСНОЕ — объявленные хеши не совпали с байтами: "
              f"нарушений {len(rep['problems'])}")
        return 1
    print("reproduction_hashes: зелено — каждый объявленный хеш пересчитан и совпал")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
