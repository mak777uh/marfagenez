import json
import numpy as np

rows_ipl = [json.loads(l) for l in open('/root/exper-work/dq7Y-gpu-ipl/dq7Y_gpu_ipl.jsonl')]
rows_lam = [json.loads(l) for l in open('/root/exper-work/dq7Y-lam/dq7Y_lam.jsonl')]
dm = json.load(open('/root/exper-work/dq7Y-dmu/dmu_coeff.json'))

def find(rows, gb, h, eng):
    for r in rows:
        if r['gb'] == gb and abs(r['h'] - h) < 1e-18 and r['engine'] == eng:
            return r
    return None

c_eig = {0.4: 2.570560610586918e-07, 0.6: 2.5538310205327036e-07,
         0.8: 2.5406556573921397e-07 / (1 - 0.000692)}

print('=== Проверка LAM=0 (round, fft) против официальных c2 (h=3.125e-5) ===')
for gb in (0.4, 0.6, 0.8):
    r = find(rows_lam, gb, 3.125e-5, 'gpu_cupy_fp64_lam0.0')
    pub = {0.4: 2.5508913534186009e-07, 0.6: 2.587249801403481e-07, 0.8: 2.5533390340430092e-07}[gb]
    rel = (r['c'] - pub) / pub
    print('gb=%.1f: fft=%s оффиц=%s rel=%+.2e' % (gb, '%.16e' % r['c'], '%.16e' % pub, rel))

print()
print('=== Таблица beta, h=3.125e-5, все сравнения fft-vs-fft, одна сетка ===')
print('gb   | dmu (=mu_ipl-mu_round) | dC (=c_ipl-c_round) | beta=dC/dmu | dev_round | dev_ipl')
betas = {}
for gb in (0.4, 0.6, 0.8):
    ri = find(rows_ipl, gb, 3.125e-5, 'gpu_cupy_fp64_ipl')
    rr = find(rows_lam, gb, 3.125e-5, 'gpu_cupy_fp64_lam0.0')
    dmu = [m['dmu_ipl_minus_round'] for m in dm if m['gb'] == gb and abs(m['h'] - 3.125e-5) < 1e-18][0]
    dC = ri['c'] - rr['c']
    b = dC / dmu
    betas[gb] = b
    print('%.1f  | %+9.3e | %+9.3e | %+8.4e | %+7.4f%% | %+7.4f%%' % (
        gb, dmu, dC, b, (rr['c'] - c_eig[gb]) / c_eig[gb] * 100,
        (ri['c'] - c_eig[gb]) / c_eig[gb] * 100))

vals = np.array(list(betas.values()))
mean = vals.mean()
print()
print('beta: max=%+.4e min=%+.4e среднее=%+.4e' % (vals.max(), vals.min(), mean))
print('разброс (max-min)/|среднее| = %.1f%%' % ((vals.max() - vals.min()) / abs(mean) * 100))
print('разброс max/min - 1 = %.1f%%' % ((vals.max() / vals.min() - 1) * 100))
print()
print('=== beta по h для gb=0.6 (свойство ядра или сетки?) ===')
dm_by_h = {m['h']: m['dmu_ipl_minus_round'] for m in dm if m['gb'] == 0.6}
ipl_by_h = {6.25e-5: find(rows_ipl, 0.6, 6.25e-5, 'gpu_cupy_fp64_ipl') or find(rows_lam, 0.6, 6.25e-5, 'gpu_cupy_fp64_lam1.0'),
            3.125e-5: find(rows_ipl, 0.6, 3.125e-5, 'gpu_cupy_fp64_ipl'),
            1.5625e-5: find(rows_ipl, 0.6, 1.5625e-5, 'gpu_cupy_fp64_ipl')}
round_off_h = {6.25e-5: 2.5530260366325023e-07, 3.125e-5: find(rows_lam, 0.6, 3.125e-5, 'gpu_cupy_fp64_lam0.0')['c'], 1.5625e-5: 2.5507149220700493e-07}
for h in (6.25e-5, 3.125e-5, 1.5625e-5):
    dmu = dm_by_h[h]
    dC = ipl_by_h[h]['c'] - round_off_h[h]
    b = dC / dmu
    print('h=%.4e: dmu=%+.4e dC=%+.4e beta=%+.4e' % (h, dmu, dC, b))
