#!/usr/bin/env python3
"""tools/perf_ledger.py — измеряемый леджер длительностей гейта (JSONL).

## Зачем

`run.sh` печатает `[label: Nс, rc=N]`, но эта строка живёт в выводе прогона и
умирает вместе с ним. Из неё нельзя ответить на вопрос, который задаётся каждую
неделю: «что в гейте медленно и что из этого стало медленнее». Профиль
(`docs/GATE-PROFILE.md`) писался рукой и старел в тот же день.

Леджер — это JSONL, одна строка на одну измеренную проверку:

    {"ts": "2026-12-03T02:10:11Z", "commit": "b2fd5a15", "section": "exp",
     "label": "life_calibration.py", "seconds": 12.0, "rc": 0}

## Правила (каждое проверяется `--selftest` и `checks/perf_ledger_tests.py`)

* **Пустой леджер печатает «НЕ ПОСЧИТАНО», а не ноль.** Ноль — это измерение,
  которого не было; он не должен выглядеть как измерение.
* **Битая строка сообщается с номером и причиной, а не проглатывается.**
  Подсчёт, молча пропустивший строку, врёт о числе записей.
* **Запись не меняет `rc` проверки.** Это забота вызывающего: `run.sh` пишет
  через `perf_ledger_add`, и сбой записи — предупреждение в stderr, а не смена
  кода возврата проверки.

## Команды

    python3 tools/perf_ledger.py --add --section exp --label x.py --seconds 12 --rc 0
    python3 tools/perf_ledger.py --top 10
    python3 tools/perf_ledger.py --last 5
    python3 tools/perf_ledger.py --selftest

Путь по умолчанию — `lab/perf-ledger.jsonl`; переопределяется `--path` или
`MARFA_PERF_LEDGER` (нужно тестам, чтобы не писать в настоящий леджер).
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

REPO = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_LEDGER = REPO / "lab" / "perf-ledger.jsonl"

#: Единственная строка, которой пустой леджер отвечает вместо нуля.
NOT_MEASURED = "НЕ ПОСЧИТАНО"

#: Поля записи. Нет любого — строка битая, а не «почти запись».
FIELDS = ("ts", "commit", "section", "label", "seconds", "rc")


class LedgerError(Exception):
    """Запись не удалась. Решение, что делать, принимает вызывающий."""


def ledger_path(explicit: str | None = None) -> pathlib.Path:
    if explicit:
        return pathlib.Path(explicit)
    env = os.environ.get("MARFA_PERF_LEDGER")
    if env:
        return pathlib.Path(env)
    return DEFAULT_LEDGER


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def current_commit() -> str:
    """Короткий HEAD. `MARFA_PERF_COMMIT` перекрывает (нужно тестам и pin-прогонам)."""
    env = os.environ.get("MARFA_PERF_COMMIT")
    if env and env.strip():
        return env.strip()
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(REPO), capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    commit = out.stdout.strip()
    return commit if out.returncode == 0 and commit else "unknown"


def make_record(section: str, label: str, seconds: float, rc: int,
                commit: str | None = None, ts: str | None = None) -> dict:
    """Собрать запись или отказать. Пустые поля и NaN — отказ, не запись."""
    section = (section or "").strip()
    label = (label or "").strip()
    if not section:
        raise LedgerError("пустой --section")
    if not label:
        raise LedgerError("пустой --label")
    if "\n" in section or "\n" in label or "\r" in section or "\r" in label:
        raise LedgerError("перевод строки в section/label: запись сломала бы JSONL")
    try:
        secs = float(seconds)
    except (TypeError, ValueError):
        raise LedgerError(f"seconds не число: {seconds!r}")
    if secs != secs or secs in (float("inf"), float("-inf")):
        raise LedgerError(f"seconds не конечное число: {secs!r}")
    if secs < 0:
        raise LedgerError(f"seconds отрицательное: {secs}")
    try:
        code = int(rc)
    except (TypeError, ValueError):
        raise LedgerError(f"rc не целое: {rc!r}")
    return {
        "ts": ts or utc_now(),
        "commit": commit or current_commit(),
        "section": section,
        "label": label,
        "seconds": round(secs, 3),
        "rc": code,
    }


def append(path: pathlib.Path, record: dict) -> None:
    """Дописать одну строку. Файл создаётся, каталог — тоже."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    except OSError as exc:
        raise LedgerError(f"не записать {path}: {exc}") from exc


