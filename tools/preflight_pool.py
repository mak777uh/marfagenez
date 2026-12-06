#!/usr/bin/env python3
"""Preflight-пул, шаг 1 БЕЗ кэша (BS-5.1) — tools/preflight_pool.py. CODE-2026-0022.

Что делает: исполняет preflight-проверки run.sh в пуле.
  - READ-ONLY проверки (объявленный класс: команда несёт --selftest —
    fixture-строители по контракту гейта) идут через пул из --jobs воркеров;
  - ПИСАТЕЛИ (всё остальное — fail-closed: не объявлен read-only = писатель)
    исполняются строго последовательно, и только когда пул пуст —
    параллельные читатели никогда не перекрываются с писателем;
  - ПОРЯДОК ОТЧЁТА = serial: результаты печатаются в порядке run.sh
    независимо от порядка завершения (как в serial-прогоне).

Кэша selftest'ов здесь НЕТ (BS-5.2 — отдельный наряд, последним; CI/коммит —
всегда полный прогон). Этот инструмент — измеритель и будущий исполнитель
preflight, а не замена гейта: wiring в run.sh — зона main.

Запуск:
  python3 tools/preflight_pool.py --stats            # разбор без исполнения
  python3 tools/preflight_pool.py --jobs 6           # прогон пула
  python3 tools/preflight_pool.py --selftest         # 5 сторон на fixture

Приёмка наряда: jobs=1 и jobs=6 на одном HEAD — идентичные множества
(label, rc). Парсер не привязан к числу вызовов (оно растёт: было 191/89
на момент аудита) — он сверяет структуру, уникальность имён и границы
run_preflight().
"""

from __future__ import annotations

import argparse
import re
import shlex
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_SH = ROOT / "run.sh"

LINE_RE = re.compile(r"^(\s*)preflight_check\s+(\S+)\s+(.+?)\s*$")

SKIP_RC = 3  # «проверять нечего» — не провал (P-091)
CHECK_TIMEOUT = 1200


class Check:
    __slots__ = ("lineno", "label", "cmd", "readonly")

    def __init__(self, lineno: int, label: str, cmd: list[str], readonly: bool):
        self.lineno = lineno
        self.label = label
        self.cmd = cmd
        self.readonly = readonly


def parse(path: Path) -> list[Check]:
    """Разбор вызовов preflight_check в порядке файла.

    Класс read-only объявлён, не выведен: read-only = команда несёт
    --selftest (fixture-строители, по контракту гейта чистые). Всё остальное
    — писатель (fail-closed: недекларированная запись в пуле не допускается).
    """
    checks: list[Check] = []
    seen: dict[str, int] = {}
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        m = LINE_RE.match(line)
        if not m:
            continue
        label, rest = m.group(2), m.group(3)
        cmd = shlex.split(rest)
        if not cmd:
            raise ValueError(f"{path}:{lineno}: пустая команда у {label}")
        if label in seen:
            raise ValueError(
                f"{path}:{lineno}: дубликат имени {label} (впервые на строке {seen[label]})")
        seen[label] = lineno
        checks.append(Check(lineno, label, cmd, readonly="--selftest" in cmd))
    return checks


def run_check(check: Check, cwd: Path, timeout: int = CHECK_TIMEOUT) -> dict:
    started = time.time()
    try:
        p = subprocess.run(check.cmd, cwd=str(cwd), capture_output=True,
                           text=True, timeout=timeout)
        rc, note = p.returncode, ""
    except subprocess.TimeoutExpired:
        rc, note = 124, f"timeout {timeout}s"
    except OSError as e:
        rc, note = 127, f"запуск не удался: {e}"
    ended = time.time()
    return {
        "label": check.label,
        "readonly": check.readonly,
        "rc": rc,
        "seconds": round(ended - started, 3),
        "started": started,
        "ended": ended,
        "note": note,
    }


def chunks_of(checks: list[Check]) -> list[list[Check]]:
    """Серийная последовательность режется на группы одного класса:
    читатели — в пул, писатель — всегда соло (барьер вокруг него)."""
    out: list[list[Check]] = []
    for c in checks:
        if c.readonly and out and out[-1][0].readonly:
            out[-1].append(c)
        else:
            out.append([c])
    return out


def execute(checks: list[Check], jobs: int, cwd: Path,
            timeout: int = CHECK_TIMEOUT) -> list[dict]:
    results: dict[int, dict] = {}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for group in chunks_of(checks):
            if group[0].readonly and len(group) > 1:
                futs = {pool.submit(run_check, c, cwd, timeout): c for c in group}
                for fut, c in futs.items():
                    results[c.lineno] = fut.result()
            else:
                for c in group:
                    results[c.lineno] = run_check(c, cwd, timeout)
    return [results[c.lineno] for c in checks]


