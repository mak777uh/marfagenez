#!/usr/bin/env python3
"""Audit of axioms: what our theorems actually rest on.

`lake build` is green even with `sorry` - a warning, not an error - and the
sorry counter in run.sh catches the hole it knows. But there are
honest-looking ways to a green build that the sorry counter cannot see:

* `axiom foo : P` declares P without a proof, and everything built on it
  compiles green;
* `native_decide` asks the compiler, not the kernel;
* `admit` is sorry in tactic form, invisible to the sorry counter.

This check is the third line of defence, in two layers (B8,
PLAN-AUDIT-MERGE-2026-11-30):

1. grep layer (fast, fail-closed): `axiom` / `native_decide` / `admit`
   in CODE (comments stripped) against the baseline manifest
   `checks/lean_axioms_baseline.json`; anything above the baseline is red.
2. axiom layer: `#print axioms` for every `theorem`/`lemma` under
   `laws/Medium` and `laws/Legacy`, through `lake env lean`; allowed are
   only the three standard axioms of Lean - `propext`, `Classical.choice`,
   `Quot.sound`. A proof resting on anything else (including `sorryAx`,
   which is what `sorry` compiles to) is red.

Run:

    python3 checks/lean_axioms.py             # both layers (what the gate runs)
    python3 checks/lean_axioms.py --selftest
"""

from __future__ import annotations

import pathlib
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def _find_lake() -> str:
    """Найти lake даже вне PATH (P-003). /root/.elan/bin — стандартное место elan."""
    import shutil as _sh
    found = _sh.which("lake")
    if found:
        return found
    for cand in ("/root/.elan/bin/lake", str(pathlib.Path.home() / ".elan/bin/lake"),
                 "/root/marfagenez/laws/.elan/bin/lake"):
        if pathlib.Path(cand).exists():
            return cand
    return "lake"  # пусть падает как раньше, но с явным сообщением

def _find_lean() -> pathlib.Path:
    """Найти lean так же, как lake (P-003): PATH, затем стандартные места elan.

    Зачем не жёсткий путь (прогоны 48202865179, 48206028264, 48209127948):
    секция `lean` краснела на `PermissionError: [Errno 13] Permission denied:
    '/root/.elan/bin/lean'`. Хостед-раннер работает не под root: elan там
    ставится в `$HOME/.elan`, а `/root` закрыт на обход, и `subprocess` получает
    EACCES вместо внятного «пути нет». Падение прибора не должно выглядеть как
    падение науки.
    """
    import shutil as _sh
    found = _sh.which("lean")
    if found:
        return pathlib.Path(found)
    for cand in ("/root/.elan/bin/lean",
                 str(pathlib.Path.home() / ".elan/bin/lean"),
                 "/root/marfagenez/laws/.elan/bin/lean"):
        if pathlib.Path(cand).exists():
            return pathlib.Path(cand)
    return pathlib.Path("lean")  # пусть падает как раньше, но с явным сообщением

LAWS = ROOT / "laws"
BASELINE = ROOT / "checks" / "lean_axioms_baseline.json"

FORBIDDEN = {
    "axiom": re.compile(r"\baxiom\b"),
    "native_decide": re.compile(r"\bnative_decide\b"),
    "admit": re.compile(r"\badmit\b"),
}

ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

NS_RE = re.compile(r"^\s*namespace\s+([A-Za-z_][A-Za-z0-9_'.]*)")
END_RE = re.compile(r"^\s*end\s+([A-Za-z_][A-Za-z0-9_'.]*)")
DECL_RE = re.compile(
    r"^\s*(?:(?:private|protected|noncomputable)\s+)*(?:theorem|lemma)\s+"
    r"([A-Za-z_][A-Za-z0-9_'.]*)"
)

# Names may carry prime apostrophes (variance_nonneg'), so the quoted name is
# matched lazily up to the quote that is actually followed by the phrase.
PRINT_DEP_RE = re.compile(r"^'(.+?)'\s+depends on axioms:\s*\[([^\]]*)\]")
PRINT_NOAX_RE = re.compile(r"^'(.+?)'\s+does not depend on any axioms")
# Lean 4.36 writes resolution failures as: Unknown constant `Name`
UNKNOWN_RE = re.compile(r"Unknown constant `([^`]+)`")


