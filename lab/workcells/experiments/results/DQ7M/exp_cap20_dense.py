#!/usr/bin/env python3
# exp_cap20_dense.py — DQ-CAP20 (P-104): плотный скан C(CAP) единым фит-протоколом.
# Прогнозы заморожены ДО прогона: docs/prereg/MATH-TC-CAP-dense-prereg.md
# (sha256 блока де8770c0c8e7c97b49a5160fd58059b648519582589531790bfd4f8de1e747b3).
# Протокол: сетка p 0.09..0.18 шаг 0.005 (19 точек, как dense_theory DQ7L);
# фит lnP = A - B*p - C*p^2 на окне [0.10, 0.15]; survive_exact (theory_dq7j v3),
# h=0.001, gb=0.4, delta=0.001, umax=1.5; детерминированно, без сидов.
import json
import math
import sys

import numpy as np

sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7L/pipe')
from theory_dq7j import survive_exact

REPO = '/root/marfagenez'
OUT = REPO + '/lab/workcells/experiments/results/DQ7M/exp_cap20_dense_results.json'

PS = [round(0.09 + 0.005 * i, 10) for i in range(19)]
CAPS = [100, 150, 200, 300, 400, 600, 800, 1200, 1600]
WIN = (0.10, 0.15)
BASE, G = 0.98, 0.4


def quad_fit(rows):
    """lnP = a0 - a1*p - a2*p^2 через нормальные уравнения 3x3 — бит-в-бит как в
    checks/tail_cap_validate.py (тот же порядок операций)."""
    A = [[0.0] * 3 for _ in range(3)]
    b = [0.0] * 3
    for p, P in rows:
        v = (1.0, -p, -p * p)
        y = math.log(P)
        for i in range(3):
            b[i] += v[i] * y
            for j in range(3):
                A[i][j] += v[i] * v[j]
    M = [A[i][:] + [b[i]] for i in range(3)]
    for c in range(3):
        piv = max(range(c, 3), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        if abs(M[c][c]) < 1e-18:
            raise ValueError('вырожденная система')
        for r in range(3):
            if r != c:
                f = M[r][c] / M[c][c]
                for k in range(c, 4):
                    M[r][k] -= f * M[c][k]
    coef = [M[i][3] / M[i][i] for i in range(3)]
    maxrel = max(abs(math.exp(coef[0] - coef[1] * p - coef[2] * p * p) / P - 1) for p, P in rows)
    return coef, maxrel


def dense_fit(cap):
    pts = []
    for p in PS:
        r = survive_exact(p, G, 0.001, h=0.001, umax=1.5, cap=cap)
        pts.append((p, r['P']))
    wpts = [(p, P) for p, P in pts if WIN[0] - 1e-9 <= p <= WIN[1] + 1e-9]
    assert len(wpts) == 11, len(wpts)
    coef, maxrel = quad_fit(wpts)
    A_, B_, C_ = coef
    gamma = C_ / cap
    ratio = C_ * (BASE + G) ** 2 / cap
    return dict(cap=cap, A=A_, B=B_, C=C_, gamma=gamma, ratio=ratio,
                maxrel=maxrel, n_window=len(wpts),
                P=dict((str(p), P) for p, P in pts))


def main():
    res = {'protocol': dict(ps=PS, window=list(WIN), h=0.001, gb=0.4, delta=0.001,
                            umax=1.5, engine='theory_dq7j.survive_exact v3',
                            note='deterministic, no seeds; prereg sha256 de8770c0c8e7c97b49a5160fd58059b648519582589531790bfd4f8de1e747b3'),
           'points': [], 'frozen_refs': dict(
               cap400_frozen_C=225.92559183158755,
               frozen_gamma='0.5691/0.5648/0.5638 (CAP 200/400/800, разведка PREREG-DQ7m)')}
    for cap in CAPS:
        r = dense_fit(cap)
        res['points'].append(r)
        print('CAP=%5d: A=%+.6f B=%8.4f C=%10.4f gamma=%.6f I/CAP=%.6f maxrel=%.4f%%'
              % (cap, r['A'], r['B'], r['C'], r['gamma'], r['ratio'], 100 * r['maxrel']),
              flush=True)

    # целостность протокола: C_dense(400) против замороженного
    c400 = [r for r in res['points'] if r['cap'] == 400][0]
    res['integrity_C400'] = dict(
        dense=c400['C'], frozen=225.92559183158755,
        rel=(c400['C'] - 225.92559183158755) / 225.92559183158755)
    print('INTEGRITY C(400): dense=%.6f frozen=225.925592 rel=%+.3e'
          % (c400['C'], res['integrity_C400']['rel']), flush=True)

    # соседние приращения gamma
    pts = res['points']
    inc = []
    for a, b in zip(pts, pts[1:]):
        inc.append(dict(cap_from=a['cap'], cap_to=b['cap'],
                        d_rel=(b['gamma'] / a['gamma'] - 1)))
        print('  %d->%d: d(gamma)/gamma = %+.5f%%' % (a['cap'], b['cap'],
              100 * inc[-1]['d_rel']), flush=True)
    res['increments'] = inc

    # гейт-дрейф оси CAP на плотном протоколе
    sel = {r['cap']: r for r in pts if r['cap'] in (200, 400, 800)}
    vals = {c: sel[c]['ratio'] for c in (200, 400, 800)}
    mean = sum(vals.values()) / 3
    drift = (max(vals.values()) - min(vals.values())) / mean
    res['gate_drift_cap_axis'] = dict(ratios=vals, drift=drift)
    print('GATE drift axis cap (dense protocol): %.4f%% | ratios %s'
          % (100 * drift, {k: round(v, 6) for k, v in vals.items()}), flush=True)

    json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=1)
    print('saved ->', OUT, flush=True)


if __name__ == '__main__':
    main()
