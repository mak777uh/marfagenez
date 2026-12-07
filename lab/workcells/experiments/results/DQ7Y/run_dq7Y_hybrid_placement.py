# run_dq7Y_hybrid_placement.py — BLUR-TEST, различающее действие 3 (цикл 955).
# Гибридный измеритель (старт из квазистационарного состояния, протокольная нормировка
# раз в 2000, наклон polyfit) с ВЫБОРОМ размещения ядра: MODE = argv[6] (round|ipl|blur).
# Ядро гибрида обязано совпадать с ядром источника состояния (чей чекпойнт — такое и ядро).
# Проверка: если сдвиг IPL, снятый гибридом, тот же, что степенной итерацией — сдвиг не
# артефакт оценщика. argv: gb h lscale src_ck maxiter mode
# Идея: транзиент уже снят, если стартовать НЕ с дельты, а с квазистационарного состояния.
# Источник состояния: чекпойнт tol=0-пробы (ckprobe_c2_long.npz, it=150000) — либо
# вектор Арнольди, если ARPACK сошёлся. Дальше ПРОТОКОЛЬНАЯ итерация: нормировка
# раз в 2000, ln_sum накапливается, H = наклон polyfit по последней четверти блоков —
# тот же критерий, но окно короткое: H полной точности за тысячи шагов вместо 120k.
# Независимость: не степенная итерация с нуля, а измерение наклона из готового состояния.
import json, math, os, sys, time
import numpy as np
import cupy as cp
sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7L/pipe')
from theory_dq7j import law_moments, pmf_on_grid

def pmf_on_grid_ipl(y, w, h, kmax):
    xf = y / h
    k0 = np.floor(xf + 0.5).astype(np.int64)
    fr = xf - k0
    k1 = k0 + np.where(fr >= 0, 1, -1)
    pmf = np.zeros(2 * kmax + 1)
    placed = 0.0
    for kk, ww in ((k0, 1.0 - np.abs(fr)), (k1, np.abs(fr))):
        keep = np.abs(kk) <= kmax
        np.add.at(pmf, kk[keep] + kmax, w[keep] * ww[keep])
        placed += float((w[keep] * ww[keep]).sum())
    return pmf, placed


def pmf_on_grid_blur(y, w, h, kmax):
    xf = y / h
    k0 = np.floor(xf + 0.5).astype(np.int64)
    pmf = np.zeros(2 * kmax + 1)
    placed = 0.0
    for kk, ww in ((k0 - 1, 0.5 * w), (k0 + 1, 0.5 * w)):
        keep = np.abs(kk) <= kmax
        np.add.at(pmf, kk[keep] + kmax, ww[keep])
        placed += float(ww[keep].sum())
    return pmf, placed


CKDIR = '/root/exper-work/dq7Y-gpu-hybrid'
SAVE_EVERY = 30.0
MODE = 'round'
L0 = math.log(6.0) - math.log(0.4)
CEN = 0.5 * (math.log(0.4) + math.log(6.0))


