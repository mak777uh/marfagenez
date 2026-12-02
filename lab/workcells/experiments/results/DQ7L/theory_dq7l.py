#!/usr/bin/env python3
# theory_dq7l.py — заморозка предсказаний D-Q7l (финальная версия, скрипт 2013).
# Плотные сетки P_ex по трём колонкам gb, квадратичные фиты lnP = A - B*p - C*p^2,
# P_ex/sys/sigma_cell по 11 ячейкам (h=0.001, контроль h=0.0005), P_cf на глубоких
# ячейках gb0.4, каппы. Пишет predictions_dq7l.json
# (sha256 1edb979e776e325b6ef76d01340baee037edc3cc7a07c81be379404b6f68d743).
# Зависимость: theory_dq7j.py (DP-машина C-EX) из /root/exper-work/dq7j/.
import sys, json, math, hashlib
import numpy as np
sys.path.insert(0, '/root/exper-work/dq7j')
from theory_dq7j import survive_exact, survive_bm, CAP

def dense(gb, pmax):
    rows = []
    p = 0.09
    while p <= pmax + 1e-9:
        ex = survive_exact(round(p, 4), gb, 0.001)
        rows.append((round(p, 4), ex['P'], ex['mu_eff'], ex['var_eff']))
        p = round(p + 0.005, 4)
    return rows

d04 = dense(0.4, 0.18); d02 = dense(0.2, 0.16); d08 = dense(0.8, 0.16)

def quad_fit(rows, lo, hi):
    tr = [r for r in rows if lo - 1e-9 <= r[0] <= hi + 1e-9]
    X = np.array([[1.0, -r[0], -r[0]*r[0]] for r in tr])
    Y = np.array([math.log(r[1]) for r in tr])
    coef, _, _, _ = np.linalg.lstsq(X, Y, rcond=None)
    cl = [float(c) for c in coef]
    mr = max(abs(math.exp(cl[0]-cl[1]*r[0]-cl[2]*r[0]*r[0])/r[1]-1) for r in tr)
    return cl, mr

(A, B, C), fitres = quad_fit(d04, 0.10, 0.15)
q02, fr02 = quad_fit(d02, 0.10, 0.15)
q08, fr08 = quad_fit(d08, 0.10, 0.15)

CELLS = [
    (0.120, 0.4, 5000), (0.155, 0.4, 50000), (0.160, 0.4, 50000),
    (0.165, 0.4, 50000), (0.170, 0.4, 50000),
    (0.130, 0.8, 5000), (0.140, 0.8, 5000), (0.150, 0.8, 5000),
    (0.130, 0.2, 50000), (0.140, 0.2, 50000), (0.150, 0.2, 50000),
]
cells = {}
for (p, gb, n) in CELLS:
    e1h = survive_exact(p, gb, 0.001, h=0.001)
    e05 = survive_exact(p, gb, 0.001, h=0.0005)
    P, P05 = e1h['P'], e05['P']
    sysv = abs(P - P05)
    se = math.sqrt(P*(1-P)/n)
    sig = math.sqrt(se*se + sysv*sysv)
    e1 = survive_bm(e1h['mu_eff'], math.sqrt(e1h['var_eff']), nterms=1)
    rec = dict(p=p, gb=gb, mpar=p/gb, n=n, P_ex=P, P_ex_h05=P05, sys=sysv,
               SE=se, sigma_cell=sig, kept=e1h['kept'],
               mu_eff=e1h['mu_eff'], var_eff=e1h['var_eff'],
               P_e1=e1, rel_e1=e1/P-1.0, expected=n*P)
    if gb == 0.4:
        rec['P_cf'] = math.exp(A - B*p - C*p*p)
        rec['rel_cf'] = rec['P_cf']/P - 1.0
    cells['cell_p%.3f_gb%.1f' % (p, gb)] = rec

kappas = {}
deep = [0.155, 0.160, 0.165, 0.170]
for i in range(len(deep)-1):
    p1, p2 = deep[i], deep[i+1]
    P1 = cells['cell_p%.3f_gb%.1f' % (p1, 0.4)]['P_ex']
    P2 = cells['cell_p%.3f_gb%.1f' % (p2, 0.4)]['P_ex']
    kappas['%.3f-%.3f' % (p1, p2)] = (math.log(P1)-math.log(P2))/(p2-p1)

out = dict(
    design='D-Q7l', frozen='2026-12-02', CAP=CAP, delta=0.001, h=0.001, h_ctrl=0.0005,
    seeds=dict(dev=[1, 10], confirmatory='11..n+10 per cell', seed_formula='id*100000+s'),
    quad_gb04=dict(A=A, B=B, C=C, fit_range=[0.10, 0.15], maxrel_fit=fitres,
                   form='lnP = A - B*p - C*p^2'),
    quad_gb02=dict(A=q02[0], B=q02[1], C=q02[2], maxrel_fit=fr02),
    quad_gb08=dict(A=q08[0], B=q08[1], C=q08[2], maxrel_fit=fr08),
    dense_theory=dict(gb04=[(r[0], r[1]) for r in d04],
                      gb02=[(r[0], r[1]) for r in d02],
                      gb08=[(r[0], r[1]) for r in d08]),
    cells=cells, kappa_th=kappas,
)
txt = json.dumps(out, indent=1, sort_keys=True)
open('/root/exper-work/dq7l/predictions_dq7l.json', 'w').write(txt)
print('SHA256:', hashlib.sha256(txt.encode()).hexdigest())
