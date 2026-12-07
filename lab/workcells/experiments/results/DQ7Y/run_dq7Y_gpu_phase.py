# run_dq7Y_gpu_phase.py — копия run_dq7Y_gpu.py с фазой сетки как параметром (наряд H-SCATTER п.1).
# Отличие от оригинала: X0 = PHASE*h вместо X0=0 (PHASE = argv[4], по умолчанию 0).
# Сдвиг X0 сдвигает решётку целиком относительно стен (centers[j0]=X0 по построению),
# стартовая масса остаётся в ячейке j0; ядро round(y/h) НЕ зависит от фазы.
# Остальное байт-в-байт (включая DOUBLE-PAD). Проба, не официальный points.
# Математика скопирована из run_dq7Y_diag_pad2.py БЕЗ изменений:
#   тот же kernel = convolve(pmf2, pmf1[::-1]), тот же выбор N (while + одно удвоение),
#   тот же kpad=2*kmax, та же нормировка раз в checkpoint, тот же критерий сходимости
#   (polyfit по блокам, tol=1e-6), тот же порядок операций.
# ОТЛИЧИЯ (только транспорт вычислений):
#   1) state, KF, msk живут в памяти GPU (cp.float64); синхронизация с хостом —
#      только на блоках (раз в checkpoint), чтобы не снимать сумму каждый шаг;
#   2) чекпойнты пишутся через cp.asnumpy в отдельный CKDIR;
#   3) результаты — в отдельный jsonl (dq7Y_gpu_phase.jsonl), официальный points не трогается.
# Паттерн fp-округления отличается от CPU (cuFFT другой алгоритм), поэтому прогон
# считается ПИЛОТОМ и обязан воспроизвести H CPU-прогона в пределах 1e-9 (проверка снаружи).
import json, math, os, sys, time
import numpy as np
import cupy as cp
sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7L/pipe')
from theory_dq7j import law_moments, pmf_on_grid

CKDIR = '/root/exper-work/dq7Y-gpu-phase'
SAVE_EVERY = 30.0
PHASE = 0.0
L0 = math.log(6.0) - math.log(0.4)
CEN = 0.5 * (math.log(0.4) + math.log(6.0))


def rate_H_ck(p, gb, delta, h, lscale=1.0, umax=1.5, checkpoint=2000, tol=1e-6,
              maxiter=1200000, ckpath=None, verbose_every=10):
    if abs(lscale - 1.0) < 1e-15:
        A_W = math.log(0.4); B_W = math.log(6.0)
    else:
        A_W = CEN - 0.5 * L0 * lscale
        B_W = CEN + 0.5 * L0 * lscale
    X0 = PHASE * h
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
    N *= 2  # DOUBLE-PAD — как в CPU-движке, чтобы сравнение было честным
    kpad = 2 * kmax
    kernN = np.zeros(N)
    kernN[(np.arange(klen) - 2 * kmax) % N] = kernel
    KF = np.fft.rfft(kernN)
    msk = np.zeros(M); msk[mask] = 1.0

    # --- перенос на GPU (единственные D2H/H2D вне блоков) ---
    KFg = cp.asarray(KF)
    mskg = cp.asarray(msk)
    state = cp.zeros(N, dtype=cp.float64)
    state[kpad + j0] = 1.0
    cp.cuda.Stream.null.synchronize()

    it = 0; ln_sum = 0.0; cps = []; nits = []
    resumed = False
    if ckpath and os.path.exists(ckpath):
        try:
            z = np.load(ckpath)
            state = cp.asarray(z['state'])
            it = int(z['it']); ln_sum = float(z['ln_sum'])
            cps = list(z['cps']); nits = list(z['nits'])
            resumed = True
            print(f"RESUME {ckpath}: it={it} ln_sum={ln_sum:.6f}", flush=True)
        except Exception as e:
            print(f"CKP load failed ({e}); cold start", flush=True)
            state = cp.zeros(N, dtype=cp.float64); state[kpad + j0] = 1.0
            it = 0; ln_sum = 0.0; cps = []; nits = []

    def converged_or_none():
        L = len(cps)
        if L >= 16:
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
            s = float(state.sum())          # единственная D2H на блок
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
                         gb=gb, h=h, p=p, resumed=resumed, engine='gpu_cupy_fp64_phase')
                if ckpath and os.path.exists(ckpath):
                    os.remove(ckpath)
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
             converged=False, gb=gb, h=h, p=p, resumed=resumed, engine='gpu_cupy_fp64_phase')
    if ckpath and os.path.exists(ckpath):
        os.remove(ckpath)
    return r


if __name__ == '__main__':
    gb = float(sys.argv[1]); h = float(sys.argv[2]); lscale = float(sys.argv[3])
    maxiter = int(sys.argv[5]) if len(sys.argv) > 5 else 1200000
    PHASE = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    os.makedirs(CKDIR, exist_ok=True)
    ckpath = f"{CKDIR}/ckgpu_gb{int(round(gb*100)):03d}_L{lscale}_h{h:.3e}_ph{PHASE}.npz"
    out_path = f"{CKDIR}/dq7Y_gpu_phase.jsonl"
    print(f"START-GPU-PHASE gb={gb} Lscale={lscale} h={h} phase={PHASE} maxiter={maxiter} ck={ckpath}", flush=True)
    print("gpu:", cp.cuda.runtime.getDeviceProperties(0)['name'].decode(), flush=True)
    r = rate_H_ck(0.01, gb, 0.001, h, lscale=lscale, ckpath=ckpath, maxiter=maxiter)
    r['c'] = r.get('H', float('nan')) * 1e-4 if 'H' in r else None
    r['ts'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    r['lscale'] = lscale
    r['phase'] = PHASE
    with open(out_path, 'a') as f:
        f.write(json.dumps(r) + '\n'); f.flush()
    print(json.dumps(r), flush=True)
    print("DQ7Y GPU PHASE POINT gb=%s L=%s DONE" % (gb, lscale), flush=True)
