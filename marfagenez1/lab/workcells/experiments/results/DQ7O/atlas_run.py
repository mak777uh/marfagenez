# atlas_run.py — D-Q7o: grid-convergent atlas of drift anchors c(gb,h) = H(gb,p=0.01,h)*1e-4
# Method frozen in predictions_dq7o.json (sha256 2ba56dcb...): rate iteration of normalized
# kernel (GH-320, FFT conv, walls A_W..B_W, start X0=0 exact cell center), renorm every 2000,
# H = -slope(last 25% cps), convergence |H1-H2|/H < 1e-6, maxiter 600000.
import json, math, sys, time
import numpy as np
sys.path.insert(0, '/root/exper-work/dq7j')
from theory_dq7j import law_moments, pmf_on_grid, A_W, B_W, X0

def rate_H(p, gb, delta, h, umax=1.5, checkpoint=2000, tol=1e-6, maxiter=600000):
    B = 0.98 + gb
    kmax = int(round(umax / h))
    y2, w2, mu2, var2 = law_moments(B, delta, p)
    y1, w1, mu1, var1 = law_moments(B, 0.0, p)
    pmf2, kept2 = pmf_on_grid(y2, w2, h, kmax)
    pmf1, kept1 = pmf_on_grid(y1, w1, h, kmax)
    kernel = np.convolve(pmf2, pmf1[::-1])
    klen = len(kernel)
    j0 = int(math.floor((X0 - A_W) / h)); c0 = (X0 - A_W) - j0 * h
    M = int(math.floor((B_W - A_W - c0) / h)) + 1
    centers = A_W + c0 + np.arange(M) * h
    mask = (centers > A_W) & (centers < B_W)
    N = 1
    while N < M + klen + 4: N *= 2
    kpad = 2 * kmax
    kernN = np.zeros(N)
    kernN[(np.arange(klen) - 2 * kmax) % N] = kernel
    KF = np.fft.rfft(kernN)
    state = np.zeros(N); state[kpad + j0] = 1.0
    msk = np.zeros(M); msk[mask] = 1.0
    cps = []; nits = []
    it = 0; ln_sum = 0.0
    t0 = time.time()
    while it < maxiter:
        for _ in range(checkpoint):
            state = np.fft.irfft(np.fft.rfft(state) * KF, N)
            seg = state[kpad:kpad + M] * msk
            state = np.zeros(N); state[kpad:kpad + M] = seg
        it += checkpoint
        s = float(state.sum())
        if s <= 0 or not np.isfinite(s):
            return dict(error='mass vanished / non-finite', iters=it, h=h, gb=gb)
        state /= s
        ln_sum += math.log(s)
        cps.append(ln_sum); nits.append(it)
        L = len(cps)
        if L >= 16:
            n1 = np.array(nits[3 * L // 4:], dtype=float)
            c1 = np.array(cps[3 * L // 4:])
            H1 = -float(np.polyfit(n1, c1, 1)[0])
            n0 = np.array(nits[L // 2:3 * L // 4 + 1], dtype=float)
            c0_ = np.array(cps[L // 2:3 * L // 4 + 1])
            H2 = -float(np.polyfit(n0, c0_, 1)[0])
            if H1 > 0 and abs(H1 - H2) / H1 < tol:
                return dict(H=H1, H_check=H2, iters=it, kept=float(kernel.sum()),
                            mu_eff=mu2 - mu1, var_eff=var1 + var2,
                            cps_tail=[round(x, 4) for x in cps[-8:]],
                            nits_tail=nits[-8:], N=N, M=M,
                            elapsed=round(time.time() - t0, 1),
                            gb=gb, h=h, p=p)
    # no convergence within maxiter
    n1 = np.array(nits[3 * len(nits) // 4:], dtype=float)
    c1 = np.array(cps[3 * len(cps) // 4:])
    H1 = -float(np.polyfit(n1, c1, 1)[0])
    n0 = np.array(nits[len(nits) // 2:3 * len(nits) // 4 + 1], dtype=float)
    c0_ = np.array(cps[len(cps) // 2:3 * len(cps) // 4 + 1])
    H2 = -float(np.polyfit(n0, c0_, 1)[0])
    return dict(H=H1, H_check=H2, iters=it, kept=float(kernel.sum()),
                mu_eff=mu2 - mu1, var_eff=var1 + var2,
                cps_tail=[round(x, 4) for x in cps[-8:]],
                nits_tail=nits[-8:], N=N, M=M,
                elapsed=round(time.time() - t0, 1),
                converged=False, gb=gb, h=h, p=p)

def main():
    out_path = '/root/exper-work/dq7o/atlas_dq7o.jsonl'
    grids = [0.001, 0.0005, 0.00025, 0.000125, 0.0000625]
    gbs = [0.2, 0.4, 0.8]
    results = []
    with open(out_path, 'a') as f:
        for gb in gbs:
            for h in grids:
                r = rate_H(0.01, gb, 0.001, h)
                r['c'] = r.get('H', float('nan')) * 1e-4 if 'H' in r else None
                r['ts'] = time.strftime('%H:%M:%S')
                f.write(json.dumps(r) + '\n'); f.flush()
                results.append(r)
                print(f"gb={gb} h={h}: H={r.get('H')} H_check={r.get('H_check')} "
                      f"iters={r.get('iters')} t={r.get('elapsed')}s c={r.get('c')}", flush=True)
    # summary per frozen criteria
    pred = json.load(open('/root/exper-work/dq7o/predictions_dq7o.json'))
    summary = {'per_gb': {}, 'grids': grids}
    for gb in gbs:
        pts = [r for r in results if r.get('gb') == gb and 'c' in r and r['c'] is not None]
        conv = all(r.get('converged', True) for r in pts)
        cs = {r['h']: r['c'] for r in pts}
        hs = sorted(cs)
        c_last = cs[hs[-1]]; c_prev = cs[hs[-2]] if len(hs) > 1 else None
        o1 = None
        if c_prev is not None:
            o1 = abs(c_last - c_prev) / abs(c_prev)
        summary['per_gb'][str(gb)] = dict(c=cs, c_star=c_last, o1_rel_diff=o1,
                                          all_converged=conv)
    # O2
    cstars = {k: v['c_star'] for k, v in summary['per_gb'].items()}
    if all(v is not None for v in cstars.values()):
        vals = list(cstars.values())
        summary['O2a_ratio'] = max(vals) / min(vals)
        summary['O2b_dev'] = {k: abs(v - pred['delta2_over_4'][k]) / pred['delta2_over_4'][k]
                              for k, v in cstars.items()}
    json.dump(summary, open('/root/exper-work/dq7o/atlas_summary.json', 'w'), indent=1)
    print("ATLAS COMPLETE", flush=True)
    print(json.dumps(summary, indent=1), flush=True)

if __name__ == '__main__':
    main()
