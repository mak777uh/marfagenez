#!/usr/bin/env python3
"""Аналитический слой budget-модели: три независимых пути к одному числу.

## Что здесь считается

`checks/budget_model.py` получает стационарный разброс симуляцией: `N`
траекторий, `steps` шагов, `pop.std()`. Число верное, но проверить его нечем:
ошибка в `reflect`, в `period` или в горизонте даёт другое число, и молчит об
этом только код. Здесь тот же стационарный разброс одной черты считается
ТРЕМЯ независимыми способами.

### Слой 1: `std_closed(B, mu, sigma)` — формула непрерывного предела

Шаг цепи: `y_{n+1} = fold(y_n + mu + sigma*xi, B)`, где `fold` складывает
прямую на отрезок `[-B, B]`, `xi` — стандартный нормальный шум. За шаг снос
`mu`, дисперсия `sigma^2`; в пределе шаг -> 0 (при фиксированных `mu`, `sigma`,
`B`, измеренных в шагах) получается отражающая диффузия

    dY = mu dt + sigma dW,   Y in [-B, B], отражение на обеих стенках.

Её стационарная плотность наклонена: `rho(y) ~ exp(alpha*y)`,
`alpha = 2*mu/sigma^2` (этот же наклон уже стоит в проекте: `checks/tilt.py`).
Нормировка на `[-B, B]`, `c = alpha*B`:

    rho(y) = alpha*exp(alpha*y) / (exp(alpha*B) - exp(-alpha*B))
    E[Y]   = B*coth(c) - 1/alpha
    Var[Y] = (sigma^2/(2*mu))^2 * (1 - (c/sinh c)^2)

Моменты взяты явно, через табличные интегралы на [-c, c]:

    Z  = / e^s ds      = e^c - e^-c            = 2 sinh c
    M1 = / s e^s ds    = e^c(c-1) + e^-c(c+1)  = 2(c cosh c - sinh c)
    M2 = / s^2 e^s ds  = 2(c^2 sinh c - 2c cosh c + 2 sinh c)

    Var = (1/alpha^2) * (M2/Z - (M1/Z)^2)
        = (1/alpha^2) * (1 - (c/sinh c)^2)

Два предела, названные в плане, выходят из этой формулы, а не подгоняются:

* `mu -> 0` (`c -> 0`): `c/sinh c = 1 - c^2/6 + ...`, значит
  `Var -> (1/alpha^2)*(c^2/3) = B^2/3`, то есть `sd = B/sqrt(3)` — статический
  закон `laws/Medium/Budget.lean`;
* `B -> inf` (`c -> inf`): `(c/sinh c)^2 -> 0`, значит
  `Var -> sigma^4/(4*mu^2)`, то есть `sd = sigma^2/(2*mu)` — масштаб
  экспоненты вдали от дальней стенки.

### Слой 2: `std_transfer(B, mu, sigma)` — точное стационарное sd цепи

Серединная сетка из `M` точек на `[-B, B]` (шаг `h = 2B/M`, веса равные).
Ядро перехода — сумма образов складывания: из точки `y` за шаг получаются
все `x` с `x = y + 4Bk` или `x = 2B - y + 4Bk`, `k = -3..3`, то есть
прообразы складывания на окружности длины `4B`. Плотность гауссова сносного
перехода, суммированная по этим образам, даёт `K[i][j]`; строки нормируются на
массу (до нормировки масса обязана быть 1 — это проверяется). Стационарный
вектор — степенная итерация `p <- K^T p / sum` до `max|p_new - p| <= tol`.
`sd` берётся по сетке: `sqrt(sum_i p_i (y_i - mean)^2)`.

Ни `M` ни `tol` не влияют на физику: цепь та же, что у `budget_model.py`, но
без Монте-Карло.

### Слой 3: `mc_std(B, mu, sigma)` — Монте-Карло ровно по схеме budget_model.py

`reflect` берётся НЕ копией, а из AST `checks/budget_model.py` (функция
`reflect`), начальное распределение `normal(0, 0.5, N)`, шум `sigma*N(0,1)`,
снос `mu`, как в `trait_spread`. Горизонт: `max(2000, ceil(10*tau))`,
`tau = 8*B^2/(pi^2*sigma^2)` — время релаксации диффузии на отрезке длины
`2B`. Прибор детерминирован: `default_rng(seed)`.

## Допуск (правило, а не подгонка)

    |mc - transfer| <= max(3*sigma_MC, mde_bound)

`sigma_MC` — стандартная ошибка Монте-Карло оценки sd по `N` независимым
траекториям: `sigma_MC = sqrt((mu4 - var^2) / (4*N*var))` (`mu4` — четвёртый
центральный момент той же выборки). `mde_bound` — минимально детектируемый
эффект этого прибора по СВОЕМУ инструменту репозитория:
`checks/result.py:arms_needed` (`n = 2*(z_{a/2}+z_b)^2*sigma^2/Delta^2`),
обращённая по `Delta`: наименьшее `Delta`, при котором хватает одного плеча.
`abs(transfer - closed)` печатается и проверяется ОТДЕЛЬНО: это не шум
прибора, а систематический сдвиг дискретизации.

## Запуск

    python3 checks/budget_analytic.py --selftest   # контракт слоёв, ~1 с, preflight
    python3 checks/budget_analytic.py --gate       # selftest + одна фиксированная строка, сетка M=400
    python3 checks/budget_analytic.py --scan       # все строки таблиц, все три слоя, сетка M=1600
    python3 checks/budget_analytic.py --derivation # вывод формулы и два предела
    python3 checks/budget_analytic.py --certify    # 25000 шагов, seed 5001: перепин таблицы, только владельцу

Полный скан всех строк в гейт не влезает по времени: `--gate` проверяет одну
фиксированную строку на сетке 400 точек (матрица помещается в кэш), а `--scan` —
отдельная команда владельца на сетке 1600. На этой строке сетка не решает:
M=200 даёт 0.797950, M=400 — 0.797958, M=800 — 0.797961, M=1600 — 0.797961;
расхождение M=400 против M=1600 равно 2.8e-6, то есть в 3500 раз меньше допуска
0.01.

`--certify` повторяет прогон `checks/budget_model.py` (тот же горизонт, тот же
seed, тот же порядок черт) и потому стоит минуты. Гейт его НЕ запускает: это
перепин опубликованной таблицы владельцем, а не дешёвая проверка.
"""

