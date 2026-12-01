#!/usr/bin/env python3
# analyze_dq7i.py v2 — D-Q7i: предрегистрированные критерии PiQ0-PiQ6 + ПОПРАВКА-1 (PREREG-DQ7i.md).
# Урок 20: outcome трёхзначен (0=дожил, 1=m<0.2, 2=m>3.0); S = доля(outcome==0).
# ПОПРАВКА-1: уровни по ПРАВОМУ пересечению (падающая ветвь); ячейки P<0.15 => NOT-MEASURED (w=None);
# PiQ2 дополнен {0.09,0.12}; PiQ3 held-out {0.0025,0.005,0.08,0.09,0.12}; PiQ4 {0.005,0.09,0.12}.
import sys, math

PLATEAU = [0.0005, 0.001, 0.0015]
CELLS = {
    1: (0.01, 0.2, 0.05), 2: (0.01, 0.4, 0.025), 3: (0.0025, 0.4, 0.00625),
    4: (0.005, 0.4, 0.0125), 5: (0.02, 0.4, 0.05), 6: (0.04, 0.4, 0.1),
    7: (0.08, 0.4, 0.2), 8: (0.16, 0.4, 0.4),
    9: (0.01, 0.1, 0.1), 10: (0.01, 0.8, 0.0125),
    11: (0.09, 0.4, 0.225), 12: (0.12, 0.4, 0.3),
}
W_DQ7H = {1: 0.000968, 2: 0.000936, 3: 0.000234}
def M0(p): return 0.09540 * p
def C1(p): return 0.04651 * p ** 0.8378
def C2(p): return 0.09457 * p if p <= 0.02 else 0.00193 * (p / 0.02) ** 0.7567
def EDGE(gb): return (0.98 + gb) * 0.0044894
def sig(pred): return max(0.00005, 0.05 * pred)
NM = 0.15  # контингенция (а)

def load(path):
    agg = {}
    with open(path) as f:
        f.readline()
        for line in f:
            c = line.split(',')
            cell = int(c[0]); delta = float(c[10]); out = int(c[8])
            k = (cell, round(delta, 7))
            a = agg.setdefault(k, [0, 0, 0])
            a[0] += 1
            if out == 0: a[1] += 1
            elif out == 1: a[2] += 1
    return agg

def curve(agg, cell):
    return sorted((d, a[1] / a[0]) for (cc, d), a in agg.items() if cc == cell)

def level_right(pts, lvl):
    # ПРАВОЕ пересечение (ПОПРАВКА-1): скан справа налево, падающая ветвь края
    for i in range(len(pts) - 1, 0, -1):
        d2, s2 = pts[i]; d1, s1 = pts[i - 1]
        if (s2 - lvl) * (s1 - lvl) <= 0 and s1 != s2:
            return d1 + (d2 - d1) * (lvl - s1) / (s2 - s1)
    return None

def stats(agg, cell):
    pts = curve(agg, cell)
    if not pts: return None
    plat = [s for d, s in pts if any(abs(d - x) < 1e-9 for x in PLATEAU)]
    P = sum(plat) / len(plat) if plat else float('nan')
    if P < NM or P != P:
        return P, None, None, pts, True
    d75 = level_right(pts, 0.75 * P); d25 = level_right(pts, 0.25 * P); d50 = level_right(pts, 0.5 * P)
    w = (d25 - d75) if (d75 is not None and d25 is not None) else None
    return P, w, d50, pts, (w is None)

