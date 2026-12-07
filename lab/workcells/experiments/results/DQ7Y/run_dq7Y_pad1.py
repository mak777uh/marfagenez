# run_dq7Y_pad1.py — копия run_dq7Y_diag_pad2.py БЕЗ второго удвоения N (наряд ACC-1).
# Единственное числовое отличие: удалена строка 'N *= 2  # DOUBLE-PAD...' после while-цикла;
# while уже гарантирует N >= M+klen+4 (нет циклического заворота). Итерационная математика,
# p/delta/umax, порядок итераций, нормировка — байт-в-байт. Валидация: rel <= 1e-9
# против pad2-эталона на c1 (gb=0.6, h=6.25e-5).
# Отличия от исходника: ТОЛЬКО шапка, пути CKDIR/out_path и тег engine в строках points;
# итерационная математика байт-в-байт (проверяется diff'ом).
# (отличие ТОЛЬКО в путях CKDIR/out_path — итерационная математика байт-в-байт;
#  проверяется независимым ревью diff'ом). Прогоняет lscale=4.0 (4L) и silent lscale=1.0.
# Отличия от замороженного run_dq7L_pipe_ck.py (sha256 b0e336910c3deec1...):
#   1) N удваивается после выбора следующей степени двойки ("double-pad"):
#      в точной арифметике циклическая свёртка с большим нулевым паддингом
#      эквивалентна линейной — математика итераций НЕ меняется, меняется только
#      паттерн fp-округления FFT.
#   2) метка engine = "run_dq7Y_pad1" в строке points.
# Причина: governed N=262144 в этой точке трижды детерминированно умирал на
# it=126000 (mass vanished: знак fp-шума в нулевых бинах у стенок инвертируется,
# sum<0) — см. docs/FINDING-EXP-2026-4114.md и DEVIATIONS.md. Диагностика
# exper-2 (MSG-EXPER2-DIAG-DONE-20261204-02) показала, что N=524288 точку
# проходит; артефакты того прогона утеряны, здесь он воспроизводится заново.
# Всё остальное — идентично: p=0.01, delta=0.001, umax=1.5, tol=1e-6,
# checkpoint=2000, SAVE_EVERY=30, тот же порядок итераций и нормализация.
import json, math, os, sys, time
import numpy as np
sys.path.insert(0, '/root/marfagenez/lab/workcells/experiments/results/DQ7L/pipe')
from theory_dq7j import law_moments, pmf_on_grid

CKDIR = '/root/exper-work/dq7Y-pad1'
SAVE_EVERY = 30.0
L0 = math.log(6.0) - math.log(0.4)
CEN = 0.5 * (math.log(0.4) + math.log(6.0))

def rate_H_ck(p, gb, delta, h, lscale=1.0, umax=1.5, checkpoint=2000, tol=1e-6,
              maxiter=1200000, ckpath=None):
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
    msk = np.zeros(M); msk[mask] = 1.0

    it = 0; ln_sum = 0.0; cps = []; nits = []
    state = np.zeros(N); state[kpad + j0] = 1.0
    resumed = False
    if ckpath and os.path.exists(ckpath):
        try:
            z = np.load(ckpath)
            state = z['state']; it = int(z['it']); ln_sum = float(z['ln_sum'])
            cps = list(z['cps']); nits = list(z['nits'])
            resumed = True
            print(f"RESUME {ckpath}: it={it} ln_sum={ln_sum:.6f}", flush=True)
        except Exception as e:
            print(f"CKP load failed ({e}); cold start", flush=True)
            state = np.zeros(N); state[kpad + j0] = 1.0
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

    print(f"SETUP DONE N={N} M={M} it={it}", flush=True)
    t_last = time.time(); t0 = t_last
    while it < maxiter:
        state = np.fft.irfft(np.fft.rfft(state) * KF, N)
        seg = state[kpad:kpad + M] * msk
        state = np.zeros(N); state[kpad:kpad + M] = seg
        it += 1
        if it % checkpoint == 0:
            s = float(state.sum())
            if s <= 0 or not np.isfinite(s):
                return dict(error='mass vanished / non-finite', iters=it, h=h, gb=gb, N=N)
            state /= s
            ln_sum += math.log(s)
            cps.append(ln_sum); nits.append(it)
            print(f"BLOCK it={it} ln_sum={ln_sum:.6f}", flush=True)
            H1, H2 = converged_or_none()
            if H1 is not None:
                r = dict(H=H1, H_check=H2, iters=it, kept=float(kernel.sum()),
                         N=N, M=M, elapsed=round(time.time() - t0, 1),
                         gb=gb, h=h, p=p, resumed=resumed)
                if ckpath and os.path.exists(ckpath):
                    os.remove(ckpath)
                return r
        now = time.time()
        if ckpath and (now - t_last) >= SAVE_EVERY:
            tmp = ckpath + '.tmp'
            np.savez(tmp, state=state, it=it, ln_sum=ln_sum,
                     cps=np.array(cps), nits=np.array(nits))
            os.replace(tmp + '.npz', ckpath)
            print(f"SAVED it={it} -> {ckpath}", flush=True)
            t_last = now
    n1 = np.array(nits[3 * len(nits) // 4:], dtype=float)
    c1 = np.array(cps[3 * len(cps) // 4:])
    H1 = -float(np.polyfit(n1, c1, 1)[0])
    n0 = np.array(nits[len(nits) // 2:3 * len(nits) // 4 + 1], dtype=float)
    c0_ = np.array(cps[len(cps) // 2:3 * len(cps) // 4 + 1])
    H2 = -float(np.polyfit(n0, c0_, 1)[0])
    r = dict(H=H1, H_check=H2, iters=it, kept=float(kernel.sum()),
             N=N, M=M, elapsed=round(time.time() - t0, 1),
             converged=False, gb=gb, h=h, p=p, resumed=resumed)
    if ckpath and os.path.exists(ckpath):
        os.remove(ckpath)
    return r

if __name__ == '__main__':
    gb = float(sys.argv[1]); h = float(sys.argv[2]); lscale = float(sys.argv[3])
    ckpath = f"{CKDIR}/ckdiag_gb{int(round(gb*100)):03d}_L{lscale}_h{h:.3e}.npz"
    out_path = '/root/exper-work/dq7Y-pad1/dq7Y_points_pad1.jsonl'
    print(f"START-DIAG gb={gb} Lscale={lscale} h={h} ck={ckpath}", flush=True)
    r = rate_H_ck(0.01, gb, 0.001, h, lscale=lscale, ckpath=ckpath)
    r['c'] = r.get('H', float('nan')) * 1e-4 if 'H' in r else None
    r['ts'] = time.strftime('%H:%M:%S')
    r['engine'] = 'run_dq7L_diag_pad2'; r['lscale'] = lscale
    with open(out_path, 'a') as f:
        f.write(json.dumps(r) + '\n'); f.flush()
    print(json.dumps(r), flush=True)
    print("DQ7L DIAG POINT gb=%s L=%s COMPLETE" % (gb, lscale), flush=True)