from __future__ import annotations

import argparse
import ast
import math
import re
import sys
import time
from pathlib import Path
from typing import NamedTuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "checks" / "budget_model.py"
LAW_PATH = ROOT / "laws" / "Medium" / "Budget.lean"

TRANSFER_M = 1600
TRANSFER_TOL = 1e-12
TRANSFER_MAX_ITERS = 60000
IMAGE_K = 3
MC_N = 20000
MC_SEED = 5001
CERTIFY_STEPS = 25000
CERTIFY_SEED = 5001

#: |transfer - closed| — систематический сдвиг дискретизации, не шум.
#: измерено на строках таблицы: 1.3e-3 .. 2.1e-3 (см. --scan), допуск x 4.8.
TOL_TRANSFER_VS_CLOSED = 0.01
#: |closed - опубликовано| в laws/Medium/Budget.lean; числа там с 2-3 знаками.
TOL_CLOSED_VS_PUBLISHED_REL = 0.01
#: |closed - измерено| для таблицы с двумя знаками после запятой.
TOL_CLOSED_VS_MEASURED_ABS = 0.02


# ---------------------------------------------------------------- слой 1


def _one_minus_sinh_ratio_sq(c: float) -> float:
    """`1 - (c/sinh c)^2` без катастрофического вычитания при малых `c`."""
    if c <= 0.0:
        return 0.0
    if c < 1e-3:
        # c/sinh c = 1 - c^2/6 + 7c^4/360 - ...; квадрат: 1 - c^2/3 + c^4/15
        return c * c / 3.0 - c**4 / 15.0
    if c < 350.0:
        r = c / math.sinh(c)
    else:
        r = 2.0 * c * math.exp(-c) / (1.0 - math.exp(-2.0 * c))
    return (1.0 - r) * (1.0 + r)


def std_closed(B: float, mu: float, sigma: float) -> float:
    """Стационарное sd непрерывного предела: отражающая диффузия на [-B, B].

    Плотность `rho ~ exp(2*mu*y/sigma^2)`; `sd = (sigma^2/(2 mu)) *
    sqrt(1 - (c/sinh c)^2)`, `c = 2*mu*B/sigma^2`.

    Пределы (проверяются в --selftest): `mu -> 0` даёт `B/sqrt(3)`,
    `B -> inf` даёт `sigma^2/(2 mu)`.
    """
    if B <= 0.0:
        return 0.0
    if mu <= 0.0:
        return B / math.sqrt(3.0)
    scale = sigma * sigma / (2.0 * mu)
    c = 2.0 * mu * B / (sigma * sigma)
    return scale * math.sqrt(_one_minus_sinh_ratio_sq(c))


# ---------------------------------------------------------------- слой 2


class Transfer(NamedTuple):
    std: float
    mean: float
    iters: int
    residual: float
    row_mass_error: float
    grid_points: int


def _grid(B: float, M: int) -> tuple[np.ndarray, float]:
    h = 2.0 * B / M
    return -B + h * (np.arange(M) + 0.5), h


def transfer_kernel(B: float, mu: float, sigma: float, M: int = TRANSFER_M):
    """Ядро перехода, строки нормированы; плюс сетка, шаг и масса строк.

    `K[i][j]` = сумма плотностей гаусса по образам складывания:
    `y_j + 4Bk` и `2B - y_j + 4Bk` для `k = -IMAGE_K..IMAGE_K`, сдвинутым на
    снос `mu`. Обе суммы зависят от сетки только через `y_j - y_i` и
    `2B - y_i - y_j`, поэтому считаются как профили по 1D-массивам, а не как
    `M x M` экспонент.
    """
    y, h = _grid(B, M)
    norm = 1.0 / (sigma * math.sqrt(2.0 * math.pi))

    offsets = h * np.arange(-(M - 1), M)              # y_j - y_i
    direct = np.zeros_like(offsets)
    for k in range(-IMAGE_K, IMAGE_K + 1):
        z = (offsets + 4.0 * B * k - mu) / sigma
        direct += norm * np.exp(-0.5 * z * z)

    pairs = np.arange(0, 2 * M - 1)                   # i + j
    folded = 4.0 * B - h * (pairs + 1)                # 2B - y_i - y_j
    mirror = np.zeros_like(folded)
    for k in range(-IMAGE_K, IMAGE_K + 1):
        z = (folded + 4.0 * B * k - mu) / sigma
        mirror += norm * np.exp(-0.5 * z * z)

    index = np.arange(M)
    K = direct[(index[None, :] - index[:, None]) + (M - 1)].copy()
    K += mirror[index[:, None] + index[None, :]]

    mass = K.sum(axis=1) * h
    K /= mass[:, None]
    return K, y, h, mass


def std_transfer(
    B: float,
    mu: float,
    sigma: float,
    M: int = TRANSFER_M,
    tol: float = TRANSFER_TOL,
) -> Transfer:
    """Точное стационарное sd дискретной цепи: ядро + степенная итерация."""
    if B <= 0.0:
        return Transfer(0.0, 0.0, 0, 0.0, 0.0, 0)
    K, y, _h, mass = transfer_kernel(B, mu, sigma, M)
    Kt = np.ascontiguousarray(K.T)
    p = np.full(M, 1.0 / M)
    iters = 0
    residual = float("inf")
    while iters < TRANSFER_MAX_ITERS:
        q = Kt @ p
        q /= q.sum()
        iters += 1
        residual = float(np.max(np.abs(q - p)))
        p = q
        if residual < tol:
            break
    mean = float(p @ y)
    var = float(p @ (y - mean) ** 2)
    return Transfer(
        std=math.sqrt(max(var, 0.0)),
        mean=mean,
        iters=iters,
        residual=residual,
        row_mass_error=float(np.max(np.abs(mass - 1.0))),
        grid_points=M,
    )


