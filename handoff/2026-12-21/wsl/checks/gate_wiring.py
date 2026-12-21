"""checks/gate_wiring.py — гейт не должен зеленеть от удалённого чекера (fail-closed).

Аудит 01.12 §5.2: восемь lane в run.sh имеют вид
§if [ ! -f checks/X ]; then echo SKIP; return 0§ — удаление файла чекера делает
гейт зелёным. Это противоречит INV-03 и fail-closed политике.

§5.3: новые защиты (sorry_code, statement_lint, finding_lint, map_coverage_fresh,
inbox_gate, policy_check, audit_append_only, units_typed) вызываются только из
on-demand lane и не входят ни в §all§, ни в §preflight§.

Чекер читает §run.sh§ как данные: (1) нет fail-open SKIP на §checks/*.py§ и
§tools/*.py§, (2) каждый судящий чекер либо в §all§/§preflight§, либо объявлен
в §docs/WIRING-EXEMPTIONS.json§ с причиной.

    python3 checks/gate_wiring.py            # check
    python3 checks/gate_wiring.py --selftest
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "run.sh"
EXEMPT = ROOT / "docs" / "WIRING-EXEMPTIONS.json"

JUDGING = (
    "sorry_code", "statement_lint", "finding_lint", "map_coverage_fresh",
    "inbox_gate", "policy_check", "audit_append_only", "units_typed",
    # Q-149/C7 (review §2 approved): section name as it appears in gate_start
    # lines — NOT the checker basename "lean_graph": docs/WIRING-EXEMPTIONS.json
    # has a vestigial "lean_graph.py" key (for tools/lean_graph.py, M-TOOL-02)
    # that _norm() collapses to "lean_graph", which would make this ratchet
    # inert. Executable via the two preflight_check lines in run.sh (review §9).
    "leangraph",
)

FAIL_OPEN = re.compile(
    r'if\s+\[\s*!\s*-f\s+((?:checks|tools)/[A-Za-z0-9_./-]+)\s*\];\s*then\s*\n?\s*echo\s+"?\s*SKIP',
    re.MULTILINE,
)
CALL = re.compile(
    r"^\s*(?:preflight_check\s+\S+\s+)?(?:python3\s+)?((?:checks|tools)/[A-Za-z0-9_]+\.py)",
    re.MULTILINE,
)


def _norm(name: str) -> str:
    base = name.rsplit("/", 1)[-1]
    return base[:-3] if base.endswith(".py") else base


def fail_open_paths(text: str) -> list[str]:
    return sorted(set(FAIL_OPEN.findall(text)))


def called_checks(text: str) -> set[str]:
    return {_norm(n) for n in CALL.findall(text)}


def in_all_or_preflight(text: str) -> set[str]:
    out: set[str] = set()
    pre = text.find("run_preflight()")
    if pre >= 0:
        end = text.find("\n}", pre)
        out |= called_checks(text[pre:end if end > 0 else len(text)])
    for m in re.finditer(r"gate_start\s+([^\n]+)", text):
        out |= set(re.findall(r"[a-z_]+", m.group(1)))
    return out


def check(path: pathlib.Path | None = None) -> list[str]:
    text = (path or RUN).read_text(encoding="utf-8")
    bad = []
    for rel in fail_open_paths(text):
        bad.append("fail-open SKIP на " + rel + ": удаление чекера позеленит гейт")
    wired = in_all_or_preflight(text)
    exempt: set[str] = set()
    if EXEMPT.exists():
        raw = json.loads(EXEMPT.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            exempt = {_norm(k) for k in raw if not k.startswith("_")}
        elif isinstance(raw, list):
            for e in raw:
                k = e.get("check", "") if isinstance(e, dict) else str(e)
                exempt.add(_norm(k))
    for name in JUDGING:
        if name in wired or name in exempt:
            continue
        bad.append("судящий чекер не в all/preflight и не в исключениях: " + name)
    return bad


def selftest() -> int:
    import tempfile
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "run.sh"
        clean = (
            "run_preflight() {\n"
            "  preflight_check sorry_code python3 checks/sorry_code.py\n"
            "  preflight_check statement_lint python3 checks/statement_lint.py\n"
            "  preflight_check finding_lint python3 checks/finding_lint.py\n"
            "  preflight_check map_coverage_fresh python3 checks/map_coverage_fresh.py\n"
            "  preflight_check inbox_gate python3 tools/inbox_gate.py\n"
            "  preflight_check policy_check python3 tools/policy_check.py\n"
            "  preflight_check audit_append_only python3 checks/audit_append_only.py\n"
            "  preflight_check units_typed python3 checks/units_typed.py\n"
            "}\n"
            # Q-149/C7: JUDGING now includes the section name "leangraph"; the
            # clean fixture wires it the way the real run.sh does -- as a
            # gate_start section word (in_all_or_preflight collects those words).
            "gate_start test lean leangraph\n"
        )
        p.write_text(clean, encoding="utf-8")
        got = check(p)
        ok = not got
        bad += 0 if ok else 1
        print("  " + ("OK  " if ok else "FAIL") + " clean tree -> " + str(len(got)) + " problems")
        p.write_text(clean + '  if [ ! -f checks/sorry_code.py ]; then\n    echo "SKIP"\n  fi\n', encoding="utf-8")
        got2 = check(p)
        ok2 = any("fail-open" in g for g in got2)
        bad += 0 if ok2 else 1
        print("  " + ("OK  " if ok2 else "FAIL") + " planted fail-open -> flagged")
        p.write_text("run_preflight() {\n  preflight_check doc_numbers python3 checks/doc_numbers.py\n}\n", encoding="utf-8")
        got3 = check(p)
        ok3 = any("не в all/preflight" in g for g in got3)
        bad += 0 if ok3 else 1
        print("  " + ("OK  " if ok3 else "FAIL") + " unwired judging check -> flagged")
        # Q-149/C7 specific planted case: remove ONLY the leangraph section
        # word; the ratchet must flag exactly leangraph (one problem).
        p.write_text(clean.replace("gate_start test lean leangraph\n", "gate_start test lean\n"), encoding="utf-8")
        got4 = check(p)
        ok4 = len(got4) == 1 and "leangraph" in got4[0]
        bad += 0 if ok4 else 1
        print("  " + ("OK  " if ok4 else "FAIL") + " planted leangraph removal -> flagged exactly leangraph")
    print("selftest: " + ("OK" if bad == 0 else "FAIL"))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    problems = check()
    for p in problems:
        print("  WRONG " + p)
    if problems:
        print("РАСХОЖДЕНИЙ: " + str(len(problems)))
        raise SystemExit(1)
    print("гейт: fail-open SKIP нет, судящие чекеры подключены")
