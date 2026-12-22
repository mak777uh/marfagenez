#!/usr/bin/env python3
"""tools/perf_baseline.py — генерирует docs/performance/BASELINE.md из леджера.

## Зачем

`docs/GATE-PROFILE.md` писался рукой и старел в тот же день: числа «13 с на
preflight», «44 run_timed» жили отдельно от прибора. Здесь прибор и отчёт
связаны: BASELINE.md целиком собирается из `lab/perf-ledger.jsonl` и железа
машины, на которой прогон был сделан. Рука в этот файл не пишет — `--write`
перезапишет.

## Что в отчёте

* железо (система, процессор, ядра, память) — длительности бессмысленны без него;
* топ проверок по суммарному времени (все разделы);
* топ экспериментов (записи раздела `exp`);
* разделы гейта: сколько записей и сколько секунд суммарно;
* блок `<!-- perf-baseline: ... -->` — отпечаток леджера, по которому
  `--check` понимает, что отчёт отстал.

## Правила

* Пустой леджер даёт «НЕ ПОСЧИТАНО», а не нули: ноль — это не измерение.
* `--check` краснеет, когда отчёт отстал от леджера (новые записи, другой
  sha256), и говорит, на сколько записей отстал. Другая машина — тоже красное:
  отчёт машинно-специфичен, и это сказано в самом отчёте.
* `--check --lag N --ttl-hours H` — тот же прибор с допуском, для гейта.
  Без допуска (`--lag 0`, по умолчанию) любая новая запись красна, и это
  правильно для ручной проверки: леджер растёт на каждой записи, поэтому в
  гейте строгий режим краснел бы всегда и превратился бы в шум, который
  отключают. Допуск говорит: отчёт обязан быть не старше `N` записей и не
  старше `H` часов; внутри допуска sha и текст не сверяются (леджер вырос —
  отчёт от этого не перестал быть верным), за его пределами — сверяются как
  раньше. **Допуск — это срок годности прибора, а не ослабление молчания:**
  отчёт, отставший сильнее, по-прежнему красный и называет отставание числом.

## Команды

    python3 tools/perf_baseline.py --write     # перезаписать BASELINE.md
    python3 tools/perf_baseline.py --check     # rc=1, если отчёт отстал
    python3 tools/perf_baseline.py --selftest
    python3 tools/perf_baseline.py --check --allow-foreign-hardware  # explicit hosted runner only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys
import tempfile
import time

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import perf_ledger  # noqa: E402  (один разбор записи и битой строки на два инструмента)

LEDGER = perf_ledger.DEFAULT_LEDGER
REPORT = REPO / "docs" / "performance" / "BASELINE.md"
NOT_MEASURED = perf_ledger.NOT_MEASURED

META_RE = re.compile(r"<!--\s*perf-baseline:\s*(\{.*?\})\s*-->", re.S)
HARDWARE_META_RE = re.compile(r'("hardware_sha256"\s*:\s*")[0-9a-fA-F]+(")')
HARDWARE_SECTION_RE = re.compile(r"(?ms)^## Железо\n.*?(?=^## )")


def normalize_foreign_hardware(text: str) -> str:
    """Mask only machine-specific bytes for an explicit hosted comparison."""
    text = HARDWARE_META_RE.sub(r"\1<foreign>\2", text)
    return HARDWARE_SECTION_RE.sub("## <foreign hardware ignored>\n\n", text)


def _rel(path: pathlib.Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO.resolve()))
    except (ValueError, OSError):
        return str(path)


def ledger_digest(path: pathlib.Path) -> str:
    if not path.exists():
        return "none"
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return "unreadable"


def hardware() -> dict:
    system = "неизвестно"
    cores: object = "неизвестно"
    memory = "неизвестно"
    cpu = ""
    try:
        u = os.uname()
        system = f"{u.sysname} {u.release} {u.machine}"
    except AttributeError:  # pragma: no cover - Windows
        import platform
        system = platform.platform()
    try:
        cores = os.cpu_count() or "неизвестно"
    except OSError:
        pass
    try:
        for line in pathlib.Path("/proc/cpuinfo").read_text(errors="replace").splitlines():
            if line.lower().startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    try:
        for line in pathlib.Path("/proc/meminfo").read_text(errors="replace").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                memory = f"{kb / 1024 / 1024:.1f} ГБ"
                break
    except (OSError, ValueError, IndexError):
        pass
    return {"system": system, "cpu": cpu or "неизвестно", "cores": cores, "memory": memory}


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        out.append("| " + " | ".join(row) + " |")
    return out


def build(ledger: pathlib.Path) -> tuple[str, dict]:
    """(текст отчёта, отпечаток). Детерминирован: ни времени прогона, ни случайности."""
    records, broken = perf_ledger.load(ledger)
    rows = perf_ledger.aggregate(records)
    #: «Эксперимент» здесь — метка, начинающаяся с `exp`: так названы файлы
    #: `checks/exp*.py` (EXP-*). Остальные записи — проверки инвариантов; они
    #: тоже входят в топ проверок, поэтому таблицы не обязаны совпадать.
    exp_rows = [r for r in rows if r["label"].startswith("exp")]
    hw = hardware()
    latest_ts = max((rec["ts"] for rec in records), default="")
    commits = sorted({rec["commit"] for rec in records})
    meta = {
        "ledger": _rel(ledger),
        "records": len(records),
        "broken": len(broken),
        "ledger_sha256": ledger_digest(ledger),
        "latest_ts": latest_ts,
        "hardware_sha256": hashlib.sha256(
            json.dumps(hw, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
    }

    out: list[str] = []
    out.append("# BASELINE — измеренные длительности гейта")
    out.append("")
    out.append("<!-- Сгенерировано tools/perf_baseline.py; руками не править: --write перезапишет. -->")
    out.append("<!-- perf-baseline: " + json.dumps(meta, ensure_ascii=False, sort_keys=True) + " -->")
    out.append("")

    if records:
        out.append(f"Источник: `{meta['ledger']}` — записей {len(records)}, "
                   f"коммитов {len(commits)}, последняя запись `{latest_ts}`.")
        out.append(f"Коммит последней записи: `{commits[-1] if commits else 'unknown'}`.")
    else:
        out.append(f"Источник: `{meta['ledger']}` — записей 0. Это не ноль измерений, "
                   f"а отсутствие измерений: ниже стоит «{NOT_MEASURED}».")
    out.append("")
    out.append(f"Проверок в леджере: {len(rows)}. Разделов: {len({r['section'] for r in rows})}.")
    if broken:
        out.append("")
        out.append(f"**Битых строк в леджере: {len(broken)}** — они не учтены в таблицах:")
        for number, reason in broken:
            out.append(f"* строка {number}: {reason}")
    out.append("")

    out.append("## Железо")
    out.append("")
    out.append("Длительности без железа не значат ничего: отчёт машинно-специфичен, "
               "и `--check` на другой машине покраснеет — это ожидаемо, нужен `--write`.")
    out.append("")
    out.extend(_table(["параметр", "значение"], [
        ["система", str(hw["system"])],
        ["процессор", str(hw["cpu"])],
        ["ядер", str(hw["cores"])],
        ["память", str(hw["memory"])],
    ]))
    out.append("")

    out.append("## Топ проверок по суммарному времени")
    out.append("")
    if rows:
        out.extend(_table(
            ["проверка", "раздел", "запусков", "сумма, с", "среднее, с", "максимум, с", "последний rc"],
            [[f"`{r['label']}`", f"`{r['section']}`", str(r["runs"]),
              f"{r['total']:.2f}", f"{r['mean']:.2f}", f"{r['max']:.2f}", str(r["last_rc"])]
             for r in rows[:15]]))
    else:
        out.append(f"{NOT_MEASURED}: в леджере нет ни одной записи — считать нечего, "
                   f"и ноль здесь был бы выдумкой.")
    out.append("")

    out.append("## Топ экспериментов (метки exp*, файлы checks/exp*.py)")
    out.append("")
    if exp_rows:
        out.extend(_table(
            ["эксперимент", "запусков", "сумма, с", "среднее, с", "максимум, с", "последний rc"],
            [[f"`{r['label']}`", str(r["runs"]), f"{r['total']:.2f}", f"{r['mean']:.2f}",
              f"{r['max']:.2f}", str(r["last_rc"])] for r in exp_rows[:10]]))
    elif rows:
        out.append(f"{NOT_MEASURED}: записей раздела `exp` нет — эксперименты не "
                   f"измерялись (это не ноль секунд).")
    else:
        out.append(f"{NOT_MEASURED}: леджер пуст.")
    out.append("")

    out.append("## Разделы гейта")
    out.append("")
    if rows:
        by_section: dict[str, dict] = {}
        for rec in records:
            g = by_section.setdefault(rec["section"], {"runs": 0, "total": 0.0, "labels": set()})
            g["runs"] += 1
            g["total"] += rec["seconds"]
            g["labels"].add(rec["label"])
        ordered = sorted(by_section.items(), key=lambda kv: -kv[1]["total"])
        out.extend(_table(
            ["раздел", "записей", "проверок", "сумма, с"],
            [[f"`{name}`", str(g["runs"]), str(len(g["labels"])), f"{g['total']:.2f}"]
             for name, g in ordered]))
    else:
        out.append(f"{NOT_MEASURED}: записей нет.")
    out.append("")

    out.append("## Разрешение прибора")
    out.append("")
    out.append("Леджер пишет те же секунды, что печатает `run_timed`: `date +%s`, "
               "разрешение 1 с. Быстрая проверка видна как `0.00` — это разрешение "
               "прибора, а не измеренный ноль. Пустой леджер отличается от этого "
               "случая: там стоит «" + NOT_MEASURED + "».")
    out.append("")

    out.append("## Как обновить")
    out.append("")
    out.append("```")
    out.append("bash run.sh models                          # и любая run_timed-проверка: леджер наполняется")
    out.append("python3 tools/perf_ledger.py --top 10       # что медленно")
    out.append("python3 tools/perf_baseline.py --write      # пересобрать этот файл")
    out.append("python3 tools/perf_baseline.py --check      # краснеет, когда отчёт отстал от леджера")
    out.append("```")
    out.append("")
    return "\n".join(out), meta


def parse_meta(text: str) -> dict | None:
    m = META_RE.search(text)
    if not m:
        return None
    try:
        obj = json.loads(m.group(1))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def check(
    report: pathlib.Path,
    ledger: pathlib.Path,
    lag: int = 0,
    ttl_hours: float | None = None,
    allow_foreign_hardware: bool = False,
) -> list[str]:
    """What is wrong with `report` relative to `ledger`.

    `lag` — how many new ledger records the report may be behind (0 = strict,
    the manual-check default). `ttl_hours` — how old the report file may be.
    Within the tolerance the fingerprint sha is not compared: the ledger grew,
    the report did not become wrong. Beyond it the strict comparison returns,
    because a stale instrument must go red, not go quiet.

    `allow_foreign_hardware` is only for an explicit hosted runner: hardware
    hash and the hardware section are masked, while ledger, TTL and every
    other generated byte remain checked. The default stays strict.
    """
    if not report.exists():
        return [f"нет файла {_rel(report)}: сгенерируйте python3 tools/perf_baseline.py --write"]
    text, meta = build(ledger)
    try:
        current = report.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [f"не прочитать {_rel(report)}: {exc}"]

    problems: list[str] = []
    old = parse_meta(current)
    within_tolerance = False
    if old is None:
        problems.append("в отчёте нет блока <!-- perf-baseline: ... --> — файл не от генератора")
    else:
        old_records = old.get("records")
        diff = (meta["records"] - old_records
                if isinstance(old_records, int) else None)
        if diff is None or diff < 0:
            problems.append(
                f"отпечаток отчёта не согласуется с леджером: записей в отчёте "
                f"{old_records}, в леджере {meta['records']} — нужен --write")
        elif diff > lag:
            problems.append(
                f"отчёт отстал от леджера: записей в отчёте {old_records}, "
                f"в леджере {meta['records']} (допуск {lag})")
        else:
            within_tolerance = diff > 0
        if not within_tolerance:
            if old.get("ledger_sha256") != meta["ledger_sha256"]:
                problems.append("леджер изменился с момента генерации (sha256 не совпадает) — нужен --write")
            current_compare = normalize_foreign_hardware(current) if allow_foreign_hardware else current
            text_compare = normalize_foreign_hardware(text) if allow_foreign_hardware else text
            if current_compare != text_compare:
                problems.append("текст отчёта расходится с генерируемым — нужен --write")
        hardware_differs = old.get("hardware_sha256") != meta["hardware_sha256"]
        if hardware_differs and not allow_foreign_hardware:
            problems.append("железо другое, чем в отчёте: строка «Железо» устарела — --write на этой машине")

    if ttl_hours is not None:
        try:
            age_h = (time.time() - report.stat().st_mtime) / 3600.0
        except OSError as exc:
            problems.append(f"не прочитать время {_rel(report)}: {exc}")
        else:
            if age_h > float(ttl_hours):
                problems.append(
                    f"отчёт старше допуска: {age_h:.1f} ч при сроке годности "
                    f"{float(ttl_hours):.1f} ч — нужен --write")
    return problems


def selftest() -> int:
    ok = bad = 0

    def case(desc: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {desc}")

    tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="perf-baseline-selftest-"))
    try:
        ledger = tmpdir / "perf-ledger.jsonl"
        report = tmpdir / "BASELINE.md"
        ledger.write_text("", encoding="utf-8")

        # 1. Пустой леджер: «НЕ ПОСЧИТАНО», а не нули.
        text, meta = build(ledger)
        case("пустой леджер печатает НЕ ПОСЧИТАНО", NOT_MEASURED in text)
        case("пустой леджер не выдаёт нулевую сумму", "сумма, с" not in text)
        case("пустой леджер: записей ноль в отпечатке", meta["records"] == 0)

        # 2. --write, затем --check: зелёный на свежем отчёте.
        report.write_text(text, encoding="utf-8")
        case("свежий отчёт проходит --check", check(report, ledger) == [])

        # 3. Новая запись в леджере делает отчёт устаревшим.
        perf_ledger.append(ledger, perf_ledger.make_record(
            "exp", "slow.py", 7.0, 0, commit="abc123", ts="2026-12-03T00:00:00Z"))
        probs = check(report, ledger)
        case("--check краснеет после новой записи", probs != [])
        case("--check называет отставание числом",
             any("отстал" in p and "0" in p and "1" in p for p in probs))

        # 4. Регенерация снова зелёная, и топ содержит медленную проверку.
        text2, meta2 = build(ledger)
        report.write_text(text2, encoding="utf-8")
        case("после --write отчёт снова свежий", check(report, ledger) == [])
        case("медленная проверка попала в топ", "slow.py" in text2)
        case("железо записано", "## Железо" in text2 and meta2["hardware_sha256"])

        # 5. Битая строка видна в отчёте.
        with ledger.open("a", encoding="utf-8") as fh:
            fh.write("не json\n")
        text3, meta3 = build(ledger)
        case("битая строка названа в отчёте", "Битых строк" in text3 and meta3["broken"] == 1)
        case("битая строка делает --check красным", check(report, ledger) != [])

        # 6. Нет файла отчёта — красное с подсказкой.
        case("отсутствие отчёта красно", any("--write" in p for p in check(tmpdir / "none.md", ledger)))

        # 7. Отчёт не от генератора (нет отпечатка) — красное.
        stray = tmpdir / "stray.md"
        stray.write_text("# BASELINE\n\nнаписано рукой\n", encoding="utf-8")
        case("отчёт без отпечатка красно", any("не от генератора" in p for p in check(stray, ledger)))

        # 8. Допуск отставания: срок годности прибора, а не молчание.
        #    Свежий отчёт с допуском 2 проходит; три новые записи — уже красное.
        text4, _meta4 = build(ledger)
        report.write_text(text4, encoding="utf-8")
        case("в пределах допуска 2 отчёт не красен", check(report, ledger, lag=2) == [])
        for extra in ("a.py", "b.py", "c.py"):
            perf_ledger.append(ledger, perf_ledger.make_record(
                "exp", extra, 1.0, 0, commit="abc123", ts="2026-12-03T00:00:00Z"))
        probs_lag = check(report, ledger, lag=2)
        case("за допуском отставание снова красное", probs_lag != [])
        case("за допуском отставание названо числом и допуском",
             any("допуск" in p for p in probs_lag))
        case("строгий режим по-прежнему ловит одну запись",
             check(report, ledger) != [])

        # 9. Срок годности: отчёт старше допуска красный даже без новых записей.
        text5, _meta5 = build(ledger)
        report.write_text(text5, encoding="utf-8")
        case("свежий отчёт проходит срок годности", check(report, ledger, ttl_hours=24) == [])
        old_stamp = time.time() - 30 * 3600
        os.utime(report, (old_stamp, old_stamp))
        probs_ttl = check(report, ledger, ttl_hours=24)
        case("отчёт старше срока годности красно", probs_ttl != [])
        case("старость названа часами", any("старше" in p for p in probs_ttl))
        os.utime(report, None)
        case("после --write отчёт снова в сроке", check(report, ledger, ttl_hours=24) == [])
        # 10. Hosted comparison masks hardware only, never ledger or prose.
        local_text, _meta_local = build(ledger)
        foreign_report = tmpdir / "foreign.md"
        foreign_report.write_text(local_text, encoding="utf-8")
        original_hardware = globals()["hardware"]
        foreign_hw = dict(original_hardware())
        foreign_hw["cores"] = "foreign-runner"
        globals()["hardware"] = lambda: foreign_hw
        try:
            case("foreign hardware is red in strict local mode",
                 check(foreign_report, ledger, lag=5000) != [])
            case("hosted mode accepts hardware-only difference",
                 check(foreign_report, ledger, lag=5000, allow_foreign_hardware=True) == [])
            foreign_report.write_text(local_text.replace("# BASELINE", "# TAMPERED", 1), encoding="utf-8")
            case("hosted mode still catches non-hardware tampering",
                 check(foreign_report, ledger, lag=5000, allow_foreign_hardware=True) != [])
            foreign_report.write_text(local_text, encoding="utf-8")
            perf_ledger.append(ledger, perf_ledger.make_record(
                "exp", "hosted-stale.py", 1.0, 0, commit="abc123", ts="2026-12-03T00:00:00Z"))
            case("hosted mode still catches a stale ledger",
                 check(foreign_report, ledger, lag=0, allow_foreign_hardware=True) != [])
        finally:
            globals()["hardware"] = original_hardware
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
    ap = argparse.ArgumentParser(description="генератор docs/performance/BASELINE.md из леджера")
    ap.add_argument("--write", action="store_true", help="перезаписать отчёт")
    ap.add_argument("--check", action="store_true", help="rc=1, если отчёт отстал от леджера")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument(
        "--lag", type=int, default=0,
        help="сколько новых записей леджера отчёт может отставать (0 = строго)",
    )
    ap.add_argument(
        "--ttl-hours", type=float, default=None,
        help="срок годности отчёта в часах (по умолчанию не проверяется)",
    )
    ap.add_argument(
        "--allow-foreign-hardware", action="store_true",
        help="explicit hosted runner only: mask hardware hash/section; all other checks stay strict",
    )
    ap.add_argument("--ledger", help="путь к леджеру (по умолчанию lab/perf-ledger.jsonl)")
    ap.add_argument("--out", help="путь к отчёту (по умолчанию docs/performance/BASELINE.md)")
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()

    ledger = perf_ledger.ledger_path(a.ledger)
    report = pathlib.Path(a.out) if a.out else REPORT

    if a.write:
        text, meta = build(ledger)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(text, encoding="utf-8")
        state = f"записей {meta['records']}" if meta["records"] else NOT_MEASURED + " (леджер пуст)"
        print(f"записан {_rel(report)}: {state}, битых строк {meta['broken']}")
        return 0

    if a.check:
        hosted = os.environ.get("GATE_ENV", "lab").strip().lower() == "hosted"
        problems = check(
            report, ledger, lag=max(0, a.lag), ttl_hours=a.ttl_hours,
            allow_foreign_hardware=(a.allow_foreign_hardware or hosted),
        )
        if not problems:
            _text, meta = build(ledger)
            state = (f"записей {meta['records']}" if meta["records"]
                     else NOT_MEASURED + " (леджер пуст)")
            print(f"{_rel(report)}: отчёт соответствует леджеру ({state})")
            return 0
        print(f"{_rel(report)}: {len(problems)} проблем")
        for p in problems:
            print(f"  {p}")
        return 1

    text, meta = build(ledger)
    state = f"записей {meta['records']}" if meta["records"] else NOT_MEASURED
    print(f"леджер: {meta['ledger']} — {state}")
    print(f"отчёт:  {_rel(report)}")
    print("  --write | --check | --selftest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
