# analyze_dq7j.py — предрегистрированный анализатор D-Q7j (замороженные предсказания из PREREG, скрипты 1965-1967)
import csv, math
from collections import defaultdict

FROZEN = {  # cell: (per-delta EX h05 [d0.0005, d0.001, d0.0015], plateau_mean, bm2_mean, bm_mean, sys)
 1: ([0.08258, 0.08339, 0.08387], 0.08328, 0.06478, 0.06717, 0.000044),
 2: ([0.04839, 0.04873, 0.04887], 0.04866, 0.03504, 0.03697, 0.000077),
 3: ([0.01450, 0.01455, 0.01464], 0.01456, 0.00851, 0.00947, 0.000018),
 4: ([0.00740, 0.00747, 0.00746], 0.00744, 0.00381, 0.00441, 0.000011),
 5: ([0.00361, 0.00363, 0.00364], 0.00363, 0.00160, 0.00194, 0.000006),
 6: ([0.00725, 0.00728, 0.00728], 0.00727, 0.00371, 0.00429, 0.000020),
 7: ([0.11639, 0.11750, 0.11812], 0.11734, 0.09562, 0.09825, 0.000967),
}
CELL = {1:(0.10,0.4), 2:(0.11,0.4), 3:(0.13,0.4), 4:(0.14,0.4), 5:(0.15,0.4), 6:(0.12,0.2), 7:(0.12,0.8)}
DELTAS = [0.0005, 0.001, 0.0015]
N_DELTA = 5000  # сидов на (ячейка, delta)

rows = list(csv.DictReader(open('/root/exper-work/exp_dq7j/confirm.csv')))
print("строк:", len(rows))
assert len(rows) == 7*3*N_DELTA, "ожидалось 105000"
bad = [r for r in rows if r['outcome'] not in ('0','1','2')]
assert not bad, f"некодируемых исходов: {len(bad)}"

cnt = defaultdict(lambda: [0, 0])
for r in rows:
    k = (int(r['cell']), round(float(r['delta']), 6))
    cnt[k][0] += 1
    cnt[k][1] += (r['outcome'] == '0')

def z(P_hat, P_f, sigma): return (P_hat - P_f) / sigma

def sigma_cell(P_hat, P_f, sys, n=15000):
    var = max(P_hat*(1-P_hat), P_f*(1-P_f), 0.0)/n + sys*sys
    return max(0.0005, math.sqrt(var))

results = {}
print()
print("cell p    gb   | P_d1    P_d2    P_d3   | P_hat   P_froz  | sigma   z_EX   | z_BM2   z_BM   | PjQ1")
for c in sorted(FROZEN):
    p, gb = CELL[c]
    Ph = []
    for d in DELTAS:
        n, s = cnt[(c, round(d,6))]
        assert n == N_DELTA, (c, d, n)
        Ph.append(s/n)
    P_hat = sum(Ph)/3.0
    per_d, P_f, bm2, bm, sys = FROZEN[c]
    sig = sigma_cell(P_hat, P_f, sys)
    zex = z(P_hat, P_f, sig); z2 = z(P_hat, bm2, sig); zb = z(P_hat, bm, sig)
    v = "PASS" if abs(zex) <= 3.0 else "FAIL"
    results[c] = dict(Ph=Ph, P_hat=P_hat, P_f=P_f, sigma=sig, z_ex=zex, z_bm2=z2, z_bm=zb, verdict=v, p=p, gb=gb)
    print(f"J{c} {p:.2f} {gb:.1f} | {Ph[0]:.5f} {Ph[1]:.5f} {Ph[2]:.5f} | {P_hat:.5f} {P_f:.5f} | {sig:.5f} {zex:+.2f} | {z2:+.2f} {zb:+.2f} | {v}")
    # per-delta check (вторичный, информация)
    for i, d in enumerate(DELTAS):
        sigd = sigma_cell(Ph[i], per_d[i], sys, n=N_DELTA)
        results[c][f"z_d{i+1}"] = z(Ph[i], per_d[i], sigd)

nm = [c for c in results if results[c]['P_hat'] == 0.0]
print()
print("КОНТИНГЕНЦИЯ (а): P_hat=0 ячеек:", nm if nm else "нет")
print()
print("=== ВЕРДИКТЫ ===")
ok = [c for c in results if results[c]['verdict'] == 'PASS']
print(f"PjQ1 ГЛАВНЫЙ (C-EX): {len(ok)}/7 PASS" + ("" if len(ok)==7 else f" (FAIL: {[c for c in results if results[c]['verdict']=='FAIL']})"))
bm2_ok = [c for c in results if abs(results[c]['z_bm2']) <= 3.0]
bm_ok = [c for c in results if abs(results[c]['z_bm']) <= 3.0]
print(f"PjQ2 лестница: C-BM2 держится на {len(bm2_ok)}/7 {sorted(bm2_ok)}, C-BM на {len(bm_ok)}/7 {sorted(bm_ok)}")
if len(bm2_ok) >= 6:
    print("  PjQ2-вердикт (а): моментов достаточно, форма закона НЕважна")
elif len(bm2_ok) <= 2 and len(ok) == 7:
    print("  PjQ2-вердикт (б): важна ФОРМА закона приращения (log-сжатие), профиль НЕ гауссов; C-EX — единственная точная ступень")
else:
    print("  PjQ2-вердикт: промежуточный — карта ступеней в FINDING")
j67 = all(results[c]['verdict'] == 'PASS' for c in (6,7))
order67 = results[7]['P_hat'] > 0.0288 > results[6]['P_hat']
print(f"PjQ3 gb-структура: J6/J7 в PjQ1: {'PASS' if j67 else 'FAIL'}; порядок P(0.12,0.8)>P(0.12,0.4)=0.0288>P(0.12,0.2): {'ПОДТВЕРЖДЁН' if order67 else 'НАРУШЕН'}")
mono = all(results[a]['P_hat'] > results[b]['P_hat'] for a, b in ((1,2),(2,3),(3,4),(4,5)))
print(f"PjQ4 монотонность J1>J2>J3>J4>J5: {'PASS' if mono else 'FAIL'} " +
      "(" + " > ".join(f"{results[c]['P_hat']:.5f}" for c in (1,2,3,4,5)) + ")")
print()
print("per-delta z (вторично, n=5000):")
for c in sorted(results):
    r = results[c]
    print(f"  J{c}: {r['z_d1']:+.2f} {r['z_d2']:+.2f} {r['z_d3']:+.2f}")
