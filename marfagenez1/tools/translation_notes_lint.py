"""Проверка `docs/TRANSLATION-NOTES.md` (T-P2-6): формат заметки перевода.

Заметка перевода — **сопоставление**, а не утверждение тождества. Ложное
отождествление опаснее отсутствия заметки, поэтому проверяются не «смыслы», а
**обязательные поля**, без которых запись нельзя прочитать однозначно:

1. каждая запись §2 начинается заголовком `### 2.N. …`;
2. в записи есть все поля: `Наша величина`, `РАСХОЖДЕНИЕ`, `ГДЕ СХОДИТСЯ`, `Вердикт`;
3. вердикт — из закрытого списка (см. `VERDICTS`), не свободный текст;
4. в записи с вердиктом `ТОЖДЕСТВО` строка `РАСХОЖДЕНИЕ` **обязана** быть непустой —
   «тождество без оговорки» и есть тот самый ложный друг;
5. каждая запись ссылается на уровень источника: `полный текст`, `аннотация`,
   `фрагмент` или `общее название` (§0 правило 3);
6. таблица §3 «Сводка вердиктов» содержит столько же строк с вердиктами, сколько
   записей в §2 (сводка не отстаёт от записей).

**Что инструмент НЕ проверяет:** истинность перевода. Совпадение формы ≠ совпадение
смысла; «все поля на месте» не значит «перевод верный».

Запуск:
    python3 tools/translation_notes_lint.py docs/TRANSLATION-NOTES.md
    python3 tools/translation_notes_lint.py --selftest
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

VERDICTS = (
    "ТОЖДЕСТВО",
    "АНАЛОГ",
    "ЛОЖНЫЙ ДРУГ",
    "ОТЛОЖЕНО",
    "НЕТ АНАЛОГА",
)

LEVELS = ("полный текст", "аннотация", "фрагмент", "общее название")

REQUIRED_FIELDS = ("Наша величина", "РАСХОЖДЕНИЕ", "ГДЕ СХОДИТСЯ", "Вердикт")

ENTRY_RE = re.compile(r"^### 2\.(\d+)\.\s+(.+)$", re.MULTILINE)
SUMMARY_RE = re.compile(r"^## 3\.", re.MULTILINE)
# начало объявленного поля: `**Поле.**`, `**Поле**` или `**Поле: …**`
FIELD_LINE_RE = re.compile(
    r"^\s*\*\*[А-ЯЁA-Za-z][^\*]{0,40}(?:\([^\)]{0,60}\))?\s*(?:[.:\u2014]\*\*|\*\*)"
)


def split_entries(text: str) -> list[tuple[str, str]]:
    """Записи §2: (номер, тело). Тело — до следующего `### 2.N.` или до `## 3.`."""
    starts = list(ENTRY_RE.finditer(text))
    out: list[tuple[str, str]] = []
    for i, m in enumerate(starts):
        nxt = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        summary = SUMMARY_RE.search(text, m.end())
        if summary is not None and summary.start() < nxt:
            nxt = summary.start()
        out.append((m.group(1), text[m.start():nxt]))
    return out


def field_value(body: str, field: str) -> str | None:
    """Значение поля, открывающего **строку**: `**Поле.** …` или `**Поле: …**`.

    Поле ищется только в начале строки: иначе упоминание слова внутри абзаца
    принималось бы за объявление поля. Значение — остаток строки плюс
    последующие строки до следующего объявленного поля или до пустой строки.
    """
    lines = body.splitlines()
    esc = re.escape(field)
    # объявление поля в начале строки; после имени допустима оговорка в скобках:
    #   `**Поле.**`, `**Поле**`, `**Поле: значение.**`, `**Поле (главное).**`
    # объявление поля в начале строки; после имени допустима оговорка в скобках:
    #   `**Поле.**`, `**Поле**`, `**Поле: значение.**`, `**Поле (главное).**`,
    #   `**Поле — значение.**`
    inline_val = re.compile(
        r"^\s*\*\*" + esc + r"\s*(?:\([^\)]{0,60}\))?\s*[:\u2014]\s*(.*?)\*\*"
    )
    decl = re.compile(
        r"^\s*\*\*" + esc + r"\s*(?:\([^\)]{0,60}\))?\s*(?:[.:\u2014]\*\*|\*\*)\s*"
    )
    for i, line in enumerate(lines):
        m = inline_val.match(line)
        if m is not None:
            collected = [m.group(1)]
        else:
            m = decl.match(line)
            if m is None:
                continue
            # остаток той же строки после объявления поля — уже значение
            collected = [line[m.end():].strip()]
        for nxt in lines[i + 1:]:
            if not nxt.strip():
                break
            if FIELD_LINE_RE.match(nxt):
                break
            if nxt.lstrip().startswith("#"):
                break
            collected.append(nxt)
        return "\n".join(collected).strip()
    return None


def verdicts_in(body: str) -> list[str]:
    v = field_value(body, "Вердикт")
    if v is None:
        return []
    return [name for name in VERDICTS if name in v]


def check_text(text: str) -> list[str]:
    """Возвращает список нарушений; пустой список — файл проходит."""
    errors: list[str] = []
    entries = split_entries(text)

    if not entries:
        return ["§2: не найдено ни одной записи вида `### 2.N. …`"]

    for num, body in entries:
        tag = f"§2.{num}"
        head = body.splitlines()[0].strip()
        if len(head) <= len(f"### 2.{num}. "):
            errors.append(f"{tag}: пустой заголовок записи")

        for field in REQUIRED_FIELDS:
            val = field_value(body, field)
            if val is None:
                errors.append(f"{tag}: нет поля `{field}`")
            elif field != "Вердикт" and not val:
                errors.append(f"{tag}: поле `{field}` пустое")

        verdicts = verdicts_in(body)
        if not verdicts:
            errors.append(
                f"{tag}: вердикт не из закрытого списка {VERDICTS} "
                f"(найдено: {field_value(body, 'Вердикт')!r})"
            )

        if "ТОЖДЕСТВО" in verdicts:
            diff = field_value(body, "РАСХОЖДЕНИЕ")
            if not diff:
                errors.append(
                    f"{tag}: вердикт ТОЖДЕСТВО без строки РАСХОЖДЕНИЕ — "
                    "тождество без оговорки запрещено (§0 правило 1)"
                )

        if not any(lvl in body for lvl in LEVELS):
            errors.append(
                f"{tag}: не назван уровень источника — нужен один из {LEVELS}"
            )

    summary = SUMMARY_RE.search(text)
    if summary is None:
        errors.append("нет раздела `## 3.` со сводкой вердиктов")
    else:
        table_rows = [
            ln
            for ln in text[summary.end():].splitlines()
            if ln.lstrip().startswith("|") and any(v in ln for v in VERDICTS)
        ]
        if len(table_rows) < len(entries):
            errors.append(
                f"§3: строк с вердиктами {len(table_rows)} меньше, чем записей в §2 "
                f"({len(entries)}) — сводка отстала"
            )
    return errors


def selftest() -> int:
    """Самопроверка: чистый образец проходит, каждый подложенный дефект краснеет."""
    good = """# T