def load(path: pathlib.Path) -> tuple[list[dict], list[tuple[int, str]]]:
    """(записи, битые строки). Битая строка возвращается с номером и причиной."""
    records: list[dict] = []
    broken: list[tuple[int, str]] = []
    if not path.exists():
        return records, broken
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return records, [(0, f"не прочитать {path}: {exc}")]
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            broken.append((number, f"не JSON: {exc.msg} (строка {exc.lineno}, столбец {exc.colno})"))
            continue
        if not isinstance(obj, dict):
            broken.append((number, "строка не JSON-объект"))
            continue
        missing = [name for name in FIELDS if name not in obj]
        if missing:
            broken.append((number, "нет полей: " + ", ".join(missing)))
            continue
        try:
            records.append({
                "ts": str(obj["ts"]),
                "commit": str(obj["commit"]),
                "section": str(obj["section"]),
                "label": str(obj["label"]),
                "seconds": float(obj["seconds"]),
                "rc": int(obj["rc"]),
            })
        except (TypeError, ValueError) as exc:
            broken.append((number, f"поля не того типа: {exc}"))
    return records, broken


def aggregate(records: list[dict]) -> list[dict]:
    """Свернуть записи по (section, label). Порядок — по суммарному времени."""
    groups: dict[tuple[str, str], dict] = {}
    for rec in records:
        key = (rec["section"], rec["label"])
        g = groups.get(key)
        if g is None:
            g = {
                "section": rec["section"], "label": rec["label"], "runs": 0,
                "total": 0.0, "max": 0.0, "last_ts": "", "last_rc": 0,
                "commits": set(),
            }
            groups[key] = g
        g["runs"] += 1
        g["total"] += rec["seconds"]
        g["max"] = max(g["max"], rec["seconds"])
        if rec["ts"] >= g["last_ts"]:
            g["last_ts"] = rec["ts"]
            g["last_rc"] = rec["rc"]
        g["commits"].add(rec["commit"])
    rows = sorted(groups.values(), key=lambda g: (-g["total"], -g["max"], g["label"]))
    for g in rows:
        g["mean"] = g["total"] / g["runs"] if g["runs"] else 0.0
    return rows


def _warn_broken(broken: list[tuple[int, str]]) -> None:
    for number, reason in broken:
        print(f"БИТАЯ СТРОКА {number}: {reason} — строка не учтена", file=sys.stderr)


def print_top(path: pathlib.Path, records: list[dict], broken: list[tuple[int, str]], n: int) -> int:
    rows = aggregate(records)
    if not rows:
        print(f"леджер: {path}")
        print(f"  {NOT_MEASURED}: записей нет, длительностей не измерено; ноль не печатается")
        return 1 if broken else 0
    commits = sorted({rec["commit"] for rec in records})
    print(f"леджер: {path} — записей {len(records)}, проверок {len(rows)}, "
          f"коммитов {len(commits)} ({', '.join(commits[-4:])})")
    print(f"топ {n} по суммарному времени:")
    print(f"  {'сумма,с':>9} {'среднее':>8} {'макс':>7} {'запусков':>9}  rc  проверка")
    for g in rows[:n]:
        print(f"  {g['total']:9.2f} {g['mean']:8.2f} {g['max']:7.2f} {g['runs']:9d}  "
              f"{g['last_rc']:<2} {g['section']}/{g['label']}")
    return 1 if broken else 0


