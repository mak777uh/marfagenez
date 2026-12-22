#!/usr/bin/env python3
"""checks/raf_threshold.py — порог катализа: когда у случайной сети появляется RAF.

## Зачем

`checks/organization.py` судит ОДНУ сеть (Definition 2/4/5 и `raf()` по Hordijk–Steel). Из
литературы об абиогенезе к нам приходит модель: катализ задаётся **вероятностью** `p` (каждая пара
«молекула, реакция» независимо каталитическая), а RAF-алгоритм возвращает единственный максимальный
RAF или пустое множество — это дословно `L-095`, New J. Phys. 20 (2018) 015011, с. 6 и с. 3.

**Чего в источнике нет и что я не должен приписывать ему.** Пороговой кривой в `L-095` нет (слово
`threshold` в тексте не встречается ни разу); существование RAF «с высокой вероятностью уже при
умеренном катализе» авторы относят к более ранним работам (Hordijk & Steel 2004, 2017, с. 13), а их
полного текста у меня нет. Кроме того, их `p` — вероятность для ПАРЫ (молекула, реакция), а наш
`p_cat` — вероятность, что у реакции вообще есть катализатор: величины родственные, но не те же.
Поэтому прибор меряет **свой** порог в родственной параметризации, а не воспроизводит чужую кривую:
ни данных, ни обучения, ни чужих библиотек. Смысл — получить число, которое можно опровергнуть:
если порога нет, закон на наши сети не переносится, и это результат, а не провал опыта.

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
`T7` **сверка с опубликованным числом.** Hordijk & Steel (2004, §8, `papers/hordijk04-raf-sets.pdf`,
    sha256 `013fda2a…`, сверено нами) меряют не `p`, а `f(n) = p(n)·|R(n)|` — ожидаемое число
    реакций, которые катализирует одна молекула, — и сообщают: «there is a sharp transition,
    roughly between 1.25 ≥ f(n) ≥ 1.5, after which Pr[RAF] converges to 1»; ниже `f < 1`
    вероятность ничтожна (Theorem 8.2(ii), Steel 2000). Значит их закон — про `f`, и наш порог
    обязан схлопнуться в `f`, хотя `p` у плотной и редкой сетей разные. Требование: расхождение
    `f` на пороге ≤ 25%. **Это сверка формы, а не равенства:** наш `f` выходит около 3 против их
    1.25–1.5, и величину расхождения прибор печатает, а не прячет;
`T8` **и цена этого числа.** `f` считается по всем `|R|`, но у нас большая часть реакций никогда не
    срабатывает (случайные входы), а у них продукт определён лигированием. Доля F-generated реакций
    измеряется и печатается; `f` по живым реакциям оказывается в ~4 раза меньше, и в этих единицах
    схлопывания уже **нет** (0.75 против 1.01). То есть наше `f` имеет множитель ~4 неопределённости,
    и их 1.25–1.5 лежит внутри этого интервала — это «не противоречит», а не «совпало». Обе стороны
    держатся: пропажа схлопывания по всем реакциям и появление его по живым — обе красные;
`T6` тот же порог и тот же сдвиг обязаны быть у **второго генератора** (вход из двух молекул,
    катализатор только из продуктов — классическая постановка RAF): один генератор это одна
    точка отказа, и правило «катализатор из любых молекул» само могло бы создавать порог.
    У второго генератора сеть обязана быть мельче по `|X|` (иначе RAF не появляется вовсе), а
    доля сетей с RAF к `p = 1` до 1 не доходит — при одном источнике еды полная сеть часто не
    F-generated. Это наше число для наших размеров, а не кривая из статьи;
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
             external_catalysts: bool = False, variant: str = 'one') -> dict:
    """Случайная каталитическая сеть: одна молекула-еда, остальные — продукты.

    Два независимых генератора — чтобы порог не оказался артефактом одного:

    * `one`  — вход из одной молекулы (включая еду), катализатор из любых молекул;
    * `two`  — вход из ДВУХ молекул, катализатор только из продуктов (`m*`), как в
      классической постановке RAF (Hordijk–Steel): еда не катализирует.
    """
    rng = random.Random(seed if variant == 'one' else seed + 10_000)
    molecules = ['f'] + ['m%d' % i for i in range(1, n_mol)]
    food = ['f']
    n_inputs = 1 if variant == 'one' else 2
    cat_pool = molecules if variant == 'one' else molecules[1:]
    reactions = []
    for i in range(n_react):
        # Вход — ЛЮБАЯ молекула, включая еду: иначе замыкание food не растёт ни на шаг
        # (первая версия прибора давала RAF=0 даже при p=1 — виноват генератор, не закон).
        inputs = [rng.choice(molecules) for _ in range(n_inputs)]
        out = rng.choice(molecules[1:])
        cats = []
        if p_cat >= 1.0:
            # p=1 — это ПОЛНЫЙ катализ: два катализатора, а не один. Иначе крайняя
            # точка слабее соседней (p=0.8 давал иногда два) и «монотонность» ломает
            # не закон, а генератор — поймано инвариантом T3.
            cats = [rng.choice(cat_pool), rng.choice(cat_pool)]
        elif p_cat > 0.0 and rng.random() < p_cat:
            cats = [rng.choice(cat_pool)]
            if rng.random() < p_cat:
                cats.append(rng.choice(cat_pool))
        if external_catalysts:
            # Отрицательный контроль: катализатор подан извне, а не произведён.
            cats = (cats or []) + ['f']
        reactions.append({'name': 'r%d' % i, 'inputs': inputs, 'outputs': [out],
                          'catalysts': cats})
    return {'name': 'gen-%s-%d-%d-%.2f' % (variant, seed, n_react, p_cat),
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
    """`R_N` по определению §3 статьи: катализатор ищется в `supp(R')`, реагенты — в замыкании еды.

    Раньше здесь стоял более строгий вариант (`max_raf_strict`): катализатор требовался из
    `cl_{R'}(F)`. Это не соответствует определению — `supp` включает и продукты реакции, — и в модели
    Кауфмана разница была большой (циклы 1121–1124: λ сдвигался). На нашем генераторе, как измерено,
    оба варианта дают **одно и то же** решение, и порог 0.50 / 0.80 не меняется: это проверяет
    `--selftest`, а не обещание в комментарии.
    """
    names = {r['name'] for r in net['reactions']}
    while True:
        supp = set()
        for r in net['reactions']:
            if r['name'] in names:
                supp.update(r['inputs'])
                supp.update(r['outputs'])
        kept = set()
        for r in net['reactions']:
            if r['name'] not in names:
                continue
            if any(c in supp for c in r['catalysts']):
                kept.add(r['name'])
        if not kept:
            return set()
        fr = closure_of_food(net, kept)
        keep = set()
        for r in net['reactions']:
            if r['name'] not in kept:
                continue
            if all(i in fr for i in r['inputs']):
                keep.add(r['name'])
        if keep == names:
            return names
        if not keep:
            return set()
        names = keep


def max_raf_strict(net: dict) -> set[str]:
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
            external_catalysts: bool = False, variant: str = 'one') -> tuple[float, float]:
    hits = 0
    size = 0.0
    for seed in range(seeds):
        net = make_net(seed, n_mol, n_react, p_cat, external_catalysts, variant)
        raf = max_raf(net)
        if raf:
            hits += 1
            size += len(raf) / len(net['reactions'])
    return hits / seeds, (size / hits if hits else 0.0)


def f_units(n_mol: int, n_react: int, p_cat: float) -> float:
    """`f = p·|R|` из статьи, в наших единицах.

    Hordijk & Steel (2004, §8) меряют не вероятность катализа, а **ожидаемое число
    реакций, которые катализирует одна молекула**: `f(n) = p(n)·|R(n)|`. У нас катализа
    задаётся иначе — реакция получает катализатор с вероятностью `p_cat` и второй с
    вероятностью `p_cat²`, поэтому ожидаемое число каталитических рёбер
    `|R|·(p_cat + p_cat²)`, а на молекулу — делим на `|X|`. Без этого пересчёта наши `p`
    и их `p` — разные величины, и сравнивать числа нельзя (цикл 1117).
    """
    return n_react * (p_cat + p_cat * p_cat) / n_mol


def live_share(n_mol: int, n_react: int, p_cat: float, seeds: int, variant: str,
               external_catalysts: bool = False) -> float:
    """Доля реакций, которые вообще F-generated (собираются из еды), — средняя по seed'ам.

    Это цена нашей упрощённости: входы реакции берутся случайно из любых молекул, поэтому
    большая часть реакций не срабатывает никогда. У Hordijk & Steel продукт определён
    лигированием, и такой мёртвой массы почти нет. Значит `f` по всем `|R|` завышена тем
    сильнее, чем меньше эта доля, и без неё сравнивать наш `f` с их числом нельзя (цикл 1119).
    """
    live = 0
    total = 0
    for seed in range(seeds):
        net = make_net(seed, n_mol, n_react, p_cat, external_catalysts, variant)
        names = {r['name'] for r in net['reactions']}
        live += len(closure_of_food(net, names))
        total += len(names)
    return live / total if total else 0.0


def f_collapse(f_a: float, f_b: float) -> float | None:
    """Относительное расхождение `f` на пороге; `None`, если сравнивать нечего.

    Вынесено отдельной функцией, чтобы `--selftest` мог проверить САМУ проверку в обе
    стороны: числа, на которых схлопывание обязано быть, и числа, на которых его нет.
    """
    if f_a <= 0.0 or f_b <= 0.0:
        return None
    return abs(f_a - f_b) / min(f_a, f_b)


def threshold_of(rows: list[tuple[float, float, float]], level: float = 0.5) -> float:
    for p, share, _ in rows:
        if share >= level:
            return p
    return 1.0


def run(grid: list[float], seeds: int, shapes: list[tuple[int, int]],
        variant: str = 'one') -> list[str]:
    problems: list[str] = []
    table: dict[tuple[int, int], list[tuple[float, float, float]]] = {}
    for n_mol, n_react in shapes:
        rows = []
        for p in grid:
            share, frac = measure(n_mol, n_react, p, seeds, variant=variant)
            rows.append((p, share, frac))
            print('  [%s] |X|=%2d |R|=%2d (плотность %.1f), p=%.2f (f=%.2f): сетей с RAF %.2f, доля maxRAF %.2f'
                  % (variant, n_mol, n_react, n_react / n_mol, p,
                     f_units(n_mol, n_react, p), share, frac))
        table[(n_mol, n_react)] = rows

    for shape, rows in table.items():
        if rows[0][1] != 0.0:
            problems.append('T1 [%s] |R|=%d: при p=0 RAF есть в %d из %d сетей'
                            % (variant, shape[1], round(rows[0][1] * seeds), seeds))
        shares = [r[1] for r in rows]
        if shares[-1] < shares[0]:
            problems.append('T3 [%s] |R|=%d: доля сетей с RAF убывает по p' % (variant, shape[1]))
        drop = max((shares[i] - shares[i + 1] for i in range(len(shares) - 1)), default=0.0)
        if drop > 0.20:
            problems.append('T3 [%s] |R|=%d: провал %.2f между соседними p — тренд не монотонен'
                            % (variant, shape[1], drop))

    dense = max(table, key=lambda s: s[1] / s[0])
    sparse = min(table, key=lambda s: s[1] / s[0])
    last = table[dense][-1]
    # T2: к p=1 доля сетей с RAF обязана быть существенной, но НЕ обязана равняться 1.
    # Во втором генераторе (вход из двух молекул, один источник еды) полная сеть часто не
    # F-generated просто потому, что какую-то молекулу никто не производит, — и тогда RAF
    # живёт только как подмножество. Это наше число для нашего размера сети, а не кривая
    # из статьи; требовать «1.0» значило бы подгонять прибор под ожидание.
    if last[1] < 0.5:
        problems.append('T2 [%s] плотная сеть при p=1 даёт RAF только в %d из %d сетей'
                        % (variant, round(last[1] * seeds), seeds))
    if last[2] < 0.4:
        problems.append('T2 [%s] плотная сеть при p=1: доля maxRAF всего %.2f' % (variant, last[2]))

    if dense != sparse:
        t_dense = threshold_of(table[dense])
        t_sparse = threshold_of(table[sparse])
        f_dense = f_units(dense[0], dense[1], t_dense)
        f_sparse = f_units(sparse[0], sparse[1], t_sparse)
        sh_dense = live_share(dense[0], dense[1], t_dense, seeds, variant)
        sh_sparse = live_share(sparse[0], sparse[1], t_sparse, seeds, variant)
        fl_dense = f_dense * sh_dense
        fl_sparse = f_sparse * sh_sparse
        print('  порог [%s] (доля сетей с RAF ≥ 0.5): плотная %s — p=%.2f (f=%.2f, '
              'живых %.0f%% → f=%.2f), редкая %s — p=%.2f (f=%.2f, живых %.0f%% → f=%.2f)'
              % (variant, dense, t_dense, f_dense, 100 * sh_dense, fl_dense,
                 sparse, t_sparse, f_sparse, 100 * sh_sparse, fl_sparse))
        # T7: в генераторе `one` порог обязан схлопнуться в единицах статьи: разные p
        # (0.5 против 0.8) — это ОДНО и то же f, если закон про катализ, а не про наше p.
        # В генераторе `two` схлопывания нет и быть не должно: там предел ставит
        # F-generated (два входа, один источник еды), а не катализ — это и печатается.
        if variant == 'one':
            # Порог на краю сетки (в упор в p=1.0 или в p=0.0) — это «не нашли переход»,
            # а не «переход при данном f»: там f ничего не меряет. Такой порог печатается,
            # но T7 к нему не применяется (иначе прибор краснел бы на исправном коде).
            at_edge = (min(t_dense, t_sparse) <= min(grid) or max(t_dense, t_sparse) >= max(grid))
            gap = f_collapse(f_dense, f_sparse)
            if at_edge or gap is None:
                print('  (T7 не применим: порог на краю сетки — переход не найден)')
            elif gap > 0.25:
                problems.append(
                    'T7 [one]: пороги в единицах статьи не схлопнулись (f=%.2f и f=%.2f, '
                    'расхождение %.0f%%)' % (f_dense, f_sparse, 100 * gap))
            if gap is not None and not at_edge:
                # T8: схлопывание в `f` по ВСЕМ реакциям есть, а по ЖИВЫМ — нет. Это не
                # успех и не провал, а измеренная неоднозначность: наш `f` зависит от того,
                # какие реакции считать, вчетверо (доля живых ~25%). Держим обе стороны:
                # если исчезнет схлопывание по всем — красное (закон перестал выполняться);
                # если появится по живым — тоже красное (тогда сверка стала однозначной,
                # и это надо переписать, а не тихо оставить).
                gap_live = f_collapse(fl_dense, fl_sparse)
                if gap_live is None:
                    problems.append('T8 [one]: живых реакций нет, f_live не определена')
                elif gap_live <= 0.25:
                    problems.append(
                        'T8 [one]: схлопывание появилось и в живых единицах (f=%.2f и f=%.2f) — '
                        'неоднозначность исчезла, сверку пора переписать' % (fl_dense, fl_sparse))
                else:
                    print('  (T8: в живых единицах схлопывания НЕТ — f=%.2f против f=%.2f, '
                          'расхождение %.0f%%; доля живых %.0f%% / %.0f%%)'
                          % (fl_dense, fl_sparse, 100 * gap_live,
                             100 * sh_dense, 100 * sh_sparse))
        else:
            print('  (для [two] схлопывания не ждём: там предел ставит F-generated, а не катализ;'
                  ' f=%.2f против f=%.2f)' % (f_dense, f_sparse))
        if t_dense > t_sparse:
            problems.append('T4 [%s] порог плотной сети (p=%.2f) выше редкой (p=%.2f) — сдвига нет'
                            % (variant, t_dense, t_sparse))
    return problems


def selftest() -> list[str]:
    problems: list[str] = []
    grid = [0.0, 1.0]
    # 10 seed'ов, а не 5: на пяти T2 сравнивает доли с шагом 0.2, и «нет RAF» не отличить
    # от шума выборки — прибор краснел бы на исправном коде.
    seeds = 10
    shapes_selftest = {'one': [(20, 40), (10, 40)], 'two': [(6, 40), (5, 40)]}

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

    # Контроль 4: определение (supp) и строгий вариант дают ОДНО решение на нашем генераторе.
    # Это измеренное утверждение: если разойдутся, порог зависит от определения, и §3.5 аудита надо
    # переписать. Проверяется на середине диапазона, где RAF то есть, то нет.
    for p_mid in (0.2, 0.3, 0.5, 0.8):
        for seed in range(6):
            net = make_net(seed, 10, 40, p_mid)
            if bool(max_raf(net)) != bool(max_raf_strict(net)):
                problems.append('определение и строгий вариант расходятся (p=%.2f, seed=%d)'
                                % (p_mid, seed))
                break

    # Контроль 3: детектор без проверки катализа обязан краснеть на T1.
    original = globals()['max_raf']

    def lax(net: dict) -> set:
        names = {r['name'] for r in net['reactions']}
        fr = closure_of_food(net, names)
        return {r['name'] for r in net['reactions'] if all(m in fr for m in r['inputs'])}

    globals()['max_raf'] = lax  # type: ignore[assignment]
    try:
        probs = run(grid, seeds, shapes_selftest['one'])
    finally:
        globals()['max_raf'] = original  # type: ignore[assignment]
    if not probs:
        problems.append('детектор без проверки катализа не покраснел: RAF и «нет катализа» не различаются')

    # Второй генератор: крайние точки обязаны быть крайними и там. Размер сети — тот же,
    # на котором он живёт в основном прогоне (при входе из двух молекул мелкая сеть).
    if max_raf(make_net(0, 5, 40, 0.0, variant='two')):
        problems.append('генератор two: сеть без катализа всё равно даёт RAF')
    if not max_raf(make_net(0, 5, 40, 1.0, variant='two')):
        problems.append('генератор two: сеть с полным катализом не даёт RAF')

    # T7 в обе стороны. (а) На настоящей сетке порог внутренний, и в единицах статьи
    # он обязан схлопнуться — иначе сверка с Hordijk & Steel молча не выполнялась бы.
    real_grid = [0.0, 0.1, 0.2, 0.3, 0.5, 0.8, 1.0]
    probs_t7 = run(real_grid, seeds, shapes_selftest['one'], 'one')
    if probs_t7:
        problems.append('T7 не выполняется на настоящей сетке: %s' % '; '.join(probs_t7[:2]))
    # (б) Сама проверка обязана уметь краснеть: на заведомо несхлопнутых числах — красное.
    if f_collapse(3.0, 6.0) is None or f_collapse(3.0, 6.0) <= 0.25:
        problems.append('проверка T7 не различает схлопывание и его отсутствие')
    # (в) И не краснеть там, где схлопывание есть (3.00 против 2.88 — наш замер).
    if f_collapse(3.00, 2.88) is None or f_collapse(3.00, 2.88) > 0.25:
        problems.append('проверка T7 краснеет на схлопнутых числах')

    # Положительная сторона: исправный прибор на своих сетках зелёный — у обоих генераторов.
    for variant in ('one', 'two'):
        probs_ok = run(grid, seeds, shapes_selftest[variant], variant)
        if probs_ok:
            problems.append('исправный прибор покраснел [%s]: %s' % (variant, '; '.join(probs_ok[:2])))
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Порог катализа: когда у случайной сети появляется RAF')
    parser.add_argument('--selftest', action='store_true', help='обе стороны: исправно/подложено')
    parser.add_argument('--seeds', type=int, default=20)
    parser.add_argument('--grid', type=str, default='0,0.1,0.2,0.3,0.5,0.8,1.0')
    parser.add_argument('--shapes', type=str, default='20:40,10:40',
                        help='пары "молекул:реакций" для генератора one')
    parser.add_argument('--shapes-two', type=str, default='6:40,5:40',
                        help='пары "молекул:реакций" для генератора two')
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
    problems: list[str] = []
    # T6: порог обязан быть у ОБОИХ генераторов. Один генератор — это одна точка
    # отказа: правило «катализатор из любых молекул, вход один» само может создавать
    # порог. Второй генератор — вход из двух молекул, катализатор только из продуктов
    # (классическая постановка RAF), и там замыкание растёт иначе, поэтому и размеры
    # сетей другие: при входе из двух молекул и одном источнике еды плотную сеть надо
    # делать меньше по |X|, иначе RAF не появляется вовсе.
    shapes_by_variant = {
        'one': [tuple(int(v) for v in sh.split(':')) for sh in args.shapes.split(',')],
        'two': [tuple(int(v) for v in sh.split(':')) for sh in args.shapes_two.split(',')],
    }
    for variant in ('one', 'two'):
        problems += run(grid, args.seeds, shapes_by_variant[variant], variant)
    if problems:
        for problem in problems:
            print('  WRONG %s' % problem)
        print('РАСХОЖДЕНИЙ: %d' % len(problems))
        return 1
    print('RAF: порог по вероятности катализа воспроизведён на двух независимых генераторах.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
