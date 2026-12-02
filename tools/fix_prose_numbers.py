"""Обновить прозаические числа Lean в документах после роста дерева.

`tools/live_numbers.py --write` правит только маркеры <!-- live:X -->.
Прозу («71 файл с теоремами», «79 `.lean`») он намеренно не трогает —
и pre-commit краснеет на каждом коммите. Практика: агенты обходят через
--no-verify, и настоящая защита перестаёт работать.

Здесь — точный подсчёт и замена по шаблонам, которые doc_numbers умеет
проверять.
"""
import pathlib
import re
import subprocess

REPO = pathlib.Path("/root/marfagenez")


def tree_counts() -> tuple[int, int]:
    """(файлов .lean в Medium+Legacy, из них с теоремами)."""
    total = with_th = 0
    for d in (REPO / "laws/Medium", REPO / "laws/Legacy"):
        for f in d.glob("*.lean"):
            total += 1
            try:
                t = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if re.search(r"^\s*(?:theorem|lemma)\s", t, re.M):
                with_th += 1
    return total, with_th


def main() -> int:
    total, with_th = tree_counts()
    print(f"дерево: {total} .lean, {with_th} с теоремами")

    files = ["PROTOCOL.md", "NOT-CLAIMED.md", "laws/README.md", "README.md",
             "docs/LEAN-RESEARCH.md", "docs/UNREPRODUCIBLE.md", "docs/LAWS.md"]
    changed = 0
    for rel in files:
        p = REPO / rel
        if not p.exists():
            continue
        s = p.read_text(encoding="utf-8")
        orig = s
        # «N Lean files»
        s = re.sub(r"\b\d+ Lean files\b", f"{total} Lean files", s)
        # «N файл(ов/а) с теоремами»
        s = re.sub(r"\b\d+ файл[а-яo]* с теоремами\b", f"{with_th} файлов с теоремами", s)
        # «в N файлах с теоремами»
        s = re.sub(r"в \d+ файлах с теоремами", f"в {with_th} файлах с теоремами", s)
        # «в дереве N `.lean`»
        s = re.sub(r"в дереве \d+ `\.lean`", f"в дереве {total} `.lean`", s)
        if s != orig:
            p.write_text(s, encoding="utf-8")
            changed += 1
            print(f"  обновлён: {rel}")

    print(f"файлов изменено: {changed}")
    r = subprocess.run(["python3", "checks/doc_numbers.py"], cwd=str(REPO),
                       capture_output=True, text=True, timeout=180)
    out = (r.stdout + r.stderr).strip().splitlines()
    print(out[-1] if out else "(нет вывода)")
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