def rate_H_ck(p, gb, delta, h, lscale=1.0, umax=1.5, checkpoint=2000, tol=1e-6,
              maxiter=1200000, ckpath=None, verbose_every=10, start_state=None):
    if abs(lscale - 1.0) < 1e-15:
        A_W = math.log(0.4); B_W = math.log(6.0)
    else:
        A_W = CEN - 0.5 * L0 * lscale
        B_W = CEN + 0.5 * L0 * lscale
    X0 = 0.0
    B = 0.98 + gb
    kmax = int(round(umax / h))
    y2, w2, mu2, var2 = law_moments(B, delta, p)
    y1, w1, mu1, var1 = law_moments(B, 0.0, p)
    place = {'round': pmf_on_grid, 'ipl': pmf_on_grid_ipl, 'blur': pmf_on_grid_blur}[MODE]
    pmf2, kept2 = place(y2, w2, h, kmax)
    pmf1, kept1 = place(y1, w1, h, kmax)
    kernel = np.convolve(pmf2, pmf1[::-1])
    klen = len(kernel)
    j0 = int(math.floor((X0 - A_W) / h)); c0 = (X0 - A_W) - j0 * h
    M = int(math.floor((B_W - A_W - c0) / h)) + 1
    centers = A_W + c0 + np.arange(M) * h
    mask = (centers > A_W) & (centers < B_W)
    N = 1
    while N < M + klen + 4: N *= 2
    N *= 2
    kpad = 2 * kmax
    kernN = np.zeros(N)
    kernN[(np.arange(klen) - 2 * kmax) % N] = kernel
    KF = np.fft.rfft(kernN)
    msk = np.zeros(M); msk[mask] = 1.0

    KFg = cp.asarray(KF)
    mskg = cp.asarray(msk)
    if start_state is not None:
        assert start_state.shape == (N,), (start_state.shape, N)
        state = cp.asarray(start_state)
        s = float(state.sum())
        state /= s  # нормализация старта — дальше протокол
        print("HYBRID START from given state, |x|=%.6e" % s, flush=True)
    else:
        state = cp.zeros(N, dtype=cp.float64)
        state[kpad + j0] = 1.0
    cp.cuda.Stream.null.synchronize()

    it = 0; ln_sum = 0.0; cps = []; nits = []
    resumed = start_state is not None

    def converged_or_none():
        L = len(cps)
        if L >= 8:
            n1 = np.array(nits[3 * L // 4:], dtype=float)
            c1 = np.array(cps[3 * L // 4:])
            H1 = -float(np.polyfit(n1, c1, 1)[0])
            n0 = np.array(nits[L // 2:3 * L // 4 + 1], dtype=float)
            c0_ = np.array(cps[L // 2:3 * L // 4 + 1])
            H2 = -float(np.polyfit(n0, c0_, 1)[0])
            if H1 > 0 and abs(H1 - H2) / H1 < tol:
                return H1, H2
        return None, None

    print(f"SETUP GPU DONE N={N} M={M} klen={klen} it={it}", flush=True)
    t_last = time.time(); t0 = t_last
    nblk = 0
    while it < maxiter:
        state = cp.fft.irfft(cp.fft.rfft(state) * KFg, N)
        seg = state[kpad:kpad + M] * mskg
        state = cp.zeros(N, dtype=cp.float64)
        state[kpad:kpad + M] = seg
        it += 1
        if it % checkpoint == 0:
            s = float(state.sum())
            nblk += 1
            if s <= 0 or not np.isfinite(s):
                return dict(error='mass vanished / non-finite', iters=it, h=h, gb=gb, N=N)
            state /= s
            ln_sum += math.log(s)
            cps.append(ln_sum); nits.append(it)
            if nblk % verbose_every == 0:
                print(f"BLOCK it={it} ln_sum={ln_sum:.6f} t={time.time()-t0:.0f}s", flush=True)
            H1, H2 = converged_or_none()
            if H1 is not None:
                r = dict(H=H1, H_check=H2, iters=it, kept=float(kernel.sum()),
                         N=N, M=M, klen=klen, elapsed=round(time.time() - t0, 1),
                         gb=gb, h=h, p=p, resumed=resumed, engine='gpu_hybrid_' + MODE)
                return r
        now = time.time()
        if ckpath and (now - t_last) >= SAVE_EVERY:
            tmp = ckpath + '.tmp'
            np.savez(tmp, state=cp.asnumpy(state), it=it, ln_sum=ln_sum,
                     cps=np.array(cps), nits=np.array(nits))
            os.replace(tmp + '.npz', ckpath)
            t_last = now
    n1 = np.array(nits[3 * len(nits) // 4:], dtype=float)
    c1 = np.array(cps[3 * len(cps) // 4:])
    H1 = -float(np.polyfit(n1, c1, 1)[0])
    n0 = np.array(nits[len(nits) // 2:3 * len(nits) // 4 + 1], dtype=float)
    c0_ = np.array(cps[len(cps) // 2:3 * len(cps) // 4 + 1])
    H2 = -float(np.polyfit(n0, c0_, 1)[0])
    r = dict(H=H1, H_check=H2, iters=it, kept=float(kernel.sum()),
             N=N, M=M, klen=klen, elapsed=round(time.time() - t0, 1),
             converged=False, gb=gb, h=h, p=p, resumed=resumed, engine='gpu_hybrid_' + MODE)
    return r


if __name__ == '__main__':
    gb = float(sys.argv[1]); h = float(sys.argv[2]); lscale = float(sys.argv[3])
    src_ck = sys.argv[4]
    maxiter = int(sys.argv[5]) if len(sys.argv) > 5 else 40000
    MODE = sys.argv[6] if len(sys.argv) > 6 else 'round'
    assert MODE in ('round', 'ipl', 'blur'), MODE
    os.makedirs(CKDIR, exist_ok=True)
    ckpath = f"{CKDIR}/ckhybrid_gb{int(round(gb*100)):03d}_L{lscale}_h{h:.3e}_m{MODE}.npz"
    out_path = f"{CKDIR}/dq7Y_hybrid_placement.jsonl"
    z = np.load(src_ck)
    st = z['state']
    print(f"SOURCE ck: {src_ck} it_saved={int(z['it'])} ln_sum={float(z['ln_sum']):.6f}", flush=True)
    print(f"START-HYBRID gb={gb} Lscale={lscale} h={h} mode={MODE} maxiter={maxiter} ck={ckpath}", flush=True)
    print("gpu:", cp.cuda.runtime.getDeviceProperties(0)['name'].decode(), flush=True)
    r = rate_H_ck(0.01, gb, 0.001, h, lscale=lscale, ckpath=ckpath, maxiter=maxiter,
                  start_state=st)
    if 'H' in r:
        r['c'] = r['H'] * 1e-4
    r['ts'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    r['lscale'] = lscale
    r['source_ck'] = src_ck
    with open(out_path, 'a') as f:
        f.write(json.dumps(r) + '\n'); f.flush()
    print(json.dumps(r), flush=True)
    print("DQ7Y HYBRID PLACEMENT POINT DONE", flush=True)
