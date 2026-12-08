import json
import numpy as np

D = '/root/exper-work'
rows_ipl = [json.loads(l) for l in open(D + '/dq7Y-gpu-ipl/dq7Y_gpu_ipl.jsonl')]
rows_lam = [json.loads(l) for l in open(D + '/dq7Y-lam/dq7Y_lam.jsonl')]
dm = json.load(open(D + '/dq7Y-dmu/dmu_coeff.json'))

def find(rows, gb, h, eng):
    for r in rows:
        if r['gb'] == gb and abs(r['h'] - h) < 1e-18 and r['engine'] == eng:
            return r
    return None

def dmu_of(gb, h):
    for m in dm:
        if m['gb'] == gb and abs(m['h'] - h) < 1e-18:
            return m['dmu_ipl_minus_round']
    return None

c_eig = {0.4: 2.570560610586918e-07, 0.6: 2.5538310205327036e-07,
         0.8: 2.5406556573921397e-07 / (1 - 0.000692)}
round_pub = {0.4: {6.25e-5: 2.5510310816291652e-07, 3.125e-5: 2.5508913534186009e-07},
             0.6: {6.25e-5: 2.5530260366325023e-07, 3.125e-5: 2.587249801403481e-07, 1.5625e-5: 2.5507149220700493e-07},
             0.8: {6.25e-5: 2.5462593544639411e-07, 3.125e-5: 2.5533390340430092e-07}}

print('=== beta(h=6.25e-05): gb=0.4/0.6/0.8, fft-vs-fft (round = LAM=0) ===')
print('gb   | dmu            | dC             | beta        | dev_round | dev_ipl')
betas = {}
for gb in (0.4, 0.6, 0.8):
    ri = find(rows_ipl, gb, 6.25e-5, 'gpu_cupy_fp64_ipl')
    rr = find(rows_lam, gb, 6.25e-5, 'gpu_cupy_fp64_lam0.0')
    assert ri is not None, (gb, 'ipl')
    round_src = 'fft' if rr is not None else 'official(direct)'
    rr = rr if rr is not None else {'c': round_pub[gb][6.25e-5]}
    dmu = dmu_of(gb, 6.25e-5)
    dC = ri['c'] - rr['c']
    b = dC / dmu
    betas[gb] = b
    pub = round_pub[gb][6.25e-5]
    rel_ctl = (rr['c'] - pub) / pub
    print('%.1f  | %+9.3e | %+9.3e | %+8.4e | %+7.4f%% | %+7.4f%%   [round_src: %s]' % (
        gb, dmu, dC, b, (rr['c'] - c_eig[gb]) / c_eig[gb] * 100,
        (ri['c'] - c_eig[gb]) / c_eig[gb] * 100, round_src))

vals = np.array(list(betas.values()))
mean = vals.mean()
print()
print('beta(h1): max=%+.4e min=%+.4e среднее=%+.4e' % (vals.max(), vals.min(), mean))
print('разброс (max-min)/|среднее| = %.1f%%' % ((vals.max() - vals.min()) / abs(mean) * 100))
print('монотонность по gb:', 'ДА (6.87->8.00->9.19... проверь по печати)' if betas[0.4] < betas[0.6] < betas[0.8] else ('убывающая' if betas[0.4] > betas[0.6] > betas[0.8] else 'НЕ монотонна'))
