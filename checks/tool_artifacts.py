#!/usr/bin/env python3
"""checks/tool_artifacts.py — инструмент без артефакта не существует (аудит A2).

## Дефект, который это ловит

Правило P-009 в проекте: «инструмент без вызова не существует». Аудит 02.12
нашёл его вторую половину: инструмент, у которого нет ЗАКОММИЧЕННОГО ВЫХОДА,
тоже не существует — он числится в дереве, в реестре, в гейте, но его
результата никто не видел и свежесть этого результата никто не проверяет.

Именно так `experiment_opportunity`, `experiment_metrics` и
`experiment_passport` прожили незамеченными: все три были «готовы», все три
имели `--write`, и все три артефакта в репозитории отсутствовали. Нашлось
это только внешним аудитом, а не гейтом.

## Правило

Для каждого инструмента из `tools/*.py`, у которого есть режим записи
(`--write`), требуется артефакт: файл в дереве, непустой, и **дата коммита инструмента не
новее даты коммита артефакта**. Именно даты коммитов, а не mtime: `ct()` берёт
`git log -1 --format=%ct`, поэтому незакоммиченная правка инструмента прибором не видна
(P-068). Для «артефакт есть и непустой» прибор двусторонен, для свежести — нет
инструмента (иначе выход не пересчитан).

Как находится путь: имя переменной, к которой применён `.write_text(`,
трассируется до присваивания, в правой части которого есть строковые литералы
вида `REPO / "docs" / "agent" / "x.json"`. Поддерживаются оба стиля:
`OUT_JSON = REPO / "a" / "b"` и `README = DOCS / "README.md"`.

Правило свежести fail-closed только для инструментов, ВЫЗВАННЫХ в `run.sh`:
подключённый инструмент обязан оставлять свежий выход. Неподключённые
попадают в отчёт как `P-009` (к сведению, не падает) — это другой дефект, и
смешивать два красных сигнала значит учить читателя игнорировать гейт.

Если путь не удалось определить статически (выход зависит от аргумента —
например `experiment_passport.py <bundle>`, где пишет в паспорт прогона по
пути аргумента), инструмент помечается `PER_CALL` и не падает: его выход —
не один файл в репозитории, а файл рядом с бандлом.

## Что НЕ проверяется здесь

- Артефакты в `lab/state/`: это состояние, а не запись о результате.
- Инструменты с явным маркером `stdout — это и есть артефакт`.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"

#: `NAME = RE PO/"parts"` — присваивание пути из строковых литералов.
#: MULTILINE обязателен: без него `^` цепляет только начало файла и
#: `DOCS = REPO / "docs"` в середине пропадает, а вместе с ним и пути вида
#: `OUT = DOCS / "MAIN-INBOX.md"` — правило начинало врать «артефакта нет».
ASSIGN = re.compile(r"^[ \t]*([A-Za-z_][A-Za-z0-9_]*)[ \t]*=[ \t]*(.+)$", re.MULTILINE)
PATH_PARTS = re.compile(r'"([^"]+)"')

#: имя, у которого вызван `.write_text(`
WRITER = re.compile(r"([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s*\.write_text\(")

#: пути, которые результатом не считаются
NOT_ARTIFACT = ("lab/state/", "/tmp/", "scratch/")

#: инструменты, чей выход — stdout по замыслу
STDOUT_ONLY_MARK = "stdout — это и есть артефакт"

#: известные корневые переменные
ROOTS = {"REPO", "ROOT", "HERE", "REPO_ROOT"}
DOCS = {"DOCS", "DOC"}


def has_write_mode(src: str) -> bool:
    return '"--write"' in src


def production_part(src: str) -> str:
    """Код БЕЗ тел функций-селфтестов: пути внутри тестов — не артефакты продукта.

    Без этого `experiment_passport.py` предъявлял `{passport['id']}.json` и
    `PREREG-DQ-SELFTEST.json` — файлы временного каталога теста, которых в
    дереве нет и не должно быть.

    ВАЖНО: вырезается только ТЕЛО функции, а не хвост файла. Первая версия
    резала всё после `def selftest(`, и константа `OUT_JSON`, объявленная
    ниже селфтеста, терялась вместе с настоящим выходом инструмента — правило
    начинало врать в другую сторону.
    """
    lines = src.splitlines(keepends=True)
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()
        if stripped.startswith("def ") and any(
            m in line for m in ("def selftest(", "def _selftest(", "def self_test(")
        ):
            indent = len(line) - len(stripped)
            out.append(line)          # строку объявления оставляем
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() and (len(nxt) - len(nxt.lstrip())) <= indent and not nxt.lstrip().startswith(("#", '"', "'")):
                    break
                i += 1
            continue
        out.append(line)
        i += 1
    return "".join(out)


def _plausible(rel: str) -> bool:
    """Путь похож на файл в репозитории, а не на шаблон/регулярку/временное."""
    if not rel or len(rel) > 120:
        return False
    if any(ch in rel for ch in "{}[]()*?^$|\\"):   # шаблоны, регулярки
        return False
    if rel.startswith(".") or "/." in rel:            # скрытые state-файлы
        return False
    if rel.endswith("/"):
        return False
    if not rel.rsplit("/", 1)[-1].count("."):         # у файла должно быть расширение
        return False
    return True


def resolve_paths(src: str) -> dict[str, str]:
    """{var: relpath} для констант, собранных из строковых литералов."""
    out: dict[str, str] = {}
    src = production_part(src)
    chain: dict[str, str] = {}          # известные каталоги/базы: DOCS -> docs
    for name, rest in ASSIGN.findall(src):
        rest = rest.split("#")[0].strip()
        if not rest:
            continue
        # только выражения вида <var> / "..." / "..."
        if "/" not in rest or '"' not in rest:
            continue
        parts = PATH_PARTS.findall(rest)
        if not parts:
            continue
        rel = "/".join(p.strip("/") for p in parts if p.strip("/"))
        # цепочка: левая часть может быть известной константой-каталогом.
        # `DOCS = REPO / "docs"` сам по себе не файл (нет расширения, _plausible
        # его отвергнет), но как БАЗА он нужен — иначе `OUT = DOCS / "x.md"`
        # теряет каталог и правило говорит «артефакта нет», хотя он есть.
        head = rest.split("/")[0].strip()
        if head and head not in ROOTS:
            base = chain.get(head)
            if base:
                rel = "/".join(x for x in (base, rel) if x)
        # запоминаем как базу всё, что не похоже на файл (каталог-константа)
        if not _plausible(rel):
            chain[name] = rel
            continue
        chain[name] = rel
        out[name] = rel
    return out


def written_names(src: str) -> list[str]:
    return WRITER.findall(production_part(src))


def git(*args: str) -> str:
    try:
        p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=20)
        return p.stdout if p.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def ct(rel: str) -> int | None:
    raw = git("log", "-1", "--format=%ct", "--", rel).strip()
    try:
        return int(raw)
    except ValueError:
        return None


def wired_from(text: str) -> set[str]:
    """Подключённые инструменты = упомянутые в КОДЕ `run.sh`, не в комментариях.

    Комментарий — не вызов. Разница не косметическая: упоминание в комментарии
    делало инструмент «подключённым» и требовало от него закоммиченного
    артефакта, то есть красное доставалось за текст, а не за работу (T5:
    controls_extract, который не подключён осознанно и назван в
    docs/WIRING-EXEMPTIONS.json).
    """
    code = "\n".join(line.split("#", 1)[0] for line in text.splitlines())
    return set(re.findall(r"tools/([a-z0-9_]+\.py)", code))


def wired() -> set[str]:
    p = ROOT / "run.sh"
    if not p.exists():
        return set()
    return wired_from(p.read_text(encoding="utf-8", errors="replace"))


def survey() -> list[dict]:
    w = wired()
    rows = []
    for path in sorted(TOOLS.glob("*.py")):
        try:
            src = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if not has_write_mode(src) or STDOUT_ONLY_MARK in src:
            continue
        paths = resolve_paths(src)
        names = written_names(src)
        outs: dict[str, str] = {}
        per_call = False
        for n in names:
            base = n.split(".")[0]
            if base in paths:
                outs[base] = paths[base]
            elif base in ROOTS:
                continue
            else:
                # значение-параметр: путь приходит из аргумента
                per_call = True
        rows.append({
            "tool": path.name,
            "wired": path.name in w,
            "outputs": outs,
            "per_call": per_call and not outs,
        })
    return rows


def problems(rows: list[dict]) -> tuple[list[str], list[str]]:
    red: list[str] = []
    info: list[str] = []
    for row in rows:
        tool, rel_tool = row["tool"], f"tools/{row['tool']}"
        if row["per_call"]:
            info.append(f"{tool}: выход пишется по аргументу (пер-вызов), не файл в репозитории")
            continue
        if not row["outputs"]:
            (red if row["wired"] else info).append(
                f"{tool}: --write без объявленного пути выхода (P-009)"
            )
            continue
        tool_ct = ct(rel_tool)
        for base, rel in row["outputs"].items():
            if any(x in rel for x in NOT_ARTIFACT):
                continue
            art = ROOT / rel
            if not art.exists():
                (red if row["wired"] else info).append(f"{tool}: артефакт {rel} не существует")
                continue
            if art.stat().st_size == 0:
                (red if row["wired"] else info).append(f"{tool}: артефакт {rel} пуст")
                continue
            if row["wired"]:
                art_ct = ct(rel)
                if art_ct is None:
                    red.append(f"{tool}: артефакт {rel} не в git — выход не закоммичен")
                elif tool_ct and tool_ct > art_ct:
                    red.append(f"{tool}: артефакт {rel} старше инструмента — не пересчитан")
    return red, info


def staged_tools_without_artifacts() -> list[str]:
    """Инструмент добавлен в индекс, а его артефакт — нет (урок цикла 1153).

    `problems()` сравнивает даты КОММИТОВ, поэтому до коммита инструмента правило молчит, а после —
    краснеет. Здесь смотрим на индекс: если инструмент с `--write` застейджен, а его артефакт нет,
    разрыв виден до пуша, а не в CI.
    """
    out: list[str] = []
    staged = [p for p in git("diff", "--cached", "--name-only").splitlines() if p]
    staged_set = set(staged)
    tools = [p for p in staged if p.startswith("tools/") and p.endswith(".py")]
    for rel in tools:
        path = ROOT / rel
        if not path.is_file():
            continue
        try:
            src = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if not has_write_mode(src):
            continue
        for art in resolve_paths(src).values():
            if art in staged_set or not (ROOT / art).is_file():
                continue
            out.append(f"{rel.rsplit('/', 1)[-1]}: инструмент в индексе, а артефакт {art} — нет; "
                       f"пересчитай и добавь его в тот же коммит")
    return out


def selftest() -> int:
    ok = bad = 0

    def check(cond: bool, label: str) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok    {label}")
        else:
            bad += 1
            print(f"  FAIL  {label}")

    src = '''OUT_JSON = REPO / "docs" / "agent" / "x.json"
README = DOCS / "README.md"
ap.add_argument("--write", action="store_true")
OUT_JSON.write_text("{}")
README.write_text("hi")
'''
    p = resolve_paths(src)
    check(p.get("OUT_JSON") == "docs/agent/x.json", "REPO / a / b")
    check(p.get("README") == "README.md", "DOCS / file")
    names = written_names(src)
    check(set(names) == {"OUT_JSON", "README"}, "имена из write_text")
    check(has_write_mode(src), "распознаёт --write")

    per_call = '''ap.add_argument("--write", action="store_true")
out.write_text(json.dumps(p))
'''
    check("out" in written_names(per_call), "видит пер-вызовный writer")

    weird = 'ap.add_argument("--write", action="store_true")\n'
    check(resolve_paths(weird) == {}, "нет ложных путей")

    # селфтест-код не должен давать артефактов
    with_test = '''def selftest():
    (root / "kg/nodes.jsonl").write_text("x")
    out = tmp / "{id}.json"
    out.write_text("y")
X = REPO / "docs" / "real.json"
'''
    names_after = written_names(with_test)
    check("out" not in names_after, "селфтест-писатели отрезаны")
    check(resolve_paths(with_test).get("X") == "docs/real.json",
          "константа после selftest сохранена (не режем хвост файла)")
    check(not _plausible("{passport['id']}.json"), "шаблон отброшен")
    check(not _plausible(".state.json"), "скрытый state отброшен")
    check(_plausible("docs/agent/x.json"), "нормальный путь принят")

    chain_src = '''DOCS = REPO / "docs"
OUT = DOCS / "MAIN-INBOX.md"
ap.add_argument("--write", action="store_true")
OUT.write_text("x")
'''
    rp = resolve_paths(chain_src)
    check(rp.get("OUT") == "docs/MAIN-INBOX.md", "цепочка DOCS -> OUT собирается")

    check(wired_from("python3 tools/a.py\n# tools/b.py — комментарий, не вызов\n") == {"a.py"},
          "комментарий в run.sh не считается подключением")

    print(f"SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Инструмент без артефакта не существует")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    rows = survey()
    red, info = problems(rows)
    red = red + staged_tools_without_artifacts()
    print(f"инструментов с --write: {len(rows)}, подключено в run.sh: {sum(1 for r in rows if r['wired'])}")
    if red:
        print(f"КРАСНОЕ ({len(red)}):")
        for line in red:
            print(f"  - {line}")
    if info and (args.report or args.strict):
        print(f"К СВЕДЕНИЮ ({len(info)}):")
        for line in info:
            print(f"  - {line}")
    if red:
        return 1
    if args.strict and info:
        return 1
    print("Артефакты подключённых инструментов на месте; даты коммитов артефакта "
          "не старше дат коммитов кода (mtime не проверяется — P-068).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