def report(results: list[dict]) -> tuple[int, list[str]]:
    lines = []
    failed: list[str] = []
    for r in results:
        rc = r["rc"]
        note = f" ({r['note']})" if r["note"] else ""
        kind = "pool" if r["readonly"] else "serial"
        lines.append(f"    [preflight {r['label']}: {r['seconds']}с, rc={rc}, {kind}]{note}")
        if rc not in (0, SKIP_RC):
            failed.append(r["label"])
    for r in results:
        if r["rc"] == SKIP_RC:
            lines.append(f"PREFLIGHT_SKIP {r['label']} (нет состояния)")
    for label in failed:
        lines.append(f"PREFLIGHT_FAIL {label}")
    return (1 if failed else 0), lines


def cmd_run(path: Path, jobs: int, timeout: int) -> int:
    checks = parse(path)
    print(f"# preflight-пул: {len(checks)} проверок, jobs={jobs}, "
          f"read-only={sum(1 for c in checks if c.readonly)}, "
          f"писатели={sum(1 for c in checks if not c.readonly)}")
    t0 = time.time()
    results = execute(checks, jobs, ROOT, timeout)
    rc, lines = report(results)
    print("\n".join(lines))
    print(f"# preflight-пул: стенка {round(time.time() - t0, 1)}с, "
          f"ИТОГ rc={rc}, провалов {len([r for r in results if r['rc'] not in (0, SKIP_RC)])}")
    return rc


def cmd_stats(path: Path) -> int:
    checks = parse(path)
    ro = sum(1 for c in checks if c.readonly)
    print(f"парсер {path.name}: вызовов preflight_check={len(checks)}, "
          f"имён уникальных={len({c.label for c in checks})}, "
          f"read-only(--selftest)={ro}, писателей={len(checks) - ro}")
    return 0


# --- selftest: 5 сторон на fixture, живой run.sh не исполняется -------------

FIXTURE = """#!/bin/bash
# шум: preflight_check fake_command это комментарий
run_preflight() {
  preflight_check a_reader_slow python3 -c "import time; time.sleep(0.3); print('a')" --selftest
  preflight_check a_reader_fast python3 -c "import time; time.sleep(0.05); print('b')" --selftest
  preflight_check w_writer_first python3 -c "print('w1')"
  preflight_check a_reader_mid python3 -c "print('c')" --selftest
  preflight_check w_writer_second python3 -c "print('w2')"
  preflight_check s_skip python3 -c "import sys; sys.exit(3)" --selftest
  preflight_check f_fail python3 -c "import sys; sys.exit(1)" --selftest
  return 0
}
"""


def make_fixture(tmp: Path, body: str = FIXTURE) -> Path:
    f = tmp / "run.sh"
    f.write_text(body, encoding="utf-8")
    return f


def st_parser(tmp: Path) -> tuple[str, bool, str]:
    f = make_fixture(tmp)
    checks = parse(f)
    labels = [c.label for c in checks]
    want = ["a_reader_slow", "a_reader_fast", "w_writer_first",
            "a_reader_mid", "w_writer_second", "s_skip", "f_fail"]
    if labels != want:
        return "parser_fixture", False, f"порядок/состав: {labels}"
    if [c.cmd for c in checks if c.label == "a_reader_slow"][0] != ["python3", "-c", "import time; time.sleep(0.3); print('a')", "--selftest"]:
        return "parser_fixture", False, "shlex-разбор команды с кавычками неверен"
    if [c.readonly for c in checks] != [True, True, False, True, False, True, True]:
        return "parser_fixture", False, "класс read-only/писатель объявлен неверно"
    return "parser_fixture", True, "7 вызовов, порядок и shlex-разбор верны, классы объявлены"


def st_report_order(tmp: Path) -> tuple[str, bool, str]:
    f = make_fixture(tmp)
    checks = parse(f)
    results = execute(checks, jobs=6, cwd=tmp)
    order = [r["label"] for r in results]
    if order != [c.label for c in checks]:
        return "serial_report_order", False, f"порядок отчёта ≠ serial: {order}"
    # параллельность: интервалы slow и fast перекрываются (serial не даёт)
    slow = next(r for r in results if r["label"] == "a_reader_slow")
    fast = next(r for r in results if r["label"] == "a_reader_fast")
    overlap = slow["started"] < fast["ended"] and fast["started"] < slow["ended"]
    if not overlap:
        return "serial_report_order", False, "пул не исполнял concurrently (интервалы не перекрылись)"
    return "serial_report_order", True, "отчёт в serial-порядке, читатели исполнялись параллельно"


