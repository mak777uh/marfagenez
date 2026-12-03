#!/usr/bin/env python3
"""tools/lean_blueprint.py — карта модуля: объявления, вложенные шаги, импорты.

## Зачем

Внешние обзоры по формальной математике (LeanMarathon, Goedel-Architect) сходятся
на одном приёме: blueprint — это не картинка для отчёта, а разделяемая память
работы. Формализатору нужно видеть, что уже доказано в цепочке, где лежит
объявление и на каком шаге оно стоит внутри доказательства; читателю — видеть
порядок, а не вылавливать grep-ом.

У нас были две вещи по краям и ничего в середине: checks/lean_graph.py строит
граф доказательств для KG (дорого, тянет индекс), tools/lean_leaf_goals.py
печатает только НЕзакрытые места. Карты «что в модуле есть и как оно устроено»
не было.

## Что печатается (и чего не печатается)

Для каждого модуля: импорты, объявления (theorem/lemma/def/structure) с адресами
и вложенными шагами (have, let, obtain, rcases), плюс Mermaid-граф импортов. Это
**карта объявлений**, а не граф зависимостей теорем: настоящая зависимость между
теоремами восстанавливается из термов, а не из текста, и притворяться, что мы её
видим, — тот самый класс P-098 (прибор, который отвечает не на тот вопрос, на
который кажется).

## Использование

    python3 tools/lean_blueprint.py --modules Medium.Dq7ChainSpectral
    python3 tools/lean_blueprint.py --prefix Dq7 --write
    python3 tools/lean_blueprint.py --prefix Dq7 --json
    python3 tools/lean_blueprint.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
LAWS = REPO / "laws"
OUT_DIR = REPO / "docs" / "blueprints"

IMPORT_RE = re.compile(r"^import\s+([A-Za-z0-9_.]+)\s*$")
DECL_RE = re.compile(r"^(theorem|lemma|def|structure|instance|abbrev)\s+([A-Za-z0-9_'.]+)")
STEP_RE = re.compile(r"^\s+(have|let|obtain|rcases)\s+([A-Za-z0-9_']+)?")


def strip_comments(text: str) -> str:
    """Убрать блочные и строчные комментарии, сохранив переводы строк."""
    out = []
    in_block = 0
    for line in text.splitlines():
        i = 0
        keep = ""
        while i < len(line):
            if in_block:
                j = line.find("-/", i)
                if j == -1:
                    i = len(line)
                else:
                    in_block -= 1
                    i = j + 2
                continue
            j = line.find("/-", i)
            k = line.find("--", i)
            if k != -1 and (j == -1 or k < j):
                keep += line[i:k]
                i = len(line)
                break
            if j == -1:
                keep += line[i:]
                i = len(line)
            else:
                keep += line[i:j]
                in_block += 1
                i = j + 2
        out.append(keep)
    return "\n".join(out)


def module_path(module: str, laws: pathlib.Path) -> pathlib.Path | None:
    candidate = laws / (module.replace(".", "/") + ".lean")
    return candidate if candidate.exists() else None


def declaration_indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def parse_module(path: pathlib.Path) -> dict:
    text = strip_comments(path.read_text(encoding="utf-8"))
    lines = text.splitlines()
    imports: list[str] = []
    decls: list[dict] = []
    current = None
    for number, line in enumerate(lines, 1):
        m = IMPORT_RE.match(line)
        if m:
            imports.append(m.group(1))
            continue
        d = DECL_RE.match(line)
        if d:
            current = {"kind": d.group(1), "name": d.group(2), "line": number,
                       "steps": [], "indent": declaration_indent(line)}
            decls.append(current)
            continue
        if current is not None:
            if line.strip() and declaration_indent(line) <= current["indent"]:
                if not line.lstrip().startswith(("|", "where", "deriving")):
                    current = None
                    continue
            s = STEP_RE.match(line)
            if s:
                current["steps"].append({"kind": s.group(1),
                                         "name": s.group(2) or "",
                                         "line": number})
    try:
        shown = path.resolve().relative_to(REPO).as_posix()
    except ValueError:
        shown = path.as_posix()
    return {"module": path.stem, "path": shown,
            "imports": imports, "declarations": decls}


def collect(modules: list[str], laws: pathlib.Path) -> tuple[list[dict], list[str]]:
    parsed, missing = [], []
    for module in modules:
        path = module_path(module, laws)
        if path is None:
            missing.append(module)
            continue
        parsed.append(parse_module(path))
    return parsed, missing


def render_markdown(parsed: list[dict], title: str, missing: list[str]) -> str:
    fence = "```"
    out = [f"# Blueprint: {title}", "",
           "Сгенерировано tools/lean_blueprint.py --write. Руками не редактировать.", "",
           "Карта объявлений, а не граф зависимостей теорем: шаги (have/let/obtain) перечислены",
           "в порядке появления внутри доказательства.", "",
           "## Импорты", "", fence + "mermaid", "graph LR"]
    names = {p["module"] for p in parsed}
    external = sorted({imp for p in parsed for imp in p["imports"]
                       if imp.split(".")[-1] not in names})
    for name in sorted(names):
        out.append(f"  {name}")
    for imp in external:
        out.append(f"  {imp}[[{imp}]]")
    for p in parsed:
        for imp in p["imports"]:
            if imp.split(".")[-1] in names:
                out.append(f"  {imp} --> {p['module']}")
            else:
                out.append(f"  {imp} -.-> {p['module']}")
    out += [fence, "", "## Объявления", ""]
    for p in parsed:
        counts: dict[str, int] = {}
        for d in p["declarations"]:
            counts[d["kind"]] = counts.get(d["kind"], 0) + 1
        summary = ", ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
        out += [f"### {p['module']}", "", f"{p['path']} — {summary or 'объявлений нет'}", "",
                "| строка | вид | имя | шагов |", "|---|---|---|---|"]
        for d in p["declarations"]:
            out.append(f"| {d['line']} | {d['kind']} | {d['name']} | {len(d['steps'])} |")
        out.append("")
    if missing:
        out += ["## Не найдено", ""] + [f"- {m}" for m in missing] + [""]
    return "\n".join(out).rstrip() + "\n"


def selftest() -> int:
    import tempfile

    ok = bad = 0

    def chk(name: str, condition: bool) -> None:
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}")

    with tempfile.TemporaryDirectory(prefix="blueprint-") as tmp:
        laws = pathlib.Path(tmp) / "laws"
        medium = laws / "Medium"
        medium.mkdir(parents=True)
        (medium / "Alpha.lean").write_text(
            "import Medium.Base\n\nnamespace Medium\n\n"
            "theorem alpha_one (n : Nat) : n = n := by\n"
            "  have h0 : True := by trivial\n  have h1 : n = n := rfl\n  exact h1\n\n"
            "theorem alpha_two : True := by\n  trivial\n\nend Medium\n", encoding="utf-8")
        (medium / "Base.lean").write_text(
            "namespace Medium\n\ndef base : Nat := 0\n\nend Medium\n", encoding="utf-8")

        parsed, missing = collect(["Medium.Alpha", "Medium.Base"], laws)
        chk("два модуля разобраны", len(parsed) == 2 and missing == [])
        alpha = next(p for p in parsed if p["module"] == "Alpha")
        chk("импорт найден", alpha["imports"] == ["Medium.Base"])
        names = [d["name"] for d in alpha["declarations"]]
        chk("объявления по порядку", names == ["alpha_one", "alpha_two"])
        steps = alpha["declarations"][0]["steps"]
        chk("шаги внутри доказательства", [s["name"] for s in steps] == ["h0", "h1"])
        chk("второе объявление без шагов", alpha["declarations"][1]["steps"] == [])
        chk("адрес первого объявления", alpha["declarations"][0]["line"] == 5)

        (medium / "Broken.lean").write_text("/- блочный\nкомментарий -/\n"
                                            "theorem broken : True := by trivial\n", encoding="utf-8")
        parsed2, _ = collect(["Medium.Broken"], laws)
        chk("блочный комментарий снят, объявление найдено",
            [d["name"] for d in parsed2[0]["declarations"]] == ["broken"])

        _, missing2 = collect(["Medium.Missing"], laws)
        chk("отсутствующий модуль назван", missing2 == ["Medium.Missing"])

        md = render_markdown(parsed, "selftest", ["Medium.Missing"])
        chk("markdown содержит граф и таблицу",
            "mermaid" in md and "| строка |" in md and "Medium.Missing" in md)

        chk("json сериализуется",
            json.loads(json.dumps(parsed, ensure_ascii=False))[0]["module"] == "Alpha")

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def modules_from_prefix(prefix: str, laws: pathlib.Path) -> list[str]:
    modules = []
    for path in sorted(laws.rglob("*.lean")):
        if ".lake" in path.parts:
            continue
        if path.stem.startswith(prefix):
            modules.append(".".join(path.relative_to(laws).with_suffix("").parts))
    return modules


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Карта модуля Lean: объявления, шаги, импорты")
    ap.add_argument("--modules", default="", help="через запятую, например Medium.Dq7ChainSpectral")
    ap.add_argument("--prefix", default="", help="все модули laws/**, чьё имя файла начинается так")
    ap.add_argument("--laws", type=pathlib.Path, default=LAWS)
    ap.add_argument("--write", action="store_true", help="писать docs/blueprints/<slug>.md")
    ap.add_argument("--out", type=pathlib.Path, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()

    if args.modules:
        modules = [m.strip() for m in args.modules.split(",") if m.strip()]
        title = ", ".join(modules)
    elif args.prefix:
        modules = modules_from_prefix(args.prefix, args.laws)
        title = args.prefix
        if not modules:
            print(f"LEAN_BLUEPRINT_EMPTY: ни один модуль не начинается с {args.prefix!r}")
            return 1
    else:
        ap.error("нужен --modules или --prefix")

    parsed, missing = collect(modules, args.laws)
    if args.json:
        print(json.dumps({"title": title, "modules": parsed, "missing": missing},
                         ensure_ascii=False, indent=2))
        return 0
    text = render_markdown(parsed, title, missing)
    if args.write:
        target = args.out or OUT_DIR / (re.sub(r"[^A-Za-z0-9_.-]+", "-", title).strip("-") + ".md")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        rel = target.relative_to(REPO) if REPO in target.parents else target
        print(f"записано: {rel}")
    else:
        print(text)
    if missing:
        print(f"НЕ НАЙДЕНО: {', '.join(missing)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
