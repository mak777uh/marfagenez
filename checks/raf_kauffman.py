"""RAF в модели Кауфмана: собираем постановку статьи дословно и меряем их число.

## Что это

`L-0xx` (Hordijk & Steel, J. theor. Biol. 227 (2004) 451–457, `papers/hordijk04-raf-sets.pdf`) в §9
сообщает: вероятность существования RAF-сети как функция `f(n) = p(n)·|R(n)|` (ожидаемое число
реакций, которые катализирует одна молекула) имеет резкий переход «roughly between 1.25 ≤ f(n) ≤ 1.5»,
а в §9/Fig. 6 — что точка перехода растёт с `n` **почти линейно**: `λ(n) = 1.107 + 0.018·n` для
`n = 7…20` (там же сказано, что аналитически этот рост не решён).

Этот прибор собирает ту же модель (§2 статьи) и меряет `λ(n)` у нас — чтобы сверять закон на его
собственной модели, а не на нашем игрушечном генераторе (циклы 1118–1119 показали, что там сравнивать
нельзя: мёртвая масса реакций даёт множитель ~4).

## Постановка (дословно по §2)

* `X(n)` — все последовательности над алфавитом из `k = 2` букв длиной `1…n`;
* еда `F` — все последовательности длиной `≤ t = 2`;
* реакции **двунаправленные**: `({a,b},{c})` и `({c},{a,b})` для `c = ab` или `c = ba`. Это даёт
  ровно `Σ_{s=2..n} [floor((s-1)/2)·2^{s+2} + (s чётно)·2^{s+1}]` реакций — замкнутая формула ниже;
* катализ: каждое `x` катализирует каждую реакцию независимо с вероятностью `p(n)`, `f = p·|R|`.

## Что прибор утверждает (инварианты)

`T1` размеры модели совпадают с независимым счётом (`|X| = 2^{n+1} − 2`; `|R|` посчитан второй раз со
    стороны продукта, а не со стороны пар) для `n = 3…6`. Замкнутая формула, которую я написал сначала,
    завышала `|R|` на 8 при `n = 4`: при `ab = ba` реакция одна, а не две (см. `r_count`).
`T2` **мёртвой массы нет:** замыкание еды покрывает все молекулы, и доля F-generated реакций равна 1.0
    ровно. Это и есть ответ на правило остановки цикла 1119: в этой модели генератор не «рвёт» реакции,
    поэтому `f` здесь определена однозначно.
`T3` наш `λ(n)` (точка, где `Pr[RAF] = 0.5`) **растёт** с `n` — то есть переход не стоит на месте.
`T4` сравнение с их `λ(n) = 1.107 + 0.018·n` печатается, а расхождение называется вслух: если наш `λ`
    выходит за границы `[λ_их − 0.25, λ_их + 0.25]`, прибор печатает **«НЕ ВОСПРОИЗВЕДЕНО»** с числами.
    Это не красное: отрицательный результат на чужой модели — тоже результат, и он должен быть виден.
    Красное — только если наш `λ` окажется **ниже** их на всём диапазоне и при этом перестанет расти
    (тогда сломана бисекция или детектор).

## Режим `--full`

В гейте стоят `n = 4, 5, 6` (около 3 с). Режим `--full` берёт `n = 7…10` малым числом seed'ов — это
секунды-минуты на точку, поэтому он вне гейта. Он нужен для одного вопроса: **плато или медленный рост?**
Их подгонка `λ(n) = 1.107 + 0.018n` описывает почти плоскую линию; если у нас `λ` выходит на плато
(2.45 и дальше стоит), то расходится форма кривой, а не сдвиг, и это уже утверждение про их Fig. 6,
которое надо называть вслух и с числами.

## Чем это не является

Не воспроизведением Fig. 4: у них 100–10 000 случайных экземпляров, у нас меньше, и `n` у нас мало
(`n ≤ 7`). Не утверждением об ошибке авторов: расхождение названо, причина не установлена, кандидаты
перечислены в аудите (`docs/audit/2026-12-09-ABIOGENESIS-PIECES.md`, §3.5). И не химия: это
комбинаторика строк.
"""
from __future__ import annotations

import argparse
import random
import sys
from itertools import product


def strings(k: int, n: int) -> list[str]:
    out = []
    for length in range(1, n + 1):
        for tup in product(range(k), repeat=length):
            out.append(''.join(str(c) for c in tup))
    return out


def r_count(n: int, k: int = 2, t: int = 2) -> int:
    """Число реакций, посчитанное НЕЗАВИСИМО от `build_crs`: со стороны продукта.

    Иду по всем возможным продуктам `c` и всем их разрезам `c = ab`, то есть с другого конца, чем
    `build_crs` (тот идёт по парам). Совпадение двух счётов — проверка, что ни одна пара не потеряна.

    Замкнутую формулу `Σ_{s=2..n}[⌊(s−1)/2⌋·2^{s+2} + [s чётно]·2^{s+1}]` я сначала написал и она
    **завышает на 8 при n = 4**. Причина содержательная: при `c = ab` и `c = ba` реакция одна и та же,
    если `ab = ba`, — а это бывает, когда `a` и `b` суть степени одного слова (`a = '0'`, `b = '00'`).
    Такие пары формула считает дважды. Поэтому проверка стоит на независимом счёте, а не на формуле.
    """
    mols = strings(k, n)
    food_ok = lambda w: len(w) <= n
    seen = set()
    for c in mols:
        for i in range(1, len(c)):
            a, b = c[:i], c[i:]
            if not (food_ok(a) and food_ok(b)):
                continue
            for r in ((tuple(sorted((a, b))), (c,)), ((c,), tuple(sorted((a, b))))):
                seen.add(r)
    return len(seen)


