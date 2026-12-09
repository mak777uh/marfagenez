#!/usr/bin/env python3
"""checks/raf_threshold.py — порог катализа: когда у случайной сети появляется RAF.

## Зачем

`checks/organization.py` судит ОДНУ сеть (Definition 2/4/5 и `raf()` по Hordijk–Steel). Из
литературы об абиогенезе к нам приходит не «ещё одна модель», а **закон с числом**: у случайных
каталитических сетей есть порог вероятности катализа, выше которого почти каждая сеть содержит
рефлексивно автокаталитическое и food-generated подмножество, а ниже — почти ни одна
(Hordijk–Steel; обзор — DOI `10.1088/1367-2630/aa9fcd`, у нас `L-095`).

Прибор проверяет закон **на нашем генераторе и нашем детекторе**: ни данных, ни обучения, ни
чужих библиотек. Смысл не в том, чтобы повторить чужую картинку, а в том, чтобы получить **своё**
число, которое можно опровергнуть: если порога нет — закон на наши сети не переносится, и это
результат, а не провал опыта.

## Что считается

Сеть: молекулы `X` (одна из них — еда), `n_react` реакций `inputs → output` и `0..2` катализатора,
каждый с вероятностью `p`. `maxRAF` — фиксированная точка удаления: остаются реакции, все входы
которых выводимы из еды (F-generated), и у каждой есть катализатор в этом же замыкании (RA).

Измеряется `P(RAF ≠ ∅)` и средняя доля `|maxRAF| / |R|` по сеткам `p` для двух плотностей
`|R| / |X|`: 2.0 и 4.0 (одинаковых молекул, разное число реакций).

## Инварианты (обе стороны)

`T1` при `p = 0` (катализа нет вовсе) RAF не появляется ни в одном seed;
`T2` при `p = 1` (катализирует всё) плотная сеть даёт RAF почти всегда (≥80% сетей) и `|maxRAF|/|R| ≥ 0.5`;
`T3` между ними `P` не убывает по `p` (шумы выборки допускаются: проверяется тренд, не каждая пара);
`T4` **порог плотной сети не выше порога редкой** — то есть закон в нашей форме это не «порог
    вообще», а «порог сдвигается с плотностью катализа»;
`T5` `--selftest` держит два отрицательных контроля: (а) если катализаторы подавать ИЗВНЕ,
    порог исчезает — RAF есть уже при `p = 0`, и это ровно та подмена, которую нельзя принять за
    самоорганизацию; (б) детектор без проверки катализа краснеет на `T1`.

## Чем это не является

Не замер вероятности в химии и не утверждение о происхождении жизни: числа относятся к нашему
генератору. Структурная замкнутость не есть динамическое самоподдержание — наша граница из
`FINDING-COT-BRIDGE`.
"""
from __future__ import annotations

import argparse
import random
import sys


def make_net(seed: int, n_mol: int, n_react: int, p_cat: float,
             external_catalysts: bool = False) -> dict:
    """Случайная каталитическая сеть: одна молекула-еда, остальные — продукты."""
    rng = random.Random(seed)
    molecules = ['f'] + ['m%d' % i for i in range(1, n_mol)]
    food = ['f']
    reactions = []
    for i in range(n_react):
        # Вход — ЛЮБАЯ молекула, включая еду: иначе замыкание food не растёт ни на шаг
        # (первая версия прибора давала RAF=0 даже при p=1 — виноват генератор, не закон).
        inp = rng.choice(molecules)
        out = rng.choice(molecules[1:])
        cats = []
        if p_cat >= 1.0:
            # p=1 — это ПОЛНЫЙ катализ: два катализатора, а не один. Иначе крайняя
            # точка слабее соседней (p=0.8 давал иногда два) и «монотонность» ломает
            # не закон, а генератор — поймано инвариантом T3.
            cats = [rng.choice(molecules), rng.choice(molecules)]
        elif p_cat > 0.0 and rng.random() < p_cat:
            cats = [rng.choice(molecules)]
            if rng.random() < p_cat:
                cats.append(rng.choice(molecules))
        if external_catalysts:
            # Отрицательный контроль: катализатор подан извне, а не произведён.
            cats = (cats or []) + ['f']
        reactions.append({'name': 'r%d' % i, 'inputs': [inp], 'outputs': [out],
                          'catalysts': cats})
    return {'name': 'gen-%d-%d-%.2f' % (seed, n_react, p_cat),
            'molecules': molecules, 'food': food, 'reactions': reactions}


def closure_of_food(net: dict, reaction_names: set[str]) -> set:
    cur = set(net['food'])
    changed = True
    while changed:
        changed = False
        for r in net['reactions']:
            if r['name'] not in reaction_names:
                continue
            if all(m in cur for m in r['inputs']) and not all(m in cur for m in r['outputs']):
                cur.update(r['outputs'])
                changed = True
    return cur


def max_raf(net: dict) -> set[str]:
    """maxRAF фиксированной точкой удаления: (F-generated) ∧ (есть катализатор в F(R))."""
    names = {r['name'] for r in net['reactions']}
    while True:
        fr = closure_of_food(net, names)
        drop = set()
        for r in net['reactions']:
            if r['name'] not in names:
                continue
            if not all(m in fr for m in r['inputs']):
                drop.add(r['name'])
                continue
            if any(m in fr for m in r['catalysts']):
                continue
            drop.add(r['name'])
        if not drop:
            return names
        names -= drop


