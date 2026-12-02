#!/usr/bin/env python3
# analyze_dq7n.py — D-Q7n: N1 (валидация DP в малошумной зоне p=0.02-0.075), exploratory: исход-микс и H_eff.
import csv, json, math, sys
from collections import defaultdict

CONF = sys.argv[1] if len(sys.argv) > 1 else 'confirmatory.csv'
PRED = sys.argv[2] if len(sys.argv) > 2 else '/root/exper-work/dq7n/predictions_dq7n.json'
pred = json.load(open(PRED))
cells_pred = {c['id']: c for c in pred['cells']}

rows = list(csv.DictReader(open(CONF)))
print(f"строк: {len(rows)}")
by_id = defaultdict(list)
for r in rows:
    by_id[int(r["seed"]) // 100000].append(r)

report = {'n_rows': len(rows), 'nq1': {}, 'expl': {}}
print()
print("=== NqN1 ГЛАВНЫЙ: валидация DP на малых p (|z|<=3, sigma из замороженного predictions) ===")
fail = 0; measured = 0; not_measured = []
for cid in sorted(cells_pred):
    c = cells_pred[cid]
    rs = by_id.get(cid)
    if not rs:
        print(f"id={cid} (p={c['p']}, cap={c['cap']}): НЕТ строк — NOT-MEASURED")
        not_measured.append(cid); fail += 1
        report['nq1'][cid] = dict(status='NOT-MEASURED')
        continue
    n = len(rs)
    outs = [int(r['outcome']) for r in rs]
    surv = sum(1 for o in outs if o == 0)
    o1 = sum(1 for o in outs if o == 1); o2 = sum(1 for o in outs if o == 2)
    Phat = surv / n
    z = (Phat - c['P_ex']) / c['sigma_cell']
    ok = abs(z) <= 3
    measured += 1
    if not ok: fail += 1
    st = 'PASS' if ok else 'FAIL'
    print(f"id={cid} (p={c['p']:.3f}, cap={c['cap']}): P_hat={Phat:.6f} (surv={surv}/{n}) "
          f"P_ex={c['P_ex']:.8f} sigma={c['sigma_cell']:.7f} z={z:+.2f} {st} | исходы: out1={o1} out2={o2}")
    report['nq1'][cid] = dict(p=c['p'], cap=c['cap'], P_hat=Phat, surv=surv, n=n, z=z, status=st,
                              P_ex=c['P_ex'], sigma=c['sigma_cell'], out1=o1, out2=o2)
verdict = 'PASS' if (fail == 0 and measured == len(cells_pred)) else (
    'PASS-на-измеренных' if fail == 0 and not_measured else 'FAIL')
print(f"NqN1 ВЕРДИКТ: {verdict} (fail={fail}, measured={measured}/{len(cells_pred)}, NOT-MEASURED={len(not_measured)})")
report['nq1_verdict'] = verdict

print()
print("=== EXPLORATORY (не пари): H_eff из cap-пар против спектральных H (2062) ===")
# спектральные H (gb=0.4) из spectral_dq7n.json
spec = json.load(open('/root/exper-work/dq7n/spectral_dq7n.json'))
Hspec = {round(s['p'], 4): s['H'] for s in spec if s['gb'] == 0.4}
def se_lnP(Phat, n):
    if Phat <= 0 or Phat >= 1: return None
    return math.sqrt((1 - Phat) / (Phat * n))
groups = defaultdict(dict)
for cid, c in cells_pred.items():
    groups[c['p']][c['cap']] = (cid, c)
for p in sorted(groups):
    caps = sorted(groups[p])
    for i in range(len(caps) - 1):
        c1, c2 = caps[i], caps[i + 1]
        id1, _ = groups[p][c1]; id2, _ = groups[p][c2]
        P1 = report['nq1'][id1].get('P_hat'); P2 = report['nq1'][id2].get('P_hat')
        n1 = report['nq1'][id1].get('n'); n2 = report['nq1'][id2].get('n')
        if not P1 or not P2 or P1 <= 0 or P2 <= 0:
            print(f"p={p}: cap {c1}->{c2}: P_hat<=0 — пропуск (контингенция)")
            continue
        Heff = (math.log(P1) - math.log(P2)) / (c2 - c1)
        s1 = se_lnP(P1, n1); s2 = se_lnP(P2, n2)
        sH = math.sqrt(s1**2 + s2**2) / (c2 - c1) if (s1 and s2) else None
        Hs = Hspec.get(round(p, 4))
        rel = f" ({100*(Heff/Hs-1):+.0f}% от спектр.)" if Hs else ""
        serr = f" +/-{sH:.1e}" if sH else ""
        print(f"p={p}: cap {c1}->{c2}: H_eff={Heff:.4e}{serr} vs H_spec={Hs:.4e}{rel}" if Hs
              else f"p={p}: cap {c1}->{c2}: H_eff={Heff:.4e}{serr} (нет спектр. точки)")
        report['expl'][f'Heff_p{p}_{c1}_{c2}'] = dict(Heff=Heff, se=sH, H_spec=Hs)

json.dump(report, open('analysis_dq7n.json', 'w'), indent=1)
print()
print("saved -> analysis_dq7n.json")
