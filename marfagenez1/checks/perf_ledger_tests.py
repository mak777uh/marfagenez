#!/usr/bin/env python3
"""checks/perf_ledger_tests.py — контракт леджера M0, проверенный запуском.

Тест на базе (до M0) ПАДАЕТ: без `tools/perf_ledger.py` нечего проверять. На
кандидате он проверяет три обещания, и каждое — красное, если нарушено:

1. **Запись не меняет rc проверки.** `run_timed` и `perf_ledger_add`
   вынимаются ИЗ `run.sh`, а не переписываются здесь: тест меряет тот код,
   который исполняется в гейте. Падающая проверка (`false`) обязана вернуть
   rc=1 и напечатать ту же строку `[label: Nс, rc=1]`; в леджере появляется
   ровно одна запись с rc=1 — вердикт не подменяется на «записано, значит 0».
2. **Сбой записи — предупреждение, а не смена rc.** Неписаемый путь к леджеру
   даёт строку `PERF_LEDGER_WARN` в stderr, rc остаётся 1, вывод проверки — тот
   же. Молчаливая потеря измерения запрещена, как и подмена кода возврата.
3. **Битая строка обнаружена, а не проглочена.** В леджере из одной целой и
   одной битой строки `--top` называет номер битой строки и выходит ненулевым;
   целая запись при этом посчитана.
4. **Пустой леджер печатает «НЕ ПОСЧИТАНО», а не ноль.** Ни одной нулевой
   суммы в выводе быть не может: ноль — это измерение, которого не было.
5. **BASELINE.md генерируется и стареет честно**: `--check` зелёный сразу после
   `--write` и красный после новой записи в леджере.

Запуск: python3 checks/perf_ledger_tests.py
"""
from __future__ import annotations

import pathlib
import re
import shlex
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
RUN_SH = REPO / "run.sh"
LEDGER_TOOL = REPO / "tools" / "perf_ledger.py"
BASELINE_TOOL = REPO / "tools" / "perf_baseline.py"

OK = 0
BAD = 0


def case(desc: str, cond: bool, detail: str = "") -> None:
    global OK, BAD
    if cond:
        OK += 1
    else:
        BAD += 1
        print(f"  FAIL {desc}" + (f" — {detail}" if detail else ""))


def extract_function(text: str, name: str) -> str:
    marker = f"\n{name}() {{\n"
    if marker not in text:
        raise AssertionError(f"в run.sh нет функции {name} — проводка леджера потеряна")
    start = text.index(marker) + 1
    end = text.index("\n}\n", start) + 3
    return text[start:end]


def run_timed_harness(ledger: pathlib.Path, command: str) -> subprocess.CompletedProcess:
    """run_timed + perf_ledger_add, вынутые из run.sh, вокруг команды $command."""
    text = RUN_SH.read_text(encoding="utf-8")
    functions = ""
    for name in ("perf_ledger_add", "run_timed"):
        functions += extract_function(text, name) + "\n"
    if "perf_ledger" not in functions:
        raise AssertionError("run_timed не зовёт perf_ledger_add — запись в леджер не подключена")
    script = (
        "set -u\n"
        f"ROOT={shlex.quote(str(REPO))}\n"
        "export ROOT\n"
        f"MARFA_PERF_LEDGER={shlex.quote(str(ledger))}\n"
        "export MARFA_PERF_LEDGER\n"
        f"{functions}"
        f"run_timed perf-rc-test {command}\n"
        'echo "run_timed_rc=$?"\n'
    )
    return subprocess.run(["bash", "-c", script], cwd=str(REPO),
                          capture_output=True, text=True, timeout=120)


