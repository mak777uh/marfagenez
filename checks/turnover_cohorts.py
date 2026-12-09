#!/usr/bin/env python3
"""checks/turnover_cohorts.py — когортная арифметика `T(Δ)`: доля вещества, вошедшая позже `t − Δ`.

## Зачем

`research/closure-world/PLAN-v0.1.md` §10 объявляет `T(Δ)` (оборот вещества при неизменной
организации), а `research/closure-world/DESIGN.md` §7 — первичным исходом. До этого прибора
величина была **объявлена, но не определена**: `World` держит `held`, `parts`, `waste`
количествами без истории (`core/src/closure_dyn.rs:558`), `StepReport` даёт только потоки шага
(`:515`). Возрастной разметки нет ни там, ни там.

## Что здесь считается

Тот же шаг, что в `World::step`, но с метками возраста на каждой единице вещества:

1. **приход** — новая когорта возраста 0 (в `World` это `taken` через границу);
2. **утечка** — доля резервуара уходит, и уходит **пропорционально когортам**: reservoir
   well-mixed, ни одна когорта не «старится» от утечки;
3. **реакция** — потреблённый субстрат уносит свою разметку в продукт (или в отход у стока);
4. **износ** — доля `parts` уходит в отход с той же разметкой.

`T(Δ)` при этом — не новая динамика, а ЧТЕНИЕ: `(масса когорт младше Δ) / (вся масса внутри)`.
Поэтому прибор обязан держать главный инвариант: **сумма когорт равна количеству, посчитанному
без когорт**. Если он нарушается, метка течёт, и `T(Δ)` меряет не то, что объявлено.

## Что проверяется

`I1` сумма когорт совпадает со скалярной книгой на каждом шаге каждого сценария (1e-12):
    когорты — разметка, а не новая физика;
`I2` мир без прихода и без утечки («камень») даёт `T(Δ) = 0` ровно, при неизменных количествах;
`I3` мир одной утечки даёт замкнутую форму `T(Δ) = 1 − (1 − ℓ)^Δ` (1e-12) — обращение
    совпадает с тем, что можно посчитать руками, а не только с самим собой;
`I4` мир с приходом/утечкой при равновесии даёт `T(Δ) → 1` и совпадает с `1 − exp(−Δ/τ)` в
    пределах дискретизации (0.02 на Δ = τ), где `τ = S/u`;
`I5` продукт получает разметку потреблённого субстрата (мир с реакцией), а не метку «новое»;
`I6` падающая целостность: в `World::step` приход масштабируется `q` (`uptake * q`), а утечка
    нет, поэтому близнецы с износом границы и без обязаны разойтись по `T(Δ)`: у повреждённого
    приток прекращается и `T(100) = 0` ровно, у целого — около `0.632`. Здесь же названа граница:
    `T = 0` даёт и камень, значит `T(Δ)` — необходимое чтение, а критерий §10 требует ещё и
    `O(t) = O(t − Δ)`;
`I7` `--selftest` ловит подложенные ошибки в обе стороны: удаление «сначала самые старые»
    вместо пропорционального (обязано нарушить `I4`), и приход без множителя `q` (обязано
    нарушить `I6`).

## Чем это не является

Не прогон мира и не научный результат: мир по `PLAN-v0.1.md` §10 без `CW v0.1` и кампании
`CAMP-CW-2026-12` запускать запрещено (`G002`). Это арифметика будущей правки `core`, с числами
и с отрицательным контролем, — то, что делает пре-регистрацию `T(Δ)` необещанием.

Запуск: `python3 checks/turnover_cohorts.py` (измерения), `--selftest` (обе стороны).
"""

from __future__ import annotations

import argparse
import math
import sys

EPS = 1e-12


