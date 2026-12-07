#!/usr/bin/env python3
"""Диагностика диспетчера `run.sh`: провал одной проверки не теряется.

Дефект, ради которого это написано: `all` вызывал `do_*` подряд через
`|| RC=$?`. Код возврата присваивался заново на каждой проверке, поэтому
провал `exp` затирался успехом `agents` -- и прогон печатал «ВСЁ ЗЕЛЁНОЕ»
с кодом 0. Это тот же класс, что уже чинили в `do_lean` (потерянный статус
`lake build`) и в `do_exp` (потерянный статус `exp05_frozen.py`): провал
выглядит как успех.

Проверка смотрит на поведение, а не на текст: `run.sh` копируется, `do_*`
подменяются заглушками с заданным кодом, и проверяется пара
(баннер, код возврата). Переписанный диспетчер обязан пройти её заново --
иначе это не проверка, а снимок одной реализации.

Запуск: `python3 checks/dispatcher.py` (или `bash run.sh dispatcher`).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "run.sh"

#: С чего начинается диспетчер. Всё выше -- заголовок и функции, всё ниже --
#: `case`. Заглушки вставляются в стык, поэтому подменяются только `do_*`,
#: а сам `case` остаётся тем, что лежит в дереве.
#:
#: Маркер обязан стоять ПОСЛЕ всех определений `do_*`: bash берёт последнее
#: определение, поэтому заглушка, вставленная раньше настоящей функции, будет
#: перекрыта ею -- и проверка станет тавтологией. Раньше здесь стоял
#: комментарий над `keep` (то есть выше функций), и инъекция старого
#: `|| RC=$?` в `case` проходила незамеченной: 6/6 при любом поведении.
ANCHOR = "  test)   do_test;   keep $? test ;;"  # уникальная первая ветка диспетчера
MARKER = "\ncase \"$WHAT\" in"

def stub_names() -> list[str]:
    """Все `do_*`, определённые в run.sh."""
    out = []
    for line in RUN.read_text(encoding="utf-8").splitlines():
        if line.startswith("do_") and "()" in line:
            out.append(line[3:line.index("()")])
    return sorted(set(out))


def stub_lines(exp_rc: int, agents_rc: int, claims_rc: int, kg_rc: int) -> str:
    """Заглушка на КАЖДУЮ `do_*`, а не на список, который забывают дополнять.

    Статический список отставал молча: `inbox` и `maininbox` появились в `case`
    без заглушек, в фикстуре они падали «инструмент отсутствует — удалён?
    fail-closed», и `runtime_integrity` читал это как «диспетчер сломан».
    Теперь список заглушек ВЫВОДИТСЯ из run.sh, и отстать ему нечем.
    """
    codes = {"exp": exp_rc, "agents": agents_rc, "claims": claims_rc, "kg": kg_rc}
    lines = []
    for name in stub_names():
        body = f"return {codes[name]};" if name in codes else ":;"
        lines.append(f"do_{name}(){{ {body} }}")
    return chr(10).join(lines) + chr(10)


def build(directory: Path, exp_rc: int, agents_rc: int, claims_rc: int = 0,
          kg_rc: int = 0) -> Path:
    """A copy of run.sh whose do_* are stubs with the given exit codes."""
    text = RUN.read_text(encoding="utf-8")
    if MARKER not in text:
        raise SystemExit(f"нет маркера «{MARKER}» в run.sh -- проверка устарела")
    # Берём ПОСЛЕДНЕЕ вхождение: `case "$WHAT" in` встречается и внутри
    # функций (например, в оценке классов неисправностей), и разрез по
    # первому оставлял незакрытую `{` — сборка скрипта падала на syntax error,
    # а тест читал это как «диспетчер сломан».
    a = text.find(ANCHOR)
    if a < 0:
        raise SystemExit("нет якоря диспетчера в run.sh -- проверка устарела")
    # Начало строки `case` перед якорем: всё, что выше — определения функций.
    pos = text.rfind("\ncase ", 0, a) + 1
    if pos <= 0:
        raise SystemExit("нет строки case перед якорем диспетчера")
    head, tail = text[:pos], text[pos:]
    path = directory / f"run-{exp_rc}-{agents_rc}-{claims_rc}-{kg_rc}.sh"
    path.write_text(
        head
        + stub_lines(exp_rc, agents_rc, claims_rc, kg_rc)
        + "make_pin() { GATE_PIN=$ROOT; echo TEST_PIN_STUB; :; }\n"
        + "pin_assert_clean() { echo TEST_PIN_CLEAN_STUB; :; }\n"
        + "drop_pin() { :; }\n"
        + tail,
        encoding="utf-8",
    )
    # Заглушки обязаны перекрыть настоящие do_*: проверяем это, а не надеемся.
    body = path.read_text(encoding="utf-8")
    for fn in ("do_exp", "do_agents", "do_claims", "do_kg"):
        last = body.rfind(f"\n{fn}()")
        stub = body.rfind(f"\n{fn}(){{")
        if stub < last or stub < 0:
            raise SystemExit(
                f"заглушка {fn} перекрыта настоящей функцией -- проверка тавтологична"
            )
    return path


def run(script: Path, target: str) -> tuple[int, str]:
    # `cd` не нужен: run.sh сам переходит в каталог своего расположения,
    # а заглушки ничего не читают. Код возврата берётся от процесса, не от конвейера.
    # Таймаут -- не исключение, а результат: иначе один медленный случай
    # роняет весь прогон трейсбеком, и остальные случаи не проверяются вовсе.
    # Так и случилось, когда в `all` добавили `audit`: заглушки для него не
    # было, настоящая `do_audit` пошла работать по-настоящему, и вместо
    # вердикта мы получили TimeoutExpired без единого слова о причине.
    try:
        p = subprocess.run(
            ["bash", str(script), target],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            env={**os.environ, "MARFAGENEZ_SKIP_PREFLIGHT": "1"},
        )
    except subprocess.TimeoutExpired:
        return TIMEOUT_RC, f"ТАЙМАУТ: {target} не уложился в {TIMEOUT} с"
    return p.returncode, p.stdout + p.stderr


#: Предел на один случай. Заглушки ничего не читают, так что упираться
#: в него может только незаглушённая `do_*` -- и это уже провал.
TIMEOUT = 120
TIMEOUT_RC = -9

CASES = [
    # (имя, exp_rc, agents_rc, claims_rc, kg_rc, цель, ожидаемый код, ожидаемый баннер)
    #
    # Баннер сверяется ЦЕЛИКОМ, вместе с кодом. Раньше проверялось только
    # вхождение подстроки «ЕСТЬ ПРОВАЛЫ», и `(код 1)` от `(код 2)` было
    # неотличимо: диспетчер, затирающий первый провал вторым, печатал
    # «ЕСТЬ ПРОВАЛЫ (код 2)» и проходил проверку -- хотя именно потеря
    # исходной причины и есть дефект.
    ("exp падает, agents проходит", 1, 0, 0, 0, "all", 1, "ЕСТЬ ПРОВАЛЫ (код 1)"),
    ("agents падает последним", 0, 1, 0, 0, "all", 1, "ЕСТЬ ПРОВАЛЫ (код 1)"),
    ("оба падают", 1, 1, 0, 0, "all", 1, "ЕСТЬ ПРОВАЛЫ (код 1)"),
    ("всё проходит", 0, 0, 0, 0, "all", 0, "ВСЁ ЗЕЛЁНОЕ"),
    ("одиночная цель падает", 1, 0, 0, 0, "exp", 1, "ЕСТЬ ПРОВАЛЫ (код 1)"),
    ("одиночная цель проходит", 0, 0, 0, 0, "agents", 0, "ВСЁ ЗЕЛЁНОЕ"),
    # Провал `exp` (код 1) и более поздний провал `claims` (код 2): диспетчер
    # обязан сохранить ПЕРВЫЙ код. `do_exp || RC=$?` в этой паре даёт 2,
    # `do_exp; keep $?` -- 1, и различие видно только по коду в баннере.
    ("первый провал не затирается вторым", 1, 0, 2, 0, "all", 1, "ЕСТЬ ПРОВАЛЫ (код 1)"),
    # keep_q захватывал $? после local rc, поэтому ошибка kg превращалась в 0.
    # В run.sh ненулевой код раздела сохраняется в RC, но процесс завершается
    # кодом 1; баннер обязан назвать исходные 7, а не 0 или 1.
    ("kg возвращает свой код ошибки", 0, 0, 0, 7, "kg", 1, "ЕСТЬ ПРОВАЛЫ (код 7)"),
]


def _do_tokens(line: str) -> list[str]:
    """Имена `do_*`, упомянутые в строке (без регулярных выражений)."""
    out = []
    start = 0
    while True:
        k = line.find("do_", start)
        if k < 0:
            return out
        end = k + 3
        while end < len(line) and (line[end].isalnum() or line[end] == "_"):
            end += 1
        out.append(line[k + 3:end])
        start = end


def branches_calling_unknown_do() -> list[str]:
    """Ветви диспетчера, которые зовут `do_*`, не определённую в run.sh.

    Заглушки строятся по ВСЕМ определённым `do_*`, поэтому отстать от дерева они
    не могут. Остаётся другой дефект: ветвь зовёт функцию с опечаткой или
    удалённую — тогда в фикстуре эта ветвь выполнится по-настоящему и упадёт не
    по делу. Проверка называет такие ветви по имени.
    """
    text = RUN.read_text(encoding="utf-8")
    names = set(stub_names())
    missing = []
    inside = False
    for line in text.splitlines():
        if line.startswith('case "$WHAT" in'):
            inside = True
            continue
        if inside and line.startswith("esac"):
            break
        if inside:
            for token in _do_tokens(line):
                if token not in names:
                    missing.append(token)
    return sorted(set(missing))

def main() -> int:
    if not RUN.exists():
        print(f"нет {RUN}", file=sys.stderr)
        return 1

    missing = branches_calling_unknown_do()
    if missing:
        print(f"    FAIL: диспетчер зовёт неопределённые do_*: {', '.join(missing)}")
        print("       такая ветвь выполнится по-настоящему и упадёт не по делу")
        return 1

    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        built: dict[tuple[int, int, int, int], Path] = {}
        for name, exp_rc, agents_rc, claims_rc, kg_rc, target, want_rc, want_banner in CASES:
            key = (exp_rc, agents_rc, claims_rc, kg_rc)
            if key not in built:
                built[key] = build(Path(tmp), exp_rc, agents_rc, claims_rc, kg_rc)
            rc, out = run(built[key], target)
            problems = []
            if rc != want_rc:
                problems.append(f"код {rc}, ожидался {want_rc}")
            if target == "all":
                if "TEST_PIN_STUB" not in out:
                    problems.append("all не использовал тестовую заглушку make_pin")
                if "TEST_PIN_CLEAN_STUB" not in out:
                    problems.append("all не использовал тестовую заглушку pin_assert_clean")
                if "PIN_FAIL:" in out or "git worktree add недоступен" in out:
                    problems.append("песочница попыталась создать настоящий worktree")
            lines = out.splitlines()
            banner = [l for l in lines if l.startswith(want_banner)]
            if not banner:
                problems.append(f"нет строки «{want_banner}»")
            elif want_rc != 0:
                # Баннер обязан назвать раздел: без имени провал неотличим
                # от «упало что-то». Проверка стоит ДО развилки, иначе она
                # не может провалить тест -- это замер, который не может
                # провалиться, ровно та болезнь, которую ловит `keep`.
                tail = banner[0].split("провалились разделы:")
                named = tail[-1].split() if len(tail) > 1 else []
                if not named:
                    problems.append(
                        f"баннер не называет раздел: «{banner[0]}»")
            if problems:
                failures += 1
                print(f"  FAIL {name}: {'; '.join(problems)}")
                print("       " + "\n       ".join(out.strip().splitlines()[-3:]))
            else:
                print(f"  ok   {name} (код {rc}, «{banner[0]}»)")

        # Отдельно проверяем внутренний do_dispatcher: обычные STUBS выше
        # подменяют всю функцию и потому не видят потерю первого кода между
        # несколькими integrity-проверками. Здесь оставляем настоящую функцию,
        # а python3 возвращает 3 для dispatcher.py и 4 для следующей проверки.
        text = RUN.read_text(encoding="utf-8")
        head, tail = text.split(MARKER, 1)
        special = Path(tmp) / "run-dispatcher-integrity.sh"
        special.write_text(
            head
            + """
python3() {
  case "$1" in
    checks/dispatcher.py) return 3 ;;
    checks/ingest_integrity.py) return 4 ;;
    *) return 0 ;;
  esac
}
"""
            + MARKER
            + tail,
            encoding="utf-8",
        )
        rc, out = run(special, "dispatcher")
        banner = "ЕСТЬ ПРОВАЛЫ (код 3): провалились разделы: dispatcher"
        if rc != 1 or not any(line.startswith(banner) for line in out.splitlines()):
            failures += 1
            print("  FAIL integrity сохраняет первый провал: "
                  f"код {rc}, ожидался 1 и «{banner}»")
            print("       " + "\n       ".join(out.strip().splitlines()[-3:]))
        else:
            print("  ok   integrity сохраняет первый провал (код 3, «dispatcher»)")

    total = len(CASES) + 1
    if failures:
        print(f"    FAIL: диспетчер теряет провал в {failures} из {total} случаев")
        return 1
    print(f"    диспетчер сохраняет провал: {total}/{total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