def print_last(path: pathlib.Path, records: list[dict], broken: list[tuple[int, str]], k: int) -> int:
    if not records:
        print(f"леджер: {path}")
        print(f"  {NOT_MEASURED}: записей нет; последние записи нечего показать")
        return 1 if broken else 0
    tail = records[-max(1, k):]
    print(f"леджер: {path} — последние {len(tail)} из {len(records)} записей:")
    for rec in tail:
        print(f"  {rec['ts']} {rec['commit']} {rec['section']}/{rec['label']} "
              f"{rec['seconds']:.2f}с rc={rec['rc']}")
    return 1 if broken else 0


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="perf-ledger-selftest-"))
    try:
        # 1. rc=1 остаётся rc=1 после записи: запись — про длительность, не про вердикт.
        ledger = tmpdir / "one.jsonl"
        rec = make_record("exp", "rc-one.py", 12.5, 1, commit="deadbee", ts="2026-12-03T00:00:00Z")
        append(ledger, rec)
        records, broken = load(ledger)
        case("запись читается обратно", len(records) == 1 and not broken)
        case("rc=1 не превращается в 0", records and records[0]["rc"] == 1)
        case("seconds сохраняются", records and abs(records[0]["seconds"] - 12.5) < 1e-9)

        # 2. Пустой леджер: «НЕ ПОСЧИТАНО», а не ноль.
        empty = tmpdir / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        records, broken = load(empty)
        case("пустой леджер даёт пустой список", records == [] and broken == [])
        case("агрегат пустого леджера — пустой", aggregate(records) == [])
        case("пустое имя без файла тоже пусто", load(tmpdir / "nope.jsonl") == ([], []))

        # 3. Битая строка: названа номером, целые строки учтены.
        mixed = tmpdir / "mixed.jsonl"
        good1 = make_record("exp", "good.py", 1.0, 0, commit="aaa", ts="2026-12-01T00:00:00Z")
        good2 = make_record("models", "good2.py", 2.0, 1, commit="bbb", ts="2026-12-02T00:00:00Z")
        mixed.write_text(
            json.dumps(good1, ensure_ascii=False) + "\n"
            + "это не json\n"
            + json.dumps({"ts": "x", "commit": "c"}) + "\n"
            + json.dumps(good2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        records, broken = load(mixed)
        case("битые строки обнаружены", len(broken) == 2)
        case("номер битой строки назван", [n for n, _ in broken] == [2, 3])
        case("целые строки не потеряны", len(records) == 2 and records[1]["rc"] == 1)
        case("нет полей — тоже битая", "нет полей" in broken[1][1])

        # 4. Агрегация: порядок по сумме, среднее считается, последний rc правдив.
        many = tmpdir / "many.jsonl"
        rows_in = [
            make_record("exp", "slow.py", 5.0, 0, commit="aaa", ts="2026-12-01T00:00:00Z"),
            make_record("exp", "slow.py", 3.0, 1, commit="bbb", ts="2026-12-02T00:00:00Z"),
            make_record("exp", "fast.py", 1.0, 0, commit="aaa", ts="2026-12-01T00:00:00Z"),
        ]
        with many.open("w", encoding="utf-8") as fh:
            for r in rows_in:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        records, broken = load(many)
        rows = aggregate(records)
        case("порядок по суммарному времени", [g["label"] for g in rows] == ["slow.py", "fast.py"])
        case("среднее по двум запускам", abs(rows[0]["mean"] - 4.0) < 1e-9)
        case("последний rc — из последней записи", rows[0]["last_rc"] == 1)

        # 5. Запись дописывает, а не перезаписывает.
        line_count = len(ledger.read_text(encoding="utf-8").splitlines())
        append(ledger, make_record("exp", "second.py", 0.5, 0, commit="deadbee"))
        case("append не стирает прежние записи",
             len(ledger.read_text(encoding="utf-8").splitlines()) == line_count + 1)

        # 6. Отказы: пустые поля, отрицательное время, перевод строки в метке.
        for desc, args in (
            ("пустая секция отвергнута", ("", "x.py", 1.0, 0)),
            ("пустая метка отвергнута", ("exp", "", 1.0, 0)),
            ("отрицательное время отвергнуто", ("exp", "x.py", -1.0, 0)),
            ("перевод строки в метке отвергнут", ("exp", "a\nb.py", 1.0, 0)),
        ):
            try:
                make_record(*args)
            except LedgerError:
                case(desc, True)
            else:
                case(desc, False)

        # 7. Неписаемый путь — LedgerError, а не тихий ноль.
        try:
            append(pathlib.Path("/proc/perf-ledger-selftest/x.jsonl"),
                   make_record("exp", "x.py", 1.0, 0))
        except LedgerError:
            case("неписаемый путь даёт LedgerError", True)
        else:
            case("неписаемый путь даёт LedgerError", False)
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

    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="леджер длительностей гейта (JSONL)")
    ap.add_argument("--add", action="store_true", help="дописать одну запись")
    ap.add_argument("--section", help="раздел гейта (exp, models, ...)")
    ap.add_argument("--label", help="имя проверки внутри раздела")
    ap.add_argument("--seconds", type=float, help="длительность в секундах")
    ap.add_argument("--rc", type=int, help="код возврата проверки")
    ap.add_argument("--top", type=int, metavar="N", help="топ N проверок по суммарному времени")
    ap.add_argument("--last", type=int, metavar="K", help="последние K записей")
    ap.add_argument("--path", help="путь к леджеру (по умолчанию lab/perf-ledger.jsonl)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()

    path = ledger_path(a.path)

    if a.add:
        if a.seconds is None or a.rc is None:
            print("нужны --seconds и --rc", file=sys.stderr)
            return 2
        try:
            record = make_record(a.section or "", a.label or "", a.seconds, a.rc)
            append(path, record)
        except LedgerError as exc:
            print(f"НЕ ЗАПИСАНО: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(record, ensure_ascii=False, sort_keys=True))
        return 0

    if a.top is not None or a.last is not None:
        records, broken = load(path)
        _warn_broken(broken)
        if a.top is not None:
            return print_top(path, records, broken, max(1, a.top))
        return print_last(path, records, broken, max(1, a.last or 1))

    records, broken = load(path)
    _warn_broken(broken)
    rows = aggregate(records)
    if not rows:
        print(f"леджер: {path} — {NOT_MEASURED}: записей нет")
    else:
        print(f"леджер: {path} — записей {len(records)}, проверок {len(rows)}")
    print("  --top N | --last K | --add --section S --label L --seconds X --rc N")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
