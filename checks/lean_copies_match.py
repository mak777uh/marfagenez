#!/usr/bin/env python3
"""checks/lean_copies_match.py — интеграционная копия не имеет права разойтись с модулем.

## Зачем (аудит 02.12, пункт «спутник»; T4)

В `laws/` лежат файлы-копии модулей с суффиксом `.integration.lean`. Они не
импортируются никем (`checks/reach.py` считает их unreachable) и существуют как
вторая копия текста доказательств. Это дрейф-риск того же класса, который для
Verus уже закрыт проверкой совпадения копий: правку в модуле можно забыть
повторить в копии, и никто этого не увидит.

Проверено 02.12: `laws/ShockShape.integration.lean` содержит те же 24 имени
теорем в том же порядке, что `laws/Medium/ShockShape.lean`, а разница текста —
только 9 строк `#print axioms`, которые копия несёт для ручных прогонов.

## Что считается (и почему именно так)

* **Копия** — `laws/**/X.integration.lean`.
* **Модуль** — `laws/Medium/X.lean` или `laws/X.lean` (первый найденный).
  Если модуля нет — это не «копия», а самостоятельный файл: он попадёт в
  отчёт как `без пары` и **не** покраснеет (иначе правило начнёт требовать
  удаления законной работы).
* Сравниваются: множество и **порядок** имён `theorem`/`lemma` и тело
  доказательств после вырезания строк `#print ...` (они — оснастка ручных
  прогонов, а не содержание) и нормализации пробелов.
* **Probe-исключение** из счётчиков теорем — только явным списком `PROBES` с
  причиной: «это копия, в число теорем дерева не входит». Молчаливых
  исключений нет.

## Использование

    python3 checks/lean_copies_match.py            # --check по умолчанию
    python3 checks/lean_copies_match.py --selftest

Ловушка, на которую уже наступали: `| tail` съедает код возврата. Проверка
печатает вердикт сама, полагаться на обрезку вывода нельзя.
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAWS = ROOT / "laws"

THEOREM_RE = re.compile(r"^(?:private\s+|protected\s+)?(?:theorem|lemma)\s+([A-Za-z0-9_'.]+)", re.M)
PRINT_RE = re.compile(r"^\s*#(?:print|check|eval)\b.*$", re.M)

#: Копии, которые сознательно не входят в счёт теорем дерева. Ключ — путь
#: относительно корня; значение — причина. Проверка различает «исключено
#: решением» и «недостижимо случайно»: первое названо, второе краснеет.
PROBES: dict[str, str] = {
    "laws/ShockShape.integration.lean": (
        "копия Medium/ShockShape.lean для ручных #print axioms; не импортируется, "
        "в число теорем дерева не входит (аудит 02.12, T4)"
    ),
}


def body_of(text: str) -> str:
    """Текст без строк #print и с нормализованными пробелами.

    Вырезаются только оснастка ручного прогона и разница в отступах/переводах
    строк: всё остальное — содержание доказательства, и оно обязано совпадать.
    """
    text = PRINT_RE.sub("", text)
    return "\n".join(line.rstrip() for line in text.strip().splitlines() if line.strip())


def theorem_names(text: str) -> list[str]:
    return THEOREM_RE.findall(text)


def counterpart(copy_path: pathlib.Path) -> pathlib.Path | None:
    stem = copy_path.name[: -len(".integration.lean")]
    for candidate in (LAWS / "Medium" / f"{stem}.lean", LAWS / f"{stem}.lean"):
        if candidate.is_file():
            return candidate
    return None


def compare(copy_text: str, module_text: str) -> list[str]:
    """Расхождения копии с модулем. Пустой список — совпадает."""
    problems: list[str] = []
    copy_names, module_names = theorem_names(copy_text), theorem_names(module_text)
    if copy_names != module_names:
        missing = [n for n in module_names if n not in copy_names]
        extra = [n for n in copy_names if n not in module_names]
        if missing:
            problems.append(f"в копии нет теорем модуля: {', '.join(missing[:6])}")
        if extra:
            problems.append(f"в копии теоремы, которых нет в модуле: {', '.join(extra[:6])}")
        if not missing and not extra:
            problems.append("имена совпадают, но ПОРЯДОК различается")
    if body_of(copy_text) != body_of(module_text):
        problems.append("текст доказательств расходится (кроме строк #print)")
    return problems


def collect() -> list[tuple[pathlib.Path, pathlib.Path | None]]:
    return [(p, counterpart(p)) for p in sorted(LAWS.rglob("*.integration.lean"))]


def check() -> int:
    pairs = collect()
    if not pairs:
        print("копий нет: проверять нечего (это вердикт, а не тишина)")
        return 0
    same = diverged = unpaired = probes = 0
    for copy_path, module in pairs:
        rel = copy_path.relative_to(ROOT).as_posix()
        if module is None:
            unpaired += 1
            print(f"  без пары: {rel} — самостоятельный файл, не копия")
            continue
        problems = compare(
            copy_path.read_text(encoding="utf-8"), module.read_text(encoding="utf-8")
        )
        probe = PROBES.get(rel)
        label = f"{rel} ↔ {module.relative_to(ROOT).as_posix()}"
        if problems:
            diverged += 1
            print(f"  РАСХОЖДЕНИЕ: {label}")
            for problem in problems:
                print(f"    - {problem}")
            continue
        same += 1
        if probe:
            probes += 1
            print(f"  ok (probe, вне счёта теорем): {label}")
        else:
            print(f"  ok: {label}")
    stale = [p for p in PROBES if not (ROOT / p).is_file()]
    if stale:
        print(f"  ОТКАЗ: probe-исключение ссылается на несуществующий файл: {', '.join(stale)}")
        return 1
    print(
        f"копий: {len(pairs)}, совпадает: {same} (из них probe: {probes}), "
        f"расходится: {diverged}, без пары: {unpaired}"
    )
    return 0 if diverged == 0 else 1


CASES = [
    (
        "совпадающие копии не дают расхождений",
        "theorem a : True := by trivial\n#print axioms a\n",
        "theorem a : True := by trivial\n",
        0,
    ),
    (
        "другое тело доказательства — расхождение",
        "theorem a : True := by trivial\n",
        "theorem a : True := by simp\n",
        1,
    ),
    (
        "потерянная в копии теорема — расхождение",
        "theorem a : True := by trivial\n",
        "theorem a : True := by trivial\nlemma b : True := by trivial\n",
        1,
    ),
    (
        "лишняя в копии теорема — расхождение",
        "theorem a : True := by trivial\ntheorem c : True := by trivial\n",
        "theorem a : True := by trivial\n",
        1,
    ),
    (
        "переставленные имена — расхождение (порядок важен)",
        "theorem b : True := by trivial\ntheorem a : True := by trivial\n",
        "theorem a : True := by trivial\ntheorem b : True := by trivial\n",
        1,
    ),
    (
        "строки #print не считаются содержанием",
        "theorem a : True := by trivial\n\n#check a\n#print axioms a\n",
        "theorem a : True := by trivial",
        0,
    ),
    (
        "декларация с отступом объявлением не считается (правило первого столбца)",
        "  theorem a : True := by trivial\n",
        "theorem a : True := by trivial\n",
        1,
    ),
]


def selftest() -> int:
    ok = bad = 0
    for desc, copy_text, module_text, expected in CASES:
        got = 1 if compare(copy_text, module_text) else 0
        if got == expected:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}: ожидалось rc={expected}, получено {got}")
    # пара «копия ↔ модуль» находится по суффиксу, а не по хардкоду имён
    if counterpart(LAWS / "ShockShape.integration.lean") is not None or not LAWS.is_dir():
        ok += 1
    else:
        bad += 1
        print("  FAIL пара для ShockShape.integration не найдена")
    # probe-исключение обязано ссылаться на существующий файл
    if all((ROOT / p).is_file() for p in PROBES):
        ok += 1
    else:
        bad += 1
        print("  FAIL probe-исключение ссылается на несуществующий файл")
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Интеграционные копии Lean против модулей.")
    ap.add_argument("--check", action="store_true", help="проверить (по умолчанию)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv[1:])
    if a.selftest:
        return selftest()
    return check()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
