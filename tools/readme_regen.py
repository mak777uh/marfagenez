#!/usr/bin/env python3
"""tools/readme_regen.py — автоматический рерайт тех частей README, что стареют.

## Зачем

README — лицо репозитория. Но его числа и структура устаревают: теоремы растут,
инструменты добавляются, секции перечисляют то, чего уже нет.

Ручное обновление не работает: `live_numbers.py --write` правит только маркеры
`<!-- live:X -->`, а прозу («543 теоремы в 87 файлах», список инструментов) —
нет. Практика: README отстал на десятки теорем, а в нём остались маркеры
merge-конфликта.

## Что делает (и чего НЕ делает)

**Перезаписывает** только блок между маркерами:

    <!-- README:auto:start -->
    ...сгенерированное...
    <!-- README:auto:end -->

Внутри — то, что можно вычислить из дерева:
  * живые числа (делегируется `tools/live_numbers.py`);
  * таблица инструментов (`tools/*.py` и `checks/*.py` с описанием из docstring);
  * список формул со связями Lean;
  * числа Lean (теоремы, файлы, связи);
  * версия, дата, коммит.

**НЕ трогает** всё, что написано человеком: исследовательский вопрос, «что уже
установлено», «чего в модели нет», модель. Это содержание, а не счётчики.

## Почему раз в сутки, а не чаще

Числа меняются на каждом коммите, но README читают люди, а не гейт. Раз в сутки
достаточно: чаще — шум в диффах, реже — устаревшие числа.

Запуск: watcher (раз в 24 ч) + `run.sh readme` вручную.

    python3 tools/readme_regen.py --write    переписать авто-блок
    python3 tools/readme_regen.py --check    rc=1 если блок устарел
    python3 tools/readme_regen.py --selftest
"""
from __future__ import annotations

import argparse
import datetime
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
README = REPO / "README.md"

START = "<!-- README:auto:start -->"
END = "<!-- README:auto:end -->"


