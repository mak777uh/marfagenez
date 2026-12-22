# analyze_dq7k.py v1 — D-Q7k: вердикт DkQ1 (валидация C-GD-машины) + таблица DkQ2 (разложение).
import json, math, csv, os
FROZEN = json.load(open('/root/exper-work/dq7k/predictions_dq7k.json'))
cells = sorted([k for k in FROZEN if k.startswith('cell_')], key=lambda k: (FROZEN[k]['gb'], FROZEN[k]['p'], FROZEN[k]['delta']))
cnt = {k: [0,0,0,0] for k in cells}
with open('confirmatory.csv') as f:
    for r in csv.DictReader(f):
        key = f"cell_p{float(r['p']):g}_gb{float(r['gb']):g}_d{float(r['delta']):g}"
        cnt[key][0] += 1
        o = int(r['outcome'])
        if o == 0: cnt[key][1] += 1
        elif o == 1: cnt[key][2] += 1
        else: cnt[key][3] += 1

def sigma_cell(P_hat, P_f, sys, n):
    var = max(P_hat*(1-P_hat), P_f*(1-P_f), 0.0)/n + sys*sys
    return max(0.0005, math.sqrt(var))

# диагностика: измеренные P̂ D-Q7j (та же ячейка/δ) для сверки tot
dq7j_hat = {}
p_dq7j = '/root/exper-work/exp_dq7j/confirmatory.csv'
if os.path.exists(p_dq7j):
    dd = {}
    with open(p_dq7j) as f:
        for r in csv.DictReader(f):
            key = f"cell_p{float(r['p']):g}_gb{float(r['gb']):g}_d{float(r['delta']):g}"
            dd.setdefault(key, [0,0])
            dd[key][0] += 1
            dd[key][1] += (r['outcome'] == '0')
    dq7j_hat = {k: v[1]/v[0] for k, v in dd.items()}

print("=== D-Q7k CONFIRMATORY: DkQ1 (валидация C-GD) ===")
print("ключ                        n   выжило | P_hat   P_gd    sigma    z    вердикт")
nfail = 0; nmeas = 0; results = {}
for k in cells:
    e = FROZEN[k]; c = cnt[k]
    n = c[0]; assert n == 5000, (k, n)
    Ph = c[1]/n
    if Ph == 0.0 and e['P_gd'] > 0.005:
        verdict = 'NOT-MEASURED'; nmeas += 1
        zk = float('nan')
    else:
        sig = sigma_cell(Ph, e['P_gd'], e['sys'], n)
        zk = (Ph - e['P_gd'])/sig
        verdict = 'PASS' if abs(zk) <= 3 else 'FAIL'
        if abs(zk) > 3: nfail += 1
    results[k] = dict(n=n, surv=c[1], P_hat=Ph, P_gd=e['P_gd'], z=zk, verdict=verdict,
                      out1=c[2], out2=c[3])
    zks = f"{zk:+.2f}" if zk == zk else "  —  "
    print(f"{k:28s} {n}  {c[1]:6d} | {Ph:.5f} {e['P_gd']:.5f}  {sigma_cell(Ph, e['P_gd'], e['sys'], n):.5f} {zks}  {verdict}")
print(f"DkQ1 ВЕРДИКТ: {'PASS' if nfail == 0 and nmeas == 0 else ('PASS (с NOT-MEASURED)' if nfail == 0 else 'FAIL')} "
      f"(FAIL={nfail}, NOT-MEASURED={nmeas}, всего 21)")
print()
print("=== DkQ2 (ВЫЧИСЛЕНИЕ, не пари): разложение P_ex − P_bm2 = shape + mon ===")
print("ключ                       P_ex     P_gd     P_bm2   |  shape    mon     tot   | доля shape  доля mon")
Ssh = Smn = Stot = 0.0
for k in cells:
    e = FROZEN[k]
    sh, mn, tt = e['shape'], e['mon'], e['tot']
    Ssh += sh; Smn += mn; Stot += tt
    dsh = sh/tt if tt != 0 else float('nan')
    print(f"{k:28s} {e['P_ex']:.5f}  {e['P_gd']:.5f}  {e['P_bm2']:.5f} | {sh:+.5f} {mn:+.5f} {tt:+.5f} |   {dsh*100:5.1f}%   {(1-dsh)*100:5.1f}%")
print(f"СУММА (21 ячейка): shape={Ssh:+.4f} ({Ssh/Stot*100:.1f}%), mon={Smn:+.4f} ({Smn/Stot*100:.1f}%), tot={Stot:+.4f}")
print()
print("=== диагностика (не критерий): эмпирический тот против замороженного ===")
if dq7j_hat:
    print("ключ                        P_hat_dq7j  P_gd   | P_hat−P_gd  frozen tot")
    for k in cells:
        e = FROZEN[k]
        if k in dq7j_hat:
            print(f"{k:28s}  {dq7j_hat[k]:.5f}  {e['P_gd']:.5f} |  {dq7j_hat[k]-e['P_gd']:+.5f}   {e['tot']:+.5f}")
json.dump(dict(results=results, nfail=nfail, nmeas=nmeas, sums=dict(shape=Ssh, mon=Smn, tot=Stot)),
          open('analysis_dq7k.json','w'), indent=1)
print()
print("saved analysis_dq7k.json")