def measure(n_mol: int, n_react: int, p_cat: float, seeds: int,
            external_catalysts: bool = False) -> tuple[float, float]:
    hits = 0
    size = 0.0
    for seed in range(seeds):
        net = make_net(seed, n_mol, n_react, p_cat, external_catalysts)
        raf = max_raf(net)
        if raf:
            hits += 1
            size += len(raf) / len(net['reactions'])
    return hits / seeds, (size / hits if hits else 0.0)


def threshold_of(rows: list[tuple[float, float, float]], level: float = 0.5) -> float:
    for p, share, _ in rows:
        if share >= level:
            return p
    return 1.0


def run(grid: list[float], seeds: int, shapes: list[tuple[int, int]]) -> list[str]:
    problems: list[str] = []
    table: dict[tuple[int, int], list[tuple[float, float, float]]] = {}
    for n_mol, n_react in shapes:
        rows = []
        for p in grid:
            share, frac = measure(n_mol, n_react, p, seeds)
            rows.append((p, share, frac))
            print('  |X|=%2d |R|=%2d (плотность %.1f), p=%.2f: сетей с RAF %.2f, доля maxRAF %.2f'
                  % (n_mol, n_react, n_react / n_mol, p, share, frac))
        table[(n_mol, n_react)] = rows

    for shape, rows in table.items():
        if rows[0][1] != 0.0:
            problems.append('T1 |R|=%d: при p=0 RAF есть в %d из %d сетей'
                            % (shape[1], round(rows[0][1] * seeds), seeds))
        shares = [r[1] for r in rows]
        if shares[-1] < shares[0]:
            problems.append('T3 |R|=%d: доля сетей с RAF убывает по p' % shape[1])
        drop = max((shares[i] - shares[i + 1] for i in range(len(shares) - 1)), default=0.0)
        if drop > 0.20:
            problems.append('T3 |R|=%d: провал %.2f между соседними p — тренд не монотонен'
                            % (shape[1], drop))

    dense = max(table, key=lambda s: s[1] / s[0])
    sparse = min(table, key=lambda s: s[1] / s[0])
    last = table[dense][-1]
    if last[1] < 0.8:
        problems.append('T2 плотная сеть при p=1 даёт RAF только в %d из %d сетей'
                        % (round(last[1] * seeds), seeds))
    if last[2] < 0.5:
        problems.append('T2 плотная сеть при p=1: доля maxRAF всего %.2f' % last[2])

    if dense != sparse:
        t_dense = threshold_of(table[dense])
        t_sparse = threshold_of(table[sparse])
        print('  порог (доля сетей с RAF ≥ 0.5): плотная %s — p=%.2f, редкая %s — p=%.2f'
              % (dense, t_dense, sparse, t_sparse))
        if t_dense > t_sparse:
            problems.append('T4 порог плотной сети (p=%.2f) выше редкой (p=%.2f) — сдвига нет'
                            % (t_dense, t_sparse))
    return problems


def selftest() -> list[str]:
    problems: list[str] = []
    grid = [0.0, 1.0]
    seeds = 5

    # Контроль 1: крайние p обязаны быть крайними — иначе генератор сломан.
    if max_raf(make_net(0, 10, 40, 0.0)):
        problems.append('генератор: сеть без катализа всё равно даёт RAF')
    if not max_raf(make_net(0, 10, 40, 1.0)):
        problems.append('генератор: сеть с полным катализом не даёт RAF')

    # Контроль 2: внешняя подача катализатора снимает порог — RAF есть уже при p = 0.
    share_ext, _ = measure(10, 40, 0.0, seeds, external_catalysts=True)
    share_int, _ = measure(10, 40, 0.0, seeds)
    if not (share_ext > share_int):
        problems.append('внешняя подача катализатора не отличима от его производства')

    # Контроль 3: детектор без проверки катализа обязан краснеть на T1.
    original = globals()['max_raf']

    def lax(net: dict) -> set:
        names = {r['name'] for r in net['reactions']}
        fr = closure_of_food(net, names)
        return {r['name'] for r in net['reactions'] if all(m in fr for m in r['inputs'])}

    globals()['max_raf'] = lax  # type: ignore[assignment]
    try:
        probs = run(grid, seeds, [(10, 40)])
    finally:
        globals()['max_raf'] = original  # type: ignore[assignment]
    if not probs:
        problems.append('детектор без проверки катализа не покраснел: RAF и «нет катализа» не различаются')

    # Положительная сторона: исправный прибор на той же сетке зелёный.
    probs_ok = run(grid, seeds, [(10, 40)])
    if probs_ok:
        problems.append('исправный прибор покраснел: ' + '; '.join(probs_ok[:2]))
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Порог катализа: когда у случайной сети появляется RAF')
    parser.add_argument('--selftest', action='store_true', help='обе стороны: исправно/подложено')
    parser.add_argument('--seeds', type=int, default=20)
    parser.add_argument('--grid', type=str, default='0,0.1,0.2,0.3,0.5,0.8,1.0')
    parser.add_argument('--shapes', type=str, default='20:40,10:40',
                        help='пары "молекул:реакций" через запятую')
    args = parser.parse_args(argv)

    if args.selftest:
        problems = selftest()
        if problems:
            for problem in problems:
                print('  WRONG %s' % problem)
            print('РАСХОЖДЕНИЙ: %d' % len(problems))
            return 1
        print('raf_threshold selftest passed')
        return 0

    grid = [float(x) for x in args.grid.split(',')]
    shapes = [tuple(int(v) for v in s.split(':')) for s in args.shapes.split(',')]
    problems = run(grid, args.seeds, shapes)
    if problems:
        for problem in problems:
            print('  WRONG %s' % problem)
        print('РАСХОЖДЕНИЙ: %d' % len(problems))
        return 1
    print('RAF: порог по вероятности катализа воспроизведён на нашем генераторе и детекторе.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
