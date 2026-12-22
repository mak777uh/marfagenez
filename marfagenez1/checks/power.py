#!/usr/bin/env python3
"""checks/power.py — пороги статистической мощности confirmatory-прогонов (QUEUE Q-142, аудит E1/T6).

Зачем: confirmatory-критерии типа «>=3/5» статистически пусты (one-sided sign-test
P(X>=3 из 5 при p=0.5) = 0.50), а факт «все линии умерли» не означает R0<=1 (при R0=1.05
все 10 линий вымирают с вероятностью 0.374). Прибор печатает точные таблицы порогов и
следит, чтобы НОВЫЕ prereg несли замороженные ДО прогона поля MDE / min_events / seed_rule.

Правила:
  * таблицы считаются только stdlib (math.comb, math.log) — без внешних пакетов,
    воспроизводимо в чистом клоне и на любой машине;
  * --gate красный, если в docs/prereg/ появился НОВЫЙ .md (имени нет в замороженном
    списке GRANDFATHERED) без строки «power-contract: required» и полей MDE:, min_events:,
    seed_rule: — либо без явной строки «power-contract: exempt <причина>»;
  * уже замороженные и отыгранные prereg НЕ трогаются: правка frozen-документа после
    прогона сама нарушает prereg-дисциплину, поэтому они перечислены в GRANDFATHERED;
  * чекер не вызывает системный контроллер версий и не содержит машинных путей
    (machine_agnostic F1–F4).

Использование:
    python3 checks/power.py --tables         # точные таблицы порогов
    python3 checks/power.py --check FILE     # карточка маркеров одного файла (судится как новый)
    python3 checks/power.py --gate           # preflight по docs/prereg/*.md
    python3 checks/power.py --selftest
"""
from __future__ import annotations

import argparse
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PREREG_DIR = "docs/prereg"

SIGN_ROWS = ((3, 5), (4, 5), (5, 5), (7, 8), (8, 8), (8, 9), (9, 10))
RO3_NS = (20, 43, 59, 64, 100, 300)
EXCLUDE_PS = (0.1, 0.05, 0.02, 0.01)
BRANCH_R0 = (1.05, 1.1, 1.2, 1.5, 2.0)
BRANCH_LINES = 10

REQUIRED_MARKER = "power-contract: required"
EXEMPT_RE = re.compile(r"power-contract:\s*exempt\s+\S")
FIELD_RES = (
    ("MDE", re.compile(r"MDE\s*[:=]")),
    ("min_events", re.compile(r"min_events\s*[:=]")),
    ("seed_rule", re.compile(r"seed_rule\s*[:=]")),
)