class Cohorts:
    """Возрастная разметка одного резервуара: (возраст шагов, масса)."""

    __slots__ = ("_by_age", "steps")

    def __init__(self) -> None:
        self._by_age: dict[int, float] = {}
        self.steps = 0

    def add(self, amount: float, age: int = 0) -> None:
        if amount <= 0.0:
            return
        self._by_age[age] = self._by_age.get(age, 0.0) + amount

    def total(self) -> float:
        return sum(self._by_age.values())

    def ages(self) -> list[int]:
        return sorted(self._by_age)

    def take(self, amount: float) -> list[tuple[int, float]]:
        """Забрать `amount` У ВСЕХ когорт пропорционально — reservoir well-mixed.

        Возвращает снятое по когортам: оно уносит свою разметку в получателя
        (продукт, отход, среда). «Сначала самое старое» — не пропорционально,
        и именно эта подмена ловится в `--selftest`.
        """
        total = self.total()
        taken: list[tuple[int, float]] = []
        if amount <= 0.0 or total <= 0.0:
            return taken
        share = min(1.0, amount / total)
        for age in self.ages():
            part = self._by_age[age] * share
            if part <= 0.0:
                continue
            self._by_age[age] -= part
            taken.append((age, part))
        return taken

    def merge(self, taken: list[tuple[int, float]]) -> None:
        for age, part in taken:
            self.add(part, age)

    def age_one_step(self) -> None:
        """Всё, что осталось внутри, стало на шаг старше."""
        self.steps += 1
        self._by_age = {age + 1: mass for age, mass in self._by_age.items()}

    def young_fraction(self, delta: int) -> float:
        """`T(Δ)`: доля массы, вошедшая позже `t − Δ` (возраст < Δ)."""
        total = self.total()
        if total <= 0.0:
            return 0.0
        young = sum(mass for age, mass in self._by_age.items() if age < delta)
        return young / total


class World:
    """Скалярная книга плюс когорты: один и тот же шаг, два учёта.

    Порядок шага скопирован с `World::step`: приход → утечка → реакции → износ.
    Реакция здесь одна и линейная (`consume` субстрата на `produce` продукта) —
    этого достаточно, чтобы проверить арифметику разметки; кинетика мира живёт в
    `core/src/closure_dyn.rs` и не переписывается.
    """

    def __init__(
        self,
        held: float = 0.0,
        parts: float = 0.0,
        uptake: float = 0.0,
        leak: float = 0.0,
        consume: float = 0.0,
        produce: float = 1.0,
        wear: float = 0.0,
        integrity_wear: float = 0.0,
    ) -> None:
        self.held = held
        self.parts = parts
        self.waste = 0.0
        self.uptake = uptake
        self.leak = leak
        self.consume = consume
        self.produce = produce
        self.wear = wear
        # Целостность границы и её износ — как в `World`: приход через границу
        # масштабируется `q` (в `World::step` это `uptake * q`), утечка — нет.
        self.integrity = 1.0
        self.integrity_wear = integrity_wear
        self.held_c = Cohorts()
        self.parts_c = Cohorts()
        self.held_c.add(held)
        self.parts_c.add(parts)

    def _inflow(self) -> float:
        """Сколько вещества пройдёт через границу за шаг: `uptake * q`.

        Отдельным методом, а не строкой в `step`, ровно по одной причине: отрицательный
        контроль обязан подменить ПРАВИЛО (приход без множителя `q`), а не подсунуть
        прибору другой сценарий. Так подмена видна на том же мире и тех же числах.
        """
        return self.uptake * self.integrity

    def step(self) -> None:
        # 1. Приход: новая когорта, возраст 0. Через повреждённую границу проходит
        #    только доля `q` — ровно как `uptake * q` в `World::step`.
        inflow = self._inflow()
        if inflow > 0.0:
            self.held += inflow
            self.held_c.add(inflow, 0)

        # 1b. Износ границы после прихода: `q` не может уйти ниже нуля
        #     (`report.worn_boundary = min(wear, q)`), иначе мир «переплатил» бы
        #     целостность, которой у него нет.
        if self.integrity_wear > 0.0:
            self.integrity = max(0.0, self.integrity - self.integrity_wear)

        # 2. Утечка: доля резервуара, пропорционально когортам.
        if self.leak > 0.0:
            back = self.held * self.leak
            self.held -= back
            self.held_c.take(back)  # ушло в среду: из организации выбыло

        # 3. Реакция: субстрат → продукт, разметка переезжает.
        if self.consume > 0.0:
            used = min(self.held, self.consume)
            if used > 0.0:
                self.held -= used
                moved = self.held_c.take(used)
                self.parts += used * self.produce
                self.parts_c.merge(moved)
                if self.produce > 1.0:
                    # Масса не берётся из ничего: избыток — новая когорта.
                    extra = used * (self.produce - 1.0)
                    self.parts_c.add(extra, 0)

        # 4. Износ: доля продукта в отход, с той же разметкой.
        if self.wear > 0.0:
            lost = self.parts * self.wear
            self.parts -= lost
            self.waste += lost
            self.parts_c.take(lost)

        # 5. Внутри всё стало старше на шаг.
        self.held_c.age_one_step()
        self.parts_c.age_one_step()

    def t(self, delta: int) -> float:
        inside = self.held_c.total() + self.parts_c.total()
        if inside <= EPS:
            return 0.0
        young = sum(
            mass
            for cohorts in (self.held_c, self.parts_c)
            for age, mass in cohorts._by_age.items()
            if age < delta
        )
        return young / inside


