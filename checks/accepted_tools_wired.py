"""checks/accepted_tools_wired.py — принятый инструмент обязан быть подключён.

Аудит B `5.3 и отчёт «deep-research (3)»: инструмент считается принятым, только
если он вызывается из `run.sh`. Правило P-009: инструмент без вызова равен
отсутствию.

T5 (план 2026-12-02). Проверка была красной и невидимой: она стояла только в
секции `run.sh accepted`, а та не входит ни в `all`, ни в `preflight`. Кроме
того, у неё было два дефекта, из-за которых её вердикт читался неверно:

  1. исключения (`docs/WIRING-EXEMPTIONS.json`) не работали вовсе: ключи в
     файле — голые имена (`formula_audit.py`), а сверялись они с путями
     (`tools/formula_audit.py`), и совпасть не могли. Список решений
     существовал, но не значил ничего;
  2. упоминание в КОММЕНТАРИИ `run.sh` считалось вызовом, потому что путь
     искался по всему тексту файла. Комментарий — не вызов.

Теперь у проверки три состояния вместо двух, и они названы числом каждое:

    подключён (настоящий вызов)   — строка без `--selftest`;
    подключён только `--selftest` — так проверяется сам инструмент, а не
                                    то, ради чего он написан;
    исключён решением             — запись в `docs/WIRING-EXEMPTIONS.json`
                                    обязана нести причину и владельца.

Формально принимается и `--selftest` (так уже подключены
`trusted_reproducibility` и `translation_notes_lint`), но два числа печатаются
раздельно: иначе «12 подключено» скрывает, что у одиннадцати из них нет
настоящего вердикта.

    python3 checks/accepted_tools_wired.py            # check
    python3 checks/accepted_tools_wired.py --selftest
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "run.sh"
EXEMPT = ROOT / "docs" / "WIRING-EXEMPTIONS.json"

TOOL_RE = re.compile(r"tools/[A-Za-z0-9_]+\.py")
SELFTEST_RE = re.compile(r"--selftest\b")

#: Причина короче этого — не причина, а отговорка («не нужно»).
MIN_REASON = 20


def recent_tools(n: int = 40) -> list[str]:
    """Инструменты, принятые в последних коммитах. Список читается из git, чтобы не устаревать руками."""
    try:
        out = subprocess.run(
            ["git", "log", "--name-only", "--format=", f"-{n}"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        ).stdout
    except Exception:
        return []
    return sorted({
        line for line in out.splitlines()
        if line.startswith("tools/") and line.endswith(".py")
    })


def mentions(run_text: str) -> dict[str, list[str]]:
    """`tools/x.py` -> список форм, в которых он упомянут в КОДЕ `run.sh`.

    Комментарий не считается: `# см. tools/x.py` не запускает ничего.
    """
    out: dict[str, list[str]] = {}
    for line in run_text.splitlines():
        code = line.split("#", 1)[0]
        if not code.strip():
            continue
        for rel in TOOL_RE.findall(code):
            out.setdefault(rel, []).append(
                "selftest" if SELFTEST_RE.search(code) else "call"
            )
    return out


def exemptions() -> tuple[dict[str, str], dict[str, str]]:
    """(причины, владельцы), нормализованные до голых имён."""
    reasons: dict[str, str] = {}
    owners: dict[str, str] = {}
    if not EXEMPT.exists():
        return reasons, owners
    raw = json.loads(EXEMPT.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return reasons, owners
    for key, value in raw.items():
        if key.startswith("_"):
            continue
        reasons[pathlib.PurePosixPath(key).name] = value if isinstance(value, str) else ""
    for key, value in (raw.get("_owners") or {}).items():
        owners[pathlib.PurePosixPath(key).name] = value if isinstance(value, str) else ""
    return reasons, owners


def classify(run_text: str, tools: list[str], reasons: dict[str, str],
             owners: dict[str, str]) -> dict[str, list[str]]:
    used = mentions(run_text)
    out = {"real": [], "selftest": [], "exempt": [], "missing": []}
    for rel in tools:
        bare = pathlib.PurePosixPath(rel).name
        forms = used.get(rel, [])
        if "call" in forms:
            out["real"].append(rel)
        elif "selftest" in forms:
            out["selftest"].append(rel)
        elif bare in reasons:
            out["exempt"].append(rel)
        else:
            out["missing"].append(rel)
    return out


def problems(run_text: str, tools: list[str], reasons: dict[str, str],
             owners: dict[str, str]) -> list[str]:
    bad: list[str] = []
    kind = classify(run_text, tools, reasons, owners)
    for rel in kind["missing"]:
        bad.append("принят, но не подключён: " + rel)
    for bare, reason in reasons.items():
        where = "docs/WIRING-EXEMPTIONS.json:" + bare
        if len(reason.strip()) < MIN_REASON:
            bad.append("исключение без причины (или причина короче %d символов): %s" % (MIN_REASON, where))
        if not owners.get(bare, "").strip():
            bad.append("исключение без владельца: " + where)
    return bad


def selftest() -> int:
    """Четыре состояния и оба дефекта списка исключений — на подложных данных."""
    tools = ["tools/wired.py", "tools/selftest_only.py", "tools/exempted.py",
             "tools/orphan.py"]
    reasons = {"exempted.py": "причина достаточной длины, чтобы считаться причиной"}
    owners = {"exempted.py": "main"}
    run = "\n".join([
        "  python3 tools/wired.py --check || rc=1",
        "  python3 tools/selftest_only.py --selftest >/dev/null",
        "  # python3 tools/orphan.py — упоминание в комментарии, не вызов",
    ])
    expected = {
        "real": ["tools/wired.py"],
        "selftest": ["tools/selftest_only.py"],
        "exempt": ["tools/exempted.py"],
        "missing": ["tools/orphan.py"],
    }

    bad = 0

    def check(name: str, ok: bool, detail: str = "") -> int:
        print("  " + ("ok   " if ok else "FAIL ") + name + (("  " + detail) if not ok else ""))
        return 0 if ok else 1

    got = classify(run, tools, reasons, owners)
    bad += check("комментарий не считается вызовом, три состояния различимы",
                 got == expected, str(got))

    bad += check("чистые данные -> проблем нет",
                 problems(run, tools[:-1], reasons, owners) == [],
                 str(problems(run, tools[:-1], reasons, owners)))

    # planted defect 1: принятый инструмент нигде не вызван
    bad += check("инструмент вне гейта -> красное",
                 any("не подключён: tools/orphan.py" in p
                     for p in problems(run.replace("# python3 tools/orphan.py", ""),
                                       tools, reasons, owners)))

    # planted defect 2: исключение без причины
    bad += check("исключение без причины -> красное",
                 any("без причины" in p
                     for p in problems(run, tools, {"exempted.py": ""}, owners)))

    # planted defect 3: исключение без владельца
    bad += check("исключение без владельца -> красное",
                 any("без владельца" in p
                     for p in problems(run, tools, reasons, {})))

    # planted defect 4: вызов убрали, а имя оставили в комментарии
    bad += check("вызов заменён комментарием -> красное",
                 any("не подключён: tools/wired.py" in p
                     for p in problems(run.replace("python3 tools/wired.py --check",
                                                   "# python3 tools/wired.py --check"),
                                       tools, reasons, owners)))

    print("selftest: " + ("OK" if bad == 0 else "FAIL"))
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if not RUN.exists():
        print("  WRONG run.sh отсутствует")
        return 1
    reasons, owners = exemptions()
    tools = recent_tools()
    kind = classify(RUN.read_text(encoding="utf-8"), tools, reasons, owners)
    print("принятых инструментов (git, последние коммиты): %d" % len(tools))
    print("  подключено настоящим вызовом: %d" % len(kind["real"]))
    print("  подключено только --selftest: %d" % len(kind["selftest"]))
    print("  исключено решением (причина + владелец): %d" % len(kind["exempt"]))
    for rel in kind["exempt"]:
        bare = pathlib.PurePosixPath(rel).name
        print("     %s — владелец: %s" % (rel, owners.get(bare, "не назван")))
    bad = problems(RUN.read_text(encoding="utf-8"), tools, reasons, owners)
    for p in bad:
        print("  WRONG " + p)
    if bad:
        print("РАСХОЖДЕНИЙ: " + str(len(bad)))
        return 1
    print("РАСХОЖДЕНИЙ: 0 — каждый принятый инструмент либо подключён, либо исключён с причиной")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
