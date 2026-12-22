#!/usr/bin/env python3
"""checks/env_lock.py — замок окружения (GC-5).

Замок состоит из двух частей, и сверка у них разная — потому что разная цена
ошибки:

  ПОРТАТИВНАЯ (`какая версия интерпретатора обязана быть`) — минорная версия
  python. Она пинится и в workflow (actions/setup-python), поэтому обязана
  совпадать на любой машине. Сверяется ВЕЗДЕ и всегда.

  СНИМОК ПЛОЩАДКИ (ядро, `uname`, версия git, полная версия python) — описывает
  машину, на которой гейт провалидирован. На другой машине он разойтись обязан:
  у hosted-раннера другое ядро и другой git. Сверяется только на той же
  площадке (`GATE_ENV` совпадает с записанным); на чужой печатается строка
  `INFO` с именем пропуска — пропуск названный, а не молчаливый.

Почему не «сверять всё везде»: байтовое сравнение всего файла на hosted-раннере
краснело ВСЕГДА (другое ядро) — проверка не могла быть зелёной ни при каком
состоянии дерева, то есть не проверяла ничего (найдено на hosted-прогоне 47855438520).

Обе стороны: `--write` пишет замок по факту, `--check` (по умолчанию) сверяет.
`--selftest` носит пару «дефект → красное» для обеих частей и для пропуска.
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

DOC = pathlib.Path(__file__).resolve().parents[1] / "docs/ENV-LOCK.md"
#: Площадки, на которых снимок вообще может быть сверен. Значение вне списка
#: в записи (`- площадка:`) делает снимок несверяемым НИГДЕ — с 07.12 это
#: красное, а не названный пропуск (найдено аудитом AUDIT-ENVLOCK: правка
#: одной строки документа выключала половину замка во всех средах).
KNOWN_PLATFORMS = {"lab", "hosted"}
PLATFORM = (os.environ.get("GATE_ENV", "lab").strip().lower()) or "lab"

HEAD_PORTABLE = "## Портативная часть — сверяется на любой машине"
HEAD_PLATFORM = "## Снимок площадки — сверяется только на записавшей машине"


def sh(cmd: str) -> str:
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        return (r.stdout or "").strip() or f"(rc={r.returncode})"
    except OSError as e:
        return f"(не удалось: {e})"


def python_minor() -> str:
    v = sh("python3 --version")  # «Python 3.14.4»
    parts = v.split()
    if len(parts) < 2 or "." not in parts[1]:
        return v
    return ".".join(parts[1].split(".")[:2])


def portable_lines() -> list[str]:
    return [f"- python: `{python_minor()}`"]


def platform_lines() -> list[str]:
    return [
        f"- площадка: `{PLATFORM}`",
        f"- python (полный): `{sh('python3 --version')}`",
        f"- платформа: `{sh('uname -sm')}`",
        f"- git: `{sh('git --version')}`",
        f"- ядро: `{sh('uname -r')}`",
    ]


def render() -> str:
    return "\n".join(
        [
            "# ENV-LOCK — замок окружения (GC-5)",
            "",
            "Снимок генерируется прибором checks/env_lock.py и сверяется гейтом.",
            "",
            HEAD_PORTABLE,
            "",
            "Минор python пинится и в `.github/workflows/gate.yml`, поэтому это "
            "единственное поле, которое обязано совпадать везде.",
            "",
            *portable_lines(),
            "",
            HEAD_PLATFORM,
            "",
            "Ядро, `uname` и версия git у hosted-раннера всегда другие — на чужой "
            "площадке строка ниже печатается как `INFO`, а не сверяется.",
            "",
            *platform_lines(),
        ]
    ) + "\n"


def split(doc: str) -> tuple[list[str], list[str]]:
    """(портативная часть, снимок площадки) как строки содержимого."""
    out: list[list[str]] = [[], []]
    idx = -1
    for line in doc.splitlines():
        if line.startswith(HEAD_PORTABLE):
            idx = 0
            continue
        if line.startswith(HEAD_PLATFORM):
            idx = 1
            continue
        if idx >= 0:
            out[idx].append(line)
    return out[0], out[1]


def strip_blank(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def compare(live: str) -> int:
    def data(lines: list[str]) -> list[str]:
        # Сверяются только поля замка: пояснительный текст в блоках не является
        # данными окружения и не должен краснить гейт при правке формулировки.
        return strip_blank([l for l in lines if l.startswith("- ")])

    live_port, live_plat = (data(x) for x in split(live))
    want_port, want_plat = portable_lines(), platform_lines()
    if live_port != want_port:
        print("  КРАСНОЕ: портативная часть замка отстала от живого окружения — запусти --write")
        print(f"    записано: {live_port}")
        print(f"    живёт:    {want_port}")
        return 1
    plat_lines = [l for l in live_plat if l.startswith("- площадка:")]
    if len(plat_lines) > 1:
        print(f"  КРАСНОЕ: строк «- площадка:» {len(plat_lines)} — запись замка "
              "неоднозначна, сверка снимка возможна лишь с одной площадкой")
        return 1
    recorded = ""
    for line in plat_lines:
        recorded = line.split("`")[1] if "`" in line else ""
    if recorded and recorded.lower() not in KNOWN_PLATFORMS:
        print(f"  КРАСНОЕ: записанная площадка `{recorded}` не из известных "
              f"{sorted(KNOWN_PLATFORMS)} — снимок площадки не может быть сверен "
              "ни на одной машине; запусти --write на машине lab или hosted")
        return 1
    if recorded and recorded.lower() != PLATFORM:
        print(
            f"env_lock: площадка `{PLATFORM}` != записанной `{recorded}` — "
            "снимок площадки (ядро/uname/git) не сверяется (INFO, не красное)"
        )
        return 0
    if live_plat != want_plat:
        print("  КРАСНОЕ: снимок площадки отстал от живого окружения — запусти --write")
        for got, want in zip(live_plat, want_plat):
            if got != want:
                print(f"    записано: {got}")
                print(f"    живёт:    {want}")
        if len(live_plat) != len(want_plat):
            print(f"    строк: записано {len(live_plat)}, живёт {len(want_plat)}")
        return 1
    print("env_lock: замок окружения совпадает — зелено")
    return 0


def selftest() -> int:
    """Обе стороны: обе части краснеют на дрейфе, чужая площадка не краснеет."""
    global PLATFORM
    base = render()
    bad_port = base.replace("- python: `", "- python(drifted): `", 1)
    bad_plat = base.replace("- ядро: `", "- ядро(drifted): `", 1)
    if bad_port == base or bad_plat == base:
        print("selftest: не удалось подложить дефект")
        return 1
    saved_live = DOC.read_text(encoding="utf-8") if DOC.is_file() else None
    saved_platform = PLATFORM
    rc = 0
    try:
        cases = [
            ("чистое состояние → 0", base, "lab", 0),
            ("дрейф портативной части → 1", bad_port, "lab", 1),
            ("дрейф снимка на своей площадке → 1", bad_plat, "lab", 1),
            ("дрейф снимка на чужой площадке → 0 (INFO)", bad_plat, "hosted", 0),
            ("чистое состояние на чужой площадке → 0", base, "hosted", 0),
            ("дрейф портативной части на чужой площадке → 1", bad_port, "hosted", 1),
            ("записана неизвестная площадка → 1 ( AUDIT-ENVLOCK)", 
             base.replace("- площадка: `lab`", "- площадка: `xyz`"), "lab", 1),
            ("неизвестная площадка → 1 и на чужой", 
             base.replace("- площадка: `lab`", "- площадка: `xyz`"), "hosted", 1),
            ("дубль строки площадки → 1 (AUDIT-ENVLOCK)",
             base.replace("- площадка: `lab`",
                          "- площадка: `lab`\n- площадка: `hosted`"), "lab", 1),
        ]
        for name, doc, plat, want in cases:
            DOC.write_text(doc, encoding="utf-8")
            PLATFORM = plat
            print(f"  случай: {name}")
            got = compare(doc)
            if got != want:
                print(f"    ОЖИДАЛОСЬ rc={want}, получено {got}")
                rc = 1
    finally:
        PLATFORM = saved_platform
        if saved_live is not None:
            DOC.write_text(saved_live, encoding="utf-8")
    print("selftest: OK" if rc == 0 else "selftest: ПРОВАЛЕН")
    return rc


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if "--write" in sys.argv:
        DOC.write_text(render(), encoding="utf-8")
        print("записано docs/ENV-LOCK.md")
        return 0
    live = DOC.read_text(encoding="utf-8") if DOC.is_file() else ""
    if not live:
        print("  КРАСНОЕ: docs/ENV-LOCK.md отсутствует — запусти --write")
        return 1
    return compare(live)


if __name__ == "__main__":
    sys.exit(main())