def main() -> int:
    if not LEDGER_TOOL.exists():
        print(f"FAIL: нет {LEDGER_TOOL.relative_to(REPO)} — леджер M0 не реализован")
        return 1
    if not BASELINE_TOOL.exists():
        print(f"FAIL: нет {BASELINE_TOOL.relative_to(REPO)} — генератор BASELINE не реализован")
        return 1

    tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="perf-ledger-tests-"))
    try:
        # --- 1. rc=1 остаётся 1, строка вывода не изменилась ------------------
        ledger = tmpdir / "rc-one.jsonl"
        proc = run_timed_harness(ledger, "false")
        case("run_timed падающей проверки возвращает 1", "run_timed_rc=1" in proc.stdout,
             proc.stdout + proc.stderr)
        case("строка вывода прежняя: [label: Nс, rc=1]",
             re.search(r"\[perf-rc-test: \d+с, rc=1\]", proc.stdout) is not None,
             proc.stdout)
        case("запись не напечатала ничего лишнего",
             proc.stderr.strip() == "" and proc.stdout.count("\n") == 2,
             repr(proc.stdout))
        rows = [line for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
        case("в леджер записана ровно одна строка", len(rows) == 1, str(rows))
        if rows:
            import json
            rec = json.loads(rows[0])
            case("rc в леджере — 1, а не 0", rec.get("rc") == 1, str(rec))
            case("раздел по умолчанию exp", rec.get("section") == "exp", str(rec))
            case("метка записи — имя проверки", rec.get("label") == "perf-rc-test", str(rec))
            case("есть commit и ts", bool(rec.get("commit")) and bool(rec.get("ts")), str(rec))

        # --- 1b. Успешная проверка остаётся rc=0 -----------------------------
        ledger_ok = tmpdir / "rc-zero.jsonl"
        proc_ok = run_timed_harness(ledger_ok, "true")
        case("run_timed успешной проверки возвращает 0", "run_timed_rc=0" in proc_ok.stdout,
             proc_ok.stdout + proc_ok.stderr)
        case("rc=0 записан как 0",
             ledger_ok.exists() and '"rc": 0' in ledger_ok.read_text(encoding="utf-8"),
             ledger_ok.read_text(encoding="utf-8") if ledger_ok.exists() else "нет файла")

        # --- 2. Сбой записи: предупреждение, rc не меняется ------------------
        broken_path = pathlib.Path("/proc/perf-ledger-tests/unwritable.jsonl")
        proc_fail = run_timed_harness(broken_path, "false")
        case("сбой записи не меняет rc проверки", "run_timed_rc=1" in proc_fail.stdout,
             proc_fail.stdout + proc_fail.stderr)
        case("сбой записи даёт PERF_LEDGER_WARN в stderr",
             "PERF_LEDGER_WARN" in proc_fail.stderr, proc_fail.stderr)
        case("сбой записи не съел строку проверки",
             re.search(r"\[perf-rc-test: \d+с, rc=1\]", proc_fail.stdout) is not None,
             proc_fail.stdout)
        case("сбой записи не создал файл", not broken_path.exists())

        # --- 3. Битая строка названа, целая учтена ---------------------------
        mixed = tmpdir / "mixed.jsonl"
        good = ('{"ts": "2026-12-03T00:00:00Z", "commit": "abc123", "section": "exp",'
                ' "label": "good.py", "seconds": 3.5, "rc": 0}')
        mixed.write_text(good + "\n" + "битая строка\n", encoding="utf-8")
        top = subprocess.run([sys.executable, str(LEDGER_TOOL), "--top", "3", "--path", str(mixed)],
                             cwd=str(REPO), capture_output=True, text=True, timeout=120)
        case("битая строка делает --top красным", top.returncode != 0, str(top.returncode))
        case("номер битой строки назван", "БИТАЯ СТРОКА 2" in top.stderr, top.stderr)
        case("битая строка не проглочена молча", "не учтена" in top.stderr, top.stderr)
        case("целая строка посчитана", "good.py" in top.stdout, top.stdout)

        # --- 4. Пустой леджер: НЕ ПОСЧИТАНО, а не ноль -----------------------
        empty = tmpdir / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        empty_top = subprocess.run([sys.executable, str(LEDGER_TOOL), "--top", "5", "--path", str(empty)],
                                   cwd=str(REPO), capture_output=True, text=True, timeout=120)
        case("пустой леджер печатает НЕ ПОСЧИТАНО", "НЕ ПОСЧИТАНО" in empty_top.stdout,
             empty_top.stdout + empty_top.stderr)
        case("пустой леджер не печатает нулевую сумму",
             re.search(r"^\s+0\.00", empty_top.stdout, re.M) is None, empty_top.stdout)
        case("пустой леджер не притворяется измерением", empty_top.returncode == 0,
             str(empty_top.returncode))
        missing_top = subprocess.run(
            [sys.executable, str(LEDGER_TOOL), "--last", "3", "--path", str(tmpdir / "nope.jsonl")],
            cwd=str(REPO), capture_output=True, text=True, timeout=120)
        case("отсутствующий леджер — тоже НЕ ПОСЧИТАНО", "НЕ ПОСЧИТАНО" in missing_top.stdout,
             missing_top.stdout)

        # --- 5. BASELINE.md: свежий зелёный, после записи красный ------------
        bl_ledger = tmpdir / "baseline.jsonl"
        bl_ledger.write_text("", encoding="utf-8")
        report = tmpdir / "BASELINE.md"
        write = subprocess.run(
            [sys.executable, str(BASELINE_TOOL), "--write",
             "--ledger", str(bl_ledger), "--out", str(report)],
            cwd=str(REPO), capture_output=True, text=True, timeout=120)
        case("BASELINE генерируется", write.returncode == 0 and report.exists(),
             write.stdout + write.stderr)
        case("на пустом леджере BASELINE говорит НЕ ПОСЧИТАНО",
             report.exists() and "НЕ ПОСЧИТАНО" in report.read_text(encoding="utf-8"))
        fresh = subprocess.run(
            [sys.executable, str(BASELINE_TOOL), "--check",
             "--ledger", str(bl_ledger), "--out", str(report)],
            cwd=str(REPO), capture_output=True, text=True, timeout=120)
        case("свежий BASELINE проходит --check", fresh.returncode == 0,
             fresh.stdout + fresh.stderr)
        subprocess.run([sys.executable, str(LEDGER_TOOL), "--add", "--section", "exp",
                        "--label", "late.py", "--seconds", "9", "--rc", "0",
                        "--path", str(bl_ledger)],
                       cwd=str(REPO), capture_output=True, text=True, timeout=120, check=True)
        stale = subprocess.run(
            [sys.executable, str(BASELINE_TOOL), "--check",
             "--ledger", str(bl_ledger), "--out", str(report)],
            cwd=str(REPO), capture_output=True, text=True, timeout=120)
        case("--check краснеет, когда отчёт отстал от леджера", stale.returncode != 0,
             stale.stdout + stale.stderr)
        case("--check называет отставание", "отстал" in stale.stdout, stale.stdout)

        # --- 6. Оба инструмента умеют себя проверять -------------------------
        for tool in (LEDGER_TOOL, BASELINE_TOOL):
            st = subprocess.run([sys.executable, str(tool), "--selftest"],
                                cwd=str(REPO), capture_output=True, text=True, timeout=300)
            case(f"selftest {tool.name} зелёный", st.returncode == 0,
                 st.stdout[-800:] + st.stderr[-800:])
    finally:
        for p in sorted(tmpdir.rglob("*"), reverse=True):
            try:
                p.unlink() if p.is_file() else p.rmdir()
            except OSError:
                pass
        try:
            tmpdir.rmdir()
        except OSError:
            pass

    print(f"  итог: {OK} ok, {BAD} bad")
    if BAD:
        print(f"PERF_LEDGER_TESTS_FAIL: {BAD} из {OK + BAD}")
        return 1
    print("perf_ledger_tests: контракт леджера выполнен")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as failure:
        # До проводки run.sh функция леджера отсутствует: это красное, а не трейс.
        print(f"PERF_LEDGER_TESTS_FAIL: {failure}")
        sys.exit(1)
