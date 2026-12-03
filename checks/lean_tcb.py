#!/usr/bin/env python3
"""checks/lean_tcb.py — прибор за доверенной вычислительной базой (TCB) доказательств.

## Зачем

Зелёная сборка говорит «ядро не возражает против того, что ему дали», и ничего
не говорит о том, ЧТО ему дали. Доверенная база Lean — это ядро плюс всё, что
ядру разрешено не проверять: аксиомы, `sorry` и вычисления, отданные
компилятору. Про аксиомы прибор есть (`checks/lean_axioms.py`), но два пробела
он закрыть не может:

1. `native_decide` доказывает утверждение не в ядре, а в сгенерированном коде:
   утверждение верно потому, что скомпилированная программа посчитала `true`.
   В доверенную базу это добавляет `Lean.ofReduceBool`, и увидеть его может
   только аксиомный слой — то есть лишь для теорем, до которых доходит
   `#print axioms` (`laws/Medium` и `laws/Legacy` после успешной сборки). Файл,
   не импортированный этими библиотеками, сломанная сборка или ручная запись
   аксиомы оставляют `native_decide` невидимым. Текстовый слой `lean_axioms`
   краснеет на новое вхождение только против своего baseline-манифеста, а
   расширяется манифест парой `file`+`count` — без причины и без владельца:
   долг можно записать, ничего не объяснив.
2. Пины тулчейна. `laws/lean-toolchain` и `laws/lake-manifest.json` лежат в git,
   но ничто не удерживает их смысл: `rev` в манифесте может стать `main`
   (движущаяся цель: сборка завтра не та, что сегодня), `lean-toolchain` —
   опустеть, файл — исчезнуть из индекса. Гейт при этом останется зелёным:
   `lake build` соберёт то, что уже лежит в `.lake`, и о подмене пина не узнает.

## Что проверяется

1. В `laws/**/*.lean` (кроме `.lake`) нет `native_decide` и нет `ofReduceBool` —
   аксиомы, которую `native_decide` оставляет после себя: запрещать тактику и
   разрешать её результат было бы дырой ровно в том месте, ради которого прибор
   написан. Смотрится КОД: комментарии и строковые литералы вырезаются тем же
   лексером, что и в `checks/sorry_code.py`, — одна реализация на репозиторий,
   чтобы два прибора не разошлись в том, что считать кодом.
2. Исключение — только файл, названный в `lab/policy/lean-tcb-allow.json`
   (`{"allow": [{"path": "laws/...", "reason": "..."}]}`). Запись без `reason`
   не разрешение, а молчание: красное. Запись на несуществующий файл — красное
   тоже, иначе список копит мёртвые обещания и «разрешено» перестаёт означать
   «разрешено осознанно».
3. `laws/lean-toolchain` и `laws/lake-manifest.json` существуют и отслеживаются
   git (`git ls-files`): файл на диске, которого нет в индексе, не переживёт
   checkout, и у следующего агента гейт позеленеет уже без пина (P-064 — та же
   дыра, что была у `policy_check.py`).
4. `lean-toolchain` содержит непустую версию вида `leanprover/lean4:vX.Y.Z...`,
   а каждая запись `packages[*]` манифеста имеет `rev`, совпадающий с
   `[0-9a-f]{40}`: ветка вместо коммита — не пин, а обещание пина.

## Использование

    python3 checks/lean_tcb.py             # rc=1 при любом нарушении
    python3 checks/lean_tcb.py --check     # то же, режим назван явно
    python3 checks/lean_tcb.py --json
    python3 checks/lean_tcb.py --selftest  # обе стороны: 16 кейсов, из них 10 подложенных дефектов

## Границы

Проверяется, чем доказательство имеет ПРАВО быть доказанным, а не чем оно
является: аксиомы — `lean_axioms`, `sorry`/`admit` — `sorry_code`, тавтологии —
`lean_tautology`. Здесь только TCB и только пины; дублировать соседей значило бы
завести второе место, где написано одно правило.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))

from sorry_code import strip_comments_and_strings  # noqa: E402

ALLOW = ROOT / "lab" / "policy" / "lean-tcb-allow.json"

# `native_decide` — тактика, `ofReduceBool` — аксиома, которую она оставляет.
FORBIDDEN = {
    "native_decide": re.compile(r"\bnative_decide\b"),
    "ofReduceBool": re.compile(r"\bofReduceBool\b"),
}
TOOLCHAIN_RE = re.compile(r"^leanprover/lean4:v\d+\.\d+\.\d+")
REV_RE = re.compile(r"^[0-9a-f]{40}")
PINS = ("laws/lean-toolchain", "laws/lake-manifest.json")


def law_files(laws: pathlib.Path) -> list[pathlib.Path]:
    return sorted(
        p for p in laws.rglob("*.lean")
        if p.is_file() and ".lake" not in p.parts
    )


def load_allow(path: pathlib.Path, root: pathlib.Path) -> tuple[dict[str, str], list[str]]:
    """Разрешения как словарь путь→причина. Проблемы возвращаются, а не бросаются.

    Отсутствие файла — красное: прибор, который молча живёт без списка
    исключений, неотличим от прибора без запрета.
    """
    rel = _rel(path, root)
    if not path.exists():
        return {}, [f"нет файла разрешений {rel}" + chr(58) + " без него правило 1 не проверить"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, [f"{rel}" + chr(58) + f" не читается: {exc}"]
    entries = data.get("allow") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return {}, [f"{rel}" + chr(58) + " нет списка allow"]
    allowed: dict[str, str] = {}
    problems: list[str] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            problems.append(f"{rel}" + chr(58) + f" allow[{index}] не объект")
            continue
        target = entry.get("path")
        reason = entry.get("reason")
        if not isinstance(target, str) or not target.strip():
            problems.append(f"{rel}" + chr(58) + f" allow[{index}]" + chr(58) + " пустой path")
            continue
        if not isinstance(reason, str) or not reason.strip():
            problems.append(
                f"{rel}" + chr(58) + f" allow[{index}] ({target.strip()})" + chr(58)
                + " нет reason — разрешение без причины не разрешение"
            )
            continue
        allowed[target.strip()] = reason.strip()
    return allowed, problems


def dead_allowances(allowed: dict[str, str], laws: list[pathlib.Path],
                    root: pathlib.Path) -> list[str]:
    present = {_rel(p, root) for p in laws}
    return [
        f"allow называет {rel}, которого нет среди laws/**/*.lean"
        for rel in sorted(allowed) if rel not in present
    ]


def native_problems(root: pathlib.Path, laws: list[pathlib.Path],
                    allowed: dict[str, str]) -> list[str]:
    found: list[str] = []
    for path in laws:
        rel = _rel(path, root)
        if rel in allowed:
            continue
        code = strip_comments_and_strings(path.read_text(encoding="utf-8", errors="replace"))
        for kind, rx in FORBIDDEN.items():
            for match in rx.finditer(code):
                line = code.count(chr(10), 0, match.start()) + 1
                found.append(
                    f"{rel}" + chr(58) + f"{line}" + chr(58)
                    + f" `{kind}` в коде — вывод считает компилятор, а не ядро"
                )
    return found


def git_tracked(root: pathlib.Path) -> set[str] | None:
    """Пути в индексе, либо None: «git не отвечает» — это провал, а не «всё в git»."""
    try:
        proc = subprocess.run(["git", "-C", str(root), "ls-files"],
                              capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return {line.strip() for line in proc.stdout.splitlines() if line.strip()}


def pin_problems(root: pathlib.Path, tracked: set[str] | None) -> tuple[list[str], int, str]:
    """Пины тулчейна. Возвращает (нарушения, число пакетов, версия тулчейна)."""
    problems: list[str] = []
    packages = 0
    version = ""
    if tracked is None:
        problems.append("git ls-files не отвечает — отслеживаемость пинов проверить нечем")
    for rel in PINS:
        path = root / rel
        if not path.is_file():
            problems.append(f"{rel}" + chr(58) + " файла нет")
        elif tracked is not None and rel not in tracked:
            problems.append(f"{rel}" + chr(58) + " есть на диске, но не в git — после checkout пина не станет")

    toolchain = root / "laws" / "lean-toolchain"
    if toolchain.is_file():
        text = toolchain.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            problems.append("laws/lean-toolchain" + chr(58) + " пустой — версия тулчейна не зафиксирована")
        elif not TOOLCHAIN_RE.match(text):
            problems.append(
                "laws/lean-toolchain" + chr(58)
                + f" {text.splitlines()[0][:60]!r} не вида leanprover/lean4:vX.Y.Z"
            )
        else:
            version = text.splitlines()[0]

    manifest = root / "laws" / "lake-manifest.json"
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            problems.append("laws/lake-manifest.json" + chr(58) + f" не читается: {exc}")
        else:
            entries = data.get("packages") if isinstance(data, dict) else None
            if not isinstance(entries, list):
                problems.append("laws/lake-manifest.json" + chr(58) + " нет списка packages")
            else:
                packages = len(entries)
                for index, package in enumerate(entries):
                    name = package.get("name") if isinstance(package, dict) else "?"
                    rev = package.get("rev") if isinstance(package, dict) else None
                    if not isinstance(rev, str) or not REV_RE.fullmatch(rev):
                        problems.append(
                            "laws/lake-manifest.json" + chr(58)
                            + f" packages[{index}] {name}" + chr(58) + f" rev={rev!r}"
                            + " не полный 40-hex коммит — движущаяся ссылка не пин"
                        )
    return problems, packages, version


def audit(root: pathlib.Path, allow_path: pathlib.Path,
          tracked: set[str] | None) -> tuple[list[str], dict[str, object]]:
    allowed, problems = load_allow(allow_path, root)
    laws = law_files(root / "laws")
    problems = list(problems)
    problems += dead_allowances(allowed, laws, root)
    problems += native_problems(root, laws, allowed)
    pin_problems_found, packages, version = pin_problems(root, tracked)
    problems += pin_problems_found
    stats: dict[str, object] = {
        "laws": len(laws),
        "allowed": len(allowed),
        "packages": packages,
        "toolchain": version,
    }
    return problems, stats


def check(root: pathlib.Path = ROOT, allow_path: pathlib.Path | None = None,
          as_json: bool = False) -> int:
    allow_path = allow_path or root / "lab" / "policy" / "lean-tcb-allow.json"
    found, stats = audit(root, allow_path, git_tracked(root))
    if as_json:
        print(json.dumps({"problems": found, "stats": stats}, ensure_ascii=False, indent=2))
    else:
        for item in found:
            print(f"  РАСХОЖДЕНИЕ: {item}")
    if found:
        print(f"LEAN_TCB_RED: {len(found)} нарушений")
        return 1
    if not as_json:
        print(
            f"LEAN_TCB_GREEN: {stats['laws']} файлов laws/** без native_decide "
            f"(разрешено {stats['allowed']}), пины целы: {stats['toolchain']}, "
            f"пакетов {stats['packages']}"
        )
    return 0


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

    rev = "2ddf59c8f14245864e6c0ed227a2dab76b9efea2"
    with tempfile.TemporaryDirectory(prefix="lean-tcb-") as tmp:
        root = pathlib.Path(tmp)
        (root / "laws" / "Medium").mkdir(parents=True)
        allow_path = root / "lab" / "policy" / "lean-tcb-allow.json"
        allow_path.parent.mkdir(parents=True)
        clean_allow = {"_comment": "selftest", "allow": []}
        allow_path.write_text(json.dumps(clean_allow, ensure_ascii=False), encoding="utf-8")
        (root / "laws" / "lean-toolchain").write_text(
            "leanprover/lean4:v4.36.0-rc2", encoding="utf-8")
        (root / "laws" / "lake-manifest.json").write_text(
            json.dumps({"version": "1.3.0",
                        "packages": [{"name": "mathlib", "rev": rev}]}),
            encoding="utf-8")
        lean = root / "laws" / "Medium" / "A.lean"
        clean_lean = "theorem t : True := trivial\ndef v : Bool := true\n"
        lean.write_text(clean_lean, encoding="utf-8")
        tracked = {"laws/lean-toolchain", "laws/lake-manifest.json"}

        def joined() -> str:
            return "\n".join(audit(root, allow_path, tracked)[0])

        chk("чистое дерево зелёное", audit(root, allow_path, tracked)[0] == [])

        lean.write_text("theorem t : True := by native_decide\n", encoding="utf-8")
        chk("native_decide в файле краснеет", "native_decide" in joined())

        allow_path.write_text(json.dumps(
            {"_comment": "selftest",
             "allow": [{"path": "laws/Medium/A.lean", "reason": "selftest: опытный файл"}]},
            ensure_ascii=False), encoding="utf-8")
        chk("тот же файл в allow с причиной зелёный", audit(root, allow_path, tracked)[0] == [])

        allow_path.write_text(json.dumps(
            {"_comment": "selftest", "allow": [{"path": "laws/Medium/A.lean"}]},
            ensure_ascii=False), encoding="utf-8")
        chk("allow без reason краснеет", "reason" in joined())

        allow_path.write_text(json.dumps(
            {"_comment": "selftest",
             "allow": [{"path": "laws/Medium/Gone.lean", "reason": "selftest"}]},
            ensure_ascii=False), encoding="utf-8")
        chk("allow на несуществующий файл краснеет", "Gone.lean" in joined())

        allow_path.write_text(json.dumps(clean_allow, ensure_ascii=False), encoding="utf-8")
        lean.write_text(clean_lean, encoding="utf-8")
        chk("дерево снова зелёное", audit(root, allow_path, tracked)[0] == [])

        lean.write_text("axiom wrong : True\n"
                        "theorem t : True := Lean.ofReduceBool wrong\n", encoding="utf-8")
        chk("ручная запись Lean.ofReduceBool краснеет", "ofReduceBool" in joined())
        lean.write_text("-- native_decide в комментарии это не код\n" + clean_lean,
                        encoding="utf-8")
        chk("native_decide в комментарии не краснеет", audit(root, allow_path, tracked)[0] == [])
        lean.write_text(clean_lean, encoding="utf-8")

        manifest = root / "laws" / "lake-manifest.json"
        manifest.write_text(json.dumps({"version": "1.3.0",
                                        "packages": [{"name": "mathlib", "rev": "main"}]}),
                            encoding="utf-8")
        chk("rev=main вместо 40-hex краснеет", "main" in joined())
        manifest.write_text(json.dumps({"version": "1.3.0", "packages": [
            {"name": "mathlib", "rev": rev}]}), encoding="utf-8")
        chk("полный 40-hex rev зелёный", audit(root, allow_path, tracked)[0] == [])

        toolchain = root / "laws" / "lean-toolchain"
        toolchain.write_text("\n", encoding="utf-8")
        chk("пустой lean-toolchain краснеет", "пустой" in joined())
        toolchain.unlink()
        chk("отсутствующий lean-toolchain краснеет", "lean-toolchain" in joined())
        toolchain.write_text("leanprover/lean4:v4.36.0-rc2", encoding="utf-8")
        chk("пин на месте — снова зелёный", audit(root, allow_path, tracked)[0] == [])

        chk("пин вне git краснеет (после checkout его нет)",
            "не в git" in "\n".join(audit(root, allow_path, set())[0]))

        chk("git молчит — красный, а не зелёный",
            "ls-files" in "\n".join(audit(root, allow_path, None)[0]))

        allow_path.unlink()
        chk("нет файла разрешений — красный", "разрешений" in joined())

    print(f"SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def _rel(path: pathlib.Path, root: pathlib.Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Доверенная вычислительная база доказательств: native_decide и пины тулчейна")
    parser.add_argument("--check", action="store_true",
                        help="режим по умолчанию, названный явно")
    parser.add_argument("--root", type=pathlib.Path, default=ROOT)
    parser.add_argument("--allow", type=pathlib.Path, default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true",
                        help="временное дерево с подложенными дефектами")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    return check(args.root, args.allow, as_json=args.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