## 2. Сопоставления

### 2.1. mu(q) and Karin-Alon

**Наша величина.** mu(q) = rate(1-q)^p.
**РАСХОЖДЕНИЕ.** интенсивность и порог — разные величины.
**ГДЕ СХОДИТСЯ.** насыщение удаления.
**Вердикт: АНАЛОГ.** Источник — полный текст.

## 3. Сводка

| # | величина | вердикт |
|---|---|---|
| 2.1 | mu(q) | АНАЛОГ |
"""
    failures = []
    if check_text(good):
        failures.append(f"чистый образец не прошёл: {check_text(good)}")

    mutants = {
        "нет поля РАСХОЖДЕНИЕ": good.replace(
            "**РАСХОЖДЕНИЕ.** интенсивность и порог — разные величины.\n", ""
        ),
        "вердикт вне списка": good.replace("Вердикт: АНАЛОГ.", "Вердикт: ПОХОЖЕ."),
        "тождество без расхождения": good.replace(
            "**РАСХОЖДЕНИЕ.** интенсивность и порог — разные величины.\n", ""
        ).replace("Вердикт: АНАЛОГ.", "Вердикт: ТОЖДЕСТВО."),
        "не назван уровень": good.replace("Источник — полный текст.", ""),
        "сводка отстала": good.replace("| 2.1 | mu(q) | АНАЛОГ |\n", ""),
        "нет записей": good.replace("### 2.1.", "### запись."),
    }
    for name, bad in mutants.items():
        if not check_text(bad):
            failures.append(f"мутация не поймана: {name}")

    if failures:
        for f in failures:
            print("SELFTEST FAIL:", f)
        return 1
    print(f"TRANSLATION NOTES LINT SELFTEST OK ({len(mutants)} мутаций поймано)")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?", default="docs/TRANSLATION-NOTES.md")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    path = Path(args.path)
    if not path.exists():
        print(f"нет файла: {path}", file=sys.stderr)
        return 2

    text = path.read_text(encoding="utf-8")
    errors = check_text(text)
    if errors:
        for e in errors:
            print("FAIL:", e)
        return 1
    print(
        f"TRANSLATION NOTES LINT OK: {path} "
        f"({len(split_entries(text))} записей)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