# ---------------------------------------------------------------- слой 3


def load_reflect():
    """`reflect` из checks/budget_model.py — не копия, а тот же код."""
    tree = ast.parse(MODEL_PATH.read_text(encoding="utf-8"))
    node = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "reflect"),
        None,
    )
    if node is None:
        raise SystemExit(f"{MODEL_PATH}: нет функции reflect — схема модели неизвестна")
    namespace: dict = {"np": np}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(MODEL_PATH), "exec"), namespace)
    return namespace["reflect"]


def tau(B: float, sigma: float) -> float:
    """Время релаксации диффузии на отрезке длины `2B`: `8B^2/(pi^2 sigma^2)`."""
    return 8.0 * B * B / (math.pi * math.pi * sigma * sigma)


def horizon(B: float, sigma: float) -> tuple[int, float]:
    """Горизонт Монте-Карло: `max(2000, ceil(10*tau))` шагов."""
    t = tau(B, sigma)
    return max(2000, math.ceil(10.0 * t)), t


class MonteCarlo(NamedTuple):
    std: float
    mean: float
    sigma_mc: float
    steps: int


def mc_std(
    B: float,
    mu: float,
    sigma: float,
    N: int = MC_N,
    seed: int = MC_SEED,
    steps: int | None = None,
) -> MonteCarlo:
    """Монте-Карло по схеме checks/budget_model.py, горизонт по правилу tau."""
    if B <= 0.0:
        return MonteCarlo(0.0, 0.0, 0.0, 0)
    if steps is None:
        steps, _ = horizon(B, sigma)
    reflect = load_reflect()
    rng = np.random.default_rng(seed)
    pop = rng.normal(0.0, 0.5, N)  # как в trait_spread
    chunk = 10
    done = 0
    while done < steps:
        take = min(chunk, steps - done)
        # standard_normal(0, 1) побитово совпадает с normal(0.0, 1.0, ...)
        block = rng.standard_normal((take, N))
        for row in block:
            pop = reflect(pop + mu + sigma * row, B)
        done += take
    mean = float(pop.mean())
    var = float(pop.var())
    m4 = float(np.mean((pop - mean) ** 4))
    sigma_mc = math.sqrt(max(m4 - var * var, 0.0) / (4.0 * N * var)) if var > 0 else 0.0
    return MonteCarlo(math.sqrt(var), mean, sigma_mc, steps)


def mde_bound(sigma_mc: float) -> float:
    """Обратная к checks/result.py:arms_needed: минимально детектируемый эффект.

    `arms_needed(sigma, Delta) = ceil(2*(z_{0.975}+z_{0.8})^2*sigma^2/Delta^2)`;
    наименьшее `Delta`, при котором хватает ОДНОГО плеча, — верхняя граница
    того, что прибор вообще способен отличить от нуля.
    """
    if sigma_mc <= 0.0:
        return 0.0
    from result import arms_needed  # инструмент репозитория, не своя формула

    lo, hi = 0.0, 1000.0 * sigma_mc
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if arms_needed(sigma_mc, mid) <= 1:
            hi = mid
        else:
            lo = mid
    return hi


def tolerance_mc_vs_transfer(sigma_mc: float) -> tuple[float, float, float]:
    """`(|mc-tr| <= max(3*sigma_MC, mde_bound))` — правило плана."""
    mde = mde_bound(sigma_mc)
    return max(3.0 * sigma_mc, mde), 3.0 * sigma_mc, mde


# ---------------------------------------------------------------- таблицы


class Consts(NamedTuple):
    T: float
    MU: float
    SIGMA: float
    N: int
    STEPS: int
    SEED: int


class Source(NamedTuple):
    consts: Consts
    allocations: tuple[tuple[str, tuple[float, ...]], ...]
    d_values: tuple[int, ...]
    no_growth_count: int


class Row(NamedTuple):
    name: str
    kind: str
    alloc: tuple[float, ...]
    mu: float
    published_total: float | None
    published_spreads: tuple[float, ...] | None


KEYS = ("T", "MU", "SIGMA", "N", "STEPS", "SEED")


