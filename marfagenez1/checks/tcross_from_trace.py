#!/usr/bin/env python3
"""checks/tcross_from_trace.py — `t_cross` из трассы прогона: шаг, на котором `n_t < k_self`.

Зачем (P-171, правило R7)
=========================
Предрегистрация `D3` объявляла контроль `t_cross = 1283`, и ни один прибор дерева этого числа
не производил: 1283 — время жизни точки в другом приборе (`core/tests/sustainability.rs`),
а объявленное расписание отказов даёт 10. Контроль, которого не производит никакая команда,
не воспроизводится и не опровергается — он просто число в тексте.

Этот прибор закрывает ровно этот пробел: считает `t_cross` по ТРАССЕ, а не по сводке прогона,
и печатает РОВНО ОДНО число — так, чтобы `checks/prereg_cells.py --verify` мог его исполнить и
сравнить с зарегистрированным значением.

Определение (одно, чтобы не было второй правды)
===============================================
`t_cross` руки — номер первого шага, на котором `n_t < k_self` (`n_t` — число исправных
ремонтных модулей). Возврат после пересечения — `n_t >= k_self` на любом шаге после `t_cross`;
этот прибор возврат НЕ считает, он только контроль.

Парность рук: если в трассе несколько рук (`arm`), прибор требует, чтобы `t_cross` СОВПАЛ, и
печатает общее значение. Разошлись — rc=1 и нарушение в stderr: руки различаются расписанием
отказов, и опыт о механизме не говорит ничего (ровно то, что контроль обязан ловить).

Использование
=============
    python3 checks/tcross_from_trace.py results/experiments/EXP-2026-4123/steps.csv
    python3 checks/tcross_from_trace.py steps.csv --k-self 2 --column n_t --step-column step
    python3 checks/tcross_from_trace.py --selftest

Код возврата: 0 — `t_cross` посчитан и един (число печатается единственной строкой stdout);
1 — порог не пересёкнут, руки разошлись или трасса не разбирается (и тогда числа не печатается:
лучше явный отказ, чем число, которое некуда девать).
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import sys
import tempfile


def read_rows(path: pathlib.Path) -> list:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def tcross(rows: list, k_self: int, column: str = "n_t", step_column: str = "step",
           arm_column: str = "arm") -> tuple[dict, list]:
    """-> ({рука: t_cross}, нарушения). Рука без пересечения — нарушения не даёт (её t_cross None)."""
    problems = []
    if not rows:
        return {}, ["трасса пуста"]
    for need in (column, step_column):
        if need not in rows[0]:
            return {}, ["в трассе нет колонки %r" % need]
    by_arm: dict = {}
    for row in rows:
        arm = row.get(arm_column) or "(одна рука)"
        try:
            n_t = int(float(row[column]))
            step = int(float(row[step_column]))
        except (KeyError, TypeError, ValueError) as exc:
            problems.append("строка не разбирается: %s" % exc)
            continue
        if n_t < k_self:
            prev = by_arm.get(arm)
            if prev is None or step < prev:
                by_arm[arm] = step
    return by_arm, problems


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("trace", nargs="?", help="CSV с трассой прогона")
    ap.add_argument("--k-self", type=int, default=2)
    ap.add_argument("--column", default="n_t")
    ap.add_argument("--step-column", default="step")
    ap.add_argument("--arm-column", default="arm")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.trace:
        ap.error("нужна трасса (CSV) или --selftest")
    path = pathlib.Path(args.trace)
    if not path.is_file():
        print("TRACE_RED: трассы нет: %s" % path, file=sys.stderr)
        return 1
    by_arm, problems = tcross(read_rows(path), args.k_self, args.column,
                              args.step_column, args.arm_column)
    if problems:
        for p in problems:
            print("TRACE_RED: " + p, file=sys.stderr)
        return 1
    crossed = {arm: step for arm, step in by_arm.items() if step is not None}
    if not crossed:
        print("TRACE_RED: порог n_t < %d не пересёкнут ни в одной руке — t_cross не определён"
              % args.k_self, file=sys.stderr)
        return 1
    values = sorted(set(crossed.values()))
    if len(values) > 1:
        print("TRACE_RED: t_cross разошёлся по рукам (%s) — руки различаются расписанием "
              "отказов, а не механизмом" % ", ".join("%s=%d" % kv for kv in sorted(crossed.items())),
              file=sys.stderr)
        return 1
    print(values[0])   # РОВНО одно число: больше ничего не печатается
    return 0


def selftest() -> int:
    ok = bad = 0

    def probe(title, want, rows, **kw):
        nonlocal ok, bad
        got, problems = tcross(rows, kw.get("k_self", 2))
        if got == want and not problems:
            ok += 1
            print("  проба ok — " + title)
        else:
            bad += 1
            print("  ПРОБА FAIL — %s: получили %r, ждали %r (нарушения %s)"
                  % (title, got, want, problems))

    def trace(steps_nt, arm="A", start=0):
        return [{"arm": arm, "step": str(start + i), "n_t": str(n)} for i, n in enumerate(steps_nt)]

    probe("пересечение на шаге 10 у одной руки", {"A": 10}, trace([3] * 10 + [1, 1, 2]))
    probe("пересечения нет — t_cross не определён", {}, trace([3, 3, 3]))
    probe("две руки, один шаг — значение одно", {"A": 10, "B": 10},
          trace([3] * 10 + [1], "A") + trace([3] * 10 + [1], "B"))
    probe("порог k_self = 3", {"A": 2}, trace([3, 3, 2, 2], start=0), k_self=3)

    # конец: rc и единственность печатаемого числа на настоящих файлах
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="tcross_"))
    p = tmp / "steps.csv"
    p.write_text("arm,step,n_t\nA,0,3\nA,1,3\nA,2,1\n", encoding="utf-8")
    rc = main([str(p)])
    if rc == 0:
        ok += 1
        print("  проба ok — файл с трассой: rc=0, число напечатано")
    else:
        bad += 1
        print("  ПРОБА FAIL — файл с трассой: rc=%d" % rc)
    q = tmp / "diverge.csv"
    q.write_text("arm,step,n_t\nA,0,3\nA,1,1\nB,0,3\nB,1,3\nB,2,3\nB,3,1\n", encoding="utf-8")
    rc = main([str(q)])
    if rc == 1:
        ok += 1
        print("  проба ok — расхождение рук: rc=1")
    else:
        bad += 1
        print("  ПРОБА FAIL — расхождение рук: rc=%d, ждали 1" % rc)
    rc = main([str(tmp / "нет.csv")])
    if rc == 1:
        ok += 1
        print("  проба ok — нет файла: rc=1")
    else:
        bad += 1
        print("  ПРОБА FAIL — нет файла: rc=%d" % rc)
    print("  SELFTEST: %d ok, %d bad" % (ok, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
