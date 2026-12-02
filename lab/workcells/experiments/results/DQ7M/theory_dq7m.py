# theory_dq7m.py — DP-машина D-Q7m: survive_exact с параметром cap (наследие theory_dq7j.py v3,
# который поддерживает cap как аргумент; D-Q7m использует cap=200/800; сетка/механика идентичны).
# theory_dq7j.py v3 — беспараметрическая теория вымирания D-Q7j (0 свободных параметров).
# Механика (exp_dq7i.rs run_f): per-step log m += log(B+delta+p*N2) - log(B+p*N1),
# B = 0.98+gb, p = m*gb, N ~ N(0,1) iid; старт log m = 0; стены log(0.4) < log m < log(6); CAP=400.
# Деления делят c И m_org -> m не меняется -> приращения iid, деления невидимы.
# Ступени: C-EX (точный закон + DP-полоса), C-BM2 (точные моменты, гаусс), C-BM (наивная M0).
# v3: сетка выровнена так, что старт 0 — ТОЧНЫЙ центр ячейки (устраняет сдвиг O(h/2)).
import numpy as np, math, json
from scipy.special import roots_hermitenorm

A_W = math.log(0.4); B_W = math.log(6.0); X0 = 0.0; CAP = 400
NGH = 320
ND, WT = roots_hermitenorm(NGH)

def law_moments(Bb, delta, p):
    arg = Bb + delta + p*ND
    ok = arg > 0
    w = WT[ok].copy(); arg = arg[ok]
    w /= w.sum()
    y = np.log(arg)
    mu = float((w*y).sum()); var = float((w*y*y).sum()) - mu*mu
    return y, w, mu, var

def pmf_on_grid(y, w, h, kmax):
    idx = np.round(y/h).astype(np.int64)
    keep = np.abs(idx) <= kmax
    pmf = np.zeros(2*kmax+1)
    np.add.at(pmf, idx[keep]+kmax, w[keep])
    return pmf, float(w[keep].sum())

def survive_exact(p, gb, delta, h=0.001, umax=1.5, cap=CAP):
    B = 0.98 + gb
    kmax = int(round(umax/h))
    y2,w2,mu2,var2 = law_moments(B, delta, p)
    y1,w1,mu1,var1 = law_moments(B, 0.0, p)
    pmf2, kept2 = pmf_on_grid(y2,w2,h,kmax)
    pmf1, kept1 = pmf_on_grid(y1,w1,h,kmax)
    kernel = np.convolve(pmf2, pmf1[::-1])   # index c -> u=(c-2kmax)*h
    klen = len(kernel)
    # сетка: старт X0 — точный центр ячейки j0; центры = A_W + c0 + j*h, j=0..M-1
    j0 = int(math.floor((X0-A_W)/h))
    c0 = (X0-A_W) - j0*h                      # остаток в [0,h)
    M = int(math.floor((B_W-A_W-c0)/h)) + 1    # наибольшая M: центр последней < B_W
    centers = A_W + c0 + np.arange(M)*h
    assert abs(centers[j0]-X0) < 1e-12
    mask = (centers > A_W) & (centers < B_W)
    N = 1
    while N < M + klen + 4: N *= 2
    kpad = 2*kmax
    kernN = np.zeros(N)
    kernN[(np.arange(klen)-2*kmax) % N] = kernel
    KF = np.fft.rfft(kernN)
    state = np.zeros(N)
    state[kpad+j0] = 1.0
    msk = np.zeros(M); msk[mask] = 1.0
    for _ in range(cap):
        state = np.fft.irfft(np.fft.rfft(state)*KF, N)
        seg = state[kpad:kpad+M]*msk
        state = np.zeros(N)
        state[kpad:kpad+M] = seg
    return dict(P=float(state.sum()), kept=float(kernel.sum()),
                mu_eff=mu2-mu1, var_eff=var1+var2)

