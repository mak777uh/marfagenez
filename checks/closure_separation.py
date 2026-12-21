#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""checks/closure_separation.py — exact finite COT/RAF/MassMaintaining/step separation.

Q-192 / MATH-PILOT-02. Reuses organization.py and closure_algebra.py.
Dynamic proxy evaluates the full reached carrier under Lean step, not Rust/SurvivesStep.
Status: Derived + Computationally verified on the declared finite classes only.
DynamicOrg is a full-carrier reachability proxy, not perturbation robustness or RAF-core bootstrap.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import pathlib
import sys
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'checks'))
import organization as org  # noqa: E402
import closure_algebra as exact_lp  # noqa: E402

_SOLVER_MISMATCHES = 0


def subsets(items, max_size, nonempty=False):
    items = tuple(items)
    out = []
    for size in range(0 if not nonempty else 1, min(max_size, len(items)) + 1):
        out.extend(frozenset(x) for x in itertools.combinations(items, size))
    return out


def reaction_types(molecules):
    """Support-level reactions; each molecule occurs at most once per side."""
    ins = subsets(molecules, 2)
    outs = subsets(molecules, 2, nonempty=True)
    cats = subsets(molecules, 1)
    return [(i, o, c) for i in ins for o in outs for c in cats]


def network_count(type_count, max_reactions):
    return sum(math.comb(type_count, k) for k in range(1, max_reactions + 1))


def make_net(molecules, food, reactions):
    return {
        'molecules': list(molecules),
        'food': list(food),
        'reactions': [
            {'name': f'r{j}', 'inputs': sorted(i), 'outputs': sorted(o), 'catalysts': sorted(c)}
            for j, (i, o, c) in enumerate(reactions)
        ],
    }


def enabled(reaction, carrier):
    return all(m in carrier for m in reaction['inputs']) and all(m in carrier for m in reaction['catalysts'])


def step(net, carrier):
    """Direct support mirror of Lean Organization.lean:504-505 (step), :489-490 (prods), :510-516 (closed_iff_prods)."""
    carrier = frozenset(carrier)
    produced = {m for r in net['reactions'] if enabled(r, carrier) for m in r['outputs']}
    return carrier | produced


def mm_rows(net, carrier):
    """Lean MassMaintaining on the support-level class, disabled fluxes fixed to zero."""
    carrier = frozenset(carrier)
    active = [r for r in net['reactions'] if enabled(r, carrier)]
    rows, rhs = [], []
    for j in range(len(active)):
        row = [Fraction(0)] * len(active)
        row[j] = Fraction(-1)  # -v_j <= -1, so v_j >= 1
        rows.append(row)
        rhs.append(Fraction(-1))
    for molecule in sorted(carrier):
        row = []
        for r in active:
            consumed = r['inputs'].count(molecule)
            produced = r['outputs'].count(molecule)
            row.append(Fraction(consumed - produced))
        rows.append(row)  # consumption - production <= 0
        rhs.append(Fraction(0))
    return active, rows, rhs