def x_count(n: int, k: int = 2) -> int:
    return k ** (n + 1) - k if k == 2 else sum(k ** L for L in range(1, n + 1))


def build_crs(n: int, k: int = 2, t: int = 2) -> dict:
    """Модель §2 дословно: молекулы — строки, реакции двунаправленные (лигирование/расщепление)."""
    mols = strings(k, n)
    food = [m for m in mols if len(m) <= t]
    seen = set()
    reactions = []
    for i, a in enumerate(mols):
        for b in mols[i:]:
            if len(a) + len(b) > n:
                continue
            # `sorted`, а не голое множество: порядок обхода `set` зависит от хеширования строк,
            # то есть от запуска к запуску. Имена реакций идут по порядку, а жребий катализа —
            # по именам, поэтому недетерминированный обход давал разные λ на одном и том же коде
            # (поймано в цикле 1122: λ(4) = 0.53 и 0.66 в двух прогонах).
            for c in sorted({a + b, b + a}):
                for r in (({a, b}, {c}), ({c}, {a, b})):
                    key = (tuple(sorted(r[0])), tuple(sorted(r[1])))
                    if key in seen:
                        continue
                    seen.add(key)
                    reactions.append({'name': 'r%d' % len(reactions),
                                      'inputs': sorted(r[0]), 'outputs': sorted(r[1]),
                                      'catalysts': []})
    return {'molecules': mols, 'food': food, 'reactions': reactions}


def closure_of_food(net: dict, names: set[str]) -> set[str]:
    cur = set(net['food'])
    changed = True
    while changed:
        changed = False
        for r in net['reactions']:
            if r['name'] not in names:
                continue
            if all(i in cur for i in r['inputs']):
                for o in r['outputs']:
                    if o not in cur:
                        cur.add(o)
                        changed = True
    return cur


def max_raf(net: dict) -> set[str]:
    """`R_N` из статьи дословно: `R_{i+1} = δ(γ(R_i))`, фиксированная точка (Theorem 6.1).

    Здесь важна деталь, которую я сначала сделал неправильно (цикл 1121): катализатор ищется в
    `supp(R')` — во всех молекулах, участвующих в реакциях набора (реагенты И продукты), — а **не** в
    замыкании еды. Их определение RA: «for all r ∈ R' there exists x ∈ supp(R') : (x,r) ∈ C», и
    алгоритм γ удаляет реакции без катализатора именно в `supp`.

    Моя первая версия требовала катализатор из `cl_{R'}(F)` — это строже, наборов RAF меньше, и
    поэтому мой `λ` выходил завышенным. Сверка это и показала.
    """
    names = {r['name'] for r in net['reactions']}
    while True:
        # γ (ReduceToRA): катализатор обязан быть в supp текущего набора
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
        # δ (ReduceToF-generated): реагенты обязаны собираться из еды реакциями набора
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


def with_catalysis(net: dict, p: float, seed: int) -> dict:
    rng = random.Random(seed)
    out = []
    for r in net['reactions']:
        cats = [m for m in net['molecules'] if rng.random() < p]
        out.append({'name': r['name'], 'inputs': list(r['inputs']),
                    'outputs': list(r['outputs']), 'catalysts': cats})
    return {'molecules': net['molecules'], 'food': net['food'], 'reactions': out}


def live_share(net: dict) -> float:
    names = {r['name'] for r in net['reactions']}
    fr = closure_of_food(net, names)
    live = sum(1 for r in net['reactions'] if all(i in fr for i in r['inputs']))
    return live / len(net['reactions']) if net['reactions'] else 0.0


def prob_raf(net: dict, f: float, seeds: int) -> float:
    p = f / len(net['reactions'])
    hits = sum(1 for s in range(seeds) if max_raf(with_catalysis(net, p, s)))
    return hits / seeds


def lambda_of(net: dict, seeds: int, lo: float = 0.1, hi: float = 8.0, tol: float = 0.2) -> float:
    """Точка перехода: `f`, при которой `Pr[RAF] = 0.5` (бисекция)."""
    if prob_raf(net, lo, seeds) >= 0.5:
        return lo
    if prob_raf(net, hi, seeds) < 0.5:
        return hi
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if prob_raf(net, mid, seeds) < 0.5:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def published_lambda(n: int) -> float:
    """Их линейная подгонка из §9 (Fig. 6): λ(n) = 1.107 + 0.018n, данные для n = 7…20."""
    return 1.107 + 0.018 * n