def survive_bm(mu, sigma, cap=CAP, nterms=200):
    L = B_W - A_W; x0 = X0 - A_W; T = float(cap)
    D = sigma*sigma/2.0
    alpha = -mu/(2*D); beta = -mu*mu/(4*D)
    s = 0.0
    for n in range(1, nterms+1):
        k = n*math.pi/L
        b = (2.0/L)*k*(1-((-1)**n)*math.exp(-alpha*L))/(alpha*alpha+k*k)
        s += b*math.sin(k*x0)*math.exp(-D*k*k*T)
    return math.exp(alpha*x0+beta*T)*s

def theory_cell(p, gb, delta, h=0.001):
    ex = survive_exact(p, gb, delta, h=h)
    bm2 = survive_bm(ex['mu_eff'], math.sqrt(ex['var_eff']))
    bm = survive_bm(delta/(0.98+gb), p*math.sqrt(2)/(0.98+gb))
    return dict(P_ex=ex['P'], P_bm2=bm2, P_bm=bm, mu_eff=ex['mu_eff'],
                var_eff=ex['var_eff'], kept=ex['kept'], h=h)

if __name__ == '__main__':
    print("=== D-Q7j THEORY v3: ЯКОРЯ (gb=0.4, delta=0.001, measured D-Q7i) ===")
    anchors = {0.09:0.1415, 0.12:0.0288, 0.16:0.0018}
    out = {}
    for p, meas in anchors.items():
        r1 = theory_cell(p, 0.4, 0.001, h=0.001)
        r2 = theory_cell(p, 0.4, 0.001, h=0.0005)
        se = math.sqrt(meas*(1-meas)/6000)
        print(f"p={p}: meas={meas} | EX(h1)={r1['P_ex']:.5f} EX(h05)={r2['P_ex']:.5f} "
              f"| BM2={r1['P_bm2']:.5f} BM={r1['P_bm']:.5f} "
              f"| z={ (meas-r1['P_ex'])/se:+.2f}/{(meas-r2['P_ex'])/se:+.2f} SE={se:.5f} kept={r1['kept']:.10f}")
        out[f"anchor_{p}"] = dict(measured=meas, **r1, P_ex_h05=r2['P_ex'])
    print()
    print("=== v3 ЗАМОРАЖИВАЕМЫЕ ПРЕДСКАЗАНИЯ (7 ячеек x 3 delta) ===")
    cells = [(0.10,0.4,0.25),(0.11,0.4,0.275),(0.13,0.4,0.325),(0.14,0.4,0.35),
             (0.15,0.4,0.375),(0.12,0.2,0.6),(0.12,0.8,0.15)]
    for (p,gb,m) in cells:
        for d in (0.0005, 0.001, 0.0015):
            r1 = theory_cell(p, gb, d, h=0.001)
            r2 = theory_cell(p, gb, d, h=0.0005)
            key = f"cell_p{p}_gb{gb}_d{d}"
            out[key] = dict(p=p, gb=gb, m=m, delta=d, **r1, P_ex_h05=r2['P_ex'])
            print(f"p={p} gb={gb} d={d}: EX(h1)={r1['P_ex']:.5f} EX(h05)={r2['P_ex']:.5f} "
                  f"BM2={r1['P_bm2']:.5f} BM={r1['P_bm']:.5f} kept={r1['kept']:.10f}")
    print()
    print("=== v3 h-refinement (систематика сетки, delta=0.001) ===")
    for (p,gb,m) in cells:
        r1 = theory_cell(p, gb, 0.001, h=0.001)
        r2 = theory_cell(p, gb, 0.001, h=0.0005)
        dP = abs(r1['P_ex']-r2['P_ex'])
        print(f"p={p} gb={gb}: EX(h1)={r1['P_ex']:.5f} EX(h05)={r2['P_ex']:.5f} sys=|dP|={dP:.6f}")
        out[f"href_p{p}_gb{gb}"] = dict(P_h1=r1['P_ex'], P_h05=r2['P_ex'], sys=dP)
    with open('/root/exper-work/dq7j/predictions_1967.json','w') as f:
        json.dump(out, f, indent=1)
    print()
    print("saved -> /root/exper-work/dq7j/predictions_1967.json")