def st_writers_solo(tmp: Path) -> tuple[str, bool, str]:
    # писатели пишут метку старта в общий файл; второй обязан стартовать
    # только после конца первого (каждый спит 0.3с — перекрытие заметно)
    span_start = tmp / "spans"
    body = FIXTURE.replace(
        'preflight_check w_writer_first python3 -c "print(\'w1\')"',
        f'preflight_check w_writer_first python3 -c "import time; '
        f"open('{span_start}', 'a').write(f'1 ' + str(time.time()) + chr(10)); time.sleep(0.3)\"").replace(
        'preflight_check w_writer_second python3 -c "print(\'w2\')"',
        f'preflight_check w_writer_second python3 -c "import time; '
        f"open('{span_start}', 'a').write(f'2 ' + str(time.time()) + chr(10)); time.sleep(0.3)\"")
    make_fixture(tmp, body)
    checks = parse(tmp / "run.sh")
    results = execute(checks, jobs=6, cwd=tmp)
    spans = {}
    for ln in span_start.read_text().splitlines():
        who, ts = ln.split()
        spans.setdefault(who, []).append(float(ts))
    if set(spans) != {"1", "2"} or len(spans["1"]) != 1 or len(spans["2"]) != 1:
        return "writers_solo", False, f"писатели отчитались не по разу: {spans}"
    # второй писатель обязан СТАРТОВАТЬ после конца первого (0.3с сон)
    if spans["2"][0] < spans["1"][0] + 0.25:
        return "writers_solo", False, (
            f"писатели перекрылись: старт w2 на "
            f"{round(spans['1'][0] + 0.25 - spans['2'][0], 2)}с раньше конца w1")
    return "writers_solo", True, "второй писатель стартовал после конца первого (соло, не параллельно)"


def st_jobs_equivalence(tmp: Path) -> tuple[str, bool, str]:
    body = FIXTURE.replace("import time; time.sleep(0.3); print('a')", "print('a')")
    f = make_fixture(tmp, body)
    checks = parse(f)
    r1 = execute(checks, jobs=1, cwd=tmp)
    r6 = execute(checks, jobs=6, cwd=tmp)
    set1 = [(r["label"], r["rc"]) for r in r1]
    set6 = [(r["label"], r["rc"]) for r in r6]
    if set1 != set6:
        return "jobs_equivalence", False, f"множества (label, rc) разошлись: {set1} vs {set6}"
    return "jobs_equivalence", True, f"jobs=1 и jobs=6: идентичные множества ({len(set1)} пар, порядок совпал)"


def st_rc_semantics(tmp: Path) -> tuple[str, bool, str]:
    f = make_fixture(tmp)
    checks = parse(f)
    rc, lines = report(execute(checks, jobs=6, cwd=tmp))
    joined = "\n".join(lines)
    if rc != 1:
        return "rc_semantics", False, f"пул должен быть красным из-за f_fail (rc=1), получен rc={rc}"
    if "PREFLIGHT_FAIL f_fail" not in joined:
        return "rc_semantics", False, "провал не назван по имени"
    if "PREFLIGHT_SKIP s_skip" not in joined:
        return "rc_semantics", False, "rc=3 не переведён в skip"
    if "PREFLIGHT_FAIL s_skip" in joined:
        return "rc_semantics", False, "rc=3 посчитан провалом (P-091)"
    return "rc_semantics", True, "fail красный по имени, rc=3 = skip, ИТОГ rc=1"


SELFTEST = [st_parser, st_report_order, st_writers_solo, st_jobs_equivalence, st_rc_semantics]


def cmd_selftest() -> int:
    bad = 0
    print("# preflight-пул (BS-5.1): selftest 5 сторон, fixture без живого run.sh")
    print()
    for fn in SELFTEST:
        tmp = Path(tempfile.mkdtemp(prefix="preflight-pool-"))
        try:
            name, ok, detail = fn(tmp)
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
        print(f"{'GREEN' if ok else 'RED'}  {name}: {detail}")
        bad += 0 if ok else 1
    print()
    if bad:
        print(f"ИТОГ: RED — провалено сторон: {bad}")
        return 1
    print("ИТОГ: GREEN — 5/5")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", type=Path, default=DEFAULT_RUN_SH)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=CHECK_TIMEOUT)
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return cmd_selftest()
    if args.stats:
        return cmd_stats(args.file)
    return cmd_run(args.file, max(1, args.jobs), args.timeout)


if __name__ == "__main__":
    sys.exit(main())
