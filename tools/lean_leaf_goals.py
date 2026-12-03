#!/usr/bin/env python3
"""tools/lean_leaf_goals.py — незакрытые места в Lean-файле: адрес, имя, глубина.

## Зачем

Формализатор работает так: правит `.lean`, запускает `lake build` (минуты) и
смотрит, что не сошлось. Внешние обзоры по формальной математике (Goedel-Architect,
LeanMarathon) называют более дешёвый порядок: сначала разложить цель на листовые
подцели, закрывать их по одной, а дерево перестраивать, когда одна из них не
берётся. Граф у нас уже есть (`checks/lean_graph.py`, `lab/lean_formula_index.py`),
но в нём нет самого простого вопроса: **какие места ещё открыты и где они лежат**.

Этот инструмент отвечает ровно на него. Он не строит граф зависимостей и не
запускает Lean: он читает текст, находит незакрытые места, называет каждое
объявлением, внутри которого оно живёт, и сортирует список так, чтобы первым
шло то, что закрывают первым — самая глубокая подцель.

## Что печатается

Строка на каждое незакрытое место: `файл:строка — имя объявления — что осталось`
плюс глубина вложенности в скобках. Объявление называется цепочкой от верхнего:
`outer > have h0`, — потому что `have h0` в разных теоремах встречается раз по
десять, и без цепочки адрес ничего не значит.

Что считается открытым местом:

* `sorry` — дыра, которую видит и гейт (`checks/sorry_code.py`);
* `admit` — то же самое в тактической форме;
* `by` без тела: `:= by`, за которым нет ни одной строки глубже объявления;
* **висячие** заглушки: `?name`/`?_` и `_` в позиции терма (`:= _`, `exact _`,
  `refine _`, `apply _`, строка целиком из `_`), после которых в блоке ничего
  не осталось.

Про заглушки нужна оговорка, иначе прибор врёт. `refine ⟨n, hn1, ?_⟩` —
не дыра, а способ разложить цель: Lean заводит новую цель, и её закрывают
следующие тактики блока (или `·`-маркеры). В `laws/Medium/` таких «развилок»
35 штук, все они ведут дальше, и `lake build` по ним зелёный. Поэтому `?_`
считается открытым местом только когда после него в том же блоке ничего не
идут: ни строка глубже, ни такт той же вложенности, ни `·`/`case`.

Что НЕ считается: `native_decide`. Он оставляет решение компилятору, а не
ядру, и это другой класс дефекта — TCB, им занимается `checks/lean_axioms.py`
вместе с `axiom` по базовой линии. Смешивать «здесь пусто» и «здесь доказано не
ядром» в одном списке значило бы учить читателя, что это одна и та же работа.

Порядок вывода: по убыванию глубины, затем файл и строка. Внутри одного
объявления порядок текстовый (сверху вниз).

`--json` отдаёт то же машинно: `{"schema": "lean-leaf-goals/v1", "files": N,
"count": M, "goals": [...]}`, у каждой цели `file`, `line`, `column`, `kind`,
`declaration` (цепочка списком), `depth`.

## Использование

    python3 tools/lean_leaf_goals.py laws/Medium/DriftKernel.lean
    python3 tools/lean_leaf_goals.py laws/Medium/ --json | head
    python3 tools/lean_leaf_goals.py laws/Medium/ --theorem drift_leading_02
    python3 tools/lean_leaf_goals.py --selftest

`--theorem ИМЯ` сужает список до подцелей одного объявления (само объявление и
всё, что в нём вложено) — это и есть рабочая единица: «закрываю вот эту теорему».

Код возврата: 0, если пути прочитаны (даже когда места нашлись — список открытых
мест не приговор), и 1, если файл или каталог не найден. Сломанный путь — это
ошибка вызова, а не научный результат, и молча печатать за него пустой список
нельзя.

## Почему не в гейте

`run.sh preflight` не должен запускать этот файл, и это решение, а не забывчивость:

* краснеть на `sorry` — работа существующего прибора `checks/lean_axioms.py`
  (grep-слой по базовой линии плюс слой `#print axioms`). Второй вызов в
  preflight краснел бы за один и тот же дефект дважды, причём без права на
  исторический долг: базовая линия `admit` сегодня непустая, и гейт стал бы
  красным не из-за новой дыры, а из-за старой, уже учтённой;
* список открытых мест — рабочая информация для того, кто сейчас пишет
  доказательство, а не утверждение о дереве. У него нет состояния «зелёно»:
  пустой список у честного файла и пустой список у файла, который не разобрали,
  выглядят одинаково. Прибор без обеих сторон в гейт не ставится;
* инструмент ничего не пишет и не имеет `--write`, поэтому
  `checks/tool_artifacts.py` (правило A2) к нему не относится: его выход — stdout
  этого вызова.

Осознанное неподключение записано в `docs/WIRING-EXEMPTIONS.json`, иначе
`checks/accepted_tools_wired.py` справедливо назовёт его принятым и неподключённым.
"""

