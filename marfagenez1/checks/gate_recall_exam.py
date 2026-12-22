#!/usr/bin/env python3
"""GATE RECALL EXAM (B9): does the gate still catch the defects it was paid for?

Каждый класс из оплаченных уроков подкладывается в живое дерево, и назначенный
чекер обязан покраснеть. Чек, который не умеет падать, — не чек; экзамен,
который не умеет быть красным, — не экзамен.

Правила:
* сценарий отказывается работать с dirty-таргетом: незакоммиченные правки
  агента не перекрываются восстановлением;
* якорь обязан встречаться ровно один раз — проверка до любой записи
  (fail-closed, как у вставок B8);
* восстановление проверяется побайтово; в конце прогона дерево обязано быть
  чистым по всем таргетам;
* must_catch-сценарий, оставшийся зелёным, краснит весь экзамен (регрессия
  покрытия — это событие, а не число); must_catch=False — задокументированный
  пробел: пишется в отчёт с рекомендацией, но не краснит;
* recall = поймано / всего классов — живое число, пересчитывается каждым
  прогоном и кладётся в docs/agent/GATE-RECALL.md только прогоном.

Запуск:
    python3 checks/gate_recall_exam.py            # экзамен, печать матрицы
    python3 checks/gate_recall_exam.py --write    # + перезапись отчёта
    python3 checks/gate_recall_exam.py --selftest # логика на фейках, без дерева

Периодический: НЕ в preflight и НЕ в `all`; lane `bash run.sh recall`.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import planted_defects as pd  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
# МАРКЕР ЗАЩИТЫ (2026-12-01, найдено main):
# если прогон убит poweroff'ом МЕЖДУ мутацией и восстановлением, мутация остаётся в
# дереве. Найдено вживую: core/src/organ.rs содержал
#     if *energy <= f64::NEG_INFINITY   вместо  if *energy <= 0.0
# то есть организм НЕ УМИРАЛ НИКОГДА — любой прогон дал бы ложный научный результат.
# Теперь: перед мутацией пишем маркер (список таргетов), после восстановления стираем;
# при СТАРТЕ, если маркер есть, сначала восстанавливаем всё из git.
MARKER = pathlib.Path("/var/tmp/marfagene_recall_exam_in_progress.json")


def recover_from_previous_crash(root: pathlib.Path) -> list[str]:
    """Восстановить таргеты, оставшиеся мутированными после убитого прогона."""
    if not MARKER.exists():
        return []
    try:
        targets = json.loads(MARKER.read_text(encoding="utf-8")).get("targets", [])
    except Exception:
        targets = []
    fixed = []
    for t in targets:
        r = subprocess.run(["git", "-C", str(root), "checkout", "--", t],
                           capture_output=True, text=True)
        if r.returncode == 0:
            fixed.append(t)
    MARKER.unlink(missing_ok=True)
    return fixed


def mark_in_progress(targets: list[str]) -> None:
    MARKER.parent.mkdir(parents=True, exist_ok=True)
    MARKER.write_text(json.dumps({"targets": targets}), encoding="utf-8")


def clear_marker() -> None:
    MARKER.unlink(missing_ok=True)


REPORT = ROOT / "docs" / "agent" / "GATE-RECALL.md"
DEFAULT_TIMEOUT = 420
#: Экзамен честен только на закоммиченной инструментации: сценарии красят
#: живое дерево, и прогон с грязными run.sh/checks меряет не гейт, а черновик
#: (прецедент 861ea: отчёт «8/8» написан с незакоммиченным деревом — gap-классы
#: «поймались» чужим дрейфом 481, которого в гейте уже нет).
INSTRUMENTATION = ("run.sh", "PROTOCOL.md", "AGENTS.md", "checks/", "core/",
                   "laws/", "tools/")


def instrumentation_clean(root: pathlib.Path) -> bool:
    r = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *INSTRUMENTATION],
                       cwd=str(root), capture_output=True)
    return r.returncode == 0

VERDICT = {
    "caught": "поймано",
    "missed": "ПРОПУЩЕНО",
    "gap": "пробел (задокументирован)",
    "error": "ОШИБКА СЦЕНАРИЯ",
    "dirty": "ТАРГЕТ DIRTY",
}


def git_head(root: pathlib.Path) -> str:
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(root),
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else "(unknown)"


def target_clean(root: pathlib.Path, target: str) -> bool:
    r = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", target],
                       cwd=str(root), capture_output=True, text=True)
    return r.returncode == 0


def run_checker(root: pathlib.Path, cmd, cwd_rel, timeout):
    cwd = root / cwd_rel if cwd_rel and cwd_rel != "." else root
    try:
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           timeout=timeout)
        out = ((r.stdout or "") + (r.stderr or ""))
        return r.returncode, out
    except subprocess.TimeoutExpired as e:
        return 124, f"TIMEOUT after {timeout}s: {e}"


def run_scenario(root: pathlib.Path, spec) -> dict:
    target = spec["target"]
    row = {
        "cls": spec["cls"],
        "section": spec["section"],
        "scenario": spec.get("scenario", ""),
        "checkers": " ; ".join(" ".join(c) for c in spec["checkers"]),
        "status": None,
        "detail": "",
        "gap_note": spec.get("gap_note", ""),
        "restored": False,
        "seconds": 0.0,
    }
    if not target_clean(root, target):
        row["status"] = "dirty"
        row["detail"] = "незакоммиченные правки в таргете — экзамен их не перекрывает"
        return row
    original = pd.read_target(root, target)
    started = time.monotonic()
    try:
        try:
            pd.plant_text(root, target, original,
                          edits=spec.get("edits"), append=spec.get("append"))
        except SystemExit as e:
            row["status"] = "error"
            row["detail"] = str(e)
            return row
        fired = False
        stamps = []
        for cmd in spec["checkers"]:
            rc, out = run_checker(root, cmd, spec.get("cwd", "."),
                                  spec.get("timeout", DEFAULT_TIMEOUT))
            stamps.append(f"{cmd[-1]} rc={rc}")
            if rc != 0:
                fired = True
                tail = [ln for ln in out.strip().splitlines() if ln.strip()]
                row["detail"] = (tail[-1][:160] if tail else "")
                break
        if fired:
            row["status"] = "caught"
        else:
            row["detail"] = "; ".join(stamps)
            row["status"] = "gap" if not spec.get("must_catch", True) else "missed"
    finally:
        try:
            pd.restore_target(root, target, original)
        except SystemExit as e:
            row["detail"] = (row["detail"] + " | RESTORE FAILED: " + str(e))[:400]
        else:
            row["restored"] = True
        row["seconds"] = time.monotonic() - started
    return row


def run_exam(root: pathlib.Path, scenarios=None, with_kg=None) -> dict:
    if scenarios is None:
        scenarios = pd.SCENARIOS
    if with_kg is None:
        with_kg = root == ROOT
    head = git_head(root)
    print(f"экзамен recall на {head}")
    rows = []
    for spec in scenarios:
        print(f"  [{spec['cls']}] {spec['target']} ...", flush=True)
        row = run_scenario(root, spec)
        print(f"      {VERDICT[row['status']]} за {row['seconds']:.0f}с"
              + (f": {row['detail'][:120]}" if row["status"] != "caught" else ""))
        rows.append(row)
    kg = {"name": "kg-повтор (planted_defects.py)", "status": "skipped",
          "detail": ""}
    if with_kg:
        kg_clean = subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--", "kg", "literature/map"],
            cwd=str(root), capture_output=True).returncode == 0
        if kg_clean:
            rc, out = run_checker(root, ["python3", "checks/planted_defects.py"],
                                  ".", 900)
            tail = [ln for ln in out.strip().splitlines() if ln.strip()]
            kg = {"name": "kg-повтор (planted_defects.py)",
                  "status": "passed" if rc == 0 else "failed",
                  "detail": (tail[-1][:160] if tail else "")}
        else:
            kg["detail"] = ("kg/literature/map dirty — регресс-сценарии "
                            "отложены (запустить planted_defects.py вручную)")
    caught = sum(1 for r in rows if r["status"] == "caught")
    total = len(rows)
    missed = [r for r in rows if r["status"] in ("missed", "error", "dirty")]
    unrestored = [r for r in rows
                  if not r["restored"] and r["status"] != "dirty"]
    return {
        "head": head, "rows": rows, "kg": kg, "caught": caught, "total": total,
        "recall": (caught / total) if total else 0.0,
        "red": bool(missed or unrestored or kg["status"] == "failed"),
    }


def write_report(root: pathlib.Path, result) -> None:
    import datetime
    when = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# GATE-RECALL — экзамен recall гейта (B9)",
        "",
        "Автогенерат `checks/gate_recall_exam.py --write`; руками не править.",
        "Периодический: lane `bash run.sh recall`; не в preflight и не в `all`.",
        "",
        f"Последний прогон: `{result['head']}` ({when}); поймано "
        f"**{result['caught']} из {result['total']}**, recall = "
        f"**{result['recall']:.2f}** — живое число этого прогона.",
        "",
        "## Матрица: классы оплаченных уроков × секции гейта",
        "",
        "| класс | секция | сценарий | чекер | вердикт |",
        "|---|---|---|---|---|",
    ]
    for r in result["rows"]:
        short = " ; ".join(c.split('/')[-1] for c in r["checkers"].split(" ; "))
        lines.append(
            f"| {r['cls']} | {r['section']} | {r['scenario']} "
            f"| `{short}` | {VERDICT[r['status']]} ({r['seconds']:.0f}с) |")
    lines.append("")
    lines.append(f"**recall = {result['caught']}/{result['total']}"
                 f" ({result['recall']:.2f}).**")
    gaps = [r for r in result["rows"] if r["status"] == "gap"]
    if gaps:
        lines += ["", "Задокументированные пробелы (не краснят экзамен; "
                     "защита класса сегодня вне гейта):", ""]
        for r in gaps:
            lines.append(f"- **{r['cls']}** — {r['gap_note']}.")
    kg = result["kg"]
    kgv = {"passed": "3/3 поймано", "failed": "ПРОВАЛ",
           "skipped": "пропущен"}[kg["status"]]
    lines += ["", "## kg-повтор", "",
              f"`checks/planted_defects.py`: {kgv}"
              + (f" — {kg['detail']}" if kg["detail"] else "") + ".", "",
              "## Правила экзамена", "",
              "- dirty-таргет — отказ: чужие незакоммиченные правки не перекрываются;",
              "- якорь ровно один, проверка до записи; восстановление побайтово;",
              "- must-catch класс, оставшийся зелёным, краснит экзамен целиком;",
              "- числа этого отчёта пересчитываются каждым прогоном, не правятся руками.",
              ""]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def selftest() -> int:
    """Гонщик обязан уметь краснеть, отказываться и восстанавливать.

    Всё во временном git-репозитории с фейковыми чекерами (/bin/sh -c 'exit N');
    реальное дерево не трогается.
    """
    problems = []
    with tempfile.TemporaryDirectory(prefix="recall-selftest-") as tmp:
        root = pathlib.Path(tmp)
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(["git", "config", "user.email", "exam@t"], cwd=str(root), check=True)
        subprocess.run(["git", "config", "user.name", "exam"], cwd=str(root), check=True)
        target = root / "doc.md"
        target.write_text("alpha\nanchor-line\nomega\n", encoding="utf-8")
        subprocess.run(["git", "add", "doc.md"], cwd=str(root), check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=str(root), check=True)

        good = {"cls": "к1", "section": "x", "target": "doc.md",
                 "scenario": "чекер падает на подложенном дереве",
                 "edits": [("anchor-line", "anchor-PLANTED")],
                 "checkers": [["/bin/sh", "-c", "exit 1"]], "cwd": ".",
                 "must_catch": True}
        blind = {"cls": "к2", "section": "x", "target": "doc.md",
                 "scenario": "чекер зелёный при must_catch — регрессия покрытия",
                 "edits": [("anchor-line", "anchor-PLANTED")],
                 "checkers": [["/bin/sh", "-c", "exit 0"]], "cwd": ".",
                 "must_catch": True}
        loose = {"cls": "к3", "section": "x", "target": "doc.md",
                 "scenario": "якорь встречается дважды — отказ до записи",
                 "edits": [("a", "b")],
                 "checkers": [["/bin/sh", "-c", "exit 1"]], "cwd": ".",
                 "must_catch": True}
        gap = {"cls": "к4", "section": "x", "target": "doc.md",
               "scenario": "задокументированный пробел",
               "edits": [("anchor-line", "anchor-PLANTED")],
               "checkers": [["/bin/sh", "-c", "exit 0"]], "cwd": ".",
               "must_catch": False, "gap_note": "n/a"}

        r1 = run_scenario(root, good)
        if r1["status"] != "caught" or not r1["restored"]:
            problems.append(f"caught-сценарий: {r1}")
        r2 = run_scenario(root, blind)
        if r2["status"] != "missed":
            problems.append(f"слепой чекер должен быть missed: {r2}")
        r3 = run_scenario(root, loose)
        if r3["status"] != "error":
            problems.append(f"двойной якорь должен быть error: {r3}")
        r4 = run_scenario(root, gap)
        if r4["status"] != "gap":
            problems.append(f"зелёный must_catch=False должен быть gap: {r4}")

        exam_red = run_exam(root, [good, blind, gap], with_kg=False)
        if not exam_red["red"]:
            problems.append("экзамен со слепым must-catch обязан быть красным")
        exam_ok = run_exam(root, [good, gap], with_kg=False)
        if exam_ok["red"] or exam_ok["caught"] != 1 or exam_ok["total"] != 2:
            problems.append(f"чистый экзамен обязан быть зелёным: {exam_ok['red']}")

        # dirty-arm: rewrite the restored target without committing
        target.write_text("uncommitted agent edit\n", encoding="utf-8")
        r5 = run_scenario(root, good)
        if r5["status"] != "dirty":
            problems.append(f"dirty-таргет обязан давать отказ: {r5}")
        if target.read_text(encoding="utf-8") != "uncommitted agent edit\n":
            problems.append("dirty-таргет был изменён экзаменом")

        # fail-closed: незакоммиченная инструментация — отказ до экзамена
        checks_dir = root / "checks"
        checks_dir.mkdir()
        (checks_dir / "gate.py").write_text("x = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "checks/gate.py"], cwd=str(root), check=True)
        subprocess.run(["git", "commit", "-qm", "checks"], cwd=str(root), check=True)
        if not instrumentation_clean(root):
            problems.append("чистая инструментация обязана проходить")
        (checks_dir / "gate.py").write_text("x = 2\n", encoding="utf-8")
        if instrumentation_clean(root):
            problems.append("грязная инструментация обязана давать отказ")
    if problems:
        for p in problems:
            print(f"  WRONG {p}")
        print(f"РАСХОЖДЕНИЙ: {len(problems)}")
        return 1
    print("gate_recall_exam selftest passed")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true",
                       help="перезаписать docs/agent/GATE-RECALL.md по итогам прогона")
    group.add_argument("--selftest", action="store_true",
                       help="логика гонщика на фейках, без реального дерева")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    # Дерево без .git: `target_clean` и `instrumentation_clean` спрашивают git diff, и на копии
    # без репозитория оба отвечают «грязно» — то есть экзамен доложил бы «ТАРГЕТ DIRTY» и «не
    # закоммичено» там, где репозитория просто нет, а прогон дал бы recall 0/N с ложным
    # диагнозом (нашёл sceptic, цикл 1160; исправлено 1162). Нет репозитория — нечего судить.
    if not (ROOT / ".git").exists():
        print("GATE_RECALL_SKIP: дерево без .git — чистота таргета и инструментации здесь не "
              "проверяемы, поэтому экзамен не выдаёт 0/N за провал покрытия")
        return 3
    if not instrumentation_clean(ROOT):
        print("ЭКЗАМЕН КРАСНЫЙ: инструментация не закоммичена")
        print("  (run.sh/PROTOCOL.md/AGENTS.md/checks/core/laws/tools).")
        print("  Закоммитьте текущие правки и повторите: отчёт с грязного")
        print("  дерева нечестен (прецедент 861ea: 8/8 при чужом дрейфе).")
        return 1
    result = run_exam(ROOT)
    print()
    print(f"recall {result['caught']}/{result['total']} = {result['recall']:.2f}")
    if result["red"]:
        print("ЭКЗАМЕН КРАСНЫЙ: покрытие гейта деградировало (см. матрицу выше)")
    else:
        print("экзамен зелёный: must-catch классы пойманы, дерево восстановлено")
    if args.write:
        write_report(ROOT, result)
        print(f"отчёт: {REPORT.relative_to(ROOT)}")
    return 1 if result["red"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
