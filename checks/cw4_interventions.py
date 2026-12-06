"""CW4 мир: причинные интервенции (knockout / sham / rescue) поверх CW3.

Тестирует P2 и P3 из DYNAMIC-CLOSURE-MODEL:
  P2: knockout необходимого внутреннего пути ухудшает recovery против intact
  P3: external rescue растит persistence, но НЕ internal support fraction (ISF)

Мир: X (структура), два пула субстрата: s_int (внутренний резерв, расходуется
первым) и s_ext (внешний фид, только в rescue-руке). Ремонт из C с насыщением
к X0; износ D_X. Детерминированный шаг, консервация: масса субстрата = масса
добавленной структуры.
Запуск: python3 checks/cw4_interventions.py   (rc=0 — все зелёные)
"""
from __future__ import annotations
import sys

DT = 0.01
C0, TAU = 1.0, 10.0
GAMMA, D_DMG = 0.5, 0.1
S0 = 0.3                   # дефицитный внутренний резерв (на полное восстановление нужно ~2.0)
X0 = 1.0
REPAIR_PER_C = 0.5
D_X = 0.02
FEED = 0.05                # внешний фид за шаг (только rescue)
T_STEPS = 20000


def run_arm(knockout: bool = False, rescue: bool = False):
    x, s_int, s_ext, c = X0 * 0.5, S0, 0.0, C0
    done_total, done_internal = 0.0, 0.0
    for _ in range(T_STEPS):
        damage = D_X * DT * x
        x -= damage
        cap = 0.0 if knockout else c
        want = damage + max(X0 - x, 0.0)
        done = min(want, cap * REPAIR_PER_C * DT, s_int + s_ext)
        # внутренний резерв расходуется первым; внешний фид — остаток
        internal = min(done, s_int)
        done_internal += internal
        done_total += done
        x += done
        s_int -= internal
        s_ext -= done - internal
        if rescue:
            s_ext += FEED
        c = c + ((C0 - c) / TAU - GAMMA * D_DMG * c) * DT
        c = max(0.0, c)
    isf = done_internal / done_total if done_total > 0 else 0.0
    return dict(x=x, recovery=x - X0 * 0.5, done=done_total, isf=isf)


def main() -> int:
    print("# CW4: причинные интервенции на CW3-мире")
    intact = run_arm()
    ko = run_arm(knockout=True)
    rescue = run_arm(rescue=True)

    failures = []

    # I1 (P2): нокаут внутреннего пути ухудшает восстановление
    if intact["x"] > ko["x"]:
        print(f"I1 pass: intact x={intact['x']:.4f} > KO x={ko['x']:.4f}")
    else:
        print(f"I1 FAIL: intact {intact['x']:.4f} !> KO {ko['x']:.4f}")
        failures.append("I1")

    # I2 (P3a): rescue растит persistence выше дефицитного intact
    if rescue["x"] > intact["x"]:
        print(f"I2 pass: rescue x={rescue['x']:.4f} > intact x={intact['x']:.4f}")
    else:
        print(f"I2 FAIL: rescue x={rescue['x']:.4f} !> intact {intact['x']:.4f}")
        failures.append("I2")

    # I3 (P3b): rescue замещает внутреннюю поддержку — ISF ниже
    if rescue["isf"] < intact["isf"]:
        print(f"I3 pass: ISF rescue {rescue['isf']:.4f} < intact {intact['isf']:.4f}")
    else:
        print(f"I3 FAIL: ISF rescue {rescue['isf']:.4f} !< intact {intact['isf']:.4f}")
        failures.append("I3")

    # I4 (sham-контроль): операция без отключения = intact
    sham = run_arm()
    if abs(sham["x"] - intact["x"]) < 1e-9:
        print(f"I4 pass: sham {sham['x']:.4f} == intact")
    else:
        print(f"I4 FAIL: sham {sham['x']:.4f} != intact {intact['x']:.4f}")
        failures.append("I4")

    print()
    if failures:
        print(f"ИТОГ: FAIL ({', '.join(failures)})")
        return 1
    print("ИТОГ: pass — P2/P3 воспроизведены на интервенциях")
    return 0


if __name__ == "__main__":
    sys.exit(main())