from __future__ import annotations

import argparse
import bisect
import contextlib
import importlib.util
import io
import json
import pathlib
import re
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[1]


def _strip_comments_and_strings(text: str) -> str:
    """Лексер «код без комментариев и строк» — из `checks/sorry_code.py`.

    Своя копия разошлась бы с первой: другой разбор вложенных `/- -/` и строк
    означал бы, что этот список находит то, чего гейт не видит, или наоборот.
    Импорт по пути, а не `import sorry_code`: `checks/` — не пакет.
    """
    path = REPO / "checks" / "sorry_code.py"
    spec = importlib.util.spec_from_file_location("_marfa_sorry_code", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.strip_comments_and_strings(text)


#: Объявления, которые могут содержать подцель. `def`/`abbrev`/`instance`/`opaque`
#: тоже в списке: `sorry` внутри `def` — такая же незакрытая цель, и без них
#: адрес у неё был бы неверным (приписалась бы соседней теореме).
DECL_RE = re.compile(
    r"(?m)^[ \t]*"
    r"(?:(?:@\[[^\]\n]*\][ \t]*(?:\n[ \t]*)?)*"
    r"(?:(?:private|protected|noncomputable|unsafe|partial)[ \t]+)*)"
    r"(?P<kind>theorem|lemma|have|example|def|abbrev|instance|opaque)(?![\w'])"
    r"[ \t]*(?P<rest>[^\n]*)"
)

#: Имя объявления после ключевого слова.
NAME_RE = re.compile(r"(?P<name>[A-Za-z_\u00ab][\w'.!?\u00bb]*)")

#: `sorry`/`admit` — слово целиком, не хвост идентификатора (`sorryAx`, `x'`).
SORRY_RE = re.compile(r"(?<![\w'])(?P<kind>sorry|admit)(?![\w'])")

#: Явные дыры: `?goal`, `?h`, `?_`.
HOLE_RE = re.compile(r"\?(?P<name>[A-Za-z_][\w']*)")

#: `_` в позиции терма: `:= _`, `exact _`, `refine _`, `apply _`.
UNDERSCORE_RE = re.compile(r"(?<![\w'])(?::=|exact|refine|apply)[ \t]+_(?=[ \t]*$)")
#: Строка, состоящая целиком из `_`.
LINE_UNDERSCORE_RE = re.compile(r"^[ \t]*_[ \t]*$")

#: `by` в конце строки — кандидат в «тактический блок без тела».
BY_TAIL_RE = re.compile(r"(?<![\w'])by[ \t]*$")

#: Тактики, стоящие после заглушки: они и закрывают заведённую ею цель.
#: `·` и `case` — тоже, независимо от отступа.
BULLET_PREFIXES = ("·", "case ")

WHAT = {
    "sorry": "sorry",
    "admit": "admit",
    "by": "by без тела",
    "hole": "висячая дыра",
    "underscore": "заглушка _",
}


def _line_index(text: str) -> list[int]:
    starts = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            starts.append(i + 1)
    return starts


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _declarations(masked: str, starts: list[int], lines: list[str]) -> list[dict]:
    """Объявления в порядке текста: отступ, граница блока, родитель, глубина.

    Вложенность меряется отступом: `have` внутри `by` глубже теоремы, потому что
    написан правее. Это то же правило, по которому Lean понимает блок, и оно
    работает без парсера. Граница блока считается тем же правилом: блок кончается
    на первой непустой строке не глубже своего объявления. Без границы `sorry`
    между двумя теоремами приписался бы предыдущей — адрес был бы неверным.
    """
    decls: list[dict] = []
    decl_at_line: dict[int, int] = {}
    for m in DECL_RE.finditer(masked):
        line = bisect.bisect_right(starts, m.start())
        prefix = masked[m.start():m.start("kind")]
        # Отступ берётся по строке целиком, а не по ключевому слову: у
        # `@[simp] theorem` ключевое слово стоит правее атрибута, и отступ,
        # посчитанный от него, был бы восьмёркой у объявления верхнего уровня.
        indent = len(prefix) - len(prefix.lstrip())
        name_match = NAME_RE.match(m.group("rest"))
        name = name_match.group("name") if name_match else f"{m.group('kind')}#{line}"
        decl_at_line.setdefault(line, len(decls))
        decls.append({
            "kind": m.group("kind"),
            "name": name,
            "line": line,
            "indent": indent,
            "end": len(lines),
            "parent": None,
            "depth": 0,
        })
    stack: list[int] = []
    for number, text in enumerate(lines, start=1):
        if not text.strip():
            continue
        indent = _indent(text)
        while (stack and number > decls[stack[-1]]["line"]
               and indent <= decls[stack[-1]]["indent"]):
            decls[stack.pop()]["end"] = number - 1
        index = decl_at_line.get(number)
        if index is not None:
            if stack:
                decls[index]["parent"] = stack[-1]
            decls[index]["depth"] = len(stack)
            stack.append(index)
    return decls


def _owner(decls: list[dict], line: int) -> int | None:
    """Индекс самого внутреннего объявления, в чей блок попадает строка."""
    index = None
    for i, decl in enumerate(decls):
        if decl["line"] > line:
            break
        if line <= decl["end"]:
            index = i
    return index


def _chain(decls: list[dict], index: int | None) -> list[str]:
    names: list[str] = []
    while index is not None:
        names.append(decls[index]["name"])
        index = decls[index]["parent"]
    return list(reversed(names))


def _followed_by_tactic(lines: list[str], line: int, base: int) -> bool:
    """Есть ли после строки `line` (1-based) продолжение блока.

    `base` — отступ объявления, а не строки с заглушкой: заглушка обычно стоит
    внутри тактического блока, и её цель закрывают следующие тактики того же
    блока, а не только строки глубже неё самой.

    Продолжение — строка глубже `base`, `·`/`case` или `have`: тактики идут
    подряд, и каждая берёт следующую открытую цель, в том числе заведённую
    заглушкой выше. Объявление на том же отступе — не продолжение, а сосед:
    именно так выглядит по-настоящему висячая заглушка.
    """
    for later in lines[line:]:
        if not later.strip():
            continue
        stripped = later.lstrip()
        if _indent(later) > base:
            return True
        if stripped.startswith(BULLET_PREFIXES):
            return True
        # `have` — тактика, а не соседнее объявление: блок продолжается, и
        # заглушка выше закрывается её тактиками (`refine ⟨n, ?_⟩` / `have h ...`).
        neighbour = DECL_RE.match(later)
        return bool(neighbour) and neighbour.group("kind") == "have"
    return False


def analyze_text(text: str, shown: str) -> list[dict]:
    """Незакрытые места одного файла."""
    masked = _strip_comments_and_strings(text)
    starts = _line_index(masked)
    lines = masked.split("\n")
    decls = _declarations(masked, starts, lines)
    hits: list[tuple[int, int, str, str]] = []  # (строка, колонка, вид, что осталось)

    def owner_indent(line: int) -> int:
        index = _owner(decls, line)
        return decls[index]["indent"] if index is not None else 0

    for m in SORRY_RE.finditer(masked):
        line = bisect.bisect_right(starts, m.start())
        hits.append((line, m.start() - starts[line - 1] + 1, m.group("kind"), m.group("kind")))

    for m in HOLE_RE.finditer(masked):
        line = bisect.bisect_right(starts, m.start())
        if _followed_by_tactic(lines, line, owner_indent(line)):
            continue
        hits.append((line, m.start() - starts[line - 1] + 1, "hole", f"?{m.group('name')}"))

    for number, line_text in enumerate(lines, start=1):
        for m in UNDERSCORE_RE.finditer(line_text):
            if _followed_by_tactic(lines, number, owner_indent(number)):
                continue
            hits.append((number, m.end(), "underscore", "_"))
        if LINE_UNDERSCORE_RE.match(line_text) and not _followed_by_tactic(
                lines, number, owner_indent(number)):
            hits.append((number, line_text.index("_") + 1, "underscore", "_"))
        tail = BY_TAIL_RE.search(line_text)
        if not tail:
            continue
        # Тело пустое, если следующая непустая строка не глубже самого объявления.
        # Мерка именно по объявлению, а не по строке с `by`: в файлах объявление
        # часто разбито переносом, и `by` стоит на строке продолжения с бо́льшим
        # отступом, чем у его же тактик (`theorem t (x : ℝ) :` / `    ... := by`
        # / `  ring`).
        base = owner_indent(number)
        body = False
        for later in lines[number:]:
            if not later.strip():
                continue
            body = _indent(later) > base
            break
        if not body:
            hits.append((number, tail.start() + 1, "by", "by"))

    goals: list[dict] = []
    for line, column, kind, detail in hits:
        index = _owner(decls, line)
        goals.append({
            "file": shown,
            "line": line,
            "column": column,
            "kind": kind,
            "what": WHAT[kind] if kind != "hole" else f"{WHAT[kind]} {detail}",
            "declaration": _chain(decls, index),
            "depth": decls[index]["depth"] if index is not None else 0,
        })
    goals.sort(key=lambda g: (-g["depth"], g["file"], g["line"], g["column"]))
    return goals


def lean_files(paths: list[pathlib.Path]) -> tuple[list[pathlib.Path], list[pathlib.Path]]:
    """(файлы, отсутствующие пути)."""
    found: list[pathlib.Path] = []
    missing: list[pathlib.Path] = []
    for path in paths:
        if path.is_file():
            if path.suffix == ".lean":
                found.append(path)
        elif path.is_dir():
            found.extend(sorted(path.rglob("*.lean")))
        else:
            missing.append(path)
    return found, missing


def shown_path(path: pathlib.Path) -> str:
    """Путь для человека: относительно текущего каталога, если это возможно."""
    try:
        return str(path.resolve().relative_to(pathlib.Path.cwd().resolve()))
    except ValueError:
        return str(path)


def collect(paths: list[pathlib.Path],
            theorem: str | None = None) -> tuple[list[dict], int, list[pathlib.Path]]:
    files, missing = lean_files(paths)
    goals: list[dict] = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        goals.extend(analyze_text(text, shown_path(path)))
    if theorem:
        goals = [g for g in goals if theorem in g["declaration"]]
    goals.sort(key=lambda g: (-g["depth"], g["file"], g["line"], g["column"]))
    return goals, len(files), missing


def report(goals: list[dict], files: int, theorem: str | None) -> None:
    scope = f", теорема {theorem}" if theorem else ""
    for goal in goals:
        chain = " > ".join(goal["declaration"]) or "вне объявлений"
        print(f"{goal['file']}:{goal['line']} — {chain} — {goal['what']} "
              f"(глубина {goal['depth']})")
    if goals:
        print(f"незакрытых мест: {len(goals)} в {files} файлах{scope}")
    else:
        print(f"незакрытых мест нет: {files} файлов, 0 целей{scope}")


def selftest() -> int:
    ok = bad = 0

    def chk(name: str, condition: bool, detail: str = "") -> None:
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  ok   {name}")
        else:
            bad += 1
            print(f"  BAD  {name}" + (f"  {detail}" if detail else ""))

    def analyze(path: pathlib.Path) -> list[dict]:
        return analyze_text(path.read_text(encoding="utf-8"), path.name)

    with tempfile.TemporaryDirectory(prefix="leaf-goals-") as tmp:
        root = pathlib.Path(tmp)

        single = root / "Single.lean"
        single.write_text("theorem top_true : True := by\n  sorry\n", encoding="utf-8")
        goals = analyze(single)
        chk("один sorry находится", len(goals) == 1, str(goals))
        chk("строка sorry верна", bool(goals) and goals[0]["line"] == 2,
            str(goals[0]["line"]) if goals else "нет")
        chk("имя объявления верхнего уровня", bool(goals) and goals[0]["declaration"] == ["top_true"],
            str(goals[0]["declaration"]) if goals else "нет")
        chk("вид sorry", bool(goals) and goals[0]["what"] == "sorry",
            str(goals[0]["what"]) if goals else "нет")

        nested = root / "Nested.lean"
        nested.write_text(
            "theorem outer : True := by\n"
            "  have inner : True := by\n"
            "    sorry\n"
            "  exact inner\n",
            encoding="utf-8")
        goals = analyze(nested)
        chk("sorry внутри have находится", len(goals) == 1, str(goals))
        chk("цепочка называет и have, и теорему",
            bool(goals) and goals[0]["declaration"] == ["outer", "inner"],
            str(goals[0]["declaration"]) if goals else "нет")
        nested_depth = goals[0]["depth"] if goals else -1
        chk("глубина have больше глубины верхнего объявления", nested_depth > 0,
            f"{nested_depth} vs 0")

        clean = root / "Clean.lean"
        clean.write_text(
            "import Mathlib\n\n"
            "theorem clean_true : True := trivial\n"
            "theorem clean_calc : 2 + 2 = 4 := by ring\n",
            encoding="utf-8")
        chk("чистый файл даёт пустой список", analyze(clean) == [], str(analyze(clean)))

        tcb = root / "Tcb.lean"
        tcb.write_text(
            "theorem compiled : (2 + 2 = 4) := by native_decide\n"
            "axiom trust_me : False\n",
            encoding="utf-8")
        chk("native_decide и axiom не считаются открытым местом", analyze(tcb) == [],
            str(analyze(tcb)))

        empty_by = root / "EmptyBy.lean"
        empty_by.write_text(
            "theorem hollow : True := by\n\n"
            "theorem next : True := trivial\n",
            encoding="utf-8")
        goals = analyze(empty_by)
        chk("by без тела находится", len(goals) == 1 and goals[0]["what"] == "by без тела",
            str(goals))
        chk("адрес by без тела — своя теорема",
            bool(goals) and goals[0]["declaration"] == ["hollow"],
            str(goals[0]["declaration"]) if goals else "нет")

        # Объявление, разбитое переносом: `by` стоит правее своих тактик.
        wrapped = root / "Wrapped.lean"
        wrapped.write_text(
            "theorem wrapped (B : Real) :\n"
            "    B ^ 2 / 3 = (1 / 3 : Real) * B ^ 2 := by\n"
            "  ring\n",
            encoding="utf-8")
        chk("перенос строки в объявлении не делает by пустым", analyze(wrapped) == [],
            str(analyze(wrapped)))

        hole_ok = root / "HoleOk.lean"
        hole_ok.write_text(
            "theorem split_goal (n : Nat) : ∃ m, m = n := by\n"
            "  refine ⟨n, ?_⟩\n"
            "  rfl\n",
            encoding="utf-8")
        chk("развилка refine ?_ с тактикой ниже не считается дырой",
            analyze(hole_ok) == [], str(analyze(hole_ok)))

        holes = root / "Holes.lean"
        holes.write_text(
            "theorem dangling_hole : True := by ?goal\n"
            "theorem dangling_under : True := _\n"
            "theorem binder_only (x : Nat) : Nat := 0\n",
            encoding="utf-8")
        kinds = sorted(g["what"] for g in analyze(holes))
        chk("висячие ?goal и _ находятся, голый биндер нет",
            kinds == ["висячая дыра ?goal", "заглушка _"], str(kinds))

        commented = root / "Commented.lean"
        commented.write_text(
            "/- здесь был sorry и admit -/\n"
            "theorem text_only : True := trivial -- sorry\n",
            encoding="utf-8")
        chk("sorry в комментарии не считается", analyze(commented) == [],
            str(analyze(commented)))

        goals, files, missing = collect([root])
        chk("каталог читается целиком", files >= 8 and not missing, f"{files} файлов")
        chk("на каталоге selftest-дерева цели есть", len(goals) >= 5, str(len(goals)))
        chk("порядок: самые глубокие первыми",
            [g["depth"] for g in goals] == sorted((g["depth"] for g in goals), reverse=True),
            str([g["depth"] for g in goals]))
        filtered, _, _ = collect([nested], theorem="inner")
        chk("--theorem сужает до подцелей объявления", len(filtered) == 1, str(filtered))
        none_left, _, _ = collect([nested], theorem="outer_absent")
        chk("--theorem с несуществующим именем даёт пусто", none_left == [], str(none_left))

        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            rc_file = main([str(single)])
            rc_clean = main([str(clean)])
            rc_missing = main([str(root / "ThereIsNoSuchFile.lean")])
        chk("rc=0 когда места нашлись", rc_file == 0, str(rc_file))
        chk("rc=0 на чистом файле", rc_clean == 0, str(rc_clean))
        chk("rc=1 на отсутствующем файле", rc_missing == 1, str(rc_missing))

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            rc_json = main([str(nested), "--json"])
        try:
            payload = json.loads(buffer.getvalue())
        except json.JSONDecodeError:
            payload = {}
        chk("--json: схема, счётчик согласован со списком",
            rc_json == 0 and payload.get("schema") == "lean-leaf-goals/v1"
            and payload.get("count") == len(payload.get("goals") or []),
            str(payload)[:120])

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="Незакрытые места Lean-файла: файл:строка — объявление — что осталось")
    ap.add_argument("paths", nargs="*", type=pathlib.Path,
                    help="файл .lean или каталог (по умолчанию laws/Medium)")
    ap.add_argument("--theorem", default=None,
                    help="только подцели этого объявления")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    ap.add_argument("--selftest", action="store_true", help="проверить сам инструмент")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    paths = args.paths or [REPO / "laws" / "Medium"]
    goals, files, missing = collect(paths, args.theorem)
    if missing:
        for path in missing:
            print(f"нет такого файла или каталога: {path}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({
            "schema": "lean-leaf-goals/v1",
            "files": files,
            "count": len(goals),
            "theorem": args.theorem,
            "goals": goals,
        }, ensure_ascii=False, indent=2))
        return 0
    report(goals, files, args.theorem)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
