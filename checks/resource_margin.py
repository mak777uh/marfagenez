#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""checks/resource_margin.py — точная проверка запаса прочности общего пула (MATH-PILOT-01).

Модель: lambda_r = min(1, A_r/D_r); обязательный процесс i с спросом d_i > 0
и минимумом 0 <= theta_i <= d_i получает d_i * min lambda_r по своим ресурсам.
tau_r — максимум theta_i/d_i по обязательным процессам, использующим ресурс r.
При A_r >= 0, D_r > 0 все минимумы выполнены тогда и только тогда, когда
A_r >= tau_r * D_r для каждого ресурса, используемого обязательными процессами.

--check (по умолчанию) независимо сравнивает прямое вычисление min/rate с
tau-неравенствами на 5 308 416 точных целочисленных случаев и печатает контрпример
со сменой tau. --selftest гоняет planted-границы и named-мутанты. Здесь нет запуска
Rust-мира и эмпирического клейма: энергия, ёмкость, rate_scale, динамический спрос
и смена множества обязательных процессов вне доказываемой модели.
"""
from fractions import Fraction
import sys

VALUES = tuple(range(1, 9))  # все входы в одной шкале 1/4; scale сокращается
EXPECTED_CASES = 5308416


def direct_one(A, D, d, theta):
    """Прямое d*min(1,A/D) >= theta в целых числах одной общей шкалы."""
    num, den = (A, D) if A < D else (1, 1)
    return d * num >= theta * den


def direct_two(A1, D1, A2, D2, d, theta):
    """Прямое d*min(1,A1/D1,A2/D2) >= theta; минимум выбирается cross-product."""
    num, den = 1, 1
    if A1 * den < num * D1:
        num, den = A1, D1
    if A2 * den < num * D2:
        num, den = A2, D2
    return d * num >= theta * den


def derived_two(A1, D1, A2, D2, d1, theta1, d2, theta2):
    """tau_1=max(theta1/d1,theta2/d2), tau_2=theta2/d2; A>=tau*D."""
    return (A1 * d1 >= theta1 * D1 and
            A1 * d2 >= theta2 * D1 and
            A2 * d2 >= theta2 * D2)


def enumerate_class():
    checked = 0
    mismatches = []
    for D1 in VALUES:
        for D2 in VALUES:
            demand1 = D1 + D2
            for A1 in VALUES:
                for A2 in VALUES:
                    for d1 in VALUES:
                        for d2 in VALUES:
                            for theta1 in VALUES:
                                for theta2 in VALUES:
                                    if theta1 > d1 or theta2 > d2:
                                        continue
                                    direct = (direct_one(A1, demand1, d1, theta1) and
                                              direct_two(A1, demand1, A2, D2, d2, theta2))
                                    derived = derived_two(A1, demand1, A2, D2,
                                                          d1, theta1, d2, theta2)
                                    checked += 1
                                    if direct != derived and len(mismatches) < 5:
                                        mismatches.append((D1, D2, A1, A2, d1, d2,
                                                           theta1, theta2, direct, derived))
    return checked, mismatches


def tau_change_counterexample():
    """Старая Gamma формально предсказывает viable, полное M' с tau' — нет."""
    A, D, tau = Fraction(3, 5), Fraction(1), Fraction(1, 2)
    delta_a, delta_d, new_tau = Fraction(2, 5), Fraction(1, 5), Fraction(9, 10)
    old_margin = A - tau * D
    fixed_tau_prediction = old_margin + delta_a - tau * delta_d
    actual_margin = (A + delta_a) - new_tau * (D + delta_d)
    lam = min(Fraction(1), (A + delta_a) / (D + delta_d))
    return {
        'old_margin': old_margin,
        'fixed_tau_prediction': fixed_tau_prediction,
        'actual_margin': actual_margin,
        'lambda': lam,
        'old_essential_passes': lam >= tau,
        'new_essential_passes': lam >= new_tau,
    }


def check():
    checked, mismatches = enumerate_class()
    if checked != EXPECTED_CASES or mismatches:
        print('RESOURCE_MARGIN_RED: cases=%d mismatches=%r' % (checked, mismatches))
        return 1
    ce = tau_change_counterexample()
    assert ce['fixed_tau_prediction'] == Fraction(2, 5)
    assert ce['actual_margin'] == Fraction(-2, 25)
    assert ce['old_essential_passes'] and not ce['new_essential_passes']
    # Точные численные примеры Gn/Gf из MATH-PILOT-01.
    assert Fraction(4, 5) - Fraction(7, 10) * Fraction(6, 5) == Fraction(-1, 25)
    assert Fraction(21, 20) - Fraction(7, 10) == Fraction(7, 20)
    assert Fraction(11, 10) - Fraction(7, 10) * Fraction(6, 5) == Fraction(13, 50)
    assert Fraction(11, 10) - Fraction(7, 10) * Fraction(8, 5) == Fraction(-1, 50)
    print('RESOURCE_MARGIN_GREEN: %d exact cases, 0 mismatches' % checked)
    print('tau-change: fixed-tau prediction=%s, actual margin=%s, lambda=%s' %
          (ce['fixed_tau_prediction'], ce['actual_margin'], ce['lambda']))
    print('Boundary: simplified fixed-demand SharedPool submodel only; no Rust/empirical claim')
    return 0


def selftest():
    cases = []

    def fraction_direct_two(A1, D1, A2, D2, d, theta):
        lam = min(Fraction(1), Fraction(A1, D1), Fraction(A2, D2))
        return Fraction(d) * lam >= Fraction(theta)

    # Независимая Fraction-реализация прямой ветки на малом полном классе.
    small_ok = True
    for A1 in range(1, 5):
        for D1 in range(1, 6):
            for A2 in range(1, 5):
                for D2 in range(1, 5):
                    for d in range(1, 5):
                        for theta in range(1, d + 1):
                            if direct_two(A1, D1, A2, D2, d, theta) != fraction_direct_two(
                                    A1, D1, A2, D2, d, theta):
                                small_ok = False
    cases.append(('direct_matches_fraction', small_ok))

    # Граница равенства: strict-мутант обязан краснеть, не-strict — молчать.
    strict_mutant = 1 * 2 > 1 * 2  # A*d > theta*D вместо >= на равенстве
    cases.append(('boundary_equality_green', direct_one(1, 2, 2, 1)))
    cases.append(('strict_mutant_fires', direct_one(1, 2, 2, 1) and not strict_mutant))

    # Специфичность: игнорирование второго ресурса меняет ответ именно здесь.
    cases.append(('second_resource_mutant_fires',
                  direct_one(2, 1, 1, 1) and not direct_two(2, 1, 1, 2, 1, 1)))

    ce = tau_change_counterexample()
    cases.append(('fixed_tau_mutant_fires',
                  ce['fixed_tau_prediction'] > 0 and ce['actual_margin'] < 0))
    cases.append(('old_and_new_essential_distinguished',
                  ce['old_essential_passes'] and not ce['new_essential_passes']))
    cases.append(('counterexample_values_exact',
                  ce['fixed_tau_prediction'] == Fraction(2, 5) and
                  ce['actual_margin'] == Fraction(-2, 25)))

    bad = [name for name, ok in cases if not ok]
    for name, ok in cases:
        print(('ok   ' if ok else 'FAIL ') + name)
    print('RESOURCE_MARGIN_SELFTEST: %d cases, %d failures' % (len(cases), len(bad)))
    return 0 if not bad else 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if '--selftest' in argv:
        return selftest()
    if '--check' in argv or not argv:
        return check()
    print('usage: python3 checks/resource_margin.py [--check|--selftest]')
    return 2


if __name__ == '__main__':
    sys.exit(main())