# Замороженный список prereg, существовавших ДО введения power-contract (цикл 1422).
# Новые файлы в docs/prereg/ обязаны нести маркер и поля (или явный exempt с причиной).
GRANDFATHERED = frozenset((
    "D-Q4.md",
    "D-Q5.md",
    "D-Q6.md",
    "D-Q7.md",
    "D-Q8.md",
    "D-Q9-process-graph.md",
    "D-Q9.md",
    "MATH-TC-CAP-dense-prereg.md",
    "MATH-TC-kappa-frozen.md",
    "PREREG-ADMISSIBLE-001.md",
    "PREREG-AFFORD-001.md",
    "PREREG-AFFORDABLE-001.md",
    "PREREG-ALPHABET-001-rev1.md",
    "PREREG-ALPHABET-001-rev2.md",
    "PREREG-ALPHABET-001-rev3.md",
    "PREREG-ALPHABET-001-rev4.md",
    "PREREG-ALPHABET-001.md",
    "PREREG-ASSEMBLY-KNOCKOUT-001.md",
    "PREREG-BIRTH-001.md",
    "PREREG-CANALIZATION-EDGE.md",
    "PREREG-CASCADE-002-rev2.md",
    "PREREG-CASCADE-002-rev3-addendum.md",
    "PREREG-CASCADE-002-rev3.md",
    "PREREG-CASCADE-002.md",
    "PREREG-CASCADE-Gf-001.md",
    "PREREG-CATALYSIS-DEATH-001.md",
    "PREREG-CATALYSIS-DEFICIT-001.md",
    "PREREG-CATALYSIS-LAMBDA-001.md",
    "PREREG-CATALYSIS-PRICE-001.md",
    "PREREG-CATALYSIS-SIGN-001.md",
    "PREREG-CATALYSIS-TEMPO-001.md",
    "PREREG-CLOSURE-FLOW.md",
    "PREREG-CORE-SHARE.md",
    "PREREG-DAMP-001.md",
    "PREREG-DEATH-AUTOPSY-001.md",
    "PREREG-DECLARE-001.md",
    "PREREG-DEMAND-KNOCKOUT-001.md",
    "PREREG-ENDOGROWTH-001-rev1.md",
    "PREREG-ENDOGROWTH-001-rev2.md",
    "PREREG-ENDOGROWTH-001.md",
    "PREREG-ENERGY-001.md",
    "PREREG-ENERGY-BIRTH-001.md",
    "PREREG-FLOW-BIRTH-001.md",
    "PREREG-HORIZON-001.md",
    "PREREG-INHERIT-PRICE-001.md",
    "PREREG-INTERIOR-001.md",
    "PREREG-INVASION-SIGMA.md",
    "PREREG-LINEAGE-BAND.md",
    "PREREG-LINEAGE-RHO-2.md",
    "PREREG-LINEAGE-RHO.md",
    "PREREG-LIVE-PRICE-001.md",
    "PREREG-MACHINERY-001.md",
    "PREREG-MAINT-001.md",
    "PREREG-MASS-BALANCE.md",
    "PREREG-MULTICHANNEL.md",
    "PREREG-NEEDS-001.md",
    "PREREG-NEEDS-SHAM-001.md",
    "PREREG-NORMALISED-001.md",
    "PREREG-NOVELTY-001-rev1.md",
    "PREREG-NOVELTY-001.md",
    "PREREG-NOVELTY-002-rev1.md",
    "PREREG-NOVELTY-002-rev2.md",
    "PREREG-NOVELTY-002.md",
    "PREREG-NOVELTY-CASCADE-001.md",
    "PREREG-PAUSE-001.md",
    "PREREG-PAYOBLIG-001.md",
    "PREREG-PAYOFF-001.md",
    "PREREG-PAYOFF-PRODUCT-001.md",
    "PREREG-PRICE-001.md",
    "PREREG-PRICE-WINDOW-001.md",
    "PREREG-PROPORTIONAL-001.md",
    "PREREG-RATE-KNOCKOUT-001.md",
    "PREREG-REALDATA-001.md",
    "PREREG-REPRODUCTION-001.md",
    "PREREG-REWIRE-001.md",
    "PREREG-SELFPAY-001-rev1.1.md",
    "PREREG-SELFPAY-001-rev1.2.md",
    "PREREG-SELFPAY-001-rev1.md",
    "PREREG-SELFPAY-001.md",
    "PREREG-SELFPAY-002-rev1.md",
    "PREREG-SELFPAY-002-rev2.md",
    "PREREG-SELFPAY-002.md",
    "PREREG-SELFPAY-003.md",
    "PREREG-SHARED-POOL-001.md",
    "PREREG-SOURCES-001.md",
    "PREREG-SPECIFIC-001.md",
    "PREREG-STRUCTURE-001.md",
    "PREREG-STRUCTURE2-001.md",
    "PREREG-SURPLUS-001.md",
    "PREREG-THROUGHPUT-001.md",
    "PREREG-WORK-BIRTH-001.md",
    "PREREG-band-derivation.md",
    "PREREG-boundary-threshold.md",
    "PREREG-costly-integrity.md",
    "PREREG-cw-heldout.md",
    "PREREG-cw5-heldout.md",
    "PREREG-external-rebuild.md",
    "PREREG-flow-5-3.md",
    "PREREG-history-heldout.md",
    "PREREG-history-pulse.md",
    "PREREG-knockout-parts.md",
    "PREREG-loop-uptake-integrity.md",
    "PREREG-machinery-heldout.md",
    "PREREG-machinery-threshold.md",
    "PREREG-participation.md",
    "PREREG-production-coupling.md",
    "PREREG-restore-window.md",
    "PREREG-two-quantities.md",
    "README.md",
))