def load_source(path: Path = MODEL_PATH) -> Source:
    """Константы и распределения — из AST checks/budget_model.py, не перепечаткой."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    consts: dict[str, float] = {}
    allocations: list[tuple[str, tuple[float, ...]]] = []
    d_values: tuple[int, ...] = ()
    no_growth_count = 0
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(
            node.targets[0], ast.Name
        ):
            name = node.targets[0].id
            if name in KEYS:
                consts[name] = ast.literal_eval(node.value)
            elif name == "allocations":
                for element in node.value.elts:
                    label = str(ast.literal_eval(element.elts[0]))
                    alloc = tuple(float(v) for v in ast.literal_eval(element.elts[1]))
                    allocations.append((label, alloc))
        elif isinstance(node, ast.For):
            if isinstance(node.target, ast.Name) and node.target.id == "d" and isinstance(
                node.iter, ast.Tuple
            ):
                d_values = tuple(int(ast.literal_eval(e)) for e in node.iter.elts)
            if isinstance(node.iter, ast.Subscript) and isinstance(node.iter.slice, ast.Slice):
                upper = node.iter.slice.upper
                if upper is not None:
                    no_growth_count = int(ast.literal_eval(upper))
    missing = [k for k in KEYS if k not in consts]
    if missing:
        raise SystemExit(f"{path}: не найдены константы {missing} — таблица не прочитана")
    if not allocations:
        raise SystemExit(f"{path}: не найден список allocations — таблица не прочитана")
    if not d_values:
        raise SystemExit(f"{path}: не найден цикл `for d in (...)` — строки d не прочитаны")
    if not no_growth_count:
        raise SystemExit(f"{path}: не найдена строка `allocations[:k]` — вариант без роста не прочитан")
    return Source(
        consts=Consts(
            T=float(consts["T"]),
            MU=float(consts["MU"]),
            SIGMA=float(consts["SIGMA"]),
            N=int(consts["N"]),
            STEPS=int(consts["STEPS"]),
            SEED=int(consts["SEED"]),
        ),
        allocations=tuple(allocations),
        d_values=d_values,
        no_growth_count=no_growth_count,
    )


class Published(NamedTuple):
    """Числа, напечатанные в laws/Medium/Budget.lean (не перепечатаны сюда)."""

    families: dict[str, tuple[tuple[float, ...], float]]
    d_rows: dict[int, tuple[float, float]]
    no_growth: dict[str, tuple[float, float, float]]
    growth_measured: dict[str, float]


def load_published(path: Path = LAW_PATH) -> Published:
    families: dict[str, tuple[tuple[float, ...], float]] = {}
    d_rows: dict[int, tuple[float, float]] = {}
    no_growth: dict[str, tuple[float, float, float]] = {}
    growth_measured: dict[str, float] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) == 3:
            m = re.match(r"^([a-z ]+?)`([0-9., ]+)`", cells[0])
            if m:
                key = (m.group(1).strip() + " " + m.group(2).strip())
                spreads = tuple(float(x) for x in cells[1].split())
                families[key] = (spreads, float(cells[2].replace("*", "")))
                continue
            if re.fullmatch(r"\d+", cells[0]):
                d_rows[int(cells[0])] = (float(cells[1]), float(cells[2].replace("*", "")))
                continue
            if re.fullmatch(r"[0-9.,]+", cells[0]):
                growth_measured[cells[0]] = float(cells[2].replace("*", ""))
                continue
        if len(cells) == 4 and re.fullmatch(r"[0-9.,]+", cells[0]):
            no_growth[cells[0]] = (
                float(cells[1]),
                float(cells[2]),
                float(cells[3].replace("*", "")),
            )
    return Published(families, d_rows, no_growth, growth_measured)


def numbers_of(label: str) -> str:
    return label.split()[-1]


def table_rows(source: Source, published: Published) -> list[Row]:
    """Все строки существующих таблиц моделей: семьи, d, вариант без роста."""
    rows: list[Row] = []
    for label, alloc in source.allocations:
        pub = published.families.get(label)
        rows.append(
            Row(
                name=f"family {label}",
                kind="family",
                alloc=alloc,
                mu=source.consts.MU,
                published_total=pub[1] if pub else None,
                published_spreads=pub[0] if pub else None,
            )
        )
    for d in source.d_values:
        half = source.consts.T / d
        pub = published.d_rows.get(d)
        rows.append(
            Row(
                name=f"d={d} equal",
                kind="d",
                alloc=tuple([half] * d),
                mu=source.consts.MU,
                published_total=pub[1] if pub else None,
                published_spreads=None,
            )
        )
    for label, alloc in source.allocations[: source.no_growth_count]:
        pub = published.no_growth.get(numbers_of(label))
        rows.append(
            Row(
                name=f"no-growth {label}",
                kind="no-growth",
                alloc=alloc,
                mu=0.0,
                published_total=pub[1] if pub else None,
                published_spreads=None,
            )
        )
    return rows


def published_spreads_for(row: Row, published: Published) -> tuple[float, ...] | None:
    if row.kind == "family":
        pub = published.families.get(row.name[len("family "):])
        return pub[0] if pub else None
    return None


# ---------------------------------------------------------------- проверки


class Failure(NamedTuple):
    row: str
    what: str


def check_row(
    row: Row,
    sigma: float,
    published: Published,
    M: int,
    cache: dict[tuple[float, float], tuple[float, Transfer, MonteCarlo]],
) -> tuple[list[Failure], list[str]]:
    """Три слоя по одной строке таблицы; провал называет строку и черту."""
    failures: list[Failure] = []
    lines: list[str] = []
    closed_spreads: list[float] = []
    transfer_spreads: list[float] = []
    mc_spreads: list[float] = []
    worst_tr_cl = 0.0
    worst_tr_cl_at = 0.0
    worst_mc = 0.0
    worst_bound = 0.0
    worst_z = 0.0
    worst_mc_at = 0.0
    steps_used = 0
    reported: set[tuple[str, str]] = set()
    for B in row.alloc:
        key = (round(B, 12), round(row.mu, 12))
        if key not in cache:
            closed = std_closed(B, row.mu, sigma)
            transfer = std_transfer(B, row.mu, sigma, M)
            mc = mc_std(B, row.mu, sigma) if B > 0.0 else MonteCarlo(0.0, 0.0, 0.0, 0)
            cache[key] = (closed, transfer, mc)
        closed, transfer, mc = cache[key]
        closed_spreads.append(closed)
        transfer_spreads.append(transfer.std)
        mc_spreads.append(mc.std)
        steps_used = max(steps_used, mc.steps)
        if B <= 0.0:
            continue
        where = f"{row.name} | trait B={B:.2f}"
        diff_tr_cl = transfer.std - closed
        if abs(diff_tr_cl) > worst_tr_cl:
            worst_tr_cl = abs(diff_tr_cl)
            worst_tr_cl_at = B
        mark = (where, "transfer-closed")
        if abs(diff_tr_cl) > TOL_TRANSFER_VS_CLOSED and mark not in reported:
            reported.add(mark)
            failures.append(
                Failure(where, f"|transfer-closed| = {abs(diff_tr_cl):.4f} > {TOL_TRANSFER_VS_CLOSED}")
            )
        bound, three, mde = tolerance_mc_vs_transfer(mc.sigma_mc)
        diff_mc = mc.std - transfer.std
        if abs(diff_mc) > worst_mc:
            worst_mc = abs(diff_mc)
            worst_mc_at = B
            worst_bound = bound
            worst_z = diff_mc / mc.sigma_mc if mc.sigma_mc > 0 else float("inf")
        mark_mc = (where, "mc-transfer")
        if abs(diff_mc) > bound and mark_mc not in reported:
            reported.add(mark_mc)
            failures.append(
                Failure(
                    where,
                    f"|mc-transfer| = {abs(diff_mc):.4f} > max(3*sigma_MC, mde) = "
                    f"{bound:.4f} (3*sigma={three:.4f}, mde={mde:.4f}, sigma_MC={mc.sigma_mc:.4f})",
                )
            )

    total_closed = math.sqrt(sum(s * s for s in closed_spreads) / len(closed_spreads))
    total_transfer = math.sqrt(sum(s * s for s in transfer_spreads) / len(transfer_spreads))
    total_mc = math.sqrt(sum(s * s for s in mc_spreads) / len(mc_spreads))

    published_spreads = published_spreads_for(row, published)
    pub_note = ""
    if row.published_total is not None:
        rel = (total_closed - row.published_total) / row.published_total
        if abs(rel) > TOL_CLOSED_VS_PUBLISHED_REL:
            failures.append(
                Failure(
                    f"{row.name} | total",
                    f"|closed-published| = {abs(rel) * 100:.2f}% > {TOL_CLOSED_VS_PUBLISHED_REL * 100:.0f}%",
                )
            )
        pub_note = f"{row.published_total:8.3f} {rel * 100:+7.2f}%"
    if published_spreads is not None and row.kind == "family":
        for B, want, got in zip(row.alloc, published_spreads, closed_spreads):
            if abs(got - want) > TOL_CLOSED_VS_MEASURED_ABS:
                failures.append(
                    Failure(
                        f"{row.name} | trait B={B:.2f}",
                        f"|closed-published| = {abs(got - want):.3f} > {TOL_CLOSED_VS_MEASURED_ABS}",
                    )
                )
    lines.append(
        f" {row.name:26s} {total_closed:7.4f} {total_transfer:7.4f} {total_mc:7.4f} "
        f"{pub_note:18s} {worst_tr_cl:8.4f} (B={worst_tr_cl_at:4.2f})"
        f" {worst_mc:8.4f} {worst_bound:7.4f} {worst_z:+6.2f} {steps_used:6d}"
    )
    return failures, lines


# ---------------------------------------------------------------- selftest


def selftest() -> int:
    """Контракт слоёв: пределы формулы, структура ядра, сшивка слоёв, детерминизм."""
    total = 0
    bad = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal total, bad
        total += 1
        bad += not ok
        print(f"  {'OK  ' if ok else 'FAIL'} {name}{(' — ' + detail) if detail else ''}")

    source = load_source()
    published = load_published()

    print("формула:")
    worst = 0.0
    for B in (0.5, 1.0, 3.0, 12.0):
        got = std_closed(B, 1e-9, 0.4)
        want = B / math.sqrt(3.0)
        worst = max(worst, abs(got - want))
    check("mu -> 0 даёт B/sqrt(3)", worst < 1e-9, f"макс. откл. {worst:.2e}")

    worst = 0.0
    for mu, sigma in ((0.05, 0.4), (0.02, 0.3), (0.1, 0.8)):
        got = std_closed(1e5, mu, sigma)
        want = sigma * sigma / (2.0 * mu)
        worst = max(worst, abs(got - want) / want)
    check("B -> inf даёт sigma^2/(2 mu)", worst < 1e-12, f"макс. отн. откл. {worst:.2e}")

    check(
        "формула не зависит от B при B -> inf",
        abs(std_closed(1e5, 0.05, 0.4) - std_closed(1e6, 0.05, 0.4)) < 1e-12,
    )
    check("std_closed(B=0) = 0", std_closed(0.0, 0.05, 0.4) == 0.0)

    print("таблицы:")
    check(
        "allocations прочитаны из checks/budget_model.py",
        len(source.allocations) == 4 and all(abs(sum(a) - source.consts.T) < 1e-12 for _l, a in source.allocations),
        f"строк {len(source.allocations)}, T = {source.consts.T}",
    )
    check(
        "строки d прочитаны из цикла `for d in (...)`",
        source.d_values == (2, 4, 8),
        f"d = {source.d_values}",
    )
    check(
        "вариант без роста прочитан из `allocations[:k]`",
        source.no_growth_count == 3,
        f"k = {source.no_growth_count}",
    )
    check(
        "published: 4 семьи, 3 строки d, 3 без роста, 3 с ростом",
        len(published.families) == 4
        and len(published.d_rows) == 3
        and len(published.no_growth) == 3
        and len(published.growth_measured) == 3,
        f"{len(published.families)}/{len(published.d_rows)}/"
        f"{len(published.no_growth)}/{len(published.growth_measured)}",
    )
    matched = [
        label for label, _alloc in source.allocations if label in published.families
    ]
    check(
        "имена семей из budget_model.py совпали с таблицей Budget.lean",
        len(matched) == len(source.allocations),
        f"совпало {len(matched)} из {len(source.allocations)}",
    )

    print("ядро переноса:")
    M = 400
    B = 1.0
    K, y, h, mass = transfer_kernel(B, source.consts.MU, source.consts.SIGMA, M)
    check(
        "масса строки до нормировки = 1",
        float(np.max(np.abs(mass - 1.0))) < 1e-9,
        f"макс. откл. {float(np.max(np.abs(mass - 1.0))):.2e}",
    )
    check("ядро неотрицательно", float(K.min()) >= 0.0)
    check("сетка серединная и симметричная", abs(float(y[0] + y[-1])) < 1e-15 and abs(float(y[1] - y[0]) - h) < 1e-15)

    K0, y0, _h0, _m0 = transfer_kernel(B, 0.0, source.consts.SIGMA, M)
    check(
        "при mu = 0 ядро симметрично: K[i][j] = K[M-1-j][M-1-i]",
        float(np.max(np.abs(K0 - K0[::-1, ::-1]))) < 1e-12,
        f"макс. откл. {float(np.max(np.abs(K0 - K0[::-1, ::-1]))):.2e}",
    )
    mirror_only = K0.copy()
    check("при mu = 0 сумма по строке = сумма по столбцу (дважды стохастично)", float(np.max(np.abs(mirror_only.sum(0) - mirror_only.sum(1)))) < 1e-12)

    print("сшивка слоёв:")
    tr0 = std_transfer(B, 0.0, source.consts.SIGMA, M)
    want0 = B / math.sqrt(3.0) * math.sqrt(1.0 - 1.0 / M**2)
    check(
        "mu = 0: стационарное sd = B/sqrt(3) (точно на серединной сетке)",
        abs(tr0.std - want0) < 1e-12,
        f"{tr0.std:.12f} против {want0:.12f}",
    )
    tr = std_transfer(B, source.consts.MU, source.consts.SIGMA, M)
    cl = std_closed(B, source.consts.MU, source.consts.SIGMA)
    check(
        "перенос против формулы (B=1, M=400)",
        abs(tr.std - cl) < TOL_TRANSFER_VS_CLOSED,
        f"{tr.std:.5f} против {cl:.5f}, сдвиг {tr.std - cl:+.2e}",
    )
    check("масса строки в переносе = 1", tr.row_mass_error < 1e-9, f"{tr.row_mass_error:.2e}")

    mc = mc_std(B, source.consts.MU, source.consts.SIGMA, N=1000, steps=200)
    bound, three, mde = tolerance_mc_vs_transfer(mc.sigma_mc)
    ok = abs(mc.std - tr.std) <= max(bound, 4.0 * mc.sigma_mc) and abs(mc.std - tr.std) < 0.05
    check(
        "Монте-Карло против переноса (N=1000, 200 шагов)",
        ok,
        f"{mc.std:.4f} против {tr.std:.4f}, |разн.| {abs(mc.std - tr.std):.4f}, "
        f"sigma_MC {mc.sigma_mc:.4f}, mde {mde:.4f}",
    )

    mc_a = mc_std(B, source.consts.MU, source.consts.SIGMA, N=400, steps=100)
    mc_b = mc_std(B, source.consts.MU, source.consts.SIGMA, N=400, steps=100)
    check("Монте-Карло детерминирован (тот же seed — то же число)", mc_a.std == mc_b.std)

    mc_c = mc_std(B, source.consts.MU, source.consts.SIGMA, N=400, steps=101)
    check("другой горизонт — другое число (прибор не залип)", mc_c.std != mc_a.std)

    reflect = load_reflect()
    b = 2.5
    check(
        "reflect из budget_model.py складывает как модель",
        abs(float(reflect(np.array([b + 0.5]), b)[0]) - (b - 0.5)) < 1e-12
        and abs(float(reflect(np.array([-b - 0.5]), b)[0]) - (-b + 0.5)) < 1e-12,
        "fold(B+s) = B-s, fold(-B-s) = -B+s",
    )

    steps_rule, t = horizon(3.0, 0.4)
    check(
        "горизонт = max(2000, ceil(10*tau))",
        steps_rule == max(2000, math.ceil(10.0 * t)) and steps_rule >= 2000,
        f"B=3: tau = {t:.2f}, шагов {steps_rule}",
    )

    print(f"selftest: {total - bad}/{total}")
    if bad:
        print("BUDGET_ANALYTIC_SELFTEST_RED")
        return 1
    return 0


# ---------------------------------------------------------------- режимы


def derivation() -> int:
    """Печать вывода формулы и проверка двух пределов плана."""
    print("# Вывод формулы слоя 1")
    print("шаг цепи: y_{n+1} = fold(y_n + mu + sigma*xi, B),  xi ~ N(0,1)")
    print("предел:   dY = mu dt + sigma dW,  Y in [-B, B], отражение на обеих стенках")
    print("стационар: rho(y) ~ exp(alpha*y),  alpha = 2*mu/sigma^2   (checks/tilt.py)")
    print()
    print("Z  = int_{-c}^{c} e^s ds     = 2 sinh c")
    print("M1 = int_{-c}^{c} s e^s ds   = 2 (c cosh c - sinh c)")
    print("M2 = int_{-c}^{c} s^2 e^s ds = 2 (c^2 sinh c - 2 c cosh c + 2 sinh c)")
    print("Var = (1/alpha^2) (M2/Z - (M1/Z)^2) = (sigma^2/(2 mu))^2 (1 - (c/sinh c)^2),  c = alpha*B")
    print()
    ok = True
    print("предел плана 1: mu -> 0 даёт B/sqrt(3)")
    for B in (1.0, 3.0, 12.0):
        got = std_closed(B, 1e-9, 0.4)
        want = B / math.sqrt(3.0)
        flag = abs(got - want) < 1e-9
        ok = ok and flag
        print(f"  B={B:6.2f} формула={got:.12f} B/sqrt(3)={want:.12f} {'OK' if flag else 'FAIL'}")
    print("предел плана 2: B -> inf даёт sigma^2/(2 mu)")
    for mu, sigma in ((0.05, 0.4), (0.02, 0.3)):
        got = std_closed(1e5, mu, sigma)
        want = sigma * sigma / (2.0 * mu)
        flag = abs(got - want) / want < 1e-12
        ok = ok and flag
        print(f"  mu={mu} sigma={sigma}: формула={got:.12f} sigma^2/(2mu)={want:.12f} {'OK' if flag else 'FAIL'}")
    print()
    if not ok:
        print("НАХОДКА: формула не воспроизводит предел плана.")
        return 1
    print("оба предела плана следуют из формулы.")
    return 0


HEADER = (
    " строка                     closed  transfer      mc   опубликовано       "
    "|tr-cl|         |mc-tr|  допуск      z  шагов"
)


def run_rows(rows: list[Row], sigma: float, M: int) -> int:
    published = load_published()
    cache: dict[tuple[float, float], tuple[float, Transfer, MonteCarlo]] = {}
    failures: list[Failure] = []
    t0 = time.time()
    print(f" M = {M}, tol = {TRANSFER_TOL}, N = {MC_N}, seed = {MC_SEED}")
    print(" total spread = sqrt(sum_k var_k / d), как в checks/budget_model.py")
    print()
    print(HEADER)
    print(" " + "-" * (len(HEADER) - 1))
    for row in rows:
        row_failures, lines = check_row(row, sigma, published, M, cache)
        failures.extend(row_failures)
        for line in lines:
            print(line)
        for failure in row_failures:
            print(f" FAIL {failure.row}: {failure.what}")
    print()
    print(f" строк: {len(rows)}, различных (B, mu): {len(cache)}, время {time.time() - t0:.1f} с")
    if failures:
        print(f"ПРОВАЛ: {len(failures)} расхождений")
        return 1
    print(" OK   все три слоя согласованы на всех строках")
    return 0


def check_closed_against_published(source: Source, published: Published) -> int:
    """Слой 1 против чисел, напечатанных в laws/Medium/Budget.lean."""
    print("## Слой 1 против опубликованной таблицы laws/Medium/Budget.lean")
    print()
    sigma = source.consts.SIGMA
    bad = 0
    worst = 0.0
    for label, alloc in source.allocations:
        pub = published.families.get(label)
        if pub is None:
            print(f" FAIL опубликованной строки нет для «{label}»")
            bad += 1
            continue
        spreads, total = pub
        got = [std_closed(b, source.consts.MU, sigma) for b in alloc]
        got_total = math.sqrt(sum(s * s for s in got) / len(got))
        rel = abs(got_total - total) / total
        worst = max(worst, rel)
        flag = rel <= TOL_CLOSED_VS_PUBLISHED_REL and all(
            abs(g - w) <= TOL_CLOSED_VS_MEASURED_ABS for g, w in zip(got, spreads)
        )
        bad += not flag
        print(
            f" {'OK  ' if flag else 'FAIL'} family {label:16s} "
            f"формула {' '.join(f'{s:5.2f}' for s in got)} итог {got_total:6.3f} "
            f"опубликовано {' '.join(f'{s:5.2f}' for s in spreads)} итог {total:6.3f} "
            f"({rel * 100:+.2f}%)"
        )
    for d, (half, total) in sorted(published.d_rows.items()):
        got = std_closed(half, source.consts.MU, sigma)
        rel = abs(got - total) / total
        worst = max(worst, rel)
        flag = rel <= TOL_CLOSED_VS_PUBLISHED_REL
        bad += not flag
        print(
            f" {'OK  ' if flag else 'FAIL'} d={d} equal: half-width {half:.2f} "
            f"формула {got:6.3f}, опубликовано {total:6.3f} ({rel * 100:+.2f}%)"
        )
    for label, alloc in source.allocations[: source.no_growth_count]:
        key = numbers_of(label)
        pub = published.no_growth.get(key)
        if pub is None:
            print(f" FAIL опубликованной строки без роста нет для «{label}»")
            bad += 1
            continue
        _sumsq, predicted, measured = pub
        spreads = [std_closed(b, 0.0, sigma) for b in alloc]
        got_total = math.sqrt(sum(s * s for s in spreads) / len(spreads))
        rel = abs(got_total - predicted) / predicted
        worst = max(worst, rel)
        flag = rel <= TOL_CLOSED_VS_PUBLISHED_REL
        bad += not flag
        print(
            f" {'OK  ' if flag else 'FAIL'} no-growth {label:16s} "
            f"формула {got_total:6.3f}, предсказано {predicted:6.3f}, "
            f"измерено {measured:6.3f} ({rel * 100:+.2f}%)"
        )
    for label, alloc in source.allocations[: source.no_growth_count]:
        key = numbers_of(label)
        measured = published.growth_measured.get(key)
        if measured is None:
            continue
        spreads = [std_closed(b, source.consts.MU, sigma) for b in alloc]
        got_total = math.sqrt(sum(s * s for s in spreads) / len(spreads))
        flag = abs(got_total - measured) <= TOL_CLOSED_VS_MEASURED_ABS
        worst = max(worst, abs(got_total - measured) / measured)
        bad += not flag
        print(
            f" {'OK  ' if flag else 'FAIL'} growth {label:19s} "
            f"формула {got_total:6.4f}, измерено {measured:6.2f} "
            f"(разн. {got_total - measured:+.4f})"
        )
    print()
    print(f" худшее относительное расхождение формулы с опубликованным: {worst * 100:.2f}%")
    if bad:
        print(f"ПРОВАЛ: {bad} опубликованных строк не сходятся с формулой")
        return 1
    print(" OK   формула воспроизводит опубликованные таблицы")
    return 0


GATE_ROWS = ("d=8 equal",)
#: Сетка переноса в гейте: матрица 400x400 помещается в кэш, 1600x1600 нет, и на
#: загруженной машине одна и та же степенная итерация стоит 0.14 мс против 20 мс
#: на шаг. На этой строке M=400 и M=1600 дают одно и то же sd (0.797961 оба),
#: поэтому гейт идёт на 400, а --scan — на TRANSFER_M = 1600.
GATE_M = 400


def gate() -> int:
    """Гейт: selftest + формула по всем строкам + три слоя на фиксированном подмножестве."""
    print("# Аналитический слой budget-модели: гейт")
    print()
    rc = selftest()
    source = load_source()
    published = load_published()
    print()
    rc = check_closed_against_published(source, published) or rc
    print()
    rows = [row for row in table_rows(source, published) if row.name in GATE_ROWS]
    if len(rows) != len(GATE_ROWS):
        print(f" FAIL подмножество гейта не найдено в таблицах: {sorted(GATE_ROWS)}")
        return 1
    print("## Три слоя на фиксированном подмножестве строк")
    print()
    rc = run_rows(rows, source.consts.SIGMA, GATE_M) or rc
    print()
    print("полный скан всех строк: python3 checks/budget_analytic.py --scan")
    return rc


def scan() -> int:
    """Все строки существующих таблиц, все три слоя."""
    print("# Аналитический слой budget-модели: скан всех строк")
    print()
    source = load_source()
    published = load_published()
    rc = check_closed_against_published(source, published)
    print()
    rows = table_rows(source, published)
    rc = run_rows(rows, source.consts.SIGMA, TRANSFER_M) or rc
    return rc


def certify() -> int:
    """Перепин таблицы владельцем: 25000 шагов, seed 5001, схема budget_model.py."""
    print("# Перепин таблицы budget-модели (владельцу, НЕ гейт)")
    print(f" N = {MC_N}, steps = {CERTIFY_STEPS}, seed = {CERTIFY_SEED} — как checks/budget_model.py")
    print()
    source = load_source()
    published = load_published()
    reflect = load_reflect()
    sigma = source.consts.SIGMA
    bad = 0
    t0 = time.time()
    print(" семья                per-trait (перепин)              итог   опубликовано   разн.")
    print(" " + "-" * 78)
    for label, alloc in source.allocations:
        rng = np.random.default_rng(CERTIFY_SEED)
        spreads = []
        for b in alloc:
            if b <= 0.0:
                spreads.append(0.0)
                continue
            pop = rng.normal(0.0, 0.5, MC_N)
            for _ in range(CERTIFY_STEPS):
                pop = reflect(pop + source.consts.MU + sigma * rng.normal(0.0, 1.0, MC_N), b)
            spreads.append(float(pop.std()))
        total = math.sqrt(sum(s * s for s in spreads) / len(spreads))
        pub = published.families.get(label)
        want = pub[1] if pub else float("nan")
        closed = math.sqrt(
            sum(std_closed(b, source.consts.MU, sigma) ** 2 for b in alloc) / len(alloc)
        )
        diff = total - want
        if pub and (abs(diff) > 0.01 or abs(total - closed) > TOL_TRANSFER_VS_CLOSED * 3):
            bad += 1
            flag = "FAIL"
        else:
            flag = "OK  "
        print(
            f" {flag} {label:18s} {' '.join(f'{s:5.2f}' for s in spreads)}   "
            f"{total:6.3f}   {want:8.3f}   {diff:+.4f}   (closed {closed:.3f})"
        )
    print()
    for d in source.d_values:
        half = source.consts.T / d
        rng = np.random.default_rng(CERTIFY_SEED)
        spreads = []
        for _ in range(d):
            pop = rng.normal(0.0, 0.5, MC_N)
            for _ in range(CERTIFY_STEPS):
                pop = reflect(pop + source.consts.MU + sigma * rng.normal(0.0, 1.0, MC_N), half)
            spreads.append(float(pop.std()))
        total = math.sqrt(sum(s * s for s in spreads) / len(spreads))
        want = published.d_rows.get(d, (0.0, float("nan")))[1]
        closed = std_closed(half, source.consts.MU, sigma)
        diff = total - want
        flag = "OK  " if abs(diff) <= 0.01 else "FAIL"
        bad += flag == "FAIL"
        print(
            f" {flag} d={d} equal         {' '.join(f'{s:5.2f}' for s in spreads)}   "
            f"{total:6.3f}   {want:8.3f}   {diff:+.4f}   (closed {closed:.3f})"
        )
    print()
    for label, alloc in source.allocations[: source.no_growth_count]:
        rng = np.random.default_rng(CERTIFY_SEED)
        spreads = []
        for b in alloc:
            if b <= 0.0:
                spreads.append(0.0)
                continue
            pop = rng.normal(0.0, 0.5, MC_N)
            for _ in range(CERTIFY_STEPS):
                pop = reflect(pop + sigma * rng.normal(0.0, 1.0, MC_N), b)
            spreads.append(float(pop.std()))
        total = math.sqrt(sum(s * s for s in spreads) / len(spreads))
        key = numbers_of(label)
        want = published.no_growth.get(key, (0.0, float("nan"), float("nan")))[2]
        flag = "OK  " if abs(total - want) <= 0.02 else "FAIL"
        bad += flag == "FAIL"
        print(
            f" {flag} no-growth {label:14s} {' '.join(f'{s:5.2f}' for s in spreads)}   "
            f"{total:6.3f}   {want:8.3f}   {total - want:+.4f}"
        )
    print()
    print(f" время перепина: {time.time() - t0:.0f} с")
    if bad:
        print(f"ПЕРЕПИН РАСХОДИТСЯ С ОПУБЛИКОВАННЫМ: {bad} строк")
        return 1
    print(" OK   опубликованная таблица перепинена тем же прибором")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--selftest", action="store_true", help="контракт слоёв (~1 с)")
    group.add_argument("--gate", action="store_true", help="selftest + фиксированное подмножество строк")
    group.add_argument("--scan", action="store_true", help="все строки таблиц, три слоя")
    group.add_argument("--derivation", action="store_true", help="вывод формулы и два предела")
    group.add_argument("--certify", action="store_true", help="перепин таблицы, только владельцу")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()
    if args.derivation:
        return derivation()
    if args.gate:
        return gate()
    if args.scan:
        return scan()
    return certify()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
