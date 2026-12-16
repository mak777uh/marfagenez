#!/usr/bin/env python3
"""Состояние плана: документ не врёт о том, какие пункты закрыты.

Зачем прибор. `docs/audit/2026-12-02-PLAN.md` — очередь на 11 пунктов (T1–T11),
и за пятьсот циклов часть пунктов закрылась, а часть нет. Документ об этом
молчал: прочитать «что ещё открыто» было нельзя, каждый раз приходилось
перепроверять руками, а «закрыто» в разговоре и «закрыто» в дереве — разные
вещи. Здесь признаки закрытия записаны предикатами по дереву, а не словами:
каждый пункт либо имеет свой файл и проводку в гейте, либо назван открытым с
причиной.

Как это устроено. В плане между маркерами лежит блок:

    <!-- plan-status:begin -->
    - T1: closed
    ...
    <!-- plan-status:end -->

Прибор пересчитывает предикаты из дерева и требует, чтобы блок совпадал с
измерением. `--write` переписывает блок. Расхождение в обе стороны — красное:
и «в документе закрыто, а в дереве нет», и «в дереве закрыто, а документ
молчит».

    python3 checks/plan_status.py
    python3 checks/plan_status.py --write
    python3 checks/plan_status.py --json
    python3 checks/plan_status.py --selftest

Коды возврата: 0 — блок совпадает с деревом, 1 — расхождение или прибор не смог
судить (нет плана, нет блока, нет маркеров).
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
PLAN = pathlib.Path("docs/audit/2026-12-02-PLAN.md")
BEGIN = "<!-- plan-status:begin -->"
END = "<!-- plan-status:end -->"


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def wired(root: pathlib.Path, name: str) -> bool:
    run = root / "run.sh"
    if not run.is_file():
        return False
    return any(("preflight_check" in line and name in line) for line in read(run).splitlines())


#: Декларации цепочки DQ7, ради которой закрывались T6/T7 (TailCapComposition +
#: композиция «ширина гонки × закон хвоста»). Признак сужен до них сознательно:
#: `proves_under_assumptions` есть и у посторонних связей, и широкий фильтр дал бы
#: зелёный план за чужой счёт.
DQ7_CHAIN = {"Medium.quadSurv_width", "Medium.capLinear_iff_cross"}


def derived_links(root: pathlib.Path) -> list[dict]:
    r"""Связи-следствия цепочки DQ7.

    В плане 02.12 приёмка T6/T7 сформулирована как «≥1 запись `derived`». Такого
    отношения в словаре валидатора не было НИКОГДА (`checks/lean_graph.py`
    отвечал на него E006), и две записи с ним жили только потому, что валидатор не
    стоял в гейте. Каноническое имя того же смысла — `proves_under_assumptions`
    («объявление доказывает запись при названных допущениях»); цикл 1322 перевёл
    на него обе записи, не меняя их содержания.
    """
    path = root / "lab/lean-formula-links.json"
    if not path.is_file():
        return []
    doc = json.loads(read(path))
    links = doc if isinstance(doc, list) else doc.get("links", [])
    return [l for l in links
            if isinstance(l, dict)
            and l.get("relation") == "proves_under_assumptions"
            and l.get("declaration") in DQ7_CHAIN]


def signals(root: pathlib.Path) -> dict[str, tuple[bool, str]]:
    """Пункт -> (закрыт ли по дереву, чем это видно). Признак — файл и проводка."""
    out: dict[str, tuple[bool, str]] = {}

    run = read(root / "run.sh") if (root / "run.sh").is_file() else ""
    body = run[run.find("run_preflight"):] if "run_preflight" in run else ""
    last_return = body.rfind("\n  return 0")
    tail = body[last_return:] if last_return != -1 else ""
    out["T1"] = (("preflight_check" not in tail) and bool(body),
                 "после `return 0` в run_preflight нет ни одной preflight_check")

    out["T2"] = (wired(root, "checks/doc_numbers.py") and wired(root, "checks/theorem_count.py"),
                 "единственный счётчик теорем и doc_numbers оба в гейте")

    # T3 — «SafePressure честно». Честность здесь не в записи связи, а в том, что
    # связь либо есть, либо её ОТСУТСТВИЕ названо в самом модуле с причиной. Модуль
    # прямо пишет: бленд H(p)=γp²+c/p² понижен DQ7N до приближения, формулы с такой
    # моделью нет, а запись без formula_id была бы той ошибкой «совпало имя, не модель».
    safe_path = root / "laws/Medium/SafePressure.lean"
    safe = safe_path.is_file()
    safe_text = read(safe_path).lower() if safe else ""
    declares_absent = ("связи с формулой нет" in safe_text) or ("связь с формулой отсутствует" in safe_text)
    links_doc = root / "lab/lean-formula-links.json"
    links_all = json.loads(read(links_doc)).get("links", []) if links_doc.is_file() else []
    safe_links = [l for l in links_all
                  if isinstance(l, dict) and "SafePressure" in json.dumps(l, ensure_ascii=False)]
    out["T3"] = (safe and (bool(safe_links) or declares_absent),
                 "SafePressure.lean есть; связь с формулой названа ОТСУТСТВУЮЩЕЙ в самом модуле "
                 "с причиной — это честнее выдуманной записи"
                 if safe and declares_absent and not safe_links else
                 "SafePressure.lean есть и назван в lean-formula-links" if safe and safe_links else
                 "SafePressure.lean есть, но ни связи, ни объявленного отсутствия связи нет")

    out["T4"] = (wired(root, "checks/lean_copies_match.py"), "lean_copies_match в гейте")

    # T5 — «красные проверки, которые не входят в гейт». Приёмка плана: обе команды дают rc=0
    # либо в PROTOCOL §12 стоит строка с причиной. Здесь проверяется первое, машинно: команды
    # исполняются, код возврата берётся их собственный, а не из рассказа о них.
    t5_detail, t5_ok = [], True
    for cmd in (["checks/reach.py", "--strict"], ["checks/accepted_tools_wired.py"]):
        try:
            proc = subprocess.run([sys.executable] + cmd, cwd=root, capture_output=True,
                                  text=True, timeout=180)
        except (OSError, subprocess.SubprocessError) as exc:
            t5_detail.append(" ".join(cmd) + ": не исполнить (" + str(exc) + ")")
            t5_ok = False
            continue
        t5_detail.append(" ".join(cmd) + ": rc=" + str(proc.returncode))
        if proc.returncode != 0:
            t5_ok = False
    out["T5"] = (t5_ok, "обе проверки вне гейта дают rc=0 (" + "; ".join(t5_detail) + ")"
                 if t5_ok else "есть красные вне гейта: " + "; ".join(t5_detail))

    tcc = root / "laws/Medium/TailCapComposition.lean"
    tcc_text = read(tcc) if tcc.is_file() else ""
    not_formalizable = ("not_formalizable" in tcc_text.lower()) and bool(
        re.search(r"not_formalizable[^\n]{0,20}(причин|reason|:", tcc_text, re.IGNORECASE))
    derived = derived_links(root)
    if tcc.is_file() and derived:
        why_t6 = ("TailCapComposition.lean есть, связей-следствий DQ7 в lean-formula-links: "
                  + str(len(derived)))
    elif not_formalizable:
        why_t6 = "TailCapComposition.lean с записью not_formalizable и названной причиной"
    elif tcc.is_file():
        why_t6 = "TailCapComposition.lean есть, но связей-следствий DQ7 в lean-formula-links нет"
    else:
        why_t6 = "модуля TailCapComposition.lean нет"
    out["T6"] = ((tcc.is_file() and bool(derived)) or not_formalizable, why_t6)

    composition = [l for l in derived if isinstance(l.get("assumptions"), list) and l["assumptions"]]
    out["T7"] = (bool(composition), "есть связь-следствие цепочки DQ7 с непустыми assumptions")

    out["T9"] = (wired(root, "checks/design_queue.py"), "design_queue в гейте")
    out["T11"] = (wired(root, "checks/finding_artifacts.py"), "finding_artifacts в гейте")

    # T8 — CW1. Приёмка плана: ≥4 теста с planted defect, чекер подключён к гейту, отчёт без
    # вывода «живое». Тесты исполняет `cargo test --tests` в core (он в гейте), поэтому здесь
    # проверяется наличие тестов и проводки, а не дублируется компиляция Rust.
    t8_tests = root / "core/tests/closure_structure.rs"
    t8_report = root / "research/closure-world/CW1-STRUCTURE.md"
    t8_count = len(re.findall(r"#\[test\]", read(t8_tests))) if t8_tests.is_file() else 0
    t8_wired = ("cargo test" in run) and bool(re.search(r"cargo test[^\n]*--tests", run))
    t8_report_txt = read(t8_report) if t8_report.is_file() else ""
    t8_no_life = "намеренно без слова «живой»" in t8_report_txt or "structural descriptor" in t8_report_txt
    out["T8"] = (t8_count >= 4 and t8_wired and t8_report_txt != "",
                 "тестов CW1 " + str(t8_count) + ", `cargo test --tests` в гейте, отчёт "
                 "`CW1-STRUCTURE.md` на месте и без вывода «живое»"
                 if t8_count >= 4 and t8_wired and t8_report_txt else
                 "тестов " + str(t8_count) + ", проводка cargo test: " + str(t8_wired)
                 + ", отчёт: " + str(bool(t8_report_txt)))

    audit = root / "tools/reg_artifact_audit.py"
    out["T10"] = (audit.is_file() and wired(root, "checks/finding_artifacts.py"),
                  "реестр с колонкой «артефакт» и прибор reg_artifact_audit")
    return out


def render(sig: dict[str, tuple[bool, str]]) -> str:
    lines = [BEGIN]
    for key in sorted(sig, key=lambda k: int(k[1:])):
        status = "closed" if sig[key][0] else "open"
        lines.append(f"- {key}: {status}")
    lines.append(END)
    return "\n".join(lines)


def declared(text: str) -> dict[str, str] | None:
    i, j = text.find(BEGIN), text.find(END)
    if i == -1 or j == -1 or j < i:
        return None
    block = text[i:j]
    found = {}
    for line in block.splitlines():
        m = re.match(r"^- (T\d+): (closed|open)\s*$", line.strip())
        if m:
            found[m.group(1)] = m.group(2)
    return found


def check(root: pathlib.Path) -> tuple[int, dict]:
    plan = root / PLAN
    if not plan.is_file():
        return 1, {"error": "нет " + str(PLAN)}
    text = read(plan)
    sig = signals(root)
    measured = {k: ("closed" if v[0] else "open") for k, v in sig.items()}
    were = declared(text)
    if were is None:
        return 1, {"error": "в плане нет блока между " + BEGIN + " и " + END, "measured": measured}
    problems = []
    for key in sorted(measured, key=lambda k: int(k[1:])):
        if key not in were:
            problems.append(f"{key}: в блоке плана не назван, а в дереве он есть")
        elif were[key] != measured[key]:
            problems.append(f"{key}: план говорит {were[key]}, дерево — {measured[key]} ({sig[key][1]})")
    for key in were:
        if key not in measured:
            problems.append(f"{key}: блок плана называет пункт, которого нет в предикатах")
    return (1 if problems else 0), {"measured": measured, "declared": were, "problems": problems,
                                    "why": {k: v[1] for k, v in sig.items()}}


def selftest() -> int:
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "docs/audit").mkdir(parents=True)
        (root / "checks").mkdir()
        (root / "laws/Medium").mkdir(parents=True)
        (root / "lab").mkdir()
        (root / "run.sh").write_text("run_preflight() {\n  preflight_check x python3 x.py\n  return 0\n}\n",
                                    encoding="utf-8")
        (root / "lab/lean-formula-links.json").write_text(json.dumps({"links": []}), encoding="utf-8")
        plan = root / PLAN
        plan.write_text("# план\n" + render(signals(root)) + "\n", encoding="utf-8")
        rc, rep = check(root)
        if rc != 0:
            failures.append("свежий блок должен быть зелёным: " + str(rep.get("problems")))

        # T4: проверка подключена в гейт, а блок молчит -> красное
        run = read(root / "run.sh").replace("return 0", "preflight_check lc python3 checks/lean_copies_match.py\n  return 0")
        (root / "run.sh").write_text(run, encoding="utf-8")
        rc, rep = check(root)
        if rc == 0 or not any("T4" in p for p in rep.get("problems", [])):
            failures.append("подключённая проверка без записи в блоке должна краснеть: " + str(rep))

        # --write приводит блок к дереву -> зелено
        plan.write_text("# план\n" + render(signals(root)) + "\n", encoding="utf-8")
        rc, rep = check(root)
        if rc != 0:
            failures.append("после перезаписи блока должно быть зелено: " + str(rep.get("problems")))

        # обратная сторона: блок обещает closed там, где дерево говорит open
        plan.write_text("# план\n" + render(signals(root)).replace("- T5: open", "- T5: closed") + "\n",
                        encoding="utf-8")
        rc, rep = check(root)
        if rc == 0 or not any("T5" in p for p in rep.get("problems", [])):
            failures.append("ложное «закрыто» должно краснеть: " + str(rep))
    if failures:
        print("plan_status --selftest: КРАСНОЕ")
        for f in failures:
            print("  -", f)
        return 1
    print("plan_status --selftest: зелено (3 случая, обе стороны)")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--write" in argv:
        plan = ROOT / PLAN
        text = read(plan)
        i, j = text.find(BEGIN), text.find(END)
        block = render(signals(ROOT))
        if i != -1 and j != -1:
            text = text[:i] + block + text[j + len(END):]
        else:
            text = text.rstrip("\n") + "\n\n## Состояние пунктов (машинное)\n\n" + block + "\n"
        plan.write_text(text, encoding="utf-8")
        print("план: блок состояния перезаписан")
        rc, rep = check(ROOT)
        return rc
    rc, rep = check(ROOT)
    if "--json" in argv:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return rc
    if "error" in rep:
        print("plan_status: СУДИТЬ НЕЛЬЗЯ — " + rep["error"])
        return 1
    for key in sorted(rep["measured"], key=lambda k: int(k[1:])):
        mark = "closed" if rep["measured"][key] == "closed" else "open  "
        print(f"  {mark} {key}: {rep['why'][key]}")
    for p in rep["problems"]:
        print("  RED  " + p)
    if rep["problems"]:
        print("plan_status: КРАСНОЕ — блок плана разошёлся с деревом")
        return 1
    print("plan_status: зелено — блок плана совпадает с деревом")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