def sign_p(k: int, n: int) -> float:
    """One-sided P(X >= k) для Bin(n, 0.5) — точное значение."""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n


def ro3_upper(n: int) -> float:
    """Точная Clopper–Pearson верхняя граница 95% при 0 событий в n испытаниях."""
    return 1.0 - 0.05 ** (1.0 / n)


def exclude_n(p: float) -> int:
    """Минимальное n, при котором 0 событий исключает rate >= p на уровне 95%."""
    return math.ceil(math.log(0.05) / math.log(1.0 - p))


def extinction_q(r0: float, iters: int = 100000, tol: float = 1e-15) -> float:
    """Вероятность вымирания линии ветвящегося процесса с потомством Poisson(r0):
    q — неподвижная точка q = exp(r0*(q-1))."""
    q = 0.5
    for _ in range(iters):
        nq = math.exp(r0 * (q - 1.0))
        if nq == q or abs(nq - q) < tol:
            return nq
        q = nq
    return q


def card(text: str) -> dict:
    """Маркеры power-contract в тексте файла."""
    fields = {name: bool(rx.search(text)) for name, rx in FIELD_RES}
    return {
        "required": REQUIRED_MARKER in text,
        "exempt": bool(EXEMPT_RE.search(text)),
        "fields": fields,
    }


def judge_text(name: str, text: str, grandfathered) -> list:
    """Ошибки по одному файлу; пустой список — зелёный."""
    if name in grandfathered:
        return []
    c = card(text)
    if c["exempt"] and not c["required"]:
        return []
    errs = []
    if not c["required"]:
        errs.append(
            "%s: нет маркера «%s» (или «power-contract: exempt <причина>»)" % (name, REQUIRED_MARKER)
        )
    else:
        missing = [k for k, ok in c["fields"].items() if not ok]
        if missing:
            errs.append("%s: power-contract required, но нет полей: %s" % (name, ", ".join(missing)))
    return errs


def gate(root: pathlib.Path = ROOT, grandfathered=GRANDFATHERED):
    """--gate: скан docs/prereg/*.md. Возврат (ошибки, всего файлов, новых зелёных)."""
    d = root / PREREG_DIR
    files = sorted(d.glob("*.md")) if d.is_dir() else []
    errs = []
    fresh = 0
    for p in files:
        before = len(errs)
        errs.extend(judge_text(p.name, p.read_text(encoding="utf-8", errors="replace"), grandfathered))
        if p.name not in grandfathered and len(errs) == before:
            fresh += 1
    return errs, len(files), fresh


def print_tables() -> None:
    print("Sign-test one-sided P(X>=k | Bin(n,0.5)) — порог значимости 0.05:")
    for k, n in SIGN_ROWS:
        p = sign_p(k, n)
        mark = "ЗНАЧИМО" if p < 0.05 else "нет"
        print("  %d/%d: p=%.6f  %s" % (k, n, p, mark))
    print("Rule of three: 0 событий в n испытаниях, точная 95% upper = 1-0.05^(1/n):")
    for n in RO3_NS:
        print("  n=%d: upper=%.4f" % (n, ro3_upper(n)))
    print("Сколько испытаний нужно, чтобы 0 событий исключил rate>=p (95%):")
    for p in EXCLUDE_PS:
        print("  p=%.2f: n>=%d" % (p, exclude_n(p)))
    print("Ветвление (потомство Poisson): q — P вымирания линии; P(all %d die)=q^%d:" % (BRANCH_LINES, BRANCH_LINES))
    for r0 in BRANCH_R0:
        q = extinction_q(r0)
        print("  R0=%.2f: q=%.4f  P(all %d die)=%.4f" % (r0, q, BRANCH_LINES, q ** BRANCH_LINES))
    print("Вывод: «все линии умерли» НЕ означает R0<=1; null по выживанию требует branching-модели.")