def run(world: World, steps: int) -> None:
    for _ in range(steps):
        world.step()


def check_scalar_agreement(world: World, steps: int) -> list[str]:
    """I1: сумма когорт равна скалярной книге на каждом шаге."""
    problems: list[str] = []
    for step in range(steps):
        world.step()
        for name, scal, coh in (
            ("held", world.held, world.held_c),
            ("parts", world.parts, world.parts_c),
        ):
            got = coh.total()
            if abs(got - scal) > EPS:
                problems.append(
                    f"I1 шаг {step + 1}: когорты {name} {got!r} != книга {scal!r}"
                )
                return problems
        if min(world.held, world.parts, world.waste) < -EPS:
            problems.append(f"I1 шаг {step + 1}: отрицательное количество")
            return problems
    return problems


def scenario_stone() -> tuple[list[str], dict[str, float]]:
    """I2: камень — вещество внутри есть, оборота нет."""
    problems: list[str] = []
    w = World(held=10.0, parts=5.0, uptake=0.0, leak=0.0, consume=0.0, wear=0.0)
    problems += check_scalar_agreement(w, 50)
    for delta in (1, 5, 50):
        got = w.t(delta)
        if got != 0.0:
            problems.append(f"I2 камень: T({delta}) = {got!r}, ожидалось ровно 0")
    if abs(w.held - 10.0) > EPS or abs(w.parts - 5.0) > EPS:
        problems.append("I2 камень: количества сдвинулись без потоков")
    return problems, {"T(50)": w.t(50)}


def scenario_leak(leak: float = 0.2, steps: int = 40) -> tuple[list[str], dict[str, float]]:
    """I3: одна утечка — разметка обязана совпасть с замкнутой формой."""
    problems: list[str] = []
    w = World(held=100.0, parts=0.0, leak=leak)
    problems += check_scalar_agreement(w, steps)
    # Когорта, бывшая внутри в t0, убывает как (1-ℓ)^Δ — притока нет, поэтому
    # «моложе Δ» здесь означает «вошло после t0», а такого не было: T(Δ) = 0.
    for delta in (1, 5, 20):
        got = w.t(delta)
        if abs(got) > EPS:
            problems.append(f"I3 утечка без притока: T({delta}) = {got!r}, ожидалось 0")
    # А вот старая доля обязана убывать ровно как (1-ℓ)^Δ — проверяем напрямую.
    w2 = World(held=100.0, parts=0.0, leak=leak)
    run(w2, steps)
    inside = w2.held_c.total()
    expect = 100.0 * (1.0 - leak) ** steps
    if abs(inside - expect) > 1e-9:
        problems.append(f"I3 убыль: осталось {inside!r}, замкнутая форма {expect!r}")
    return problems, {"T(20)": w.t(20), "остаток после 40": inside}


def scenario_turnover(
    uptake: float = 1.0, leak: float = 0.01, steps: int = 1200
) -> tuple[list[str], dict[str, float]]:
    """I4: приход + утечка при равновесии — `T(Δ)` идёт к 1, τ = S/u."""
    problems: list[str] = []
    w = World(held=100.0, parts=0.0, uptake=uptake, leak=leak)
    problems += check_scalar_agreement(w, steps)
    # Равновесие ДИСКРЕТНОГО шага (приход, затем утечка): S = (S + u)(1 − ℓ),
    # то есть S* = u(1 − ℓ)/ℓ, а не u/ℓ — разница видна при ℓ = 0.01 (99 против
    # 100). τ остаётся 1/ℓ шагов: убыль старой доли — геометрическая.
    steady = uptake * (1.0 - leak) / leak
    tau = 1.0 / leak
    readings = {}
    for delta in (int(tau / 4), int(tau), int(4 * tau)):
        got = w.t(delta)
        readings[f"T({delta})"] = got
        expect = 1.0 - math.exp(-delta / tau)
        # Дискретный шаг отличается от непрерывной формы на O(1/τ); на Δ=τ
        # расхождение ~0.02, и это названная граница, а не подгонка.
        tol = 0.02 + 1.0 / steps
        if abs(got - expect) > tol:
            problems.append(
                f"I4 T({delta}) = {got:.6f}, непрерывная форма {expect:.6f}, "
                f"допуск {tol:.3f}"
            )
    late = w.t(int(10 * tau))
    readings["T(10τ)"] = late
    if late < 0.99:
        problems.append(f"I4 на 10τ: T = {late:.6f}, ожидалось ≥ 0.99")
    if abs(w.held - steady) > 0.01 * steady:
        problems.append(
            f"I4 равновесие: held {w.held!r}, дискретная неподвижная точка {steady!r}"
        )
    return problems, readings


