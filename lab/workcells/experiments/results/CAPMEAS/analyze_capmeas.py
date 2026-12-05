#!/usr/bin/env python3
# analyze_capmeas.py — T6/CAPMEAS: does the quadratic tail law scale with CAP, measured
# on a COMMON pressure window from simulated data (not from the theoretical curve)?
# Implements the frozen plan in prereg-capmeas.json; criterion fixed before the run.
import csv, json, math, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
RAW = sys.argv[1] if len(sys.argv) > 1 else None
PREREG = HERE / "prereg-capmeas.json"
pre = json.loads(PREREG.read_text(encoding="utf-8"))

rows = list(csv.DictReader(open(RAW)))
cells = {}
for r in rows:
    key = (int(r["cap"]), float(r["p"]))
    cells.setdefault(key, []).append(int(r["outcome"]))

def phat(cap, p):
    o = cells[(cap, p)]
    n = len(o)
    surv = sum(1 for x in o if x == 0)
    return surv / n, surv, n

def se_logP(P, n):
    return math.sqrt((1.0 - P) / (n * P))

print("=== cells measured (survivors / n) ===")
caps = sorted({k[0] for k in cells})
ps = sorted({k[1] for k in cells})
meas = {}
for cap in caps:
    for p in ps:
        P, s, n = phat(cap, p)
        meas[(cap, p)] = dict(P_hat=P, surv=s, n=n, SE_logP=se_logP(P, n))
        print("  CAP=%-4d p=%.3f  surv=%-7d n=%-7d  P_hat=%.6f  SE(logP)=%.6f" % (cap, p, s, n, P, se_logP(P, n)))

pred = pre["primary_endpoint"]["frozen_prediction"]
print()
print("=== PRIMARY: D(CAP) = lnP(0.120) - lnP(0.100); claim D(CAP)/CAP constant ===")
results = {}
failed = []
for cap in caps:
    D = math.log(meas[(cap, 0.120)]["P_hat"]) - math.log(meas[(cap, 0.100)]["P_hat"])
    seD = math.sqrt(meas[(cap, 0.120)]["SE_logP"] ** 2 + meas[(cap, 0.100)]["SE_logP"] ** 2)
    dp = pred[str(cap)]
    z = (D - dp) / seD
    ok = abs(z) <= 3.0
    if not ok:
        failed.append(cap)
    results[str(cap)] = dict(D_hat=D, D_pred=dp, SE_D=seD, z=z, holds=ok,
                             D_over_CAP=D / cap, rel_err=(D - dp) / dp)
    print("  CAP=%-4d D_hat=%+.6f  D_pred=%+.6f  diff=%+.6f  SE=%.6f  z=%+.2f  D/CAP=%+.8f  %s"
          % (cap, D, dp, D - dp, seD, z, D / cap, "holds" if ok else "FAILS"))

if failed:
    verdict = "LAW_REFUTED_ALONG_CAP"
else:
    verdict = "LAW_HOLDS_WITHIN_POWER"
print()
print("VERDICT:", verdict, "| failed caps:", failed)
print("  frozen criterion |z|<=3, criterion_changed_after_count =",
      pre.get("criterion_changed_after_count"))

# D/CAP spread on its own (the proportionality statement)
vals = [results[str(c)]["D_over_CAP"] for c in caps]
spread = (max(vals) - min(vals)) / abs(sum(vals) / len(vals))
print("  D/CAP across caps: min=%+.8f max=%+.8f spread=%.4f%%" % (min(vals), max(vals), spread * 100))

print()
print("=== SECONDARY (declared EXPECTED_NOT_MEASURABLE): isolate C ===")
# quadratic fit lnP = A - B p - C p^2 on the common window, unweighted for transparency
def fitC(cap):
    xs = [p for p in ps]
    ys = [math.log(meas[(cap, p)]["P_hat"]) for p in xs]
    # normal equations
    S = [[sum(x ** (r + c) for x in xs) for c in range(3)] for r in range(3)]
    rhs = [sum(ys[i] * (xs[i] ** r) * (-1) ** (1 if r else 0) for i in range(len(xs))) for r in range(3)]
    # solve for (A,B,C) with model y = A - B p - C p^2 -> use augmented
    import itertools
    A = [[S[0][0], -S[0][1], -S[0][2]], [S[1][0], -S[1][1], -S[1][2]], [S[2][0], -S[2][1], -S[2][2]]]
    b = [sum(ys), sum(ys[i] * xs[i] for i in range(len(xs))), sum(ys[i] * xs[i] ** 2 for i in range(len(xs)))]
    a_, b_, c_ = A[0]; d_, e_, f_ = A[1]; g_, h_, i_ = A[2]
    det = a_ * (e_ * i_ - f_ * h_) - b_ * (d_ * i_ - f_ * g_) + c_ * (d_ * h_ - e_ * g_)
    def det3(colm):
        M = [row[:] for row in A]
        for r in range(3):
            M[r][colm] = b[r]
        a2, b2, c2 = M[0]; d2, e2, f2 = M[1]; g2, h2, i2 = M[2]
        return a2 * (e2 * i2 - f2 * h2) - b2 * (d2 * i2 - f2 * g2) + c2 * (d2 * h2 - e2 * g2)
    return det3(0) / det, det3(1) / det, det3(2) / det

for cap in caps:
    A, B, C = fitC(cap)
    seC = pre["power_computed_before_run"]["C_isolation_SE"]["cap%d" % cap]["SE_C"]
    print("  CAP=%-4d A=%+.5f B=%8.4f C=%9.2f  +-%.1f  (SE(C)/C=%.0f%%)  C/CAP=%.4f  B/CAP=%.6f"
          % (cap, A, B, C, seC, 100 * seC / abs(C) if C else float("inf"), C / cap, B / cap))

out = dict(id="EXP-CAPMEAS-F1", prereg_sha256=__import__("hashlib").sha256(PREREG.read_bytes()).hexdigest(),
           raw_sha256=__import__("hashlib").sha256(open(RAW, "rb").read()).hexdigest(),
           raw_rows=len(rows), cells=len(cells), measured={("%d_%.3f" % k): v for k, v in meas.items()},
           primary=results, verdict=verdict, failed_caps=failed,
           d_over_cap_spread=spread, criterion_changed_after_count=pre.get("criterion_changed_after_count"))
(HERE / "analysis_capmeas.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print()
print("saved -> analysis_capmeas.json")
sys.exit(0 if not failed else 1)
