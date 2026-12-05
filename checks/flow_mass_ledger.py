"""Баланс вещества `Flow` и отдельная строка «создано вещества» — прибор, а не вывод.

Почему файл существует: `docs/audit/2026-12-04-FLOW-FOUNTAIN-REVIEW.md` §6 сам признаёт, что
число «создано 2000 единиц за 200 000 шагов» было **арифметикой, а не измерением** — прибора не
было. Здесь прибор. Единственное место, где вещество входит в `Flow` (`core/src/organ.rs:450-451`):

    lift = 1 + support · clamp((q_b − q_min)/(1 − q_min), 0, 1)
    shed = yield_rate · lift · q_a · d_a

Всё, что в `shed` сверх `q_a·d_a`, — вещество, которого до шага не было ни в одной части: часть A
отдаёт то, что с неё упало (`q_a·d_a`), а входит `Y·L` таких порций. Поэтому баланс считается по
частям, а не одной строкой:

    приход        shed     = Y·L·q_a·d_a
    расход A      q_a·d_a                  (A теряет ровно то, что несёт распад)
    расход B      q_b·d_b
    остаток       shed − A − B             (уходит в stock; сверх stock_max теряется)

    СОЗДАНО       shed − A = (Y·L − 1)·q_a·d_a

Созданное при пороге целиком уходит в починку B, и это даёт порог фонтана
(`docs/prereg/PREREG-flow-5-3.md`): `(Y·L − 1)·α·q_min·d_a = q_min·d_b` ⇒ `Y_crit = 1 + d_b/(α·d_a)`,
при равных распадах ровно `5/3`.

Два режима, как требует задача `CODE-2026-0015`:

  * **прогон** — если в `results/` есть прогон `Flow` (файл `run-*.json` с блоком `flow`), баланс
    считается по его шагам, и каждый шаг проверяется тождеством `stock_after = stock_before +
    shed − draw`, а записанный `shed` сверяется с формулой `Y·L·q_a·d_a`;
  * **закрытая формула** — иначе, точными дробями (`fractions.Fraction`) в установившейся точке
    `q_a = α·q_min`, `q_b = q_min`.

Пробы (`--selftest`) обе стороны: на чистом дереве каждая проходит, на подложенном дефекте
`shed` без множителя `q_a` пробы обязаны покраснеть.

Usage:
    python3 checks/flow_mass_ledger.py                          # прогон, если есть; иначе формула
    python3 checks/flow_mass_ledger.py --run <path>              # конкретный прогон
    python3 checks/flow_mass_ledger.py --run none                # принудительно формула
    python3 checks/flow_mass_ledger.py --yield 2 --horizon 1000
    python3 checks/flow_mass_ledger.py --selftest                # обязательные пробы, обе стороны
    python3 checks/flow_mass_ledger.py --defect shed_without_q_a # подложенный дефект: красный
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile
from dataclasses import dataclass, replace
from fractions import Fraction as F

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
ORGAN = ROOT / "core" / "src" / "organ.rs"
ARTIFACT = ROOT / "results" / "EXP-FLOW-YIELD-THRESHOLD" / "run-2026-11-19T13-52-19.json"

# Подложенные дефекты: имя -> что именно ломается.
DEFECTS = {
    "shed_without_q_a": "shed = Y·L·d_a вместо Y·L·q_a·d_a — щедрость без своего носителя",
}


@dataclass(frozen=True)
class Config:
    """Что задаёт баланс. Дроби, а не float: «ровно ноль» иначе не проверить."""

    yield_rate: F = F(5, 3)
    support: F = F(0)
    q_min: F = F(1, 5)
    d_a: F = F(1, 20)
    d_b: F = F(1, 20)
    alpha: F = F(3, 2)  # запас починки: demand = alpha·d·q_min (`organ.rs:363`)
    beta: F = F(1)  # u_b = beta·d_b·q_min, шаг бисекции `organ.rs:480-496`
    stock0: F = F(10)
    stock_max: F = F(1000)
    horizon: int = 200_000
    q_a: F | None = None  # None -> установившееся alpha·q_min
    q_b: F | None = None  # None -> q_min
    q_a0: F = F(1)  # с чего начинается траектория
    q_b0: F = F(1)

    def settled(self) -> tuple[F, F]:
        q_a = self.q_a if self.q_a is not None else self.alpha * self.q_min
        q_b = self.q_b if self.q_b is not None else self.q_min
        return q_a, q_b


def frac(fr: F) -> str:
    """`3/10`, а не `0.3`: дробь несёт, чем именно она является."""
    if fr.denominator == 1:
        return str(fr.numerator)
    return f"{fr.numerator}/{fr.denominator}"


def show(fr: F) -> str:
    return f"{frac(fr)} = {float(fr):.6f}"


def dec(fr: F) -> str:
    """Запись числа в прогон: только конечные десятичные дроби, без потери точности."""
    d = fr.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    if d != 1:
        raise ValueError(f"{frac(fr)} не конечная десятичная дробь — в прогон так писать нельзя")
    return repr(fr.numerator / fr.denominator) if fr.denominator != 1 else str(fr.numerator)


def step_balance(cfg: Config, q_a: F, q_b: F, defect: str | None = None) -> dict:
    """Один шаг: сколько пришло, сколько ушло на починку, сколько создано."""
    ratio = (q_b - cfg.q_min) / (1 - cfg.q_min)
    lift = F(1) + cfg.support * max(F(0), min(F(1), ratio))
    if defect is None:
        shed = cfg.yield_rate * lift * q_a * cfg.d_a
    elif defect == "shed_without_q_a":
        shed = cfg.yield_rate * lift * cfg.d_a
    else:
        raise SystemExit(f"неизвестный дефект: {defect} (есть: {', '.join(DEFECTS)})")
    upkeep_a = q_a * cfg.d_a
    upkeep_b = q_b * cfg.d_b
    created = shed - upkeep_a
    return {
        "lift": lift,
        "shed": shed,
        "upkeep_a": upkeep_a,
        "upkeep_b": upkeep_b,
        "created_step": max(F(0), created),
        "deficit_step": max(F(0), -created),
        "remainder": shed - upkeep_a - upkeep_b,
    }


def closed_form(cfg: Config, defect: str | None = None) -> dict:
    """Закрытая формула: шаг в установившейся точке, умноженный на горизонт."""
    q_a, q_b = cfg.settled()
    st = step_balance(cfg, q_a, q_b, defect)
    n = cfg.horizon
    raw_end = cfg.stock0 + st["remainder"] * n
    return {
        "q_a": q_a,
        "q_b": q_b,
        "step": st,
        "steps": n,
        "shed_total": st["shed"] * n,
        "upkeep_a_total": st["upkeep_a"] * n,
        "upkeep_b_total": st["upkeep_b"] * n,
        "created_total": st["created_step"] * n,
        "deficit_total": st["deficit_step"] * n,
        "remainder_total": st["remainder"] * n,
        "stock_end": min(raw_end, cfg.stock_max),
        "raw_stock_end": raw_end,
        "overflow": max(F(0), raw_end - cfg.stock_max),
    }


# --------------------------------------------------------------------------------------------
# Чтение прогона
# --------------------------------------------------------------------------------------------


def _num(x) -> F:
    """Число из записи прогона — как написано: строка `0.05` даёт ровно `1/20`."""
    if isinstance(x, F):
        return x
    if isinstance(x, bool):
        raise ValueError("bool — не число")
    if isinstance(x, (int, float, str)):
        return F(str(x))
    raise ValueError(f"не число: {x!r}")


def find_run(root: pathlib.Path = RESULTS) -> pathlib.Path | None:
    """Самый свежий `results/**/run-*.json`, у которого есть блок `flow`."""
    best: tuple[float, pathlib.Path] | None = None
    if not root.exists():
        return None
    for p in sorted(root.rglob("run-*.json")):
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict) and isinstance(doc.get("flow"), dict):
            mtime = p.stat().st_mtime
            if best is None or mtime > best[0]:
                best = (mtime, p)
    return best[1] if best else None


def config_from_run(doc: dict) -> Config:
    flow = doc["flow"]
    parts = flow.get("parts") if isinstance(flow.get("parts"), dict) else {}
    part_a = parts.get("a") if isinstance(parts.get("a"), dict) else {}
    part_b = parts.get("b") if isinstance(parts.get("b"), dict) else {}
    base = Config()
    return replace(
        base,
        yield_rate=_num(flow.get("yield_rate", 1)),
        support=_num(flow.get("support", 0)),
        q_min=_num(flow.get("q_min", base.q_min)),
        d_a=_num(part_a.get("decay", flow.get("d_a", base.d_a))),
        d_b=_num(part_b.get("decay", flow.get("d_b", base.d_b))),
        stock0=_num(flow.get("stock", base.stock0)),
        stock_max=_num(flow.get("stock_max", base.stock_max)),
        horizon=int(flow.get("horizon", doc.get("horizon", base.horizon))),
    )


def run_balance(cfg: Config, doc: dict, defect: str | None = None) -> dict:
    """Баланс по шагам прогона. Каждый шаг обязан закрыться: before + shed − draw = after."""
    steps = doc.get("steps")
    if not isinstance(steps, list) or not steps:
        led = closed_form(cfg, defect)
        led["source_steps"] = 0
        led["violations"] = []
        led["max_residual"] = F(0)
        led["max_shed_gap"] = F(0)
        return led

    tol = F(1, 10**9)
    sheds = F(0)
    draws = F(0)
    created = F(0)
    violations: list[str] = []
    max_residual = F(0)
    max_gap = F(0)
    stock_before = _num(steps[0].get("stock_before", cfg.stock0))
    stock_after = stock_before
    q_a_last, q_b_last = cfg.settled()
    for n, s in enumerate(steps, start=1):
        q_a = _num(s["q_a"])
        q_b = _num(s["q_b"])
        shed_written = _num(s["shed"])
        draw = _num(s["draw"])
        before = _num(s["stock_before"])
        after = _num(s["stock_after"])
        st = step_balance(cfg, q_a, q_b, defect)

        residual = after - before - shed_written + draw
        gap = abs(shed_written - st["shed"])
        max_residual = max(max_residual, abs(residual))
        max_gap = max(max_gap, gap)
        if abs(residual) > tol:
            violations.append(f"шаг {n}: остаток {frac(residual)} (before + shed − draw ≠ after)")
        if gap > tol:
            violations.append(f"шаг {n}: записанный shed {frac(shed_written)} ≠ Y·L·q_a·d_a {frac(st['shed'])}")
        sheds += shed_written
        draws += draw
        created += st["created_step"]
        q_a_last, q_b_last = q_a, q_b
        stock_after = after

    return {
        "q_a": q_a_last,
        "q_b": q_b_last,
        "steps": len(steps),
        "source_steps": len(steps),
        "shed_total": sheds,
        "upkeep_a_total": None,
        "upkeep_b_total": None,
        "draw_total": draws,
        "created_total": created,
        "deficit_total": F(0),
        "remainder_total": stock_after - stock_before,
        "stock_end": stock_after,
        "raw_stock_end": stock_after,
        "overflow": F(0),
        "violations": violations,
        "max_residual": max_residual,
        "max_shed_gap": max_gap,
        "step": step_balance(cfg, q_a_last, q_b_last, defect),
    }


# --------------------------------------------------------------------------------------------
# Отчёт
# --------------------------------------------------------------------------------------------


def report(cfg: Config, led: dict, source: str, defect: str | None = None) -> None:
    st = led["step"]
    n = led["steps"]
    q_a, q_b = led["q_a"], led["q_b"]
    print(f"Источник: {source}")
    print(
        f"  Y = {frac(cfg.yield_rate)}   L = {frac(st['lift'])} (support = {frac(cfg.support)})   "
        f"q_min = {frac(cfg.q_min)}   d_a = {frac(cfg.d_a)}   d_b = {frac(cfg.d_b)}   alpha = {frac(cfg.alpha)}"
    )
    if defect:
        print(f"  ПОДЛОЖЕННЫЙ ДЕФЕКТ: {defect} — {DEFECTS[defect]}")
    print(f"  точка: q_a = {frac(q_a)}, q_b = {frac(q_b)}   горизонт = {n} шагов")
    print()
    print("БАЛАНС stock, за шаг (точные дроби)")
    print(f"  приход   shed = Y·L·q_a·d_a = {frac(cfg.yield_rate)}·{frac(st['lift'])}·{frac(q_a)}·{frac(cfg.d_a)} = {show(st['shed'])}")
    print(f"  расход A      = q_a·d_a                      = {show(st['upkeep_a'])}")
    print(f"  расход B      = q_b·d_b                      = {show(st['upkeep_b'])}")
    print(f"  остаток       = shed − A − B                 = {show(st['remainder'])}")
    print()
    print("СОЗДАНО ВЕЩЕСТВА (вещество, которого до шага не было ни в одной части)")
    print(f"  за шаг        = (Y·L − 1)·q_a·d_a            = {show(st['created_step'])}")
    print(f"  за горизонт   = {frac(st['created_step'])} · {n} = {show(led['created_total'])}")
    if st["deficit_step"] > 0:
        print(f"  недостача     = {show(st['deficit_step'])} за шаг = {show(led['deficit_total'])} за горизонт (вещество тратится, не создаётся)")
    print(f"  куда ушло     = починка B {show(st['upkeep_b'])} за шаг = {show(led['upkeep_b_total'] if led['upkeep_b_total'] is not None else st['upkeep_b'] * n)} за горизонт")
    print()
    print(f"ИТОГ ЗА {n} ШАГОВ")
    print(f"  приход {show(led['shed_total'])}   расход {show(led['shed_total'] - led['remainder_total'])}   остаток stock {show(led['remainder_total'])}")
    print(f"  stock: было {frac(cfg.stock0)}, стало {frac(led['stock_end'])} (потолок {frac(cfg.stock_max)}, перелив {frac(led['overflow'])})")
    print(f"  СОЗДАНО {show(led['created_total'])}")
    if led.get("violations"):
        print(f"  НАРУШЕНИЙ ТОЖДЕСТВА: {len(led['violations'])}; первое — {led['violations'][0]}")
    elif led.get("source_steps"):
        print(f"  тождество шага закрыто во всех {led['source_steps']} шагах (макс. остаток {float(led['max_residual']):.3e})")
    print()
    traj = trajectory(cfg, defect)
    print(f"ТРАЕКТОРИЯ по правилам organ.rs::Flow::step (float, шаг 1, старт q_a = q_b = 1, stock = {frac(cfg.stock0)}, Fixed)")
    print(
        f"  {'жива весь горизонт' if traj['alive'] else 'умерла на шаге ' + str(traj['steps'])}"
        f" ({traj['steps']} шагов): q_a = {traj['q_a']:.6f}, q_b = {traj['q_b']:.6f}, stock = {traj['stock']:.6f}"
    )
    print(
        f"  создано: всего {traj['created_total']:.6f}, "        
        f"среднее за шаг {traj['created_step_mean']:.9f}, хвост {traj['created_step_tail']:.12f}"
    )
    print(f"  перелив stock {traj['wasted']:.6f}, макс. невязка баланса {traj['max_residual']:.2e}")


# --------------------------------------------------------------------------------------------
# Траектория: сверка по правилам organ.rs::Flow::step (float, шаг 1)
# --------------------------------------------------------------------------------------------


def trajectory(cfg: Config, defect: str | None = None, steps: int | None = None) -> dict:
    """Пошаговая симуляция `Flow::step`: A чинится первой, B второй, из общего `stock`."""
    n = cfg.horizon if steps is None else steps
    q_a, q_b = float(cfg.q_a0), float(cfg.q_b0)
    stock = float(cfg.stock0)
    stock_max = float(cfg.stock_max)
    y = float(cfg.yield_rate)
    support, q_min = float(cfg.support), float(cfg.q_min)
    d_a, d_b = float(cfg.d_a), float(cfg.d_b)
    alpha = float(cfg.alpha)
    created = 0.0
    wasted = 0.0
    max_residual = 0.0
    alive_at = None
    tail_created = 0.0
    tail = min(1000, n)
    demand_a = alpha * d_a * q_min
    demand_b = alpha * d_b * q_min
    for i in range(1, n + 1):
        lift = 1.0 + support * min(1.0, max(0.0, (q_b - q_min) / (1.0 - q_min)))
        # `organ.rs:451`: shed считается по q_a ДО шага, поэтому созданное берём здесь же
        shed = y * lift * (d_a if defect == "shed_without_q_a" else q_a * d_a)
        created += max(0.0, shed - q_a * d_a)
        if i > n - tail:
            tail_created += max(0.0, shed - q_a * d_a)

        before = stock
        inflow = min(before + shed, stock_max)
        step_waste = before + shed - inflow
        wasted += step_waste
        stock = inflow

        if q_b > q_min:
            # A, затем B — порядок из `Flow::step` (Гаусс-Зейдель, `organ.rs:466-470`)
            q_a *= 1.0 - d_a
            done_a = min(demand_a, max(0.0, 1.0 - q_a), stock)
            q_a = min(1.0, q_a + done_a)
            stock = max(0.0, stock - done_a)

            q_b *= 1.0 - d_b
            done_b = min(demand_b, max(0.0, 1.0 - q_b), stock)
            q_b = min(1.0, q_b + done_b)
            stock = max(0.0, stock - done_b)
        else:
            q_a *= 1.0 - d_a
            q_b *= 1.0 - d_b

        # вещество ни берётся из ничего, ни исчезает: before + shed = перелив + починка + остаток
        draw = inflow - stock
        max_residual = max(max_residual, abs(before + shed - step_waste - draw - stock))
        if q_a <= q_min or q_b <= q_min:
            alive_at = i
            break
    used = alive_at if alive_at is not None else n
    return {
        "steps": used,
        "alive": alive_at is None,
        "q_a": q_a,
        "q_b": q_b,
        "stock": stock,
        "created_total": created,
        "wasted": wasted,
        "created_step_mean": created / used if used else 0.0,
        "created_step_tail": tail_created / min(tail, used) if used else 0.0,
        "max_residual": max_residual,
    }


# --------------------------------------------------------------------------------------------
# Пробы
# --------------------------------------------------------------------------------------------


def probes(cfg: Config, defect: str | None = None) -> list[tuple[str, bool, str]]:
    """Обязательные пробы. На чистом дереве все проходят, на подложенном дефекте краснеют."""
    out: list[tuple[str, bool, str]] = []

    # 1. при Y·L ≤ 1 создано ровно 0
    rows = []
    for y in (F(1, 2), F(3, 4), F(1)):
        led = closed_form(replace(cfg, yield_rate=y), defect)
        rows.append((y, led["step"]["created_step"], led["step"]["deficit_step"]))
    ok = all(c == 0 for _, c, _ in rows)
    detail = "; ".join(f"Y={frac(y)}: создано {frac(c)}" + (f", недостача {frac(d)}" if d else "") for y, c, d in rows)
    out.append(("при Y·L ≤ 1 создано ровно 0", ok, detail))

    # 2. при Y = 5/3, d_a = d_b = 0.05, q_min = 0.2 создано ровно q_min·d_b за шаг
    thr = replace(cfg, yield_rate=F(5, 3), d_a=F(1, 20), d_b=F(1, 20), q_min=F(1, 5))
    led = closed_form(thr, defect)
    want_step = thr.q_min * thr.d_b
    got_step = led["step"]["created_step"]
    out.append(
        (
            "при Y = 5/3 создано ровно q_min·d_b за шаг",
            got_step == want_step,
            f"надо {show(want_step)}, получено {show(got_step)}",
        )
    )

    # 3. и 2000 за 200 000 шагов
    want_total = want_step * thr.horizon
    got_total = led["created_total"]
    out.append(
        (
            "и ровно 2000 за 200 000 шагов",
            got_total == want_total,
            f"надо {show(want_total)}, получено {show(got_total)}",
        )
    )

    # 4. баланс закрывается, и созданное равно содержанию B
    st = led["step"]
    closed = st["shed"] == st["upkeep_a"] + st["upkeep_b"] + st["remainder"]
    same = st["created_step"] == st["upkeep_b"]
    out.append(
        (
            "баланс закрыт, и созданное равно содержанию B",
            closed and same,
            f"приход {frac(st['shed'])} = A {frac(st['upkeep_a'])} + B {frac(st['upkeep_b'])} + остаток {frac(st['remainder'])}; "
            f"создано {frac(st['created_step'])}, содержание B {frac(st['upkeep_b'])}",
        )
    )

    # 5. потолок запаса не связывает: при пороге излишка нет
    out.append(
        (
            "при пороге потолок stock не связывает (перелив 0)",
            led["overflow"] == 0 and led["remainder_total"] == 0,
            f"stock конец {frac(led['stock_end'])}, перелив {frac(led['overflow'])}",
        )
    )

    # 6. прибор не зашивает 0.01: выше порога создано больше
    above = closed_form(replace(thr, yield_rate=F(2)), defect)
    want_above = (F(2) - 1) * above["q_a"] * thr.d_a
    out.append(
        (
            "выше порога создано больше (прибор не зашивает 0.01)",
            above["step"]["created_step"] == want_above and want_above > want_step,
            f"при Y=2 создано {show(above['step']['created_step'])}, при Y=5/3 — {frac(want_step)}",
        )
    )

    # 7. траектория по правилам organ.rs подтверждает шаг
    traj = trajectory(replace(thr, horizon=20_000), defect)
    ok_step = abs(traj["created_step_tail"] - float(want_step)) < 1e-9
    ok_bal = traj["max_residual"] < 1e-9
    out.append(
        (
            "траектория Flow даёт то же созданное на шаге",
            ok_step and ok_bal,
            f"хвост {traj['created_step_tail']:.12f} против {frac(want_step)} = {float(want_step):.12f}; "
            f"жива {traj['steps']} шагов (alive={traj['alive']}), макс. невязка баланса {traj['max_residual']:.2e}",
        )
    )

    # 8. траектория воспроизводит записанный прогон на Rust — шаг в шаг
    arms = artifact_arms()
    if arms is not None:
        bad_arms = []
        parts = []
        for a in arms:
            tr = trajectory(replace(cfg, yield_rate=a["y"], stock_max=a["stock_max"]), defect)
            parts.append(f"{a['label']}: {tr['steps']} против {a['steps']}")
            if tr["steps"] != a["steps"] or tr["alive"] != a["alive"]:
                bad_arms.append(a["label"])
        out.append(
            (
                "траектория воспроизводит записанный прогон EXP-DIVISION-THRESHOLD шаг в шаг",
                not bad_arms,
                "; ".join(parts),
            )
        )
    return out


def artifact_arms() -> list[dict] | None:
    """Плечи записанного прогона `EXP-DIVISION-THRESHOLD`: с чем сверять траекторию."""
    if not ARTIFACT.exists():
        return None
    try:
        doc = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    arms: list[dict] = []
    for key, cond in (doc.get("conditions") or {}).items():
        label = str(cond.get("label", ""))
        m = re.search(r"yield=([0-9.]+)", label)
        if not m:
            continue
        stock_max = F(1000)
        m2 = re.search(r"stock_max=([0-9.]+)", label)
        if m2:
            stock_max = F(m2.group(1))
        metrics = cond.get("metrics") or {}
        arms.append(
            {
                "arm": key,
                "label": label,
                "y": F(m.group(1)),
                "stock_max": stock_max,
                "steps": int(metrics.get("steps", 0)),
                "alive": bool(metrics.get("alive", False)),
            }
        )
    return arms or None


def synthetic_run(cfg: Config, steps: int = 1000, broken: bool = False) -> dict:
    """Точный прогон в формате прибора: шаги записаны десятичными строками, без потери точности."""
    q_a, q_b = cfg.settled()
    st = step_balance(cfg, q_a, q_b)
    draw = st["upkeep_a"] + st["upkeep_b"]
    stock = cfg.stock0
    rows = []
    for i in range(steps):
        before = stock
        stock = min(before + st["shed"], cfg.stock_max) - draw
        after = stock
        if broken and i == 0:
            after = after + F(1, 1000)
            stock = after
        rows.append(
            {
                "q_a": dec(q_a),
                "q_b": dec(q_b),
                "shed": dec(st["shed"]),
                "draw": dec(draw),
                "stock_before": dec(before),
                "stock_after": dec(after),
            }
        )
    return {
        "experiment_id": "SYNTHETIC-FLOW-LEDGER",
        "flow": {
            "yield_rate": dec(cfg.yield_rate),
            "support": dec(cfg.support),
            "q_min": dec(cfg.q_min),
            "stock": dec(cfg.stock0),
            "stock_max": dec(cfg.stock_max),
            "horizon": steps,
            "parts": {"a": {"decay": dec(cfg.d_a)}, "b": {"decay": dec(cfg.d_b)}},
        },
        "steps": rows,
    }


def selftest() -> int:
    cfg = Config()
    bad = 0
    print("ЧИСТОЕ ДЕРЕВО: каждая проба обязана пройти")
    rows = probes(cfg)
    for name, ok, detail in rows:
        print(f"  {'ok    ' if ok else 'ПРОВАЛ'} {name}")
        print(f"         {detail}")
        bad += 0 if ok else 1
    print()

    print("ПОДЛОЖЕННЫЙ ДЕФЕКТ: пробы обязаны покраснеть")
    for defect, why in DEFECTS.items():
        planted = probes(cfg, defect=defect)
        failed = [n for n, ok, _ in planted if not ok]
        ok = bool(failed)
        print(f"  {'ok    ' if ok else 'ПРОВАЛ'} --defect {defect} ({why})")
        print(f"         краснеет {len(failed)} из {len(planted)}: {', '.join(failed) if failed else 'ни одной — проба слепа'}")
        bad += 0 if ok else 1
    print()

    print("ЧТЕНИЕ ПРОГОНА: точный прогон даёт те же числа, испорченный — краснеет")
    # Y = 2, а не 5/3: прогон записывается десятичными дробями, а 5/3 ими не записать —
    # прибор не имеет права делать вид, что записанное число точнее, чем оно есть.
    run_cfg = replace(cfg, yield_rate=F(2))
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="flow-ledger-"))
    good_doc = synthetic_run(run_cfg)
    good_path = tmp / "run-good.json"
    good_path.write_text(json.dumps(good_doc, ensure_ascii=False), encoding="utf-8")
    bad_doc = synthetic_run(run_cfg, broken=True)
    bad_path = tmp / "run-broken.json"
    bad_path.write_text(json.dumps(bad_doc, ensure_ascii=False), encoding="utf-8")

    good = run_balance(config_from_run(good_doc), good_doc)
    q_a = run_cfg.alpha * run_cfg.q_min
    want = F(1000) * (run_cfg.yield_rate - 1) * q_a * run_cfg.d_a
    ok_good = not good["violations"] and good["created_total"] == want
    print(f"  {'ok    ' if ok_good else 'ПРОВАЛ'} точный прогон: нарушений {len(good['violations'])}, создано {show(good['created_total'])}")
    print(f"         надо {show(want)}, невязка баланса {float(good['max_residual']):.2e}")
    bad += 0 if ok_good else 1

    broken = run_balance(config_from_run(bad_doc), bad_doc)
    ok_bad = bool(broken["violations"])
    print(f"  {'ok    ' if ok_bad else 'ПРОВАЛ'} испорченный прогон (stock_after + 0.001 на шаге 1): нарушений {len(broken['violations'])}")
    if broken["violations"]:
        print(f"         первое — {broken['violations'][0]}")
    bad += 0 if ok_bad else 1
    print()

    print(f"selftest: {'OK' if bad == 0 else 'FAIL'}, провалов {bad}")
    return 0 if bad == 0 else 1


def _arg(argv: list[str], name: str) -> str | None:
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return None


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()

    defect = _arg(argv, "--defect")
    if defect is not None and defect not in DEFECTS:
        print(f"неизвестный дефект: {defect} (есть: {', '.join(DEFECTS)})")
        return 2

    cfg = Config()
    y = _arg(argv, "--yield")
    horizon = _arg(argv, "--horizon")
    if y is not None:
        cfg = replace(cfg, yield_rate=F(y))
    if horizon is not None:
        cfg = replace(cfg, horizon=int(horizon))

    want_run = _arg(argv, "--run")
    doc = None
    if want_run is None:
        path = find_run()
        source = f"прогон Flow: {path.relative_to(ROOT)}" if path else "закрытая формула (прогона Flow в results/ нет)"
    elif want_run == "none":
        path = None
        source = "закрытая формула (--run none)"
    else:
        path = pathlib.Path(want_run)
        if not path.is_absolute():
            path = ROOT / path
        source = f"прогон Flow: {want_run}"
    if path is not None:
        if not path.exists():
            print(f"прогона нет: {path}")
            return 2
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc.get("flow"), dict):
            print(f"в файле нет блока `flow`: {path}")
            return 2
        cfg = config_from_run(doc)
        if y is not None:
            cfg = replace(cfg, yield_rate=F(y))
        if horizon is not None:
            cfg = replace(cfg, horizon=int(horizon))

    led = run_balance(cfg, doc, defect) if doc is not None else closed_form(cfg, defect)
    report(cfg, led, source, defect)
    print()
    rows = probes(cfg, defect)
    for name, ok, detail in rows:
        print(f"  {'ok    ' if ok else 'ПРОВАЛ'} {name}: {detail}")
    failed = [n for n, ok, _ in rows if not ok]
    print()
    if failed:
        print(f"ПРОВАЛОВ: {len(failed)} из {len(rows)} — {', '.join(failed)}")
        return 1
    print(f"пробы: {len(rows)}/{len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
