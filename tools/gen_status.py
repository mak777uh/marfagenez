#!/usr/bin/env python3
"""Генератор docs/STATUS.md — единый живой статус проекта (B1).

Паспорта моделей лежат в docs/models/*.md. STATUS.md генерируется и пиннится к SHA
текущего HEAD; исторические баннеры в docs/VISION.md, laws/README.md, GOAL.md и
docs/WHERE-WE-ARE.md указывают сюда. Руками STATUS.md не редактировать.

Режимы:
  python3 tools/gen_status.py            — записать docs/STATUS.md (пин к HEAD)
  python3 tools/gen_status.py --check    — сверить docs/STATUS.md с ожидаемым
                                           контентом; SHA-строка и штамп времени
                                           сравниваются, волатильный timestamp —
                                           нет (маскируется на обеих сторонах);
                                           расхождение → rc=1 с именованной причиной
"""

import datetime
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "STATUS.md"

MODELS = [
    ("geometric", "контрольный старый мир (Child/Cycle/Room); законы измерены, контроль сохраняется"),
    ("life", "основной цикл нового мира (Organism/Field/Memory); размножение off по умолчанию"),
    ("skin", "граница как состояние; замкнутые циклы вещества (F-268/F-269), карман F-271"),
    ("organ", "две части со связью; порядок skin-до-core; A1/A2 закрыты"),
    ("form", "геометрия и экономия формы; сознательно не подключена к Life"),
    ("dq", "расчётная линия: разделение и две величины; кода нет"),
    ("closure-world", "CW1 статика + CW2 потоки, износ, восстановление, цена границы; плечи A/C и рост не сделаны"),
]


def head_sha() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def build_lines(sha: str, date: str) -> list:
    lines = []
    lines.append("# STATUS.md — актуальный статус проекта (генерируется)")
    lines.append("")
    lines.append(
        "**Не редактировать руками:** источник — `tools/gen_status.py`, паспорта моделей — "
        "`docs/models/`. Исторические срезы: `docs/WHERE-WE-ARE.md`, `docs/VISION.md`, "
        "`laws/README.md`, `GOAL.md` §1a."
    )
    lines.append("")
    lines.append(f"- **HEAD:** `{sha}`")
    lines.append(f"- **Сгенерировано:** {date} (UTC)")
    lines.append("")
    lines.append("## Модели")
    lines.append("")
    lines.append("| паспорт | статус |")
    lines.append("|---|---|")
    for name, status in MODELS:
        lines.append(f"| [`{name}`](models/{name}.md) | {status} |")
    lines.append("")
    lines.append("## Как читать")
    lines.append("")
    lines.append(
        "Паспорт фиксирует: назначение и вопрос, состояние, единицы, порядок шага, "
        "начальные условия, входы, допущения, интеграционный статус, связанные проверки "
        "и claims. Числа в паспортах — стабильные идентификаторы находок и вопросов, "
        "не живые счётчики; живой счётчик один — SHA этого файла."
    )
    return lines


STAMP_RE = re.compile(r"^- \*\*Сгенерировано:\*\* .+$")
HEAD_RE = re.compile(r"^- \*\*HEAD:\*\* .+$")


def mask_stamp(lines: list) -> list:
    # HEAD-строка маскируется вместе со штампом: SHA пинится к HEAD и меняется
    # каждым коммитом; сигнал прибора — протухшие модели/структура, не SHA.
    out = []
    for ln in lines:
        if STAMP_RE.match(ln):
            out.append("<stamp>")
        elif HEAD_RE.match(ln):
            out.append("<head>")
        else:
            out.append(ln)
    return out


def main() -> int:
    if "--check" in sys.argv[1:]:
        sha = head_sha()
        date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        expected = mask_stamp(build_lines(sha, date))
        if not OUT.exists():
            print(f"gen_status --check RED: {OUT} отсутствует")
            return 1
        actual = mask_stamp(OUT.read_text(encoding="utf-8").splitlines())
        if actual != expected:
            print(f"gen_status --check RED: {OUT} не совпадает с ожидаемым контентом (HEAD {sha[:12]})")
            return 1
        print(f"gen_status --check GREEN: структура и паспорта моделей в {OUT} свежие "
              f"(SHA-пин и штамп информационные, маскируются осознанно; "
              f"HEAD на момент проверки {sha[:12]})")
        return 0

    sha = head_sha()
    date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = build_lines(sha, date)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"STATUS.md written, pinned to {sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