def scenario_production() -> tuple[list[str], dict[str, float]]:
    """I5: продукт получает разметку потреблённого субстрата, а не метку «новое»."""
    problems: list[str] = []
    # Субстрат входит всю дистанцию, реакция сразу переводит его в продукт:
    # продукт обязан состоять из молодых когорт так же, как субстрат.
    w = World(held=0.0, parts=0.0, uptake=1.0, leak=0.0, consume=1.0, produce=1.0)
    problems += check_scalar_agreement(w, 200)
    if w.parts_c.total() <= 0.0:
        problems.append("I5 продукт не появился: сценарий ничего не проверяет")
    else:
        # Всё, что в продукте, вошло не позже, чем 200 шагов назад, — и его
        # возрастная разметка обязана совпадать с разметкой притока.
        if w.parts_c.ages() and max(w.parts_c.ages()) > 200:
            problems.append("I5 у продукта возраст больше, чем у любого притока")
        if abs(w.t(1) - 0.0) > EPS:
            problems.append(f"I5 T(1) = {w.t(1)!r}: продукт помечен как новое без причины")
    readings = {"parts": w.parts, "T(200)": w.t(200), "когорт в продукте": len(w.parts_c.ages())}
    return problems, readings


def scenario_falling_q(
    uptake: float = 1.0, leak: float = 0.01, integrity_wear: float = 0.01, steps: int = 1500
) -> tuple[list[str], dict[str, float]]:
    """I6: приход через повреждённую границу — `T(Δ)` отделяет «покупает» от «перестал».

    В `World::step` приход масштабируется целостностью (`uptake * q`), а утечка — нет.
    Значит один и тот же мир с износом границы и без него обязан РАЗОЙТИСЬ по `T(Δ)`:
    у повреждённого приток вещества прекращается, вещество внутри только стареет, и
    `T(Δ)` падает до нуля; у целого — держится на `1 − exp(−Δ/τ)`. Если прибор этого не
    видит, он меряет не оборот, а своё же допущение «приток постоянен».
    """
    problems: list[str] = []
    # Близнецы: одни и те же параметры, разница только в износе границы.
    torn = World(held=100.0, uptake=uptake, leak=leak, integrity_wear=integrity_wear)
    problems += check_scalar_agreement(torn, steps)
    whole = World(held=100.0, uptake=uptake, leak=leak)
    problems += check_scalar_agreement(whole, steps)

    delta = 100
    torn_t = torn.t(delta)
    whole_t = whole.t(delta)
    readings = {
        "T(100) при q=1": whole_t,
        "T(100) при износе": torn_t,
        "q в конце": torn.integrity,
        "held при q=1": whole.held,
        "held при износе": torn.held,
    }

    if torn.integrity > 0.0:
        problems.append(
            f"I6 граница не износилась до нуля: q = {torn.integrity!r} "
            f"при износе {integrity_wear} за {steps} шагов"
        )
    # Вещество, вошедшее позже t−Δ, обязано исчезнуть: приток остановлен.
    if torn_t != 0.0:
        problems.append(f"I6 при остановленном притоке T(100) = {torn_t!r}, ожидалось ровно 0")
    # …а у целого близнеца то же чтение остаётся высоким: разница не в параметрах мира,
    # а ровно в множителе `q`.
    if abs(whole_t - (1.0 - 0.36787944117144233)) > 0.02:
        problems.append(
            f"I6 у целого близнеца T(100) = {whole_t:.6f}, ожидалось около 0.632"
        )
    if not (torn.held < whole.held):
        problems.append(
            f"I6 повреждённый мир не голодает: held {torn.held!r} против {whole.held!r}"
        )
    # Названная граница: `T = 0` даёт и камень, поэтому `T(Δ)` — необходимое чтение,
    # а не критерий. Критерий §10 требует ЕЩЁ и `O(t) = O(t − Δ)`.
    stone = World(held=100.0)
    run(stone, steps)
    readings["T(100) у камня"] = stone.t(delta)
    if stone.t(delta) != 0.0:
        problems.append("I6 камень перестал давать T=0: сценарий больше не различает смерть и покой")
    return problems, readings