def solve_square(matrix, rhs):
    """Exact Fraction Gaussian elimination; None for a singular active set."""
    n = len(rhs)
    a = [list(map(Fraction, row)) + [Fraction(rhs[i])] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = next((r for r in range(col, n) if a[r][col] != 0), None)
        if pivot is None:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        a[col] = [x / scale for x in a[col]]
        for r in range(n):
            if r == col or a[r][col] == 0:
                continue
            scale = a[r][col]
            a[r] = [a[r][c] - scale * a[col][c] for c in range(n + 1)]
    return [a[i][-1] for i in range(n)]


def vertex_witness(rows, rhs, variables):
    """Independent exact solver B: enumerate vertices of the pointed feasible region."""
    if variables == 0:
        return []
    for active_indices in itertools.combinations(range(len(rows)), variables):
        matrix = [rows[i] for i in active_indices]
        values = [rhs[i] for i in active_indices]
        witness = solve_square(matrix, values)
        if witness is None:
            continue
        if all(sum((row[j] * witness[j] for j in range(variables)), Fraction(0)) <= rhs[i]
               for i, row in enumerate(rows)):
            return witness
    return None


def integer_certificate(net, carrier, active, witness):
    """Scale a rational witness to Int and verify the original Lean predicate directly."""
    if not active:
        return []
    denominator = 1
    for value in witness:
        denominator = math.lcm(denominator, value.denominator)
    vector = [int(value * denominator) for value in witness]
    assert all(v > 0 for v in vector)
    by_name = {r['name']: v for r, v in zip(active, vector)}
    for r in net['reactions']:
        value = by_name.get(r['name'], 0)
        if enabled(r, carrier):
            assert value > 0
        else:
            assert value == 0
    for molecule in carrier:
        consumed = sum(by_name.get(r['name'], 0) * r['inputs'].count(molecule) for r in net['reactions'])
        produced = sum(by_name.get(r['name'], 0) * r['outputs'].count(molecule) for r in net['reactions'])
        assert consumed <= produced, (molecule, consumed, produced)
    return vector


def mass_maintaining(net, carrier):
    """Return (verdict, witness, integer certificate); two solvers must agree."""
    active, rows, rhs = mm_rows(net, carrier)
    if not active:
        return True, [], []
    solver_a = exact_lp.feasible(rows, rhs)
    witness = vertex_witness(rows, rhs, len(active))
    solver_b = witness is not None
    global _SOLVER_MISMATCHES
    if solver_a != solver_b:
        _SOLVER_MISMATCHES += 1
        raise AssertionError(f'MassMaintaining solver mismatch: A={solver_a}, B={solver_b}, net={net}, C={carrier}')
    if not solver_a:
        return False, None, None
    certificate = integer_certificate(net, carrier, active, witness)
    return True, witness, certificate


def raf_witness(net):
    """Return a nonempty R' subset accepted by raf_source, or None."""
    names = [r['name'] for r in net['reactions']]
    for size in range(1, len(names) + 1):
        for subset in itertools.combinations(names, size):
            if org.raf_source(net, list(subset))['RAF']:
                return subset
    return None


def dynamic_states(net, initial):
    """Full reached carriers S_k; no arbitrary Organization subset is selected."""
    state = frozenset(initial)
    states = [state]
    for _ in range(len(net['molecules']) + 1):
        nxt = step(net, state)
        if nxt == state:
            return states
        states.append(nxt)
        state = nxt
    raise AssertionError(f'step did not reach a fixpoint: {net}, {initial}, {states}')


def rank_for(net, food, carrier=()):
    return (len(net['reactions']), len(net['molecules']), len(food), len(carrier),
            tuple(sorted(net['molecules'])), tuple(sorted(food)), tuple(sorted(carrier)))


def witness(net, food, carrier=None, states=None, extra=None):
    out = {
        'molecules': net['molecules'], 'food': list(food),
        'reactions': net['reactions'],
    }
    if carrier is not None:
        out['carrier'] = sorted(carrier)
    if states is not None:
        out['states'] = [sorted(s) for s in states]
    if extra:
        out.update(extra)
    return out


def evaluate(net, food, class_name, counters, witnesses):
    molecules = net['molecules']
    carriers = [frozenset(c) for c in subsets(molecules, len(molecules))]
    data = {}
    for carrier in carriers:
        closed = org.closed(net, carrier)
        self_maintaining = org.self_maintaining(net, carrier)
        organization = org.organization(net, carrier)
        mass, rational, certificate = mass_maintaining(net, carrier)
        data[carrier] = {
            'closed': closed, 'self': self_maintaining, 'org': organization,
            'mass': mass, 'rational': rational, 'certificate': certificate,
        }
        counters['carrier_cases'] += 1
        counters['dual_mm'] += 1
        base = rank_for(net, food, carrier)
        if organization and not mass:
            counters['org_not_mass'] += 1
            if carrier:
                consider(witnesses, 'org_not_mass', base, witness(net, food, carrier))
        if mass and not organization:
            counters['mass_not_org'] += 1
            if not carrier:
                counters['mass_not_org_empty_carrier'] = counters.get('mass_not_org_empty_carrier', 0) + 1
            else:
                consider(witnesses, 'mass_not_org', base, witness(net, food, carrier))
        if closed and not self_maintaining:
            counters['closed_not_self'] += 1
            if carrier:
                consider(witnesses, 'closed_not_self', base, witness(net, food, carrier))
        if mass and not closed:
            counters['mass_not_closed'] += 1
            if carrier:
                consider(witnesses, 'mass_not_closed', base, witness(net, food, carrier))
        if mass and not self_maintaining:
            counters['mass_not_self'] = counters.get('mass_not_self', 0) + 1
            consider(witnesses, 'mass_not_self', base, witness(net, food, carrier))

    raf = raf_witness(net)
    counters['raf_cases'] += 1
    if raf is not None:
        counters['raf_exists'] += 1
    states = dynamic_states(net, food)
    dynamic_org = [bool(s) and data[s]['org'] for s in states]
    dynamic_mass = [data[s]['mass'] for s in states]
    for k, value in enumerate(dynamic_org):
        if value:
            assert all(dynamic_org[k:]), (net, food, states, dynamic_org)
            assert states[k] == states[-1], (net, food, states, k)
    counters['dynamic_cases'] += len(states)
    minimum = next((k for k, value in enumerate(dynamic_org) if value), None)
    dynamic_key = f'dynamic_min_{minimum if minimum is not None else "never"}'
    counters[dynamic_key] = counters.get(dynamic_key, 0) + 1
    fix = states[-1]
    fix_org = dynamic_org[-1]
    fix_mass = dynamic_mass[-1]
    if not data[fix]['closed']:
        counters['fix_not_closed'] = counters.get('fix_not_closed', 0) + 1
        consider(witnesses, 'fix_not_closed', rank_for(net, food, fix), witness(net, food, fix, states))
    org_carriers = [c for c in carriers if c and data[c]['org']]
    if not org_carriers:
        counters['pairs_without_nonempty_org'] += 1
        consider(witnesses, 'pairs_without_nonempty_org', rank_for(net, food), witness(net, food))
    active_org_carriers = [c for c in org_carriers if data[c]['certificate']]
    base = rank_for(net, food, fix)
    if org_carriers and not fix_org:
        counters['static_org_not_dynamic_fix'] += 1
        if not active_org_carriers:
            counters['static_org_not_dynamic_fix_zero_enabled'] = counters.get('static_org_not_dynamic_fix_zero_enabled', 0) + 1
        else:
            consider(witnesses, 'static_org_not_dynamic_fix', base,
                     witness(net, food, fix, states, {'static_carrier': sorted(active_org_carriers[0])}))
    if raf is not None and not fix_org:
        for carrier in active_org_carriers:
            if data[carrier]['mass']:
                counters['org_mass_raf_not_dynamic_fix'] += 1
                consider(witnesses, 'org_mass_raf_not_dynamic_fix', rank_for(net, food, carrier),
                         witness(net, food, carrier, states, {'raf': list(raf)}))
                break
        if not active_org_carriers and any(data[c]['mass'] for c in org_carriers):
            counters['org_mass_raf_not_dynamic_fix_zero_enabled'] = counters.get('org_mass_raf_not_dynamic_fix_zero_enabled', 0) + 1
    if fix_org and raf is None:
        counters['dynamic_fix_not_raf'] += 1
        consider(witnesses, 'dynamic_fix_not_raf', base, witness(net, food, fix, states))
    if fix_org and not fix_mass:
        counters['dynamic_org_not_mass'] += 1
        consider(witnesses, 'dynamic_org_not_mass', base, witness(net, food, fix, states))
    if fix_mass and not fix_org:
        counters['dynamic_mass_not_org'] += 1
        if not fix:
            counters['dynamic_mass_not_org_empty_fix'] = counters.get('dynamic_mass_not_org_empty_fix', 0) + 1
        else:
            counters['dynamic_mass_not_org_nonempty_fix'] = counters.get('dynamic_mass_not_org_nonempty_fix', 0) + 1
            consider(witnesses, 'dynamic_mass_not_org_nonempty_fix', base, witness(net, food, fix, states))


def consider(witnesses, key, rank, value):
    if key not in witnesses or rank < witnesses[key][0]:
        witnesses[key] = (rank, value)


def run_class(class_name, molecules, max_reactions, foods, counters, witnesses):
    types = reaction_types(molecules)
    expected_types = 36 if len(molecules) == 2 else 168
    assert len(types) == expected_types, (class_name, len(types))
    expected_networks = network_count(len(types), max_reactions)
    counters[f'{class_name}_reaction_types'] = len(types)
    networks = 0
    for size in range(1, max_reactions + 1):
        for reactions in itertools.combinations(types, size):
            networks += 1
            net = make_net(molecules, (), reactions)
            for food in foods:
                net['food'] = list(food)
                evaluate(net, food, class_name, counters, witnesses)
    assert networks == expected_networks, (class_name, networks, expected_networks)
    counters[f'{class_name}_networks'] = networks


def new_counters():
    return {
        'carrier_cases': 0, 'dual_mm': 0, 'raf_cases': 0, 'raf_exists': 0,
        'dynamic_cases': 0, 'org_not_mass': 0, 'mass_not_org': 0,
        'closed_not_self': 0, 'mass_not_closed': 0,
        'static_org_not_dynamic_fix': 0, 'org_mass_raf_not_dynamic_fix': 0,
        'dynamic_fix_not_raf': 0, 'dynamic_org_not_mass': 0, 'dynamic_mass_not_org': 0,
        'pairs_without_nonempty_org': 0,
    }


def check(full=True):
    counters = new_counters()
    witnesses = {}
    run_class('A', ('F', 'A'), 3, [(), ('F',)], counters, witnesses)
    if full:
        run_class('B', ('F', 'A', 'B'), 2, [('F',)], counters, witnesses)
    counters['solver_mismatches'] = _SOLVER_MISMATCHES
    for key in ('mass_not_self', 'fix_not_closed', 'dynamic_mass_not_org_nonempty_fix'):
        counters.setdefault(key, 0)
    counters['derived_implication_violations'] = (
        counters['mass_not_self'] + counters['fix_not_closed']
        + counters['dynamic_mass_not_org_nonempty_fix']
        + abs(counters['mass_not_org'] - counters['mass_not_closed'])
        + counters['pairs_without_nonempty_org']
        + abs(counters['static_org_not_dynamic_fix'] - counters.get('dynamic_min_never', 0))
    )
    assert counters['derived_implication_violations'] == 0, counters
    return counters, {key: value[1] for key, value in witnesses.items()}


def expect(condition, message, failures):
    if not condition:
        failures.append(message)


def selftest():
    failures = []
    expect(len(reaction_types(('F', 'A'))) == 36, 'class A reaction types != 36', failures)
    expect(len(reaction_types(('F', 'A', 'B'))) == 168, 'class B reaction types != 168', failures)
    expect(network_count(36, 3) == 7806, 'class A network count != 7806', failures)
    expect(network_count(168, 2) == 14196, 'class B network count != 14196', failures)

    # Static organization + MassMaintaining + RAF, but no bootstrap from empty.
    auto = make_net(('A',), (), [(frozenset(), frozenset({'A'}), frozenset({'A'}))])
    mass, rational, certificate = mass_maintaining(auto, frozenset({'A'}))
    expect(org.organization(auto, ['A']), 'autocatalyst: Organization expected', failures)
    expect(mass and certificate, 'autocatalyst: MassMaintaining/Int certificate expected', failures)
    expect(raf_witness(auto) == ('r0',), 'autocatalyst: raf_source expected', failures)
    states = dynamic_states(auto, ())
    expect(all(not s for s in states), 'autocatalyst: empty initial state must be absorbing', failures)

    # Uncatalysed positive control: dynamic recovery without RAF.
    positive = make_net(('A',), (), [(frozenset(), frozenset({'A'}), frozenset())])
    states = dynamic_states(positive, ())
    expect(states == [frozenset(), frozenset({'A'})], f'positive control states: {states}', failures)
    expect(org.organization(positive, ['A']), 'positive control: Organization expected', failures)
    expect(raf_witness(positive) is None, 'positive control: RAF must be absent', failures)

    # Organization without MassMaintaining: catalytic cycle with a positive leak.
    cycle = make_net(('F', 'A'), (), [
        (frozenset({'F'}), frozenset({'A'}), frozenset({'A'})),
        (frozenset({'A'}), frozenset({'F'}), frozenset({'F'})),
        (frozenset({'A'}), frozenset(), frozenset()),
    ])
    expect(org.organization(cycle, ['F', 'A']), 'cycle: Organization expected', failures)
    mass, _, _ = mass_maintaining(cycle, frozenset({'F', 'A'}))
    expect(not mass, 'cycle: MassMaintaining must be infeasible', failures)

    # MassMaintaining without Closed/Organization: product leaves the carrier.
    leak = make_net(('F', 'A'), (), [(frozenset(), frozenset({'F'}), frozenset())])
    mass, _, certificate = mass_maintaining(leak, frozenset({'A'}))
    expect(mass and certificate, 'leak: MassMaintaining expected', failures)
    expect(not org.closed(leak, frozenset({'A'})), 'leak: Closed must fail', failures)
    expect(not org.organization(leak, ['A']), 'leak: Organization must fail', failures)

    # Revised full-carrier dynamics must not cherry-pick an inert singleton.
    inert = make_net(('F', 'A'), ('F',), [(frozenset({'F'}), frozenset({'A'}), frozenset())])
    expect(org.organization(inert, ['A']), 'inert singleton should be a static Organization', failures)
    states = dynamic_states(inert, ('F',))
    expect(not org.organization(inert, sorted(states[-1])), 'full reached carrier must not be Organization', failures)

    # Existing Lean step contract: second round adds e.
    chain = make_net(('a', 'd', 'e'), (), [
        (frozenset({'a'}), frozenset({'d'}), frozenset()),
        (frozenset({'a', 'd'}), frozenset({'e'}), frozenset()),
    ])
    states = dynamic_states(chain, ('a',))
    expect(states == [frozenset({'a'}), frozenset({'a', 'd'}), frozenset({'a', 'd', 'e'})],
           f'Lean chain step mismatch: {states}', failures)
    expect(states[1] != states[2] and 'e' in states[2] and 'e' not in states[1],
           'Lean step_second_round_adds mismatch', failures)

    # Existing Lean Organization fixtures remain aligned with organization.py.
    fixtures = {
        'rafNet': org.RAFNET,
        'rafNoCatalyst': org.RAFNO_CATALYST,
        'unionNet': org.UNIONNET,
    }
    for (name, carrier), expected in org.LEAN_VERDICTS.items():
        got = org.organization(fixtures[name], carrier.split(','))
        expect(got == expected['organization'], f'Lean fixture mismatch: {name} {carrier}', failures)
        mass_maintaining(fixtures[name], frozenset(carrier.split(',')))
    # --- Condition 1: rafNoInflow / foodNet Lean contract fixtures ---
    # Lean source: laws/Medium/Organization.lean — raf1 :116, raf2 :119, raf3 :122,
    # rafNoInflow :128 (= [raf1, raf2, raf3], NO inflow), fd1 :155, fd2 :158, foodNet :161,
    # subsets :164-166. Theorems: noinflow_closed :610, closed_not_selfmaintaining :617-620,
    # food_net_only_inert :577-579.
    raf_no_inflow = make_net(('food', 'a', 'b'), (), [
        (frozenset({'food'}), frozenset({'a'}), frozenset({'a'})),   # raf1 :116
        (frozenset({'a'}), frozenset({'b'}), frozenset({'b'})),      # raf2 :119
        (frozenset({'b'}), frozenset({'a'}), frozenset({'a'})),      # raf3 :122
    ])
    carrier_fab = frozenset({'food', 'a', 'b'})
    expect(org.closed(raf_no_inflow, carrier_fab),
           'noinflow_closed (Organization.lean:610): Closed(rafNoInflow,[food,a,b]) expected',
           failures)
    expect(not org.self_maintaining(raf_no_inflow, carrier_fab),
           'closed_not_selfmaintaining (Organization.lean:617): SelfMaintaining must FAIL '
           '(food is consumed by raf1 and never produced — no inflow)', failures)
    expect(not org.organization(raf_no_inflow, ['food', 'a', 'b']),
           'rafNoInflow [food,a,b] must NOT be an Organization (Closed without SelfMaintaining)',
           failures)

    food_net = make_net(('food', 'a', 'b'), (), [
        (frozenset({'food'}), frozenset({'a'}), frozenset()),        # fd1 :155 food->a
        (frozenset({'a'}), frozenset({'b'}), frozenset()),           # fd2 :158 a->b
    ])
    subsets8 = [frozenset(s) for s in [[], ['food'], ['a'], ['b'],
                                       ['food', 'a'], ['food', 'b'], ['a', 'b'],
                                       ['food', 'a', 'b']]]           # Lean subsets :164-166
    inert_ok = all(
        (not org.organization(food_net, sorted(s))) or
        all(not enabled(r, s) for r in food_net['reactions'])
        for s in subsets8)
    expect(inert_ok,
           'food_net_only_inert (Organization.lean:577): every Organization carrier of '
           'foodNet must be inert (no reaction enabled inside it)', failures)
    expect([sorted(s) for s in subsets8 if org.organization(food_net, sorted(s))] == [[], ['b']],
           'foodNet Organization carriers must be exactly [] and [b] '
           '(Lean :572-576 comment: closed inert sets [] and [b] exist)', failures)
    # --- Condition 2: DISCRIMINATOR wiring proof (closed_raf_organization.py:1287-1295) ---
    # Proves the pilot actually calls raf_source (checks/organization.py:141-160, Hordijk-Steel
    # §3 source reading: catalyst must lie in supp(R') = participants of the set), and NOT
    # raf (:124-138, closure reading: catalyst from F(R)). The two readings diverge exactly
    # where the catalyst is food that does not participate in the set's reactions
    # (organization.py:45-52). r3: empty-input -> b catalysed by food f.
    disc_r3 = make_net(('f', 'b'), ('f',), [
        (frozenset(), frozenset({'b'}), frozenset({'f'})),           # r3 of :1293
    ])
    expect(org.raf(disc_r3, ['r0'])['RAF'],
           'DISCRIMINATOR control: closure reading raf() MUST say RAF on r3-only net '
           '(catalyst f in F(R)); if not, the fixture is void', failures)
    expect(not org.raf_source(disc_r3, ['r0'])['RAF'],
           "DISCRIMINATOR (closed_raf_organization.py:1287-1295): raf_source must REJECT r3 "
           "(catalyst f not in supp(R')={b})", failures)
    expect(raf_witness(disc_r3) is None,
           'DISCRIMINATOR wiring: pilot raf_witness must be None on the r3-only net — '
           'this proves raf_source (not raf) is the reading actually wired', failures)

    # Full DISCRIMINATOR net (closed_raf_organization.py:1287-1295): readings diverge on the
    # full reaction set too (r1 :1291, r2 :1292, r3 :1293).
    disc_full = make_net(('f', 'a', 'b', 'z'), ('f',), [
        (frozenset(), frozenset({'a'}), frozenset({'a'})),           # r1 :1291
        (frozenset(), frozenset({'z'}), frozenset({'f'})),           # r2 :1292
        (frozenset(), frozenset({'b'}), frozenset({'f'})),           # r3 :1293
    ])
    names_full = ['r0', 'r1', 'r2']
    expect(org.raf(disc_full, names_full)['RAF']
           and not org.raf_source(disc_full, names_full)['RAF'],
           'DISCRIMINATOR full set: raf()=True and raf_source=False must diverge visibly',
           failures)
    # DynamicOrg limitation: a trivial reached Organization can hide RAF-core bootstrap.
    raf_states = dynamic_states(org.RAFNET, ('food',))
    expect(raf_states == [frozenset({'food'})],
           f'DynamicOrg boundary: rafNet from food must stay at {{food}}: {raf_states}', failures)
    expect(org.organization(org.RAFNET, ['food']),
           'DynamicOrg boundary: {food} itself is an Organization, so DynamicOrg_0 is true', failures)
    expect(raf_witness(org.RAFNET) is not None,
           'DynamicOrg boundary: static raf_source witness exists although step never bootstraps the core', failures)

    # Empty-carrier boundary: empty outputs do not break Closed; nonempty outputs do.
    empty_prod = make_net(('A',), (), [(frozenset(), frozenset(), frozenset())])
    expect(org.organization(empty_prod, []),
           'empty carrier: an enabled empty-input/empty-output reaction preserves Organization', failures)
    expect(not org.organization(positive, []),
           'empty carrier: an enabled empty-input reaction with nonempty output breaks Closed', failures)
    expect(mass_maintaining(positive, frozenset())[0],
           'empty carrier: MassMaintaining is vacuously true even with an enabled producer', failures)

    return failures


def main(argv=None):
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--selftest', action='store_true')
    mode.add_argument('--class-a-only', action='store_true')
    parser.add_argument('--out')
    args = parser.parse_args(argv)
    if args.selftest:
        failures = selftest()
        for failure in failures:
            print('FAIL', failure)
        print(f'CLOSURE_SEPARATION_SELFTEST: {len(failures)} failures')
        return 1 if failures else 0
    counters, witnesses = check(full=not args.class_a_only)
    payload = {'counters': counters, 'minimal_witnesses': witnesses}
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
    if args.out:
        pathlib.Path(args.out).write_text(text + '\n', encoding='utf-8')
    print(text)
    print('CLOSURE_SEPARATION_GREEN: networks='
          f"{counters.get('A_networks', 0) + counters.get('B_networks', 0)}, "
          f"carrier_cases={counters['carrier_cases']}, dual_mm={counters['dual_mm']}, "
          f"solver_mismatches={counters['solver_mismatches']}, derived_implication_violations={counters['derived_implication_violations']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
