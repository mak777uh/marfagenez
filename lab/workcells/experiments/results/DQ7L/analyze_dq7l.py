#!/usr/bin/env python3
# analyze_dq7l.py — анализ D-Q7l по ЗАМОРОЖЕННЫМ предсказаниям
# (predictions_dq7l.json, sha256 1edb979e...). Критерии LlQ1/LlQ2 предрегистрированы.
import csv, json, math, sys

PRED = '/root/exper-work/dq7l/predictions_dq7l.json'
CSV = '/root/exper-work/exp_dq7l/confirmatory.csv'
pred = json.load(open(PRED))
rows = list(csv.DictReader(open(CSV)))

cells = {}
for r in rows:
    key = 'cell_p%.3f_gb%.1f' % (float(r['p']), float(r['gb']))
    d = cells.setdefault(key, dict(n=0, surv=0))
    d['n'] += 1
    d['surv'] += (r['outcome'] == '0')

res = dict(cells={}, verdicts={})
print('cell | n | surv | P_hat | P_ex | z1 | P_cf | z2 | verdict')
lq1_fail = 0; lq1_n = 0; lq2_fail = 0; lq2_n = 0
notmeasured = []
for key, rec in sorted(pred['cells'].items(), key=lambda kv: (kv[1]['gb'], kv[1]['p'])):
    d = cells.get(key)
    if d is None or d['n'] == 0:
        print('%s: НЕТ СТРОК!' % key); continue
    n, surv = d['n'], d['surv']
    Phat = surv / n
    z1 = (Phat - rec['P_ex']) / rec['sigma_cell']
    exp_cnt = n * rec['P_ex']
    nm = (Phat == 0.0 and exp_cnt >= 15)
    if nm: notmeasured.append(key)
    v1 = 'NOT-MEASURED' if nm else ('PASS' if abs(z1) <= 3 else 'FAIL')
    if not nm:
        lq1_n += 1
        if abs(z1) > 3: lq1_fail += 1
    z2 = None; v2 = ''
    if 'P_cf' in rec and rec['p'] >= 0.155 - 1e-9:
        z2 = (Phat - rec['P_cf']) / rec['sigma_cell']
        v2 = 'PASS' if abs(z2) <= 3 else 'FAIL'
        if not nm:
            lq2_n += 1
            if abs(z2) > 3: lq2_fail += 1
    res['cells'][key] = dict(p=rec['p'], gb=rec['gb'], n=n, surv=surv, P_hat=Phat,
                             P_ex=rec['P_ex'], z1=z1, P_cf=rec.get('P_cf'), z2=z2,
                             sigma=rec['sigma_cell'], expected=exp_cnt, verdict1=v1, verdict2=v2,
                             P_e1=rec['P_e1'], rel_e1=rec['rel_e1'])
    print('%s | %d | %d | %.6f | %.6f | %+.2f | %s | %s | %s/%s' % (
        key, n, surv, Phat, rec['P_ex'], z1,
        ('%.6f' % rec['P_cf']) if 'P_cf' in rec else '-',
        ('%+.2f' % z2) if z2 is not None else '-', v1, v2))

res['verdicts']['LlQ1'] = dict(passed=(lq1_fail == 0), cells=lq1_n, fails=lq1_fail,
                               not_measured=notmeasured)
res['verdicts']['LlQ2'] = dict(passed=(lq2_fail == 0), cells=lq2_n, fails=lq2_fail)
print()
print('LlQ1 (DP в глубоком хвосте): %s (%d ячеек, fail=%d, NOT-MEASURED=%s)' % (
    'PASS' if lq1_fail == 0 else 'FAIL', lq1_n, lq1_fail, notmeasured))
print('LlQ2 (квадратичная экстраполяция): %s (%d ячеек, fail=%d)' % (
    'PASS' if lq2_fail == 0 else 'FAIL', lq2_n, lq2_fail))

print()
print('=== LlQ3a: каппы по измеренным парам ===')
def khat(key1, key2):
    r1, r2 = res['cells'][key1], res['cells'][key2]
    if r1['P_hat'] <= 0 or r2['P_hat'] <= 0:
        return None
    dp = r2['p'] - r1['p']
    k = (math.log(r1['P_hat']) - math.log(r2['P_hat'])) / dp
    se = math.sqrt(1.0/(r1['n']*r1['P_hat']) + 1.0/(r2['n']*r2['P_hat'])) / abs(dp)
    return k, se
pairs = [('cell_p0.155_gb0.4', 'cell_p0.160_gb0.4'),
         ('cell_p0.160_gb0.4', 'cell_p0.165_gb0.4'),
         ('cell_p0.165_gb0.4', 'cell_p0.170_gb0.4'),
         ('cell_p0.130_gb0.8', 'cell_p0.140_gb0.8'),
         ('cell_p0.140_gb0.8', 'cell_p0.150_gb0.8'),
         ('cell_p0.130_gb0.2', 'cell_p0.140_gb0.2'),
         ('cell_p0.140_gb0.2', 'cell_p0.150_gb0.2')]
res['kappas'] = {}
for (k1, k2) in pairs:
    r = khat(k1, k2)
    pm = (res['cells'][k1]['p'] + res['cells'][k2]['p']) / 2
    gb = res['cells'][k1]['gb']
    qk = pred['quad_gb04' if gb == 0.4 else ('quad_gb02' if gb == 0.2 else 'quad_gb08')]
    kfit = qk['B'] + 2*qk['C']*pm
    if r:
        k, se = r
        print('%s..%s (gb=%.1f): kappa_hat=%.2f ± %.2f | kappa_fit=%.2f | z=%.2f' % (
            res['cells'][k1]['p'], res['cells'][k2]['p'], gb, k, se, kfit, (k-kfit)/se))
        res['kappas']['%s-%s' % (k1, k2)] = dict(kappa_hat=k, se=se, kappa_fit=kfit)
    else:
        print('%s..%s: P_hat=0, каппа не измеряется' % (k1, k2))

print()
print('=== LlQ3d: якорь p=0.16 vs dq7i (диагностика) ===')
r = res['cells']['cell_p0.160_gb0.4']
se_i = math.sqrt(0.0018*0.9982/6000)
print('dq7i measured=0.0018 (n=6000, SE=%.6f) vs новый P_hat=%.6f: z=%+.2f' % (
    se_i, r['P_hat'], (0.0018 - r['P_hat'])/se_i))
res['anchor_diag'] = dict(measured_dq7i=0.0018, P_hat_new=r['P_hat'],
                          z=(0.0018 - r['P_hat'])/se_i)

json.dump(res, open('/root/exper-work/exp_dq7l/analysis_dq7l.json', 'w'), indent=1)
print()
print('saved -> /root/exper-work/exp_dq7l/analysis_dq7l.json')