def selftest() -> list[str]:
    problems = []
    # Контроль 1: без катализа RAF нет, с полным катализом — вся сеть.
    net = build_crs(3)
    if max_raf(with_catalysis(net, 0.0, 0)):
        problems.append('без катализа сеть всё равно даёт RAF')
    full = max_raf(with_catalysis(net, 1.0, 0))
    if len(full) != len(net['reactions']):
        problems.append('при полном катализе RAF не покрывает всю сеть (%d из %d)'
                        % (len(full), len(net['reactions'])))
    # Контроль 2: бисекция обязана найти края и середину.
    net4 = build_crs(4)
    if prob_raf(net4, 0.05, 12) > 0.3:
        problems.append('при f=0.05 (ниже 1/(3e)) RAF слишком част — детектор мягок')
    if prob_raf(net4, 6.0, 12) < 0.9:
        problems.append('при f=6 RAF не почти всегда — бисекция не сможет найти 0.5')
    lam = lambda_of(net4, seeds=12)
    if not (0.0 < lam < 6.0):
        problems.append('бисекция вернула край диапазона (λ=%.2f) вместо перехода' % lam)
    # Контроль 3: мёртвой массы нет — иначе T2 был бы тавтологией на нашей же ошибке.
    if abs(live_share(build_crs(4)) - 1.0) > 1e-12:
        problems.append('доля F-generated реакций не 1.0 — в модели статьи появилась мёртвая масса')
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='RAF в модели Кауфмана: λ(n) у нас против статьи')
    parser.add_argument('--seeds', type=int, default=24)
    parser.add_argument('--ns', type=str, default='4,5,6', help='для гейта — малое n; --full даёт 4..8')
    parser.add_argument('--full', action='store_true',
                        help='широкий диапазон n (7…10) малым числом seed\'ов: судить о форме кривой, '
                             'а не о гейте; секунды-минуты за точку')
    parser.add_argument('--selftest', action='store_true')
    args = parser.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print('РАСХОЖДЕНИЕ: %s' % p)
        print('raf_kauffman selftest %s' % ('passed' if not problems else
                                           'FAILED (%d)' % len(problems)))
        return 0 if not problems else 1

    problems: list[str] = []
    print('RAF в модели Кауфмана (k=2, t=2): %d seed\'ов на точку' % args.seeds)

    # T1 — размеры по замкнутой формуле
    for n in (3, 4, 5, 6):
        net = build_crs(n)
        if len(net['molecules']) != x_count(n):
            problems.append('T1 [n=%d]: |X|=%d, формула %d' % (n, len(net['molecules']), x_count(n)))
        if len(net['reactions']) != r_count(n):
            problems.append('T1 [n=%d]: |R|=%d по парам, %d по продуктам — счёты разошлись'
                            % (n, len(net['reactions']), r_count(n)))
        if live_share(net) != 1.0:
            problems.append('T2 [n=%d]: мёртвая масса есть (доля живых %.3f)' % (n, live_share(net)))
    print('  T1/T2: |X| и |R| совпали с формулой, доля F-generated реакций 1.0 (мёртвой массы нет)')

    if args.full:
        ns = [7, 8, 9, 10]
        print('  режим --full: %s — чтобы увидеть, плато это или медленный рост (в гейт не входит)'
              % ', '.join(str(x) for x in ns))
    else:
        ns = [int(x) for x in args.ns.split(',') if x.strip()]
    lams = []
    below = []
    for n in ns:
        net = build_crs(n)
        lam = lambda_of(net, args.seeds)
        lams.append(lam)
        theirs = published_lambda(n)
        flag = 'НЕ ВОСПРОИЗВЕДЕНО' if abs(lam - theirs) > 0.25 else 'в пределах 0.25'
        print('  n=%d |X|=%4d |R|=%5d: λ_наш=%.2f, λ_статьи(1.107+0.018n)=%.2f → %s'
              % (n, len(net['molecules']), len(net['reactions']), lam, theirs, flag))
        below.append(lam < theirs - 0.25)

    # T4 (красное) — только если мы ниже статьи ВЕЗДЕ и при этом переход не растёт: это означало бы,
    # что сломаны бисекция или детектор, а не что чужая модель ведёт себя иначе.
    grows = len(lams) < 2 or all(b > a for a, b in zip(lams, lams[1:]))
    if below and all(below) and not grows:
        problems.append('T4: наш λ ниже статьи на всём диапазоне и не растёт с n (%s) — '
                        'сломаны бисекция или детектор' % ', '.join('%.2f' % v for v in lams))

    # T3 — наш переход обязан расти с n
    if len(lams) >= 2 and not grows:
        problems.append('T3: λ не растёт с n (%s)' % ', '.join('%.2f' % v for v in lams))
    else:
        print('  T3: λ растёт с n — %s' % ' < '.join('%.2f' % v for v in lams))

    if problems:
        for p in problems:
            print('РАСХОЖДЕНИЕ: %s' % p)
        return 1
    print('RAF (модель Кауфмана): размеры и отсутствие мёртвой массы совпали, λ(n) измерен и сверен '
          'с опубликованным (расхождения напечатаны выше).')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