def selftest() -> int:
    fails = []
    if abs(sign_p(5, 5) - 0.03125) > 1e-12:
        fails.append("sign 5/5")
    if abs(sign_p(4, 5) - 0.1875) > 1e-12:
        fails.append("sign 4/5")
    if abs(sign_p(3, 5) - 0.5) > 1e-12:
        fails.append("sign 3/5")
    if exclude_n(0.05) != 59:
        fails.append("exclude 0.05")
    if exclude_n(0.01) != 299:
        fails.append("exclude 0.01")
    if exclude_n(0.1) != 29:
        fails.append("exclude 0.1")
    if exclude_n(0.02) != 149:
        fails.append("exclude 0.02")
    if abs(ro3_upper(20) - 0.1392) > 1e-3:
        fails.append("ro3 20")
    if abs(ro3_upper(59) - 0.0495) > 1e-3:
        fails.append("ro3 59")
    if abs(ro3_upper(300) - 0.0099) > 1e-3:
        fails.append("ro3 300")
    q105 = extinction_q(1.05)
    if abs(q105 - 0.906) > 1e-3:
        fails.append("q 1.05")
    if abs(q105 ** 10 - 0.374) > 1e-2:
        fails.append("q^10 1.05")
    if abs(extinction_q(1.1) - 0.824) > 1e-3:
        fails.append("q 1.1")
    if abs(extinction_q(1.2) - 0.686) > 1e-3:
        fails.append("q 1.2")
    if abs(extinction_q(1.5) - 0.417) > 1e-3:
        fails.append("q 1.5")
    if abs(extinction_q(2.0) - 0.203) > 1e-3:
        fails.append("q 2.0")
    good = "power-contract: required\nMDE: x\nmin_events: 59\nseed_rule: y\n"
    if judge_text("NEW.md", good, GRANDFATHERED):
        fails.append("good_red")
    bad = "power-contract: required\nMDE: x\nmin_events: 59\n"
    errs = judge_text("NEW.md", bad, GRANDFATHERED)
    if not errs or "seed_rule" not in errs[0]:
        fails.append("missing_field_not_caught")
    if judge_text("NEW.md", "power-contract: exempt это не confirmatory\n", GRANDFATHERED):
        fails.append("exempt_red")
    if not judge_text("NEW.md", "просто текст\n", GRANDFATHERED):
        fails.append("no_marker_not_caught")
    if judge_text("PREREG-CASCADE-002-rev3.md", "просто текст\n", GRANDFATHERED):
        fails.append("grandfathered_red")
    errs, total, fresh = gate()
    if errs:
        fails.append("live_gate_red: %s" % errs[:3])
    if fails:
        for f in fails:
            print("FAIL", f)
        print("POWER_SELFTEST: %d failures" % len(fails))
        return 1
    print("POWER_SELFTEST: all cases pass (tables + judge + live gate: %d files, %d fresh green)" % (total, fresh))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--check", metavar="FILE")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.tables:
        print_tables()
        return 0
    if args.check:
        p = pathlib.Path(args.check)
        text = p.read_text(encoding="utf-8", errors="replace")
        c = card(text)
        print("Файл: %s" % p)
        print("  grandfathered: %s" % ("да" if p.name in GRANDFATHERED else "нет"))
        print("  power-contract required: %s" % c["required"])
        print("  exempt: %s" % c["exempt"])
        for name, ok in c["fields"].items():
            print("  поле %s: %s" % (name, "есть" if ok else "НЕТ"))
        errs = judge_text(p.name, text, frozenset())
        if errs:
            for e in errs:
                print("  ОШИБКА: %s" % e)
            return 1
        print("  вердикт: зелёный (как новый prereg)")
        return 0
    if args.gate:
        errs, total, fresh = gate()
        if errs:
            for e in errs:
                print("POWER_CONTRACT_RED:", e)
            return 1
        print("POWER_CONTRACT: %d prereg-файлов, %d новых с контрактом — зелёно" % (total, fresh))
        return 0
    if args.selftest:
        return selftest()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