def law_files(laws_dir: Path) -> list[Path]:
    return sorted(
        p for p in laws_dir.rglob("*.lean")
        if p.is_file() and ".lake" not in p.parts
        # PortProbe — скопированная чужая библиотека (mcdoll/DynamicalSystems,
        # Apache-2.0). Её теоремы не наши: проверять их аксиомы значит
        # ловить 213 ложных срабатываний в чужом коде.
        and "PortProbe" not in p.parts
    )


def strip_comments(source: str) -> str:
    """Remove Lean line and nested block comments, preserving line breaks."""
    out = []
    i = 0
    depth = 0
    while i < len(source):
        if depth:
            if source.startswith("/-", i):
                depth += 1
                out.extend("  ")
                i += 2
            elif source.startswith("-/", i):
                depth -= 1
                out.extend("  ")
                i += 2
            else:
                out.append("\n" if source[i] == "\n" else " ")
                i += 1
            continue
        if source.startswith("/-", i):
            depth = 1
            out.extend("  ")
            i += 2
        elif source.startswith("--", i):
            while i < len(source) and source[i] != "\n":
                out.append(" ")
                i += 1
        else:
            out.append(source[i])
            i += 1
    return "".join(out)


def load_baseline(path: Path) -> dict[tuple[str, str], int]:
    """The V1 manifest: which existing occurrences are decided, not fixed."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise SystemExit(f"unsupported baseline version: {data.get('version')!r}")
    allowed: dict[tuple[str, str], int] = {}
    for item in data.get("allowed", []):
        allowed[(item["file"], item["kind"])] = int(item.get("count", 0))
    return allowed


def forbidden_counts(root: Path, files: list[Path]) -> dict[tuple[str, str], int]:
    counts: dict[tuple[str, str], int] = {}
    for f in files:
        code = strip_comments(f.read_text(encoding="utf-8"))
        for kind, rx in FORBIDDEN.items():
            n = len(rx.findall(code))
            if n:
                counts[(f.relative_to(root).as_posix(), kind)] = n
    return counts


def grep_problems(root: Path, files: list[Path], baseline_path: Path) -> list[str]:
    allowed = load_baseline(baseline_path)
    problems: list[str] = []
    for (rel, kind), n in sorted(forbidden_counts(root, files).items()):
        base = allowed.get((rel, kind), 0)
        if n > base:
            problems.append(
                f"{rel}: {n - base} new `{kind}` in code (baseline {base})"
            )
    return problems


def decl_names(root: Path, files: list[Path]) -> list[str]:
    """Full names of theorems: namespaces tracked, comments stripped."""
    names: dict[str, None] = {}
    for f in files:
        stack: list[str] = []
        for line in strip_comments(f.read_text(encoding="utf-8")).splitlines():
            m = NS_RE.match(line)
            if m:
                stack.append(m.group(1))
                continue
            m = END_RE.match(line)
            if m:
                if stack and stack[-1] == m.group(1):
                    stack.pop()
                elif m.group(1) in stack:
                    while stack and stack.pop() != m.group(1):
                        pass
                continue
            m = DECL_RE.match(line)
            if m:
                full = ".".join(stack + [m.group(1)])
                names.setdefault(full, None)
    return list(names)


def parse_print_output(text: str) -> tuple[dict[str, list[str]], list[str]]:
    # Lean wraps long axiom lists across lines; fold a record while its
    # bracket list is still open.
    records: list[str] = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if records and "depends on axioms: [" in records[-1] and "]" not in records[-1]:
            records[-1] += " " + line.strip()
        else:
            records.append(line)
    seen: dict[str, list[str]] = {}
    unknown: list[str] = []
    for line in records:
        line = line.strip()
        m = PRINT_DEP_RE.match(line)
        if m:
            seen[m.group(1)] = [a.strip() for a in m.group(2).split(",") if a.strip()]
            continue
        m = PRINT_NOAX_RE.match(line)
        if m:
            seen[m.group(1)] = []
            continue
        m = UNKNOWN_RE.search(line)
        if m:
            unknown.append(m.group(1))
    return seen, unknown


LEAN = _find_lean()
SHARED = pathlib.Path("/root/lean/medium/.lake")


def _lean_env(root: Path) -> dict:
    """LEAN_PATH: собранные oleans worktree + общий Mathlib.

    Сначала build/lib самого worktree (там Medium.olean, Legacy, бандлы),
    затем packages общего Mathlib. Порядок важен: своё раньше чужого.
    """
    parts = [str(root / "laws/.lake/build/lib/lean")]
    parts.append(str(SHARED / "build/lib/lean"))
    # Пакеты ищутся в двух местах: общий магазин (локальная машина, где
    # `laws/.lake/packages` — симлинк в него) и сам worktree (хостед-раннер:
    # там `lake exe cache get` кладёт настоящие каталоги в `laws/.lake/packages`).
    # Без второго пути LEAN_PATH на раннере не видел Mathlib, и аксиомы падали
    # бы «unknown module prefix» уже после починки пути к lean
    # (прогон 48214223594: EACCES; следующий класс ошибки был бы этот).
    for base in (SHARED / "packages", root / "laws/.lake/packages"):
        if not base.exists():
            continue
        for d in sorted(base.glob("*/.lake/build/lib/lean")):
            if str(d) not in parts:
                parts.append(str(d))
    return {**__import__("os").environ, "LEAN_PATH": ":".join(parts)}


def _law_root_modules(names: list[str]) -> list[str]:
    """Модули `laws/*.lean` (не в подкаталогах), нужные для имён.

    Бандл exper лежит как `laws/Viability.lean` с `namespace Medium`.
    Чтобы `#print axioms Medium.markNext_permanent` нашёл константу,
    нужен `import Viability`. Определяем по файлу, где объявлено имя.
    """
    laws_dir = ROOT / "laws"
    if not laws_dir.exists():
        return []
    # какие имена мы спрашиваем (последний сегмент)
    want = {n.split(".")[-1] for n in names}
    found: set[str] = set()
    for f in sorted(laws_dir.glob("*.lean")):
        if f.stem in ("Medium", "Legacy"):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        decl = re.findall(r"^\s*(?:theorem|lemma)\s+([A-Za-z_][\w']*)", text, re.M)
        if want & set(decl):
            # Служебные файлы с точкой в имени (ShockShape.integration) НЕ
            # импортируем: имя с точкой невалидно как модуль и роняет ВЕСЬ
            # probe — отсюда были 438 ложных расхождений (02.12).
            if "." in f.stem:
                continue
            found.add(f.stem)
    return sorted(found)


def axiom_problems(root: Path, names: list[str]) -> list[str]:
    if not names:
        return ["no theorems found under laws/ - the axiom layer has nothing to check"]
    problems: list[str] = []
    with tempfile.NamedTemporaryFile(
        "w", suffix=".lean", delete=False, encoding="utf-8"
    ) as tf:
        # Бандлы в laws/ (Viability, ShockShape, DriftRace, MonitorGap, ...) НЕ
        # входят в Medium: они сами его импортируют. Без отдельного import их
        # декларации невидимы, и #print axioms пишет unknown constant —
        # отсюда 438 ложных «расхождений» (02.12).
        tf.write("import Medium\nimport Legacy\n")
        for extra in _law_root_modules(names):
            tf.write(f"import {extra}\n")
        for name in names:
            tf.write(f"#print axioms {name}\n")
        probe = Path(tf.name)
    # Потолок времени считается от числа теорем, а не берётся числом. Прогон 12.12 упал
    # трейсбеком TimeoutExpired на 905 теоремах при общем гейте: прибор мерил аксиомы, а
    # упирался в календарь. 900 с хватало, пока теорем было меньше; теперь база 300 с плюс
    # 2 с на теорему, и это названо в сообщении, если не уложились.
    timeout_s = max(900, 300 + 2 * len(names))
    try:
        try:
            proc = subprocess.run(
                # str(probe), NOT probe.name: Path.name is the bare file name, and
                # lean resolves it against cwd (laws/), where the probe is not.
                # НЕ `lake env lean`: lake при каждом вызове пересоздаёт и
                # ОЧИЩАЕТ .lake/build (проверено 02.12: 0 oleans после вызова),
                # поэтому probe не видел ни Medium, ни бандлы — отсюда 438 ложных
                # «расхождений». Зовём lean напрямую с LEAN_PATH на собранные oleans.
                [str(LEAN), str(probe)],
                cwd=root / "laws",
                env=_lean_env(root),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            problems.append(
                "аудит аксиом не уложился в %d с (%d теорем): это не расхождение аксиом, "
                "а нехватка времени" % (timeout_s, len(names))
            )
            return problems
        except OSError as exc:
            # Прибор обязан назвать причину, а не отдать traceback: прогон
            # 48214223594 показал в аннотации только EACCES и путь.
            problems.append(
                f"не смог запустить lean ({LEAN}): {exc.strerror or exc}"
            )
            return problems
        text = proc.stdout + "\n" + proc.stderr
        if proc.returncode != 0:
            problems.append(f"lake env lean exited {proc.returncode}")
        seen, unknown = parse_print_output(text)
        for name in unknown:
            problems.append(f"unknown constant for #print axioms: {name}")
        for name in names:
            if name not in seen:
                problems.append(f"no #print axioms output for {name}")
                continue
            extra = [a for a in seen[name] if a not in ALLOWED_AXIOMS]
            if extra:
                problems.append(
                    f"{name} rests on non-standard axioms: {', '.join(extra)}"
                )
        for line in text.splitlines():
            low = line.lower()
            if "error(" in low or "error:" in low or "warning:" in low:
                print(f"    lean: {line.strip()[:160]}")
    finally:
        probe.unlink(missing_ok=True)
    return problems


def selftest() -> list[str]:
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="leanax-") as temp:
        root = Path(temp)
        (root / "laws" / "Medium").mkdir(parents=True)
        (root / "checks").mkdir(parents=True)
        (root / "laws" / "Medium" / "A.lean").write_text(
            "axiom foo : False\ntheorem t : True := trivial\n", encoding="utf-8")
        (root / "laws" / "Medium" / "B.lean").write_text(
            "theorem u : True := by admit\n", encoding="utf-8")
        (root / "laws" / "Medium" / "C.lean").write_text(
            "def v : Bool := native_decide (1 = 1)\n", encoding="utf-8")
        (root / "laws" / "Medium" / "D.lean").write_text(
            "-- axiom in a comment only: /- axiom in a block too -/\n"
            "theorem w : True := trivial\n",
            encoding="utf-8")
        baseline_path = root / "checks" / "lean_axioms_baseline.json"
        baseline_path.write_text(
            json.dumps(
                {"version": 1, "since": "2026-11-30T00:00Z", "allowed": []},
                ensure_ascii=False,
            ),
            encoding="utf-8")
        files = law_files(root / "laws")

        probs = grep_problems(root, files, baseline_path)
        joined = "\n".join(probs)
        if "axiom" not in joined:
            problems.append("grep layer did not flag an injected axiom")
        if "admit" not in joined:
            problems.append("grep layer did not flag an injected admit")
        if "native_decide" not in joined:
            problems.append("grep layer did not flag an injected native_decide")
        if "D.lean" in joined:
            problems.append("grep layer flagged words inside comments")

        # baseline excuses exactly the known count, never more
        baseline_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "since": "2026-11-30T00:00Z",
                    "allowed": [
                        {"file": "laws/Medium/A.lean", "kind": "axiom", "count": 1}
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8")
        probs = grep_problems(root, files, baseline_path)
        joined = "\n".join(probs)
        if "laws/Medium/A.lean" in joined:
            problems.append("grep layer ignored the baseline entry")
        (root / "laws" / "Medium" / "A.lean").write_text(
            "axiom foo : False\naxiom bar : False\n", encoding="utf-8")
        files = law_files(root / "laws")
        probs = grep_problems(root, files, baseline_path)
        joined = "\n".join(probs)
        if "1 new `axiom`" not in joined:
            problems.append("grep layer did not count above the baseline")

        # full names through namespaces
        (root / "laws" / "Medium" / "E.lean").write_text(
            "namespace Medium\ntheorem inner : True := trivial\nend Medium\n"
            "theorem plain : True := trivial\n",
            encoding="utf-8")
        files = law_files(root / "laws")
        names = decl_names(root, files)
        if "Medium.inner" not in names:
            problems.append("decl_names lost the namespace prefix")
        if "plain" not in names:
            problems.append("decl_names dropped a bare theorem")

        # parser of #print axioms output (real Lean 4.36 format): wrapped
        # axiom lists fold into one record; prime apostrophes survive
        sample = (
            "'Medium.long' depends on axioms: [propext,\n"
            " Classical.choice,\n"
            " Quot.sound]\n"
            "'Medium.variance_nonneg'' does not depend on any axioms\n"
            "error(lean.unknownIdentifier): Unknown constant `nope`\n"
        )
        seen, unknown = parse_print_output(sample)
        if seen.get("Medium.long") != ["propext", "Classical.choice", "Quot.sound"]:
            problems.append("parser did not fold a wrapped axiom list")
        if seen.get("Medium.variance_nonneg'") != []:
            problems.append("parser did not read the prime-name no-axioms line")
        if unknown != ["nope"]:
            problems.append("parser did not read the unknown-constant line")

        # runner layout (прогон 48214223594): `laws/.lake/packages` — настоящие
        # каталоги, общего магазина `/root/lean/medium` нет. Без них LEAN_PATH
        # не видит Mathlib, и любая теорема падает «unknown module prefix».
        pkg = root / "laws" / ".lake" / "packages" / "mathlib" / ".lake" / \
            "build" / "lib" / "lean"
        pkg.mkdir(parents=True)
        env = _lean_env(root).get("LEAN_PATH", "")
        parts = env.split(":")
        if parts[0] != str(root / "laws/.lake/build/lib/lean"):
            problems.append("LEAN_PATH did not put the worktree build first")
        if str(pkg) not in parts:
            problems.append("LEAN_PATH did not see packages inside the worktree")

        # Прибор обязан назвать причину, а не отдать traceback: прогон
        # 48214223594 дал в аннотации голый EACCES без строки-объяснения.
        global LEAN
        saved = LEAN
        try:
            bogus = root / "not-executable-lean"
            bogus.write_text("#!/bin/sh\n", encoding="utf-8")
            bogus.chmod(0o644)
            LEAN = bogus
            probs = axiom_problems(root, ["Medium.t"])
        finally:
            LEAN = saved
        joined = "\n".join(probs)
        if "не смог запустить lean" not in joined:
            problems.append("a non-executable lean did not yield a named problem")
        if str(bogus) not in joined:
            problems.append("the named problem lost the path it failed on")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Audit of axioms under laws/")
    parser.add_argument("--selftest", action="store_true",
                        help="run a temporary-tree regression test")
    args = parser.parse_args(argv)
    if args.selftest:
        problems = selftest()
        if problems:
            for problem in problems:
                print(f"  WRONG {problem}")
            print(f"РАСХОЖДЕНИЙ: {len(problems)}")
            return 1
        print("lean_axioms selftest passed")
        return 0
    files = law_files(LAWS)
    problems = grep_problems(ROOT, files, BASELINE)
    names = decl_names(ROOT, files)
    print(f"теорем под #print axioms: {len(names)}")
    problems += axiom_problems(ROOT, names)
    for problem in problems:
        print(f"  WRONG {problem}")
    print()
    if problems:
        print(f"РАСХОЖДЕНИЙ: {len(problems)}")
        return 1
    print("Аудит аксиом чист: только propext, Classical.choice, Quot.sound.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
