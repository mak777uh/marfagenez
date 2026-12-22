# theory_dq7k.py v1 — D-Q7k: ступень C-GD (гауссовы приращения с замороженными mu_eff/sd_eff,
# проверка раз в шаг) и точное разложение гэпа P_ex − P_bm2 на вклад ФОРМЫ и вклад МОНИТОРИНГА.
# 0 свободных параметров: mu_eff/var_eff и P_ex/P_bm2 заморожены в D-Q7j (predictions_1967.json).
# DP-машина идентична theory_dq7j.py v3 (сетка: старт 0 — точный центр ячейки, маска строго внутри,
# kernel по модулю N, FFT, CAP=400). Отличие: kernel = биномасса N(mu_eff, sd_eff^2) по ячейкам сетки
# (точная дискретизация гауссианы, ошибка O(h^2); контроль h=0.0005).
import numpy as np, math, json
from scipy.special import ndtr

A_W = math.log(0.4); B_W = math.log(6.0); X0 = 0.0; CAP = 400

def survive_gauss(mu, sd, h=0.001, umax=1.5, cap=CAP):
    kmax = int(round(umax/h))
    k = np.arange(-kmax, kmax+1)
    pmf = ndtr(((k+0.5)*h-mu)/sd) - ndtr(((k-0.5)*h-mu)/sd)
    pmf = np.maximum(pmf, 0.0)
    kept = float(pmf.sum()); klen = len(pmf)
    j0 = int(math.floor((X0-A_W)/h))
    c0 = (X0-A_W) - j0*h
    M = int(math.floor((B_W-A_W-c0)/h)) + 1
    centers = A_W + c0 + np.arange(M)*h
    assert abs(centers[j0]-X0) < 1e-12
    mask = (centers > A_W) & (centers < B_W)
    N = 1
    while N < M + klen + 4: N *= 2
    kernN = np.zeros(N)
    kernN[(np.arange(klen)-kmax) % N] = pmf
    KF = np.fft.rfft(kernN)
    state = np.zeros(N); state[kmax+j0] = 1.0
    msk = np.zeros(M); msk[mask] = 1.0
    for _ in range(cap):
        state = np.fft.irfft(np.fft.rfft(state)*KF, N)
        seg = state[kmax:kmax+M]*msk
        state = np.zeros(N); state[kmax:kmax+M] = seg
    return dict(P=float(state.sum()), kept=kept)

frozen = json.load(open('/root/exper-work/dq7j/predictions_1967.json'))
out = {}
print("=== D-Q7k THEORY v1: C-GD и разложение гэпа (все величины ЗАМОРАЖИВАЮТСЯ до пререга) ===")
print("ключ                        P_gd(h1)   P_gd(h05)    sys    kept   |  shape    mon      tot")
for key in sorted(frozen.keys()):
    if not (key.startswith('cell_') or key.startswith('anchor_')): continue
    e = frozen[key]
    mu = e['mu_eff']; sd = math.sqrt(e['var_eff'])
    g1 = survive_gauss(mu, sd, h=0.001)
    g05 = survive_gauss(mu, sd, h=0.0005)
    sys_e = abs(g1['P'] - g05['P'])
    shape = e['P_ex'] - g1['P']; mon = g1['P'] - e['P_bm2']; tot = e['P_ex'] - e['P_bm2']
    rec = dict(mu_eff=mu, sd_eff=sd, P_gd=g1['P'], P_gd_h05=g05['P'], sys=sys_e,
               kept=g1['kept'], P_ex=e['P_ex'], P_bm2=e['P_bm2'], shape=shape, mon=mon, tot=tot)
    if 'p' in e: rec.update(p=e['p'], gb=e['gb'], m=e['m'], delta=e['delta'])
    if 'measured' in e: rec['measured'] = e['measured']
    out[key] = rec
    print(f"{key:28s} {g1['P']:.6f}  {g05['P']:.6f}  {sys_e:.6f}  {g1['kept']:.8f}  | {shape:+.5f} {mon:+.5f} {tot:+.5f}"
          + (f"  meas={e['measured']}" if 'measured' in e else ""))
json.dump(out, open('/root/exper-work/dq7k/predictions_dq7k.json','w'), indent=1)
print()
print("saved /root/exper-work/dq7k/predictions_dq7k.json")
# Сводка по вкладам (21 ячейка): средние доли shape/tot и mon/tot
cells = [v for k,v in out.items() if k.startswith('cell_')]
sh = sum(v['shape'] for v in cells); mn = sum(v['mon'] for v in cells)
print(f"21 ячейка: сумма shape={sh:.4f}, сумма mon={mn:.4f}, сумма tot={sh+mn:.4f}")
