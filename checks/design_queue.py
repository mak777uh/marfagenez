#!/usr/bin/env python3
"""checks/design_queue.py — очередь дизайнов существует в git (T9 плана 02.12).

## Зачем

T9 требовал: «`docs/designs/` целиком untracked» исправить и удержать. Приёмка плана
состояла из двух критериев, и оба оказались плохими: первый (`git status --porcelain --
docs/designs/` пуст) не имеет прибора вовсе, второй («каждая спека, упомянутая в
`DESIGN-QUEUE.md`, существует») **вакуумный** — в `DESIGN-QUEUE.md` ноль упоминаний файлов
из `docs/designs/`, поэтому он истинен при любом содержимом каталога (P-064).

Хуже: `git status --porcelain` возвращает rc=0 и в чистом, и в грязном состоянии,
различает только пустота вывода. Проверка, написанная как `git status ... && echo OK`,
всегда зелёная.

## Правило

1. Каждый файл в `docs/designs/` (кроме `README.md`) обязан быть **в индексе git**:
   спека, которая лежит только на диске, при чистом клоне утрачивается.
2. Каждый `*.json`, упомянутый в `docs/designs/README.md` или в `docs/DESIGN-QUEUE.md`,
   обязан существовать: ссылка на несуществующую спеку — обещание, которого нет.
3. Обе стороны печатаются числом: файлов на диске / в git, упомянуто / отсутствует.

## Использование

    python3 checks/design_queue.py            # rc=1 при расхождении (по умолчанию --check)
    python3 checks/design_queue.py --json     # то же машинно
    python3 checks/design_queue.py --selftest # временное дерево: оба правила краснеют
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]
DESIGNS = pathlib.Path("docs") / "designs"
REF_FILES = (pathlib.Path("docs") / "designs" / "README.md",
             pathlib.Path("docs") / "DESIGN-QUEUE.md")
MENTION = re.compile(r"(?<![A-Za-z0-9_.\-/])[A-Za-z0-9_.\-/]+\.json(?!l|[A-Za-z0-9_\-])")


def _git(args: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                              text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None


def tracked_files(root: pathlib.Path, rel: pathlib.Path) -> set[str] | None:
    """Файлы под rel, известные индексу git. None — git недоступен."""
    r = _git(["ls-files", "--", rel.as_posix()], root)
    if r is None or r.returncode != 0:
        return None
    prefix = rel.as_posix().rstrip("/") + "/"
    return {line[len(prefix):] for line in r.stdout.splitlines() if line.startswith(prefix)}


def measure(root: pathlib.Path) -> dict:
    designs = root / DESIGNS
    on_disk = sorted(p.name for p in designs.iterdir() if p.is_file()) if designs.is_dir() else []
    tracked = tracked_files(root, DESIGNS)
    tracked = None if tracked is None else {t for t in tracked if "/" not in t}

    mentioned: dict[str, list[str]] = {}
    for rel in REF_FILES:
        p = root / rel
        if not p.exists():
            continue
        for name in MENTION.findall(p.read_text(encoding="utf-8", errors="replace")):
            if "/" in name:
                # Путь с каталогом (literature/map/atoms.json) — не спека: он живёт
                # там, где написан. Искать его basename в docs/designs значит
                # объявлять битой живую ссылку.
                if not (root / name).exists():
                    mentioned.setdefault(name, []).append(rel.as_posix())
                continue
            mentioned.setdefault(name, []).append(rel.as_posix())

    # README.md — описание каталога, а не спека: он и сам живёт на диске, и не обязан
    # быть спекой. Всё остальное — вход очереди.
    specs = [n for n in on_disk if n != "README.md"]
    untracked = [n for n in specs if tracked is not None and n not in tracked]
    missing_refs = sorted(n for n in mentioned if n not in on_disk)
    return {
        "specs": specs, "on_disk": on_disk, "tracked": tracked,
        "untracked": untracked, "mentioned": mentioned, "missing_refs": missing_refs,
    }


def check(root: pathlib.Path, as_json: bool = False) -> int:
    m = measure(root)
    problems: list[str] = []
    if m["tracked"] is None:
        problems.append("git недоступен: проверить принадлежность спек индексу нечем")
    problems += [f"спека {n} лежит на диске, но не в индексе git" for n in m["untracked"]]
    problems += [f"ссылка на {n} ({', '.join(m['mentioned'][n])}), а файла нет"
                 for n in m["missing_refs"]]

    if as_json:
        print(json.dumps({"specs": len(m["specs"]),
                          "tracked": 0 if m["tracked"] is None else len(m["tracked"]),
                          "untracked": m["untracked"],
                          "mentioned": len(m["mentioned"]),
                          "missing_refs": m["missing_refs"],
                          "problems": len(problems)}, ensure_ascii=False, sort_keys=True))
        return 1 if problems else 0

    print(f"спек на диске: {len(m['specs'])}; "
          f"из них в индексе git: {'нет данных' if m['tracked'] is None else len(m['tracked'])}")
    print(f"спек упомянуто в README/DESIGN-QUEUE: {len(m['mentioned'])}, "
          f"отсутствует: {len(m['missing_refs'])}")
    if problems:
        for p in problems:
            print(f"  WRONG {p}")
        print(f"РАСХОЖДЕНИЙ: {len(problems)}")
        return 1
    print("Очередь дизайнов в git: все спеки в индексе, все ссылки разрешаются.")
    return 0


def selftest() -> int:
    ok = bad = 0

    def chk(name: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "docs" / "designs").mkdir(parents=True)
        (root / "docs" / "designs" / "EXP-2026-0001.json").write_text("{}\n", encoding="utf-8")
        (root / "docs" / "designs" / "README.md").write_text(
            "Спеки: `EXP-2026-0001.json` и `literature/map/atoms.json`.\n", encoding="utf-8")
        if _git(["init", "-q"], root) is None:
            print("  SELFTEST: git недоступен")
            return 1
        _git(["add", "docs/designs/EXP-2026-0001.json"], root)
        (root / "literature" / "map").mkdir(parents=True)
        (root / "literature" / "map" / "atoms.json").write_text("{}\n", encoding="utf-8")
        chk("чистое дерево: спека в индексе, ссылки разрешаются", check(root) == 0)
        chk("путь с каталогом не считается спекой",
            measure(root)["missing_refs"] == [])
        (root / "docs" / "designs" / "README.md").write_text(
            "Спеки: `EXP-2026-0001.json`, `EXP-2026-9999.json`.\n", encoding="utf-8")
        chk("битая ссылка ловится (EXP-2026-9999.json)",
            any("EXP-2026-9999.json" in p for p in measure(root)["missing_refs"]))
        (root / "docs" / "designs" / "EXP-2026-0002.json").write_text("{}\n", encoding="utf-8")
        chk("спека вне индекса ловится", measure(root)["untracked"] == ["EXP-2026-0002.json"])
        chk("и делает вердикт красным", check(root) == 1)
        _git(["add", "docs/designs/EXP-2026-0002.json"], root)
        (root / "docs" / "designs" / "README.md").write_text(
            "Спеки: `EXP-2026-0001.json`, `EXP-2026-0002.json`.\n", encoding="utf-8")
        chk("после добавления в индекс и снятия битой ссылки — зелено", check(root) == 0)
        chk("--json печатает числа", check(root, as_json=True) == 0)
        chk("в чужих деревьях git не путается",
            measure(root)["specs"] == ["EXP-2026-0001.json", "EXP-2026-0002.json"])

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Очередь дизайнов в git: спеки и ссылки на них")
    ap.add_argument("--check", action="store_true", help="пройти и покраснеть при расхождении (по умолчанию)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    return check(REPO, as_json=a.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