def main():
    mode = sys.argv[1]; path = sys.argv[2]
    agg = load(path)
    res = {}
    for cell in sorted(CELLS):
        st = stats(agg, cell)
        if st is None: print(f"cell {cell}: НЕТ ДАННЫХ"); continue
        P, w, d50, pts, nm = st
        p, gb, m = CELLS[cell]
        res[cell] = (P, w, d50, nm)
        ws = "None" if w is None else f"{w:.6f}"
        print(f"cell {cell}: p={p} gb={gb} m={m}  P={P:.4f}  w={ws}{'  [NOT-MEASURED]' if nm else ''}  d_center={d50 if d50 is None else round(d50, 5)}  edge_pred={EDGE(gb):.5f}  pts={len(pts)}")
        if mode == 'dev':
            step = max(1, len(pts) // 12)
            print("   ", " ".join(f"{d:.4f}:{s:.2f}" for d, s in pts[::step]))
    if mode == 'dev':
        print("\nВКЛЮЧЕНИЕ в подтверждающий (dev-P >= 0.15):")
        for cell in sorted(CELLS):
            print(f"  cell {cell} ({CELLS[cell][0]}): P={res[cell][0]:.3f} -> {'ДА' if res[cell][0] >= NM else 'НЕТ (NOT-MEASURED)'}")
        return
    ok = lambda z: abs(z) <= 3.0
    mp = {0.0025: 3, 0.005: 4, 0.01: 2, 0.02: 5, 0.04: 6, 0.08: 7, 0.09: 11, 0.12: 12, 0.16: 8}
    def W(p):
        c = mp[p]
        return None if res[c][3] else res[c][1]
    print("\n--- PiQ0: бит-точная реплика dq7h (|dw| <= 0.000005) ---")
    piq0 = True
    for c in [1, 2, 3]:
        w = res[c][1]; dw = (w - W_DQ7H[c]) if w is not None else float('nan')
        good = w is not None and abs(dw) <= 0.000005
        piq0 = piq0 and good
        print(f"  cell {c}: w={w:.6f} vs dq7h {W_DQ7H[c]:.6f}  dw={dw:+.7f} {'OK' if good else 'FAIL'}")
    print(f"  PiQ0 {'PASS' if piq0 else 'FAIL'}")
    print("\n--- PiQ1: M0 на низких p {0.0025,0.005,0.01,0.02}, |z|<=3 ---")
    piq1 = True
    for p in [0.0025, 0.005, 0.01, 0.02]:
        w = W(p)
        if w is None: print(f"  p={p}: NOT-MEASURED"); piq1 = False; continue
        pr = M0(p); z = (w - pr) / sig(pr)
        print(f"  p={p}: w={w:.6f} M0={pr:.6f} z={z:+.2f}"); piq1 = piq1 and ok(z)
    print(f"  PiQ1 {'PASS' if piq1 else 'FAIL'}")
    print("\n--- PiQ2: M0 на высоких p {0.04,0.08,0.09,0.12} (карта применимости, без критерия) ---")
    first_fail = None
    for p in [0.04, 0.08, 0.09, 0.12]:
        w = W(p)
        if w is None: print(f"  p={p}: NOT-MEASURED"); continue
        pr = M0(p); z = (w - pr) / sig(pr)
        print(f"  p={p}: w={w:.6f} M0={pr:.6f} z={z:+.2f}")
        if abs(z) > 3 and first_fail is None: first_fail = p
    print(f"  p* (первое |z|>3) = {first_fail}")
    print("\n--- PiQ3: C1 held-out {0.0025,0.005,0.08,0.09,0.12}, |z|<=3 ---")
    piq3 = True; n3 = 0
    for p in [0.0025, 0.005, 0.08, 0.09, 0.12]:
        w = W(p)
        if w is None: print(f"  p={p}: NOT-MEASURED (исключена)"); continue
        pr = C1(p); z = (w - pr) / sig(pr); n3 += 1
        print(f"  p={p}: w={w:.6f} C1={pr:.6f} z={z:+.2f}"); piq3 = piq3 and ok(z)
    print(f"  PiQ3 {'PASS' if piq3 else 'FAIL'} (точек: {n3})")
    print("\n--- PiQ4: C2 на {0.005,0.09,0.12}, |z|<=3 И PiQ3 FAIL ---")
    piq4 = (not piq3); n4 = 0
    for p in [0.005, 0.09, 0.12]:
        w = W(p)
        if w is None: print(f"  p={p}: NOT-MEASURED (исключена)"); continue
        pr = C2(p); z = (w - pr) / sig(pr); n4 += 1
        print(f"  p={p}: w={w:.6f} C2={pr:.6f} z={z:+.2f}"); piq4 = piq4 and ok(z)
    piq4 = piq4 and n4 > 0
    print(f"  PiQ4 {'PASS' if piq4 else 'FAIL'} (точек: {n4})")
    print("\n--- PiQ5: m-инвариантность при p=0.01 (ячейки 9,2,1,10; m=0.1/0.025/0.05/0.0125) ---")
    ws = {}
    for c, m in [(9, 0.1), (2, 0.025), (1, 0.05), (10, 0.0125)]:
        if not res[c][3]: ws[m] = res[c][1]
    for m in sorted(ws): print(f"  m={m}: w={ws[m]:.6f}")
    if len(ws) == 4:
        wbar = sum(ws.values()) / 4
        spread = max(abs(w - wbar) for w in ws.values())
        trend = abs(ws[0.1] - ws[0.0125])
        print(f"  wbar={wbar:.6f} max|dw|={spread:.6f} (плоскость <=0.00020)  |w(0.1)-w(0.0125)|={trend:.6f} (зависимость >0.00040)")
        verdict5 = 'H5a PASS (плоскость)' if spread <= 0.00020 else ('H5b: m-ЗАВИСИМОСТЬ' if trend > 0.00040 else 'НЕОДНОЗНАЧНО')
        print(f"  PiQ5 {verdict5}")
    else:
        print("  PiQ5: НЕ ВЫЧИСЛЕНО (есть NOT-MEASURED в свипе)")
    print("\n--- PiQ6: позиция края (0 параметров), |d_center - edge_pred| <= 0.0012 ---")
    piq6 = True
    for c in sorted(CELLS):
        p, gb, m = CELLS[c]
        if res[c][3] or res[c][2] is None:
            print(f"  cell {c} (p={p},gb={gb}): NOT-MEASURED / край не измерим"); continue
        dev = res[c][2] - EDGE(gb)
        good = abs(dev) <= 0.0012; piq6 = piq6 and good
        print(f"  cell {c} (p={p},gb={gb}): d_center={res[c][2]:.5f} pred={EDGE(gb):.5f} dev={dev:+.5f} {'OK' if good else 'OUT'}")
    dcs = [res[c][2] for c in [2, 3, 4, 5, 6, 7, 11, 12] if not res[c][3] and res[c][2] is not None]
    if len(dcs) >= 2:
        print(f"  p-независимость края (gb=0.4, {len(dcs)} линий p): разбег d_center = {max(dcs)-min(dcs):.5f} (допуск 0.0012)")
    print(f"  PiQ6 {'PASS' if piq6 else 'FAIL'}")
    print("\n--- Локальные экспоненты (единый протокол, gb=0.4) ---")
    seq = [(p, mp[p]) for p in [0.0025, 0.005, 0.01, 0.02, 0.04, 0.08, 0.09, 0.12] if not res[mp[p]][3]]
    for i in range(len(seq) - 1):
        (p1, c1), (p2, c2) = seq[i], seq[i + 1]
        w1, w2 = res[c1][1], res[c2][1]
        print(f"  [{p1}-{p2}]: alpha_loc = {math.log(w2/w1)/math.log(p2/p1):.3f}   w/p: {w1/p1:.4f} -> {w2/p2:.4f}")
    print("\n--- Профиль вымирания p=0.16 (cell 8, NOT-MEASURED, дескриптив) ---")
    pts = curve(agg, 8)
    step = max(1, len(pts) // 12)
    print("   ", " ".join(f"{d:.4f}:{s:.3f}" for d, s in pts[::step]))
    print("\n--- f_bottom по ячейкам (доля смертей снизу среди смертей, дескриптив) ---")
    for c in sorted(CELLS):
        p, gb, m = CELLS[c]
        n = s_ = low = 0
        for d, a in [(d, a) for (cc, d), a in agg.items() if cc == c]:
            n += a[0]; s_ += a[1]; low += a[2]
        deaths = n - s_
        print(f"  cell {c} (p={p}): deaths={deaths} f_bottom={low/deaths:.3f}" if deaths else f"  cell {c}: без смертей")

if __name__ == '__main__':
    main()
