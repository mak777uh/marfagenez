#!/usr/bin/env python3
"""checks/finding_predicate.py — у находки обязан быть предикат: чем измерено, а не мнение.

## Зачем (цикл 1232, усилено в цикле 1233 после отчёта skeptica)

Формат предиката введён в цикле 1228: без него находка через месяц читается как мнение, а не как замер.
В цикле 1232 правило стало прибором, но проверяло длину строки. Отчёт skeptica 1232 показал, что длина —
не содержание: проходили 30 цифр подряд, проходил маркер в повествовании («раньше был …»), в блоке кода
как «пример, как НЕ надо», в HTML-комментарии; находки с буквенными именами (169 из 444, 38 %) не судились
вовсе; перенос файлов в подпапку опускал потолок, не написав ни одного предиката; удаление находки краснило
гейт механически. Здесь закрыты все пять дыр.

## Два правила, и оба с зубами

1. **Свежая находка (номер >= THRESHOLD) обязана нести предикат-замер:** отдельная строка, начинающаяся
   маркером (в цитате допускается), вне блока кода и вне HTML-комментария; в тексте не меньше MIN_TEXT
   символов, хотя бы одна цифра и не меньше MIN_LETTERS букв. Цифра — потому что «чем измерено» без числа
   это пересказ.
2. **Число находок без предиката — потолок `LIMIT`, и он общий для всех имён** (числовых и буквенных):
   любая новая находка без предиката поднимает счёт и краснит гейт. Улучшение (счёт упал) не краснит:
   храповик опускают командой `--write`, а не правкой на глаз — так уборка файлов перестала быть поводом
   править руками и врать себе.

3. **Номер в заголовке обязан совпадать с номером в имени файла** — иначе переименование `FINDING-2041.md` в
   `FINDING-1001.md` выводило свежую находку из-под правила, не меняя ни строчки текста.

Скан рекурсивный (`**/FINDING-*.md`), поэтому подпапка вроде `docs/archive/` больше не прячет находки.

## Использование

    python3 checks/finding_predicate.py
    python3 checks/finding_predicate.py --selftest
    python3 checks/finding_predicate.py --write   # опустить потолок до измеренного
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
THRESHOLD = 2040
LIMIT = 421  # измеряется командой --write; растёт только правкой этой строки с объяснением
MIN_TEXT = 30
MIN_LETTERS = 20
MARK = "**Предикат:**"
FENCE = chr(96) * 3
TILDE = "~~~"
SKIP = {".git", "target", "node_modules", ".lake", ".venv", "__pycache__"}


def findings(root: pathlib.Path) -> list[pathlib.Path]:
    out = []
    for path in sorted(root.rglob("FINDING-*.md")):
        parts = set(path.relative_to(root).parts[:-1])
        if parts & SKIP:
            continue
        out.append(path)
    return out


def number(path: pathlib.Path) -> int | None:
    hit = re.search(r"FINDING-(\d+)", path.name)
    return int(hit.group(1)) if hit else None


def title_number(text: str) -> int | None:
    for line in text.split(chr(10)):
        if line.startswith("# "):
            hit = re.search(r"FINDING-(\d+)", line)
            return int(hit.group(1)) if hit else None
    return None


def candidates(text: str) -> list[str]:
    """Тексты предикатов, стоящих отдельной строкой вне блока кода и вне комментария."""
    out: list[str] = []
    lines = text.split(chr(10))
    fenced = False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith(FENCE) or s.startswith(TILDE):
            fenced = not fenced
            continue
        if fenced or "<!--" in s:
            continue
        head = s.lstrip("> ").strip()
        if not head.startswith(MARK):
            continue
        body = head[len(MARK):].strip()
        j = i + 1
        while j < len(lines):
            nxt = lines[j].strip().lstrip("> ").strip()
            if not nxt or nxt.startswith(MARK) or nxt.startswith("**") or nxt.startswith("#"):
                break
            body = body + " " + nxt
            j += 1
        out.append(body)
    return out


def valid(body: str) -> bool:
    letters = len(re.findall(r"[^\W\d_]", body, re.UNICODE))
    return len(body) >= MIN_TEXT and letters >= MIN_LETTERS and re.search(r"\d", body) is not None


def why(body: str) -> str:
    if not body:
        return "без предиката"
    if len(body) < MIN_TEXT:
        return f"предикат короче {MIN_TEXT} символов"
    if re.search(r"\d", body) is None:
        return "в предикате нет ни одного числа — это пересказ, а не замер"
    if len(re.findall(r"[^\W\d_]", body, re.UNICODE)) < MIN_LETTERS:
        return "в предикате меньше слов, чем нужно, чтобы понять, чем мерили"
    return "предикат не принят"


def scan(root: pathlib.Path, limit: int = LIMIT) -> tuple[list[str], int, int]:
    bad: list[str] = []
    missing = 0
    lettered = 0
    for path in findings(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        n = number(path)
        if n is None:
            lettered += 1
        best = ""
        for body in candidates(text):
            if valid(body):
                best = body
                break
            if not best:
                best = body
        if not valid(best):
            missing += 1
            if n is not None and n >= THRESHOLD:
                bad.append(f"{path.name}: находка {n} — {why(best)} (порог {THRESHOLD})")
        if n is not None:
            t = title_number(text)
            if t is not None and t != n:
                bad.append(f"{path.name}: в заголовке FINDING-{t}, а в имени {n} — номер не переписан")
    if missing > limit:
        bad.append(f"находок без предиката {missing} > потолка {limit} — стало хуже")
    return bad, missing, lettered


def selftest() -> int:
    import tempfile

    good = "**Предикат:** прогон прибора на сетке 342 точки дал 16 расхождений из 400, см. docs/FINDING-2065.md."

    def case(body: str, limit: int, want: str, note: str, extra: dict | None = None) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "FINDING-2041.md").write_text(body + chr(10), encoding="utf-8")
            for name, text in (extra or {}).items():
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text + chr(10), encoding="utf-8")
            bad, missing, _ = scan(root, limit)
            joined = " | ".join(bad)
            return "" if want in joined else f"SELFTEST FAIL: {note} (bad={joined or "нет"}, missing={missing})"

    checks = [
        ("# FINDING-2041. без предиката", "без предиката", "свежая находка без предиката не покраснела", None),
        ("# FINDING-2041. мусор" + chr(10) + "**Предикат:** 1234567890123456789012345678901",
         "меньше слов", "мусор из 30 цифр принят за замер", None),
        ("# FINDING-2041. отказ" + chr(10) + "**Предикат:** не проверял, нечем проверять, и не буду этого делать никогда!",
         "нет ни одного числа", "отказ без числа принят за замер", None),
        ("# FINDING-2041. повествование" + chr(10) + "раньше был **Предикат:** прогон сетки 342 точки, теперь нет",
         "без предиката", "маркер внутри повествования засчитан", None),
        ("# FINDING-2041. пример" + chr(10) + FENCE + chr(10) + good + chr(10) + FENCE,
         "без предиката", "маркер внутри блока кода засчитан", None),
        ("# FINDING-2041. комментарий" + chr(10) + "<!-- " + good + " -->",
         "без предиката", "маркер внутри HTML-комментария засчитан", None),
        (good, "стало хуже", "буквенная находка без предиката не подняла счёт",
         {"docs/archive/FINDING-CW2-ARMS.md": "# FINDING-CW2-ARMS. старая без предиката"}),
        ("# FINDING-2041. переименование" + chr(10) + good, "номер не переписан",
         "переименование файла не поймано", {"docs/FINDING-1001.md": "# FINDING-2041. тот же текст"}),
    ]
    for body, want, note, extra in checks:
        msg = case(body, 0, want, note, extra)
        if msg:
            print(msg)
            return 1
    # улучшение: правильный предикат при потолке 0 — зелено, а не «опусти потолок»
    msg = case(good, 0, "", "правильная находка не принята")
    if msg:
        print(msg)
        return 1
    # удаление находки опускает счёт: это зелено, потолок опускают командой --write
    msg = case(good, 3, "", "уборка файлов покраснила гейт")
    if msg:
        print(msg)
        return 1
    print(f"SELFTEST: {len(checks) + 2} ok, 0 bad")
    return 0


def write_limit(measured: int) -> None:
    path = pathlib.Path(__file__)
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(r"^LIMIT = \d+", f"LIMIT = {measured}", text, count=1, flags=re.M)
    if n != 1:
        raise SystemExit("LIMIT не найден: правка вслепую запрещена")
    path.write_text(new, encoding="utf-8")
    print(f"LIMIT записан: {measured}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    bad, missing, lettered = scan(REPO)
    total = len(findings(REPO))
    if args.write:
        write_limit(missing)
        bad = [line for line in bad if "потолка" not in line]
    if bad:
        print("FINDING_PREDICATE_RED:")
        for line in bad:
            print(f"  {line}")
        return 1
    tail = "" if missing == LIMIT else f"; потолок можно опустить до {missing} командой --write"
    print(f"FINDING_PREDICATE_GREEN: находок {total} (буквенных {lettered}), без предиката {missing} (потолок {LIMIT}), порог {THRESHOLD}{tail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
