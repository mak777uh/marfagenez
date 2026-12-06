#!/usr/bin/env python3
"""doc_links.py v2 -- ссылка на несуществующий файл = нарушенное обещание.

v1: относительные .md-ссылки вида ](путь.md) обязаны разрешаться.
v2 (AUD-T2): то же для backtick-путей репозитория (`docs/….md`, `checks/….py`,
`tools/….sh`, ...) — но ТОЛЬКО в описательных документах (витрина): планы, аудиты,
журналы и воркеллы легитимно упоминают ещё не созданные файлы, их не сканируем.
Redirect-семантика allow-файла: запись `src :: мёртвый -> живой` обязана указывать
существующий новый путь — голое «знаем, что мёртвый» больше не принимается.

--selftest: обе стороны на синтетическом дереве (чистое -> green; подложенный
мёртвый backtick-путь -> red; redirect на несуществующий путь -> red).
"""
import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LINK = re.compile(r"\]\(([A-Za-z0-9_./-]+\.md)(?:#[^)]*)?\)")
BT = re.compile(
    r"`((?:docs|checks|tools|lab|laws|core|papers|results)"
    r"/[A-Za-z0-9_./-]+\.(?:md|py|sh|rs|json|jsonl|toml|txt))`")
SKIP = {"node_modules", ".git", ".lake", "target", "results", "scratch",
        "workcells", "plans", "audit", "designs", "briefings"}
ALLOW = pathlib.Path(__file__).resolve().parent / "doc_links_allow.txt"


def markdown_files(root):
    for p in root.rglob("*.md"):
        if any(part in SKIP for part in p.parts):
            continue
        yield p


def backtick_scope(root):
    """Витрина: описательные документы верхнего уровня. Планы, аудиты, журналы
    и широкая docs/ легитимно упоминают примеры и будущие файлы — их красный не ловит."""
    names = ["README.md", "PROTOCOL.md", "AGENTS.md", "laws/README.md",
             "docs/STATUS.md", "docs/RESEARCH-STATE.md"]
    return [root / n for n in names if (root / n).exists()]


def parse_allow(path):
    """(мн-во старых записей, список redirect-троек (src, dead, new)).
    Формат redirect: `src :: мёртвый -> живой` — новый путь обязан существовать."""
    plain, redirects = set(), []
    if not path.exists():
        return plain, redirects
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "::" in line:
            left, right = line.split("::", 1)
            if "->" in right:
                dead, new = right.split("->", 1)
                redirects.append((left.strip(), dead.strip(), new.strip()))
        else:
            plain.add(line)
    return plain, redirects


def run(root, allow_path=ALLOW):
    plain, redirects = parse_allow(allow_path)
    known, broken, bt_broken = [], [], []
    for p in markdown_files(root):
        text = p.read_text(encoding="utf-8", errors="ignore")
        rel = str(p.relative_to(root))
        for target in LINK.findall(text):
            if target.startswith(("http://", "https://")):
                continue
            path = (p.parent / target).resolve()
            if not path.exists():
                key = rel + " -> " + target
                if key in plain:
                    known.append(key)
                    continue
                hint = [q for q in root.rglob(pathlib.Path(target).name) if q.is_file()][:1]
                broken.append((rel, target, str(hint[0].relative_to(root)) if hint else ""))
        if p not in backtick_scope(root):
            continue
        for target in set(BT.findall(text)):
            for cand in (root / target, p.parent / target):
                if cand.exists():
                    break
            else:
                key = rel + " bt " + target
                redir = next((n for s, dead, n in redirects
                              if s == rel and dead == target), None)
                if redir is not None:
                    if not (root / redir).exists():
                        bt_broken.append((rel, target,
                                          f"redirect указывает на несуществующий {redir}"))
                    continue
                if key in plain:
                    known.append(key)
                    continue
                hint = [q for q in root.rglob(pathlib.Path(target).name) if q.is_file()][:1]
                bt_broken.append((rel, target,
                                  str(hint[0].relative_to(root)) if hint else ""))
    total = broken + bt_broken
    if not total:
        print("ссылки в документации: все относительные .md и backtick-пути витрины "
              "разрешаются" + ((" (известных мёртвых: " + str(len(known)) + ")") if known else ""))
        return 0
    print("битые ссылки: " + str(len(total)))
    for src, target, hint in total:
        print("  " + src + " -> " + target + (("  (" + hint + ")") if hint else ""))
    return 1


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "docs").mkdir()
        (root / "checks").mkdir()
        (root / "checks" / "real.py").write_text("# ok\n")
        (root / "README.md").write_text(
            "md-ссылка: [a](docs/real.md)\nbacktick живой: `checks/real.py`\n")
        (root / "docs" / "real.md").write_text("# real\n")
        allow = root / "allow.txt"
        base = "md-ссылка: [a](docs/real.md)\nbacktick живой: `checks/real.py`\n"
        # green: мёртвый backtick с redirect на СУЩЕСТВУЮЩИЙ новый путь
        allow.write_text("README.md :: docs/old.md -> docs/real.md\n")
        (root / "README.md").write_text(base + "старое: `docs/old.md`\n")
        green = run(root, allow)
        # red: подложенный фантом без redirect
        (root / "README.md").write_text(base + "фантом: `docs/GHOST.md`\n")
        red_ghost = run(root, allow)
        # red: redirect указывает на несуществующий новый путь
        allow.write_text("README.md :: docs/old.md -> docs/NOPE.md\n")
        (root / "README.md").write_text(base + "старое: `docs/old.md`\n")
        red_redirect = run(root, allow)
        ok = green == 0 and red_ghost == 1 and red_redirect == 1
        print("SELFTEST", "OK" if ok else "FAIL",
              f"(green={green}, ghost={red_ghost}, redirect={red_redirect})")
        return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    return run(ROOT)


if __name__ == "__main__":
    sys.exit(main())