def run_tool(args: list[str], timeout: int = 120) -> str:
    try:
        r = subprocess.run(args, cwd=str(REPO), capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return f"не посчитано: {e}"


def tool_doc(path: pathlib.Path) -> str:
    """Первая содержательная строка docstring инструмента."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    m = re.search(r'"""(.*?)(?:"""|\Z)', text, re.S)
    if not m:
        return ""
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or len(line) < 12:
            continue
        return line[:110]
    return ""


def leap_counts() -> tuple[int, int]:
    """(файлов .lean, теорем) в Medium+Legacy — без lake build."""
    files = th = 0
    decl = re.compile(r"^\s*(?:theorem|lemma)\s+[A-Za-z_]", re.M)
    for d in (REPO / "laws/Medium", REPO / "laws/Legacy"):
        if not d.exists():
            continue
        for f in d.glob("*.lean"):
            files += 1
            t = f.read_text(encoding="utf-8", errors="replace")
            t = re.sub(r"/-.*?-/", "", t, flags=re.S)
            t = re.sub(r"--[^\n]*", "", t)
            th += len(decl.findall(t))
    return files, th


def link_count() -> tuple[int, int]:
    import json
    p = REPO / "lab/lean-formula-links.json"
    if not p.exists():
        return 0, 0
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0, 0
    links = d.get("links", [])
    return len(links), len({l.get("formula_id") for l in links})


def git_head() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO),
                           capture_output=True, text=True, timeout=20)
        return r.stdout.strip() or "?"
    except (OSError, subprocess.SubprocessError):
        return "?"


def build_block() -> str:
    files, theorems = leap_counts()
    nlinks, nformulas = link_count()
    # Проверка не пишет. Раньше здесь стоял вызов live_numbers.py с --write, и
    # --check сам чинил подложенный дефект live-маркера, после чего докладывал
    # зелёное (P-066). Живые числа считает tools/live_numbers.py отдельно, этому
    # файлу вызов не нужен: его результат нигде не использовался.
    now = datetime.datetime.now().strftime("%Y-%m-%d")
    head = git_head()

    L = [START, ""]
    L.append(f"_Этот блок генерируется `tools/readme_regen.py` раз в сутки. "
             f"Обновлён {now}, коммит `{head}`._")
    L.append("")
    L.append("### Дерево в цифрах")
    L.append("")
    L.append("| показатель | значение |")
    L.append("|---|---:|")
    L.append(f"| Модули Lean `Medium` + `Legacy` | **{files}** `.lean` |")
    L.append(f"| Теоремы и леммы | **{theorems}** |")
    L.append(f"| Связи теорема ↔ формула | **{nlinks}** |")
    L.append(f"| Формул со связями | **{nformulas}** |")
    L.append("")
    L.append("Числа Rust-тестов и экспериментальных скриптов — в таблице "
             "«Живые числа дерева» ниже.")
    L.append("")

    L.append("### Инструменты")
    L.append("")
    L.append("| инструмент | что делает |")
    L.append("|---|---|")
    for pat, sub in (("tools/*.py", "tools"), ("checks/*.py", "checks")):
        for f in sorted(REPO.glob(pat)):
            if f.name.startswith("_"):
                continue
            doc = tool_doc(f)
            if not doc:
                continue
            L.append(f"| `{sub}/{f.name}` | {doc} |")
    L.append("")
    L.append(END)
    return "\n".join(L)


#: Строка происхождения блока: дата и коммит генерации. Это НЕ истина о дереве —
#: числа блока отдельно проверяют `checks/doc_numbers.py` и `tools/live_numbers.py`.
#: Поэтому `--check` сравнивает блок без неё: иначе проверка краснеет от каждого
#: нового коммита, даже когда все числа верны, и её красный привыкают игнорировать.
PROVENANCE_RE = re.compile(r"(?m)^_Этот блок генерируется.*$")


def strip_provenance(text: str) -> str:
    """Убрать строку происхождения (дата+коммит), оставив содержание блока."""
    return PROVENANCE_RE.sub("", text)


def replace_block(text: str, block: str) -> str:
    i = text.find(START)
    j = text.find(END)
    if i < 0 or j < 0 or j < i:
        # маркеров нет — добавить перед «Лицензия»
        k = text.find("## Лицензия")
        if k < 0:
            return text.rstrip() + "\n\n" + block + "\n"
        return text[:k] + block + "\n\n" + text[k:]
    return text[:i] + block + text[j + len(END):]


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    case("маркер начала", bool(START))
    case("маркер конца", END != START)
    t = "до\n" + START + "\nстарое\n" + END + "\nпосле"
    r = replace_block(t, START + "\nновое\n" + END)
    case("блок заменён", "новое" in r and "старое" not in r)
    case("окружение сохранено", r.startswith("до") and r.rstrip().endswith("после"))
    t2 = "текст без маркеров\n## Лицензия\nлиц"
    r2 = replace_block(t2, START + "\nб\n" + END)
    case("без маркеров блок вставлен", START in r2 and "## Лицензия" in r2)
    case("числа посчитаны", leap_counts()[0] > 0)
    b1 = START + "\n_Этот блок генерируется `x` раз в сутки. Обновлён 2026-12-01, коммит `aaa`._\n| A | 1 |\n" + END
    b2 = START + "\n_Этот блок генерируется `x` раз в сутки. Обновлён 2026-12-03, коммит `bbb`._\n| A | 1 |\n" + END
    b3 = START + "\n_Этот блок генерируется `x` раз в сутки. Обновлён 2026-12-03, коммит `bbb`._\n| A | 2 |\n" + END
    case("новый коммит не делает блок устаревшим",
         strip_provenance(b1).strip() == strip_provenance(b2).strip())
    case("изменённое число всё равно ловится",
         strip_provenance(b1).strip() != strip_provenance(b3).strip())
    case("docstring читается", tool_doc(REPO / "tools/lean_context.py") != "")
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    if not README.exists():
        print("README.md нет")
        return 2

    text = README.read_text(encoding="utf-8")
    block = build_block()
    new = replace_block(text, block)

    if a.check:
        if strip_provenance(new).strip() == strip_provenance(text).strip():
            print("README: авто-блок свежий")
            return 0
        print("README: авто-блок устарел — python3 tools/readme_regen.py --write")
        return 1

    if a.write:
        if new != text:
            README.write_text(new, encoding="utf-8")
            print(f"README: авто-блок обновлён ({len(new.splitlines())} строк)")
        else:
            print("README: без изменений")
        return 0

    print(block)
    return 0


if __name__ == "__main__":
    sys.exit(main())