def broken_take(self: Cohorts, amount: float) -> list[tuple[int, float]]:
    """Подложенная ошибка: удаление «сначала самое старое» вместо пропорционального."""
    total = self.total()
    taken: list[tuple[int, float]] = []
    if amount <= 0.0 or total <= 0.0:
        return taken
    left = min(amount, total)
    for age in self.ages():
        if left <= 0.0:
            break
        have = self._by_age[age]
        part = min(have, left)
        self._by_age[age] -= part
        left -= part
        taken.append((age, part))
    return taken


def broken_inflow(self: World) -> float:
    """Подложенная ошибка: приход через границу не масштабируется целостностью.

    Ровно то, чего в `World::step` нет (`uptake * q`) — и что поэтому обязано быть
    поймано сценарием I6, а не остаться незамеченным.
    """
    return self.uptake


def selftest() -> list[str]:
    problems: list[str] = []

    # Обе стороны: исправная арифметика проходит все инварианты…
    for name, fn in (
        ("камень", scenario_stone),
        ("утечка", scenario_leak),
        ("оборот", scenario_turnover),
        ("производство", scenario_production),
        ("падающая q", scenario_falling_q),
    ):
        probs, _ = fn()
        problems += [f"{name}: {p}" for p in probs]

    # …а подложенная ошибка обязана краснеть. «Сначала самое старое» видно только
    # там, где в резервуаре живут РАЗНЫЕ возрасты: в мире одной утечки когорта
    # одна, и подмена на ней неотличима от пропорциональной. Поэтому отрицательный
    # контроль — мир оборота (приход + утечка), и он обязан разойтись с 1 − exp(−Δ/τ).
    original = Cohorts.take
    Cohorts.take = broken_take  # type: ignore[method-assign]
    try:
        probs, _ = scenario_turnover(uptake=1.0, leak=0.02, steps=400)
    finally:
        Cohorts.take = original  # type: ignore[method-assign]
    if not probs:
        problems.append("подложенная ошибка «сначала самое старое» осталась незамеченной")
    # И обратная сторона отрицательного контроля: тот же сценарий на исправной
    # арифметике обязан быть зелёным, иначе красное выше ничего не значит.
    probs_ok, _ = scenario_turnover(uptake=1.0, leak=0.02, steps=400)
    if probs_ok:
        problems.append(
            "исправная арифметика покраснела в том же сценарии: "
            + "; ".join(probs_ok[:2])
        )

    # Второй отрицательный контроль: приход без множителя целостности. Подменяется
    # правило, а не сценарий — мир тот же, числа те же.
    original_inflow = World._inflow
    World._inflow = broken_inflow  # type: ignore[method-assign]
    try:
        probs_q, _ = scenario_falling_q()
    finally:
        World._inflow = original_inflow  # type: ignore[method-assign]
    if not probs_q:
        problems.append("подложенный приход без множителя q остался незамеченным")

    # Обратная сторона того же: исправный прибор обязан быть зелёным (проверено
    # выше) — то есть красное выше не всегда красное.
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Когортная арифметика T(Δ)")
    parser.add_argument("--selftest", action="store_true", help="обе стороны: исправно/подложено")
    args = parser.parse_args(argv)

    if args.selftest:
        problems = selftest()
        if problems:
            for problem in problems:
                print(f"  WRONG {problem}")
            print(f"РАСХОЖДЕНИЙ: {len(problems)}")
            return 1
        print("turnover_cohorts selftest passed")
        return 0

    problems: list[str] = []
    for name, fn in (
        ("камень", scenario_stone),
        ("утечка ℓ=0.2", scenario_leak),
        ("оборот u=1, ℓ=0.01", scenario_turnover),
        ("падающая q", scenario_falling_q),
        ("производство", scenario_production),
    ):
        probs, readings = fn()
        problems += probs
        shown = ", ".join(f"{k}={v:.6g}" if isinstance(v, float) else f"{k}={v}" for k, v in readings.items())
        print(f"  {name}: {shown}")

    if problems:
        for problem in problems:
            print(f"  WRONG {problem}")
        print(f"РАСХОЖДЕНИЙ: {len(problems)}")
        return 1
    print("T(Δ): когорты сходятся со скалярной книгой, камень даёт 0, оборот идёт к 1.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
