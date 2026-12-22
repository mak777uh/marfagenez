#!/usr/bin/env python3
# analyze_dq7m.py — D-Q7m: MqQ1 (валидация DP на CAP 200/800), MqQ2 (скейлинг на измерениях),
# MqQ3 (вычисления: κ̂, B/C-скейлинг). Читает confirmatory.csv + predictions_dq7m.json.
import csv, json, math, sys

CONF = sys.argv[1] if len(sys.argv) > 1 else 'confirmatory.csv'
PRED = sys.argv[2] if len(sys.argv) > 2 else '/root/exper-work/dq7m/predictions_dq7m.json'
pred = json.load(open(PRED))

rows = list(csv.DictReader(open(CONF)))
print(f"строк: {len(rows)}")

# ячейки: (p, cap) -> строки
cells = {}
for r in rows:
    key = (float(r['p']), int(r['cap']))
    cells.setdefault(key, []).append(int(r['outcome']))

report = {'mq1': {}, 'mq2': {}, 'mq3': {}}
print()
print("=== MqQ1 ГЛАВНЫЙ: валидация DP на горизонтах 200/800 ===")
mq1_fail = 0; mq1_measured = 0; not_measured = []
for key, c in sorted(pred['cells'].items()):
    p, cap = c['p'], c['cap']
    outs = cells.get((p, cap))
    if outs is None:
        print(f"{key}: НЕТ строк — NOT-MEASURED (инструментальная ошибка)")
        not_measured.append(key); mq1_fail += 1
        report['mq1'][key] = dict(status='NOT-MEASURED')
        continue
    n = len(outs); surv = sum(1 for o in outs if o == 0)
    Phat = surv / n
    z = (Phat - c['P_ex']) / c['sigma_cell']
    ok = abs(z) <= 3
    mq1_measured += 1
    if not ok: mq1_fail += 1
    status = 'PASS' if ok else 'FAIL'
    print(f"{key}: P_hat={Phat:.6f} (surv={surv}/{n}) P_ex={c['P_ex']:.8f} "
          f"sigma={c['sigma_cell']:.7f} z={z:+.2f} {status}")
    report['mq1'][key] = dict(P_hat=Phat, surv=surv, n=n, z=z, status=status,
                             P_ex=c['P_ex'], sigma=c['sigma_cell'])
mq1_verdict = 'PASS' if (mq1_fail == 0 and mq1_measured == len(pred['cells'])) else (
    'PASS-на-измеренных' if mq1_fail == 0 and not_measured else 'FAIL')
print(f"MqQ1 ВЕРДИКТ: {mq1_verdict} (fail={mq1_fail}, measured={mq1_measured}, NOT-MEASURED={len(not_measured)})")
report['mq1_verdict'] = mq1_verdict

print()
print("=== MqQ2: скейлинг на измерениях (D_hat vs D_th) ===")
mq2_fail = 0
for name, sp in sorted(pred['scale_pairs'].items()):
    p, cap = sp['p'], sp['cap_new']
    outs = cells.get((p, cap))
    if outs is None:
        print(f"{name}: ячейка NOT-MEASURED — пари не вычисляется")
        mq2_fail += 1; report['mq2'][name] = dict(status='NOT-MEASURED')
        continue
    Phat_new = sum(1 for o in outs if o == 0) / len(outs)
    if Phat_new <= 0:
        print(f"{name}: P_hat=0 в новой ячейке — пари не вычисляется (контингенция)")
        mq2_fail += 1; report['mq2'][name] = dict(status='VOID-PHAT0')
        continue
    D_hat = math.log(Phat_new) - math.log(sp['P_hat_anchor'])
    zD = (D_hat - sp['D_th']) / sp['sigma_D']
    ok = abs(zD) <= 3
    if not ok: mq2_fail += 1
    status = 'PASS' if ok else 'FAIL'
    print(f"{name}: P_hat_new={Phat_new:.6f} якорь={sp['P_hat_anchor']:.6f} (n={sp['n_anchor']}, {sp['anchor_source']}) "
          f"D_hat={D_hat:+.4f} D_th={sp['D_th']:+.4f} sigma_D={sp['sigma_D']:.4f} z={zD:+.2f} {status}")
    report['mq2'][name] = dict(P_hat_new=Phat_new, D_hat=D_hat, z=zD, status=status)
mq2_verdict = 'PASS' if mq2_fail == 0 else 'FAIL'
print(f"MqQ2 ВЕРДИКТ: {mq2_verdict} (fail={mq2_fail}/5)")
report['mq2_verdict'] = mq2_verdict

print()
print("=== MqQ3 (вычисления, не пари) ===")
# (б) каппа-шляпы по соседним CAP800-парам против каппа = B8 + 2*C8*p
B8, C8 = pred['law_fits']['cap800']['B'], pred['law_fits']['cap800']['C']
print(f"закон CAP800: B={B8:.6f} C={C8:.6f}")
caps800 = sorted([c['p'] for c in pred['cells'].values() if c['cap'] == 800])
for i in range(len(caps800)-1):
    p1, p2 = caps800[i], caps800[i+1]
    o1, o2 = cells.get((p1, 800)), cells.get((p2, 800))
    if not o1 or not o2: continue
    P1 = sum(1 for o in o1 if o == 0)/len(o1); P2 = sum(1 for o in o2 if o == 0)/len(o2)
    if P1 <= 0 or P2 <= 0: continue
    khat = -(math.log(P2) - math.log(P1)) / (p2 - p1)
    se1 = math.sqrt(P1*(1-P1)/len(o1))/P1; se2 = math.sqrt(P2*(1-P2)/len(o2))/P2
    se_k = math.sqrt(se1**2 + se2**2)/(p2-p1)
    kth = B8 + 2*C8*((p1+p2)/2)
    zk = (khat - kth)/se_k
    print(f"пара p={p1:.3f}-{p2:.3f}: каппа_hat={khat:+.1f}±{se_k:.1f} каппа_th={kth:.1f} z={zk:+.2f}")
    report['mq3'][f'kappa_{p1}_{p2}'] = dict(khat=khat, se=se_k, kth=kth, z=zk)
# (а) B/C-скейлинг по замороженным фитам
for cap in ('cap200', 'cap400', 'cap800'):
    f = pred['law_fits'][cap]
    print(f"{cap}: A={f['A']:+.6f} B={f['B']:.6f} C={f['C']:.6f} | B/CAP={f['B']/int(cap[3:]):.6f} C/CAP={f['C']/int(cap[3:]):.6f}")
B4, C4 = pred['law_fits']['cap400']['B'], pred['law_fits']['cap400']['C']
report['mq3']['scaling'] = dict(B800_half=B8/2, B400=B4, relB=(B8/2-B4)/B4,
                                C800_half=C8/2, C400=C4, relC=(C8/2-C4)/C4)
print(f"скейлинг-поправки: B800/2 vs B400: {(B8/2-B4)/B4*100:+.2f}% | C800/2 vs C400: {(C8/2-C4)/C4*100:+.2f}%")
print(f"следствие: C*B^2 ∝ CAP^3 — инвариант DQ7L не переносится между горизонтами")

json.dump(report, open('analysis_dq7m.json', 'w'), indent=1)
print()
print("saved -> analysis_dq7m.json")
